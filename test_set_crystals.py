#!/usr/bin/env python3
"""
Тест установки 50 кристаллов для разработчика
"""

import asyncio
import sys
import os

async def set_developer_crystals():
    """Устанавливает 50 кристаллов для разработчика."""
    try:
        import database as db
        
        developer_chat_id = 5507056144
        target_crystals = 50
        
        print(f"🔍 Проверяем баланс кристаллов для пользователя {developer_chat_id}...")
        
        # Создаем пользователя, если его нет
        user = await db.add_or_get_user(developer_chat_id)
        print(f"✅ Пользователь найден/создан: {user}")
        
        # Получаем текущий баланс
        current_balance = await db.get_crystal_balance(developer_chat_id)
        print(f"💎 Текущий баланс кристаллов: {current_balance}")
        
        # Вычисляем сколько нужно добавить/убрать
        needed_crystals = target_crystals - current_balance
        
        if needed_crystals == 0:
            print(f"✅ У вас уже есть {target_crystals} кристаллов!")
            return True
        
        # Обновляем баланс
        print(f"🔄 Устанавливаем баланс: {current_balance} + {needed_crystals} = {target_crystals}")
        new_balance = await db.update_crystal_balance(developer_chat_id, needed_crystals)
        
        print(f"✅ Баланс кристаллов обновлен!")
        print(f"   Было: {current_balance}")
        print(f"   Стало: {new_balance}")
        
        # Проверяем результат
        final_balance = await db.get_crystal_balance(developer_chat_id)
        if final_balance == target_crystals:
            print(f"🎉 Успешно! У вас теперь {final_balance} кристаллов!")
            return True
        else:
            print(f"❌ Ошибка! Ожидалось {target_crystals}, получилось {final_balance}")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("💎 Установка 50 кристаллов для разработчика")
    print("=" * 50)
    
    success = asyncio.run(set_developer_crystals())
    
    print("\n" + "=" * 50)
    if success:
        print("✨ Готово! Кристаллы успешно установлены!")
        print("\n📱 Теперь вы можете:")
        print("  • Покупать подарки персонажам")
        print("  • Отправлять неограниченные сообщения") 
        print("  • Тестировать все функции бота")
        print("\nПроверьте баланс в боте командой /balance")
    else:
        print("❌ Что-то пошло не так. Проверьте логи выше.")
