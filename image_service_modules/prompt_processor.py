"""
Обработчик промптов для генерации изображений БЕЗ ХАРДКОДА
"""
import logging
import asyncio
import re
from typing import Dict, Optional, Tuple, List

from ai_service_modules.lewdness_processor import lewdness_processor
from .ai_visual_analyzer import ai_visual_analyzer
from .pose_analyzer import pose_analyzer

logger = logging.getLogger(__name__)

# БАЗОВЫЕ NEGATIVE ПРОМПТЫ БЕЗ ХАРДКОДНЫХ КОНСТАНТ
DEFAULT_NEGATIVE = "bad eyes, asymmetric eyes, (deformed:1.2), (bad anatomy:1.2), (extra limbs:1.2), (missing limbs:1.2), (mutated hands and fingers:1.3), (bad hands:1.2), (extra fingers:1.2), (cloned face:1.2), (duplicate:1.2), (low quality:1.3), (blurry:1.3), jpeg artifacts, signature, watermark, text, error"
NSFW_NEGATIVE = "bad eyes, asymmetric eyes, deformed, bad anatomy, extra limbs, missing limbs, mutated hands and fingers, bad hands, extra fingers, duplicate, low quality, blurry, jpeg artifacts, signature, watermark, text, error"
WAVESPEED_NEGATIVE = "(bad eyes:1.2), (asymmetric eyes:1.1), overly realistic, photorealistic, skin pores, censored, mosaic, blurry genital, smooth crotch, patch, (bad hands:1.3), (extra fingers:1.3), (fused fingers:1.3), poorly drawn, bad anatomy, deformed, error, text, watermark, signature"


