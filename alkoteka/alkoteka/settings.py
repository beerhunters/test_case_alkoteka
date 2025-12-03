BOT_NAME = "alkoteka"

SPIDER_MODULES = ["alkoteka.spiders"]
NEWSPIDER_MODULE = "alkoteka.spiders"

ADDONS = {}


# Используем реалистичный user agent браузера чтобы избежать блокировки
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Установлено False для скрейпинга так как сайт может блокировать скрейперы в robots.txt
ROBOTSTXT_OBEY = False

# Низкие значения для вежливости и чтобы не перегружать сервер
CONCURRENT_REQUESTS = 8  # Количество одновременных запросов
CONCURRENT_REQUESTS_PER_DOMAIN = 4  # Запросов на домен
DOWNLOAD_DELAY = 1  # Задержка между запросами в секундах

# Cookies позволяют сайту помнить наш выбранный регион
COOKIES_ENABLED = True

# Отключить Telnet Console (включена по умолчанию)
#TELNETCONSOLE_ENABLED = False

# Эти заголовки делают запросы похожими на запросы из настоящего браузера
DEFAULT_REQUEST_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",  # Предпочтение русского языка
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# Включить или отключить spider middlewares
# См. https://docs.scrapy.org/en/latest/topics/spider-middleware.html
#SPIDER_MIDDLEWARES = {
#    "alkoteka.middlewares.AlkotekaSpiderMiddleware": 543,
#}

# Включить или отключить downloader middlewares
# См. https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
# Меньший номер приоритета = выше приоритет (выполняется первым)
DOWNLOADER_MIDDLEWARES = {
    # Включаем наш кастомный middleware ротации прокси
    # Приоритет 100 гарантирует что он выполнится рано в цепочке middleware
    "alkoteka.middlewares.ProxyRotationMiddleware": 100,

    # Оставляем стандартные middlewares (у них более высокие номера приоритета)
    # HttpProxyMiddleware находится на 750 по умолчанию
}

# Включить или отключить расширения
# См. https://docs.scrapy.org/en/latest/topics/extensions.html
#EXTENSIONS = {
#    "scrapy.extensions.telnet.TelnetConsole": None,
#}

# Настройка item pipelines
# См. https://docs.scrapy.org/en/latest/topics/item-pipeline.html
#ITEM_PIPELINES = {
#    "alkoteka.pipelines.AlkotekaPipeline": 300,
#}

# Включить и настроить расширение AutoThrottle (отключено по умолчанию)
# См. https://docs.scrapy.org/en/latest/topics/autothrottle.html
#AUTOTHROTTLE_ENABLED = True
# Начальная задержка загрузки
#AUTOTHROTTLE_START_DELAY = 5
# Максимальная задержка загрузки которая устанавливается при высоких задержках
#AUTOTHROTTLE_MAX_DELAY = 60
# Среднее количество запросов которое Scrapy должен отправлять параллельно
# на каждый удаленный сервер
#AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0
# Включить показ статистики троттлинга для каждого полученного ответа:
#AUTOTHROTTLE_DEBUG = False

# Включить и настроить HTTP кеширование (отключено по умолчанию)
# См. https://docs.scrapy.org/en/latest/topics/downloader-middleware.html#httpcache-middleware-settings
#HTTPCACHE_ENABLED = True
#HTTPCACHE_EXPIRATION_SECS = 0
#HTTPCACHE_DIR = "httpcache"
#HTTPCACHE_IGNORE_HTTP_CODES = []
#HTTPCACHE_STORAGE = "scrapy.extensions.httpcache.FilesystemCacheStorage"

# Устанавливаем настройки чье значение по умолчанию устарело
FEED_EXPORT_ENCODING = "utf-8"

# ==============================================================================
# КАСТОМНЫЕ НАСТРОЙКИ ДЛЯ ALKOTEKA SCRAPER
# ==============================================================================

