import logging
import asyncio
import httpx
import io
from PIL import Image
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import ContextTypes
import database as db
from . import image_handler # Добавим импорт
from PIL import UnidentifiedImageError # Добавим импорт для проверки изображения
from network_service import network
from .carousel_handler import send_world_carousel
from config import WEBAPP_URL, FREE_IMAGES_PER_DAY

logger = logging.getLogger(__name__)


async def force_image_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Принудительно генерирует изображение с опциональной позой."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        # 1. Получаем сервисы и историю
        ai_service = context.bot_data.get("ai_service")
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if not chat_history.active_character or not ai_service:
            await update.message.reply_text("Ошибка: персонаж или AI сервис не инициализирован.")
            return

        # 2. Получаем промпт от пользователя и переводим его
        num_images = 1
        if context.args:
            try:
                num_images = int(context.args[-1])
                if 1 <= num_images <= 5:
                    user_prompt_ru = " ".join(context.args[:-1]) or "стоит в полный рост"
                else:
                    num_images = 1
                    user_prompt_ru = " ".join(context.args) or "стоит в полный рост"
            except ValueError:
                num_images = 1
                user_prompt_ru = " ".join(context.args) or "стоит в полный рост"
        else:
            user_prompt_ru = "стоит в полный рост"
        
        # --- НОВАЯ УМНАЯ ЛОГИКА ОБОГАЩЕНИЯ ПРОМПТА ---
        # Мы всегда просим AI обработать запрос, но даем ему выбор:
        # либо обогатить короткую команду, либо просто перевести уже детализированный промпт.
        
        await update.message.reply_text(f"⏳ Обрабатываю ваш запрос «{user_prompt_ru}»...")

        # --- НОВАЯ УМНАЯ ЛОГИКА ОБОГАЩЕНИЯ ПРОМПТА С УЧЕТОМ СТИЛЯ ---
        # Мы передаем AI не только запрос, но и информацию о стиле персонажа.
        
        await update.message.reply_text(f"⏳ Обрабатываю ваш запрос «{user_prompt_ru}»...")

        # Извлекаем стиль и LoRA модели из профиля персонажа
        char_settings = chat_history.active_character.get('ai_image_generation_settings', {})
        image_template = char_settings.get('image_prompt_template', {})
        char_style = image_template.get('style', '')
        char_loras = char_settings.get('lora_model', '')
        
        enrich_instruction = (
            f"Тебе дан запрос для генерации изображения. Запрос: '{user_prompt_ru}'.\n"
            f"Ты должен обработать его, учитывая обязательную стилистику персонажа.\n"
            f"Стилистика: '{char_style}'.\n"
            f"Ключевые слова LoRA моделей (должны быть учтены в сцене): '{char_loras}'.\n\n"
            f"**Твоя задача:**\n"
            f"1. **Оцени запрос.** Если это короткая команда ('покажи себя', 'в трусиках'), создай на ее основе яркую и детализированную сцену (окружение, эмоции, поза, освещение), которая **соответствует указанной стилистике**.\n"
            f"2. **Если запрос уже является подробным описанием сцены,** просто качественно переведи его на английский, сохранив все детали.\n"
            f"3. **Важно:** Твой ответ должен быть **ТОЛЬКО** готовым английским промптом для генерации. Не добавляй в него описание персонажа или стили, которые я тебе дал — просто используй их как контекст для создания сцены. Не используй кавычки."
        )
        
        final_prompt_en = await ai_service._make_api_request([{'role': 'user', 'content': enrich_instruction}])
        
        if not final_prompt_en or final_prompt_en == user_prompt_ru:
            # Фоллбэк на старый перевод, если умное обогащение не сработало
            await update.message.reply_text("⚠️ Не удалось обработать запрос интеллектуально, использую простой перевод.")
            final_prompt_en = await ai_service.translate_to_english(user_prompt_ru)
        else:
             final_prompt_en = final_prompt_en.strip('"') # Убираем лишние кавычки
             await update.message.reply_text(f"✅ Запрос обработан!\nФинальный промпт: `{final_prompt_en}`")

        await update.message.reply_text(f"🎨 Запускаю генерацию {num_images} изображений...\n🖌️ Промпт: `{final_prompt_en}`")

        try:
            # --- Helper для одной генерации ---
            async def _gen_and_prepare(index: int):
                nonlocal chat_id
                generated_image_content = await image_handler.handle_image_generation(
                    update,
                    context,
                    chat_history,
                    final_prompt_en,
                    force_generation=True
                )
                if not generated_image_content:
                    return None

                # --- Функции для PIL ---
                def _verify_image(content_bytes):
                    with Image.open(io.BytesIO(content_bytes)) as img:
                        img.verify()
                
                def _repack_image(content_bytes):
                    with Image.open(io.BytesIO(content_bytes)) as img:
                        with io.BytesIO() as bio:
                            img.save(bio, 'PNG')
                            bio.seek(0)
                            return bio.read()

                try:
                    # Verify
                    await asyncio.to_thread(_verify_image, generated_image_content)
                    
                    # Repack
                    repacked_image_bytes = await asyncio.to_thread(_repack_image, generated_image_content)
                    logger.info(f"Изображение {index} подготовлено успешно.")
                    return repacked_image_bytes

                except UnidentifiedImageError:
                    logger.error(f"Ошибка формата для изображения {index}.", exc_info=True)
                    # Try to log as text
                    try:
                        error_text = generated_image_content.decode('utf-8')
                        logger.error(f"Текст вместо изображения {index}: {error_text[:200]}")
                    except:
                        pass
                    return None  # Skip send
                
                except Exception as img_err:
                    logger.error(f"Ошибка обработки {index}: {img_err}", exc_info=True)
                    return generated_image_content  # Fallback raw

            # Limit concurrency to 3
            sem = asyncio.Semaphore(3)

            async def _limited_gen(index: int):
                async with sem:
                    return await _gen_and_prepare(index)

            # Create tasks
            tasks = [_limited_gen(i+1) for i in range(num_images)]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            success_count = 0
            for res in results:
                if isinstance(res, Exception):
                    logger.error(f"Исключение в задаче: {res}")
                    continue
                if isinstance(res, bytes):
                    try:
                        await context.bot.send_photo(chat_id=chat_id, photo=res)
                        success_count += 1
                    except Exception as send_err:
                        logger.error(f"Ошибка отправки: {send_err}")
                        await context.bot.send_message(chat_id=chat_id, text="Ошибка при отправке одного изображения.")

            if success_count > 0:
                await context.bot.send_message(chat_id=chat_id, text=f"✅ Сгенерировано {success_count} из {num_images} изображений параллельно.")
            else:
                await context.bot.send_message(chat_id=chat_id, text="Не удалось создать ни одного изображения.")

        except Exception as e:
            logger.error(f"Ошибка при принудительной генерации изображения: {e}", exc_info=True)
            await context.bot.send_message(chat_id=chat_id, text="Произошла непредвиденная ошибка при отправке изображения.")


