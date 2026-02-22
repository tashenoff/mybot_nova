#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Скрипт для проверки премиум-статуса пользователя и используемой модели
"""
import asyncio
import sys

from database import is_premium_user, get_user_subscription
from config import MODEL_ID


async def check_user(user_id: int):
    """Проверяет премиум-статус и модель для пользователя"""
    print(f"\n{'='*60}")
    print(f"Проверка пользователя ID: {user_id}")
    print(f"{'='*60}\n")
    
    # Проверяем премиум статус
    is_premium = await is_premium_user(user_id)
    print(f"✅ Премиум статус: {'ДА ✓' if is_premium else 'НЕТ ✗'}")
    
    # Получаем подписку
    subscription = await get_user_subscription(user_id)
    print(f"\n📋 Данные подписки:")
    print(f"   Тип: {subscription['subscription_type']}")
    print(f"   Истекает: {subscription['expires_at']}")
    
    # Показываем какая модель должна использоваться
    print(f"\n🤖 Модель которая ДОЛЖНА использоваться:")
    if is_premium:
        print(f"   ✅ Премиум модель (из настроек персонажа или default)")
    else:
        print(f"   ✅ Модель по умолчанию: {MODEL_ID}")
    
    print(f"\n{'='*60}")
    
    return is_premium


async def main():
    if len(sys.argv) < 2:
        print("Использование: python check_user_premium_and_model.py <user_id>")
        print("Пример: python check_user_premium_and_model.py 123456")
        sys.exit(1)
    
    try:
        user_id = int(sys.argv[1])
    except ValueError:
        print("❌ Ошибка: user_id должен быть числом!")
        sys.exit(1)
    
    await check_user(user_id)


if __name__ == "__main__":
    asyncio.run(main())
