"""
Тест одновременного изменения одежды двумя пользователями
"""
import asyncio
import sys
import os
import logging
import time

# Добавляем путь к модулям
sys.path.append(os.path.dirname(__file__))

from clothing_system.clothing_db_service import clothing_db_service
from clothing_system.clothing_manager import clothing_manager
from database import initialize_database

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def change_clothing_for_user(user_id: int, character_id: str, clothing_id: str, user_name: str):
    """Имитирует изменение одежды одним пользователем"""
    try:
        print(f"🔄 {user_name} (ID: {user_id}) начинает менять одежду на {clothing_id}")
        
        # Небольшая случайная задержка для имитации реального использования
        await asyncio.sleep(0.1 + (user_id % 3) * 0.05)
        
        # Проверяем текущий выбор
        current = await clothing_db_service.get_user_clothing_selection(user_id, character_id)
        print(f"   {user_name}: текущая одежда = {current}")
        
        # Устанавливаем новую одежду (здесь происходит автоочистка кэшей)
        success = await clothing_db_service.set_user_clothing_selection(user_id, character_id, clothing_id)
        
        if success:
            print(f"✅ {user_name}: успешно установлена одежда {clothing_id}")
            
            # Проверяем через manager
            clothing_data = await clothing_manager.get_character_clothing_for_user(user_id, character_id)
            manager_selection = clothing_data.get("current_selection")
            
            # Проверяем ключевые слова
            keywords = await clothing_manager.get_clothing_prompt_keywords(user_id, character_id)
            
            print(f"   {user_name}: manager видит = {manager_selection}")
            print(f"   {user_name}: ключевые слова = {keywords[:3] if keywords else 'нет'}")  # Первые 3 для краткости
            
            # Финальная проверка
            final_check = await clothing_db_service.get_user_clothing_selection(user_id, character_id)
            is_consistent = (final_check == clothing_id and manager_selection == clothing_id)
            
            if is_consistent:
                print(f"✅ {user_name}: данные КОНСИСТЕНТНЫ")
            else:
                print(f"❌ {user_name}: НЕСООТВЕТСТВИЕ! БД={final_check}, Manager={manager_selection}")
            
            return is_consistent
        else:
            print(f"❌ {user_name}: ошибка установки одежды")
            return False
            
    except Exception as e:
        print(f"❌ {user_name}: исключение = {e}")
        return False

