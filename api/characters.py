import os
import json
import sys
from fastapi import HTTPException
from .schemas import Character
from typing import List, Optional

# Добавляем путь к родительской директории для импорта модулей
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from translation_helper import translate_character
from personality_system.temperament_analyzer import TemperamentAnalyzer

CHARACTERS_DIR = os.path.join(os.path.dirname(__file__), '..', 'characters')

def get_characters(lang: Optional[str] = "ru") -> List[Character]:
    """
    Получить список всех персонажей с переводом.
    Поддерживает три структуры:
    1. Старая: characters/character_name.json
    2. Legacy: characters/character_name/character.json (с translations внутри)
    3. Новая: characters/character_name/config.json + locales/{lang}/character.json
    """
    characters = []
    chars_dir = os.path.join(CHARACTERS_DIR)

    if not os.path.exists(chars_dir):
        raise HTTPException(status_code=500, detail="Characters directory not found")

    for item_name in os.listdir(chars_dir):
        item_path = os.path.join(chars_dir, item_name)
        char_data = None
        
        # Пропускаем конфиг lewdness вариантов (используется системой, но не является персонажем)
        if item_name == 'lewdness_variants_config.json':
            continue
        
        # Проверяем старую структуру: файл .json
        if os.path.isfile(item_path) and item_name.endswith('.json'):
            try:
                with open(item_path, 'r', encoding='utf-8') as f:
                    char_data = json.load(f)
                    print(f"📂 [API] Загружен {item_name} (legacy файл)")
            except Exception as e:
                print(f"Error loading {item_name}: {e}")
                continue
                
        # Проверяем папочные структуры
        elif os.path.isdir(item_path):
            # Новая структура: config.json + locales
            config_file = os.path.join(item_path, 'config.json')
            locale_char_file = os.path.join(item_path, 'locales', lang, 'character.json')
            
            if os.path.exists(config_file) and os.path.exists(locale_char_file):
                try:
                    # Загружаем конфиг
                    with open(config_file, 'r', encoding='utf-8') as f:
                        config_data = json.load(f)
                    
                    # Загружаем локализованный контент
                    with open(locale_char_file, 'r', encoding='utf-8') as f:
                        locale_data = json.load(f)
                    
                    # Объединяем
                    char_data = {**config_data, **locale_data}
                    print(f"📂 [API] Загружен {item_name} (новая структура locales/{lang})")
                except Exception as e:
                    print(f"Error loading character from {item_name} (new structure): {e}")
                    continue
            
            # Legacy структура: папка с character.json
            elif os.path.exists(os.path.join(item_path, 'character.json')):
                try:
                    with open(os.path.join(item_path, 'character.json'), 'r', encoding='utf-8') as f:
                        char_data = json.load(f)
                        print(f"📂 [API] Загружен {item_name} (legacy папка)")
                except Exception as e:
                    print(f"Error loading character from {item_name}/character.json: {e}")
                    continue
        
        if char_data is None:
            continue
            
        try:
            # Применяем перевод
            translated_char = translate_character(char_data, lang)
            
            # Конвертируем относительный путь изображения в полный URL
            image_path = translated_char.get('image', '')
            if image_path and not image_path.startswith('http'):
                # Если путь не начинается с http, добавляем базовый URL API
                if image_path.startswith('images/'):
                    image_url = f"/{image_path}"
                else:
                    image_url = f"/images/{image_path}"
            else:
                image_url = image_path
            
            # Формируем URL аватарки персонажа
            character_id = translated_char.get('id')
            avatar_url = f"/images/{character_id}/ava.jpg" if character_id else None
            
            # Обрабатываем relationships если они есть
            relationships = None
            if 'relationships' in translated_char and translated_char['relationships']:
                relationships = [
                    {
                        'character': rel.get('character'),
                        'type': rel.get('type'),
                        'description': rel.get('description')
                    }
                    for rel in translated_char['relationships']
                ]
            
            # Обработка видео URL
            video_path = translated_char.get('video', '')
            if video_path and not video_path.startswith('http'):
                # Убираем ведущий слеш если он есть
                video_path = video_path.lstrip('/')
                if video_path.startswith('images/'):
                    video_url = f"/{video_path}"
                else:
                    video_url = f"/images/{video_path}"
            else:
                video_url = video_path
            
            # Обработка intro_image URL
            intro_image_path = translated_char.get('intro_image', '')
            intro_image_url = None
            if intro_image_path:
                if not intro_image_path.startswith('http'):
                    if intro_image_path.startswith('images/'):
                        intro_image_url = f"/{intro_image_path}"
                    else:
                        intro_image_url = f"/images/{intro_image_path}"
                else:
                    intro_image_url = intro_image_path
            
            # Обработка home_image URL
            home_image_path = translated_char.get('home_image', '')
            home_image_url = None
            if home_image_path:
                if not home_image_path.startswith('http'):
                    if home_image_path.startswith('images/'):
                        home_image_url = f"/{home_image_path}"
                    else:
                        home_image_url = f"/images/{home_image_path}"
                else:
                    home_image_url = home_image_path

            characters.append(Character(
                id=translated_char.get('id'),
                name=translated_char.get('name'),
                sort_order=translated_char.get('sort_order', 0),
                world_id=translated_char.get('world_id'),
                description=translated_char.get('description'),
                short_description=translated_char.get('short_description'),
                image=image_url,
                video=video_url if video_url else None,
                intro_image=intro_image_url,
                home_image=home_image_url,
                avatar_url=avatar_url,
                enabled=translated_char.get('enabled', False),
                premium_only=translated_char.get('premium_only', False),
                is_roleplay_bot=translated_char.get('is_roleplay_bot', False),
                relationships=relationships,
                chat_color=translated_char.get('chat_color'),
                accent_color=translated_char.get('accent_color')
            ))
        except Exception as e:
            print(f"Error processing character data: {e}")
            continue

    # Сортировка по sort_order
    characters.sort(key=lambda x: x.sort_order)
    return characters

