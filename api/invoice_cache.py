"""
Система кэширования инвойсов для обхода Telegram Flood Control
"""

import json
import os
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

class InvoiceCache:
    def __init__(self, cache_file: str = "invoice_cache.json"):
        self.cache_file = os.path.join(os.path.dirname(__file__), '..', cache_file)
        self.cache: Dict = {}
        self.load_cache()
        
    def load_cache(self):
        """Загружает кэш из файла"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded invoice cache with {len(self.cache)} entries")
            else:
                self.cache = {}
                logger.info("Created new invoice cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Сохраняет кэш в файл"""
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved invoice cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _get_cache_key(self, item_type: str, item_id: str) -> str:
        """Генерирует ключ кэша"""
        today = datetime.now().strftime("%Y-%m-%d")
        return f"{item_type}_{item_id}_{today}"
    
    def get_cached_invoice(self, item_type: str, item_id: str) -> Optional[str]:
        """Получает закэшированный инвойс"""
        cache_key = self._get_cache_key(item_type, item_id)
        
        if cache_key in self.cache:
            cached_data = self.cache[cache_key]
            
            # Проверяем, не истек ли кэш (24 часа)
            if self._is_cache_valid(cached_data):
                logger.info(f"Using cached invoice for {cache_key}")
                return cached_data['invoice_url']
            else:
                # Удаляем истекший кэш
                del self.cache[cache_key]
                self.save_cache()
                logger.info(f"Expired cache removed for {cache_key}")
        
        return None
    
    def cache_invoice(self, item_type: str, item_id: str, invoice_url: str):
        """Кэширует инвойс"""
        cache_key = self._get_cache_key(item_type, item_id)
        
        self.cache[cache_key] = {
            'invoice_url': invoice_url,
            'created_at': datetime.now().isoformat(),
            'item_type': item_type,
            'item_id': item_id
        }
        
        self.save_cache()
        logger.info(f"Cached invoice for {cache_key}")
    
    def _is_cache_valid(self, cached_data: dict) -> bool:
        """Проверяет, валиден ли кэш (не старше 24 часов)"""
        try:
            created_at = datetime.fromisoformat(cached_data['created_at'])
            expiry_time = created_at + timedelta(hours=24)
            return datetime.now() < expiry_time
        except Exception:
            return False
    
    def cleanup_expired(self):
        """Удаляет истекшие записи из кэша"""
        expired_keys = []
        
        for key, data in self.cache.items():
            if not self._is_cache_valid(data):
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            self.save_cache()
            logger.info(f"Cleaned up {len(expired_keys)} expired cache entries")
    
    def clear_cache(self):
        """Очищает весь кэш"""
        self.cache = {}
        self.save_cache()
        logger.info("Cleared all cache")
    
    def get_cache_stats(self) -> dict:
        """Возвращает статистику кэша"""
        valid_count = sum(1 for data in self.cache.values() if self._is_cache_valid(data))
        
        return {
            'total_entries': len(self.cache),
            'valid_entries': valid_count,
            'expired_entries': len(self.cache) - valid_count,
            'cache_file': self.cache_file
        }

# Глобальный экземпляр кэша
invoice_cache = InvoiceCache()

async def create_invoice_with_cache(create_func, item_type: str, item_id: str, *args, **kwargs):
    """
    Обертка для создания инвойса с кэшированием
    
    Args:
        create_func: Функция создания инвойса
        item_type: Тип товара (crystal, subscription)
        item_id: ID товара
        *args, **kwargs: Аргументы для create_func
    
    Returns:
        invoice_url: URL инвойса
    """
    
    # Проверяем кэш
    cached_url = invoice_cache.get_cached_invoice(item_type, item_id)
    if cached_url:
        return cached_url
    
    # Создаем новый инвойс с задержкой для Telegram API
    logger.info(f"Creating new invoice for {item_type}:{item_id}")
    
    try:
        # Добавляем небольшую задержку для предотвращения flood control
        await asyncio.sleep(0.5)
        
        invoice_response = await create_func(*args, **kwargs)
        invoice_url = invoice_response.invoice_url
        
        # Кэшируем результат
        invoice_cache.cache_invoice(item_type, item_id, invoice_url)
        
        return invoice_url
        
    except Exception as e:
        if "Flood control" in str(e):
            logger.warning(f"Flood control hit for {item_type}:{item_id}")
            # Если есть старый кэш, используем его
            for key, data in invoice_cache.cache.items():
                if item_type in key and item_id in key:
                    logger.info(f"Using emergency fallback cache for {item_type}:{item_id}")
                    return data['invoice_url']
        raise e
