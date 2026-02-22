import logging
import asyncio
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, WebAppInfo
from telegram.ext import ContextTypes
from telegram.constants import ChatAction
from telegram.helpers import escape_markdown
from telegram.error import BadRequest
import database as db
from config import DEFAULT_STYLE
from ai_service import AIService
from models import ChatHistory
from datetime import datetime
from time_utils import get_time_of_day
import typing as T
from utils import track_event

from .carousel_handler import send_character_carousel, send_world_carousel # Импортируем
from .scene_utils import process_scene_return

logger = logging.getLogger(__name__)


async def world_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, characters: list, worlds: list):
    """Обрабатывает выбор мира и показывает персонажей этого мира."""
    query = update.callback_query
    await query.answer()

    world_id = query.data.split("_", 1)[1] 
    context.user_data['selected_world_id'] = world_id # Сохраняем world_id

    # Удаляем сообщение с каруселью миров
    try:
        await query.message.delete()
    except Exception as e:
        logger.warning(f"Не удалось удалить сообщение карусели миров: {e}")

    # Отправляем новую карусель выбора персонажа
    await send_character_carousel(context, query.message.chat_id, world_id, index=0)


from dynamic_history import generate_and_save_story

async def character_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, characters: list, greetings: dict, scenes: list):
    query = update.callback_query
    await query.answer() 
    
    char_id = query.data.split("_", 1)[1].strip()
    chat_id = query.message.chat_id
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        character = next((c for c in characters if c['id'] == char_id), None)
        if not character:
            await query.edit_message_text("Ошибка: персонаж не найден.")
            return

        # Проверяем доступ к персонажу (премиум статус)
        from .payment_handlers import check_character_access
        has_access = await check_character_access(chat_id, character)
        
        if not has_access:
            # Показываем сообщение о необходимости подписки с webapp кнопкой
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

        previous_character_id = chat_history.active_character.get('id') if chat_history.active_character else None
        chat_history.active_character = character
        
        # НОВОЕ: Используем систему сохранения lewdness вместо перезаписи
        if previous_character_id != character['id']:
            from lewdness_system.lewdness_persistence import lewdness_persistence
            scene_id = getattr(chat_history, 'active_scene_id', None)
            saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
                chat_history, char_id, scene_id, character.get("lewdness_level", 0)
            )
            chat_history.lewdness_level = saved_lewdness
            logger.info(f"📥 [BASE_HANDLERS] Загружен lewdness={saved_lewdness} для {char_id}, сцена={scene_id}")
        
        if previous_character_id != character['id']:
            chat_history.messages.clear()
            chat_history.character_dynamic_history = None
            chat_history.active_game_mode_id = None
            chat_history.riddle_index = 0
        # If resuming same character, preserve state

        # --- Логика выбора игрового режима ---
        game_modes = character.get("game_modes", [])
        if len(game_modes) > 1:
            # Если режимов больше одного, показываем меню выбора
            keyboard = [
                [InlineKeyboardButton(mode["name"], callback_data=f"gamemode_{character['id']}_{mode['mode_id']}")]
                for mode in game_modes
            ]
            world_id = character.get('world_id')
            keyboard.append([InlineKeyboardButton("↩️ Назад к выбору персонажа", callback_data=f"back_to_characters_{world_id}")])
            
            markup = InlineKeyboardMarkup(keyboard)
            text = f"Отлично! Ты выбрал персонажа: **{character['name']}**. Теперь выбери игровой режим:"
            
            await query.message.delete()
            if "image" in character:
                await context.bot.send_photo(chat_id=chat_id, photo=open(character["image"], "rb"), caption=text, reply_markup=markup, parse_mode='Markdown')
            else:
                await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=markup, parse_mode='Markdown')
            
            await db.save_chat_history(chat_history) # Сохраняем сброшенный режим
            return # Выходим, ждем выбора пользователя

        elif len(game_modes) == 1:
            # Если режим один, активируем его автоматически
            game_mode = game_modes[0]
            chat_history.active_game_mode_id = game_mode["mode_id"]
            logger.info(f"Автоматически активирован единственный игровой режим {game_mode['mode_id']} для чата {chat_id}")
            
            ai_service = context.bot_data.get('ai_service')
            if ai_service and game_mode.get("rules", {}).get("type") == "dynamic_history_discovery":
                chat_history.history_generation_status = 'generating'
                
                game_mode_with_context = game_mode.copy()
                game_mode_with_context['character_id'] = char_id

                asyncio.create_task(
                    generate_and_save_story(chat_id, game_mode_with_context, ai_service, characters, context)
                )
                logger.info(f"Запущена фоновая задача генерации истории для режима {game_mode['mode_id']}")

        # --- Конец логики ---

        ai_service = context.bot_data.get('ai_service')
        # Старая логика генерации истории теперь будет частью механик
        # if ai_service and character.get("dynamic_history_prompt"):
        #     ...

        await db.save_chat_history(chat_history)

    # Код после блокировки - показ сцен
    character = next((c for c in characters if c['id'] == char_id), None)
    available_scene_ids = character.get("available_scenes", [])
    if not available_scene_ids:
        # Фоллбэк, если сцен у персонажа нет
        welcome_message = greetings.get(char_id, f"Отлично! Ты выбрал персонажа: {character['name']}.\n\nНапиши мне что-нибудь, чтобы начать...")
        await query.message.delete()
        if "image" in character:
            await context.bot.send_photo(chat_id=chat_id, photo=open(character["image"], "rb"), caption=welcome_message)
        else:
            await context.bot.send_message(chat_id=chat_id, text=welcome_message)
        return

    keyboard = []
    for scene_id in available_scene_ids:
        scene = next((s for s in scenes if s['id'] == scene_id), None)
        if scene:
            # Проверяем доступ к сцене (премиум статус)
            from scene_access import check_scene_access
            has_access = await check_scene_access(chat_id, scene)
            if has_access:
                keyboard.append([InlineKeyboardButton(scene["name"], callback_data=f"scene_{scene_id}")])
            else:
                # Добавляем кнопку с замком для премиум сцен
                keyboard.append([InlineKeyboardButton(f"🔒 {scene['name']}", callback_data=f"premium_scene_{scene_id}")])
    
    # Добавляем кнопку "Назад"
    chat_history = await db.get_chat_history(chat_id, characters=characters)
    world_id = chat_history.active_character.get('world_id')
    keyboard.append([InlineKeyboardButton("↩️ Назад к выбору персонажа", callback_data=f"back_to_characters_{world_id}")])
    
    markup = InlineKeyboardMarkup(keyboard)
    text = f"Отлично! Ты выбрал персонажа: **{character['name']}**. Теперь выбери сцену, с которой начнется ваше приключение:"
    
    await query.message.delete()
    if "image" in character:
        await context.bot.send_photo(chat_id=chat_id, photo=open(character["image"], "rb"), caption=text, reply_markup=markup, parse_mode='Markdown')
    else:
        await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=markup, parse_mode='Markdown')

