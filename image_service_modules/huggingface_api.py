"""
API провайдер для Hugging Face Inference Providers API
"""
import asyncio
import logging
import os
import uuid
from typing import Dict, Optional, Callable

from .base_api import BaseImageAPI
from .constants import ImageConstants

logger = logging.getLogger(__name__)

try:
    from huggingface_hub import InferenceClient
    from PIL import Image
except ImportError:
    InferenceClient = None
    Image = None
    logger.warning("huggingface_hub или PIL не установлены. Установите: pip install huggingface_hub Pillow")


class HuggingFaceAPI(BaseImageAPI):
    """API провайдер для Hugging Face Inference Providers API"""
    
    def __init__(self, api_key: str, model_id: str = "black-forest-labs/FLUX.1-dev", provider: str = "together"):
        # Для HF API нам не нужен традиционный api_url
        super().__init__("", api_key)
        self.model_id = model_id
        self.provider = provider
        
        if InferenceClient is None:
            raise ImportError("huggingface_hub требуется для Hugging Face API. Установите: pip install huggingface_hub")
        
        # Инициализируем HF клиент с увеличенным таймаутом для холодного запуска
        self.hf_client = InferenceClient(
            provider=provider,
            api_key=api_key,
            timeout=300  # 5 минут для холодного запуска контейнера
        )
        
        logger.info(f"[HUGGINGFACE] Инициализирован клиент с таймаутом 300 секунд для провайдера: {provider}")
        
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: str,
        settings: Dict,
        seed: Optional[int] = None,
        progress_callback: Optional[Callable] = None,
        lewdness_level: int = 0,
        pose_width: Optional[int] = None,
        pose_height: Optional[int] = None
    ) -> Optional[str]:
        """Генерирует изображение через Hugging Face Inference API"""
        
        # Определяем размеры (приоритет: размеры позы > настройки персонажа)
        width = pose_width if pose_width else settings.get("width", 1024)
        height = pose_height if pose_height else settings.get("height", 1024)
        
        if pose_width:
            logger.info(f"📐 [HUGGINGFACE] Используется ширина из позы: {width}")
        if pose_height:
            logger.info(f"📐 [HUGGINGFACE] Используется высота из позы: {height}")
        
        # Подготавливаем параметры для Hugging Face API
        hf_params = {}
        
        # Добавляем параметры только если они поддерживаются
        if width:
            hf_params["width"] = width
        if height:
            hf_params["height"] = height
        if settings.get("steps") or settings.get("num_inference_steps"):
            hf_params["num_inference_steps"] = int(settings.get("steps", settings.get("num_inference_steps", 20)))
        if settings.get("guidance_scale") or settings.get("guidance"):
            hf_params["guidance_scale"] = float(settings.get("guidance_scale", settings.get("guidance", 7.5)))
        if seed is not None:
            hf_params["seed"] = seed
        if negative_prompt:
            hf_params["negative_prompt"] = negative_prompt
            
        # ПОДРОБНОЕ ЛОГИРОВАНИЕ ПРОМПТОВ ДЛЯ HUGGINGFACE (как в Wavespeed)
        logger.info(f"🚀 [HUGGINGFACE] === ОТПРАВКА ЗАПРОСА В HUGGING FACE ===")
        logger.info(f"🚀 [HUGGINGFACE] Модель: '{self.model_id}'")
        logger.info(f"🚀 [HUGGINGFACE] Провайдер: '{self.provider}'")
        logger.info(f"🚀 [HUGGINGFACE] === ПРОМПТ ДЛЯ ГЕНЕРАЦИИ ===")
        logger.info(f"🚀 [HUGGINGFACE] PROMPT: {prompt}")
        logger.info(f"🚀 [HUGGINGFACE] === НЕГАТИВНЫЙ ПРОМПТ ===")
        logger.info(f"🚀 [HUGGINGFACE] NEGATIVE PROMPT: {negative_prompt}")
        logger.info(f"🚀 [HUGGINGFACE] === ПАРАМЕТРЫ ===")
        logger.info(f"🚀 [HUGGINGFACE] Seed: {seed}")
        if width and height:
            logger.info(f"🚀 [HUGGINGFACE] Размер: {width}x{height}")
        logger.info(f"🚀 [HUGGINGFACE] === ПОЛНЫЕ ПАРАМЕТРЫ ===")
        logger.info(f"🚀 [HUGGINGFACE] {hf_params}")
        logger.info(f"🚀 [HUGGINGFACE] === КОНЕЦ ДАННЫХ ЗАПРОСА ===")
        
        # Дублирование в print для консоли
        print(f"🚀 [HUGGINGFACE] ОТПРАВЛЯЕМ ПРОМПТ: {prompt}")
        print(f"🚀 [HUGGINGFACE] НЕГАТИВНЫЙ ПРОМПТ: {negative_prompt}")
        
        try:
            if progress_callback:
                await progress_callback(10)
            
            # Retry логика для обхода жесткого таймаута Replicate провайдера (60 сек)
            # Увеличиваем для моделей с долгим холодным запуском
            max_retries = 5
            retry_delay = 60  # 60 секунд между попытками (контейнеру нужно больше времени)
            
            for attempt in range(max_retries):
                try:
                    logger.info(f"[HUGGINGFACE] Попытка {attempt + 1}/{max_retries} генерации изображения")
                    
                    # Используем InferenceClient для генерации изображения
                    loop = asyncio.get_event_loop()
                    image = await loop.run_in_executor(
                        None,
                        lambda: self.hf_client.text_to_image(
                            prompt,
                            model=self.model_id,
                            **hf_params
                        )
                    )
                    
                    # Если успешно - выходим из цикла
                    logger.info(f"[HUGGINGFACE] Генерация успешна с попытки {attempt + 1}")
                    break
                    
                except Exception as e:
                    error_msg = str(e).lower()
                    if "timeout" in error_msg or "cold state" in error_msg or "starting up" in error_msg:
                        if attempt < max_retries - 1:
                            logger.warning(f"[HUGGINGFACE] Таймаут/холодный запуск (попытка {attempt + 1}). Ждем {retry_delay}с и повторяем...")
                            if progress_callback:
                                await progress_callback(20 + (attempt * 20))
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            logger.error(f"[HUGGINGFACE] Все {max_retries} попытки исчерпаны")
                            raise
                    else:
                        # Если это не таймаут - не повторяем
                        logger.error(f"[HUGGINGFACE] Ошибка не связана с таймаутом: {e}")
                        raise
            
            if progress_callback:
                await progress_callback(80)
            
            # Сохраняем изображение
            image_path = await self._save_pil_image(image)
            
            if progress_callback:
                await progress_callback(100)
                
            if image_path:
                logger.info(f"Изображение успешно сгенерировано через Hugging Face: {image_path}")
                return image_path
            
            return None
            
        except Exception as e:
            logger.error(f"[IMG_GEN_ERROR] Ошибка в HuggingFaceAPI: {e}", exc_info=True)
            return None
    
    async def _save_pil_image(self, pil_image) -> Optional[str]:
        """Сохраняет PIL изображение и возвращает путь к файлу"""
        try:
            # Создаем уникальное имя файла
            image_id = str(uuid.uuid4())
            filename = f"hf_generated_{image_id}.png"
            
            # Путь для сохранения
            images_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images", "generated")
            os.makedirs(images_dir, exist_ok=True)
            
            filepath = os.path.join(images_dir, filename)
            
            # Сохраняем изображение
            pil_image.save(filepath, "PNG")
            
            logger.info(f"Изображение сохранено: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Ошибка при сохранении изображения: {e}")
            return None
