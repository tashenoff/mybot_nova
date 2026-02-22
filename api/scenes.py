import os
import json
import sys
from fastapi import HTTPException
from .schemas import Scene
from typing import List, Optional, Dict, Any
import asyncio
import logging

# Добавляем путь к родительской директории для импорта модулей
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from translation_helper import translate_scene
from scene_access import filter_scenes_by_premium, filter_character_scenes
from data_loader import load_scenes  # Используем обновленный загрузчик
from relationship_system.progress_manager import relationship_progress_manager

SCENES_FILE = os.path.join(os.path.dirname(__file__), '..', 'scenes.json')
logger = logging.getLogger(__name__)

def _convert_image_path_to_api_url(image_path: str, base_url: str = "") -> str:
    """Преобразует путь к изображению в полный URL API."""
    if not image_path:
        return image_path
    
    # Если путь уже содержит http, возвращаем как есть
    if image_path.startswith('http'):
        return image_path
    
    # Удаляем 'images/' из начала пути, если есть
    if image_path.startswith('images/'):
        image_path = image_path[7:]  # Убираем 'images/'
    
    # Если base_url предоставлен, используем его
    if base_url:
        return f"{base_url.rstrip('/')}/images/{image_path}"
    
    # Возвращаем относительный путь для API статических файлов
    return f"/images/{image_path}"

async def get_scenes(include_adult_content: Optional[bool] = None, base_url: str = "", lang: Optional[str] = "ru", user_id: Optional[int] = None) -> List[Scene]:
    """
    Получить список всех сцен с возможностью фильтрации по возрастным ограничениям, премиум статусу и переводом.
    Загружает сцены из:
    1. Глобального файла scenes.json
    2. Индивидуальных файлов characters/*/scenes.json
    """
    try:
        # Используем обновленный загрузчик, который поддерживает обе структуры
        scenes_data = load_scenes()
        
        # Преобразуем пути к изображениям и применяем переводы
        translated_scenes = []
        for scene_data in scenes_data:
            if 'image' in scene_data:
                scene_data['image'] = _convert_image_path_to_api_url(scene_data['image'], base_url)
            
            # Применяем перевод
            translated_scene_data = translate_scene(scene_data, lang)
            translated_scenes.append(translated_scene_data)
        
        # Фильтруем сцены по премиум статусу если указан user_id
        if user_id is not None:
            translated_scenes = await filter_scenes_by_premium(translated_scenes, user_id)
        
        scenes = [Scene(**scene) for scene in translated_scenes]
        
        # Фильтруем сцены по возрастным ограничениям если указан параметр
        if include_adult_content is not None:
            if include_adult_content:
                # Возвращаем все сцены (включая взрослые)
                return scenes
            else:
                # Возвращаем только безопасные сцены (без взрослого контента)
                return [scene for scene in scenes if not getattr(scene, 'adult_content', False)]
        
        return scenes
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading scenes: {str(e)}")

def get_scenes_sync(include_adult_content: Optional[bool] = None, base_url: str = "", lang: Optional[str] = "ru") -> List[Scene]:
    """Синхронная версия get_scenes для обратной совместимости (без фильтрации премиум)."""
    return asyncio.run(get_scenes(include_adult_content, base_url, lang, user_id=None))

async def get_scene(scene_id: str, base_url: str = "", lang: Optional[str] = "ru", user_id: Optional[int] = None) -> Scene:
    """Получить детали сцены по ID с переводом и проверкой доступа."""
    scenes = await get_scenes(base_url=base_url, lang=lang, user_id=user_id)
    for scene in scenes:
        if scene.id == scene_id:
            return scene
    raise HTTPException(status_code=404, detail="Scene not found")

def get_scene_sync(scene_id: str, base_url: str = "", lang: Optional[str] = "ru") -> Scene:
    """Синхронная версия get_scene для обратной совместимости."""
    return asyncio.run(get_scene(scene_id, base_url, lang, user_id=None))

