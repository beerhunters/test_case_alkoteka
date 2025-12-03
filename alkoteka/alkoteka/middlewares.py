from scrapy import signals

# полезно для обработки разных типов items с единым интерфейсом
from itemadapter import ItemAdapter


class AlkotekaSpiderMiddleware:

    @classmethod
    def from_crawler(cls, crawler):
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_spider_input(self, response, spider):
        # Вызывается для каждого ответа который проходит через spider
        # middleware и попадает в паука.

        # Должен вернуть None или вызвать исключение.
        return None

    def process_spider_output(self, response, result, spider):
        # Вызывается с результатами возвращенными из Spider, после
        # того как он обработал ответ.

        # Должен вернуть итерируемый объект Request или item объектов.
        for i in result:
            yield i

    def process_spider_exception(self, response, exception, spider):
        # Вызывается когда паук или метод process_spider_input()
        # (из другого spider middleware) вызывает исключение.

        # Должен вернуть либо None либо итерируемый объект Request или item объектов.
        pass

    async def process_start(self, start):
        # Вызывается с async итератором над методом start() паука или
        # соответствующим методом более раннего spider middleware.
        async for item_or_request in start:
            yield item_or_request

    def spider_opened(self, spider):
        spider.logger.info("Spider opened: %s" % spider.name)


class AlkotekaDownloaderMiddleware:

    @classmethod
    def from_crawler(cls, crawler):
        # Этот метод используется Scrapy для создания ваших пауков.
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_request(self, request, spider):
        # Вызывается для каждого запроса который проходит через downloader
        # middleware.

        # Должен либо:
        # - вернуть None: продолжить обработку этого запроса
        # - или вернуть объект Response
        # - или вернуть объект Request
        # - или вызвать IgnoreRequest: методы process_exception()
        #   установленных downloader middleware будут вызваны
        return None

    def process_response(self, request, response, spider):
        # Вызывается с ответом возвращенным из downloader.

        # Должен либо:
        # - вернуть объект Response
        # - вернуть объект Request
        # - или вызвать IgnoreRequest
        return response

    def process_exception(self, request, exception, spider):
        # Вызывается когда download handler или process_request()
        # (из другого downloader middleware) вызывает исключение.

        # Должен либо:
        # - вернуть None: продолжить обработку этого исключения
        # - вернуть объект Response: останавливает цепочку process_exception()
        # - вернуть объект Request: останавливает цепочку process_exception()
        pass

    def spider_opened(self, spider):
        spider.logger.info("Spider opened: %s" % spider.name)


