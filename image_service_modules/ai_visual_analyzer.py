"""
Современный AI-визуальный анализатор без хардкода
Использует только ИИ для анализа визуальных элементов в тексте
"""

import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class VisualAnalysisResult:
    """Результат AI-анализа визуальных элементов"""
    visual_prompt: str = ""
    contains_intimate_content: bool = False
    requires_special_handling: bool = False
    confidence_score: float = 0.0
    analysis_notes: str = ""

class AIVisualAnalyzer:
    """Современный анализатор без хардкода - только чистый AI"""
    
    def __init__(self):
        self.analysis_cache = {}
        # Очищаем кэш при инициализации для применения новых правил
        self.clear_cache()
        
    async def analyze_text_for_visuals(
        self, 
        text: str, 
        scene_context: str = "",
        character_context: str = ""
    ) -> VisualAnalysisResult:
        """
        Главная функция: анализирует текст через AI и возвращает визуальные элементы
        """
        logger.info(f"🔍 [AI_VISUAL] Анализ визуальных элементов: '{text[:100]}...'")
        
        # Проверяем кэш для оптимизации
        cache_key = f"{hash(text)}_{hash(scene_context)}_{hash(character_context)}"
        if cache_key in self.analysis_cache:
            logger.info("⚡ [AI_VISUAL] Результат из кэша")
            return self.analysis_cache[cache_key]
        
        try:
            # Создаем умный промпт для AI
            analysis_prompt = self._create_analysis_prompt(text, scene_context, character_context)
            
            # Получаем AI анализ
            ai_result = await self._get_ai_analysis(analysis_prompt)
            
            # Парсим результат
            result = self._parse_ai_result(ai_result, text)
            
            # Кэшируем результат
            self.analysis_cache[cache_key] = result
            
            logger.info(f"✅ [AI_VISUAL] Анализ завершен: confidence={result.confidence_score:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"❌ [AI_VISUAL] Ошибка анализа: {e}")
            # Возвращаем базовый результат  
            return VisualAnalysisResult(
                visual_prompt="looking at viewer",
                confidence_score=0.1,
                analysis_notes="Fallback due to analysis error"
            )
    
    def _create_analysis_prompt(self, text: str, scene_context: str, character_context: str) -> str:
        """Создает умный промпт для AI анализа без хардкодных словарей"""
        
        context_info = ""
        if scene_context:
            context_info += f"\n🎭 Контекст сцены: {scene_context}"
        if character_context:
            context_info += f"\n👤 Контекст персонажа: {character_context}"
        
        return f"""Ты - экспертный визуальный анализатор для AI-генерации изображений.

Анализируй этот текст и извлеки позу персонажа для создания промпта изображения.

ТЕКСТ: "{text}"{context_info}

⭐ СТРОГИЕ ПРАВИЛА ⭐
КРИТИЧЕСКИ ВАЖНО:
- Анализируй ПОЛНУЮ позу, включая все уточняющие детали
- ПРАВИЛЬНО определяй позу с уточнениями:
  * "стою на коленях" → "kneeling" (НЕ "standing"!)
  * "сижу на корточках" → "squatting" (НЕ "sitting"!)
  * "лежу на спине" → "lying on back" (НЕ просто "lying"!)
  * "стою, опираясь на стену" → "standing, leaning against wall"
- НЕ ДОБАВЛЯЙ общие фразы типа "awaiting command", "looking at viewer", "neutral expression"
- НЕ ДОБАВЛЯЙ описания типа персонажа (robot, android, humanoid)
- НЕ ДОБАВЛЯЙ одежду, если она не указана явно
- Переводи на английский точно и полно

ПРАВИЛЬНЫЙ АНАЛИЗ:
Текст: "Стою на коленях с полузакрытыми глазами"
Результат: "kneeling, eyes half-closed"

Текст: "Сижу в кресле, скрестив ноги"
Результат: "sitting in chair, legs crossed"

Текст: "Лежу на кровати на спине"
Результат: "lying on bed, on back"

НЕПРАВИЛЬНЫЙ АНАЛИЗ:
Текст: "Стою на коленях"
Результат: "standing" ❌ (ОШИБКА! Должно быть "kneeling"!)

Текст: "Стою у окна"
Результат: "standing, awaiting command" ❌ (лишнее "awaiting command"!)

АЛГОРИТМ:
1. Найди ПОСЛЕДНЕЕ и наиболее полное описание позы в тексте
2. Определи базовую позу ТОЧНО (стою на коленях = kneeling, а не standing!)
3. Добавь все уточняющие детали из текста (поза, положение тела, выражение лица если явно указано)
4. НЕ добавляй общие фразы-заполнители

ОБЩИЙ ПРИНЦИП:
- Переводи на английский ПОЛНОСТЬЮ и ТОЧНО
- Сохраняй все важные детали позы
- Базовая поза + уточнения = полная поза
- НЕ добавляй то, чего нет в тексте

🚫 ЗАПРЕЩЕНО (не добавлять если нет в тексте) 🚫
❌ awaiting command
❌ looking at viewer (если не указано "смотрю на тебя")
❌ neutral expression (если не указано настроение)
❌ professional stance
❌ confident pose
❌ relaxed pose

✅ ТОЧНЫЕ ПЕРЕВОДЫ ПОЗ ✅
✅ "стою" → "standing"
✅ "стою на коленях" → "kneeling" (НЕ standing!)
✅ "сижу" → "sitting"
✅ "сижу на корточках" → "squatting" (НЕ sitting!)
✅ "лежу" → "lying"
✅ "лежу на спине" → "lying on back"
✅ "на четвереньках" → "on all fours"

ФОРМАТ ОТВЕТА (строго):
VISUAL_PROMPT: [полный промпт позы с уточнениями]
INTIMATE_CONTENT: [yes/no]
CONFIDENCE: [0.1-1.0]
NOTES: [краткое пояснение]

ТОЧНОСТЬ ВАЖНЕЕ МИНИМАЛИЗМА: Лучше полное описание позы, чем неправильное упрощение."""

    async def _get_ai_analysis(self, prompt: str) -> str:
        """Получает анализ от AI используя специальную модель для анализаторов"""
        try:
            from ai_service import AIService
            from config import ANALYZER_MODEL_ID, ANALYZER_MAX_TOKENS, ANALYZER_TEMPERATURE
            
            ai_service = AIService()
            
            # Используем специальную модель для анализаторов
            model_settings = {
                "use_default": False,
                "model_id": ANALYZER_MODEL_ID,
                "max_tokens": ANALYZER_MAX_TOKENS,
                "temperature": ANALYZER_TEMPERATURE
            }
            
            logger.info(f"🤖 [AI_VISUAL] Используется модель: {ANALYZER_MODEL_ID}")
            
            result = await ai_service._make_api_request(
                [{"role": "user", "content": prompt}], 
                temperature=ANALYZER_TEMPERATURE,
                model_settings=model_settings,
                is_analyzer=True  # ✅ Указываем что это анализатор - игнорируем premium логику
            )
            
            return result if result else ""
            
        except Exception as e:
            logger.error(f"❌ [AI_VISUAL] Ошибка AI запроса: {e}")
            return ""
    
    def _parse_ai_result(self, ai_result: str, original_text: str) -> VisualAnalysisResult:
        """Парсит результат AI в структурированный объект"""
        
        result = VisualAnalysisResult()
        
        if not ai_result:
            logger.warning("⚠️ [AI_VISUAL] Пустой результат AI")
            result.visual_prompt = "looking at viewer"
            result.confidence_score = 0.1
            result.analysis_notes = "Empty AI response"
            return result
        
        try:
            lines = ai_result.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                if ':' not in line:
                    continue
                    
                key, value = line.split(':', 1)
                key = key.strip().upper()
                value = value.strip()
                
                if key == 'VISUAL_PROMPT':
                    result.visual_prompt = value
                elif key == 'INTIMATE_CONTENT':
                    result.contains_intimate_content = value.lower() in ['yes', 'да', 'true']
                elif key == 'CONFIDENCE':
                    try:
                        result.confidence_score = float(value)
                    except:
                        result.confidence_score = 0.5
                elif key == 'NOTES':
                    result.analysis_notes = value
            
            # Проверяем качество результата
            if not result.visual_prompt:
                logger.warning("⚠️ [AI_VISUAL] Отсутствует visual_prompt")
                result.visual_prompt = "looking at viewer"
                result.confidence_score = min(result.confidence_score, 0.3)
            
            # Автоматическая проверка на специальную обработку
            result.requires_special_handling = (
                result.contains_intimate_content or 
                any(term in result.visual_prompt.lower() for term in 
                    ['group', 'threesome', 'multiple', 'simultaneous'])
            )
            
            logger.info(f"📊 [AI_VISUAL] Результат парсинга:")
            logger.info(f"📊 [AI_VISUAL]   Visual Prompt: '{result.visual_prompt}'")
            logger.info(f"📊 [AI_VISUAL]   Intimate: {result.contains_intimate_content}")
            logger.info(f"📊 [AI_VISUAL]   Confidence: {result.confidence_score:.2f}")
            logger.info(f"📊 [AI_VISUAL]   Special Handling: {result.requires_special_handling}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ [AI_VISUAL] Ошибка парсинга: {e}")
            # Возвращаем базовый результат
            result.visual_prompt = "looking at viewer"
            result.confidence_score = 0.2
            result.analysis_notes = f"Parse error: {str(e)}"
            return result
    
    def enhance_prompt_with_context(
        self, 
        base_prompt: str, 
        scene_context: str = "",
        lighting_preference: str = "",
        quality_tags: List[str] = None
    ) -> str:
        """Улучшает базовый промпт контекстными элементами"""
        
        if quality_tags is None:
            quality_tags = []
        
        enhanced_parts = [base_prompt]
        
        # Добавляем контекст сцены если есть
        if scene_context and scene_context not in base_prompt:
            enhanced_parts.append(scene_context)
        
        # Добавляем освещение если указано
        if lighting_preference:
            enhanced_parts.append(lighting_preference)
        
        # Добавляем теги качества
        if quality_tags:
            enhanced_parts.extend(quality_tags)
        
        enhanced_prompt = ", ".join(filter(None, enhanced_parts))
        
        logger.info(f"✨ [AI_VISUAL] Улучшенный промпт: '{enhanced_prompt}'")
        return enhanced_prompt
    
    def clear_cache(self):
        """Очищает кэш анализа"""
        self.analysis_cache.clear()
        logger.info("🧹 [AI_VISUAL] Кэш очищен")

# Глобальный экземпляр нового анализатора
ai_visual_analyzer = AIVisualAnalyzer()
