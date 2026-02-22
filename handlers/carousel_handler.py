import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import ContextTypes
from typing import Optional, List, Dict, Any

import database as db
from utils import (
    load_characters, load_greetings, load_scenes,
    format_error_message, save_chat_log, track_event
)

from .scene_utils import process_scene_return

logger = logging.getLogger(__name__)


async def _check_if_new_character(chat_id: int, char_id: str, chat_history, ai_service) -> tuple:
    """
    Проверяет, является ли персонаж новым для пользователя.
    Возвращает: (is_new_character, has_prior_langchain, has_prior_in_db)
    """
    # Проверяем LangChain память
    has_prior_langchain = False
    if ai_service:
        has_prior_langchain = await ai_service.memory_manager.has_prior_conversation(chat_id, char_id, None, chat_history)
    
    # Проверяем сохраненную память в БД
    has_prior_in_db = (char_id in chat_history.memory_states and 
                      len(chat_history.memory_states.get(char_id, {}).get('messages', [])) > 0)
    
    # ИСПРАВЛЕНО: Также проверяем сохраненный lewdness в lewdness_persistence!
    # Это решает проблему после команды /world
    has_saved_lewdness = False
    try:
        from lewdness_system.lewdness_persistence import lewdness_persistence
        scene_id = getattr(chat_history, 'active_scene_id', None)
        
        # Проверяем есть ли сохраненный lewdness для этого персонажа+сцены
        memory_key = f"{char_id}_{scene_id}" if scene_id else char_id
        if memory_key in chat_history.memory_states:
            saved_lewdness_level = chat_history.memory_states[memory_key].get('lewdness_level')
            if saved_lewdness_level is not None and saved_lewdness_level > 0:
                has_saved_lewdness = True
                logger.info(f"📥 [CAROUSEL_CHECK] Найден сохраненный lewdness={saved_lewdness_level} для {char_id}, сцена={scene_id}")
    except Exception as e:
        logger.debug(f"Ошибка проверки lewdness_persistence: {e}")
    
    # Персонаж новый только если нет памяти нигде И нет сохраненного lewdness
    is_new_character = not (has_prior_langchain or has_prior_in_db or has_saved_lewdness)
    
    return is_new_character, has_prior_langchain, has_prior_in_db


async def _display_carousel(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    items: List[Dict[str, Any]],
    current_index: int,
    item_type_name: str,
    nav_callback_prefix: str,
    select_callback_prefix: str,
    back_button: Optional[InlineKeyboardButton] = None,
    message_id: Optional[int] = None,
):
    """
    Универсальная функция для отправки или редактирования сообщения-карусели.
    """
    item = items[current_index]

    # --- 1. Создание навигационных кнопок ---
    nav_buttons = []
    if current_index > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                f"⬅️ Предыдущий {item_type_name}",
                callback_data=f"{nav_callback_prefix}_{current_index - 1}",
            )
        )
    if current_index < len(items) - 1:
        nav_buttons.append(
            InlineKeyboardButton(
                f"Следующий {item_type_name} ➡️",
                callback_data=f"{nav_callback_prefix}_{current_index + 1}",
            )
        )

    # --- 2. Создание кнопок действий ---
    keyboard = []
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    keyboard.append(
        [
            InlineKeyboardButton(
                f"✅ Выбрать этого {item_type_name}",
                callback_data=f"{select_callback_prefix}{item['id']}",
            )
        ]
    )
    if back_button:
        keyboard.append([back_button])
        
    markup = InlineKeyboardMarkup(keyboard)

    # --- 3. Создание контента сообщения ---
    caption = f"**{item['name']}**\n\n{item.get('description', 'Нет описания.')}"
    image_path = item.get("image")

    # --- 4. Отправка или редактирование сообщения ---
    try:
        if not image_path or not os.path.exists(image_path):
            raise FileNotFoundError(f"Изображение не найдено по пути: {image_path}")

        with open(image_path, "rb") as photo:
            media_content = photo.read()
            if message_id:
                media = InputMediaPhoto(media=media_content, caption=caption, parse_mode='Markdown')
                await context.bot.edit_message_media(
                    chat_id=chat_id, message_id=message_id, media=media, reply_markup=markup
                )
            else:
                await context.bot.send_photo(
                    chat_id=chat_id, photo=media_content, caption=caption, parse_mode='Markdown', reply_markup=markup
                )
    except (FileNotFoundError, TypeError, KeyError) as e:
        logger.warning(f"Карусель: Не удалось загрузить изображение для ID {item.get('id')}. Ошибка: {e}")
        error_caption = f"{caption}\n\n⚠️ _Не удалось загрузить изображение._"
        if message_id:
            await context.bot.edit_message_caption(
                chat_id=chat_id, message_id=message_id, caption=error_caption, reply_markup=markup, parse_mode='Markdown'
            )
        else:
            await context.bot.send_message(
                chat_id, error_caption, reply_markup=markup, parse_mode='Markdown'
            )

