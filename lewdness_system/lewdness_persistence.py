"""
Модуль для сохранения и восстановления lewdness по персонажам и сценам.
Интегрируется с существующей системой memory_states.
Поддерживает разделение по ролям (alpha/omega, detective/yakuza и т.д.)
"""

from typing import Dict, Any, Optional
from context_keys import get_character_context_key


class LewdnessPersistence:
    """
    Управляет сохранением lewdness отдельно для каждого персонажа+сцены.
    Использует существующую память персонажей (memory_states).
    """
    
    @staticmethod
    def get_lewdness_key(character_id: str, scene_id: str = None, role_id: Optional[str] = None) -> str:
        """
        Создает ключ для сохранения lewdness на уровне персонажа с учетом роли.
        
        Args:
            character_id: ID персонажа
            scene_id: ID сцены (игнорируется, оставлен для обратной совместимости)
            role_id: ID роли пользователя (alpha, omega, detective, yakuza и т.д.)
            
        Returns:
            str: Контекстный ключ вида "role_character" или "character"
        """
        return get_character_context_key(character_id, role_id)
    
    @staticmethod
    def save_lewdness_to_memory(
        chat_history, 
        character_id: str, 
        scene_id: str,
        lewdness_level: int,
        role_id: Optional[str] = None
    ) -> None:
        """
        Сохраняет уровень lewdness в память персонажа с учетом роли.
        
        Args:
            chat_history: Объект истории чата
            character_id: ID персонажа  
            scene_id: ID сцены
            lewdness_level: Уровень пошлости
            role_id: ID роли пользователя (опционально, если None - используется current_role_id)
        """
        try:
            # Если role_id не передан, используем current_role_id из chat_history
            if role_id is None and hasattr(chat_history, 'current_role_id'):
                role_id = chat_history.current_role_id
                print(f"🔑 [LEWDNESS] save: Использую current_role_id={role_id} из chat_history", flush=True)
            
            memory_key = LewdnessPersistence.get_lewdness_key(character_id, scene_id, role_id)
            
            # Убеждаемся что memory_states инициализирован
            if not hasattr(chat_history, 'memory_states') or chat_history.memory_states is None:
                chat_history.memory_states = {}
            
            # Инициализируем memory_states для персонажа если нет
            if memory_key not in chat_history.memory_states:
                chat_history.memory_states[memory_key] = {
                    'messages': [],
                    'lewdness_level': lewdness_level
                }
            else:
                # Обновляем lewdness, сохраняя существующие сообщения
                chat_history.memory_states[memory_key]['lewdness_level'] = lewdness_level
            
            print(f"💾 [LEWDNESS] Сохранен lewdness={lewdness_level} для context_key={memory_key}")
            
        except Exception as e:
            print(f"❌ [LEWDNESS] Ошибка сохранения: {e}")
    
    @staticmethod
    def load_lewdness_from_memory(
        chat_history,
        character_id: str,
        scene_id: str,
        default_lewdness: int = 0,
        role_id: Optional[str] = None
    ) -> int:
        """
        Загружает уровень lewdness из памяти персонажа с учетом роли.
        
        Args:
            chat_history: Объект истории чата
            character_id: ID персонажа
            scene_id: ID сцены
            default_lewdness: Значение по умолчанию
            role_id: ID роли пользователя (опционально, если None - используется current_role_id)
            
        Returns:
            int: Уровень пошлости
        """
        try:
            # Если role_id не передан, используем current_role_id из chat_history
            if role_id is None and hasattr(chat_history, 'current_role_id'):
                role_id = chat_history.current_role_id
                print(f"🔑 [LEWDNESS] load: Использую current_role_id={role_id} из chat_history", flush=True)
            
            memory_key = LewdnessPersistence.get_lewdness_key(character_id, scene_id, role_id)
            
            # Убеждаемся что memory_states инициализирован
            if not hasattr(chat_history, 'memory_states') or chat_history.memory_states is None:
                chat_history.memory_states = {}
            
            print(f"🔍 [LEWDNESS] Ищем ключ '{memory_key}' в memory_states")
            print(f"🔍 [LEWDNESS] Доступные ключи: {list(chat_history.memory_states.keys())}")
            
            if memory_key in chat_history.memory_states:
                stored_lewdness = chat_history.memory_states[memory_key].get('lewdness_level')
                if stored_lewdness is not None:
                    print(f"📥 [LEWDNESS] Загружен lewdness={stored_lewdness} для context_key={memory_key}")
                    return int(stored_lewdness)
            
            # Если нет данных с ролью, пробуем без роли (обратная совместимость)
            if role_id and character_id in chat_history.memory_states:
                base_lewdness = chat_history.memory_states[character_id].get('lewdness_level')
                if base_lewdness is not None:
                    print(f"📥 [LEWDNESS] Загружен базовый lewdness={base_lewdness} для {character_id}")
                    return int(base_lewdness)
            
            print(f"📥 [LEWDNESS] Используется lewdness по умолчанию={default_lewdness} для context_key={memory_key}")
            return default_lewdness
            
        except Exception as e:
            print(f"❌ [LEWDNESS] Ошибка загрузки: {e}")
            return default_lewdness
    
    @staticmethod
    def get_character_lewdness_summary(chat_history) -> Dict[str, Dict]:
        """
        Возвращает сводку по lewdness для всех персонажей с учетом ролей.
        
        Returns:
            Dict: {context_key: {"character_id": str, "role_id": str, "lewdness": int}}
        """
        from context_keys import parse_character_context_key
        
        summary = {}
        
        try:
            for context_key, memory_data in chat_history.memory_states.items():
                if 'lewdness_level' in memory_data:
                    # Парсим контекстный ключ
                    role_id, character_id = parse_character_context_key(context_key)
                    
                    summary[context_key] = {
                        'character_id': character_id,
                        'role_id': role_id,
                        'lewdness_level': memory_data['lewdness_level'],
                        'message_count': len(memory_data.get('messages', []))
                    }
                    
        except Exception as e:
            print(f"❌ [LEWDNESS] Ошибка получения сводки: {e}")
            
        return summary


# Глобальная инстанция для использования в других модулях
lewdness_persistence = LewdnessPersistence()
