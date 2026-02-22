"""
Главный файл для запуска бота Venice AI и API
"""
import logging
import asyncio
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    PreCheckoutQueryHandler
)
from telegram import BotCommand, MenuButtonCommands
from collections import defaultdict

from config import TELEGRAM_TOKEN, ENABLE_AI_IMAGE_GENERATION, API_PORT, API_HOST, WEBAPP_URL
from shared_services import get_ai_service
from image_service import AIImageService
from utils import load_characters, load_greetings, load_gifts, load_scenes, load_worlds, setup_logging
from handlers.core import register_handlers
from handlers.utility_handlers import lore_command, world_command, testpose_command
from handlers.story_handler import story_command
from handlers.trust_handler import trust_command
from handlers.base_handlers import error_handler
from handlers.utility_handlers import free_status_command, reset_bonus_command, zero_generations_command
from handlers.mode_handler import mode_command, select_mode_callback
from handlers.difficulty_handler import difficulty_command, stats_command
from handlers.debug_handlers import get_debug_handlers
from handlers.game_handler import handle_game_result
from database import initialize_database
from api import app as api_app
from menu_reset_handler import reset_menu_command, force_global_menu_reset_command, reset_chat_list_button_command

logger = logging.getLogger(__name__)

async def post_init(app: Application) -> None:
    """Выполняется после инициализации бота для асинхронных настроек."""
    logger.info("Асинхронная инициализация...")
    await initialize_database()
    
    # Автопополнение кристаллов для админов в dev режиме
    try:
        import database as db
        from config import DATABASE_URL, DB_TYPE, DEV_MODE, AUTO_REFILL_ENABLED, AUTO_REFILL_THRESHOLD, ADMIN_USER_IDS
        
        if DEV_MODE and AUTO_REFILL_ENABLED and ADMIN_USER_IDS:
            logger.info("🔧 DEV_MODE активен, проверяем автопополнение для админов...")
            for admin_id in ADMIN_USER_IDS:
                try:
                    current_balance = await db.get_crystal_balance(admin_id)
                    if current_balance < AUTO_REFILL_THRESHOLD:
                        await db.add_or_get_user(admin_id)
                        needed = AUTO_REFILL_THRESHOLD - current_balance
                        new_balance = await db.update_crystal_balance(admin_id, needed)
                        logger.info(f"💎 Автопополнение кристаллов для админа {admin_id}: +{needed} (было: {current_balance}, стало: {new_balance})")
                except Exception as admin_error:
                    logger.error(f"❌ Ошибка при автопополнении для админа {admin_id}: {admin_error}")
        else:
            logger.info("🔧 Автопополнение отключено (DEV_MODE={DEV_MODE}, AUTO_REFILL_ENABLED={AUTO_REFILL_ENABLED})")
            
    except Exception as e:
        logger.error(f"❌ Ошибка в системе автопополнения: {e}")
        import traceback
        logger.error(f"📋 Трейсбек: {traceback.format_exc()}")
     
    ai_service = app.bot_data['ai_service']
    if not await ai_service.test_connection():
        logger.warning("Не удалось подключиться к AI сервису. Бот может работать некорректно.")
    else:
        logger.info("Соединение с AI сервисом установлено.")
    
    # Настройка меню бота
    bot = app.bot
    commands = [
        BotCommand("world", "Перейти в выбор мира"),
        BotCommand("characters", "Персонажи"),
        BotCommand("reset", "Перезагрузить бота"),
        BotCommand("help", "Справка"),
        BotCommand("gifts", "Магазин подарков"),
        BotCommand("mode", "Выбор режима игры")
    ]
    await bot.set_my_commands(commands)
    
    # Настраиваем кнопку меню как веб-приложение
    from telegram import MenuButtonWebApp, WebAppInfo
    from config import WEBAPP_URL
    
    menu_button = MenuButtonWebApp(
        text="Play",
        web_app=WebAppInfo(url=WEBAPP_URL)
    )
    await bot.set_chat_menu_button(menu_button=menu_button)
    
    logger.info("Меню бота настроено.")
    logger.info("Бот готов к работе!")

async def post_shutdown(app: Application) -> None:
    """Выполняется перед остановкой бота для graceful shutdown."""
    logger.info("Остановка AI сервиса...")
    await app.bot_data['ai_service'].close()
    logger.info("AI сервис остановлен.")


