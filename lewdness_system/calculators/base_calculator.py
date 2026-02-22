"""
Базовый класс для всех калькуляторов lewdness.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class LewdnessCalculator(ABC):
    """
    Базовый класс для калькуляторов lewdness.
    Определяет общий интерфейс для расчета итогового уровня пошлости.
    """
    
    def __init__(self, config: Dict[str, Any], weights: Dict[str, Any]):
        """
        Инициализация калькулятора.
        
        Args:
            config: Конфигурация калькулятора
            weights: Веса для расчетов
        """
        self.config = config
        self.weights = weights
        
    @abstractmethod
    def calculate(self, analyzer_results: Dict[str, float], context: Dict[str, Any]) -> int:
        """
        Вычисляет итоговый уровень lewdness на основе результатов анализаторов.
        
        Args:
            analyzer_results: Результаты работы анализаторов
                - text_analyzer: float - результат анализа текста
                - behavior_analyzer: float - результат анализа поведения  
                - scene_analyzer: float - результат анализа сцены
            context: Контекстная информация
                - user_id: int - ID пользователя
                - character_id: str - ID персонажа
                - scene_id: str - ID сцены
                - session_data: dict - данные сессии
                - previous_lewdness: int - предыдущий уровень lewdness
                
        Returns:
            int: Итоговый уровень lewdness от 0 до 100
        """
        pass
    
    def get_name(self) -> str:
        """Возвращает название калькулятора."""
        return self.__class__.__name__
    
    def normalize_to_int(self, value: float) -> int:
        """
        Нормализует float значение в int от 0 до 100.
        
        Args:
            value: Значение для нормализации
            
        Returns:
            int: Нормализованное значение от 0 до 100
        """
        return max(0, min(100, int(round(value))))
    
    def apply_limits(self, calculated_value: int, context: Dict[str, Any]) -> int:
        """
        Применяет лимиты на основе пользователя и настроек.
        
        Args:
            calculated_value: Вычисленное значение
            context: Контекст с данными пользователя
            
        Returns:
            int: Значение с примененными лимитами
        """
        limits = self.config.get('limits', {})
        
        # Проверяем премиум статус пользователя
        is_premium = context.get('user_is_premium', False)
        
        if is_premium:
            max_lewdness = limits.get('premium_max_lewdness', 100)
        else:
            max_lewdness = limits.get('default_max_lewdness', 80)
            
        # Применяем лимит
        limited_value = min(calculated_value, max_lewdness)
        
        # Проверяем минимальный уровень доверия для максимальных значений
        trust_required = limits.get('trust_required_for_max', 50)
        current_trust = context.get('trust_level', 0)
        
        if limited_value > 80 and current_trust < trust_required:
            limited_value = min(limited_value, 80)
            
        return limited_value
    
    def apply_decay(self, current_value: int, context: Dict[str, Any]) -> int:
        """
        Применяет временное затухание lewdness.
        ИСПРАВЛЕНО: decay применяется только при большом перерыве (> 1 часа)
        
        Args:
            current_value: Текущее значение
            context: Контекст с временными данными
            
        Returns:
            int: Значение с примененным затуханием
        """
        decay_config = self.weights.get('decay_weights', {})
        
        if not decay_config.get('enabled', True):
            return current_value
            
        # Получаем время с последнего взаимодействия
        last_interaction = context.get('last_interaction_time', 0)
        current_time = context.get('current_time', 0)
        time_diff_hours = (current_time - last_interaction) / 3600  # в часах
        
        # ИСПРАВЛЕНИЕ: применяем decay только при большом перерыве (более 1 часа)
        # Не применяем decay между обычными сообщениями в активной сессии!
        minimum_hours_for_decay = decay_config.get('minimum_hours', 1.0)
        
        if time_diff_hours < minimum_hours_for_decay:
            return current_value
            
        # Рассчитываем затухание
        decay_rate = decay_config.get('rate_per_hour', 5)
        minimum_level = decay_config.get('minimum_level', 0)
        
        decay_amount = min(time_diff_hours * decay_rate, current_value - minimum_level)
        decayed_value = max(minimum_level, current_value - decay_amount)
        
        logger.info(f"⏰ [DECAY] Применено затухание: {current_value} → {int(decayed_value)} (прошло {time_diff_hours:.1f}ч)")
        
        return int(decayed_value)
        
    def get_level_name(self, lewdness_value: int) -> str:
        """
        Возвращает название уровня по значению lewdness.
        
        Args:
            lewdness_value: Значение lewdness
            
        Returns:
            str: Название уровня
        """
        levels = self.config.get('levels', {})
        
        for level_name, level_config in levels.items():
            min_val = level_config.get('min', 0)
            max_val = level_config.get('max', 100)
            
            if min_val <= lewdness_value <= max_val:
                return level_name
                
        return 'unknown'
    
    def log_calculation(self, analyzer_results: Dict[str, float], result: int, context: Dict[str, Any], details: Dict = None):
        """
        Логирует результат вычисления.
        
        Args:
            analyzer_results: Результаты анализаторов
            result: Итоговый результат
            context: Контекст
            details: Дополнительные детали
        """
        user_id = context.get('user_id', 'unknown')
        character_id = context.get('character_id', 'unknown')
        level_name = self.get_level_name(result)
        
        logger.info(
            f"🧮 [{self.get_name()}] User:{user_id} Character:{character_id} "
            f"Result:{result} ({level_name})"
        )
        
        # Логируем результаты анализаторов
        for analyzer, value in analyzer_results.items():
            logger.debug(f"🧮 [{self.get_name()}] {analyzer}: {value:.1f}")
            
        if details:
            logger.debug(f"🧮 [{self.get_name()}] Details: {details}")
