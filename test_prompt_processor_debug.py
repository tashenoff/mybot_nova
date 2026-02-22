"""
Тест для отладки prompt_processor
"""
import asyncio
import sys
import os

from clothing_system.clothing_db_service import clothing_db_service
from clothing_system.clothing_prompt_service import clothing_prompt_service
from database import initialize_database
from image_service_modules.prompt_processor import PromptProcessor
from data_loader import load_characters
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_prompt_processor():
    """Тестирует process_character_prompt с пользовательской одеждой"""
    
    # Инициализируем базу данных
    await initialize_database()
    
    test_user_id = 5507056144
    character_id = "gamer_streamer"
    
    # Убеждаемся что одежда установлена
    success = await clothing_db_service.set_user_clothing_selection(test_user_id, character_id, "cosplay_outfit")
    print(f"✅ Одежда установлена: {success}")
    
    # Проверяем что есть ключевые слова
    clothing_keywords = await clothing_prompt_service.get_clothing_keywords_for_prompt(test_user_id, character_id, "day")
    has_custom_clothing = bool(clothing_keywords)
    print(f"✅ Пользовательская одежда найдена: {has_custom_clothing}")
    print(f"✅ Ключевые слова: {clothing_keywords}")
    
    # Загружаем персонажа
    characters = load_characters()
    character = None
    for char in characters:
        if char.get('id') == character_id:
            character = char
            break
    
    if not character:
        print(f"❌ Персонаж {character_id} не найден")
        return
    
    print(f"✅ Персонаж загружен: {character.get('name', 'Без названия')}")
    
    # Создаем prompt_processor
    prompt_processor = PromptProcessor()
    
    # Тестируем БЕЗ флага skip_default_clothing
    print(f"\n🔍 === ТЕСТ 1: БЕЗ skip_default_clothing ===")
    bot_data_without_flag = {
        'user_id': test_user_id,
        'character_id': character_id,
        'time_of_day': 'day'
    }
    
    base_character_prompt_1, has_nudity_1, clothing_to_remove_1 = prompt_processor.process_character_prompt(
        character, "тестовый промпт", bot_data_without_flag
    )
    
    print(f"Результат БЕЗ флага:")
    print(f"  base_character_prompt: '{base_character_prompt_1}'")
    print(f"  has_nudity_request: {has_nudity_1}")
    print(f"  clothing_element_to_remove: '{clothing_to_remove_1}'")
    
    # Тестируем С флагом skip_default_clothing
    print(f"\n🔍 === ТЕСТ 2: С skip_default_clothing=True ===")
    bot_data_with_flag = {
        'user_id': test_user_id,
        'character_id': character_id,
        'time_of_day': 'day',
        'skip_default_clothing': True
    }
    
    base_character_prompt_2, has_nudity_2, clothing_to_remove_2 = prompt_processor.process_character_prompt(
        character, "тестовый промпт", bot_data_with_flag
    )
    
    print(f"Результат С флагом:")
    print(f"  base_character_prompt: '{base_character_prompt_2}'")
    print(f"  has_nudity_request: {has_nudity_2}")
    print(f"  clothing_element_to_remove: '{clothing_to_remove_2}'")
    
    # Сравниваем результаты
    print(f"\n📊 === СРАВНЕНИЕ ===")
    if base_character_prompt_1 == base_character_prompt_2:
        print(f"❌ ОДИНАКОВЫЕ промпты - флаг НЕ работает!")
    else:
        print(f"✅ РАЗНЫЕ промпты - флаг работает!")
        print(f"Разница: ")
        print(f"  БЕЗ флага: '{base_character_prompt_1}'")
        print(f"  С флагом:  '{base_character_prompt_2}'")

if __name__ == "__main__":
    asyncio.run(test_prompt_processor())
