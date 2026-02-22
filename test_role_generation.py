"""
Тест генерации данных для кастомных ролей через AI
"""

import asyncio
import logging
from custom_roles_system.custom_roles_ai_generator import get_role_ai_generator

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def test_generate_role_data():
    """Тестирует генерацию данных роли"""
    
    generator = get_role_ai_generator()
    
    # Тестовые примеры
    test_cases = [
        {
            "role_name": "Хакер",
            "world_name": "Киберпанк 2077"
        },
        {
            "role_name": "Детектив",
            "world_name": "Noir City"
        },
        {
            "role_name": "Маг",
            "world_name": "Фэнтези"
        },
        {
            "role_name": "Космический исследователь",
            "world_name": None
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        logger.info(f"\n{'='*60}")
        logger.info(f"ТЕСТ #{i}: {test_case['role_name']}")
        logger.info(f"{'='*60}")
        
        try:
            # Генерируем данные
            result = await generator.generate_role_data(
                role_name=test_case["role_name"],
                world_name=test_case.get("world_name")
            )
            
            if result:
                logger.info("✅ Генерация успешна!")
                logger.info(f"\n📝 Сгенерированные данные:")
                logger.info(f"  Описание: {result.get('description')}")
                logger.info(f"  Имя: {result.get('user_name')}")
                logger.info(f"  Эмодзи: {result.get('emoji')}")
                logger.info(f"  Тон: {result.get('tone')}")
                logger.info(f"  Контекст: {result.get('context_hints')}")
            else:
                logger.warning("⚠️ AI не смог сгенерировать данные, используем fallback")
                fallback = generator.create_fallback_data(test_case["role_name"])
                logger.info(f"\n📝 Fallback данные:")
                logger.info(f"  Описание: {fallback.get('description')}")
                logger.info(f"  Имя: {fallback.get('user_name')}")
                logger.info(f"  Эмодзи: {fallback.get('emoji')}")
                logger.info(f"  Тон: {fallback.get('tone')}")
                logger.info(f"  Контекст: {fallback.get('context_hints')}")
                
        except Exception as e:
            logger.error(f"❌ Ошибка при генерации: {e}")
            logger.info("Используем fallback данные...")
            fallback = generator.create_fallback_data(test_case["role_name"])
            logger.info(f"  Описание: {fallback.get('description')}")
        
        # Пауза между запросами
        await asyncio.sleep(1)
    
    logger.info(f"\n{'='*60}")
    logger.info("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    logger.info(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(test_generate_role_data())
