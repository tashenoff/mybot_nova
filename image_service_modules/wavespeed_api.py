"""
API провайдер для Wavespeed
"""
import asyncio
import logging
from typing import Dict, Optional, Callable

from .base_api import BaseImageAPI
from .constants import ImageConstants

logger = logging.getLogger(__name__)


class WavespeedAPI(BaseImageAPI):
    """API провайдер для Wavespeed"""
    
    def __init__(self, api_url: str, api_key: str):
        super().__init__(api_url, api_key)
        self.base_url = "https://api.wavespeed.ai/api/v3"
        self.poll_base = f"{self.base_url}/predictions"
        self.headers["Authorization"] = f"Bearer {self.api_key}"
        self.default_model = ImageConstants.WAVESPEED_DEFAULT_MODEL
        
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
        """Генерирует изображение через Wavespeed API"""
        
        model = settings.get("model", self.default_model)
        submit_url = f"{self.base_url}/wavespeed-ai/{model}"
        
        # Создание базового payload
        payload = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or ImageConstants.WAVESPEED_NEGATIVE_PROMPT,
        }
        
        # Добавляем размеры в формате Wavespeed (приоритет: размеры позы > настройки персонажа)
        logger.info(f"🔍 [WAVESPEED DEBUG] pose_width: {pose_width}, pose_height: {pose_height}")
        logger.info(f"🔍 [WAVESPEED DEBUG] settings width: {settings.get('width')}, settings height: {settings.get('height')}")
        
        # ИСПРАВЛЕНИЕ: Размеры из позы имеют приоритет над настройками персонажа
        width = pose_width if pose_width else settings.get("width")
        height = pose_height if pose_height else settings.get("height")
        
        logger.info(f"🔍 [WAVESPEED DEBUG] Final width: {width}, Final height: {height}")
        
        # Wavespeed использует формат "size": "width*height"
        if width and height:
            size_format = f"{int(width)}*{int(height)}"
            payload["size"] = size_format
            if pose_width and pose_height:
                logger.info(f"📐 [WAVESPEED] Используется размер из позы: {size_format}")
            else:
                logger.info(f"📐 [WAVESPEED] Используется размер из настроек персонажа: {size_format}")
            
        # Добавляем seed если задан
        if seed is not None:
            payload["seed"] = int(seed)
            logger.info(f"🎲 [WAVESPEED] Добавлен seed в payload: {seed}")
        
        # Обрабатываем LoRA модели
        loras = settings.get("loras", [])
        if loras:
            processed_loras = self._process_loras(loras, lewdness_level, model)
            payload["loras"] = processed_loras
            logger.info(f"Using LoRAs for WaveSpeed: {processed_loras}")
        
        # Поддержка high_noise_loras и low_noise_loras для моделей wan-2.2
        if model and "wan-2.2" in model:
            high_noise_loras = settings.get("high_noise_loras", [])
            low_noise_loras = settings.get("low_noise_loras", [])
            
            if high_noise_loras:
                processed_high_noise = self._process_loras(high_noise_loras, lewdness_level, model)
                payload["high_noise_loras"] = processed_high_noise
                logger.info(f"Using high_noise_loras for {model}: {processed_high_noise}")
            
            if low_noise_loras:
                processed_low_noise = self._process_loras(low_noise_loras, lewdness_level, model)
                payload["low_noise_loras"] = processed_low_noise
                logger.info(f"Using low_noise_loras for {model}: {processed_low_noise}")
        
        # ПОДРОБНОЕ ЛОГИРОВАНИЕ ПРОМПТОВ ДЛЯ WAVESPEED
        logger.info(f"🚀 [WAVESPEED] === ОТПРАВКА ЗАПРОСА В WAVESPEED ===")
        logger.info(f"🚀 [WAVESPEED] Модель: '{model}'")
        logger.info(f"🚀 [WAVESPEED] === ПРОМПТ ДЛЯ ГЕНЕРАЦИИ ===")
        logger.info(f"🚀 [WAVESPEED] PROMPT: {prompt}")
        logger.info(f"🚀 [WAVESPEED] === НЕГАТИВНЫЙ ПРОМПТ ===")
        logger.info(f"🚀 [WAVESPEED] NEGATIVE PROMPT: {negative_prompt}")
        logger.info(f"🚀 [WAVESPEED] === ПАРАМЕТРЫ ===")
        logger.info(f"🚀 [WAVESPEED] Seed: {seed}")
        if width and height:
            logger.info(f"🚀 [WAVESPEED] Размер: {width}x{height}")
        logger.info(f"🚀 [WAVESPEED] === ПОЛНЫЙ PAYLOAD ===")
        logger.info(f"🚀 [WAVESPEED] {payload}")
        logger.info(f"🚀 [WAVESPEED] === КОНЕЦ ДАННЫХ ЗАПРОСА ===")
        
        # Дублирование в print для консоли
        print(f"🚀 [WAVESPEED] ОТПРАВЛЯЕМ ПРОМПТ: {prompt}")
        print(f"🚀 [WAVESPEED] НЕГАТИВНЫЙ ПРОМПТ: {negative_prompt}")
        
        try:
            # Отправляем запрос на генерацию
            response = await self.client.post(submit_url, json=payload, headers=self.headers)
            response.raise_for_status()
            result = response.json()
            
            if result.get("code") != 200:
                logger.error(f"Wavespeed submit error: {result}")
                return None
                
            task_id = result["data"]["id"]
            poll_url = f"{self.poll_base}/{task_id}/result"
            
            # Опрашиваем результат
            return await self._poll_result(poll_url, progress_callback)
            
        except Exception as e:
            logger.error(f"[IMG_GEN_ERROR] Ошибка Wavespeed: {e}", exc_info=True)
            return None
    
    def _process_loras(self, loras: list, lewdness_level: int, model: str = None) -> list:
        """Обрабатывает LoRA модели с учетом lewdness уровня"""
        processed_loras = []
        for lora in loras:
            lora_path = lora["path"]
            lora_scale = lora["scale"]
            
            # Проверяем, есть ли настройки lewdness_scales для этой LoRA
            lewdness_scales = lora.get("lewdness_scales", {})
            if lewdness_scales:
                # Ищем подходящий scale для текущего lewdness
                scale_key = str(lewdness_level)
                if scale_key in lewdness_scales:
                    new_scale = lewdness_scales[scale_key]
                    if new_scale != lora_scale:
                        logger.info(f"[LEWDNESS] LoRA scale изменен по конфигурации: {lora_scale} -> {new_scale} (lewdness={lewdness_level})")
                    lora_scale = new_scale
                else:
                    # Если точного совпадения нет, находим ближайший меньший уровень
                    available_levels = sorted([int(k) for k in lewdness_scales.keys()])
                    matching_level = None
                    for level in available_levels:
                        if level <= lewdness_level:
                            matching_level = level
                        else:
                            break
                    
                    if matching_level is not None:
                        new_scale = lewdness_scales[str(matching_level)]
                        if new_scale != lora_scale:
                            logger.info(f"[LEWDNESS] LoRA scale изменен (ближайший уровень {matching_level}): {lora_scale} -> {new_scale} (lewdness={lewdness_level})")
                        lora_scale = new_scale
            
            processed_loras.append({"path": lora_path, "scale": lora_scale})
        
        if model:
            logger.info(f"[LORA_PROCESSING] Обработано {len(processed_loras)} LoRA для модели {model}")
        
        return processed_loras
    
    async def _poll_result(self, poll_url: str, progress_callback: Optional[Callable]) -> Optional[str]:
        """Опрашивает результат генерации"""
        max_polls = ImageConstants.MAX_POLLS
        
        for attempt in range(max_polls):
            sleep_time = 5 if attempt < 15 else 10
            await asyncio.sleep(sleep_time)
            
            if progress_callback:
                progress = int((attempt / max_polls) * 100)
                progress = min(progress, 99)
                await progress_callback(progress)
            
            try:
                poll_response = await self.client.get(poll_url, headers=self.headers)
                poll_response.raise_for_status()
                poll_result = poll_response.json()
                status = poll_result.get("data", {}).get("status", "unknown")
                
                if status == "completed":
                    outputs = poll_result.get("data", {}).get("outputs", [])
                    if outputs:
                        image_url = outputs[0]
                        logger.info(f"Изображение успешно сгенерировано Wavespeed: {image_url}")
                        return image_url
                    else:
                        logger.error("Wavespeed completed but no outputs")
                        return None
                        
                elif status == "failed":
                    error = poll_result.get("data", {}).get("error", "Unknown Wavespeed error")
                    logger.error(f"Wavespeed failed: {error}")
                    return None
                    
            except Exception as e:
                logger.warning(f"Ошибка опроса Wavespeed #{attempt+1}: {e}")
                continue
        
        logger.warning("[IMG_GEN_WARN] Превышено время ожидания Wavespeed после ~4 минут.")
        return None
