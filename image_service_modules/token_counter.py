"""
Модуль для подсчета токенов в промптах
"""
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


class TokenCounter:
    """Класс для подсчета токенов в промптах"""
    
    def __init__(self):
        # Реальные лимиты для разных типов моделей
        self.max_tokens_replicate = 72  # Для старых моделей
        self.max_tokens_flux = 250  # Для FLUX моделей
        self.max_tokens_sdxl = 225  # Для SDXL моделей (включая WAI-NSFW-Illustrious)
        self.max_tokens_wai_nsfw = 225  # Специально для WAI-NSFW моделей
        
        # Дополнительные настройки безопасности
        self.safety_margin = 5  # Возвращаем нормальный запас
        self.conservative_mode = False  # Отключили консервативный режим для сохранения контекста
        
    def count_tokens_simple(self, text: str) -> int:
        """
        Улучшенный подсчет токенов с учетом реальных токенайзеров
        Более точная оценка для предотвращения ошибок max_position_embeddings
        """
        if not text:
            return 0
            
        # Убираем лишние пробелы
        text = text.strip()
        
        # Более точный подсчет токенов
        total_tokens = 0
        
        # Разбиваем по запятым и другим разделителям
        parts = re.split(r'[,;]+', text)
        
        for part in parts:
            part = part.strip()
            if not part:
                continue
            
            # Более консервативный подсчет
            words = part.split()
            
            # Учитываем, что токенайзеры могут разбивать слова на подтокены
            for word in words:
                if len(word) <= 4:
                    total_tokens += 1  # Короткие слова = 1 токен
                elif len(word) <= 8:
                    total_tokens += 2  # Средние слова = 2 токена
                else:
                    total_tokens += 3  # Длинные слова = 3 токена
                    
            # Дополнительные токены для специальных символов и разделителей
            special_chars = len(re.findall(r'[()[\]{}":.-]', part))
            total_tokens += special_chars // 2
        
        # Добавляем консервативный запас если включен
        if self.conservative_mode:
            total_tokens = int(total_tokens * 1.3)  # Увеличиваем на 30%
        
        logger.info(f"🔢 [TOKEN_COUNTER] Улучшенный подсчет токенов для '{text[:50]}...': {total_tokens}")
        return total_tokens
    
    def check_token_limit(self, prompt: str, model: str = "default") -> tuple[bool, int]:
        """
        Проверяет, не превышает ли промпт лимит токенов с дополнительными мерами безопасности
        
        Returns:
            tuple[is_within_limit, token_count]
        """
        token_count = self.count_tokens_simple(prompt)
        
        # Определяем лимит в зависимости от модели
        if "flux" in model.lower():
            max_tokens = self.max_tokens_flux
        elif "wai-nsfw" in model.lower() or "illustrious" in model.lower():
            max_tokens = self.max_tokens_wai_nsfw
        elif "sdxl" in model.lower():
            max_tokens = self.max_tokens_sdxl
        else:
            max_tokens = self.max_tokens_replicate
            
        # Дополнительно вычитаем запас безопасности
        safe_limit = max_tokens - self.safety_margin
        is_within_limit = token_count <= safe_limit
        
        if not is_within_limit:
            logger.warning(f"⚠️ [TOKEN_COUNTER] ПРЕВЫШЕНИЕ ЛИМИТА! Модель: {model}, токенов: {token_count}/{safe_limit} (безопасный лимит)")
        else:
            logger.info(f"✅ [TOKEN_COUNTER] Модель: {model}, токенов: {token_count}/{safe_limit}, в безопасном лимите: {is_within_limit}")
        
        return is_within_limit, token_count
    
    def truncate_prompt(self, prompt: str, model: str = "default") -> str:
        """
        Умная обрезка промпта с улучшенными алгоритмами безопасности
        Максимально сохраняет важные части промпта
        """
        is_within_limit, token_count = self.check_token_limit(prompt, model)
        
        if is_within_limit:
            return prompt
            
        logger.warning(f"🚨 [TOKEN_COUNTER] КРИТИЧЕСКОЕ ПРЕВЫШЕНИЕ! Промпт: {token_count} токенов, выполняется агрессивная обрезка")
        
        # Определяем безопасный лимит с большим запасом
        if "flux" in model.lower():
            safe_limit = self.max_tokens_flux - self.safety_margin
        elif "wai-nsfw" in model.lower() or "illustrious" in model.lower():
            safe_limit = self.max_tokens_wai_nsfw - self.safety_margin
        elif "sdxl" in model.lower():
            safe_limit = self.max_tokens_sdxl - self.safety_margin
        else:
            safe_limit = self.max_tokens_replicate - self.safety_margin
        
        # Разбиваем промпт на части
        parts = [part.strip() for part in prompt.split(',') if part.strip()]
        
        # Улучшенные приоритеты с высоким приоритетом для контекста сцены
        priority_keywords = [
            # Критически важные (базовый стиль и качество)
            ['anime', 'manga', 'digital art', 'masterpiece', 'best quality'],
            # Очень важные (персонаж)
            ['girl', 'woman', 'character', 'beautiful', '1girl'],
            # Высокий приоритет (контекст сцены и окружение) - НОВОЕ!
            ['nightclub', 'tokyo', 'club', 'bar', 'neon', 'classroom', 'bedroom', 'outdoor', 'kitchen', 'bathroom'],
            # Важные (внешность)
            ['hair', 'eyes', 'face', 'skin', 'long black hair', 'brown eyes'],
            # Средние (одежда)
            ['dress', 'clothing', 'outfit', 'wearing', 'business suit', 'jacket', 'skirt'],
            # Средне-низкие (поза и движения)
            ['pose', 'posing', 'standing', 'sitting', 'looking', 'leaning', 'turning'],
            # Низкие (освещение и детали)
            ['lighting', 'cinematic', 'detailed', 'quality', 'resolution']
        ]
        
        def get_priority(part):
            """Определяет приоритет части промпта с улучшенной логикой"""
            part_lower = part.lower()
            for priority_level, keywords in enumerate(priority_keywords):
                if any(keyword in part_lower for keyword in keywords):
                    return priority_level
            return len(priority_keywords)
        
        def get_essential_parts(parts, target_tokens):
            """Выбирает самые важные части промпта для заданного лимита токенов"""
            # Сортируем по приоритету
            sorted_parts = sorted(parts, key=get_priority)
            
            result_parts = []
            current_tokens = 0
            
            for part in sorted_parts:
                part_tokens = self.count_tokens_simple(part)
                if current_tokens + part_tokens <= target_tokens:
                    result_parts.append(part)
                    current_tokens += part_tokens
                else:
                    # Пытаемся сократить эту часть
                    shortened_part = self._shorten_part(part, target_tokens - current_tokens)
                    if shortened_part and self.count_tokens_simple(shortened_part) <= target_tokens - current_tokens:
                        result_parts.append(shortened_part)
                        current_tokens += self.count_tokens_simple(shortened_part)
                    break
            
            return result_parts, current_tokens
        
        # Пытаемся построить промпт в безопасных пределах
        result_parts, final_tokens = get_essential_parts(parts, safe_limit)
        
        if not result_parts:
            # Критический случай - создаем минимальный промпт
            logger.error(f"🚨 [TOKEN_COUNTER] КРИТИЧЕСКАЯ СИТУАЦИЯ! Создаем минимальный промпт")
            truncated_prompt = "anime girl"
        else:
            truncated_prompt = ', '.join(result_parts)
        
        # Финальная проверка
        final_check_tokens = self.count_tokens_simple(truncated_prompt)
        
        logger.info(f"✂️ [TOKEN_COUNTER] УМНАЯ ОБРЕЗКА: {token_count} → {final_check_tokens} токенов (лимит: {safe_limit})")
        logger.info(f"🎯 [TOKEN_COUNTER] Финальный промпт: '{truncated_prompt}'")
        
        return truncated_prompt
    
    def _shorten_part(self, part: str, max_tokens: int) -> str:
        """Сокращает отдельную часть промпта до заданного лимита токенов"""
        if max_tokens <= 0:
            return ""
            
        words = part.split()
        if len(words) <= 1:
            return part if self.count_tokens_simple(part) <= max_tokens else ""
        
        # Убираем слова с конца, сохраняя самые важные в начале
        for i in range(len(words), 0, -1):
            shortened = ' '.join(words[:i])
            if self.count_tokens_simple(shortened) <= max_tokens:
                return shortened
        
        return ""


# Создаем глобальный экземпляр
token_counter = TokenCounter()
