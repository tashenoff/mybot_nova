"""

Provides real-time chat functionality with AI characters
"""
import logging
import asyncio
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime
import time
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from models import ChatHistory, ChatMessage as ChatMessageModel
from shared_services import get_ai_service
import database as db
from utils import load_characters

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

# Явный OPTIONS handler для CORS preflight
@router.options("/send")
async def options_send():
    """OPTIONS handler для /chat/send (CORS preflight)"""
    return Response(
        status_code=200,
        headers={
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization",
            "Access-Control-Max-Age": "86400"
        }
    )


async def _generate_event_in_background(
    user_id: int,
    character_id: str,
    scene_id: str,
    role_id: str,
    lewdness_level: int,
    ai_service,
    events_generator,
    events_manager,
    language: str = 'ru'
):
    """
    Генерация события в фоне (НЕ блокирует ответ персонажа)
    """
    try:
        print(f"🚀 [BG_EVENT] Запущена фоновая генерация для user={user_id}, char={character_id}, язык={language}", flush=True)
        
        # Создаем промпт для события
        prompt_data = events_generator.get_event_prompt(
            role_id=role_id,
            lewdness_level=lewdness_level,
            context="",
            character_id=character_id,  # ВАЖНО: Передаем character_id для персональных событий
            language=language  # ВАЖНО: Передаем язык пользователя
        )
        
        if not prompt_data:
            print(f"❌ [BG_EVENT] Не удалось создать промпт", flush=True)
            return
        
        # Генерируем событие через AI используя простой текстовый запрос
        # БЕЗ контекста персонажа (т.к. это генерация события, а не диалог)
        print(f"🤖 [BG_EVENT] Отправляем промпт в AI...", flush=True)
        
        # Используем прямой вызов к API клиенту
        try:
            api_client = ai_service.api_client
            response_data = await api_client._execute_with_retry(
                data={
                    "model": api_client.default_model_id,
                    "messages": [{"role": "system", "content": prompt_data['prompt']}],
                    "temperature": 0.8,
                    "max_tokens": 300
                },
                timeout=15
            )
            
            if not response_data:
                print(f"❌ [BG_EVENT] AI не вернул ответ", flush=True)
                return
                
            event_response = api_client._process_successful_response(response_data)
        except Exception as e:
            print(f"❌ [BG_EVENT] Ошибка вызова AI: {e}", flush=True)
            return
        
        if not event_response:
            print(f"❌ [BG_EVENT] AI вернул пустой ответ", flush=True)
            return
        
        print(f"📥 [BG_EVENT] Получен ответ AI (длина: {len(event_response)} символов)", flush=True)
        
        # Парсим ответ AI
        event_data = events_generator.parse_event_response(event_response)
        
        if not event_data:
            print(f"❌ [BG_EVENT] Не удалось распарсить ответ AI", flush=True)
            return
        
        print(f"✅ [BG_EVENT] Событие распарсено: {event_data['event_marker']}", flush=True)
        
        # ЗАЩИТА ОТ ДУБЛИРОВАНИЯ: Проверяем, нет ли уже такого события
        recent_events = events_manager.get_unread_events_for_character(
            user_id, 
            character_id,
            scene_id
        )
        
        # Проверяем, есть ли событие с таким же marker за последние 60 секунд
        import time
        current_time = time.time()
        for existing_event in recent_events:
            # Проверяем marker и время создания
            if existing_event.get('event_marker') == event_data['event_marker']:
                event_timestamp = existing_event.get('timestamp', 0)
                # Если событие создано менее 60 секунд назад - это дубликат
                if isinstance(event_timestamp, (int, float)) and (current_time - event_timestamp) < 60:
                    print(f"⚠️ [BG_EVENT] ДУБЛИКАТ ОБНАРУЖЕН! Событие '{event_data['event_marker']}' уже существует (создано {current_time - event_timestamp:.1f} сек назад)", flush=True)
                    logger.warning(f"⚠️ Предотвращено создание дубликата события: {event_data['event_marker']}")
                    return
        
        print(f"✅ [BG_EVENT] Проверка на дубликаты пройдена, сохраняем событие...", flush=True)
        
        # Сохраняем событие с scene_id и категорией
        event = events_manager.create_event(
            chat_id=user_id,
            role_id=role_id,
            character_id=character_id,
            event_data=event_data,
            lewdness_level=lewdness_level,
            scene_id=scene_id,
            category_id=prompt_data.get('category_id'),
            category_name=prompt_data.get('category_name'),
            category_emoji=prompt_data.get('category_emoji')
        )
        
        # НОВОЕ: Помечаем сцену как имеющую событие для режима scene_once
        role_config = events_generator.get_role_config(role_id)
        if role_config and role_config.get('generation_mode') == 'scene_once' and scene_id:
            events_manager.mark_scene_with_event(user_id, scene_id)
            print(f"🎬 [BG_EVENT] Сцена {scene_id} помечена как имеющая событие (scene_once режим)", flush=True)
        
        print(f"🎉 [BG_EVENT] ========== СОБЫТИЕ СОЗДАНО В ФОНЕ ==========", flush=True)
        print(f"   ID: {event['id']}", flush=True)
        print(f"   Marker: {event_data['event_marker']}", flush=True)
        print(f"   Title: {event_data['event_title']}", flush=True)
        print(f"   Будет использовано на следующем сообщении", flush=True)
        
    except Exception as e:
        print(f"❌ [BG_EVENT] Ошибка фоновой генерации: {e}", flush=True)
        import traceback
        traceback.print_exc()


# Pydantic schemas
class SendMessageRequest(BaseModel):
    user_id: int
    character_id: str
    scene_id: Optional[str] = None
    message: str


class SendMessageResponse(BaseModel):
    success: bool
    response: str
    message_id: int
    timestamp: str
    lewdness_level: Optional[int] = None
    image_prompt: Optional[str] = None
    quick_replies: Optional[Dict] = None
    unlocked_threshold: Optional[int] = None
    generation_time: Optional[float] = None  # Время генерации в секундах
    is_analyzing: Optional[bool] = None  # Идёт ли анализ lewdness в фоне
    event_data: Optional[Dict] = None  # Данные события для подсветки на frontend


class ChatHistoryResponse(BaseModel):
    messages: List[Dict]
    character_id: str
    scene_id: Optional[str]
    lewdness_level: Optional[int]
    total_messages: int


class ChatStatusResponse(BaseModel):
    is_typing: bool
    character_id: str


