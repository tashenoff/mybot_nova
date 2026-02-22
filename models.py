"""
Модели данных для бота Venice AI. Рефакторированные модели с разделением ответственностей.
Поддержка разделения по ролям (alpha/omega, detective/yakuza и т.д.)
"""
from typing import Dict, Optional, List
from chat_session import ChatSession, ChatMessage
from chat_states import CharacterState, GameState, UserState, MediaState, MemoryState
from context_keys import get_character_context_key
import logging

logger = logging.getLogger(__name__)


class ChatHistory(ChatSession):
    """Рефакторированная ChatHistory, использующая композицию отдельных состояний"""

    def __init__(self, chat_id: int, style: str = "", messages: list = None, **kwargs):
        # Разрешить передачу messages как kwargs для обратной совместимости
        if messages is not None:
            super().__init__(chat_id, messages if isinstance(messages, list) else [], style=style)
        else:
            super().__init__(chat_id, style=style)

        if kwargs.get('messages'):
            self.messages = kwargs['messages']

        # Композиция отдельных состояний
        self.character_state = CharacterState()
        self.game_state = GameState()
        self.user_state = UserState()
        self.media_state = MediaState()
        self.memory_state = MemoryState()

        # Инициализация свойств из kwargs для обратной совместимости
        for attr, states in [
            ('active_character', 'character_state'),
            ('active_scene_id', 'character_state'),
            ('pending_scene_id', 'character_state'),
            ('user_style_override', 'character_state'),
            ('character_dynamic_history', 'character_state'),
            ('active_game_mode_id', 'game_state'),
            ('riddle_index', 'game_state'),
            ('trust_level', 'game_state'),
            ('history_generation_status', 'game_state'),
            ('lewdness_level', 'user_state'),
            ('user_set_lewdness', 'user_state'),
            ('image_generation_counter', 'media_state'),
            ('pending_image_prompt', 'media_state'),
            ('pending_quick_replies', 'media_state'),
            ('bot_data', 'media_state'),
        ]:
            state_obj = getattr(self, states)
            if attr in kwargs and hasattr(state_obj, attr):
                setattr(state_obj, attr.replace('_state', ''), kwargs[attr])
            elif attr in kwargs:
                setattr(self, attr, kwargs[attr])

        # 🔧 ИСПРАВЛЕНИЕ: Специальная обработка memory-related полей
        # memory_states и messages_by_character требуют особого подхода
        if 'memory_states' in kwargs:
            self.memory_state.memory_states = kwargs['memory_states']
            logger.info(f"🔧 [MODELS] Установлен memory_states с ключами: {list(kwargs['memory_states'].keys()) if kwargs['memory_states'] else []}")
        
        if 'messages_by_character' in kwargs:
            self.memory_state.messages_by_character = kwargs['messages_by_character']

        self._style = style or kwargs.get('style', "")

    @property
    def style(self) -> str:
        return self._style

    @style.setter
    def style(self, value: str):
        self._style = value

    @property
    def active_character(self):
        return self.character_state.active_character

    @active_character.setter
    def active_character(self, value):
        self.character_state.active_character = value

    @property
    def active_scene_id(self):
        return self.character_state.active_scene_id

    @active_scene_id.setter
    def active_scene_id(self, value):
        self.character_state.active_scene_id = value

    @property
    def pending_scene_id(self):
        return self.character_state.pending_scene_id

    @pending_scene_id.setter
    def pending_scene_id(self, value):
        self.character_state.pending_scene_id = value

    @property
    def user_style_override(self):
        return self.character_state.user_style_override

    @user_style_override.setter
    def user_style_override(self, value):
        self.character_state.user_style_override = value

    @property
    def character_dynamic_history(self):
        return self.character_state.character_dynamic_history

    @character_dynamic_history.setter
    def character_dynamic_history(self, value):
        self.character_state.character_dynamic_history = value

    @property
    def pending_scene_unlock(self):
        return self.character_state.pending_scene_unlock

    @pending_scene_unlock.setter
    def pending_scene_unlock(self, value):
        self.character_state.pending_scene_unlock = value

    @property
    def previous_location_scene_id(self):
        return self.character_state.previous_location_scene_id

    @previous_location_scene_id.setter
    def previous_location_scene_id(self, value):
        self.character_state.previous_location_scene_id = value

    @property
    def active_game_mode_id(self):
        return self.game_state.active_game_mode_id

    @active_game_mode_id.setter
    def active_game_mode_id(self, value):
        self.game_state.active_game_mode_id = value

    @property
    def riddle_index(self):
        return self.game_state.riddle_index

    @riddle_index.setter
    def riddle_index(self, value):
        self.game_state.riddle_index = value

    @property
    def trust_level(self):
        return self.game_state.trust_level

    @trust_level.setter
    def trust_level(self, value):
        self.game_state.trust_level = value

    @property
    def history_generation_status(self):
        return self.game_state.history_generation_status

    @history_generation_status.setter
    def history_generation_status(self, value):
        self.game_state.history_generation_status = value

    @property
    def lewdness_level(self):
        return self.user_state.lewdness_level

    @lewdness_level.setter
    def lewdness_level(self, value):
        self.user_state.lewdness_level = value

    @property
    def user_set_lewdness(self):
        return self.user_state.user_set_lewdness

    @user_set_lewdness.setter
    def user_set_lewdness(self, value):
        self.user_state.user_set_lewdness = value

    @property
    def user_role(self):
        return self.user_state.user_role

    @user_role.setter
    def user_role(self, value):
        self.user_state.user_role = value

    @property
    def lewdness_history(self):
        """Возвращает историю lewdness из memory_states"""
        return self.memory_states.get('lewdness_history', [])

    @lewdness_history.setter
    def lewdness_history(self, value):
        """Сохраняет историю lewdness в memory_states"""
        self.memory_states['lewdness_history'] = value

    @property
    def image_generation_counter(self):
        return self.media_state.image_generation_counter

    @image_generation_counter.setter
    def image_generation_counter(self, value):
        self.media_state.image_generation_counter = value

    @property
    def pending_image_prompt(self):
        return self.media_state.pending_image_prompt

    @pending_image_prompt.setter
    def pending_image_prompt(self, value):
        self.media_state.pending_image_prompt = value

    @property
    def bot_data(self):
        return self.media_state.bot_data

    @bot_data.setter
    def bot_data(self, value):
        self.media_state.bot_data = value

    @property
    def pending_quick_replies(self):
        return self.media_state.pending_quick_replies

    @pending_quick_replies.setter
    def pending_quick_replies(self, value):
        self.media_state.pending_quick_replies = value

    @property
    def memory_states(self):
        return self.memory_state.memory_states

    @memory_states.setter
    def memory_states(self, value):
        self.memory_state.memory_states = value

    @property
    def messages_by_character(self):
        return self.memory_state.messages_by_character

    @messages_by_character.setter
    def messages_by_character(self, value):
        self.memory_state.messages_by_character = value

    def add_message(self, message: ChatMessage, role_id: Optional[str] = None):
        """
        Добавляет сообщение в историю с учетом роли пользователя.
        
        Args:
            message: Сообщение для добавления
            role_id: ID роли пользователя (опционально, если не передан - используется current_role_id)
        """
        super().add_message(message)

        # Также добавляем в специализированную историю по персонажу + роли
        if self.active_character:
            char_id = self.active_character.get('id', 'default')
            
            # Если role_id не передан, используем current_role_id
            if role_id is None and hasattr(self, 'current_role_id'):
                role_id = self.current_role_id
                print(f"🔑 [MODELS] add_message: Использую current_role_id={role_id} из chat_history", flush=True)
            
            # Создаем контекстный ключ с учетом роли
            context_key = get_character_context_key(char_id, role_id)

            # Инициализируем список если нужно
            if context_key not in self.messages_by_character:
                self.messages_by_character[context_key] = []

            # Добавляем сообщение в историю персонажа
            self.messages_by_character[context_key].append(message)
            
            print(f"💬 [MODELS] Сообщение добавлено в context_key='{context_key}', всего: {len(self.messages_by_character[context_key])}")

    def get_recent_messages(self, max_count: int, role_id: Optional[str] = None) -> list:
        """
        Возвращает последние сообщения текущего персонажа с учетом роли.
        
        Args:
            max_count: Максимальное количество сообщений
            role_id: ID роли пользователя (опционально, если не передан - используется current_role_id)
            
        Returns:
            list: Список сообщений в формате dict
        """
        if self.active_character:
            char_id = self.active_character.get('id', 'default')
            
            # Если role_id не передан, используем current_role_id
            if role_id is None and hasattr(self, 'current_role_id'):
                role_id = self.current_role_id
                print(f"🔑 [MODELS] Использую current_role_id={role_id} из chat_history", flush=True)
            
            # Создаем контекстный ключ с учетом роли
            context_key = get_character_context_key(char_id, role_id)

            # Получаем сообщения для данного контекста
            char_messages = self.messages_by_character.get(context_key, self.messages)

            recent = char_messages[-max_count:] if len(char_messages) > max_count else char_messages
            print(f"📥 [MODELS] Загружено {len(recent)} сообщений для context_key='{context_key}'", flush=True)
            return [msg.to_dict() for msg in recent]
        else:
            return super().get_recent_messages(max_count)

    def clear_history(self):
        """Очищает историю чата"""
        super().clear_history()
        self.memory_state.messages_by_character.clear()

    def remove_last_assistant_message(self, role_id: Optional[str] = None):
        """
        Удаляет последнее сообщение ассистента текущего персонажа с учетом роли.
        
        Args:
            role_id: ID роли пользователя (опционально, если не передан - используется current_role_id)
        """
        # Удаляем из общего списка
        super().remove_last_assistant_message()

        # Удаляем из специализированной истории персонажа
        if self.active_character:
            char_id = self.active_character.get('id', 'default')
            
            # Если role_id не передан, используем current_role_id
            if role_id is None and hasattr(self, 'current_role_id'):
                role_id = self.current_role_id
                print(f"🔑 [MODELS] remove_last_assistant_message: Использую current_role_id={role_id} из chat_history", flush=True)
            
            # Создаем контекстный ключ с учетом роли
            context_key = get_character_context_key(char_id, role_id)

            if context_key in self.messages_by_character:
                char_messages = self.messages_by_character[context_key]
                if char_messages and char_messages[-1].role == "assistant":
                    removed_msg = char_messages.pop()
                    print(f"🗑️ [MODELS] Удалено сообщение ассистента из context_key='{context_key}'")


class ChatManager:
    """Менеджер для управления чатами"""

    def __init__(self):
        self.chats: Dict[int, ChatHistory] = {}
    
    def get_chat(self, chat_id: int, default_style: str) -> ChatHistory:
        """Получает или создает чат для пользователя"""
        if chat_id not in self.chats:
            self.chats[chat_id] = ChatHistory(
                chat_id=chat_id,
                messages=[],
                style=default_style
            )
        return self.chats[chat_id]
    
    def clear_chat(self, chat_id: int):
        """Очищает чат пользователя"""
        if chat_id in self.chats:
            del self.chats[chat_id]
    
    def set_style(self, chat_id: int, style: str):
        """Устанавливает стиль для чата, создавая его при необходимости"""
        if chat_id not in self.chats:
            self.chats[chat_id] = ChatHistory(
                chat_id=chat_id,
                messages=[],
                style=style
            )
        else:
            self.chats[chat_id].style = style
            self.chats[chat_id].clear_history()
    
    def get_all_chats(self) -> Dict[int, ChatHistory]:
        """Возвращает все чаты"""
        return self.chats.copy()
