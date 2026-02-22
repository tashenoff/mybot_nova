"""
Message Detector
Детектор для достижения "Первое сообщение"
"""

from typing import Dict, Any
from .base_detector import BaseDetector
from database import get_db_connection, execute_query
from config import DATABASE_URL, DB_TYPE


class MessageDetector(BaseDetector):
    """Детектор первого сообщения с персонажем"""
    
    def __init__(self):
        super().__init__()
        self.is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
    
    async def check(
        self,
        user_id: int,
        character_id: str,
        context: Dict[str, Any]
    ) -> bool:
        """
        Проверяет является ли это первым сообщением пользователя с персонажем
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            context: Контекст (не используется для этого детектора)
            
        Returns:
            True если это первое сообщение
        """
        # Проверяем количество сообщений пользователя с этим персонажем
        message_count = await self._get_message_count(user_id, character_id)
        
        # Первое сообщение = count равно 1
        result = message_count == 1
        
        self.log_check(
            user_id, 
            character_id, 
            result, 
            f"(messages={message_count})"
        )
        
        return result
    
    async def _get_message_count(self, user_id: int, character_id: str) -> int:
        """Получает количество сообщений пользователя с персонажем"""
        try:
            async with get_db_connection() as conn:
                # Считаем сообщения пользователя в истории с этим персонажем
                row = await execute_query(
                    conn,
                    '''SELECT COUNT(*) as count 
                       FROM chat_history 
                       WHERE user_id = ? AND character_id = ? AND role = 'user' ''',
                    (user_id, character_id),
                    "one"
                )
                
                if row:
                    if self.is_postgresql:
                        return int(row[0]) if row[0] is not None else 0
                    else:
                        return row['count'] if row['count'] is not None else 0
                return 0
        except Exception as e:
            self.log_check(user_id, character_id, False, f"(error: {e})")
            return 999  # Возвращаем большое число чтобы не сработало
