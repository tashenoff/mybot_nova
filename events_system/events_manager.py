"""
Менеджер событий - управление и хранение событий для ролей
"""
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid
import asyncio

logger = logging.getLogger(__name__)


class EventsManager:
    """Менеджер для управления событиями ролей"""
    
    def __init__(self):
        # Хранилище событий в памяти (chat_id -> список событий)
        # DEPRECATED: Теперь события хранятся в БД, память используется как кеш
        self.events_storage: Dict[int, List[Dict[str, Any]]] = {}
        # Счетчик событий за сессию (chat_id -> count)
        self.events_count: Dict[int, int] = {}
        # НОВОЕ: Хранилище сцен где уже было событие (chat_id -> set of scene_ids)
        # Для режима "scene_once" - 1 событие на сцену
        self.scenes_with_events: Dict[int, set] = {}
        
    def create_event(
        self,
        chat_id: int,
        role_id: str,
        character_id: str,
        event_data: Dict[str, str],
        lewdness_level: int,
        scene_id: str = None,
        category_id: str = None,
        category_name: str = None,
        category_emoji: str = None
    ) -> Dict[str, Any]:
        """
        Создает новое событие и сохраняет его в БД
        
        Args:
            chat_id: ID чата
            role_id: ID роли
            character_id: ID персонажа
            event_data: Данные события от AI (marker, title, description, mention_text)
            lewdness_level: Уровень lewdness на момент генерации
            scene_id: ID текущей сцены (опционально)
            category_id: ID категории события (опционально)
            category_name: Название категории (опционально)
            category_emoji: Эмодзи категории (опционально)
            
        Returns:
            Dict: Полное событие с метаданными
        """
        event_id = str(uuid.uuid4())
        event = {
            'id': event_id,
            'chat_id': chat_id,
            'role_id': role_id,
            'character_id': character_id,
            'scene_id': scene_id,
            'category_id': category_id,
            'category_name': category_name,
            'category_emoji': category_emoji,
            'event_marker': event_data.get('event_marker', ''),
            'event_title': event_data.get('event_title', ''),
            'event_description': event_data.get('event_description', ''),
            'lewdness_level': lewdness_level,
            'created_at': datetime.now().isoformat(),
            'is_read': False,
            'mentioned_in_chat': False
        }
        
        # Добавляем в кеш памяти для быстрого доступа
        if chat_id not in self.events_storage:
            self.events_storage[chat_id] = []
        self.events_storage[chat_id].append(event)
        
        # Увеличиваем счетчик
        if chat_id not in self.events_count:
            self.events_count[chat_id] = 0
        self.events_count[chat_id] += 1
        
        # 🎬 Помечаем сцену как имеющую событие (для режима scene_once)
        if scene_id:
            self.mark_scene_with_event(chat_id, scene_id)
        
        # 💾 Сохраняем в БД асинхронно
        try:
            from database import save_event_to_db
            
            # Запускаем асинхронное сохранение в БД
            asyncio.create_task(save_event_to_db(
                event_id=event_id,
                user_id=chat_id,
                character_id=character_id,
                role_id=role_id,
                scene_id=scene_id,
                category_id=category_id,
                category_name=category_name,
                category_emoji=category_emoji,
                event_marker=event['event_marker'],
                event_title=event['event_title'],
                event_description=event['event_description'],
                lewdness_level=lewdness_level
            ))
            logger.info(f"✅ Событие {event_id} создано и отправлено на сохранение в БД")
        except Exception as e:
            logger.error(f"❌ Ошибка при сохранении события в БД: {e}")
        
        logger.info(f"✅ Создано событие {event['id']} для чата {chat_id}, роль {role_id}")
        return event
    
    def get_events_count(self, chat_id: int) -> int:
        """Возвращает количество событий за текущую сессию"""
        return self.events_count.get(chat_id, 0)
    
    def get_events_count_by_category(self, chat_id: int, category: str) -> int:
        """
        Возвращает количество событий для определенной категории lewdness
        
        Args:
            chat_id: ID чата
            category: Категория ('low', 'medium', 'high')
            
        Returns:
            int: Количество событий в категории
        """
        events = self.events_storage.get(chat_id, [])
        
        # Определяем диапазоны lewdness для категорий (как в config)
        thresholds = {
            'low': [0, 39],
            'medium': [40, 79],
            'high': [80, 100]
        }
        
        if category not in thresholds:
            return 0
        
        min_lew, max_lew = thresholds[category]
        count = sum(1 for e in events if min_lew <= e.get('lewdness_level', 0) <= max_lew)
        
        return count
    
    def get_chat_events(self, chat_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Возвращает события для чата
        
        Args:
            chat_id: ID чата
            limit: Максимальное количество событий
            
        Returns:
            List: Список событий
        """
        events = self.events_storage.get(chat_id, [])
        return events[-limit:] if len(events) > limit else events
    
    def get_event_by_id(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Возвращает событие по ID"""
        for chat_events in self.events_storage.values():
            for event in chat_events:
                if event['id'] == event_id:
                    return event
        return None
    
    def mark_event_as_read(self, event_id: str) -> bool:
        """Отмечает событие как прочитанное"""
        event = self.get_event_by_id(event_id)
        if event:
            event['is_read'] = True
            logger.info(f"📖 Событие {event_id} отмечено как прочитанное")
            return True
        return False
    
    def reset_session_count(self, chat_id: int):
        """Сбрасывает счетчик событий за сессию"""
        if chat_id in self.events_count:
            self.events_count[chat_id] = 0
            logger.info(f"🔄 Сброшен счетчик событий для чата {chat_id}")
    
    def clear_chat_events(self, chat_id: int):
        """Очищает все события чата"""
        if chat_id in self.events_storage:
            del self.events_storage[chat_id]
        if chat_id in self.events_count:
            del self.events_count[chat_id]
        logger.info(f"🗑️ Очищены события для чата {chat_id}")
    
    def get_unread_events(self, chat_id: int) -> List[Dict[str, Any]]:
        """Возвращает непрочитанные события"""
        events = self.events_storage.get(chat_id, [])
        return [e for e in events if not e.get('is_read', False)]
    
    def get_unread_events_for_character(
        self,
        chat_id: int,
        character_id: str,
        scene_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Возвращает непрочитанные события для конкретного персонажа и сцены
        
        Args:
            chat_id: ID чата
            character_id: ID персонажа
            scene_id: ID сцены (опционально)
            
        Returns:
            List: Список непрочитанных событий, отфильтрованных по персонажу и сцене
        """
        events = self.events_storage.get(chat_id, [])
        
        # Фильтруем непрочитанные события
        unread = [e for e in events if not e.get('is_read', False)]
        
        # Фильтруем по персонажу
        character_events = [e for e in unread if e.get('character_id') == character_id]
        
        # Фильтруем по сцене если указана
        if scene_id:
            character_events = [e for e in character_events if e.get('scene_id') == scene_id]
        
        logger.info(
            f"📋 Найдено {len(character_events)} непрочитанных событий для "
            f"chat={chat_id}, char={character_id}, scene={scene_id}"
        )
        
        return character_events
    
    def mark_event_as_mentioned(self, event_id: str) -> bool:
        """
        Отмечает событие как упомянутое (используется когда персонаж упомянул событие в ответе)
        Событие остаётся непрочитанным для подсветки на frontend
        
        Args:
            event_id: ID события
            
        Returns:
            bool: True если событие найдено и помечено
        """
        event = self.get_event_by_id(event_id)
        if event:
            event['mentioned_in_chat'] = True  # Помечаем как упомянутое
            event['mentioned_at'] = datetime.now().isoformat()
            # НЕ помечаем is_read - пусть остаётся для подсветки!
            logger.info(f"✅ Событие {event_id} помечено как упомянутое (подсветка остаётся)")
            return True
        return False
    
    def has_event_in_scene(self, chat_id: int, scene_id: str) -> bool:
        """
        Проверяет, было ли уже событие в данной сцене
        Используется для режима "scene_once"
        
        Args:
            chat_id: ID чата
            scene_id: ID сцены
            
        Returns:
            bool: True если в сцене уже было событие
        """
        if not scene_id:
            return False
        return scene_id in self.scenes_with_events.get(chat_id, set())
    
    def mark_scene_with_event(self, chat_id: int, scene_id: str):
        """
        Помечает сцену как имеющую событие
        Используется для режима "scene_once"
        
        Args:
            chat_id: ID чата
            scene_id: ID сцены
        """
        if not scene_id:
            return
            
        if chat_id not in self.scenes_with_events:
            self.scenes_with_events[chat_id] = set()
        
        self.scenes_with_events[chat_id].add(scene_id)
        logger.info(f"🎬 Сцена {scene_id} помечена как имеющая событие для чата {chat_id}")
