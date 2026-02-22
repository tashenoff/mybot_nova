"""
Скрипт для выдачи премиум подписки пользователю
Можно запускать пока сервер работает - изменения применятся сразу в базе данных
Запускать: python add_premium_subscription.py <user_id> <дни>
Пример: python add_premium_subscription.py 502843155 30
"""
import asyncio
import sys
from database import create_premium_subscription, get_user_subscription, is_premium_user, add_or_get_user

async def add_premium_to_user(user_id: int, duration_days: int = 30):
    """Добавляет премиум подписку пользователю"""
    print(f"🔍 Проверка текущей подписки пользователя {user_id}...")
    
    # Убедимся что пользователь существует в базе
    await add_or_get_user(user_id)
    
    # Получаем текущую подписку
    current_subscription = await get_user_subscription(user_id)
    is_premium = await is_premium_user(user_id)
    
    print(f"📊 Текущий статус:")
    print(f"   Тип подписки: {current_subscription.get('subscription_type', 'unknown')}")
    if current_subscription.get('expires_at'):
        print(f"   Истекает: {current_subscription.get('expires_at')}")
    print(f"   Премиум активен: {'✅ Да' if is_premium else '❌ Нет'}")
    
    print(f"\n➕ Выдаю премиум подписку на {duration_days} дней...")
    
    # Создаем премиум подписку
    new_subscription = await create_premium_subscription(user_id, duration_days)
    
    print(f"\n✅ Успешно! Премиум подписка выдана!")
    print(f"📊 Новая подписка:")
    print(f"   Тип: {new_subscription.get('subscription_type', 'unknown')}")
    print(f"   Истекает: {new_subscription.get('expires_at')}")
    print(f"   Обновлено: {new_subscription.get('updated_at')}")
    
    # Проверяем что премиум теперь активен
    is_premium_now = await is_premium_user(user_id)
    print(f"\n🎉 Премиум статус: {'✅ АКТИВЕН' if is_premium_now else '❌ НЕ АКТИВЕН'}")
    
    print(f"\n💡 Изменения применены в базе данных и работают сразу!")
    print(f"   Пользователь {user_id} может пользоваться премиумом немедленно.")

async def main():
    print("=" * 60)
    print("💎 Выдача премиум подписки пользователю")
    print("=" * 60)
    
    # Проверяем аргументы командной строки
    if len(sys.argv) >= 2:
        try:
            user_id = int(sys.argv[1])
            duration_days = int(sys.argv[2]) if len(sys.argv) >= 3 else 30
        except ValueError:
            print("❌ Ошибка: ID пользователя и количество дней должны быть числами")
            print("\n📖 Использование:")
            print("   python add_premium_subscription.py <user_id> <дни>")
            print("\n📝 Примеры:")
            print("   python add_premium_subscription.py 502843155 30  # 1 месяц")
            print("   python add_premium_subscription.py 502843155 365 # 1 год")
            sys.exit(1)
    else:
        # Интерактивный режим
        print("\n📝 Введите данные для выдачи премиума:")
        
        try:
            user_id = int(input("👤 ID пользователя: "))
            duration_input = input("📅 Количество дней (по умолчанию 30): ").strip()
            duration_days = int(duration_input) if duration_input else 30
        except ValueError:
            print("❌ Ошибка: ID и количество дней должны быть числами")
            sys.exit(1)
        except KeyboardInterrupt:
            print("\n\n❌ Отменено пользователем")
            sys.exit(0)
    
    # Проверка корректности данных
    if duration_days <= 0:
        print(f"❌ Ошибка: количество дней должно быть больше 0 (указано: {duration_days})")
        sys.exit(1)
    
    print(f"\n🎯 Выдача премиума на {duration_days} дней пользователю ID: {user_id}")
    
    # Подтверждение в интерактивном режиме
    if len(sys.argv) < 2:
        confirm = input("\n❓ Продолжить? (да/нет): ").lower()
        if confirm not in ['да', 'yes', 'y', 'д']:
            print("❌ Отменено")
            sys.exit(0)
    
    print()
    
    try:
        await add_premium_to_user(user_id, duration_days)
        print("\n" + "=" * 60)
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        print("=" * 60)
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
