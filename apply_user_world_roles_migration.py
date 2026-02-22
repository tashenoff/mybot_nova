"""
Скрипт для применения миграции user_world_roles на Heroku PostgreSQL.
Запуск: heroku run python mybot/apply_user_world_roles_migration.py -a lonelymoon
"""

import asyncio
import logging
from database import get_db_connection, execute_query

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def apply_migration():
    """Применяет миграцию для создания таблицы user_world_roles."""
    
    logger.info("🚀 Начало применения миграции user_world_roles...")
    
    try:
        async with get_db_connection() as conn:
            # Создаем таблицу user_world_roles
            logger.info("📝 Создание таблицы user_world_roles...")
            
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
            
            logger.info("📝 Создание индексов...")
            await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_user_world_roles_user_id 
                ON user_world_roles(user_id)
            ''')
            
            await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_user_world_roles_world_id 
                ON user_world_roles(world_id)
            ''')
            
            await conn.commit()
            logger.info("✅ Миграция успешно применена!")
            
            # Проверка созданной таблицы (для SQLite используем PRAGMA)
            try:
                result = await execute_query(conn, "PRAGMA table_info(user_world_roles)", fetch_type="all")
                
                logger.info("📊 Структура таблицы user_world_roles:")
                for row in result:
                    logger.info(f"  - {row[1]}: {row[2]}")  # name: type
            except Exception as e:
                logger.warning(f"⚠️ Не удалось получить структуру таблицы: {e}")
            
    except Exception as e:
        logger.error(f"❌ Ошибка при применении миграции: {e}")
        import traceback
        traceback.print_exc()
        raise

if __name__ == "__main__":
    asyncio.run(apply_migration())
