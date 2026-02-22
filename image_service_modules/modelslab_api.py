"""
API провайдер для ModelsLab
"""
import asyncio
import logging
import httpx
from typing import Dict, Optional, Callable

from .base_api import BaseImageAPI
from .constants import ImageConstants

logger = logging.getLogger(__name__)


class ModelsLabAPI(BaseImageAPI):
    """API провайдер для ModelsLab"""
    
    def __init__(self, api_url: str, api_key: str):
        super().__init__(api_url, api_key)
        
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
        """Генерирует изображение через ModelsLab API"""
        
        # Обрабатываем LoRA модели
        lora_model = settings.get("lora_model", "")
        lora_model = self._process_nsfw_lora(lora_model, settings, lewdness_level)
        lora_strength = settings.get("lora_strength", "1.0")
        
        # Определяем размеры (приоритет: размеры позы > настройки персонажа)
        width = pose_width if pose_width else settings.get("width")
        height = pose_height if pose_height else settings.get("height")
        
        if pose_width:
            logger.info(f"📐 [MODELSLAB] Используется ширина из позы: {width}")
        if pose_height:
            logger.info(f"📐 [MODELSLAB] Используется высота из позы: {height}")
        
        # API v6 - правильные имена полей согласно документации
        payload = {
            "key": self.api_key,
            "model_id": settings.get("model_id"),
            "lora_model": lora_model,
            "lora_strength": lora_strength,
            "prompt": prompt,
            "negative_prompt": negative_prompt or ImageConstants.DEFAULT_NEGATIVE_PROMPT,
            "width": width,
            "height": height,
            "steps": int(settings.get("steps") or settings.get("num_inference_steps") or 20),
            "scheduler": settings.get("scheduler"),
            "guidance_scale": settings.get("guidance_scale", settings.get("guidance", 7.5)),
            "samples": settings.get("samples", 1),
            "enhance_prompt": settings.get("enhance_prompt", False),
            "seed": seed,
            "use_karras_sigmas": settings.get("use_karras_sigmas", True),
            "webhook": None,
            "track_id": None
        }
        
        logger.info(f"[IMG_GEN_PAYLOAD] Отправка данных в ModelsLab API v6: model_id='{payload['model_id']}', lora_model='{payload['lora_model']}', lora_strength='{payload['lora_strength']}'")
        logger.info(f"[IMG_GEN_PAYLOAD] Полный payload: {payload}")
        
        try:
            initial_result = await self._submit_request(payload)
            if not initial_result:
                return None
                
            status = initial_result.get("status")
            
            if status == 'success':
                image_url = initial_result.get("output", [None])[0]
                logger.info(f"Изображение успешно сгенерировано (синхронно): {image_url}")
                return image_url
                
            elif status == 'processing':
                fetch_url = initial_result.get("fetch_result")
                if not fetch_url:
                    logger.error("[IMG_GEN_ERROR] API вернул 'processing', но не предоставил fetch_url.")
                    return None
                
                return await self._poll_result(fetch_url, progress_callback)
                
            elif status == 'error':
                error_message = initial_result.get('message') or initial_result.get('messege')
                logger.error(f"[IMG_GEN_ERROR] Ошибка API ModelsLab при запуске: {error_message}")
                return None
            else:
                logger.error(f"[IMG_GEN_ERROR] Неожиданный статус от API: {status}")
                return None
                
        except httpx.HTTPStatusError as e:
            logger.error(f"[IMG_GEN_ERROR] HTTP ошибка при обращении к ModelsLab API: {e.response.text}", exc_info=True)
            return None
        except Exception as e:
            logger.error(f"[IMG_GEN_ERROR] Неожиданная ошибка в ModelsLabAPI: {e}", exc_info=True)
            return None
    
    async def _submit_request(self, payload: Dict) -> Optional[Dict]:
        """Отправляет запрос на генерацию с повторными попытками"""
        max_retries = ImageConstants.MAX_RETRIES
        base_delay = ImageConstants.BASE_DELAY
        
        for retry_attempt in range(max_retries + 1):
            try:
                logger.info(f"Отправка запроса на генерацию в ModelsLab... (попытка {retry_attempt + 1}/{max_retries + 1})")
                response = await self.client.post(self.api_url, json=payload)
                response.raise_for_status()
                initial_result = response.json()
                logger.info(f"[IMG_GEN_DEBUG] Первоначальный ответ API: {initial_result}")
                logger.info(f"[API_RESPONSE] Полный ответ ModelsLab: {initial_result}")
                return initial_result
                
            except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
                if retry_attempt == max_retries:
                    logger.error(f"[IMG_GEN_ERROR] Не удалось отправить запрос после {max_retries} попыток: {e}")
                    raise
                delay = base_delay * (2 ** retry_attempt)
                logger.warning(f"Перезапуск запроса... Жду {delay}с ({e})")
                await asyncio.sleep(delay)
        
        return None
    
    async def _poll_result(self, fetch_url: str, progress_callback: Optional[Callable]) -> Optional[str]:
        """Опрашивает результат генерации"""
        logger.info(f"[IMG_GEN_DEBUG] Начинаю опрос по URL: {fetch_url}")
        fetch_payload = {"key": self.api_key}
        
        # Adaptive polling: 10s first 5, 4s next 10, 2s last 15 (total max ~150s)
        max_polls = ImageConstants.MAX_POLLS
        for attempt in range(max_polls):
            if attempt < 5:
                sleep_time = 10
            elif attempt < 15:
                sleep_time = 4
            else:
                sleep_time = 2
            await asyncio.sleep(sleep_time)
            
            # Call callback with progress
            if progress_callback:
                total_time = 150  # Est
                elapsed = attempt * sleep_time
                progress = int((elapsed / total_time) * 100)
                progress = min(progress, 99)
                await progress_callback(progress)
            
            logger.info(f"[IMG_GEN_DEBUG] Попытка опроса #{attempt + 1}")
            try:
                fetch_response = await self.client.post(fetch_url, json=fetch_payload)
                fetch_response.raise_for_status()
                fetch_result = fetch_response.json()
                logger.info(f"[IMG_GEN_DEBUG] Ответ опроса: {fetch_result}")
                logger.info(f"[API_RESPONSE] Полный ответ ModelsLab (опрос): {fetch_result}")
                
                if fetch_result.get("status") == 'success':
                    image_url = fetch_result.get("output", [None])[0]
                    logger.info(f"Изображение успешно сгенерировано: {image_url}")
                    return image_url
                elif fetch_result.get("status") in ['error', 'fail']:
                    error_message = fetch_result.get('message') or fetch_result.get('messege')
                    logger.error(f"[IMG_GEN_ERROR] API вернул ошибку во время опроса: {error_message}")
                    return None
                    
            except (httpx.TimeoutException, httpx.HTTPStatusError) as poll_e:
                if attempt == 29:
                    logger.error(f"[IMG_GEN_ERROR] Ошибка опроса на последней попытке: {poll_e}")
                    raise
                poll_delay = min(1 + (2 ** (attempt % 3)), 4)
                logger.warning(f"Ошибка опроса #{attempt+1}, retry through {poll_delay}s: {poll_e}")
                await asyncio.sleep(poll_delay)
        
        logger.warning("[IMG_GEN_WARN] Превышено время ожидания генерации изображения после ~2.5 минут.")
        return None
