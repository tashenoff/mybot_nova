"""
Обработчик голосовых сообщений для транскрипции через GPT-4o
"""
import asyncio
import logging
import os
import tempfile
from typing import Optional
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ChatAction

import database as db
from models import ChatHistory
from utils import format_error_message
from .message_handlers import handle_message

logger = logging.getLogger(__name__)


async def handle_voice_message(update: Update, context: ContextTypes.DEFAULT_TYPE, scenes: list):
    """Обработчик голосовых сообщений с транскрипцией через GPT-4o"""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    voice = update.message.voice

    logger.info(f"🎤 [VOICE] Получено голосовое сообщение от пользователя {user_id} в чате {chat_id}")
    
    # Отправляем индикатор "печатает"
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
    
    # Проверяем лимиты сообщений (как для текстовых сообщений)
    can_send, limit_type = await db.can_send_message(user_id)
    
    if not can_send:
        messages_today = await db.get_messages_today(user_id)
        crystal_balance = await db.get_crystal_balance(user_id)
        
        from data_loader import load_pricing
        pricing_config = load_pricing()
        free_messages_limit = pricing_config.get("settings", {}).get("free_messages_per_day", 10)
        
        limit_text = f"💎 Лимит сообщений исчерпан!\n\n"
        limit_text += f"📊 Использовано сегодня: {messages_today}/{free_messages_limit} бесплатных\n"
        limit_text += f"💎 Кристаллы: {crystal_balance}\n\n"
        limit_text += f"Голосовые сообщения также учитываются в лимите.\n"
        limit_text += f"Для продолжения общения:\n"
        limit_text += f"• Купите кристаллы 💎\n"
        limit_text += f"• Оформите премиум подписку ⭐\n"
        limit_text += f"• Подождите до завтра для сброса лимита"
        
        from config import WEBAPP_URL
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
        
        webapp_url = f"{WEBAPP_URL}/gifts?chat_id={user_id}"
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

    # Получаем AI сервис
    ai_service = context.bot_data.get("ai_service")
    if not ai_service:
        logger.error("[VOICE] AI сервис недоступен")
        await update.message.reply_text(format_error_message("service_unavailable"))
        return

    # Проверяем доступность транскрипции
    if not ai_service.is_transcription_available():
        logger.error("[VOICE] Сервис транскрипции недоступен")
        await update.message.reply_text(
            "🎤 Извините, функция транскрипции голосовых сообщений временно недоступна. "
            "Пожалуйста, отправьте текстовое сообщение."
        )
        return

    # Определяем язык пользователя (можно расширить логику определения)
    chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
    user_language = "ru"  # По умолчанию русский, можно улучшить определение
    
    # Проверяем формат файла (Telegram обычно отправляет .ogg)
    if not await ai_service.is_supported_audio_format("voice.ogg"):
        logger.warning(f"[VOICE] Неподдерживаемый формат аудио: {voice.mime_type}")
        # Все равно пробуем, так как Telegram обычно отправляет в поддерживаемых форматах

    # Отправляем статус обработки
    status_message = await context.bot.send_message(
        chat_id=chat_id,
        text="🎤 Обрабатываю голосовое сообщение...",
        reply_to_message_id=update.message.message_id
    )

    try:
        # Скачиваем голосовое сообщение с увеличенным таймаутом
        try:
            file = await context.bot.get_file(voice.file_id)
        except Exception as e:
            logger.error(f"[VOICE] Ошибка получения файла от Telegram: {e}")
            await status_message.edit_text(
                "❌ Не удалось получить голосовое сообщение от Telegram. "
                "Попробуйте отправить сообщение ещё раз."
            )
            return
        
        # Создаем временный файл
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as temp_file:
            temp_file_path = temp_file.name
            try:
                await file.download_to_drive(temp_file_path)
            except Exception as e:
                logger.error(f"[VOICE] Ошибка скачивания файла: {e}")
                await status_message.edit_text(
                    "❌ Не удалось скачать голосовое сообщение. "
                    "Попробуйте отправить сообщение ещё раз."
                )
                return
            
        logger.info(f"[VOICE] Голосовое сообщение скачано: {temp_file_path}")

        # Функция прогресса
        async def progress_callback(progress: int):
            if progress % 25 == 0:  # Обновляем каждые 25%
                try:
                    await status_message.edit_text(f"🎤 Транскрибирую голосовое сообщение... ({progress}%)")
                except Exception as e:
                    logger.warning(f"[VOICE] Не удалось обновить статус: {e}")

        # Транскрибируем голосовое сообщение
        logger.info(f"[VOICE] Начинаю транскрипцию...")
        
        transcribed_text = await ai_service.transcribe_voice_message(
            voice_file_path=temp_file_path,
            user_language=user_language,
            include_timestamps=False,  # Для чата временные метки не нужны
            progress_callback=progress_callback
        )

        # Удаляем временный файл
        try:
            os.unlink(temp_file_path)
        except Exception as e:
            logger.warning(f"[VOICE] Не удалось удалить временный файл: {e}")

        if not transcribed_text:
            logger.error("[VOICE] Транскрипция не удалась")
            await status_message.edit_text(
                "❌ Не удалось распознать голосовое сообщение. "
                "Попробуйте записать сообщение ещё раз или отправьте текст."
            )
            return

        # Обрезаем слишком длинный текст
        if len(transcribed_text) > 4000:
            transcribed_text = transcribed_text[:4000] + "..."
            logger.warning("[VOICE] Транскрипция обрезана до 4000 символов")

        logger.info(f"[VOICE] Транскрипция успешна: '{transcribed_text[:100]}...'")

        # Удаляем сообщение о статусе
        try:
            await status_message.delete()
        except Exception as e:
            logger.warning(f"[VOICE] Не удалось удалить статусное сообщение: {e}")

        # Отправляем транскрипцию пользователю
        transcription_message = await context.bot.send_message(
            chat_id=chat_id,
            text=f"🎤 *Распознано:* {transcribed_text}",
            parse_mode="Markdown",
            reply_to_message_id=update.message.message_id
        )

        # Создаем фейковый Update с транскрибированным текстом
        # Импорт нужных классов
        from telegram import Message, User, Chat
        
        # Создаем fake message вручную
        fake_message = Message(
            message_id=update.message.message_id,
            date=update.message.date,
            chat=update.message.chat,
            from_user=update.message.from_user,
            text=transcribed_text
        )
        
        fake_update = Update(
            update_id=update.update_id,
            message=fake_message
        )

        # Обрабатываем транскрибированный текст как обычное сообщение
        logger.info(f"[VOICE] Передаю транскрипцию в обработчик текстовых сообщений")
        
        await handle_message(fake_update, context, scenes)

        # Логируем использование голосового сообщения
        from utils import log_chat
        log_chat(f"🎤 Voice: {transcribed_text}", user=update.effective_user, character_name=None)

    except Exception as e:
        logger.error(f"[VOICE] Ошибка при обработке голосового сообщения: {e}", exc_info=True)
        
        # Удаляем временный файл в случае ошибки
        try:
            if 'temp_file_path' in locals():
                os.unlink(temp_file_path)
        except Exception:
            pass

        # Обновляем статусное сообщение об ошибке
        try:
            await status_message.edit_text(
                "❌ Произошла ошибка при обработке голосового сообщения. "
                "Попробуйте ещё раз или отправьте текстовое сообщение."
            )
        except Exception:
            # Если не удалось отредактировать, отправляем новое сообщение
            await context.bot.send_message(
                chat_id=chat_id,
                text=format_error_message("voice_processing_error"),
                reply_to_message_id=update.message.message_id
            )
