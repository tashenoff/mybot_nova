
import logging
import asyncio
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, InputMediaPhoto
from telegram.ext import ContextTypes
from telegram.constants import ChatAction

import database as db
from config import PAYMENT_PROVIDER_TOKEN
from ai_service import AIService
from models import ChatHistory
from ai_service_modules.gift_reactions import generate_gift_reaction
from utils import track_event

logger = logging.getLogger(__name__)

async def _show_typing_loop(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    try:
        while True:
            await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass

# СТАРЫЕ МЕТОДЫ УДАЛЕНЫ - теперь используется WebApp через show_gifts_callback

async def show_gifts_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, gifts: list):
    """Обработчик нажатия кнопки 'Сделать подарок' - открывает webapp с каталогом подарков."""
    query = update.callback_query
    await query.answer()
    
    from config import WEBAPP_URL
    chat_id = query.message.chat_id
    
    # Открываем webapp с каталогом подарков
    webapp_url = f"{WEBAPP_URL}/gifts?chat_id={chat_id}"
    
    from telegram import WebAppInfo
    keyboard = [[InlineKeyboardButton("🎁 Открыть каталог подарков", web_app=WebAppInfo(url=webapp_url))]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await context.bot.send_message(
        chat_id=chat_id,
        text="🎁 *Магазин подарков*\n\nНажмите кнопку ниже, чтобы открыть каталог подарков:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

# СТАРЫЙ gift_callback УДАЛЕН - теперь инвойсы создаются через WebApp API endpoints

async def pre_checkout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, gifts: list):
    query = update.pre_checkout_query
    gift_id = query.invoice_payload.split('-')[1]
    gift = next((g for g in gifts if g['id'] == gift_id), None)
    if gift:
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Товар больше не доступен.")

# СТАРЫЙ web_app_data_handler УДАЛЕН - теперь WebApp напрямую вызывает API endpoints

async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, gifts: list, ai_service: AIService):
    """Обрабатывает успешный платеж."""
    chat_id = update.effective_chat.id
    payment_info = update.message.successful_payment
    payload_parts = payment_info.invoice_payload.split('-')
    
    if len(payload_parts) < 3:
        logger.error(f"Invalid payload format: {payment_info.invoice_payload}")
        return
    
    payment_type = payload_parts[0]
    item_id = payload_parts[1]
    chat_id = int(payload_parts[2])
    lock = context.bot_data['chat_locks'][chat_id]

    logger.info(f"💰 Processing successful payment: type={payment_type}, item_id={item_id}, chat_id={chat_id}")

    # Обработка покупки кристаллов
    if payment_type == "crystal":
        await handle_crystal_purchase(update, context, item_id, chat_id, payment_info)
        return
    
    # Обработка покупки подписок
    if payment_type == "subscription":
        await subscription_successful_payment_callback(update, context)
        return
    
    # Обработка покупки подарков (старая логика)
    if payment_type == "gift":
        gift_id = item_id
        logger.info(f"🎁 Processing successful payment for gift {gift_id} in chat {chat_id}")
    else:
        logger.error(f"❌ Unknown payment type: {payment_type}. Full payload: {payment_info.invoice_payload}")
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"❌ Ошибка обработки платежа: неизвестный тип оплаты '{payment_type}'. Обратитесь в поддержку."
        )
        return

    async with lock:
        gift = next((g for g in gifts if g['id'] == gift_id), None)
        if not gift:
            logger.error(f"Gift {gift_id} not found after payment!")
            return
            
        logger.info(f"Gift found: {gift['name']}")
        
        chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
        logger.info(f"Chat history loaded for chat {chat_id}, active character: {chat_history.active_character.get('name') if chat_history.active_character else 'None'}")
        
        gift_memory_prompt = gift['memory_prompt']
        logger.info(f"Gift memory prompt: {gift_memory_prompt}")

        # Добавляем бонусные генерации только для фото-сессии
        if gift_id == 'photo_session':
            await db.add_bonus_images_today(chat_id, 10)
            logger.info(f"Added 10 bonus images for chat {chat_id} (photo_session gift)")

        logger.info("Generating gift reaction...")
        reaction_text = await generate_gift_reaction(ai_service, chat_history, gift_memory_prompt)
        logger.info(f"Gift reaction generated: {reaction_text[:100]}...")

        logger.info("Updating memory with gift information...")
        await ai_service.memory_manager.update_memory_after_response(
            chat_history,
            f"Пользователь подарил {gift['name']} ({gift['effect_description']})",
            reaction_text
        )
        logger.info("Memory updated successfully")

        logger.info("Saving chat history...")
        await db.save_chat_history(chat_history)
        logger.info("Chat history saved successfully")

        # Трекинг покупки подарка
        track_event(str(chat_id), 'gift_purchased', {
            'gift_id': gift_id,
            'gift_name': gift.get('name'),
            'price': gift.get('price'),
            'character_id': chat_history.active_character.get('id') if chat_history.active_character else None,
            'character_name': chat_history.active_character.get('name') if chat_history.active_character else None
        })

    # Удаляем сообщение об успешной оплате
    try:
        await update.message.delete()
        logger.info("Payment success message deleted")
    except Exception as e:
        logger.warning(f"Could not delete payment message: {e}")
    
    # Удаляем сообщение с инвойсом
    try:
        if 'invoice_messages' in context.bot_data and chat_id in context.bot_data['invoice_messages']:
            invoice_msg_id = context.bot_data['invoice_messages'][chat_id]
            await context.bot.delete_message(chat_id=chat_id, message_id=invoice_msg_id)
            del context.bot_data['invoice_messages'][chat_id]
            logger.info(f"Invoice message {invoice_msg_id} deleted")
    except Exception as e:
        logger.warning(f"Could not delete invoice message: {e}")

    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_PHOTO)
    seductive_image = None

    if seductive_image:
        try:
            with open(seductive_image, "rb") as photo:
                await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=reaction_text)
        except (FileNotFoundError, TypeError):
             logger.error(f"Файл изображения не найден: {seductive_image}")
        await context.bot.send_message(chat_id=chat_id, text=reaction_text)

