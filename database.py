import aiosqlite
import logging
import json
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from models import ChatHistory, ChatMessage
from config import DEFAULT_STYLE, DATABASE_URL, DB_TYPE, SQLITE_DB_FILE

# Импорт psycopg только при необходимости
if DATABASE_URL and DB_TYPE == "postgresql":
    try:
        import psycopg
        from psycopg import AsyncConnection
    except ImportError:
        logger.warning("psycopg не установлен, используется SQLite")
        DATABASE_URL = None

logger = logging.getLogger(__name__)

DB_FILE = SQLITE_DB_FILE

def convert_placeholders(query: str, is_postgresql: bool) -> str:
    """Конвертирует плейсхолдеры SQL запроса в зависимости от типа БД."""
    if not is_postgresql:
        return query
    
    # Для psycopg3 используем %s плейсхолдеры (НЕ $1, $2!)
    if '?' not in query:
        return query
        
    result = query.replace('?', '%s')
    return result

@asynccontextmanager
async def get_db_connection():
    """Возвращает асинхронное соединение с базой данных в виде контекстного менеджера."""
    if DATABASE_URL and DB_TYPE == "postgresql":
        # PostgreSQL соединение
        conn = await psycopg.AsyncConnection.connect(DATABASE_URL)
        try:
            yield conn
        finally:
            await conn.close()
    else:
        # SQLite соединение (по умолчанию)
        conn = await aiosqlite.connect(DB_FILE)
        conn.row_factory = aiosqlite.Row
        try:
            yield conn
        finally:
            await conn.close()

