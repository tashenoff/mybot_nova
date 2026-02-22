"""
Image Generation API endpoints for web frontend
"""
import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
import sys
import os
import asyncio
import uuid

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from models import ChatHistory
from shared_services import get_ai_service
import database as db
from utils import load_characters
from config import ENABLE_AI_IMAGE_GENERATION, FREE_IMAGES_PER_DAY, ADMIN_USER_IDS, ADMIN_UNLIMITED_IMAGES
from .image_tasks import task_manager, TaskStatus
from telegram_image_storage import telegram_storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/image", tags=["image"])


# Pydantic schemas
class GenerateImageRequest(BaseModel):
    user_id: int
    character_id: str
    scene_id: Optional[str] = None
    prompt: Optional[str] = None  # Опциональный кастомный промпт
    is_final_prompt: Optional[bool] = False  # Флаг что промпт уже финальный и не требует обработки
    style_override: Optional[str] = None


class GenerateImageResponse(BaseModel):
    success: bool
    task_id: Optional[str] = None
    message: str
    show_modal: Optional[bool] = False
    modal_options: Optional[dict] = None


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: int
    image_url: Optional[str] = None
    prompt: Optional[str] = None
    error: Optional[str] = None
    remaining_free: Optional[int] = None
    remaining_bonus: Optional[int] = None


