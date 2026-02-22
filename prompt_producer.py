import re
import json
import logging
import os

logger = logging.getLogger(__name__)

from data_loader import load_scenes
from image_service_modules.ai_visual_analyzer import ai_visual_analyzer

SCENES = load_scenes()

def get_scene_prompt_by_id(scene_id: str) -> str:
    """
    Получает scene_prompt из scenes.json по scene_id.
    Возвращает пустую строку если сцена не найдена или нет scene_prompt.
    """
    logger.info(f"🎬 [SCENE_PROMPT_DEBUG] Запрос scene_prompt для scene_id: '{scene_id}'")
    logger.info(f"🎬 [SCENE_PROMPT_DEBUG] SCENES загружено: {len(SCENES) if SCENES else 0} сцен")
    
    if not scene_id:
        logger.info(f"🎬 [SCENE_PROMPT] scene_id пустой")
        return ""
        
    if not SCENES:
        logger.error(f"🎬 [SCENE_PROMPT] SCENES пустой или не загружен!")
        return ""
    
    # Показываем все доступные scene_id для дебага
    available_ids = [scene.get("id") for scene in SCENES]
    logger.info(f"🎬 [SCENE_PROMPT_DEBUG] Доступные scene_id: {available_ids}")
    
    # Ищем сцену по ID
    for scene in SCENES:
        if scene.get("id") == scene_id:
            scene_prompt = (scene.get("scene_prompt") or "").strip()
            scene_name = scene.get("name", "Без названия")
            logger.info(f"🎬 [SCENE_PROMPT] Найдена сцена '{scene_id}': {scene_name}")
            
            if scene_prompt:
                logger.info(f"🎬 [SCENE_PROMPT] Найден scene_prompt для сцены '{scene_id}': {scene_prompt}")
                print(f"🎬 Промпт сцены: {scene_name} - {scene_prompt}")
                return scene_prompt
            else:
                fallback_prompt = f"{scene_name} observation tower atmosphere"
                logger.warning(f"🎬 [SCENE_PROMPT] Сцена '{scene_id}' найдена, но scene_prompt отсутствует — возвращаем заглушку")
                print(f"🎬 Промпт сцены: {scene_name} - {fallback_prompt}")
                return fallback_prompt
    
    logger.warning(f"🎬 [SCENE_PROMPT] Сцена с ID '{scene_id}' не найдена в scenes.json")
    return ""


def get_scene_negative_prompt_by_id(scene_id: str) -> str:
    """
    Получает negative_prompt из scenes.json по scene_id.
    Возвращает пустую строку если сцена не найдена или нет negative_prompt.
    """
    logger.info(f"🚫 [SCENE_NEGATIVE_DEBUG] Запрос negative_prompt для scene_id: '{scene_id}'")
    
    if not scene_id:
        logger.info(f"🚫 [SCENE_NEGATIVE] scene_id пустой")
        return ""
        
    if not SCENES:
        logger.error(f"🚫 [SCENE_NEGATIVE] SCENES пустой или не загружен!")
        return ""
    
    # Ищем сцену по ID
    for scene in SCENES:
        if scene.get("id") == scene_id:
            negative_prompt = scene.get("negative_prompt", "")
            scene_name = scene.get("name", "Без названия")
            logger.info(f"🚫 [SCENE_NEGATIVE] Найдена сцена '{scene_id}': {scene_name}")
            
            if negative_prompt:
                logger.info(f"🚫 [SCENE_NEGATIVE] Найден negative_prompt для сцены '{scene_id}': {negative_prompt}")
                print(f"🚫 Negative промпт сцены: {scene_name} - {negative_prompt}")
                return negative_prompt
            else:
                logger.info(f"🚫 [SCENE_NEGATIVE] Сцена '{scene_id}' найдена, но negative_prompt отсутствует")
                return ""
    
    logger.warning(f"🚫 [SCENE_NEGATIVE] Сцена с ID '{scene_id}' не найдена в scenes.json")
    return ""