async def send_world_carousel(context: ContextTypes.DEFAULT_TYPE, chat_id: int, index: int = 0, message_id: Optional[int] = None):
    """Готовит данные и вызывает универсальный обработчик карусели для миров."""
    worlds = context.bot_data.get('worlds', [])
    if not worlds:
        await context.bot.send_message(chat_id, "Миры не найдены.")
        return
    
    await _display_carousel(
        context=context,
        chat_id=chat_id,
        items=worlds,
        current_index=index,
        item_type_name="мир",
        nav_callback_prefix="show_world",
        select_callback_prefix="world_",
        message_id=message_id,
    )

async def send_character_carousel(context: ContextTypes.DEFAULT_TYPE, chat_id: int, world_id: str, index: int = 0, message_id: Optional[int] = None):
    """Готовит данные и вызывает универсальный обработчик карусели для персонажей."""
    characters = context.bot_data.get('characters', [])
    world_characters = [char for char in characters if char.get("world_id") == world_id]
    
    if not world_characters:
        await context.bot.send_message(chat_id, "В этом мире пока нет персонажей. Пожалуйста, выберите другой мир.")
        await send_world_carousel(context=context, chat_id=chat_id, index=0)
        return

    back_button = InlineKeyboardButton("↩️ Назад к выбору мира", callback_data="back_to_worlds")
    
    await _display_carousel(
        context=context,
        chat_id=chat_id,
        items=world_characters,
        current_index=index,
        item_type_name="персонаж",
        nav_callback_prefix=f"show_char_{world_id}",
        select_callback_prefix="char_",
        back_button=back_button,
        message_id=message_id,
    )

async def world_carousel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает навигацию по карусели миров."""
    query = update.callback_query
    await query.answer()

    worlds = context.bot_data.get('worlds', [])
    try:
        index = int(query.data.split('_')[-1])
    except (ValueError, IndexError):
        logger.error(f"Не удалось извлечь индекс из world_carousel_callback: {query.data}")
        return

    await send_world_carousel(
        context=context,
        chat_id=query.message.chat_id,
        index=index,
        message_id=query.message.message_id
    )

async def character_carousel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает навигацию по карусели персонажей."""
    query = update.callback_query
    await query.answer()

    characters = context.bot_data.get('characters', [])
    try:
        data_part = query.data.replace("show_char_", "", 1)
        world_id, index_str = data_part.rsplit('_', 1)
        index = int(index_str)
    except (ValueError, IndexError) as e:
        logger.error(f"Ошибка разбора callback_data в character_carousel_callback: {e} data: '{query.data}'")
        return

    await send_character_carousel(
        context=context,
        chat_id=query.message.chat_id,
        world_id=world_id,
        index=index,
        message_id=query.message.message_id
    )

