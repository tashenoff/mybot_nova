"""
Скрипт для применения миграции psychological_profiles
"""
import sqlite3
import os

def apply_migration():
    db_path = 'mybot/bot_database.db'
    migration_path = 'mybot/migrations/add_psychological_profiles_table.sql'
    
    if not os.path.exists(db_path):
        print(f"❌ База данных не найдена: {db_path}")
        return False
    
    if not os.path.exists(migration_path):
        print(f"❌ Файл миграции не найден: {migration_path}")
        return False
    
    try:
        # Подключаемся к БД
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Читаем SQL миграции
        with open(migration_path, 'r', encoding='utf-8') as f:
            migration_sql = f.read()
        
        # Выполняем миграцию
        cursor.executescript(migration_sql)
        conn.commit()
        
        # Проверяем что таблица создана
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='psychological_profiles'"
        )
        result = cursor.fetchone()
        
        conn.close()
        
        if result:
            print("✅ Таблица psychological_profiles успешно создана!")
            
            # Показываем структуру таблицы
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(psychological_profiles)")
            columns = cursor.fetchall()
            conn.close()
            
            print("\n📊 Структура таблицы:")
            for col in columns:
                print(f"  - {col[1]} ({col[2]})")
            
            return True
        else:
            print("❌ Таблица не была создана")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка при применении миграции: {e}")
        return False

if __name__ == "__main__":
    print("🔄 Применение миграции psychological_profiles...\n")
    success = apply_migration()
    
    if success:
        print("\n✅ Миграция успешно применена!")
    else:
        print("\n❌ Миграция failed")
