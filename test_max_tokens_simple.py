#!/usr/bin/env python3
"""
Простая диагностика проблемы с max_tokens
"""
import sys
import os

# Добавляем путь к mybot в Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("🔍 АНАЛИЗ ПРОБЛЕМЫ С max_tokens")
print("=" * 40)

# Проверяем логику условия из openrouter_client.py
test_settings = {
    "model_id": "deepseek/deepseek-chat-v3.1",
    "max_tokens": 200,
    "temperature": 0.1,
    "top_p": 0.5,
    "use_default": False
}

print(f"📋 Тестируемые настройки:")
for key, value in test_settings.items():
    print(f"   {key}: {value}")

print(f"\n🔧 ЛОГИКА ИЗ openrouter_client.py:")
print(f"   if model_settings and not model_settings.get('use_default', True):")

# Имитируем условие из кода
model_settings = test_settings
use_default_value = model_settings.get("use_default", True)
condition_result = model_settings and not use_default_value

print(f"\n📊 ПОШАГОВЫЙ АНАЛИЗ:")
print(f"   model_settings существует: {model_settings is not None}")
print(f"   use_default из настроек: {use_default_value}")
print(f"   not use_default: {not use_default_value}")
print(f"   Итоговое условие: {condition_result}")

if condition_result:
    print(f"\n✅ РЕЗУЛЬТАТ: Будут использованы персональные настройки")
    model_id = model_settings.get("model_id", "default")
    max_tokens = model_settings.get("max_tokens", 1000)
    temperature = model_settings.get("temperature", 0.8)
    top_p = model_settings.get("top_p", 0.9)
    
    print(f"   model_id: {model_id}")
    print(f"   max_tokens: {max_tokens}")
    print(f"   temperature: {temperature}")
    print(f"   top_p: {top_p}")
else:
    print(f"\n❌ ПРОБЛЕМА: Персональные настройки игнорируются!")
    print(f"   Будут использованы значения по умолчанию")

print(f"\n" + "=" * 40)

# Загружаем настройки из файла персонажа
try:
    import json
    with open('mybot/characters/bubble_babe.json', 'r', encoding='utf-8') as f:
        character_data = json.load(f)
    
    ai_settings = character_data.get('ai_text_generation_settings', {})
    print(f"🎭 НАСТРОЙКИ ПЕРСОНАЖА 'bubble_babe':")
    
    if ai_settings:
        for key, value in ai_settings.items():
            print(f"   {key}: {value}")
        
        # Проверяем реальную логику
        use_default = ai_settings.get("use_default", True)
        real_condition = ai_settings and not use_default
        
        print(f"\n🔧 ПРИМЕНЕНИЕ К РЕАЛЬНЫМ ДАННЫМ:")
        print(f"   use_default: {use_default}")
        print(f"   Условие выполняется: {real_condition}")
        
        if real_condition:
            print(f"✅ Персональные настройки ДОЛЖНЫ применяться")
        else:
            print(f"❌ Персональные настройки НЕ будут применяться")
            
        # Проверка возможных проблем
        max_tokens_setting = ai_settings.get("max_tokens")
        if max_tokens_setting == 200:
            print(f"\n💡 ВОЗМОЖНЫЕ ПРИЧИНЫ ПРОБЛЕМЫ:")
            print(f"   1. Модель deepseek игнорирует ограничение max_tokens")
            print(f"   2. Есть другой код, который переопределяет настройки")
            print(f"   3. max_tokens применяется, но модель все равно генерирует много")
            print(f"   4. Ошибка в логике передачи параметров в API")
            
    else:
        print(f"❌ Настройки AI не найдены в файле персонажа!")
        
except Exception as e:
    print(f"❌ Ошибка при чтении файла персонажа: {e}")

print(f"\n🔍 РЕКОМЕНДАЦИИ:")
print(f"   1. Проверить логи при вызове API")
print(f"   2. Убедиться что max_tokens передается в запрос")
print(f"   3. Проверить документацию модели deepseek")
print(f"   4. Рассмотреть использование stop-последовательностей")
