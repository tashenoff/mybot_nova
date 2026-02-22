"""
API функции для работы с одеждой персонажей
"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from fastapi import HTTPException
from typing import Dict, Any
import logging

from clothing_system.clothing_manager import clothing_manager
from .schemas import (
    CharacterClothingResponse, ClothingItem, ClothingSelectionResponse,
    ClothingPurchaseResponse
)

logger = logging.getLogger(__name__)

async def get_character_clothing(user_id: int, character_id: str) -> CharacterClothingResponse:
    """
    Получает одежду персонажа для пользователя с учетом доступности
    """
    try:
        clothing_data = await clothing_manager.get_character_clothing_for_user(user_id, character_id)
        
        # Загружаем pricing.json для преобразования price_id в price_crystals
        import json
        pricing_file_path = os.path.join(os.path.dirname(__file__), '..', 'pricing.json')
        pricing_data = {}
        
        try:
            with open(pricing_file_path, 'r', encoding='utf-8') as f:
                pricing_data = json.load(f)
        except Exception as e:
            logger.warning(f"Не удалось загрузить pricing.json: {e}")
        
        # Конвертируем в Pydantic модели
        clothing_items = []
        for item in clothing_data["items"]:
            # Преобразуем price_id в price_crystals
            price_crystals = None
            price_id = item.get("price_id")
            if price_id and price_id in pricing_data:
                price_crystals = pricing_data[price_id].get("price_crystals")
            
            clothing_item = ClothingItem(
                id=item["id"],
                name=item["name"],
                description=item["description"],
                prompt_keywords=item["prompt_keywords"],
                preview_url=item["preview_url"],
                is_premium=item["is_premium"],
                price_id=price_id,
                price_crystals=price_crystals,
                is_available=item["is_available"],
                is_purchased=item.get("is_purchased", False)
            )
            clothing_items.append(clothing_item)
        
        return CharacterClothingResponse(
            character_id=clothing_data["character_id"],
            items=clothing_items,
            current_selection=clothing_data["current_selection"],
            user_has_premium=clothing_data["user_has_premium"]
        )
    
    except Exception as e:
        logger.error(f"Ошибка при получении одежды персонажа {character_id} для пользователя {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении одежды: {str(e)}")

async def set_character_clothing(user_id: int, character_id: str, clothing_id: str) -> ClothingSelectionResponse:
    """
    Устанавливает выбор одежды пользователя для персонажа
    """
    try:
        success, message = await clothing_manager.set_user_clothing_selection(user_id, character_id, clothing_id)
        
        return ClothingSelectionResponse(
            success=success,
            message=message
        )
    
    except Exception as e:
        logger.error(f"Ошибка при установке одежды {clothing_id} для персонажа {character_id}, пользователь {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при выборе одежды: {str(e)}")

async def clear_character_clothing(user_id: int, character_id: str) -> ClothingSelectionResponse:
    """
    Очищает выбор одежды пользователя для персонажа
    """
    try:
        success, message = await clothing_manager.clear_user_clothing_selection(user_id, character_id)
        
        return ClothingSelectionResponse(
            success=success,
            message=message
        )
    
    except Exception as e:
        logger.error(f"Ошибка при очистке одежды для персонажа {character_id}, пользователь {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при сбросе одежды: {str(e)}")

async def purchase_premium_clothing(user_id: int, character_id: str, clothing_id: str) -> ClothingPurchaseResponse:
    """
    Покупка премиум одежды за кристаллы
    """
    try:
        success, message = await clothing_manager.purchase_premium_clothing(user_id, character_id, clothing_id)
        
        # Если покупка успешна, извлекаем информацию о стоимости и балансе
        crystal_cost = None
        new_balance = None
        
        if success and "за" in message and "кристаллов" in message:
            # Парсим сообщение чтобы извлечь стоимость и баланс
            try:
                parts = message.split()
                cost_idx = parts.index("за") + 1
                balance_idx = parts.index("Остаток:") + 1
                crystal_cost = int(parts[cost_idx])
                new_balance = int(parts[balance_idx])
            except (ValueError, IndexError):
                pass
        
        return ClothingPurchaseResponse(
            success=success,
            message=message,
            crystal_cost=crystal_cost,
            new_balance=new_balance
        )
    
    except Exception as e:
        logger.error(f"Ошибка при покупке одежды {clothing_id} для персонажа {character_id}, пользователь {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при покупке одежды: {str(e)}")

async def get_user_clothing_stats(user_id: int) -> Dict[str, Any]:
    """
    Получает статистику одежды пользователя
    """
    try:
        stats = await clothing_manager.get_user_clothing_stats(user_id)
        return stats

    except Exception as e:
        logger.error(f"Ошибка при получении статистики одежды для пользователя {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении статистики: {str(e)}")

async def get_user_selected_clothing(user_id: int) -> Dict[str, Any]:
    """
    Получает выбранную одежду для всех персонажей пользователя
    """
    try:
        from clothing_system.clothing_data_loader import clothing_loader
        from clothing_system.clothing_db_service import clothing_db_service

        # Получаем все выборы одежды пользователя
        selections = await clothing_db_service.get_all_user_clothing_selections(user_id)

        selected_clothing = {}

        # Для каждого выбранного костюма получаем preview_url
        for character_id, clothing_id in selections.items():
            try:
                # Получаем информацию о костюме из data_loader
                clothing_item = clothing_loader.get_clothing_item(character_id, clothing_id)
                if clothing_item:
                    selected_clothing[character_id] = {
                        "clothing_id": clothing_id,
                        "preview_url": clothing_item.get("preview_url", ""),
                        "name": clothing_item.get("name", ""),
                        "description": clothing_item.get("description", "")
                    }
                else:
                    logger.warning(f"Костюм {clothing_id} для персонажа {character_id} не найден в данных")

            except Exception as e:
                logger.warning(f"Не удалось получить информацию о костюме {clothing_id} для персонажа {character_id}: {e}")
                continue

        return {"selected_clothing": selected_clothing}

    except Exception as e:
        logger.error(f"Ошибка при получении выбранной одежды для пользователя {user_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении выбранной одежды: {str(e)}")
