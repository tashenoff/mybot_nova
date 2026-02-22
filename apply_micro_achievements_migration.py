"""
Применение миграции для системы микро-достижений
"""

import sqlite3
import os
import sys

def apply_migration():
    """Применяет миграцию для таблицы микро-достижений"""
    
    # Путь к базе данных
    db_path = os.path.join(os.path.dirname(__file__), 'bot_database.db')
    
    if not os.path.exists(db_path):
        print(f"❌ База данных не найдена: {db_path}")
        return False
    
    # Путь к файлу миграции
    migration_path = os.path.join(os.path.dirname(__file__), 'migrations', 'add_micro_achievements.sql')
    
    if not os.path.exists(migration_path):
        print(f"❌ Файл миграции не найден: {migration_path}")
        return False
    
    try:
        # Читаем SQL из файла миграции
        with open(migration_path, 'r', encoding='utf-8') as f:
            migration_sql = f.read()
        
        # Подключаемся к базе данных
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("📝 Применение миграции микро-достижений...")
        
        # Выполняем миграцию
        cursor.executescript(migration_sql)
        conn.commit()
        
        # Проверяем что таблица создана
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='user_micro_achievements'
        """)
        
        if cursor.fetchone():
            print("✅ Таблица user_micro_achievements успешно создана")
            
            # Проверяем индексы
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='index' AND tbl_name='user_micro_achievements'
            """)
            indexes = cursor.fetchall()
            print(f"✅ Создано индексов: {len(indexes)}")
            for idx in indexes:
                print(f"   - {idx[0]}")
            
            conn.close()
            return True
        else:
            print("❌ Таблица не была создана")
            conn.close()
            return False
            
    except Exception as e:
        print(f"❌ Ошибка при применении миграции: {e}")
        return False

if __name__ == "__main__":
    success = apply_migration()
    sys.exit(0 if success else 1)
