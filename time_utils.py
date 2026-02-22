from datetime import datetime, timedelta
from typing import Tuple, Dict

def get_greeting(time_of_day: str) -> str:
    """
    Возвращает приветствие в зависимости от времени суток
    
    Args:
        time_of_day (str): Время суток на русском
        
    Returns:
        str: Соответствующее приветствие
    """
    greetings = {
        "утро": "доброе утро",
        "день": "добрый день",
        "вечер": "добрый вечер",
        "ночь": "доброй ночи"
    }
    return greetings.get(time_of_day, "здравствуйте")

def get_time_of_day(user_offset: int = 0) -> Tuple[str, str, datetime]:
    """
    Определяет время суток на основе смещения времени пользователя.
    
    Args:
        user_offset (int): Смещение времени пользователя в часах
        
    Returns:
        Tuple[str, str, datetime]: Кортеж (время суток на русском, время суток на английском, время пользователя)
    """
    user_time = datetime.utcnow() + timedelta(hours=user_offset)
    
    if 5 <= user_time.hour < 12:
        return "утро", "morning", user_time
    elif 12 <= user_time.hour < 17:
        return "день", "day", user_time
    elif 17 <= user_time.hour < 23:
        return "вечер", "evening", user_time
    else:
        return "ночь", "night", user_time


def get_current_season(user_offset: int = 0) -> Tuple[str, str]:
    """
    Определяет текущее время года на основе текущей даты.
    
    Args:
        user_offset (int): Смещение времени пользователя в часах (влияет на дату)
        
    Returns:
        Tuple[str, str]: Кортеж (время года на русском, время года на английском)
    """
    from datetime import date
    user_date = date.today()
    if user_offset:
        from datetime import timedelta
        utc_now = datetime.utcnow()
        user_datetime = utc_now + timedelta(hours=user_offset)
        user_date = user_datetime.date()
    
    month = user_date.month
    
    if month in [12, 1, 2]:
        return "зима", "winter"
    elif month in [3, 4, 5]:
        return "весна", "spring"
    elif month in [6, 7, 8]:
        return "лето", "summer"
    elif month in [9, 10, 11]:
        return "осень", "autumn"
    else:
        return "неизвестно", "unknown"
