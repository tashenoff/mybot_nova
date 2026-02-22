"""
Обработчик для сброса кеша кнопки меню
"""
import logging
from telegram import Update, MenuButtonWebApp, MenuButtonDefault, WebAppInfo
from telegram.ext import ContextTypes
from config import WEBAPP_URL, ADMIN_USER_IDS

logger = logging.getLogger(__name__)

async def reset_menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Команда для сброса кеша кнопки меню.
    Сбрасывает кнопку меню и устанавливает её заново с новыми параметрами.
    """
    user_id = update.effective_user.id
    
    # Проверка на админа (опционально, можно убрать если хотите дать всем)
    if ADMIN_USER_IDS and user_id not in ADMIN_USER_IDS:
        await update.message.reply_text(
            "❌ Эта команда доступна только администраторам."
        )
        return
    
    try:
        bot = context.bot
        chat_id = update.effective_chat.id
        
        # Шаг 1: Сбрасываем кнопку меню на дефолтную
        logger.info(f"🔄 Сброс кнопки меню для чата {chat_id}")
        await bot.set_chat_menu_button(
            chat_id=chat_id,
            menu_button=MenuButtonDefault()
        )
        
        await update.message.reply_text(
            "⏳ Очистка кеша кнопки меню...\n"
            "Подождите 2 секунды..."
        )
        
        # Небольшая задержка для гарантии очистки
        import asyncio
        await asyncio.sleep(2)
        
        # Шаг 2: Устанавливаем кнопку заново с timestamp для сброса кеша
        import time
        cache_buster = int(time.time())
        webapp_url_with_cache_buster = f"{WEBAPP_URL}?v={cache_buster}"
        
        menu_button = MenuButtonWebApp(
            text="Play",
            web_app=WebAppInfo(url=webapp_url_with_cache_buster)
        )
        
        await bot.set_chat_menu_button(
            chat_id=chat_id,
            menu_button=menu_button
        )
        
        logger.info(f"✅ Кнопка меню обновлена для чата {chat_id} с URL: {webapp_url_with_cache_buster}")
        
        await update.message.reply_text(
            "✅ Кеш кнопки меню успешно сброшен!\n\n"
            "🔄 Для полного сброса кеша:\n"
            "1️⃣ Закройте и откройте чат с ботом\n"
            "2️⃣ Нажмите на кнопку меню (три полоски)\n"
            "3️⃣ Нажмите 'Play'\n\n"
            f"🌐 Текущий URL: {WEBAPP_URL}\n"
            f"⏰ Версия: {cache_buster}"
        )
        
    except Exception as e:
        logger.error(f"❌ Ошибка при сбросе кнопки меню: {e}")
        await update.message.reply_text(
            f"❌ Произошла ошибка при сбросе кеша:\n{str(e)}\n\n"
            "Попробуйте:\n"
            "1. Перезапустить бота командой /reset\n"
            "2. Закрыть и открыть чат с ботом\n"
            "3. Очистить кеш Telegram в настройках приложения"
        )


async def force_global_menu_reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Команда для глобального сброса кнопки меню для всех чатов.
    Доступна только администраторам.
    """
    user_id = update.effective_user.id
    
    if not ADMIN_USER_IDS or user_id not in ADMIN_USER_IDS:
        await update.message.reply_text(
            "❌ Эта команда доступна только администраторам."
        )
        return
    
    try:
        bot = context.bot
        
        # Глобальный сброс (для всех чатов)
        logger.info(f"🔄 Глобальный сброс кнопки меню администратором {user_id}")
        
        # Сброс на дефолт глобально
        await bot.set_chat_menu_button(menu_button=MenuButtonDefault())
        
        await update.message.reply_text("⏳ Глобальная очистка кеша...")
        
        import asyncio
        await asyncio.sleep(2)
        
        # Установка новой кнопки с cache buster
        import time
        cache_buster = int(time.time())
        webapp_url_with_cache_buster = f"{WEBAPP_URL}?v={cache_buster}"
        
        menu_button = MenuButtonWebApp(
            text="Play",
            web_app=WebAppInfo(url=webapp_url_with_cache_buster)
        )
        
        await bot.set_chat_menu_button(menu_button=menu_button)
        
        # Также обновляем описание бота чтобы сбросить кеш кнопки в списке чатов
        try:
            # Получаем текущее описание
            current_description = await bot.get_my_short_description()
            current_text = current_description.short_description if current_description else ""
            
            # Обновляем с небольшим изменением для сброса кеша
            temp_description = f"{current_text} " if current_text else "AI бот "
            await bot.set_my_short_description(short_description=temp_description.strip())
            await asyncio.sleep(1)
            
            # Возвращаем обратно или устанавливаем правильное описание
            final_description = current_text if current_text else "AI бот для интерактивного общения"
            await bot.set_my_short_description(short_description=final_description)
            
            logger.info(f"✅ Описание бота обновлено для сброса кеша списка чатов")
        except Exception as desc_error:
            logger.warning(f"⚠️ Не удалось обновить описание бота: {desc_error}")
        
        logger.info(f"✅ Глобальная кнопка меню обновлена с URL: {webapp_url_with_cache_buster}")
        
        await update.message.reply_text(
            "✅ Глобальный кеш кнопки меню сброшен!\n\n"
            "🌍 Все пользователи получат обновленную кнопку при следующем открытии меню.\n\n"
            f"🌐 URL: {WEBAPP_URL}\n"
            f"⏰ Версия: {cache_buster}\n\n"
            "📱 Для сброса кеша кнопки 'Открыть' в списке чатов:\n"
            "1️⃣ Закройте Telegram полностью\n"
            "2️⃣ Очистите кеш приложения (в настройках Telegram)\n"
            "3️⃣ Откройте Telegram заново\n"
            "4️⃣ Кнопка 'Открыть' обновится в списке чатов"
        )
        
    except Exception as e:
        logger.error(f"❌ Ошибка при глобальном сбросе кнопки меню: {e}")
        await update.message.reply_text(
            f"❌ Ошибка при глобальном сбросе:\n{str(e)}"
        )


