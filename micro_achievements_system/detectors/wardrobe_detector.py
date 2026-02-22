"""
Wardrobe Detector
Детектор для достижения "Модник" (смена одежды персонажа)
"""

from typing import Dict, Any
from .base_detector import BaseDetector


class WardrobeDetector(BaseDetector):
    """Детектор смены одежды персонажа"""
    
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Проверяет произошла ли смена одежды
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            context: Должен содержать 'wardrobe_changed' = True при смене одежды
            
        Returns:
            True если одежда была изменена
        """
        wardrobe_changed = context.get('wardrobe_changed', False)
        
        self.log_check(
            user_id, 
            character_id, 
            wardrobe_changed, 
            f"(changed={wardrobe_changed})"
        )
        
        return wardrobe_changed
