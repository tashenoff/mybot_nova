"""
Base API Client for unified HTTP request handling.
Provides retry logic, error handling, and common API patterns.
"""
import asyncio
import logging
from typing import Dict, List, Optional, Any
import httpx

logger = logging.getLogger(__name__)


class BaseAPIClient:
    """Base class for all API clients with unified HTTP request handling."""

    def __init__(self, api_url: str, api_key: str = None, timeout: int = 20):
        self.api_url = api_url
        self.api_key = api_key
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=self.timeout)

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare common headers. Override in subclasses for specific headers."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _execute_with_retry(
        self,
        data: Dict,
        headers: Optional[Dict[str, str]] = None,
        retries: int = 3,
        timeout: Optional[int] = None,
        is_free_model: bool = False
    ) -> Optional[Dict]:
        """Execute HTTP request with exponential backoff retry logic.
        
        Args:
            data: Request data
            headers: Optional headers
            retries: Number of retry attempts (default 3, but 8 for free models)
            timeout: Request timeout
            is_free_model: If True, uses extended retry strategy for free models
        """
        # Для бесплатных моделей увеличиваем количество попыток
        if is_free_model:
            retries = max(retries, 8)
            logger.info(f"[API_CLIENT] 🆓 Бесплатная модель - используем {retries} попыток с увеличенными интервалами")
        
        backoff_factor = 1
        headers = headers or self._prepare_headers()
        timeout = timeout or self.timeout
        had_rate_limit = False  # Флаг что была очередь

        for attempt in range(retries):
            try:
                response = await self.client.post(
                    self.api_url,
                    headers=headers,
                    json=data,
                    timeout=timeout
                )

                # Success
                if response.status_code == 200:
                    return response.json()

                # Rate limit
                elif response.status_code == 429:
                    had_rate_limit = True
                    await self._handle_rate_limit(attempt, retries, backoff_factor, is_free_model)
                    # Для бесплатных моделей более агрессивный backoff
                    if is_free_model:
                        backoff_factor = min(backoff_factor * 2.5, 30)  # Максимум 30 секунд
                    else:
                        backoff_factor *= 2
                    continue

                # Other server errors
                else:
                    logger.error(f"[API_CLIENT] HTTP error {response.status_code}: {response.text}")
                    return None

            except httpx.TimeoutException:
                logger.error("[API_CLIENT] Request timeout")
                return None
            except httpx.RequestError as e:
                logger.error(f"[API_CLIENT] Network error: {e}")
                return None
            except Exception as e:
                logger.error(f"[API_CLIENT] Unexpected error: {e}")
                return None

        # Для бесплатных моделей возвращаем специальную ошибку если была очередь
        if is_free_model and had_rate_limit:
            logger.error("[API_CLIENT] 🆓 Бесплатная модель перегружена - слишком много запросов в очереди")
            # Возвращаем специальный объект с ошибкой
            return {"error": "queue_overloaded", "is_free_model_queue": True}
        
        logger.error("[API_CLIENT] All retry attempts exhausted")
        return None

    async def _handle_rate_limit(self, attempt: int, retries: int, backoff_factor: float, is_free_model: bool = False):
        """Handle rate limiting with exponential backoff."""
        if is_free_model:
            logger.warning(
                f"[API_CLIENT] ⏳ Бесплатная модель в очереди (попытка {attempt + 1}/{retries}). "
                f"Ожидание {backoff_factor:.1f} секунд..."
            )
        else:
            logger.warning(
                f"[API_CLIENT] Rate limited (attempt {attempt + 1}/{retries}). "
                f"Retrying in {backoff_factor:.1f} seconds..."
            )
        await asyncio.sleep(backoff_factor)

    def _process_successful_response(self, response_data: Dict) -> Optional[str]:
        """Process successful response. Override in subclasses for specific handling."""
        if "choices" in response_data and len(response_data["choices"]) > 0:
            content = response_data["choices"][0]["message"]["content"]
            if content and content.strip():
                return content.strip()
        return None

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
