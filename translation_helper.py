"""
Система переводов для персонажей и сцен.
"""
import re
import logging

logger = logging.getLogger(__name__)


def detect_user_language(message: str) -> str:
    """
    Определяет язык сообщения пользователя на основе алфавита.
    
    Args:
        message (str): Сообщение пользователя
    
    Returns:
        str: Код языка ('ru' для русского, 'en' для английского)
    """
    if not message:
        return 'ru'  # По умолчанию русский
    
    # Убираем пробелы, эмодзи, цифры и знаки препинания
    clean_text = re.sub(r'[^\w]', '', message)
    
    # Проверяем наличие кириллических символов
    has_cyrillic = bool(re.search(r'[а-яё]', clean_text.lower()))
    
    # Если есть кириллица - это русский
    if has_cyrillic:
        return 'ru'
    
    # Если есть латинские буквы и нет кириллицы - английский
    has_latin = bool(re.search(r'[a-z]', clean_text.lower()))
    if has_latin:
        return 'en'
    
    # По умолчанию русский (для случаев только эмодзи/цифр)
    return 'ru'


def get_language_instruction(detected_language: str) -> str:
    """
    Возвращает усиленную инструкцию для ИИ по языку ответа.
    
    Args:
        detected_language (str): Определенный язык пользователя
    
    Returns:
        str: Инструкция для ИИ
    """
    if detected_language == 'en':
        return """
🇺🇸🇺🇸🇺🇸 CRITICAL LANGUAGE OVERRIDE 🇺🇸🇺🇸🇺🇸
USER IS WRITING IN ENGLISH - YOU MUST RESPOND IN ENGLISH!
ВСЕГДА ОТВЕЧАЙ НА АНГЛИЙСКОМ! RESPOND IN ENGLISH ONLY!
🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸🇺🇸
"""
    else:
        return """
🇷🇺🇷🇺🇷🇺 КРИТИЧЕСКОЕ ЯЗЫКОВОЕ ПЕРЕОПРЕДЕЛЕНИЕ 🇷🇺🇷🇺🇷🇺
ПОЛЬЗОВАТЕЛЬ ПИШЕТ НА РУССКОМ - ТЫ ДОЛЖНА ОТВЕЧАТЬ НА РУССКОМ!
ALWAYS RESPOND IN RUSSIAN! ОТВЕЧАЙ ТОЛЬКО НА РУССКОМ!
🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺🇷🇺
"""

def translate_character(character_data, language='ru'):
    """
    Переводит данные персонажа на указанный язык.
    
    Args:
        character_data (dict): Данные персонажа
        language (str): Код языка ('ru' или 'en')
    
    Returns:
        dict: Переведенные данные персонажа
    """
    if language == 'ru' or 'translations' not in character_data:
        return character_data
    
    translated_data = character_data.copy()
    translations = character_data.get('translations', {})
    lang_translations = translations.get(language, {})
    
    # Переводим основные поля
    for field in ['name', 'description', 'short_description']:
        if field in lang_translations:
            translated_data[field] = lang_translations[field]
    
    # Переводим relationships (отношения с другими персонажами)
    if 'relationships' in lang_translations and lang_translations['relationships']:
        translated_data['relationships'] = lang_translations['relationships']
    
    return translated_data


def translate_clothing_item(clothing_item, language='ru'):
    """
    Переводит данные элемента одежды на указанный язык.
    
    Args:
        clothing_item (dict): Данные элемента одежды
        language (str): Код языка ('ru' или 'en')
    
    Returns:
        dict: Переведенные данные элемента одежды
    """
    if language == 'ru' or 'translations' not in clothing_item:
        return clothing_item
    
    translated_item = clothing_item.copy()
    translations = clothing_item.get('translations', {})
    lang_translations = translations.get(language, {})
    
    # Переводим основные поля
    for field in ['name', 'description', 'ai_description']:
        if field in lang_translations:
            translated_item[field] = lang_translations[field]
    
    return translated_item


def translate_clothing_data(clothing_data, language='ru'):
    """
    Переводит данные всей коллекции одежды на указанный язык.
    
    Args:
        clothing_data (dict): Данные коллекции одежды
        language (str): Код языка ('ru' или 'en')
    
    Returns:
        dict: Переведенные данные коллекции одежды
    """
    if language == 'ru':
        return clothing_data
    
    translated_data = {}
    
    for character_id, character_clothing in clothing_data.items():
        translated_character = character_clothing.copy()
        
        if 'items' in character_clothing:
            translated_items = []
            for item in character_clothing['items']:
                translated_item = translate_clothing_item(item, language)
                translated_items.append(translated_item)
            translated_character['items'] = translated_items
        
        translated_data[character_id] = translated_character
    
    return translated_data