async def _process_chat_message(request: SendMessageRequest, language: str = 'ru') -> SendMessageResponse:
    """
    Внутренняя функция для обработки сообщения чата
    Вынесена отдельно для применения таймаута
    """
    # Загружаем персонажей
    characters = load_characters()
    character = next((c for c in characters if c.get('id') == request.character_id), None)
    
    if not character:
        raise HTTPException(status_code=404, detail=f"Персонаж {request.character_id} не найден")
    
    # Загружаем или создаем историю чата
    chat_history = await db.get_chat_history(request.user_id, characters)

    # 🔧 ИСПРАВЛЕНИЕ БАГА: Устанавливаем премиум-статус пользователя
    chat_history.user_is_premium = await db.is_premium_user(request.user_id)
    logger.info(f"[CHAT_API] Премиум статус пользователя {request.user_id}: {chat_history.user_is_premium}")

    # КРИТИЧЕСКИ ВАЖНО: Сохраняем язык пользователя в bot_data
    if not hasattr(chat_history, 'bot_data') or chat_history.bot_data is None:
        chat_history.bot_data = {}
    chat_history.bot_data['user_language'] = language
    print(f"🌐 [CHAT_API] Сохранен язык пользователя: {language}", flush=True)
    
    # Устанавливаем активного персонажа
    chat_history.active_character = character
    
    # 🎭 ПОЛУЧАЕМ РОЛЬ ПОЛЬЗОВАТЕЛЯ ДЛЯ ЭТОГО ПЕРСОНАЖА
    role_id = await db.get_user_role_for_character(request.user_id, request.character_id)
    print(f"🎭 [CHAT_API] Роль пользователя {request.user_id} для персонажа {request.character_id}: {role_id}", flush=True)
    
    # 🎭 ВАЖНО: Обновляем current_role_id в chat_history при каждом запросе
    # Это нужно потому что пользователь мог сменить роль после предыдущей загрузки
    chat_history.current_role_id = role_id
    print(f"🎭 [CHAT_API] Обновлен chat_history.current_role_id = {role_id}", flush=True)
    
    # 🎭 ИСПРАВЛЕНИЕ: Сохраняем роль при первом выборе персонажа
    # Проверяем есть ли роль для этого мира в БД
    world_id = character.get('world_id')
    if world_id:
        existing_role = await db.get_user_world_role(request.user_id, world_id)
        if not existing_role:
            # Роли нет - сохраняем default_role из мира
            from api.worlds import get_world
            try:
                world = get_world(world_id)
                if world and world.default_role:
                    await db.set_user_world_role(request.user_id, world_id, world.default_role)
                    logger.info(f"🎭 [CHAT_API] Сохранена default роль {world.default_role} для пользователя {request.user_id} в мире {world_id}")
            except Exception as e:
                logger.error(f"🎭 [CHAT_API] Ошибка сохранения default роли: {e}")
    
    # Проверяем, это первое сообщение в этой сцене?
    is_first_message_in_scene = False
    scene_intro_text = None
    
    # Если указана сцена, загружаем её
    if request.scene_id:
        scene_variants = character.get('scene_variants', {})
        if request.scene_id in scene_variants:
            # ИСПРАВЛЕНИЕ: Получаем previous_scene с учетом роли и персонажа!
            from context_keys import get_character_context_key
            context_key = get_character_context_key(request.character_id, role_id)
            
            previous_scene = None
            if hasattr(chat_history, 'memory_states'):
                # Сначала пробуем context_key (с ролью)
                if context_key in chat_history.memory_states:
                    previous_scene = chat_history.memory_states[context_key].get('active_scene_id')
                # Fallback на character_id
                elif request.character_id in chat_history.memory_states:
                    previous_scene = chat_history.memory_states[request.character_id].get('active_scene_id')
            
            print(f"🎬 [CHAT_API] Previous scene для {context_key}: {previous_scene}, текущая: {request.scene_id}", flush=True)
            
            # Это первое сообщение в сцене только если сцена изменилась
            is_first_message_in_scene = (previous_scene != request.scene_id)
            
            print(f"🎬 [CHAT_API] is_first_message_in_scene = {is_first_message_in_scene}", flush=True)
            
            # 🔧 Обновляем сцену В ТРЕХ МЕСТАХ (context_key уже создан выше)
            # 1. Глобально
            chat_history.active_scene_id = request.scene_id
            
            # 2. В memory_states для context_key (с ролью)
            if not hasattr(chat_history, 'memory_states'):
                chat_history.memory_states = {}
            if context_key not in chat_history.memory_states:
                chat_history.memory_states[context_key] = {}
            chat_history.memory_states[context_key]['active_scene_id'] = request.scene_id
            
            # 3. Fallback для character_id
            if request.character_id not in chat_history.memory_states:
                chat_history.memory_states[request.character_id] = {}
            chat_history.memory_states[request.character_id]['active_scene_id'] = request.scene_id
            
            print(f"✅ [CHAT_API] Установлена сцена {request.scene_id} для {context_key}, первое сообщение: {is_first_message_in_scene}", flush=True)
            
            # Если это первое сообщение в сцене, загружаем intro_text
            if is_first_message_in_scene:
                try:
                    from api.scenes import get_character_scenes
                    scenes = await get_character_scenes(request.character_id, base_url="", lang="ru", user_id=request.user_id)
                    scene = next((s for s in scenes if s.id == request.scene_id), None)
                    
                    if scene and hasattr(scene, 'intro_text') and scene.intro_text:
                        scene_intro_text = scene.intro_text
                        logger.info(f"[CHAT_API] Загружен intro_text для сцены {request.scene_id}")
                    else:
                        # Fallback - пробуем получить из scene_variants
                        variant = scene_variants.get(request.scene_id, {})
                        scene_intro_text = variant.get('intro_text', '')
                        logger.info(f"[CHAT_API] Intro_text из scene_variants: {bool(scene_intro_text)}")
                except Exception as e:
                    logger.error(f"[CHAT_API] Ошибка загрузки intro_text: {e}")
    
    # Проверяем лимиты сообщений
    can_send, limit_type = await db.can_send_message(request.user_id)
    
    if not can_send:
        raise HTTPException(
            status_code=403, 
            detail={
                "error": "message_limit_exceeded",
                "message": "Лимит сообщений исчерпан",
                "limit_type": limit_type
            }
        )
    
    # Получаем AI service
    ai_service = get_ai_service()
    
    # 🎲 ГЕНЕРАЦИЯ СОБЫТИЯ В ФОНЕ (АСИНХРОННО)
    # ВАЖНО: Запускаем генерацию в фоне, НЕ блокируя ответ персонажа
    # На следующем (2-м или 3-м) сообщении персонаж упомянет готовое событие
    event_context = None
    used_event = None  # Сохраняем событие для передачи на frontend
    
    try:
        from events_system.events_handler import EventsHandler
        from shared_services import get_events_generator, get_events_manager
        
        events_generator = get_events_generator()
        events_manager = get_events_manager()
        
        # Проверяем есть ли готовое НЕпрочитанное событие для использования
        unread_events = events_manager.get_unread_events_for_character(
            request.user_id, 
            request.character_id,
            request.scene_id
        )
        
        if unread_events:
            # Используем первое непрочитанное событие
            event = unread_events[0]
            
            # ДЛЯ ТЕСТИРОВАНИЯ: Всегда передаём событие на frontend
            used_event = event  # Сохраняем для передачи на frontend (ВСЕГДА для подсветки)
            
            # УПРОЩЁННАЯ ЛОГИКА: Просто добавляем событие в контекст и сразу помечаем как прочитанное
            print(f"🎯 [EVENTS] Найдено событие: {event.get('event_marker')}", flush=True)
            
            # Создаем контекст для персонажа
            event_context = f"\n\n[Контекст для roleplay:\n\nСВЕЖАЯ НОВОСТЬ: {event['event_marker']} - {event['event_description'][:100]}...\n\nУпомяни это событие ЕСТЕСТВЕННО в своём ответе.]"
            
            # Сразу помечаем как прочитанное (событие используется один раз)
            events_manager.mark_event_as_read(event['id'])
            print(f"✅ [EVENTS] Событие {event['id']} добавлено в контекст и помечено как прочитанное", flush=True)
        
        # Сохраняем данные для генерации события ПОСЛЕ ответа
        should_generate_new_event = False
        events_count = events_manager.get_events_count(request.user_id)
        current_lewdness = getattr(chat_history, 'lewdness_level', 0)
        
        # ВАЖНО: Передаём scene_id, chat_id и character_id
        if events_generator.should_generate_event(
            role_id, 
            is_first_message_in_scene, 
            events_count, 
            current_lewdness, 
            events_manager,
            scene_id=request.scene_id,  # НОВОЕ: передаём scene_id
            chat_id=request.user_id,  # НОВОЕ: передаём chat_id
            character_id=request.character_id  # ВАЖНО: Передаем character_id для персональных событий
        ):
            should_generate_new_event = True
            print(f"✅ [EVENTS] Событие будет сгенерировано ПОСЛЕ ответа персонажа", flush=True)
        else:
            print(f"ℹ️ [EVENTS] Генерация не требуется", flush=True)
            
    except Exception as e:
        print(f"⚠️ [EVENTS] Ошибка обработки событий: {e}", flush=True)
        import traceback
        traceback.print_exc()
    
    # Засекаем время начала генерации
    generation_start = time.time()
    
    # ВАЖНО: Если есть событие, добавляем его к сообщению пользователя КАК СУФФИКС
    # Это не влияет на lewdness анализ, т.к. анализируется ОРИГИНАЛЬНОЕ сообщение ДО добавления суффикса
    user_message_with_event = request.message
    if event_context:
        user_message_with_event =  f"{request.message}\n\n[Контекст для roleplay: {event_context}]"
        print(f"📨 [EVENTS] Добавлен event_context к сообщению пользователя", flush=True)
    
    # Если это первое сообщение в сцене и есть intro_text, добавляем его в ответ
    if is_first_message_in_scene and scene_intro_text:
        logger.info(f"[CHAT_API] Добавляем intro_text в начало ответа")
        # Генерируем ответ AI (с событием в сообщении, но role_id для контекста)
        response_text, image_prompt = await ai_service.generate_response_with_image_prompt(
            chat_history,
            user_message_with_event,
            role_id=role_id
        )
        # Объединяем intro_text с ответом AI
        response_text = f"{scene_intro_text}\n\n{response_text}"
    else:
        # Обычная генерация ответа (с событием в сообщении)
        response_text, image_prompt = await ai_service.generate_response_with_image_prompt(
            chat_history,
            user_message_with_event,
            role_id=role_id
        )
    
    # Вычисляем время генерации
    generation_time = time.time() - generation_start
    print(f"⏱️ [CHAT_API] Время генерации ответа: {generation_time:.2f} сек", flush=True)
    logger.info(f"[CHAT_API] Время генерации ответа: {generation_time:.2f} сек")
    
    # ОПТИМИЗАЦИЯ: Убираем генерацию quick_replies из критического пути
    # Quick replies будут генерироваться отдельным запросом на фронтенде при необходимости
    quick_replies_data = None
    
    # Потребляем лимит сообщения после успешной генерации
    consumed_type = await db.consume_message_limit(request.user_id)
    logger.info(f"[CHAT_API] Потреблен лимит сообщения для пользователя {request.user_id}: {consumed_type}")
    
    # Сохраняем историю
    await db.save_chat_history(chat_history)
    
    # Получаем текущий lewdness (он обновляется в ai_service.generate_response_with_image_prompt)
    current_lewdness = getattr(chat_history, 'lewdness_level', 0)
    
    # 🛑 ЗАЩИТА ОТ ПАДЕНИЯ/РОСТА ЧЕРЕЗ ПОРОГИ
    # 1. Ограничиваем РОСТ lewdness первым неразблокированным порогом
    # 2. Защищаем от ПАДЕНИЯ ниже последнего разблокированного порога
    from relationship_system.progress_manager import relationship_progress_manager
    
    # Получаем previous lewdness для проверки
    lewdness_history = getattr(chat_history, 'lewdness_history', [])
    character_history = [
        entry for entry in lewdness_history 
        if entry.get('character_id') == request.character_id 
        and entry.get('role_id') == role_id
    ]
    
    temp_previous_lewdness = 0
    if len(character_history) >= 2:
        temp_previous_lewdness = character_history[-2].get('new_lewdness', 0)
    elif len(character_history) == 1:
        temp_previous_lewdness = character_history[0].get('old_lewdness', 0)
    
    # ЗАЩИТА 1: Проверяем все пороги между previous и current ПРИ РОСТЕ
    THRESHOLDS = [20, 40, 60, 80, 100]
    for threshold in THRESHOLDS:
        if temp_previous_lewdness < threshold <= current_lewdness:
            # Проверяем разблокирован ли этот порог
            is_unlocked = await relationship_progress_manager.is_threshold_unlocked(
                request.user_id, request.character_id, threshold, role_id
            )
            if not is_unlocked:
                # 🛑 Ограничиваем lewdness этим порогом
                print(f"🛑 [CHAT_API] УПОР ПРИ РОСТЕ! Lewdness ограничен с {current_lewdness}% до {threshold}% (неразблокированный порог)", flush=True)
                current_lewdness = threshold
                
                # Обновляем lewdness в chat_history
                chat_history.lewdness_level = current_lewdness
                
                # Обновляем в последней записи lewdness_history
                if len(character_history) >= 1:
                    character_history[-1]['new_lewdness'] = threshold
                
                # Сохраняем изменения
                await db.save_chat_history(chat_history)
                break
    
    # ЗАЩИТА 2: Не даем lewdness упасть ниже последнего разблокированного порога
    if current_lewdness < temp_previous_lewdness:
        # Lewdness упал - проверяем разблокированные пороги
        for threshold in reversed(THRESHOLDS):  # Проверяем от большего к меньшему
            if current_lewdness < threshold <= temp_previous_lewdness:
                # Проверяем разблокирован ли этот порог
                is_unlocked = await relationship_progress_manager.is_threshold_unlocked(
                    request.user_id, request.character_id, threshold, role_id
                )
                if is_unlocked:
                    # 🛡️ Защищаем от падения ниже разблокированного порога
                    print(f"🛡️ [CHAT_API] ЗАЩИТА ОТ ПАДЕНИЯ! Lewdness поднят с {current_lewdness}% до {threshold}% (разблокированный порог)", flush=True)
                    current_lewdness = threshold
                    
                    # Обновляем lewdness в chat_history (глобально)
                    chat_history.lewdness_level = current_lewdness
                    
                    # КРИТИЧЕСКИ ВАЖНО: Обновляем в ОРИГИНАЛЬНОМ lewdness_history!
                    # (character_history - это копия, изменения в ней не сохраняются)
                    # Находим последнюю запись для этого персонажа и роли
                    for i in range(len(lewdness_history) - 1, -1, -1):
                        entry = lewdness_history[i]
                        if (entry.get('character_id') == request.character_id and 
                            entry.get('role_id') == role_id):
                            lewdness_history[i]['new_lewdness'] = threshold
                            print(f"✅ [CHAT_API] ПАДЕНИЕ: Обновлена запись lewdness_history[{i}]: new_lewdness={threshold}", flush=True)
                            break
                    
                    # КРИТИЧЕСКИ ВАЖНО: Обновляем также в memory_states для context_key!
                    # Именно отсюда загружается lewdness при следующем сообщении
                    from context_keys import get_character_context_key
                    context_key = get_character_context_key(request.character_id, role_id)
                    
                    if not hasattr(chat_history, 'memory_states'):
                        chat_history.memory_states = {}
                    if context_key not in chat_history.memory_states:
                        chat_history.memory_states[context_key] = {}
                    
                    chat_history.memory_states[context_key]['lewdness_level'] = threshold
                    print(f"✅ [CHAT_API] ПАДЕНИЕ: Обновлен memory_states['{context_key}']['lewdness_level'] = {threshold}", flush=True)
                    
                    # Сохраняем изменения
                    await db.save_chat_history(chat_history)
                    break
    
    # Проверяем статус анализа lewdness
    is_analyzing = getattr(chat_history, 'lewdness_analyzing', False)
    
    # НОВОЕ: Проверяем разблокировку новых сцен при достижении порога
    # Используем историю lewdness чтобы найти ПРЕДЫДУЩЕЕ значение
    unlocked_threshold = None
    previous_lewdness = 0
    
    print(f"\n🔍 [CHAT_API] Проверка разблокировки порога:", flush=True)
    
    # Получаем lewdness_history
    lewdness_history = getattr(chat_history, 'lewdness_history', [])
    
    # 🎭 ИСПРАВЛЕНИЕ: Фильтруем по character_id И role_id!
    character_history = [
        entry for entry in lewdness_history 
        if entry.get('character_id') == request.character_id 
        and entry.get('role_id') == role_id  # ← Добавлен фильтр по роли!
    ]
    
    print(f"   lewdness_history для {request.character_id} (role={role_id}): {len(character_history)} записей", flush=True)
    
    # ИСПРАВЛЕНИЕ: Берём значение lewdness ДО текущего сообщения
    # Это всегда old_lewdness из ПОСЛЕДНЕЙ записи (значение ДО изменения в текущем сообщении)
    if len(character_history) >= 1:
        # Берём old_lewdness из последней записи - это значение ДО текущего сообщения
        last_entry = character_history[-1]
        previous_lewdness = last_entry.get('old_lewdness', 0)
        print(f"   previous_lewdness (old из последней записи) = {previous_lewdness}", flush=True)
    else:
        # Нет истории - используем 0
        previous_lewdness = 0
        print(f"   Нет истории lewdness, previous=0", flush=True)
    
    # Текущий lewdness берём из последней записи (если есть) или из chat_history
    if len(character_history) >= 1:
        last_lewdness = character_history[-1].get('new_lewdness', 0)
        # Используем максимум из current_lewdness и last_lewdness
        if last_lewdness > current_lewdness:
            current_lewdness = last_lewdness
            print(f"   Используем last_lewdness как current: {current_lewdness}", flush=True)
    
    print(f"   current_lewdness (итоговый) = {current_lewdness}", flush=True)
    print(f"   user_id = {request.user_id}", flush=True)
    print(f"   character_id = {request.character_id}", flush=True)
    
    # ИСПРАВЛЕНИЕ: Двухэтапная проверка для корректной работы модалки
    # 1. Проверяем пересечен ли порог В ЭТОМ СООБЩЕНИИ (previous < threshold <= current)
    # 2. Проверяем БД - был ли порог УЖЕ разблокирован раньше
    # Показываем модалку ТОЛЬКО если: порог пересечен И еще НЕ был разблокирован
    if current_lewdness > 0 and previous_lewdness >= 0:
        from relationship_system.progress_manager import relationship_progress_manager
        
        # Шаг 1: Находим какой порог был пересечен В ЭТОМ СООБЩЕНИИ
        THRESHOLDS = [20, 40, 60, 80, 100]
        newly_crossed_threshold = None
        
        for threshold in THRESHOLDS:
            # Порог пересечен если: previous < threshold <= current
            if previous_lewdness < threshold <= current_lewdness:
                newly_crossed_threshold = threshold
                break  # Берем ПЕРВЫЙ пересеченный порог
        
        print(f"   newly_crossed_threshold (в этом сообщении) = {newly_crossed_threshold}", flush=True)
        
        # Шаг 2: Если порог пересечен - проверяем БД (был ли УЖЕ разблокирован)
        if newly_crossed_threshold:
            # Сначала проверяем БД ДО обновления
            threshold_was_already_unlocked = await relationship_progress_manager.is_threshold_unlocked(
                request.user_id, request.character_id, newly_crossed_threshold, role_id
            )
            
            print(f"   threshold_was_already_unlocked (в БД до обновления) = {threshold_was_already_unlocked}", flush=True)
            
            # Обновляем БД (синхронизация)
            await relationship_progress_manager.check_and_update_threshold(
                request.user_id, request.character_id, current_lewdness, role_id
            )
            
            # Показываем модалку ТОЛЬКО если порог НЕ был разблокирован раньше
            if not threshold_was_already_unlocked:
                # Проверяем существует ли сцена для этого порога
                from api.scenes import get_character_scenes
                try:
                    scenes = await get_character_scenes(request.character_id, base_url="", lang="ru", user_id=request.user_id)
                    scene_exists = any(s.unlock_threshold == newly_crossed_threshold for s in scenes)
                    
                    if scene_exists:
                        unlocked_threshold = newly_crossed_threshold
                        print(f"🎉 [CHAT_API] ✅ ПОКАЗЫВАЕМ МОДАЛКУ ДЛЯ ПОРОГА {newly_crossed_threshold}%! (пересечен впервые, сцена найдена)", flush=True)
                    else:
                        print(f"⚠️ [CHAT_API] Порог {newly_crossed_threshold}% пересечен впервые, но нет соответствующей сцены - модалка НЕ показывается", flush=True)
                except Exception as e:
                    print(f"⚠️ [CHAT_API] Ошибка проверки сцены для порога {newly_crossed_threshold}%: {e}", flush=True)
            else:
                print(f"   ℹ️ Порог {newly_crossed_threshold}% пересечен, но УЖЕ был разблокирован раньше - модалка НЕ показывается", flush=True)
        else:
            # Порог не пересечен - просто синхронизируем БД
            await relationship_progress_manager.check_and_update_threshold(
                request.user_id, request.character_id, current_lewdness, role_id
            )
            print(f"   ℹ️ Новый порог не пересечен в этом сообщении", flush=True)
    else:
        print(f"   ⚠️ lewdness = 0 или нет previous_lewdness, проверка пропущена", flush=True)
    
    response_data = SendMessageResponse(
        success=True,
        response=response_text,
        message_id=len(chat_history.messages),
        timestamp=datetime.now().isoformat(),
        lewdness_level=current_lewdness,
        image_prompt=image_prompt,
        quick_replies=quick_replies_data,
        unlocked_threshold=unlocked_threshold,
        generation_time=round(generation_time, 2),  # Округляем до 2 знаков
        is_analyzing=is_analyzing,  # Флаг: идёт ли анализ в фоне
        event_data=used_event  # Передаем событие для подсветки на frontend
    )
    
    print(f"\n📤 [CHAT_API] Формируем ответ API:", flush=True)
    print(f"   unlocked_threshold в ответе = {unlocked_threshold}", flush=True)
    print(f"   lewdness_level в ответе = {current_lewdness}", flush=True)
    print(f"   event_data в ответе = {used_event.get('event_marker') if used_event else None}", flush=True)
    
    # 🎲 ГЕНЕРАЦИЯ СОБЫТИЯ ПОСЛЕ ОТВЕТА ПЕРСОНАЖА
    # Запускаем генерацию только ПОСЛЕ того, как основной ответ уже готов
    # Это предотвращает конкуренцию за AI API ресурсы
    if should_generate_new_event:
        print(f"🚀 [EVENTS] Запускаем генерацию события ПОСЛЕ формирования ответа...", flush=True)
        asyncio.create_task(_generate_event_in_background(
            user_id=request.user_id,
            character_id=request.character_id,
            scene_id=request.scene_id,
            role_id=role_id,
            lewdness_level=current_lewdness,
            ai_service=ai_service,
            events_generator=events_generator,
            events_manager=events_manager,
            language=language
        ))
        print(f"✅ [EVENTS] Фоновая задача запущена (событие будет готово к следующему сообщению)", flush=True)
    
    return response_data