async def setup_bot():
    """Асинхронная инициализация бота."""
    logger.info("🤖 Инициализация бота Venice AI...")
    
    # КРИТИЧНО: Инициализируем БД ПЕРЕД созданием бота
    logger.info("📦 Инициализация базы данных...")
    await initialize_database()
    logger.info("✅ База данных инициализирована!")
    
    # Инициализация сервисов - используем единый экземпляр
    ai_service = get_ai_service()
    ai_image_service = AIImageService()

    # Создаем и настраиваем приложение
    builder = ApplicationBuilder().token(TELEGRAM_TOKEN)
    builder.concurrent_updates(True)  
    builder.post_init(post_init)
    builder.post_shutdown(post_shutdown)
    app = builder.build()

    # bot_data - это удобный способ передавать данные в хендлеры
    app.bot_data["ai_service"] = ai_service
    app.bot_data["ai_image_service"] = ai_image_service
    app.bot_data["characters"] = load_characters()
    app.bot_data["worlds"] = load_worlds()
    app.bot_data["scenes"] = load_scenes()  # 🎬 Загрузка всех сцен (глобальных + из папок персонажей)
    app.bot_data["chat_locks"] = defaultdict(asyncio.Lock)

    # Регистрация хендлеров
    register_handlers(app)
    app.add_error_handler(error_handler)
    app.add_handler(CommandHandler("trust", trust_command))
    app.add_handler(CommandHandler("lore", lore_command))
    app.add_handler(CommandHandler("world", world_command))
    app.add_handler(CommandHandler("freestatus", free_status_command))
    app.add_handler(CommandHandler("resetbonus", reset_bonus_command))
    app.add_handler(CommandHandler("zerogen", zero_generations_command))
    app.add_handler(CommandHandler("testpose", testpose_command))
    app.add_handler(CommandHandler("mode", mode_command))
    app.add_handler(CallbackQueryHandler(select_mode_callback, pattern="^select_mode_"))
    app.add_handler(CommandHandler("difficulty", difficulty_command))
    app.add_handler(CommandHandler("stats", stats_command))
    
    # Команды для сброса кеша кнопки меню
    app.add_handler(CommandHandler("resetmenu", reset_menu_command))
    app.add_handler(CommandHandler("forceresetmenu", force_global_menu_reset_command))
    app.add_handler(CommandHandler("resetchatlist", reset_chat_list_button_command))
    
    # Quick Replies теперь используют ReplyKeyboardMarkup вместо callback handlers
    # Callback handler не требуется
    
    # Регистрация debug handlers для lewdness системы
    for handler in get_debug_handlers():
        app.add_handler(handler)
    
    # Регистрация game handler для WebApp результатов
    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, handle_game_result))

    return app

async def run_bot_async():
    """Асинхронный запуск бота."""
    global bot_app
    try:
        await asyncio.sleep(3)  # Задержка для запуска после API
        app = await setup_bot()
        bot_app = app  # Сохраняем ссылку для shutdown
        
        logger.info("🤖 Бот Venice AI запускается асинхронно...")
        
        # Правильный способ запуска бота в существующем event loop
        await app.initialize()
        await app.start()
        await app.updater.start_polling()
        
        logger.info("🤖 Telegram бот успешно запущен!")
        
        # Держим бота живым
        while True:
            await asyncio.sleep(60)
            
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
        bot_app = None

# Глобальная переменная для хранения бота
bot_app = None

@api_app.on_event("startup")
async def startup_event():
    """Запускается при старте FastAPI."""
    logger.info("🚀 FastAPI запущен, запускаем бота...")
    # Запускаем бота как фоновую задачу
    asyncio.create_task(run_bot_async())

@api_app.on_event("shutdown") 
async def shutdown_event():
    """Запускается при остановке FastAPI."""
    global bot_app
    if bot_app:
        logger.info("🛑 Остановка Telegram бота...")
        try:
            await bot_app.updater.stop()
            await bot_app.stop()
            await bot_app.shutdown()
        except Exception as e:
            logger.error(f"Ошибка при остановке бота: {e}")
        logger.info("🛑 Telegram бот остановлен.")

def main() -> None:
    """Главная функция для настройки и запуска API с ботом."""
    setup_logging()
    
    logger.info("🚀 Инициализация приложения...")

    # Добавляем CORS middleware для фронтенда
    api_app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            WEBAPP_URL,
            "https://bot-front-test-five.vercel.app",
            "http://localhost:5173",  # Vite dev server
            "http://localhost:3000",  # React dev server (alternative)
            "http://127.0.0.1:5173",  # Alternative localhost format
            "http://127.0.0.1:3000",   # Alternative localhost format
            "http://192.168.1.64:5173",  # Wi-Fi access
            "http://192.168.1.64:3000"   # Alternative Wi-Fi access
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Запуск API сервера с ботом в том же event loop
    logger.info(f"🚀 Запуск FastAPI сервера с ботом на {API_HOST}:{API_PORT}...")
    uvicorn.run(
        "api.main:app",
        host=API_HOST,
        port=API_PORT,
        log_level="info",
        workers=1  # ОБЯЗАТЕЛЬНО! Иначе несколько ботов
    )

if __name__ == "__main__":
    main()
