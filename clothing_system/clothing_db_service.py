"""
Сервис для работы с базой данных одежды
"""
import logging
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager
from datetime import datetime

# Импортируем функции работы с БД из основного модуля database.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE

logger = logging.getLogger(__name__)

class ClothingDatabaseService:
    """Сервис для работы с выборами одежды пользователей в БД"""
    
    async def initialize_clothing_tables(self):
        """Создает таблицы для выборов и покупок одежды пользователей"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                # Таблица для выборов одежды
                if is_postgresql:
                    await execute_query(conn, '''
                    CREATE TABLE IF NOT EXISTS user_clothing_selections (
                        id SERIAL PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        character_id TEXT NOT NULL,
                        clothing_id TEXT NOT NULL,
                        selected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, character_id)
                    )
                    ''')
                else:
                    await execute_query(conn, '''
                    CREATE TABLE IF NOT EXISTS user_clothing_selections (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        character_id TEXT NOT NULL,
                        clothing_id TEXT NOT NULL,
                        selected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, character_id)
                    )
                    ''')
                
                # НОВАЯ ТАБЛИЦА: Таблица для купленной одежды
                if is_postgresql:
                    await execute_query(conn, '''
                    CREATE TABLE IF NOT EXISTS user_purchased_clothing (
                        id SERIAL PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        character_id TEXT NOT NULL,
                        clothing_id TEXT NOT NULL,
                        purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        price_paid INTEGER DEFAULT 0,
                        UNIQUE(user_id, character_id, clothing_id)
                    )
                    ''')
                else:
                    await execute_query(conn, '''
                    CREATE TABLE IF NOT EXISTS user_purchased_clothing (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        character_id TEXT NOT NULL,
                        clothing_id TEXT NOT NULL,
                        purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        price_paid INTEGER DEFAULT 0,
                        UNIQUE(user_id, character_id, clothing_id)
                    )
                    ''')
                
                await conn.commit()
                logger.info("Таблицы user_clothing_selections и user_purchased_clothing успешно созданы")
        except Exception as e:
            logger.error(f"Ошибка при создании таблиц одежды: {e}")
    
    async def get_user_clothing_selection(self, user_id: int, character_id: str) -> Optional[str]:
        """Получает выбранную пользователем одежду для персонажа"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                row = await execute_query(conn, 
                    'SELECT clothing_id FROM user_clothing_selections WHERE user_id = ? AND character_id = ?', 
                    (user_id, character_id), "one")
                
                if row:
                    if is_postgresql:
                        return row[0]  # PostgreSQL возвращает tuple
                    else:
                        return row['clothing_id']  # SQLite возвращает dict
                return None
        except Exception as e:
            logger.error(f"Ошибка при получении выбора одежды для пользователя {user_id}, персонаж {character_id}: {e}")
            return None
    
    async def set_user_clothing_selection(self, user_id: int, character_id: str, clothing_id: str) -> bool:
        """Устанавливает выбор одежды пользователя для персонажа"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                now = datetime.now()
                
                if is_postgresql:
                    # PostgreSQL использует ON CONFLICT
                    await execute_query(conn, '''
                        INSERT INTO user_clothing_selections (user_id, character_id, clothing_id, selected_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT (user_id, character_id) DO UPDATE SET
                        clothing_id = EXCLUDED.clothing_id,
                        selected_at = EXCLUDED.selected_at
                    ''', (user_id, character_id, clothing_id, now))
                else:
                    # SQLite использует REPLACE
                    await execute_query(conn, '''
                        INSERT OR REPLACE INTO user_clothing_selections 
                        (user_id, character_id, clothing_id, selected_at)
                        VALUES (?, ?, ?, ?)
                    ''', (user_id, character_id, clothing_id, now))
                
                await conn.commit()
                logger.info(f"Сохранен выбор одежды для пользователя {user_id}, персонаж {character_id}, одежда {clothing_id}")
                
                # АВТОМАТИЧЕСКАЯ ОЧИСТКА КЭШЕЙ при изменении данных
                await self._clear_clothing_caches(user_id, character_id)
                
                return True
        except Exception as e:
            logger.error(f"Ошибка при сохранении выбора одежды для пользователя {user_id}, персонаж {character_id}: {e}")
            return False
    
    async def clear_user_clothing_selection(self, user_id: int, character_id: str) -> bool:
        """Очищает выбор одежды пользователя для персонажа"""
        try:
            async with get_db_connection() as conn:
                await execute_query(conn, 
                    'DELETE FROM user_clothing_selections WHERE user_id = ? AND character_id = ?',
                    (user_id, character_id))
                await conn.commit()
                logger.info(f"Очищен выбор одежды для пользователя {user_id}, персонаж {character_id}")
                
                # АВТОМАТИЧЕСКАЯ ОЧИСТКА КЭШЕЙ при изменении данных
                await self._clear_clothing_caches(user_id, character_id)
                
                return True
        except Exception as e:
            logger.error(f"Ошибка при очистке выбора одежды для пользователя {user_id}, персонаж {character_id}: {e}")
            return False
    
    async def get_all_user_clothing_selections(self, user_id: int) -> Dict[str, str]:
        """Получает все выборы одежды пользователя"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                rows = await execute_query(conn,
                    'SELECT character_id, clothing_id FROM user_clothing_selections WHERE user_id = ?',
                    (user_id,), "all")
                
                selections = {}
                for row in rows:
                    if is_postgresql:
                        character_id, clothing_id = row[0], row[1]  # PostgreSQL возвращает tuple
                    else:
                        character_id, clothing_id = row['character_id'], row['clothing_id']  # SQLite возвращает dict
                    selections[character_id] = clothing_id
                
                return selections
        except Exception as e:
            logger.error(f"Ошибка при получении всех выборов одежды для пользователя {user_id}: {e}")
            return {}
    
    async def add_purchased_clothing(self, user_id: int, character_id: str, clothing_id: str, price_paid: int) -> bool:
        """Добавляет купленную одежду в список покупок пользователя"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                now = datetime.now()
                
                if is_postgresql:
                    await execute_query(conn, '''
                        INSERT INTO user_purchased_clothing (user_id, character_id, clothing_id, purchased_at, price_paid)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT (user_id, character_id, clothing_id) DO NOTHING
                    ''', (user_id, character_id, clothing_id, now, price_paid))
                else:
                    await execute_query(conn, '''
                        INSERT OR IGNORE INTO user_purchased_clothing 
                        (user_id, character_id, clothing_id, purchased_at, price_paid)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (user_id, character_id, clothing_id, now, price_paid))
                
                await conn.commit()
                logger.info(f"✅ Сохранена покупка одежды: пользователь {user_id}, персонаж {character_id}, одежда {clothing_id}, цена {price_paid}")
                return True
        except Exception as e:
            logger.error(f"Ошибка при сохранении покупки одежды: {e}")
            return False
    
    async def is_clothing_purchased(self, user_id: int, character_id: str, clothing_id: str) -> bool:
        """Проверяет, куплена ли одежда пользователем"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                row = await execute_query(conn, 
                    'SELECT id FROM user_purchased_clothing WHERE user_id = ? AND character_id = ? AND clothing_id = ?', 
                    (user_id, character_id, clothing_id), "one")
                
                return row is not None
        except Exception as e:
            logger.error(f"Ошибка при проверке покупки одежды: {e}")
            return False
    
    async def get_user_purchased_clothing(self, user_id: int, character_id: str) -> list:
        """Получает список купленной одежды для персонажа"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                rows = await execute_query(conn,
                    'SELECT clothing_id FROM user_purchased_clothing WHERE user_id = ? AND character_id = ?',
                    (user_id, character_id), "all")
                
                purchased = []
                for row in rows:
                    if is_postgresql:
                        purchased.append(row[0])
                    else:
                        purchased.append(row['clothing_id'])
                
                return purchased
        except Exception as e:
            logger.error(f"Ошибка при получении купленной одежды: {e}")
            return []
    
    async def get_clothing_usage_stats(self) -> Dict[str, Dict[str, int]]:
        """Получает статистику использования одежды"""
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        try:
            async with get_db_connection() as conn:
                rows = await execute_query(conn,
                    'SELECT character_id, clothing_id, COUNT(*) as usage_count FROM user_clothing_selections GROUP BY character_id, clothing_id',
                    fetch_type="all")
                
                stats = {}
                for row in rows:
                    if is_postgresql:
                        character_id, clothing_id, count = row[0], row[1], int(row[2])
                    else:
                        character_id, clothing_id, count = row['character_id'], row['clothing_id'], row['usage_count']
                    
                    if character_id not in stats:
                        stats[character_id] = {}
                    stats[character_id][clothing_id] = count
                
                return stats
        except Exception as e:
            logger.error(f"Ошибка при получении статистики использования одежды: {e}")
            return {}
    
    async def _clear_clothing_caches(self, user_id: int, character_id: str):
        """Автоматически очищает все кэши связанные с одеждой пользователя"""
        try:
            # Импортируем AIService для очистки кэшей (только если он доступен)
            try:
                from shared_services import get_ai_service
                ai_service = get_ai_service()
                
                if ai_service and hasattr(ai_service, 'memory_manager'):
                    memory_manager = ai_service.memory_manager
                    
                    # Очищаем кэш памяти для данного пользователя и персонажа
                    cache_keys_to_clear = [
                        f"{user_id}_{character_id}",  # Базовый ключ
                    ]
                    
                    cleared_count = 0
                    for cache_key in cache_keys_to_clear:
                        if memory_manager.memory_cache.cache.pop(cache_key, None):
                            cleared_count += 1
                            logger.info(f"🧹 Автоочистка кэша LangChain: {cache_key}")
                    
                    # Дополнительно очищаем все кэши для данного chat_id 
                    # (на случай если есть кэши с scene_id)
                    old_cache_size = len(memory_manager.memory_cache.cache)
                    memory_manager.clear_old_caches(chat_id=user_id)
                    new_cache_size = len(memory_manager.memory_cache.cache)
                    
                    total_cleared = old_cache_size - new_cache_size + cleared_count
                    if total_cleared > 0:
                        logger.info(f"🔄 Автоматически очищено {total_cleared} кэшей для пользователя {user_id}, персонаж {character_id}")
                    
            except (ImportError, AttributeError, Exception) as e:
                # Если AIService недоступен или возникла ошибка, просто логируем и продолжаем
                logger.debug(f"Не удалось очистить кэши AIService: {e}")
                pass
                
            # Перезагружаем данные одежды на всякий случай
            try:
                from .clothing_data_loader import clothing_loader
                clothing_loader._check_and_reload_if_needed()
                logger.debug("🔄 Проверена актуальность данных одежды")
            except Exception as e:
                logger.debug(f"Не удалось проверить данные одежды: {e}")
                pass
                
        except Exception as e:
            # Даже если очистка кэшей не удалась, не ломаем основной функционал
            logger.warning(f"Ошибка при автоматической очистке кэшей для пользователя {user_id}, персонаж {character_id}: {e}")
            pass


# Глобальный экземпляр сервиса
clothing_db_service = ClothingDatabaseService()
