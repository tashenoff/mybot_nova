"""
API для сброса прогресса с персонажами
"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from utils import load_characters
import database as db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reset-progress", tags=["reset_progress"])


class ResetProgressResponse(BaseModel):
    success: bool
    message: str
    details: dict


@router.post("/{user_id}/{character_id}", response_model=ResetProgressResponse)
async def reset_character_progress(user_id: int, character_id: str):
    """
    Полный сброс прогресса с персонажем
    
    Сбрасывает:
    - Историю сообщений
    - Lewdness уровень
    - Историю изменений lewdness
    - События
    - Разблокированные пороги/сцены
    - Активную сцену
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        
    Returns:
        Статус операции с деталями
    """
    try:
        logger.info(f"[RESET_PROGRESS] 🔄 Начало сброса прогресса для user={user_id}, character={character_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # Получаем роль пользователя для этого персонажа
        role_id = await db.get_user_role_for_character(user_id, character_id)
        logger.info(f"[RESET_PROGRESS] 🎭 Роль пользователя: {role_id}")
        
        # Создаем context_key с учетом роли
        from context_keys import get_character_context_key
        context_key = get_character_context_key(character_id, role_id)
        logger.info(f"[RESET_PROGRESS] 🔑 Context key: {context_key}")
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        
        # Детали операции для ответа
        details = {
            "messages_cleared": 0,
            "lewdness_history_cleared": 0,
            "events_cleared": 0,
            "thresholds_reset": False
        }
        
        # 1. Очищаем историю сообщений для этого персонажа (с учетом роли)
        if hasattr(chat_history, 'messages_by_character'):
            # Очищаем для context_key (с ролью)
            if context_key in chat_history.messages_by_character:
                messages_count = len(chat_history.messages_by_character[context_key])
                chat_history.messages_by_character[context_key] = []
                details["messages_cleared"] += messages_count
                logger.info(f"[RESET_PROGRESS] ✅ Очищено {messages_count} сообщений для {context_key}")
            
            # Также очищаем для character_id (fallback для старых данных)
            if character_id in chat_history.messages_by_character:
                messages_count = len(chat_history.messages_by_character[character_id])
                chat_history.messages_by_character[character_id] = []
                details["messages_cleared"] += messages_count
                logger.info(f"[RESET_PROGRESS] ✅ Очищено {messages_count} сообщений для {character_id} (fallback)")
        
        # 2. Сбрасываем lewdness и активную сцену в memory_states
        if hasattr(chat_history, 'memory_states'):
            # Сбрасываем для context_key
            if context_key in chat_history.memory_states:
                chat_history.memory_states[context_key] = {
                    'lewdness_level': 0,
                    'active_scene_id': None
                }
                logger.info(f"[RESET_PROGRESS] ✅ Сброшен lewdness для {context_key}")
            
            # Также сбрасываем для character_id (fallback)
            if character_id in chat_history.memory_states:
                chat_history.memory_states[character_id] = {
                    'lewdness_level': 0,
                    'active_scene_id': None
                }
                logger.info(f"[RESET_PROGRESS] ✅ Сброшен lewdness для {character_id} (fallback)")
        
        # 3. Очищаем историю lewdness для этого персонажа и роли
        if hasattr(chat_history, 'lewdness_history'):
            original_count = len(chat_history.lewdness_history)
            chat_history.lewdness_history = [
                entry for entry in chat_history.lewdness_history
                if not (entry.get('character_id') == character_id and entry.get('role_id') == role_id)
            ]
            removed_count = original_count - len(chat_history.lewdness_history)
            details["lewdness_history_cleared"] = removed_count
            logger.info(f"[RESET_PROGRESS] ✅ Удалено {removed_count} записей из lewdness_history")
        
        # 4. Очищаем события для этого персонажа из БД
        try:
            # Удаляем события из БД напрямую
            deleted_count = await db.delete_character_events(user_id, character_id, role_id)
            details["events_cleared"] = deleted_count
            logger.info(f"[RESET_PROGRESS] ✅ Удалено {deleted_count} событий из БД")
        except Exception as e:
            logger.error(f"[RESET_PROGRESS] ⚠️ Ошибка очистки событий: {e}")
        
        # 5. Сбрасываем разблокированные пороги в relationship_progress
        try:
            from relationship_system.progress_manager import relationship_progress_manager
            await relationship_progress_manager.reset_character_progress(user_id, character_id, role_id)
            details["thresholds_reset"] = True
            logger.info(f"[RESET_PROGRESS] ✅ Сброшены разблокированные пороги")
        except Exception as e:
            logger.error(f"[RESET_PROGRESS] ⚠️ Ошибка сброса порогов: {e}")
        
        # Сохраняем изменения
        await db.save_chat_history(chat_history)
        
        logger.info(f"[RESET_PROGRESS] ✅ Прогресс с персонажем {character_id} полностью сброшен")
        logger.info(f"[RESET_PROGRESS] 📊 Детали: {details}")
        
        return ResetProgressResponse(
            success=True,
            message="Прогресс с персонажем успешно сброшен",
            details=details
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[RESET_PROGRESS] ❌ Ошибка сброса прогресса: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка сброса прогресса: {str(e)}")
