"""
Тест новой системы градации личности персонажей.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from personality_system import personality_gradation_processor
from data_loader import load_characters


def test_personality_gradation():
    """Тестирует новую систему градации личности."""
    print("🧪 Тест системы градации личности персонажей")
    print("=" * 60)
    
    # Загружаем персонажей
    characters = load_characters()
    venice = None
    
    for char in characters:
        if char.get('id') == 'venice':
            venice = char
            break
    
    if not venice:
        print("❌ Персонаж Venice не найден!")
        return
    
    print(f"🎭 Тестируем персонажа: {venice.get('name', 'Unknown')}")
    print(f"📋 ID: {venice.get('id')}")
    
    # Проверяем валидацию паттернов
    validation = personality_gradation_processor.validate_character_patterns(venice)
    print(f"\n📝 Валидация паттернов:")
    print(f"✅ Валидность: {validation['valid']}")
    print(f"❌ Ошибки: {validation['errors']}")
    print(f"⚠️ Предупреждения: {validation['warnings']}")
    print(f"❓ Отсутствующие диапазоны: {validation['missing_ranges']}")
    
    # Тестируем все диапазоны lewdness
    test_levels = [0, 15, 25, 35, 45, 55, 65, 75, 85, 95]
    
    print(f"\n🎯 Тестирование градации поведения:")
    print("-" * 50)
    
    for level in test_levels:
        range_key = personality_gradation_processor.get_lewdness_range(level)
        range_desc = personality_gradation_processor.get_range_description(range_key)
        
        pattern = personality_gradation_processor.get_personality_pattern(venice, level)
        
        print(f"\n📊 Lewdness {level}: {range_desc}")
        print(f"🔑 Диапазон: {range_key}")
        
        if pattern:
            # Показываем только первые 100 символов паттерна для краткости
            preview = pattern[:200].replace('\n', ' ') + "..." if len(pattern) > 200 else pattern.replace('\n', ' ')
            print(f"✅ Паттерн найден: {preview}")
        else:
            print("❌ Паттерн не найден")
    
    # Тестируем системные функции
    print(f"\n🔧 Системная информация:")
    print(f"📈 Доступные диапазоны: {personality_gradation_processor.get_available_ranges()}")
    print(f"🎚️ Система включена: {personality_gradation_processor.enabled}")
    print(f"✔️ Система поддерживается для Venice: {personality_gradation_processor._is_enabled_for_character(venice)}")
    
    # Проверяем контрольные точки поведения
    print(f"\n🎭 Контрольные точки поведения:")
    print("-" * 50)
    
    key_levels = [
        (0, "Начальное поведение"),
        (20, "Граница невинности"),
        (40, "Граница флирта"), 
        (60, "Граница романтики"),
        (80, "Граница откровенности"),
        (100, "Максимум")
    ]
    
    for level, description in key_levels:
        pattern = personality_gradation_processor.get_personality_pattern(venice, level)
        if pattern:
            lines = pattern.split('\n')
            behavioral_line = lines[0] if lines else "Нет данных"
            print(f"🎯 {level:3d} ({description:20s}): {behavioral_line[:80]}...")
        else:
            print(f"❌ {level:3d} ({description:20s}): Паттерн не найден")
    
    print(f"\n✅ Тест завершен!")


if __name__ == "__main__":
    test_personality_gradation()
