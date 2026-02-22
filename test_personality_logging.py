"""
Тест системы логирования градации личности.
Показывает логи в консоли при работе с персонажами.
"""

import sys
import os
import logging
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Настройка логирования для отображения в консоли
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

from personality_system import personality_gradation_processor
from data_loader import load_characters


def test_personality_logging():
    """Тест системы логирования градации личности."""
    print("🎬 ДЕМОНСТРАЦИЯ ЛОГИРОВАНИЯ СИСТЕМЫ ГРАДАЦИИ ЛИЧНОСТИ")
    print("=" * 70)
    print("Этот тест покажет как система логирует свою работу в консоли.\n")
    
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
    
    print(f"🎭 Тестируем логирование для персонажа: {venice.get('name', 'Unknown')}")
