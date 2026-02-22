"""
Быстрая диагностика одежды прямо в папке mybot
"""
import asyncio
import sys
import os

from clothing_system.clothing_db_service import clothing_db_service
from clothing_system.clothing_prompt_service import clothing_prompt_service
from clothing_system.clothing_manager import clothing_manager
from database import initialize_database
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def quick_clothing_test():
    """Быстрая проверка одежды"""
    
    # Инициализируем базу данных
    await initialize_database()
    
    test_user_id = 5507056144
    character_id = "gamer_streamer"
    clothing_id = "cosplay_outfit"
    
    print(f"🔍 === БЫСТРАЯ ДИАГНОСТИКА ОДЕЖДЫ ===")
    print(f"👤 Пользователь: {test_user_id}")
    print(f"👗 Персонаж: {character_id}")
    print(f"👘 Одежда: {clothing_id}")
    print()
    
    # 1. Проверяем что в БД ДО установки
    print(f"📂 1. ДО УСТАНОВКИ:")
    current_before = await clothing_db_service.get_user_clothing_selection(test_user_id, character_id)
    print(f"   Одежда в БД: {current_before}")
    
    # 2. Устанавливаем одежду
    print(f"\n🔧 2. УСТАНОВКА ОДЕЖДЫ:")
    success = await clothing_db_service.set_user_clothing_selection(test_user_id, character_id, clothing_id)
    print(f"   Установка успешна: {success}")
    
    # 3. Проверяем что в БД ПОСЛЕ установки
    print(f"\n📂 3. ПОСЛЕ УСТАНОВКИ:")
    current_after = await clothing_db_service.get_user_clothing_selection(test_user_id, character_id)
    print(f"   Одежда в БД: {current_after}")
    
    # 4. Проверяем менеджер одежды
    print(f"\n🎛️ 4. МЕНЕДЖЕР ОДЕЖДЫ:")
    current_clothing = await clothing_manager.get_current_clothing_for_character(test_user_id, character_id, "day")
    if current_clothing:
        print(f"   ✅ Найдена: {current_clothing.get('name', 'Без названия')}")
        print(f"   ID: {current_clothing.get('id', 'N/A')}")
        print(f"   Тип: {current_clothing.get('clothing_type', 'N/A')}")
        print(f"   Цвет: {current_clothing.get('clothing_color', 'N/A')}")
    else:
        print(f"   ❌ НЕ найдена")
    
    # 5. Проверяем ключевые слова
    print(f"\n📋 5. КЛЮЧЕВЫЕ СЛОВА:")
    clothing_keywords = await clothing_prompt_service.get_clothing_keywords_for_prompt(test_user_id, character_id, "day")
    print(f"   Ключевые слова: {clothing_keywords}")
    
    if clothing_keywords:
        print(f"   ✅ Одежда ДОЛЖНА работать!")
    else:
        print(f"   ❌ Одежда НЕ работает!")
    
    print(f"\n✅ === ДИАГНОСТИКА ЗАВЕРШЕНА ===")

if __name__ == "__main__":
    asyncio.run(quick_clothing_test())