async def style_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Задает временную инструкцию для персонажа."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock
        
    async with lock:
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if not context.args:
            if chat_history.user_style_override:
                chat_history.user_style_override = None
                await db.save_chat_history(chat_history)
                await update.message.reply_text("👌 Временная инструкция сброшена.")
            else:
                await update.message.reply_text("Чтобы задать временную инструкцию, напишите: /style [инструкция]")
            return

        new_style_override = " ".join(context.args)
        if len(new_style_override) > 1000:
            await update.message.reply_text("Слишком длинная инструкция.")
            return

        chat_history.user_style_override = new_style_override
        await db.save_chat_history(chat_history)
        await update.message.reply_text(f"✅ Временная инструкция задана: «{new_style_override}»")

async def memory_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает содержимое памяти из LangChain."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        ai_service = context.bot_data.get("ai_service")
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if ai_service:
            memory_context = await ai_service.memory_manager.get_memory_context(chat_history)
            if memory_context and memory_context != "Пока ничего не помню о нашем разговоре.":
                memory_text = f"📝 **Память о разговоре:**\n\n{memory_context}"
            else:
                memory_text = "🤔 Память пуста."
        else:
            memory_text = "⚠️ AI сервис недоступен."

        if len(memory_text) > 4000:
            memory_text = memory_text[:4000] + "\n\n... (память укорочена, чтобы уместиться в сообщение)"
    
    await update.message.reply_text(memory_text, parse_mode='Markdown')

