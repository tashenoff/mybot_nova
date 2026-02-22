"""
Скрипт для добавления кристаллов пользователю по ID
Запускать из папки mybot: cd mybot && python add_crystals_by_id.py
"""
import os
import sys
from database import update_crystal_balance, get_user_profile

def add_crystals_to_user(user_id: int, crystals_amount: int):
    """
    Добавляет кристаллы пользователю
    
    Args:
        user_id: ID пользователя в Telegram
        crystals_amount: Количество кристаллов для добавления
    """
    print(f"🔍 Получение профиля пользователя (ID: {user_id})...")
    profile = get_user_profile(user_id)
    
    if profile:
        current_crystals = profile.get('crystal_balance', 0)
        print(f"💎 Текущий баланс: {current_crystals} кристаллов")
        
        new_balance = current_crystals + crystals_amount
        print(f"➕ Добавляем {crystals_amount} кристаллов...")
        
        success = update_crystal_balance(user_id, crystals_amount)
        
        if success:
            print(f"✅ Успешно! Новый баланс: {new_balance} кристаллов")
            
            # Проверяем обновление
            updated_profile = get_user_profile(user_id)
            actual_balance = updated_profile.get('crystal_balance', 0)
            print(f"✓ Проверка: баланс = {actual_balance} кристаллов")
            return True
        else:
            print("❌ Ошибка при обновлении баланса")
            return False
    else:
        print(f"⚠️ Профиль пользователя {user_id} не найден")
        print(f"💡 Создаём профиль и устанавливаем {crystals_amount} кристаллов...")
        
        # Если профиля нет, update_crystal_balance создаст его
        success = update_crystal_balance(user_id, crystals_amount)
        
        if success:
            print(f"✅ Успешно создан профиль с балансом {crystals_amount} кристаллов")
            return True
        else:
            print("❌ Ошибка при создании профиля")
            return False

def main():
    print("=" * 60)
    print("💎 Добавление кристаллов пользователю по ID")
    print("=" * 60)
    
    # Проверяем аргументы командной строки
    if len(sys.argv) >= 3:
        try:
            user_id = int(sys.argv[1])
            crystals_amount = int(sys.argv[2])
        except ValueError:
            print("❌ Ошибка: ID пользователя и количество кристаллов должны быть числами")
            print("\n📖 Использование:")
            print("   python add_crystals_by_id.py <user_id> <количество_кристаллов>")
            print("\n📝 Пример:")
            print("   python add_crystals_by_id.py 123456789 100")
            sys.exit(1)
    else:
        # Интерактивный режим
        print("\n📝 Введите данные для добавления кристаллов:")
        
        try:
            user_id = int(input("👤 ID пользователя: "))
            crystals_amount = int(input("💎 Количество кристаллов: "))
        except ValueError:
            print("❌ Ошибка: ID и количество кристаллов должны быть числами")
            sys.exit(1)
        except KeyboardInterrupt:
            print("\n\n❌ Отменено пользователем")
            sys.exit(0)
    
    # Проверка корректности данных
    if crystals_amount <= 0:
        print(f"❌ Ошибка: количество кристаллов должно быть больше 0 (указано: {crystals_amount})")
        sys.exit(1)
    
    print(f"\n🎯 Добавление {crystals_amount} кристаллов пользователю ID: {user_id}")
    
    # Подтверждение
    if len(sys.argv) < 3:  # Только в интерактивном режиме
        confirm = input("\n❓ Продолжить? (да/нет): ").lower()
        if confirm not in ['да', 'yes', 'y', 'д']:
            print("❌ Отменено")
            sys.exit(0)
    
    print()
    success = add_crystals_to_user(user_id, crystals_amount)
    
    print("=" * 60)
    
    if success:
        sys.exit(0)
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()
