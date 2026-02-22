"""
Скрипт для установки розового костюма горничной для пользователя 5507056144
"""
import asyncio
import sys
import os

# Добавляем путь к модулям
sys.path.append(os.path.dirname(__file__))

from clothing_system.clothing_db_service import clothing_db_service
from database import initialize_database
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def set_pink_maid_clothing():
    """Устанавливает розовый костюм горничной для пользователя"""
    
    # Инициализируем базу данных
    await initialize_database()
    
    # Устанавливаем одежду для конкретного пользователя
    test_user_id = 8317737559  # Конкретный пользователь
    character_id = "venice"  # Персонаж горничной
    clothing_item_id = "white_succubus"  # ID нового розового костюма
    
    try:
        # Проверяем текущий выбор
        current_selection = await clothing_db_service.get_user_clothing_selection(
            test_user_id, 
            character_id
        )
        
        logger.info(f"🔍 Текущий выбор одежды: {current_selection}")
        
        # Устанавливаем новую одежду
        success = await clothing_db_service.set_user_clothing_selection(
            test_user_id, 
            character_id,
            clothing_item_id
        )
        
        if success:
            logger.info(f"✅ Успешно установлен розовый костюм горничной:")
            logger.info(f"   👤 Пользователь: {test_user_id}")
            logger.info(f"   👗 Персонаж: {character_id}")
            logger.info(f"   👘 Одежда: {clothing_item_id}")
            
            # Проверяем, что одежда действительно установлена
            final_selection = await clothing_db_service.get_user_clothing_selection(
                test_user_id, 
                character_id
            )
            
            if final_selection == clothing_item_id:
                logger.info(f"🔍 Проверка: розовый костюм успешно установлен = {final_selection}")
            else:
                logger.warning(f"⚠️  Проверка: костюм не установлен правильно = {final_selection}")
            
        else:
            logger.error("❌ Не удалось установить розовый костюм горничной")
            
    except Exception as e:
        logger.error(f"❌ Ошибка при установке розового костюма: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("👘 Установка розового костюма горничной для пользователя 5507056144...")
    asyncio.run(set_pink_maid_clothing())
    print("✅ Готово!")
