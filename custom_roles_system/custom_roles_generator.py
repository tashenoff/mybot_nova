"""
Генератор событий для кастомных ролей.
Использует AI для создания персонализированных событий на основе описания роли.
"""

import logging
import json
import os
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class CustomRoleEventGenerator:
    """Генератор событий для кастомных ролей через AI"""
    
    def __init__(self):
        self._load_config()
    
    def _load_config(self):
        """Загружает конфигурацию AI промптов"""
        try:
            config_path = os.path.join(os.path.dirname(__file__), 'config', 'custom_roles_config.json')
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                self.ai_prompts = config.get('ai_prompts', {})
                self.default_categories = config.get('default_categories', [])
                self.settings = config.get('settings', {})
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            self.ai_prompts = {}
            self.default_categories = []
            self.settings = {}
    
    def _get_category_for_lewdness(self, lewdness_level: int) -> Optional[Dict[str, Any]]:
        """Определяет категорию события на основе lewdness уровня"""
        for category in self.default_categories:
            lewdness_range = category.get('lewdness_range', [0, 100])
            if lewdness_range[0] <= lewdness_level < lewdness_range[1]:
                return category
        
        # Дефолтная категория если не нашли
        return self.default_categories[0] if self.default_categories else None
    
    def build_event_prompt(
        self,
        role_name: str,
        role_description: str,
        category: Dict[str, Any],
        lewdness_level: int,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> str:
        """
        Строит промпт для AI генерации события.
        
        Args:
            role_name: Название роли
            role_description: Описание роли
            category: Категория события
            lewdness_level: Уровень откровенности
            tone: Тон роли (опционально)
            context_hints: Контекстные подсказки (опционально)
            
        Returns:
            str: Готовый промпт для AI
        """
        template = self.ai_prompts.get('event_generation_template', '')
        
        # Подставляем значения в шаблон
        prompt = template.format(
            role_name=role_name,
            role_description=role_description,
            tone=tone or 'нейтральный',
            context_hints=context_hints or 'общий мир',
            category=category.get('name', 'Общее'),
            lewdness_level=lewdness_level
        )
        
        return prompt
    
    async def generate_event(
        self,
        role: Dict[str, Any],
        lewdness_level: int
    ) -> Optional[Dict[str, Any]]:
        """
        Генерирует событие для кастомной роли через AI.
        
        Args:
            role: Данные кастомной роли
            lewdness_level: Текущий уровень откровенности
            
        Returns:
            Dict: Сгенерированное событие или None
        """
        if not self.settings.get('ai_generation_enabled', True):
            logger.warning("AI генерация событий отключена в конфигурации")
            return None
        
        # Определяем категорию
        category = self._get_category_for_lewdness(lewdness_level)
        if not category:
            logger.error("Не удалось определить категорию для lewdness={lewdness_level}")
            return None
        
        # Строим промпт
        prompt = self.build_event_prompt(
            role_name=role.get('name', 'Роль'),
            role_description=role.get('description', ''),
            category=category,
            lewdness_level=lewdness_level,
            tone=role.get('tone'),
            context_hints=role.get('context_hints')
        )
        
        try:
            # Используем существующий AI сервис
            from ai_service_modules.base_api_client import get_available_client
            
            client = get_available_client()
            if not client:
                logger.error("AI клиент недоступен")
                return None
            
            # Системный промпт
            system_prompt = self.ai_prompts.get('event_generation_system', 'Ты помощник для генерации событий.')
            
            # Генерируем событие
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            response = await client.generate_completion(
                messages=messages,
                max_tokens=150,
                temperature=0.8
            )
            
            if not response:
                logger.error("AI не вернул ответ")
                return None
            
            # Парсим ответ AI
            event_description = response.strip()
            
            # Формируем событие
            event = {
                'category_id': category.get('id'),
                'category_name': category.get('name'),
                'category_emoji': category.get('emoji'),
                'event_title': f"{role.get('name', 'Роль')}: {category.get('name', 'Событие')}",
                'event_description': event_description,
                'lewdness_level': lewdness_level
            }
            
            logger.info(f"✅ Сгенерировано событие для роли '{role.get('name')}'")
            return event
            
        except Exception as e:
            logger.error(f"Ошибка генерации события через AI: {e}")
            return None
    
    def create_fallback_event(
        self,
        role: Dict[str, Any],
        lewdness_level: int
    ) -> Dict[str, Any]:
        """
        Создает резервное событие без AI (если AI недоступен).
        
        Args:
            role: Данные кастомной роли
            lewdness_level: Текущий уровень откровенности
            
        Returns:
            Dict: Базовое событие
        """
        category = self._get_category_for_lewdness(lewdness_level)
        if not category:
            category = {
                'id': 'general',
                'name': 'Общее',
                'emoji': '📌'
            }
        
        # Создаем простое событие на основе описания роли
        description = f"Вы, {role.get('name', 'в своей роли')}, сталкиваетесь с событием категории '{category.get('name')}'. {role.get('description', '')[:100]}"
        
        return {
            'category_id': category.get('id'),
            'category_name': category.get('name'),
            'category_emoji': category.get('emoji'),
            'event_title': f"{role.get('name', 'Роль')}: {category.get('name', 'Событие')}",
            'event_description': description,
            'lewdness_level': lewdness_level
        }
