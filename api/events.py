"""
API endpoints для системы событий ролей
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
import logging
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/{user_id}/character/{character_id}")
async def get_character_events(user_id: int, character_id: str, limit: int = 20, lang: str = 'ru'):
    """
    Получить события для конкретного персонажа из БД
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа (например 'mizuki')
        limit: Максимальное количество событий (по умолчанию 20)
        lang: Язык для переводов ('ru' или 'en')
    
    Returns:
        List событий с метаданными
    """
    try:
        from database import get_events_from_db, get_user_role_for_character
        from data_loader import load_character_events
        
        # Получаем роль пользователя для этого персонажа
        role_id = await get_user_role_for_character(user_id, character_id)
        
        # Загружаем события из БД с фильтрацией по персонажу и роли
        events = await get_events_from_db(
            user_id=user_id,
            character_id=character_id,
            role_id=role_id,
            limit=limit
        )
        
        # Применяем переводы если язык английский
        if lang == 'en':
            try:
                # Словарь переводов стандартных категорий ролей
                ROLE_CATEGORY_TRANSLATIONS = {
                    "Экшн/Опасность": "Action/Danger",
                    "Работа/Дело": "Work/Business", 
                    "Работа/Учёба": "Work/Study",
                    "Романтика/Личное": "Romance/Personal",
                    "NSFW": "NSFW"
                }
                
                # Загружаем персональные события персонажа для перевода
                import json
                en_events_path = os.path.join(os.path.dirname(__file__), '..', 'characters', character_id, 'locales', 'en', 'events.json')
                ru_events_path = os.path.join(os.path.dirname(__file__), '..', 'characters', character_id, 'locales', 'ru', 'events.json')
                
                en_events = None
                ru_events = None
                
                if os.path.exists(en_events_path):
                    with open(en_events_path, 'r', encoding='utf-8') as f:
                        en_events = json.load(f)
                
                if os.path.exists(ru_events_path):
                    with open(ru_events_path, 'r', encoding='utf-8') as f:
                        ru_events = json.load(f)
                
                # Переводим каждое событие
                for event in events:
                    category_id = event.get('category_id')
                    category_name = event.get('category_name', '')
                    event_text = event.get('name', '')
                    
                    # Приоритет 1: Персональные события персонажа
                    if category_id and en_events and 'categories' in en_events:
                        if category_id in en_events['categories']:
                            en_category = en_events['categories'][category_id]
                            
                            # Переводим название категории персонажа
                            if 'name' in en_category:
                                event['category_name'] = en_category['name']
                                logger.info(f"✅ Переведена категория персонажа: {category_id}")
                            
                            # Переводим текст события
                            if 'themes' in en_category and ru_events and 'categories' in ru_events:
                                if category_id in ru_events['categories']:
                                    ru_themes = ru_events['categories'][category_id].get('themes', [])
                                    en_themes = en_category.get('themes', [])
                                    
                                    for i, ru_theme in enumerate(ru_themes):
                                        if i < len(en_themes) and ru_theme in event_text:
                                            event['name'] = en_themes[i] 
                                            event['description'] = en_themes[i][:100] + '...' if len(en_themes[i]) > 100 else en_themes[i]
                                            break
                    
                    # Приоритет 2: Стандартные категории ролей (fallback)
                    elif category_name in ROLE_CATEGORY_TRANSLATIONS:
                        event['category_name'] = ROLE_CATEGORY_TRANSLATIONS[category_name]
                        logger.info(f"✅ Переведена категория роли: {category_name}")
                
                logger.info(f"✅ Применены переводы для {len(events)} событий")
                    
            except Exception as e:
                logger.error(f"❌ Ошибка при загрузке переводов событий: {e}", exc_info=True)
        
        logger.info(f"📋 Загружено {len(events)} событий для {character_id} (роль: {role_id}, язык: {lang})")
        
        return {
            "events": events,
            "total_count": len(events),
            "character_id": character_id,
            "role_id": role_id
        }
        
    except Exception as e:
        logger.error(f"❌ Ошибка при получении событий персонажа: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении событий: {str(e)}")


@router.get("/{user_id}/chat/{chat_id}")
async def get_chat_events(user_id: int, chat_id: int, limit: int = 10):
    """
    Получить события для чата пользователя (DEPRECATED - используйте /character/)
    
    Args:
        user_id: ID пользователя
        chat_id: ID чата
        limit: Максимальное количество событий (по умолчанию 10)
    
    Returns:
        List событий с метаданными
    """
    try:
        from shared_services import get_events_manager
        
        events_manager = get_events_manager()
        events = events_manager.get_chat_events(chat_id, limit=limit)
        
        logger.info(f"📋 Получено {len(events)} событий для чата {chat_id}")
        
        return {
            "events": events,
            "total_count": len(events),
            "chat_id": chat_id
        }
        
    except Exception as e:
        logger.error(f"❌ Ошибка при получении событий: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении событий: {str(e)}")


@router.get("/{user_id}/chat/{chat_id}/unread")
async def get_unread_events(user_id: int, chat_id: int, scene_id: str = None):
    """
    Получить ВСЕ события для подсветки (не только непрочитанные)
    
    Args:
        user_id: ID пользователя
        chat_id: ID чата
        scene_id: ID сцены для фильтрации (опционально)
    
    Returns:
        List ВСЕХ событий для подсветки
    """
    try:
        from shared_services import get_events_manager
        
        events_manager = get_events_manager()
        # Получаем ВСЕ события чата (не только непрочитанные!)
        all_events = events_manager.get_chat_events(chat_id, limit=100)
        
        # Фильтруем по scene_id если указан
        if scene_id:
            all_events = [e for e in all_events if e.get('scene_id') == scene_id]
            logger.info(f"📋 Возвращаем {len(all_events)} событий для чата {chat_id}, сцена {scene_id}")
        else:
            logger.info(f"📋 Возвращаем {len(all_events)} событий для чата {chat_id}")
        
        return {
            "events": all_events,
            "unread_count": len(all_events),  # Для совместимости
            "chat_id": chat_id,
            "scene_id": scene_id
        }
        
    except Exception as e:
        logger.error(f"❌ Ошибка при получении непрочитанных событий: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении событий: {str(e)}")


@router.get("/event/{event_id}")
async def get_event_details(event_id: str):
    """
    Получить детали конкретного события
    
    Args:
        event_id: ID события
    
    Returns:
        Детали события
    """
    try:
        from shared_services import get_events_manager
        
        events_manager = get_events_manager()
        event = events_manager.get_event_by_id(event_id)
        
        if not event:
            raise HTTPException(status_code=404, detail="Событие не найдено")
        
        logger.info(f"📖 Получено событие {event_id}")
        
        return event
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Ошибка при получении события: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении события: {str(e)}")


@router.post("/event/{event_id}/mark-read")
async def mark_event_read(event_id: str):
    """
    Отметить событие как прочитанное (в памяти и БД)
    
    Args:
        event_id: ID события
    
    Returns:
        Статус операции
    """
    try:
        from shared_services import get_events_manager
        from database import mark_event_read_in_db
        
        # Отмечаем в памяти (кеш)
        events_manager = get_events_manager()
        success = events_manager.mark_event_as_read(event_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Событие не найдено")
        
        # Отмечаем в БД
        await mark_event_read_in_db(event_id)
        
        logger.info(f"✅ Событие {event_id} отмечено как прочитанное (память + БД)")
        
        return {
            "success": True,
            "message": "Событие отмечено как прочитанное",
            "event_id": event_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Ошибка при отметке события: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при отметке события: {str(e)}")


@router.delete("/{user_id}/chat/{chat_id}")
async def clear_chat_events(user_id: int, chat_id: int):
    """
    Очистить все события чата
    
    Args:
        user_id: ID пользователя
        chat_id: ID чата
    
    Returns:
        Статус операции
    """
    try:
        from shared_services import get_events_manager
        
        events_manager = get_events_manager()
        events_manager.clear_chat_events(chat_id)
        
        logger.info(f"🗑️ События чата {chat_id} очищены")
        
        return {
            "success": True,
            "message": "События чата очищены",
            "chat_id": chat_id
        }
        
    except Exception as e:
        logger.error(f"❌ Ошибка при очистке событий: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при очистке событий: {str(e)}")
