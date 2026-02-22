"""Trait analyzer for analyzing influence of psychological parameters"""

import json
import os
from typing import Dict, Any

from .base_analyzer import BaseProfileAnalyzer


class TraitAnalyzer(BaseProfileAnalyzer):
    """
    Анализирует, как психологические параметры влияют на поведение персонажа.
    
    Определяет:
    - Осознание границ (boundary_awareness)
    - Стиль коммуникации (communication_style)
    - Скорость эскалации пошлости (pacing_modifier)
    - Прямота vs намеки (directness)
    """
    
    def __init__(self, config_path: str = None):
        """
        Инициализация анализатора.
        
        Args:
            config_path: Путь к конфигурационному файлу (опционально)
        """
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__), 
                '..', 'config', 'psychological_config.json'
            )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.modulation_effects = self.config.get('lewdness_modulation_effects', {})
    
    def analyze(self, psychological_state: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Анализирует психологическое состояние и определяет модификаторы поведения.
        
        Args:
            psychological_state: Текущие значения параметров
                (empathy, critical_thinking, manipulativeness, vulnerability)
            context: Контекст (lewdness и т.д.)
            
        Returns:
            Словарь с модификаторами поведения
        """
        empathy = psychological_state.get('empathy', 50)
        critical_thinking = psychological_state.get('critical_thinking', 50)
        manipulativeness = psychological_state.get('manipulativeness', 50)
        vulnerability = psychological_state.get('vulnerability', 50)
        
        return {
            'boundary_awareness': self._get_boundary_awareness(empathy),
            'communication_style': self._get_communication_style(critical_thinking),
            'directness': self._get_directness(manipulativeness),
            'emotional_depth': self._get_emotional_depth(vulnerability),
            'pacing_modifier': self._get_pacing_modifier(empathy),
            'lewdness_style': self._get_lewdness_style(critical_thinking),
            'lewdness_delivery': self._get_lewdness_delivery(manipulativeness)
        }
    
    def _get_boundary_awareness(self, empathy: float) -> str:
        """
        Определяет уровень осознания границ на основе эмпатии.
        
        Args:
            empathy: Значение эмпатии (0-100)
            
        Returns:
            'low', 'medium' или 'high'
        """
        if empathy < 30:
            return "low"  # Не чувствует границы
        elif empathy < 70:
            return "medium"  # Начинает чувствовать
        else:
            return "high"  # Четко чувствует границы
    
    def _get_communication_style(self, critical_thinking: float) -> str:
        """
        Определяет стиль коммуникации на основе критического мышления.
        
        Args:
            critical_thinking: Значение критического мышления (0-100)
            
        Returns:
            'emotional', 'balanced' или 'intellectual'
        """
        if critical_thinking < 30:
            return "emotional"  # Эмоциональный, импульсивный
        elif critical_thinking < 70:
            return "balanced"  # Смесь логики и эмоций
        else:
            return "intellectual"  # Интеллектуальный, аналитический
    
    def _get_directness(self, manipulativeness: float) -> str:
        """
        Определяет прямоту коммуникации на основе манипулятивности.
        
        Args:
            manipulativeness: Значение манипулятивности (0-100)
            
        Returns:
            'direct', 'playful' или 'manipulative'
        """
        if manipulativeness < 30:
            return "direct"  # Прямая коммуникация
        elif manipulativeness < 70:
            return "playful"  # Игривая с намеками
        else:
            return "manipulative"  # Через игры разума
    
    def _get_emotional_depth(self, vulnerability: float) -> str:
        """
        Определяет эмоциональную глубину на основе уязвимости.
        
        Args:
            vulnerability: Значение уязвимости (0-100)
            
        Returns:
            'shallow', 'moderate' или 'deep'
        """
        if vulnerability < 30:
            return "shallow"  # Поверхностная, без эмоций
        elif vulnerability < 70:
            return "moderate"  # С намеками на чувства
        else:
            return "deep"  # Глубокая эмоциональная интимность
    
    def _get_pacing_modifier(self, empathy: float) -> str:
        """
        Определяет скорость эскалации на основе эмпатии.
        
        Args:
            empathy: Значение эмпатии (0-100)
            
        Returns:
            'fast', 'moderate' или 'slow'
        """
        if empathy < 30:
            return "fast"  # Быстрая эскалация
        elif empathy < 70:
            return "moderate"  # Умеренная эскалация
        else:
            return "slow"  # Медленная, чуткая эскалация
    
    def _get_lewdness_style(self, critical_thinking: float) -> str:
        """
        Определяет стиль выражения пошлости.
        
        Args:
            critical_thinking: Значение критического мышления (0-100)
            
        Returns:
            'crude', 'mixed' или 'intellectual'
        """
        if critical_thinking < 30:
            return "crude"  # Грубая, прямая
        elif critical_thinking < 70:
            return "mixed"  # Смесь прямоты и изысков
        else:
            return "intellectual"  # Интеллектуальная с метафорами
    
    def _get_lewdness_delivery(self, manipulativeness: float) -> str:
        """
        Определяет подачу пошлости.
        
        Args:
            manipulativeness: Значение манипулятивности (0-100)
            
        Returns:
            'direct', 'teasing' или 'seductive'
        """
        if manipulativeness < 30:
            return "direct"  # Прямые предложения
        elif manipulativeness < 70:
            return "teasing"  # Игривый тизинг
        else:
            return "seductive"  # Тонкое соблазнение
    
    def get_behavioral_guideline(self, psychological_state: Dict[str, float]) -> str:
        """
        Получает поведенческие рекомендации на основе комбинации параметров.
        
        Args:
            psychological_state: Текущие значения параметров
            
        Returns:
            Строка с поведенческими рекомендациями
        """
        empathy = psychological_state.get('empathy', 50)
        manipulativeness = psychological_state.get('manipulativeness', 50)
        critical_thinking = psychological_state.get('critical_thinking', 50)
        vulnerability = psychological_state.get('vulnerability', 50)
        
        guidelines = self.config.get('behavioral_guidelines', {})
        
        # Комбинированные рекомендации
        if empathy >= 60 and manipulativeness < 40:
            return guidelines.get('high_empathy_low_manipulativeness', '')
        elif empathy >= 60 and manipulativeness >= 60:
            return guidelines.get('high_empathy_high_manipulativeness', '')
        elif empathy < 40 and manipulativeness < 40:
            return guidelines.get('low_empathy_low_manipulativeness', '')
        elif empathy < 40 and manipulativeness >= 60:
            return guidelines.get('low_empathy_high_manipulativeness', '')
        elif critical_thinking >= 70:
            return guidelines.get('high_critical_thinking', '')
        elif critical_thinking < 30:
            return guidelines.get('low_critical_thinking', '')
        elif vulnerability >= 70:
            return guidelines.get('high_vulnerability', '')
        elif vulnerability < 30:
            return guidelines.get('low_vulnerability', '')
        
        return ""
