"""
Micro Achievement Manager
Управляет системой микро-достижений
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from database import get_db_connection, execute_query, add_or_get_user, update_crystal_balance
from config import DATABASE_URL, DB_TYPE

logger = logging.getLogger(__name__)


class MicroAchievementManager:
    """Менеджер микро-достижений"""
    
    def __init__(self):
        self.is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        self.achievements_config = self._load_config()
    
    def _load_config(self) -> Dict:
        """Загружает конфигурацию достижений из JSON"""
        config_path = os.path.join(
            os.path.dirname(__file__), 
            'config', 
            'achievements_config.json'
        )
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки конфига достижений: {e}")
            return {"achievements": []}
    
    def get_all_achievements(self) -> List[Dict]:
        """Получает список всех доступных достижений"""
        return self.achievements_config.get('achievements', [])
    
    def get_achievement_by_id(self, achievement_id: str) -> Optional[Dict]:
        """Получает достижение по ID"""
        for achievement in self.achievements_config.get('achievements', []):
            if achievement.get('id') == achievement_id:
                return achievement
        return None
    
    async def check_achievement(
        self, 
        user_id: int, 
        character_id: str, 
        achievement_id: str
    ) -> bool:
        """
        Проверяет, разблокировано ли достижение
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            achievement_id: ID достижения
            
        Returns:
            True если достижение разблокировано
        """
        await add_or_get_user(user_id)
        
        async with get_db_connection() as conn:
            row = await execute_query(
                conn,
                '''SELECT id FROM micro_achievements 
                   WHERE user_id = ? AND character_id = ? AND achievement_id = ?''',
                (user_id, character_id, achievement_id),
                "one"
            )
            return row is not None
    
    async def unlock_achievement(
        self, 
        user_id: int, 
        character_id: str, 
        achievement_id: str
    ) -> Tuple[bool, Optional[Dict]]:
        """
        Разблокирует достижение для пользователя
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            achievement_id: ID достижения
            
        Returns:
            Tuple[bool, Optional[Dict]]: (было ли разблокировано, данные достижения)
        """
        # Проверяем что достижение существует
        achievement = self.get_achievement_by_id(achievement_id)
        if not achievement:
            logger.warning(f"⚠️ Достижение {achievement_id} не найдено в конфиге")
            return False, None
        
        # Проверяем что уже не разблокировано
        is_unlocked = await self.check_achievement(user_id, character_id, achievement_id)
        if is_unlocked:
            return False, None
        
        # Разблокируем достижение
        crystals = achievement.get('reward_crystals', 0)
        now = datetime.now()
        
        try:
            async with get_db_connection() as conn:
                if self.is_postgresql:
                    await execute_query(conn, '''
                        INSERT INTO micro_achievements 
                        (user_id, character_id, achievement_id, unlocked_at, crystals_rewarded)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (user_id, character_id, achievement_id, now, crystals))
                else:
                    await execute_query(conn, '''
                        INSERT INTO micro_achievements 
                        (user_id, character_id, achievement_id, unlocked_at, crystals_rewarded)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (user_id, character_id, achievement_id, now, crystals))
                
                await conn.commit()
            
            # 💎 НАЧИСЛЯЕМ КРИСТАЛЛЫ НА БАЛАНС ПОЛЬЗОВАТЕЛЯ
            if crystals > 0:
                new_balance = await update_crystal_balance(user_id, crystals)
                logger.info(
                    f"💎 Начислено {crystals} кристаллов за достижение {achievement_id}. "
                    f"Новый баланс: {new_balance}"
                )
            
            logger.info(
                f"🏆 Достижение разблокировано: {achievement_id} "
                f"(user={user_id}, character={character_id}, +{crystals}💎)"
            )
            
            return True, achievement
            
        except Exception as e:
            logger.error(f"❌ Ошибка при разблокировке достижения: {e}")
            return False, None
    
    async def get_user_achievements(
        self, 
        user_id: int, 
        character_id: str, 
        lang: str = "ru"
    ) -> Dict:
        """
        Получает достижения пользователя для персонажа
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            lang: Язык
            
        Returns:
            Dict с информацией о достижениях
        """
        await add_or_get_user(user_id)
        
        # Получаем все доступные достижения
        all_achievements = self.get_all_achievements()
        
        # Получаем разблокированные достижения пользователя
        async with get_db_connection() as conn:
            rows = await execute_query(
                conn,
                '''SELECT achievement_id, unlocked_at, crystals_rewarded 
                   FROM micro_achievements 
                   WHERE user_id = ? AND character_id = ?''',
                (user_id, character_id),
                "all"
            )
            
            unlocked_ids = set()
            if rows:
                for row in rows:
                    if self.is_postgresql:
                        unlocked_ids.add(row[0])
                    else:
                        unlocked_ids.add(row['achievement_id'])
        
        # Формируем список достижений с статусом
        achievements_list = []
        for achievement in all_achievements:
            ach_id = achievement.get('id')
            is_unlocked = ach_id in unlocked_ids
            
            achievement_data = {
                "id": ach_id,
                "category": achievement.get('category'),
                "name": achievement.get('name', {}).get(lang, achievement.get('name', {}).get('ru', '')),
                "description": achievement.get('description', {}).get(lang, achievement.get('description', {}).get('ru', '')),
                "icon": achievement.get('icon', '🏆'),
                "reward_crystals": achievement.get('reward_crystals', 0),
                "is_unlocked": is_unlocked
            }
            achievements_list.append(achievement_data)
        
        # Подсчитываем статистику
        total = len(all_achievements)
        unlocked = len(unlocked_ids)
        progress_percentage = (unlocked / total * 100) if total > 0 else 0
        
        return {
            "character_id": character_id,
            "total_achievements": total,
            "unlocked_achievements": unlocked,
            "progress_percentage": round(progress_percentage, 1),
            "achievements": achievements_list
        }
    
    async def get_total_crystals_earned(self, user_id: int, character_id: str) -> int:
        """Получает общее количество кристаллов полученных за достижения"""
        await add_or_get_user(user_id)
        
        async with get_db_connection() as conn:
            row = await execute_query(
                conn,
                '''SELECT SUM(crystals_rewarded) as total 
                   FROM micro_achievements 
                   WHERE user_id = ? AND character_id = ?''',
                (user_id, character_id),
                "one"
            )
            
            if row:
                if self.is_postgresql:
                    return int(row[0]) if row[0] is not None else 0
                else:
                    return row['total'] if row['total'] is not None else 0
            return 0


# Глобальный экземпляр менеджера
micro_achievement_manager = MicroAchievementManager()