async def refine_image_prompt(prompt: str, scene_id: str = None, user_id: int = None, character_id: str = None, time_of_day: str = "day", is_scene_initialization: bool = False, is_custom_prompt: bool = False) -> dict:
    """
    Упрощенная версия обработки промпта ИИ.
    Использует только визуальный анализатор для умного анализа текста ИИ.
    Возвращает словарь с данными для генерации.
    """
    logger.info(f"🧠 [AI_PROMPT_ANALYZER] Анализирую сообщение ИИ: '{prompt}'")
    logger.info(f"🧠 [AI_PROMPT_ANALYZER] Параметры: scene_id={scene_id}, user_id={user_id}, character_id={character_id}, is_custom_prompt={is_custom_prompt}")

    # ОТКЛЮЧАЕМ AI АНАЛИЗАТОР ДЛЯ КАСТОМНЫХ ПРОМПТОВ
    if is_custom_prompt:
        logger.info(f"🧠 [AI_PROMPT_ANALYZER] AI анализатор отключен для кастомного промпта")
        print(f"🧠 AI анализатор отключен для кастомного промпта")

        # Проверяем пользовательский seed в промпте (формат: seed:1234567890)
        custom_seed = None
        seed_pattern = r'\bseed:(\d+)\b'
        seed_match = re.search(seed_pattern, prompt.lower())
        if seed_match:
            custom_seed = int(seed_match.group(1))
            logger.info(f"🎲 [SEED] Найден пользовательский seed: {custom_seed}")
            print(f"🎲 Используется seed: {custom_seed}")

        # Возвращаем базовый результат без AI анализа
        result = {
            "pose_name": "custom_prompt",
            "pose_prompt": "",
            "detailed_pose_prompt": "",
            "pose_seed": None,
            "pose_width": None,
            "pose_height": None,
            "replace_character": False,
            "custom_seed": custom_seed,
            "refined_text_prompt": prompt,
            "negative_prompt_additions": "",
            "controlnet_model": None,
            "controlnet_type": None,
            "negative_prompt_remove": []
        }

        # Умное добавление промпта сцены - только уникальные токены
        if scene_id:
            scene_prompt = get_scene_prompt_by_id(scene_id)
            if scene_prompt:
                # Разбиваем на токены и проверяем что уже есть в промпте
                scene_tokens = set(scene_prompt.lower().replace(',', '').split())
                user_tokens = set(prompt.lower().replace(',', '').split())
                
                # Находим уникальные токены сцены которых нет у пользователя
                unique_scene_tokens = scene_tokens - user_tokens
                
                if unique_scene_tokens:
                    # Восстанавливаем оригинальные токены из scene_prompt
                    scene_words = scene_prompt.replace(',', '').split()
                    unique_words = [w for w in scene_words if w.lower() in unique_scene_tokens]
                    unique_scene_part = ', '.join(unique_words)
                    
                    result["refined_text_prompt"] = f"{unique_scene_part}, {prompt}"
                    logger.info(f"🎬 [SCENE_PROMPT] Добавлены уникальные токены сцены: {unique_scene_part}")
                    print(f"🎬 Добавлены уникальные токены сцены (без дублей)")
                else:
                    # Все токены сцены уже есть в промпте пользователя
                    logger.info(f"🎬 [SCENE_PROMPT] Все токены сцены уже в промпте, дубликаты не добавлены")
                    print(f"🎬 Токены сцены уже присутствуют в промпте")
        
        # Добавляем негативный промпт сцены
        if scene_id:
            scene_negative_prompt = get_scene_negative_prompt_by_id(scene_id)
            if scene_negative_prompt:
                result["negative_prompt_additions"] = scene_negative_prompt
                logger.info(f"🚫 [SCENE_NEGATIVE] Добавлен negative_prompt сцены: {scene_negative_prompt}")

        # ДЛЯ КАСТОМНЫХ ПРОМПТОВ НЕ ДОБАВЛЯЕМ UNDERWEAR
        # Интегрируем систему одежды БЕЗ underwear для кастомных промптов
        result = await _integrate_clothing_system(result, user_id, character_id, time_of_day, result["refined_text_prompt"], is_custom_prompt=True)

        logger.info(f"🏁 [AI_ANALYSIS] Финальный результат для кастомного промпта: '{result['refined_text_prompt'][:100]}...'")
        return result

    print(f"🧠 AI анализирует сообщение: '{prompt[:50]}...'")

    # Получаем контекст сцены для анализа
    scene_context = get_scene_prompt_by_id(scene_id) if scene_id else ""

    # НОВЫЙ AI-АНАЛИЗАТОР: анализируем текст без хардкодных словарей
    character_context = f"character_id: {character_id}" if character_id else ""
    visual_analysis = await ai_visual_analyzer.analyze_text_for_visuals(
        text=prompt,
        scene_context=scene_context,
        character_context=character_context
    )
    
    # Проверяем пользовательский seed в промпте (формат: seed:1234567890)
    custom_seed = None
    seed_pattern = r'\bseed:(\d+)\b'
    seed_match = re.search(seed_pattern, prompt.lower())
    if seed_match:
        custom_seed = int(seed_match.group(1))
        logger.info(f"🎲 [SEED] Найден пользовательский seed: {custom_seed}")
        print(f"🎲 Используется seed: {custom_seed}")
    
    # Логируем результат AI анализа
    logger.info(f"🤖 [NEW_AI_ANALYZER] Visual Prompt: '{visual_analysis.visual_prompt}'")
    logger.info(f"🤖 [NEW_AI_ANALYZER] Intimate Content: {visual_analysis.contains_intimate_content}")
    logger.info(f"🤖 [NEW_AI_ANALYZER] Confidence: {visual_analysis.confidence_score:.2f}")
    
    # Базовая структура результата
    # pose_prompt будет пустым если AI анализатор создаст качественный detailed_pose_prompt
    result = {
        "pose_name": "ai_analyzed",
        "pose_prompt": "",  # Изначально пустой, заполним только если AI анализ провалится
        "detailed_pose_prompt": "",
        "pose_seed": None,
        "pose_width": None,
        "pose_height": None,
        "replace_character": False,
        "custom_seed": custom_seed,
        "refined_text_prompt": "",  # Изначально пустой, заполним позже
        "negative_prompt_additions": "",
        "controlnet_model": None,
        "controlnet_type": None,
        "negative_prompt_remove": []
    }
    
    # Проверяем качество результата нового AI анализатора
    if (visual_analysis.confidence_score > 0.3 and 
        visual_analysis.visual_prompt and 
        len(visual_analysis.visual_prompt.strip()) > 5):
        
        # AI дал качественный анализ - используем его результат
        if scene_context and scene_context not in visual_analysis.visual_prompt:
            # Улучшаем промпт контекстом сцены
            enhanced_prompt = ai_visual_analyzer.enhance_prompt_with_context(
                base_prompt=visual_analysis.visual_prompt,
                scene_context=scene_context
            )
        else:
            enhanced_prompt = visual_analysis.visual_prompt
        
        result["detailed_pose_prompt"] = enhanced_prompt
        # ИСПРАВЛЕНИЕ: refined_text_prompt должен быть пустым если есть detailed_pose_prompt
        result["refined_text_prompt"] = ""
        # pose_prompt остается пустым - вся информация в detailed_pose_prompt
        
        logger.info(f"✅ [NEW_AI_ANALYSIS] Качественный AI анализ: '{enhanced_prompt}'")
        logger.info(f"✅ [DEDUPLICATION] pose_prompt и refined_prompt пустые, вся информация в detailed_pose_prompt")
        print(f"🎨 AI сгенерировал промпт: '{enhanced_prompt[:50]}...'")
        
    else:
        # AI дал низкое качество - используем исходный промпт в pose_prompt
        result["pose_prompt"] = prompt
        logger.info(f"📝 [NEW_AI_ANALYSIS] Низкое качество анализа (confidence: {visual_analysis.confidence_score:.2f})")
        logger.info(f"📝 [FALLBACK] Используется исходный промпт в pose_prompt: '{prompt[:50]}...'")
        print(f"📝 AI анализ низкого качества, используем исходный промпт")
        
        # Используем только контекст сцены если есть
        if scene_context:
            result["refined_text_prompt"] = scene_context
            logger.info(f"📝 [NEW_AI_ANALYSIS] Добавлен контекст сцены: '{scene_context}'")
            print(f"📝 Добавлен контекст сцены: '{scene_context}'")
        else:
            result["refined_text_prompt"] = ""
            logger.info(f"📝 [NEW_AI_ANALYSIS] refined_prompt пустой")
    
    # Добавляем негативный промпт сцены
    if scene_id:
        scene_negative_prompt = get_scene_negative_prompt_by_id(scene_id)
        if scene_negative_prompt:
            result["negative_prompt_additions"] = scene_negative_prompt
            logger.info(f"🚫 [SCENE_NEGATIVE] Добавлен negative_prompt сцены: {scene_negative_prompt}")
    
    # НОВАЯ ЛОГИКА БЕЗ ХАРДКОДА: обрабатываем интимный контент через AI анализ
    if visual_analysis.contains_intimate_content:
        logger.info(f"🔞 [AI_INTIMATE_ANALYSIS] Обнаружен интимный контент через AI")
        
        # Если AI определил интимный контент, улучшаем описание
        refined_text = result["refined_text_prompt"]
        
        # Простая очистка дублирования без хардкодных списков
        # AI сам определит что нужно улучшить в промпте
        if "nude" in refined_text.lower() and "fully nude" not in refined_text.lower():
            refined_text = re.sub(r"\bnude\b", "fully nude", refined_text, flags=re.IGNORECASE)
        
        result["refined_text_prompt"] = refined_text.strip()
        logger.info(f"🔞 [AI_INTIMATE_ANALYSIS] Улучшен интимный промпт через AI")
    
    # Интегрируем систему одежды
    result = await _integrate_clothing_system(result, user_id, character_id, time_of_day, result["refined_text_prompt"], is_custom_prompt=False)
    
    logger.info(f"🏁 [AI_ANALYSIS] Финальный результат: '{result['refined_text_prompt'][:100]}...'")
    return result


