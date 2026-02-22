"""
Shared services module - единые экземпляры сервисов для бота и API
"""
import logging
from ai_service import AIService

logger = logging.getLogger(__name__)

# Глобальные единые экземпляры сервисов
_ai_service_instance = None
_image_service_instance = None
_events_generator_instance = None
_events_manager_instance = None

def get_ai_service() -> AIService:
    """Получить единый экземпляр AIService (singleton pattern)."""
    global _ai_service_instance
    
    if _ai_service_instance is None:
        logger.info("Создание единого экземпляра AIService...")
        _ai_service_instance = AIService()
        
        # Добавляем image_service к ai_service
        _ai_service_instance.image_service = get_image_service()
        
        logger.info("✅ Единый экземпляр AIService создан")
    
    return _ai_service_instance

def get_image_service():
    """Получить единый экземпляр AIImageService (singleton pattern)."""
    global _image_service_instance
    
    if _image_service_instance is None:
        logger.info("Создание единого экземпляра AIImageService...")
        from image_service import AIImageService
        _image_service_instance = AIImageService()
        logger.info("✅ Единый экземпляр AIImageService создан")
    
    return _image_service_instance

def get_events_generator():
    """Получить единый экземпляр EventsGenerator (singleton pattern)."""
    global _events_generator_instance
    
    if _events_generator_instance is None:
        logger.info("Создание единого экземпляра EventsGenerator...")
        from events_system.events_generator import EventsGenerator
        _events_generator_instance = EventsGenerator()
        logger.info("✅ Единый экземпляр EventsGenerator создан")
    
    return _events_generator_instance

def get_events_manager():
    """Получить единый экземпляр EventsManager (singleton pattern)."""
    global _events_manager_instance
    
    if _events_manager_instance is None:
        logger.info("Создание единого экземпляра EventsManager...")
        from events_system.events_manager import EventsManager
        _events_manager_instance = EventsManager()
        logger.info("✅ Единый экземпляр EventsManager создан")
    
    return _events_manager_instance

async def close_ai_service():
    """Закрыть AI service."""
    global _ai_service_instance
    
    if _ai_service_instance is not None:
        await _ai_service_instance.close()
        _ai_service_instance = None
        logger.info("✅ AIService закрыт")
