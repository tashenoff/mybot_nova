import logging
import asyncio
from typing import Optional

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from models import ChatHistory
from config import ENABLE_AI_IMAGE_GENERATION, ADMIN_USER_IDS as ADMINS, FREE_IMAGES_PER_DAY

import database

import database

logger = logging.getLogger(__name__)

async def handle_image_generation(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    chat_history: ChatHistory,
    image_prompt: Optional[str],
    force_generation: bool = False,
) -> Optional[bytes]:
    """
    Обрабатывает логику генерации и загрузки изображения.
    Возвращает содержимое изображения в виде байтов или None.
    """
    # Получаем user_id и проверяем админские права
    user_id = update.effective_user.id
    is_admin = user_id in ADMINS
    
    # Подробное логирование для отладки
    logger.warning("=== ADMIN DEBUG INFO ===")
    logger.warning(f"User ID: {user_id} (type: {type(user_id)})")
    logger.warning(f"ADMINS list: {ADMINS}")
    logger.warning(f"ADMINS types: {[type(x) for x in ADMINS]}")
    logger.warning(f"Raw comparison: {user_id} in {ADMINS}")
    logger.warning(f"Direct equality check: {[x for x in ADMINS if x == user_id]}")
    logger.warning(f"Is admin: {is_admin}")
    logger.warning("=====================")
    
    ai_image_service = context.bot_data.get("ai_image_service")

    # --- Проверка условий для генерации изображения ---
    gen_settings = chat_history.active_character.get("ai_image_generation_settings", {})
    generation_interval = gen_settings.get("generation_interval", 3)

    # Force generation for admins using 'покажи фото' command
    is_admin_command = is_admin and image_prompt and "покажи фото" in image_prompt.lower()
    
    should_generate_image = (
        image_prompt and
        ENABLE_AI_IMAGE_GENERATION and
        ai_image_service and
        (gen_settings.get("enabled") or is_admin_command) and
        (force_generation or is_admin_command or chat_history.image_generation_counter >= generation_interval)
    )

    if not should_generate_image:
        return None

    # Check generation limits
    is_free_gen = True
    
    # Debug logging
    logger.warning(f"[ADMIN_DEBUG] Checking limits. User ID: {user_id}, ADMINS: {ADMINS}")
    
    # Skip all limit checks for admins
    if is_admin:
        logger.warning(f"[ADMIN_DEBUG] User {user_id} is admin, skipping all limit checks")
    else:
        logger.info(f"[DEBUG] User {user_id} is not in ADMINS list, checking limits")
        free_today = await database.get_free_images_today(user_id)
        bonus_today = await database.get_bonus_images_today(user_id)
        can_generate_free = free_today < FREE_IMAGES_PER_DAY
        can_use_bonus = bonus_today > 0
        
        # Логируем остаток генераций
        remaining_free = FREE_IMAGES_PER_DAY - free_today
        logger.info(f"[IMAGE_LIMITS] User {user_id}: осталось {remaining_free}/{FREE_IMAGES_PER_DAY} бесплатных, бонус: {bonus_today}")
        
        # Check if user has reached limits
        if not can_generate_free and not can_use_bonus:
            character_name = chat_history.active_character.get('name', 'персонажу') if chat_history.active_character else 'персонажу'
            limit_text = f"😔 Вы исчерпали {FREE_IMAGES_PER_DAY} бесплатные генерации изображений на сегодня!\nПодарок {character_name} даст +10 дополнительных.\n"
            limit_text += f"Использовано: {free_today}/{FREE_IMAGES_PER_DAY} бесплатных. Бонус: {bonus_today}."
            keyboard = [[InlineKeyboardButton("📸 Заказать фотосессию", callback_data="show_gifts")]]
            markup = InlineKeyboardMarkup(keyboard)
            await context.bot.send_message(update.effective_chat.id, text=limit_text, parse_mode='Markdown', reply_markup=markup)
            return None
            
        # Show warnings for remaining generations
        if can_generate_free and free_today == FREE_IMAGES_PER_DAY - 1:
            warning_text = f"⚠️ Осталась 1 бесплатная генерация! Использовано: {free_today}/{FREE_IMAGES_PER_DAY}"
            await context.bot.send_message(update.effective_chat.id, warning_text)
        elif can_use_bonus and bonus_today == 1:
            warning_text = f"⚠️ Осталась 1 бонусная генерация! Использовано: {bonus_today}/10"
            await context.bot.send_message(update.effective_chat.id, warning_text)

        is_free_gen = can_generate_free

    logger.info(f"Запуск динамической генерации изображения с промптом: {image_prompt}")
    logger.info(f"[TIME] Bot data from chat_history: {chat_history.bot_data}")
    logger.info(f"[TIME] Current time_of_day in bot_data: {chat_history.bot_data.get('time_of_day', 'not set')}")
    status_msg = await context.bot.send_message(
        update.effective_chat.id, 
        "🎨 *Создаю изображение... (0%)*", 
        parse_mode='Markdown'
    )
    
    last_reported_progress = -1

    async def update_progress_message(progress: int):
        """Обновляет сообщение о статусе, избегая повторной отправки того же процента."""
        nonlocal last_reported_progress
        if progress > last_reported_progress:
            try:
                # Ограничиваем максимальное значение 99%, чтобы 100% не показывалось до финала
                display_progress = min(progress, 99)
                await status_msg.edit_text(
                    f"🎨 *Создаю уникальное изображение... ({display_progress}%)*",
                    parse_mode='Markdown'
                )
                last_reported_progress = progress
            except Exception as e:
                # Игнорируем ошибки, если сообщение не изменилось, чтобы избежать спама в логах
                if "message is not modified" not in str(e):
                    logger.warning(f"Не удалось обновить прогресс-сообщение: {e}")

    generated_image_content = None
    try:
        # Добавляем user_id в bot_data для системы одежды
        enhanced_bot_data = chat_history.bot_data.copy() if chat_history.bot_data else {}
        enhanced_bot_data['user_id'] = user_id
        enhanced_bot_data['chat_id'] = user_id  # Для совместимости
        
        logger.info(f"👕 [CLOTHING_FIX] Добавлен user_id в bot_data: {user_id}")
        
        generated_image_url = await asyncio.wait_for(
            ai_image_service.generate_image_from_text_prompt(
                character=chat_history.active_character, 
                text_prompt=image_prompt,
                lewdness_level=chat_history.lewdness_level,
                progress_callback=update_progress_message,
                bot_data=enhanced_bot_data,
                scene_id=chat_history.active_scene_id
            ),
            timeout=400.0 # Увеличиваем таймаут до 6.5 минут для холодного запуска
        )
        if generated_image_url:
            await status_msg.edit_text("✅ *Изображение готово! Загружаю...*")
            
            # Проверяем, является ли generated_image_url локальным файлом или URL
            if generated_image_url.startswith(('http://', 'https://')):
                # Это URL - скачиваем
                async with httpx.AsyncClient() as client:
                    response = await client.get(generated_image_url, timeout=30.0)
                    response.raise_for_status()
                    content_type = response.headers.get('content-type', '').lower()
                    if 'image' in content_type:
                        generated_image_content = response.content
                    else:
                        logger.error(f"Downloaded content from {generated_image_url} is not an image. Content-Type: {content_type}.")
                        logger.error(f"Response body: {response.text}")
                        generated_image_content = None
            else:
                # Это локальный файл - читаем напрямую
                try:
                    import os
                    if os.path.exists(generated_image_url):
                        with open(generated_image_url, 'rb') as f:
                            generated_image_content = f.read()
                        logger.info(f"Загружен локальный файл: {generated_image_url}")
                    else:
                        logger.error(f"Локальный файл не найден: {generated_image_url}")
                        generated_image_content = None
                except Exception as e:
                    logger.error(f"Ошибка при чтении локального файла {generated_image_url}: {e}")
                    generated_image_content = None
    except asyncio.TimeoutError:
        logger.warning("Таймаут генерации изображения.")
    except httpx.HTTPError as e:
        logger.error(f"Ошибка при скачивании сгенерированного изображения: {e}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при генерации изображения: {e}", exc_info=True)
    finally:
        await status_msg.delete()

    if generated_image_content:
        # Skip incrementing counters for admins
        if not is_admin:
            if is_free_gen:
                await database.increment_free_images_today(user_id)
                remaining_after = FREE_IMAGES_PER_DAY - (await database.get_free_images_today(user_id))
                logger.info(f"[IMAGE_CONSUMED] User {user_id}: потрачена бесплатная генерация, осталось {remaining_after}/{FREE_IMAGES_PER_DAY}")
            else:
                await database.decrement_bonus_images_today(user_id)
                bonus_after = await database.get_bonus_images_today(user_id)
                logger.info(f"[IMAGE_CONSUMED] User {user_id}: потрачена бонусная генерация, осталось бонус: {bonus_after}")

    return generated_image_content