async def _generate_image_task(
    task_id: str,
    user_id: int,
    character_id: str,
    scene_id: Optional[str],
    prompt: str,
    style_override: Optional[str],
    is_admin: bool,
    is_free_gen: bool,
    is_custom_prompt: bool = False
):
    """Фоновая задача генерации изображения"""
    try:
        task = task_manager.get_task(task_id)
        if not task:
            logger.error(f"[TASK] Задача {task_id} не найдена")
            return
        
        # Обновляем статус
        task.status = TaskStatus.PROCESSING
        task_manager.update_progress(task_id, 10)
        
        # Загружаем персонажей
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            task_manager.fail_task(task_id, f"Персонаж {character_id} не найден")
            return
        
        task_manager.update_progress(task_id, 20)
        
        # Получаем AI service
        ai_service = get_ai_service()
        ai_image_service = ai_service.image_service if hasattr(ai_service, 'image_service') else None
        
        if not ai_image_service:
            task_manager.fail_task(task_id, "Сервис генерации изображений недоступен")
            return
        
        task_manager.update_progress(task_id, 30)
        
        # Подготавливаем bot_data
        bot_data = {
            'user_id': user_id,
            'chat_id': user_id
        }
        
        # Получаем lewdness_level
        lewdness_level = 0
        try:
            await db.add_or_get_user(user_id)
            chat_history = await db.get_chat_history(user_id, characters)
            lewdness_level = getattr(chat_history, 'lewdness_level', 0)
        except Exception as e:
            logger.warning(f"[IMAGE_API] Не удалось получить lewdness: {e}")
        
        task_manager.update_progress(task_id, 40)
        
        # Создаем callback для обновления прогресса в реальном времени
        async def progress_callback(progress: int):
            """Callback для обновления прогресса от API генерации"""
            # Масштабируем прогресс от API (0-100) в диапазон 40-95
            scaled_progress = 40 + int(progress * 0.55)
            task_manager.update_progress(task_id, min(scaled_progress, 95))
            logger.debug(f"[IMAGE_API] Прогресс задачи {task_id}: {scaled_progress}%")
        
        # is_custom_prompt уже передан как параметр

        # Генерируем изображение с callback
        result = await asyncio.wait_for(
            ai_image_service.generate_image_from_text_prompt(
                character=character,
                text_prompt=prompt,
                lewdness_level=lewdness_level,
                progress_callback=progress_callback,
                bot_data=bot_data,
                scene_id=scene_id,
                is_custom_prompt=is_custom_prompt,
                style_override=style_override
            ),
            timeout=400.0
        )
        
        # Распаковываем результат (теперь это кортеж: (image_url, final_prompt))
        if isinstance(result, tuple):
            generated_image_url, final_prompt = result
        else:
            # Обратная совместимость, если вернулся только URL
            generated_image_url = result
            final_prompt = prompt
        
        # Сохраняем финальный промпт в задаче
        if final_prompt:
            task_manager.update_prompt(task_id, final_prompt)
            logger.info(f"[IMAGE_API] Финальный промпт сохранен в задаче {task_id}")
        
        if not generated_image_url:
            task_manager.fail_task(task_id, "Не удалось сгенерировать изображение")
            return
        
        task_manager.update_progress(task_id, 96)
        
        # Сохраняем изображение в Telegram Storage
        telegram_file_id = None
        try:
            logger.info(f"[IMAGE_API] Сохранение изображения в Telegram Storage...")
            
            file_id = await telegram_storage.save_image(
                image_url=generated_image_url,
                user_id=user_id,
                character_id=character_id,
                prompt=prompt,
                scene_id=scene_id,
                lewdness_level=lewdness_level
            )
            
            if file_id:
                telegram_file_id = file_id
                # Получаем URL по file_id
                telegram_url = await telegram_storage.get_file_url(file_id)
                if telegram_url:
                    logger.info(f"[IMAGE_API] Изображение сохранено в Telegram: {file_id}")
                    generated_image_url = telegram_url
                else:
                    logger.warning(f"[IMAGE_API] Не удалось получить URL из Telegram, используем оригинальный")
            else:
                logger.warning(f"[IMAGE_API] Не удалось сохранить в Telegram, используем оригинальный URL")
        except Exception as telegram_error:
            logger.error(f"[IMAGE_API] Ошибка сохранения в Telegram: {telegram_error}")
            # Продолжаем с оригинальным URL
        
        # Сохраняем метаданные в БД
        try:
            await db.save_generated_image(
                user_id=user_id,
                character_id=character_id,
                image_url=generated_image_url,
                telegram_file_id=telegram_file_id,
                scene_id=scene_id,
                lewdness_level=lewdness_level
            )
            logger.info(f"[IMAGE_API] Метаданные изображения сохранены в БД")
        except Exception as db_error:
            logger.error(f"[IMAGE_API] Ошибка сохранения в БД: {db_error}")
            # Продолжаем работу даже если не удалось сохранить в БД
        
        task_manager.update_progress(task_id, 98)
        
        # Преобразуем путь в URL (если не из Telegram)
        if not generated_image_url.startswith(('http://', 'https://')):
            if 'images/' in generated_image_url:
                relative_path = generated_image_url.split('images/')[-1]
                generated_image_url = f"/images/{relative_path}"
        
        # Обновляем счетчики (пропускаем для админов только если у них безлимит)
        admin_has_unlimited = is_admin and ADMIN_UNLIMITED_IMAGES
        if not admin_has_unlimited:
            if is_free_gen:
                await db.increment_free_images_today(user_id)
            else:
                await db.decrement_bonus_images_today(user_id)
        
        # Завершаем задачу успешно
        task_manager.complete_task(task_id, generated_image_url)
        logger.info(f"[IMAGE_API] Задача {task_id} завершена: {generated_image_url}")
        
    except asyncio.TimeoutError:
        task_manager.fail_task(task_id, "Превышено время ожидания генерации")
    except Exception as e:
        logger.error(f"[IMAGE_API] Ошибка в задаче {task_id}: {e}", exc_info=True)
        task_manager.fail_task(task_id, str(e))


