"""
Модуль для визуализации уровня отношений
"""

def get_heart_level(level: int) -> str:
    """
    Возвращает визуализацию сердечками по уровню отношений.
    От холодного синего до горячего красного.
    
    Args:
        level: Уровень отношений от 0 до 100
        
    Returns:
        Строка с сердечками
    """
    if level == 0:
        return "🖤"  # Черное сердце
    elif level <= 20:
        return "💙"  # Синее - холодное
    elif level <= 40:
        return "💚"  # Зеленое - дружеское
    elif level <= 60:
        return "💛"  # Желтое - теплое
    elif level <= 80:
        return "🧡"  # Оранжевое - страстное
    else:
        return "❤️"  # Красное - любовь


def create_squares_bar(level: int, max_squares: int = 6) -> str:
    """
    Создает прогресс-бар из квадратиков (минималистичная версия).
    
    Args:
        level: Уровень отношений от 0 до 100
        max_squares: Максимальное количество квадратиков (по умолчанию 6)
        
    Returns:
        Строка с квадратиками
    """
    filled = int(level / 100 * max_squares)
    empty = max_squares - filled
    
    # Заполненные и пустые квадраты
    bar = "■" * filled + "□" * empty
    
    return bar


def create_progress_bar(level: int, length: int = 10) -> str:
    """
    Создает визуальный прогресс-бар для уровня отношений.
    
    Args:
        level: Уровень отношений от 0 до 100
        length: Длина прогресс-бара в символах
        
    Returns:
        Строка с прогресс-баром
    """
    filled = int(level / 100 * length)
    empty = length - filled
    
    # Используем разные символы для заполненной и пустой части
    bar = "█" * filled + "░" * empty
    
    return bar


def visualize_relationship(level: int, level_name: str) -> str:
    """
    Создает визуальное представление уровня отношений с квадратиками.
    
    Примеры:
    - 1/100:   ■□□□□□ *1/100* 😇
    - 19/100:  ■□□□□□ *19/100* 😇
    - 39/100:  ■■□□□□ *39/100* 😉
    - 67/100:  ■■■■□□ *67/100* 🔥
    - 80/100:  ■■■■■□ *80/100* 🔥
    - 100/100: ■■■■■■ *100/100* 🍑
    
    Args:
        level: Уровень отношений от 0 до 100
        level_name: Название уровня (эмодзи)
        
    Returns:
        Отформатированная строка с визуализацией
    """
    squares_bar = create_squares_bar(level, max_squares=6)
    
    result = f"\n—\n{squares_bar} *{level}/100* {level_name}"
    
    return result


def visualize_relationship_with_bar(level: int, level_name: str) -> str:
    """
    Визуализация с сердечком + прогресс-баром (альтернативный вариант).
    
    Пример: ❤️ ████████░░ 80/100 🔥
    
    Args:
        level: Уровень отношений от 0 до 100
        level_name: Название уровня (эмодзи)
        
    Returns:
        Отформатированная строка с визуализацией
    """
    heart_emoji = get_heart_level(level)
    progress_bar = create_progress_bar(level, length=10)
    
    result = f"\n—\n{heart_emoji} `{progress_bar}` *{level}/100* {level_name}"
    
    return result
