import os
import json
from fastapi import HTTPException
from .schemas import Gift
from typing import List

GIFTS_FILE = os.path.join(os.path.dirname(__file__), '..', 'gifts.json')

def get_gifts(language: str = 'ru') -> List[Gift]:
    """Получить список всех подарков."""
    if not os.path.exists(GIFTS_FILE):
        raise HTTPException(status_code=500, detail="Gifts file not found")

    try:
        with open(GIFTS_FILE, 'r', encoding='utf-8') as f:
            gifts_data = json.load(f)
            
            # Переводим названия и описания для нужного языка
            translated_gifts = []
            for gift in gifts_data:
                gift_dict = dict(gift)
                if language == 'en':
                    if 'name_en' in gift_dict:
                        gift_dict['name'] = gift_dict['name_en']
                    if 'effect_description_en' in gift_dict:
                        gift_dict['effect_description'] = gift_dict['effect_description_en']
                else:
                    # Для русского языка убеждаемся, что используются основные поля
                    if 'name' not in gift_dict and 'name_en' in gift_dict:
                        gift_dict['name'] = gift_dict.get('name', 'Подарок')
                
                # Удаляем поля переводов, чтобы они не попали в схему Gift
                gift_dict.pop('name_en', None)
                gift_dict.pop('effect_description_en', None)
                
                translated_gifts.append(Gift(**gift_dict))
            
            return translated_gifts
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading gifts: {str(e)}")

def get_gift(gift_id: str) -> Gift:
    """Получить детали подарка по ID."""
    gifts = get_gifts()
    for gift in gifts:
        if gift.id == gift_id:
            return gift
    raise HTTPException(status_code=404, detail="Gift not found")