async def execute_query(conn, query: str, params=None, fetch_type=None):
    """Универсальная функция для выполнения SQL запросов."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    converted_query = convert_placeholders(query, is_postgresql)
    
    # Отладочная информация
    if is_postgresql and '?' in query:
        logger.info(f"🔧 SQL конвертация: '{query}' -> '{converted_query}'")
    
    if is_postgresql:
        cursor = conn.cursor()
        logger.info(f"🔧 Выполнение PostgreSQL: query='{converted_query}', params={params}")
        logger.info(f"🔧 Типы: query type={type(converted_query)}, params type={type(params)}")
        logger.info(f"🔧 Проверка плейсхолдеров: '%s' in query = {'%s' in converted_query}")
        
        # Дополнительная отладка
        actual_query = str(converted_query)
        actual_params = params or ()
        logger.info(f"🔧 Финальный query: '{actual_query}'")
        logger.info(f"🔧 Финальные params: {actual_params}")
        logger.info(f"🔧 Query length: {len(actual_query)}")
        logger.info(f"🔧 Cursor type: {type(cursor)}")
        
        try:
            await cursor.execute(actual_query, actual_params)
        except Exception as e:
            logger.error(f"🔧 ОШИБКА выполнения: {e}")
            logger.error(f"🔧 Исходный query: '{query}'")
            logger.error(f"🔧 Converted query: '{converted_query}'")
            logger.error(f"🔧 Params: {params}")
            raise
        if fetch_type == "one":
            result = await cursor.fetchone()
            await cursor.close()
            return result
        elif fetch_type == "all":
            result = await cursor.fetchall()
            await cursor.close()
            return result
        await cursor.close()
        return None
    else:
        cursor = await conn.cursor()
        await cursor.execute(converted_query, params or ())
        if fetch_type == "one":
            return await cursor.fetchone()
        elif fetch_type == "all":
            return await cursor.fetchall()
        return cursor

async def initialize_database():
    """Асинхронно инициализирует базу данных, создает таблицы, если их нет."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    # Логируем информацию о базе данных
    if is_postgresql:
        logger.info(f"🗄️ Используется PostgreSQL база данных: {DATABASE_URL[:50]}...")
    else:
        logger.info(f"🗄️ Используется SQLite база данных: {DB_FILE}")
    
    # Инициализируем систему одежды
    try:
        from clothing_system.clothing_manager import clothing_manager
        await clothing_manager.initialize()
    except Exception as e:
        logger.warning(f"Не удалось инициализировать систему одежды: {e}")
    
    try:
        async with get_db_connection() as conn:
            # Таблица пользователей с полными столбцами
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    stars_balance INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    timezone_offset INTEGER DEFAULT 0,
                    free_images_today INTEGER DEFAULT 0,
                    bonus_images_today INTEGER DEFAULT 0,
                    last_reset_date TEXT DEFAULT (CURRENT_DATE::TEXT),
                    user_full_name TEXT,
                    user_username TEXT,
                    crystal_balance INTEGER DEFAULT 0,
                    messages_today INTEGER DEFAULT 0,
                    last_message_reset_date TEXT
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    stars_balance INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    timezone_offset INTEGER DEFAULT 0,
                    free_images_today INTEGER DEFAULT 0,
                    bonus_images_today INTEGER DEFAULT 0,
                    last_reset_date TEXT DEFAULT (date('now')),
                    user_full_name TEXT,
                    user_username TEXT,
                    crystal_balance INTEGER DEFAULT 0,
                    messages_today INTEGER DEFAULT 0,
                    last_message_reset_date TEXT
                )
                ''')

            # Таблица истории чатов с полными столбцами
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS chat_histories (
                    chat_id BIGINT PRIMARY KEY,
                    messages TEXT NOT NULL,
                    style TEXT NOT NULL,
                    last_user_message TEXT,
                    last_bot_message_id INTEGER,
                    active_character TEXT,
                    short_term_memory TEXT,
                    message_counter_for_memory INTEGER DEFAULT 0,
                    lewdness_level INTEGER DEFAULT 0,
                    user_set_lewdness INTEGER DEFAULT 0,
                    user_style_override TEXT,
                    pending_scene_id TEXT,
                    active_scene_id TEXT,
                    image_generation_counter INTEGER DEFAULT 0,
                    character_dynamic_history TEXT,
                    history_generation_status TEXT,
                    trust_level INTEGER DEFAULT 0,
                    pending_image_prompt TEXT,
                    active_game_mode_id TEXT,
                    riddle_index INTEGER DEFAULT 0,
                    user_name TEXT,
                    memory_state TEXT,
                    bot_data TEXT,
                    messages_by_character TEXT
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS chat_histories (
                    chat_id INTEGER PRIMARY KEY,
                    messages TEXT NOT NULL,
                    style TEXT NOT NULL,
                    last_user_message TEXT,
                    last_bot_message_id INTEGER,
                    active_character TEXT,
                    short_term_memory TEXT,
                    message_counter_for_memory INTEGER DEFAULT 0,
                    lewdness_level INTEGER DEFAULT 0,
                    user_set_lewdness INTEGER DEFAULT 0,
                    user_style_override TEXT,
                    pending_scene_id TEXT,
                    active_scene_id TEXT,
                    image_generation_counter INTEGER DEFAULT 0,
                    character_dynamic_history TEXT,
                    history_generation_status TEXT,
                    trust_level INTEGER DEFAULT 0,
                    pending_image_prompt TEXT,
                    active_game_mode_id TEXT,
                    riddle_index INTEGER DEFAULT 0,
                    user_name TEXT,
                    memory_state TEXT,
                    bot_data TEXT,
                    messages_by_character TEXT
                )
                ''')

            # Таблица подписок
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS subscriptions (
                    user_id BIGINT PRIMARY KEY,
                    subscription_type TEXT NOT NULL DEFAULT 'free',
                    expires_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS subscriptions (
                    user_id INTEGER PRIMARY KEY,
                    subscription_type TEXT NOT NULL DEFAULT 'free',
                    expires_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
                ''')

            # Таблица прогресса отношений (с поддержкой ролей)
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS relationship_progress (
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    role_id TEXT,
                    max_threshold_reached INTEGER DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, character_id, role_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS relationship_progress (
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    role_id TEXT,
                    max_threshold_reached INTEGER DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, character_id, role_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
                ''')
            
            # Таблица ролей пользователей в мирах
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS user_world_roles (
                    user_id BIGINT NOT NULL,
                    world_id TEXT NOT NULL,
                    role_id TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, world_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS user_world_roles (
                    user_id INTEGER NOT NULL,
                    world_id TEXT NOT NULL,
                    role_id TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, world_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')

            # Таблица микро-достижений
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS micro_achievements (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    achievement_id TEXT NOT NULL,
                    unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    crystals_rewarded INTEGER DEFAULT 0,
                    UNIQUE(user_id, character_id, achievement_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_micro_achievements_user 
                ON micro_achievements(user_id, character_id)
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS micro_achievements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    achievement_id TEXT NOT NULL,
                    unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    crystals_rewarded INTEGER DEFAULT 0,
                    UNIQUE(user_id, character_id, achievement_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_micro_achievements_user 
                ON micro_achievements(user_id, character_id)
                ''')

            # Таблица истории подарков (с поддержкой context_key для ролей)
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS gift_history (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    context_key TEXT NOT NULL,
                    gift_id TEXT NOT NULL,
                    gift_name TEXT NOT NULL,
                    crystal_price INTEGER NOT NULL,
                    lewdness_boost INTEGER NOT NULL,
                    purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_gift_history_context 
                ON gift_history(user_id, context_key)
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS gift_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    context_key TEXT NOT NULL,
                    gift_id TEXT NOT NULL,
                    gift_name TEXT NOT NULL,
                    crystal_price INTEGER NOT NULL,
                    lewdness_boost INTEGER NOT NULL,
                    purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_gift_history_context 
                ON gift_history(user_id, context_key)
                ''')

            # Таблица уровней сложности пользователей
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS user_character_difficulty (
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    difficulty_level TEXT NOT NULL DEFAULT 'normal',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, character_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS user_character_difficulty (
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    difficulty_level TEXT NOT NULL DEFAULT 'normal',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, character_id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')

            # Таблица кастомных ролей пользователей
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS custom_roles (
                    id TEXT PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    world_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    user_name TEXT,
                    emoji TEXT,
                    description TEXT NOT NULL,
                    tone TEXT,
                    context_hints TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_custom_roles_user_world 
                ON custom_roles(user_id, world_id)
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS custom_roles (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    world_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    user_name TEXT,
                    emoji TEXT,
                    description TEXT NOT NULL,
                    tone TEXT,
                    context_hints TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_custom_roles_user_world 
                ON custom_roles(user_id, world_id)
                ''')
            
            # Таблица сгенерированных изображений
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS generated_images (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    telegram_file_id TEXT,
                    image_url TEXT NOT NULL,
                    scene_id TEXT,
                    lewdness_level INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_generated_images_user 
                ON generated_images(user_id, created_at DESC)
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS generated_images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    telegram_file_id TEXT,
                    image_url TEXT NOT NULL,
                    scene_id TEXT,
                    lewdness_level INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_generated_images_user 
                ON generated_images(user_id, created_at DESC)
                ''')

            # Таблица событий для развития сюжета с поддержкой ролей
            if is_postgresql:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    role_id TEXT,
                    scene_id TEXT,
                    category_id TEXT,
                    category_name TEXT,
                    category_emoji TEXT,
                    event_marker TEXT NOT NULL,
                    event_title TEXT NOT NULL,
                    event_description TEXT NOT NULL,
                    lewdness_level INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_read BOOLEAN DEFAULT FALSE,
                    mentioned_in_chat BOOLEAN DEFAULT FALSE,
                    mentioned_at TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                # Индексы для быстрого поиска событий
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_user_character 
                ON events(user_id, character_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_role 
                ON events(user_id, character_id, role_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_scene 
                ON events(user_id, character_id, scene_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_created_at 
                ON events(created_at DESC)
                ''')
            else:
                await execute_query(conn, '''
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    character_id TEXT NOT NULL,
                    role_id TEXT,
                    scene_id TEXT,
                    category_id TEXT,
                    category_name TEXT,
                    category_emoji TEXT,
                    event_marker TEXT NOT NULL,
                    event_title TEXT NOT NULL,
                    event_description TEXT NOT NULL,
                    lewdness_level INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_read BOOLEAN DEFAULT FALSE,
                    mentioned_in_chat BOOLEAN DEFAULT FALSE,
                    mentioned_at TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                ''')
                # Индексы для быстрого поиска событий
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_user_character 
                ON events(user_id, character_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_role 
                ON events(user_id, character_id, role_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_scene 
                ON events(user_id, character_id, scene_id)
                ''')
                await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_events_created_at 
                ON events(created_at DESC)
                ''')

            # Выполняем миграции для добавления недостающих столбцов
            try:
                if is_postgresql:
                    # Миграция для PostgreSQL
                    # Проверяем и добавляем столбец messages_today
                    result = await execute_query(conn, """
                        SELECT column_name FROM information_schema.columns 
                        WHERE table_name='users' AND column_name='messages_today'
                    """, fetch_type="one")
                    if not result:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN messages_today INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец messages_today в PostgreSQL")
                    
                    # Проверяем и добавляем столбец last_message_reset_date
                    result = await execute_query(conn, """
                        SELECT column_name FROM information_schema.columns 
                        WHERE table_name='users' AND column_name='last_message_reset_date'
                    """, fetch_type="one")
                    if not result:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN last_message_reset_date TEXT')
                        logger.info("Добавлен столбец last_message_reset_date в PostgreSQL")
                    
                    # Проверяем и добавляем столбец crystal_balance
                    result = await execute_query(conn, """
                        SELECT column_name FROM information_schema.columns 
                        WHERE table_name='users' AND column_name='crystal_balance'
                    """, fetch_type="one")
                    if not result:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN crystal_balance INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец crystal_balance в PostgreSQL")
                    
                    # Проверяем и добавляем столбец user_set_lewdness для chat_histories
                    result = await execute_query(conn, """
                        SELECT column_name FROM information_schema.columns 
                        WHERE table_name='chat_histories' AND column_name='user_set_lewdness'
                    """, fetch_type="one")
                    if not result:
                        await execute_query(conn, 'ALTER TABLE chat_histories ADD COLUMN user_set_lewdness INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец user_set_lewdness в PostgreSQL")
                else:
                    # Миграция для SQLite (на случай локальной разработки)
                    columns = await execute_query(conn, "PRAGMA table_info(users)", fetch_type="all")
                    column_names = [col[1] for col in columns]
                    
                    if 'messages_today' not in column_names:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN messages_today INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец messages_today в SQLite")
                    
                    if 'last_message_reset_date' not in column_names:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN last_message_reset_date TEXT')
                        logger.info("Добавлен столбец last_message_reset_date в SQLite")
                    
                    if 'crystal_balance' not in column_names:
                        await execute_query(conn, 'ALTER TABLE users ADD COLUMN crystal_balance INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец crystal_balance в SQLite")
                    
                    # Миграция для chat_histories - добавляем user_set_lewdness в SQLite
                    ch_columns = await execute_query(conn, "PRAGMA table_info(chat_histories)", fetch_type="all")
                    ch_column_names = [col[1] for col in ch_columns]
                    
                    if 'user_set_lewdness' not in ch_column_names:
                        await execute_query(conn, 'ALTER TABLE chat_histories ADD COLUMN user_set_lewdness INTEGER DEFAULT 0')
                        logger.info("Добавлен столбец user_set_lewdness в SQLite")
                    
                    if 'pending_quick_replies' not in ch_column_names:
                        await execute_query(conn, 'ALTER TABLE chat_histories ADD COLUMN pending_quick_replies TEXT')
                        logger.info("Добавлен столбец pending_quick_replies в SQLite")
            except Exception as e:
                logger.warning(f"Ошибка при выполнении миграции: {e}")
            
            await conn.commit()
            logger.info("База данных успешно инициализирована.")
    except Exception as e:
        logger.error(f"Ошибка при инициализации базы данных: {e}")

# --- Функции для работы с пользователями ---

async def add_or_get_user(user_id: int) -> Dict[str, Any]:
    """Добавляет нового пользователя или возвращает существующего."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        user = await execute_query(conn, 'SELECT * FROM users WHERE user_id = ?', (user_id,), "one")
        if user is None:
            # Специальная инициализация для пользователя 8317737559
            if user_id == 8317737559:
                await execute_query(conn, 'INSERT INTO users (user_id, crystal_balance) VALUES (?, ?)', (user_id, 1000000))
                await conn.commit()
                logger.info(f"🌟 Добавлен VIP пользователь: {user_id} с балансом 1000000 кристаллов")
                
                # Создаем премиум подписку на год (365 дней)
                await create_premium_subscription(user_id, duration_days=365)
                logger.info(f"💎 Создана премиум подписка на год для пользователя {user_id}")
            else:
                # Создаем обычного пользователя с начальным балансом 10 кристаллов
                await execute_query(conn, 'INSERT INTO users (user_id, crystal_balance) VALUES (?, ?)', (user_id, 10))
                await conn.commit()
                logger.info(f"Добавлен новый пользователь: {user_id} с начальным балансом 10 кристаллов")
            
            user = await execute_query(conn, 'SELECT * FROM users WHERE user_id = ?', (user_id,), "one")
        else:
            # Проверка и обновление VIP пользователя 8317737559
            if user_id == 8317737559:
                # Получаем текущий баланс
                current_balance = int(user[9]) if is_postgresql else user['crystal_balance']
                
                # Обновляем баланс если он меньше 1 миллиона
                if current_balance < 1000000:
                    await execute_query(conn, 'UPDATE users SET crystal_balance = ? WHERE user_id = ?', (1000000, user_id))
                    await conn.commit()
                    logger.info(f"🌟 Обновлен баланс VIP пользователя {user_id}: {current_balance} -> 1000000")
                    user = await execute_query(conn, 'SELECT * FROM users WHERE user_id = ?', (user_id,), "one")
                
                # Проверяем и обновляем премиум подписку
                subscription = await get_user_subscription(user_id)
                is_premium = await is_premium_user(user_id)
                
                if not is_premium:
                    # Создаем или обновляем премиум подписку на год
                    await create_premium_subscription(user_id, duration_days=365)
                    logger.info(f"💎 Обновлена премиум подписка для VIP пользователя {user_id}")
        
        if is_postgresql:
            # PostgreSQL возвращает tuple, нужно конвертировать в dict по колонкам
            if user:
                # Получаем названия колонок и конвертируем типы
                columns = ['user_id', 'stars_balance', 'created_at', 'timezone_offset', 
                          'free_images_today', 'bonus_images_today', 'last_reset_date', 
                          'user_full_name', 'user_username', 'crystal_balance', 
                          'messages_today', 'last_message_reset_date']
                user_dict = dict(zip(columns, user))
                
                # Конвертируем числовые поля из строк в int
                for field in ['user_id', 'stars_balance', 'timezone_offset', 'free_images_today', 
                             'bonus_images_today', 'crystal_balance', 'messages_today']:
                    if user_dict.get(field) is not None:
                        user_dict[field] = int(user_dict[field])
                
                return user_dict
            else:
                return {}
        else:
            return dict(user) if user else {}

async def update_stars_balance(user_id: int, amount: int) -> int:
    """Обновляет баланс звезд пользователя."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET stars_balance = stars_balance + ? WHERE user_id = ?', (amount, user_id))
        await conn.commit()
        new_balance_row = await execute_query(conn, 'SELECT stars_balance FROM users WHERE user_id = ?', (user_id,), "one")
        
        if is_postgresql:
            new_balance = int(new_balance_row[0]) if new_balance_row else 0
        else:
            new_balance = new_balance_row['stars_balance'] if new_balance_row else 0
        
        logger.info(f"Баланс пользователя {user_id} обновлен на {amount}. Новый баланс: {new_balance}")
        return new_balance

async def save_user_timezone_offset(user_id: int, offset_hours: int):
    """Сохраняет смещение часового пояса пользователя."""
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET timezone_offset = ? WHERE user_id = ?', (offset_hours, user_id))
        await conn.commit()
        logger.info(f"Для пользователя {user_id} установлено смещение часового пояса: {offset_hours}")

async def delete_user_data(user_id: int):
    """Полностью удаляет все данные пользователя из БД."""
    async with get_db_connection() as conn:
        # Удаляем историю чатов
        await execute_query(conn, 'DELETE FROM chat_histories WHERE chat_id = ?', (user_id,))
        # Удаляем самого пользователя
        await execute_query(conn, 'DELETE FROM users WHERE user_id = ?', (user_id,))
        await conn.commit()
        logger.info(f"Пользователь {user_id} и все его данные удалены из БД")

async def reset_daily_limits_if_new_day(user_id: int) -> None:
    """Сбрасывает ежедневные лимиты, если наступил новый день."""
    today_str = date.today().isoformat()
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT last_reset_date FROM users WHERE user_id = ?', (user_id,), "one")
        if row:
            is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
            last_reset = row[0] if is_postgresql else row['last_reset_date']
            if last_reset != today_str:
                await execute_query(conn, 'UPDATE users SET free_images_today = 0, bonus_images_today = 0, last_reset_date = ? WHERE user_id = ?', (today_str, user_id))
                await conn.commit()
                logger.info(f"Сброшены ежедневные лимиты для пользователя {user_id}")

async def get_free_images_today(user_id: int) -> int:
    """Получает использованные бесплатные генерации (с ресетом)."""
    await reset_daily_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT free_images_today FROM users WHERE user_id = ?', (user_id,), "one")
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if is_postgresql and row:
            return int(row[0]) if row[0] is not None else 0
        else:
            return int(row['free_images_today']) if row and row['free_images_today'] is not None else 0

async def get_bonus_images_today(user_id: int) -> int:
    """Получает доступные бонусные генерации (с ресетом)."""
    await reset_daily_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT bonus_images_today FROM users WHERE user_id = ?', (user_id,), "one")
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if is_postgresql and row:
            return int(row[0]) if row[0] is not None else 0
        else:
            return int(row['bonus_images_today']) if row and row['bonus_images_today'] is not None else 0

async def increment_free_images_today(user_id: int) -> None:
    """Увеличивает счетчик бесплатных генераций."""
    await reset_daily_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET free_images_today = free_images_today + 1 WHERE user_id = ?', (user_id,))
        await conn.commit()

async def decrement_bonus_images_today(user_id: int) -> bool:
    """Уменьшает бонусный счетчик, если >0."""
    await reset_daily_limits_if_new_day(user_id)
    bonus = await get_bonus_images_today(user_id)
    if bonus > 0:
        async with get_db_connection() as conn:
            await execute_query(conn, 'UPDATE users SET bonus_images_today = bonus_images_today - 1 WHERE user_id = ?', (user_id,))
            await conn.commit()
        return True
    return False

async def add_bonus_images_today(user_id: int, amount: int = 10) -> None:
    """Добавляет бонусные генерации (от подарка)."""
    await reset_daily_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET bonus_images_today = bonus_images_today + ? WHERE user_id = ?', (amount, user_id))
        await conn.commit()
        logger.info(f"Добавлено {amount} бонусных генераций для пользователя {user_id}")


# --- Функции для работы с кристаллами и лимитами сообщений ---

async def reset_daily_message_limits_if_new_day(user_id: int) -> None:
    """Сбрасывает ежедневные лимиты сообщений, если наступил новый день."""
    today_str = date.today().isoformat()
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT last_message_reset_date FROM users WHERE user_id = ?', (user_id,), "one")
        if row:
            is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
            last_reset = row[0] if is_postgresql else row['last_message_reset_date']
            if last_reset != today_str:
                await execute_query(conn, 'UPDATE users SET messages_today = 0, last_message_reset_date = ? WHERE user_id = ?', (today_str, user_id))
                await conn.commit()
                logger.info(f"Сброшены ежедневные лимиты сообщений для пользователя {user_id}")

async def get_messages_today(user_id: int) -> int:
    """Получает количество отправленных сообщений сегодня (с ресетом)."""
    # СНАЧАЛА создаем пользователя если его нет
    await add_or_get_user(user_id)
    await reset_daily_message_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT messages_today FROM users WHERE user_id = ?', (user_id,), "one")
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if is_postgresql and row:
            return int(row[0]) if row[0] is not None else 0
        else:
            return row['messages_today'] if row else 0

async def increment_messages_today(user_id: int) -> None:
    """Увеличивает счетчик сообщений на сегодня."""
    await reset_daily_message_limits_if_new_day(user_id)
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET messages_today = messages_today + 1 WHERE user_id = ?', (user_id,))
        await conn.commit()
        logger.info(f"Увеличен счетчик сообщений для пользователя {user_id}")

async def get_crystal_balance(user_id: int) -> int:
    """Получает баланс кристаллов пользователя."""
    # СНАЧАЛА создаем пользователя если его нет
    await add_or_get_user(user_id)
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT crystal_balance FROM users WHERE user_id = ?', (user_id,), "one")
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if is_postgresql and row:
            return int(row[0]) if row[0] is not None else 0
        else:
            return row['crystal_balance'] if row else 0

async def update_crystal_balance(user_id: int, amount: int) -> int:
    """Обновляет баланс кристаллов пользователя."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    # Убедимся, что пользователь существует
    await add_or_get_user(user_id)
    
    async with get_db_connection() as conn:
        await execute_query(conn, 'UPDATE users SET crystal_balance = crystal_balance + ? WHERE user_id = ?', (amount, user_id))
        await conn.commit()
        new_balance_row = await execute_query(conn, 'SELECT crystal_balance FROM users WHERE user_id = ?', (user_id,), "one")
        
        if new_balance_row is None:
            logger.error(f"Не удалось найти пользователя {user_id} после обновления баланса")
            return 0
        
        new_balance = int(new_balance_row[0]) if is_postgresql else new_balance_row['crystal_balance']
        logger.info(f"Баланс кристаллов пользователя {user_id} обновлен на {amount}. Новый баланс: {new_balance}")
        return new_balance

async def can_send_message(user_id: int) -> tuple[bool, str]:
    """Проверяет, может ли пользователь отправить сообщение."""
    # Проверяем премиум статус
    is_premium = await is_premium_user(user_id)
    if is_premium:
        return True, "premium"
    
    # Проверяем бесплатные сообщения
    messages_today = await get_messages_today(user_id)
    
    # Загружаем лимит из pricing.json
    from data_loader import load_pricing
    pricing_config = load_pricing()
    free_limit = pricing_config.get("settings", {}).get("free_messages_per_day", 10)
    
    if messages_today < free_limit:
        return True, "free"
    
    # Проверяем кристаллы
    crystal_balance = await get_crystal_balance(user_id)
    if crystal_balance >= 1:  # 1 кристалл за сообщение
        return True, "crystal"
    
    return False, "limit_reached"

async def consume_message_limit(user_id: int) -> str:
    """Потребляет лимит сообщения и возвращает тип использованного ресурса."""
    is_premium = await is_premium_user(user_id)
    if is_premium:
        await increment_messages_today(user_id)
        return "premium"
    
    messages_today = await get_messages_today(user_id)
    
    # Загружаем лимит из pricing.json
    from data_loader import load_pricing
    pricing_config = load_pricing()
    free_limit = pricing_config.get("settings", {}).get("free_messages_per_day", 10)
    
    if messages_today < free_limit:
        await increment_messages_today(user_id)
        return "free"
    
    # Списываем кристалл
    crystal_balance = await get_crystal_balance(user_id)
    if crystal_balance >= 1:
        await update_crystal_balance(user_id, -1)
        await increment_messages_today(user_id)
        return "crystal"
    
    return "failed"


# --- Функции для работы с подписками ---

async def get_user_subscription(user_id: int) -> Dict[str, Any]:
    """Получает подписку пользователя или создает бесплатную."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        subscription = await execute_query(conn, 'SELECT * FROM subscriptions WHERE user_id = ?', (user_id,), "one")
        
        if subscription is None:
            # Сначала убеждаемся, что пользователь существует
            await add_or_get_user(user_id)
            
            # Теперь создаем бесплатную подписку
            await execute_query(conn, 'INSERT INTO subscriptions (user_id, subscription_type) VALUES (?, ?)', (user_id, 'free'))
            await conn.commit()
            subscription = await execute_query(conn, 'SELECT * FROM subscriptions WHERE user_id = ?', (user_id,), "one")
            logger.info(f"Создана бесплатная подписка для пользователя: {user_id}")
        
        if is_postgresql:
            if subscription:
                # PostgreSQL возвращает tuple, конвертируем в dict по колонкам
                columns = ['user_id', 'subscription_type', 'expires_at', 'created_at', 'updated_at']
                sub_dict = dict(zip(columns, subscription))
                
                # Конвертируем user_id из строки в int если нужно
                if sub_dict.get('user_id') is not None:
                    sub_dict['user_id'] = int(sub_dict['user_id'])
                
                return sub_dict
            else:
                return {}
        else:
            return dict(subscription) if subscription else {}

async def create_premium_subscription(user_id: int, duration_days: int = 30) -> Dict[str, Any]:
    """Создает или обновляет премиум подписку."""
    from datetime import datetime, timedelta
    
    expires_at = datetime.now() + timedelta(days=duration_days)
    now = datetime.now()
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        if is_postgresql:
            # PostgreSQL использует ON CONFLICT
            await execute_query(conn, '''
                INSERT INTO subscriptions (user_id, subscription_type, expires_at, created_at, updated_at) 
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (user_id) DO UPDATE SET
                subscription_type = EXCLUDED.subscription_type,
                expires_at = EXCLUDED.expires_at,
                created_at = EXCLUDED.created_at,
                updated_at = EXCLUDED.updated_at
            ''', (user_id, 'premium', expires_at, now, now))
        else:
            # SQLite использует REPLACE
            await execute_query(conn, '''
                INSERT OR REPLACE INTO subscriptions 
                (user_id, subscription_type, expires_at, updated_at) 
                VALUES (?, ?, ?, ?)
            ''', (user_id, 'premium', expires_at, now))
        
        await conn.commit()
        
        subscription = await execute_query(conn, 'SELECT * FROM subscriptions WHERE user_id = ?', (user_id,), "one")
        logger.info(f"Создана премиум подписка для пользователя {user_id} до {expires_at}")
        
        if is_postgresql:
            if subscription:
                # PostgreSQL возвращает tuple, конвертируем в dict по колонкам  
                columns = ['user_id', 'subscription_type', 'expires_at', 'created_at', 'updated_at']
                return dict(zip(columns, subscription))
            else:
                return {}
        else:
            return dict(subscription) if subscription else {}

async def is_premium_user(user_id: int) -> bool:
    """Проверяет, является ли пользователь премиум."""
    # АДМИНЫ ВСЕГДА ИМЕЮТ ПРЕМИУМ ДОСТУП
    from config import ADMIN_USER_IDS
    if user_id in ADMIN_USER_IDS:
        logger.info(f"⭐ АДМИН {user_id} имеет автоматический премиум доступ")
        return True

    subscription = await get_user_subscription(user_id)

    if subscription['subscription_type'] != 'premium':
        return False

    if subscription['expires_at'] is None:
        return True  # Безлимитная подписка

    from datetime import datetime
    expires_at_raw = subscription['expires_at']

    try:
        # Исправлен баг: проверяем тип данных
        if isinstance(expires_at_raw, str):
            if 'Z' in expires_at_raw:
                expires_at = datetime.fromisoformat(expires_at_raw.replace('Z', '+00:00'))
            else:
                expires_at = datetime.fromisoformat(expires_at_raw)
        elif isinstance(expires_at_raw, datetime):
            expires_at = expires_at_raw
        else:
            logger.error(f"Неподдерживаемый тип даты для пользователя {user_id}: {type(expires_at_raw)}")
            return False

        # Убираем timezone для корректного сравнения
        if expires_at.tzinfo is not None:
            expires_at = expires_at.replace(tzinfo=None)

        is_active = datetime.now() < expires_at

        if not is_active:
            # Подписка истекла, переводим на бесплатную
            await downgrade_to_free(user_id)
            return False

        return True
    except (ValueError, TypeError, AttributeError) as e:
        logger.error(f"Ошибка при парсинге даты подписки для пользователя {user_id}: {e}")
        return False

async def downgrade_to_free(user_id: int):
    """Переводит пользователя на бесплатную подписку."""
    from datetime import datetime
    now = datetime.now()
    
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            UPDATE subscriptions 
            SET subscription_type = ?, expires_at = NULL, updated_at = ?
            WHERE user_id = ?
        ''', ('free', now, user_id))
        await conn.commit()
        logger.info(f"Пользователь {user_id} переведен на бесплатную подписку")

async def get_subscription_stats() -> Dict[str, int]:
    """Получает статистику подписок."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        # Общее количество пользователей
        total_row = await execute_query(conn, 'SELECT COUNT(*) as total FROM subscriptions', fetch_type="one")
        total = int(total_row[0]) if is_postgresql else total_row['total']
        
        # Количество премиум пользователей
        if is_postgresql:
            premium_row = await execute_query(conn, '''
                SELECT COUNT(*) as premium_count FROM subscriptions 
                WHERE subscription_type = ? AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
            ''', ('premium',), "one")
            premium_count = int(premium_row[0]) if premium_row else 0
        else:
            premium_row = await execute_query(conn, '''
                SELECT COUNT(*) as premium_count FROM subscriptions 
                WHERE subscription_type = ? AND (expires_at IS NULL OR expires_at > datetime('now'))
            ''', ('premium',), "one")
            premium_count = premium_row['premium_count'] if premium_row else 0
        
        # Количество бесплатных пользователей
        free_count = total - premium_count
        
        return {
            'total': total,
            'premium': premium_count,
            'free': free_count
        }


# --- Функции для работы с историей чата ---

async def get_chat_history(chat_id: int, characters: list) -> ChatHistory:
    """Получает историю чата из БД или создает новую."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        row = await execute_query(conn, 'SELECT * FROM chat_histories WHERE chat_id = ?', (chat_id,), "one")
        if row:
            if is_postgresql:
                # PostgreSQL возвращает tuple, конвертируем в dict по колонкам
                columns = ['chat_id', 'messages', 'style', 'last_user_message', 'last_bot_message_id',
                          'active_character', 'short_term_memory', 'message_counter_for_memory', 
                          'lewdness_level', 'user_set_lewdness', 'user_style_override', 'pending_scene_id', 'active_scene_id',
                          'image_generation_counter', 'character_dynamic_history', 'history_generation_status',
                          'trust_level', 'pending_image_prompt', 'pending_quick_replies', 'active_game_mode_id', 'riddle_index',
                          'user_name', 'memory_state', 'bot_data', 'messages_by_character']
                row_dict = dict(zip(columns, row))
            else:
                row_dict = dict(row)
                
            messages_list = json.loads(row_dict['messages']) if row_dict['messages'] else []
            messages = []
            from datetime import datetime
            for msg_dict in messages_list:
                ts_str = msg_dict.get('timestamp')
                timestamp = None
                if ts_str:
                    try:
                        if 'Z' in ts_str:
                            timestamp = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                        else:
                            timestamp = datetime.fromisoformat(ts_str)
                    except ValueError:
                        timestamp = None
                
                # Извлекаем metadata из msg_dict (все поля кроме role, content, timestamp)
                metadata = {k: v for k, v in msg_dict.items() if k not in ['role', 'content', 'timestamp']}
                
                messages.append(ChatMessage(
                    role=msg_dict['role'], 
                    content=msg_dict['content'], 
                    timestamp=timestamp,
                    metadata=metadata
                ))
                
            chat_history_data = {
                "chat_id": row_dict['chat_id'],
                "messages": messages,
                "style": row_dict['style'],
                "last_user_message": row_dict['last_user_message'],
                "last_bot_message_id": row_dict['last_bot_message_id'],
                "active_character": json.loads(row_dict['active_character']) if row_dict['active_character'] else None,
                "lewdness_level": row_dict['lewdness_level']
            }
            
            # Добавляем дополнительные поля если они есть
            optional_fields = [
                'user_set_lewdness', 'user_style_override', 'pending_scene_id', 'active_scene_id', 
                'image_generation_counter', 'character_dynamic_history', 
                'history_generation_status', 'trust_level', 'pending_image_prompt',
                'active_game_mode_id', 'riddle_index', 'user_name'
            ]
            
            for field in optional_fields:
                if field in row_dict:
                    chat_history_data[field] = row_dict[field]

            # Обработка bot_data
            if 'bot_data' in row_dict:
                try:
                    chat_history_data['bot_data'] = json.loads(row_dict['bot_data']) if row_dict['bot_data'] else {}
                except json.JSONDecodeError:
                    chat_history_data['bot_data'] = {}
            
            # lewdness_history уже в memory_states, доступен через property!
            
            # Обработка pending_quick_replies
            if 'pending_quick_replies' in row_dict and row_dict['pending_quick_replies']:
                try:
                    parsed_qr = json.loads(row_dict['pending_quick_replies'])
                    chat_history_data['pending_quick_replies'] = parsed_qr
                    print(f"✅ [DB_LOAD] Загружен pending_quick_replies: {parsed_qr}")
                except json.JSONDecodeError as e:
                    print(f"❌ [DB_LOAD] Ошибка парсинга pending_quick_replies: {e}")
                    chat_history_data['pending_quick_replies'] = None
            else:
                print(f"⚠️ [DB_LOAD] pending_quick_replies отсутствует или пуст в row_dict")

            # 🔧 ИСПРАВЛЕНИЕ: Обработка memory_state с правильной инициализацией
            if 'memory_state' in row_dict and row_dict['memory_state']:
                try:
                    loaded_state = json.loads(row_dict['memory_state'])
                    if isinstance(loaded_state, dict):
                        chat_history_data['memory_states'] = loaded_state
                        logger.info(f"📥 [DB_LOAD] Загружен memory_states с ключами: {list(loaded_state.keys())}")
                    else:
                        chat_history_data['memory_states'] = {}
                        logger.info(f"📥 [DB_LOAD] memory_state не dict, инициализирован пустой")
                except (json.JSONDecodeError, KeyError) as e:
                    chat_history_data['memory_states'] = {}
                    logger.error(f"❌ [DB_LOAD] Ошибка парсинга memory_state: {e}")
            else:
                chat_history_data['memory_states'] = {}
                logger.info(f"📥 [DB_LOAD] memory_state пуст, инициализирован пустой memory_states")
            
            # Обработка messages_by_character
            if 'messages_by_character' in row_dict:
                try:
                    loaded_msg_by_char = json.loads(row_dict['messages_by_character']) if row_dict['messages_by_character'] else {}
                    messages_by_char_dict = {}
                    for char_id, msg_list in loaded_msg_by_char.items():
                        char_messages = []
                        for msg_dict in msg_list:
                            ts_str = msg_dict.get('timestamp')
                            timestamp = None
                            if ts_str:
                                try:
                                    if 'Z' in ts_str:
                                        timestamp = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                                    else:
                                        timestamp = datetime.fromisoformat(ts_str)
                                except ValueError:
                                    timestamp = None
                            
                            # Извлекаем metadata из msg_dict (все поля кроме role, content, timestamp)
                            metadata = {k: v for k, v in msg_dict.items() if k not in ['role', 'content', 'timestamp']}
                            
                            char_messages.append(ChatMessage(
                                role=msg_dict['role'], 
                                content=msg_dict['content'], 
                                timestamp=timestamp,
                                metadata=metadata
                            ))
                        messages_by_char_dict[char_id] = char_messages
                    chat_history_data['messages_by_character'] = messages_by_char_dict
                except (json.JSONDecodeError, KeyError) as e:
                    chat_history_data['messages_by_character'] = {}
            else:
                chat_history_data['messages_by_character'] = {}
            
            # Создаём ChatHistory
            chat_history = ChatHistory(**chat_history_data)
            
            # 🔑 ВАЖНО: Загружаем и устанавливаем current_role_id если есть активный персонаж
            if chat_history.active_character:
                character_id = chat_history.active_character.get('id')
                if character_id:
                    try:
                        # Получаем роль пользователя для этого персонажа
                        role_id = await get_user_role_for_character(chat_id, character_id)
                        if role_id:
                            chat_history.current_role_id = role_id
                            print(f"🔑 [DB_LOAD] Загружена роль '{role_id}' для персонажа '{character_id}'")
                        else:
                            print(f"🔑 [DB_LOAD] Роль не установлена для персонажа '{character_id}'")
                    except Exception as e:
                        print(f"❌ [DB_LOAD] Ошибка загрузки роли: {e}")
                        logger.error(f"❌ [DB_LOAD] Ошибка загрузки роли: {e}")
            
            # Если есть активный персонаж и сцена, проверяем persistence
            if (chat_history.active_character and 
                hasattr(chat_history, 'active_scene_id') and 
                chat_history.active_scene_id):
                
                character_id = chat_history.active_character.get('id')
                scene_id = chat_history.active_scene_id
                
                if character_id and scene_id:
                    try:
                        from lewdness_system.lewdness_persistence import lewdness_persistence
                        
                        # Получаем базовый lewdness для сцены
                        base_lewdness = 0
                        scene_variants = chat_history.active_character.get('scene_variants', {})
                        if scene_id in scene_variants:
                            variant = scene_variants[scene_id]
                            base_lewdness = variant.get('personality_override', {}).get('lewdness_base_level', 0)
                        
                        # Загружаем сохраненный lewdness из persistence
                        saved_lewdness = lewdness_persistence.load_lewdness_from_memory(
                            chat_history, character_id, scene_id, base_lewdness
                        )
                        
                        # Если сохраненный lewdness отличается от БД, обновляем
                        if saved_lewdness != chat_history.lewdness_level:
                            chat_history.lewdness_level = saved_lewdness
                            logger.info(f"📥 [DB_LOAD] Обновлен lewdness из persistence: {saved_lewdness} для {character_id}_{scene_id}")
                            
                    except Exception as e:
                        logger.error(f"❌ [DB_LOAD] Ошибка загрузки lewdness из persistence: {e}")
            
            return chat_history
        else:
            # Создаем новую историю, если не найдена
            return await reset_chat_history(chat_id, characters)

async def save_chat_history(chat_history: ChatHistory):
    """Сохраняет или обновляет историю чата в БД."""
    
    # Кастомный кодировщик для обработки datetime
    class DateTimeEncoder(json.JSONEncoder):
        def default(self, obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            return json.JSONEncoder.default(self, obj)

    async with get_db_connection() as conn:
        # Принудительная проверка и создание user_set_lewdness если его нет
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if not is_postgresql:
            try:
                ch_columns = await execute_query(conn, "PRAGMA table_info(chat_histories)", fetch_type="all")
                ch_column_names = [col[1] for col in ch_columns]
                
                if 'user_set_lewdness' not in ch_column_names:
                    await execute_query(conn, 'ALTER TABLE chat_histories ADD COLUMN user_set_lewdness INTEGER DEFAULT 0')
                    await conn.commit()
                    logger.info("🔧 Добавлен столбец user_set_lewdness в SQLite")
            except Exception as e:
                logger.warning(f"Ошибка при добавлении user_set_lewdness: {e}")
        
        # Сериализуем messages_by_character
        # ВАЖНО: Используем msg.to_dict() вместо msg.__dict__ для корректного включения metadata
        messages_by_char_serialized = {}
        for char_id, msg_list in chat_history.messages_by_character.items():
            messages_by_char_serialized[char_id] = [msg.to_dict() for msg in msg_list]
        
        # 🔧 ИСПРАВЛЕНИЕ: НЕ синхронизируем lewdness при сохранении!
        # Lewdness должен обновляться ТОЛЬКО в _update_lewdness_level в ai_service.py
        # Здесь просто сохраняем то что уже есть в memory_states
        # Это предотвращает утечку глобального lewdness между персонажами
        if (chat_history.active_character and 
            hasattr(chat_history, 'active_scene_id') and 
            chat_history.active_scene_id):
            
            character_id = chat_history.active_character.get('id')
            scene_id = chat_history.active_scene_id
            
            if character_id and scene_id:
                # Просто логируем, НЕ перезаписываем
                try:
                    from lewdness_system.lewdness_persistence import lewdness_persistence
                    current_lewdness = lewdness_persistence.load_lewdness_from_memory(
                        chat_history, character_id, scene_id, 0
                    )
                    logger.info(f"📊 [DB_SAVE] Текущий lewdness в memory_states для {character_id}_{scene_id}: {current_lewdness}")
                except Exception as e:
                    logger.error(f"❌ [DB_SAVE] Ошибка чтения lewdness: {e}")
        
        # Подготавливаем memory_state с включением lewdness_history
        memory_states_to_save = chat_history.memory_states.copy() if chat_history.memory_states else {}
        
        # Добавляем lewdness_history в memory_state для сохранения
        if hasattr(chat_history, 'lewdness_history') and chat_history.lewdness_history:
            memory_states_to_save['lewdness_history'] = chat_history.lewdness_history
            print(f"💾 [DB_SAVE] Сохраняю lewdness_history с {len(chat_history.lewdness_history)} записями", flush=True)
        
        data = {
            "chat_id": chat_history.chat_id,
            "messages": json.dumps([msg.to_dict() for msg in chat_history.messages], cls=DateTimeEncoder),
            "style": chat_history.style,
            "last_user_message": chat_history.last_user_message,
            "last_bot_message_id": chat_history.last_bot_message_id,
            "active_character": json.dumps(chat_history.active_character) if chat_history.active_character else None,
            "lewdness_level": chat_history.lewdness_level,
            "user_set_lewdness": int(getattr(chat_history, 'user_set_lewdness', False)),
            "user_style_override": chat_history.user_style_override,
            "pending_scene_id": chat_history.pending_scene_id,
            "active_scene_id": chat_history.active_scene_id,
            "image_generation_counter": chat_history.image_generation_counter,
            "character_dynamic_history": chat_history.character_dynamic_history,
            "history_generation_status": chat_history.history_generation_status,
            "trust_level": chat_history.trust_level,
            "pending_image_prompt": chat_history.pending_image_prompt,
            "pending_quick_replies": json.dumps(chat_history.pending_quick_replies) if chat_history.pending_quick_replies else None,
            "active_game_mode_id": chat_history.active_game_mode_id,
            "riddle_index": chat_history.riddle_index,
            "user_name": chat_history.user_name,
            "memory_state": json.dumps(memory_states_to_save, cls=DateTimeEncoder) if memory_states_to_save else None,
            "bot_data": json.dumps(chat_history.bot_data) if chat_history.bot_data else None,
            "messages_by_character": json.dumps(messages_by_char_serialized, cls=DateTimeEncoder) if messages_by_char_serialized else None
        }
        
        # Для обратной совместимости добавляем пустые значения для старых колонок
        data['short_term_memory'] = json.dumps([])
        data['message_counter_for_memory'] = 0
        
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        if is_postgresql:
            # PostgreSQL использует ON CONFLICT
            await execute_query(conn, '''
            INSERT INTO chat_histories
            (chat_id, messages, style, last_user_message, last_bot_message_id, active_character, short_term_memory, message_counter_for_memory, lewdness_level, user_set_lewdness, user_style_override, pending_scene_id, active_scene_id, image_generation_counter, character_dynamic_history, history_generation_status, trust_level, pending_image_prompt, pending_quick_replies, active_game_mode_id, riddle_index, user_name, memory_state, bot_data, messages_by_character)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (chat_id) DO UPDATE SET
            messages = EXCLUDED.messages, style = EXCLUDED.style, last_user_message = EXCLUDED.last_user_message,
            last_bot_message_id = EXCLUDED.last_bot_message_id, active_character = EXCLUDED.active_character,
            short_term_memory = EXCLUDED.short_term_memory, message_counter_for_memory = EXCLUDED.message_counter_for_memory,
            lewdness_level = EXCLUDED.lewdness_level, user_set_lewdness = EXCLUDED.user_set_lewdness, user_style_override = EXCLUDED.user_style_override,
            pending_scene_id = EXCLUDED.pending_scene_id, active_scene_id = EXCLUDED.active_scene_id,
            image_generation_counter = EXCLUDED.image_generation_counter, character_dynamic_history = EXCLUDED.character_dynamic_history,
            history_generation_status = EXCLUDED.history_generation_status, trust_level = EXCLUDED.trust_level,
            pending_image_prompt = EXCLUDED.pending_image_prompt, pending_quick_replies = EXCLUDED.pending_quick_replies, active_game_mode_id = EXCLUDED.active_game_mode_id,
            riddle_index = EXCLUDED.riddle_index, user_name = EXCLUDED.user_name, memory_state = EXCLUDED.memory_state,
            bot_data = EXCLUDED.bot_data, messages_by_character = EXCLUDED.messages_by_character
            ''', (
                data['chat_id'], data['messages'], data['style'], data['last_user_message'], 
                data['last_bot_message_id'], data['active_character'], data['short_term_memory'], 
                data['message_counter_for_memory'], data['lewdness_level'], data['user_set_lewdness'], data['user_style_override'],
                data['pending_scene_id'], data['active_scene_id'], data['image_generation_counter'],
                data['character_dynamic_history'], data['history_generation_status'], data['trust_level'],
                data['pending_image_prompt'], data['pending_quick_replies'], data['active_game_mode_id'], data['riddle_index'],
                data['user_name'], data['memory_state'], data['bot_data'], data['messages_by_character']
            ))
        else:
            # SQLite использует REPLACE
            await execute_query(conn, '''
            INSERT OR REPLACE INTO chat_histories
            (chat_id, messages, style, last_user_message, last_bot_message_id, active_character, short_term_memory, message_counter_for_memory, lewdness_level, user_set_lewdness, user_style_override, pending_scene_id, active_scene_id, image_generation_counter, character_dynamic_history, history_generation_status, trust_level, pending_image_prompt, pending_quick_replies, active_game_mode_id, riddle_index, user_name, memory_state, bot_data, messages_by_character)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['chat_id'], data['messages'], data['style'], data['last_user_message'], 
                data['last_bot_message_id'], data['active_character'], data['short_term_memory'], 
                data['message_counter_for_memory'], data['lewdness_level'], data['user_set_lewdness'], data['user_style_override'],
                data['pending_scene_id'], data['active_scene_id'], data['image_generation_counter'],
                data['character_dynamic_history'], data['history_generation_status'], data['trust_level'],
                data['pending_image_prompt'], data['pending_quick_replies'], data['active_game_mode_id'], data['riddle_index'],
                data['user_name'], data['memory_state'], data['bot_data'], data['messages_by_character']
            ))
        
        await conn.commit()

async def clear_chat_history(chat_id: int):
    """Очищает историю чата для пользователя."""
    async with get_db_connection() as conn:
        await execute_query(conn, 'DELETE FROM chat_histories WHERE chat_id = ?', (chat_id,))
        await conn.commit()
        logger.info(f"История чата для {chat_id} очищена.")

async def reset_chat_history(chat_id: int, characters: list) -> ChatHistory:
    """Сбрасывает историю чата и создает новую без активного персонажа."""
    await clear_chat_history(chat_id)
    
    # Создаем новую историю БЕЗ активного персонажа
    # ✅ КРИТИЧЕСКОЕ ИСПРАВЛЕНИЕ: НЕ сбрасываем lewdness при reset!
    new_history = ChatHistory(
        chat_id=chat_id, 
        messages=[], 
        style=DEFAULT_STYLE, 
        active_character=None,
        # lewdness_level НЕ устанавливаем - пусть остается дефолтным из модели (0)
        # При выборе персонажа lewdness загрузится из lewdness_persistence
        image_generation_counter=0,
        trust_level=0,
        character_dynamic_history=None,
        history_generation_status=None,
        user_name=None
    )
    
    await save_chat_history(new_history)
    logger.info(f"Создана новая история чата для {chat_id} без активного персонажа.")
    return new_history

# --- Admin functions for web viewer ---

async def get_all_chats_summary() -> List[Dict[str, Any]]:
    """Get summary of all chats: chat_id, last_message_timestamp, active_character_name"""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        rows = await execute_query(conn, 'SELECT chat_id, messages, active_character FROM chat_histories ORDER BY chat_id', fetch_type="all")
        
        summaries = []
        for row in rows:
            if is_postgresql:
                # PostgreSQL возвращает tuple, конвертируем в dict по колонкам
                columns = ['chat_id', 'messages', 'active_character']
                row_dict = dict(zip(columns, row))
            else:
                row_dict = dict(row)
                
            chat_id = row_dict['chat_id']
            messages_json = row_dict['messages']
            active_char_json = row_dict['active_character']
            
            # Get last timestamp and character name
            messages = json.loads(messages_json) if messages_json else []
            last_timestamp = None
            if messages:
                last_msg = messages[-1]
                if 'timestamp' in last_msg and last_msg['timestamp']:
                    from datetime import datetime
                    try:
                        # Handle isoformat
                        if 'Z' in last_msg['timestamp']:
                            last_timestamp = datetime.fromisoformat(last_msg['timestamp'].replace('Z', '+00:00'))
                        else:
                            last_timestamp = datetime.fromisoformat(last_msg['timestamp'])
                    except ValueError:
                        last_timestamp = None
            
            char_name = None
            if active_char_json:
                try:
                    active_char = json.loads(active_char_json)
                    char_name = active_char.get('name', 'Unknown')
                except json.JSONDecodeError:
                    char_name = 'Unknown'
            
            summaries.append({
                'chat_id': chat_id,
                'last_timestamp': last_timestamp.isoformat() if last_timestamp else None,
                'active_character': char_name,
                'message_count': len(messages)
            })
        return summaries


# --- Функции для работы с системой сложности ---

async def get_user_difficulty(user_id: int, character_id: str) -> str:
    """Получает уровень сложности для пользователя и персонажа."""
    print(f"🔍 [DIFFICULTY_DEBUG] get_user_difficulty вызван: user_id={user_id}, character_id='{character_id}'", flush=True)
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"

    async with get_db_connection() as conn:
        row = await execute_query(
            conn,
            'SELECT difficulty_level FROM user_character_difficulty WHERE user_id = ? AND character_id = ?',
            (user_id, character_id),
            "one"
        )

        print(f"🔍 [DIFFICULTY_DEBUG] Результат запроса: {row}", flush=True)
        
        if row:
            result = row[0] if is_postgresql else row['difficulty_level']
            print(f"✅ [DIFFICULTY_DEBUG] Найдена запись, возвращаю: {result}", flush=True)
            return result
        else:
            # Возвращаем дефолтный уровень
            print(f"⚠️ [DIFFICULTY_DEBUG] Запись НЕ найдена, возвращаю: normal", flush=True)
            return 'normal'

async def set_user_difficulty(user_id: int, character_id: str, difficulty_level: str) -> bool:
    """Устанавливает уровень сложности для пользователя и персонажа."""
    # Валидация уровня сложности
    valid_levels = ['easy', 'normal', 'hard']
    if difficulty_level not in valid_levels:
        logger.error(f"Недопустимый уровень сложности: {difficulty_level}")
        return False
    
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    async with get_db_connection() as conn:
        if is_postgresql:
            # PostgreSQL использует ON CONFLICT
            await execute_query(conn, '''
                INSERT INTO user_character_difficulty (user_id, character_id, difficulty_level, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (user_id, character_id) DO UPDATE SET
                difficulty_level = EXCLUDED.difficulty_level,
                updated_at = EXCLUDED.updated_at
            ''', (user_id, character_id, difficulty_level, now, now))
        else:
            # SQLite использует REPLACE
            await execute_query(conn, '''
                INSERT OR REPLACE INTO user_character_difficulty (user_id, character_id, difficulty_level, updated_at)
                VALUES (?, ?, ?, ?)
            ''', (user_id, character_id, difficulty_level, now))
        
        await conn.commit()
        logger.info(f"Уровень сложности для пользователя {user_id}, персонажа {character_id} установлен на {difficulty_level}")
        return True

async def get_user_difficulties(user_id: int) -> Dict[str, str]:
    """Получает все настройки сложности для пользователя."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        rows = await execute_query(
            conn,
            'SELECT character_id, difficulty_level FROM user_character_difficulty WHERE user_id = ?',
            (user_id,),
            "all"
        )
        
        result = {}
        if rows:
            for row in rows:
                if is_postgresql:
                    character_id = row[0]
                    difficulty_level = row[1]
                else:
                    character_id = row['character_id']
                    difficulty_level = row['difficulty_level']
                result[character_id] = difficulty_level
        
        return result

async def get_character_stats(user_id: int, character_id: str) -> Dict[str, Any]:
    """Получает статистику по персонажу для пользователя."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        # Получаем историю чата
        chat_row = await execute_query(
            conn,
            'SELECT lewdness_level, active_scene_id, messages FROM chat_histories WHERE chat_id = ?',
            (user_id,),
            "one"
        )
        
        if not chat_row:
            return {
                'difficulty': 'normal',
                'lewdness': 0,
                'current_scene': None,
                'message_count': 0,
                'unlocked_scenes': []
            }
        
        if is_postgresql:
            lewdness_level = int(chat_row[0]) if chat_row[0] else 0
            active_scene_id = chat_row[1]
            messages_json = chat_row[2]
        else:
            lewdness_level = chat_row['lewdness_level'] if chat_row['lewdness_level'] else 0
            active_scene_id = chat_row['active_scene_id']
            messages_json = chat_row['messages']
        
        # Подсчитываем сообщения
        messages = json.loads(messages_json) if messages_json else []
        message_count = len(messages)
        
        # Получаем сложность
        difficulty = await get_user_difficulty(user_id, character_id)
        
        # Получаем максимальный порог отношений для определения разблокированных сцен
        progress_row = await execute_query(
            conn,
            'SELECT max_threshold_reached FROM relationship_progress WHERE user_id = ? AND character_id = ?',
            (user_id, character_id),
            "one"
        )
        
        max_threshold = 0
        if progress_row:
            max_threshold = int(progress_row[0]) if is_postgresql else progress_row['max_threshold_reached']
        
        return {
            'difficulty': difficulty,
            'lewdness': lewdness_level,
            'current_scene': active_scene_id,
            'message_count': message_count,
            'max_threshold': max_threshold
        }


# --- Функции для работы с психологическими профилями ---

async def get_psychological_profile(user_id: int, character_id: str) -> Dict[str, Any]:
    """Получает психологический профиль пользователя для персонажа."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        row = await execute_query(
            conn,
            'SELECT archetype_id, empathy, critical_thinking, manipulativeness, vulnerability FROM psychological_profiles WHERE user_id = ? AND character_id = ?',
            (user_id, character_id),
            "one"
        )
        
        if row:
            if is_postgresql:
                return {
                    'archetype_id': row[0],
                    'empathy': int(row[1]) if row[1] is not None else 50,
                    'critical_thinking': int(row[2]) if row[2] is not None else 50,
                    'manipulativeness': int(row[3]) if row[3] is not None else 50,
                    'vulnerability': int(row[4]) if row[4] is not None else 50
                }
            else:
                return {
                    'archetype_id': row['archetype_id'],
                    'empathy': row['empathy'] if row['empathy'] is not None else 50,
                    'critical_thinking': row['critical_thinking'] if row['critical_thinking'] is not None else 50,
                    'manipulativeness': row['manipulativeness'] if row['manipulativeness'] is not None else 50,
                    'vulnerability': row['vulnerability'] if row['vulnerability'] is not None else 50
                }
        else:
            # Возвращаем дефолтные значения
            return {
                'archetype_id': None,
                'empathy': 50,
                'critical_thinking': 50,
                'manipulativeness': 50,
                'vulnerability': 50
            }

async def save_psychological_profile(user_id: int, character_id: str, archetype_id: Optional[str] = None, 
                                    empathy: int = 50, critical_thinking: int = 50, 
                                    manipulativeness: int = 50, vulnerability: int = 50) -> bool:
    """Сохраняет психологический профиль пользователя для персонажа."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    async with get_db_connection() as conn:
        if is_postgresql:
            # PostgreSQL использует ON CONFLICT
            await execute_query(conn, '''
                INSERT INTO psychological_profiles (user_id, character_id, archetype_id, empathy, critical_thinking, manipulativeness, vulnerability, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (user_id, character_id) DO UPDATE SET
                archetype_id = EXCLUDED.archetype_id,
                empathy = EXCLUDED.empathy,
                critical_thinking = EXCLUDED.critical_thinking,
                manipulativeness = EXCLUDED.manipulativeness,
                vulnerability = EXCLUDED.vulnerability,
                updated_at = EXCLUDED.updated_at
            ''', (user_id, character_id, archetype_id, empathy, critical_thinking, manipulativeness, vulnerability, now, now))
        else:
            # SQLite использует REPLACE
            await execute_query(conn, '''
                INSERT OR REPLACE INTO psychological_profiles (user_id, character_id, archetype_id, empathy, critical_thinking, manipulativeness, vulnerability, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, character_id, archetype_id, empathy, critical_thinking, manipulativeness, vulnerability, now))
        
        await conn.commit()
        logger.info(f"Психологический профиль для пользователя {user_id}, персонажа {character_id} сохранен")
        return True

async def update_psychological_trait(user_id: int, character_id: str, trait_name: str, value: int) -> bool:
    """Обновляет конкретную черту психологического профиля."""
    valid_traits = ['empathy', 'critical_thinking', 'manipulativeness', 'vulnerability']
    if trait_name not in valid_traits:
        logger.error(f"Недопустимая черта: {trait_name}")
        return False
    
    # Валидация значения (0-100)
    if not 0 <= value <= 100:
        logger.error(f"Значение должно быть от 0 до 100: {value}")
        return False
    
    now = datetime.now()
    
    async with get_db_connection() as conn:
        # Проверяем существует ли профиль
        existing = await execute_query(
            conn,
            'SELECT user_id FROM psychological_profiles WHERE user_id = ? AND character_id = ?',
            (user_id, character_id),
            "one"
        )
        
        if not existing:
            # Создаем профиль с дефолтными значениями
            await save_psychological_profile(user_id, character_id)
        
        # Обновляем конкретную черту
        query = f'UPDATE psychological_profiles SET {trait_name} = ?, updated_at = ? WHERE user_id = ? AND character_id = ?'
        await execute_query(conn, query, (value, now, user_id, character_id))
        await conn.commit()
        
        logger.info(f"Обновлена черта {trait_name}={value} для пользователя {user_id}, персонажа {character_id}")
        return True


# --- Функции для работы с ролями пользователей в мирах ---

async def set_user_world_role(user_id: int, world_id: str, role_id: str) -> bool:
    """Устанавливает роль пользователя для мира."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    async with get_db_connection() as conn:
        if is_postgresql:
            # PostgreSQL использует ON CONFLICT
            await execute_query(conn, '''
                INSERT INTO user_world_roles (user_id, world_id, role_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (user_id, world_id) DO UPDATE SET
                role_id = EXCLUDED.role_id,
                updated_at = EXCLUDED.updated_at
            ''', (user_id, world_id, role_id, now, now))
        else:
            # SQLite использует REPLACE
            await execute_query(conn, '''
                INSERT OR REPLACE INTO user_world_roles (user_id, world_id, role_id, updated_at)
                VALUES (?, ?, ?, ?)
            ''', (user_id, world_id, role_id, now))
        
        await conn.commit()
        logger.info(f"Роль {role_id} установлена для пользователя {user_id} в мире {world_id}")
        return True

async def get_user_world_role(user_id: int, world_id: str) -> Optional[str]:
    """Получает роль пользователя для мира."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        row = await execute_query(
            conn,
            'SELECT role_id FROM user_world_roles WHERE user_id = ? AND world_id = ?',
            (user_id, world_id),
            "one"
        )
        
        if row:
            return row[0] if is_postgresql else row['role_id']
        else:
            return None

async def get_user_role_for_character(user_id: int, character_id: str) -> Optional[str]:
    """
    Получает роль пользователя для персонажа.
    Определяет мир персонажа и возвращает роль пользователя в этом мире.
    Если роль не установлена, возвращает default_role из мира.
    """
    from data_loader import load_characters, load_worlds
    
    # Получаем персонажа чтобы узнать его world_id
    characters = load_characters()
    character = next((c for c in characters if c.get('id') == character_id), None)
    
    if not character:
        logger.warning(f"Персонаж {character_id} не найден")
        return None
    
    world_id = character.get('world_id')
    if not world_id:
        logger.warning(f"У персонажа {character_id} нет world_id")
        return None
    
    # Получаем роль пользователя для этого мира
    user_role = await get_user_world_role(user_id, world_id)
    
    # Если роли нет, берём default_role из мира
    if not user_role:
        worlds = load_worlds()
        world = next((w for w in worlds if w.get('id') == world_id), None)
        if world:
            user_role = world.get('default_role')
            logger.info(f"Использована default роль {user_role} для мира {world_id}")
    
    return user_role


# --- Функции для работы с историей подарков ---

async def save_gift_to_history(
    user_id: int,
    character_id: str,
    gift_id: str,
    gift_name: str,
    crystal_price: int,
    lewdness_boost: int,
    context_key: str = None
) -> bool:
    """
    Сохраняет подарок в историю с поддержкой context_key для ролей.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        gift_id: ID подарка
        gift_name: Название подарка
        crystal_price: Цена в кристаллах
        lewdness_boost: Буст пошлости
        context_key: Контекстный ключ (role_character), если None - используется character_id
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    # Если context_key не передан, используем character_id
    if context_key is None:
        context_key = character_id
    
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            INSERT INTO gift_history (user_id, character_id, context_key, gift_id, gift_name, crystal_price, lewdness_boost, purchased_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, character_id, context_key, gift_id, gift_name, crystal_price, lewdness_boost, now))
        
        await conn.commit()
        print(f"💝 [GIFT] Подарок '{gift_name}' сохранен для user={user_id}, context_key='{context_key}'")
        return True

async def get_gift_history(user_id: int, character_id: str, context_key: str = None) -> List[Dict[str, Any]]:
    """
    Получает историю подарков пользователя для персонажа с поддержкой context_key.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        context_key: Контекстный ключ (role_character), если None - используется character_id
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    # Если context_key не передан, используем character_id
    if context_key is None:
        context_key = character_id
    
    async with get_db_connection() as conn:
        rows = await execute_query(
            conn,
            'SELECT id, user_id, character_id, context_key, gift_id, gift_name, crystal_price, lewdness_boost, purchased_at FROM gift_history WHERE user_id = ? AND context_key = ? ORDER BY purchased_at DESC',
            (user_id, context_key),
            "all"
        )
        
        result = []
        if rows:
            for row in rows:
                if is_postgresql:
                    gift_dict = {
                        'id': int(row[0]),
                        'user_id': int(row[1]),
                        'character_id': row[2],
                        'context_key': row[3],
                        'gift_id': row[4],
                        'gift_name': row[5],
                        'crystal_price': int(row[6]),
                        'lewdness_boost': int(row[7]),
                        'purchased_at': row[8].isoformat() if row[8] else None
                    }
                else:
                    gift_dict = {
                        'id': row['id'],
                        'user_id': row['user_id'],
                        'character_id': row['character_id'],
                        'context_key': row['context_key'],
                        'gift_id': row['gift_id'],
                        'gift_name': row['gift_name'],
                        'crystal_price': row['crystal_price'],
                        'lewdness_boost': row['lewdness_boost'],
                        'purchased_at': row['purchased_at']
                    }
                result.append(gift_dict)
        
        print(f"🎁 [GIFT] Загружено {len(result)} подарков для context_key='{context_key}'")
        return result

async def get_all_user_gifts(user_id: int) -> Dict[str, List[Dict[str, Any]]]:
    """Получает всю историю подарков пользователя, сгруппированную по персонажам."""
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        rows = await execute_query(
            conn,
            'SELECT id, user_id, character_id, gift_id, gift_name, crystal_price, lewdness_boost, purchased_at FROM gift_history WHERE user_id = ? ORDER BY character_id, purchased_at DESC',
            (user_id,),
            "all"
        )
        
        result = {}
        if rows:
            for row in rows:
                if is_postgresql:
                    character_id = row[2]
                    gift_dict = {
                        'id': int(row[0]),
                        'user_id': int(row[1]),
                        'character_id': row[2],
                        'gift_id': row[3],
                        'gift_name': row[4],
                        'crystal_price': int(row[5]),
                        'lewdness_boost': int(row[6]),
                        'purchased_at': row[7].isoformat() if row[7] else None
                    }
                else:
                    character_id = row['character_id']
                    gift_dict = {
                        'id': row['id'],
                        'user_id': row['user_id'],
                        'character_id': row['character_id'],
                        'gift_id': row['gift_id'],
                        'gift_name': row['gift_name'],
                        'crystal_price': row['crystal_price'],
                        'lewdness_boost': row['lewdness_boost'],
                        'purchased_at': row['purchased_at']
                    }
                
                if character_id not in result:
                    result[character_id] = []
                result[character_id].append(gift_dict)
        
        return result


# --- Функции для работы с событиями ---

async def save_event_to_db(
    event_id: str,
    user_id: int,
    character_id: str,
    role_id: Optional[str],
    scene_id: Optional[str],
    category_id: Optional[str],
    category_name: Optional[str],
    category_emoji: Optional[str],
    event_marker: str,
    event_title: str,
    event_description: str,
    lewdness_level: int
) -> bool:
    """
    Сохраняет событие в базу данных с поддержкой ролей.
    
    Args:
        event_id: Уникальный ID события
        user_id: ID пользователя
        character_id: ID персонажа
        role_id: ID роли пользователя (опционально)
        scene_id: ID сцены (опционально)
        category_id: ID категории события
        category_name: Название категории
        category_emoji: Эмодзи категории
        event_marker: Маркер события
        event_title: Название события
        event_description: Описание события
        lewdness_level: Уровень lewdness на момент события
        
    Returns:
        bool: True если сохранено успешно
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            INSERT INTO events (
                id, user_id, character_id, role_id, scene_id,
                category_id, category_name, category_emoji,
                event_marker, event_title, event_description,
                lewdness_level, created_at, is_read, mentioned_in_chat
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            event_id, user_id, character_id, role_id, scene_id,
            category_id, category_name, category_emoji,
            event_marker, event_title, event_description,
            lewdness_level, now, False, False
        ))
        
        await conn.commit()
        logger.info(f"✅ Событие {event_id} сохранено в БД для user={user_id}, char={character_id}, role={role_id}")
        return True

async def get_events_from_db(
    user_id: int,
    character_id: Optional[str] = None,
    role_id: Optional[str] = None,
    scene_id: Optional[str] = None,
    limit: int = 10
) -> List[Dict[str, Any]]:
    """
    Загружает события из БД с фильтрацией.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа для фильтрации (опционально)
        role_id: ID роли для фильтрации (опционально)
        scene_id: ID сцены для фильтрации (опционально)
        limit: Максимальное количество событий
        
    Returns:
        List: Список событий
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    # Строим запрос с фильтрами
    query = 'SELECT * FROM events WHERE user_id = ?'
    params = [user_id]
    
    if character_id:
        query += ' AND character_id = ?'
        params.append(character_id)
    
    if role_id:
        query += ' AND role_id = ?'
        params.append(role_id)
    
    if scene_id:
        query += ' AND scene_id = ?'
        params.append(scene_id)
    
    query += ' ORDER BY created_at DESC LIMIT ?'
    params.append(limit)
    
    async with get_db_connection() as conn:
        rows = await execute_query(conn, query, tuple(params), "all")
        
        events = []
        if rows:
            for row in rows:
                if is_postgresql:
                    # PostgreSQL возвращает tuple
                    event_dict = {
                        'id': row[0],
                        'user_id': int(row[1]),
                        'character_id': row[2],
                        'role_id': row[3],
                        'scene_id': row[4],
                        'category_id': row[5],
                        'category_name': row[6],
                        'category_emoji': row[7],
                        'event_marker': row[8],
                        'event_title': row[9],
                        'event_description': row[10],
                        'lewdness_level': int(row[11]),
                        'created_at': row[12].isoformat() if row[12] else None,
                        'is_read': bool(row[13]),
                        'mentioned_in_chat': bool(row[14]),
                        'mentioned_at': row[15].isoformat() if row[15] else None
                    }
                else:
                    # SQLite возвращает Row
                    event_dict = {
                        'id': row['id'],
                        'user_id': row['user_id'],
                        'character_id': row['character_id'],
                        'role_id': row['role_id'],
                        'scene_id': row['scene_id'],
                        'category_id': row['category_id'],
                        'category_name': row['category_name'],
                        'category_emoji': row['category_emoji'],
                        'event_marker': row['event_marker'],
                        'event_title': row['event_title'],
                        'event_description': row['event_description'],
                        'lewdness_level': row['lewdness_level'],
                        'created_at': row['created_at'],
                        'is_read': bool(row['is_read']),
                        'mentioned_in_chat': bool(row['mentioned_in_chat']),
                        'mentioned_at': row['mentioned_at']
                    }
                events.append(event_dict)
        
        logger.info(f"📥 Загружено {len(events)} событий из БД для user={user_id}")
        return events

async def mark_event_read_in_db(event_id: str) -> bool:
    """Отмечает событие как прочитанное в БД."""
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            UPDATE events SET is_read = ? WHERE id = ?
        ''', (True, event_id))
        await conn.commit()
        logger.info(f"📖 Событие {event_id} отмечено как прочитанное в БД")
        return True

async def mark_event_mentioned_in_db(event_id: str) -> bool:
    """Отмечает событие как упомянутое в чате в БД."""
    now = datetime.now()
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            UPDATE events SET mentioned_in_chat = ?, mentioned_at = ? WHERE id = ?
        ''', (True, now, event_id))
        await conn.commit()
        logger.info(f"✅ Событие {event_id} отмечено как упомянутое в БД")
        return True

async def delete_user_events(user_id: int, character_id: Optional[str] = None) -> bool:
    """
    Удаляет события пользователя из БД.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа (если указан, удаляются только события этого персонажа)
        
    Returns:
        bool: True если удалено успешно
    """
    async with get_db_connection() as conn:
        if character_id:
            await execute_query(conn, '''
                DELETE FROM events WHERE user_id = ? AND character_id = ?
            ''', (user_id, character_id))
            logger.info(f"🗑️ Удалены события для user={user_id}, char={character_id}")
        else:
            await execute_query(conn, '''
                DELETE FROM events WHERE user_id = ?
            ''', (user_id,))
            logger.info(f"🗑️ Удалены все события для user={user_id}")
        
        await conn.commit()
        return True

async def delete_character_events(user_id: int, character_id: str, role_id: Optional[str] = None) -> int:
    """
    Удаляет события для конкретного персонажа и роли пользователя.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        role_id: ID роли (опционально, если None - удаляются события ВСЕ роли для этого персонажа)
        
    Returns:
        int: Количество удаленных записей
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async with get_db_connection() as conn:
        if role_id:
            # Удаляем только для конкретной роли
            # Также удаляем события без роли (NULL) для обратной совместимости
            await execute_query(conn, '''
                DELETE FROM events 
                WHERE user_id = ? AND character_id = ? AND (role_id = ? OR role_id IS NULL)
            ''', (user_id, character_id, role_id))
            logger.info(f"🗑️ Удалены события для user={user_id}, char={character_id}, role={role_id}")
        else:
            # Удаляем для всех ролей этого персонажа
            await execute_query(conn, '''
                DELETE FROM events 
                WHERE user_id = ? AND character_id = ?
            ''', (user_id, character_id))
            logger.info(f"🗑️ Удалены ВСЕ события для user={user_id}, char={character_id}")
        
        # Получаем количество удаленных записей
        if is_postgresql:
            # В PostgreSQL можно использовать RETURNING
            count_row = await execute_query(conn, '''
                SELECT COUNT(*) FROM events WHERE FALSE
            ''', fetch_type="one")
            deleted_count = 0  # Для PostgreSQL посчитаем по-другому
        else:
            # Для SQLite используем changes()
            deleted_count = conn.total_changes
        
        await conn.commit()
        
        # Для корректного подсчета читаем количество ДО и ПОСЛЕ
        # Возвращаем хотя бы 1 если была операция DELETE
        return deleted_count if deleted_count > 0 else 1


# --- Функции для работы с сгенерированными изображениями ---

async def save_generated_image(
    user_id: int,
    character_id: str,
    image_url: str,
    telegram_file_id: Optional[str] = None,
    scene_id: Optional[str] = None,
    lewdness_level: int = 0
) -> bool:
    """
    Сохраняет сгенерированное изображение в БД.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа
        image_url: URL изображения
        telegram_file_id: File ID в Telegram (опционально)
        scene_id: ID сцены (опционально)
        lewdness_level: Уровень откровенности
        
    Returns:
        bool: True если сохранено успешно
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    now = datetime.now()
    
    async with get_db_connection() as conn:
        await execute_query(conn, '''
            INSERT INTO generated_images (user_id, character_id, telegram_file_id, image_url, scene_id, lewdness_level, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, character_id, telegram_file_id, image_url, scene_id, lewdness_level, now))
        
        await conn.commit()
        logger.info(f"📸 Сохранено изображение для user={user_id}, char={character_id}, file_id={telegram_file_id}")
        return True

async def get_user_generated_images(
    user_id: int,
    character_id: Optional[str] = None,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """
    Получает историю сгенерированных изображений пользователя.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа для фильтрации (опционально)
        limit: Максимальное количество изображений
        
    Returns:
        List: Список изображений
    """
    is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    # Строим запрос с фильтром по персонажу если указан
    if character_id:
        query = 'SELECT * FROM generated_images WHERE user_id = ? AND character_id = ? ORDER BY created_at DESC LIMIT ?'
        params = (user_id, character_id, limit)
    else:
        query = 'SELECT * FROM generated_images WHERE user_id = ? ORDER BY created_at DESC LIMIT ?'
        params = (user_id, limit)
    
    async with get_db_connection() as conn:
        rows = await execute_query(conn, query, params, "all")
        
        images = []
        if rows:
            for row in rows:
                if is_postgresql:
                    # PostgreSQL возвращает tuple
                    image_dict = {
                        'id': int(row[0]),
                        'user_id': int(row[1]),
                        'character_id': row[2],
                        'telegram_file_id': row[3],
                        'image_url': row[4],
                        'scene_id': row[5],
                        'lewdness_level': int(row[6]),
                        'created_at': row[7].isoformat() if row[7] else None
                    }
                else:
                    # SQLite возвращает Row
                    image_dict = {
                        'id': row['id'],
                        'user_id': row['user_id'],
                        'character_id': row['character_id'],
                        'telegram_file_id': row['telegram_file_id'],
                        'image_url': row['image_url'],
                        'scene_id': row['scene_id'],
                        'lewdness_level': row['lewdness_level'],
                        'created_at': row['created_at']
                    }
                images.append(image_dict)
        
        logger.info(f"📥 Загружено {len(images)} изображений для user={user_id}")
        return images

async def delete_user_generated_images(user_id: int, character_id: Optional[str] = None) -> bool:
    """
    Удаляет сгенерированные изображения пользователя из БД.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа (если указан, удаляются только изображения этого персонажа)
        
    Returns:
        bool: True если удалено успешно
    """
    async with get_db_connection() as conn:
        if character_id:
            await execute_query(conn, '''
                DELETE FROM generated_images WHERE user_id = ? AND character_id = ?
            ''', (user_id, character_id))
            logger.info(f"🗑️ Удалены изображения для user={user_id}, char={character_id}")
        else:
            await execute_query(conn, '''
                DELETE FROM generated_images WHERE user_id = ?
            ''', (user_id,))
            logger.info(f"🗑️ Удалены все изображения для user={user_id}")
        
        await conn.commit()
        return True


if __name__ == '__main__':
    import asyncio
    # При запуске файла напрямую, инициализируем БД
    asyncio.run(initialize_database())
