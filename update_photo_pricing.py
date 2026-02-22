#!/usr/bin/env python3
"""
Скрипт для обновления стоимости подарка "Фото-сессия" в gifts.json и pricing.json
"""
import json
import os

# Определяем пути к файлам
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GIFTS_FILE = os.path.join(SCRIPT_DIR, 'gifts.json')
PRICING_FILE = os.path.join(SCRIPT_DIR, 'pricing.json')

def update_photo_pricing(new_price: int = 100):
    """Обновляет стоимость подарка фото-сессии"""
    
    # 1. Обновляем gifts.json (основной источник данных для API)
    if os.path.exists(GIFTS_FILE):
        with open(GIFTS_FILE, 'r', encoding='utf-8') as f:
            gifts = json.load(f)
        
        # Находим и обновляем подарок photo_session
        updated = False
        for gift in gifts:
            if gift.get('id') == 'photo_session':
                old_price = gift.get('crystal_price', 0)
                gift['crystal_price'] = new_price
                updated = True
                print(f"✅ Обновлен подарок '{gift.get('name')}' в gifts.json")
                print(f"   Старая цена: {old_price} кристаллов")
                print(f"   Новая цена: {new_price} кристаллов")
                break
        
        if updated:
            with open(GIFTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(gifts, f, ensure_ascii=False, indent=4)
            print(f"✅ Файл {GIFTS_FILE} сохранен")
        else:
            print(f"⚠️ Подарок 'photo_session' не найден в gifts.json")
    else:
        print(f"❌ Файл {GIFTS_FILE} не найден")
    
    # 2. Обновляем pricing.json (для совместимости)
    if os.path.exists(PRICING_FILE):
        with open(PRICING_FILE, 'r', encoding='utf-8') as f:
            pricing = json.load(f)
        
        # Добавляем/обновляем секцию для платной генерации изображений
        pricing['hot_photoshoot'] = {
            "name": "Горячая фотосессия",
            "price_crystals": new_price,
            "description": "Генерация эксклюзивного изображения персонажа"
        }
        
        pricing['paid_image_generation'] = {
            "name": "Платная генерация изображения",
            "price_crystals": new_price,
            "description": "Дополнительная генерация изображения за кристаллы"
        }
        
        with open(PRICING_FILE, 'w', encoding='utf-8') as f:
            json.dump(pricing, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Файл {PRICING_FILE} обновлен")
    else:
        print(f"⚠️ Файл {PRICING_FILE} не найден")
    
    print(f"\n🎉 Обновление завершено! Новая цена подарка: {new_price} кристаллов")

if __name__ == "__main__":
    import sys
    
    # Можно передать новую цену как аргумент командной строки
    new_price = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    update_photo_pricing(new_price)
