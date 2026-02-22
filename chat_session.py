"""
Модель базовой сессии чата. Разделена из ChatHistory для лучшей организации.
"""
from typing import Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ChatMessage:
    """Структура сообщения в чате"""
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: Optional[datetime] = None
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Преобразует в словарь для API"""
        result = {
            "role": self.role,
            "content": self.content,
            **self.metadata  # Распаковываем все метаданные
        }
        
        # Добавляем timestamp если есть
        if self.timestamp:
            result["timestamp"] = self.timestamp.isoformat() if hasattr(self.timestamp, 'isoformat') else str(self.timestamp)
        
        # Также поддерживаем legacy атрибуты (для обратной совместимости)
        legacy_attrs = ['is_gift', 'gift_name', 'gift_image', 'lewdness_boost', 
                       'is_image', 'image_url', 'image_prompt', 'is_error', 
                       'is_system', 'retry_message', 'generation_time']
        
        for attr in legacy_attrs:
            if hasattr(self, attr) and attr not in self.metadata:
                result[attr] = getattr(self, attr)
        
        return result


@dataclass
class ChatSession:
    """Базовая сессия чата для конкретного пользователя"""
    chat_id: int
    messages: List[ChatMessage] = field(default_factory=list)
    style: str = ""
    last_user_message: Optional[str] = None
    last_bot_message_id: Optional[int] = None
    user_name: Optional[str] = None

    def add_message(self, message: ChatMessage):
        """Добавляет сообщение в историю"""
        self.messages.append(message)
        if message.role == "user":
            self.last_user_message = message.content

    def get_recent_messages(self, max_count: int) -> List[dict]:
        """Возвращает последние сообщения в формате для API"""
        recent = self.messages[-max_count:] if len(self.messages) > max_count else self.messages
        return [msg.to_dict() for msg in recent]

    def clear_history(self):
        """Очищает историю чата"""
        self.messages.clear()

    def remove_last_assistant_message(self):
        """Удаляет последнее сообщение ассистента (для перегенерации)"""
        if self.messages and self.messages[-1].role == "assistant":
            self.messages.pop()
