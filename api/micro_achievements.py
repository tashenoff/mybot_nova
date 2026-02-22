"""
API для системы микро-достижений
Получение и управление достижениями пользователей
"""

import sys
import os
from fastapi import HTTPException
from typing import Optional

# Добавляем путь к родительской директории
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from micro_achievements_system.manager import micro_achievement_manager
from database import add_or_get_user


async def get_character_micro_achievements(
    user_id: int, 
    character_id: str, 
    lang: Optional[str] = "ru"
):
    """
    Получает микро-достижения пользователя для персонажа
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        lang: Язык (ru/en)
        
    Returns:
        Dict с информацией о достижениях
    """
    try:
        # Убедимся что пользователь существует
        await add_or_get_user(user_id)
        
        # Получаем достижения
        achievements_data = await micro_achievement_manager.get_user_achievements(
            user_id, 
            character_id, 
            lang
        )
        
        # Добавляем дополнительную статистику
        total_crystals = await micro_achievement_manager.get_total_crystals_earned(
            user_id, 
            character_id
        )
        
        achievements_data['total_crystals_earned'] = total_crystals
        
        return achievements_data
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Error getting micro achievements: {str(e)}"
        )


async def get_all_character_micro_achievements(user_id: int, lang: Optional[str] = "ru"):
    """
    Получает микро-достижения пользователя для всех персонажей
    
    Args:
        user_id: ID пользователя
        lang: Язык
        
    Returns:
        Dict со сводкой по всем персонажам
    """
    try:
        await add_or_get_user(user_id)
        
        # Здесь можно добавить логику для получения всех персонажей
        # и сводки по достижениям
        
        return {
            "user_id": user_id,
            "message": "Feature coming soon"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error getting all micro achievements: {str(e)}"
        )
