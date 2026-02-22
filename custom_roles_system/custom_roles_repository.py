"""
Repository слой для работы с кастомными ролями в базе данных.
Отвечает только за операции с БД, без бизнес-логики.
"""

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)


class CustomRoleRepository:
    """Репозиторий для работы с кастомными ролями в БД"""
    
    async def create(
        self,
        user_id: int,
        world_id: str,
        name: str,
        description: str,
        user_name: Optional[str] = None,
        emoji: Optional[str] = None,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> str:
        """
        Создает новую кастомную роль в БД.
        
        Returns:
            str: ID созданной роли
        """
        from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE
        
        role_id = f"custom_role_{user_id}_{world_id}_{uuid.uuid4().hex[:8]}"
        now = datetime.now()
        
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        async with get_db_connection() as conn:
            await execute_query(conn, '''
                INSERT INTO custom_roles 
                (id, user_id, world_id, name, user_name, emoji, description, tone, context_hints, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (role_id, user_id, world_id, name, user_name, emoji, description, tone, context_hints, True, now, now))
            
            await conn.commit()
            logger.info(f"✅ Создана кастомная роль {role_id} для user={user_id}, world={world_id}")
            
        return role_id
    
    async def get_by_id(self, role_id: str) -> Optional[Dict[str, Any]]:
        """Получает роль по ID"""
        from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE
        
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        async with get_db_connection() as conn:
            row = await execute_query(
                conn,
                'SELECT * FROM custom_roles WHERE id = ?',
                (role_id,),
                "one"
            )
            
            if not row:
                return None
            
            if is_postgresql:
                # PostgreSQL возвращает tuple
                columns = ['id', 'user_id', 'world_id', 'name', 'user_name', 'emoji', 'description', 
                          'tone', 'context_hints', 'is_active', 'created_at', 'updated_at']
                role_dict = dict(zip(columns, row))
                # Конвертируем типы
                role_dict['user_id'] = int(role_dict['user_id'])
                role_dict['is_active'] = bool(role_dict['is_active'])
            else:
                # SQLite возвращает Row
                role_dict = dict(row)
            
            return role_dict
    
    async def get_user_roles(
        self,
        user_id: int,
        world_id: Optional[str] = None,
        active_only: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Получает все роли пользователя.
        
        Args:
            user_id: ID пользователя
            world_id: Фильтр по миру (опционально)
            active_only: Только активные роли
        """
        from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE
        
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        query = 'SELECT * FROM custom_roles WHERE user_id = ?'
        params = [user_id]
        
        if world_id:
            query += ' AND world_id = ?'
            params.append(world_id)
        
        if active_only:
            query += ' AND is_active = ?'
            params.append(True)
        
        query += ' ORDER BY created_at DESC'
        
        async with get_db_connection() as conn:
            rows = await execute_query(conn, query, tuple(params), "all")
            
            roles = []
            if rows:
                for row in rows:
                    if is_postgresql:
                        columns = ['id', 'user_id', 'world_id', 'name', 'user_name', 'emoji', 'description', 
                                  'tone', 'context_hints', 'is_active', 'created_at', 'updated_at']
                        role_dict = dict(zip(columns, row))
                        role_dict['user_id'] = int(role_dict['user_id'])
                        role_dict['is_active'] = bool(role_dict['is_active'])
                    else:
                        role_dict = dict(row)
                    
                    roles.append(role_dict)
            
            return roles
    
    async def update(
        self,
        role_id: str,
        name: Optional[str] = None,
        user_name: Optional[str] = None,
        emoji: Optional[str] = None,
        description: Optional[str] = None,
        tone: Optional[str] = None,
        context_hints: Optional[str] = None
    ) -> bool:
        """Обновляет существующую роль"""
        from database import get_db_connection, execute_query
        
        # Собираем только переданные поля
        updates = []
        params = []
        
        if name is not None:
            updates.append('name = ?')
            params.append(name)
        
        if user_name is not None:
            updates.append('user_name = ?')
            params.append(user_name)
        
        if emoji is not None:
            updates.append('emoji = ?')
            params.append(emoji)
        
        if description is not None:
            updates.append('description = ?')
            params.append(description)
        
        if tone is not None:
            updates.append('tone = ?')
            params.append(tone)
        
        if context_hints is not None:
            updates.append('context_hints = ?')
            params.append(context_hints)
        
        if not updates:
            return False
        
        updates.append('updated_at = ?')
        params.append(datetime.now())
        
        params.append(role_id)
        
        query = f'UPDATE custom_roles SET {", ".join(updates)} WHERE id = ?'
        
        async with get_db_connection() as conn:
            await execute_query(conn, query, tuple(params))
            await conn.commit()
            logger.info(f"✅ Обновлена кастомная роль {role_id}")
        
        return True
    
    async def delete(self, role_id: str) -> bool:
        """Удаляет роль (физическое удаление)"""
        from database import get_db_connection, execute_query
        
        async with get_db_connection() as conn:
            await execute_query(
                conn,
                'DELETE FROM custom_roles WHERE id = ?',
                (role_id,)
            )
            await conn.commit()
            logger.info(f"🗑️ Удалена кастомная роль {role_id}")
        
        return True
    
    async def deactivate(self, role_id: str) -> bool:
        """Деактивирует роль (мягкое удаление)"""
        from database import get_db_connection, execute_query
        
        async with get_db_connection() as conn:
            await execute_query(
                conn,
                'UPDATE custom_roles SET is_active = ?, updated_at = ? WHERE id = ?',
                (False, datetime.now(), role_id)
            )
            await conn.commit()
            logger.info(f"⏸️ Деактивирована кастомная роль {role_id}")
        
        return True
    
    async def count_user_roles(self, user_id: int, world_id: Optional[str] = None) -> int:
        """Подсчитывает количество активных ролей пользователя"""
        from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE
        
        is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
        
        query = 'SELECT COUNT(*) FROM custom_roles WHERE user_id = ? AND is_active = ?'
        params = [user_id, True]
        
        if world_id:
            query += ' AND world_id = ?'
            params.append(world_id)
        
        async with get_db_connection() as conn:
            row = await execute_query(conn, query, tuple(params), "one")
            
            if is_postgresql:
                return int(row[0]) if row else 0
            else:
                return row[0] if row else 0