class ProxyRotationMiddleware:
    """
    Middleware который предоставляет функционал ротации бесплатных прокси.
    Помогает избежать блокировки IP и ограничений rate limiting при скрейпинге.

    Как это работает:
    1. Загружает бесплатные прокси из публичных API при инициализации
    2. Поддерживает пул работающих прокси
    3. Ротирует прокси для каждого запроса
    4. Удаляет прокси которые неудачны несколько раз
    5. Может быть включен/отключен через настройки

    Примечание: Бесплатные прокси могут быть медленными или ненадежными. Для production,
    рассмотрите платные прокси сервисы.
    """

    def __init__(self, proxy_enabled=True):
        """
        Инициализирует middleware ротации прокси.

        Args:
            proxy_enabled (bool): Использовать прокси или нет
        """
        # Флаг для включения/отключения использования прокси
        self.proxy_enabled = proxy_enabled

        # Список для хранения доступных прокси
        # Формат: ["http://ip:port", "http://ip:port", ...]
        self.proxies = []

        # Счетчик для отслеживания какой прокси использовать следующим (round-robin ротация)
        self.proxy_index = 0

        # Словарь для отслеживания неудачных попыток для каждого прокси
        # Формат: {"http://ip:port": 3, ...}
        self.proxy_failures = {}

        # Максимальное количество неудач перед удалением прокси
        self.max_failures = 3

        # Если прокси включены, загружаем начальный список прокси
        if self.proxy_enabled:
            self._fetch_proxies()

    @classmethod
    def from_crawler(cls, crawler):
        """
        Factory метод вызываемый Scrapy для создания экземпляра middleware.
        Читает настройки из settings.py.

        Args:
            crawler: Объект Scrapy crawler

        Returns:
            Экземпляр ProxyRotationMiddleware
        """
        # Читаем настройку PROXY_ENABLED из settings.py (по умолчанию: True)
        proxy_enabled = crawler.settings.getbool('PROXY_ENABLED', True)

        # Создаем экземпляр middleware с настройкой
        return cls(proxy_enabled=proxy_enabled)

    def _fetch_proxies(self):
        """
        Загружает бесплатные прокси из публичных API.
        Этот метод вызывается при инициализации для заполнения пула прокси.

        Используемые источники:
        - pubproxy.com: Бесплатный прокси сервис с хорошей доступностью
        - Может быть расширен другими источниками как free-proxy-list.net, и т.д.

        Примечание: Это бесплатные прокси поэтому качество варьируется. Некоторые могут не работать.
        """
        import requests

        try:
            # Загружаем 20 прокси с pubproxy.com
            # Параметры:
            # - format=json: получаем ответ в JSON формате
            # - level=anonymous: получаем только анонимные прокси (скрывают наш IP)
            # - type=http: получаем HTTP/HTTPS прокси
            # - limit=20: получаем 20 прокси за раз
            response = requests.get(
                'http://pubproxy.com/api/proxy?format=json&level=anonymous&type=http&limit=20',
                timeout=10
            )

            # Если запрос был успешным
            if response.status_code == 200:
                data = response.json()

                # pubproxy возвращает данные в массиве 'data'
                # Каждый прокси объект имеет поля 'ip' и 'port'
                if 'data' in data:
                    for proxy in data['data']:
                        # Конструируем URL прокси в формате "http://ip:port"
                        proxy_url = f"http://{proxy['ip']}:{proxy['port']}"
                        # Добавляем в наш список прокси
                        self.proxies.append(proxy_url)
                        # Инициализируем счетчик неудач на 0
                        self.proxy_failures[proxy_url] = 0

                    print(f"[ProxyRotation] Loaded {len(self.proxies)} proxies")
                else:
                    print("[ProxyRotation] No proxies found in API response")

        except requests.exceptions.RequestException as e:
            # Если загрузка прокси не удалась, логируем ошибку но не крашимся
            # Паук будет работать без прокси
            print(f"[ProxyRotation] Failed to fetch proxies: {e}")
            print("[ProxyRotation] Spider will run without proxies")

        # Запасной вариант: Добавляем несколько резервных бесплатных прокси (могут не работать)
        # В production вы бы использовали платные прокси сервисы
        if len(self.proxies) == 0:
            print("[ProxyRotation] Using backup proxy list")
            backup_proxies = [
                "http://8.8.8.8:8080",  # Пример - замените на реально работающие прокси
                "http://1.1.1.1:8080",  # Пример - замените на реально работающие прокси
            ]
            self.proxies = backup_proxies
            for proxy in self.proxies:
                self.proxy_failures[proxy] = 0

    def _get_next_proxy(self):
        """
        Получает следующий прокси из пула используя round-robin ротацию.

        Returns:
            str: URL прокси в формате "http://ip:port" или None если нет доступных прокси
        """
        # Если у нас нет прокси, возвращаем None
        if not self.proxies:
            return None

        # Получаем прокси по текущему индексу
        proxy = self.proxies[self.proxy_index]

        # Переходим к следующему прокси для следующего запроса (круговая ротация)
        # Используем модуло (%) чтобы вернуться к 0 когда достигаем конца
        self.proxy_index = (self.proxy_index + 1) % len(self.proxies)

        return proxy

    def _remove_proxy(self, proxy):
        """
        Удаляет прокси из пула после слишком многих неудач.

        Args:
            proxy (str): URL прокси для удаления
        """
        if proxy in self.proxies:
            # Удаляем из списка прокси
            self.proxies.remove(proxy)
            # Удаляем из отслеживания неудач
            del self.proxy_failures[proxy]
            print(f"[ProxyRotation] Removed failed proxy: {proxy}")
            print(f"[ProxyRotation] Remaining proxies: {len(self.proxies)}")

            # Если мы удалили последний прокси, пытаемся загрузить еще
            if len(self.proxies) == 0:
                print("[ProxyRotation] No proxies left, trying to fetch more...")
                self._fetch_proxies()

    def process_request(self, request, spider):
        """
        Вызывается для каждого запроса перед его отправкой.
        Здесь мы добавляем прокси к запросу.

        Args:
            request: Объект Scrapy Request
            spider: Экземпляр паука

        Returns:
            None: Позволяем Scrapy продолжить обработку запроса
        """
        # Добавляем прокси только если ротация прокси включена
        if self.proxy_enabled and self.proxies:
            # Получаем следующий прокси из нашего пула
            proxy = self._get_next_proxy()

            if proxy:
                # Устанавливаем прокси для этого запроса
                # Scrapy будет использовать этот прокси для выполнения запроса
                request.meta['proxy'] = proxy

                # Логируем какой прокси мы используем (полезно для отладки)
                spider.logger.debug(f"Using proxy: {proxy} for {request.url}")

        return None

    def process_response(self, request, response, spider):
        """
        Вызывается после получения ответа.
        Проверяем был ли запрос успешным.

        Args:
            request: Объект Scrapy Request
            response: Объект Scrapy Response
            spider: Экземпляр паука

        Returns:
            Response: Объект response для продолжения обработки
        """
        # Если все в порядке, просто возвращаем ответ
        return response

    def process_exception(self, request, exception, spider):
        """
        Вызывается когда запрос вызывает исключение (например таймаут соединения).
        Здесь мы обрабатываем неудачи прокси.

        Args:
            request: Объект Scrapy Request который не удался
            exception: Исключение которое было вызвано
            spider: Экземпляр паука

        Returns:
            None: Позволяем Scrapy обработать исключение нормально
        """
        # Проверяем использовал ли этот запрос прокси
        if 'proxy' in request.meta:
            proxy = request.meta['proxy']

            # Увеличиваем счетчик неудач для этого прокси
            if proxy in self.proxy_failures:
                self.proxy_failures[proxy] += 1

                # Логируем неудачу
                spider.logger.warning(
                    f"Proxy {proxy} failed (attempt {self.proxy_failures[proxy]}/{self.max_failures}): {exception}"
                )

                # Если прокси неудачен слишком много раз, удаляем его
                if self.proxy_failures[proxy] >= self.max_failures:
                    self._remove_proxy(proxy)

        # Возвращаем None чтобы позволить Scrapy повторить или обработать исключение
        return None
