
import logging
import asyncio
import requests
from datetime import datetime
from telegram import Update, InputMediaPhoto
from telegram.ext import ContextTypes
from telegram.constants import ChatAction

import database as db
from config import ADMIN_USER_IDS
from ai_service import AIService

logger = logging.getLogger(__name__)

async def _show_typing_loop(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    try:
        while True:
            await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает полную информацию о балансе и транзакциях бота (только для админов)."""
    user_id = update.effective_user.id
    
    # Проверяем, является ли пользователь админом
    if user_id not in ADMIN_USER_IDS:
        await update.message.reply_text("❌ Доступ запрещен. Эта команда доступна только администраторам.")
        return
    
    try:
        # Получаем токен бота
        bot_token = context.bot.token
        
        # Получаем текущий баланс
        balance_url = f"https://api.telegram.org/bot{bot_token}/getMyStarBalance"
        balance_response = requests.get(balance_url, timeout=10)
        balance_response.raise_for_status()
        balance_data = balance_response.json()
        
        # Получаем историю транзакций
        transactions_url = f"https://api.telegram.org/bot{bot_token}/getStarTransactions"
        transactions_response = requests.get(transactions_url, timeout=10)
        transactions_response.raise_for_status()
        transactions_data = transactions_response.json()
        
        if balance_data.get("ok") and transactions_data.get("ok"):
            # Обрабатываем баланс
            balance_result = balance_data.get("result", {})
            available_balance = balance_result.get("amount", 0)
            nanostar_amount = balance_result.get("nanostar_amount", 0)
            
            # Обрабатываем транзакции
            transactions = transactions_data.get("result", {}).get("transactions", [])
            
            # Подсчитываем общую сумму поступлений
            total_income = 0
            recent_transactions = []
            
            for transaction in transactions:
                amount = transaction.get("amount", 0)
                total_income += amount
                
                # Форматируем дату
                timestamp = transaction.get("date", 0)
                date_str = datetime.fromtimestamp(timestamp).strftime("%d.%m.%Y %H:%M")
                
                # Получаем информацию о пользователе
                source = transaction.get("source", {})
                user_info = source.get("user", {})
                user_name = user_info.get("first_name", "Неизвестный")
                username = user_info.get("username", "")
                if username:
                    user_name += f" (@{username})"
                
                # Получаем тип платежа
                payload = source.get("invoice_payload", "")
                payment_type = "Неизвестно"
                if "gift-" in payload:
                    payment_type = "Подарок"
                elif "subscription-" in payload:
                    payment_type = "Подписка"
                
                recent_transactions.append({
                    "date": date_str,
                    "amount": amount,
                    "user": user_name,
                    "type": payment_type
                })
            
            # Формируем сообщение
            message = f"💰 **Полная информация о балансе бота**\n\n"
            message += f"📊 **Текущий баланс:**\n"
            message += f"⭐ Доступно: **{available_balance}** звезд\n"
            message += f"💫 Общая сумма поступлений: **{total_income}** звезд\n"
            
            if nanostar_amount:
                message += f"🔹 Наностары: {nanostar_amount}\n"
            
            message += f"\n📈 **Последние транзакции:**\n"
            
            if recent_transactions:
                for i, transaction in enumerate(recent_transactions[:10]):  # Показываем последние 10
                    message += f"{i+1}. {transaction['date']} - {transaction['amount']} ⭐\n"
                    message += f"   👤 {transaction['user']}\n"
                    message += f"   🎁 {transaction['type']}\n\n"
                
                if len(transactions) > 10:
                    message += f"... и еще {len(transactions) - 10} транзакций\n"
            else:
                message += "Транзакций пока нет\n"
            
            # Ограничиваем длину сообщения
            if len(message) > 4000:
                message = message[:4000] + "...\n\n💡 Для полной информации используйте Telegram API напрямую"
            
            await update.message.reply_text(message)
            
        else:
            error_msg = balance_data.get("description") or transactions_data.get("description", "Неизвестная ошибка")
            await update.message.reply_text(f"❌ Ошибка API: {error_msg}")
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе баланса: {e}")
        await update.message.reply_text(f"❌ Ошибка сети: {str(e)}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при получении баланса: {e}")
        await update.message.reply_text(f"❌ Произошла ошибка: {str(e)}")

async def give_command(update: Update, context: ContextTypes.DEFAULT_TYPE, gifts: list, ai_service: AIService):
    """Дарит подарок пользователю (админ-команда)."""
    user_id, chat_id = update.effective_user.id, update.effective_chat.id
    if user_id not in ADMIN_USER_IDS:
        await update.message.reply_text("Доступ запрещен.")
        return
    if not context.args:
        await update.message.reply_text(f"ID подарков: {', '.join([g['id'] for g in gifts])}")
        return
    gift = next((g for g in gifts if g['id'] == context.args[0]), None)
    if not gift:
        await update.message.reply_text("Подарок не найден.")
        return
    chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
    memory_prompt = gift['memory_prompt']
    chat_history.short_term_memory.append(memory_prompt)
    await db.save_chat_history(chat_history)
    await update.message.reply_text(f"✅ Подарок «{gift['name']}» добавлен в память.")
    
    typing_task = asyncio.create_task(_show_typing_loop(context, chat_id))
    try:
        reaction_text = await ai_service.generate_gift_reaction(chat_history, memory_prompt)
    finally:
        typing_task.cancel()

    # Отправляем изображение соблазнения с текстом реакции
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_PHOTO)
    seductive_image = static_image_service.get_image_path(character=chat_history.active_character, emotion="seductive")

    if seductive_image:
        try:
            with open(seductive_image, "rb") as photo:
                await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=reaction_text)
        except (FileNotFoundError, TypeError):
            logger.error(f"Файл изображения не найден: {seductive_image}")
            await context.bot.send_message(chat_id=chat_id, text=reaction_text)
    else:
        await context.bot.send_message(chat_id=chat_id, text=reaction_text)
