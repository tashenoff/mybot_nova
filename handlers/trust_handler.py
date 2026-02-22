import logging
import asyncio
from telegram import Update
from telegram.ext import ContextTypes
import database as db

logger = logging.getLogger(__name__)

async def trust_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает текущий уровень доверия персонажа."""
    chat_id = update.effective_chat.id
    lock = context.bot_data['chat_locks'][chat_id]
    
    async with lock:
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        
        if not chat_history.active_character:
            await update.message.reply_text("Сначала вам нужно выбрать персонажа. Начните с /reset.")
            return

        trust_level = chat_history.trust_level
        trust_config = chat_history.active_character.get("trust_levels", {})
        level_description = trust_config.get(str(trust_level), {}).get("description", "Не определено")

        # await update.message.reply_text(f"❤️ Уровень доверия: {trust_level} - {level_description}")  # Временно закомментировано для отключения отображения
