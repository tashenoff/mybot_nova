
import httpx
import logging
import re
import tempfile
import os
from typing import Optional, Dict
from io import BytesIO

logger = logging.getLogger(__name__)

async def generate_audio_from_text(text: str, character_voice: Optional[Dict]) -> Optional[bytes]:
    """
    Генерирует аудио из текста, используя Minimax Speech-02-HD через Replicate API.

    Args:
        text: Текст для озвучки.
        character_voice: Словарь с настройками голоса персонажа, 
                         включая 'voice_id', 'emotion', 'speed', 'pitch'.

    Returns:
        Аудио контент в виде байтов или None в случае ошибки.
    """
    if not character_voice:
        logger.warning("Настройки голоса не заданы. Озвучка пропущена.")
        return None

    # Очищаем текст от markdown и HTML тегов
    text_for_speech = re.sub(r'<[^>]+>|\n|\*|\[IMG:.*?\]|`[^`]*`|_[^_]*_|\*\*[^*]*\*\*', '', text).strip()
    if not text_for_speech:
        logger.info("Текст для озвучки пуст после очистки. Пропуск.")
        return None

    # Ограничиваем длину текста (Minimax лимит 5000 символов)
    if len(text_for_speech) > 5000:
        text_for_speech = text_for_speech[:4950] + "..."
        logger.info(f"Текст обрезан до 5000 символов для TTS")

    # Получаем AI сервис из контекста (это может потребовать рефакторинга)
    # Пока что создадим TTS сервис напрямую
    try:
        from config import REPLICATE_API_TOKEN
        if not REPLICATE_API_TOKEN:
            logger.warning("REPLICATE_API_TOKEN не найден. Озвучка пропущена.")
            return None

        from ai_service_modules.text_to_speech import TextToSpeechService
        tts_service = TextToSpeechService(REPLICATE_API_TOKEN)

        # Извлекаем параметры из настроек персонажа
        voice_id = character_voice.get("voice_id", "Wise_Woman")
        emotion = character_voice.get("emotion", "auto")
        speed = character_voice.get("speed", 1.0)
        pitch = character_voice.get("pitch", 0)

        logger.info(f"[TTS_HANDLER] Генерируем речь: голос={voice_id}, эмоция={emotion}, текст='{text_for_speech[:50]}...'")

        # Генерируем аудио
        audio_url = await tts_service.synthesize_speech(
            text=text_for_speech,
            voice_id=voice_id,
            emotion=emotion,
            speed=speed,
            pitch=pitch
        )

        if not audio_url:
            logger.error("Не удалось получить URL аудио от TTS сервиса")
            await tts_service.close()
            return None

        # Скачиваем аудио файл
        async with httpx.AsyncClient(timeout=60.0) as client:
            audio_response = await client.get(audio_url, follow_redirects=True)
            
            if audio_response.status_code == 200:
                logger.info(f"[TTS_HANDLER] Аудио успешно скачано, размер: {len(audio_response.content)} байт")
                await tts_service.close()
                return audio_response.content
            else:
                logger.error(f"Ошибка при скачивании аудио: {audio_response.status_code}")
                await tts_service.close()
                return None

    except Exception as e:
        logger.error(f"Ошибка при генерации аудио через TTS: {e}", exc_info=True)
        return None
