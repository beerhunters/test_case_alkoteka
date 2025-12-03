import scrapy
import time
import re
from urllib.parse import urljoin, urlencode
from pathlib import Path
from alkoteka.items import ProductItem


class AlkotekaSpider(scrapy.Spider):
    """
    Паук для сбора каталога товаров alkoteka.com через API.

    Этот паук:
    1. Читает категории из файла urls.txt
    2. Делает запросы к API для получения списков товаров
    3. Автоматически обрабатывает пагинацию API
    4. Извлекает детальную информацию о товарах из product API
    5. Выводит данные в JSON формате согласно схеме
    """

    # Имя паука - используется при запуске: scrapy crawl alkoteka
    name = 'alkoteka'

    # Разрешенные домены - паук не будет выходить за пределы этих доменов
    allowed_domains = ['alkoteka.com']

    # Настройки специфичные для этого паука
    custom_settings = {
        # Формат выходного файла (JSON)
        'FEED_FORMAT': 'json',

        # Обеспечиваем UTF-8 кодировку для русского текста
        'FEED_EXPORT_ENCODING': 'utf-8',

        # Красивый вывод JSON для читабельности
        'FEED_EXPORT_INDENT': 2,
    }

    # Базовый URL API
    API_BASE = 'https://alkoteka.com/web-api/v1'

    # UUID города для Краснодара (из cookies)
    CITY_UUID = '4a70f9e0-46ae-11e7-83ff-00155d026416'

    def start_requests(self):
        """
        Генерирует начальные API запросы из URLs указанных в файле urls.txt.

        Этот метод:
        1. Открывает urls.txt из корня проекта
        2. Извлекает slugs категорий из URLs
        3. Создает API запросы для каждой категории
        4. Применяет параметр city_uuid для Краснодара

        Yields:
            scrapy.Request: Объекты API запросов для каждой категории
        """
        # Путь к файлу с URLs категорий
        # Файл должен быть в корне проекта (3 уровня вверх от этого файла)
        # Структура проекта: project_root/alkoteka/alkoteka/spiders/alkoteka_spider.py
        # urls.txt находится в: project_root/../urls.txt
        urls_file = Path(__file__).parent.parent.parent.parent / 'urls.txt'

        try:
            # Открываем и читаем файл с URLs
            with open(urls_file, 'r', encoding='utf-8') as f:
                # Читаем все строки и убираем пробелы
                urls = [line.strip() for line in f.readlines()]

                # Отфильтровываем пустые строки и комментарии (строки начинающиеся с #)
                urls = [url for url in urls if url and not url.startswith('#')]

                self.logger.info(f"Loaded {len(urls)} URLs from {urls_file}")

                # Обрабатываем каждый URL для извлечения slug категории
                for url in urls:
                    # Извлекаем slug категории из URL
                    # Пример URL: https://alkoteka.com/catalog/slaboalkogolnye-napitki-2
                    # Нужно получить: slaboalkogolnye-napitki-2
                    if '/catalog/' in url:
                        # Разделяем по /catalog/ и берем часть после него
                        category_slug = url.split('/catalog/')[-1]
                        # Убираем слэши в конце
                        category_slug = category_slug.rstrip('/')

                        # Строим URL API для этой категории
                        # Формат API: /web-api/v1/product?city_uuid=...&page=1&per_page=20&root_category_slug=...
                        api_url = f"{self.API_BASE}/product"

                        # Параметры API
                        params = {
                            'city_uuid': self.CITY_UUID,  # UUID города Краснодар
                            'page': 1,  # Начинаем с первой страницы
                            'per_page': 20,  # 20 товаров на странице (минимум API - 4)
                            'root_category_slug': category_slug
                        }

                        # Собираем полный URL с параметрами
                        full_url = f"{api_url}?{urlencode(params)}"

                        self.logger.info(f"Requesting category: {category_slug}")

                        # Создаем API запрос
                        yield scrapy.Request(
                            url=full_url,
                            callback=self.parse_api_products,  # Используем парсер API
                            errback=self.handle_error,  # Обрабатываем ошибки
                            meta={
                                'category_slug': category_slug,  # Запоминаем категорию для следующих страниц
                                'page': 1  # Запоминаем номер текущей страницы
                            }
                        )

        except FileNotFoundError:
            # Если urls.txt не существует, логируем ошибку и останавливаемся
            self.logger.error(f"URLs file not found: {urls_file}")
            self.logger.error("Please create urls.txt with category URLs")

    def parse_api_products(self, response):
        """
        Парсит ответ API содержащий список товаров.

        Этот метод:
        1. Парсит JSON ответ от API списка товаров
        2. Извлекает slug каждого товара
        3. Создает запросы к API детальной информации товара
        4. Обрабатывает пагинацию если есть еще страницы

        Args:
            response: Объект Scrapy Response с JSON данными

        Yields:
            scrapy.Request: Запросы к API деталей товара или следующей страницы
        """
        # Логируем какой API endpoint мы парсим
        self.logger.info(f"Parsing API response: {response.url}")

        try:
            # Парсим JSON ответ
            data = response.json()

            # Проверяем успешен ли запрос
            if not data.get('success'):
                self.logger.error(f"API returned error: {data.get('error')}")
                return

            # Получаем товары из ключа 'results'
            products = data.get('results', [])
            self.logger.info(f"Found {len(products)} products in response")

            # Обрабатываем каждый товар
            for product in products:
                # Извлекаем slug товара (используется в URL деталей товара)
                product_slug = product.get('slug')

                if not product_slug:
                    self.logger.warning(f"Product without slug: {product.get('name')}")
                    continue

                # Строим URL API для деталей товара
                # Формат API: /web-api/v1/product/{slug}?city_uuid=...
                detail_url = f"{self.API_BASE}/product/{product_slug}"

                # Добавляем параметр city_uuid
                full_url = f"{detail_url}?city_uuid={self.CITY_UUID}"

                # Создаем запрос для получения деталей товара
                yield scrapy.Request(
                    url=full_url,
                    callback=self.parse_product_api,  # Используем парсер деталей товара
                    errback=self.handle_error,
                    meta={
                        'product_slug': product_slug,
                        'product_url': product.get('product_url', '')  # Сохраняем URL веб-страницы
                    }
                )

            # Обрабатываем пагинацию - проверяем есть ли еще страницы
            meta = data.get('meta', {})
            has_more_pages = meta.get('has_more_pages', False)
            current_page = meta.get('current_page', 1)
            total_pages = meta.get('total', 0) // meta.get('per_page', 20) + 1

            self.logger.info(f"Pagination: page {current_page}, has_more: {has_more_pages}")

            # Если есть еще страницы, создаем запрос для следующей страницы
            if has_more_pages:
                # Получаем slug категории из meta
                category_slug = response.meta.get('category_slug')
                next_page = current_page + 1

                # Строим URL следующей страницы
                api_url = f"{self.API_BASE}/product"
                params = {
                    'city_uuid': self.CITY_UUID,
                    'page': next_page,
                    'per_page': 20,
                    'root_category_slug': category_slug
                }

                next_url = f"{api_url}?{urlencode(params)}"

                self.logger.info(f"Following pagination to page {next_page}")

                # Создаем запрос для следующей страницы
                yield scrapy.Request(
                    url=next_url,
                    callback=self.parse_api_products,  # Используем тот же парсер
                    errback=self.handle_error,
                    meta={
                        'category_slug': category_slug,
                        'page': next_page
                    }
                )

        except Exception as e:
            self.logger.error(f"Error parsing API response: {e}")
            self.logger.error(f"Response text: {response.text[:500]}")

    def parse_product_api(self, response):
        """
        Парсит ответ API содержащий детали товара.

        Это основной метод извлечения который собирает все требуемые поля
        из API деталей товара согласно спецификации задания.

        Args:
            response: Объект Scrapy Response с JSON данными товара

        Yields:
            ProductItem: Item со всеми извлеченными данными товара
        """
        self.logger.info(f"Parsing product API: {response.url}")

        try:
            # Парсим JSON ответ
            data = response.json()

            # Проверяем успешен ли запрос
            if not data.get('success'):
                self.logger.error(f"API returned error: {data.get('error')}")
                return

            # Получаем данные товара из ключа 'results'
            product = data.get('results', {})

            if not product:
                self.logger.error("No product data in response")
                return

            # Создаем новый ProductItem для хранения извлеченных данных
            item = ProductItem()

            # ==================== Основная информация ====================

            # Timestamp: Текущее время в формате Unix timestamp
            item['timestamp'] = int(time.time())

            # URL: URL страницы товара (с веб-сайта, не API)
            # Получаем из meta ответа или конструируем из slug
            product_url = response.meta.get('product_url', '')
            if not product_url:
                # Конструируем URL из slug
                slug = product.get('slug', '')
                category_slug = product.get('category', {}).get('slug', '')
                if slug and category_slug:
                    product_url = f"https://alkoteka.com/product/{category_slug}/{slug}"

            item['url'] = product_url

            # RPC: Уникальный код товара (vendor_code в API)
            vendor_code = product.get('vendor_code', '')
            item['RPC'] = str(vendor_code) if vendor_code else ""

            # Title: Название товара
            title = product.get('name', '')
            item['title'] = self._clean_text(title)

            # Brand: Извлекаем из description_blocks
            brand = ""
            description_blocks = product.get('description_blocks', [])
            for block in description_blocks:
                if block.get('code') == 'brend':
                    # Бренд находится в массиве values
                    values = block.get('values', [])
                    if values:
                        brand = values[0].get('name', '')
                    break
            item['brand'] = brand

            # Извлекаем маркетинговые теги из action_labels в product или filter_labels
            marketing_tags = []
            # Проверяем filter_labels на наличие "Скидка" и других тегов
            filter_labels = product.get('filter_labels', [])
            for label in filter_labels:
                label_title = label.get('title', '')
                # Добавляем значимые метки (пропускаем объем, категорию и т.д.)
                if label_title and label_title not in ['Пиво', 'Вино', 'Водка']:
                    # Проверяем является ли это промо меткой
                    if any(word in label_title.lower() for word in ['скидка', 'акция', 'новинка', 'хит']):
                        marketing_tags.append(label_title)

            item['marketing_tags'] = marketing_tags

            # Иерархия категорий (хлебные крошки)
            # Получаем из category.parent и category
            sections = []
            category = product.get('category', {})
            parent = category.get('parent', {})

            if parent.get('name'):
                sections.append(parent.get('name'))
            if category.get('name'):
                sections.append(category.get('name'))

            item['section'] = sections

            # ==================== Информация о цене ====================

            # Извлекаем текущую цену (со скидкой если применимо)
            current_price = float(product.get('price', 0))

            # Извлекаем оригинальную цену (до скидки)
            prev_price = product.get('prev_price')
            original_price = float(prev_price) if prev_price else current_price

            # Рассчитываем процент скидки если есть разница в цене
            sale_tag = ""
            if original_price > current_price and current_price > 0:
                # Рассчитываем процент скидки: (оригинальная - текущая) / оригинальная * 100
                discount_percent = round(((original_price - current_price) / original_price) * 100)
                sale_tag = f"Скидка {discount_percent}%"

            # Заполняем словарь price_data
            item['price_data'] = {
                'current': current_price,
                'original': original_price,
                'sale_tag': sale_tag
            }

            # ==================== Информация о наличии ====================

            # Проверяем доступен ли товар
            in_stock = product.get('available', False)

            # Получаем общее количество по всем магазинам
            quantity_total = product.get('quantity_total', 0)

            # Заполняем словарь stock
            item['stock'] = {
                'in_stock': in_stock,
                'count': quantity_total
            }

            # ==================== Медиа ресурсы ====================

            # Главное изображение товара
            main_image = product.get('image_url', '')

            # Галерея изображений: только одно изображение доступно в API
            gallery_images = [main_image] if main_image else []

            # 360-градусный обзор: недоступно в API
            view_360 = []

            # Видео: недоступно в API
            videos = []

            # Заполняем словарь assets
            item['assets'] = {
                'main_image': main_image,
                'set_images': gallery_images,
                'view360': view_360,
                'video': videos
            }

            # ==================== Метаданные и характеристики ====================

            # Описание товара
            description = ""
            text_blocks = product.get('text_blocks', [])
            for block in text_blocks:
                if block.get('title') == 'Описание':
                    description = block.get('content', '')
                    break

            # Инициализируем словарь metadata с описанием как первым элементом
            metadata = {
                '__description': description
            }

            # Извлекаем характеристики товара из description_blocks
            description_blocks = product.get('description_blocks', [])
            for block in description_blocks:
                block_title = block.get('title', '')
                block_code = block.get('code', '')

                # Пропускаем бренд так как он у нас уже есть
                if block_code == 'brend':
                    continue

                # Обрабатываем разные типы блоков
                block_type = block.get('type')

                if block_type == 'select':
                    # Тип select - получаем значение из массива values
                    values = block.get('values', [])
                    if values:
                        value = values[0].get('name', '')
                        if value:
                            metadata[block_title] = value

                elif block_type == 'range':
                    # Тип range - получаем min/max значение
                    min_val = block.get('min')
                    max_val = block.get('max')
                    unit = block.get('unit', '')

                    if min_val is not None:
                        if min_val == max_val:
                            # Одно значение
                            metadata[block_title] = f"{min_val}{unit}".strip()
                        else:
                            # Диапазон
                            metadata[block_title] = f"{min_val}-{max_val}{unit}".strip()

            # Добавляем артикул в метаданные
            if vendor_code:
                metadata['Артикул'] = str(vendor_code)

            # Добавляем страну если доступна
            country_name = product.get('country_name', '')
            if country_name:
                metadata['Страна'] = country_name

            item['metadata'] = metadata

            # ==================== Варианты ====================

            # Считаем варианты на основе description_blocks
            # Считаем только варианты объема/массы (obem), не размеры
            variant_count = 0

            # Проверяем есть ли варианты объема в filter_labels
            # Примечание: Это упрощенная версия - реальный подсчет вариантов требует
            # проверки множественных товаров с одинаковым названием но разными объемами
            # На данный момент устанавливаем 1 (единственный вариант)
            variant_count = 1

            item['variants'] = variant_count

            # ==================== Пост-обработка ====================

            # Если объем не в названии, но есть в характеристиках, добавляем его
            title_lower = item['title'].lower()

            # Проверяем наличие объема в metadata
            volume_in_meta = metadata.get('Объем', '')
            if volume_in_meta and volume_in_meta.lower() not in title_lower:
                item['title'] = f"{item['title']}, {volume_in_meta}"

            # Финальная валидация: Убеждаемся что все обязательные поля присутствуют
            # Заменяем None значения на соответствующие значения по умолчанию
            if not item['RPC']:
                item['RPC'] = ""
            if not item['title']:
                item['title'] = ""
            if not item['brand']:
                item['brand'] = ""

            # Логируем успешное извлечение
            self.logger.info(f"Successfully extracted product: {item['title']} (RPC: {item['RPC']})")

            # Возвращаем item (Scrapy сам обработает вывод в JSON)
            yield item

        except Exception as e:
            self.logger.error(f"Error parsing product API: {e}")
            self.logger.error(f"Response text: {response.text[:500]}")

    def handle_error(self, failure):
        """
        Обрабатывает ошибки, которые возникают во время скрейпинга.

        Args:
            failure: Объект Twisted Failure содержащий информацию об ошибке
        """
        # Логируем ошибку с URL если доступен
        self.logger.error(f"Request failed: {failure.request.url}")
        self.logger.error(f"Error: {failure.value}")

    # ==================== Вспомогательные методы ====================

    def _clean_text(self, text):
        """
        Очищает извлеченный текст убирая лишние пробелы и спецсимволы.

        Args:
            text (str): Исходный текст для очистки

        Returns:
            str: Очищенный текст
        """
        if not text:
            return ""

        # Убираем лишние пробелы (пробелы, табы, переносы строк)
        text = ' '.join(text.split())

        # Убираем пробелы в начале и конце
        text = text.strip()

        return text
