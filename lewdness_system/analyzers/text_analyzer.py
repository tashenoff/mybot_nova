"""
Анализатор текста для определения уровня пошлости.
Использует ИИ для языково-независимого анализа.
ОПТИМИЗИРОВАНО: Быстрый путь для простых сообщений + кэширование.
"""

import logging
import hashlib
from typing import Dict, Any
from .base_analyzer import LewdnessAnalyzer
from .constants import NEUTRAL_PHRASES, POSITIVE_WORDS, NEGATIVE_WORDS, INTIMATE_KEYWORDS

logger = logging.getLogger(__name__)

# Простой кэш результатов анализа (в памяти)
_analysis_cache = {}
_cache_max_size = 1000


class TextAnalyzer(LewdnessAnalyzer):
    """
    Анализирует текст пользователя с помощью ИИ для определения уровня интимности.
    Работает независимо от языка, анализируя тон и контекст.
    """
    
    async def analyze(self, context: Dict[str, Any]) -> float:
        """
        Анализирует текст сообщения пользователя.
        ОПТИМИЗИРОВАНО: Быстрый путь для простых сообщений.
        
        Returns:
            float: Дельта изменения lewdness от -20 до +20
        """
        if not self.is_enabled():
            return 0.0
            
        user_message = context.get('user_message', '')
        
        if not user_message or len(user_message.strip()) == 0:
            return 0.0
            
        try:
            # 🚀 БЫСТРЫЙ ПУТЬ: Простые сообщения без AI
            if self._is_simple_message(user_message):
                result = self._fast_heuristic_analysis(user_message)
                logger.info(f"⚡ [TextAnalyzer] Быстрый анализ: '{user_message[:30]}...' = {result}")
                return result
            
            # 💾 ПРОВЕРКА КЭША
            cache_key = self._get_cache_key(user_message, context.get('current_lewdness_level', 0))
            if cache_key in _analysis_cache:
                cached_result = _analysis_cache[cache_key]
                logger.info(f"📦 [TextAnalyzer] Из кэша: '{user_message[:30]}...' = {cached_result}")
                return cached_result
            
            # 🤖 AI АНАЛИЗ для сложных сообщений
            ai_analysis = await self._analyze_text_tone(user_message, context)
            
            # Анализируем длину сообщения
            length_factor = self._analyze_message_length(user_message)
            
            # Анализируем повторяющиеся символы
            emphasis_factor = self._analyze_emphasis(user_message)
            
            # Итоговая дельта
            length_bonus = min(length_factor / 10, 2.0)
            emphasis_bonus = min(emphasis_factor / 15, 2.0)
            total_delta = ai_analysis + length_bonus + emphasis_bonus
            
            # Ограничиваем дельту
            result = max(-20.0, min(20.0, total_delta))
            
            # 💾 СОХРАНЯЕМ В КЭШ
            self._cache_result(cache_key, result)
            
            # Логируем результат
            self.log_analysis(context, result, {
                'ai_delta': ai_analysis,
                'length_bonus': length_bonus,
                'emphasis_bonus': emphasis_bonus,
                'message_length': len(user_message),
                'total_delta': total_delta,
                'final_result': result,
                'cached': False
            })
            
            return result
            
        except Exception as e:
            logger.error(f"❌ [TextAnalyzer] Ошибка анализа: {e}")
            return 0.0
    
    def _is_simple_message(self, text: str) -> bool:
        """
        Проверяет, является ли сообщение простым (не требует AI анализа).
        Использует NEUTRAL_PHRASES и INTIMATE_KEYWORDS из constants.py
        """
        text_lower = text.lower().strip()
        text_len = len(text_lower)
        
        # Длинные сообщения требуют AI
        if text_len > 100:
            return False
        
        # Проверка на нейтральные фразы (приветствия и т.д.)
        for phrase in NEUTRAL_PHRASES:
            if phrase in text_lower:
                logger.info(f"✅ [TextAnalyzer] Нейтральная фраза обнаружена: '{text[:30]}...' содержит '{phrase}'")
                return True  # Это простое нейтральное сообщение
        
        # Проверка на эмоциональные/интимные слова (требуют AI)
        for keyword in INTIMATE_KEYWORDS:
            if keyword in text_lower:
                logger.info(f"🔥 [TextAnalyzer] Интимное ключевое слово: '{text[:30]}...' содержит '{keyword}'")
                return False  # Требует AI анализа
        
        # Если есть восклицательные знаки/вопросы - может быть эмоциональным
        if text.count('!') > 2 or text.count('?') > 2:
            logger.info(f"❗ [TextAnalyzer] Много эмфазы: '{text[:30]}...'")
            return False
        
        # Короткие простые сообщения без ключевых слов - считаем простыми
        if text_len <= 30:
            logger.info(f"📝 [TextAnalyzer] Короткое простое сообщение: '{text[:30]}...'")
            return True
        
        # Средние сообщения требуют AI для безопасности
        logger.info(f"🤖 [TextAnalyzer] Требуется AI анализ: '{text[:30]}...'")
        return False
    
    def _fast_heuristic_analysis(self, text: str) -> float:
        """
        Быстрый эвристический анализ для простых сообщений (БЕЗ AI).
        Использует NEUTRAL_PHRASES, POSITIVE_WORDS, NEGATIVE_WORDS из constants.py
        
        Returns:
            float: Дельта от -2 до +3
        """
        text_lower = text.lower().strip()
        text_len = len(text_lower)
        
        # Приветствия/прощания/вежливость = НЕЙТРАЛЬНО (0)
        for phrase in NEUTRAL_PHRASES:
            if phrase in text_lower:
                return 0.0  # Полностью нейтрально
        
        delta = 0.0
        
        # Проверка позитивных слов
        for word in POSITIVE_WORDS:
            if word in text_lower:
                delta += 1.5
                break
        
        # Проверка негативных слов
        for word in NEGATIVE_WORDS:
            if word in text_lower:
                delta -= 2.0
                break
        
        # Бонус за длину (более вовлеченное общение)
        if text_len > 30:
            delta += 0.5
        
        return min(3.0, max(-2.0, delta))
    
    def _get_cache_key(self, message: str, lewdness_level: float) -> str:
        """Создает ключ кэша на основе сообщения и уровня lewdness."""
        # Используем первые 100 символов + уровень lewdness (округленный до 10)
        key_data = f"{message[:100]}_{int(lewdness_level / 10) * 10}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def _cache_result(self, cache_key: str, result: float):
        """Сохраняет результат в кэш."""
        global _analysis_cache
        
        # Очищаем кэш если он переполнен
        if len(_analysis_cache) >= _cache_max_size:
            # Удаляем первую половину (простая стратегия)
            keys_to_remove = list(_analysis_cache.keys())[:_cache_max_size // 2]
            for key in keys_to_remove:
                del _analysis_cache[key]
        
        _analysis_cache[cache_key] = result
    
    async def _analyze_text_tone(self, text: str, context: Dict[str, Any]) -> float:
        """
        Анализирует тон текста с помощью ИИ с учетом текущего уровня lewdness.
        ИСПОЛЬЗУЕТСЯ ТОЛЬКО ДЛЯ СЛОЖНЫХ СООБЩЕНИЙ.
        
        Returns:
            float: Дельта изменения lewdness от -25 до +20
        """
        try:
            try:
                from ai_service import AIService
                from config import ANALYZER_MODEL_ID, ANALYZER_MAX_TOKENS, ANALYZER_TEMPERATURE
                
                ai_service = AIService()
                
                # Получаем текущий уровень lewdness
                current_lewdness = context.get('current_lewdness_level', 0)
                
                # Определяем контекст пошлости
                lewdness_context = ""
                if current_lewdness >= 80:
                    lewdness_context = (
                        f"⚠️ ТЕКУЩИЙ УРОВЕНЬ ПОШЛОСТИ: {current_lewdness}% (МАКСИМАЛЬНЫЙ)\n"
                        f"Откровенные выражения уместны = +8 до +15\n\n"
                    )
                elif current_lewdness >= 60:
                    lewdness_context = (
                        f"📈 ТЕКУЩИЙ УРОВЕНЬ ПОШЛОСТИ: {current_lewdness}% (ВЫСОКИЙ)\n"
                        f"Сексуальные выражения = +6 до +12\n\n"
                    )
                elif current_lewdness >= 40:
                    lewdness_context = (
                        f"💕 ТЕКУЩИЙ УРОВЕНЬ ПОШЛОСТИ: {current_lewdness}% (СРЕДНИЙ)\n"
                        f"Романтика приветствуется, грубость = -3 до -8\n\n"
                    )
                else:
                    lewdness_context = (
                        f"❄️ ТЕКУЩИЙ УРОВЕНЬ ПОШЛОСТИ: {current_lewdness}% (НИЗКИЙ)\n"
                        f"Сексуальные выражения неуместны = -10 до -20\n\n"
                    )
                
                # Компактный промпт
                analysis_prompt = (
                    f"Анализ тональности сообщения.\n\n"
                    f"{lewdness_context}"
                    f"СООБЩЕНИЕ: '{text}'\n\n"
                    f"ШКАЛА (-20 до +20):\n"
                    f"-20..-10: Отказ\n"
                    f"-9..-1: Холодность\n"
                    f"0: Нейтрально\n"
                    f"+1..+3: Обычное\n"
                    f"+4..+6: Согласие\n"
                    f"+7..+10: Флирт\n"
                    f"+11..+15: Романтика\n"
                    f"+16..+20: Эротика\n\n"
                    f"Число:"
                )
                
                # Используем специальную модель для анализаторов
                model_settings = {
                    "use_default": False,
                    "model_id": ANALYZER_MODEL_ID,
                    "max_tokens": ANALYZER_MAX_TOKENS,
                    "temperature": ANALYZER_TEMPERATURE
                }
                
                logger.info(f"🤖 [TextAnalyzer] Используется модель: {ANALYZER_MODEL_ID}")
                
                # Делаем запрос к ИИ
                result = await ai_service._make_api_request(
                    [{"role": "user", "content": analysis_prompt}], 
                    temperature=ANALYZER_TEMPERATURE,
                    model_settings=model_settings
                )
                
                if result:
                    delta_score = self._extract_score_from_response(result)
                    logger.info(f"🧠 [TextAnalyzer] AI анализ: '{text[:30]}...' = {delta_score}")
                    return delta_score
                else:
                    logger.warning("🔍 [TextAnalyzer] AI вернул пустой ответ")
                    return 0.0
                
            except ImportError:
                logger.warning("🔍 [TextAnalyzer] AIService недоступен")
                return 0.0
                
        except Exception as e:
            logger.error(f"❌ [TextAnalyzer] Ошибка AI анализа: {e}")
            return 0.0
    
    def _extract_score_from_response(self, response: str) -> float:
        """Извлекает дельту из ответа ИИ."""
        import re
        
        numbers = re.findall(r'([+-]?\d{1,2})', response)
        
        if numbers:
            delta = int(numbers[0])
            return min(20.0, max(-25.0, float(delta)))
            
        return 0.0
    
    def _analyze_message_length(self, text: str) -> float:
        """Анализирует длину сообщения."""
        length = len(text.strip())
        
        if length > 200:
            return 20.0
        elif length > 100:
            return 15.0
        elif length > 50:
            return 10.0
        elif length > 20:
            return 5.0
        else:
            return 0.0
    
    def _analyze_emphasis(self, text: str) -> float:
        """Анализирует эмфатические элементы в тексте."""
        score = 0.0
        
        score += min(text.count('!') * 2, 10)
        score += min(text.count('?') * 2, 10) 
        score += min(text.count('...') * 3, 10)
        
        caps_ratio = sum(1 for c in text if c.isupper()) / max(len(text), 1)
        if caps_ratio > 0.3:
            score += 15
        elif caps_ratio > 0.1:
            score += 5
            
        return min(30.0, score)
