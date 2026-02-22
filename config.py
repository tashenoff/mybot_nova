"""
Конфигурация бота Venice AI
"""
import os
from dotenv import load_dotenv

# Загрузка переменных окружения
dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path)

# --- Основные настройки --- 
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
PAYMENT_PROVIDER_TOKEN = os.getenv("PAYMENT_PROVIDER_TOKEN", "")
ADMIN_USER_IDS = [int(x) for x in os.getenv("ADMIN_USER_IDS", "").split(",") if x]
DEFAULT_STYLE = "Ты — AI ассистент по имени Venice. Твоя задача — вести диалог и помогать пользователю."

# --- Настройки разработки ---
DEV_MODE = os.getenv("DEV_MODE", "False").lower() in ('true', '1', 't')
AUTO_REFILL_ENABLED = os.getenv("AUTO_REFILL_ENABLED", "False").lower() in ('true', '1', 't')
AUTO_REFILL_THRESHOLD = int(os.getenv("AUTO_REFILL_THRESHOLD", 50))

# --- Настройки подарков ---
PHOTO_SESSION_BONUS_IMAGES = int(os.getenv("PHOTO_SESSION_BONUS_IMAGES", 10))

# --- Настройки лимитов пользователей ---
# FREE_MESSAGES_LIMIT загружается из pricing.json через data_loader
FREE_IMAGES_PER_DAY = int(os.getenv("FREE_IMAGES_PER_DAY", 3))
ADMIN_UNLIMITED_IMAGES = os.getenv("ADMIN_UNLIMITED_IMAGES", "true").lower() in ('true', '1', 't')

# --- Настройки AI --- 
MODEL_ID = os.getenv("MODEL_ID")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 2000))
MAX_HISTORY = int(os.getenv("MAX_HISTORY", 10))
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
PREMIUM_TEMPERATURE = float(os.getenv("PREMIUM_TEMPERATURE", "0.9"))
PREMIUM_TOP_P = float(os.getenv("PREMIUM_TOP_P", "0.95"))

# Модель для бесплатных пользователей (когда у персонажа есть кастомная модель, но пользователь не премиум)

# --- Настройки AI для анализаторов (визуальный анализатор и lewdness система) ---
ANALYZER_MODEL_ID = os.getenv("ANALYZER_MODEL_ID", "nex-agi/deepseek-v3.1-nex-n1:free")
ANALYZER_MAX_TOKENS = int(os.getenv("ANALYZER_MAX_TOKENS", 1500))
ANALYZER_TEMPERATURE = float(os.getenv("ANALYZER_TEMPERATURE", 0.7))

# --- Настройки генерации изображений --- 
IMAGE_GENERATION_API = os.getenv("IMAGE_GENERATION_API", "modelslab")

# Telegram Storage для сохранения сгенерированных изображений
IMAGE_STORAGE_CHANNEL_ID = int(os.getenv("IMAGE_STORAGE_CHANNEL_ID", "0"))
ENABLE_IMAGE_STORAGE = os.getenv("ENABLE_IMAGE_STORAGE", "True").lower() in ('true', '1', 't')

MODELSLAB_API_URL = os.getenv("MODELSLAB_API_URL", "https://modelslab.com/api/v6/images/text2img")
MODELSLAB_API_KEY = os.getenv("MODELSLAB_API_KEY")
WAVESPEED_API_URL = os.getenv("WAVESPEED_API_URL")
WAVESPEED_API_KEY = os.getenv("WAVESPEED_API_KEY")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
HUGGINGFACE_MODEL_ID = os.getenv("HUGGINGFACE_MODEL_ID", "black-forest-labs/FLUX.1-dev")
HUGGINGFACE_PROVIDER = os.getenv("HUGGINGFACE_PROVIDER", "together")
HUGGINGFACE_SPACE_URL = os.getenv("HUGGINGFACE_SPACE_URL")
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
REPLICATE_DEFAULT_MODEL = os.getenv("REPLICATE_DEFAULT_MODEL", "black-forest-labs/flux-schnell")
CONTROLNET_API_URL = os.getenv("CONTROLNET_API_URL", "https://modelslab.com/api/v5/controlnet")
ENABLE_AI_IMAGE_GENERATION = os.getenv("ENABLE_AI_IMAGE_GENERATION", "True").lower() in ('true', '1', 't')
ENABLE_CONTROLNET = os.getenv("ENABLE_CONTROLNET", "False").lower() in ('true', '1', 't')

# --- WebApp настройки ---
WEBAPP_URL = os.getenv("FRONTEND_URL", "https://bot-front-test-five.vercel.app")

# --- Настройки портов для Heroku ---
API_PORT = int(os.getenv("PORT", 8001))  # Heroku предоставляет PORT для web dyno
API_HOST = os.getenv("API_HOST", "0.0.0.0")

# --- Настройки аналитики ---
MIXPANEL_TOKEN = os.getenv("MIXPANEL_TOKEN")

# --- Настройки базы данных ---
DATABASE_URL = os.getenv("DATABASE_URL")  # PostgreSQL URL от Heroku
DB_TYPE = os.getenv("DB_TYPE", "sqlite")  # sqlite или postgresql
SQLITE_DB_FILE = os.getenv("SQLITE_DB_FILE", "bot_database.db")

# --- Валидация --- 
def validate_config():
    """Проверяет наличие обязательных переменных окружения"""
    required_vars = ['TELEGRAM_TOKEN', 'OPENROUTER_API_KEY', 'MODEL_ID']
    missing_vars = []
    
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if not OPENROUTER_API_KEY:
        missing_vars.append("OPENROUTER_API_KEY")
    if not MODEL_ID:
        missing_vars.append("MODEL_ID")
    
    # Новая проверка для генерации изображений
    if ENABLE_AI_IMAGE_GENERATION:
        if IMAGE_GENERATION_API == "modelslab":
            if not MODELSLAB_API_URL:
                missing_vars.append("MODELSLAB_API_URL")
            if not MODELSLAB_API_KEY:
                missing_vars.append("MODELSLAB_API_KEY")
        elif IMAGE_GENERATION_API == "wavespeed":
            if not WAVESPEED_API_URL:
                missing_vars.append("WAVESPEED_API_URL")
            if not WAVESPEED_API_KEY:
                missing_vars.append("WAVESPEED_API_KEY")
        elif IMAGE_GENERATION_API == "huggingface":
            if not HUGGINGFACE_API_KEY:
                missing_vars.append("HUGGINGFACE_API_KEY")
        elif IMAGE_GENERATION_API == "huggingface_spaces":
            if not HUGGINGFACE_SPACE_URL:
                missing_vars.append("HUGGINGFACE_SPACE_URL")
        elif IMAGE_GENERATION_API == "replicate":
            if not REPLICATE_API_TOKEN:
                missing_vars.append("REPLICATE_API_TOKEN")
        if ENABLE_CONTROLNET and not CONTROLNET_API_URL:
            missing_vars.append("CONTROLNET_API_URL")

    if missing_vars:
        raise ValueError(f"Отсутствуют обязательные переменные окружения: {', '.join(missing_vars)}")


# API-ключ для сервиса ModelsLab (Text-to-Speech)
MODELSLAB_API_KEY = "dTQJvdYQ39MGukZ9ZaBH6Qgf0gzqSj6kCGjVhVcc0IwhxRRRWf3wFtXXw0fM"
MODELSLAB_URL = "https://modelslab.com/api/v7/voice/text-to-speech"
