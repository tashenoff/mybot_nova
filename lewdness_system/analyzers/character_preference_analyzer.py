"""
Анализатор предпочтений персонажа для системы lewdness.
Анализирует соответствие сообщения пользователя интересам и дислайкам персонажа из scene_variants.
ОПТИМИЗИРОВАНО: Быстрый путь + кэширование.
"""

import logging
import hashlib
from typing import Dict, Any
from .base_analyzer import LewdnessAnalyzer
from .constants import NEUTRAL_PHRASES, POSITIVE_WORDS, NEGATIVE_WORDS

logger = logging.getLogger(__name__)

# Кэш для предпочтений персонажей
_preferences_cache = {}
# Кэш для результатов анализа
_analysis_cache = {}
_cache_max_size = 500


class CharacterPreferenceAnalyzer(LewdnessAnalyzer):
    """
    Анализирует соответствие сообщения пользователя предпочтениям персонажа.
    Учитывает interests (+) и dislikes (-) из personality_override текущей сцены.
    """
    
    async def analyze(self, context: Dict[str, Any]) -> float:
        """
        Анализирует сообщение на соответствие предпочтениям персонажа.
        ОПТИМИЗИРОВАНО: Быстрый путь для простых сообщений.
        
        Returns:
            float: Дельта изменения lewdness от -15 до +15
        """
        if not self.is_enabled():
            return 0.0
            
        user_message = context.get('user_message', '')
        character_id = context.get('character_id', '')
        scene_id = context.get('scene_id', '')
        current_lewdness = context.get('current_lewdness_level', 0)
        
        if not user_message or not character_id:
            return 0.0
            
        try:
            # Получаем предпочтения персонажа
            preferences = self._get_character_scene_preferences(character_id, scene_id, current_lewdness)
            if not preferences:
                logger.warning(f"🎭 [CharacterPreferenceAnalyzer] Не найдены предпочтения для {character_id}")
                return 0.0
                
            interests = preferences.get('interests', '')
            dislikes = preferences.get('dislikes', '')
            
            # Логируем предпочтения
            print(f"🎭 [CURRENT_INTERESTS] (lewdness={current_lewdness}): {interests}")
            print(f"🎭 [CURRENT_DISLIKES] (lewdness={current_lewdness}): {dislikes}")
            
            if not interests and not dislikes:
                logger.warning(f"🎭 [CharacterPreferenceAnalyzer] Пустые предпочтения для {character_id}")
                return 0.0
            
            # 🚀 БЫСТРЫЙ ПУТЬ: Простые сообщения
            if self._is_simple_message(user_message):
                result = self._fast_preference_check(user_message, interests, dislikes)
                logger.info(f"⚡ [CharacterPreferenceAnalyzer] Быстрая проверка: '{user_message[:30]}...' = {result}")
                return result
            
            # 💾 ПРОВЕРКА КЭША
            cache_key = self._get_cache_key(user_message, character_id, current_lewdness)
            if cache_key in _analysis_cache:
                cached_result = _analysis_cache[cache_key]
                logger.info(f"📦 [CharacterPreferenceAnalyzer] Из кэша: '{user_message[:30]}...' = {cached_result}")
                return cached_result
            
            # 🤖 AI АНАЛИЗ для сложных сообщений
            preference_delta = await self._analyze_message_preferences(
                user_message, interests, dislikes
            )
            
            # 💾 СОХРАНЯЕМ В КЭШ
            self._cache_result(cache_key, preference_delta)
            
            # Логируем результат
            self.log_analysis(context, preference_delta, {
                'interests': interests,
                'dislikes': dislikes,
                'message_length': len(user_message),
                'preference_score': preference_delta,
                'cached': False
            })
            
            return preference_delta
            
        except Exception as e:
            logger.error(f"❌ [CharacterPreferenceAnalyzer] Ошибка анализа: {e}")
            return 0.0
    
    def _is_simple_message(self, text: str) -> bool:
        """
        Проверяет, является ли сообщение простым (общие фразы).
        Использует NEUTRAL_PHRASES из constants.py
        """
        text_lower = text.lower().strip()
        
        # Короткие нейтральные фразы
        if len(text_lower) < 50:
            for phrase in NEUTRAL_PHRASES:
                if phrase in text_lower:
                    return True
        
        return False
    
    def _fast_preference_check(self, text: str, interests: str, dislikes: str) -> float:
        """
        Быстрая проверка предпочтений без AI.
        Использует NEUTRAL_PHRASES, POSITIVE_WORDS, NEGATIVE_WORDS из constants.py
        """
        text_lower = text.lower().strip()
        
        # Приветствия/прощания/вежливость = НЕЙТРАЛЬНО (0)
        # Проверяем в начале, чтобы избежать ложных срабатываний
        for phrase in NEUTRAL_PHRASES:
            if phrase in text_lower:
                logger.info(f"✅ [CharacterPreferenceAnalyzer] Нейтральная фраза: '{text[:30]}...' содержит '{phrase}'")
                return 0.0  # Полностью нейтрально
        
        # Короткие простые сообщения без ключевых слов
        if len(text_lower) <= 30:
            logger.info(f"📝 [CharacterPreferenceAnalyzer] Короткое сообщение без предпочтений: '{text[:30]}...'")
            return 0.0
        
        # Проверка на негативные слова из dislikes
        if dislikes:
            dislikes_lower = dislikes.lower()
            for keyword in NEGATIVE_WORDS:
                if keyword in text_lower and keyword in dislikes_lower:
                    logger.info(f"❌ [CharacterPreferenceAnalyzer] Негативное слово: '{text[:30]}...'")
                    return -2.0
        
        # Позитивное общение = небольшой бонус (только для средних/длинных сообщений)
        for word in POSITIVE_WORDS:
            if word in text_lower:
                logger.info(f"✨ [CharacterPreferenceAnalyzer] Позитивное слово: '{text[:30]}...'")
                return 3.0  # Интерес к разговору
        
        return 0.0
    
    def _get_cache_key(self, message: str, character_id: str, lewdness_level: float) -> str:
        """Создает ключ кэша."""
        key_data = f"{character_id}_{message[:50]}_{int(lewdness_level / 10) * 10}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def _cache_result(self, cache_key: str, result: float):
        """Сохраняет результат в кэш."""
        global _analysis_cache
        
        if len(_analysis_cache) >= _cache_max_size:
            keys_to_remove = list(_analysis_cache.keys())[:_cache_max_size // 2]
            for key in keys_to_remove:
                del _analysis_cache[key]
        
        _analysis_cache[cache_key] = result
    
    def _get_character_scene_preferences(self, character_id: str, scene_id: str, current_lewdness: float) -> Dict[str, str]:
        """
        Получает предпочтения персонажа для конкретной сцены.
        ОПТИМИЗИРОВАНО: Кэширование предпочтений.
        """
        # Проверяем кэш предпочтений
        cache_key = f"{character_id}_{scene_id}_{int(current_lewdness / 10) * 10}"
        if cache_key in _preferences_cache:
            return _preferences_cache[cache_key]
        
        try:
            from data_loader import load_characters
            characters = load_characters()
            
            # Находим персонажа
            character = None
            for char in characters:
                if char.get('id') == character_id:
                    character = char
                    break
                    
            if not character:
                return {}
            
            # НОВАЯ ЛОГИКА: Если есть система градации - используем её
            if character.get('personality_gradation_enabled', False):
                gradation_preferences = self._get_gradation_preferences(character, current_lewdness)
                if gradation_preferences:
                    print(f"🎭 [GRADATION] lewdness={current_lewdness} -> {gradation_preferences}")
                    _preferences_cache[cache_key] = gradation_preferences
                    return gradation_preferences
                
            # Fallback к старой системе scene_variants
            scene_variants = character.get('scene_variants', {})
            if scene_id not in scene_variants:
                # Fallback к общим предпочтениям персонажа
                prompt_parts = character.get('prompt_parts', {})
                preferences = {
                    'interests': prompt_parts.get('interests', ''),
                    'dislikes': prompt_parts.get('dislikes', '')
                }
                _preferences_cache[cache_key] = preferences
                return preferences
                
            # Получаем предпочтения из scene_variant
            scene_variant = scene_variants[scene_id]
            personality_override = scene_variant.get('personality_override', {})
            
            interests = personality_override.get('interests', '')
            dislikes = personality_override.get('dislikes', '')
            
            # Если нет в scene_variant, берем общие
            if not interests:
                interests = character.get('prompt_parts', {}).get('interests', '')
            if not dislikes:
                dislikes = character.get('prompt_parts', {}).get('dislikes', '')
            
            preferences = {
                'interests': interests,
                'dislikes': dislikes
            }
            
            _preferences_cache[cache_key] = preferences
            return preferences
            
        except Exception as e:
            logger.error(f"❌ [CharacterPreferenceAnalyzer] Ошибка получения предпочтений: {e}")
            return {}
    
    def _get_gradation_preferences(self, character: Dict[str, Any], current_lewdness: float) -> Dict[str, str]:
        """Получает interests/dislikes из текущего уровня градации."""
        try:
            lewdness_level = int(current_lewdness)
            
            # Определяем диапазон lewdness
            if lewdness_level <= 20:
                pattern_key = "lewdness_0_20"
            elif lewdness_level <= 40:
                pattern_key = "lewdness_21_40"
            elif lewdness_level <= 60:
                pattern_key = "lewdness_41_60"
            elif lewdness_level <= 80:
                pattern_key = "lewdness_61_80"
            else:
                pattern_key = "lewdness_81_100"
            
            # Получаем pattern
            patterns = character.get('personality_gradation_patterns', {})
            pattern = patterns.get(pattern_key, {})
            
            interests = pattern.get('interests', '')
            dislikes = pattern.get('dislikes', '')
            
            print(f"🎭 [GRADATION] lewdness={lewdness_level} -> Pattern: {pattern_key}")
            print(f"🎭 [GRADATION] interests: '{interests[:100] if interests else 'NO INTERESTS'}...'")
            print(f"🎭 [GRADATION] dislikes: '{dislikes[:100] if dislikes else 'NO DISLIKES'}...'")
            
            return {
                'interests': interests,
                'dislikes': dislikes
            }
            
        except Exception as e:
            logger.error(f"❌ [CharacterPreferenceAnalyzer] Ошибка получения gradation preferences: {e}")
            return {}
    
    async def _analyze_message_preferences(self, message: str, interests: str, dislikes: str) -> float:
        """
        Анализирует сообщение на соответствие предпочтениям через ИИ.
        
        Returns:
            float: Дельта от -15 до +15
        """
        try:
            from ai_service import AIService
            from config import ANALYZER_MODEL_ID, ANALYZER_MAX_TOKENS, ANALYZER_TEMPERATURE
            
            ai_service = AIService()
            
            # Компактный промпт
            analysis_prompt = (
                f"Оцени соответствие сообщения предпочтениям.\n\n"
                f"ИНТЕРЕСЫ: {interests[:150]}...\n"
                f"ДИСЛАЙКИ: {dislikes[:150]}...\n"
                f"СООБЩЕНИЕ: '{message}'\n\n"
                f"ШКАЛА (-20 до +20):\n"
                f"-20..-5: Оскорбление\n"
                f"0: Обычное\n"
                f"+1..+10: Интересы\n"
                f"+11..+20: Идеально\n\n"
                f"Число:"
            )
            
            # Используем специальную модель для анализаторов
            model_settings = {
                "use_default": False,
                "model_id": ANALYZER_MODEL_ID,
                "max_tokens": ANALYZER_MAX_TOKENS,
                "temperature": ANALYZER_TEMPERATURE
            }
            
            logger.info(f"🤖 [CharacterPreferenceAnalyzer] Используется модель: {ANALYZER_MODEL_ID}")
            
            # Делаем запрос к ИИ
            result = await ai_service._make_api_request(
                [{"role": "user", "content": analysis_prompt}], 
                temperature=ANALYZER_TEMPERATURE,
                model_settings=model_settings
            )
            
            if result:
                preference_delta = self._extract_preference_score(result)
                logger.info(f"🎭 [CharacterPreferenceAnalyzer] AI: '{message[:30]}...' = {preference_delta}")
                return preference_delta
            else:
                logger.warning("🎭 [CharacterPreferenceAnalyzer] AI вернул пустой ответ")
                return 0.0
                
        except Exception as e:
            logger.error(f"❌ [CharacterPreferenceAnalyzer] Ошибка AI анализа: {e}")
            return 0.0
    
    def _extract_preference_score(self, response: str) -> float:
        """Извлекает оценку из ответа ИИ."""
        import re
        
        numbers = re.findall(r'([+-]?\d{1,2})', response)
        
        if numbers:
            score = int(numbers[0])
            return min(20.0, max(-20.0, float(score)))
            
        return 0.0
