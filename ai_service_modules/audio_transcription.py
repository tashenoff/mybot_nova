"""
Audio Transcription Service using Replicate API with OpenAI GPT-4o
Provides audio transcription capabilities for voice messages and audio files.
"""
import asyncio
import logging
import os
import uuid
import base64
from typing import Dict, Optional, Callable, Union
import httpx

from .base_api_client import BaseAPIClient

logger = logging.getLogger(__name__)


class AudioTranscriptionService(BaseAPIClient):
    """Service for audio transcription using Replicate API with OpenAI GPT-4o"""
    
    def __init__(self, api_token: str):
        # Replicate API endpoint
        super().__init__("https://api.replicate.com/v1", api_token)
        self.api_token = api_token  # Сохраняем токен для Files API
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        # GPT-4o transcription model on Replicate
        self.transcription_model = "openai/gpt-4o-transcribe"
        
        logger.info(f"[TRANSCRIPTION] Инициализирован сервис транскрипции с моделью: {self.transcription_model}")

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare headers for Replicate API requests."""
        return self.headers

    def _convert_file_to_data_url(self, file_path: str) -> str:
        """Convert local file to data URL format for Replicate API"""
        try:
            # Determine MIME type based on file extension
            file_extension = os.path.splitext(file_path)[1].lower()
            mime_type_map = {
                '.ogg': 'audio/ogg',
                '.mp3': 'audio/mpeg',
                '.wav': 'audio/wav',
                '.m4a': 'audio/mp4',
                '.mp4': 'audio/mp4',
                '.webm': 'audio/webm',
                '.flac': 'audio/flac'
            }
            mime_type = mime_type_map.get(file_extension, 'audio/ogg')
            
            # Read file and encode to base64
            with open(file_path, 'rb') as audio_file:
                audio_data = audio_file.read()
                base64_data = base64.b64encode(audio_data).decode('utf-8')
            
            # Create data URL
            data_url = f"data:{mime_type};base64,{base64_data}"
            logger.info(f"[TRANSCRIPTION] Конвертирован файл {file_path} в data URL (размер: {len(audio_data)} байт)")
            
            return data_url
            
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка конвертации файла в data URL: {e}")
            raise

    async def transcribe_audio(
        self,
        audio_file_path: str,
        language: Optional[str] = None,
        response_format: str = "text",
        temperature: float = 0.0,
        timestamp_granularities: Optional[list] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[Dict]:
        """
        Transcribe audio file using GPT-4o through Replicate API
        
        Args:
            audio_file_path: Path to audio file (local or URL)
            language: Language code (e.g., 'ru', 'en'). Auto-detect if None
            response_format: Output format ('text', 'json', 'verbose_json')
            temperature: Sampling temperature (0.0-1.0)
            timestamp_granularities: List of timestamp types ['word', 'segment']
            progress_callback: Callback function for progress updates
            
        Returns:
            Dict with transcription result or None if failed
        """
        
        try:
            if progress_callback:
                await progress_callback(10)
            
            # Upload file to Replicate Files API and get download URL
            if not audio_file_path.startswith(('http://', 'https://')):
                logger.info(f"[TRANSCRIPTION] Загружаем файл через Files API: {audio_file_path}")
                try:
                    download_url = await self._get_file_download_url(audio_file_path)
                    if download_url:
                        audio_file_path = download_url
                        logger.info(f"[TRANSCRIPTION] Получен download URL: {download_url}")
                    else:
                        logger.error(f"[TRANSCRIPTION] Не удалось получить download URL")
                        return None
                except Exception as e:
                    logger.error(f"[TRANSCRIPTION] Ошибка загрузки файла: {e}")
                    return None
            
            # Prepare input data точно как в примерах документации
            input_data = {
                "audio_file": audio_file_path,
                "temperature": temperature
            }
            
            # Add optional parameters согласно примерам
            if language:
                input_data["language"] = language
                logger.info(f"[TRANSCRIPTION] Установлен язык: {language}")
            
            # Prepare prediction data для Replicate API согласно документации
            prediction_data = {
                "input": input_data
            }
            
            logger.info(f"[TRANSCRIPTION] === НАЧАЛО ТРАНСКРИПЦИИ ===")
            logger.info(f"[TRANSCRIPTION] Аудио файл: {audio_file_path[:100]}...")
            logger.info(f"[TRANSCRIPTION] Язык: {language}")
            logger.info(f"[TRANSCRIPTION] Температура: {temperature}")
            logger.info(f"[TRANSCRIPTION] === ОТПРАВКА ЗАПРОСА ===")
            
            if progress_callback:
                await progress_callback(20)
            
            # Create prediction
            prediction_response = await self._create_prediction(prediction_data)
            if not prediction_response:
                return None
                
            prediction_id = prediction_response.get("id")
            if not prediction_id:
                logger.error("[TRANSCRIPTION] Не получен ID prediction")
                return None
                
            logger.info(f"[TRANSCRIPTION] Создан prediction с ID: {prediction_id}")
            
            if progress_callback:
                await progress_callback(30)
            
            # Wait for prediction to complete
            result = await self._wait_for_prediction(prediction_id, progress_callback)
            
            if result and result.get("status") == "succeeded":
                output = result.get("output")
                if output:
                    if progress_callback:
                        await progress_callback(100)
                    
                    logger.info(f"[TRANSCRIPTION] Транскрипция успешно завершена")
                    logger.info(f"[TRANSCRIPTION] Результат: {str(output)[:200]}...")
                    
                    return {
                        "success": True,
                        "transcription": output,
                        "prediction_id": prediction_id,
                        "format": response_format
                    }
                else:
                    logger.error("[TRANSCRIPTION] Пустой результат транскрипции")
            else:
                error = result.get("error") if result else "Неизвестная ошибка"
                logger.error(f"[TRANSCRIPTION] Ошибка транскрипции: {error}")
            
            return None
            
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка в процессе транскрипции: {e}", exc_info=True)
            return None

    async def transcribe_voice_message(
        self,
        voice_file_path: str,
        user_language: str = "ru",
        include_timestamps: bool = False,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Transcribe voice message with simplified interface
        
        Args:
            voice_file_path: Path to voice message file
            user_language: User's language code
            include_timestamps: Whether to include timestamps
            progress_callback: Progress callback function
            
        Returns:
            Transcribed text or None if failed
        """
        
        try:
            # Determine response format and timestamp granularities
            response_format = "verbose_json" if include_timestamps else "text"
            timestamp_granularities = ["segment"] if include_timestamps else None
            
            result = await self.transcribe_audio(
                audio_file_path=voice_file_path,
                language=user_language,
                response_format=response_format,
                temperature=0.0,  # More deterministic for voice messages
                timestamp_granularities=timestamp_granularities,
                progress_callback=progress_callback
            )
            
            if result and result.get("success"):
                transcription = result.get("transcription")
                
                if response_format == "text":
                    # Simple text response
                    return transcription if isinstance(transcription, str) else str(transcription)
                else:
                    # JSON response with timestamps
                    if isinstance(transcription, dict):
                        text = transcription.get("text", "")
                        segments = transcription.get("segments", [])
                        
                        if include_timestamps and segments:
                            # Format with timestamps
                            formatted_text = ""
                            for segment in segments:
                                start = segment.get("start", 0)
                                end = segment.get("end", 0)
                                text_segment = segment.get("text", "")
                                formatted_text += f"[{start:.1f}s-{end:.1f}s] {text_segment}\n"
                            return formatted_text.strip()
                        else:
                            return text
                    else:
                        return str(transcription)
            
            return None
            
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка транскрипции голосового сообщения: {e}")
            return None

    async def _create_prediction(self, prediction_data: Dict) -> Optional[Dict]:
        """Create prediction in Replicate"""
        try:
            url = f"{self.api_url}/models/{self.transcription_model}/predictions"
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    url, 
                    json=prediction_data, 
                    headers=self.headers
                )
                
                if response.status_code == 201:
                    result = response.json()
                    logger.info(f"[TRANSCRIPTION] Prediction создан успешно")
                    return result
                else:
                    logger.error(f"[TRANSCRIPTION] Ошибка создания prediction: {response.status_code} - {response.text}")
                    return None
                    
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка при создании prediction: {e}")
            return None
    
    async def _wait_for_prediction(self, prediction_id: str, progress_callback: Optional[Callable] = None) -> Optional[Dict]:
        """Wait for prediction completion"""
        max_attempts = 60  # 5 minutes maximum (60 * 5 sec)
        attempt = 0
        
        while attempt < max_attempts:
            try:
                url = f"{self.api_url}/predictions/{prediction_id}"
                
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.get(url, headers=self.headers)
                    
                    if response.status_code == 200:
                        result = response.json()
                        status = result.get("status")
                        
                        logger.info(f"[TRANSCRIPTION] Prediction статус: {status}")
                        
                        if status in ["succeeded", "failed", "canceled"]:
                            return result
                        elif status in ["starting", "processing"]:
                            # Update progress
                            if progress_callback:
                                progress = min(30 + (attempt * 60 // max_attempts), 95)
                                await progress_callback(progress)
                            
                            # Wait 5 seconds before next check
                            await asyncio.sleep(5)
                            attempt += 1
                        else:
                            logger.warning(f"[TRANSCRIPTION] Неизвестный статус: {status}")
                            await asyncio.sleep(5)
                            attempt += 1
                    else:
                        logger.error(f"[TRANSCRIPTION] Ошибка получения статуса: {response.status_code}")
                        await asyncio.sleep(5)
                        attempt += 1
                        
            except Exception as e:
                logger.error(f"[TRANSCRIPTION] Ошибка при проверке статуса: {e}")
                await asyncio.sleep(5)
                attempt += 1
        
        logger.error(f"[TRANSCRIPTION] Таймаут ожидания prediction {prediction_id}")
        return None

    async def get_supported_formats(self) -> list:
        """Get list of supported audio formats"""
        # Based on OpenAI Whisper/GPT-4o supported formats
        return [
            "mp3", "mp4", "mpeg", "mpga", "m4a", "wav", "webm", "ogg", "oga", "flac"
        ]

    async def is_supported_format(self, file_path: str) -> bool:
        """Check if audio file format is supported"""
        if not file_path:
            return False
            
        file_extension = os.path.splitext(file_path)[1].lower().lstrip('.')
        supported_formats = await self.get_supported_formats()
        return file_extension in supported_formats

    async def _get_file_download_url(self, file_path: str) -> Optional[str]:
        """Upload file to Replicate Files API and get file URL"""
        try:
            # Upload file first
            file_info = await self._upload_file_to_replicate(file_path)
            if not file_info:
                return None
            
            # Извлекаем get URL из ответа
            urls = file_info.get('urls', {})
            get_url = urls.get('get')
            
            if get_url:
                logger.info(f"[TRANSCRIPTION] Используем get URL: {get_url}")
                return get_url
            else:
                logger.error(f"[TRANSCRIPTION] Нет get URL в ответе: {file_info}")
                return None
            
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка получения file URL: {e}")
            return None

    async def _upload_file_to_replicate(self, file_path: str) -> Optional[Dict]:
        """Upload local file to Replicate and get URL согласно документации"""
        try:
            url = f"{self.api_url}/files"
            
            # Prepare file for upload согласно документации
            file_name = os.path.basename(file_path)
            
            # Prepare headers (используем Token как в документации)
            headers = {"Authorization": f"Token {self.api_token}"}
            
            # Prepare multipart data согласно документации Files API
            with open(file_path, 'rb') as f:
                files = {
                    'content': (file_name, f, 'audio/ogg'),
                    'metadata': (None, '{}', 'application/json')
                }
                
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(url, headers=headers, files=files)
                    
                    if response.status_code in [200, 201]:
                        result = response.json()
                        logger.info(f"[TRANSCRIPTION] Файл успешно загружен: {result}")
                        
                        # Возвращаем полную информацию о файле
                        return result
                    else:
                        logger.error(f"[TRANSCRIPTION] Ошибка загрузки: {response.status_code} - {response.text}")
                        
        except Exception as e:
            logger.error(f"[TRANSCRIPTION] Ошибка при загрузке файла: {e}")
            
        return None

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
