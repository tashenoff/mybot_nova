"""
Загрузчик данных для бота Venice AI.
Централизованный модуль для загрузки всех JSON-данных.
"""
import json
import logging
from typing import List, Dict, Any
import os

logger = logging.getLogger(__name__)

# Пути к файлам данных
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHARACTERS_DIR = os.path.join(BASE_DIR, 'characters')
TEMPLATE_FILE = os.path.join(BASE_DIR, 'character_template.json')
GREETINGS_FILE = os.path.join(BASE_DIR, 'greetings.json')
GIFTS_FILE = os.path.join(BASE_DIR, 'gifts.json')
SCENES_FILE = os.path.join(BASE_DIR, 'scenes.json')
GAME_MODES_FILE = os.path.join(BASE_DIR, 'game_modes.json')
WORLDS_FILE = os.path.join(BASE_DIR, 'worlds.json')
POSE_FILE = os.path.join(BASE_DIR, 'pose.json')
PRICING_FILE = os.path.join(BASE_DIR, 'pricing.json')


def deep_merge(source, destination):
    """Рекурсивно объединяет словари."""
    for key, value in source.items():
        if isinstance(value, dict):
            # Получаем словарь или создаем новый
            node = destination.setdefault(key, {})
            deep_merge(value, node)
        else:
            destination[key] = value
    return destination


