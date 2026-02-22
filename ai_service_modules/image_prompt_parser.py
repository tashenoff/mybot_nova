import re
import logging
from typing import Tuple, Optional

logger = logging.getLogger(__name__)

def extract_image_prompt(full_response: str, user_request: str = None) -> Tuple[str, Optional[str]]:
    """
    Упрощенная версия извлечения промпта для изображения из ответа AI.
    Теперь просто ищет теги [IMG:...] или IMG: и передает весь текст AI для умного анализа.
    Возвращает очищенный ответ и промпт для анализа визуальным анализатором.
    """
    logger.info("🧠 [AI_IMAGE_PARSER] Анализирую ответ AI на наличие запросов изображений...")
    logger.debug(f"🧠 [AI_IMAGE_PARSER] Полный ответ AI: {full_response}")
    
    cleaned_response = full_response
    image_prompt = None

    # 1. Ищем явные теги изображений [IMG:...] 
    image_prompt_match = re.search(r'\[IMG:(.*?)\]', full_response, re.DOTALL)

    if image_prompt_match:
        raw_prompt = image_prompt_match.group(1).strip()
        logger.info(f"📸 [AI_IMAGE_PARSER] AI явно запросил изображение: '{raw_prompt}'")
        image_prompt = raw_prompt
        cleaned_response = full_response.replace(image_prompt_match.group(0), "").strip()
        logger.info(f"✂️ [AI_IMAGE_PARSER] Убрал тег [IMG:...] из ответа")
    else:
        # 2. Ищем альтернативный формат IMG: в начале строки
        lines = full_response.split('\n')
        temp_lines = []
        for line in lines:
            stripped_line = line.strip()
            if stripped_line.startswith("IMG:"):
                raw_prompt = stripped_line[4:].strip()
                logger.info(f"📸 [AI_IMAGE_PARSER] Найден альтернативный формат IMG: '{raw_prompt}'")
                image_prompt = raw_prompt
            else:
                temp_lines.append(line)
        if image_prompt:
            cleaned_response = "\n".join(temp_lines).strip()
            logger.info(f"✂️ [AI_IMAGE_PARSER] Убрал строку IMG: из ответа")

    # 3. Если нет явных тегов, используем весь текст AI для умного анализа
    if not image_prompt:
        logger.info("🧠 [AI_IMAGE_PARSER] Нет явных тегов - передаем весь текст AI для умного анализа")
        image_prompt = full_response  # Весь текст пойдет на анализ визуальным анализатором
        print(f"🧠 AI текст будет проанализирован на визуальные элементы: {full_response[:100]}...")

    return cleaned_response, image_prompt
