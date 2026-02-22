"""
Базовый класс для всех анализаторов lewdness.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class LewdnessAnalyzer(ABC):
    """
    Базовый класс для анализаторов уровня пошлости.
    Определяет общий интерфейс для всех типов анализаторов.
    """
    
    def __init__(self, config: Dict[str, Any], weights: Dict[str, Any]):
        """
        Инициализация анализатора.
        
        Args:
            config: Конфигурация анализатора
            weights: Веса для расчетов
        """
        self.config = config
        self.weights = weights
        self.enabled = config.get('enabled', True)
        
    @abstractmethod
    async def analyze(self, context: Dict[str, Any]) -> float:
        """
        Анализирует контекст и возвращает значение lewdness факторов.
        
        Args:
            context: Словарь с контекстной информацией:
                - user_message: str - сообщение пользователя
                - user_id: int - ID пользователя
                - character_id: str - ID персонажа
                - scene_id: str - ID сцены
                - session_data: dict - данные текущей сессии
                - history_data: dict - исторические данные
                
        Returns:
            float: Значение от 0.0 до 100.0
        """
        pass
    
    def is_enabled(self) -> bool:
        """Проверяет, включен ли анализатор."""
        return self.enabled
    
    def get_name(self) -> str:
        """Возвращает название анализатора."""
        return self.__class__.__name__
    
    def log_analysis(self, context: Dict[str, Any], result: float, details: Optional[Dict] = None):
        """
        Логирует результат анализа.
        
        Args:
            context: Контекст анализа
            result: Результат анализа
            details: Дополнительные детали для логирования
        """
        user_id = context.get('user_id', 'unknown')
        character_id = context.get('character_id', 'unknown')
        scene_id = context.get('scene_id', 'unknown')
        
        logger.info(
            f"🔍 [{self.get_name()}] User:{user_id} Character:{character_id} "
            f"Scene:{scene_id} Result:{result:.1f}"
        )
        
        if details:
            logger.debug(f"🔍 [{self.get_name()}] Details: {details}")
    
    def normalize_value(self, value: float, min_val: float = 0.0, max_val: float = 100.0) -> float:
        """
        Нормализует значение в заданном диапазоне.
        
        Args:
            value: Значение для нормализации
            min_val: Минимальное значение
            max_val: Максимальное значение
            
        Returns:
            float: Нормализованное значение
        """
        return max(min_val, min(max_val, value))
    
    def apply_weight(self, base_value: float, weight_key: str = None) -> float:
        """
        Применяет весовой коэффициент к базовому значению.
        
        Args:
            base_value: Базовое значение
            weight_key: Ключ веса в конфигурации
            
        Returns:
            float: Значение с примененным весом
        """
        if not weight_key or weight_key not in self.weights:
            return base_value
            
        weight = self.weights[weight_key]
        return base_value * weight