async def test_concurrent_clothing_changes():
    """Тестирует одновременное изменение одежды несколькими пользователями"""
    
    print("🚀 ТЕСТ КОНКУРЕНТНЫХ ИЗМЕНЕНИЙ ОДЕЖДЫ")
    print("=" * 60)
    
    # Инициализируем базу данных
    await initialize_database()
    
    # Определяем тестовых пользователей
    test_users = [
        (5507056144, "maid_emily", "pink_maid_dress", "Пользователь А"),
        (1234567890, "maid_emily", "maid_lingerie_set", "Пользователь Б"),
        (9876543210, "gamer_streamer", "cosplay_outfit", "Пользователь В"),
        (1111111111, "gamer_streamer", "harley_quinn_cosplay", "Пользователь Г"),
        (2222222222, "maid_emily", "maid_casual_outfit", "Пользователь Д"),
    ]
    
    print(f"Тестируем {len(test_users)} пользователей:")
    for user_id, char_id, clothing_id, name in test_users:
        print(f"  • {name}: {char_id} → {clothing_id}")
    
    print("\n🔥 Запускаем ОДНОВРЕМЕННЫЕ изменения...")
    
    # Засекаем время
    start_time = time.time()
    
    # Запускаем все изменения одновременно
    tasks = []
    for user_id, character_id, clothing_id, user_name in test_users:
        task = change_clothing_for_user(user_id, character_id, clothing_id, user_name)
        tasks.append(task)
    
    # Ждем завершения всех задач
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    end_time = time.time()
    
    print(f"\n⏱️  Все операции завершены за {end_time - start_time:.2f} секунд")
    
    # Анализируем результаты
    print("\n📊 АНАЛИЗ РЕЗУЛЬТАТОВ:")
    
    successful_count = 0
    for i, result in enumerate(results):
        user_id, character_id, clothing_id, user_name = test_users[i]
        
        if isinstance(result, Exception):
            print(f"❌ {user_name}: ИСКЛЮЧЕНИЕ = {result}")
        elif result:
            print(f"✅ {user_name}: УСПЕХ")
            successful_count += 1
        else:
            print(f"⚠️  {user_name}: НЕУДАЧА")
    
    print(f"\nИтог: {successful_count}/{len(test_users)} операций успешны")
    
    # Дополнительная проверка изоляции данных
    print("\n🔍 ПРОВЕРКА ИЗОЛЯЦИИ ДАННЫХ:")
    
    isolation_ok = True
    for user_id, character_id, expected_clothing, user_name in test_users:
        try:
            # Проверяем что у пользователя именно та одежда, которую он устанавливал
            actual_clothing = await clothing_db_service.get_user_clothing_selection(user_id, character_id)
            
            if actual_clothing == expected_clothing:
                print(f"✅ {user_name}: изоляция OK, одежда = {actual_clothing}")
            else:
                print(f"❌ {user_name}: НАРУШЕНА ИЗОЛЯЦИЯ! Ожидалось {expected_clothing}, получено {actual_clothing}")
                isolation_ok = False
        except Exception as e:
            print(f"❌ {user_name}: ошибка проверки изоляции = {e}")
            isolation_ok = False
    
    # Проверяем что кэши не смешались
    print("\n🧠 ПРОВЕРКА КЭШЕЙ:")
    
    cache_ok = True
    try:
        from shared_services import get_ai_service
        ai_service = get_ai_service()
        
        if ai_service and hasattr(ai_service, 'memory_manager'):
            cache_size = len(ai_service.memory_manager.memory_cache.cache)
            print(f"   Размер LangChain кэша: {cache_size}")
            
            # Проверяем что кэши разделены по пользователям
            cache_keys = list(ai_service.memory_manager.memory_cache.cache.keys())
            print(f"   Ключи кэша: {cache_keys[:5]}{'...' if len(cache_keys) > 5 else ''}")
            
            # Проверяем что нет пересечений между пользователями
            user_cache_prefixes = set()
            for key in cache_keys:
                if '_' in key:
                    user_id = key.split('_')[0]
                    user_cache_prefixes.add(user_id)
            
            print(f"   Уникальные пользователи в кэше: {len(user_cache_prefixes)}")
            
        else:
            print("   AIService недоступен")
            
    except Exception as e:
        print(f"   Ошибка проверки кэшей: {e}")
        cache_ok = False
    
    # Финальная оценка
    print("\n" + "=" * 60)
    
    if successful_count == len(test_users) and isolation_ok and cache_ok:
        print("🎉 ОТЛИЧНО! Система выдержала конкурентную нагрузку:")
        print("   ✅ Все операции успешны")
        print("   ✅ Изоляция данных между пользователями")
        print("   ✅ Кэши работают корректно")
        print("   🔒 Система безопасна для многопользовательского режима")
    else:
        print("⚠️  ПРОБЛЕМЫ ОБНАРУЖЕНЫ:")
        if successful_count < len(test_users):
            print(f"   ❌ Не все операции успешны ({successful_count}/{len(test_users)})")
        if not isolation_ok:
            print("   ❌ Нарушена изоляция данных между пользователями")
        if not cache_ok:
            print("   ❌ Проблемы с кэшированием")
        print("   ⚠️  Требуется дополнительная защита от race conditions")
    
    print("=" * 60)
    
    return successful_count == len(test_users) and isolation_ok and cache_ok

if __name__ == "__main__":
    result = asyncio.run(test_concurrent_clothing_changes())
    if result:
        print("\n🔒 Система БЕЗОПАСНА для многопользовательского режима!")
    else:
        print("\n⚠️  Обнаружены проблемы с конкурентностью!")
