"""
Тестируем режим scene_once для Аяко - 1 событие на сцену
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from events_system.events_generator import EventsGenerator
from events_system.events_manager import EventsManager

def test_scene_once_logic():
    print("=" * 60)
    print("ТЕСТ РЕЖИМА SCENE_ONCE ДЛЯ АЯКО")
    print("=" * 60)
    
    generator = EventsGenerator()
    events_manager = EventsManager()
    
    character_id = 'ayako'
    role_id = 'yakuza'
    chat_id = 999  # Тестовый чат
    
    # Загружаем события персонажа
    character_events = generator._load_character_events(character_id, language='ru')
    
    print(f"\n✅ События персонажа:")
    print(f"   - Enabled: {character_events.get('enabled')}")
    print(f"   - Режим: {character_events.get('generation_mode')}")
    
    # Тест 1: Первый вход в сцену ayclub
    print(f"\n{'─' * 60}")
    print("ТЕСТ 1: Первый вход в сцену 'ayclub'")
    print(f"{'─' * 60}")
    
    should_generate = generator.should_generate_event(
        role_id=role_id,
        is_first_message=True,
        events_count=0,
        lewdness_level=30,
        events_manager=events_manager,
        scene_id='ayclub',
        chat_id=chat_id,
        character_id=character_id
    )
    
    print(f"Результат: {'✅ ГЕНЕРИРОВАТЬ' if should_generate else '❌ НЕ ГЕНЕРИРОВАТЬ'}")
    
    if should_generate:
        # Симулируем создание события
        events_manager.has_event_in_scene(chat_id, 'ayclub')  # Проверка
        print(f"📝 Событие для сцены 'ayclub' будет создано")
    
    # Тест 2: Повторный вход в ту же сцену ayclub
    print(f"\n{'─' * 60}")
    print("ТЕСТ 2: Повторный вход в сцену 'ayclub'")
    print(f"{'─' * 60}")
    
    # Добавляем событие в сцену (симулируем что событие было создано)
    events_manager.mark_scene_with_event(chat_id, 'ayclub')
    
    should_generate_2 = generator.should_generate_event(
        role_id=role_id,
        is_first_message=False,
        events_count=1,
        lewdness_level=30,
        events_manager=events_manager,
        scene_id='ayclub',
        chat_id=chat_id,
        character_id=character_id
    )
    
    print(f"Результат: {'✅ ГЕНЕРИРОВАТЬ' if should_generate_2 else '❌ НЕ ГЕНЕРИРОВАТЬ'}")
    print(f"Ожидаемо: ❌ НЕ ГЕНЕРИРОВАТЬ (уже есть событие в этой сцене)")
    
    # Тест 3: Вход в другую сцену ayroof
    print(f"\n{'─' * 60}")
    print("ТЕСТ 3: Вход в новую сцену 'ayroof'")
    print(f"{'─' * 60}")
    
    should_generate_3 = generator.should_generate_event(
        role_id=role_id,
        is_first_message=False,
        events_count=1,
        lewdness_level=50,
        events_manager=events_manager,
        scene_id='ayroof',
        chat_id=chat_id,
        character_id=character_id
    )
    
    print(f"Результат: {'✅ ГЕНЕРИРОВАТЬ' if should_generate_3 else '❌ НЕ ГЕНЕРИРОВАТЬ'}")
    print(f"Ожидаемо: ✅ ГЕНЕРИРОВАТЬ (новая сцена)")
    
    # Итоговая статистика
    print(f"\n{'=' * 60}")
    print("ИТОГИ ТЕСТА SCENE_ONCE:")
    print(f"{'=' * 60}")
    print(f"Первый вход в сцену:    {'✅ PASS' if should_generate else '❌ FAIL'}")
    print(f"Повторный вход в сцену: {'✅ PASS' if not should_generate_2 else '❌ FAIL'}")
    print(f"Вход в новую сцену:     {'✅ PASS' if should_generate_3 else '❌ FAIL'}")
    
    all_pass = should_generate and not should_generate_2 and should_generate_3
    
    print(f"\n{'✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ' if all_pass else '❌ ЕСТЬ ОШИБКИ'}")
    print(f"{'=' * 60}\n")
    
    return all_pass

if __name__ == "__main__":
    success = test_scene_once_logic()
    sys.exit(0 if success else 1)
