import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import database as db
from utils import load_greetings, load_scenes
from ai_service import AIService
from dynamic_history import generate_and_save_story

logger = logging.getLogger(__name__)

async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /mode для выбора режима игры для активного персонажа."""
    chat_id = update.effective_chat.id
    characters = context.bot_data.get('characters', [])
    
    chat_history = await db.get_chat_history(chat_id, characters=characters)
    
    if not chat_history.active_character:
        await update.message.reply_text(
            "Сначала выберите персонажа с помощью команды /start или /characters."
        )
        return
    
    active_character = chat_history.active_character
    available_modes = active_character.get('game_modes', [])
    
    if not available_modes:
        await update.message.reply_text(
            "Для этого персонажа нет доступных игровых режимов."
        )
        return
    
    buttons = [
        [InlineKeyboardButton(mode['name'], callback_data=f"select_mode_{active_character['id']}_{mode['mode_id']}")]
        for mode in available_modes
    ]
    reply_markup = InlineKeyboardMarkup(buttons)
    
    await update.message.reply_text(
        "Выберите режим игры:",
        reply_markup=reply_markup
    )

async def select_mode_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора режима игры."""
    query = update.callback_query
    await query.answer()
    
    try:
        _, char_id, mode_id = query.data.split('_', 2)
    except ValueError:
        logger.error(f"Invalid callback data: {query.data}")
        await query.edit_message_text("Ошибка обработки выбора режима.")
        return
    
    chat_id = query.message.chat.id
    characters = context.bot_data.get('characters', [])
    
    chat_history = await db.get_chat_history(chat_id, characters=characters)
    
    if not chat_history.active_character:
        await query.edit_message_text("Нет активного персонажа. Выберите персонажа сначала.")
        return
    
    active_character = chat_history.active_character
    if char_id != active_character['id']:
        await query.edit_message_text("Персонаж был изменен во время выбора режима.")
        return
    
    chat_history.active_game_mode_id = mode_id
    
    # Найти режим в game_modes персонажа
    mode = next((m for m in active_character.get('game_modes', []) if m['mode_id'] == mode_id), None)
    if not mode:
        await query.edit_message_text("Режим не найден.")
        return
    
    # Получить welcome_message и отформатировать
    rules = mode['rules']
    user_name = chat_history.user_name or "путешественник"
    welcome_message = rules.get('welcome_message', '').format(user_name=user_name)
    
    if not welcome_message:
        welcome_message = f"Режим '{mode['name']}' активирован. Теперь вы можете начать общение."
    
    ai_service = context.bot_data.get('ai_service')
    if ai_service and mode and mode.get("rules", {}).get("type") == "dynamic_history_discovery":
        chat_history.history_generation_status = 'generating'
        
        game_mode_with_context = mode.copy()
        game_mode_with_context['character_id'] = char_id

        asyncio.create_task(
            generate_and_save_story(chat_id, game_mode_with_context, ai_service, characters, context)
        )
        logger.info(f"Запущена фоновая задача генерации истории для режима {mode_id}")
    
    await db.save_chat_history(chat_history)
    
    logger.info(f"Режим {mode_id} активирован для чата {chat_id}. Тип: {mode.get('rules', {}).get('type', 'unknown') if mode else 'no mode'}.")

    # Показываем welcome и затем сцены если доступны
    await query.edit_message_text(
        f"Режим *{mode['name']}* активирован.\n\n{welcome_message}",
        parse_mode='Markdown'
    )
    
    # Показываем выбор сцен если доступны
    available_scenes = active_character.get("available_scenes", [])
    if available_scenes:
        scenes = load_scenes()
        keyboard = []
        for scene_id in available_scenes:
            scene = next((s for s in scenes if s['id'] == scene_id), None)
            if scene:
                keyboard.append([InlineKeyboardButton(scene["name"], callback_data=f"scene_{scene_id}")])
        
        world_id = active_character.get('world_id')
        keyboard.append([InlineKeyboardButton("↩️ Назад к выбору персонажа", callback_data=f"back_to_characters_{world_id}")])
        
        markup = InlineKeyboardMarkup(keyboard)
        scene_text = "Теперь выбери сцену:"
        await context.bot.send_message(chat_id=chat_id, text=scene_text, reply_markup=markup, parse_mode='Markdown')
    else:
        # Free chat
        await context.bot.send_message(chat_id=chat_id, text="Начинаем общение в этом режиме.")

    logger.info(f"Режим {mode_id} активирован для чата {chat_id} и персонажа {char_id}")