def load_character_with_locale(item_path: str, item_name: str, locale: str = 'ru') -> Dict[str, Any]:
    """
    Загружает персонажа с поддержкой локализации.
    
    Поддерживаемые структуры:
    1. Legacy с translations: characters/name/character.json (с полем translations)
    2. Legacy без папки: characters/name.json
    3. Новая с locales: characters/name/config.json + locales/ru/character.json
    
    Args:
        item_path: Путь к папке/файлу персонажа
        item_name: Имя папки/файла
        locale: Локаль для загрузки (по умолчанию 'ru')
    
    Returns:
        Dict с данными персонажа или None
    """
    char_data = None
    char_id = None
    structure_type = None
    
    # Legacy структура 1: Файл characters/name.json
    if os.path.isfile(item_path) and item_name.endswith('.json'):
        try:
            with open(item_path, "r", encoding="utf-8") as f:
                char_data = json.load(f)
                char_id = char_data.get('id', item_name.replace('.json', ''))
                structure_type = "legacy_file"
                logger.info(f"📂 Загружен персонаж (legacy файл): {char_id}")
        except Exception as e:
            logger.error(f"Ошибка при загрузке персонажа {item_name}: {e}")
            return None
    
    # Папочные структуры
    elif os.path.isdir(item_path):
        config_file = os.path.join(item_path, 'config.json')
        character_file = os.path.join(item_path, 'character.json')
        locale_dir = os.path.join(item_path, 'locales', locale)
        locale_char_file = os.path.join(locale_dir, 'character.json')
        
        # Новая структура: config.json + locales/ru/character.json
        if os.path.exists(config_file) and os.path.exists(locale_char_file):
            try:
                # Загружаем конфиг (технические настройки)
                with open(config_file, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
                
                # Загружаем локализованный контент
                with open(locale_char_file, "r", encoding="utf-8") as f:
                    locale_data = json.load(f)
                
                # Объединяем конфиг и локализованные данные
                char_data = deep_merge(config_data, {})
                char_data = deep_merge(locale_data, char_data)
                
                char_id = config_data.get('id', item_name)
                structure_type = "new_locales"
                logger.info(f"📂 Загружен персонаж (новая структура с locales/{locale}): {char_id}")
            except Exception as e:
                logger.error(f"Ошибка при загрузке персонажа из новой структуры {item_name}: {e}")
                return None
        
        # Legacy структура 2: character.json с translations внутри
        elif os.path.exists(character_file):
            try:
                with open(character_file, "r", encoding="utf-8") as f:
                    char_data = json.load(f)
                    char_id = char_data.get('id', item_name)
                    structure_type = "legacy_folder"
                    
                    # Если есть translations и запрошена не русская локаль, применяем переводы
                    if locale != 'ru' and 'translations' in char_data and locale in char_data['translations']:
                        translations = char_data['translations'][locale]
                        char_data = deep_merge(char_data, {})
                        char_data = deep_merge(translations, char_data)
                        logger.info(f"📂 Загружен персонаж (legacy с переводом {locale}): {char_id}")
                    else:
                        logger.info(f"📂 Загружен персонаж (legacy папка): {char_id}")
            except Exception as e:
                logger.error(f"Ошибка при загрузке персонажа из папки {item_name}: {e}")
                return None
    
    if char_data:
        char_data['_structure_type'] = structure_type
        char_data['_loaded_locale'] = locale
    
    return char_data


def load_characters(locale: str = 'ru') -> List[Dict[str, Any]]:
    """
    Загружает всех персонажей, объединяя их с шаблоном и данными об игровых режимах.
    
    Поддерживает три структуры:
    1. Legacy файл: characters/character_name.json
    2. Legacy папка: characters/character_name/character.json (с translations внутри)
    3. Новая с локалями: characters/character_name/config.json + locales/{locale}/character.json
    
    Args:
        locale: Локаль для загрузки (по умолчанию 'ru')
    
    Returns:
        List с данными всех персонажей
    """
    characters = []
    try:
        # 1. Загружаем шаблон
        with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
            template = json.load(f)

        # 2. Загружаем библиотеку игровых режимов
        with open(GAME_MODES_FILE, "r", encoding="utf-8") as f:
            game_modes_library = {mode['mode_id']: mode for mode in json.load(f)}

        # 3. Проходим по всем файлам и папкам в characters
        for item_name in os.listdir(CHARACTERS_DIR):
            item_path = os.path.join(CHARACTERS_DIR, item_name)
            
            # Загружаем персонажа с учетом локали
            char_data = load_character_with_locale(item_path, item_name, locale)
            
            if char_data is None:
                continue
            
            char_id = char_data.get('id', item_name)
                
            try:
                # 4. "Склеивание" данных: подставляем полные данные режимов по их ID
                if 'game_modes' in char_data and char_data['game_modes'] and isinstance(char_data['game_modes'][0], str):
                    mode_ids = char_data['game_modes']
                    char_data['game_modes'] = [game_modes_library.get(mode_id) for mode_id in mode_ids if mode_id in game_modes_library]

                # 5. Глубокое объединение шаблона и данных персонажа
                merged_char = deep_merge(template.copy(), {})
                merged_char = deep_merge(char_data, merged_char)

                if merged_char.get('enabled', True):
                    characters.append(merged_char)
                    logger.info(f"✅ Персонаж {char_id} добавлен в список")
                    
            except Exception as e:
                logger.error(f"Ошибка при обработке персонажа {char_id}: {e}")

    except FileNotFoundError as e:
        logger.error(f"Не найден обязательный файл (шаблон или режимы): {e}")
        return []
    except Exception as e:
        logger.error(f"Общая ошибка при загрузке персонажей: {e}")
        return []

    # Сортируем персонажей на основе поля sort_order
    characters.sort(key=lambda c: c.get('sort_order', 999))

    logger.info(f"🎭 Загружено и отсортировано {len(characters)} персонажей.")
    return characters


def load_greetings() -> Dict[str, str]:
    """Загружает приветствия из JSON-файла"""
    try:
        with open(GREETINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке приветствий: {e}")
        return {}


def load_gifts() -> List[Dict[str, Any]]:
    """Загружает подарки из JSON-файла"""
    try:
        with open(GIFTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке подарков: {e}")
        return []


def load_scenes(locale: str = 'ru') -> List[Dict[str, Any]]:
    """
    Загружает сцены из JSON-файлов с поддержкой локализации.
    
    Поддерживаемые структуры:
    1. Legacy: characters/character_name/scenes.json
    2. Новая: characters/character_name/locales/{locale}/scenes.json
    
    Args:
        locale: Локаль для загрузки (по умолчанию 'ru')
    
    Returns:
        List со всеми сценами
    """
    all_scenes = []
    
    # Загружаем индивидуальные сцены персонажей из папок
    try:
        for item_name in os.listdir(CHARACTERS_DIR):
            item_path = os.path.join(CHARACTERS_DIR, item_name)
            
            # Проверяем, это папка персонажа
            if os.path.isdir(item_path):
                # Новая структура с локалями
                locale_scenes_file = os.path.join(item_path, 'locales', locale, 'scenes.json')
                # Legacy структура
                legacy_scenes_file = os.path.join(item_path, 'scenes.json')
                
                scenes_file = None
                structure_type = None

                # Проверяем наличие файлов (приоритет новой структуре)
                if os.path.exists(locale_scenes_file):
                    scenes_file = locale_scenes_file
                    structure_type = "new_locales"
                elif os.path.exists(legacy_scenes_file):
                    scenes_file = legacy_scenes_file
                    structure_type = "legacy"
                
                if scenes_file:
                    # Получаем реальный ID персонажа
                    config_file = os.path.join(item_path, 'config.json')
                    character_file = os.path.join(item_path, 'character.json')
                    real_character_id = item_name  # fallback на имя папки
                    
                    if os.path.exists(config_file):
                        try:
                            with open(config_file, "r", encoding="utf-8") as cf:
                                config_data = json.load(cf)
                                real_character_id = config_data.get('id', item_name)
                        except Exception as e:
                            logger.warning(f"🎬 [SCENES_LOADER] Не удалось прочитать ID из config.json для {item_name}: {e}")
                    elif os.path.exists(character_file):
                        try:
                            with open(character_file, "r", encoding="utf-8") as cf:
                                char_data = json.load(cf)
                                real_character_id = char_data.get('id', item_name)
                        except Exception as e:
                            logger.warning(f"🎬 [SCENES_LOADER] Не удалось прочитать ID из character.json для {item_name}: {e}")
                    
                    try:
                        with open(scenes_file, "r", encoding="utf-8") as f:
                            character_scenes = json.load(f)
                            
                            # Автоматически добавляем character_id для сцен из папки персонажа
                            for scene in character_scenes:
                                if 'character_id' not in scene:
                                    scene['character_id'] = real_character_id
                            
                            all_scenes.extend(character_scenes)
                            logger.info(f"🎬 [SCENES_LOADER] Загружено {len(character_scenes)} сцен для {item_name} ({structure_type}, locale={locale}, character_id={real_character_id})")
                    except json.JSONDecodeError as e:
                        logger.error(f"🎬 [SCENES_LOADER] Ошибка JSON в сценах {item_name}: {e}")
                    except Exception as e:
                        logger.error(f"🎬 [SCENES_LOADER] Ошибка при загрузке сцен {item_name}: {e}")
                        
    except Exception as e:
        logger.error(f"🎬 [SCENES_LOADER] Ошибка при сканировании папок персонажей: {e}")
    
    logger.info(f"🎬 [SCENES_LOADER] Всего загружено {len(all_scenes)} сцен")
    
    if all_scenes:
        # Показываем первые несколько ID для дебага
        sample_ids = [scene.get('id', 'NO_ID') for scene in all_scenes[:5]]
        logger.info(f"🎬 [SCENES_LOADER] Примеры ID: {sample_ids}")
    
    return all_scenes


def load_worlds():
    """Загружает миры из JSON файла."""
    try:
        with open(WORLDS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error(f"Ошибка загрузки файла миров: {e}")
        return []


def load_pose_references():
    """
    Загружает библиотеку поз для генерации изображений.
    Пробует несколько возможных путей.
    Возвращает только глобальные позы для обратной совместимости.
    """
    possible_paths = [
        POSE_FILE,
        'pose.json',
        os.path.join(BASE_DIR, 'pose.json'),
        os.path.join(BASE_DIR, '..', 'pose.json')
    ]

    for path in possible_paths:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                pose_data = json.load(f)
                
                # Поддерживаем новую структуру с персонажными сценками
                if "global_poses" in pose_data:
                    global_poses = pose_data["global_poses"]
                    logger.info(f"📚 [POSE_SYSTEM] Загружены глобальные позы из библиотеки ({path}): {list(global_poses.keys())}")
                    return global_poses
                else:
                    # Обратная совместимость со старой структурой
                    logger.info(f"📚 [POSE_SYSTEM] Загружены позы (старая структура) из библиотеки ({path}): {list(pose_data.keys())}")
                    return pose_data
        except FileNotFoundError:
            continue
        except json.JSONDecodeError:
            logger.error(f"❌ [POSE_SYSTEM] Ошибка в JSON формате: {path}")
            return {}

    logger.error("❌ [POSE_SYSTEM] Файл pose.json не найден ни по одному из путей!")
    return {}




def load_character_events(character_id: str, locale: str = 'ru') -> Dict[str, Any]:
    """
    Загружает конфигурацию событий для персонажа с поддержкой локализации.
    
    Поддерживаемые структуры:
    1. Legacy: characters/character_id/events.json
    2. Новая: characters/character_id/locales/{locale}/events.json
    
    Args:
        character_id: ID персонажа
        locale: Локаль для загрузки (по умолчанию 'ru')
        
    Returns:
        Dict с конфигурацией событий или пустой dict если файл не найден
    """
    try:
        character_path = os.path.join(CHARACTERS_DIR, character_id)
        
        # Новая структура с локалями
        locale_events_file = os.path.join(character_path, 'locales', locale, 'events.json')
        # Legacy структура
        legacy_events_file = os.path.join(character_path, 'events.json')
        
        # Проверяем наличие файлов (приоритет новой структуре)
        if os.path.exists(locale_events_file):
            with open(locale_events_file, "r", encoding="utf-8") as f:
                logger.info(f"📅 [EVENTS_LOADER] Загружены события для {character_id} (новая структура, locale={locale})")
                return json.load(f)
        elif os.path.exists(legacy_events_file):
            with open(legacy_events_file, "r", encoding="utf-8") as f:
                logger.info(f"📅 [EVENTS_LOADER] Загружены события для {character_id} (legacy)")
                return json.load(f)
        else:
            logger.warning(f"📅 [EVENTS_LOADER] Файл событий не найден для персонажа {character_id}")
            return {}
    except Exception as e:
        logger.error(f"📅 [EVENTS_LOADER] Ошибка при загрузке событий персонажа {character_id}: {e}")
        return {}


def load_pricing() -> Dict[str, Any]:
    """Загружает конфигурацию цен из JSON-файла"""
    try:
        with open(PRICING_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке конфигурации цен: {e}")
        return {"free_messages_per_day": 10, "message_cost_in_crystals": 1}  #значения по умолчанию