def apply_role_to_scene(scene_dict: Dict[str, Any], user_role: Optional[str]) -> Dict[str, Any]:
    """
    Применяет вариант сцены в зависимости от роли пользователя.
    
    Args:
        scene_dict: Словарь с данными сцены
        user_role: Роль пользователя (например, 'detective', 'yakuza')
    
    Returns:
        Обновлённый словарь сцены с применённым вариантом роли
    """
    # Если в сцене нет role_variants, возвращаем как есть
    if 'role_variants' not in scene_dict:
        return scene_dict
    
    # Создаём копию для работы
    result = scene_dict.copy()
    
    role_variants = result.get('role_variants', {})
    default_variant = result.get('default_variant', 'detective')
    
    # Определяем какой вариант использовать
    variant_to_use = user_role if user_role and user_role in role_variants else default_variant
    
    # Если и дефолтного варианта нет, берём первый доступный
    if variant_to_use not in role_variants and role_variants:
        variant_to_use = list(role_variants.keys())[0]
        logger.warning(f"Роль {user_role} и default {default_variant} не найдены, используется {variant_to_use}")
    
    # Получаем нужный вариант
    if variant_to_use in role_variants:
        variant_data = role_variants[variant_to_use]
        
        # Применяем вариант к сцене (обновляем только те поля, которые есть в варианте)
        result.update(variant_data)
        
        logger.info(f"Применён вариант роли '{variant_to_use}' для сцены {result.get('id')}")
    
    # Удаляем role_variants и default_variant из финального объекта
    # (фронтенду не нужно видеть все варианты)
    # НО сохраняем все остальные поля включая id, name, image и т.д.
    if 'role_variants' in result:
        del result['role_variants']
    if 'default_variant' in result:
        del result['default_variant']
    
    return result

