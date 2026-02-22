"""
Тестируем генерацию событий для Аяко на русском языке
"""
import sys
import os

# Добавляем путь к модулям
sys.path.insert(0, os.path.dirname(__file__))

from events_system.events_generator import EventsGenerator

def test_ayako_events():
    print("=" * 60)
    print("ТЕСТ ГЕНЕРАЦИИ СОБЫТИЙ ДЛЯ АЯКО")
    print("=" * 60)
    
    # Создаём генератор
    generator = EventsGenerator()
    
    # Параметры для Аяко
    character_id = 'ayako'
    lewdness_levels = [10, 30, 50, 70, 90]
    language = 'ru'
    
    print(f"\n📋 Персонаж: {character_id}")
    print(f"🌐 Язык: {language}")
    print(f"📊 Тестируемые уровни lewdness: {lewdness_levels}")
    
    # Загружаем персональные события
    character_events = generator._load_character_events(character_id, language=language)
    
    if not character_events:
        print(f"\n❌ Не удалось загрузить события для {character_id}")
        return False
    
    print(f"\n✅ События персонажа загружены:")
    print(f"   - Enabled: {character_events.get('enabled')}")
    print(f"   - Режим генерации: {character_events.get('generation_mode')}")
    print(f"   - Категорий: {len(character_events.get('categories', {}))}")
    
    # Выводим категории
    if 'categories' in character_events:
        print(f"\n📁 Категории событий:")
        for cat_id, cat_data in character_events['categories'].items():
            emoji = cat_data.get('emoji', '')
            name = cat_data.get('name', cat_id)
            themes_count = len(cat_data.get('themes', []))
            lew_range = cat_data.get('lewdness_range', [])
            print(f"   {emoji} {name}")
            print(f"      ID: {cat_id}")
            print(f"      Тем: {themes_count}")
            print(f"      Lewdness: {lew_range[0]}-{lew_range[1]}")
    
    # Генерируем промпты для разных уровней
    print(f"\n🎲 ГЕНЕРАЦИЯ ПРОМПТОВ:\n")
    
    for lewdness in lewdness_levels:
        print(f"\n{'─' * 60}")
        print(f"Lewdness: {lewdness}%")
        print(f"{'─' * 60}")
        
        prompt_data = generator.get_event_prompt(
            role_id='yakuza',  # Fallback роль
            lewdness_level=lewdness,
            context="",
            character_id=character_id,
            language=language
        )
        
        if prompt_data:
            print(f"\n✅ Промпт создан:")
            print(f"   Категория ID: {prompt_data.get('category_id')}")
            print(f"   Категория: {prompt_data.get('category_emoji')} {prompt_data.get('category_name')}")
            print(f"\n📝 Фрагмент промпта:")
            prompt = prompt_data.get('prompt', '')
            # Выводим первые 500 символов
            print(prompt[:500] + "...")
        else:
            print(f"❌ Не удалось создать промпт для lewdness={lewdness}")
    
    print(f"\n{'=' * 60}")
    print("✅ ТЕСТ ЗАВЕРШЁН")
    print(f"{'=' * 60}\n")
    
    return True

if __name__ == "__main__":
    success = test_ayako_events()
    sys.exit(0 if success else 1)
