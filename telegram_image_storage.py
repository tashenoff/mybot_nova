"""
Сервис для сохранения сгенерированных изображений в Telegram CDN
"""
import logging
from typing import Optional
from datetime import datetime
from telegram import Bot
from telegram.error import TelegramError

from config import TELEGRAM_TOKEN, IMAGE_STORAGE_CHANNEL_ID, ENABLE_IMAGE_STORAGE

logger = logging.getLogger(__name__)


class TelegramImageStorage:
    """Класс для работы с хранилищем изображений в Telegram"""
    
    def __init__(self):
        self.bot = Bot(token=TELEGRAM_TOKEN)
        self.channel_id = IMAGE_STORAGE_CHANNEL_ID
        self.enabled = ENABLE_IMAGE_STORAGE
        
        logger.info(f"TelegramImageStorage инициализирован. Enabled: {self.enabled}, Channel ID: {self.channel_id}")
    
    async def save_image(
        self, 
        image_url: str, 
        user_id: int, 
        character_id: str, 
        prompt: str,
        scene_id: Optional[str] = None,
        lewdness_level: int = 0
    ) -> Optional[str]:
        """
        Сохраняет изображение в Telegram канал и возвращает file_id
        
        Args:
            image_url: URL сгенерированного изображения
            user_id: ID пользователя
            character_id: ID персонажа
            prompt: Промпт для генерации
            scene_id: ID сцены (опционально)
            lewdness_level: Уровень откровенности (опционально)
            
        Returns:
            file_id изображения в Telegram или None при ошибке
        """
        if not self.enabled:
            logger.info("[TELEGRAM_STORAGE] Хранилище отключено")
            return None
        
        try:
            # Формируем caption с метаданными
            caption = self._format_caption(
                user_id=user_id,
                character_id=character_id,
                prompt=prompt,
                scene_id=scene_id,
                lewdness_level=lewdness_level
            )
            
            logger.info(f"[TELEGRAM_STORAGE] Отправка изображения в канал {self.channel_id}")
            logger.info(f"[TELEGRAM_STORAGE] Image URL: {image_url}")
            
            # Отправляем фото в канал
            sent_message = await self.bot.send_photo(
                chat_id=self.channel_id,
                photo=image_url,
                caption=caption
            )
            
            # Получаем file_id (берем максимальное разрешение)
            if sent_message.photo:
                file_id = sent_message.photo[-1].file_id
                message_id = sent_message.message_id
                
                logger.info(f"✅ [TELEGRAM_STORAGE] Изображение сохранено")
                logger.info(f"✅ [TELEGRAM_STORAGE] File ID: {file_id}")
                logger.info(f"✅ [TELEGRAM_STORAGE] Message ID: {message_id}")
                
                return file_id
            else:
                logger.error("[TELEGRAM_STORAGE] Отправленное сообщение не содержит фото")
                return None
                
        except TelegramError as e:
            logger.error(f"❌ [TELEGRAM_STORAGE] Telegram ошибка при сохранении: {e}")
            logger.error(f"❌ [TELEGRAM_STORAGE] Возможные причины:")
            logger.error(f"   - Бот не добавлен в канал")
            logger.error(f"   - У бота нет прав администратора")
            logger.error(f"   - Неверный ID канала: {self.channel_id}")
            return None
        except Exception as e:
            logger.error(f"❌ [TELEGRAM_STORAGE] Неожиданная ошибка: {e}", exc_info=True)
            return None
    
    async def get_file_url(self, file_id: str) -> Optional[str]:
        """
        Получает прямую ссылку на файл по file_id
        
        Args:
            file_id: Telegram file_id
            
        Returns:
            URL файла или None при ошибке
        """
        try:
            file = await self.bot.get_file(file_id)
            file_url = file.file_path
            
            # Формируем полный URL
            if not file_url.startswith('http'):
                file_url = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}/{file_url}"
            
            logger.info(f"[TELEGRAM_STORAGE] Получен URL для file_id {file_id}")
            return file_url
            
        except Exception as e:
            logger.error(f"❌ [TELEGRAM_STORAGE] Ошибка получения URL для {file_id}: {e}")
            return None
    
    async def test_connection(self) -> bool:
        """
        Тестирует доступ к каналу хранилища
        
        Returns:
            True если бот имеет доступ к каналу
        """
        try:
            # Пытаемся получить информацию о канале
            chat = await self.bot.get_chat(chat_id=self.channel_id)
            
            logger.info(f"✅ [TELEGRAM_STORAGE] Доступ к каналу подтвержден")
            logger.info(f"✅ [TELEGRAM_STORAGE] Название: {chat.title}")
            logger.info(f"✅ [TELEGRAM_STORAGE] Тип: {chat.type}")
            logger.info(f"✅ [TELEGRAM_STORAGE] ID: {chat.id}")
            
            # Для каналов проверяем администраторов
            try:
                admins = await self.bot.get_chat_administrators(chat_id=self.channel_id)
                bot_info = await self.bot.get_me()
                
                bot_is_admin = any(admin.user.id == bot_info.id for admin in admins)
                
                if bot_is_admin:
                    logger.info(f"✅ [TELEGRAM_STORAGE] Бот является администратором")
                else:
                    logger.warning(f"⚠️ [TELEGRAM_STORAGE] Бот НЕ является администратором!")
                    logger.warning(f"⚠️ [TELEGRAM_STORAGE] Добавьте бота в администраторы канала")
                    return False
                    
            except Exception as admin_error:
                logger.warning(f"⚠️ [TELEGRAM_STORAGE] Не удалось проверить права: {admin_error}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ [TELEGRAM_STORAGE] Ошибка доступа к каналу: {e}")
            return False
    
    def _format_caption(
        self, 
        user_id: int, 
        character_id: str, 
        prompt: str,
        scene_id: Optional[str] = None,
        lewdness_level: int = 0
    ) -> str:
        """
        Форматирует caption для сохраняемого изображения
        
        Args:
            user_id: ID пользователя
            character_id: ID персонажа
            prompt: Промпт
            scene_id: ID сцены
            lewdness_level: Уровень откровенности
            
        Returns:
            Отформатированный caption
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        caption_parts = [
            # f"👤 User: {user_id}",  # Скрыто для конфиденциальности
            f"🎭 Character: {character_id}",
            f"📅 Date: {timestamp}"
        ]
        
        # if scene_id:
        #     caption_parts.append(f"🎬 Scene: {scene_id}")
        
        if lewdness_level > 0:
            caption_parts.append(f"🔥 Lewdness: {lewdness_level}")
        
        # Промпт закомментирован для конфиденциальности
        # prompt_preview = prompt[:100] + "..." if len(prompt) > 100 else prompt
        # caption_parts.append(f"📝 Prompt: {prompt_preview}")
        
        return "\n".join(caption_parts)


# Глобальный экземпляр сервиса
telegram_storage = TelegramImageStorage()
