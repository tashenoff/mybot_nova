"""
User Chats API endpoints
"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

import database as db
from utils import load_characters, load_worlds
from relationship_system.progress_manager import relationship_progress_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/user", tags=["user_chats"])


class ChatInfo(BaseModel):
    character_id: str
    character_name: str
    character_emoji: Optional[str] = None
    character_avatar_url: Optional[str] = None
    role_id: Optional[str] = None
    role_name: Optional[str] = None
    scene_id: str
    scene_name: str
    message_count: int
    last_message: Optional[str] = None
    last_interaction: Optional[str] = None
    lewdness_level: int = 0
    relationship_status: Optional[dict] = None  # {"name": "...", "emoji": "...", "threshold": ...}


class UserChatsResponse(BaseModel):
    chats: List[ChatInfo]
    total: int


@router.get("/{user_id}/chats", response_model=UserChatsResponse)
async def get_user_chats(user_id: int, lang: str = 'ru'):
    """
    Получить список активных чатов пользователя
    
    Args:
        user_id: ID пользователя
        lang: Язык для переводов ('ru' или 'en')
        
    Returns:
        Список чатов с информацией о персонажах и сценах
    """
    try:
        logger.info(f"[USER_CHATS_API] Загрузка чатов для пользователя {user_id}")
        
        # Загружаем персонажей с учётом языка
        characters = load_characters(locale=lang)
        worlds = load_worlds()
        worlds_map = {world.get('id'): world for world in worlds if world.get('id')}
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        
        chats_list = []
        processed_characters = set()  # Для дедупликации персонажей
        
        # Проверяем messages_by_character
        if hasattr(chat_history, 'messages_by_character'):
            logger.info(f"[USER_CHATS_API] Найдено ключей: {list(chat_history.messages_by_character.keys())}")
            
            for key, messages in chat_history.messages_by_character.items():
                logger.info(f"[USER_CHATS_API] Обработка ключа: {key}, сообщений: {len(messages) if messages else 0}")
                
                if not messages or len(messages) == 0:
                    continue
                
                # Парсим ключ: может быть role_character_id или просто character_id
                # Формат: omega_venice, detective_venice, custom_role_123_world_abc_venice
                
                # Проверяем если это кастомная роль (начинается с custom_role_)
                if key.startswith('custom_role_'):
                    # Для кастомных ролей: custom_role_user_world_hash_character
                    # Ищем последний '_' чтобы отделить character_id
                    last_underscore = key.rfind('_')
                    if last_underscore > 0:
                        role_id = key[:last_underscore]
                        character_id = key[last_underscore + 1:]
                        logger.info(f"[USER_CHATS_API] Кастомная роль: role='{role_id}', character='{character_id}'")
                    else:
                        role_id = None
                        character_id = key
                        logger.warning(f"[USER_CHATS_API] Неверный формат кастомной роли: '{key}'")
                elif '_' in key:
                    # Ключ содержит встроенную роль: role_id_character_id
                    parts = key.split('_', 1)  # Разделяем только по первому '_'
                    role_id = parts[0]
                    character_id = parts[1] if len(parts) > 1 else key
                    logger.info(f"[USER_CHATS_API] Встроенная роль: role='{role_id}', character='{character_id}'")
                else:
                    # Ключ без роли - это чистый character_id
                    role_id = None
                    character_id = key
                    logger.info(f"[USER_CHATS_API] Без роли: character='{character_id}'")
                # Ищем персонажа по ID
                character = next((c for c in characters if c.get('id') == character_id), None)
                
                if not character:
                    logger.warning(f"[USER_CHATS_API] Не найден персонаж для ключа: {key}")
                    continue
                
                # Получаем world_id персонажа (поддерживаем оба варианта названия)
                world_id = character.get('world_id') or character.get('world')
                
                # Получаем текущую роль пользователя для этого мира
                current_user_role = None
                if world_id:
                    try:
                        current_user_role = await db.get_user_world_role(user_id, world_id)
                        logger.info(f"[USER_CHATS_API] Текущая роль для {character_id} (world={world_id}): {current_user_role}")
                    except Exception as e:
                        logger.warning(f"[USER_CHATS_API] Ошибка получения роли для world={world_id}: {e}")
                
                # Проверяем: если ключ содержит роль, она должна совпадать с текущей
                if role_id is not None:
                    # Ключ с ролью - показываем только если это текущая роль
                    if role_id != current_user_role:
                        logger.info(f"[USER_CHATS_API] Пропускаем {key}: role_id={role_id} != current={current_user_role}")
                        continue
                else:
                    # Ключ без роли (старый формат) - показываем только если нет текущей роли
                    # ИЛИ если для текущей роли нет чата
                    if current_user_role:
                        expected_key = f"{current_user_role}_{character_id}"
                        if expected_key in chat_history.messages_by_character:
                            logger.info(f"[USER_CHATS_API] Пропускаем старый ключ {key}: есть новый {expected_key}")
                            continue
                
                # Роль подошла! Показываем этот чат
                logger.info(f"[USER_CHATS_API] Показываем чат для {character_id} с ключом '{key}'")
                
                # Отмечаем персонажа как обработанного (только ПОСЛЕ проверки роли!)
                processed_characters.add(character_id)
                
                # 🎭 ИСПРАВЛЕНИЕ: Получаем активную сцену с учетом роли!
                scene_id = None
                if hasattr(chat_history, 'memory_states'):
                    # Сначала пробуем context_key (с ролью) - ключ в формате "role_character_id"
                    if key in chat_history.memory_states:
                        scene_id = chat_history.memory_states[key].get('active_scene_id')
                        print(f"✅ [USER_CHATS] Scene_id из ключа '{key}': {scene_id}", flush=True)
                    # Fallback на character_id (для обратной совместимости)
                    elif character_id in chat_history.memory_states:
                        scene_id = chat_history.memory_states[character_id].get('active_scene_id')
                        print(f"⚠️ [USER_CHATS] Scene_id из character_id '{character_id}' (fallback): {scene_id}", flush=True)
                
                # Fallback на глобальную active_scene_id
                if not scene_id:
                    scene_id = getattr(chat_history, 'active_scene_id', None)
                    if scene_id:
                        print(f"⚠️ [USER_CHATS] Использована глобальная active_scene_id: {scene_id}", flush=True)
                
                # Получаем название сцены через scenes API (аналогично ChatPage на фронте)
                from api.scenes import get_character_scenes
                scene_name = 'Unknown'
                try:
                    scenes = await get_character_scenes(
                        character_id, 
                        include_adult_content=True, 
                        base_url='', 
                        lang='ru', 
                        user_id=user_id
                    )
                    
                    # Если active_scene_id не установлена, берём первую доступную сцену
                    if not scene_id:
                        if scenes:
                            scene_id = scenes[0].id
                            scene_name = scenes[0].name
                            logger.info(f"[USER_CHATS_API] active_scene_id не установлена, взята первая сцена: {scene_id} - {scene_name}")
                        else:
                            logger.error(f"[USER_CHATS_API] Нет доступных сцен для {character_id}")
                            scene_id = character_id
                            scene_name = 'Unknown'
                    else:
                        # Ищем сцену по ID
                        found_scene = next((s for s in scenes if s.id == scene_id), None)
                        
                        if found_scene:
                            scene_name = found_scene.name
                            logger.info(f"[USER_CHATS_API] Найдена сохранённая сцена '{scene_id}': {scene_name}")
                        else:
                            # Если сохранённая сцена не найдена (например, была удалена), берём первую
                            if scenes:
                                found_scene = scenes[0]
                                scene_name = found_scene.name
                                scene_id = found_scene.id
                                logger.warning(f"[USER_CHATS_API] Сохранённая сцена не найдена, взята первая: {scene_id} - {scene_name}")
                            else:
                                logger.error(f"[USER_CHATS_API] Нет доступных сцен для {character_id}")
                                scene_name = 'Unknown'
                except Exception as e:
                    logger.error(f"[USER_CHATS_API] Ошибка загрузки сцен для {character_id}: {e}", exc_info=True)
                    # В случае ошибки используем character_id как fallback
                    if not scene_id:
                        scene_id = character_id
                
                # Получаем последнее сообщение
                last_msg = messages[-1] if messages else None
                last_message_content = None
                last_interaction_time = None
                
                if last_msg:
                    last_message_content = last_msg.content[:50] + '...' if len(last_msg.content) > 50 else last_msg.content
                    if hasattr(last_msg, 'timestamp'):
                        last_interaction_time = last_msg.timestamp.isoformat() if hasattr(last_msg.timestamp, 'isoformat') else str(last_msg.timestamp)
                
                # 🎭 ИСПРАВЛЕНИЕ: Получаем lewdness и прогресс с учётом РОЛИ!
                lewdness_level = 0
                if hasattr(chat_history, 'memory_states'):
                    # Сначала пробуем context_key (с ролью) - ключ в формате "role_character_id"
                    if key in chat_history.memory_states:
                        lewdness_level = chat_history.memory_states[key].get('lewdness_level', 0)
                        print(f"✅ [USER_CHATS] Lewdness из ключа '{key}': {lewdness_level}", flush=True)
                    # Fallback на character_id (для обратной совместимости)
                    elif character_id in chat_history.memory_states:
                        lewdness_level = chat_history.memory_states[character_id].get('lewdness_level', 0)
                        print(f"⚠️ [USER_CHATS] Lewdness из character_id '{character_id}' (fallback): {lewdness_level}", flush=True)
                
                # Получаем MAX достигнутый порог из БД с учётом роли
                max_threshold = await relationship_progress_manager.get_progress(user_id, character_id, current_user_role)
                print(f"📊 [USER_CHATS] Max threshold для {character_id} (role={current_user_role}): {max_threshold}%", flush=True)
                
                # Определяем статус по максимальному порогу (не по текущему lewdness!) с учётом языка
                relationship_status = relationship_progress_manager.get_status_info(max_threshold, lang=lang)
                
                # Имя персонажа уже переведено в load_characters(locale=lang)
                character_name = character.get('name', 'Unknown')

                role_id_to_use = current_user_role or role_id
                role_name = None
                world_data = worlds_map.get(world_id) if world_id else None
                roles_data = world_data.get('roles') if world_data else None
                if role_id_to_use and roles_data:
                    role_info = None
                    if isinstance(roles_data, dict):
                        role_info = roles_data.get(role_id_to_use)
                    elif isinstance(roles_data, list):
                        role_info = next((role for role in roles_data if role.get('id') == role_id_to_use), None)
                    if role_info:
                        if lang == 'ru':
                            role_name = role_info.get('name') or role_info.get('name_en')
                        else:
                            role_name = role_info.get('name_en') or role_info.get('name')
                if role_id_to_use and not role_name:
                    role_name = role_id_to_use.replace('_', ' ')
                
                # Добавляем в список
                chat_info = ChatInfo(
                    character_id=character_id,
                    character_name=character_name,
                    character_emoji=character.get('emoji'),
                    character_avatar_url=f"/images/{character_id}/ava.jpg",
                    role_id=role_id_to_use,
                    role_name=role_name,
                    scene_id=scene_id,
                    scene_name=scene_name,  # Используем название из scenes API
                    message_count=len(messages),
                    last_message=last_message_content,
                    last_interaction=last_interaction_time,
                    lewdness_level=lewdness_level,
                    relationship_status=relationship_status
                )
                
                chats_list.append(chat_info)
        
        # Сортируем по времени последнего взаимодействия
        chats_list.sort(key=lambda x: x.last_interaction or '', reverse=True)
        
        return UserChatsResponse(
            chats=chats_list,
            total=len(chats_list)
        )
        
    except Exception as e:
        logger.error(f"[USER_CHATS_API] Ошибка при загрузке чатов: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке чатов: {str(e)}")