def get_character(character_id: str, lang: Optional[str] = "ru") -> dict:
    """
    Получить детали персонажа по ID с переводом.
    Поддерживает три структуры:
    1. Старая: characters/character_id.json
    2. Legacy: characters/character_id/character.json (с translations внутри)
    3. Новая: characters/character_id/config.json + locales/{lang}/character.json
    
    Автоматически загружает сцены из characters/character_id/scenes.json если они существуют.
    """
    char_data = None
    is_new_structure = False
    structure_type = None
    
    character_dir = os.path.join(CHARACTERS_DIR, character_id)
    
    # Проверяем новейшую структуру (config.json + locales)
    config_path = os.path.join(character_dir, 'config.json')
    locale_char_path = os.path.join(character_dir, 'locales', lang, 'character.json')
    
    if os.path.exists(config_path) and os.path.exists(locale_char_path):
        try:
            # Загружаем конфиг
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            # Загружаем локализованный контент
            with open(locale_char_path, 'r', encoding='utf-8') as f:
                locale_data = json.load(f)
            
            # Объединяем config и локализованные данные
            char_data = {**config_data, **locale_data}
            is_new_structure = True
            structure_type = "new_locales"
            print(f"📂 [API] Загружен персонаж {character_id} (новая структура с locales/{lang})")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error loading character from locales structure: {str(e)}")
    
    # Если не найдено, проверяем legacy структуру (папка с character.json)
    elif os.path.exists(os.path.join(character_dir, 'character.json')):
        try:
            with open(os.path.join(character_dir, 'character.json'), 'r', encoding='utf-8') as f:
                char_data = json.load(f)
                is_new_structure = True
                structure_type = "legacy_folder"
                print(f"📂 [API] Загружен персонаж {character_id} (legacy папка)")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error loading character from legacy structure: {str(e)}")
    
    # Если не найдено, проверяем старую структуру (файл .json)
    else:
        old_structure_path = os.path.join(CHARACTERS_DIR, f"{character_id}.json")
        if os.path.exists(old_structure_path):
            try:
                with open(old_structure_path, 'r', encoding='utf-8') as f:
                    char_data = json.load(f)
                    structure_type = "legacy_file"
                    print(f"📂 [API] Загружен персонаж {character_id} (legacy файл)")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Error loading character from old structure: {str(e)}")
        else:
            raise HTTPException(status_code=404, detail="Character not found")
    
    if char_data is None:
        raise HTTPException(status_code=404, detail="Character not found")
    
    try:
        # Если используется новая структура, загружаем сцены из папки персонажа
        if is_new_structure:
            scenes_path = os.path.join(CHARACTERS_DIR, character_id, 'scenes.json')
            if os.path.exists(scenes_path):
                try:
                    with open(scenes_path, 'r', encoding='utf-8') as f:
                        character_scenes = json.load(f)
                        # Собираем ID всех сцен персонажа
                        scene_ids = [scene.get('id') for scene in character_scenes if scene.get('id')]
                        # ВСЕГДА обновляем available_scenes данными из scenes.json
                        char_data['available_scenes'] = scene_ids
                        print(f"🎬 [API/CHARACTERS] Персонаж {character_id}: загружено {len(scene_ids)} сцен из scenes.json")
                        print(f"🎬 [API/CHARACTERS] ID сцен: {scene_ids}")
                except Exception as e:
                    print(f"⚠️ [API/CHARACTERS] Ошибка при загрузке сцен для {character_id}: {e}")
            else:
                print(f"⚠️ [API/CHARACTERS] Файл scenes.json не найден для {character_id}")
        else:
            # Для старой структуры просто логируем что используется available_scenes из файла
            print(f"🎬 [API/CHARACTERS] Персонаж {character_id}: используется старая структура, available_scenes из character.json")
        
        # Применяем перевод
        translated_char = translate_character(char_data, lang)
        
        # Конвертируем относительный путь изображения в полный URL
        image_path = translated_char.get('image', '')
        if image_path and not image_path.startswith('http'):
            # Если путь не начинается с http, добавляем базовый URL API
            if image_path.startswith('images/'):
                translated_char['image'] = f"/{image_path}"
            else:
                translated_char['image'] = f"/images/{image_path}"
        
        # Обрабатываем intro_image URL
        intro_image_path = translated_char.get('intro_image', '')
        if intro_image_path:
            if not intro_image_path.startswith('http'):
                if intro_image_path.startswith('images/'):
                    translated_char['intro_image'] = f"/{intro_image_path}"
                else:
                    translated_char['intro_image'] = f"/images/{intro_image_path}"
            else:
                translated_char['intro_image'] = intro_image_path
        
        # Добавляем URL аватарки персонажа
        translated_char['avatar_url'] = f"/images/{character_id}/ava.jpg"
        
        return translated_char
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing character: {str(e)}")


