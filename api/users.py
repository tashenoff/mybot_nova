import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import (
    add_or_get_user,
    get_user_subscription,
    is_premium_user,
    get_free_images_today,
    get_bonus_images_today,
    get_messages_today,
    get_crystal_balance
)
from .schemas import UserProfile, Subscription
from data_loader import load_pricing, load_characters
from datetime import datetime
from typing import Dict, Any
import math
from config import MODEL_ID, ADMIN_USER_IDS

async def get_user_profile(user_id: int) -> Dict[str, Any]:
    """Получает полную информацию о профиле пользователя."""
    try:
        # Получаем или создаем пользователя
        user_data = await add_or_get_user(user_id)
        
        # Получаем подписку
        subscription_data = await get_user_subscription(user_id)
        
        # Проверяем премиум статус
        is_premium = await is_premium_user(user_id)
        if user_id in ADMIN_USER_IDS:
            is_premium = True
         
        # Получаем лимиты изображений
        free_images = await get_free_images_today(user_id)
        bonus_images = await get_bonus_images_today(user_id)
        
        # Получаем информацию о кристаллах и сообщениях
        crystal_balance = await get_crystal_balance(user_id)
        messages_today = await get_messages_today(user_id)
        
    except Exception as e:
        raise Exception(f"Ошибка получения данных пользователя: {str(e)}")
    
    # Вычисляем количество дней до окончания подписки
    days_remaining = None
    if subscription_data['expires_at'] and is_premium:
        try:
            expires_at_raw = subscription_data['expires_at']
            
            # Исправлена обработка разных типов данных
            if isinstance(expires_at_raw, str):
                if 'Z' in expires_at_raw:
                    expires_at = datetime.fromisoformat(expires_at_raw.replace('Z', '+00:00'))
                else:
                    expires_at = datetime.fromisoformat(expires_at_raw)
            elif isinstance(expires_at_raw, datetime):
                expires_at = expires_at_raw
            else:
                expires_at = None
            
            if expires_at:
                # Убираем timezone для корректного расчета
                expires_at_naive = expires_at.replace(tzinfo=None) if expires_at.tzinfo else expires_at
                time_delta = expires_at_naive - datetime.now()
                
                # ИСПРАВЛЕНИЕ: Используем округление ВВЕРХ для корректного отображения дней
                # Если осталось 23 часа - должно показать 1 день, а не 0
                total_seconds = time_delta.total_seconds()
                if total_seconds <= 0:
                    days_remaining = 0
                else:
                    # Округляем ВВЕРХ: даже 1 секунда считается как 1 день
                    days_remaining = math.ceil(total_seconds / 86400)
        except (ValueError, TypeError, AttributeError):
            days_remaining = None
    
    # Безопасная конвертация в int
    def safe_int(value, default=0):
        try:
            if value is None or value == '':
                return default
            return int(value)
        except (ValueError, TypeError):
            return default
    
    # Безопасная обработка datetime полей
    def safe_datetime(value):
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            if 'Z' in value:
                return datetime.fromisoformat(value.replace('Z', '+00:00'))
            else:
                return datetime.fromisoformat(value)
        return value
    
    # Создаем объект подписки
    subscription = Subscription(
        subscription_type=subscription_data['subscription_type'],
        is_premium=is_premium,
        expires_at=safe_datetime(subscription_data['expires_at']),
        created_at=safe_datetime(subscription_data['created_at']),
        days_remaining=safe_int(days_remaining) if days_remaining is not None else None
    )
    
    # Создаем профиль пользователя
    pricing_data = load_pricing()
    free_messages_limit_raw = pricing_data.get("settings", {}).get("free_messages_per_day", 10)
    
    profile = UserProfile(
        user_id=safe_int(user_data.get('user_id')),
        user_full_name=user_data.get('user_full_name'),
        user_username=user_data.get('user_username'),
        stars_balance=safe_int(user_data.get('stars_balance')),
        crystal_balance=safe_int(crystal_balance),
        subscription=subscription,
        free_images_today=safe_int(free_images),
        bonus_images_today=safe_int(bonus_images),
        messages_today=safe_int(messages_today),
        free_messages_limit=safe_int(free_messages_limit_raw),
        created_at=safe_datetime(user_data['created_at'])
    )
    
    return profile.dict()

async def update_user_info(user_id: int, full_name: str = None, username: str = None) -> Dict[str, Any]:
    """Обновляет информацию о пользователе."""
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from database import get_db_connection
    
    async with get_db_connection() as conn:
        cursor = await conn.cursor()
        
        updates = []
        params = []
        
        if full_name is not None:
            updates.append("user_full_name = ?")
            params.append(full_name)
        
        if username is not None:
            updates.append("user_username = ?")
            params.append(username)
        
        if updates:
            params.append(user_id)
            query = f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?"
            await cursor.execute(query, params)
            await conn.commit()
    
    # Возвращаем обновленный профиль
    return await get_user_profile(user_id)

def get_model_display_name(model_id: str, is_free_tier: bool = False) -> str:
    """
    Преобразует техническое название модели в красивое отображаемое имя.
    
    Args:
        model_id: Техническое ID модели
        is_free_tier: Используется ли бесплатный тариф
    
    Returns:
        Красивое название модели
    """
    if is_free_tier:
        return "Moon"
    
    # Маппинг технических названий на красивые
    model_names = {
        # "anthropic/claude-3-opus": "Moon-Premium",
        # "openai/gpt-4-turbo": "Moon-Premium"
    }
    
    # Если нашли в маппинге - возвращаем красивое имя
    if model_id in model_names:
        return model_names[model_id]
    
    # Для всех остальных моделей - Moon-Premium
    return "Moon-Premium"

async def get_active_model_info(user_id: int, character_id: str = None) -> Dict[str, Any]:
    """
    Получает информацию об активной AI модели для пользователя.
    
    Args:
        user_id: ID пользователя
        character_id: ID персонажа (опционально)
    
    Returns:
        Dict с информацией о модели:
        - model_id: ID модели (техническое)
        - model_display_name: Красивое название модели
        - is_premium: Премиум статус
        - is_character_model: Использует ли персонаж кастомную модель
        - is_free_tier: Используется ли бесплатный тариф (модель не меняется)
    """
    # Проверяем премиум статус
    is_premium = await is_premium_user(user_id)
    if user_id in ADMIN_USER_IDS:
        is_premium = True
    
    # По умолчанию используется глобальная модель
    active_model = MODEL_ID
    is_character_model = False
    is_free_tier = not is_premium
    character_model = None
    
    # Если указан персонаж, проверяем его настройки
    if character_id:
        # Загружаем всех персонажей и ищем нужного
        characters = load_characters()
        character = next((char for char in characters if char.get('id') == character_id), None)
        
        if character:
            ai_settings = character.get('ai_text_generation_settings')
            if ai_settings and not ai_settings.get('use_default', True):
                is_character_model = True
                # Если у персонажа есть кастомная модель
                character_model = ai_settings.get('model_id')
                
                # Модель персонажа используется для всех пользователей
                active_model = character_model
    
    # Получаем красивое название модели
    display_name = get_model_display_name(active_model, is_free_tier)
    
    return {
        'model_id': active_model,
        'model_display_name': display_name,
        'is_premium': is_premium,
        'is_character_model': is_character_model,
        'is_free_tier': is_free_tier,
        'character_model_id': character_model,
        'free_user_model_id': MODEL_ID
    }
