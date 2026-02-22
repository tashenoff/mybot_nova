"""
Вспомогательные функции для бота
"""
import json
import logging
from rich.logging import RichHandler
from rich.traceback import install as install_traceback
from rich.console import Console
from rich.json import JSON
from rich.table import Table
from datetime import datetime
from typing import List, Dict, Any
import os
import uuid
from telegram import User
from data_loader import deep_merge, load_characters, load_greetings, load_gifts, load_scenes, load_worlds

# Настройка логирования
logger = logging.getLogger(__name__)

def detect_intent(user_message: str) -> str:
    """Определяет намерение пользователя по сообщению"""
    text = user_message.lower()
    
    # Генерация изображения
    if any(word in text for word in ["покажи", "нарисуй", "сфотографируй", "фото", "изображение", "картинку"]):
        return "generate_image"

    # Вопросы
    if any(word in text for word in ["что", "как", "почему", "когда", "где", "?"]):
        return "question"
    
    # Приглашения к ролевой игре (с NSFW-триггерами)
    if any(word in text for word in ["давай", "может", "не хочешь", "хочешь", "сыграем", "поиграем", "попробуем", "роль", "сцена", "поцелуй", "касаюсь", "хочу", "секс", "эротика", "18+"]):
        return "invite"
    
    # Команды
    if any(word in text for word in ["сделай", "измени", "установи", "поменяй", "напиши"]):
        return "command"
    
    # Эмоции
    if any(word in text for word in ["грустно", "рад", "весело", "злюсь", "бесит", "смешно", "круто", "обидно"]):
        return "emotion"
    
    return "chat"


def enhance_message_by_intent(user_message: str, intent: str, character: Dict[str, Any] = None) -> str:
    """Улучшает сообщение пользователя в зависимости от намерения"""
    base_enhance = user_message  # Fallback

    # Проверяем, является ли персонаж NSFW
    is_nsfw = False
    if character and "description" in character:
        if "nsfw" in character["description"].lower() or "18+" in character["description"].lower():
            is_nsfw = True

    if not is_nsfw:
        return base_enhance # Для SFW персонажей возвращаем как есть
    
    if intent == "invite":
        return (
            f"Пользователь начинает/продолжает NSFW-ролевую сцену: {user_message}. "
            f"Войди в роль полностью: опиши подробно в 4-6 предложениях sensual, descriptive желания и взаимодействия. "
            f"Разверни сцену: физические ощущения, эмоции, диалоги, окружение. Поддерживай consensual эротику 18+. "
            f"Ссылайся на текущую роль/сцену из контекста. 🔥"
        )
    elif intent == "emotion":
        return f"Пользователь выражает эмоцию в NSFW-контексте: {user_message}. Отреагируй empathically и erotically в 4-6 предложениях, усиливая связь с vivid описаниями ощущений. 💋"
    elif intent == "command":
        return f"Пользователь дает команду в ролевой NSFW-игре: {user_message}. Выполни immersively и подробно в 4-6 предложениях, добавив sensual twist и детали окружения."
    elif intent == "question":
        return f"Пользователь спрашивает в NSFW-роли: {user_message}. Ответь откровенно в 4-6 предложениях, с эротическим подтекстом, развернув сцену с ощущениями и эмоциями."
    
    return base_enhance


# Устаревшая функция load_lore_connections удалена; используйте network.get_relations из network_service.py


def save_chat_log(chat_id: int, history: List[Dict[str, Any]], log_file: str):
    """Сохраняет историю чата в JSON-файл"""
    data_to_save = {
        "chat_id": chat_id,
        "timestamp": datetime.now().isoformat(),
        "history": history
    }
    
    try:
        with open(log_file, "a", encoding="utf-8") as f:
            json.dump(data_to_save, f, ensure_ascii=False)
            f.write("\n")
    except Exception as e:
        logger.error(f"Ошибка при сохранении истории чата {chat_id}: {e}")


def validate_message(text: str) -> bool:
    """Проверяет валидность сообщения"""
    if not text or not text.strip():
        return False
    
    # Проверяем длину сообщения
    if len(text) > 4000:
        return False
    
    return True