async def reset_chat_list_button_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Команда специально для сброса кнопки "Открыть" в списке чатов.
    Обновляет настройки бота для принудительного сброса кеша.
    """
    user_id = update.effective_user.id
    
    if not ADMIN_USER_IDS or user_id not in ADMIN_USER_IDS:
        await update.message.reply_text(
            "❌ Эта команда доступна только администраторам."
        )
        return
    
    try:
        bot = context.bot
        chat_id = update.effective_chat.id
        
        logger.info(f"🔄 Сброс кнопки в списке чатов для чата {chat_id}")
        
        await update.message.reply_text(
            "⏳ Сброс кеша кнопки 'Открыть' в списке чатов...\n"
            "Это может занять несколько секунд..."
        )
        
        import asyncio
        import time
        
        # Шаг 1: Временно убираем кнопку меню
        await bot.set_chat_menu_button(
            chat_id=chat_id,
            menu_button=MenuButtonDefault()
        )
        await asyncio.sleep(1)
        
        # Шаг 2: Обновляем описание бота
        try:
            current_description = await bot.get_my_short_description()
            current_text = current_description.short_description if current_description else ""
            
            # Временное описание для сброса кеша
            temp_text = f"{current_text} " if current_text else "Обновление... "
            await bot.set_my_short_description(short_description=temp_text.strip())
            await asyncio.sleep(1)
            
            # Возвращаем нормальное описание
            final_text = current_text if current_text else "AI бот для интерактивного общения"
            await bot.set_my_short_description(short_description=final_text)
            await asyncio.sleep(1)
        except Exception as e:
            logger.warning(f"⚠️ Не удалось обновить описание: {e}")
        
        # Шаг 3: Устанавливаем кнопку заново с cache buster
        cache_buster = int(time.time())
        webapp_url_with_cache_buster = f"{WEBAPP_URL}?cb={cache_buster}"
        
        menu_button = MenuButtonWebApp(
            text="Play",
            web_app=WebAppInfo(url=webapp_url_with_cache_buster)
        )
        
        await bot.set_chat_menu_button(
            chat_id=chat_id,
            menu_button=menu_button
        )
        
        logger.info(f"✅ Кнопка в списке чатов обновлена для чата {chat_id}")
        
        await update.message.reply_text(
            "✅ Кеш кнопки 'Открыть' в списке чатов сброшен!\n\n"
            "📱 Теперь выполните следующие шаги:\n\n"
            "1️⃣ **Закройте Telegram полностью**\n"
            "   (не просто свернуть, а закрыть приложение)\n\n"
            "2️⃣ **Очистите кеш Telegram** в настройках:\n"
            "   • Android: Настройки → Данные и память → Очистить кеш\n"
            "   • iOS: Настройки → Данные и память → Использование памяти → Очистить кеш\n\n"
            "3️⃣ **Откройте Telegram заново**\n\n"
            "4️⃣ Найдите этот чат в списке чатов\n\n"
            "5️⃣ Кнопка 'Открыть' теперь должна работать корректно!\n\n"
            f"🌐 Новый URL: {webapp_url_with_cache_buster}\n"
            f"⏰ Версия: {cache_buster}"
        )
        
    except Exception as e:
        logger.error(f"❌ Ошибка при сбросе кнопки в списке чатов: {e}")
        import traceback
        error_details = traceback.format_exc()
        logger.error(f"📋 Детали ошибки:\n{error_details}")
        
        await update.message.reply_text(
            f"❌ Произошла ошибка:\n{str(e)}\n\n"
            "Попробуйте:\n"
            "1. Перезапустить бота\n"
            "2. Очистить кеш Telegram вручную\n"
            "3. Переустановить приложение Telegram"
        )
