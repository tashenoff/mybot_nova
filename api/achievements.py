"""
API для системы достижений
Отслеживает прогресс пользователя по мирам
"""

import os
import json
import sys
from fastapi import HTTPException
from typing import List, Dict, Optional

# Добавляем путь к родительской директории
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from relationship_system.progress_manager import relationship_progress_manager
from database import add_or_get_user

WORLDS_FILE = os.path.join(os.path.dirname(__file__), '..', 'worlds.json')
CHARACTERS_DIR = os.path.join(os.path.dirname(__file__), '..', 'characters')


async def get_world_achievement(user_id: int, world_id: str, lang: Optional[str] = "ru") -> Dict:
    """
    Получает информацию о достижении пользователя для определенного мира
    
    Args:
        user_id: ID пользователя
        world_id: ID мира
        lang: Язык (для переводов в будущем)
        
    Returns:
        Dict с информацией о достижении:
        {
            "world_id": str,
            "total_characters": int,  # Всего персонажей в мире
            "completed_characters": int,  # Персонажей с 100% lewdness
            "is_completed": bool,  # Все персонажи на 100%
            "progress_percentage": float,  # Процент завершения мира
            "characters_progress": [  # Детальная информация по персонажам
                {
                    "character_id": str,
                    "character_name": str,
                    "max_threshold": int,
                    "is_completed": bool
                }
            ]
        }
    """
    # Убедимся что пользователь существует
    await add_or_get_user(user_id)
    
    # Получаем всех персонажей из мира
    characters = await _get_world_characters(world_id)
    
    if not characters:
        return {
            "world_id": world_id,
            "total_characters": 0,
            "completed_characters": 0,
            "is_completed": False,
            "progress_percentage": 0.0,
            "characters_progress": []
        }
    
    # Получаем прогресс пользователя со всеми персонажами
    user_progress = await relationship_progress_manager.get_all_user_progress(user_id)
    
    # Анализируем прогресс по каждому персонажу
    completed_count = 0
    characters_progress = []
    
    for char in characters:
        char_id = char['id']
        char_name = char.get('name', 'Unknown')
        max_threshold = user_progress.get(char_id, 0)
        is_completed = max_threshold >= 100
        
        if is_completed:
            completed_count += 1
        
        characters_progress.append({
            "character_id": char_id,
            "character_name": char_name,
            "max_threshold": max_threshold,
            "is_completed": is_completed
        })
    
    total_characters = len(characters)
    is_world_completed = completed_count == total_characters and total_characters > 0
    progress_percentage = (completed_count / total_characters * 100) if total_characters > 0 else 0.0
    
    return {
        "world_id": world_id,
        "total_characters": total_characters,
        "completed_characters": completed_count,
        "is_completed": is_world_completed,
        "progress_percentage": round(progress_percentage, 1),
        "characters_progress": characters_progress
    }


async def get_all_worlds_achievements(user_id: int, lang: Optional[str] = "ru") -> List[Dict]:
    """
    Получает достижения пользователя по всем мирам
    
    Args:
        user_id: ID пользователя
        lang: Язык
        
    Returns:
        Список достижений по всем мирам
    """
    # Загружаем список всех миров
    if not os.path.exists(WORLDS_FILE):
        raise HTTPException(status_code=500, detail="Worlds file not found")
    
    try:
        with open(WORLDS_FILE, 'r', encoding='utf-8') as f:
            worlds_data = json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading worlds: {str(e)}")
    
    achievements = []
    for world in worlds_data:
        world_id = world.get('id')
        if world_id:
            achievement = await get_world_achievement(user_id, world_id, lang)
            achievement['world_name'] = world.get('name', 'Unknown')
            achievements.append(achievement)
    
    return achievements


async def _get_world_characters(world_id: str) -> List[Dict]:
    """
    Вспомогательная функция для получения списка персонажей мира
    
    Args:
        world_id: ID мира
        
    Returns:
        Список персонажей с базовой информацией
    """
    characters = []
    chars_dir = CHARACTERS_DIR

    if not os.path.exists(chars_dir):
        return []

    for item_name in os.listdir(chars_dir):
        item_path = os.path.join(chars_dir, item_name)
        char_data = None
        
        # Проверяем старую структуру: файл .json
        if os.path.isfile(item_path) and item_name.endswith('.json'):
            try:
                with open(item_path, 'r', encoding='utf-8') as f:
                    char_data = json.load(f)
            except Exception:
                continue
                
        # Проверяем новую структуру: папка с character.json
        elif os.path.isdir(item_path):
            character_file = os.path.join(item_path, 'character.json')
            if os.path.exists(character_file):
                try:
                    with open(character_file, 'r', encoding='utf-8') as f:
                        char_data = json.load(f)
                except Exception:
                    continue
        
        if char_data is None:
            continue
        
        # Фильтруем: только enabled персонажи из нужного мира
        if not char_data.get('enabled', False):
            continue
        
        if char_data.get('world_id') != world_id:
            continue
        
        characters.append({
            'id': char_data.get('id'),
            'name': char_data.get('name', 'Unknown'),
            'world_id': char_data.get('world_id')
        })
    
    return characters
