import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.helpers import escape_markdown

import database as db
from .carousel_handler import send_world_carousel, handle_deep_link_character_selection
from .base_handlers import characters_command

logger = logging.getLogger(__name__)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE, worlds: list, characters: list):
    """Отправляет приветственное сообщение или начинает диалог по deeplink."""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    args = context.args

    # 1. Обработка gift deep link
    if args and args[0].startswith('gift_'):
        logger.info(f"Processing gift deep link: {args[0]}")
        try:
            # Формат: gift_{gift_id}_chat_{chat_id}
            # Пример: gift_sexy_lingerie_chat_123456
            parts = args[0].split('_chat_')
            if len(parts) == 2:
                gift_part = parts[0]  # gift_sexy_lingerie
                gift_id = gift_part.replace('gift_', '', 1)  # sexy_lingerie
                target_chat_id = int(parts[1])  # 123456
                
                logger.info(f"Gift selection: gift_id={gift_id}, chat_id={target_chat_id}")
                
                # Загружаем подарки
                from utils import load_gifts
                gifts = load_gifts()
                
                # Находим подарок
                gift = next((g for g in gifts if g['id'] == gift_id), None)
                if not gift:
                    await context.bot.send_message(chat_id, "Ошибка: подарок не найден.")
                    return
                
                logger.info(f"Gift found: {gift['name']}, creating invoice...")
                
                # Создаем инвойс для оплаты
                from telegram import LabeledPrice
                from config import PAYMENT_PROVIDER_TOKEN
                
                title = f"Подарок: {gift['name']}"
                payload = f"gift-{gift['id']}-{target_chat_id}"
                prices = [LabeledPrice(label=title, amount=gift['price'])]
                
                invoice_msg = await context.bot.send_invoice(
                    chat_id=target_chat_id,
                    title=title,
                    description=gift['effect_description'],
                    payload=payload,
                    provider_token=PAYMENT_PROVIDER_TOKEN,
                    currency="XTR",
                    prices=prices,
                )
                
                # Сохраняем ID сообщения с инвойсом для последующего удаления
                if 'invoice_messages' not in context.bot_data:
                    context.bot_data['invoice_messages'] = {}
                context.bot_data['invoice_messages'][target_chat_id] = invoice_msg.message_id
                
                logger.info(f"✅ Invoice sent successfully for gift {gift_id}, message_id: {invoice_msg.message_id}")
                
                # Удаляем служебное сообщение /start
                try:
                    await update.message.delete()
                    logger.info("Start command message deleted")
                except Exception as e:
                    logger.warning(f"Could not delete start message: {e}")
                
                return
                
        except Exception as e:
            logger.error(f"Error processing gift deep link: {e}", exc_info=True)
            await context.bot.send_message(chat_id, "Произошла ошибка при обработке подарка.")
            return

    # 1.2. Обработка profile deep link для WebApp
    if args and args[0].startswith('profile_'):
        logger.info(f"Processing profile deep link: {args[0]}")
        try:
            # Формат: profile_{user_id}
            # Пример: profile_123456789
            user_id_from_link = args[0].replace('profile_', '')
            
            if user_id_from_link.isdigit():
                profile_user_id = int(user_id_from_link)
                logger.info(f"Profile request for user_id: {profile_user_id}")
                
                # Создаем или получаем пользователя, сохраняем имя и username
                user = update.effective_user
                await db.add_or_get_user(profile_user_id)
                
                # Обновляем информацию о пользователе из Telegram
                if user:
                    from database import get_db_connection
                    async with get_db_connection() as conn:
                        cursor = await conn.cursor()
                        full_name = user.full_name if user.full_name else None
                        username = user.username if user.username else None
                        
                        updates = []
                        params = []
                        
                        if full_name:
                            updates.append("user_full_name = ?")
                            params.append(full_name)
                        
                        if username:
                            updates.append("user_username = ?")
                            params.append(username)
                        
                        if updates:
                            params.append(profile_user_id)
                            query = f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?"
                            await cursor.execute(query, params)
                            await conn.commit()
                            logger.info(f"Updated user info for {profile_user_id}: {full_name}, @{username}")
                
                # Просто открываем веб-приложение напрямую
                from telegram import WebAppInfo
                
                # URL веб-приложения - замените на ваш домен
                webapp_url = f"https://your-webapp-domain.com/profile"
                
                # Telegram автоматически откроет WebApp
                if window.Telegram and window.Telegram.WebApp:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text="✅ Данные пользователя обновлены. Открываем веб-приложение..."
                    )
                else:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text="✅ Данные пользователя обновлены."
                    )
                
                return
                
        except Exception as e:
            logger.error(f"Error processing profile deep link: {e}", exc_info=True)
            await context.bot.send_message(chat_id, "Произошла ошибка при открытии профиля.")
            return

    # 1.5. Обработка subscription deep link
    if args and args[0].startswith('subscription_'):
        logger.info(f"Processing subscription deep link: {args[0]}")
        try:
            # Формат: subscription_{subscription_type}_chat_{chat_id}
            # Пример: subscription_monthly_chat_123456
            parts = args[0].split('_chat_')
            if len(parts) == 2:
                subscription_part = parts[0]  # subscription_monthly
                subscription_type = subscription_part.replace('subscription_', '', 1)  # monthly
                chat_id_str = parts[1]  # 123456 или "null"
                
                # Проверяем, что chat_id валиден
                if chat_id_str == 'null' or not chat_id_str.isdigit():
                    logger.error(f"Invalid chat_id in subscription deep link: {chat_id_str}")
                    await context.bot.send_message(chat_id, "Ошибка: не удалось определить пользователя.")
                    return
                
                target_chat_id = int(chat_id_str)
                
                logger.info(f"Subscription selection: type={subscription_type}, chat_id={target_chat_id}")
                
                # Определяем цену в зависимости от типа подписки
                if subscription_type == 'monthly':
                    price = 1 # 199 звезд за месяц
                    title = "Премиум подписка (1 месяц)"
                    description = "Доступ к эксклюзивным персонажам на 1 месяц"
                else:
                    logger.error(f"Unknown subscription type: {subscription_type}")
                    await context.bot.send_message(target_chat_id, "Ошибка: неизвестный тип подписки.")
                    return
                
                logger.info(f"Subscription found: {title}, creating invoice...")
                
                # Создаем инвойс для оплаты
                from telegram import LabeledPrice
                from config import PAYMENT_PROVIDER_TOKEN
                
                payload = f"subscription-{subscription_type}-{target_chat_id}"
                prices = [LabeledPrice(label=title, amount=price)]
                
                invoice_msg = await context.bot.send_invoice(
                    chat_id=target_chat_id,
                    title=title,
                    description=description,
                    payload=payload,
                    provider_token=PAYMENT_PROVIDER_TOKEN,
                    currency="XTR",
                    prices=prices,
                )
                
                # Сохраняем ID сообщения с инвойсом для последующего удаления
                if 'invoice_messages' not in context.bot_data:
                    context.bot_data['invoice_messages'] = {}
                context.bot_data['invoice_messages'][target_chat_id] = invoice_msg.message_id
                
                logger.info(f"✅ Subscription invoice sent successfully for {subscription_type}, message_id: {invoice_msg.message_id}")
                
                # Удаляем служебное сообщение /start
                try:
                    await update.message.delete()
                    logger.info("Start command message deleted")
                except Exception as e:
                    logger.warning(f"Could not delete start message: {e}")
                
                return
                
        except Exception as e:
            logger.error(f"Error processing subscription deep link: {e}", exc_info=True)
            await context.bot.send_message(chat_id, "Произошла ошибка при обработке подписки.")
            return

    # 2. Попытка обработать character deeplink  
    if args and 'char-' in args[0] and 'world-' in args[0]:
        logger.info(f"Processing deep link: {args[0]}")
        try:
            params = args[0].split('-')
            char_id = None
            world_id = None
            scene_id = None
            timezone_offset = None

            for i, part in enumerate(params):
                if part == 'char' and i + 1 < len(params):
                    char_id = params[i+1]
                elif part == 'world' and i + 1 < len(params):
                    world_id = params[i+1]
                elif part == 'scene' and i + 1 < len(params):
                    scene_id = params[i+1]
                elif part == 'free' and i + 1 < len(params):
                    timezone_offset = params[i+1]
            
            logger.info(f"Extracted - char_id: {char_id}, world_id: {world_id}, scene_id: {scene_id}, offset: {timezone_offset}")
            
            if timezone_offset:
                try:
                    offset_hours = int(float(timezone_offset))
                    logger.info(f"[TIME] Extracted timezone offset from deeplink: {timezone_offset}")
                    await db.add_or_get_user(user_id)
                    await db.save_user_timezone_offset(user_id, offset_hours)
                except (ValueError) as e:
                    logger.error(f"Ошибка сохранения часового пояса из deep link: {e}")

            character = next((c for c in characters if c['id'] == char_id), None)
            logger.info(f"Character matched: {character['id'] if character else 'NONE'} - {character['name'] if character else 'miss'}")
            if character:
                logger.info(f"Starting deep link selection for {character['id']}")
                # Передаем scene_id в обработчик
                await handle_deep_link_character_selection(update, context, character, scene_id)
                return # ВЫХОД, если deeplink обработан

        except Exception as e:
            logger.error(f"Deep link fell back due to error: {e}")

    # 2. Стандартный флоу (если не был обработан deeplink)
    # Всегда сбрасываем историю при команде /start
    lock = context.bot_data['chat_locks'][chat_id]
    async with lock:
        await db.reset_chat_history(chat_id, characters=characters)
        
        # Сбрасываем кэшированную историю
        if 'chat_history' in context.user_data:
            del context.user_data['chat_history']
            
        # Дополнительно очищаем user_data
        context.user_data.clear()
    
    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            "Добро пожаловать в мир интерактивных историй! 🔮\n\n"
            "Здесь вы можете погрузиться в общение с персонажами из разных вселенных."
        ),
        parse_mode='Markdown'
    )
    
    # Вместо выбора мира сразу вызываем команду выбора персонажа
    await characters_command(update, context)


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE, worlds: list, characters: list):
    """Сбрасывает состояние чата и возвращает к выбору мира."""
    chat_id = update.effective_chat.id
    lock = context.bot_data['chat_locks'][chat_id]

    # Очищаем кеш пользователя, чтобы сбросить имя и другие данные
    context.user_data.clear()

    async with lock:
        # Теперь сброс истории происходит только здесь
        await db.reset_chat_history(chat_id, characters=characters)
        
        # Сбрасываем кэшированную историю, чтобы она перезагрузилась из БД
        if 'chat_history' in context.user_data:
            del context.user_data['chat_history']
        
        # Дополнительно сбрасываем pending_scene_id, чтобы избежать возврата к сцене
        history = await db.get_chat_history(chat_id, characters=characters)
        history.pending_scene_id = None
        await db.save_chat_history(history)

    await update.message.reply_text("🔄 Перезапуск... Ваша история была сброшена.")
    
    # Прямой вызов карусели миров после сброса
    await context.bot.send_message(chat_id=chat_id, text="Выберите свое приключение")
    await send_world_carousel(context=context, chat_id=chat_id, index=0)
