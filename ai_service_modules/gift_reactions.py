import logging
from datetime import datetime
from models import ChatMessage
from ai_service import AIService
from .prompts import GIFT_REACTION_PROMPT_TEMPLATE
from typing import Dict

logger = logging.getLogger(__name__)

async def generate_gift_reaction(ai_service: AIService, chat_history, gift_memory_prompt: str) -> str:
    """
    Генерирует специальную реакцию персонажа на подарок.
    """
    logger.info(f"Генерация реакции на подарок для чата {chat_history.chat_id}")

    # Создаем специальный системный промпт для реакции
    style_content = chat_history.style
    character = chat_history.active_character
    trait = ""
    if character and "character_trait" in character:
        trait = character["character_trait"]
    if trait:
        style_content = f"Твой характер: {trait}. {style_content}"
    
    reaction_system_prompt = GIFT_REACTION_PROMPT_TEMPLATE.format(
        style_content=style_content,
        gift_memory_prompt=gift_memory_prompt
    )

    reaction_messages = [
        {"role": "system", "content": reaction_system_prompt},
        {"role": "user", "content": "..."} # Простое сообщение для триггера ответа
    ]

    response = await ai_service._make_api_request(reaction_messages)

    if response:
        corrected_response = response
        # Добавляем реакцию в историю как сообщение ассистента
        assistant_msg = ChatMessage(role="assistant", content=corrected_response, timestamp=datetime.now())
        chat_history.add_message(assistant_msg)
        
        # ВАЖНО: Сохраняем подарок и реакцию в памяти персонажа!
        try:
            memory_manager = ai_service.memory_manager
            gift_context = f"Пользователь подарил подарок: {gift_memory_prompt}"
            await memory_manager.update_memory_after_response(
                chat_history, 
                gift_context,  # Контекст подарка как "пользовательское сообщение"
                corrected_response  # Реакция персонажа
            )
            logger.info(f"✅ Подарок и реакция сохранены в памяти персонажа для чата {chat_history.chat_id}")
        except Exception as e:
            logger.error(f"❌ Ошибка при сохранении подарка в память: {e}")
        
        return corrected_response
    
    return "Спасибо за подарок!" # Фоллбэк