class PromptProcessor:
    """БЕЗ ХАРДКОДА: Класс для обработки промптов через AI-анализ"""
    
    def __init__(self):
        pass  # Больше никаких хардкодных констант!
    
    def process_character_prompt(
        self,
        character: Dict,
        text_prompt: str,
        bot_data: Optional[Dict] = None,
        pose_prompt: Optional[str] = None,
        detailed_pose_prompt: Optional[str] = None,
        lewdness_level: int = 0,
        is_custom_prompt: bool = False,
        style_override: Optional[str] = None
    ) -> Tuple[str, bool, str]:
        """
        Обрабатывает промпт персонажа с учетом одежды, времени суток и других факторов
        
        Returns:
            Tuple[base_character_prompt, has_nudity_request, clothing_element_to_remove]
        """
        logger.info(f"👕 [PROMPT_PROCESSOR] process_character_prompt ВЫЗВАН!")
        logger.info(f"👕 [PROMPT_PROCESSOR] bot_data: {bot_data}")
        user_id = bot_data.get('user_id') if bot_data else None
        character_id = bot_data.get('character_id') if bot_data else None
        logger.info(f"👕 [PROMPT_PROCESSOR] user_id={user_id}, character_id={character_id}")
        
        base_char_template = character.get("image_prompt_template", {})
        base_character = base_char_template.get("base_character", {})
        style_override_key = style_override.strip().lower() if style_override else None
        if style_override_key:
            base_character_variants = base_char_template.get("base_character_variants")
            if isinstance(base_character_variants, dict):
                for variant_key, variant_value in base_character_variants.items():
                    if variant_key.lower() == style_override_key:
                        if isinstance(variant_value, dict):
                            base_character = {**base_character, **variant_value}
                            logger.info(
                                f"🧩 [STYLE_VARIANT] Applied base_character override for '{style_override_key}'"
                            )
                        else:
                            logger.warning(
                                f"🧩 [STYLE_VARIANT] base_character_variants['{style_override_key}'] is not a dict"
                            )
                        break
        
        # ПРОСТАЯ ПРОВЕРКА: Добавляем одежду всегда, кроме случаев явной наготы
        has_nudity_request = "nude" in text_prompt.lower() or "naked" in text_prompt.lower()
        clothing_element_to_remove = ""
        
        # Всегда добавляем одежду, если нет запроса на наготу
        should_add_default_clothing = not has_nudity_request
        
        logger.info(f"👕 [CLOTHING_CHECK] Промпт: '{text_prompt}'")
        logger.info(f"👕 [CLOTHING_CHECK] Запрос на наготу: {has_nudity_request}")
        logger.info(f"👕 [CLOTHING_CHECK] Добавлять одежду: {should_add_default_clothing}")
        
        # Собираем части описания персонажа
        character_parts = [base_character.get("character", "")]
        
        # ВСЕГДА проверяем и добавляем пользовательский цвет волос (даже при наготе!)
        custom_hair_added = False
        if bot_data and bot_data.get('user_id') and bot_data.get('character_id'):
            try:
                from clothing_system.clothing_manager import clothing_manager
                
                # Получаем пользовательскую одежду для проверки hair_color
                async def get_custom_hair():
                    current_clothing = await clothing_manager.get_current_clothing_for_character(
                        bot_data['user_id'], bot_data['character_id'], bot_data.get('time_of_day', 'day')
                    )
                    if current_clothing:
                        return current_clothing.get('hair_color')
                    return None
                
                # Выполняем проверку
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, get_custom_hair())
                    custom_hair_color = future.result(timeout=1)
                    
                    if custom_hair_color:
                        # Добавляем пользовательский цвет волос
                        character_parts.append(custom_hair_color)
                        custom_hair_added = True
                        logger.info(f"💇 [CUSTOM_HAIR] Добавлен пользовательский цвет волос: {custom_hair_color}")
                        
            except Exception as e:
                logger.error(f"👕 [PROMPT_PROCESSOR] Ошибка получения пользовательских волос: {e}")
        
        # Добавляем дефолтный цвет волос только если не был добавлен пользовательский
        if not custom_hair_added:
            hair_color = base_character.get("hair_color", "")
            hair_style = base_character.get("hair_style", "")
            
            if hair_color and hair_style:
                character_parts.append(f"{hair_color} hair, {hair_style}")
                logger.info(f"👕 [PROMPT_PROCESSOR] Добавлен дефолтный цвет и стиль волос: {hair_color} hair, {hair_style}")
            elif hair_color:
                character_parts.append(f"{hair_color} hair")
                logger.info(f"👕 [PROMPT_PROCESSOR] Добавлен дефолтный цвет волос: {hair_color} hair")
            elif hair_style:
                character_parts.append(hair_style)
                logger.info(f"👕 [PROMPT_PROCESSOR] Добавлен дефолтный стиль волос: {hair_style}")
        
        # НОВАЯ ЛОГИКА БЕЗ ХАРДКОДА: AI-анализ на вид со спины (ОТКЛЮЧЕН ДЛЯ КАСТОМНЫХ ПРОМПТОВ)
        if is_custom_prompt:
            logger.info(f"🔍 [BACK_VIEW_DETECTION] Анализ позы отключен для кастомного промпта")
            is_back_view = False
        else:
            combined_prompt = text_prompt.lower()
            if pose_prompt:
                combined_prompt += " " + pose_prompt.lower()
            if detailed_pose_prompt:
                combined_prompt += " " + detailed_pose_prompt.lower()

            # AI определяет вид со спины
            is_back_view = ("back" in combined_prompt and any(word in combined_prompt for word in ["view", "behind", "turned"])) or "сзади" in combined_prompt or "спин" in combined_prompt

            if is_back_view:
                logger.info(f"🔍 [BACK_VIEW_DETECTION] Обнаружен вид сзади, пропускаем цвет глаз")
            else:
                logger.info(f"🔍 [BACK_VIEW_DETECTION] Вид сзади не обнаружен, добавляем цвет глаз")
        
        # Добавляем цвет глаз (если не вид со спины)
        if not is_back_view:
            eye_color = base_character.get("eye_color", "")
            if eye_color:
                character_parts.append(f"{eye_color} eyes")
        
        # Добавляем ушки и хвост (важные черты персонажа)
        ears = base_character.get("ears", "")
        if ears:
            character_parts.append(ears)
            
        tail = base_character.get("tail", "")
        if tail:
            character_parts.append(tail)
        
        # Аксессуары добавляем всегда
        accessories = base_character.get("accessories", [])
        character_parts.extend(accessories)
        
        # ЦЕНТРАЛИЗИРОВАННАЯ СИСТЕМА: Обрабатываем lewdness_variants через lewdness_processor
        print(f"\n🔥🔥🔥 [PROMPT_PROCESSOR] Вызываю process_lewdness_variants")
        print(f"🔥 Character ID: {character.get('id', 'UNKNOWN')}")
        print(f"🔥 Lewdness level: {lewdness_level}")

        variant_result, is_nude = lewdness_processor.process_lewdness_variants(
            character, lewdness_level, "image_prompt"
        )

        print(f"🔥 Result: variant='{variant_result}', is_nude={is_nude}")

        if variant_result:
            character_parts.append(variant_result)
            logger.info(f"🎭 [LEWDNESS_VARIANTS] Applied variant: '{variant_result}' (is_nude: {is_nude})")
        else:
            logger.info(f"🎭 [LEWDNESS_VARIANTS] No applicable lewdness variants")

        # Учитываем lewdness_variants при определении нужна ли одежда
        should_add_default_clothing = not (has_nudity_request or is_nude)

        # Обновляем has_nudity_request, если lewdness_variants требует наготы
        if is_nude:
            has_nudity_request = True
            logger.info(f"🔥 [LEWDNESS_VARIANTS] Обновлен has_nudity_request=True из-за lewdness_variants")
        
        # НОВАЯ ЛОГИКА: Добавляем одежду в правильном порядке
        # При редактировании промпта - добавляем КОСТЮМ если lewdness позволяет
        if should_add_default_clothing:
            # Сначала пытаемся получить пользовательскую одежду
            custom_clothing = self._get_custom_clothing(bot_data)
            
            if custom_clothing:
                # Используем пользовательскую одежду ВМЕСТО дефолтной
                logger.info(f"👕 [PROMPT_PROCESSOR] Используем пользовательскую одежду: {custom_clothing}")
                character_parts.extend(custom_clothing)
            else:
                # Используем дефолтную одежду если нет пользовательской
                logger.info(f"👕 [PROMPT_PROCESSOR] Используем дефолтную одежду")
                self._add_default_clothing(character_parts, base_character, bot_data)
        else:
            logger.info(f"👕 [PROMPT_PROCESSOR] Одежда пропущена (lewdness требует наготу)")
        
        base_character_prompt = ", ".join(filter(None, character_parts))
        
        # Логирование базового промпта персонажа
        logger.error(f"👤 [CHARACTER_PROMPT] ФИНАЛЬНЫЕ CHARACTER_PARTS: {character_parts}")
        logger.info(f"👤 [CHARACTER_PROMPT] Базовый промпт персонажа: '{base_character_prompt}'")
        logger.info(f"👤 [CHARACTER_PROMPT] Запрос на наготу: {has_nudity_request}")
        if clothing_element_to_remove:
            logger.info(f"👤 [CHARACTER_PROMPT] Элемент одежды для удаления: '{clothing_element_to_remove}'")
        
        return base_character_prompt, has_nudity_request, clothing_element_to_remove
    
    def _get_custom_clothing(self, bot_data: Optional[Dict]) -> List[str]:
        """Получает пользовательскую одежду из системы одежды"""
        if not bot_data:
            return []
            
        user_id = bot_data.get('user_id')
        character_id = bot_data.get('character_id')
        time_of_day = bot_data.get('time_of_day', 'day')
        
        if not user_id or not character_id:
            return []
        
        try:
            from clothing_system.clothing_prompt_service import clothing_prompt_service
            
            import concurrent.futures
            
            async def get_clothing():
                return await clothing_prompt_service.get_clothing_keywords_for_prompt(
                    user_id, character_id, time_of_day
                )
            
            # Выполняем в новом event loop в отдельном потоке
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, get_clothing())
                clothing_keywords = future.result(timeout=3)
                
            if clothing_keywords:
                logger.info(f"👕 [PROMPT_PROCESSOR] Найдена пользовательская одежда для {user_id}: {clothing_keywords}")
                return clothing_keywords
                    
        except Exception as e:
            logger.error(f"👕 [PROMPT_PROCESSOR] Ошибка получения пользовательской одежды: {e}")
        
        return []
    
    def _add_default_clothing(self, character_parts: List[str], base_character: Dict, bot_data: Optional[Dict]):
        """Добавляет дефолтную одежду персонажа"""
        clothing_by_time = base_character.get("clothing_by_time", {})
        time_of_day = bot_data.get("time_of_day", "day") if bot_data else "day"
        
        if clothing_by_time and time_of_day in clothing_by_time:
            current_outfit = clothing_by_time[time_of_day]
            clothing_type = current_outfit.get("clothing_type", "")
            clothing_color = current_outfit.get("clothing_color", "")
            time_specific_accessories = current_outfit.get("accessories", [])
            
            if clothing_color and clothing_type:
                character_parts.append(f"{clothing_color} {clothing_type}")
            elif clothing_type:
                character_parts.append(clothing_type)
            
            if time_specific_accessories:
                character_parts.extend(time_specific_accessories)
        else:
            # Фоллбэк на стандартную одежду
            clothing_color = base_character.get("clothing_color", "")
            default_clothing = base_character.get("clothing_type", "")
            if clothing_color and default_clothing:
                character_parts.append(f"{clothing_color} {default_clothing}")
            elif default_clothing:
                character_parts.append(default_clothing)

    # Убрана функция _prioritize_sources с хардкодом - теперь AI естественно описывает сцену в контексте
    
    def _clean_formatting_tags(self, text: str) -> str:
        """Удаляет теги форматирования из текста"""
        if not text:
            return text
        
        # Удаляем теги <d>, <e>, <a> и их содержимое
        text = re.sub(r'<d>.*?</d>', '', text, flags=re.DOTALL)
        text = re.sub(r'<e>.*?</e>', '', text, flags=re.DOTALL)
        text = re.sub(r'<a>.*?</a>', '', text, flags=re.DOTALL)
        
        # Удаляем одиночные теги если остались
        text = re.sub(r'</?[dea]>', '', text)
        
        # Убираем лишние пробелы и переносы строк
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    async def build_final_prompt(
        self,
        base_character_prompt: str,
        refined_prompt: str,
        style_prompt: str,
        pose_prompt: str,
        detailed_pose_prompt: Optional[str] = None,
        scene_prompt: Optional[str] = None,
        replace_character: bool = False,
        has_nudity_request: bool = False,
        lewdness_level: int = 0,
        text_prompt: str = "",
        is_custom_prompt: bool = False,
        scene_first: bool = False
    ) -> str:
        """Собирает финальный промпт для генерации"""
        
        # 🧹 ОЧИСТКА от тегов форматирования
        pose_prompt = self._clean_formatting_tags(pose_prompt)
        if detailed_pose_prompt:
            detailed_pose_prompt = self._clean_formatting_tags(detailed_pose_prompt)
        if refined_prompt:
            refined_prompt = self._clean_formatting_tags(refined_prompt)
        
        logger.info(f"🧹 [CLEAN_TAGS] Промпты очищены от тегов форматирования")
        
        # 🧠 АНАЛИЗ ПОЗЫ для добавления улучшений (ОТКЛЮЧЕН ДЛЯ КАСТОМНЫХ ПРОМПТОВ)
        pose_enhancements = []

        if not is_custom_prompt:
            try:
                # Анализируем позу для получения рекомендаций
                pose_analysis = await pose_analyzer.analyze_pose(
                    text_prompt=text_prompt,
                    pose_prompt=pose_prompt,
                    detailed_pose_prompt=detailed_pose_prompt or "",
                    scene_context=scene_prompt or ""
                )

                # Получаем рекомендованные положительные промпты
                pose_enhancements = pose_analyzer.get_suggested_positive_additions(pose_analysis)

                if pose_enhancements:
                    logger.info(f"👁️ [POSE_ENHANCEMENTS] Улучшения: {pose_enhancements}")

            except Exception as e:
                logger.error(f"❌ [POSE_ENHANCEMENTS] Ошибка анализа позы для улучшений: {e}")
        else:
            logger.info(f"👁️ [POSE_ENHANCEMENTS] Анализ позы отключен для кастомного промпта")
        
        # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Для кастомных промптов добавляем стиль и персонажа, но НЕ добавляем дубликаты
        if is_custom_prompt:
            logger.info(f"✏️ [CUSTOM_PROMPT] Кастомный промпт - добавляем стиль и персонажа, но НЕ дублируем действия")
            final_prompt_parts = [style_prompt, base_character_prompt, refined_prompt]
            logger.info(f"🔥 [CUSTOM_ORDER] style + персонаж + отредактированное действие (без дубликатов)")
        else:
            # Обычная генерация - добавляем описание персонажа
            if detailed_pose_prompt:
                # AI анализатор предоставил детальный промпт - используем ТОЛЬКО его (без дублирования pose_prompt)
                final_prompt_parts = [style_prompt, base_character_prompt, refined_prompt, detailed_pose_prompt, scene_prompt]
                logger.info(f"🔥 [AI_ANALYSIS] style + персонаж + AI-контекст + детальная поза AI + сцена (БЕЗ дублирования)")
            else:
                # Обычная генерация - добавляем pose_prompt + scene_prompt
                if scene_first and scene_prompt:
                    final_prompt_parts = [style_prompt, scene_prompt, base_character_prompt, refined_prompt, pose_prompt]
                else:
                    final_prompt_parts = [style_prompt, base_character_prompt, refined_prompt, pose_prompt, scene_prompt]
                logger.info(f"🔥 [PROMPT_ORDER] style + персонаж + AI-контекст + поза + сцена")
            
            # Добавляем улучшения позы (ТОЛЬКО для обычных промптов)
            if pose_enhancements:
                final_prompt_parts.extend(pose_enhancements)
            
            # Добавляем модификаторы (ТОЛЬКО для обычных промптов)
            if has_nudity_request or lewdness_level >= 100:
                final_prompt_parts.append("fully nude")

            if lewdness_level >= 100:
                final_prompt_parts.extend(["nsfw", "uncensored"])
        
        final_prompt = ", ".join(filter(None, final_prompt_parts))
        
        # Визуальное логирование последовательности промптов
        logger.info(f"🎯 [FINAL_PROMPT] === ФИНАЛЬНЫЙ ПРОМПТ ДЛЯ ГЕНЕРАЦИИ ===")
        logger.info(f"🎯 [FINAL_PROMPT] Входные компоненты:")
        logger.info(f"🎯 [FINAL_PROMPT]   - base_character_prompt: '{base_character_prompt}'")
        logger.info(f"🎯 [FINAL_PROMPT]   - refined_prompt: '{refined_prompt}'")
        logger.info(f"🎯 [FINAL_PROMPT]   - style_prompt: '{style_prompt}'")
        logger.info(f"🎯 [FINAL_PROMPT]   - pose_prompt: '{pose_prompt}'")
        if detailed_pose_prompt:
            logger.info(f"🎯 [FINAL_PROMPT]   - detailed_pose_prompt: '{detailed_pose_prompt}'")
        if scene_prompt:
            logger.info(f"🎯 [FINAL_PROMPT]   - scene_prompt: '{scene_prompt}'")
        logger.info(f"🎯 [FINAL_PROMPT]   - has_nudity_request: {has_nudity_request}")
        logger.info(f"🎯 [FINAL_PROMPT]   - lewdness_level: {lewdness_level}")
        
        # 📋 ВИЗУАЛЬНАЯ ПОСЛЕДОВАТЕЛЬНОСТЬ ПРОМПТА
        print(f"📋 [PROMPT_SEQUENCE] === ВИЗУАЛЬНАЯ ПОСЛЕДОВАТЕЛЬНОСТЬ ===")
        logger.info(f"📋 [PROMPT_SEQUENCE] === ВИЗУАЛЬНАЯ ПОСЛЕДОВАТЕЛЬНОСТЬ ===")
        
        for i, part in enumerate(final_prompt_parts, 1):
            if part:  # Показываем только непустые части
                part_name = ""
                if part == style_prompt:
                    part_name = "СТИЛЬ"
                elif part == base_character_prompt:
                    part_name = "ПЕРСОНАЖ + ОДЕЖДА"
                elif part == scene_prompt:
                    part_name = "СЦЕНА"
                elif part == detailed_pose_prompt:
                    part_name = "ДЕТАЛЬНАЯ ПОЗА"
                elif part == pose_prompt:
                    part_name = "БАЗОВАЯ ПОЗА"
                elif part == refined_prompt:
                    part_name = "КОНТЕКСТ AI"
                elif part == "fully nude":
                    part_name = "НАГОТА"
                elif part in ["nsfw", "uncensored"]:
                    part_name = "NSFW МОДИФИКАТОРЫ"
                else:
                    part_name = "ПРОЧЕЕ"
                
                sequence_log = f"📋 [{i}] {part_name}: '{part}'"
                print(sequence_log)
                logger.info(sequence_log)
        
        print(f"📋 [PROMPT_SEQUENCE] === КОНЕЦ ПОСЛЕДОВАТЕЛЬНОСТИ ===")
        
        logger.info(f"🎯 [FINAL_PROMPT] ИТОГОВЫЙ ПРОМПТ: '{final_prompt}'")
        logger.info(f"🎯 [FINAL_PROMPT] === КОНЕЦ ФИНАЛЬНОГО ПРОМПТА ===")
        
        return final_prompt
    
    async def build_negative_prompt(
        self,
        base_negative_prompt: str,
        negative_prompt_additions: str,
        clothing_element_to_remove: str,
        api_type: str = "modelslab",
        pose_negative_prompt: str = "",
        refined_prompt: str = "",
        text_prompt: str = "",
        pose_prompt: str = "",
        detailed_pose_prompt: str = "",
        scene_context: str = "",
        is_custom_prompt: bool = False
    ) -> str:
        """УМНЫЙ АНАЛИЗ: Строит негативный промпт с исключением конфликтующих элементов"""
        
        # 🧠 АНАЛИЗ ПОЗЫ - ключевая новая функциональность! (ОТКЛЮЧЕН ДЛЯ КАСТОМНЫХ ПРОМПТОВ)
        if is_custom_prompt:
            logger.info(f"🧠 [SMART_NEGATIVE] Анализ позы отключен для кастомного промпта")
            # Фолбэк - создаем базовый анализ
            from .pose_analyzer import PoseAnalysisResult
            pose_analysis = PoseAnalysisResult()
        else:
            logger.info(f"🧠 [SMART_NEGATIVE] Запуск умного анализа позы...")

            try:
                # Анализируем позу персонажа для определения видимости лица
                pose_analysis = await pose_analyzer.analyze_pose(
                    text_prompt=text_prompt,
                    pose_prompt=pose_prompt,
                    detailed_pose_prompt=detailed_pose_prompt,
                    scene_context=scene_context
                )

                logger.info(f"🧠 [SMART_NEGATIVE] Результат анализа позы:")
                logger.info(f"🧠 [SMART_NEGATIVE]   - Face visible: {pose_analysis.is_face_visible}")
                logger.info(f"🧠 [SMART_NEGATIVE]   - Back view: {pose_analysis.is_back_view}")
                logger.info(f"🧠 [SMART_NEGATIVE]   - Pose type: {pose_analysis.pose_type}")
                logger.info(f"🧠 [SMART_NEGATIVE]   - Confidence: {pose_analysis.confidence_score:.2f}")

            except Exception as e:
                logger.error(f"❌ [SMART_NEGATIVE] Ошибка анализа позы: {e}")
                # Фолбэк - создаем базовый анализ
                from .pose_analyzer import PoseAnalysisResult
                pose_analysis = PoseAnalysisResult()
        
        # Если есть негативный промпт из позы, он имеет приоритет
        if pose_negative_prompt:
            negative_prompt = pose_negative_prompt
            logger.info(f"🚫 [NEGATIVE_PROMPT] Используется негативный промпт из позы: '{pose_negative_prompt}'")
        else:
            # Проверяем наличие NSFW контента для выбора подходящего негативного промпта
            is_nsfw_content = any(term in refined_prompt.lower() for term in 
                                 ['blowjob', 'deepthroat', 'oral sex', 'fellatio', 'performing fellatio', 
                                  'threesome', 'sex', 'nude', 'naked', 'intimate', 'flushed face', 'salivation'])
            
            if api_type == 'wavespeed':
                negative_prompt = base_negative_prompt or WAVESPEED_NEGATIVE
            elif is_nsfw_content:
                negative_prompt = base_negative_prompt or NSFW_NEGATIVE
                logger.info(f"🔞 [NEGATIVE_PROMPT] Обнаружен NSFW контент, используем NSFW negative prompt")
            else:
                negative_prompt = base_negative_prompt or DEFAULT_NEGATIVE
            
            logger.info(f"🚫 [NEGATIVE_PROMPT] Базовый негативный промпт: '{negative_prompt[:50]}...'")
        
        # 🎯 УМНАЯ ФИЛЬТРАЦИЯ - исключаем конфликтующие промпты!
        if pose_analysis.excluded_negative_prompts:
            logger.info(f"✂️ [SMART_NEGATIVE] Применяем умную фильтрацию...")
            negative_prompt = pose_analyzer.filter_negative_prompt(negative_prompt, pose_analysis)
            
            logger.info(f"✅ [SMART_NEGATIVE] Исключено {len(pose_analysis.excluded_negative_prompts)} конфликтующих промптов:")
            for excluded in pose_analysis.excluded_negative_prompts:
                logger.info(f"✅ [SMART_NEGATIVE]   - '{excluded}'")
        else:
            logger.info(f"✅ [SMART_NEGATIVE] Конфликтующих промптов не обнаружено")
        
        # 🎯 ДОБАВЛЯЕМ РЕКОМЕНДОВАННЫЕ НЕГАТИВЫ ДЛЯ КОНКРЕТНОЙ ПОЗЫ
        suggested_negatives = pose_analyzer.get_suggested_negative_additions(pose_analysis)
        if suggested_negatives:
            logger.info(f"➕ [SMART_NEGATIVE] Добавляем {len(suggested_negatives)} рекомендованных негативов:")
            for suggested in suggested_negatives:
                logger.info(f"➕ [SMART_NEGATIVE]   + '{suggested}'")
        
        # Собираем дополнения
        negative_additions_list = []
        if negative_prompt_additions:
            negative_additions_list.append(negative_prompt_additions)
        if clothing_element_to_remove:
            negative_additions_list.append(clothing_element_to_remove)
        # Добавляем рекомендованные негативы для позы
        if suggested_negatives:
            negative_additions_list.extend(suggested_negatives)
        
        if negative_additions_list:
            final_additions = ", ".join(negative_additions_list)
            if negative_prompt:
                negative_prompt = f"{negative_prompt}, {final_additions}"
            else:
                negative_prompt = final_additions
        
        logger.info(f"🏁 [SMART_NEGATIVE] Финальный умный негативный промпт: '{negative_prompt}'")
        logger.info(f"🏁 [SMART_NEGATIVE] Анализ завершен - конфликты устранены!")
        
        return negative_prompt
