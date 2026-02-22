"""
Message Count Detector
Детектор для достижения "Болтун" (100 сообщений персонажу)
"""

from typing import Dict, Any
from .base_detector import BaseDetector
import logging

logger = logging.getLogger(__name__)


class MessageCountDetector(BaseDetector):
    """Детектор подсчета сообщений персонажу"""
    
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Проверяет достиг ли пользователь 100 сообщений с персонажем
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            context: Должен содержать 'chat_history' с messages
            
        Returns:
            True если отправлено 100+ сообщений
        """
        chat_history = context.get('chat_history')
        
        if not chat_history or not hasattr(chat_history, 'messages'):
            self.log_check(user_id, character_id, False, "(no chat_history)")
            return False
        
        # Считаем только сообщения пользователя
        user_messages = [msg for msg in chat_history.messages if msg.role == "user"]
        message_count = len(user_messages)
        
        result = message_count >= 100
        
        self.log_check(
            user_id, 
            character_id, 
            result, 
            f"({message_count}/100 messages)"
        )
        
        return result
