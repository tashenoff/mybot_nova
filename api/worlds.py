import os
import json
import sys
from fastapi import HTTPException
from .schemas import World, WorldRole, Character
from typing import List, Optional

# Добавляем путь к родительской директории для импорта модулей
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from translation_helper import translate_character, translate_world

WORLDS_FILE = os.path.join(os.path.dirname(__file__), '..', 'worlds.json')
CHARACTERS_DIR = os.path.join(os.path.dirname(__file__), '..', 'characters')

def get_worlds(lang: Optional[str] = "ru") -> List[World]:
    """Получить список всех миров с переводом."""
    if not os.path.exists(WORLDS_FILE):
        raise HTTPException(status_code=500, detail="Worlds file not found")

    try:
        with open(WORLDS_FILE, 'r', encoding='utf-8') as f:
            worlds_data = json.load(f)
            # Применяем перевод к каждому миру
            translated_worlds = []
            for world in worlds_data:
                translated_world = translate_world(world, lang)
                
                # Конвертируем относительный путь изображения в полный URL
                image_path = translated_world.get('image', '')
                if image_path and not image_path.startswith('http'):
                    if image_path.startswith('images/'):
                        translated_world['image'] = f"/{image_path}"
                    else:
                        translated_world['image'] = f"/images/{image_path}"
                
                # Преобразуем роли в список WorldRole если они есть
                roles_data = translated_world.get('roles', {})
                if roles_data:
                    roles_list = []
                    for role_id, role_info in roles_data.items():
                        # Обрабатываем изображение роли
                        role_image = role_info.get('image', '')
                        if role_image and not role_image.startswith('http'):
                            if role_image.startswith('images/player/'):
                                role_image = f"/{role_image}"
                            else:
                                role_image = f"/images/player/{role_image}"
                        
                        roles_list.append({
                            'id': role_id,
                            'name': role_info.get('name', role_id),
                            'description': role_info.get('user_description', ''),
                            'image': role_image if role_image else None
                        })
                    translated_world['roles'] = roles_list
                else:
                    translated_world['roles'] = None
                
                translated_worlds.append(translated_world)
            
            return [World(**world) for world in translated_worlds]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading worlds: {str(e)}")

def get_world(world_id: str, lang: Optional[str] = "ru") -> World:
    """Получить детали мира по ID с переводом."""
    worlds = get_worlds(lang)
    for world in worlds:
        if world.id == world_id:
            return world
    raise HTTPException(status_code=404, detail="World not found")

def get_world_characters(world_id: str, lang: Optional[str] = "ru") -> List[Character]:
    """
    Получить список всех персонажей, принадлежащих конкретному миру.
    Возвращает только enabled персонажей с поддержкой переводов.
    Поддерживает три структуры:
    1. Legacy файл: characters/character_name.json
    2. Legacy папка: characters/character_name/character.json
    3. Новая: characters/character_name/config.json + locales/{lang}/character.json
    """
    # Сначала проверяем, что мир существует
    world = get_world(world_id, lang)
    
    characters = []
    chars_dir = CHARACTERS_DIR

    if not os.path.exists(chars_dir):
        raise HTTPException(status_code=500, detail="Characters directory not found")

    for item_name in os.listdir(chars_dir):
        item_path = os.path.join(chars_dir, item_name)
        char_data = None
        
        # Проверяем старую структуру: файл .json
        if os.path.isfile(item_path) and item_name.endswith('.json'):
            try:
                with open(item_path, 'r', encoding='utf-8') as f:
                    char_data = json.load(f)
                    print(f"📂 [WORLDS_API] Загружен {item_name} (legacy файл)")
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
                    print(f"📂 [WORLDS_API] Загружен {item_name} (новая структура locales/{lang})")
                except Exception as e:
                    print(f"Error loading character from {item_name} (new structure): {e}")
                    continue
            
            # Legacy структура: папка с character.json
            elif os.path.exists(os.path.join(item_path, 'character.json')):
                try:
                    with open(os.path.join(item_path, 'character.json'), 'r', encoding='utf-8') as f:
                        char_data = json.load(f)
                        print(f"📂 [WORLDS_API] Загружен {item_name} (legacy папка)")
                except Exception as e:
                    print(f"Error loading character from {item_name}/character.json: {e}")
                    continue
        
        if char_data is None:
            continue
        
        # Фильтруем: только enabled персонажи из нужного мира
        if not char_data.get('enabled', False):
            continue
        
        if char_data.get('world_id') != world_id:
            continue
            
        try:
            # Конвертируем относительный путь изображения в полный URL
            image_path = char_data.get('image', '')
            if image_path and not image_path.startswith('http'):
                if image_path.startswith('images/'):
                    image_url = f"/{image_path}"
                else:
                    image_url = f"/images/{image_path}"
            else:
                image_url = image_path
            
            # Применяем перевод
            translated_char = translate_character(char_data, lang)
            
            characters.append(Character(
                id=translated_char.get('id'),
                name=translated_char.get('name'),
                sort_order=translated_char.get('sort_order', 0),
                world_id=translated_char.get('world_id'),
                description=translated_char.get('description'),
                short_description=translated_char.get('short_description'),
                image=image_url,
                enabled=translated_char.get('enabled', False),
                premium_only=translated_char.get('premium_only', False),
                is_roleplay_bot=translated_char.get('is_roleplay_bot', False)
            ))
        except Exception as e:
            print(f"Error processing character data: {e}")
            continue

    # Сортировка по sort_order
    characters.sort(key=lambda x: x.sort_order)
    return characters
