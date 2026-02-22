import logging
from typing import Dict
import database as db
from time_utils import get_time_of_day, get_greeting, get_current_season
from ai_service_modules.lewdness_processor import lewdness_processor

logger = logging.getLogger(__name__)

async def build_time_context(chat_history, character) -> Dict:
    """Подготавливает контекст времени, сезона, одежды и приветствия."""
    # Получаем и обрабатываем время пользователя
    user_data = await db.add_or_get_user(chat_history.chat_id)
    user_offset = user_data.get("timezone_offset", 0)
    time_of_day, time_of_day_en, user_time = get_time_of_day(user_offset)

    season_ru, season_en = get_current_season(user_offset)

    # Сохраняем время суток в bot_data
    bot_data = getattr(chat_history, 'bot_data', {})
    bot_data['time_of_day'] = time_of_day_en
    chat_history.bot_data = bot_data
    logger.info(f"[TIME] Current hour: {user_time.hour}")
    logger.info(f"[TIME] Set time_of_day to: {time_of_day_en}")
    logger.info(f"[TIME] Season: {season_ru} ({season_en})")
    logger.info(f"[TIME] Updated bot_data: {chat_history.bot_data}")

    # Извлекаем текущую одежду - сначала проверяем lewdness_variants, затем пользовательскую, потом дефолтную
    current_clothing = ""
    
    # Проверяем lewdness_variants на переопределение одежды
    clothing_override, should_override = lewdness_processor.should_override_clothing(
        character, chat_history, "text_prompt"
    )
    
    if should_override:
        current_clothing = clothing_override
        logger.info(f"[CLOTHING] Lewdness override applied: {current_clothing}")
    else:
        # Пытаемся получить пользовательскую одежду
        user_clothing_description = await _get_user_clothing_description(chat_history, character, time_of_day_en)
        
        if user_clothing_description:
            # Используем пользовательскую одежду
            current_clothing = user_clothing_description
            logger.info(f"[CLOTHING] Using custom user clothing: {current_clothing}")
        elif 'image_prompt_template' in character and 'base_character' in character['image_prompt_template']:
            # Проверяем сначала clothing_by_time, потом fallback на базовую одежду
            base_character = character['image_prompt_template']['base_character']
            
            if 'clothing_by_time' in base_character:
                # Используем дефолтную одежду по времени суток
                clothing_by_time = base_character['clothing_by_time']
                if time_of_day_en in clothing_by_time:
                    clothing_info = clothing_by_time[time_of_day_en]
                    accessories_str = ', '.join(clothing_info.get('accessories', []))
                    current_clothing = f"{clothing_info.get('clothing_type', '')} Цвет: {clothing_info.get('clothing_color', '')}. Аксессуары: {accessories_str}."
                    logger.info(f"[CLOTHING] Set default current_clothing for {time_of_day_en}: {current_clothing}")
                else:
                    logger.info(f"[CLOTHING] No default clothing for {time_of_day_en}")
            else:
                # Fallback на базовую одежду персонажа если нет clothing_by_time
                clothing_type = base_character.get('clothing_type', '')
                clothing_color = base_character.get('clothing_color', '')
                
                if clothing_type:
                    if clothing_color:
                        current_clothing = f"{clothing_type} Цвет: {clothing_color}"
                    else:
                        current_clothing = clothing_type
                    logger.info(f"[CLOTHING] Using fallback base clothing: {current_clothing}")
                else:
                    logger.info("[CLOTHING] No base clothing_type found")
        else:
            logger.info("[CLOTHING] No base_character in character profile")

    greeting = get_greeting(time_of_day)

    return {
        'time_of_day': time_of_day,
        'time_of_day_en': time_of_day_en,
        'season_ru': season_ru,
        'season_en': season_en,
        'current_clothing': current_clothing,
        'greeting': greeting
    }


async def _get_user_clothing_description(chat_history, character, time_of_day_en) -> str:
    """
    Получает описание пользовательской одежды для AI контекста.
    Возвращает строку описания одежды на русском языке для промпта персонажа.
    """
    try:
        user_id = chat_history.chat_id
        character_id = character.get('id')
        
        if not user_id or not character_id:
            logger.info(f"[CLOTHING_AI] Отсутствуют user_id или character_id")
            return ""
        
        # Импортируем систему одежды
        from clothing_system.clothing_db_service import clothing_db_service
        from clothing_system import clothing_data_loader
        
        # Получаем выбор пользователя
        user_clothing_selection = await clothing_db_service.get_user_clothing_selection(
            user_id, character_id
        )
        
        if not user_clothing_selection:
            logger.info(f"[CLOTHING_AI] Пользователь {user_id} не выбрал одежду для {character_id}")
            return ""
        
        # Получаем данные об одежде
        clothing_item = clothing_data_loader.clothing_loader.get_clothing_item(
            character_id, user_clothing_selection
        )
        
        if not clothing_item:
            logger.error(f"[CLOTHING_AI] Не найдена одежда {user_clothing_selection} для {character_id}")
            return ""
        
        # Формируем описание для AI на русском языке как в системе clothing_by_time
        clothing_type = clothing_item.get('clothing_type', '')
        clothing_color = clothing_item.get('clothing_color', '')
        accessories = clothing_item.get('accessories', [])
        ai_description = clothing_item.get('ai_description', '')
        
        # Приоритет: ai_description > структурированное описание > fallback
        if ai_description:
            clothing_description = ai_description
        elif clothing_type or clothing_color or accessories:
            # Формируем как в clothing_by_time
            parts = []
            if clothing_type:
                if clothing_color:
                    parts.append(f"{clothing_type} Цвет: {clothing_color}")
                else:
                    parts.append(clothing_type)
            elif clothing_color:
                parts.append(f"Цвет: {clothing_color}")
            
            if accessories:
                accessories_str = ', '.join(accessories)
                parts.append(f"Аксессуары: {accessories_str}")
            
            clothing_description = '. '.join(parts) + '.'
        else:
            # Фоллбэк на name и description
            name = clothing_item.get('name', '')
            description = clothing_item.get('description', '')
            
            if name and description:
                clothing_description = f"{name}: {description}"
            elif name:
                clothing_description = name
            elif description:
                clothing_description = description
            else:
                # Последний фоллбэк на ключевые слова
                prompt_keywords = clothing_item.get('prompt_keywords', [])
                if prompt_keywords:
                    clothing_description = f"специальная одежда: {', '.join(prompt_keywords)}"
                else:
                    clothing_description = "специальная одежда"
        
        logger.info(f"[CLOTHING_AI] Создано описание пользовательской одежды: {clothing_description}")
        return clothing_description
        
    except Exception as e:
        logger.error(f"[CLOTHING_AI] Ошибка при получении описания одежды: {e}")
        import traceback
        logger.error(f"[CLOTHING_AI] Traceback: {traceback.format_exc()}")
        return ""