@router.post("/generate", response_model=GenerateImageResponse)
async def generate_image(request: GenerateImageRequest, background_tasks: BackgroundTasks):
    """
    Генерировать изображение персонажа
    
    Args:
        request: Запрос с user_id, character_id, scene_id, prompt
        
    Returns:
        URL сгенерированного изображения
    """
    """
    Создает задачу генерации изображения и возвращает task_id.
    Генерация происходит в фоне, статус можно проверить через /image/task/{task_id}
    """
    try:
        logger.info(f"[IMAGE_API] Запрос на генерацию от пользователя {request.user_id}")
        
        # Проверяем, включена ли генерация изображений
        if not ENABLE_AI_IMAGE_GENERATION:
            raise HTTPException(status_code=403, detail="Генерация изображений отключена")
        
        # Загружаем персонажей для проверки
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == request.character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {request.character_id} не найден")
        
        # Проверяем настройки генерации
        gen_settings = character.get("ai_image_generation_settings", {})
        is_admin = request.user_id in ADMIN_USER_IDS
        
        if not gen_settings.get("enabled") and not is_admin:
            raise HTTPException(status_code=403, detail="Генерация изображений для этого персонажа отключена")
        
        # Проверяем лимиты (админы получают безлимит только если ADMIN_UNLIMITED_IMAGES=true)
        admin_has_unlimited = is_admin and ADMIN_UNLIMITED_IMAGES
        
        if not admin_has_unlimited:
            free_today = await db.get_free_images_today(request.user_id)
            bonus_today = await db.get_bonus_images_today(request.user_id)
            can_generate_free = free_today < FREE_IMAGES_PER_DAY
            can_use_bonus = bonus_today > 0
            
            if not can_generate_free and not can_use_bonus:
                raise HTTPException(
                    status_code=429, 
                    detail=f"Исчерпан лимит генераций ({FREE_IMAGES_PER_DAY} бесплатных в день)"
                )
            
            is_free_gen = can_generate_free
        else:
            is_free_gen = True
        
        # Определяем промпт и тип генерации
        # ВАЖНО: проверяем именно is None, а не truthiness
        if request.prompt is None:
            # Промпт не указан - показываем модальное окно
            logger.info(f"[IMAGE_API] Промпт не указан (None), показываем модальное окно выбора типа генерации")

            return GenerateImageResponse(
                success=True,
                message="Выберите тип генерации изображения",
                show_modal=True,
                modal_options={
                    "title": "Выберите тип генерации",
                    "options": [
                        {
                            "id": "auto",
                            "label": "🤖 Автоматическая генерация",
                            "description": "Использовать стандартный промпт персонажа"
                        },
                        {
                            "id": "custom",
                            "label": "✏️ Ввести свой промпт",
                            "description": "Написать собственное описание изображения"
                        }
                    ]
                }
            )
        elif request.prompt == "auto":
            # Автоматическая генерация - получаем последнее сообщение персонажа
            try:
                await db.add_or_get_user(request.user_id)
                chat_history = await db.get_chat_history(request.user_id, characters)
                
                # Находим последнее сообщение персонажа
                last_ai_message = None
                for msg in reversed(chat_history.messages):
                    # msg это объект ChatMessage, используем атрибуты напрямую
                    if hasattr(msg, 'role') and msg.role == 'assistant':
                        last_ai_message = msg.content if hasattr(msg, 'content') else ''
                        break
                    # Если это словарь (fallback для старой структуры)
                    elif isinstance(msg, dict) and msg.get('role') == 'assistant':
                        last_ai_message = msg.get('content', '')
                        break
                
                if last_ai_message:
                    image_prompt = last_ai_message
                    logger.info(f"[IMAGE_API] Автоматическая генерация: используется последнее сообщение ИИ: '{image_prompt[:100]}...'")
                else:
                    # Если нет сообщений ИИ, используем дефолтный промпт
                    image_prompt = ""
                    logger.warning(f"[IMAGE_API] Нет сообщений ИИ в истории, используется пустой промпт")
                
                is_custom_prompt = False
            except Exception as e:
                logger.error(f"[IMAGE_API] Ошибка получения последнего сообщения ИИ: {e}")
                image_prompt = ""
                is_custom_prompt = False
        else:
            # Кастомный промпт от пользователя
            image_prompt = request.prompt
            # Если флаг is_final_prompt=True, значит промпт уже полный и финальный
            # В этом случае is_custom_prompt=True чтобы НЕ добавлять описание персонажа
            # Иначе это новый кастомный промпт, который тоже нужно использовать как есть
            is_custom_prompt = True  # Всегда True для кастомных промптов - не добавляем базовое описание

        # Валидация кастомного промпта (фильтр обнаженки отключен)
        if image_prompt and not request.is_final_prompt:
            # Валидация только для НЕ финальных промптов
            # Проверяем, что промпт не пытается изменить базовую внешность персонажа
            prompt_lower = image_prompt.lower()
            character_name = character.get('name', '').lower()
            if character_name and any(word in prompt_lower for word in ['изменить', 'сменить', 'другая', 'новая', 'другой']):
                if any(char_word in prompt_lower for char_word in character_name.split()):
                    logger.warning(f"[IMAGE_API] Попытка изменить внешность персонажа {character_name} в промпте: {image_prompt}")
                    raise HTTPException(
                        status_code=400,
                        detail="Нельзя изменять внешность или базовые характеристики персонажа."
                    )

        logger.info(f"[IMAGE_API] Используется промпт: '{image_prompt}' (is_custom={is_custom_prompt}, is_final={request.is_final_prompt})")

        # Создаем задачу
        task_id = str(uuid.uuid4())
        task_manager.create_task(
            task_id,
            request.user_id,
            request.character_id,
            request.scene_id,
            image_prompt
        )

        # Запускаем генерацию в фоне
        background_tasks.add_task(
            _generate_image_task,
            task_id,
            request.user_id,
            request.character_id,
            request.scene_id,
            image_prompt,
            request.style_override,
            is_admin,
            is_free_gen,
            is_custom_prompt
        )

        logger.info(f"[IMAGE_API] Создана задача {task_id}, генерация запущена в фоне")

        return GenerateImageResponse(
            success=True,
            task_id=task_id,
            message="Генерация запущена, проверяйте статус"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[IMAGE_API] Ошибка при создании задачи: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@router.get("/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    """
    Получить статус задачи генерации изображения
    """
    try:
        task = task_manager.get_task(task_id)
        
        if not task:
            raise HTTPException(status_code=404, detail="Задача не найдена")
        
        # Получаем лимиты если задача завершена
        remaining_free = None
        remaining_bonus = None
        
        if task.status == TaskStatus.COMPLETED:
            is_admin = task.user_id in ADMIN_USER_IDS
            if not is_admin:
                free_today = await db.get_free_images_today(task.user_id)
                bonus_today = await db.get_bonus_images_today(task.user_id)
                remaining_free = max(0, FREE_IMAGES_PER_DAY - free_today)
                remaining_bonus = bonus_today
        
        return TaskStatusResponse(
            task_id=task.task_id,
            status=task.status,
            progress=task.progress,
            image_url=task.image_url,
            prompt=task.prompt,
            error=task.error,
            remaining_free=remaining_free,
            remaining_bonus=remaining_bonus
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[IMAGE_API] Ошибка при получении статуса задачи: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@router.get("/limits/{user_id}")
async def get_image_limits(user_id: int):
    """
    Получить информацию о лимитах генерации для пользователя
    
    Args:
        user_id: ID пользователя
        
    Returns:
        Информация о доступных генерациях
    """
    try:
        is_admin = user_id in ADMIN_USER_IDS
        admin_has_unlimited = is_admin and ADMIN_UNLIMITED_IMAGES
        
        if admin_has_unlimited:
            return {
                "is_admin": True,
                "free_remaining": None,
                "bonus_remaining": None,
                "total_free_limit": FREE_IMAGES_PER_DAY,
                "message": "Безлимитная генерация (админ)"
            }
        
        # Даже для админов показываем лимиты, если безлимит отключен
        free_today = await db.get_free_images_today(user_id)
        bonus_today = await db.get_bonus_images_today(user_id)
        free_remaining = FREE_IMAGES_PER_DAY - free_today
        
        return {
            "is_admin": is_admin,
            "free_remaining": max(0, free_remaining),
            "bonus_remaining": bonus_today,
            "total_free_limit": FREE_IMAGES_PER_DAY,
            "message": f"Доступно: {max(0, free_remaining)} бесплатных + {bonus_today} бонусных генераций"
        }
        
    except Exception as e:
        logger.error(f"[IMAGE_API] Ошибка при получении лимитов: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении лимитов: {str(e)}")


@router.get("/gallery/{user_id}")
async def get_user_gallery(user_id: int, character_id: Optional[str] = None, limit: int = 50):
    """
    Получить галерею сгенерированных изображений пользователя
    
    Args:
        user_id: ID пользователя
        character_id: Фильтр по персонажу (опционально)
        limit: Максимальное количество изображений (по умолчанию 50)
        
    Returns:
        Список сгенерированных изображений
    """
    try:
        images = await db.get_user_generated_images(
            user_id=user_id,
            character_id=character_id,
            limit=min(limit, 100)  # Ограничиваем максимум 100
        )
        
        logger.info(f"[IMAGE_API] Получена галерея для пользователя {user_id}: {len(images)} изображений")
        
        return {
            "success": True,
            "images": images,
            "count": len(images)
        }
        
    except Exception as e:
        logger.error(f"[IMAGE_API] Ошибка при получении галереи: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка при получении галереи: {str(e)}")


@router.get("/prompt-parts/{character_id}")
async def get_prompt_parts(
    character_id: str,
    user_id: int,
    include_clothing: bool = False,
    include_accessories: bool = False
):
    """
    Получить части промпта (стиль, персонаж, действие) для редактирования
    
    Args:
        character_id: ID персонажа
        user_id: ID пользователя (для получения пользовательской одежды)
        
        Returns:
            Часть промпта: style, character, action (пустое для заполнения)
    """
    try:
        # Загружаем персонажа
        characters = load_characters()
        character = next((c for c in characters if c.get('id') == character_id), None)
        
        if not character:
            raise HTTPException(status_code=404, detail=f"Персонаж {character_id} не найден")
        
        # Получаем стилистику
        image_prompt_template = character.get("image_prompt_template", {})
        style = image_prompt_template.get("style", "")
        
        # Получаем базовое описание персонажа
        base_character = image_prompt_template.get("base_character", {})
        
        character_parts = []
        
        # Основное описание
        if base_character.get("character"):
            character_parts.append(base_character["character"])
        
        # Волосы (проверяем кастомные от пользователя)
        custom_hair = None
        try:
            await db.add_or_get_user(user_id)
            chat_history = await db.get_chat_history(user_id, characters)
            
            from clothing_system.clothing_manager import clothing_manager
            current_clothing = await clothing_manager.get_current_clothing_for_character(
                user_id, character_id, "day"
            )
            if current_clothing:
                custom_hair = current_clothing.get('hair_color')
        except Exception as e:
            logger.warning(f"[PROMPT_PARTS] Не удалось получить кастомные волосы: {e}")
        
        if custom_hair:
            character_parts.append(custom_hair)
        else:
            hair_color = base_character.get("hair_color", "")
            hair_style = base_character.get("hair_style", "")
            if hair_color and hair_style:
                character_parts.append(f"{hair_color} hair, {hair_style}")
            elif hair_color:
                character_parts.append(f"{hair_color} hair")
            elif hair_style:
                character_parts.append(hair_style)
        
        # Глаза
        if base_character.get("eye_color"):
            character_parts.append(f"{base_character['eye_color']} eyes")
        
        # Ушки и хвост
        if base_character.get("ears"):
            character_parts.append(base_character["ears"])
        if base_character.get("tail"):
            character_parts.append(base_character["tail"])
        
        # Аксессуары
        # Accessories
        accessories = base_character.get("accessories", [])
        accessory_tokens = []
        if accessories:
            accessory_tokens.extend(accessories)
        if include_accessories and accessories:
            character_parts.extend(accessories)

        custom_clothing = []
        try:
            from clothing_system.clothing_prompt_service import clothing_prompt_service
            clothing_keywords = await clothing_prompt_service.get_clothing_keywords_for_prompt(
                user_id, character_id, "day"
            )
            if clothing_keywords:
                custom_clothing = clothing_keywords
                accessory_tokens.extend(clothing_keywords)
        except Exception as e:
            logger.warning(f"[PROMPT_PARTS] Failed to load clothing keywords: {e}")

        if include_clothing:
            if custom_clothing:
                character_parts.extend(custom_clothing)
            else:
                clothing_color = base_character.get("clothing_color", "")
                clothing_type = base_character.get("clothing_type", "")
                if clothing_color and clothing_type:
                    character_parts.append(f"{clothing_color} {clothing_type}")
                elif clothing_type:
                    character_parts.append(clothing_type)
        character_prompt = ", ".join(filter(None, character_parts))
        
        logger.info(f"[PROMPT_PARTS] Получены части промпта для {character_id}")
        
        return {
            "success": True,
            "style": style,
            "style_variants": image_prompt_template.get("style_variants", {}),
            "character": character_prompt,
            "accessories": accessory_tokens,
            "action": ""  # Пустое для заполнения пользователем
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[PROMPT_PARTS] Ошибка при получении частей промпта: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")
