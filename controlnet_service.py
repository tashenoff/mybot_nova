"""
Сервис для генерации изображений с использованием ControlNet через API ModelsLab.
"""
import logging
import asyncio
import httpx
import base64
from typing import Dict, Optional, Callable
from concurrent.futures import ThreadPoolExecutor

from config import CONTROLNET_API_URL, MODELSLAB_API_KEY

logger = logging.getLogger(__name__)

class ControlNetService:
    """Сервис для генерации изображений через ControlNet API."""

    def __init__(self):
        if not all([CONTROLNET_API_URL, MODELSLAB_API_KEY]):
            raise ValueError("ControlNet API URL или Key не настроены")
        self.client = httpx.AsyncClient(timeout=120.0)

    async def generate_image(
        self, 
        params: Dict,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """Генерирует изображение с использованием ControlNet."""

        # 1. Кодируем control_image в base64 (non-blocking)
        control_image_path = params.get("control_image")
        try:
            loop = asyncio.get_event_loop()
            def read_and_encode():
                with open(control_image_path, "rb") as image_file:
                    return base64.b64encode(image_file.read()).decode('utf-8')
            encoded_control_image = await loop.run_in_executor(None, read_and_encode)
        except FileNotFoundError:
            logger.error(f"[CNET_ERROR] Файл control_image не найден: {control_image_path}")
            return None

        # 2. Формируем payload
        payload = {
            "key": MODELSLAB_API_KEY,
            "model_id": params.get("model_id"),
            "lora_model": params.get("lora_model"),
            "controlnet_model": params.get("controlnet_model"),
            "controlnet_type": params.get("controlnet_type"),
            "prompt": params.get("prompt"),
            "negative_prompt": params.get("negative_prompt"),
            "init_image": encoded_control_image,
            "base64": "yes",
            "width": params.get("width"),
            "height": params.get("height"),
            "num_inference_steps": params.get("num_inference_steps"),
            "scheduler": params.get("scheduler"),
            "guidance_scale": params.get("guidance_scale"),
            "seed": params.get("seed"),
            "enhance_prompt": "yes",
            "webhook": None,
            "track_id": None
        }

        logger.info(f"[CNET_PAYLOAD] Отправка данных в ControlNet: model_id='{payload.get('model_id')}', controlnet_model='{payload.get('controlnet_model')}', lora_model='{payload.get('lora_model')}'")

        # 3. Логика отправки и опроса (аналогично старому сервису)
        try:
            logger.info("Отправка запроса на генерацию в ControlNet...")
            response = await self.client.post(CONTROLNET_API_URL, json=payload)
            response.raise_for_status()
            initial_result = response.json()
            logger.info(f"[CNET_DEBUG] Первоначальный ответ API: {initial_result}")

            status = initial_result.get("status")

            if status == 'success':
                return initial_result.get("output", [None])[0]

            elif status == 'processing':
                fetch_url = initial_result.get("fetch_result")
                if not fetch_url:
                    logger.error("[CNET_ERROR] API вернул 'processing', но не предоставил fetch_url.")
                    return None
                
                fetch_payload = {"key": MODELSLAB_API_KEY}
                for attempt in range(30):
                    await asyncio.sleep(6)
                    if progress_callback:
                        progress = int((attempt + 1) / 30 * 100)
                        await progress_callback(progress)

                    fetch_response = await self.client.post(fetch_url, json=fetch_payload)
                    fetch_result = fetch_response.json()

                    if fetch_result.get("status") == 'success':
                        return fetch_result.get("output", [None])[0]
                    elif fetch_result.get("status") in ['error', 'fail']:
                        error_message = fetch_result.get('message') or fetch_result.get('messege')
                        logger.error(f"[CNET_ERROR] API вернул ошибку: {error_message}")
                        return None
                
                logger.warning("[CNET_WARN] Превышено время ожидания ControlNet.")
                return None

            else:
                error_message = initial_result.get('message') or initial_result.get('messege')
                logger.error(f"[CNET_ERROR] Неожиданный статус от API: {status}, {error_message}")
                return None

        except httpx.HTTPStatusError as e:
            logger.error(f"[CNET_ERROR] HTTP ошибка: {e.response.text}", exc_info=True)
            return None
        except Exception as e:
            logger.error(f"[CNET_ERROR] Неожиданная ошибка: {e}", exc_info=True)
            return None
