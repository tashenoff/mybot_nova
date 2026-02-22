"""
Curiosity Detector
Детектор для достижения "Любопытный" (узнал любимое блюдо/хобби персонажа)
"""

from typing import Dict, Any
from .base_detector import BaseDetector
import logging

logger = logging.getLogger(__name__)


class CuriosityDetector(BaseDetector):
    """Детектор изучения информации о персонаже через AI анализ"""
    
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Использует AI для проверки: раскрыл ли персонаж любимое блюдо или хобби
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            context: Должен содержать 'bot_reply', 'user_message', 'ai_service'
            
        Returns:
            True если персонаж раскрыл информацию о еде или хобби
        """
        bot_reply = context.get('bot_reply', '')
        user_message = context.get('user_message', '')
        ai_service = context.get('ai_service')
        
        if not ai_service or not bot_reply or not user_message:
            self.log_check(user_id, character_id, False, "(missing context)")
            return False
        
        # AI промпт для анализа
        analysis_prompt = f"""Analyze this conversation:
User: {user_message}
Character: {bot_reply}

Did the character reveal their FAVORITE FOOD or HOBBY/INTEREST?
Answer ONLY 'yes' or 'no'.

Examples of YES:
- "I love sashimi" (favorite food)
- "I enjoy reading books" (hobby)
- "My favorite dish is pasta" (favorite food)

Examples of NO:
- General conversation
- Mentions food but not as favorite
- Talks about activities without saying they enjoy them"""

        try:
            # Используем AI client для анализа
            messages = [{"role": "user", "content": analysis_prompt}]
            answer = await ai_service.api_client.make_request(
                messages=messages,
                temperature=0.1,
                model_settings={'max_tokens': 10}
            )
            
            if not answer:
                self.log_check(user_id, character_id, False, "(no AI response)")
                return False
            
            answer = answer.strip().lower()
            result = 'yes' in answer
            
            self.log_check(
                user_id, 
                character_id, 
                result, 
                f"(AI: {answer})"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"AI analysis error in CuriosityDetector: {e}")
            self.log_check(user_id, character_id, False, f"(error: {e})")
            return False
