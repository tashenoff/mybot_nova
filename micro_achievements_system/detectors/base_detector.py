"""
Base Detector
Базовый класс для всех детекторов достижений
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class BaseDetector(ABC):
    """Базовый класс для детекторов достижений"""
    
    def __init__(self):
        self.detector_name = self.__class__.__name__
    
    @abstractmethod
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Проверяет выполнено ли условие для достижения
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа  
            context: Контекст для проверки (зависит от типа детектора)
            
        Returns:
            True если условие выполнено
        """
        pass
    
    def log_check(self, user_id: int, character_id: str, result: bool, details: str = ""):
        """Логирует результат проверки"""
        status = "✅" if result else "❌"
        logger.debug(
            f"{status} [{self.detector_name}] user={user_id}, char={character_id}, "
            f"result={result} {details}"
        )
