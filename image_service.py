""" 
Сервис для генерации изображений через API провайдеры
""" 
import logging 
from typing import Dict, Optional, Callable 

from config import (
    IMAGE_GENERATION_API, MODELSLAB_API_URL, MODELSLAB_API_KEY, 
    WAVESPEED_API_URL, WAVESPEED_API_KEY,
    HUGGINGFACE_API_KEY, HUGGINGFACE_MODEL_ID, HUGGINGFACE_PROVIDER, HUGGINGFACE_SPACE_URL,
    REPLICATE_API_TOKEN, REPLICATE_DEFAULT_MODEL,
    ENABLE_AI_IMAGE_GENERATION
)
from prompt_producer import refine_image_prompt, get_scene_prompt_by_id
from image_service_modules.prompt_processor import PromptProcessor
from image_service_modules.modelslab_api import ModelsLabAPI  
from image_service_modules.wavespeed_api import WavespeedAPI

# Импорт HuggingFace с обработкой ошибки
try:
    from image_service_modules.huggingface_api import HuggingFaceAPI
    HUGGINGFACE_AVAILABLE = True
except ImportError as e:
    HuggingFaceAPI = None
    HUGGINGFACE_AVAILABLE = False
    logger.warning(f"Hugging Face API недоступен: {e}")

# Импорт HuggingFace Spaces с обработкой ошибки
try:
    from image_service_modules.huggingface_spaces_api import HuggingFaceSpacesAPI
    HUGGINGFACE_SPACES_AVAILABLE = True
except ImportError as e:
    HuggingFaceSpacesAPI = None
    HUGGINGFACE_SPACES_AVAILABLE = False
    logger.warning(f"Hugging Face Spaces API недоступен: {e}")

# Импорт Replicate API
try:
    from image_service_modules.replicate_api import ReplicateAPI
    REPLICATE_AVAILABLE = True
except ImportError as e:
    ReplicateAPI = None
    REPLICATE_AVAILABLE = False
    logger.warning(f"Replicate API недоступен: {e}")

logger = logging.getLogger(__name__)


