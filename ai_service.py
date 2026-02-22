"""
Refactored AI Service
Main service for AI interactions through OpenRouter API.
"""
import logging
from typing import List, Dict, Any, Optional, Tuple, Callable
from datetime import datetime

from ai_service_modules.openrouter_client import OpenRouterClient
from ai_service_modules.prompt_builder import PromptBuilder
from ai_service_modules.character_context_builder import CharacterContextBuilder
from ai_service_modules.insight_evaluator import InsightEvaluator
from ai_service_modules.story_generator import StoryGenerator
from ai_service_modules.image_prompt_parser import extract_image_prompt
from ai_service_modules.chat_logger import log_chat_history
from ai_service_modules import memory_manager
from ai_service_modules.audio_transcription import AudioTranscriptionService
from ai_service_modules.text_to_speech import TextToSpeechService
from ai_service_modules.prompt_cache_manager import get_cache_manager
from translation_helper import detect_user_language, get_language_instruction
from lewdness_system import lewdness_manager

from config import OPENROUTER_API_KEY, OPENROUTER_URL, MODEL_ID, MAX_TOKENS, MAX_HISTORY, REPLICATE_API_TOKEN
from models import ChatHistory, ChatMessage
from utils import format_error_message
from network_service import network


logger = logging.getLogger(__name__)


