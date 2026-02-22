#!/usr/bin/env python3
"""
Скрипт для очистки таблицы subscriptions на Heroku
"""
import asyncio
import sys
import os

# Добавляем путь к модулям
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def clear_subscriptions():
    """Очищает таблицу subscriptions"""
    from database import get_db_connection
    
    async with get_db_connection() as conn:
        # Удаляем все записи из subscriptions
        cursor = await conn.cursor()
        await cursor.execute('DELETE FROM subscriptions')
        deleted_count = cursor.rowcount
        await conn.commit()
        
        print(f"✅ Успешно удалено {deleted_count} записей из таблицы subscriptions")
        
        # Проверяем что таблица пуста
        await cursor.execute('SELECT COUNT(*) FROM subscriptions')
        count = await cursor.fetchone()
        print(f"📊 Текущее количество записей в subscriptions: {count[0]}")
        
        return deleted_count

if __name__ == '__main__':
    print("🗑️ Начинаю очистку таблицы subscriptions...")
    result = asyncio.run(clear_subscriptions())
    print(f"✅ Очистка завершена! Удалено записей: {result}")