class SendMessageRequestExtended(SendMessageRequest):
    """Расширенная версия запроса с дополнительным полем language"""
    language: Optional[str] = 'ru'




@router.post("/send", response_model=SendMessageResponse)
async def send_message(request: SendMessageRequestExtended):
    """
    Отправить сообщение персонажу и получить ответ
    
    Args:
        request: Запрос с user_id, character_id, scene_id, message, language
        
    Returns:
        Ответ AI персонажа
    """
    try:
        # Извлекаем язык из запроса
        language = request.language or 'ru'
        
        # Создаем базовый объект SendMessageRequest
        message_request = SendMessageRequest(
            user_id=request.user_id,
            character_id=request.character_id,
            scene_id=request.scene_id,
            message=request.message
        )
        
        logger.info(f"[CHAT_API] Новое сообщение от пользователя {message_request.user_id} к персонажу {message_request.character_id}, язык: {language}")
        
        # Устанавливаем таймаут 50 секунд для медленных AI моделей
        # (в логах видны запросы до 19+ секунд)
        try:
            return await asyncio.wait_for(
                _process_chat_message(message_request, language),
                timeout=50.0
            )
        except asyncio.TimeoutError:
            logger.error(f"[CHAT_API] Таймаут обработки сообщения для пользователя {request.user_id}")
            raise HTTPException(
                status_code=504,
                detail="Время обработки запроса истекло. Попробуйте еще раз."
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка при отправке сообщения: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при обработке сообщения: {str(e)}")


class QuickRepliesRequest(BaseModel):
    user_id: int
    character_id: str
    scene_id: Optional[str] = None
    response_text: str
    language: Optional[str] = 'ru'


@router.post("/quick-replies")
async def generate_quick_replies(request: QuickRepliesRequest):
    """
    Генерировать контекстные quick replies для последнего сообщения
    Вызывается отдельно после получения основного ответа
    """
    try:
        user_id = request.user_id
        character_id = request.character_id
        scene_id = request.scene_id
        response_text = request.response_text
        language = request.language or 'ru'
        
        logger.info(f"[CHAT_API] Генерация quick replies для {character_id}/{scene_id}, язык: {language}")
        
        # Загружаем персонажа
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            return {"success": False, "quick_replies": None}
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        chat_history.active_character = character
        
        if scene_id:
            chat_history.active_scene_id = scene_id
        
        # Получаем AI service
        ai_service = get_ai_service()
        
        if ai_service and hasattr(ai_service, 'quick_replies_generator'):
            # Генерация с таймаутом 10 секунд
            try:
                quick_replies = await asyncio.wait_for(
                    ai_service.quick_replies_generator.generate(chat_history, response_text, language),
                    timeout=10.0
                )
                
                if quick_replies:
                    # Проверяем, является ли пользователь админом
                    import os
                    admin_ids_str = os.getenv('ADMIN_USER_IDS', '')
                    admin_ids = [int(aid.strip()) for aid in admin_ids_str.split(',') if aid.strip().isdigit()]
                    is_admin = user_id in admin_ids
                    
                    # DEBUG: Логируем информацию о проверке админа
                    print(f"\n🔍 [ADMIN_CHECK] user_id={user_id}, admin_ids_str='{admin_ids_str}', admin_ids={admin_ids}, is_admin={is_admin}", flush=True)
                    logger.info(f"[ADMIN_CHECK] user_id={user_id}, admin_ids={admin_ids}, is_admin={is_admin}")
                    
                    # Если админ, добавляем 4-й вариант
                    if is_admin:
                        quick_replies = ai_service.quick_replies_generator.add_admin_reply(quick_replies, language)
                        print(f"⭐ [CHAT_API] Добавлен 4-й админский вариант! Всего вариантов: {len(quick_replies.replies)}", flush=True)
                        logger.info(f"[CHAT_API] ⭐ Добавлен админский вариант для пользователя {user_id}")
                    else:
                        print(f"❌ [CHAT_API] Пользователь {user_id} НЕ админ, только 3 варианта", flush=True)
                    
                    return {
                        "success": True,
                        "quick_replies": quick_replies.to_dict()
                    }
            except asyncio.TimeoutError:
                logger.warning(f"[CHAT_API] Таймаут генерации quick replies")
                return {"success": False, "quick_replies": None}
        
        return {"success": False, "quick_replies": None}
        
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка генерации quick replies: {e}", exc_info=True)
        return {"success": False, "quick_replies": None}


@router.get("/history/{user_id}/{character_id}", response_model=ChatHistoryResponse)
async def get_chat_history(
    user_id: int,
    character_id: str,
    scene_id: Optional[str] = None,
    limit: int = 50
):
    """
    Получить историю чата с персонажем
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        scene_id: ID сцены (опционально)
        limit: Максимальное количество сообщений
        
    Returns:
        История сообщений
    """
    try:
        logger.info(f"[CHAT_API] Загрузка истории для пользователя {user_id}, персонаж {character_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # 🎭 КРИТИЧЕСКИ ВАЖНО: Получаем роль ДО загрузки chat_history!
        role_id = await db.get_user_role_for_character(user_id, character_id)
        print(f"🎭 [CHAT_API/HISTORY] Роль для {character_id}: {role_id}", flush=True)
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        
        # Обновляем current_role_id в chat_history СРАЗУ после загрузки
        if role_id:
            chat_history.current_role_id = role_id
            print(f"🎭 [CHAT_API/HISTORY] Обновлен chat_history.current_role_id = {role_id}", flush=True)
        
        # Получаем сообщения для персонажа с учетом роли
        from context_keys import get_character_context_key
        message_key = get_character_context_key(character_id, role_id)
        
        character_messages = []
        if hasattr(chat_history, 'messages_by_character') and message_key in chat_history.messages_by_character:
            character_messages = chat_history.messages_by_character[message_key]
            print(f"📥 [CHAT_API/HISTORY] Загружено {len(character_messages)} сообщений для context_key={message_key}", flush=True)
        
        # Формируем ответ
        messages = []
        
        # Если нет сообщений для этой сцены, добавляем intro текст как первое сообщение
        if len(character_messages) == 0 and scene_id:
            try:
                from api.scenes import get_character_scenes
                scenes = await get_character_scenes(character_id, base_url="", lang="ru", user_id=user_id)
                scene = next((s for s in scenes if s.id == scene_id), None)
                
                intro_text = ""
                if scene and hasattr(scene, 'intro_text') and scene.intro_text:
                    intro_text = scene.intro_text
                else:
                    # Fallback - пробуем получить из scene_variants
                    scene_variants = character.get('scene_variants', {})
                    variant = scene_variants.get(scene_id, {})
                    intro_text = variant.get('intro_text', '')
                
                if intro_text:
                    # Добавляем intro как первое сообщение от ассистента
                    messages.append({
                        "role": "assistant",
                        "content": intro_text,
                        "timestamp": datetime.now().isoformat()
                    })
                    logger.info(f"[CHAT_API] Добавлен intro_text в историю для сцены {scene_id}")
            except Exception as e:
                logger.error(f"[CHAT_API] Ошибка добавления intro в историю: {e}")
        
        # Добавляем существующие сообщения
        for msg in character_messages[-limit:]:
            # Используем to_dict() который уже корректно обрабатывает metadata и timestamp
            message_dict = msg.to_dict()
            messages.append(message_dict)
        
        # 🎭 ИСПРАВЛЕНИЕ: Получаем lewdness и сцену для context_key (с учетом роли!)
        lewdness_level = 0
        saved_scene_id = None
        if hasattr(chat_history, 'memory_states'):
            # Сначала пробуем context_key (с ролью)
            if message_key in chat_history.memory_states:
                lewdness_level = chat_history.memory_states[message_key].get('lewdness_level', 0)
                saved_scene_id = chat_history.memory_states[message_key].get('active_scene_id')
                print(f"✅ [CHAT_API] Загружен lewdness={lewdness_level}, scene={saved_scene_id} из memory_states для {message_key}", flush=True)
            # Fallback на character_id (для обратной совместимости)
            elif character_id in chat_history.memory_states:
                lewdness_level = chat_history.memory_states[character_id].get('lewdness_level', 0)
                saved_scene_id = chat_history.memory_states[character_id].get('active_scene_id')
                print(f"✅ [CHAT_API] Загружен lewdness={lewdness_level}, scene={saved_scene_id} из memory_states для {character_id} (fallback)", flush=True)
            else:
                print(f"⚠️ [CHAT_API] Нет записи в memory_states ни для {message_key}, ни для {character_id}", flush=True)
        
        # 🎭 ИСПРАВЛЕНИЕ: Убираем fallback на глобальный lewdness!
        # Глобальный lewdness может быть от другой роли, что вызывает баг
        # Если lewdness нет в memory_states для context_key - значит он 0
        print(f"🎭 [CHAT_API] Финальный lewdness для {message_key}: {lewdness_level}", flush=True)
        
        # ИСПРАВЛЕНИЕ: Убрали синхронизацию отсюда! 
        # Она разблокировала порог в БД ДО проверки в /chat/send
        # Синхронизация теперь происходит ТОЛЬКО в /chat/send
        
        # Если было передано scene_id в параметре, используем его, иначе - сохранённую
        if not scene_id and saved_scene_id:
            scene_id = saved_scene_id
            logger.info(f"[CHAT_API] Использована сохранённая scene_id: {scene_id}")
        
        return ChatHistoryResponse(
            messages=messages,
            character_id=character_id,
            scene_id=scene_id,
            lewdness_level=lewdness_level,
            total_messages=len(messages)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка при загрузке истории: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке истории: {str(e)}")


@router.delete("/history/{user_id}/{character_id}")
async def clear_chat_history(
    user_id: int,
    character_id: str,
    scene_id: Optional[str] = None
):
    """
    Очистить историю чата с персонажем
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        scene_id: ID сцены (опционально)
        
    Returns:
        Статус операции
    """
    try:
        logger.info(f"[CHAT_API] Очистка истории для пользователя {user_id}, персонаж {character_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        
        # Очищаем сообщения
        chat_history.messages = []
        
        # Сохраняем
        await db.save_chat_history(chat_history)
        
        return {
            "success": True,
            "message": "История чата очищена"
        }
        
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка при очистке истории: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при очистке истории: {str(e)}")


@router.get("/status/{user_id}/{character_id}", response_model=ChatStatusResponse)
async def get_chat_status(user_id: int, character_id: str):
    """
    Получить статус чата (печатает ли AI)
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        
    Returns:
        Статус чата
    """
    # Для базовой версии всегда возвращаем false
    # В будущем можно добавить real-time статус через Redis
    return ChatStatusResponse(
        is_typing=False,
        character_id=character_id
    )


class IntroRepliesRequest(BaseModel):
    user_id: int
    character_id: str
    scene_id: Optional[str] = None
    intro_text: str
    language: Optional[str] = 'ru'


@router.post("/intro-replies")
async def generate_intro_quick_replies(request: IntroRepliesRequest):
    """
    Генерировать контекстные quick replies для intro сцены
    """
    try:
        user_id = request.user_id
        character_id = request.character_id
        scene_id = request.scene_id
        intro_text = request.intro_text
        language = request.language or 'ru'
        
        logger.info(f"[CHAT_API] Генерация quick replies для intro: {character_id}/{scene_id}, язык: {language}")
        
        # Загружаем персонажа
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж не найден")
        
        # Создаем временную историю чата для генерации
        chat_history = await db.get_chat_history(user_id, characters)
        chat_history.active_character = character
        
        if scene_id:
            scene_variants = character.get('scene_variants', {})
            if scene_id in scene_variants:
                chat_history.active_scene_id = scene_id
        
        # Получаем AI service
        ai_service = get_ai_service()
        
        if ai_service and hasattr(ai_service, 'quick_replies_generator'):
            # Генерируем контекстные quick replies на основе intro с таймаутом
            try:
                quick_replies = await asyncio.wait_for(
                    ai_service.quick_replies_generator.generate(chat_history, intro_text, language),
                    timeout=10.0
                )
                
                if quick_replies:
                    # Проверяем, является ли пользователь админом
                    admin_ids_str = os.getenv('ADMIN_USER_IDS', '')
                    admin_ids = [int(aid.strip()) for aid in admin_ids_str.split(',') if aid.strip().isdigit()]
                    is_admin = user_id in admin_ids
                    
                    # Если админ, добавляем 4-й вариант
                    if is_admin:
                        quick_replies = ai_service.quick_replies_generator.add_admin_reply(quick_replies, language)
                        logger.info(f"[CHAT_API] ⭐ Добавлен админский вариант для пользователя {user_id}")
                    
                    return {
                        "success": True,
                        "quick_replies": quick_replies.to_dict()
                    }
            except asyncio.TimeoutError:
                logger.warning(f"[CHAT_API] Таймаут генерации quick replies для intro")
                return {"success": False, "quick_replies": None}
        
        # Fallback не используем - возвращаем пустой ответ
        return {
            "success": False,
            "quick_replies": None
        }
        
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка генерации quick replies для intro: {e}", exc_info=True)
        return {
            "success": False,
            "quick_replies": None
        }


@router.put("/scene/{user_id}/{character_id}/{scene_id}")
async def update_active_scene(
    user_id: int,
    character_id: str,
    scene_id: str,
    lang: str = "ru"
):
    """
    Обновить активную сцену для пользователя.
    Этот endpoint вызывается когда пользователь переключает сцену в UI.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        scene_id: ID новой сцены
        lang: Язык
        
    Returns:
        Intro текст новой сцены с quick replies
    """
    try:
        logger.info(f"[CHAT_API] Обновление активной сцены для user={user_id}, character={character_id}, scene={scene_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        chat_history.active_character = character
        
        # Получаем предыдущую сцену для этого персонажа
        previous_scene = None
        if hasattr(chat_history, 'memory_states') and character_id in chat_history.memory_states:
            previous_scene = chat_history.memory_states[character_id].get('active_scene_id')
        
        # 🎭 ПОЛУЧАЕМ РОЛЬ ДЛЯ КОНТЕКСТНОГО КЛЮЧА
        role_id = await db.get_user_role_for_character(user_id, character_id)
        
        # Создаем context_key с учетом роли
        from context_keys import get_character_context_key
        context_key = get_character_context_key(character_id, role_id)
        print(f"🎭 [CHAT_API] context_key для сцены: {context_key}", flush=True)
        
        # Обновляем активную сцену В ТРЕХ МЕСТАХ:
        # 1. Глобально (для обратной совместимости)
        chat_history.active_scene_id = scene_id
        
        # 2. В memory_states для context_key (ПРАВИЛЬНО - с ролью!)
        if not hasattr(chat_history, 'memory_states'):
            chat_history.memory_states = {}
        if context_key not in chat_history.memory_states:
            chat_history.memory_states[context_key] = {}
        chat_history.memory_states[context_key]['active_scene_id'] = scene_id
        
        # 3. Fallback для character_id (для обратной совместимости)
        if character_id not in chat_history.memory_states:
            chat_history.memory_states[character_id] = {}
        chat_history.memory_states[character_id]['active_scene_id'] = scene_id
        
        # ВАЖНО: Сохраняем изменения
        await db.save_chat_history(chat_history)
        
        print(f"✅ [CHAT_API] Активная сцена для {context_key} обновлена: {previous_scene} -> {scene_id}", flush=True)
        
        # Загружаем данные новой сцены
        from api.scenes import get_character_scenes
        scenes = await get_character_scenes(character_id, base_url="", lang=lang, user_id=user_id)
        scene = next((s for s in scenes if s.id == scene_id), None)
        
        if not scene:
            raise HTTPException(status_code=404, detail=f"Сцена {scene_id} не найдена")
        
        # Получаем intro_text
        intro_text = getattr(scene, 'intro_text', '')
        
        if not intro_text:
            # Fallback - пробуем получить из scene_variants
            scene_variants = character.get('scene_variants', {})
            variant = scene_variants.get(scene_id, {})
            intro_text = variant.get('intro_text', '')
        
        if not intro_text:
            character_name = character.get('name', 'Персонаж')
            intro_text = f"*{character_name} встречает вас*"
        
        # Генерируем quick replies для intro (асинхронно, не ждем завершения)
        quick_replies_data = None
        try:
            from models import ChatMessage
            temp_intro_message = ChatMessage(
                role="assistant",
                content=intro_text,
                timestamp=datetime.now()
            )
            
            # Временно добавляем сообщение для контекста генерации
            original_messages = chat_history.messages.copy() if hasattr(chat_history, 'messages') else []
            if not hasattr(chat_history, 'messages'):
                chat_history.messages = []
            chat_history.messages.append(temp_intro_message)
            
            ai_service = get_ai_service()
            if ai_service and hasattr(ai_service, 'quick_replies_generator'):
                try:
                    quick_replies = await asyncio.wait_for(
                        ai_service.quick_replies_generator.generate(chat_history, intro_text, lang),
                        timeout=10.0
                    )
                    if quick_replies:
                        # Проверяем, является ли пользователь админом
                        admin_ids_str = os.getenv('ADMIN_USER_IDS', '')
                        admin_ids = [int(aid.strip()) for aid in admin_ids_str.split(',') if aid.strip().isdigit()]
                        is_admin = user_id in admin_ids
                        
                        # Если админ, добавляем 4-й вариант
                        if is_admin:
                            quick_replies = ai_service.quick_replies_generator.add_admin_reply(quick_replies, lang)
                            logger.info(f"[CHAT_API] ⭐ Добавлен админский вариант для пользователя {user_id}")
                        
                        quick_replies_data = quick_replies.to_dict()
                except asyncio.TimeoutError:
                    logger.warning(f"[CHAT_API] Таймаут генерации quick replies для смены сцены")
            
            # Восстанавливаем оригинальные сообщения (не сохраняем временное)
            chat_history.messages = original_messages
            
        except Exception as e:
            logger.error(f"[CHAT_API] Ошибка генерации quick replies для смены сцены: {e}")
        
        return {
            "success": True,
            "scene_id": scene_id,
            "intro_text": intro_text,
            "quick_replies": quick_replies_data,
            "previous_scene": previous_scene
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка обновления активной сцены: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка обновления сцены: {str(e)}")


@router.get("/scene-intro/{user_id}/{character_id}/{scene_id}")
async def get_scene_intro(user_id: int, character_id: str, scene_id: str, lang: str = "ru"):
    """
    Получить intro текст для сцены с quick replies
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        scene_id: ID сцены
        lang: Язык
        
    Returns:
        Intro текст сцены с quick replies
    """
    try:
        logger.info(f"[CHAT_API] Запрос intro с quick replies для {character_id}/{scene_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # Загружаем сцены
        from api.scenes import get_character_scenes
        scenes = await get_character_scenes(character_id, base_url="", lang=lang, user_id=user_id)
        scene = next((s for s in scenes if s.id == scene_id), None)
        
        if not scene:
            raise HTTPException(status_code=404, detail=f"Сцена {scene_id} не найдена")
        
        # Получаем intro_text
        intro_text = getattr(scene, 'intro_text', '')
        
        if not intro_text:
            # Fallback - пробуем получить из scene_variants
            scene_variants = character.get('scene_variants', {})
            variant = scene_variants.get(scene_id, {})
            intro_text = variant.get('intro_text', '')
        
        if not intro_text:
            character_name = character.get('name', 'Персонаж')
            intro_text = f"*{character_name} встречает вас*"
        
        # Генерируем quick replies для intro
        quick_replies_data = None
        try:
            # Создаем chat_history с intro сообщением для генерации quick replies
            chat_history = await db.get_chat_history(user_id, characters)
            chat_history.active_character = character
            chat_history.active_scene_id = scene_id
            
            # Добавляем временное intro сообщение для контекста генерации
            from models import ChatMessage
            temp_intro_message = ChatMessage(
                role="assistant",
                content=intro_text,
                timestamp=datetime.now()
            )
            
            # Временно добавляем сообщение в историю для генерации
            original_messages = chat_history.messages.copy() if hasattr(chat_history, 'messages') else []
            if not hasattr(chat_history, 'messages'):
                chat_history.messages = []
            chat_history.messages.append(temp_intro_message)
            
            ai_service = get_ai_service()
            if ai_service and hasattr(ai_service, 'quick_replies_generator'):
                # Генерация с таймаутом
                try:
                    # Используем язык из параметра lang endpoint'а
                    quick_replies = await asyncio.wait_for(
                        ai_service.quick_replies_generator.generate(chat_history, intro_text, lang),
                        timeout=10.0
                    )
                    if quick_replies:
                        # Проверяем, является ли пользователь админом
                        admin_ids_str = os.getenv('ADMIN_USER_IDS', '')
                        admin_ids = [int(aid.strip()) for aid in admin_ids_str.split(',') if aid.strip().isdigit()]
                        is_admin = user_id in admin_ids
                        
                        # Если админ, добавляем 4-й вариант
                        if is_admin:
                            quick_replies = ai_service.quick_replies_generator.add_admin_reply(quick_replies, lang)
                            logger.info(f"[CHAT_API] ⭐ Добавлен админский вариант для пользователя {user_id}")
                        
                        quick_replies_data = quick_replies.to_dict()
                        logger.info(f"[CHAT_API] Quick replies сгенерированы для intro: {[r['text'] for r in quick_replies_data['replies']]}")
                except asyncio.TimeoutError:
                    logger.warning(f"[CHAT_API] Таймаут генерации quick replies для intro")
            
            # Восстанавливаем оригинальные сообщения (не сохраняем временное)
            chat_history.messages = original_messages
            
        except Exception as e:
            logger.error(f"[CHAT_API] Ошибка генерации quick replies для intro: {e}", exc_info=True)
        
        return {
            "success": True,
            "intro_text": intro_text,
            "character_id": character_id,
            "scene_id": scene_id,
            "quick_replies": quick_replies_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка получения intro: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка получения intro: {str(e)}")


@router.get("/telegram-image/{file_id}")
async def get_telegram_image_url(file_id: str):
    """
    Получить свежий URL для Telegram file_id
    
    URL из Telegram имеет ограниченное время жизни (~1 час)
    Этот endpoint конвертирует file_id в свежий URL для ленивой загрузки изображений
    
    Args:
        file_id: Telegram file_id
        
    Returns:
        Свежий URL изображения
    """
    try:
        from telegram_image_storage import telegram_storage
        
        fresh_url = await telegram_storage.get_file_url(file_id)
        
        if not fresh_url:
            raise HTTPException(status_code=404, detail="Image not found in Telegram")
        
        logger.info(f"[CHAT_API] Конвертирован file_id={file_id} в свежий URL")
        
        return {
            "success": True,
            "url": fresh_url,
            "file_id": file_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка получения URL из Telegram для file_id={file_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка получения изображения: {str(e)}")


@router.get("/lewdness-history/{user_id}/{character_id}")
async def get_lewdness_history(
    user_id: int,
    character_id: str,
    scene_id: Optional[str] = None,
    limit: int = 50
):
    """
    Получить историю изменений lewdness
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        scene_id: ID сцены (опционально, для фильтрации)
        limit: Максимальное количество записей
        
    Returns:
        История изменений lewdness
    """
    try:
        logger.info(f"[CHAT_API] Запрос истории lewdness для {user_id}/{character_id}")
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # 🎭 КРИТИЧЕСКИ ВАЖНО: Получаем роль пользователя
        role_id = await db.get_user_role_for_character(user_id, character_id)
        print(f"🎭 [LEWDNESS_API] Роль пользователя для {character_id}: {role_id}", flush=True)
        
        # Загружаем историю чата
        chat_history = await db.get_chat_history(user_id, characters)
        
        # Получаем историю lewdness
        lewdness_history = getattr(chat_history, 'lewdness_history', [])
        print(f"📋 [LEWDNESS_API] lewdness_history из chat_history: {len(lewdness_history)} записей", flush=True)
        
        # ВАЖНО: Фильтруем по character_id (история для конкретного персонажа)
        lewdness_history = [
            entry for entry in lewdness_history 
            if entry.get('character_id') == character_id
        ]
        print(f"📋 [LEWDNESS_API] После фильтрации по character_id={character_id}: {len(lewdness_history)} записей", flush=True)
        
        # 🎭 НОВОЕ: Фильтруем по role_id (разделяем историю между ролями!)
        if role_id:
            lewdness_history = [
                entry for entry in lewdness_history 
                if entry.get('role_id') == role_id
            ]
            print(f"🎭 [LEWDNESS_API] После фильтрации по role_id={role_id}: {len(lewdness_history)} записей", flush=True)
        
        # Фильтруем по сцене если указана
        if scene_id:
            lewdness_history = [
                entry for entry in lewdness_history 
                if entry.get('scene_id') == scene_id
            ]
            print(f"📋 [LEWDNESS_API] После фильтрации по scene_id={scene_id}: {len(lewdness_history)} записей", flush=True)
        
        # Ограничиваем количество записей
        lewdness_history = lewdness_history[-limit:]
        
        return {
            "success": True,
            "history": lewdness_history,
            "total": len(lewdness_history)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[CHAT_API] Ошибка получения истории lewdness: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка получения истории lewdness: {str(e)}")