def get_character_temperament(character_id: str, lang: Optional[str] = "ru") -> dict:
    """
    Получить темперамент персонажа по ID
    
    Args:
        character_id: ID персонажа
        lang: Язык (ru/en)
        
    Returns:
        Словарь с информацией о темпераменте персонажа
    """
    # Загружаем полные данные персонажа
    char_data = get_character(character_id, lang)
    
    try:
        # Анализируем темперамент с учётом языка
        temperament_profile = TemperamentAnalyzer.analyze_character(char_data, lang)
        
        # Получаем имя из профилей
        temp_profiles = TemperamentAnalyzer.TEMPERAMENT_PROFILES
        temp_data = temp_profiles.get(temperament_profile.type, temp_profiles["сангвиник_игривый"])
        
        # Формируем ответ с расширенными данными
        return {
            "character_id": character_id,
            "temperament": {
                "type": temperament_profile.type,
                "subtype": temperament_profile.subtype,
                "icon": temperament_profile.icon,
                "name": temp_data[f"name_{lang}"],
                "description": temperament_profile.description,
                "traits": temperament_profile.traits,
                "communication_style": temperament_profile.communication_style,
                "evolution_pattern": temperament_profile.evolution_pattern,
                "emoji_style": temperament_profile.emoji_style,
                "ai_temperature": temperament_profile.ai_temperature,
                # Новые поля из улучшенного анализатора
                "dominance_level": temperament_profile.dominance_level,
                "warmth_level": temperament_profile.warmth_level,
                "confidence_score": temperament_profile.confidence_score,
                # Детали анализа (измерения)
                "dimensions": temperament_profile.analysis_details.get("dimensions", {})
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing temperament: {str(e)}")