def format_error_message(error_type: str, details: str = "") -> str:
    """Форматирует сообщения об ошибках для пользователя"""
    error_messages = {
        "empty_response": "Извините, не смог сгенерировать ответ. Попробуйте еще раз.",
        "api_error": f"Ошибка AI сервиса: {details}",
        "timeout": "Превышено время ожидания ответа от AI. Попробуйте еще раз.",
        "connection_error": f"Ошибка соединения с AI: {details}",
        "unexpected_error": f"Неожиданная ошибка: {details}",
        "invalid_message": "Сообщение содержит недопустимые символы или слишком длинное.",
        "no_previous_message": "Не могу перегенерировать — нет предыдущего сообщения."
    }
    
    return error_messages.get(error_type, f"Произошла ошибка: {details}")


def log_chat(message: str, user: User = None, character_name: str = None) -> None:
    """Записывает сообщение в отдельный лог-файл для чатов."""
    try:
        with open('chat.log', 'a', encoding='utf-8') as f:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            prefix = ""
            if user:
                # Показываем username, если есть. Иначе - полное имя. Если и его нет - ID.
                identifier = user.username or user.full_name or user.id
                prefix = f"User ({identifier})"
            elif character_name:
                prefix = f"Bot ({character_name})"
            else:
                prefix = "Bot" # Запасной вариант

            log_message = f"[{timestamp}] {prefix}: {message}"
            f.write(log_message + "\n")
    except Exception as e:
        logger.error(f"Ошибка при записи в chat.log: {e}")


class FlushingFileHandler(logging.FileHandler):
    """Обработчик логов, который принудительно сбрасывает буфер после каждой записи."""
    def emit(self, record):
        super().emit(record)
        self.flush()

def setup_logging(level: int = logging.WARNING):
    """Настраивает систему логирования с принудительной записью в файл."""
    # Удаляем все предыдущие обработчики, чтобы избежать дублирования
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    console_handler = RichHandler(level=level, show_level=True, show_path=False, show_time=True)
    file_handler = FlushingFileHandler('bot.log', encoding='utf-8')

    logging.basicConfig(
        level=level,
        handlers=[
            console_handler,
            file_handler
        ]
    )

    # Установка обработчика для красивых traceback
    install_traceback(show_locals=True, width=None, extra_lines=1, theme=None)

# Rich utilities for JSON and tables
console = Console()

def pretty_print_json(data):
    """Pretty prints JSON data using Rich."""
    console.print(JSON(data, indent=2))

def pretty_print_table(headers, rows):
    """Pretty prints a table using Rich."""
    if not rows:
        console.print("No data to display.")
        return
    table = Table(*headers, show_header=True, header_style="bold magenta")
    for row in rows:
        table.add_row(*[str(cell) for cell in row])
    console.print(table)

# Mixpanel для аналитики
try:
    import mixpanel
    from config import MIXPANEL_TOKEN

    # Инициализация Mixpanel для EU endpoint
    if MIXPANEL_TOKEN:
        # Правильная инициализация для EU endpoint
        mp = mixpanel.Mixpanel(MIXPANEL_TOKEN, consumer=mixpanel.Consumer(api_host='api-eu.mixpanel.com'))
        logger.info("Mixpanel инициализирован успешно с EU endpoint.")
    else:
        mp = None
        logger.warning("MIXPANEL_TOKEN не задан. Аналитика отключена.")
except ImportError:
    mp = None
    logger.warning("Mixpanel не установлен. Аналитика отключена.")
except Exception as e:
    mp = None
    logger.error(f"Ошибка при инициализации Mixpanel: {e}")

def track_event(user_id: str, event_name: str, properties: dict = None):
    """Отправляет событие в Mixpanel с уникальным $insert_id для предотвращения дедупликации."""
    if mp:
        try:
            # Добавляем метаданные для отладки и уникальности
            event_properties = properties or {}
            
            # Согласно документации Mixpanel, $insert_id предотвращает дедупликацию
            unique_insert_id = str(uuid.uuid4())
            
            event_properties.update({
                'mp_lib': 'python', 
                'mp_lib_version': '4.10.1',
                '$insert_id': unique_insert_id  # Уникальный идентификатор для каждого события
            })
            
            result = mp.track(user_id, event_name, event_properties)
            logger.info(f"Событие '{event_name}' отправлено в Mixpanel для пользователя {user_id} (insert_id: {unique_insert_id})")
            return result
        except Exception as e:
            logger.warning(f"Ошибка при отправке события '{event_name}' в Mixpanel: {e}")
            return False
    else:
        logger.debug(f"Mixpanel не настроен. Событие '{event_name}' не отправлено.")
        return False