async def handle_deep_link_character_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, character: dict, scene_id: str = None):
    """Начинает диалог с персонажем напрямую после перехода по deeplink."""
    chat_id = update.effective_chat.id
    characters = context.bot_data.get('characters', [])
    
    # Проверяем доступ к персонажу (премиум статус)
    from .payment_handlers import check_character_access
    has_access = await check_character_access(chat_id, character)
    
    if not has_access:
        # Показываем сообщение о необходимости подписки с webapp кнопкой
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
        from config import WEBAPP_URL
        
        webapp_url = f"{WEBAPP_URL}/subscription?chat_id={chat_id}"
        keyboard = [[InlineKeyboardButton("⭐ Оформить подписку", web_app=WebAppInfo(url=webapp_url))]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"🔒 *{character['name']}* доступен только для премиум подписчиков!\n\n"
                 f"_{character['description']}_\n\n"
                 f"⭐ Оформите подписку, чтобы получить доступ к эксклюзивным персонажам!",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        return
    
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        # 0. КРИТИЧЕСКИ ВАЖНО: Очищаем кэш user_data перед сменой персонажа
        if 'chat_history' in context.user_data:
            del context.user_data['chat_history']
            logger.info(f"Очищен кэш chat_history для чата {chat_id}")
        
        # 1. Получаем текущую историю
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        
        # 2. Всегда обновляем активного персонажа из deeplink
        char_id = character['id']
        old_char = chat_history.active_character.get('id') if chat_history.active_character else 'None'
        logger.info(f"[DEEPLINK] Чат {chat_id}: Смена персонажа с '{old_char}' на '{char_id}' (имя: {character.get('name')})")
        chat_history.active_character = character

        # 3. Проверяем является ли персонаж новым
        ai_service = context.bot_data.get('ai_service')
        is_new_character, has_prior_langchain, has_prior_in_db = await _check_if_new_character(
            chat_id, char_id, chat_history, ai_service
        )
        logger.info(f"[DEEPLINK_CHECK] Chat {chat_id}, char {char_id}: LangChain={has_prior_langchain}, DB={has_prior_in_db}, is_new={is_new_character}")
        
        if char_id not in chat_history.memory_states:
            chat_history.memory_states[char_id] = {'messages': []}

        # 4. Если новый персонаж, сбрасываем сессию
        if is_new_character:
            chat_history.lewdness_level = character.get('lewdness_level', 50)
            chat_history.trust_level = 0
        else:
            # НОВОЕ: Загружаем сохраненный lewdness для существующего персонажа
            from lewdness_system.lewdness_persistence import lewdness_persistence
            scene_id = getattr(chat_history, 'active_scene_id', None)
            saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
                chat_history, char_id, scene_id, character.get('lewdness_level', 50)
            )
            chat_history.lewdness_level = saved_lewdness
            logger.info(f"📥 [CAROUSEL] Загружен lewdness={saved_lewdness} для {char_id}, сцена={scene_id}")
            logger.info(f"Возвращено к персонажу {char_id} для чата {chat_id} (продолжение). messages_by_character сохранены.")

        # 5. Сохраняем обновления
        await db.save_chat_history(chat_history)

    # 6. Показываем приветствие только для нового персонажа
    if is_new_character:
        greetings = load_greetings()
        greeting_text = greetings.get(char_id, "Привет!")
        welcome_text = f"Вы начали диалог с: *{character['name']}*.\n\n_{character['description']}_\n\n*{greeting_text}*"
        await context.bot.send_message(chat_id=chat_id, text=welcome_text, parse_mode='Markdown')

    # 7. Если передан scene_id, обрабатываем сцену (всегда, для любого персонажа)
    if scene_id:
        logger.info(f"Запуск сцены {scene_id} для чата {chat_id}")
        scenes = load_scenes()
        scene = next((s for s in scenes if s.get('id') == scene_id), None)
        if scene:
            logger.info(f"Найдена сцена: {scene}")
            # Показываем информацию о выбранной сцене с картинкой
            scene_caption = f"🎭 **Выбранная сцена:** {scene.get('name', 'Без названия')}"
            image_path = scene.get("image")
            logger.info(f"Путь к картинке сцены: {image_path}")
            
            sent_photo = False
            # Отправляем картинку сцены
            try:
                if image_path and os.path.exists(image_path):
                    logger.info(f"Отправляем картинку сцены {scene_id}")
                    with open(image_path, "rb") as photo:
                        await context.bot.send_photo(
                            chat_id=chat_id, 
                            photo=photo.read(), 
                            caption=scene_caption, 
                            parse_mode='Markdown'
                        )
                    sent_photo = True
                else:
                    logger.warning(f"Картинка сцены {scene_id} не найдена, отправляем только текст")
                    await context.bot.send_message(chat_id=chat_id, text=scene_caption, parse_mode='Markdown')
            except Exception as e:
                logger.error(f"Ошибка при отправке картинки сцены {scene_id}: {e}")
                await context.bot.send_message(chat_id=chat_id, text=scene_caption, parse_mode='Markdown')
            
            # Устанавливаем сцену и запускаем её
            intro_text = await process_scene_return(chat_id, char_id, scene, chat_history, ai_service)
            
            # Отправляем описание сцены
            logger.info(f"Отправляем текст сцены {scene_id}")
            await context.bot.send_message(chat_id=chat_id, text=intro_text, parse_mode='Markdown')
            
            # Генерируем быстрые ответы для intro текста
            if ai_service and hasattr(ai_service, 'quick_replies_generator'):
                try:
                    logger.info(f"[QUICK_REPLIES] Генерация вариантов для intro сцены {scene_id}")
                    quick_replies = await ai_service.quick_replies_generator.generate_from_intro(chat_history, intro_text)
                    
                    if quick_replies:
                        from telegram import ReplyKeyboardMarkup, KeyboardButton
                        
                        # Создаем кнопки для ReplyKeyboardMarkup
                        keyboard = []
                        for qr in quick_replies.replies:
                            # Используем эмодзи для правильного ответа
                            from quick_replies_system.quick_replies_handler import QuickRepliesHandler
                            success_emoji = QuickRepliesHandler.get_success_emoji()
                            if qr.is_correct and success_emoji:
                                text = f"{success_emoji} {qr.text}"
                            else:
                                text = qr.text
                            keyboard.append([KeyboardButton(text)])
                        
                        # Создаем Reply клавиатуру
                        reply_keyboard = ReplyKeyboardMarkup(
                            keyboard,
                            one_time_keyboard=True,
                            resize_keyboard=True
                        )
                        
                        # Отправляем вспомогательное сообщение с клавиатурой
                        await context.bot.send_message(
                            chat_id=chat_id,
                            text="💬 Выберите ответ:",
                            reply_markup=reply_keyboard
                        )
                        
                        logger.info(f"[QUICK_REPLIES] Отправлена ReplyKeyboardMarkup для intro с {len(keyboard)} вариантами")
                except Exception as e:
                    logger.error(f"[QUICK_REPLIES] Ошибка генерации quick replies для intro: {e}", exc_info=True)
        else:
            logger.error(f"Сцена {scene_id} не найдена")
        return
    else:
        logger.info(f"Сцена не выбрана для чата {chat_id}")

    # 8. Если нет scene_id и новый персонаж, показываем меню режимов/сцен
    if is_new_character:
        available_modes = character.get('game_modes', [])
        if available_modes:
            button = [InlineKeyboardButton("💭 Выбрать режим", callback_data=f"show_mode_menu_{character['id']}")]
            reply_markup = InlineKeyboardMarkup(button)
            await context.bot.send_message(chat_id=chat_id, text="Выберите режим игры:", reply_markup=reply_markup)
            return

        scenes = load_scenes()
        available_scenes = [s for s in scenes if s.get('character_id') == char_id]
        if available_scenes:
            buttons = [
                [InlineKeyboardButton(s['name'], callback_data=f"scene_{char_id}_{s['id']}")]
                for s in available_scenes
            ]
            buttons.append([InlineKeyboardButton("💬 Просто пообщаться", callback_data=f"start_chat_{char_id}")])
            reply_markup = InlineKeyboardMarkup(buttons)
            await context.bot.send_message(chat_id=chat_id, text="Теперь выберите доступную сцену или начните свободный диалог:", reply_markup=reply_markup)
        else:
            await context.bot.send_message(chat_id=chat_id, text="Начинаем свободный диалог. Вы можете написать свое первое сообщение.")
    else:
        # Для продолжения с существующим персонажем без сцены
        await context.bot.send_message(chat_id=chat_id, text=f"Продолжаем диалог с *{character['name']}*.", parse_mode='Markdown')


