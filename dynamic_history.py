import logging
import asyncio

from ai_service import AIService
import database as db

logger = logging.getLogger(__name__)

async def generate_and_save_story(chat_id: int, game_mode_for_story: dict, ai_service: AIService, characters: list, context):
    """Фоновая задача для генерации и сохранения истории."""
    lock = context.bot_data['chat_locks'][chat_id]
    try:
        character_id_for_story = game_mode_for_story.get('character_id')
        logger.info(f"Фоновая задача: Начинаю генерацию истории для персонажа {character_id_for_story} в чате {chat_id}.")
        
        history_text = await ai_service.generate_story(game_mode_for_story)
        
        async with lock:
            chat_history = await db.get_chat_history(chat_id, characters=characters)
            
            if chat_history.active_character and chat_history.active_character.get('id') == character_id_for_story:
                if history_text:
                    chat_history.character_dynamic_history = history_text
                    chat_history.history_generation_status = 'completed'
                    logger.info(f"Фоновая задача: Для чата {chat_id} успешно сгенерирована и сохранена история персонажа {character_id_for_story}.")
                else:
                    chat_history.history_generation_status = 'failed'
                    logger.warning(f"Фоновая задача: Не удалось сгенерировать историю для чата {chat_id}.")
                await db.save_chat_history(chat_history)
            else:
                logger.warning(f"Фоновая задача: Отмена сохранения истории для чата {chat_id}. Пользователь сменил персонажа.")

    except Exception as e:
        logger.error(f"Ошибка в фоновой задаче генерации истории для чата {chat_id}: {e}", exc_info=True)
