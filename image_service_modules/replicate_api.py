"""
API провайдер для Replicate
"""
import asyncio
import logging
import httpx
import re
from typing import Dict, Optional, Callable

from .base_api import BaseImageAPI
from .constants import ImageConstants
from .token_counter import token_counter

logger = logging.getLogger(__name__)


class ReplicateAPI(BaseImageAPI):
    """API провайдер для Replicate"""
    
    def __init__(self, api_token: str, default_model: str = "black-forest-labs/flux-schnell"):
        # Для Replicate API используем основной endpoint
        super().__init__("https://api.replicate.com/v1", api_token)
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        self.default_model = default_model
        
        logger.info(f"[REPLICATE] Инициализирован клиент для модели по умолчанию: {default_model}")
    
    async def _translate_russian_text(self, prompt: str) -> str:
        """Переводит русский текст на английский через AI вместо удаления"""
        if not prompt:
            return prompt
            
        # Регулярное выражение для кириллицы
        cyrillic_pattern = re.compile(r'[а-яёА-ЯЁ]+')
        
        # Проверяем наличие русских символов
        if not cyrillic_pattern.search(prompt):
            return prompt
        
        logger.info(f"🌐 [AUTO_TRANSLATE] Обнаружен русский текст в промпте: '{prompt}'")
        
        try:
            # Импортируем AI сервис для перевода
            from ai_service import AIService
            from config import ANALYZER_MODEL_ID, ANALYZER_TEMPERATURE
            
            ai_service = AIService()
            
            # Создаем промпт для перевода
            translation_prompt = f"""Переведи этот текст на английский язык для генерации изображения.
Сохрани смысл и визуальные детали. Отвечай ТОЛЬКО переводом, без пояснений.

Текст: "{prompt}"

Перевод:"""
            
            # Используем специальную модель для анализаторов
            model_settings = {
                "use_default": False,
                "model_id": ANALYZER_MODEL_ID,
                "max_tokens": 200,
                "temperature": 0.3  # Низкая температура для точного перевода
            }
            
            translated = await ai_service._make_api_request(
                [{"role": "user", "content": translation_prompt}], 
                temperature=0.3,
                model_settings=model_settings,
                is_analyzer=True
            )
            
            if translated and len(translated.strip()) > 0:
                # Очищаем перевод от лишних символов
                translated = translated.strip().strip('"').strip("'")
                logger.info(f"✅ [AUTO_TRANSLATE] Переведено: '{translated}'")
                return translated
            else:
                logger.warning(f"⚠️ [AUTO_TRANSLATE] Пустой результат перевода")
                return prompt
                
        except Exception as e:
            logger.error(f"❌ [AUTO_TRANSLATE] Ошибка перевода: {e}")
            # В случае ошибки возвращаем исходный промпт
            return prompt
        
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
        """Генерирует изображение через Replicate API"""
        
        # Определяем размеры (приоритет: размеры позы > настройки персонажа)
        model = settings.get("model", self.default_model)
        width = settings.get("width", 1024) if "erotophilia" in model else (pose_width if pose_width else settings.get("width", 1024))
        height = settings.get("height", 1024) if "erotophilia" in model else (pose_height if pose_height else settings.get("height", 1024))
        
        if pose_width and "erotophilia" not in model:
            logger.info(f"📐 [REPLICATE] Используется ширина из позы: {width}")
        if pose_height and "erotophilia" not in model:
            logger.info(f"📐 [REPLICATE] Используется высота из позы: {height}")
        
        # Получаем модель из настроек или используем по умолчанию
        
        # 🌐 АВТОМАТИЧЕСКИЙ ПЕРЕВОД РУССКИХ СИМВОЛОВ
        translated_prompt = await self._translate_russian_text(prompt)
        translated_negative_prompt = await self._translate_russian_text(negative_prompt) if negative_prompt else ""
        
        # 🔢 TOKEN_COUNTER ОТКЛЮЧЕН - передаем промпт без обрезки
        logger.info(f"✅ [REPLICATE] Передаем полный промпт без обрезки: '{translated_prompt[:100]}...'")
        
        # Подготавливаем входные данные для Replicate
        input_data = {
            "prompt": translated_prompt,
        }
        
        # 🔢 TOKEN_COUNTER ОТКЛЮЧЕН - передаем негативный промпт без обрезки
        if translated_negative_prompt:
            logger.info(f"✅ [REPLICATE] Передаем полный негативный промпт без обрезки: '{translated_negative_prompt[:100]}...'")
            input_data["negative_prompt"] = translated_negative_prompt
        
        # Используем image_width и image_height для совместимости с разными моделями
        size_width_key = "image_width"
        size_height_key = "image_height"
        if "erotophilia" in model:
            size_width_key = "width"
            size_height_key = "height"

        if width:
            input_data[size_width_key] = width
        if height:
            input_data[size_height_key] = height
        # Обработка seed: -1 означает случайный seed, не передаем его в API
        if seed is not None and seed >= 0:
            input_data["seed"] = seed
            logger.info(f"🎲 [REPLICATE] Используется фиксированный seed: {seed}")
        elif seed == -1:
            logger.info(f"🎲 [REPLICATE] Seed = -1, используется случайный seed (не передаем в API)")
        else:
            logger.info(f"🎲 [REPLICATE] Seed не задан, используется случайный seed")
            
        # Поддержка разных моделей и их параметров
        # Для FLUX моделей
        if settings.get("num_inference_steps"):
            input_data["num_inference_steps"] = int(settings.get("num_inference_steps", 4))
        if settings.get("guidance_scale"):
            input_data["guidance_scale"] = float(settings.get("guidance_scale", 3.5))
        if settings.get("num_outputs"):
            input_data["num_outputs"] = int(settings.get("num_outputs", 1))
        if settings.get("aspect_ratio"):
            input_data["aspect_ratio"] = settings.get("aspect_ratio")
        if settings.get("output_format"):
            input_data["output_format"] = settings.get("output_format", "webp")
        if settings.get("output_quality"):
            input_data["output_quality"] = int(settings.get("output_quality", 80))
        if settings.get("safety_tolerance"):
            input_data["safety_tolerance"] = int(settings.get("safety_tolerance", 2))
        if settings.get("disable_safety_checker"):
            input_data["disable_safety_checker"] = settings.get("disable_safety_checker")
        if settings.get("go_fast"):
            input_data["go_fast"] = settings.get("go_fast")
        if settings.get("megapixels"):
            input_data["megapixels"] = str(settings.get("megapixels"))
            
        # Для WAI-NSFW-illustrious моделей
        if settings.get("vae"):
            input_data["vae"] = settings.get("vae")
        if settings.get("steps"):
            input_data["steps"] = int(settings.get("steps", 30))
        if settings.get("cfg_scale"):
            input_data["cfg_scale"] = float(settings.get("cfg_scale", 7))
        if settings.get("guidance_rescale"):
            input_data["guidance_rescale"] = float(settings.get("guidance_rescale", 0.5))
        if settings.get("pag_scale"):
            input_data["pag_scale"] = float(settings.get("pag_scale", 3))
        if settings.get("clip_skip"):
            input_data["clip_skip"] = int(settings.get("clip_skip", 2))
        if settings.get("scheduler"):
            input_data["scheduler"] = settings.get("scheduler", "Euler a")
        if settings.get("batch_size"):
            input_data["batch_size"] = int(settings.get("batch_size", 1))
        if settings.get("prepend_preprompt") is not None:
            input_data["prepend_preprompt"] = bool(settings.get("prepend_preprompt", True))
        
        # Для CyberRealistic-Pony моделей - параметры восстановления лица
        if settings.get("facerestore") is not None:
            input_data["facerestore"] = bool(settings.get("facerestore", True))
            logger.info(f"🎭 [REPLICATE] Face restore: {input_data['facerestore']}")
        if settings.get("codeformer_fidelity") is not None:
            input_data["codeformer_fidelity"] = float(settings.get("codeformer_fidelity", 0.4))
            logger.info(f"🎭 [REPLICATE] CodeFormer fidelity: {input_data['codeformer_fidelity']}")
        
        # Для CyberRealistic-Pony моделей - дополнительные параметры
        if settings.get("cfg"):
            input_data["cfg"] = float(settings.get("cfg", 4))
        if settings.get("denoise"):
            input_data["denoise"] = float(settings.get("denoise", 0.98))
        if settings.get("sampler_name"):
            input_data["sampler_name"] = settings.get("sampler_name", "dpmpp_3m_sde")
        
        # Подготавливаем данные для prediction
        prediction_data = {
            "version": model,
            "input": input_data
        }
        
        # Добавляем webhook если нужен
        webhook_url = settings.get("webhook")
        if webhook_url:
            prediction_data["webhook"] = webhook_url
            prediction_data["webhook_events_filter"] = ["completed"]
        
        # ПОДРОБНОЕ ЛОГИРОВАНИЕ ПРОМПТОВ ДЛЯ REPLICATE
        logger.info(f"🚀 [REPLICATE] === ОТПРАВКА ЗАПРОСА В REPLICATE ===")
        logger.info(f"🚀 [REPLICATE] Модель: '{model}'")
        logger.info(f"🚀 [REPLICATE] === ПРОМПТ ДЛЯ ГЕНЕРАЦИИ ===")
        logger.info(f"🚀 [REPLICATE] ОТПРАВЛЯЕМ ПРОМПТ: {translated_prompt}")
        logger.info(f"🚀 [REPLICATE] === НЕГАТИВНЫЙ ПРОМПТ ===")
        logger.info(f"🚀 [REPLICATE] ОТПРАВЛЯЕМ НЕГАТИВНЫЙ ПРОМПТ: {translated_negative_prompt}")
        logger.info(f"🚀 [REPLICATE] === ПАРАМЕТРЫ ===")
        logger.info(f"🚀 [REPLICATE] Seed: {seed}")
        if width and height:
            logger.info(f"🚀 [REPLICATE] Размер: {width}x{height}")
        logger.info(f"🚀 [REPLICATE] === ПОЛНЫЕ ВХОДНЫЕ ДАННЫЕ ===")
        logger.info(f"🚀 [REPLICATE] {input_data}")
        logger.info(f"🚀 [REPLICATE] === КОНЕЦ ДАННЫХ ЗАПРОСА ===")
        
        # Дублирование в print для консоли (переведенные промпты)
        print(f"🚀 [REPLICATE] ОТПРАВЛЯЕМ ПРОМПТ: {translated_prompt}")
        print(f"🚀 [REPLICATE] НЕГАТИВНЫЙ ПРОМПТ: {translated_negative_prompt}")
        
        try:
            if progress_callback:
                await progress_callback(10)
            
            # Создаем prediction
            prediction_response = await self._create_prediction(prediction_data)
            if not prediction_response:
                return None
                
            prediction_id = prediction_response.get("id")
            if not prediction_id:
                logger.error("[REPLICATE] Не получен ID prediction")
                return None
                
            logger.info(f"[REPLICATE] Создан prediction с ID: {prediction_id}")
            
            if progress_callback:
                await progress_callback(20)
            
            # Ждем завершения prediction
            result = await self._wait_for_prediction(prediction_id, progress_callback)
            
            if result and result.get("status") == "succeeded":
                output = result.get("output")
                if output:
                    # Replicate может возвращать список изображений или одно изображение
                    if isinstance(output, list) and len(output) > 0:
                        image_url = output[0]
                    elif isinstance(output, str):
                        image_url = output
                    else:
                        logger.error(f"[REPLICATE] Неожиданный формат output: {output}")
                        return None
                    
                    if progress_callback:
                        await progress_callback(90)
                    
                    # Возвращаем URL напрямую без локального сохранения
                    if progress_callback:
                        await progress_callback(100)
                        
                    logger.info(f"✅ [REPLICATE] Изображение успешно сгенерировано: {image_url}")
                    return image_url
            else:
                error = result.get("error") if result else "Неизвестная ошибка"
                logger.error(f"[REPLICATE] Ошибка генерации: {error}")
            
            return None
            
        except Exception as e:
            logger.error(f"[IMG_GEN_ERROR] Ошибка в ReplicateAPI: {e}", exc_info=True)
            return None
    
    async def _create_prediction(self, prediction_data: Dict) -> Optional[Dict]:
        """Создает prediction в Replicate"""
        try:
            url = f"{self.api_url}/predictions"
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    url, 
                    json=prediction_data, 
                    headers=self.headers
                )
                
                if response.status_code == 201:
                    result = response.json()
                    logger.info(f"[REPLICATE] Prediction создан успешно")
                    return result
                else:
                    logger.error(f"[REPLICATE] Ошибка создания prediction: {response.status_code} - {response.text}")
                    return None
                    
        except Exception as e:
            logger.error(f"[REPLICATE] Ошибка при создании prediction: {e}")
            return None
    
    async def _wait_for_prediction(self, prediction_id: str, progress_callback: Optional[Callable] = None) -> Optional[Dict]:
        """Ждет завершения prediction"""
        max_attempts = 120  # 10 минут максимум (120 * 5 сек)
        attempt = 0
        
        while attempt < max_attempts:
            try:
                url = f"{self.api_url}/predictions/{prediction_id}"
                
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.get(url, headers=self.headers)
                    
                    if response.status_code == 200:
                        result = response.json()
                        status = result.get("status")
                        
                        logger.info(f"[REPLICATE] Prediction статус: {status}")
                        
                        if status in ["succeeded", "failed", "canceled"]:
                            return result
                        elif status in ["starting", "processing"]:
                            # Обновляем прогресс
                            if progress_callback:
                                progress = min(20 + (attempt * 60 // max_attempts), 85)
                                await progress_callback(progress)
                            
                            # Ждем 5 секунд перед следующей проверкой
                            await asyncio.sleep(5)
                            attempt += 1
                        else:
                            logger.warning(f"[REPLICATE] Неизвестный статус: {status}")
                            await asyncio.sleep(5)
                            attempt += 1
                    else:
                        logger.error(f"[REPLICATE] Ошибка получения статуса: {response.status_code}")
                        await asyncio.sleep(5)
                        attempt += 1
                        
            except Exception as e:
                logger.error(f"[REPLICATE] Ошибка при проверке статуса: {e}")
                await asyncio.sleep(5)
                attempt += 1
        
        logger.error(f"[REPLICATE] Таймаут ожидания prediction {prediction_id}")
        return None
