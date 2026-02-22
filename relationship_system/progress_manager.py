"""
Relationship Progress Manager
Управляет прогрессом отношений пользователя с персонажами
"""

import logging
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from database import get_db_connection, execute_query, add_or_get_user
from config import DATABASE_URL, DB_TYPE

logger = logging.getLogger(__name__)

# Фиксированные пороги разблокировки (в процентах lewdness)
THRESHOLDS = [20, 40, 60, 80, 100]


def load_relationship_config() -> Dict:
    """Загружает конфигурацию статусов отношений"""
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка загрузки конфига отношений: {e}")
        # Возвращаем дефолтные значения
        return {
            "relationship_statuses": {
                "0": {"name": "Нейтральное", "emoji": "🖤"},
                "20": {"name": "Дружеское", "emoji": "💙"},
                "40": {"name": "Заинтересована", "emoji": "💚"},
                "60": {"name": "Влюблённость", "emoji": "💛"},
                "80": {"name": "Влюблена в вас", "emoji": "🧡"},
                "100": {"name": "Готова на всё", "emoji": "❤️"}
            }
        }


def load_relationship_translations(lang: str = 'ru') -> Dict:
    """Загружает переводы статусов отношений для указанного языка"""
    locales_dir = os.path.join(os.path.dirname(__file__), 'locales')
    locale_file = os.path.join(locales_dir, f'{lang}.json')
    
    # Fallback на русский если файл не найден
    if not os.path.exists(locale_file):
        locale_file = os.path.join(locales_dir, 'ru.json')
    
    try:
        with open(locale_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка загрузки переводов отношений ({lang}): {e}")
        # Возвращаем дефолтные значения на русском
        return {
            "statuses": {
                "0": "Нейтральное",
                "20": "Дружеское",
                "40": "Заинтересована",
                "60": "Влюблённость",
                "80": "Влюблена в вас",
                "100": "Готова на всё"
            }
        }


class RelationshipProgressManager:
    """Менеджер прогресса отношений"""
    
    def __init__(self):
        self.is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        self.config = load_relationship_config()
        self.statuses = self.config.get('relationship_statuses', {})
    
    def get_status_info(self, level: int, lang: str = 'ru') -> Dict[str, str]:
        """
        Получает информацию о статусе отношений для заданного уровня
        
        Args:
            level: Уровень отношений (0-100)
            lang: Язык для переводов ('ru' или 'en')
            
        Returns:
            Dict с ключами 'name' и 'emoji'
        """
        # Находим ближайший порог <= level
        applicable_threshold = 0
        for threshold in sorted([int(k) for k in self.statuses.keys()]):
            if threshold <= level:
                applicable_threshold = threshold
            else:
                break
        
        status_key = str(applicable_threshold)
        status_info = self.statuses.get(status_key, {"name": "Неизвестно", "emoji": "❓"})
        
        # Загружаем переводы для указанного языка
        translations = load_relationship_translations(lang)
        translated_name = translations.get('statuses', {}).get(status_key, status_info.get("name", "Неизвестно"))
        
        return {
            "name": translated_name,
            "emoji": status_info.get("emoji", "❓"),
            "threshold": applicable_threshold
        }
    
    async def get_progress(self, user_id: int, character_id: str, role_id: Optional[str] = None) -> int:
        """
        Получает текущий максимальный достигнутый порог для пары user+character(+role)
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            role_id: ID роли (опционально, для миров с ролями)
            
        Returns:
            Максимальный достигнутый порог (0 если нет записи)
        """
        # Убедимся что пользователь существует
        await add_or_get_user(user_id)
        
        async with get_db_connection() as conn:
            if role_id:
                # С ролью - ищем конкретную запись (user_id, character_id, role_id)
                row = await execute_query(
                    conn,
                    'SELECT max_threshold_reached FROM relationship_progress WHERE user_id = ? AND character_id = ? AND role_id = ?',
                    (user_id, character_id, role_id),
                    "one"
                )
            else:
                # Без роли - ищем запись где role_id IS NULL
                row = await execute_query(
                    conn,
                    'SELECT max_threshold_reached FROM relationship_progress WHERE user_id = ? AND character_id = ? AND role_id IS NULL',
                    (user_id, character_id),
                    "one"
                )
            
            if row:
                if self.is_postgresql:
                    return int(row[0]) if row[0] is not None else 0
                else:
                    return row['max_threshold_reached'] if row['max_threshold_reached'] is not None else 0
            return 0
    
    async def check_and_update_threshold(
        self, 
        user_id: int, 
        character_id: str, 
        current_lewdness: int,
        role_id: Optional[str] = None
    ) -> Tuple[bool, Optional[int]]:
        """
        Проверяет текущий lewdness и обновляет порог если достигнут новый
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            current_lewdness: Текущий уровень lewdness (0-100)
            role_id: ID роли (опционально, для миров с ролями)
            
        Returns:
            Tuple[bool, Optional[int]]: (был ли разблокирован новый порог, какой порог)
        """
        # Получаем текущий максимальный порог (с учетом роли)
        current_max_threshold = await self.get_progress(user_id, character_id, role_id)
        
        # ИСПРАВЛЕНИЕ: Находим ВСЕ пороги которые нужно разблокировать
        # (между current_max_threshold и current_lewdness)
        thresholds_to_unlock = []
        for threshold in THRESHOLDS:
            if threshold > current_max_threshold and current_lewdness >= threshold:
                thresholds_to_unlock.append(threshold)
        
        # Если нет новых порогов для разблокировки
        if not thresholds_to_unlock:
            return False, None
        
        # Разблокируем МАКСИМАЛЬНЫЙ порог из списка
        # (это гарантирует что все промежуточные тоже разблокированы)
        highest_threshold = max(thresholds_to_unlock)
        
        # Обновляем порог в БД (с учетом роли)
        await self._update_threshold(user_id, character_id, highest_threshold, role_id)
        print(f"🔓 [PROGRESS] Разблокирован порог {highest_threshold}% для user={user_id}, character={character_id}, role={role_id}")
        print(f"   (пропущенные пороги: {[t for t in thresholds_to_unlock if t < highest_threshold]})")
        
        # Возвращаем МАКСИМАЛЬНЫЙ разблокированный порог для показа модалки
        return True, highest_threshold
    
    async def _update_threshold(self, user_id: int, character_id: str, new_threshold: int, role_id: Optional[str] = None):
        """
        Обновляет максимальный достигнутый порог в БД
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            new_threshold: Новый порог
            role_id: ID роли (опционально, для миров с ролями)
        """
        now = datetime.now()
        
        async with get_db_connection() as conn:
            if self.is_postgresql:
                # PostgreSQL - используем ON CONFLICT (с учетом role_id в PK)
                await execute_query(conn, '''
                    INSERT INTO relationship_progress (user_id, character_id, role_id, max_threshold_reached, last_updated)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (user_id, character_id, role_id) DO UPDATE SET
                    max_threshold_reached = EXCLUDED.max_threshold_reached,
                    last_updated = EXCLUDED.last_updated
                ''', (user_id, character_id, role_id, new_threshold, now))
            else:
                # SQLite - используем INSERT OR REPLACE
                await execute_query(conn, '''
                    INSERT OR REPLACE INTO relationship_progress 
                    (user_id, character_id, role_id, max_threshold_reached, last_updated)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, character_id, role_id, new_threshold, now))
            
            await conn.commit()
    
    async def get_all_scenes_with_lock_status(self, user_id: int, character_id: str, all_scenes: List[Dict], role_id: Optional[str] = None) -> List[Dict]:
        """
        Получает ВСЕ сцены с информацией о разблокировке для пользователя
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            all_scenes: Список всех сцен с полями 'id' и 'unlock_threshold'
            role_id: ID роли (опционально, для миров с ролями)
            
        Returns:
            Список всех сцен с добавленным полем '_is_unlocked'
        """
        max_threshold = await self.get_progress(user_id, character_id, role_id)
        
        scenes_with_status = []
        for scene in all_scenes:
            # Создаем копию сцены
            scene_copy = scene.copy()
            scene_threshold = scene.get('unlock_threshold', 0)
            # Добавляем статус разблокировки
            scene_copy['_is_unlocked'] = (scene_threshold <= max_threshold)
            scenes_with_status.append(scene_copy)
        
        unlocked_count = sum(1 for s in scenes_with_status if s['_is_unlocked'])
        print(f"🔍 [PROGRESS] User {user_id}, char {character_id}, role {role_id}: max_threshold={max_threshold}, unlocked {unlocked_count}/{len(all_scenes)} scenes")
        return scenes_with_status
    
    async def is_threshold_unlocked(
        self,
        user_id: int,
        character_id: str,
        threshold: int,
        role_id: Optional[str] = None
    ) -> bool:
        """
        Проверяет был ли конкретный порог уже разблокирован в БД
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            threshold: Порог для проверки (20, 40, 60, 80, 100)
            role_id: ID роли (опционально, для миров с ролями)
            
        Returns:
            True если порог уже разблокирован в БД
        """
        max_threshold = await self.get_progress(user_id, character_id, role_id)
        is_unlocked = threshold <= max_threshold
        print(f"🔍 [PROGRESS] is_threshold_unlocked: threshold={threshold}, max_threshold={max_threshold}, result={is_unlocked}")
        return is_unlocked
    
    async def is_scene_unlocked(
        self, 
        user_id: int, 
        character_id: str, 
        scene_unlock_threshold: int,
        role_id: Optional[str] = None
    ) -> bool:
        """
        Проверяет разблокирована ли конкретная сцена
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            scene_unlock_threshold: Порог разблокировки сцены
            role_id: ID роли (опционально, для миров с ролями)
            
        Returns:
            True если сцена разблокирована
        """
        max_threshold = await self.get_progress(user_id, character_id, role_id)
        return scene_unlock_threshold <= max_threshold
    
    async def reset_progress(self, user_id: int, character_id: str):
        """
        Сбрасывает прогресс отношений с персонажем (для отладки/админки)
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
        """
        async with get_db_connection() as conn:
            await execute_query(
                conn,
                'DELETE FROM relationship_progress WHERE user_id = ? AND character_id = ?',
                (user_id, character_id)
            )
            await conn.commit()
            logger.info(f"Сброшен прогресс для user={user_id}, character={character_id}")
    
    async def reset_character_progress(self, user_id: int, character_id: str, role_id: Optional[str] = None):
        """
        Сбрасывает прогресс отношений с персонажем для конкретной роли
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            role_id: ID роли (опционально)
        """
        async with get_db_connection() as conn:
            if role_id:
                # Сброс для конкретной роли
                await execute_query(
                    conn,
                    'DELETE FROM relationship_progress WHERE user_id = ? AND character_id = ? AND role_id = ?',
                    (user_id, character_id, role_id)
                )
                logger.info(f"🔄 Сброшен прогресс для user={user_id}, character={character_id}, role={role_id}")
            else:
                # Сброс для записей без роли (role_id IS NULL)
                await execute_query(
                    conn,
                    'DELETE FROM relationship_progress WHERE user_id = ? AND character_id = ? AND role_id IS NULL',
                    (user_id, character_id)
                )
                logger.info(f"🔄 Сброшен прогресс для user={user_id}, character={character_id} (без роли)")
            await conn.commit()
    
    async def get_all_user_progress(self, user_id: int) -> Dict[str, int]:
        """
        Получает прогресс пользователя со всеми персонажами
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Dict[character_id, max_threshold]
        """
        await add_or_get_user(user_id)
        
        async with get_db_connection() as conn:
            rows = await execute_query(
                conn,
                'SELECT character_id, max_threshold_reached FROM relationship_progress WHERE user_id = ?',
                (user_id,),
                "all"
            )
            
            progress_dict = {}
            if rows:
                for row in rows:
                    if self.is_postgresql:
                        char_id = row[0]
                        threshold = int(row[1]) if row[1] is not None else 0
                    else:
                        char_id = row['character_id']
                        threshold = row['max_threshold_reached'] if row['max_threshold_reached'] is not None else 0
                    progress_dict[char_id] = threshold
            
            return progress_dict
    
    def find_scene_for_threshold(self, scenes: List[Dict], threshold: int, character_id: str) -> Optional[Dict]:
        """
        Находит сцену, которая разблокируется на указанном пороге
        
        Args:
            scenes: Список всех сцен  
            threshold: Порог разблокировки
            character_id: ID персонажа
            
        Returns:
            Сцена или None если не найдена
        """
        print(f"🔍 [PROGRESS] Поиск сцены для character_id={character_id}, threshold={threshold}")
        print(f"🔍 [PROGRESS] Всего сцен для поиска: {len(scenes)}")
        logger.info(f"🔍 Поиск сцены для character_id={character_id}, threshold={threshold}")
        logger.info(f"🔍 Всего сцен для поиска: {len(scenes)}")
        
        # Ищем сцену с ТОЧНЫМ совпадением порога И character_id
        for scene in scenes:
            scene_threshold = scene.get('unlock_threshold')
            scene_char_id = scene.get('character_id')
            scene_id = scene.get('id', 'unknown')
            
            print(f"🔍 [PROGRESS] Проверка: id={scene_id}, threshold={scene_threshold}, char_id={scene_char_id}")
            logger.info(f"🔍 Проверка сцены: id={scene_id}, threshold={scene_threshold}, character_id={scene_char_id}")
            
            # Требуем ТОЧНОЕ совпадение порога И character_id
            if scene_threshold == threshold and scene_char_id == character_id:
                print(f"✅ [PROGRESS] НАЙДЕНА сцена: {scene_id}")
                logger.info(f"✅ Найдена сцена: {scene_id} (threshold={threshold}, character_id={character_id})")
                return scene
        
        print(f"⚠️ [PROGRESS] Сцена НЕ найдена для порога {threshold} и персонажа {character_id}")
        logger.warning(f"⚠️ Сцена для порога {threshold} и персонажа {character_id} НЕ найдена")
        return None


# Глобальный экземпляр менеджера
relationship_progress_manager = RelationshipProgressManager()
