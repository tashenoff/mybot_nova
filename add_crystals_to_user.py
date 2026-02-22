"""
Скрипт для добавления кристаллов конкретному пользователю
"""
import asyncio
import sys
from database import update_crystal_balance, get_crystal_balance

async def add_crystals_to_user(user_id: int, amount: int):
    """Добавляет кристаллы пользователю"""
    print(f"🔵 Текущий баланс пользователя {user_id}...")
    current_balance = await get_crystal_balance(user_id)
    print(f"💎 Текущий баланс: {current_balance} кристаллов")
    
    print(f"➕ Добавляю {amount} кристаллов...")
    new_balance = await update_crystal_balance(user_id, amount)
    
    print(f"✅ Успешно! Новый баланс: {new_balance} кристаллов")
    print(f"📊 Добавлено: +{amount} кристаллов")

async def main():
    user_id = 7128752948
    crystals_to_add = 100000
    
    print(f"💎 Добавление {crystals_to_add} кристаллов пользователю {user_id}")
    print("=" * 60)
    
    try:
        await add_crystals_to_user(user_id, crystals_to_add)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
