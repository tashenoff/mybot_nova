"""
Отдельные модели состояния чата. Разделены из ChatHistory для лучшего разделения ответственностей.
"""
from typing import Dict, Optional, List
from dataclasses import dataclass, field


@dataclass
class CharacterState:
    """Состояние выбранного персонажа"""
    active_character: Optional[Dict] = None
    active_scene_id: Optional[str] = None
    pending_scene_id: Optional[str] = None
    character_dynamic_history: Optional[str] = None
    user_style_override: Optional[str] = None
    # Для автопереходов между сценами
    pending_scene_unlock: Optional[str] = None  # ID разблокированной сцены для предложения перехода
    previous_location_scene_id: Optional[str] = None  # ID последней локации (для возврата после событий)


@dataclass
class GameState:
    """Игровые режимы и состояния"""
    active_game_mode_id: Optional[str] = None
    riddle_index: int = 0
    trust_level: int = 0
    history_generation_status: Optional[str] = None


@dataclass
class UserState:
    """Пользовательские настройки и предпочтения"""
    lewdness_level: int = 0
    user_set_lewdness: bool = False
    user_role: str = ""  # Роль пользователя в мире (например, "detective", "yakuza")
    lewdness_history: List[Dict] = field(default_factory=list)  # История изменений lewdness


@dataclass
class MediaState:
    """Состояние медиа (изображения, генерация)"""
    image_generation_counter: int = 0
    pending_image_prompt: Optional[str] = None
    pending_quick_replies: Optional[Dict] = None  # Сохраненные варианты быстрых ответов
    bot_data: Dict[str, any] = field(default_factory=dict)


@dataclass
class MemoryState:
    """Состояние LangChain memory"""
    memory_states: Dict[str, dict] = field(default_factory=dict)  # {character_id: memory_state}
    messages_by_character: Dict[str, List] = field(default_factory=dict)  # Раздельная история для каждого персонажа
