import logging
from telegram import Update
from telegram.ext import ContextTypes
import database as db

logger = logging.getLogger(__name__)

async def story_command(update: Update, context: ContextTypes.DEFAULT_TYPE, characters: list):
    """
    Обрабатывает команду /story и показывает сгенерированную историю персонажа.
    """
    chat_id = update.effective_chat.id
    lock = context.bot_data['chat_locks'][chat_id]

    async with lock:
        try:
            chat_history = await db.get_chat_history(chat_id, characters=characters)
            
            if not chat_history.active_character:
                await update.message.reply_text("Сначала вам нужно выбрать персонажа. Начните с /reset.")
                return

            status = chat_history.history_generation_status
            story = chat_history.character_dynamic_history

            logger.info(f"[STORY_DEBUG] Chat ID: {chat_id}, Status: '{status}', Story is None: {story is None}")

            if status == 'generating':
                await update.message.reply_text("📖 **История для этого персонажа сейчас генерируется.**\n\nПожалуйста, попробуйте еще раз через несколько секунд...", parse_mode='Markdown')
            elif status == 'completed' and story:
                character_name = chat_history.active_character.get("name", "вашего персонажа")
                response_text = f"📖 **Секретная предыстория для {character_name} на эту сессию:**\n\n_{story}_"
                await update.message.reply_text(response_text, parse_mode='Markdown')
            else:
                await update.message.reply_text("Для этого персонажа не была сгенерирована уникальная история. \nВозможно, этот игровой режим не предполагает генерацию истории, или история еще в процессе создания.")

        except Exception as e:
            logger.error(f"Ошибка в story_command: {e}", exc_info=True)
            await update.message.reply_text("Произошла ошибка при попытке показать историю.")