async def game_mode_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, characters: list, scenes: list):
    """Обрабатывает выбор игрового режима."""
    query = update.callback_query
    await query.answer()

    char_id_mode = query.data.replace("gamemode_", "", 1)
    char_id, mode_id = char_id_mode.rsplit("_", 1)
    chat_id = query.message.chat_id
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        character = next((c for c in characters if c['id'] == char_id), None)

        if not character or not chat_history.active_character or chat_history.active_character.get("id") != char_id:
            await query.edit_message_text("Ошибка: Персонаж был изменен. Пожалуйста, выберите заново.")
            return

        chat_history.active_game_mode_id = mode_id
        logger.info(f"Для чата {chat_id} установлен игровой режим: {mode_id}")

        ai_service = context.bot_data.get('ai_service')
        game_mode = next((m for m in character.get("game_modes", []) if m["mode_id"] == mode_id), None)
        if ai_service and game_mode and game_mode["rules"]["type"] == "dynamic_history_discovery":
            chat_history.history_generation_status = 'generating'
            
            game_mode_with_context = game_mode.copy()
            game_mode_with_context['character_id'] = char_id

            asyncio.create_task(
                generate_and_save_story(chat_id, game_mode_with_context, ai_service, characters, context)
            )
            logger.info(f"Запущена фоновая задача генерации истории для режима {mode_id}")

        await db.save_chat_history(chat_history)

    # После выбора режима, показываем выбор сцен
    available_scene_ids = character.get("available_scenes", [])
    if not available_scene_ids:
        welcome_message = f"Отлично! Ты выбрал режим. Напиши мне что-нибудь, чтобы начать..."
        await query.message.delete()
        await context.bot.send_message(chat_id=chat_id, text=welcome_message)
        return

    keyboard = []
    for scene_id in available_scene_ids:
        scene = next((s for s in scenes if s['id'] == scene_id), None)
        if scene:
            # Проверяем доступ к сцене (премиум статус)
            from scene_access import check_scene_access
            has_access = await check_scene_access(chat_id, scene)
            if has_access:
                keyboard.append([InlineKeyboardButton(scene["name"], callback_data=f"scene_{scene_id}")])
            else:
                # Добавляем кнопку с замком для премиум сцен
                keyboard.append([InlineKeyboardButton(f"🔒 {scene['name']}", callback_data=f"premium_scene_{scene_id}")])
    
    world_id = chat_history.active_character.get('world_id')
    keyboard.append([InlineKeyboardButton("↩️ Назад к выбору персонажа", callback_data=f"back_to_characters_{world_id}")])
    
    markup = InlineKeyboardMarkup(keyboard)
    text = f"Режим **{game_mode['name']}** выбран. Теперь выбери сцену:"
    
    await query.message.delete()
    if "image" in character:
        await context.bot.send_photo(chat_id=chat_id, photo=open(character["image"], "rb"), caption=text, reply_markup=markup, parse_mode='Markdown')
    else:
        await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=markup, parse_mode='Markdown')

