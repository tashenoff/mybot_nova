"""
Gift Detector
Детектор для достижения "Первый подарок"
"""

from typing import Dict, Any
from .base_detector import BaseDetector


class GiftDetector(BaseDetector):
    """Детектор первого подарка персонажу"""
    
    def __init__(self):
        super().__init__()
    
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Проверяет был ли это первый подарок персонажу
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            context: Контекст с gift_id
            
        Returns:
            True всегда (вызывается только при успешной покупке)
        """
        gift_id = context.get('gift_id', 'unknown')
        
        # Детектор вызывается только когда подарок успешно куплен
        # Достижение даётся за ПЕРВЫЙ подарок, проверка дубликатов в manager
        result = True
        
        self.log_check(
            user_id, 
            character_id, 
            result, 
            f"(gift_id={gift_id})"
        )
        
        return result
