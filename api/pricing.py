import os
import json
import asyncio
from fastapi import HTTPException
from telegram import Bot, LabeledPrice
from .schemas import PricingResponse, CrystalPack, SubscriptionPlan, CreateInvoiceRequest, InvoiceResponse
from typing import List
import logging

logger = logging.getLogger(__name__)

PRICING_FILE = os.path.join(os.path.dirname(__file__), '..', 'pricing.json')

def get_pricing_data() -> dict:
    """Получить данные из pricing.json."""
    if not os.path.exists(PRICING_FILE):
        raise HTTPException(status_code=500, detail="Pricing file not found")

    try:
        with open(PRICING_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading pricing: {str(e)}")

def get_crystal_packs() -> List[CrystalPack]:
    """Получить список пакетов кристаллов."""
    pricing_data = get_pricing_data()
    return [CrystalPack(**pack) for pack in pricing_data.get('crystals', [])]

def get_subscription_plans() -> List[SubscriptionPlan]:
    """Получить список планов подписки."""
    pricing_data = get_pricing_data()
    return [SubscriptionPlan(**plan) for plan in pricing_data.get('subscriptions', [])]

def get_pricing() -> PricingResponse:
    """Получить все данные о ценах."""
    pricing_data = get_pricing_data()
    
    return PricingResponse(
        crystals=get_crystal_packs(),
        subscriptions=get_subscription_plans(),
        settings=pricing_data.get('settings', {})
    )

def get_crystal_pack_by_id(pack_id: str) -> CrystalPack:
    """Получить пакет кристаллов по ID."""
    packs = get_crystal_packs()
    for pack in packs:
        if pack.id == pack_id:
            return pack
    raise HTTPException(status_code=404, detail="Crystal pack not found")

def get_subscription_plan_by_id(plan_id: str) -> SubscriptionPlan:
    """Получить план подписки по ID."""
    plans = get_subscription_plans()
    for plan in plans:
        if plan.id == plan_id:
            return plan
    raise HTTPException(status_code=404, detail="Subscription plan not found")

async def create_invoice(request: CreateInvoiceRequest, bot_token: str, payment_provider_token: str) -> InvoiceResponse:
    """Создать Telegram invoice для покупки с кэшированием."""
    from .invoice_cache import invoice_cache
    
    # Проверяем кэш
    cached_url = invoice_cache.get_cached_invoice(request.item_type, request.item_id)
    if cached_url:
        # Возвращаем закэшированный инвойс
        payload = f"{request.item_type}-{request.item_id}-{request.chat_id}"
        logger.info(f"Using cached invoice for {request.item_type}:{request.item_id}")
        return InvoiceResponse(
            invoice_url=cached_url,
            payload=payload
        )
    
    # Создаем новый инвойс
    bot = Bot(token=bot_token)
    
    try:
        if request.item_type == "crystal":
            item = get_crystal_pack_by_id(request.item_id)
            title = item.name
            description = item.description
            payload = f"crystal-{item.id}-{request.chat_id}"
            prices = [LabeledPrice(label=item.name, amount=item.price)]
            
        elif request.item_type == "subscription":
            item = get_subscription_plan_by_id(request.item_id)
            title = item.name
            description = item.description
            payload = f"subscription-{item.id}-{request.chat_id}"
            prices = [LabeledPrice(label=item.name, amount=item.price)]
            
        else:
            raise HTTPException(status_code=400, detail="Invalid item_type")

        logger.info(f"Creating new Telegram invoice for {request.item_type}:{request.item_id}")
        
        # Добавляем задержку для предотвращения flood control
        await asyncio.sleep(0.5)
        
        # Создаем invoice link
        invoice_link = await bot.create_invoice_link(
            title=title,
            description=description,
            payload=payload,
            provider_token=payment_provider_token,
            currency="XTR",  # Telegram Stars
            prices=prices
        )
        
        # Кэшируем инвойс
        invoice_cache.cache_invoice(request.item_type, request.item_id, invoice_link)
        logger.info(f"Cached new invoice for {request.item_type}:{request.item_id}")
        
        return InvoiceResponse(
            invoice_url=invoice_link,
            payload=payload
        )
        
    except Exception as e:
        # Обработка flood control
        if "Flood control" in str(e):
            logger.warning(f"Telegram flood control hit for {request.item_type}:{request.item_id}")
            
            # Пытаемся найти старый кэш (возможно вчерашний)
            for key, data in invoice_cache.cache.items():
                if request.item_type in key and request.item_id in key:
                    logger.info(f"Using emergency fallback cache for {request.item_type}:{request.item_id}")
                    payload = f"{request.item_type}-{request.item_id}-{request.chat_id}"
                    return InvoiceResponse(
                        invoice_url=data['invoice_url'],
                        payload=payload
                    )
            
            # Если старого кэша нет, показываем понятную ошибку
            raise HTTPException(
                status_code=429, 
                detail="Слишком много запросов к Telegram. Попробуйте через несколько минут."
            )
        
        logger.error(f"Error creating invoice: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating invoice: {str(e)}")
    finally:
        await bot.close()