async def scene_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, scenes: list, ai_service: AIService, characters: list):
    """Обрабатывает выбор сцены."""
    query = update.callback_query
    await query.answer()

    scene_id = query.data.split("_", 1)[1]
    chat_id = query.message.chat_id
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        scene = next((s for s in scenes if s['id'] == scene_id), None)

        if not scene:
            error_text = "Ошибка: сцена не найдена."
            if query.message.photo:
                await query.edit_message_caption(caption=error_text)
            else:
                await query.edit_message_text(error_text)
            return

        # НОВОЕ: Проверяем разблокировку сцены по relationship progress
        if not chat_history.active_character:
            error_text = "Ошибка: сначала выберите персонажа (/start)."
            if query.message.photo:
                await query.edit_message_caption(caption=error_text)
            else:
                await query.edit_message_text(error_text)
            return

        char_id = chat_history.active_character['id']
        scene_unlock_threshold = scene.get('unlock_threshold', 0)
        
        if scene_unlock_threshold > 0:
            from relationship_system.progress_manager import relationship_progress_manager
            is_unlocked = await relationship_progress_manager.is_scene_unlocked(
                chat_id, char_id, scene_unlock_threshold
            )
            
            if not is_unlocked:
                # Сцена заблокирована по прогрессу отношений
                current_progress = await relationship_progress_manager.get_progress(chat_id, char_id)
                
                lock_text = (
                    f"🔒 *{scene.get('locked_name', scene['name'])}*\n\n"
                    f"Эта сцена заблокирована!\n\n"
                    f"📊 Требуется: *{scene_unlock_threshold}% близости*\n"
                    f"💝 Ваш прогресс: *{current_progress}%*\n\n"
                    f"Продолжайте общаться с {chat_history.active_character.get('name')}, "
                    f"чтобы разблокировать эту сцену!"
                )
                
                # Добавляем кнопку "Назад к выбору сцены"
                keyboard = [[InlineKeyboardButton("↩️ Назад к выбору сцены", callback_data=f"char_{char_id}")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                
                if query.message.photo:
                    await query.edit_message_caption(caption=lock_text, reply_markup=reply_markup, parse_mode='Markdown')
                else:
                    await query.edit_message_text(text=lock_text, reply_markup=reply_markup, parse_mode='Markdown')
                return

        # Проверяем доступ к сцене (премиум статус)
        from scene_access import check_scene_access
        has_access = await check_scene_access(chat_id, scene)
        
        if not has_access:
            # Показываем сообщение о необходимости подписки для премиум сцены
            from config import WEBAPP_URL
            
            webapp_url = f"{WEBAPP_URL}/subscription?chat_id={chat_id}"
            keyboard = [[InlineKeyboardButton("⭐ Оформить подписку", web_app=WebAppInfo(url=webapp_url))]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            error_text = f"🔒 *{scene['name']}* доступна только для премиум подписчиков!\n\n⭐ Оформите подписку, чтобы получить доступ к эксклюзивным сценам!"
            
            if query.message.photo:
                await query.edit_message_caption(
                    caption=error_text,
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
            else:
                await query.edit_message_text(
                    text=error_text,
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
            return

        user_data = await db.add_or_get_user(chat_id)
        user_offset = user_data.get("timezone_offset", 0)
        time_of_day, _, user_time = get_time_of_day(user_offset)
        logger.info(f"[TIME] Current hour: {user_time.hour}")

        image_path = scene.get("image")

        char_id = chat_history.active_character['id']
        ai_service = context.bot_data.get('ai_service')
        intro_text = await process_scene_return(chat_id, char_id, scene, chat_history, ai_service)

        # Трекинг выбора сцены
        track_event(str(chat_id), 'scene_selected', {
            'scene_id': scene_id,
            'scene_name': scene.get('name'),
            'character_id': char_id,
            'character_name': chat_history.active_character.get('name')
        })

        try:
            await query.message.delete()
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение перед выбором сцены: {e}")

        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as photo:
                await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=intro_text, parse_mode='Markdown')
        else:
            await context.bot.send_message(chat_id=chat_id, text=intro_text, parse_mode='Markdown')
        
        # Генерируем быстрые ответы для intro текста
        if ai_service and hasattr(ai_service, 'quick_replies_generator'):
            try:
                logger.info(f"[QUICK_REPLIES] Генерация вариантов для intro сцены {scene_id}")
                # Перезагружаем chat_history после process_scene_return
                chat_history = await db.get_chat_history(chat_id, characters=characters)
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


async def back_to_worlds_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, worlds: list, characters: list):
    """Возвращает пользователя к выбору мира."""
    query = update.callback_query
    await query.answer()
    
    # Удаляем сообщение с выбором персонажей
    try:
        await query.message.delete()
    except Exception as e:
        logger.warning(f"Не удалось удалить сообщение при возврате к мирам: {e}")
        
    # Заново отправляем карусель миров
    await send_world_carousel(context, query.message.chat_id, 0)


async def back_to_characters_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, characters: list, worlds: list):
    """Возвращает пользователя к выбору персонажа."""
    query = update.callback_query
    await query.answer()
    
    world_id = query.data.replace("back_to_characters_", "", 1)

    # Удаляем сообщение с выбором сцены
    try:
        await query.message.delete()
    except Exception as e:
        logger.warning(f"Не удалось удалить сообщение при возврате к персонажам: {e}")

    # Отправляем карусель выбора персонажа для этого мира
    await send_character_carousel(context, query.message.chat_id, world_id, index=0)


async def characters_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет webapp с персонажами и закрепляет сообщение."""
    frontend_url = os.getenv('FRONTEND_URL', 'https://mybot-xxhx.vercel.app')
    characters_url = f"{frontend_url.rstrip('/')}/characters"
    keyboard = [
        [InlineKeyboardButton("👨‍👩‍👧‍👦 Open Characters", web_app=WebAppInfo(url=characters_url))]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    help_text = (
        "Нажмите кнопку ниже, чтобы открыть галерею персонажей."
    )
    sent_message = await update.message.reply_text(
        help_text,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    try:
        await context.bot.pin_chat_message(
            chat_id=update.effective_chat.id,
            message_id=sent_message.message_id,
            disable_notification=True
        )
    except Exception as e:
        logger.error(f"Не удалось закрепить сообщение: {e}")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет справочное сообщение."""
    frontend_url = os.getenv('FRONTEND_URL', 'https://mybot-xxhx.vercel.app')
    help_url = f"{frontend_url.rstrip('/')}/help"
    keyboard = [
        [InlineKeyboardButton("🚀 Открыть справку", web_app=WebAppInfo(url=help_url))]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    help_text = (
        "📖 *Справка по боту*\n\n"
        "Нажмите кнопку ниже, чтобы открыть подробную онлайн-справку по использованию бота."
    )
    await update.message.reply_text(
        help_text,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )


async def _show_typing_loop(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    try:
        while True:
            await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass


async def scene_locked_info_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Заглушка для нажатия на заблокированные сцены - просто отвечаем на callback без действия."""
    query = update.callback_query
    await query.answer("Эта сцена пока заблокирована. Продолжайте общаться, чтобы повысить уровень близости!", show_alert=False)


async def locked_scene_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, scenes: list, characters: list):
    """Обрабатывает нажатие на заблокированную сцену (по relationship progress)."""
    query = update.callback_query
    await query.answer()

    scene_id = query.data.split("_", 2)[2]  # locked_scene_{scene_id}
    chat_id = query.message.chat_id
    
    # Находим сцену
    scene = next((s for s in scenes if s['id'] == scene_id), None)
    if not scene:
        await query.edit_message_text("Ошибка: сцена не найдена.")
        return
    
    # Получаем текущего персонажа
    chat_history = await db.get_chat_history(chat_id, characters=characters)
    if not chat_history.active_character:
        await query.edit_message_text("Ошибка: сначала выберите персонажа (/start).")
        return
    
    char_id = chat_history.active_character['id']
    scene_unlock_threshold = scene.get('unlock_threshold', 0)
    
    # Получаем текущий прогресс
    from relationship_system.progress_manager import relationship_progress_manager
    current_progress = await relationship_progress_manager.get_progress(chat_id, char_id)
    
    lock_text = (
        f"🔒 *{scene.get('locked_name', scene['name'])}*\n\n"
        f"Эта сцена заблокирована!\n\n"
        f"📊 Требуется: *{scene_unlock_threshold}% близости*\n"
        f"💝 Ваш прогресс: *{current_progress}%*\n\n"
        f"Продолжайте общаться с {chat_history.active_character.get('name')}, "
        f"чтобы разблокировать эту сцену!"
    )
    
    # Добавляем кнопку "Назад к выбору сцены"
    keyboard = [[InlineKeyboardButton("↩️ Назад к выбору сцены", callback_data=f"char_{char_id}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if query.message.photo:
        await query.edit_message_caption(caption=lock_text, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await query.edit_message_text(text=lock_text, reply_markup=reply_markup, parse_mode='Markdown')


async def premium_scene_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, scenes: list):
    """Обрабатывает нажатие на заблокированную премиум сцену."""
    query = update.callback_query
    await query.answer()

    scene_id = query.data.split("_", 2)[2]  # premium_scene_{scene_id}
    chat_id = query.message.chat_id
    
    # Находим сцену
    scene = next((s for s in scenes if s['id'] == scene_id), None)
    if not scene:
        await query.edit_message_text("Ошибка: сцена не найдена.")
        return
    
    # Показываем сообщение о необходимости подписки
    from config import WEBAPP_URL
    
    webapp_url = f"{WEBAPP_URL}/subscription?chat_id={chat_id}"
    keyboard = [[InlineKeyboardButton("⭐ Оформить подписку", web_app=WebAppInfo(url=webapp_url))]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    premium_text = f"🔒 *{scene['name']}* - Премиум сцена\n\n"
    premium_text += f"_{scene.get('intro_text', '')[:100]}..._\n\n"
    premium_text += "⭐ Оформите подписку, чтобы получить доступ к эксклюзивным сценам и персонажам!"
    
    if query.message.photo:
        await query.edit_message_caption(
            caption=premium_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    else:
        await query.edit_message_text(
            text=premium_text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Глобальный обработчик ошибок. Ловит BadRequest и предлагает retry."""
    logger = logging.getLogger(__name__)
    logger.warning(f"Update {update} caused error {context.error}")

    # Проверяем, заблокировал ли пользователь бота
    error_message = str(context.error).lower()
    if any(blocked_msg in error_message for blocked_msg in [
        "bot was blocked by the user",
        "user is deactivated", 
        "bot can't initiate conversation with a user",
        "forbidden: bot was blocked"
    ]):
        # Пользователь заблокировал бота - удаляем его данные
        if update and hasattr(update, 'effective_user') and update.effective_user:
            user_id = update.effective_user.id
            logger.info(f"Пользователь {user_id} заблокировал бота. Удаляем его данные...")
            try:
                await db.delete_user_data(user_id)
                logger.info(f"Данные пользователя {user_id} успешно удалены")
            except Exception as e:
                logger.error(f"Ошибка при удалении данных пользователя {user_id}: {e}")
        return

    if isinstance(context.error, BadRequest):
        if "can't find end of the entity" in str(context.error).lower():
            # Ошибка парсинга Markdown
            if update and hasattr(update, 'effective_chat') and update.effective_chat:
                chat_id = update.effective_chat.id
                error_msg = "Неожиданная ошибка в форматировании сообщения. Нажмите кнопку для переотправки."
                keyboard = [[InlineKeyboardButton("🔄 Переотправить", callback_data="retry_message")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                try:
                    await context.bot.send_message(chat_id=chat_id, text=error_msg, reply_markup=reply_markup, parse_mode=None)
                except Exception as e:
                    logger.error(f"Не удалось отправить сообщение об ошибке: {e}")

    # Логируем все ошибки
    logger.error(f"Ошибка в боте: {context.error}", exc_info=context.error.__class__.__name__ != "BadRequest")
