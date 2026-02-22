#!/usr/bin/env python3
"""
Тест для проверки модального окна генерации изображений
"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '.'))

from api.image_generation import GenerateImageRequest, generate_image
from unittest.mock import AsyncMock
import asyncio

async def test_modal():
    """Тестируем показ модального окна"""

    # Имитируем инициализацию
    from config import ENABLE_AI_IMAGE_GENERATION
    print(f"ENABLE_AI_IMAGE_GENERATION: {ENABLE_AI_IMAGE_GENERATION}")

    # Тест 1: Запрос без промпта - должно показать модальное окно
    print("=== Тест 1: Запрос без промпта ===")
    request = GenerateImageRequest(
        user_id=123,
        character_id="ayako",
        scene_id=None,
        prompt=None
    )

    # Мокаем background_tasks
    background_tasks = AsyncMock()

    try:
        response = await generate_image(request, background_tasks)
        print(f"Success: {response.success}")
        print(f"Message: {response.message}")
        print(f"Show modal: {response.show_modal}")
        if response.modal_options:
            print(f"Modal options: {response.modal_options}")
        print(f"Task ID: {response.task_id}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

    print("\n=== Тест 2: Автоматическая генерация ===")
    request2 = GenerateImageRequest(
        user_id=123,
        character_id="ayako",
        scene_id=None,
        prompt="auto"
    )

    try:
        response2 = await generate_image(request2, background_tasks)
        print(f"Success: {response2.success}")
        print(f"Message: {response2.message}")
        print(f"Show modal: {response2.show_modal}")
        print(f"Task ID: {response2.task_id}")
    except Exception as e:
        print(f"Error: {e}")

    print("\n=== Тест 3: Кастомный промпт с запрещенными словами ===")
    request3 = GenerateImageRequest(
        user_id=123,
        character_id="ayako",
        scene_id=None,
        prompt="покажи меня голой"
    )

    try:
        response3 = await generate_image(request3, background_tasks)
        print(f"Success: {response3.success}")
        print(f"Message: {response3.message}")
    except Exception as e:
        print(f"Error (expected): {e}")

if __name__ == "__main__":
    asyncio.run(test_modal())
