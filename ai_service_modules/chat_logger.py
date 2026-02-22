from datetime import datetime
import sys
import os

# Добавляем родительскую директорию в путь для импорта
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Импортируем из старого utils.py (не из пакета utils/)
import utils as legacy_utils


def log_chat_history(chat_history):
    """Сохраняет историю чата в лог файл"""
    log_file = f"chat_logs_{datetime.now().strftime('%Y-%m-%d')}.json"
    history_data = [msg.to_dict() for msg in chat_history.messages]
    legacy_utils.save_chat_log(chat_history.chat_id, history_data, log_file)