async def clearmemory_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Очищает память текущего персонажа."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        ai_service = context.bot_data.get("ai_service")
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if not chat_history.active_character:
            await update.message.reply_text("❌ Сначала выберите персонажа с помощью /start")
            return

        character = chat_history.active_character
        character_id = character.get("id", "default")
        character_name = character.get("name", "AI")
        scene_id = getattr(chat_history, 'active_scene_id', None)

        cleared_items = []

        # Очищаем память в кеше LangChain
        if ai_service:
            # Ключи для очистки из кеша (включая варианты с scene_id)
            cache_keys_to_clear = [
                f"{chat_id}_{character_id}",  # Базовый ключ
            ]
            if scene_id:
                cache_keys_to_clear.append(f"{chat_id}_{character_id}_{scene_id}")  # Ключ с сценой
            
            for cache_key in cache_keys_to_clear:
                if ai_service.memory_manager.memory_cache.cache.pop(cache_key, None):
                    cleared_items.append(f"кеш LangChain ({cache_key})")
                    logger.info(f"Очищен кеш LangChain: {cache_key}")

        # Очищаем сохраненные состояния памяти (все ключи для данного персонажа)
        memory_keys_to_remove = []
        for memory_key in list(chat_history.memory_states.keys()):
            # Удаляем ключи, которые начинаются с character_id или равны character_id
            if memory_key == character_id or memory_key.startswith(f"{character_id}_"):
                memory_keys_to_remove.append(memory_key)
        
        for memory_key in memory_keys_to_remove:
            del chat_history.memory_states[memory_key]
            cleared_items.append(f"память БД ({memory_key})")
            logger.info(f"Очищена сохраненная память: {memory_key}")

        # Очищаем специализированную историю сообщений по персонажу
        messages_keys_to_remove = []
        for messages_key in list(chat_history.messages_by_character.keys()):
            if messages_key == character_id or messages_key.startswith(f"{character_id}_"):
                messages_keys_to_remove.append(messages_key)
        
        for messages_key in messages_keys_to_remove:
            del chat_history.messages_by_character[messages_key]
            cleared_items.append(f"история сообщений ({messages_key})")
            logger.info(f"Очищена история сообщений: {messages_key}")

        # Сохраняем изменения в БД
        if cleared_items:
            await db.save_chat_history(chat_history)
            logger.info(f"Сохранены изменения после очистки памяти для {character_name}")

        if cleared_items:
            items_text = ", ".join(cleared_items)
            await update.message.reply_text(
                f"🧹 Память персонажа **{character_name}** полностью очищена!\n\n"
                f"Очищено: {items_text}\n\n"
                f"Теперь {character_name} не помнит вашу предыдущую переписку.",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                f"ℹ️ Память персонажа **{character_name}** уже была пуста.",
                parse_mode='Markdown'
            )

