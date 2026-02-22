"""
Генератор данных для кастомных ролей через AI.
Генерирует описание, эмодзи, тон и другие поля на основе названия роли.
"""

import logging
import json
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class CustomRoleAIGenerator:
    """Генератор данных для кастомных ролей через AI"""
    
    def __init__(self):
        self.system_prompts = {
            'ru': """Ты помощник для генерации данных ролевых персонажей для ролевой игры.
Твоя задача - создать детальное и креативное описание роли на основе её названия.

Формат ответа должен быть строго JSON:
{
    "description": "Детальное описание роли (100-400 символов)",
    "user_name": "Как к персонажу обращаться (опционально, 2-40 символов)",
    "emoji": "1-2 подходящих эмодзи",
    "tone": "Тон общения персонажа (например: дружелюбный, серьезный, загадочный)",
    "context_hints": "Краткие контекстные подсказки о мире роли (до 150 символов)"
}

Генерируй ВСЕ данные на РУССКОМ языке. Будь креативным, но точным. Описание должно быть захватывающим и детальным.""",
            'en': """You are an assistant for generating role-playing character data.
Your task is to create detailed and creative role description based on its name.

Response format must be strictly JSON:
{
    "description": "Detailed role description (100-400 characters)",
    "user_name": "How to address the character (optional, 2-40 characters)",
    "emoji": "1-2 suitable emojis",
    "tone": "Character's communication tone (e.g.: friendly, serious, mysterious)",
    "context_hints": "Brief contextual hints about the role's world (up to 150 characters)"
}

Generate ALL data in ENGLISH. Be creative but precise. The description should be engaging and detailed."""
        }

    async def generate_role_data(
        self,
        role_name: str,
        world_id: Optional[str] = None,
        world_name: Optional[str] = None,
        language: str = 'ru'
    ) -> Optional[Dict[str, Any]]:
        """
        Генерирует данные для роли на основе её названия.
        
        Args:
            role_name: Название роли
            world_id: ID мира (опционально)
            world_name: Название мира (опционально)
            language: Язык генерации ('ru' или 'en')
            
        Returns:
            Dict с сгенерированными данными или None при ошибке
        """
        try:
            # Используем OpenRouter клиент
            from ai_service_modules.openrouter_client import OpenRouterClient
            from config import OPENROUTER_API_KEY, OPENROUTER_URL, MODEL_ID, MAX_TOKENS
            
            if not OPENROUTER_API_KEY:
                logger.error("OPENROUTER_API_KEY не настроен")
                return None
            
            client = OpenRouterClient(
                api_key=OPENROUTER_API_KEY,
                api_url=OPENROUTER_URL,
                model_id=MODEL_ID,
                max_tokens=MAX_TOKENS
            )
            
            # Формируем промпт
            user_prompt = f"Создай данные для роли с названием: '{role_name}'"
            
            if world_name:
                user_prompt += f"\nМир: {world_name}"
            elif world_id:
                user_prompt += f"\nМир ID: {world_id}"
            
            user_prompt += "\n\nВерни результат строго в JSON формате."
            
            # Получаем промпт для нужного языка
            system_prompt = self.system_prompts.get(language, self.system_prompts['ru'])
            
            # Генерируем данные
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            
            response = await client.make_request(
                messages=messages,
                temperature=0.8
            )
            
            if not response:
                logger.error("AI не вернул ответ")
                return None
            
            # Закрываем клиент
            await client.close()
            
            # Парсим JSON ответ
            try:
                # Извлекаем JSON из ответа (может быть обернут в ```json```)
                response_text = response.strip()
                if "```json" in response_text:
                    response_text = response_text.split("```json")[1].split("```")[0].strip()
                elif "```" in response_text:
                    response_text = response_text.split("```")[1].split("```")[0].strip()
                
                generated_data = json.loads(response_text)
                
                # Валидация данных
                result = {
                    "description": generated_data.get("description", "")[:500],
                    "user_name": generated_data.get("user_name", "")[:50],
                    "emoji": generated_data.get("emoji", "🎭")[:10],
                    "tone": generated_data.get("tone", "")[:100],
                    "context_hints": generated_data.get("context_hints", "")[:200]
                }
                
                # Проверяем минимальную длину описания
                if len(result["description"]) < 10:
                    logger.warning("Сгенерированное описание слишком короткое")
                    return None
                
                logger.info(f"✅ Сгенерированы данные для роли '{role_name}'")
                return result
                
            except json.JSONDecodeError as e:
                logger.error(f"Ошибка парсинга JSON от AI: {e}")
                logger.error(f"Ответ AI: {response}")
                return None
            
        except Exception as e:
            logger.error(f"Ошибка генерации данных роли через AI: {e}")
            return None
    
    def create_fallback_data(self, role_name: str) -> Dict[str, Any]:
        """
        Создает базовые данные роли без AI (если AI недоступен).
        
        Args:
            role_name: Название роли
            
        Returns:
            Dict с базовыми данными
        """
        return {
            "description": f"Вы играете роль: {role_name}. Воплощайте эту роль в своих действиях и решениях.",
            "user_name": role_name[:30],
            "emoji": "🎭",
            "tone": "нейтральный",
            "context_hints": f"Роль: {role_name}"
        }


# Singleton instance
_generator_instance = None


def get_role_ai_generator() -> CustomRoleAIGenerator:
    """Получает singleton instance генератора"""
    global _generator_instance
    if _generator_instance is None:
        _generator_instance = CustomRoleAIGenerator()
    return _generator_instance
