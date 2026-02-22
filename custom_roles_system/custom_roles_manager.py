"""
Центральный менеджер для управления кастомными ролями.
Координирует работу Repository, Validator и Generator.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple

from .custom_roles_repository import CustomRoleRepository
from .custom_roles_validator import RoleValidator
from .custom_roles_generator import CustomRoleEventGenerator

logger = logging.getLogger(__name__)


class CustomRolesManager:
    """Центральный менеджер кастомных ролей"""
    
    def __init__(self):
        self.repository = CustomRoleRepository()
        self.validator = RoleValidator()
        self.generator = CustomRoleEventGenerator()
    
    async def create_role(
        self,
        user_id: int,
        world_id: str,
        name: str,
        description: str,
        user_name: Optional[str] = None,
        emoji: Optional[str] = None,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Создает новую кастомную роль.
        
        Args:
            user_id: ID пользователя
            world_id: ID мира
            name: Название роли
            description: Описание роли
            emoji: Эмодзи роли (опционально)
            tone: Тон роли (опционально)
            context_hints: Контекстные подсказки (опционально)
            
        Returns:
            Tuple[bool, Optional[str], Optional[str]]: (успех, role_id или None, сообщение об ошибке)
        """
        try:
            # 1. Валидация полей
            valid, error = self.validator.validate_all(
                name=name,
                description=description,
                emoji=emoji,
                tone=tone,
                context_hints=context_hints
            )
            
            if not valid:
                logger.warning(f"Валидация не прошла: {error}")
                return False, None, error
            
            # 2. Проверка лимитов
            can_create, error = await self.validator.validate_role_limits(user_id, world_id)
            if not can_create:
                logger.warning(f"Превышен лимит ролей: {error}")
                return False, None, error
            
            # 3. Создание в БД
            role_id = await self.repository.create(
                user_id=user_id,
                world_id=world_id,
                name=name.strip(),
                description=description.strip(),
                user_name=user_name.strip() if user_name else None,
                emoji=emoji.strip() if emoji else None,
                tone=tone.strip() if tone else None,
                context_hints=context_hints.strip() if context_hints else None
            )
            
            logger.info(f"✅ Создана кастомная роль {role_id} для user={user_id}")
            return True, role_id, None
            
        except Exception as e:
            logger.error(f"Ошибка создания роли: {e}")
            return False, None, f"Ошибка сервера: {str(e)}"
    
    async def get_role(self, role_id: str) -> Optional[Dict[str, Any]]:
        """Получает роль по ID"""
        try:
            return await self.repository.get_by_id(role_id)
        except Exception as e:
            logger.error(f"Ошибка получения роли {role_id}: {e}")
            return None
    
    async def get_user_roles(
        self,
        user_id: int,
        world_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Получает список ролей пользователя.
        
        Args:
            user_id: ID пользователя
            world_id: Фильтр по миру (опционально)
            
        Returns:
            List: Список ролей
        """
        try:
            return await self.repository.get_user_roles(
                user_id=user_id,
                world_id=world_id,
                active_only=True
            )
        except Exception as e:
            logger.error(f"Ошибка получения ролей пользователя {user_id}: {e}")
            return []
    
    async def update_role(
        self,
        role_id: str,
        name: Optional[str] = None,
        user_name: Optional[str] = None,
        emoji: Optional[str] = None,
        description: Optional[str] = None,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Обновляет существующую роль.
        
        Returns:
            Tuple[bool, Optional[str]]: (успех, сообщение об ошибке)
        """
        try:
            # Валидация только переданных полей
            if name is not None:
                valid, error = self.validator.validate_role_name(name)
                if not valid:
                    return False, error
            
            if description is not None:
                valid, error = self.validator.validate_description(description)
                if not valid:
                    return False, error
            
            if emoji is not None:
                valid, error = self.validator.validate_emoji(emoji)
                if not valid:
                    return False, error
            
            if tone is not None:
                valid, error = self.validator.validate_tone(tone)
                if not valid:
                    return False, error
            
            if context_hints is not None:
                valid, error = self.validator.validate_context_hints(context_hints)
                if not valid:
                    return False, error
            
            # Обновление в БД
            success = await self.repository.update(
                role_id=role_id,
                name=name.strip() if name else None,
                user_name=user_name.strip() if user_name else None,
                emoji=emoji.strip() if emoji else None,
                description=description.strip() if description else None,
                tone=tone.strip() if tone else None,
                context_hints=context_hints.strip() if context_hints else None
            )
            
            if success:
                logger.info(f"✅ Обновлена роль {role_id}")
                return True, None
            else:
                return False, "Не удалось обновить роль"
                
        except Exception as e:
            logger.error(f"Ошибка обновления роли {role_id}: {e}")
            return False, f"Ошибка сервера: {str(e)}"
    
    async def delete_role(self, role_id: str) -> Tuple[bool, Optional[str]]:
        """
        Удаляет роль (мягкое удаление - деактивация).
        
        Returns:
            Tuple[bool, Optional[str]]: (успех, сообщение об ошибке)
        """
        try:
            success = await self.repository.deactivate(role_id)
            
            if success:
                logger.info(f"✅ Деактивирована роль {role_id}")
                return True, None
            else:
                return False, "Не удалось удалить роль"
                
        except Exception as e:
            logger.error(f"Ошибка удаления роли {role_id}: {e}")
            return False, f"Ошибка сервера: {str(e)}"
    
    async def generate_role_event(
        self,
        role_id: str,
        lewdness_level: int
    ) -> Optional[Dict[str, Any]]:
        """
        Генерирует событие для кастомной роли.
        
        Args:
            role_id: ID кастомной роли
            lewdness_level: Текущий уровень откровенности
            
        Returns:
            Dict: Сгенерированное событие или None
        """
        try:
            # Получаем роль
            role = await self.repository.get_by_id(role_id)
            if not role:
                logger.error(f"Роль {role_id} не найдена")
                return None
            
            if not role.get('is_active', False):
                logger.warning(f"Роль {role_id} неактивна")
                return None
            
            # Генерируем событие через AI
            event = await self.generator.generate_event(
                role=role,
                lewdness_level=lewdness_level
            )
            
            # Если AI не сработал, используем fallback
            if not event:
                logger.warning(f"AI генерация не удалась, использую fallback для роли {role_id}")
                event = self.generator.create_fallback_event(
                    role=role,
                    lewdness_level=lewdness_level
                )
            
            return event
            
        except Exception as e:
            logger.error(f"Ошибка генерации события для роли {role_id}: {e}")
            return None
    
    async def is_custom_role(self, role_id: str) -> bool:
        """Проверяет, является ли роль кастомной"""
        return role_id.startswith('custom_role_')
    
    async def get_role_for_user_and_world(
        self,
        user_id: int,
        world_id: str,
        role_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Получает роль для конкретного пользователя и мира.
        Проверяет, что роль принадлежит пользователю.
        
        Args:
            user_id: ID пользователя
            world_id: ID мира
            role_id: ID роли
            
        Returns:
            Dict: Данные роли или None
        """
        try:
            # Если это не кастомная роль, возвращаем None
            if not await self.is_custom_role(role_id):
                return None
            
            role = await self.repository.get_by_id(role_id)
            if not role:
                return None
            
            # Проверяем принадлежность
            if role.get('user_id') != user_id or role.get('world_id') != world_id:
                logger.warning(f"Роль {role_id} не принадлежит user={user_id}, world={world_id}")
                return None
            
            if not role.get('is_active', False):
                logger.warning(f"Роль {role_id} неактивна")
                return None
            
            return role
            
        except Exception as e:
            logger.error(f"Ошибка получения роли {role_id}: {e}")
            return None


# Singleton instance
_custom_roles_manager = None

def get_custom_roles_manager() -> CustomRolesManager:
    """Возвращает singleton instance менеджера"""
    global _custom_roles_manager
    if _custom_roles_manager is None:
        _custom_roles_manager = CustomRolesManager()
    return _custom_roles_manager