async def lewdness_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Позволяет пользователю управлять уровнем пошлости в диалоге."""
    chat_id = update.effective_chat.id
    args = context.args
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if not chat_history.active_character:
            await update.message.reply_text("Сначала выберите персонажа с помощью /start")
            return

        if not args:
            current_level = chat_history.lewdness_level
            source_info = ""
            
            # Если пользователь не устанавливал lewdness, берем базовый уровень
            if current_level == 0 and chat_history.active_character:
                # Сначала проверяем активную сцену
                if hasattr(chat_history, 'active_scene_id') and chat_history.active_scene_id:
                    scene_variants = chat_history.active_character.get("scene_variants", {})
                    scene_data = scene_variants.get(chat_history.active_scene_id, {})
                    personality_override = scene_data.get("personality_override", {})
                    scene_lewdness = personality_override.get("lewdness_base_level", 0)
                    if scene_lewdness > 0:
                        current_level = scene_lewdness
                        scene_name = scene_data.get("archetype_name", chat_history.active_scene_id)
                        source_info = f"базовый уровень сцены '{scene_name}'"
                
                # Если в сцене нет lewdness_base_level, берем из персонажа
                if current_level == 0:
                    lewdness_base_level = chat_history.active_character.get("lewdness_base_level", 0)
                    if lewdness_base_level > 0:
                        current_level = lewdness_base_level
                        char_name = chat_history.active_character.get("name", "персонажа")
                        source_info = f"базовый уровень {char_name}"
            
            # Показываем, откуда берется значение
            if chat_history.lewdness_level > 0:
                await update.message.reply_text(f"Текущий уровень пошлости: {current_level}% (установлен пользователем).\nИспользование: /lewdness <0-100>")
            else:
                if source_info:
                    await update.message.reply_text(f"Текущий уровень пошлости: {current_level}% ({source_info}).\nИспользование: /lewdness <0-100>")
                else:
                    await update.message.reply_text(f"Текущий уровень пошлости: {current_level}%.\nИспользование: /lewdness <0-100>")
        else:
            try:
                new_level = int(args[0])
                if not 0 <= new_level <= 100:
                    raise ValueError
                chat_history.lewdness_level = new_level
                chat_history.user_set_lewdness = True  # Флаг что пользователь явно установил lewdness
                await db.save_chat_history(chat_history)
                await update.message.reply_text(f"Уровень пошлости установлен на {new_level}%.")
            except (ValueError, IndexError):
                await update.message.reply_text("Неверный формат. Используйте /lewdness [0-100]")

async def lore_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает связи лора активного персонажа."""
    chat_id = update.effective_chat.id
    logger = logging.getLogger(__name__)
    try:
        characters = context.bot_data.get("characters", [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        if not chat_history.active_character:
            await update.message.reply_text("Сначала выбери персонажа командой /start или /reset.")
            return
        
        char_id = chat_history.active_character.get("id") or chat_history.active_character.get("name", "unknown").lower()
        lore_summary = network.get_relations(char_id)
        
        char_name = chat_history.active_character.get("name", char_id)
        response = f"📚 Лор {char_name}:\n\n{lore_summary}"
        await update.message.reply_text(response)
    except Exception as e:
        logger.error(f"Ошибка в lore_command: {e}")
        await update.message.reply_text("Ошибка при загрузке лора. Попробуй /reset.")

async def world_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Переключает мир, сбрасывая персонажа, но сохраняя память."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)
        
        # НОВОЕ: Сохраняем lewdness перед сбросом персонажа
        if chat_history.active_character:
            from lewdness_system.lewdness_persistence import lewdness_persistence
            char_id = chat_history.active_character.get('id')
            scene_id = getattr(chat_history, 'active_scene_id', None)
            current_lewdness = chat_history.lewdness_level
            
            lewdness_persistence.save_lewdness_to_memory(
                chat_history, char_id, scene_id, current_lewdness
            )
            logger.info(f"💾 [/WORLD] Сохранен lewdness={current_lewdness} для {char_id}, сцена={scene_id}")
        
        chat_history.active_character = None  # Сброс персонажа, но сообщения остаются
        await db.save_chat_history(chat_history)
        await update.message.reply_text("🔄 Мир сброшен. Выберите новый мир:")
        from .carousel_handler import send_world_carousel
        await send_world_carousel(context, chat_id, index=0)

async def free_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает статус лимитов генераций."""
    user_id = update.effective_user.id
    free = await db.get_free_images_today(user_id)
    bonus = await db.get_bonus_images_today(user_id)
    available_free = FREE_IMAGES_PER_DAY - free
    text = f"📊 Статус генераций изображений:\n\n"
    text += f"🔹 Бесплатные сегодня: {available_free}/{FREE_IMAGES_PER_DAY}\n"
    text += f"🔹 Бонус от подарков: {bonus}\n"
    if available_free + bonus == 0:
        text += f"\n💡 Чтобы продолжить, подарите персонажу подарок — +10 генераций!"
        webapp_url = f"{WEBAPP_URL}/gifts?chat_id={user_id}"
        keyboard = [[InlineKeyboardButton("🎁 Подарки", web_app=WebAppInfo(url=webapp_url))]]
        markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(text, parse_mode='Markdown', reply_markup=markup)
    else:
        await update.message.reply_text(text, parse_mode='Markdown')
    
from datetime import date

async def reset_bonus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сброс бонуса для тестирования (твой user_id — замени 123456789 на свой из Telegram)."""
    user_id = update.effective_user.id
    if user_id != 5507056144:  # Твой ID
        await update.message.reply_text("❌ Только ты можешь сбросить.")
        return
    from datetime import date
    today_str = date.today().isoformat()
    async with db.get_db_connection() as conn:
        cursor = await conn.cursor()
        await cursor.execute('UPDATE users SET free_images_today = 0, bonus_images_today = 10, last_reset_date = ? WHERE user_id = ?', (today_str, user_id))
        await conn.commit()
    await update.message.reply_text(f"✅ Тест сброс: {FREE_IMAGES_PER_DAY} free + 10 bonus добавлено!")
    
async def zero_generations_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обнуляет доступные генерации для теста."""
    user_id = update.effective_user.id
    if user_id != 5507056144:
        await update.message.reply_text("❌ Только ты можешь обнулить.")
        return
    today_str = date.today().isoformat()
    async with db.get_db_connection() as conn:
        cursor = await conn.cursor()
        await cursor.execute('UPDATE users SET free_images_today = ?, bonus_images_today = 0, last_reset_date = ? WHERE user_id = ?', (FREE_IMAGES_PER_DAY, today_str, user_id))
        await conn.commit()
    await update.message.reply_text("✅ Обнулено: 0 доступных free/bonus для теста.")

async def testpose_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для тестирования поз. Показывает доступные позы и генерирует изображение с выбранной позой."""
    chat_id = update.effective_chat.id
    lock = context.bot_data.get('chat_locks', {}).get(chat_id)
    if not lock:
        lock = asyncio.Lock()
        context.bot_data.setdefault('chat_locks', {})[chat_id] = lock

    async with lock:
        characters = context.bot_data.get('characters', [])
        chat_history = await db.get_chat_history(chat_id, characters=characters)

        if not chat_history.active_character:
            await update.message.reply_text("❌ Сначала выберите персонажа с помощью /start")
            return

        # Загружаем позы из pose.json
        try:
            import json
            import os
            pose_file_path = os.path.join(os.path.dirname(__file__), '..', 'pose.json')
            with open(pose_file_path, 'r', encoding='utf-8') as f:
                poses_data = json.load(f)
            global_poses = poses_data.get('global_poses', {})
        except Exception as e:
            logger.error(f"Ошибка загрузки поз: {e}")
            await update.message.reply_text("❌ Ошибка загрузки библиотеки поз")
            return

        if not context.args:
            # Показываем список доступных поз
            if not global_poses:
                await update.message.reply_text("❌ Позы не найдены")
                return

            pose_list = []
            for pose_name, pose_data in global_poses.items():
                description = pose_data.get('description', 'Нет описания')
                pose_list.append(f"• `{pose_name}` - {description}")

            character_name = chat_history.active_character.get('name', 'персонаж')
            
            message_text = f"🎭 **Тестер поз для {character_name}**\n\n"
            message_text += "**Доступные позы:**\n\n"
            
            # Разбиваем на части, если список слишком длинный
            current_message = message_text
            for pose_info in pose_list:
                if len(current_message + pose_info + '\n') > 4000:
                    current_message += "\n\n**Использование:** `/testpose название_позы`"
                    await update.message.reply_text(current_message, parse_mode='Markdown')
                    current_message = "**Продолжение списка поз:**\n\n"
                current_message += pose_info + '\n'
            
            current_message += "\n\n**Использование:** `/testpose название_позы`"
            await update.message.reply_text(current_message, parse_mode='Markdown')
            return

        # Тестируем конкретную позу
        pose_name = context.args[0].lower()
        
        # Проверяем, указана ли сцена в команде
        specified_scene_id = None
        if len(context.args) > 1:
            specified_scene_id = context.args[1].lower()
        
        # Ищем позу (нечувствительно к регистру)
        found_pose = None
        found_pose_name = None
        for p_name, p_data in global_poses.items():
            if p_name.lower() == pose_name:
                found_pose = p_data
                found_pose_name = p_name
                break

        if not found_pose:
            await update.message.reply_text(
                f"❌ Поза `{pose_name}` не найдена.\n\n"
                f"Используйте `/testpose` без параметров, чтобы увидеть список доступных поз.\n"
                f"Или `/testpose название_позы scene_id` для указания конкретной сцены.",
                parse_mode='Markdown'
            )
            return

        # Получаем информацию о сцене (либо указанной, либо активной)
        scene_name = "Нет сцены"
        scene_prompt = ""
        scene_info = ""
        scene_to_use = specified_scene_id or (chat_history.active_scene_id if hasattr(chat_history, 'active_scene_id') else None)
        
        if scene_to_use:
            try:
                import json
                import os
                scenes_file_path = os.path.join(os.path.dirname(__file__), '..', 'scenes.json')
                with open(scenes_file_path, 'r', encoding='utf-8') as f:
                    scenes_data = json.load(f)
                
                # Ищем сцену
                for scene in scenes_data:
                    if scene.get('id') == scene_to_use:
                        scene_name = scene.get('name', 'Без названия')
                        scene_prompt = scene.get('scene_prompt', '')
                        break
                
                if scene_name != "Нет сцены":
                    if specified_scene_id:
                        scene_info = f"🎬 **Указанная сцена:** {scene_name} (`{scene_to_use}`)\n"
                    else:
                        scene_info = f"🎬 **Активная сцена:** {scene_name}\n"
                    
                    if scene_prompt:
                        scene_info += f"🎯 **Промпт сцены:** `{scene_prompt}`\n"
                else:
                    if specified_scene_id:
                        await update.message.reply_text(
                            f"❌ Сцена `{specified_scene_id}` не найдена.\n\n"
                            f"Проверьте правильность ID сцены.",
                            parse_mode='Markdown'
                        )
                        return
                        
            except Exception as e:
                logger.error(f"Ошибка загрузки сцен: {e}")

        # Показываем информацию о позе
        character_name = chat_history.active_character.get('name', 'персонаж')
        pose_description = found_pose.get('description', 'Нет описания')
        pose_prompt = found_pose.get('prompt', 'Нет промпта')
        negative_prompt = found_pose.get('negative_prompt', 'Нет негативного промпта')
        width = found_pose.get('width', 1024)
        height = found_pose.get('height', 1024)
        controlnet_model = found_pose.get('controlnet_model', 'Не указано')

        info_text = f"🎭 **Тестирование позы:** `{found_pose_name}`\n\n"
        info_text += f"👤 **Персонаж:** {character_name}\n"
        info_text += scene_info  # Добавляем информацию о сцене
        info_text += f"📝 **Описание:** {pose_description}\n"
        info_text += f"📐 **Размер:** {width}x{height}\n"
        
        if controlnet_model != 'Не указано':
            info_text += f"🎛️ **ControlNet:** {controlnet_model}\n"
        
        info_text += f"\n**Промпт:**\n`{pose_prompt}`\n"
        
        if len(negative_prompt) < 200:
            info_text += f"\n**Негативный промпт:**\n`{negative_prompt}`"
        
        await update.message.reply_text(info_text, parse_mode='Markdown')

        # Генерируем изображение с этой позой
        if scene_name != "Нет активной сцены":
            await update.message.reply_text(f"🎨 Генерирую изображение с позой `{found_pose_name}` в сцене `{scene_name}`...")
        else:
            await update.message.reply_text("🎨 Генерирую изображение с выбранной позой...")

        try:
            ai_service = context.bot_data.get("ai_service")
            if not ai_service:
                await update.message.reply_text("❌ AI сервис недоступен")
                return

            # Умное объединение промптов позы и сцены через AI
            final_pose_prompt = pose_prompt
            if scene_prompt:
                await update.message.reply_text("🤖 Объединяю позу со сценой через AI...")
                
                # Создаем запрос для AI на умное объединение
                merge_instruction = (
                    f"Объедини описание позы и сцены в один логичный английский промпт для генерации изображения.\n\n"
                    f"Описание позы: '{pose_prompt}'\n"
                    f"Описание сцены: '{scene_prompt}'\n\n"
                    f"Твоя задача:\n"
                    f"1. Создай логичную сцену, где поза естественно вписывается в окружение\n"
                    f"2. Добавь конкретные детали локации (на диване, у стойки, на столе и т.д.)\n"
                    f"3. Сохрани ключевые элементы позы и атмосферу сцены\n"
                    f"4. Ответь ТОЛЬКО готовым английским промптом без кавычек и пояснений\n\n"
                    f"Пример: если поза 'kneeling' и сцена 'nightclub', то 'kneeling on nightclub couch, neon lighting, luxurious atmosphere'\n"
                )
                
                try:
                    merged_prompt = await ai_service._make_api_request([{'role': 'user', 'content': merge_instruction}])
                    if merged_prompt and len(merged_prompt.strip()) > 10:
                        final_pose_prompt = merged_prompt.strip().strip('"')
                        logger.info(f"🤖 [TESTPOSE] AI объединил промпты: {final_pose_prompt}")
                        await update.message.reply_text(f"✅ AI объединил промпты!\n🎯 **Результат:** `{final_pose_prompt}`")
                    else:
                        # Используем только промпт позы (scene_prompt добавится отдельно в image_service.py)
                        final_pose_prompt = pose_prompt
                        logger.info(f"🎬 [TESTPOSE] AI не смог объединить, используем только промпт позы")
                        await update.message.reply_text("⚠️ AI не смог объединить, scene_prompt добавится автоматически")
                except Exception as e:
                    logger.error(f"Ошибка AI объединения: {e}")
                    final_pose_prompt = pose_prompt
                    await update.message.reply_text("⚠️ Ошибка AI, scene_prompt добавится автоматически")
                    
            elif scene_name != "Нет сцены":
                # Фоллбэк на название сцены, если нет scene_prompt
                final_pose_prompt = f"{pose_prompt}, {scene_name}"
                logger.info(f"🎬 [TESTPOSE] Добавлено название сцены (фоллбэк): {scene_name}")

            # Используем финальный промпт для генерации
            generated_image_content = await image_handler.handle_image_generation(
                update,
                context,
                chat_history,
                final_pose_prompt,
                force_generation=True
            )

            if generated_image_content:
                try:
                    # Проверяем и отправляем изображение
                    def _verify_image(content_bytes):
                        with Image.open(io.BytesIO(content_bytes)) as img:
                            img.verify()
                    
                    def _repack_image(content_bytes):
                        with Image.open(io.BytesIO(content_bytes)) as img:
                            with io.BytesIO() as bio:
                                img.save(bio, 'PNG')
                                bio.seek(0)
                                return bio.read()

                    await asyncio.to_thread(_verify_image, generated_image_content)
                    repacked_image_bytes = await asyncio.to_thread(_repack_image, generated_image_content)
                    
                    await context.bot.send_photo(
                        chat_id=chat_id, 
                        photo=repacked_image_bytes,
                        caption=f"🎭 Поза: **{found_pose_name}**\n📝 {pose_description}",
                        parse_mode='Markdown'
                    )
                    
                except Exception as img_err:
                    logger.error(f"Ошибка обработки изображения: {img_err}")
                    await context.bot.send_photo(chat_id=chat_id, photo=generated_image_content)
            else:
                await update.message.reply_text("❌ Не удалось сгенерировать изображение")

        except Exception as e:
            logger.error(f"Ошибка при генерации изображения для позы: {e}")
            await update.message.reply_text("❌ Произошла ошибка при генерации изображения")
