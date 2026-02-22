"""
Модуль для проверки доступа к сценам по премиум статусу пользователя.
Переиспользует логику проверки персонажей.
"""
import logging
from typing import List, Dict, Any
from database import is_premium_user

logger = logging.getLogger(__name__)

async def check_scene_access(user_id: int, scene: dict) -> bool:
    """
    Проверяет доступ пользователя к сцене (аналогично check_character_access).
    
    Args:
        user_id: ID пользователя
        scene: Словарь с данными сцены
        
    Returns:
        True если доступ разрешен, False если нет
    """
    scene_name = scene.get('name', 'Unknown')
    is_premium_required = scene.get('premium_required', False)
    
    logger.info(f"🎭 [SCENE_ACCESS] Проверка доступа: user_id={user_id}, scene={scene_name}, premium_required={is_premium_required}")
    
    # Если сцена не требует премиум, доступ разрешен
    if not is_premium_required:
        logger.info(f"✅ Доступ разрешен: сцена {scene_name} не требует премиум")
        return True
    
    # Проверяем премиум статус пользователя
    is_premium = await is_premium_user(user_id)
    logger.info(f"👤 Премиум статус пользователя {user_id}: {is_premium}")
    
    if is_premium:
        logger.info(f"✅ Доступ разрешен: пользователь {user_id} имеет премиум")
    else:
        logger.info(f"❌ Доступ запрещен: пользователь {user_id} не имеет премиум для {scene_name}")
    
    return is_premium

async def filter_scenes_by_premium(scenes: List[Dict[str, Any]], user_id: int) -> List[Dict[str, Any]]:
    """
    Фильтрует сцены в зависимости от премиум статуса пользователя.
    
    Args:
        scenes: Список сцен для фильтрации
        user_id: ID пользователя
        
    Returns:
        Отфильтрованный список сцен (исключает премиум сцены для обычных пользователей)
    """
    try:
        filtered_scenes = []
        premium_blocked_count = 0
        
        for scene in scenes:
            # Используем функцию проверки доступа
            has_access = await check_scene_access(user_id, scene)
            if has_access:
                filtered_scenes.append(scene)
            else:
                premium_blocked_count += 1
        
        logger.info(f"🎭 [SCENE_ACCESS] Всего сцен: {len(scenes)}, доступно: {len(filtered_scenes)}, заблокировано: {premium_blocked_count}")
        return filtered_scenes
        
    except Exception as e:
        logger.error(f"🎭 [SCENE_ACCESS] Ошибка фильтрации сцен для пользователя {user_id}: {e}")
        # В случае ошибки возвращаем все сцены без премиум флага
        return [scene for scene in scenes if not scene.get('premium_required', False)]

def filter_character_scenes(scenes: List[Dict[str, Any]], character_available_scenes: List[str]) -> List[Dict[str, Any]]:
    """
    Фильтрует сцены для конкретного персонажа по списку доступных сцен.
    
    Args:
        scenes: Полный список сцен
        character_available_scenes: Список ID сцен, доступных для персонажа
        
    Returns:
        Отфильтрованный список сцен для персонажа
    """
    if not character_available_scenes:
        return []
    
    character_scenes = []
    for scene in scenes:
        if scene.get('id') in character_available_scenes:
            character_scenes.append(scene)
    
    logger.info(f"🎭 [SCENE_ACCESS] Персонаж имеет {len(character_scenes)} доступных сцен")
    return character_scenes
