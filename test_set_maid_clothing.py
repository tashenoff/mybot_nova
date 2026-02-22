"""
Скрипт для установки выбора одежды горничной в базе данных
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

async def clear_clothing_selection():
    """Сбрасывает выбор одежды для персонажа"""
    
    # Инициализируем базу данных
    await initialize_database()
    
    # Сбрасываем выбор одежды для конкретного пользователя
    # По логам видно, что активный пользователь имеет ID 7915741358, а не 5507056144
    test_user_id = 7915741358  # Пользователь из логов
    character_id = "bubble_babe"  # Персонаж горничной
    
    # Также попробуем очистить для админа на всякий случай
    admin_user_id = 5507056144
    
    try:
        # Проверяем текущий выбор перед сбросом
        current_selection = await clothing_db_service.get_user_clothing_selection(
            test_user_id, 
            character_id
        )
        
        if current_selection:
            logger.info(f"🔍 Текущий выбор одежды: {current_selection}")
            
            # Сбрасываем выбор одежды
            success = await clothing_db_service.clear_user_clothing_selection(
                test_user_id, 
                character_id
            )
            
            if success:
                logger.info(f"✅ Успешно сброшен выбор одежды:")
                logger.info(f"   👤 Пользователь: {test_user_id}")
                logger.info(f"   👗 Персонаж: {character_id}")
                
                # Проверяем, что выбор действительно сброшен
                final_selection = await clothing_db_service.get_user_clothing_selection(
                    test_user_id, 
                    character_id
                )
                
                if final_selection is None:
                    logger.info(f"🔍 Проверка: выбор успешно сброшен (None)")
                else:
                    logger.warning(f"⚠️  Проверка: выбор не сброшен = {final_selection}")
                
            else:
                logger.error("❌ Не удалось сбросить выбор одежды")
        else:
            logger.info("ℹ️  У пользователя нет активного выбора одежды для этого персонажа")
            
    except Exception as e:
        logger.error(f"❌ Ошибка при сбросе выбора одежды: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("👘 Сброс выбора одежды для Venice...")
    asyncio.run(clear_clothing_selection())
    print("✅ Готово!")
