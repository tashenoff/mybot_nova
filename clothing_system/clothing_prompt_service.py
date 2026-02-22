"""
Сервис для интеграции системы одежды с генерацией изображений
"""
import logging
from typing import List, Optional, Dict, Any
from .clothing_manager import clothing_manager

logger = logging.getLogger(__name__)

class ClothingPromptService:
    """Сервис для получения ключевых слов одежды для промптов генерации изображений"""
    
    def __init__(self):
        self.manager = clothing_manager
    
    async def get_clothing_keywords_for_prompt(
        self, 
        user_id: int, 
        character_id: str, 
        time_of_day: str = "day"
    ) -> List[str]:
        """
        Получает ключевые слова одежды для добавления в промпт генерации изображений
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            time_of_day: Время суток (day/night/morning) для дефолтной логики
            
        Returns:
            Список ключевых слов одежды на английском языке
        """
        try:
            keywords = await self.manager.get_clothing_prompt_keywords(user_id, character_id, time_of_day)
            
            if keywords:
                logger.info(f"👕 [CLOTHING] Добавлены ключевые слова одежды для {character_id}: {keywords}")
            else:
                logger.debug(f"👕 [CLOTHING] Нет специальной одежды для {character_id}, используется дефолтная")
            
            return keywords
            
        except Exception as e:
            logger.error(f"👕 [CLOTHING] Ошибка при получении ключевых слов одежды: {e}")
            return []
    
    async def add_clothing_to_prompt(
        self, 
        base_prompt: str, 
        user_id: int, 
        character_id: str, 
        time_of_day: str = "day"
    ) -> str:
        """
        Добавляет ключевые слова одежды к базовому промпту
        
        Args:
            base_prompt: Базовый промпт для генерации
            user_id: ID пользователя
            character_id: ID персонажа
            time_of_day: Время суток
            
        Returns:
            Промпт с добавленными ключевыми словами одежды
        """
        try:
            clothing_keywords = await self.get_clothing_keywords_for_prompt(user_id, character_id, time_of_day)
            
            if not clothing_keywords:
                return base_prompt
            
            # Объединяем ключевые слова в строку
            clothing_prompt = ", ".join(clothing_keywords)
            
            # Добавляем одежду в конец промпта
            if base_prompt.strip():
                enhanced_prompt = f"{base_prompt}, {clothing_prompt}"
            else:
                enhanced_prompt = clothing_prompt
            
            logger.info(f"👕 [CLOTHING] Промпт дополнен одеждой: '{clothing_prompt}'")
            return enhanced_prompt
            
        except Exception as e:
            logger.error(f"👕 [CLOTHING] Ошибка при добавлении одежды в промпт: {e}")
            return base_prompt
    
    async def get_current_clothing_info(
        self, 
        user_id: int, 
        character_id: str, 
        time_of_day: str = "day"
    ) -> Optional[Dict[str, Any]]:
        """
        Получает информацию о текущей одежде персонажа для отображения в консоли
        
        Returns:
            Словарь с информацией об одежде или None
        """
        try:
            clothing_item = await self.manager.get_current_clothing_for_character(user_id, character_id, time_of_day)
            return clothing_item
            
        except Exception as e:
            logger.error(f"👕 [CLOTHING] Ошибка при получении информации об одежде: {e}")
            return None


# Глобальный экземпляр сервиса
clothing_prompt_service = ClothingPromptService()
