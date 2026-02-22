"""
Диагностика базы данных на Heroku
"""
import os
import sys
import asyncio
sys.path.append('mybot')

async def diagnose_heroku_db():
    print("=== ДИАГНОСТИКА БАЗЫ ДАННЫХ НА HEROKU ===")
    print()
    
    # 1. Проверяем переменные окружения
    print("🔍 ПЕРЕМЕННЫЕ ОКРУЖЕНИЯ:")
    database_url = os.getenv("DATABASE_URL")
    db_type = os.getenv("DB_TYPE", "sqlite")
    print(f"DATABASE_URL: {'✅ Установлен' if database_url else '❌ НЕ УСТАНОВЛЕН'}")
    print(f"DB_TYPE: {db_type}")
    
    if database_url:
        # Скрываем пароль для безопасности
        safe_url = database_url[:50] + "..." if len(database_url) > 50 else database_url
        if ":" in database_url and "@" in database_url:
            parts = database_url.split("@")
            if len(parts) > 1:
                safe_url = f"{parts[0][:20]}...@{parts[1]}"
        print(f"DATABASE_URL (сокращенно): {safe_url}")
    print()
    
    # 2. Проверяем импорт конфигурации
    print("⚙️ КОНФИГУРАЦИЯ ИЗ CONFIG.PY:")
    try:
        from config import DATABASE_URL as CONFIG_DB_URL, DB_TYPE as CONFIG_DB_TYPE
        print(f"CONFIG DATABASE_URL: {'✅ Установлен' if CONFIG_DB_URL else '❌ НЕ УСТАНОВЛЕН'}")
        print(f"CONFIG DB_TYPE: {CONFIG_DB_TYPE}")
    except Exception as e:
        print(f"❌ Ошибка импорта config: {e}")
    print()
    
    # 3. Проверяем какая база будет использоваться
    print("🗄️ ПРОВЕРКА ТИПА БАЗЫ ДАННЫХ:")
    try:
        from database import get_db_connection
        
        # Проверяем логику выбора
        if CONFIG_DB_URL and CONFIG_DB_TYPE == "postgresql":
            print("✅ Будет использоваться: PostgreSQL")
            print("📍 Причина: DATABASE_URL установлен и DB_TYPE=postgresql")
        else:
            print("✅ Будет использоваться: SQLite")
            print("📍 Причина: DATABASE_URL не установлен или DB_TYPE не postgresql")
        
        # Пробуем подключиться
        print("\n🔗 ТЕСТ ПОДКЛЮЧЕНИЯ:")
        try:
            async with get_db_connection() as conn:
                if CONFIG_DB_URL and CONFIG_DB_TYPE == "postgresql":
                    # PostgreSQL
                    await conn.execute("SELECT version();")
                    result = await conn.fetchone()
                    print(f"✅ PostgreSQL подключение успешно: {result[0]}")
                else:
                    # SQLite
                    cursor = await conn.cursor()
                    await cursor.execute("SELECT sqlite_version();")
                    result = await cursor.fetchone()
                    print(f"✅ SQLite подключение успешно: {result[0]}")
        except Exception as db_error:
            print(f"❌ Ошибка подключения к БД: {db_error}")
            
    except Exception as e:
        print(f"❌ Ошибка проверки БД: {e}")
    print()
    
    # 4. Проверяем инициализацию базы
    print("🚀 ТЕСТ ИНИЦИАЛИЗАЦИИ:")
    try:
        from database import initialize_database
        await initialize_database()
        print("✅ Инициализация базы данных прошла успешно")
    except Exception as init_error:
        print(f"❌ Ошибка инициализации БД: {init_error}")
    print()
    
    # 5. Проверяем наличие кристаллов (если удалось подключиться)
    print("💎 ПРОВЕРКА КРИСТАЛЛОВ:")
    try:
        from database import get_crystal_balance
        # Пробуем получить баланс для тестового пользователя
        test_balance = await get_crystal_balance(123456789)
        print(f"✅ Функция get_crystal_balance работает: {test_balance}")
    except Exception as crystal_error:
        print(f"❌ Ошибка проверки кристаллов: {crystal_error}")
    print()
    
    print("=== РЕКОМЕНДАЦИИ ===")
    if not CONFIG_DB_URL:
        print("⚠️  На Heroku НЕ УСТАНОВЛЕН DATABASE_URL")
        print("📋 Необходимо:")
        print("   1. Добавить PostgreSQL addon в Heroku")
        print("   2. Проверить что переменная DATABASE_URL автоматически установлена")
        print("   3. Возможно установить DB_TYPE=postgresql вручную")
    else:
        print("✅ DATABASE_URL установлен корректно")
        print("📋 Проверьте:")
        print("   1. Корректность инициализации базы данных")
        print("   2. Наличие всех необходимых таблиц")
        print("   3. Правильность миграций")

if __name__ == "__main__":
    asyncio.run(diagnose_heroku_db())
