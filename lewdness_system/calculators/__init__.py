"""
Модули калькуляторов для системы lewdness.
"""

from .base_calculator import LewdnessCalculator
from .weighted_calculator import WeightedCalculator

__all__ = [
    'LewdnessCalculator',
    'WeightedCalculator'
]
