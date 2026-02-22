import sqlite3
from datetime import date

db_file = 'bot_database.db'

conn = sqlite3.connect(db_file)

cursor = conn.cursor()

# Add columns if not exist
cursor.execute("PRAGMA table_info(users)")
columns = [row[1] for row in cursor.fetchall()]

if 'free_images_today' not in columns:
    cursor.execute('ALTER TABLE users ADD COLUMN free_images_today INTEGER DEFAULT 0')
    print("Added free_images_today")

if 'bonus_images_today' not in columns:
    cursor.execute('ALTER TABLE users ADD COLUMN bonus_images_today INTEGER DEFAULT 0')
    print("Added bonus_images_today")

if 'last_reset_date' not in columns:
    cursor.execute('ALTER TABLE users ADD COLUMN last_reset_date TEXT')
    print("Added last_reset_date")
    cursor.execute("UPDATE users SET last_reset_date = date('now') WHERE last_reset_date IS NULL")
    print("Set last_reset_date for existing users")

conn.commit()
conn.close()

print("DB fixed. Run bot now.")
