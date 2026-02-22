"""
OpenRouter API Client
Unified interface for all OpenRouter API interactions.
"""
import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from .base_api_client import BaseAPIClient
from .langfuse_tracker import langfuse_tracker
from config import ADMIN_USER_IDS, PREMIUM_TEMPERATURE, PREMIUM_TOP_P

logger = logging.getLogger(__name__)


class OpenRouterClient(BaseAPIClient):
    """Unified client for OpenRouter API interactions."""

    def __init__(self, api_key: str, api_url: str, model_id: str, max_tokens: int):
        super().__init__(api_url, api_key, timeout=60)
        self.default_model_id = model_id
        self.default_max_tokens = max_tokens

    async def make_request(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.8,
        model_settings: Optional[Dict[str, Any]] = None,
        retries: int = 3,
        top_p: float = 0.9,
        user_id: Optional[str] = None,
        is_premium: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        is_analyzer: bool = False
    ) -> Optional[str]:
        """
        Make API request to OpenRouter with retry logic and Langfuse tracking.
        
        Args:
            messages: Сообщения для модели
            temperature: Температура генерации
            model_settings: Настройки модели персонажа
            retries: Количество попыток
            top_p: Top-p сэмплирование
            user_id: ID пользователя для Langfuse трекинга
            is_premium: Премиум статус пользователя
            metadata: Дополнительные метаданные (персонаж, сцена и т.д.)
            is_analyzer: Флаг для анализаторов (визуальный, lewdness) - игнорирует premium логику
        """

        headers = self._prepare_headers()
        is_admin = False
        if user_id is not None:
            try:
                is_admin = int(user_id) in ADMIN_USER_IDS
            except (ValueError, TypeError):
                is_admin = False
        effective_is_premium = is_premium or is_admin

        # Use model settings or defaults
        if model_settings and not model_settings.get("use_default", True):
            # ✅ ДЛЯ АНАЛИЗАТОРОВ: всегда используем указанную модель (обычно ANALYZER_MODEL_ID)
            if is_analyzer:
                model_id = model_settings.get("model_id", self.default_model_id)
                logger.info(f"[AI_MODEL] 🔍 Анализатор - используется модель: {model_id}")
            # ✅ ИСПРАВЛЕНИЕ: используем модель персонажа или дефолтную из env
            else:
                model_id = model_settings.get("model_id", self.default_model_id)
                if effective_is_premium:
                    logger.info(f"[AI_MODEL]  Премиум пользователь - используется модель персонажа: {model_id}")
                else:
                    logger.info(f"[AI_MODEL]  Стандартный пользователь - используется модель персонажа: {model_id}")

            max_tokens = model_settings.get("max_tokens", self.default_max_tokens)
            temperature = model_settings.get("temperature", temperature)
            top_p = model_settings.get("top_p", top_p)
        else:
            model_id = self.default_model_id
            max_tokens = self.default_max_tokens

        if effective_is_premium and not is_analyzer:
            if model_settings and not model_settings.get("use_default", True):
                if "temperature" not in model_settings:
                    temperature = PREMIUM_TEMPERATURE
                if "top_p" not in model_settings:
                    top_p = PREMIUM_TOP_P
            else:
                temperature = PREMIUM_TEMPERATURE
                top_p = PREMIUM_TOP_P

        data = {
            "model": model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "messages": messages,
        }

        logger.info(f"[AI_MODEL] Используется модель: {model_id} | Temp: {temperature} | MaxTokens: {max_tokens}")
        logger.info(f"[AI_MODEL] Премиум статус: {'✅ Premium' if effective_is_premium else '✅ Standard'}")
        if model_settings and not model_settings.get("use_default", True):
            if effective_is_premium:
                logger.info(f"[AI_MODEL] Персональные настройки модели персонажа")
            else:
                logger.info("[AI_MODEL] Стандартный режим - используется модель по настройкам")
        else:
            logger.info("[AI_MODEL] Используются настройки по умолчанию")

        # Бесплатная модель больше не используется автоматически
        is_free_model = False
        
        # Используем Langfuse трекинг если передан user_id
        if user_id:
            # Формируем session_id из user_id и character_id (если есть)
            session_id = None
            if metadata and metadata.get('character_id'):
                session_id = f"{user_id}_{metadata['character_id']}"
            else:
                session_id = str(user_id)
            
            async with langfuse_tracker.trace_generation(
                user_id=user_id,
                model_id=model_id,
                is_premium=effective_is_premium,
                metadata=metadata,
                session_id=session_id
            ) as trace:
                response_data = await self._execute_with_retry(
                    data, headers, retries, is_free_model=is_free_model
                )
                if response_data is None:
                    return None
                
                # Извлекаем usage информацию если есть
                usage = response_data.get("usage")
                output = self._process_successful_response(response_data)
                
                # Добавляем генерацию в Langfuse trace
                if trace and output:
                    langfuse_tracker.create_generation(
                        trace=trace,
                        name="chat_completion",
                        model=model_id,
                        input_messages=messages,
                        output=output,
                        usage=usage,
                        metadata={
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                            "top_p": top_p,
                            **(metadata or {})
                        }
                    )
                
                return output
        else:
            # Без трекинга (для обратной совместимости)
            response_data = await self._execute_with_retry(
                data, headers, retries, is_free_model=is_free_model
            )
            if response_data is None:
                return None
            return self._process_successful_response(response_data)

    def _process_successful_response(self, response_data: Dict) -> Optional[str]:
        """Process successful API response."""
        # Проверяем специальную ошибку очереди для бесплатной модели
        if isinstance(response_data, dict) and response_data.get("error") == "queue_overloaded":
            logger.warning("[OpenRouter] 🆓 Бесплатная модель перегружена - возвращаем сообщение о очереди")
            return "QUEUE_OVERLOADED_ERROR"  # Специальный маркер для обработки в chat.py
        
        if "choices" in response_data and len(response_data["choices"]) > 0:
            content = response_data["choices"][0]["message"]["content"]
            if content and content.strip():
                return content.strip()
            else:
                logger.warning("[OpenRouter] Empty response content")
                return None
        else:
            logger.error("[OpenRouter] Unexpected response format")
            return None

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare API request headers."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def test_connection(self) -> bool:
        """Test API connection."""
        test_messages = [
            {"role": "system", "content": "You are a test bot."},
            {"role": "user", "content": "Hello"}
        ]

        response = await self.make_request(test_messages)
        return response is not None

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
