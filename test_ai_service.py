import pytest
import asyncio
from unittest.mock import patch, Mock, MagicMock
from datetime import datetime
from ai_service import AIService
from ai_service_modules.prompts import SYSTEM_PROMPT_TEMPLATE
from ai_service_modules.image_prompt_parser import extract_image_prompt
from ai_service_modules.context_builder import build_time_context
from models import ChatMessage

def test_prompt_template_import():
    """Проверяем, что шаблон импортируется и форматируется."""
    context = {
        "persona": "Test Persona",
        "traits": "Test Traits",
        "world_name": "",
        "world_description": "",
        "lore_summary": "",
        "interests": "",
        "dislikes": "",
        "communication_style": "",
        "time_of_day": "day",
        "season_ru": "лето",
        "season_en": "summer",
        "greeting": "Hello",
        "current_clothing": "",
        "lewdness_instruction": "",
        "memory": "",
        "dynamic_history": "",
        "proactive_instructions": "",
        "user_override": "Test Override"
    }
    prompt = SYSTEM_PROMPT_TEMPLATE.format(**context)
    assert "{persona}" not in prompt
    assert "Test Persona" in prompt
    assert "ВАЖНАЯ ИНСТРУКЦИЯ ОТ ПОЛЬЗОВАТЕЛЯ:" in prompt  # Поскольку override есть, строка добавляется в шаблоне? No, in format, but since not in context, but in _prepare, but for template test, change to something persistent
