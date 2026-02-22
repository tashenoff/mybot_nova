import logging
from telegram import Update
from telegram.ext import ContextTypes
import json

logger = logging.getLogger(__name__)

async def handle_webapp_data(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает данные от веб-приложения."""
    try:
        web_app_data = update.message.web_app_data
        data = json.loads(web_app_data.data)
        
        logger.info(f"Received WebApp data: {data}")
        
        # Если в данных есть запрос на закрепление
        if data.get('action') == 'pin_app':
            # Отправляем подтверждение
            await update.message.reply_text("✅ Веб-приложение закреплено!")
            
        # Обработка других действий из веб-приложения
        elif data.get('action') == 'character_selected':
            character_id = data.get('character_id')
            await update.message.reply_text(f"Выбран персонаж: {character_id}")
            
        else:
            logger.info(f"Unknown WebApp action: {data.get('action')}")
            
    except Exception as e:
        logger.error(f"Error handling WebApp data: {e}", exc_info=True)
        await update.message.reply_text("Произошла ошибка при обработке данных приложения")
