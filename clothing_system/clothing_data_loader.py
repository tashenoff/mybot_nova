"""
Модуль для загрузки данных одежды из JSON файла с автоматической перезагрузкой
Поддерживает два формата:
1. Новый: отдельные clothing.json в папках персонажей
2. Старый (legacy): общий all_clothing.json для обратной совместимости
"""
import json
import os
from typing import Dict, List, Optional

class ClothingDataLoader:
    def __init__(self):
        self.clothing_data = {}
        self.data_file = os.path.join(os.path.dirname(__file__), 'all_clothing.json')
        self.characters_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'characters')
        self._last_modified = None
        self._character_file_times = {}  # Для отслеживания изменений отдельных файлов
        self._character_file_cache = {}  # Кэш для загруженных файлов персонажей
        self.load_data()
    
    def _check_and_reload_if_needed(self):
        """Проверяет изменения файла и перезагружает данные при необходимости"""
        try:
            if os.path.exists(self.data_file):
                current_modified = os.path.getmtime(self.data_file)
                if self._last_modified is None or current_modified > self._last_modified:
                    self.load_data()
                    self._last_modified = current_modified
                    print(f"🔄 Данные одежды автоматически перезагружены из {self.data_file}")
        except Exception as e:
            print(f"Ошибка при проверке изменений файла одежды: {e}")
    
    def load_data(self):
        """Загружает данные одежды из JSON файла"""
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                self.clothing_data = json.load(f)
            self._last_modified = os.path.getmtime(self.data_file)
        except FileNotFoundError:
            print(f"Файл одежды не найден: {self.data_file}")
            self.clothing_data = {}
        except json.JSONDecodeError as e:
            print(f"Ошибка парсинга JSON: {e}")
            self.clothing_data = {}
    
    def _load_character_file(self, character_id: str) -> Optional[Dict]:
        """Загружает clothing.json из папки персонажа если он существует"""
        character_file = os.path.join(self.characters_dir, character_id, 'clothing.json')
        
        if os.path.exists(character_file):
            try:
                current_modified = os.path.getmtime(character_file)
                # Проверяем, нужно ли перезагружать
                if (character_id not in self._character_file_times or 
                    current_modified > self._character_file_times.get(character_id, 0)):
                    
                    with open(character_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    self._character_file_times[character_id] = current_modified
                    self._character_file_cache[character_id] = data  # Сохраняем в кэше
                    print(f"🔄 Загружены костюмы {character_id} из {character_file}")
                    return data
                # Если файл не изменился, возвращаем кэшированные данные
                return self._character_file_cache.get(character_id)
            except Exception as e:
                print(f"Ошибка при загрузке {character_file}: {e}")
                return None
        return None
    
    def get_character_clothing(self, character_id: str) -> List[Dict]:
        """
        Возвращает список одежды для персонажа.
        Приоритет: сначала ищет в characters/{id}/clothing.json, 
        затем в all_clothing.json (legacy)
        """
        self._check_and_reload_if_needed()
        
        # Пытаемся загрузить из отдельного файла персонажа
        character_data = self._load_character_file(character_id)
        
        # Если не нашли, берем из общего файла (legacy)
        if character_data is None:
            character_data = self.clothing_data.get(character_id, {})
        
        items = character_data.get('items', [])
        # Сортируем по sort_order, затем по id для стабильного порядка
        return sorted(items, key=lambda x: (x.get('sort_order', 999), x.get('id', '')))
    
    def get_clothing_item(self, character_id: str, clothing_id: str) -> Optional[Dict]:
        """Возвращает конкретный элемент одежды"""
        self._check_and_reload_if_needed()
        items = self.get_character_clothing(character_id)
        for item in items:
            if item['id'] == clothing_id:
                return item
        return None
    
    def get_free_clothing(self, character_id: str) -> List[Dict]:
        """Возвращает только бесплатную одежду для персонажа"""
        items = self.get_character_clothing(character_id)
        return [item for item in items if not item.get('is_premium', False)]
    
    def get_premium_clothing(self, character_id: str) -> List[Dict]:
        """Возвращает только премиум одежду для персонажа"""
        items = self.get_character_clothing(character_id)
        return [item for item in items if item.get('is_premium', False)]
    
    def is_clothing_premium(self, character_id: str, clothing_id: str) -> bool:
        """Проверяет, является ли одежда премиум"""
        item = self.get_clothing_item(character_id, clothing_id)
        if item:
            return item.get('is_premium', False)
        return False
    
    def get_clothing_price_id(self, character_id: str, clothing_id: str) -> Optional[str]:
        """Возвращает price_id для покупки одежды"""
        item = self.get_clothing_item(character_id, clothing_id)
        if item and item.get('is_premium', False):
            return item.get('price_id')
        return None
    
    def get_all_characters(self) -> List[str]:
        """Возвращает список всех персонажей с одеждой"""
        return list(self.clothing_data.keys())
    
    def reload_data(self):
        """Перезагружает данные из файла"""
        self.load_data()


# Глобальный экземпляр для использования в других модулях
clothing_loader = ClothingDataLoader()