# -------------------- Конфигурация региона --------------------
# Они обеспечивают что все цены, наличие и данные для региона Краснодар
REGION_COOKIES = {
    # Подтверждение возраста - требуется для сайта с алкоголем (18+)
    'alkoteka_age_confirm': 'true',

    # Согласие на cookies - подтверждаем что принимаем cookies
    'alkoteka_cookies': 'true',

    # Выбор города/локации - САМЫЙ ВАЖНЫЙ COOKIE
    # Этот JSON содержит информацию о городе Краснодар:
    # - UUID: уникальный идентификатор для Краснодара
    # - Name: "Краснодар" (название города на русском)
    # - Slug: "krasnodar" (URL-дружественный идентификатор)
    # - Coordinates: долгота и широта для геолокации
    'alkoteka_locality': '%7B%22uuid%22%3A%224a70f9e0-46ae-11e7-83ff-00155d026416%22%2C%22name%22%3A%22%D0%9A%D1%80%D0%B0%D1%81%D0%BD%D0%BE%D0%B4%D0%B0%D1%80%22%2C%22slug%22%3A%22krasnodar%22%2C%22longitude%22%3A%2238.975996%22%2C%22latitude%22%3A%2245.040216%22%2C%22accented%22%3Atrue%7D',

    # Подтверждение геолокации - пользователь подтвердил местоположение
    'alkoteka_geo': 'true',

    # Примечание: XSRF-TOKEN и sid (ID сессии) не включены так как они:
    # - Меняются часто (специфичны для сессии)
    # - Генерируются автоматически сервером
    # - Не требуются для базового выбора региона
}

# Scrapy автоматически будет включать эти cookies в каждый запрос
DEFAULT_REQUEST_COOKIES = REGION_COOKIES


# -------------------- Конфигурация прокси --------------------
# Включить или отключить ротацию прокси
PROXY_ENABLED = True

# Примечание: Бесплатные прокси с pubproxy.com загружаются автоматически middleware
# Для использования своего списка прокси, измените ProxyRotationMiddleware._fetch_proxies()


# -------------------- Настройки повтора и таймаута --------------------
# Повторять неудачные запросы
RETRY_ENABLED = True
RETRY_TIMES = 3  # Количество попыток повтора неудачных запросов

# Настройки таймаута (в секундах)
DOWNLOAD_TIMEOUT = 30  # Сколько ждать ответа перед таймаутом


# -------------------- Настройки вывода --------------------
# Настройки формата вывода JSON
FEED_FORMAT = 'json'  # Формат вывода
FEED_EXPORT_INDENT = 2  # Красивый вывод JSON с отступом в 2 пробела

# Убедиться что все значения полей экспортируются (даже если пустые)
FEED_EXPORT_FIELDS = [
    'timestamp',
    'RPC',
    'url',
    'title',
    'marketing_tags',
    'brand',
    'section',
    'price_data',
    'stock',
    'assets',
    'metadata',
    'variants',
]


# -------------------- Конфигурация логирования --------------------
# Уровень логов: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL = 'INFO'  # Установите DEBUG для более детальных логов во время разработки

# Формат логов - включает временную метку и уровень лога
LOG_FORMAT = '%(asctime)s [%(name)s] %(levelname)s: %(message)s'
LOG_DATEFORMAT = '%Y-%m-%d %H:%M:%S'


# -------------------- Дополнительные настройки --------------------
# Обработка редиректов
REDIRECT_ENABLED = True  # Следовать редиректам
REDIRECT_MAX_TIMES = 5   # Максимальное количество редиректов для следования

# Сжатие
COMPRESSION_ENABLED = True  # Включить gzip сжатие для ответов

# Использование памяти
# Ограничить использование памяти для больших задач скрейпинга
# MEMUSAGE_ENABLED = True
# MEMUSAGE_LIMIT_MB = 512  # Остановить паука если память превышает 512MB

# ==============================================================================
# КОНЕЦ КАСТОМНЫХ НАСТРОЕК
# ==============================================================================
