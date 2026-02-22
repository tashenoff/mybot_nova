#!/usr/bin/env python3
"""
Миграция для добавления системы одежды в PostgreSQL на Heroku
Запуск: python clothing_migration.py
"""
import asyncio
import sys
import os

# Добавляем путь к модулям приложения
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'mybot'))

async def main():
    """Основная функция миграции"""
    print("🚀 Начинаем миграцию системы одежды...")
    
    try:
        # Импортируем модули базы данных
        from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE
        
        # Проверяем, что используется PostgreSQL
        if not DATABASE_URL or DB_TYPE != "postgresql":
            print("❌ ОШИБКА: Миграция работает только с PostgreSQL!")
            return False
        
        print(f"🔗 Подключаемся к PostgreSQL...")
        async with get_db_connection() as conn:
            
            # Проверяем, существует ли уже таблица
            print("🔍 Проверяем существование таблицы...")
            check_result = await execute_query(conn, """
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_name = %s
                )
            """, ('user_clothing_selections',), "one")
            
            table_exists = check_result[0] if check_result else False
            
            if table_exists:
                print("⚠️  Таблица user_clothing_selections уже существует!")
                print("ℹ️  Возможно, миграция уже была выполнена")
            else:
                print("📋 Создаем таблицу user_clothing_selections...")
                await execute_query(conn, '''
                CREATE TABLE user_clothing_selections (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    character_id TEXT NOT NULL,
                    clothing_id TEXT NOT NULL,
                    selected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, character_id)
                )
                ''')
                print("✅ Таблица создана!")
            
            # Создаем индексы (они создадутся только если не существуют)
            print("📊 Создаем индексы для оптимизации...")
            
            await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_user_clothing_user_id 
                ON user_clothing_selections(user_id)
            ''')
            
            await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_user_clothing_character_id 
                ON user_clothing_selections(character_id)
            ''')
            
            await execute_query(conn, '''
                CREATE INDEX IF NOT EXISTS idx_user_clothing_user_character 
                ON user_clothing_selections(user_id, character_id)
            ''')
            
            print("✅ Индексы созданы!")
            
            # Сохраняем изменения
            await conn.commit()
            
            # Проверяем результат
            print("🔍 Проверяем результат миграции...")
            result = await execute_query(conn, """
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'user_clothing_selections'
                ORDER BY ordinal_position
            """, fetch_type="all")
            
            print("📋 Структура таблицы:")
            for row in result:
                print(f"  - {row[0]}: {row[1]}")
            
            print("\n🎉 МИГРАЦИЯ ЗАВЕРШЕНА УСПЕШНО!")
            print("✅ Таблица user_clothing_selections готова")
            print("✅ Индексы созданы")
            print("✅ Система одежды активирована")
            print("\n📝 Теперь пользователи могут выбирать одежду для персонажей!")
            
            return True
            
    except ImportError as e:
        print(f"❌ ОШИБКА ИМПОРТА: {e}")
        print("🔧 Убедитесь, что файл запускается в правильной директории")
        return False
        
    except Exception as e:
        print(f"❌ ОШИБКА МИГРАЦИИ: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Запускаем миграцию
    success = asyncio.run(main())
    
    if success:
        print("\n✅ ГОТОВО! Система одежды успешно добавлена в базу данных!")
        sys.exit(0)
    else:
        print("\n❌ МИГРАЦИЯ НЕ УДАЛАСЬ! Проверьте ошибки выше.")
        sys.exit(1)
