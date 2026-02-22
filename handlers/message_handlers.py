
import logging
import asyncio
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Message, WebAppInfo
from telegram.ext import ContextTypes
from telegram.constants import ChatAction

import database as db
from models import ChatHistory
from utils import setup_logging, format_error_message, save_chat_log
from relationship_system.relationship_visualizer import visualize_relationship
from config import ENABLE_AI_IMAGE_GENERATION, WEBAPP_URL, FREE_IMAGES_PER_DAY, ADMIN_USER_IDS as ADMINS
from data_loader import load_pricing
from . import formatting, image_handler, audio_handler # Импортируем новые модули
from handlers.game_handler import check_and_offer_game

import httpx
import random
from typing import Optional


logger = logging.getLogger(__name__)

def _clean_ai_artifacts(text: str) -> str:
    """Очищает AI ответ от некорректных токенов."""
    if not text:
        return text
    
    # Удаляем токены начала предложения
    text = re.sub(r'<｜begin▁of▁sentence｜>', '', text)
    text = re.sub(r'<<｜begin▁of▁sentence｜>', '', text)
    
    # Удаляем другие служебные токены
    text = re.sub(r'<\|.*?\|>', '', text)
    
    # Обрезаем если слишком длинное (Telegram лимит 4096 символов)
    MAX_MESSAGE_LENGTH = 3500  # Оставляем запас для форматирования
    if len(text) > MAX_MESSAGE_LENGTH:
        logger.warning(f"Сообщение слишком длинное ({len(text)} символов), обрезаем до {MAX_MESSAGE_LENGTH}...")
        text = text[:MAX_MESSAGE_LENGTH] + "..."
    
    return text.strip()

