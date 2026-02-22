#!/usr/bin/env python3
"""Тест Mixpanel интеграции"""

from utils import track_event

def test_mixpanel():
    """Тестирует отправку событий в Mixpanel"""
    print("Testing Mixpanel integration...")

    # Тестовое событие выбора персонажа
    track_event("5507056144", "character_selected", {
        "character_id": "test_character",
        "character_name": "Test Character",
        "is_new_character": True
    })

    # Тестовое событие выбора сцены
    track_event("5507056144", "scene_selected", {
        "scene_id": "test_scene",
        "scene_name": "Test Scene",
        "character_id": "test_character"
    })

    # Тестовое событие покупки подарка
    track_event("5507056144", "gift_purchased", {
        "gift_id": "test_gift",
        "gift_name": "Test Gift",
        "price": 50,
        "character_name": "Test Character"
    })

    print("Test events sent. Check Mixpanel dashboard.")

if __name__ == "__main__":
    test_mixpanel()
