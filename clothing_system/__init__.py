"""
Модульная система одежды для персонажей
"""

from .clothing_manager import clothing_manager
from .clothing_data_loader import clothing_loader
from .clothing_db_service import clothing_db_service
from .clothing_prompt_service import clothing_prompt_service

__all__ = [
    'clothing_manager',
    'clothing_loader', 
    'clothing_db_service',
    'clothing_prompt_service'
]