async def _show_typing_loop(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    try:
        while True:
            await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass

async def _send_bot_response(
    update: Update, 
    context: ContextTypes.DEFAULT_TYPE, 
    chat_id: int,
    chat_history: ChatHistory, 
    reply: str, 
    image_prompt: Optional[str] = None, 
    original_message: Optional[Message] = None,
    force_image: bool = False
) -> bool:
    """Централизованная функция для обработки и отправки ответа бота. Возвращает True, если была *предложена* генерация изображения."""
    # Очищаем AI артефакты перед форматированием
    reply = _clean_ai_artifacts(reply)
    processed_reply = formatting.format_reply_with_tags(reply)

    # --- Добавление информации о доверии ---
    active_mode_id = chat_history.active_game_mode_id
    active_mode = None
    if active_mode_id and chat_history.active_character:
        active_mode = next((m for m in chat_history.active_character.get("game_modes", []) if m["mode_id"] == active_mode_id), None)
    
    logger.info(f"send_bot_response for chat {chat_id}: active_mode_id = {active_mode_id}, mode_type = {active_mode.get('rules', {}).get('type') if active_mode else 'none'}")
    
    if chat_history.active_character:
        # Проверяем, является ли персонаж ролевым ботом
        is_roleplay = chat_history.active_character.get('is_roleplay_bot', True)
        
        if is_roleplay:
            # Добавляем информацию о lewdness только для ролевых ботов
            lewdness_level = getattr(chat_history, 'lewdness_level', 0)
            
            # Получаем название уровня lewdness из системы
            try:
                from lewdness_system import lewdness_manager
                lewdness_name = lewdness_manager.get_level_name(lewdness_level)
            except Exception as e:
                logger.warning(f"Не удалось получить название уровня lewdness: {e}")
                lewdness_name = "unknown"
            
            # Используем визуализацию с сердечками
            status_info = visualize_relationship(lewdness_level, lewdness_name)
            processed_reply += status_info
    
    # --- Определение, нужно ли предлагать генерацию изображения ---
    image_generation_offered = False
    # Теперь buttons - это список рядов
    webapp_url = f"{WEBAPP_URL}/gifts?chat_id={update.effective_user.id}"
    button_rows = [
        [
            InlineKeyboardButton("🔄", callback_data="regenerate"),
            InlineKeyboardButton("🎁", web_app=WebAppInfo(url=webapp_url))
        ]
    ]

    # Проверяем, нужно ли вообще предлагать генерацию 
    char = chat_history.active_character
    should_generate = (
        image_prompt 
        and char 
        and char.get("ai_image_generation_settings", {}).get("enabled", False)
        and ENABLE_AI_IMAGE_GENERATION
    )

    if should_generate:
        generation_interval = char.get("ai_image_generation_settings", {}).get("generation_interval", 999)
        # Если мы форсируем генерацию (например, при регенерации) ИЛИ подошел интервал
        if force_image or chat_history.image_generation_counter >= generation_interval:
            chat_history.pending_image_prompt = image_prompt
            # Добавляем новый ряд с кнопкой
            button_rows.append([InlineKeyboardButton("🎨 Показать изображение", callback_data="generate_image")])
            image_generation_offered = True
            chat_history.image_generation_counter = 0 # Сбрасываем счетчик после предложения
            # Немедленно сохраняем историю, чтобы pending_image_prompt не потерлся
            asyncio.create_task(db.save_chat_history(chat_history))

    # --- Генерация Quick Replies (AI-подсказки для ответов) ---
    # Будет создана ПОСЛЕ отправки основного сообщения как ReplyKeyboardMarkup
    
    # --- Отправка финального сообщения ---
    reply_markup = InlineKeyboardMarkup(button_rows)

    if original_message:
        await original_message.delete()

    bot_message = None
    # Изображение здесь больше не отправляется, только текст
    if processed_reply: 
        bot_message = await context.bot.send_message(
            chat_id=update.effective_chat.id, 
            text=processed_reply, 
            reply_markup=reply_markup
        )

    if bot_message:
        chat_history.last_bot_message_id = bot_message.message_id
    
    # --- Генерация и отправка аудио ---
    if chat_history.active_character and chat_history.active_character.get("voice_settings"):
        voice_settings = chat_history.active_character.get("voice_settings")
        
        # Проверяем, включена ли генерация голосовых сообщений
        if voice_settings.get("enabled", True):
            logger.info(f"[TTS] Генерация голосовых включена для персонажа {chat_history.active_character.get('name')}")
            # Генерируем аудио из оригинального, неформатированного ответа
            audio_content = await audio_handler.generate_audio_from_text(reply, voice_settings)
            if audio_content:
                await context.bot.send_voice(
                    chat_id=update.effective_chat.id,
                    voice=audio_content
                )
                logger.info(f"[TTS] Голосовое сообщение отправлено")
            else:
                logger.warning(f"[TTS] Не удалось сгенерировать аудио")
        else:
            logger.info(f"[TTS] Генерация голосовых отключена в настройках персонажа {chat_history.active_character.get('name')}")
    
    # --- Генерация Quick Replies (ReplyKeyboardMarkup) ---
    if chat_history.active_character:
        try:
            ai_service = context.bot_data.get("ai_service")
            
            if ai_service and hasattr(ai_service, 'quick_replies_generator'):
                logger.info(f"[QUICK_REPLIES] Генерация вариантов ответов для чата {chat_id}")
                quick_replies = await ai_service.quick_replies_generator.generate(chat_history, reply)
                
                if quick_replies:
                    from telegram import ReplyKeyboardMarkup, KeyboardButton
                    
                    # Создаем кнопки для ReplyKeyboardMarkup
                    from quick_replies_system.quick_replies_handler import QuickRepliesHandler
                    success_emoji = QuickRepliesHandler.get_success_emoji()
                    
                    keyboard = []
                    for qr in quick_replies.replies:
                        # Используем конфиг для эмодзи успеха
                        if qr.is_correct and success_emoji:
                            text = f"{success_emoji} {qr.text}"
                        else:
                            text = qr.text
                        keyboard.append([KeyboardButton(text)])
                    
                    # Создаем Reply клавиатуру (one_time_keyboard удалит после использования)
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
                    
                    logger.info(f"[QUICK_REPLIES] Отправлена ReplyKeyboardMarkup с {len(keyboard)} вариантами")
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка генерации quick replies: {e}", exc_info=True)
    # ----------------------------------

    return image_generation_offered


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE, scenes: list):
    """Основной обработчик текстовых сообщений с динамической генерацией изображений."""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    user_message = update.message.text


    from utils import log_chat
    log_chat(user_message, user=update.effective_user, character_name=None)

    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        # Проверяем, является ли сообщение выбором из Quick Replies
        from quick_replies_system.quick_replies_handler import QuickRepliesHandler
        success_emoji = QuickRepliesHandler.get_success_emoji()
        
        if success_emoji and user_message.startswith(f"{success_emoji} "):
            # Это правильный ответ! Удаляем эмодзи и увеличиваем lewdness
            emoji_len = len(success_emoji) + 1  # +1 для пробела
            user_message = user_message[emoji_len:]
            
            # Загружаем историю для обновления lewdness
            chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
            
            # Увеличиваем lewdness за правильный ответ
            LEWDNESS_BONUS = 3  # Снижен для плавного прогресса по актам
            old_lewdness = chat_history.lewdness_level
            chat_history.lewdness_level = min(100, old_lewdness + LEWDNESS_BONUS)
            
            logger.info(f"[QUICK_REPLIES] ✅ Правильный ответ! Lewdness: {old_lewdness} -> {chat_history.lewdness_level}")
            
            # Сохраняем изменения
            await db.save_chat_history(chat_history)
        
        # Проверяем лимиты сообщений
        can_send, limit_type = await db.can_send_message(user_id)
        
        if not can_send:
            # Показываем сообщение о превышении лимита
            messages_today = await db.get_messages_today(user_id)
            crystal_balance = await db.get_crystal_balance(user_id)
            pricing_config = load_pricing()
            free_messages_limit = pricing_config.get("settings", {}).get("free_messages_per_day", 10)
            
            limit_text = f"💎 Лимит сообщений исчерпан!\n\n"
            limit_text += f"📊 Использовано сегодня: {messages_today}/{free_messages_limit} бесплатных\n"
            limit_text += f"💎 Кристаллы: {crystal_balance}\n\n"
            limit_text += f"Для продолжения общения:\n"
            limit_text += f"• Купите кристаллы 💎\n"
            limit_text += f"• Оформите премиум подписку ⭐\n"
            limit_text += f"• Подождите до завтра для сброса лимита"
            
            webapp_url = f"{WEBAPP_URL}/gifts?chat_id={user_id}"
            from telegram import WebAppInfo
            keyboard = [
                [InlineKeyboardButton("💎 Купить кристаллы", web_app=WebAppInfo(url=webapp_url))],
                [InlineKeyboardButton("⭐ Премиум подписка", callback_data="show_subscription")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id=chat_id,
                text=limit_text,
                reply_markup=reply_markup
            )
            return
        # ДИАГНОСТИКА: Очищаем кэш перед загрузкой из БД
        if 'chat_history' in context.user_data:
            del context.user_data['chat_history']
            logger.info(f"[HANDLE_MSG] Очищен кэш chat_history для чата {chat_id}")
        
        ai_service = context.bot_data.get("ai_service")
        chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
        
        # ДИАГНОСТИКА: Логируем активного персонажа
        active_char_name = chat_history.active_character.get('name', 'None') if chat_history.active_character else 'None'
        active_char_id = chat_history.active_character.get('id', 'None') if chat_history.active_character else 'None'
        logger.info(f"[HANDLE_MSG] Обработка сообщения для чата {chat_id}, активный персонаж: {active_char_name} (ID: {active_char_id})")

        try:
            user_message_for_ai = user_message
            # is_scene_setup_turn = False # Флаг больше не нужен

            # --- ЛОГИКА ПЕРВОГО ХОДА И СТАРТА ИГРЫ ---
            if chat_history.pending_scene_id:
                scene = next((s for s in scenes if s['id'] == chat_history.pending_scene_id), None)
                if not scene: # Обработка ошибки, если сцена не найдена
                    await update.message.reply_text("Произошла ошибка при выборе сцены, попробуйте снова. /start")
                    return

                if chat_history.user_name is None:
                    user_name = user_message.strip()
                    chat_history.user_name = user_name
                    chat_history.pending_scene_id = None

                    active_mode = None
                    if chat_history.active_game_mode_id and chat_history.active_character:
                        active_mode = next((m for m in chat_history.active_character.get("game_modes", []) if m["mode_id"] == chat_history.active_game_mode_id), None)
                    
                    if active_mode:
                        welcome_message = active_mode.get("rules", {}).get("welcome_message")
                        # 1. Отправляем приветственное сообщение режима, если оно есть
                        if welcome_message:
                            welcome_text = welcome_message.format(user_name=user_name)
                            bot_message = await context.bot.send_message(chat_id, welcome_text)
                            from utils import log_chat
                            log_chat(welcome_text, character_name=chat_history.active_character.get("name") if chat_history.active_character else "Bot")

                        # 2. Если режим - загадки, отправляем первую загадку и ждем ответа
                        if active_mode.get("rules", {}).get("type") == "riddle_challenge":
                            riddles = active_mode.get("rules", {}).get("items", [])
                            if riddles: # Проверяем, что загадки есть
                                first_riddle = riddles[0]['riddle']
                                riddle_message = await context.bot.send_message(chat_id, first_riddle)
                                # ВАЖНЕЙШЕЕ ИСПРАВЛЕНИЕ: Сохраняем ID сообщения с загадкой
                                chat_history.last_bot_message_id = riddle_message.message_id
                                log_chat(first_riddle, character_name=chat_history.active_character.get("name") if chat_history.active_character else "Bot")
                        
                            await db.save_chat_history(chat_history) # Сохраняем состояние
                            return # ВАЖНО: Завершаем обработку, чтобы не вызывать AI дважды

                    # Если игрового режима нет, просто продолжаем и даем AI ответить
                    user_message_for_ai = user_message
                else:
                    # Resume: clear pending, use original message
                    chat_history.pending_scene_id = None
                    user_message_for_ai = user_message
                    await db.save_chat_history(chat_history)
            # --- КОНЕЦ ЛОГИКИ ПЕРВОГО ХОДА ---

            if not chat_history.active_character:
                # Fallback if no active character
                fallback_reply = "Пожалуйста, выберите персонажа, отправив команду /characters, чтобы я могла ответить."
                bot_message = await context.bot.send_message(chat_id, fallback_reply)
                from utils import log_chat
                log_chat(fallback_reply, character_name="Bot")
                chat_history.last_bot_message_id = bot_message.message_id
                await db.save_chat_history(chat_history)
                return


            # --- Оценка инсайта пользователя (ДО генерации ответа) ---
            active_mode_id = chat_history.active_game_mode_id
            active_mode = None
            if active_mode_id and chat_history.active_character:
                active_mode = next((m for m in chat_history.active_character.get("game_modes", []) if m["mode_id"] == active_mode_id), None)
            
            logger.info(f"Insight evaluation for chat {chat_id}: mode_id = {active_mode_id}, type = {active_mode.get('rules', {}).get('type') if active_mode else 'none'}, has_evaluation_prompt = {active_mode.get('rules', {}).get('evaluation_prompt') is not None if active_mode else False}")
            
            if active_mode and active_mode.get("rules", {}).get("evaluation_prompt"):
                insight_result, reason = await ai_service.evaluate_user_insight(chat_history, user_message, active_mode)
                logger.info(f"Insight result for chat {chat_id}: {insight_result}, reason: {reason}")
            
                if insight_result:
                    # ПОВЫШАЕМ ДОВЕРИЕ И ИНДЕКС ТОЛЬКО ПОСЛЕ УСПЕШНОЙ ПРОВЕРКИ
                    max_trust = len(chat_history.active_character.get("trust_levels", {})) - 1
                    if chat_history.trust_level < max_trust:
                        chat_history.trust_level += 1
                        logger.info(f"Уровень доверия для чата {chat_id} повышен до {chat_history.trust_level}")
                        
                        # --- ОБНОВЛЕНИЕ УРОВНЯ ПОШЛОСТИ ---
                        trust_config = chat_history.active_character.get("trust_levels", {})
                        new_lewdness_setting = trust_config.get(str(chat_history.trust_level), {})
                        if new_lewdness_level := new_lewdness_setting.get("lewdness_level"):
                            chat_history.lewdness_level = new_lewdness_level
                            logger.info(f"Уровень пошлости для чата {chat_id} обновлен до {chat_history.lewdness_level} в соответствии с уровнем доверия.")
                        # --- КОНЕЦ ОБНОВЛЕНИЯ ---

                    if active_mode.get("rules", {}).get("type") == "riddle_challenge":
                        chat_history.riddle_index += 1
                        logger.info(f"Увеличен riddle_index для чата {chat_id} до {chat_history.riddle_index}")
                    
                    # --- НЕМЕДЛЕННОЕ СОХРАНЕНИЕ --- 
                    # Гарантируем, что прогресс сохранится, даже если дальше будет ошибка
                    await db.save_chat_history(chat_history)
                    logger.info(f"Принудительно сохранена история для чата {chat_id} после успешного ответа.")

            else:
                logger.info(f"No insight evaluation for chat {chat_id}: missing mode or prompt")

            # --- Конец оценки ---

            if chat_history.last_bot_message_id:
                try:
                    await context.bot.edit_message_reply_markup(chat_id, chat_history.last_bot_message_id, reply_markup=None)
                except Exception as e:
                    logger.warning(f"Не удалось убрать кнопки у предыдущего сообщения: {e}")

            # ВАЖНО: Сохраняем last_user_message ДО попытки генерации, чтобы регенерация работала даже при ошибке API
            chat_history.last_user_message = user_message
            
            typing_task = asyncio.create_task(_show_typing_loop(context, chat_id))
            try:
                reply, image_prompt = await ai_service.generate_response_with_image_prompt(chat_history, user_message_for_ai)
                log_chat(f"Bot: {reply}", character_name=chat_history.active_character.get("name") if chat_history.active_character else "Bot")
            finally:
                typing_task.cancel()

            chat_history.image_generation_counter += 1
            image_was_offered = await _send_bot_response(update, context, chat_id, chat_history, reply, image_prompt)
            
            # НАДЕЖНО: Проверяем game_trigger у активной сцены
            try:
                if chat_history.active_scene_id:
                    # ИСПРАВЛЕНО: используем параметр scenes, а не context.bot_data
                    active_scene = next((s for s in scenes if s.get('id') == chat_history.active_scene_id), None)
                    logger.info(f"[GAME_TRIGGER] Активная сцена: {chat_history.active_scene_id}, найдена: {active_scene is not None}")
                    
                    if active_scene:
                        game_trigger = active_scene.get('game_trigger')
                        logger.info(f"[GAME_TRIGGER] game_trigger = {game_trigger}")
                        
                        if game_trigger:
                            # Проверяем не предлагали ли уже этую игру
                            async with db.get_db_connection() as conn:
                                cursor = await conn.cursor()
                                await cursor.execute('''
                                    SELECT id FROM game_sessions 
                                    WHERE user_id = ? AND game_id = ?
                                ''', (user_id, game_trigger))
                                existing_game = await cursor.fetchone()
                            
                            logger.info(f"[GAME_TRIGGER] Существующая игра: {existing_game is not None}")
                            
                            # Если игры нет - предлагаем
                            if not existing_game:
                                if game_trigger == 'safe_crack':
                                    from handlers.game_handler import offer_safe_crack_game
                                    await offer_safe_crack_game(update, context)
                                    logger.info(f"🎮 НАДЕЖНО: Предложена игра {game_trigger} на сцене {chat_history.active_scene_id}")
            except Exception as e:
                logger.error(f"Ошибка game trigger: {e}", exc_info=True)
            
            # Проверяем и обновляем прогресс отношений
            if chat_history.active_character:
                # Проверяем, является ли персонаж ролевым ботом
                is_roleplay = chat_history.active_character.get('is_roleplay_bot', True)
                
                if is_roleplay:
                    try:
                        from relationship_system.progress_manager import relationship_progress_manager
                        
                        character_id = chat_history.active_character.get('id')
                        current_lewdness = getattr(chat_history, 'lewdness_level', 0)
                        
                        unlocked, threshold = await relationship_progress_manager.check_and_update_threshold(
                            user_id, character_id, current_lewdness
                        )
                        
                        if unlocked:
                            # Находим разблокированную сцену
                            scenes = context.bot_data.get('scenes', [])
                            unlocked_scene = relationship_progress_manager.find_scene_for_threshold(
                                scenes, threshold, character_id
                            )
                            
                            if unlocked_scene:
                                # 🎭 ВАЖНО: Применяем роль пользователя к сцене ПЕРЕД использованием
                                from database import get_user_role_for_character
                                user_role = await get_user_role_for_character(user_id, character_id)
                                
                                if 'role_variants' in unlocked_scene:
                                    from api.scenes import apply_role_to_scene
                                    unlocked_scene = apply_role_to_scene(unlocked_scene, user_role)
                                    logger.info(f"🎭 Применена роль '{user_role}' к разблокированной сцене {unlocked_scene.get('id')}")
                                
                                scene_name = unlocked_scene.get('name', 'новая сцена')
                                scene_intro = unlocked_scene.get('intro_text', '')
                                scene_image = unlocked_scene.get('image')
                                
                                # Показываем intro сразу для ВСЕХ типов сцен
                                intro_message = f"🔓 *Разблокирована новая сцена!*\n\n**{scene_name}**\n\n{scene_intro}"
                                
                                # Отправляем с изображением если есть
                                if scene_image:
                                    try:
                                        from pathlib import Path
                                        image_path = Path(scene_image)
                                        logger.info(f"[SCENE_IMAGE] Попытка загрузить: {image_path}")
                                        
                                        if image_path.exists():
                                            with open(image_path, 'rb') as photo:
                                                await context.bot.send_photo(
                                                    chat_id=chat_id,
                                                    photo=photo,
                                                    caption=intro_message
                                                )
                                            logger.info(f"[SCENE_IMAGE] ✅ Отправлено изображение {image_path}")
                                        else:
                                            logger.warning(f"[SCENE_IMAGE] ⚠️ Файл не найден: {image_path}")
                                            await context.bot.send_message(chat_id=chat_id, text=intro_message)
                                    except Exception as e:
                                        logger.error(f"[SCENE_IMAGE] ❌ Ошибка отправки изображения: {e}")
                                        await context.bot.send_message(chat_id=chat_id, text=intro_message)
                                else:
                                    await context.bot.send_message(chat_id=chat_id, text=intro_message)
                                
                                # Сохраняем предыдущую локацию если нужно
                                current_scene_id = chat_history.active_scene_id
                                if current_scene_id:
                                    current_scene = next((s for s in scenes if s.get('id') == current_scene_id), None)
                                    if current_scene and current_scene.get('scene_type') == 'location':
                                        chat_history.previous_location_scene_id = current_scene_id
                                
                                # Переключаем на новую сцену
                                chat_history.active_scene_id = unlocked_scene['id']
                                await db.save_chat_history(chat_history)
                                logger.info(f"🎬 Переключено на сцену {unlocked_scene['id']}")
                                
                                # ПРОВЕРЯЕМ НУЖНА ЛИ ИГРА ДЛЯ ЭТОЙ СЦЕНЫ
                                if (character_id == 'ayako_minami_character' and 
                                    unlocked_scene['id'] == 'ayako_secret'):
                                    try:
                                        # Небольшая задержка чтобы intro показалось первым
                                        await asyncio.sleep(1)
                                        from handlers.game_handler import offer_safe_crack_game
                                        await offer_safe_crack_game(update, context)
                                        logger.info(f"🎮 Предложена игра взлома сейфа при входе на сцену ayako_secret")
                                    except Exception as game_err:
                                        logger.error(f"Ошибка предложения игры при разблокировке: {game_err}")
                                
                                # Генерируем quick replies как будто intro - это обычное сообщение персонажа
                                try:
                                    # Используем обычный generate(), передав intro текст как "ответ" персонажа
                                    quick_replies = await ai_service.quick_replies_generator.generate(
                                        chat_history, scene_intro
                                    )
                                    
                                    if quick_replies:
                                        from telegram import ReplyKeyboardMarkup, KeyboardButton
                                        from quick_replies_system.quick_replies_handler import QuickRepliesHandler
                                        success_emoji = QuickRepliesHandler.get_success_emoji()
                                        
                                        keyboard = []
                                        for qr in quick_replies.replies:
                                            if qr.is_correct and success_emoji:
                                                text = f"{success_emoji} {qr.text}"
                                            else:
                                                text = qr.text
                                            keyboard.append([KeyboardButton(text)])
                                        
                                        reply_keyboard = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
                                        await context.bot.send_message(chat_id=chat_id, text="💬 Ваш ответ:", reply_markup=reply_keyboard)
                                        logger.info(f"[SCENE_UNLOCK] ✅ Отправлены quick replies для intro сцены {unlocked_scene['id']}")
                                except Exception as e:
                                    logger.error(f"[SCENE_UNLOCK] Ошибка генерации quick replies: {e}", exc_info=True)
                            else:
                                # Фоллбэк если сцена не найдена
                                unlock_text = f"🎉 *Новый уровень отношений!*\n\n"
                                unlock_text += f"Вы достигли {threshold}% близости с {chat_history.active_character.get('name')}!\n"
                                unlock_text += f"Разблокированы новые сцены для общения."
                                
                                await context.bot.send_message(
                                    chat_id=chat_id,
                                    text=unlock_text
                                )
                                logger.info(f"🔓 Разблокирован порог {threshold}% для user={user_id}, character={character_id}")
                    except Exception as e:
                        logger.error(f"Ошибка при проверке прогресса отношений: {e}", exc_info=True)
            
            # Потребляем лимит сообщения после успешной обработки
            consumed_type = await db.consume_message_limit(user_id)
            logger.info(f"Потреблен лимит сообщения для пользователя {user_id}: {consumed_type}")
            
            # 🏆 ПРОВЕРКА МИКРО-ДОСТИЖЕНИЙ
            if chat_history.active_character:
                try:
                    from micro_achievements_system.manager import micro_achievement_manager
                    from micro_achievements_system.detectors.message_detector import MessageDetector
                    from micro_achievements_system.detectors.compliment_detector import ComplimentDetector
                    
                    character_id = chat_history.active_character.get('id')
                    
                    # Формируем контекст для детекторов
                    detector_context = {
                        'user_message': user_message,
                        'bot_reply': reply,
                        'chat_history': chat_history
                    }
                    
                    # Проверяем MessageDetector -> first_message
                    message_detector = MessageDetector()
                    if await message_detector.check(user_id, character_id, detector_context):
                        unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                            user_id, character_id, 'first_message'
                        )
                        
                        if unlocked:
                            achievement_name = achievement.get('name', {}).get('ru', 'Новое достижение')
                            achievement_icon = achievement.get('icon', '🏆')
                            crystals = achievement.get('reward_crystals', 0)
                            
                            notification = f"{achievement_icon} *Достижение разблокировано!*\n\n"
                            notification += f"**{achievement_name}**\n"
                            
                            if crystals > 0:
                                notification += f"💎 Награда: +{crystals} кристаллов"
                            
                            await context.bot.send_message(
                                chat_id=chat_id,
                                text=notification
                            )
                            logger.info(f"🏆 Отправлено уведомление о достижении first_message")
                    
                    # Проверяем ComplimentDetector -> first_compliment
                    compliment_detector = ComplimentDetector()
                    if await compliment_detector.check(user_id, character_id, detector_context):
                        unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                            user_id, character_id, 'first_compliment'
                        )
                        
                        if unlocked:
                            achievement_name = achievement.get('name', {}).get('ru', 'Новое достижение')
                            achievement_icon = achievement.get('icon', '🏆')
                            crystals = achievement.get('reward_crystals', 0)
                            
                            notification = f"{achievement_icon} *Достижение разблокировано!*\n\n"
                            notification += f"**{achievement_name}**\n"
                            
                            if crystals > 0:
                                notification += f"💎 Награда: +{crystals} кристаллов"
                            
                            await context.bot.send_message(
                                chat_id=chat_id,
                                text=notification
                            )
                            logger.info(f"🏆 Отправлено уведомление о достижении first_compliment")
                    
                    # Проверяем CuriosityDetector -> curious_mind
                    from micro_achievements_system.detectors.curiosity_detector import CuriosityDetector
                    
                    curiosity_context = {
                        'user_message': user_message,
                        'bot_reply': reply,
                        'ai_service': ai_service
                    }
                    
                    curiosity_detector = CuriosityDetector()
                    if await curiosity_detector.check(user_id, character_id, curiosity_context):
                        unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                            user_id, character_id, 'curious_mind'
                        )
                        
                        if unlocked:
                            achievement_name = achievement.get('name', {}).get('ru', 'Новое достижение')
                            achievement_icon = achievement.get('icon', '🏆')
                            crystals = achievement.get('reward_crystals', 0)
                            
                            notification = f"{achievement_icon} *Достижение разблокировано!*\n\n"
                            notification += f"**{achievement_name}**\n"
                            
                            if crystals > 0:
                                notification += f"💎 Награда: +{crystals} кристаллов"
                            
                            await context.bot.send_message(
                                chat_id=chat_id,
                                text=notification
                            )
                            logger.info(f"🏆 Отправлено уведомление о достижении curious_mind")
                    
                    # Проверяем MessageCountDetector -> chatty_hundred
                    from micro_achievements_system.detectors.message_count_detector import MessageCountDetector
                    
                    count_context = {
                        'chat_history': chat_history
                    }
                    
                    count_detector = MessageCountDetector()
                    if await count_detector.check(user_id, character_id, count_context):
                        unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                            user_id, character_id, 'chatty_hundred'
                        )
                        
                        if unlocked:
                            achievement_name = achievement.get('name', {}).get('ru', 'Новое достижение')
                            achievement_icon = achievement.get('icon', '🏆')
                            crystals = achievement.get('reward_crystals', 0)
                            
                            notification = f"{achievement_icon} *Достижение разблокировано!*\n\n"
                            notification += f"**{achievement_name}**\n"
                            
                            if crystals > 0:
                                notification += f"💎 Награда: +{crystals} кристаллов"
                            
                            await context.bot.send_message(
                                chat_id=chat_id,
                                text=notification
                            )
                            logger.info(f"🏆 Отправлено уведомление о достижении chatty_hundred")
                except Exception as e:
                    logger.error(f"Ошибка при проверке микро-достижений: {e}", exc_info=True)
            
            # last_user_message уже сохранен выше, перед генерацией
            await db.save_chat_history(chat_history)

        except Exception as e:
            logger.error(f"Критическая ошибка в handle_message: {e}", exc_info=True)
            if task := context.user_data.get('pre_generation_task'):
                task.cancel()
                context.user_data.pop('pre_generation_task')
            await update.message.reply_text(format_error_message("unexpected_error", str(e)))