class AIImageService: 
    """Сервис-оркестратор для генерации изображений через различные API провайдеры.""" 

    def __init__(self): 
        self.api_type = IMAGE_GENERATION_API.lower() 
        if self.api_type not in ['modelslab', 'wavespeed', 'huggingface', 'huggingface_spaces', 'replicate']: 
            raise ValueError(f"Unsupported IMAGE_GENERATION_API: {self.api_type}")
        
        # Инициализируем обработчик промптов
        self.prompt_processor = PromptProcessor()
        
        # Инициализируем API провайдер
        if self.api_type == 'modelslab': 
            if not all([MODELSLAB_API_URL, MODELSLAB_API_KEY]): 
                raise ValueError("ModelsLab API URL или Key не настроены") 
            self.api_provider = ModelsLabAPI(MODELSLAB_API_URL, MODELSLAB_API_KEY)
        elif self.api_type == 'wavespeed':
            if not all([WAVESPEED_API_URL, WAVESPEED_API_KEY]):
                raise ValueError("Wavespeed API URL или Key не настроены")
            self.api_provider = WavespeedAPI(WAVESPEED_API_URL, WAVESPEED_API_KEY)
        elif self.api_type == 'huggingface':
            if not HUGGINGFACE_AVAILABLE:
                raise ValueError("Hugging Face API недоступен. Установите: pip install huggingface_hub")
            if not HUGGINGFACE_API_KEY:
                raise ValueError("Hugging Face API Key не настроен")
            self.api_provider = HuggingFaceAPI(
                api_key=HUGGINGFACE_API_KEY,
                model_id=HUGGINGFACE_MODEL_ID,
                provider=HUGGINGFACE_PROVIDER
            )
        elif self.api_type == 'huggingface_spaces':
            if not HUGGINGFACE_SPACES_AVAILABLE:
                raise ValueError("Hugging Face Spaces API недоступен. Установите: pip install gradio-client")
            if not HUGGINGFACE_SPACE_URL:
                raise ValueError("Hugging Face Space URL не настроен")
            self.api_provider = HuggingFaceSpacesAPI(
                space_url=HUGGINGFACE_SPACE_URL,
                api_key=HUGGINGFACE_API_KEY  # Опционально для приватных Spaces
            )
        elif self.api_type == 'replicate':
            if not REPLICATE_AVAILABLE:
                raise ValueError("Replicate API недоступен")
            if not REPLICATE_API_TOKEN:
                raise ValueError("Replicate API Token не настроен")
            self.api_provider = ReplicateAPI(
                api_token=REPLICATE_API_TOKEN,
                default_model=REPLICATE_DEFAULT_MODEL
            )

    def _resolve_style_prompt(self, base_char_template: Dict, style_override: Optional[str]) -> str:
        style_prompt = base_char_template.get("style", "")
        if not style_override:
            return style_prompt

        style_variants = base_char_template.get("style_variants")
        if isinstance(style_variants, dict):
            override_key = style_override.strip().lower()
            for variant_key, variant_prompt in style_variants.items():
                if variant_key.lower() == override_key:
                    return variant_prompt

        if style_prompt:
            return f"{style_override}, {style_prompt}"

        return style_override

    def _normalize_style_override_key(
        self,
        base_char_template: Dict,
        style_override: Optional[str]
    ) -> Optional[str]:
        if not style_override:
            return None
        override_key = style_override.strip().lower()
        style_aliases = base_char_template.get("style_aliases")
        if isinstance(style_aliases, dict):
            alias_target = style_aliases.get(override_key)
            if isinstance(alias_target, str) and alias_target.strip():
                return alias_target.strip().lower()
        style_variants = base_char_template.get("style_variants")
        if isinstance(style_variants, dict):
            for variant_key, variant_prompt in style_variants.items():
                if variant_key.lower() == override_key:
                    return variant_key.lower()
                if isinstance(variant_prompt, str) and variant_prompt.strip().lower() == override_key:
                    return variant_key.lower()
        return override_key


    async def generate_image_from_text_prompt(
        self,
        character: Dict,
        text_prompt: str,
        lewdness_level: int = 0,
        progress_callback: Optional[Callable] = None,
        bot_data: Optional[Dict] = None,
        custom_seed: Optional[int] = None,
        scene_id: Optional[str] = None,
        is_scene_initialization: bool = False,
        is_custom_prompt: bool = False,
        style_override: Optional[str] = None
    ) -> Optional[str]:
        """Генерирует изображение по прямому текстовому промпту и возвращает URL на него."""
        if not ENABLE_AI_IMAGE_GENERATION or not character.get("ai_image_generation_settings", {}).get("enabled", False):
            logger.info("Генерация AI изображений отключена.")
            return None

        # Получаем настройки изображений
        ai_settings = character["ai_image_generation_settings"]
        
        # Поддержка новой структуры model_configs
        if "model_configs" in ai_settings:
            active_model = ai_settings.get("active_model", "flux")
            settings = ai_settings.get("model_configs", {}).get(active_model, {})
            logger.info(f"🔧 [MODEL_CONFIG] Используется модель: {active_model}")
        else:
            # Обратная совместимость со старой структурой
            settings = ai_settings
            logger.info(f"🔧 [MODEL_CONFIG] Используется старая структура настроек")
        
        base_char_template = character.get("image_prompt_template", {})
        style_override_key = self._normalize_style_override_key(base_char_template, style_override)
        if style_override_key:
            style_settings_variants = base_char_template.get("style_settings_variants")
            if isinstance(style_settings_variants, dict):
                for variant_key, variant_value in style_settings_variants.items():
                    if variant_key.lower() == style_override_key and isinstance(variant_value, dict):
                        settings = settings.copy()
                        settings.update(variant_value)
                        logger.info(
                            f"🧩 [STYLE_VARIANT] Applied settings override for '{style_override_key}'"
                        )
                        break

            style_models = base_char_template.get("style_models")
            if isinstance(style_models, dict):
                base_width = settings.get("width")
                base_height = settings.get("height")
                for variant_key, variant_model in style_models.items():
                    if variant_key.lower() == style_override_key:
                        settings = settings.copy()
                        settings["model"] = variant_model
                        if base_width is not None:
                            settings["width"] = base_width
                        if base_height is not None:
                            settings["height"] = base_height
                        logger.info(f"🖼️ [STYLE_MODEL] Override model for '{style_override_key}': {variant_model}")
                        break
        
        # Получаем seed из настроек
        seed = settings.get("seed")
        if seed:
            seed = int(seed)
        else:
            seed = None
        
        logger.info(f"🎨 [IMAGE_GEN] === НАЧАЛО ГЕНЕРАЦИИ ИЗОБРАЖЕНИЯ ===")
        logger.info(f"👤 [IMAGE_GEN] Персонаж: {character.get('name', 'Unknown')}")
        logger.info(f"📝 [IMAGE_GEN] Пользовательский промпт: '{text_prompt}'")
        if scene_id:
            logger.info(f"🎭 [IMAGE_GEN] Сцена: {scene_id}")
        
        # Получаем user_id и character_id для системы одежды
        user_id = None
        character_id = character.get('id')
        
        # Пытаемся извлечь user_id из различных источников в bot_data
        if bot_data:
            logger.info(f"👕 [CLOTHING_DEBUG] bot_data полностью: {bot_data}")
            logger.info(f"👕 [CLOTHING_DEBUG] bot_data ключи: {list(bot_data.keys())}")
            
            # Пробуем разные варианты извлечения user_id
            chat_id = bot_data.get('chat_id')
            user_id_direct = bot_data.get('user_id')
            from_user_id = bot_data.get('from_user', {}).get('id')
            message_from_id = bot_data.get('message', {}).get('from', {}).get('id')
            
            logger.info(f"👕 [CLOTHING_DEBUG] chat_id: {chat_id}")
            logger.info(f"👕 [CLOTHING_DEBUG] user_id: {user_id_direct}")
            logger.info(f"👕 [CLOTHING_DEBUG] from_user.id: {from_user_id}")
            logger.info(f"👕 [CLOTHING_DEBUG] message.from.id: {message_from_id}")
            
            user_id = chat_id or user_id_direct or from_user_id or message_from_id
            
            logger.info(f"👕 [CLOTHING] Финальный извлеченный user_id: {user_id}")
        else:
            logger.info(f"👕 [CLOTHING_DEBUG] bot_data отсутствует или пуст")
        
        # Подготавливаем bot_data для передачи в обработчики
        enhanced_bot_data = bot_data.copy() if bot_data else {}
        enhanced_bot_data['user_id'] = user_id
        enhanced_bot_data['character_id'] = character_id
        
        # Сначала обрабатываем промпт и позы
        logger.info(f"📝 [IMAGE_GEN] Пользовательский промпт (до обработки): '{text_prompt}'")
        
        prompt_refinement = await refine_image_prompt(
            text_prompt,
            scene_id=scene_id,
            user_id=user_id,
            character_id=character_id,
            time_of_day="day",
            is_scene_initialization=is_scene_initialization,
            is_custom_prompt=is_custom_prompt
        )
        
        # Теперь обрабатываем персонажа с учетом информации о позах
        pose_prompt = prompt_refinement.get("pose_prompt", "")
        detailed_pose_prompt = prompt_refinement.get("detailed_pose_prompt")
        
        base_character_prompt, has_nudity_request, clothing_element_to_remove = (
            self.prompt_processor.process_character_prompt(
                character,
                text_prompt,
                enhanced_bot_data,
                pose_prompt=pose_prompt,
                detailed_pose_prompt=detailed_pose_prompt,
                lewdness_level=lewdness_level,
                is_custom_prompt=is_custom_prompt,
                style_override=style_override
            )
        )
        
        logger.info(f"🎭 [IMAGE_GEN] Базовый промпт персонажа: '{base_character_prompt}'")
        
        logger.info(f"⚙️ [IMAGE_GEN] === РЕЗУЛЬТАТ ОБРАБОТКИ ПРОМПТА ===")
        logger.info(f"📋 [IMAGE_GEN] Обработанный промпт: '{prompt_refinement.get('refined_text_prompt', 'N/A')}'")
        logger.info(f"🎯 [IMAGE_GEN] Имя позы: '{prompt_refinement.get('pose_name', 'N/A')}'")
        logger.info(f"📐 [IMAGE_GEN] Промпт позы: '{prompt_refinement.get('pose_prompt', 'N/A')}'")
        logger.info(f"📸 [IMAGE_GEN] Детальный промпт позы: '{prompt_refinement.get('detailed_pose_prompt', 'N/A')}'")
        logger.info(f"🎭 [IMAGE_GEN] Описание персонажа будет добавлено при сборке финального промпта")
        
        # Определяем seed (приоритет: custom_seed > извлеченный > pose_seed > настройки)
        extracted_seed = prompt_refinement.get("custom_seed")
        pose_seed = prompt_refinement.get("pose_seed")
        
        if custom_seed is not None:
            seed = custom_seed
            logger.info(f"🎲 [SEED] Используется пользовательский seed (параметр): {seed}")
        elif extracted_seed is not None:
            seed = extracted_seed
            logger.info(f"🎲 [SEED] Используется пользовательский seed (из промпта): {seed}")
        elif pose_seed is not None:
            seed = int(pose_seed)
            logger.info(f"🎲 [SEED] Используется seed позы из библиотеки: {seed}")
        elif seed is not None:
            logger.info(f"🎲 [SEED] Используется seed из настроек персонажа: {seed}")
        else:
            logger.info(f"🎲 [SEED] Seed не задан, будет случайный")
        
        # Строим финальный промпт
        refined_prompt = prompt_refinement.get("refined_text_prompt", text_prompt)
        style_prompt = self._resolve_style_prompt(base_char_template, style_override)
        pose_prompt = prompt_refinement.get("pose_prompt", "")
        detailed_pose_prompt = prompt_refinement.get("detailed_pose_prompt")
        replace_character = prompt_refinement.get("replace_character", False)
        
        # Получаем scene_prompt отдельно
        scene_prompt = None
        if scene_id:
            scene_prompt = get_scene_prompt_by_id(scene_id)
            logger.info(f"🎬 [SCENE_PROMPT] Извлечен scene_prompt: '{scene_prompt}'")
        # ИСПРАВЛЕНИЕ ДУБЛИРОВАНИЯ: detailed_pose_prompt может содержать scene_prompt, но мы всё равно передаём его
        # чтобы гарантировать, что сцена попадёт в финальный промпт
        scene_to_pass = scene_prompt
        scene_to_pass = None if detailed_pose_prompt else scene_prompt
        scene_first = False
        if style_override_key:
            scene_prompt_priority = base_char_template.get("scene_prompt_priority")
            if isinstance(scene_prompt_priority, dict):
                for variant_key, variant_value in scene_prompt_priority.items():
                    if variant_key.lower() == style_override_key and bool(variant_value):
                        scene_first = True
                        break

        if detailed_pose_prompt and scene_prompt:
            logger.info(f"🎬 [DEDUPLICATION] scene_prompt НЕ передается отдельно - уже в detailed_pose_prompt")
        
        final_prompt = await self.prompt_processor.build_final_prompt(
            base_character_prompt=base_character_prompt,
            refined_prompt=refined_prompt,
            style_prompt=style_prompt,
            pose_prompt=pose_prompt,
            detailed_pose_prompt=detailed_pose_prompt,
            scene_prompt=scene_to_pass,
            replace_character=replace_character,
            has_nudity_request=has_nudity_request,
            lewdness_level=lewdness_level,
            text_prompt=text_prompt,
            is_custom_prompt=is_custom_prompt,
            scene_first=scene_first
        )
        
        # Строим негативный промпт
        base_negative_prompt = settings.get("negative_prompt", "")
        if style_override_key:
            negative_prompt_variants = base_char_template.get("negative_prompt_variants")
            if isinstance(negative_prompt_variants, dict):
                for variant_key, variant_value in negative_prompt_variants.items():
                    if variant_key.lower() == style_override_key and isinstance(variant_value, str):
                        base_negative_prompt = ", ".join(
                            part for part in [base_negative_prompt, variant_value] if part
                        )
                        logger.info(
                            f"🧩 [STYLE_VARIANT] Applied negative_prompt override for '{style_override_key}'"
                        )
                        break
        negative_prompt_additions = prompt_refinement.get("negative_prompt_additions", "")
        pose_negative_prompt = prompt_refinement.get("pose_negative_prompt", "")
        
        # УМНЫЙ АНАЛИЗ ПОЗЫ - передаем все данные для анализа
        negative_prompt = await self.prompt_processor.build_negative_prompt(
            base_negative_prompt=base_negative_prompt,
            negative_prompt_additions=negative_prompt_additions,
            clothing_element_to_remove=clothing_element_to_remove,
            api_type=self.api_type,
            pose_negative_prompt=pose_negative_prompt,
            refined_prompt=refined_prompt,
            text_prompt=text_prompt,
            pose_prompt=pose_prompt,
            detailed_pose_prompt=detailed_pose_prompt,
            scene_context=scene_prompt or "",
            is_custom_prompt=is_custom_prompt
        )
        
        logger.info(f"🎨 [IMAGE_GEN] Финальный промпт: {final_prompt}")
        logger.info(f"❌ [IMAGE_GEN] Негативный промпт: {negative_prompt}")
        
        # Сохраняем final_prompt для возврата
        self._last_final_prompt = final_prompt
        
        # Получаем размеры из глобальных поз если есть
        pose_width = prompt_refinement.get("pose_width")
        pose_height = prompt_refinement.get("pose_height")
        
        logger.info(f"🔍 [IMAGE_SERVICE DEBUG] prompt_refinement размеры: pose_width={pose_width}, pose_height={pose_height}")
        logger.info(f"🔍 [IMAGE_SERVICE DEBUG] settings размеры: width={settings.get('width')}, height={settings.get('height')}")

        if style_override_key:
            style_models = base_char_template.get("style_models")
            if isinstance(style_models, dict):
                for variant_key in style_models.keys():
                    if variant_key.lower() == style_override_key:
                        pose_width = None
                        pose_height = None
                        logger.info(f"🖼️ [STYLE_MODEL] Ignoring pose size for '{style_override_key}', using character settings")
                        break
        
        # ДЕТАЛЬНОЕ ЛОГИРОВАНИЕ ПАРАМЕТРОВ ПЕРЕД ОТПРАВКОЙ В API
        logger.info(f"📋 [IMAGE_SERVICE] === ПЕРЕДАЧА ПАРАМЕТРОВ В {self.api_type.upper()} API ===")
        logger.info(f"📋 [IMAGE_SERVICE] settings полностью: {settings}")
        logger.info(f"📋 [IMAGE_SERVICE] width из settings: {settings.get('width', 'НЕ ЗАДАН')}")
        logger.info(f"📋 [IMAGE_SERVICE] height из settings: {settings.get('height', 'НЕ ЗАДАН')}")
        logger.info(f"📋 [IMAGE_SERVICE] guidance_scale из settings: {settings.get('guidance_scale', 'НЕ ЗАДАН')}")
        logger.info(f"📋 [IMAGE_SERVICE] num_inference_steps из settings: {settings.get('num_inference_steps', 'НЕ ЗАДАН')}")
        logger.info(f"📋 [IMAGE_SERVICE] randomize_seed из settings: {settings.get('randomize_seed', 'НЕ ЗАДАН')}")
        logger.info(f"📋 [IMAGE_SERVICE] === КОНЕЦ ЛОГИРОВАНИЯ ПАРАМЕТРОВ ===")
        
        # Используем API провайдер для генерации
        image_url = await self.api_provider.generate_image(
            prompt=final_prompt,
            negative_prompt=negative_prompt,
            settings=settings,
            seed=seed,
            progress_callback=progress_callback,
            lewdness_level=lewdness_level,
            pose_width=pose_width,
            pose_height=pose_height
        )
            
        if image_url:
            logger.info(f"✅ [IMAGE_GEN] Изображение успешно сгенерировано: {image_url}")
            # Возвращаем кортеж (image_url, final_prompt)
            return (image_url, final_prompt)
        else:
            logger.error(f"❌ [IMAGE_GEN] Не удалось сгенерировать изображение")
            return (None, final_prompt)
