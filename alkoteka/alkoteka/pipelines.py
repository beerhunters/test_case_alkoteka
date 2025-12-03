# полезно для обработки разных типов items с единым интерфейсом
from itemadapter import ItemAdapter


class AlkotekaPipeline:
    def process_item(self, item, spider):
        return item