async def regenerate_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает нажатие кнопки перегенерации ответа."""
    query = update.callback_query
    await query.answer()
    
    chat_id = query.message.chat_id
    original_message = query.message
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        ai_service = context.bot_data.get("ai_service")

        try:
            chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
            if not chat_history.last_user_message:
                await query.edit_message_text(format_error_message("no_previous_message"))
                return

            status_text = "🔄 Регенерация ответа..."
            if original_message.text:
                await query.edit_message_text(status_text, reply_markup=None)
            elif original_message.photo:
                await query.edit_message_caption(caption=status_text, reply_markup=None)

            typing_task = asyncio.create_task(_show_typing_loop(context, chat_id))
            try:
                new_reply, new_image_prompt = await ai_service.generate_response_with_image_prompt(
                    chat_history, chat_history.last_user_message
                )
            finally:
                typing_task.cancel()

            await _send_bot_response(
                update, context, chat_id, chat_history, new_reply, new_image_prompt, original_message=original_message, force_image=True
            )

            await db.save_chat_history(chat_history)

        except Exception as e:
            logger.error(f"Ошибка при регенерации: {e}", exc_info=True)
            error_message = format_error_message("unexpected_error", str(e))
            try:
                if original_message.text:
                    await original_message.edit_text(error_message)
                elif original_message.caption:
                    await original_message.edit_caption(caption=error_message)
                else:
                    await context.bot.send_message(chat_id, error_message)
            except Exception as inner_e:
                logger.error(f"Не удалось даже отправить сообщение об ошибке регенерации: {inner_e}")
                await context.bot.send_message(chat_id, error_message)


async def generate_image_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает нажатие кнопки 'Показать изображение'."""
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
        image_prompt = chat_history.pending_image_prompt

        if not image_prompt:
            try:
                await query.edit_message_text(
                    text=query.message.text + "\n\n(Изображение уже было сгенерировано или промпт истек.)"
                )
            except Exception as e:
                logger.info(f"Не удалось отредактировать сообщение об истекшем промпте (возможно, оно было удалено): {e}")
            return

        # Check if already generating
        if context.chat_data.get('generating_image', False):
            try:
                await query.edit_message_text(
                    text=query.message.text + "\n\n(Генерация изображения уже запущена...)"
                )
            except Exception as e:
                logger.warning(f"Could not update message for ongoing gen: {e}")
            return

        # Убираем кнопку с сообщения
        current_buttons = query.message.reply_markup.inline_keyboard
        new_buttons = [row for row in current_buttons if not any(button.callback_data == 'generate_image' for button in row)]
        try:
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(new_buttons) if new_buttons else None)
        except Exception as e:
            logger.info(f"Не удалось убрать кнопку (возможно, сообщение было удалено): {e}")

        # Limit checks
        gen_settings = chat_history.active_character.get("ai_image_generation_settings", {})
        user_id = query.from_user.id
        is_free_gen = True

        # Skip limit checks for admins
        if user_id not in ADMINS:
            free_today = await db.get_free_images_today(user_id)
            bonus_today = await db.get_bonus_images_today(user_id)
            can_generate_free = free_today < FREE_IMAGES_PER_DAY
            can_use_bonus = bonus_today > 0
            
            # Логируем остаток генераций
            remaining_free = FREE_IMAGES_PER_DAY - free_today
            logger.info(f"[IMAGE_LIMITS] User {user_id}: осталось {remaining_free}/{FREE_IMAGES_PER_DAY} бесплатных, бонус: {bonus_today}")
            
            if not can_generate_free and not can_use_bonus:
                character_name = chat_history.active_character.get('name', 'персонажу') if chat_history.active_character else 'персонажу'
                limit_text = f"😔 Вы исчерпали {FREE_IMAGES_PER_DAY} бесплатные генерации изображений на сегодня!\nПодарок {character_name} даст +10 дополнительных.\n"
                limit_text += f"Использовано: {free_today}/{FREE_IMAGES_PER_DAY} бесплатных. Бонус: {bonus_today}."
                webapp_url = f"{WEBAPP_URL}/gifts?chat_id={user_id}"
                keyboard = [[InlineKeyboardButton("📸 Заказать фотосессию", web_app=WebAppInfo(url=webapp_url))]]
                markup = InlineKeyboardMarkup(keyboard)
                await context.bot.send_message(chat_id, text=limit_text, reply_markup=markup)
                return

            is_free_gen = can_generate_free

        # Create status message
        status_msg = await context.bot.send_message(
            chat_id=chat_id,
            text="🎨 Создаю изображение... (0%)"
        )
        await context.bot.pin_chat_message(chat_id=chat_id, message_id=status_msg.message_id)
        context.chat_data['generating_image'] = True
        context.chat_data['status_msg_id'] = status_msg.message_id

        reply_to = query.message.message_id

        # Start background task
        image_gen_task = asyncio.create_task(
            image_handler.generate_and_send_image(
                context, chat_id, image_prompt, chat_history, user_id, is_free_gen,
                status_msg.message_id, reply_to
            )
        )
        # Optional: store task to cancel if needed: context.chat_data['image_gen_task'] = image_gen_task

        # Clear pending
        chat_history.pending_image_prompt = None
        await db.save_chat_history(chat_history)

        await context.bot.send_message(
            chat_id=chat_id,
            text="Генерация изображения запущена в фоне. Вы можете продолжить общение с персонажем!",
            reply_to_message_id=reply_to
        )

        await query.answer("🎨 Генерация изображения запущена!")