async def get_character_scenes(character_id: str, include_adult_content: Optional[bool] = None, base_url: str = "", lang: Optional[str] = "ru", user_id: Optional[int] = None) -> List[Scene]:
    """Получить доступные сцены для персонажа по ID с возможностью фильтрации по возрастным ограничениям, премиум статусу, прогрессу разблокировки и переводом."""
    from .characters import get_character
    import sys
    
    try:
        print(f"🎬 [API/SCENES] START get_character_scenes для {character_id}, user_id={user_id}", file=sys.stderr, flush=True)
        
        character = get_character(character_id, lang=lang)
        if not character or 'available_scenes' not in character:
            print(f"⚠️ [API/SCENES] Персонаж {character_id} не найден или нет available_scenes", file=sys.stderr, flush=True)
            return []
        
        print(f"🎬 [API/SCENES] available_scenes: {character.get('available_scenes')}", file=sys.stderr, flush=True)
        
        # Получаем scene_variants для извлечения lewdness_base_level
        scene_variants = character.get('scene_variants', {})
        print(f"🎬 [API/SCENES] scene_variants персонажа: {list(scene_variants.keys())}", file=sys.stderr, flush=True)
        
        # ИЗМЕНЕНО: Загружаем сцены как dict, НЕ создавая Scene объекты
        scenes_data = load_scenes()
        print(f"🎬 [API/SCENES] Всего сцен загружено: {len(scenes_data)}", file=sys.stderr, flush=True)
        
        # Применяем базовые преобразования (пути к изображениям, переводы)
        processed_scenes = []
        for scene_data in scenes_data:
            # ИСПРАВЛЕНО: Проверяем не только ID сцены, но и character_id
            # Это предотвращает загрузку сцен с одинаковым ID от других персонажей
            scene_character_id = scene_data.get('character_id')
            
            # Сцена подходит если:
            # 1. Её ID есть в available_scenes персонажа
            # 2. И либо у неё нет character_id (глобальная сцена)
            # 3. Либо её character_id совпадает с запрашиваемым персонажем
            if scene_data['id'] in character['available_scenes']:
                if scene_character_id is None or scene_character_id == character_id:
                    print(f"✅ [API/SCENES] Сцена {scene_data['id']} принадлежит {character_id}", file=sys.stderr, flush=True)
                else:
                    print(f"⚠️ [API/SCENES] ПРОПУСКАЕМ сцену {scene_data['id']} - принадлежит другому персонажу: {scene_character_id}", file=sys.stderr, flush=True)
                    continue
            else:
                continue
                
            if 'image' in scene_data:
                scene_data['image'] = _convert_image_path_to_api_url(scene_data['image'], base_url)
            
            translated_scene = translate_scene(scene_data, lang)
            
            # НОВОЕ: Добавляем unlock_threshold и lewdness_base_level из scene_variants персонажа
            scene_id = scene_data['id']
            if scene_id in scene_variants:
                variant = scene_variants[scene_id]
                
                # Добавляем unlock_threshold
                unlock_threshold = variant.get('unlock_threshold')
                if unlock_threshold is not None:
                    translated_scene['unlock_threshold'] = unlock_threshold
                    print(f"🔓 [API/SCENES] Добавлен unlock_threshold={unlock_threshold} для сцены {scene_id}", file=sys.stderr, flush=True)
                
                # Добавляем lewdness_base_level
                personality_override = variant.get('personality_override', {})
                lewdness_level = personality_override.get('lewdness_base_level', 0)
                if lewdness_level > 0:
                    translated_scene['lewdness_base_level'] = lewdness_level
                    print(f"🔥 [API/SCENES] Добавлен lewdness_base_level={lewdness_level} для сцены {scene_id}", file=sys.stderr, flush=True)
            
            processed_scenes.append(translated_scene)
        
        print(f"🎬 [API/SCENES] Найдено {len(processed_scenes)} сцен для {character_id}", file=sys.stderr, flush=True)
        
        # НОВОЕ: Применяем роли к сценам ПЕРЕД созданием Scene объектов
        if user_id is not None:
            from database import get_user_role_for_character
            user_role = await get_user_role_for_character(user_id, character_id)
            print(f"🎭 [API/SCENES] Роль пользователя для {character_id}: {user_role}", file=sys.stderr, flush=True)
            
            # Применяем роль к каждой сцене (пока она еще dict)
            scenes_with_role = []
            for scene_dict in processed_scenes:
                scene_with_role = apply_role_to_scene(scene_dict, user_role)
                scenes_with_role.append(scene_with_role)
            processed_scenes = scenes_with_role
            print(f"🎭 [API/SCENES] Применена роль '{user_role}' к {len(processed_scenes)} сценам", file=sys.stderr, flush=True)
        
        # Фильтруем по премиум статусу
        if user_id is not None:
            processed_scenes = await filter_scenes_by_premium(processed_scenes, user_id)
        
        # Добавляем информацию о статусе блокировки
        if user_id is not None:
            # Получаем роль пользователя для этого персонажа (если не получили ранее)
            from database import get_user_role_for_character
            user_role = await get_user_role_for_character(user_id, character_id)
            
            # processed_scenes сейчас это list[dict], применяем разблокировку (с учетом роли)
            scenes_with_status = await relationship_progress_manager.get_all_scenes_with_lock_status(
                user_id, character_id, processed_scenes, user_role
            )
            
            unlocked_count = sum(1 for s in scenes_with_status if s.get('_is_unlocked', False))
            print(f"🔓 [API/SCENES] Разблокировано {unlocked_count}/{len(scenes_with_status)} сцен для user_id={user_id}", file=sys.stderr, flush=True)
            
            # Создаём Scene объекты с флагом is_locked
            result_scenes = []
            for scene_dict in scenes_with_status:
                is_unlocked = scene_dict.get('_is_unlocked', False)
                scene_dict['is_locked'] = not is_unlocked
                
                # Удаляем служебное поле
                scene_dict_clean = {k: v for k, v in scene_dict.items() if k != '_is_unlocked'}
                result_scenes.append(Scene(**scene_dict_clean))
            
            print(f"🎬 [API/SCENES] Возвращаем {len(result_scenes)} сцен", file=sys.stderr, flush=True)
            return result_scenes
        else:
            # Без user_id просто создаём Scene объекты
            result_scenes = [Scene(**scene_dict) for scene_dict in processed_scenes]
            print(f"🎬 [API/SCENES] Возвращаем {len(result_scenes)} сцен (без user_id)", file=sys.stderr, flush=True)
            return result_scenes
    except Exception as e:
        print(f"❌ [API/SCENES] ОШИБКА для {character_id}: {e}", file=sys.stderr, flush=True)
        import traceback
        print(traceback.format_exc(), file=sys.stderr, flush=True)
        raise HTTPException(status_code=500, detail=f"Error loading character scenes: {str(e)}")

def get_character_scenes_sync(character_id: str, include_adult_content: Optional[bool] = None, base_url: str = "", lang: Optional[str] = "ru") -> List[Scene]:
    """Синхронная версия get_character_scenes для обратной совместимости."""
    return asyncio.run(get_character_scenes(character_id, include_adult_content, base_url, lang, user_id=None))
