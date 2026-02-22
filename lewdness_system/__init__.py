"""
Модульная система управления уровнем пошлости.
Универсальная система без привязки к языку.
"""

from .lewdness_manager import LewdnessManager

__all__ = ['LewdnessManager']

# Создаем глобальный экземпляр менеджера
lewdness_manager = LewdnessManager()
