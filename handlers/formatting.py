import re
import logging

logger = logging.getLogger(__name__)

# Словарь для сопоставления эмоций и эмодзи
EMOTION_EMOJI_MAP = {
    "neutral": "😐",
    "happy": "😊",
    "angry": "😠",
    "seductive": "😏",
    "pouting": "😡",
    "pain": "😖"
}

def escape_markdown_v2(text: str) -> str:
    """Экранирует специальные символы для Markdown V2."""
    # Символы, которые нужно экранировать в Markdown V2
    escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in escape_chars:
        text = text.replace(char, f'\\{char}')
    return text

def clean_incomplete_tags(text: str) -> str:
    """Удаляет незакрытые теги <e> и <d>."""
    # Удаляем незакрытые <e> теги
    text = re.sub(r'<e>(?![^<]*</e>)[^<]*(?:<[^/][^>]*>[^<]*)*$', '', text)
    # Удаляем незакрытые <d> теги  
    text = re.sub(r'<d>(?![^<]*</d>)[^<]*(?:<[^/][^>]*>[^<]*)*$', '', text)
    # Удаляем одиночные открывающие теги
    text = re.sub(r'<e>(?![^<]*</e>)', '', text)
    text = re.sub(r'<d>(?![^<]*</d>)', '', text)
    # Удаляем одиночные закрывающие теги
    text = re.sub(r'</e>(?![^<]*<e>)', '', text)
    text = re.sub(r'</d>(?![^<]*<d>)', '', text)
    return text

def format_reply_with_tags(reply: str) -> str:
    """Упрощенная функция очистки тегов без Markdown форматирования."""
    if not reply:
        return ""
    
    try:
        # Просто удаляем все кастомные теги, не заменяя их на Markdown
        reply = re.sub(r'<e>(.*?)</e>', r'\1', reply, flags=re.DOTALL)  # Убираем теги эмоций
        reply = re.sub(r'<d>(.*?)</d>', r'\1', reply, flags=re.DOTALL)  # Убираем теги описаний
        
        # Удаляем незакрытые теги
        reply = re.sub(r'</?[ed]>', '', reply)
        
        return reply.strip()
        
    except Exception as e:
        logger.error(f"Ошибка при очистке тегов: {e}")
        # В случае ошибки возвращаем текст без форматирования
        clean_reply = re.sub(r'<[^>]*>', '', reply)  # Удаляем все теги
        return clean_reply.strip()