# --- Обработчики подписок ---

async def subscription_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для покупки подписки через webapp."""
    query = update.callback_query
    await query.answer()
    
    from config import WEBAPP_URL
    chat_id = query.message.chat_id
    
    # Открываем webapp с интерфейсом подписки
    webapp_url = f"{WEBAPP_URL}/subscription?chat_id={chat_id}"
    
    from telegram import WebAppInfo
    keyboard = [[InlineKeyboardButton("⭐ Оформить подписку", web_app=WebAppInfo(url=webapp_url))]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await context.bot.send_message(
        chat_id=chat_id,
        text="⭐ *Премиум подписка*\n\nПолучите доступ к эксклюзивным персонажам и дополнительным функциям!",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def subscription_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для отображения статуса подписки."""
    import database as db
    from datetime import datetime
    
    chat_id = update.effective_chat.id
    
    # Получаем информацию о подписке
    subscription = await db.get_user_subscription(chat_id)
    is_premium = await db.is_premium_user(chat_id)
    
    if is_premium:
        if subscription['expires_at']:
            try:
                expires_at_str = subscription['expires_at']
                if 'Z' in expires_at_str:
                    expires_at = datetime.fromisoformat(expires_at_str.replace('Z', '+00:00'))
                else:
                    expires_at = datetime.fromisoformat(expires_at_str)
                expires_str = expires_at.strftime('%d.%m.%Y')
                status_text = f"⭐ *Премиум активна*\n\nДействует до: {expires_str}\n\n✅ Доступ к эксклюзивным персонажам\n✅ Дополнительные функции"
            except:
                status_text = "⭐ *Премиум активна*\n\n✅ Доступ к эксклюзивным персонажам\n✅ Дополнительные функции"
        else:
            status_text = "⭐ *Безлимитная премиум подписка*\n\n✅ Доступ к эксклюзивным персонажам\n✅ Дополнительные функции"
        
        keyboard = [[InlineKeyboardButton("🔄 Продлить подписку", callback_data="show_subscription")]]
    else:
        status_text = "🆓 *Бесплатная подписка*\n\nОформите премиум для доступа к эксклюзивным персонажам!"
        keyboard = [[InlineKeyboardButton("⭐ Оформить премиум", callback_data="show_subscription")]]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await context.bot.send_message(
        chat_id=chat_id,
        text=status_text,
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

# СТАРЫЙ subscription_web_app_data_handler УДАЛЕН - теперь WebApp напрямую вызывает API endpoints

async def subscription_pre_checkout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик предварительной проверки оплаты подписки."""
    query = update.pre_checkout_query
    
    if query.invoice_payload.startswith('subscription-'):
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Некорректная подписка.")

async def subscription_successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает успешную оплату подписки."""
    import database as db
    from utils import track_event
    
    chat_id = update.effective_chat.id
    payment_info = update.message.successful_payment
    
    # Парсим payload: subscription-premium_daily-chat_id или subscription-premium_monthly-chat_id
    parts = payment_info.invoice_payload.split('-')
    if len(parts) >= 3 and parts[0] == 'subscription':
        subscription_id = parts[1]  # Уже полный ID: premium_daily, premium_monthly, premium_yearly
        paid_chat_id = int(parts[2])
        
        logger.info(f"💰 Processing successful subscription payment: {subscription_id} for chat {paid_chat_id}")
        
        # Загружаем pricing.json для получения правильного количества дней
        from data_loader import load_pricing
        pricing_data = load_pricing()
        
        # Ищем подписку в pricing.json и берем duration_days
        duration_days = 30  # По умолчанию месяц
        for sub in pricing_data.get('subscriptions', []):
            if sub.get('id') == subscription_id:
                duration_days = sub.get('duration_days', 30)
                logger.info(f"📅 Найдена подписка {subscription_id} с длительностью {duration_days} дней")
                break
        
        if duration_days == 30:
            logger.warning(f"⚠️ Подписка {subscription_id} не найдена в pricing.json! Используется значение по умолчанию.")
        
        subscription = await db.create_premium_subscription(paid_chat_id, duration_days)
        logger.info(f"✅ Премиум подписка создана для пользователя {paid_chat_id} на {duration_days} дней")
        
        # Трекинг покупки подписки
        track_event(str(paid_chat_id), 'subscription_purchased', {
            'subscription_id': subscription_id,
            'duration_days': duration_days,
            'price': payment_info.total_amount
        })
        
        # Удаляем сообщение об успешной оплате
        try:
            await update.message.delete()
        except Exception as e:
            logger.warning(f"Could not delete payment message: {e}")
        
        # НЕ отправляем сообщение в Telegram - пользователь останется в WebApp
        # Уведомление об успешной активации показывается прямо в WebApp (Subscription.jsx)
        
        logger.info(f"✅ Subscription activation completed for user {paid_chat_id}")
    else:
        logger.error(f"Invalid subscription payload format: {payment_info.invoice_payload}")

async def check_character_access(user_id: int, character: dict) -> bool:
    """Проверяет доступ пользователя к персонажу."""
    import database as db
    import logging
    
    logger = logging.getLogger(__name__)
    
    character_name = character.get('name', 'Unknown')
    is_premium_only = character.get('premium_only', False)
    
    logger.info(f"🔍 Проверка доступа: user_id={user_id}, character={character_name}, premium_only={is_premium_only}")
    
    # Если персонаж не требует премиум, доступ разрешен
    if not is_premium_only:
        logger.info(f"✅ Доступ разрешен: персонаж {character_name} не требует премиум")
        return True
    
    # Проверяем премиум статус пользователя
    is_premium = await db.is_premium_user(user_id)
    logger.info(f"👤 Премиум статус пользователя {user_id}: {is_premium}")
    
    if is_premium:
        logger.info(f"✅ Доступ разрешен: пользователь {user_id} имеет премиум")
    else:
        logger.info(f"❌ Доступ запрещен: пользователь {user_id} не имеет премиум для {character_name}")
    
    return is_premium

async def handle_crystal_purchase(update: Update, context: ContextTypes.DEFAULT_TYPE, crystal_pack_id: str, chat_id: int, payment_info):
    """Обрабатывает успешную покупку кристаллов."""
    import json
    
    try:
        # Загружаем информацию о пакетах кристаллов
        with open('pricing.json', 'r', encoding='utf-8') as f:
            pricing_data = json.load(f)
        
        # Ищем купленный пакет
        crystal_pack = None
        for pack in pricing_data.get('crystals', []):
            if pack['id'] == crystal_pack_id:
                crystal_pack = pack
                break
        
        if not crystal_pack:
            logger.error(f"Crystal pack {crystal_pack_id} not found!")
            return
        
        # Добавляем кристаллы пользователю
        crystal_amount = crystal_pack['crystal_amount']
        new_balance = await db.update_crystal_balance(chat_id, crystal_amount)
        
        logger.info(f"💎 Added {crystal_amount} crystals to user {chat_id}. New balance: {new_balance}")
        
        # Трекинг покупки кристаллов
        track_event(str(chat_id), 'crystal_purchased', {
            'pack_id': crystal_pack_id,
            'pack_name': crystal_pack.get('name'),
            'crystal_amount': crystal_amount,
            'price': crystal_pack.get('price'),
        })
        
        # Удаляем сообщение об успешной оплате
        try:
            await update.message.delete()
        except Exception as e:
            logger.warning(f"Could not delete payment message: {e}")
        
        # Отправляем уведомление о пополнении
        success_text = f"💎 *Кристаллы получены!*\n\n"
        success_text += f"Пакет: {crystal_pack['name']}\n"
        success_text += f"Получено кристаллов: +{crystal_amount}\n"
        success_text += f"Ваш баланс: {new_balance} 💎\n\n"
        success_text += f"Теперь вы можете продолжить общение с персонажами!"
        
        await context.bot.send_message(
            chat_id=chat_id,
            text=success_text,
            parse_mode='Markdown'
        )
        
        logger.info(f"✅ Crystal purchase completed for user {chat_id}")
        
    except Exception as e:
        logger.error(f"Error processing crystal purchase: {e}")
        await context.bot.send_message(
            chat_id=chat_id,
            text="❌ Произошла ошибка при обработке покупки. Обратитесь в поддержку."
        )
