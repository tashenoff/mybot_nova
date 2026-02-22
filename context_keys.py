"""
Утилиты для работы с контекстными ключами персонажей.

Контекстный ключ объединяет role_id и character_id для разделения
историй, памяти и прогресса по ролям в мирах.

Формат: "{role_id}_{character_id}" или просто "{character_id}" для миров без ролей.
"""

from typing import Optional, Tuple


def get_character_context_key(character_id: str, role_id: Optional[str] = None) -> str:
    """
    Создает контекстный ключ для персонажа с учетом роли.
    
    Args:
        character_id: ID персонажа (например "vhunter", "ayako")
        role_id: ID роли в мире (например "alpha", "omega", "detective", "yakuza")
                 Если None - возвращает просто character_id
    
    Returns:
        str: Контекстный ключ вида "role_character" или "character"
        
    Examples:
        >>> get_character_context_key("vhunter", "alpha")
        "alpha_vhunter"
        >>> get_character_context_key("vhunter", "omega")
        "omega_vhunter"
        >>> get_character_context_key("ayako", None)
        "ayako"
    """
    if role_id:
        context_key = f"{role_id}_{character_id}"
        print(f"🔑 [CONTEXT_KEY] Создан: {context_key} (role={role_id}, char={character_id})")
        return context_key
    
    print(f"🔑 [CONTEXT_KEY] Создан: {character_id} (без роли)")
    return character_id


def parse_character_context_key(context_key: str) -> Tuple[Optional[str], str]:
    """
    Парсит контекстный ключ обратно в role_id и character_id.
    
    Args:
        context_key: Контекстный ключ вида "role_character" или "character"
    
    Returns:
        tuple: (role_id, character_id)
               role_id будет None если ключ без роли
    
    Examples:
        >>> parse_character_context_key("alpha_vhunter")
        ("alpha", "vhunter")
        >>> parse_character_context_key("omega_vhunter")
        ("omega", "vhunter")
        >>> parse_character_context_key("ayako")
        (None, "ayako")
    """
    parts = context_key.split('_', 1)  # maxsplit=1 делит только по первому _
    
    if len(parts) == 2:
        role_id, character_id = parts
        print(f"🔓 [CONTEXT_KEY] Распарсен: {context_key} -> role={role_id}, char={character_id}")
        return role_id, character_id
    
    # Нет разделителя - ключ без роли
    print(f"🔓 [CONTEXT_KEY] Распарсен: {context_key} -> без роли")
    return None, parts[0]


def validate_context_key(context_key: str) -> bool:
    """
    Валидирует формат контекстного ключа.
    
    Args:
        context_key: Ключ для проверки
        
    Returns:
        bool: True если ключ валиден
    """
    if not context_key or not isinstance(context_key, str):
        print(f"❌ [CONTEXT_KEY] Невалидный: {context_key}")
        return False
    
    # Проверяем что нет двойных/тройных подчеркиваний
    if '__' in context_key or '___' in context_key:
        print(f"❌ [CONTEXT_KEY] Содержит множественные подчеркивания: {context_key}")
        return False
    
    # Проверяем что максимум один разделитель _
    if context_key.count('_') > 1:
        print(f"❌ [CONTEXT_KEY] Содержит больше одного разделителя: {context_key}")
        return False
    
    return True
