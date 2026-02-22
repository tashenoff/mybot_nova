"""
Обработчик событий - асинхронная генерация событий в фоне
"""
import asyncio
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class EventsHandler:
    """Обработчик для асинхронной генерации событий"""
    
    def __init__(self, events_generator, events_manager, ai_service):
        self.generator = events_generator
        self.manager = events_manager
        self.ai_service = ai_service
        
    async def generate_event_async(
        self,
        chat_id: int,
        role_id: Optional[str],
        character_id: str,
        lewdness_level: int,
        is_first_message: bool = False
    ):
        """
        Асинхронно генерирует событие в фоне
        
        Args:
            chat_id: ID чата
            role_id: ID роли пользователя
            character_id: ID персонажа
            lewdness_level: Уровень lewdness
            is_first_message: Первое ли это сообщение
        """
        print(f"🎯 [ASYNC] generate_event_async ЗАПУЩЕН! chat={chat_id}, role={role_id}", flush=True)
        try:
            print(f"🎯 [ASYNC] В блоке try, получаем events_count...", flush=True)
            # Проверяем, нужно ли генерировать событие
            events_count = self.manager.get_events_count(chat_id)
            print(f"🎯 [ASYNC] events_count={events_count}", flush=True)
            
            if not self.generator.should_generate_event(role_id, is_first_message, events_count):
                print(f"⏭️ [ASYNC] Пропуск генерации - should_generate_event вернул False", flush=True)
                logger.info(f"⏭️ Пропуск генерации события для чата {chat_id}, роль {role_id}")
                return
            
            print(f"✅ [ASYNC] should_generate_event вернул True, продолжаем...", flush=True)
            logger.info(f"🎲 Запуск асинхронной генерации события для чата {chat_id}, роль {role_id}")
            
            # Загружаем chat_history чтобы получить язык пользователя
            print(f"🌐 [ASYNC] Загружаем chat_history для получения языка...", flush=True)
            from database import get_chat_history
            from data_loader import load_characters
            chat_history = await get_chat_history(chat_id, load_characters())
            
            # Получаем язык из bot_data
            if chat_history.bot_data:
                print(f"🔍 [ASYNC] bot_data содержит: {list(chat_history.bot_data.keys())}", flush=True)
                # Пробуем разные ключи для языка
                user_language = (
                    chat_history.bot_data.get('user_language') or 
                    chat_history.bot_data.get('language') or
                    chat_history.bot_data.get('language_code') or
                    'ru'
                )
            else:
                print(f"⚠️ [ASYNC] bot_data пустой!", flush=True)
                user_language = 'ru'
            
            print(f"🌐 [ASYNC] Определённый язык пользователя: {user_language}", flush=True)
            
            # Создаем промпт для генерации события
            print(f"📝 [ASYNC] Создаем промпт через get_event_prompt...", flush=True)
            prompt_data = self.generator.get_event_prompt(
                role_id=role_id,
                lewdness_level=lewdness_level,
                context="",  # Контекст можно добавить позже
                character_id=character_id,  # НОВОЕ: Передаем character_id для персональных событий
                language=user_language  # НОВОЕ: Передаем язык пользователя
            )
            print(f"📝 [ASYNC] get_event_prompt вернул: {prompt_data}", flush=True)
            
            if not prompt_data:
                print(f"❌ [ASYNC] prompt_data пустой!", flush=True)
                logger.warning(f"⚠️ Не удалось создать промпт для события")
                return
            
            # Генерируем событие через AI (асинхронно)
            # Используем generate_response с пустой историей
            print(f"🤖 [ASYNC] Импортируем ChatHistory...", flush=True)
            from models import ChatHistory
            print(f"🤖 [ASYNC] Создаем temp_history...", flush=True)
            temp_history = ChatHistory(chat_id=chat_id)
            print(f"🤖 [ASYNC] temp_history создан, вызываем ai_service.generate_response...", flush=True)
            
            ai_response = await self.ai_service.generate_response(temp_history, prompt_data['prompt'])
            
            print(f"🤖 [ASYNC] AI ответил: {ai_response[:100] if ai_response else None}...", flush=True)
            if not ai_response:
                print(f"❌ [ASYNC] AI не вернул ответ!", flush=True)
                logger.error("❌ AI не вернул ответ для события")
                return
            
            # Парсим ответ AI
            print(f"🔍 [ASYNC] Парсим ответ через parse_event_response...", flush=True)
            event_data = self.generator.parse_event_response(ai_response)
            print(f"🔍 [ASYNC] parse_event_response вернул: {event_data}", flush=True)
            
            if not event_data:
                print(f"❌ [ASYNC] Парсинг failed!", flush=True)
                logger.error("❌ Не удалось распарсить событие из ответа AI")
                return
            
            # Сохраняем событие с категорией
            print(f"💾 [ASYNC] Сохраняем событие через manager.create_event...", flush=True)
            event = self.manager.create_event(
                chat_id=chat_id,
                role_id=role_id,
                character_id=character_id,
                event_data=event_data,
                lewdness_level=lewdness_level,
                category_id=prompt_data.get('category_id'),
                category_name=prompt_data.get('category_name'),
                category_emoji=prompt_data.get('category_emoji')
            )
            print(f"💾 [ASYNC] Событие сохранено: {event}", flush=True)
            
            logger.info(f"✅ Событие успешно сгенерировано асинхронно: {event['event_marker']}")
            print(f"🎉 [ASYNC] ВСЁ ГОТОВО! Событие создано: {event['event_marker']}", flush=True)
            
        except Exception as e:
            logger.error(f"❌ Ошибка при асинхронной генерации события: {e}", exc_info=True)
    
    def trigger_event_generation(
        self,
        chat_id: int,
        role_id: Optional[str],
        character_id: str,
        lewdness_level: int,
        is_first_message: bool = False
    ):
        """
        Запускает генерацию события в фоновой задаче (fire and forget)
        
        Args:
            chat_id: ID чата
            role_id: ID роли пользователя
            character_id: ID персонажа
            lewdness_level: Уровень lewdness
            is_first_message: Первое ли это сообщение
        """
        print(f"🚀 [HANDLER] trigger_event_generation вызван для chat={chat_id}, role={role_id}", flush=True)
        # Создаем фоновую задачу, не ждем её завершения
        print(f"🚀 [HANDLER] Создаю asyncio.create_task...", flush=True)
        asyncio.create_task(
            self.generate_event_async(
                chat_id=chat_id,
                role_id=role_id,
                character_id=character_id,
                lewdness_level=lewdness_level,
                is_first_message=is_first_message
            )
        )
        print(f"✅ [HANDLER] asyncio.create_task выполнен успешно", flush=True)
        logger.info(f"🚀 Запущена фоновая генерация события для чата {chat_id}")
