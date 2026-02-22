"""Base calculator for psychological profile calculations"""

from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseProfileCalculator(ABC):
    """
    Базовый класс для калькуляторов психологического профиля.
    
    Определяет интерфейс для расчета психологических параметров персонажа
    на основе различных факторов (lewdness, scene, context и т.д.)
    """
    
    @abstractmethod
    def calculate(self, character_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, float]:
        """
        Рассчитывает текущие психологические параметры персонажа.
        
        Args:
            character_data: Данные персонажа из character.json
            context: Контекст взаимодействия (lewdness, scene_id, и т.д.)
            
        Returns:
            Словарь с текущими значениями психологических параметров
            Например: {'empathy': 65, 'critical_thinking': 95, ...}
        """
        pass
    
    def _get_lewdness_range(self, lewdness: int) -> str:
        """
        Определяет диапазон lewdness для выбора значения из progression.
        
        Args:
            lewdness: Текущий уровень lewdness (0-100)
            
        Returns:
            Строка с диапазоном, например '41-60'
        """
        if lewdness <= 20:
            return '0-20'
        elif lewdness <= 40:
            return '21-40'
        elif lewdness <= 60:
            return '41-60'
        elif lewdness <= 80:
            return '61-80'
        else:
            return '81-100'