class AIService:
    """Refactored AI Service with separated responsibilities."""

    def __init__(self):
        # Initialize API client
        self.api_client = OpenRouterClient(
            api_key=OPENROUTER_API_KEY,
            api_url=OPENROUTER_URL,
            model_id=MODEL_ID,
            max_tokens=MAX_TOKENS
        )

        # Initialize memory manager
        self.memory_manager = memory_manager.MemoryManager()

        # Initialize specialized services
        self.context_builder = CharacterContextBuilder(
            memory_manager=self.memory_manager,
            network_service=network
        )
        self.prompt_builder = PromptBuilder()
        self.insight_evaluator = InsightEvaluator(self.api_client)
        self.story_generator = StoryGenerator(self.api_client)
        
        # Initialize quick replies generator
        from quick_replies_system import QuickRepliesGenerator
        self.quick_replies_generator = QuickRepliesGenerator(self.api_client)
        logger.info("[AI_SERVICE] Инициализирован генератор быстрых ответов")
        
        # Initialize transcription service
        self.transcription_service = None
        if REPLICATE_API_TOKEN:
            self.transcription_service = AudioTranscriptionService(REPLICATE_API_TOKEN)
            logger.info("[AI_SERVICE] Инициализирован сервис транскрипции аудио")
        else:
            logger.warning("[AI_SERVICE] REPLICATE_API_TOKEN не найден, сервис транскрипции недоступен")

        # Initialize text-to-speech service
        self.tts_service = None
        if REPLICATE_API_TOKEN:
            self.tts_service = TextToSpeechService(REPLICATE_API_TOKEN)
            logger.info("[AI_SERVICE] Инициализирован сервис синтеза речи (TTS)")
        else:
            logger.warning("[AI_SERVICE] REPLICATE_API_TOKEN не найден, сервис TTS недоступен")

        # Keep max_history for backwards compatibility
        self.max_history = MAX_HISTORY

    # Legacy attributes for backwards compatibility
    api_key = OPENROUTER_API_KEY

    async def _prepare_messages(self, chat_history: ChatHistory) -> List[Dict[str, str]]:
        """Refactored message preparation using specialized builders."""
        try:
            # Build character context
            character_context = await self.context_builder.build_context(chat_history)

            # Build user override
            user_override = chat_history.user_style_override or ""

            # Create prompt context
            from ai_service_modules.prompt_builder import PromptContext
            prompt_context = PromptContext.from_chat_history(
                chat_history, character_context
            )
            prompt_context.user_override = user_override

            # Build final prompt
            underwear_description = self.prompt_builder.get_underwear_description(
                character_context.character
            )
            system_prompt = self.prompt_builder.build_system_prompt(
                prompt_context, underwear_description
            )

            # 💾 КЕШИРОВАНИЕ: Используем cache manager для подготовки сообщений
            cache_manager = get_cache_manager()
            character_id = character_context.character.get('id', 'unknown')
            
            # Подготавливаем сообщения с кешированием системного промпта
            messages, is_cache_hit = cache_manager.prepare_messages_with_cache(
                system_prompt=system_prompt,
                conversation_messages=character_context.message_history,
                character_id=character_id
            )
            
            # Логируем экономию токенов
            if is_cache_hit:
                tokens_saved = cache_manager.estimate_tokens_saved(
                    len(system_prompt), is_cache_hit
                )
                logger.info(f"💾 [CACHE] Экономия ~{tokens_saved} токенов благодаря кешированию")
            
            # Периодически логируем общую статистику кеша (каждые 10 запросов)
            stats = cache_manager.get_cache_stats()
            if (stats['cache_hits'] + stats['cache_misses']) % 10 == 0:
                cache_manager.log_cache_stats()

            logger.info(f"[MSG_PREP] Prepared {len(messages)} messages for chat {chat_history.chat_id}")
            return messages

        except Exception as e:
            logger.error(f"Error preparing messages: {e}")
            # Fallback behavior
            character = chat_history.active_character
            fallback_prompt = character.get("style", "You are an AI assistant.") if character else "You are an AI assistant."
            return [{"role": "system", "content": fallback_prompt}] + chat_history.get_recent_messages(self.max_history)
    
    async def _make_api_request(
        self, 
        messages: List[Dict[str, str]], 
        temperature: float = 0.8, 
        model_settings: Optional[Dict[str, Any]] = None,
        user_id: Optional[str] = None,
        is_premium: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        is_analyzer: bool = False
    ) -> Optional[str]:
        """
        Legacy method for backwards compatibility - with Langfuse integration.
        
        Args:
            messages: Сообщения для модели
            temperature: Температура генерации
            model_settings: Настройки модели персонажа
            user_id: ID пользователя для Langfuse трекинга
            is_premium: Премиум статус пользователя
            metadata: Дополнительные метаданные
            is_analyzer: Флаг для анализаторов - игнорирует premium логику
        """
        return await self.api_client.make_request(
            messages, 
            temperature, 
            model_settings,
            user_id=user_id,
            is_premium=is_premium,
            metadata=metadata,
            is_analyzer=is_analyzer
        )

    async def _update_lewdness_level(self, chat_history: ChatHistory, user_message: str, role_id: Optional[str] = None):
        """
        Обновляет уровень lewdness с помощью новой модульной системы анализа.
        ВАЖНО: Сохраняет lewdness отдельно для каждого персонажа+сцены.
        
        Args:
            chat_history: История чата
            user_message: Сообщение пользователя
            role_id: Роль пользователя (ОБЯЗАТЕЛЬНО для разделения lewdness по ролям)
        """
        print(f"🔄 [LEWDNESS] НАЧАЛО _update_lewdness_level", flush=True)
        import time
        lewdness_start = time.time()
        
        try:
            # Импортируем систему сохранения lewdness
            from lewdness_system.lewdness_persistence import lewdness_persistence

            # Получаем данные для анализа
            user_id = chat_history.chat_id  # chat_id это и есть user_id
            character_id = chat_history.active_character.get('id') if chat_history.active_character else ""
            scene_id = getattr(chat_history, 'active_scene_id', None)
            
            # Проверяем базовый уровень lewdness для текущей сцены
            base_lewdness = 0
            if chat_history.active_character and scene_id:
                scene_variants = chat_history.active_character.get('scene_variants', {})
                if scene_id in scene_variants:
                    variant = scene_variants[scene_id]
                    base_lewdness = variant.get('personality_override', {}).get('lewdness_base_level', 0)
            
            # ВАЖНО: Сохраняем старое значение ИЗ ПАМЯТИ ПЕРСОНАЖА, а не из глобального атрибута
            # Используем переданный role_id (важно для корректного разделения по ролям)
            if role_id is None:
                role_id = getattr(chat_history, 'current_role_id', None)
                print(f"⚠️ [LEWDNESS] role_id не передан, взят из chat_history: {role_id}", flush=True)
            else:
                print(f"✅ [LEWDNESS] role_id получен из параметра: {role_id}", flush=True)
            
            old_lewdness = lewdness_persistence.load_lewdness_from_memory(
                chat_history, character_id, scene_id, base_lewdness, role_id=role_id
            )
            print(f"📥 [LEWDNESS] old_lewdness из памяти персонажа: {old_lewdness}", flush=True)
            
            # НОВОЕ: Проверяем, это ли админский быстрый ответ
            is_admin_quick_reply = user_message.strip().startswith('⭐')
            if is_admin_quick_reply:
                print(f"⭐ [ADMIN_REPLY] Обнаружен админский быстрый ответ!", flush=True)
                logger.info(f"⭐ [ADMIN_REPLY] Обнаружен админский быстрый ответ: '{user_message}'")
                # Применяем фиксированный бонус +5 и выходим из функции
                admin_bonus = 5
                new_lewdness = min(100, old_lewdness + admin_bonus)
                chat_history.lewdness_level = new_lewdness
                
                # Сохраняем в историю
                from lewdness_system.lewdness_persistence import lewdness_persistence
                character_id = chat_history.active_character.get('id') if chat_history.active_character else ""
                scene_id = getattr(chat_history, 'active_scene_id', None)
                lewdness_persistence.save_lewdness_to_memory(chat_history, character_id, scene_id, new_lewdness, role_id=role_id)
                
                # Добавляем в историю изменений
                history_entry = {
                    'timestamp': datetime.now().isoformat(),
                    'message': user_message[:100],
                    'old_lewdness': old_lewdness,
                    'new_lewdness': new_lewdness,
                    'delta': admin_bonus,
                    'character_id': character_id,
                    'scene_id': scene_id,
                    'role_id': role_id,  # 🎭 ДОБАВЛЕНО: роль для фильтрации истории
                    'is_admin_reply': True
                }
                history = chat_history.lewdness_history
                history.append(history_entry)
                if len(history) > 50:
                    history = history[-50:]
                chat_history.lewdness_history = history
                
                print(f"⭐ [ADMIN_REPLY] Lewdness: {old_lewdness}% + {admin_bonus}% = {new_lewdness}%", flush=True)
                logger.info(f"⭐ [ADMIN_REPLY] Применён админский бонус +{admin_bonus}: {old_lewdness} -> {new_lewdness}")
                return  # Выходим, не делая обычный расчёт
            
            # ОТЛАДКА: Логируем состояние scene_id
            logger.info(f"🔍 [LEWDNESS_DEBUG] scene_id = '{scene_id}', character_id = '{character_id}'")
            logger.info(f"🔍 [LEWDNESS_DEBUG] base_lewdness = {base_lewdness}")
            
            # Формируем данные сессии
            session_data = {
                'start_time': getattr(chat_history, 'session_start_time', datetime.now().timestamp()),
                'message_count': len(chat_history.messages),
                'last_interaction_time': datetime.now().timestamp()
            }
            
            # Формируем исторические данные (базовые)
            history_data = {
                'selected_scenes': getattr(chat_history, 'scene_history', []),
                'positive_responses': getattr(chat_history, 'positive_responses', 0),
                'negative_responses': getattr(chat_history, 'negative_responses', 0),
                'ignored_responses': getattr(chat_history, 'ignored_responses', 0),
                'characters': {
                    character_id: {
                        'visit_count': getattr(chat_history, 'visit_count', 0),
                        'total_messages': len(chat_history.messages)
                    }
                } if character_id else {},
                'image_preferences': {
                    'intimate_poses_count': getattr(chat_history, 'intimate_poses_count', 0),
                    'adult_content_count': getattr(chat_history, 'adult_content_count', 0),
                    'total_images_viewed': getattr(chat_history, 'total_images_viewed', 0)
                }
            }
            
            # НОВОЕ: Загружаем сохраненный lewdness для этого персонажа и сцены
            saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
                chat_history, character_id, scene_id, base_lewdness, role_id=role_id
            )
            
            # Используем максимум из сохраненного lewdness и базового уровня сцены
            previous_lewdness = max(saved_lewdness, base_lewdness)
            
            logger.info(f"📥 [LEWDNESS_PERSISTENCE] Загружен lewdness={saved_lewdness}, база сцены={base_lewdness}, итого={previous_lewdness}")
            
            # Определяем премиум статус и уровень доверия
            user_is_premium = getattr(chat_history, 'user_is_premium', False)
            trust_level = getattr(chat_history, 'trust_level', 0)
            
            # Вычисляем новый уровень lewdness (теперь возвращает tuple с причиной)
            new_lewdness, reason_data = await lewdness_manager.calculate_lewdness(
                user_message=user_message,
                user_id=user_id,
                character_id=character_id,
                scene_id=scene_id,
                session_data=session_data,
                history_data=history_data,
                previous_lewdness=previous_lewdness,
                user_is_premium=user_is_premium,
                trust_level=trust_level
            )
            
            # Убеждаемся что lewdness не ниже базового уровня сцены
            final_lewdness = max(new_lewdness, base_lewdness)
            
            # НОВОЕ: Сохраняем lewdness в память персонажа
            lewdness_persistence.save_lewdness_to_memory(
                chat_history, character_id, scene_id, final_lewdness, role_id=role_id
            )
            
            # 🔧 ИСПРАВЛЕНИЕ: Обновляем ГЛОБАЛЬНЫЙ lewdness только если это текущий активный персонаж
            # Это предотвращает утечку lewdness между персонажами
            current_char_id = chat_history.active_character.get('id') if chat_history.active_character else None
            if current_char_id == character_id:
                chat_history.lewdness_level = final_lewdness
                print(f"💾 [LEWDNESS] Обновлен ГЛОБАЛЬНЫЙ lewdness={final_lewdness} для активного персонажа {character_id}", flush=True)
            else:
                print(f"⚠️ [LEWDNESS] НЕ обновляем глобальный lewdness - персонаж {character_id} не активен (активен: {current_char_id})", flush=True)
            
            # НОВОЕ: Сохраняем в историю изменений lewdness с причиной
            if final_lewdness != old_lewdness:
                history_entry = {
                    'timestamp': datetime.now().isoformat(),
                    'message': user_message,
                    'old_lewdness': old_lewdness,
                    'new_lewdness': final_lewdness,
                    'delta': final_lewdness - old_lewdness,
                    'character_id': character_id,
                    'scene_id': scene_id,
                    'role_id': role_id,
                    'reason': reason_data  # 📝 НОВОЕ: причина изменения
                }
                
                # ВАЖНО: Получаем список, изменяем, присваиваем обратно через setter
                history = chat_history.lewdness_history  # getter
                history.append(history_entry)
                
                # Храним максимум 50 последних записей
                if len(history) > 50:
                    history = history[-50:]
                    print(f"🗑️ [LEWDNESS_HISTORY] Обрезана до последних 50 записей", flush=True)
                
                chat_history.lewdness_history = history  # setter сохранит в memory_states
                print(f"💾 [LEWDNESS_HISTORY] Добавлена запись: {old_lewdness}% → {final_lewdness}% (delta: {final_lewdness - old_lewdness}%)", flush=True)
                print(f"� [LEWDNESS_HISTORY] Всего записей в истории: {len(history)}", flush=True)
                
                # Логируем изменение
                level_name = lewdness_manager.get_level_name(final_lewdness)
                logger.info(f"🔥 [LEWDNESS] Обновление уровня: {old_lewdness} -> {final_lewdness} ({level_name})")
                logger.info(f"💾 [LEWDNESS_PERSISTENCE] Сохранен lewdness={final_lewdness} для {character_id}_{scene_id}")
                if base_lewdness > 0:
                    logger.info(f"🎭 [LEWDNESS] База сцены учтена: {base_lewdness}")
                print(f"🔥 Lewdness обновлён: {old_lewdness} -> {final_lewdness} ({level_name})", flush=True)
            
        except Exception as e:
            print(f"❌ [LEWDNESS] Ошибка обновления уровня lewdness: {e}", flush=True)
            logger.error(f"❌ [LEWDNESS] Ошибка обновления уровня lewdness: {e}")
            # В случае ошибки оставляем предыдущий уровень
            pass
        
        print(f"⏱️ [LEWDNESS] ПОЛНОЕ время _update_lewdness_level: {time.time() - lewdness_start:.2f}с", flush=True)

    def _check_for_explicit_request(self, message: str) -> bool:
        """
        DEPRECATED: Старая логика проверки откровенных запросов.
        Заменена на модульную систему lewdness анализа.
        
        Проверяет, содержит ли сообщение эротические/откровенные запросы.
        Возвращает True, если обнаружены соответствующие ключевые слова.
        """
        explicit_keywords = [
            # Части тела
            'попу', 'попа', 'поп', 'попку', 'попкой', 'попе',
            'грудь', 'груди', 'грудью',
            'сиськи', 'сиськами', 'сись', 'титьки', 'титьку', 'титьками',
            'киску', 'киска', 'письку', 'писька',
            'трусы', 'трусики', 'белье', 'белья',
            'голая', 'голой', 'голую', 'раздеться', 'раздевайся',
            'обнажен', 'обнаженн', 'naked', 'nude',
            # Позы
            'раком', 'догги', 'doggystyle',
            'на четверень', 'четверенька',
            'широко ноги', 'раздвинь ноги', 'раздвинуть ноги',
            # Действия
            'пошл', 'секс', 'трах', 'ебл', 'еби',
            'минет', 'отсос', 'blow',
            'мастурб', 'дрочи', 'подрочи',
        ]
        
        message_lower = message.lower()
        for keyword in explicit_keywords:
            if keyword in message_lower:
                logger.info(f"Обнаружен откровенный запрос: найдено ключевое слово '{keyword}'")
                return True
        return False

    def _format_underwear_description(self, underwear_obj: Dict) -> str:
        """Форматирует описание белья из объекта в строку для промпта."""
        if not underwear_obj:
            return "default black lace underwear"
        
        type_desc = underwear_obj.get("type", "")
        color_desc = underwear_obj.get("color", "")
        details = underwear_obj.get("details", [])
        materials = underwear_obj.get("materials", "")
        
        desc_parts = []
        if type_desc:
            desc_parts.append(type_desc)
        if color_desc:
            desc_parts.append(color_desc)
        if details:
            desc_parts.append(", ".join(details))
        if materials:
            desc_parts.append(materials)
        
        return ", ".join(desc_parts)

    async def generate_response_with_image_prompt(self, chat_history: ChatHistory, user_message: str, role_id: Optional[str] = None) -> Tuple[str, Optional[str]]:
        print(f"🚀 [POSE_SYSTEM] === НАЧАЛО ОБРАБОТКИ ЗАПРОСА НА ИЗОБРАЖЕНИЕ ===", flush=True)
        print(f"👤 [POSE_SYSTEM] Сообщение пользователя: '{user_message}'", flush=True)
        print(f"🎭 [POSE_SYSTEM] Роль пользователя: {role_id}", flush=True)
        
        # 1. Получаем основной ответ от AI (lewdness обновляется внутри generate_response)
        print(f"🤖 [POSE_SYSTEM] Отправляю запрос к AI...", flush=True)
        full_response = await self.generate_response(chat_history, user_message, role_id=role_id)

        if not full_response:
            logger.error(f"❌ [POSE_SYSTEM] AI не дал ответа!")
            return format_error_message("empty_response"), None

        logger.info(f"📨 [POSE_SYSTEM] Получен ответ от AI: '{full_response}'")
        
        # Извлекаем промпт для изображения
        cleaned_response, image_prompt = extract_image_prompt(full_response)

        if image_prompt:
            logger.info(f"🎨 [POSE_SYSTEM] ✅ ИЗВЛЕЧЕН ПРОМПТ ДЛЯ ИЗОБРАЖЕНИЯ: '{image_prompt}'")
            # Обновляем сохраненное сообщение ассистента, чтобы оно не содержало тег
            if chat_history.messages and chat_history.messages[-1].role == "assistant":
                chat_history.messages[-1].content = cleaned_response
                logger.info(f"💾 [POSE_SYSTEM] Обновил историю сообщений без тега IMG")
                # Обновляем память с очищенным ответом (без тега IMG)
                await self.memory_manager.update_memory_after_image_prompt(chat_history, cleaned_response)
                logger.info(f"🧠 [POSE_SYSTEM] Обновил память AI без тега IMG")
        else:
            logger.info(f"📝 [POSE_SYSTEM] AI не запросил изображение в этом ответе")

        logger.info(f"✅ [POSE_SYSTEM] === ОБРАБОТКА ЗАВЕРШЕНА ===")
        return cleaned_response, image_prompt

    async def generate_response(self, chat_history: ChatHistory, user_message: str, role_id: Optional[str] = None) -> str:
        """
        Генерирует ответ AI на сообщение пользователя
        
        Args:
            chat_history: История чата
            user_message: Сообщение пользователя
            role_id: Роль пользователя в мире (для разделения памяти и контекста)
        """
        import time
        import asyncio
        print(f"🚀 [PERF] === НАЧАЛО generate_response ===", flush=True)
        print(f"🎭 [ROLE] role_id получен: {role_id}", flush=True)
        
        # НОВОЕ: Запускаем lewdness анализ в фоне (не ждём завершения)
        print(f"🔄 [PERF] Запускаю lewdness анализ В ФОНЕ...", flush=True)
        
        # Помечаем что анализ идёт
        chat_history.lewdness_analyzing = True
        
        # Создаём фоновую задачу для обновления lewdness с callback
        async def update_lewdness_with_callback():
            try:
                await self._update_lewdness_level(chat_history, user_message, role_id=role_id)
            finally:
                # Сбрасываем флаг после завершения (успешного или нет)
                chat_history.lewdness_analyzing = False
                print(f"✅ [PERF] Lewdness анализ ЗАВЕРШЁН в фоне", flush=True)
        
        lewdness_task = asyncio.create_task(update_lewdness_with_callback())
        
        # ВАЖНО: Сохраняем ссылку на задачу чтобы дождаться её завершения в конце
        chat_history._lewdness_task = lewdness_task
        
        step_start = time.time()
        # Определяем язык сообщения пользователя
        detected_language = detect_user_language(user_message)
        language_instruction = get_language_instruction(detected_language)
        logger.info(f"[LANGUAGE] Detected language: {detected_language} for message: '{user_message[:50]}...'")
        print(f"⏱️ [PERF] Определение языка: {time.time() - step_start:.2f}с", flush=True)
        
        # Добавляем языковую инструкцию к user_override
        original_override = chat_history.user_style_override or ""
        chat_history.user_style_override = f"{language_instruction}\n{original_override}".strip()
        
        # Добавляем сообщение пользователя в историю (с role_id для разделения памяти)
        user_msg = ChatMessage(role="user", content=user_message, timestamp=datetime.now())
        chat_history.add_message(user_msg, role_id=role_id)
        
        # ВАЖНО: Сохраняем current_role_id для использования в context_builder
        chat_history.current_role_id = role_id
        print(f"💾 [ROLE] Сохранен current_role_id={role_id} в chat_history", flush=True)
        
        step_start = time.time()
        # Подготавливаем сообщения для API
        messages = await self._prepare_messages(chat_history)
        print(f"⏱️ [PERF] Подготовка сообщений: {time.time() - step_start:.2f}с", flush=True)
        
        # Восстанавливаем оригинальный user_override
        chat_history.user_style_override = original_override
        
        # Получаем настройки модели персонажа
        model_settings = None
        if chat_history.active_character:
            model_settings = chat_history.active_character.get("ai_text_generation_settings")
        
        step_start = time.time()
        
        # 📊 LANGFUSE: Собираем метаданные для отслеживания
        langfuse_metadata = {}
        if chat_history.active_character:
            langfuse_metadata['character_id'] = chat_history.active_character.get('id')
            langfuse_metadata['character_name'] = chat_history.active_character.get('name')
        if hasattr(chat_history, 'active_scene_id') and chat_history.active_scene_id:
            langfuse_metadata['scene_id'] = chat_history.active_scene_id
        if role_id:
            langfuse_metadata['role_id'] = role_id
        
        # Делаем запрос к API с настройками модели персонажа и Langfuse трекингом
        response = await self._make_api_request(
            messages, 
            model_settings=model_settings,
            user_id=str(chat_history.chat_id),  # ID пользователя для Langfuse
            is_premium=getattr(chat_history, 'user_is_premium', False),  # Премиум статус
            metadata=langfuse_metadata  # Метаданные о персонаже, сцене и роли
        )
        print(f"⏱️ [PERF] API запрос к модели: {time.time() - step_start:.2f}с", flush=True)
        
        if response:
            corrected_response = response
            
            # ДИАГНОСТИКА: Логируем кто ответил и что ответил
            char_name = chat_history.active_character.get('name', 'Unknown') if chat_history.active_character else 'No Character'
            char_id = chat_history.active_character.get('id', 'unknown') if chat_history.active_character else 'none'
            logger.info(f"[AI_RESPONSE] Chat {chat_history.chat_id} | Character: {char_name} (ID: {char_id})")
            logger.info(f"[AI_RESPONSE] Response preview: {corrected_response[:200]}...")
            
            # Добавляем ответ в историю (с role_id для согласованности)
            assistant_msg = ChatMessage(
                role="assistant", 
                content=corrected_response, 
                timestamp=datetime.now()
            )
            chat_history.add_message(assistant_msg, role_id=role_id)
            
            step_start = time.time()
            # Обновляем LangChain память
            await self.memory_manager.update_memory_after_response(chat_history, user_message, corrected_response)
            print(f"⏱️ [PERF] Обновление памяти: {time.time() - step_start:.2f}с", flush=True)
            
            # ВАЖНО: Ждём завершения lewdness анализа чтобы finally выполнился и флаг сбросился
            if hasattr(chat_history, '_lewdness_task'):
                try:
                    await chat_history._lewdness_task
                    print(f"✅ [PERF] Дождались завершения lewdness задачи", flush=True)
                except Exception as e:
                    print(f"⚠️ [PERF] Ошибка при ожидании lewdness задачи: {e}", flush=True)
            
            # Сохраняем историю в лог
            log_chat_history(chat_history)
            
            return corrected_response
        else:
            return format_error_message("empty_response")
    
    async def regenerate_response(self, chat_history: ChatHistory) -> str:
        """
        Перегенерирует ответ AI (удаляет последний ответ и генерирует новый)
        """
        # Удаляем последний ответ ассистента
        chat_history.remove_last_assistant_message()
        
        # Генерируем новый ответ
        return await self.generate_response(chat_history, chat_history.last_user_message)
    
    async def test_connection(self) -> bool:
        """Тестирует соединение с OpenRouter API"""
        try:
            test_messages = [
                {"role": "system", "content": "Ты тестовый бот."},
                {"role": "user", "content": "Привет"}
            ]
            
            response = await self._make_api_request(test_messages)
            return response is not None
        except Exception as e:
            logger.error(f"Ошибка при тестировании соединения: {e}")
            return False

    async def close(self):
        """Закрывает API client и сервис транскрипции"""
        await self.api_client.close()
        if self.transcription_service:
            await self.transcription_service.close()

    async def evaluate_user_insight(self, chat_history: ChatHistory, user_message: str, game_mode: dict) -> Tuple[bool, str]:
        """Оценивает, понял ли пользователь намек. Delegates to InsightEvaluator."""
        return await self.insight_evaluator.evaluate_insight(chat_history, user_message, game_mode)

    async def generate_story(self, game_mode: Dict) -> Optional[str]:
        """Генерирует уникальную историю для персонажа. Delegates to StoryGenerator."""
        return await self.story_generator.generate_story(game_mode)

    async def translate_to_english(self, text: str) -> str:
        """Переводит короткий текст на английский для использования в промптах изображений."""
        if not text:
            return ""
        
        # Просто вернем текст, если он уже на английском (упрощенная проверка)
        try:
            text.encode('ascii')
            logger.info(f"Текст '{text}' уже на английском, перевод не требуется.")
            return text
        except UnicodeEncodeError:
            pass # Текст содержит не-ASCII символы, требуется перевод

        prompt = f'Translate the following Russian phrase into a concise, descriptive English phrase for an image generation prompt. Output ONLY the English translation, without any introduction or explanation. The phrase is: "{text}"'
        messages = [{"role": "user", "content": prompt}]

        translated_text = await self._make_api_request(messages, temperature=0.1)

        if translated_text:
             # Дополнительная очистка от кавычек или лишних фраз
            cleaned_text = translated_text.strip().strip('"')
            logger.info(f"Перевод фразы '{text}' -> '{cleaned_text}'")
            return cleaned_text
        
        logger.warning(f"Не удалось перевести текст '{text}'. Используется оригинал.")
        return text # Возвращаем оригинал в случае ошибки

    async def transcribe_audio(
        self,
        audio_file_path: str,
        language: Optional[str] = None,
        response_format: str = "text",
        temperature: float = 0.0,
        timestamp_granularities: Optional[list] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[Dict]:
        """
        Транскрибирует аудио файл используя GPT-4o через Replicate API
        
        Args:
            audio_file_path: Путь к аудио файлу (локальный или URL)
            language: Код языка (например, 'ru', 'en'). Авто-определение если None
            response_format: Формат вывода ('text', 'json', 'verbose_json')
            temperature: Температура сэмплирования (0.0-1.0)
            timestamp_granularities: Список типов временных меток ['word', 'segment']
            progress_callback: Функция обратного вызова для прогресса
            
        Returns:
            Dict с результатом транскрипции или None если ошибка
        """
        if not self.transcription_service:
            logger.error("[TRANSCRIPTION] Сервис транскрипции недоступен - отсутствует REPLICATE_API_TOKEN")
            return None
        
        return await self.transcription_service.transcribe_audio(
            audio_file_path=audio_file_path,
            language=language,
            response_format=response_format,
            temperature=temperature,
            timestamp_granularities=timestamp_granularities,
            progress_callback=progress_callback
        )

    async def transcribe_voice_message(
        self,
        voice_file_path: str,
        user_language: str = "ru",
        include_timestamps: bool = False,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Транскрибирует голосовое сообщение с упрощенным интерфейсом
        
        Args:
            voice_file_path: Путь к файлу голосового сообщения
            user_language: Код языка пользователя
            include_timestamps: Включать ли временные метки
            progress_callback: Функция обратного вызова для прогресса
            
        Returns:
            Транскрибированный текст или None если ошибка
        """
        if not self.transcription_service:
            logger.error("[TRANSCRIPTION] Сервис транскрипции недоступен - отсутствует REPLICATE_API_TOKEN")
            return None
        
        return await self.transcription_service.transcribe_voice_message(
            voice_file_path=voice_file_path,
            user_language=user_language,
            include_timestamps=include_timestamps,
            progress_callback=progress_callback
        )

    async def get_supported_audio_formats(self) -> list:
        """Получает список поддерживаемых аудио форматов для транскрипции"""
        if not self.transcription_service:
            return []
        
        return await self.transcription_service.get_supported_formats()

    async def is_supported_audio_format(self, file_path: str) -> bool:
        """Проверяет, поддерживается ли формат аудио файла для транскрипции"""
        if not self.transcription_service:
            return False
        
        return await self.transcription_service.is_supported_format(file_path)

    def is_transcription_available(self) -> bool:
        """Проверяет, доступен ли сервис транскрипции"""
        return self.transcription_service is not None

    async def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        emotion: Optional[str] = None,
        speed: Optional[float] = None,
        pitch: Optional[int] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Синтезирует речь из текста используя Minimax Speech-02-HD
        
        Args:
            text: Текст для преобразования в речь (макс 5000 символов)
            voice_id: ID голоса (по умолчанию: Wise_Woman)
            emotion: Эмоция для речи (auto, neutral, happy, sad, angry, etc.)
            speed: Скорость речи (0.5-2.0, по умолчанию: 1.0)
            pitch: Высота тона (-12 до +12, по умолчанию: 0)
            progress_callback: Функция обратного вызова для прогресса
            
        Returns:
            URL к сгенерированному аудио файлу или None если ошибка
        """
        if not self.tts_service:
            logger.error("[TTS] Сервис TTS недоступен - отсутствует REPLICATE_API_TOKEN")
            return None
        
        return await self.tts_service.synthesize_speech(
            text=text,
            voice_id=voice_id,
            emotion=emotion,
            speed=speed,
            pitch=pitch,
            progress_callback=progress_callback
        )

    async def synthesize_character_speech(
        self,
        text: str,
        character_name: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Синтезирует речь для персонажа с подходящим голосом и эмоцией
        
        Args:
            text: Текст для преобразования в речь
            character_name: Имя персонажа для выбора голоса
            progress_callback: Функция обратного вызова для прогресса
            
        Returns:
            URL к сгенерированному аудио файлу или None если ошибка
        """
        if not self.tts_service:
            logger.error("[TTS] Сервис TTS недоступен - отсутствует REPLICATE_API_TOKEN")
            return None
        
        return await self.tts_service.synthesize_character_speech(
            text=text,
            character_name=character_name,
            progress_callback=progress_callback
        )

    async def get_available_voices(self) -> Dict[str, list]:
        """Получает список доступных голосов, сгруппированных по языкам"""
        if not self.tts_service:
            return {}
        
        return await self.tts_service.get_available_voices()

    async def estimate_tts_cost(self, text: str) -> float:
        """Оценивает стоимость синтеза речи в USD"""
        if not self.tts_service:
            return 0.0
        
        return await self.tts_service.estimate_cost(text)

    def is_tts_available(self) -> bool:
        """Проверяет, доступен ли сервис TTS"""
        return self.tts_service is not None
