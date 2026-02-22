"""Base interpreter for psychological profile interpretation"""

from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseProfileInterpreter(ABC):
    """
    Базовый класс для интерпретаторов психологического профиля.
    
    Определяет интерфейс для преобразования психологических параметров
    в текстовые инструкции для промпта.
    """
    
    @abstractmethod
    def generate_prompt_section(self, psychological_state: Dict[str, float], modulation: Dict[str, Any]) -> str:
        """
        Генерирует секцию промпта на основе психологического состояния.
        
        Args:
            psychological_state: Текущие значения психологических параметров
            modulation: Результаты анализа влияния параметров
            
        Returns:
            Строка с инструкциями для промпта
        """
        pass
