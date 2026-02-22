"""
API провайдер для HuggingFace Spaces (Gradio Apps)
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
    from gradio_client import Client
    from PIL import Image
    import httpx
except ImportError:
    Client = None
    Image = None
    httpx = None
    logger.warning("gradio_client, PIL или httpx не установлены. Установите: pip install gradio-client Pillow httpx")


class HuggingFaceSpacesAPI(BaseImageAPI):
    """API провайдер для HuggingFace Spaces (Gradio Apps)"""
    
    def __init__(self, space_url: str, api_key: Optional[str] = None):
        # Для Spaces API нам нужен URL Space, а не традиционный api_url
        super().__init__(space_url, api_key or "")
        self.space_url = space_url
        self.api_key = api_key
        self.gradio_client = None  # Будет инициализирован при первом вызове
        
        if Client is None:
            raise ImportError("gradio_client требуется для HuggingFace Spaces API. Установите: pip install gradio-client")
        
        logger.info(f"[HUGGINGFACE_SPACES] HuggingFaceSpacesAPI инициализирован для Space: {space_url}")
        logger.info(f"[HUGGINGFACE_SPACES] Токен доступен: {'Да' if self.api_key else 'Нет'}")
        logger.info(f"[HUGGINGFACE_SPACES] Соединение будет установлено при первой генерации изображения")
    
    async def _ensure_client_initialized(self):
        """Обеспечивает инициализацию gradio_client при первом обращении"""
        if self.gradio_client is None:
            max_retries = 3
            retry_delay = 30  # Начальная задержка 30 секунд
            
            for attempt in range(max_retries):
                try:
                    logger.info(f"[HUGGINGFACE_SPACES] 🔄 Инициализация соединения с Space: {self.space_url}")
                    logger.info(f"[HUGGINGFACE_SPACES] Попытка {attempt + 1}/{max_retries}")
                    logger.info(f"[HUGGINGFACE_SPACES] Space может находиться в спящем режиме и потребует времени для пробуждения...")
                    
                    # Проверяем доступность Space перед подключением
                    if httpx is not None:
                        try:
                            space_check_url = f"https://{self.space_url.replace('/', '-')}.hf.space"
                            logger.info(f"[HUGGINGFACE_SPACES] Проверка доступности Space: {space_check_url}")
                            
                            async with httpx.AsyncClient(timeout=60) as client:
                                response = await client.get(space_check_url, follow_redirects=True)
                                if response.status_code == 200:
                                    logger.info(f"[HUGGINGFACE_SPACES] ✅ Space доступен (HTTP {response.status_code})")
                                else:
                                    logger.warning(f"[HUGGINGFACE_SPACES] ⚠️ Space вернул код {response.status_code}")
                        except Exception as e:
                            logger.warning(f"[HUGGINGFACE_SPACES] ⚠️ Не удалось проверить доступность Space: {e}")
                    
                    # Создаем клиент с увеличенными таймаутами для пробуждения Space
                    loop = asyncio.get_event_loop()
                    
                    def create_client():
                        import socket
                        original_timeout = socket.getdefaulttimeout()
                        try:
                            # Устанавливаем максимальный таймаут для сокетов (10 минут)
                            socket.setdefaulttimeout(600)
                            
                            # Создаем клиент с настройками для медленных Spaces
                            return Client(
                                self.space_url,
                                ssl_verify=False,  # Отключаем SSL проверку для ускорения
                                download_files=False  # Не скачиваем файлы при инициализации
                            )
                        finally:
                            socket.setdefaulttimeout(original_timeout)
                    
                    # Увеличиваем таймаут для каждой попытки
                    timeout = 300 + (attempt * 120)  # 5, 7, 9 минут для каждой попытки
                    logger.info(f"[HUGGINGFACE_SPACES] Таймаут для попытки {attempt + 1}: {timeout} секунд")
                    
                    self.gradio_client = await asyncio.wait_for(
                        loop.run_in_executor(None, create_client),
                        timeout=timeout
                    )
                    
                    logger.info(f"[HUGGINGFACE_SPACES] ✅ Успешное подключение к Space с попытки {attempt + 1}")
                    return  # Успешно подключились, выходим
                    
                except (asyncio.TimeoutError, Exception) as e:
                    error_msg = str(e).lower()
                    is_timeout = isinstance(e, asyncio.TimeoutError) or "timeout" in error_msg or "timed out" in error_msg
                    
                    if attempt < max_retries - 1:
                        if is_timeout:
                            logger.warning(f"[HUGGINGFACE_SPACES] ⏰ Таймаут при инициализации (попытка {attempt + 1}). Space может быть занят.")
                        else:
                            logger.warning(f"[HUGGINGFACE_SPACES] ❌ Ошибка инициализации (попытка {attempt + 1}): {e}")
                        
                        # Экспоненциальная задержка между попытками
                        current_delay = retry_delay * (2 ** attempt)
                        logger.info(f"[HUGGINGFACE_SPACES] Ожидание {current_delay} секунд перед следующей попыткой...")
                        await asyncio.sleep(current_delay)
                    else:
                        # Последняя попытка неудачна
                        if is_timeout:
                            logger.error(f"[HUGGINGFACE_SPACES] ❌ Все {max_retries} попытки завершились таймаутом")
                            raise Exception(f"Space недоступен после {max_retries} попыток. Возможно, Space перегружен или недоступен.")
                        else:
                            logger.error(f"[HUGGINGFACE_SPACES] ❌ Критическая ошибка инициализации: {e}")
                            raise Exception(f"Не удалось подключиться к Space: {e}")
        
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
        """Генерирует изображение через HuggingFace Spaces (Gradio)"""
        
        # Определяем размеры (приоритет: настройки персонажа > размеры позы)
        width = settings.get("width") or pose_width or 1024
        height = settings.get("height") or pose_height or 1024
        
        if pose_width:
            logger.info(f"📐 [HUGGINGFACE_SPACES] Используется ширина из позы: {width}")
        if pose_height:
            logger.info(f"📐 [HUGGINGFACE_SPACES] Используется высота из позы: {height}")
        
        # Подготавливаем параметры для Space
        # Стандартные параметры для большинства text-to-image Spaces
        params = [prompt]  # Основной промпт - обычно первый параметр
        
        # Добавляем дополнительные параметры если они поддерживаются
        if negative_prompt:
            params.append(negative_prompt)
        
        # Обычно Spaces принимают параметры в определенном порядке
        # Может потребоваться настройка для конкретного Space
        num_inference_steps = int(settings.get("steps", settings.get("num_inference_steps", 20)))
        guidance_scale = float(settings.get("guidance_scale", settings.get("guidance", 7.5)))
        
        # Для многих Spaces параметры могут быть такими:
        # [prompt, negative_prompt, num_inference_steps, guidance_scale, width, height, seed]
        space_params = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or "",
            "num_inference_steps": num_inference_steps,
            "guidance_scale": guidance_scale,
            "width": width,
            "height": height,
        }
        
        if seed is not None:
            space_params["seed"] = seed
            
        # ПОДРОБНОЕ ЛОГИРОВАНИЕ ПРОМПТОВ ДЛЯ HUGGINGFACE SPACES
        print(f"🚀 [HUGGINGFACE_SPACES] === ОТПРАВКА ЗАПРОСА В HUGGING FACE SPACE ===")
        print(f"🚀 [HUGGINGFACE_SPACES] Space URL: '{self.space_url}'")
        print(f"🚀 [HUGGINGFACE_SPACES] === ВХОДЯЩИЕ ПАРАМЕТРЫ ===")
        print(f"🚀 [HUGGINGFACE_SPACES] settings полностью: {settings}")
        print(f"🚀 [HUGGINGFACE_SPACES] pose_width: {pose_width}")
        print(f"🚀 [HUGGINGFACE_SPACES] pose_height: {pose_height}")
        print(f"🚀 [HUGGINGFACE_SPACES] settings.get('width'): {settings.get('width')}")
        print(f"🚀 [HUGGINGFACE_SPACES] settings.get('height'): {settings.get('height')}")
        print(f"🚀 [HUGGINGFACE_SPACES] === ПРОМПТ ДЛЯ ГЕНЕРАЦИИ ===")
        print(f"🚀 [HUGGINGFACE_SPACES] PROMPT: {prompt}")
        print(f"🚀 [HUGGINGFACE_SPACES] === НЕГАТИВНЫЙ ПРОМПТ ===")
        print(f"🚀 [HUGGINGFACE_SPACES] NEGATIVE PROMPT: {negative_prompt}")
        print(f"🚀 [HUGGINGFACE_SPACES] === ФИНАЛЬНЫЕ ПАРАМЕТРЫ ===")
        print(f"🚀 [HUGGINGFACE_SPACES] Seed: {seed}")
        print(f"🚀 [HUGGINGFACE_SPACES] Финальный размер: {width}x{height}")
        print(f"🚀 [HUGGINGFACE_SPACES] Steps: {num_inference_steps}")
        print(f"🚀 [HUGGINGFACE_SPACES] Guidance: {guidance_scale}")
        print(f"🚀 [HUGGINGFACE_SPACES] Randomize seed: {settings.get('randomize_seed', True)}")
        print(f"🚀 [HUGGINGFACE_SPACES] === ПОЛНЫЕ ПАРАМЕТРЫ ===")
        print(f"🚀 [HUGGINGFACE_SPACES] {space_params}")
        print(f"🚀 [HUGGINGFACE_SPACES] === КОНЕЦ ДАННЫХ ЗАПРОСА ===")
        
        # Дублирование в print для консоли
        print(f"🚀 [HUGGINGFACE_SPACES] ОТПРАВЛЯЕМ ПРОМПТ: {prompt}")
        print(f"🚀 [HUGGINGFACE_SPACES] НЕГАТИВНЫЙ ПРОМПТ: {negative_prompt}")
        
        try:
            # Инициализируем клиент если еще не инициализирован
            if progress_callback:
                await progress_callback(5)
            
            await self._ensure_client_initialized()
            
            if progress_callback:
                await progress_callback(15)
            
            # Retry логика для обхода возможных проблем со Space
            max_retries = 4
            retry_delay = 45  # 45 секунд между попытками
            
            for attempt in range(max_retries):
                try:
                    logger.info(f"[HUGGINGFACE_SPACES] Попытка {attempt + 1}/{max_retries} генерации изображения")
                    
                    # Получаем информацию о Space API
                    api_info = self.gradio_client.view_api()
                    logger.info(f"[HUGGINGFACE_SPACES] API info: {api_info}")
                    
                    # Обычно у text-to-image Spaces есть функция predict или generate
                    # Пытаемся найти подходящую функцию
                    endpoints = []
                    if hasattr(api_info, 'named_endpoints'):
                        endpoints = list(api_info.named_endpoints.keys())
                    elif hasattr(api_info, 'endpoints'):
                        endpoints = [ep.api_name if hasattr(ep, 'api_name') else str(ep) for ep in api_info.endpoints]
                    
                    logger.info(f"[HUGGINGFACE_SPACES] Доступные endpoints: {endpoints}")
                    
                    # Ищем подходящий endpoint (обычно это первый или с названием типа predict/generate)
                    endpoint_name = None
                    for name in endpoints:
                        if name in ['/predict', '/generate', '/'] or 'predict' in name.lower():
                            endpoint_name = name
                            break
                    
                    if not endpoint_name and endpoints:
                        endpoint_name = endpoints[0]  # Берем первый доступный
                    
                    logger.info(f"[HUGGINGFACE_SPACES] Используем endpoint: {endpoint_name}")
                    
                    # Вызываем Space с параметрами
                    # Разные Spaces могут принимать параметры по-разному
                    loop = asyncio.get_event_loop()
                    
                    # Используем точные параметры согласно API /infer
                    randomize_seed = settings.get("randomize_seed", True)
                    
                    logger.info(f"[HUGGINGFACE_SPACES] Вызов с параметрами:")
                    logger.info(f"  prompt: {prompt}")
                    logger.info(f"  negative_prompt: {negative_prompt or ''}")
                    logger.info(f"  seed: {seed if seed is not None else 0}")
                    logger.info(f"  randomize_seed: {randomize_seed}")
                    logger.info(f"  width: {width}")
                    logger.info(f"  height: {height}")
                    logger.info(f"  guidance_scale: {guidance_scale}")
                    logger.info(f"  num_inference_steps: {num_inference_steps}")
                    
                    # Создаем функцию для вызова с обработкой таймаутов
                    def gradio_predict_with_timeout():
                        try:
                            import socket
                            socket.setdefaulttimeout(180)  # 3 минуты для генерации
                            
                            return self.gradio_client.predict(
                                prompt,
                                negative_prompt or "",
                                seed if seed is not None else 0,
                                randomize_seed,
                                width,
                                height,
                                guidance_scale,
                                num_inference_steps,
                                api_name="/infer"
                            )
                        finally:
                            socket.setdefaulttimeout(None)
                    
                    # Устанавливаем увеличенный таймаут для executor (4 минуты)
                    result = await asyncio.wait_for(
                        loop.run_in_executor(None, gradio_predict_with_timeout),
                        timeout=240
                    )
                    
                    logger.info(f"[HUGGINGFACE_SPACES] Результат от Space: {type(result)} - {result}")
                    
                    # Если успешно - выходим из цикла
                    logger.info(f"[HUGGINGFACE_SPACES] Генерация успешна с попытки {attempt + 1}")
                    break
                    
                except Exception as e:
                    error_msg = str(e).lower()
                    if "timeout" in error_msg or "busy" in error_msg or "queue" in error_msg:
                        if attempt < max_retries - 1:
                            logger.warning(f"[HUGGINGFACE_SPACES] Таймаут/занят (попытка {attempt + 1}). Ждем {retry_delay}с и повторяем...")
                            if progress_callback:
                                await progress_callback(20 + (attempt * 20))
                            await asyncio.sleep(retry_delay)
                            continue
                        else:
                            logger.error(f"[HUGGINGFACE_SPACES] Все {max_retries} попытки исчерпаны")
                            raise
                    else:
                        # Если это не таймаут - не повторяем
                        logger.error(f"[HUGGINGFACE_SPACES] Ошибка не связана с таймаутом: {e}")
                        raise
            
            if progress_callback:
                await progress_callback(80)
            
            # Обрабатываем результат
            image_path = await self._process_space_result(result)
            
            if progress_callback:
                await progress_callback(100)
                
            if image_path:
                logger.info(f"Изображение успешно сгенерировано через HuggingFace Space: {image_path}")
                return image_path
            
            return None
            
        except Exception as e:
            logger.error(f"[IMG_GEN_ERROR] Ошибка в HuggingFaceSpacesAPI: {e}", exc_info=True)
            return None
    
    async def _process_space_result(self, result) -> Optional[str]:
        """Обрабатывает результат от Space и сохраняет изображение"""
        try:
            logger.info(f"[HUGGINGFACE_SPACES] Обработка результата: {type(result)}")
            logger.info(f"[HUGGINGFACE_SPACES] Содержимое результата: {result}")
            
            # Результат может быть в разных форматах в зависимости от Space
            image_data = None
            
            if isinstance(result, dict):
                # Новый формат: dict с path, url и другими полями
                logger.info(f"[HUGGINGFACE_SPACES] Результат в формате dict: {result.keys()}")
                
                # Сначала пробуем извлечь путь к файлу
                if 'path' in result and result['path']:
                    image_path = result['path']
                    logger.info(f"[HUGGINGFACE_SPACES] Найден path в результате: {image_path}")
                    if os.path.exists(image_path):
                        return await self._copy_image_file(image_path)
                    else:
                        logger.warning(f"[HUGGINGFACE_SPACES] Файл по пути не существует (это нормально для удаленных Spaces): {image_path}")
                
                # Если локальный путь недоступен, пробуем URL
                if 'url' in result and result['url']:
                    url = result['url']
                    logger.info(f"[HUGGINGFACE_SPACES] Найден URL в результате: {url}")
                    # Скачиваем изображение по URL
                    return await self._download_image_from_url(url)
                
                # Если нет URL, пробуем несколько способов получения файла
                elif 'path' in result and result['path']:
                    image_path = result['path']
                    logger.info(f"[HUGGINGFACE_SPACES] Попытка получить файл: {image_path}")
                    
                    # Способ 1: Используем встроенные методы gradio_client
                    try:
                        logger.info(f"[HUGGINGFACE_SPACES] Попытка получить файл через gradio_client...")
                        if hasattr(self.gradio_client, 'file'):
                            file_data = self.gradio_client.file(image_path)
                            if file_data:
                                logger.info(f"[HUGGINGFACE_SPACES] Файл получен через gradio_client.file()")
                                return await self._copy_image_file(file_data)
                    except Exception as e:
                        logger.warning(f"[HUGGINGFACE_SPACES] Метод gradio_client.file() не сработал: {e}")
                    
                    # Способ 2: Используем правильный формат URL для HuggingFace Spaces
                    space_base_url = f"https://{self.space_url.replace('/', '-')}.hf.space"
                    
                    # Варианты URL для новых версий Gradio  
                    file_urls = [
                        f"{space_base_url}/file{image_path}",  # Новый формат без =
                        f"{space_base_url}/file={image_path}",  # Старый формат с =
                        f"{space_base_url}/gradio_api/file{image_path}",  # Gradio API без =
                        f"{space_base_url}/gradio_api/file={image_path}",  # Gradio API с =
                        image_path  # Иногда path уже содержит полный URL
                    ]
                    
                    # Пробуем все варианты URL
                    for i, file_url in enumerate(file_urls):
                        try:
                            logger.info(f"[HUGGINGFACE_SPACES] Попытка {i+1}/{len(file_urls)}: {file_url}")
                            
                            # Проверяем, является ли путь уже полным URL
                            if file_url.startswith('http'):
                                return await self._download_image_from_url(file_url)
                            elif i == len(file_urls) - 1:  # Последняя попытка - трактуем как URL
                                return await self._download_image_from_url(f"https:{image_path}" if image_path.startswith('//') else image_path)
                            else:
                                return await self._download_image_from_url(file_url)
                                
                        except Exception as e:
                            logger.warning(f"[HUGGINGFACE_SPACES] URL {i+1} не сработал: {e}")
                            continue
                    
                    # Если все URL не сработали, пробуем специальные методы gradio_client
                    logger.error(f"[HUGGINGFACE_SPACES] Все URL варианты провалились")
                    try:
                        logger.info(f"[HUGGINGFACE_SPACES] Финальная попытка через внутренние методы gradio_client...")
                        
                        # Метод 1: Стандартный download
                        if hasattr(self.gradio_client, 'download'):
                            logger.info(f"[HUGGINGFACE_SPACES] Пробуем gradio_client.download()")
                            downloaded_path = self.gradio_client.download(image_path)
                            if downloaded_path and os.path.exists(downloaded_path):
                                logger.info(f"[HUGGINGFACE_SPACES] Успешно скачано через download(): {downloaded_path}")
                                return await self._copy_image_file(downloaded_path)
                        
                        # Метод 2: Прямое обращение к internal API
                        try:
                            logger.info(f"[HUGGINGFACE_SPACES] Пробуем прямое обращение к internal API...")
                            # Используем внутренние методы gradio для получения файла
                            import tempfile
                            import requests
                            
                            # Формируем специальный URL для internal API
                            internal_url = f"https://{self.space_url.replace('/', '-')}.hf.space/file{image_path}"
                            logger.info(f"[HUGGINGFACE_SPACES] Пробуем internal URL: {internal_url}")
                            
                            response = requests.get(internal_url, timeout=30)
                            if response.status_code == 200:
                                # Сохраняем во временный файл
                                with tempfile.NamedTemporaryFile(delete=False, suffix='.webp') as tmp_file:
                                    tmp_file.write(response.content)
                                    temp_path = tmp_file.name
                                
                                logger.info(f"[HUGGINGFACE_SPACES] Успешно скачано через internal API: {temp_path}")
                                result = await self._copy_image_file(temp_path)
                                
                                # Удаляем временный файл
                                try:
                                    os.unlink(temp_path)
                                except:
                                    pass
                                
                                if result:
                                    return result
                            else:
                                logger.warning(f"[HUGGINGFACE_SPACES] Internal API вернул код: {response.status_code}")
                        
                        except Exception as internal_e:
                            logger.warning(f"[HUGGINGFACE_SPACES] Internal API не сработал: {internal_e}")
                        
                        # Метод 3: Последняя попытка - прямое чтение файла из результата
                        logger.info(f"[HUGGINGFACE_SPACES] Критическая попытка - ищем альтернативные поля в результате...")
                        
                        return None
                        
                    except Exception as final_e:
                        logger.error(f"[HUGGINGFACE_SPACES] Все финальные попытки провалились: {final_e}")
                        return None
                
                else:
                    logger.error(f"[HUGGINGFACE_SPACES] В dict результате нет доступных 'path' или 'url': {result}")
                    return None
            
            elif isinstance(result, str):
                # Если результат - это путь к файлу
                if os.path.exists(result):
                    image_data = result
                else:
                    logger.error(f"[HUGGINGFACE_SPACES] Файл не найден: {result}")
                    return None
            
            elif isinstance(result, (list, tuple)) and len(result) > 0:
                # Если результат - это список/кортеж, изображение обычно первый элемент
                image_data = result[0]
                logger.info(f"[HUGGINGFACE_SPACES] Извлечен первый элемент из результата: {type(image_data)}")
                # Рекурсивно обрабатываем первый элемент
                return await self._process_space_result(image_data)
            
            else:
                # Пробуем использовать результат как есть
                image_data = result
            
            if isinstance(image_data, str) and os.path.exists(image_data):
                # Если это путь к существующему файлу, копируем его в нашу директорию
                return await self._copy_image_file(image_data)
            
            elif hasattr(image_data, 'save'):
                # Если это PIL Image
                return await self._save_pil_image(image_data)
            
            else:
                logger.error(f"[HUGGINGFACE_SPACES] Неподдерживаемый тип результата: {type(image_data)}")
                return None
                
        except Exception as e:
            logger.error(f"[HUGGINGFACE_SPACES] Ошибка при обработке результата: {e}")
            return None
    
    async def _copy_image_file(self, source_path: str) -> Optional[str]:
        """Копирует изображение из временного файла в нашу директорию"""
        try:
            # Создаем уникальное имя файла
            image_id = str(uuid.uuid4())
            filename = f"hf_spaces_generated_{image_id}.png"
            
            # Путь для сохранения
            images_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images", "generated")
            os.makedirs(images_dir, exist_ok=True)
            
            filepath = os.path.join(images_dir, filename)
            
            # Копируем файл
            import shutil
            shutil.copy2(source_path, filepath)
            
            logger.info(f"Изображение скопировано: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Ошибка при копировании изображения: {e}")
            return None
    
    async def _download_gradio_temp_file(self, temp_path: str) -> Optional[str]:
        """Скачивает временный файл через правильно сформированный URL"""
        try:
            logger.info(f"[HUGGINGFACE_SPACES] Скачивание временного файла: {temp_path}")
            
            # Формируем правильный URL для скачивания из Gradio Space
            space_base_url = f"https://{self.space_url.replace('/', '-')}.hf.space"
            file_url = f"{space_base_url}/gradio_api/file={temp_path}"
            
            logger.info(f"[HUGGINGFACE_SPACES] Пробуем URL: {file_url}")
            
            return await self._download_image_from_url(file_url)
                
        except Exception as e:
            logger.error(f"Ошибка при скачивании временного файла: {e}")
            return None
    
    async def _download_image_from_url(self, url: str) -> Optional[str]:
        """Скачивает изображение по URL и сохраняет его"""
        try:
            logger.info(f"[HUGGINGFACE_SPACES] Скачивание изображения по URL: {url}")
            
            if httpx is None:
                logger.error("httpx не установлен. Установите: pip install httpx")
                return None
            
            # Скачиваем изображение с увеличенным таймаутом
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()
                
                # Определяем расширение файла из Content-Type или URL
                content_type = response.headers.get('content-type', '').lower()
                if 'webp' in content_type or url.endswith('.webp'):
                    extension = 'webp'
                elif 'jpeg' in content_type or 'jpg' in content_type or url.endswith('.jpg') or url.endswith('.jpeg'):
                    extension = 'jpg'
                else:
                    extension = 'png'  # По умолчанию PNG
                
                # Создаем уникальное имя файла
                image_id = str(uuid.uuid4())
                filename = f"hf_spaces_generated_{image_id}.{extension}"
                
                # Путь для сохранения
                images_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images", "generated")
                os.makedirs(images_dir, exist_ok=True)
                
                filepath = os.path.join(images_dir, filename)
                
                # Сохраняем содержимое
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                logger.info(f"Изображение скачано и сохранено: {filepath}")
                logger.info(f"Размер файла: {len(response.content)} байт")
                logger.info(f"Content-Type: {content_type}")
                return filepath
                
        except Exception as e:
            logger.error(f"Ошибка при скачивании изображения: {e}")
            return None
    
    async def _save_pil_image(self, pil_image) -> Optional[str]:
        """Сохраняет PIL изображение и возвращает путь к файлу"""
        try:
            # Создаем уникальное имя файла
            image_id = str(uuid.uuid4())
            filename = f"hf_spaces_generated_{image_id}.png"
            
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
