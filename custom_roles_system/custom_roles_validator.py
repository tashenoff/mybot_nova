"""
Валидатор для кастомных ролей.
Выполняет только техническую валидацию (длина полей, лимиты).
"""

import logging
import json
import os
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class RoleValidator:
    """Валидатор для кастомных ролей"""
    
    def __init__(self):
        self._load_config()
    
    def _load_config(self):
        """Загружает конфигурацию валидации"""
        try:
            config_path = os.path.join(os.path.dirname(__file__), 'config', 'custom_roles_config.json')
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                self.settings = config.get('settings', {})
                self.validation = config.get('validation', {})
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            # Дефолтные значения
            self.settings = {
                'max_roles_per_user': 5,
                'max_name_length': 50,
                'max_description_length': 500,
                'max_tone_length': 100,
                'max_context_hints_length': 200
            }
            self.validation = {
                'min_name_length': 2,
                'min_description_length': 10
            }
    
    def validate_role_name(self, name: str) -> Tuple[bool, Optional[str]]:
        """
        Валидирует название роли.
        
        Returns:
            Tuple[bool, Optional[str]]: (валидно, сообщение об ошибке)
        """
        if not name or not name.strip():
            return False, "Название роли не может быть пустым"
        
        name = name.strip()
        
        if len(name) < self.validation.get('min_name_length', 2):
            return False, f"Название роли слишком короткое (мин. {self.validation.get('min_name_length', 2)} символа)"
        
        if len(name) > self.settings.get('max_name_length', 50):
            return False, f"Название роли слишком длинное (макс. {self.settings.get('max_name_length', 50)} символов)"
        
        return True, None
    
    def validate_description(self, description: str) -> Tuple[bool, Optional[str]]:
        """Валидирует описание роли"""
        if not description or not description.strip():
            return False, "Описание роли не может быть пустым"
        
        description = description.strip()
        
        if len(description) < self.validation.get('min_description_length', 10):
            return False, f"Описание слишком короткое (мин. {self.validation.get('min_description_length', 10)} символов)"
        
        if len(description) > self.settings.get('max_description_length', 500):
            return False, f"Описание слишком длинное (макс. {self.settings.get('max_description_length', 500)} символов)"
        
        return True, None
    
    def validate_tone(self, tone: Optional[str]) -> Tuple[bool, Optional[str]]:
        """Валидирует тон роли (опционально)"""
        if not tone:
            return True, None  # Тон опционален
        
        tone = tone.strip()
        
        if len(tone) > self.settings.get('max_tone_length', 100):
            return False, f"Тон слишком длинный (макс. {self.settings.get('max_tone_length', 100)} символов)"
        
        return True, None
    
    def validate_context_hints(self, context_hints: Optional[str]) -> Tuple[bool, Optional[str]]:
        """Валидирует контекстные подсказки (опционально)"""
        if not context_hints:
            return True, None  # Опционально
        
        context_hints = context_hints.strip()
        
        if len(context_hints) > self.settings.get('max_context_hints_length', 200):
            return False, f"Контекст слишком длинный (макс. {self.settings.get('max_context_hints_length', 200)} символов)"
        
        return True, None
    
    def validate_emoji(self, emoji: Optional[str]) -> Tuple[bool, Optional[str]]:
        """Валидирует эмодзи (опционально)"""
        if not emoji:
            return True, None  # Эмодзи опционально
        
        emoji = emoji.strip()
        
        if len(emoji) > 10:  # Эмодзи не должно быть слишком длинным
            return False, "Эмодзи слишком длинное"
        
        return True, None
    
    async def validate_role_limits(self, user_id: int, world_id: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        Проверяет, не превысил ли пользователь лимит ролей.
        
        Returns:
            Tuple[bool, Optional[str]]: (можно создать, сообщение об ошибке)
        """
        from .custom_roles_repository import CustomRoleRepository
        
        repository = CustomRoleRepository()
        count = await repository.count_user_roles(user_id, world_id)
        
        max_roles = self.settings.get('max_roles_per_user', 5)
        
        if count >= max_roles:
            return False, f"Достигнут лимит ролей ({max_roles}). Удалите старую роль, чтобы создать новую."
        
        return True, None
    
    def validate_all(
        self,
        name: str,
        description: str,
        emoji: Optional[str] = None,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Валидирует все поля роли.
        
        Returns:
            Tuple[bool, Optional[str]]: (все валидно, первая ошибка если есть)
        """
        # Проверяем название
        valid, error = self.validate_role_name(name)
        if not valid:
            return False, error
        
        # Проверяем описание
        valid, error = self.validate_description(description)
        if not valid:
            return False, error
        
        # Проверяем эмодзи
        valid, error = self.validate_emoji(emoji)
        if not valid:
            return False, error
        
        # Проверяем тон
        valid, error = self.validate_tone(tone)
        if not valid:
            return False, error
        
        # Проверяем контекст
        valid, error = self.validate_context_hints(context_hints)
        if not valid:
            return False, error
        
        return True, None