def translate_world(world_data, language='ru'):
    """
    Переводит данные мира на указанный язык.
    Поддерживает как старый формат (translations), так и новый (поля с суффиксом _en).
    
    Args:
        world_data (dict): Данные мира
        language (str): Код языка ('ru' или 'en')
    
    Returns:
        dict: Переведенные данные мира
    """
    if language == 'ru':
        return world_data
    
    translated_data = world_data.copy()
    
    # Новый формат: поля с суффиксом _en
    if language == 'en':
        for field in ['name', 'description']:
            en_field = f'{field}_en'
            if en_field in world_data:
                translated_data[field] = world_data[en_field]
        
        # Переводим роли, если они есть
        if 'roles' in world_data and isinstance(world_data['roles'], dict):
            translated_roles = {}
            for role_id, role_data in world_data['roles'].items():
                translated_role = role_data.copy()
                
                # Переводим поля роли
                for field in ['name', 'user_description']:
                    en_field = f'{field}_en'
                    if en_field in role_data:
                        translated_role[field] = role_data[en_field]
                
                translated_roles[role_id] = translated_role
            
            translated_data['roles'] = translated_roles
    
    # Старый формат: поле translations (для обратной совместимости)
    elif 'translations' in world_data:
        translations = world_data.get('translations', {})
        lang_translations = translations.get(language, {})
        
        # Переводим основные поля
        for field in ['name', 'description']:
            if field in lang_translations:
                translated_data[field] = lang_translations[field]
    
    return translated_data


def translate_scene(scene_data, language='ru'):
    """
    Переводит данные сцены на указанный язык.
    Поддерживает два формата:
    1. Старый формат: поле 'translations' с вложенными переводами
    2. Новый формат: поля с суффиксом '_en' (например, intro_text_en, name_en)
    
    ВАЖНО: scene_prompt НИКОГДА не переводится - он всегда остается на английском для генерации изображений!
    
    Args:
        scene_data (dict): Данные сцены
        language (str): Код языка ('ru' или 'en')
    
    Returns:
        dict: Переведенные данные сцены
    """
    if language == 'ru':
        return scene_data
    
    translated_data = scene_data.copy()
    
    # НОВЫЙ ФОРМАТ: Поля с суффиксом _en (приоритет)
    if language == 'en':
        for field in ['name', 'intro_text', 'return_text', 'locked_name', 'description', 'ai_prompt']:
            en_field = f'{field}_en'
            if en_field in scene_data:
                translated_data[field] = scene_data[en_field]
                logger.debug(f"🌐 [TRANSLATE] Применен перевод {field}: {scene_data[en_field][:50] if isinstance(scene_data[en_field], str) else scene_data[en_field]}...")
        
        # ПОДДЕРЖКА role_variants (для персонажей с разными ролями, например Ayako)
        if 'role_variants' in scene_data and isinstance(scene_data['role_variants'], dict):
            translated_variants = {}
            for role_id, role_data in scene_data['role_variants'].items():
                translated_role = role_data.copy()
                
                # Переводим поля внутри каждого варианта роли
                for field in ['intro_text', 'return_text', 'ai_prompt']:
                    en_field = f'{field}_en'
                    if en_field in role_data:
                        translated_role[field] = role_data[en_field]
                        logger.debug(f"🌐 [TRANSLATE] Применен перевод role_variants.{role_id}.{field}")
                
                translated_variants[role_id] = translated_role
            
            translated_data['role_variants'] = translated_variants
    
    # СТАРЫЙ ФОРМАТ: Поле 'translations' (для обратной совместимости)
    if 'translations' in scene_data:
        translations = scene_data.get('translations', {})
        lang_translations = translations.get(language, {})
        
        # Переводим основные поля, НО НЕ scene_prompt!
        for field in ['name', 'intro_text', 'return_text', 'locked_name', 'description', 'ai_prompt']:
            if field in lang_translations:
                translated_data[field] = lang_translations[field]
        
        # ПОДДЕРЖКА role_variants в translations (старый формат)
        if 'role_variants' in lang_translations and isinstance(lang_translations['role_variants'], dict):
            if 'role_variants' not in translated_data:
                translated_data['role_variants'] = scene_data.get('role_variants', {}).copy()
            
            for role_id, role_translations in lang_translations['role_variants'].items():
                if role_id in translated_data['role_variants']:
                    for field, value in role_translations.items():
                        translated_data['role_variants'][role_id][field] = value
                        logger.debug(f"🌐 [TRANSLATE] Применен перевод (старый формат) role_variants.{role_id}.{field}")
    
    # ВАЖНО: scene_prompt ВСЕГДА остается на английском языке для генерации изображений
    # Даже если в переводах есть переведенный scene_prompt, мы его игнорируем
    original_scene_prompt = scene_data.get('scene_prompt')
    if original_scene_prompt:
        translated_data['scene_prompt'] = original_scene_prompt
        logger.info(f"🎬 [TRANSLATION_FIX] Сохранен английский scene_prompt: {original_scene_prompt[:50]}...")
    
    return translated_data
