"""
Prompt Cache Manager
Управляет кешированием промптов для экономии токенов и ускорения ответов.
Использует механизм prompt caching OpenRouter.
"""
import logging
import hashlib
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class PromptCacheManager:
    """Управляет кешированием промптов для OpenRouter."""
    
    def __init__(self):
        self.cache_stats = {
            'hits': 0,
            'misses': 0,
            'tokens_saved': 0
        }
        # Хранилище хешей системных промптов
        self._system_prompt_hashes: Dict[str, Dict[str, Any]] = {}
        
    def prepare_messages_with_cache(
        self,
        system_prompt: str,
        conversation_messages: List[Dict[str, str]],
        character_id: str
    ) -> tuple[List[Dict[str, str]], bool]:
        """
        Подготавливает сообщения с использованием кеширования.
        
        Args:
            system_prompt: Системный промпт персонажа
            conversation_messages: Сообщения диалога (user/assistant)
            character_id: ID персонажа
            
        Returns:
            tuple: (prepared_messages, is_cache_hit)
        """
        
        # Вычисляем хеш системного промпта
        prompt_hash = self._get_prompt_hash(system_prompt)
        cache_key = f"{character_id}_{prompt_hash}"
        
        # Проверяем, был ли этот промпт недавно
        is_cached = self._is_prompt_cached(cache_key)
        
        # Создаем структуру сообщений с поддержкой кеширования
        messages = []
        
        # Системный промпт с метками для кеширования
        system_message = {
            "role": "system",
            "content": system_prompt
        }
        
        # Если промпт кешируемый, добавляем специальную метку
        if is_cached:
            # OpenRouter автоматически использует кеш для идентичных промптов
            system_message["cache_control"] = {"type": "ephemeral"}
            self.cache_stats['hits'] += 1
            logger.info(f"💾 [CACHE HIT] Используется кеш для персонажа {character_id}")
        else:
            # Отмечаем, что этот промпт нужно закешировать
            system_message["cache_control"] = {"type": "ephemeral"}
            self._mark_prompt_cached(cache_key, len(system_prompt))
            self.cache_stats['misses'] += 1
            logger.info(f"📝 [CACHE MISS] Создается новый кеш для персонажа {character_id}")
        
        messages.append(system_message)
        
        # Добавляем сообщения диалога
        messages.extend(conversation_messages)
        
        return messages, is_cached
    
    def _get_prompt_hash(self, prompt: str) -> str:
        """Вычисляет хеш промпта."""
        return hashlib.sha256(prompt.encode()).hexdigest()[:16]
    
    def _is_prompt_cached(self, cache_key: str) -> bool:
        """
        Проверяет, закеширован ли промпт.
        Кеш действителен в течение 5 минут (стандарт OpenRouter).
        """
        if cache_key not in self._system_prompt_hashes:
            return False
        
        cached_data = self._system_prompt_hashes[cache_key]
        cache_time = cached_data.get('timestamp')
        
        # Кеш OpenRouter живет 5 минут
        if datetime.now() - cache_time > timedelta(minutes=5):
            # Кеш устарел
            del self._system_prompt_hashes[cache_key]
            return False
        
        return True
    
    def _mark_prompt_cached(self, cache_key: str, prompt_length: int):
        """Отмечает промпт как закешированный."""
        self._system_prompt_hashes[cache_key] = {
            'timestamp': datetime.now(),
            'length': prompt_length
        }
    
    def estimate_tokens_saved(self, system_prompt_length: int, is_cache_hit: bool) -> int:
        """
        Оценивает количество сэкономленных токенов.
        
        При cache hit экономится ~90% токенов системного промпта.
        """
        if not is_cache_hit:
            return 0
        
        # Примерная оценка: 1 токен = ~4 символа
        estimated_tokens = system_prompt_length // 4
        # При cache hit OpenRouter берет только ~10% от стоимости
        tokens_saved = int(estimated_tokens * 0.9)
        
        self.cache_stats['tokens_saved'] += tokens_saved
        return tokens_saved
    
    def get_cache_stats(self) -> Dict[str, int]:
        """Возвращает статистику кеширования."""
        total_requests = self.cache_stats['hits'] + self.cache_stats['misses']
        hit_rate = 0
        if total_requests > 0:
            hit_rate = (self.cache_stats['hits'] / total_requests) * 100
        
        return {
            'cache_hits': self.cache_stats['hits'],
            'cache_misses': self.cache_stats['misses'],
            'hit_rate_percent': round(hit_rate, 2),
            'estimated_tokens_saved': self.cache_stats['tokens_saved']
        }
    
    def log_cache_stats(self):
        """Логирует статистику кеширования."""
        stats = self.get_cache_stats()
        logger.info(
            f"📊 [CACHE STATS] Hits: {stats['cache_hits']}, "
            f"Misses: {stats['cache_misses']}, "
            f"Hit Rate: {stats['hit_rate_percent']}%, "
            f"Estimated Tokens Saved: {stats['estimated_tokens_saved']}"
        )
    
    def clear_cache(self):
        """Очищает кеш (для тестирования или обновления промптов)."""
        self._system_prompt_hashes.clear()
        logger.info("🗑️ [CACHE] Кеш промптов очищен")


# Глобальный singleton для кеш-менеджера
_cache_manager_instance = None


def get_cache_manager() -> PromptCacheManager:
    """Получает глобальный экземпляр кеш-менеджера."""
    global _cache_manager_instance
    if _cache_manager_instance is None:
        _cache_manager_instance = PromptCacheManager()
    return _cache_manager_instance
