"""
Система кастомных ролей пользователя.

Позволяет пользователям создавать собственные роли с уникальными описаниями,
которые используются для генерации персонализированного контента и событий.
"""

from .custom_roles_manager import CustomRolesManager, get_custom_roles_manager

__all__ = ['CustomRolesManager', 'get_custom_roles_manager']
