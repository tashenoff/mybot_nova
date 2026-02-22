"""
Основной менеджер системы одежды
"""
import logging
from typing import List, Dict, Optional, Any, Tuple
from .clothing_data_loader import clothing_loader
from .clothing_db_service import clothing_db_service

# Импортируем функции для работы с премиум статусом и кристаллами
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from database import is_premium_user, get_crystal_balance, update_crystal_balance
from data_loader import load_pricing

logger = logging.getLogger(__name__)

class ClothingManager:
    """Основной менеджер системы одежды"""
    
    def __init__(self):
        self.data_loader = clothing_loader
        self.db_service = clothing_db_service
    
    async def initialize(self):
        """Инициализация системы одежды"""
        await self.db_service.initialize_clothing_tables()
        logger.info("Система одежды инициализирована")
    
    async def get_character_clothing_for_user(self, user_id: int, character_id: str) -> Dict[str, Any]:
        """
        Получает одежду персонажа для конкретного пользователя с учетом доступности
        """
        # Получаем все элементы одежды для персонажа
        all_clothing = self.data_loader.get_character_clothing(character_id)
        
        if not all_clothing:
            return {
                "character_id": character_id,
                "items": [],
                "current_selection": None,
                "user_has_premium": False
            }
        
        # Проверяем премиум статус пользователя
        user_is_premium = await is_premium_user(user_id)
        
        # Получаем список купленной одежды
        purchased_clothing = await self.db_service.get_user_purchased_clothing(user_id, character_id)
        purchased_set = set(purchased_clothing)
        
        # Фильтруем одежду по доступности
        available_items = []
        for item in all_clothing:
            item_copy = item.copy()
            clothing_id = item.get('id')
            is_purchased = clothing_id in purchased_set
            item_copy['is_purchased'] = is_purchased
            
            if not item.get('is_premium', False):
                # Бесплатная одежда доступна всем
                item_copy['is_available'] = True
            elif user_is_premium:
                # Премиум одежда доступна премиум пользователям
                item_copy['is_available'] = True
            elif is_purchased:
                # ✅ ИСПРАВЛЕНИЕ: Купленная одежда доступна даже без премиума!
                item_copy['is_available'] = True
                logger.info(f"✅ Одежда {clothing_id} доступна для пользователя {user_id} (куплена)")
            else:
                # Показываем премиум одежду, но помечаем как недоступную
                item_copy['is_available'] = False
            
            available_items.append(item_copy)
        
        # Получаем текущий выбор пользователя
        current_selection = await self.db_service.get_user_clothing_selection(user_id, character_id)
        
        return {
            "character_id": character_id,
            "items": available_items,
            "current_selection": current_selection,
            "user_has_premium": user_is_premium
        }
    
    async def set_user_clothing_selection(self, user_id: int, character_id: str, clothing_id: str) -> Tuple[bool, str]:
        """
        Устанавливает выбор одежды пользователя
        Возвращает (успех, сообщение)
        """
        # Проверяем, существует ли такая одежда
        clothing_item = self.data_loader.get_clothing_item(character_id, clothing_id)
        if not clothing_item:
            return False, "Одежда не найдена"
        
        # Проверяем доступность одежды
        if clothing_item.get('is_premium', False):
            user_is_premium = await is_premium_user(user_id)
            is_purchased = await self.db_service.is_clothing_purchased(user_id, character_id, clothing_id)
            
            # ✅ ИСПРАВЛЕНИЕ: Одежда доступна, если есть премиум ИЛИ она куплена
            if not user_is_premium and not is_purchased:
                return False, "Нужен премиум или покупка для выбора этой одежды"
        
        # Сохраняем выбор в БД
        success = await self.db_service.set_user_clothing_selection(user_id, character_id, clothing_id)
        
        if success:
            return True, "Одежда успешно выбрана"
        else:
            return False, "Ошибка при сохранении выбора"
    
    async def clear_user_clothing_selection(self, user_id: int, character_id: str) -> Tuple[bool, str]:
        """Очищает выбор одежды пользователя"""
        success = await self.db_service.clear_user_clothing_selection(user_id, character_id)
        
        if success:
            return True, "Выбор одежды сброшен"
        else:
            return False, "Ошибка при сбросе выбора"
    
    async def get_current_clothing_for_character(self, user_id: int, character_id: str, time_of_day: str = "day") -> Optional[Dict[str, Any]]:
        """
        Получает текущую одежду персонажа с учетом логики:
        1. Если пользователь выбрал одежду - используем ее
        2. Иначе возвращаем None для использования дефолтной одежды персонажа
        """
        # Проверяем пользовательский выбор
        user_selection = await self.db_service.get_user_clothing_selection(user_id, character_id)
        
        if user_selection:
            # Пользователь выбрал одежду - используем ее
            clothing_item = self.data_loader.get_clothing_item(character_id, user_selection)
            if clothing_item:
                logger.info(f"👕 [CLOTHING_MANAGER] Найдена пользовательская одежда {user_selection} для {character_id}")
                return clothing_item
        
        # Пользователь НЕ выбрал одежду - возвращаем None для использования дефолтной одежды
        logger.info(f"👕 [CLOTHING_MANAGER] Пользователь не выбрал одежду для {character_id}, используем дефолтную")
        return None
    
    async def get_clothing_prompt_keywords(self, user_id: int, character_id: str, time_of_day: str = "day") -> List[str]:
        """
        Получает ключевые слова одежды для добавления в промпт генерации изображений
        Использует новую структуру одежды с clothing_type, clothing_color, accessories, hair_color
        """
        current_clothing = await self.get_current_clothing_for_character(user_id, character_id, time_of_day)
        
        if not current_clothing:
            return []
        
        # Формируем ключевые слова как в системе clothing_by_time
        keywords = []
        
        clothing_type = current_clothing.get('clothing_type', '')
        clothing_color = current_clothing.get('clothing_color', '')
        accessories = current_clothing.get('accessories', [])
        # hair_color убран - цвет волос должен управляться через базовый персонаж, а не одежду
        
        # Добавляем тип одежды с цветом
        if clothing_type:
            if clothing_color:
                keywords.append(f"{clothing_color} {clothing_type}")
            else:
                keywords.append(clothing_type)
        elif clothing_color:
            keywords.append(clothing_color)
        
        # Добавляем аксессуары
        if accessories:
            keywords.extend(accessories)
        
        # Если новых полей нет, используем старые prompt_keywords как fallback
        if not keywords and current_clothing.get('prompt_keywords'):
            keywords = current_clothing['prompt_keywords']
        
        logger.info(f"👕 [CLOTHING_MANAGER] Сформированы ключевые слова для {character_id}: {keywords}")
        return keywords
    
    async def purchase_premium_clothing(self, user_id: int, character_id: str, clothing_id: str) -> Tuple[bool, str]:
        """
        Покупка премиум одежды за кристаллы
        """
        # Проверяем, что одежда премиум
        clothing_item = self.data_loader.get_clothing_item(character_id, clothing_id)
        if not clothing_item or not clothing_item.get('is_premium', False):
            return False, "Одежда не является премиум"
        
        # Проверяем, не куплена ли уже
        is_purchased = await self.db_service.is_clothing_purchased(user_id, character_id, clothing_id)
        if is_purchased:
            return False, "Вы уже купили эту одежду"
        
        # Получаем цену
        price_id = clothing_item.get('price_id')
        if not price_id:
            return False, "Цена не определена"
        
        # Загружаем прайсинг
        pricing_config = load_pricing()
        price_info = pricing_config.get(price_id)
        if not price_info:
            return False, "Информация о цене не найдена"
        
        price_crystals = price_info.get('price_crystals', 0)
        
        # Проверяем баланс кристаллов
        user_balance = await get_crystal_balance(user_id)
        if user_balance < price_crystals:
            return False, f"Недостаточно кристаллов. Нужно: {price_crystals}, у вас: {user_balance}"
        
        # Списываем кристаллы
        new_balance = await update_crystal_balance(user_id, -price_crystals)
        
        # ✅ ИСПРАВЛЕНИЕ: Сохраняем покупку в БД
        purchase_saved = await self.db_service.add_purchased_clothing(user_id, character_id, clothing_id, price_crystals)
        
        if not purchase_saved:
            # Возвращаем кристаллы при ошибке сохранения покупки
            await update_crystal_balance(user_id, price_crystals)
            return False, "Ошибка при сохранении покупки"
        
        logger.info(f"✅ Пользователь {user_id} купил одежду {clothing_id} для {character_id} за {price_crystals} кристаллов")
        return True, f"Одежда куплена за {price_crystals} кристаллов. Остаток: {new_balance}. Активируйте в списке."

    async def get_user_clothing_stats(self, user_id: int) -> Dict[str, Any]:
        """Получает статистику одежды пользователя"""
        all_selections = await self.db_service.get_all_user_clothing_selections(user_id)

        stats = {
            "total_selections": len(all_selections),
            "characters_with_clothing": list(all_selections.keys()),
            "selections": all_selections
        }

        return stats

    def reload_clothing_data(self):
        """Перезагружает данные одежды из файла"""
        self.data_loader.reload_data()
        logger.info("Данные одежды перезагружены")


# Глобальный экземпляр менеджера одежды
clothing_manager = ClothingManager()
