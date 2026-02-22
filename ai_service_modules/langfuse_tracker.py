"""
Langfuse Tracker Module
Трекинг использования LLM через Langfuse SDK v3
FAQ-compliant: trace input/output НЕ пустые
"""
import logging
import os
from typing import Optional, Dict, Any, List
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

try:
    from langfuse import get_client, propagate_attributes
    LANGFUSE_AVAILABLE = True
except ImportError:
    LANGFUSE_AVAILABLE = False
    logger.warning("[LANGFUSE] langfuse не установлен")


class LangfuseTracker:
    """
    Трекер Langfuse SDK v3.
    Корректная иерархия:
    Trace/Span (input/output)
      └── Generation (model, tokens, metadata)
    """

    def __init__(self):
        self.enabled = False
        self.client = None

        logger.info("[LANGFUSE] Инициализация трекера")

        if not LANGFUSE_AVAILABLE:
            return

        public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
        secret_key = os.getenv("LANGFUSE_SECRET_KEY")
        host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

        if not public_key or not secret_key:
            logger.warning("[LANGFUSE] Ключи не заданы — трекинг отключен")
            return

        try:
            self.client = get_client()
            self.enabled = True
            logger.info(f"[LANGFUSE] Инициализирован ({host})")
        except Exception as e:
            logger.error(f"[LANGFUSE] Ошибка инициализации: {e}")

    @asynccontextmanager
    async def trace_generation(
        self,
        user_id: str,
        model_id: str,
        is_premium: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ):
        """
        Root trace/span.
        input/output заполняются ПОСЛЕ generation.
        """
        if not self.enabled:
            yield None
            return

        trace_metadata = {
            "model": model_id,
            "is_premium": is_premium,
            **(metadata or {}),
        }

        try:
            with self.client.start_as_current_observation(
                as_type="span",
                name="chat",
                metadata=trace_metadata,
            ) as span:

                attrs = {"user_id": str(user_id)}
                if session_id:
                    attrs["session_id"] = str(session_id)

                with propagate_attributes(**attrs):
                    yield span

        except Exception as e:
            logger.error(f"[LANGFUSE] Ошибка trace: {e}")
            yield None

        finally:
            try:
                self.client.flush()
            except Exception:
                pass

    def create_generation(
        self,
        trace,
        name: str,
        model: str,
        input_messages: List[Dict[str, Any]],
        output: str,
        usage: Optional[Dict[str, int]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Создаёт generation + обновляет trace input/output
        """
        if not self.enabled or trace is None:
            return

        try:
            usage_details = None
            if usage:
                usage_details = {
                    "input_tokens": usage.get("prompt_tokens", 0),
                    "output_tokens": usage.get("completion_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                }

            # Детальная генерация
            with self.client.start_as_current_observation(
                as_type="generation",
                name=name,
                model=model,
                input=input_messages,
                output=output,
                model_parameters=metadata or {},
            ) as generation:
                if usage_details:
                    generation.update(usage_details=usage_details)

            # ❗ КЛЮЧЕВОЕ МЕСТО — обновляем TRACE
            trace.update(
                input=input_messages,
                output=output,
            )

        except Exception as e:
            logger.error(f"[LANGFUSE] Ошибка generation: {e}")

    def flush(self):
        if self.enabled and self.client:
            try:
                self.client.flush()
            except Exception:
                pass


# Глобальный экземпляр
langfuse_tracker = LangfuseTracker()
