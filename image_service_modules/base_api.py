"""
Базовый класс для API провайдеров генерации изображений
"""
import asyncio
import httpx
import logging
from abc import ABC, abstractmethod
from typing import Dict, Optional, Callable

from .constants import ImageConstants

logger = logging.getLogger(__name__)


class BaseImageAPI(ABC):
    """Базовый класс для всех API провайдеров генерации изображений"""

    def __init__(self, api_url: str, api_key: str):
        self.api_url = api_url
        self.api_key = api_key
        self.headers = {"Content-Type": "application/json"}
        # Inherit common HTTP client from BaseAPIClient
        self.client = httpx.AsyncClient(timeout=ImageConstants.API_TIMEOUT)
        
        
    @abstractmethod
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
        """
        Генерирует изображение через API провайдера
        
        Args:
            prompt: Основной промпт для генерации
            negative_prompt: Негативный промпт
            settings: Настройки генерации из конфигурации персонажа
            seed: Сид для воспроизводимости
            progress_callback: Колбэк для отслеживания прогресса
            
        Returns:
            URL сгенерированного изображения или None при ошибке
        """
        pass
    
    def _clean_lora_model(self, lora_model: str) -> str:
        """Очищает имена LoRA моделей от весов"""
        if not lora_model:
            return ""
            
        lora_parts = []
        for part in [m.strip() for m in lora_model.split(',') if m.strip()]:
            if ':' in part:
                name = part.split(':')[0].strip()
                lora_parts.append(name)
            else:
                lora_parts.append(part)
        return ",".join(lora_parts)
    
    def _process_nsfw_lora(self, lora_model: str, settings: Dict, lewdness_level: int) -> str:
        """Обрабатывает NSFW LoRA в зависимости от уровня lewdness"""
        if lewdness_level >= 100:
            nsfw_lora_model = settings.get("nsfw_lora_model")
            if nsfw_lora_model and nsfw_lora_model not in lora_model:
                lora_model = f"{lora_model},{nsfw_lora_model}" if lora_model else nsfw_lora_model
        else:
            # Remove nsfw model if present and lewdness < 100
            nsfw_lora_model_val = settings.get("nsfw_lora_model")
            if nsfw_lora_model_val:
                lora_models = [m.strip() for m in lora_model.split(',') if m.strip()]
                lora_models = [m for m in lora_models if m != nsfw_lora_model_val]
                lora_model = ",".join(lora_models)
        
        return self._clean_lora_model(lora_model)
