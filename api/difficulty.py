from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import os
import sys
import json

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
import database as db
from data_loader import load_characters, load_worlds

router = APIRouter()

class SetDifficultyRequest(BaseModel):
    difficulty_level: str

@router.get("/characters/{character_id}/difficulty/{user_id}")
async def get_character_difficulty(character_id: str, user_id: int):
    """Получить уровень сложности для персонажа с учетом роли."""
    try:
        # Получаем персонажа
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail="Персонаж не найден")
        
        world_id = character.get('world_id')
        
        # Получаем роль пользователя если есть мир
        role_id = None
        role_difficulty = None
        
        if world_id:
            role_id = await db.get_user_world_role(user_id, world_id)
            
            # Проверяем есть ли у роли настройка difficulty
            if role_id:
                worlds = load_worlds()
                world = next((w for w in worlds if w.get('id') == world_id), None)
                if world and 'roles' in world and role_id in world['roles']:
                    role_data = world['roles'][role_id]
                    role_difficulty = role_data.get('difficulty')
        
        # Получаем сложность из БД
        difficulty = await db.get_user_difficulty(user_id, character_id)
        
        # Загружаем конфигурацию уровней сложности
        difficulty_config_path = os.path.join(os.path.dirname(__file__), '..', 'lewdness_system', 'config', 'difficulty_config.json')
        with open(difficulty_config_path, 'r', encoding='utf-8') as f:
            difficulty_config = json.load(f)
        
        # Если сохраненная сложность не существует (например, "omega" была удалена), используем default
        if difficulty not in difficulty_config['levels']:
            difficulty = difficulty_config.get('default_level', 'normal')
            # Обновляем в БД на правильную сложность
            await db.set_user_difficulty(user_id, character_id, difficulty)
        
        level_info = difficulty_config['levels'].get(difficulty, difficulty_config['levels']['normal'])
        
        return {
            "character_id": character_id,
            "user_id": user_id,
            "difficulty_level": difficulty,
            "level_info": level_info,
            "role_id": role_id,
            "role_difficulty": role_difficulty,
            "is_from_role": role_difficulty == difficulty if role_difficulty else False
        }
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении уровня сложности: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении сложности: {str(e)}")

@router.post("/characters/{character_id}/difficulty/{user_id}")
async def set_character_difficulty(character_id: str, user_id: int, request: SetDifficultyRequest):
    """Установить уровень сложности для персонажа."""
    try:
        success = await db.set_user_difficulty(user_id, character_id, request.difficulty_level)
        
        if not success:
            raise HTTPException(status_code=400, detail="Недопустимый уровень сложности")
        
        # Загружаем конфигурацию уровней сложности
        difficulty_config_path = os.path.join(os.path.dirname(__file__), '..', 'lewdness_system', 'config', 'difficulty_config.json')
        with open(difficulty_config_path, 'r', encoding='utf-8') as f:
            difficulty_config = json.load(f)
        
        level_info = difficulty_config['levels'].get(request.difficulty_level)
        
        return {
            "success": True,
            "message": "Уровень сложности обновлен",
            "character_id": character_id,
            "difficulty_level": request.difficulty_level,
            "level_info": level_info
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при установке уровня сложности: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при установке сложности: {str(e)}")

@router.get("/difficulty/levels")
async def get_difficulty_levels(lang: Optional[str] = "ru"):
    """Получить список всех доступных уровней сложности."""
    try:
        difficulty_config_path = os.path.join(os.path.dirname(__file__), '..', 'lewdness_system', 'config', 'difficulty_config.json')
        with open(difficulty_config_path, 'r', encoding='utf-8') as f:
            difficulty_config = json.load(f)
        
        # Форматируем для удобного использования на фронте
        levels = []
        for level_id, level_data in difficulty_config['levels'].items():
            level_info = {
                "id": level_id,
                "name": level_data.get('name_en' if lang == 'en' else 'name', level_data.get('name', level_id)),
                "icon": level_data.get('icon', ''),
                "description": level_data.get('description_en' if lang == 'en' else 'description', level_data.get('description', '')),
                "multiplier": level_data.get('multiplier', 1.0),
                "unlock_final_scene": level_data.get('unlock_final_scene', False)
            }
            levels.append(level_info)
        
        return {
            "levels": levels,
            "default_level": difficulty_config.get('default_level', 'normal')
        }
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении уровней сложности: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке уровней: {str(e)}")
