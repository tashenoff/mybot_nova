"""
Text-to-Speech Service using Minimax Speech-02-HD
Provides voice synthesis capabilities for converting text to speech.
"""
import asyncio
import logging
import tempfile
import os
from typing import Dict, Optional, Callable
import httpx

from .base_api_client import BaseAPIClient

logger = logging.getLogger(__name__)


class TextToSpeechService(BaseAPIClient):
    """Service for text-to-speech using Minimax Speech-02-HD"""
    
    def __init__(self, api_token: str):
        # Replicate API endpoint
        super().__init__("https://api.replicate.com/v1", api_token)
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        # Minimax Speech-02-HD model on Replicate
        self.tts_model = "minimax/speech-02-hd"
        
        # Default settings for high-quality voice synthesis
        self.default_settings = {
            "voice_id": "Wise_Woman",  # По умолчанию используем Wise_Woman
            "speed": 1.0,              # Нормальная скорость
            "volume": 1.0,             # Нормальная громкость
            "pitch": 0,                # Нормальная высота тона
            "emotion": "auto",         # Автоопределение эмоций
            "sample_rate": 32000,      # Высокое качество
            "bitrate": 128000,         # Высокое качество
            "channel": "mono",         # Моно для экономии места
            "language_boost": "None",  # Без усиления языка
            "english_normalization": False  # Без нормализации для русского
        }
        
        # Допустимые эмоции согласно API
        self.valid_emotions = [
            "auto", "neutral", "happy", "sad", "angry", 
            "fearful", "disgusted", "surprised"
        ]
        
        logger.info(f"[TTS] Инициализирован сервис TTS с моделью: {self.tts_model}")

    def _prepare_headers(self) -> Dict[str, str]:
        """Prepare headers for Replicate API requests."""
        return self.headers

    async def synthesize_speech(
        self,
        text: str,
        voice_id: Optional[str] = None,
        emotion: Optional[str] = None,
        speed: Optional[float] = None,
        pitch: Optional[int] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Synthesize speech from text using Minimax Speech-02-HD
        
        Args:
            text: Text to convert to speech (max 5000 characters)
            voice_id: Voice ID to use (default: Wise_Woman)
            emotion: Emotion for speech (auto, neutral, happy, sad, angry, etc.)
            speed: Speech speed (0.5-2.0, default: 1.0)
            pitch: Speech pitch (-12 to +12, default: 0)
            progress_callback: Callback function for progress updates
            
        Returns:
            URL to generated audio file or None if failed
        """
        
        try:
            if progress_callback:
                await progress_callback(10)
            
            # Validate text length
            if len(text) > 5000:
                logger.warning(f"[TTS] Текст слишком длинный ({len(text)} символов), обрезаем до 5000")
                text = text[:5000] + "..."
            
            if not text.strip():
                logger.error("[TTS] Пустой текст для синтеза")
                return None
            
            # Validate and prepare emotion
            final_emotion = emotion or self.default_settings["emotion"]
            if final_emotion not in self.valid_emotions:
                logger.warning(f"[TTS] Невалидная эмоция '{final_emotion}', используем 'auto'")
                final_emotion = "auto"

            # Prepare input data
            input_data = {
                "text": text,
                "voice_id": voice_id or self.default_settings["voice_id"],
                "speed": speed if speed is not None else self.default_settings["speed"],
                "volume": self.default_settings["volume"],
                "pitch": pitch if pitch is not None else self.default_settings["pitch"],
                "emotion": final_emotion,
                "sample_rate": self.default_settings["sample_rate"],
                "bitrate": self.default_settings["bitrate"],
                "channel": self.default_settings["channel"],
                "language_boost": self.default_settings["language_boost"],
                "english_normalization": self.default_settings["english_normalization"]
            }
            
            # Prepare prediction data
            prediction_data = {
                "input": input_data
            }
            
            logger.info(f"[TTS] === НАЧАЛО СИНТЕЗА РЕЧИ ===")
            logger.info(f"[TTS] Текст: {text[:100]}...")
            logger.info(f"[TTS] Голос: {input_data['voice_id']}")
            logger.info(f"[TTS] Эмоция: {input_data['emotion']}")
            logger.info(f"[TTS] Символов: {len(text)} (токенов: {len(text)})")
            logger.info(f"[TTS] === ОТПРАВКА ЗАПРОСА ===")
            
            if progress_callback:
                await progress_callback(20)
            
            # Create prediction
            prediction_response = await self._create_prediction(prediction_data)
            if not prediction_response:
                return None
                
            prediction_id = prediction_response.get("id")
            if not prediction_id:
                logger.error("[TTS] Не получен ID prediction")
                return None
                
            logger.info(f"[TTS] Создан prediction с ID: {prediction_id}")
            
            if progress_callback:
                await progress_callback(30)
            
            # Wait for prediction to complete
            result = await self._wait_for_prediction(prediction_id, progress_callback)
            
            if result and result.get("status") == "succeeded":
                output = result.get("output")
                if output:
                    if progress_callback:
                        await progress_callback(100)
                    
                    audio_url = output if isinstance(output, str) else str(output)
                    logger.info(f"[TTS] Синтез речи успешно завершен")
                    logger.info(f"[TTS] URL аудио: {audio_url}")
                    
                    return audio_url
                else:
                    logger.error("[TTS] Пустой результат синтеза")
            else:
                error = result.get("error") if result else "Неизвестная ошибка"
                logger.error(f"[TTS] Ошибка синтеза речи: {error}")
            
            return None
            
        except Exception as e:
            logger.error(f"[TTS] Ошибка в процессе синтеза речи: {e}", exc_info=True)
            return None

    async def synthesize_character_speech(
        self,
        text: str,
        character_name: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """
        Synthesize speech for character with appropriate voice and emotion
        
        Args:
            text: Text to convert to speech
            character_name: Character name for voice selection
            progress_callback: Progress callback function
            
        Returns:
            URL to generated audio file or None if failed
        """
        
        try:
            # Select voice and emotion based on character
            voice_settings = self._get_character_voice_settings(character_name)
            
            return await self.synthesize_speech(
                text=text,
                voice_id=voice_settings["voice_id"],
                emotion=voice_settings["emotion"],
                speed=voice_settings.get("speed"),
                pitch=voice_settings.get("pitch"),
                progress_callback=progress_callback
            )
            
        except Exception as e:
            logger.error(f"[TTS] Ошибка синтеза речи персонажа: {e}")
            return None

    def _get_character_voice_settings(self, character_name: Optional[str]) -> Dict:
        """Get voice settings for specific character"""
        
        # Mapping of characters to voice settings
        character_voices = {
            "venice": {
                "voice_id": "Wise_Woman",
                "emotion": "calm",
                "speed": 0.9,
                "pitch": 0
            },
            "ayako_minami": {
                "voice_id": "Sweet_Girl_2",
                "emotion": "happy",
                "speed": 1.1,
                "pitch": 2
            },
            "tiktok_alt_girl": {
                "voice_id": "Lively_Girl",
                "emotion": "excited",
                "speed": 1.2,
                "pitch": 1
            },
            "gamer_streamer": {
                "voice_id": "Exuberant_Girl",
                "emotion": "energetic",
                "speed": 1.1,
                "pitch": 0
            },
            "teacher": {
                "voice_id": "Elegant_Man",
                "emotion": "calm",
                "speed": 0.9,
                "pitch": 0
            },
            "yume_dream_geisha": {
                "voice_id": "Lovely_Girl",
                "emotion": "serene",
                "speed": 0.8,
                "pitch": 1
            }
        }
        
        # Default to Wise_Woman if character not found
        if not character_name or character_name.lower() not in character_voices:
            return {
                "voice_id": "Wise_Woman",
                "emotion": "auto",
                "speed": 1.0,
                "pitch": 0
            }
        
        return character_voices[character_name.lower()]

    async def _create_prediction(self, prediction_data: Dict) -> Optional[Dict]:
        """Create prediction in Replicate"""
        try:
            url = f"{self.api_url}/models/{self.tts_model}/predictions"
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    url, 
                    json=prediction_data, 
                    headers=self.headers
                )
                
                if response.status_code == 201:
                    result = response.json()
                    logger.info(f"[TTS] Prediction создан успешно")
                    return result
                else:
                    logger.error(f"[TTS] Ошибка создания prediction: {response.status_code} - {response.text}")
                    return None
                    
        except Exception as e:
            logger.error(f"[TTS] Ошибка при создании prediction: {e}")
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
                        
                        logger.info(f"[TTS] Prediction статус: {status}")
                        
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
                            logger.warning(f"[TTS] Неизвестный статус: {status}")
                            await asyncio.sleep(5)
                            attempt += 1
                    else:
                        logger.error(f"[TTS] Ошибка получения статуса: {response.status_code}")
                        await asyncio.sleep(5)
                        attempt += 1
                        
            except Exception as e:
                logger.error(f"[TTS] Ошибка при проверке статуса: {e}")
                await asyncio.sleep(5)
                attempt += 1
        
        logger.error(f"[TTS] Таймаут ожидания prediction {prediction_id}")
        return None

    async def get_available_voices(self) -> Dict[str, list]:
        """Get list of available voices grouped by language"""
        
        # Based on documentation - system voice IDs
        voices = {
            "english": [
                "Wise_Woman", "Friendly_Person", "Inspirational_girl", "Deep_Voice_Man",
                "Calm_Woman", "Casual_Guy", "Lively_Girl", "Patient_Man", "Young_Knight",
                "Determined_Man", "Lovely_Girl", "Decent_Boy", "Imposing_Manner",
                "Elegant_Man", "Sweet_Girl_2", "Exuberant_Girl"
            ],
            "russian": [
                # Russian voices would be added here if available
                "Wise_Woman"  # Default fallback
            ],
            "multilingual": [
                "Wise_Woman", "Friendly_Person", "Sweet_Girl_2", "Lovely_Girl"
            ]
        }
        
        return voices

    async def is_tts_available(self) -> bool:
        """Check if TTS service is available"""
        return True  # Minimax is always available on Replicate

    async def estimate_cost(self, text: str) -> float:
        """Estimate cost for TTS synthesis in USD"""
        # Minimax charges $0.10 per 1000 tokens (1 character = 1 token)
        tokens = len(text)
        cost = (tokens / 1000) * 0.10
        return round(cost, 4)

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
