"""
Achievement Detectors
Детекторы для отслеживания выполнения условий достижений
"""

from .base_detector import BaseDetector
from .message_detector import MessageDetector
from .wardrobe_detector import WardrobeDetector
from .curiosity_detector import CuriosityDetector
from .gift_detector import GiftDetector

__all__ = [
    'BaseDetector',
    'MessageDetector',
    'WardrobeDetector',
    'CuriosityDetector',
    'GiftDetector'
]


# Экземпляры детекторов
message_detector = MessageDetector()
wardrobe_detector = WardrobeDetector()
curiosity_detector = CuriosityDetector()
gift_detector = GiftDetector()