async def _integrate_clothing_system(result: dict, user_id: int, character_id: str, time_of_day: str, refined_prompt: str, is_custom_prompt: bool = False) -> dict:
    """
    БЕЗ ХАРДКОДА: интеграция системы одежды через AI-анализ
    """
    logger.info(f"👕 [CLOTHING_SYSTEM] Интеграция системы одежды: user_id={user_id}, character_id={character_id}, is_custom_prompt={is_custom_prompt}")
    
    # ДЛЯ КАСТОМНЫХ ПРОМПТОВ НЕ ДОБАВЛЯЕМ UNDERWEAR
    if is_custom_prompt:
        logger.info(f"✏️ [CUSTOM_PROMPT] Кастомный промпт - НЕ добавляем underwear")
        # Показываем только информацию об активном наряде, но не добавляем к промпту
        if user_id and character_id:
            try:
                from clothing_system.clothing_prompt_service import clothing_prompt_service
                
                current_clothing_info = await clothing_prompt_service.get_current_clothing_info(
                    user_id, character_id, time_of_day
                )
                
                if current_clothing_info:
                    outfit_name = current_clothing_info.get('name', 'Неизвестный наряд')
                    outfit_description = current_clothing_info.get('description', 'Без описания')
                    print(f"👗 [АКТИВНЫЙ НАРЯД] {outfit_name}: {outfit_description}")
                    logger.info(f"👗 [АКТИВНЫЙ НАРЯД] {outfit_name}: {outfit_description}")
                else:
                    print(f"👕 [НАРЯД] Используется дефолтная одежда персонажа")
                    logger.info(f"👕 [НАРЯД] Используется дефолтная одежда персонажа")
                    
            except Exception as e:
                logger.error(f"❌ [CLOTHING_SYSTEM] Ошибка получения информации об одежде: {e}")
        
        return result
    
    # НОВАЯ ЛОГИКА: используем AI-анализ вместо хардкодных списков
    # Быстрый AI анализ для определения наготы и белья
    clothing_analysis_prompt = f"""
Быстро проанализируй этот визуальный промпт и ответь ТОЛЬКО цифрами:

ПРОМПТ: "{refined_prompt}"

ВОПРОСЫ:
1. Есть ли упоминание наготы? (1=да, 0=нет)
2. Нужно ли белье для этой сцены? (1=да, 0=нет) 

ФОРМАТ: цифра1,цифра2
ПРИМЕР: 1,0
"""
    
    try:
        # Получаем быстрый AI анализ
        from ai_service import AIService
        ai_service = AIService()
        
        ai_result = await ai_service._make_api_request(
            [{"role": "user", "content": clothing_analysis_prompt}], 
            temperature=0.1
        )
        
        # Парсим результат (формат: "1,0" или "0,1")
        if ai_result and ',' in ai_result:
            parts = ai_result.strip().split(',')
            has_nudity = parts[0].strip() == '1'
            needs_underwear = parts[1].strip() == '1' if len(parts) > 1 else False
            
            logger.info(f"🤖 [AI_CLOTHING_ANALYSIS] Нагота: {has_nudity}, Белье: {needs_underwear}")
        else:
            # Фолбэк на простую проверку
            has_nudity = "nude" in refined_prompt.lower()
            needs_underwear = "underwear" in refined_prompt.lower()
            logger.warning(f"⚠️ [AI_CLOTHING_ANALYSIS] Фолбэк анализ: Нагота: {has_nudity}, Белье: {needs_underwear}")
            
    except Exception as e:
        logger.error(f"❌ [AI_CLOTHING_ANALYSIS] Ошибка: {e}")
        # Фолбэк на простую проверку
        has_nudity = "nude" in refined_prompt.lower() 
        needs_underwear = "underwear" in refined_prompt.lower()
    
    if has_nudity:
        logger.info(f"🔞 [CLOTHING_SYSTEM] AI обнаружил наготу, пропускаем добавление одежды")
        return result
    
    should_add_underwear = needs_underwear
    
    if should_add_underwear:
        logger.info(f"🩲 [UNDERWEAR_SYSTEM] Обнаружена потребность в описании белья")
        # Получаем описание белья из персонажа
        try:
            from data_loader import load_characters
            from ai_service_modules.prompt_builder import PromptBuilder
            
            characters = load_characters()
            character = next((char for char in characters if char.get("id") == character_id), None)
            
            if character:
                prompt_builder = PromptBuilder()
                underwear_description = prompt_builder.get_underwear_description(character)
                logger.info(f"🩲 [UNDERWEAR_SYSTEM] Получено описание белья: '{underwear_description}'")
                
                # Добавляем описание белья к промпту
                if result.get("detailed_pose_prompt"):
                    current_pose_prompt = result["detailed_pose_prompt"]
                    result["detailed_pose_prompt"] = f"{current_pose_prompt}, wearing {underwear_description}"
                    logger.info(f"🩲 [UNDERWEAR_SYSTEM] Добавлено белье к промпту позы")
                else:
                    current_prompt = result["refined_text_prompt"]
                    result["refined_text_prompt"] = f"{current_prompt}, wearing {underwear_description}"
                    logger.info(f"🩲 [UNDERWEAR_SYSTEM] Добавлено белье к обычному промпту")
            else:
                logger.warning(f"🩲 [UNDERWEAR_SYSTEM] Персонаж {character_id} не найден")
        except Exception as e:
            logger.error(f"🩲 [UNDERWEAR_SYSTEM] Ошибка добавления белья: {e}")
    
    # Логируем информацию о текущей одежде для консоли (без добавления к промпту)
    if user_id and character_id:
        try:
            from clothing_system.clothing_prompt_service import clothing_prompt_service
            
            # Получаем информацию о текущей одежде для отображения в консоли
            current_clothing_info = await clothing_prompt_service.get_current_clothing_info(
                user_id, character_id, time_of_day
            )
            
            # Показываем в консоли информацию об активном наряде
            if current_clothing_info:
                outfit_name = current_clothing_info.get('name', 'Неизвестный наряд')
                outfit_description = current_clothing_info.get('description', 'Без описания')
                print(f"👗 [АКТИВНЫЙ НАРЯД] {outfit_name}: {outfit_description}")
                logger.info(f"👗 [АКТИВНЫЙ НАРЯД] {outfit_name}: {outfit_description}")
            else:
                print(f"👕 [НАРЯД] Используется дефолтная одежда персонажа")
                logger.info(f"👕 [НАРЯД] Используется дефолтная одежда персонажа")
                
        except Exception as e:
            logger.error(f"❌ [CLOTHING_SYSTEM] Ошибка получения информации об одежде: {e}")
    
    return result