async def character_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает выбор персонажа и отправляет приветствие."""
    query = update.callback_query
    await query.answer()

    character_id = query.data.split('_')[1]
    chat_id = query.message.chat_id
    
    characters = context.bot_data.get('characters', [])
    character = next((c for c in characters if c['id'] == character_id), None)
    
    if not character:
        await query.edit_message_text("Ошибка: Персонаж не найден.")
        return

    # Проверяем доступ к персонажу (премиум статус)
    from .payment_handlers import check_character_access
    has_access = await check_character_access(chat_id, character)
    
    if not has_access:
        # Показываем сообщение о необходимости подписки с webapp кнопкой
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
        from config import WEBAPP_URL
        
        webapp_url = f"{WEBAPP_URL}/subscription?chat_id={chat_id}"
        keyboard = [[InlineKeyboardButton("⭐ Оформить подписку", web_app=WebAppInfo(url=webapp_url))]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Проверяем, есть ли у сообщения фото
        if query.message.photo:
            await query.edit_message_caption(
                caption=f"🔒 *{character['name']}* доступен только для премиум подписчиков!\n\n"
                        f"_{character['description']}_\n\n"
                        f"⭐ Оформите подписку, чтобы получить доступ к эксклюзивным персонажам!",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        else:
            await query.edit_message_text(
                text=f"🔒 *{character['name']}* доступен только для премиум подписчиков!\n\n"
                     f"_{character['description']}_\n\n"
                     f"⭐ Оформите подписку, чтобы получить доступ к эксклюзивным персонажам!",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        return

    # Получаем текущую историю чата
    chat_history = await db.get_chat_history(chat_id, characters=characters)
    
    # Всегда обновляем активного персонажа
    chat_history.active_character = character
    
    # Проверяем является ли персонаж новым (используем единую функцию)
    ai_service = context.bot_data.get('ai_service')
    is_new_character, has_prior_langchain, has_prior_in_db = await _check_if_new_character(
        chat_id, character_id, chat_history, ai_service
    )
    logger.info(f"[CALLBACK_CHECK] Chat {chat_id}, char {character_id}: LangChain={has_prior_langchain}, DB={has_prior_in_db}, is_new={is_new_character}")
    
    if character_id not in chat_history.memory_states:
        chat_history.memory_states[character_id] = {'messages': []}

    # Если новый, сбрасываем сессию
    if is_new_character:
        chat_history.lewdness_level = character.get('lewdness_level', 50)
        chat_history.trust_level = 0
        chat_history.character_dynamic_history = None
        chat_history.history_generation_status = None
        chat_history.pending_scene_id = None
        chat_history.active_game_mode_id = None
        chat_history.riddle_index = 0
        # messages_by_character автоматически создаст пустой список при первом add_message
        logger.info(f"Переключено на нового персонажа {character_id} для чата {chat_id} (первый диалог).")
    else:
        # НОВОЕ: Загружаем сохраненный lewdness для существующего персонажа
        from lewdness_system.lewdness_persistence import lewdness_persistence
        scene_id = getattr(chat_history, 'active_scene_id', None)
        saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
            chat_history, character_id, scene_id, character.get('lewdness_level', 50)
        )
        chat_history.lewdness_level = saved_lewdness
        logger.info(f"📥 [CAROUSEL_CALLBACK] Загружен lewdness={saved_lewdness} для {character_id}, сцена={scene_id}")
        logger.info(f"Возвращено к персонажу {character_id} для чата {chat_id} (продолжение). messages_by_character сохранены.")

    # Сохраняем обновления
    await db.save_chat_history(chat_history)

    # Трекинг выбора персонажа
    track_event(str(chat_id), 'character_selected', {
        'character_id': character_id,
        'character_name': character.get('name'),
        'is_new_character': is_new_character
    })

    # Показываем приветствие и меню сцен всегда (для возврата — с continue_text и возможностью выбрать сцену для return_text)
    greetings = load_greetings()
    greeting_text = greetings.get(character_id, "Привет!")
    continue_text = f"Продолжаем диалог с *{character['name']}*."

    scenes = load_scenes()
    all_scenes = [s for s in scenes if s.get('character_id') == character_id]
    
    # НОВОЕ: Получаем все сцены с информацией о разблокировке
    from relationship_system.progress_manager import relationship_progress_manager
    scenes_with_status = await relationship_progress_manager.get_all_scenes_with_lock_status(
        chat_id, character_id, all_scenes
    )
    
    base_text = f"Вы выбрали: *{character['name']}*.\n\n_{character['description']}_\n\n"
    menu_text = f"\n\nВыберите доступную сцену или начните свободный диалог:"
    
    if scenes_with_status:
        # Разделяем сцены на доступные и заблокированные
        unlocked_scenes = [s for s in scenes_with_status if s.get('_is_unlocked', False)]
        locked_scenes = [s for s in scenes_with_status if not s.get('_is_unlocked', False)]
        
        # Создаем кнопки только для разблокированных сцен
        buttons = []
        for scene in unlocked_scenes:
            buttons.append([InlineKeyboardButton(scene['name'], callback_data=f"scene_{scene['id']}")])
        buttons.append([InlineKeyboardButton("💬 Просто пообщаться", callback_data=f"start_chat_{character_id}")])
        reply_markup = InlineKeyboardMarkup(buttons)
        
        # Формируем текст с информацией о заблокированных сценах
        if is_new_character:
            base_text += f"*{greeting_text}*"
        else:
            base_text += continue_text
        
        # Добавляем информацию о заблокированных сценах
        if locked_scenes:
            lock_info = "\n\n🔒 *Заблокированные сцены:*\n"
            for scene in locked_scenes:
                locked_name = scene.get('locked_name', 'Секретная сцена')
                required_level = scene.get('unlock_threshold', 0)
                lock_info += f"• {locked_name} (требуется {required_level}% близости)\n"
            menu_text = lock_info + "\n\nВыберите доступную сцену или начните свободный диалог:"
        else:
            menu_text = "\n\nВыберите сцену для продолжения или начните свободный диалог:"
        
        await query.edit_message_text(
            text=base_text + menu_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    else:
        if is_new_character:
            text = base_text + f"*{greeting_text}*"
            await query.edit_message_text(
                text=text,
                parse_mode='Markdown'
            )
            await context.bot.send_message(
                chat_id=chat_id,
                text="Начинаем свободный диалог. Вы можете написать свое первое сообщение."
            )
        else:
            text = base_text + continue_text
            await query.edit_message_text(
                text=text,
                parse_mode='Markdown'
            )
