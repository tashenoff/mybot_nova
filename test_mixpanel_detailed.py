#!/usr/bin/env python3
"""Детальный тест Mixpanel интеграции"""

import os
from dotenv import load_dotenv
import requests
import json

# Загрузка переменных окружения
load_dotenv()

def test_mixpanel_detailed():
    """Детальное тестирование Mixpanel интеграции"""
    
    token = os.getenv("MIXPANEL_TOKEN")
    print(f"MIXPANEL_TOKEN: {token}")
    
    if not token:
        print("❌ MIXPANEL_TOKEN не найден в .env файле")
        return
    
    # Тест 1: Проверка библиотеки mixpanel
    try:
        import mixpanel
        print("✅ Библиотека mixpanel импортирована успешно")
        
        # Создание клиента с настройкой для EU
        mp = mixpanel.Mixpanel(token, {
            'api_host': 'api-eu.mixpanel.com'  # Важно: EU endpoint
        })
        print("✅ Mixpanel клиент создан с EU endpoint")
        
        # Отправка тестового события
        result = mp.track("test_user_123", "test_event", {
            "test_property": "test_value",
            "timestamp": "2025-01-09",
            "source": "detailed_test"
        })
        print(f"✅ Тестовое событие отправлено: {result}")
        
    except ImportError as e:
        print(f"❌ Ошибка импорта mixpanel: {e}")
        return
    except Exception as e:
        print(f"❌ Ошибка при создании Mixpanel клиента: {e}")
        return
    
    # Тест 2: Прямая отправка через HTTP API
    print("\n--- Тест прямой отправки через HTTP API ---")
    
    event_data = {
        "event": "test_http_event",
        "properties": {
            "distinct_id": "test_user_456",
            "token": token,
            "test_property": "test_value_http",
            "source": "http_test",
            "time": 1641740400  # Unix timestamp
        }
    }
    
    try:
        # Отправка в EU endpoint
        response = requests.post(
            "https://api-eu.mixpanel.com/track",
            json=[event_data],
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        
        print(f"HTTP статус: {response.status_code}")
        print(f"HTTP ответ: {response.text}")
        
        if response.status_code == 200:
            print("✅ HTTP запрос успешен")
        else:
            print(f"❌ HTTP запрос неудачен: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Ошибка HTTP запроса: {e}")
    
    # Тест 3: Проверка из utils.py
    print("\n--- Тест функции track_event из utils.py ---")
    try:
        from utils import track_event
        print("✅ Функция track_event импортирована")
        
        track_event("test_user_789", "test_utils_event", {
            "test_property": "test_value_utils",
            "source": "utils_test"
        })
        print("✅ Событие отправлено через utils.track_event")
        
    except Exception as e:
        print(f"❌ Ошибка в utils.track_event: {e}")

if __name__ == "__main__":
    test_mixpanel_detailed()
