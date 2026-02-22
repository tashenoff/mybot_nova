"""Base analyzer for psychological profile analysis"""

from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseProfileAnalyzer(ABC):
    """
    Базовый класс для анализаторов психологического профиля.
    
    Определяет интерфейс для анализа влияния психологических параметров
    на поведение персонажа.
    """
    
    @abstractmethod
    def analyze(self, psychological_state: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Анализирует психологическое состояние и его влияние на поведение.
        
        Args:
            psychological_state: Текущие значения психологических параметров
            context: Контекст взаимодействия
            
        Returns:
            Словарь с результатами анализа
        """
        pass