async def generate_and_send_image(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    image_prompt: str,
    chat_history: ChatHistory,
    user_id: int,
    is_free_gen: bool,
    status_msg_id: int,
    reply_to_msg_id: Optional[int] = None
):
    """Performs image generation and sending in the background."""
    from telegram.constants import ParseMode
    ai_image_service = context.bot_data.get("ai_image_service")
    bot = context.bot
    gen_settings = chat_history.active_character.get("ai_image_generation_settings", {})
    
    # Проверка на админа в начале функции
    is_admin = user_id in ADMINS
    logger.warning("=== ADMIN DEBUG INFO (Background) ===")
    logger.warning(f"User ID: {user_id} (type: {type(user_id)})")
    logger.warning(f"ADMINS list: {ADMINS}")
    logger.warning(f"ADMINS types: {[type(x) for x in ADMINS]}")
    logger.warning(f"Raw comparison: {user_id} in {ADMINS}")
    logger.warning(f"Direct equality check: {[x for x in ADMINS if x == user_id]}")
    logger.warning(f"Is admin: {is_admin}")
    logger.warning("=================================")

    last_reported_progress = -1

    async def update_progress(progress: int):
        nonlocal last_reported_progress
        if progress > last_reported_progress:
            try:
                display_progress = min(progress, 99)
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=status_msg_id,
                    text=f"🎨 *Создаю изображение... ({display_progress}%)*",
                    parse_mode=ParseMode.MARKDOWN
                )
                last_reported_progress = progress
            except Exception as e:
                if "message is not modified" not in str(e):
                    logger.warning(f"Не удалось обновить прогресс-сообщение: {e}")

    generated_image_url = None
    try:
        # Добавляем user_id в bot_data для системы одежды
        enhanced_bot_data = chat_history.bot_data.copy() if chat_history.bot_data else {}
        enhanced_bot_data['user_id'] = user_id
        enhanced_bot_data['chat_id'] = user_id  # Для совместимости
        
        logger.info(f"👕 [CLOTHING_FIX] Добавлен user_id в bot_data: {user_id}")
        
        generated_image_url = await asyncio.wait_for(
            ai_image_service.generate_image_from_text_prompt(
                character=chat_history.active_character,
                text_prompt=image_prompt,
                lewdness_level=chat_history.lewdness_level,
                progress_callback=update_progress,
                bot_data=enhanced_bot_data,
                scene_id=chat_history.active_scene_id
            ),
            timeout=400.0  # Увеличиваем таймаут до 6.5 минут для холодного запуска
        )
        if generated_image_url:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg_id,
                text="✅ *Изображение готово! Загружаю...*",
                parse_mode=ParseMode.MARKDOWN
            )
            
            generated_image_content = None
            # Проверяем, является ли generated_image_url локальным файлом или URL
            if generated_image_url.startswith(('http://', 'https://')):
                # Это URL - скачиваем
                async with httpx.AsyncClient() as client:
                    response = await client.get(generated_image_url, timeout=30.0)
                    response.raise_for_status()
                    content_type = response.headers.get('content-type', '').lower()
                    if 'image' in content_type:
                        generated_image_content = response.content
                    else:
                        logger.error(f"Downloaded content from {generated_image_url} is not an image. Content-Type: {content_type}.")
                        await bot.send_message(
                            chat_id=chat_id,
                            text="Скачанный контент не является изображением.",
                            reply_to_message_id=reply_to_msg_id
                        )
                        return
            else:
                # Это локальный файл - читаем напрямую
                try:
                    import os
                    if os.path.exists(generated_image_url):
                        with open(generated_image_url, 'rb') as f:
                            generated_image_content = f.read()
                        logger.info(f"Загружен локальный файл в фоне: {generated_image_url}")
                    else:
                        logger.error(f"Локальный файл не найден в фоне: {generated_image_url}")
                        await bot.send_message(
                            chat_id=chat_id,
                            text="Файл изображения не найден.",
                            reply_to_message_id=reply_to_msg_id
                        )
                        return
                except Exception as e:
                    logger.error(f"Ошибка при чтении локального файла в фоне {generated_image_url}: {e}")
                    await bot.send_message(
                        chat_id=chat_id,
                        text="Ошибка при чтении файла изображения.",
                        reply_to_message_id=reply_to_msg_id
                    )
                    return
            
            if generated_image_content:
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=generated_image_content,
                    reply_to_message_id=reply_to_msg_id
                )
                # Skip incrementing counters for admins
                if not is_admin:
                    if is_free_gen:
                        await database.increment_free_images_today(user_id)
                        remaining_after = FREE_IMAGES_PER_DAY - (await database.get_free_images_today(user_id))
                        logger.info(f"[IMAGE_CONSUMED] User {user_id}: потрачена бесплатная генерация, осталось {remaining_after}/{FREE_IMAGES_PER_DAY}")
                    else:
                        await database.decrement_bonus_images_today(user_id)
                        bonus_after = await database.get_bonus_images_today(user_id)
                        logger.info(f"[IMAGE_CONSUMED] User {user_id}: потрачена бонусная генерация, осталось бонус: {bonus_after}")
        else:
            await bot.send_message(
                chat_id=chat_id,
                text="Не удалось сгенерировать изображение.",
                reply_to_message_id=reply_to_msg_id
            )
    except asyncio.TimeoutError:
        logger.warning("Таймаут генерации изображения в фоне.")
        await bot.send_message(
            chat_id=chat_id,
            text="Генерация изображения превысила время ожидания.",
            reply_to_message_id=reply_to_msg_id
        )
    except httpx.HTTPError as e:
        logger.error(f"Ошибка при скачивании сгенерированного изображения в фоне: {e}")
        await bot.send_message(
            chat_id=chat_id,
            text="Ошибка при загрузке изображения.",
            reply_to_message_id=reply_to_msg_id
        )
    except Exception as e:
        logger.error(f"Неожиданная ошибка при генерации в фоне: {e}", exc_info=True)
        await bot.send_message(
            chat_id=chat_id,
            text=f"Произошла ошибка при создании изображения: {str(e)}",
            reply_to_message_id=reply_to_msg_id
        )
    finally:
        try:
            await bot.unpin_chat_message(chat_id=chat_id)
            await bot.delete_message(chat_id=chat_id, message_id=status_msg_id)
        except Exception:
            pass
        context.chat_data['generating_image'] = False
