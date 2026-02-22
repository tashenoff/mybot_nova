import logging
from typing import Optional
import database
from ai_service import AIService

logger = logging.getLogger(__name__)

async def process_scene_return(
    chat_id: int, 
    char_id: str, 
    scene: dict, 
    chat_history, 
    ai_service: Optional[AIService]
) -> str:
    """
    Общая логика обработки возврата к сцене: проверка памяти, выбор текста, обработка имени.
    
    Args:
        chat_id: ID чата
        char_id: ID персонажа
        scene: Словарь сцены
        chat_history: Объект ChatHistory
        ai_service: AIService для проверки памяти
    
    Returns:
        str: Текст для отправки (intro_text или return_text)
    
    Modifies:
        chat_history.user_name, chat_history.pending_scene_id
        Сохраняет chat_history в БД
    """
    # 🎭 НОВОЕ: Применяем роль пользователя к сцене ПЕРЕД использованием
    if 'role_variants' in scene:
        from database import get_user_role_for_character
        user_role = await get_user_role_for_character(chat_id, char_id)
        logger.info(f"🎭 [SCENE_UTILS] Применение роли '{user_role}' к сцене {scene.get('id')} для пользователя {chat_id}")
        
        # Применяем роль через импорт функции из api.scenes
        from api.scenes import apply_role_to_scene
        scene = apply_role_to_scene(scene, user_role)
    
    # return_text отключен - всегда используем intro_text
    intro_text_full = scene.get("intro_text", "Как тебя зовут?")
    
    if not ai_service:
        logger.error("AI service not available")
        has_prior_dialogues = False
    else:
        scene_id = scene.get('id')
        has_prior_dialogues = await ai_service.memory_manager.has_prior_conversation(chat_id, char_id, scene_id, chat_history)
    
    # Fix for 'None' string
    if chat_history.user_name == 'None':
        chat_history.user_name = None
    
    logger.info(f"process_scene_return: user_name = '{chat_history.user_name}', has_prior = {has_prior_dialogues}, scene = {scene.get('name', 'Unknown')}")
    
    # Attempt to extract user name from memory if not known but prior conversations exist
    if chat_history.user_name is None and has_prior_dialogues and ai_service:
        extracted_name = await ai_service.memory_manager.extract_user_name_from_memory(chat_id, char_id, chat_history)
        if extracted_name:
            chat_history.user_name = extracted_name
            logger.info(f"Извлечено и сохранено имя '{extracted_name}' для чата {chat_id} из памяти LangChain.")
    
    if chat_history.user_name is None:
        intro_text = intro_text_full
        logger.info(f"Пользователь {chat_id} выбрал сцену: {scene.get('name', 'Unknown')}. Ожидаем имя.")
        chat_history.pending_scene_id = scene['id']  # Ждем имя
        chat_history.active_scene_id = scene['id']   # Устанавливаем активную сцену
    else:
        chat_history.pending_scene_id = None
        chat_history.active_scene_id = scene['id']   # Устанавливаем активную сцену
        intro_text = intro_text_full.format(name=chat_history.user_name) if "{name}" in intro_text_full else intro_text_full
        logger.info(f"Пользователь {chat_id} {'новый' if not has_prior_dialogues else 'первый визит в сцену'} для персонажа {char_id} в сцене {scene.get('name', 'Unknown')}. Используем intro_text.")
    
    # НОВОЕ: Загружаем lewdness для сцены после установки active_scene_id
    from lewdness_system.lewdness_persistence import lewdness_persistence
    scene_id = scene.get('id')
    
    # Получаем базовый lewdness для персонажа
    character = chat_history.active_character
    default_lewdness = character.get('lewdness_level', 0) if character else 0
    
    # Загружаем сохраненный lewdness для этой комбинации персонаж+сцена
    saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
        chat_history, char_id, scene_id, default_lewdness
    )
    chat_history.lewdness_level = saved_lewdness
    logger.info(f"📥 [SCENE_UTILS] Загружен lewdness={saved_lewdness} для {char_id}, сцена={scene_id}")
    
    await database.save_chat_history(chat_history)
    logger.info(f"Сохранена история чата {chat_id} со сценой {scene['id']}")
    
    return intro_text
