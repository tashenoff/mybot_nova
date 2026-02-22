
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.utility_handlers import lewdness_command
from models import ChatHistory

@pytest.mark.asyncio
async def test_lewdness_command_set_level():
    # Arrange
    update = MagicMock()
    update.effective_chat.id = 123
    update.message = AsyncMock()
    
    context = MagicMock()
    context.args = ["80"]

    chat_history = ChatHistory(chat_id=123, messages=[], style="test", lewdness_level=50)

    # Act
    with patch('database.get_chat_history', AsyncMock(return_value=chat_history)) as mock_get_history, \
         patch('database.save_chat_history', AsyncMock()) as mock_save_history:
        await lewdness_command(update, context)

    # Assert
    mock_get_history.assert_called_once_with(123)
    assert chat_history.lewdness_level == 80
    mock_save_history.assert_called_once_with(chat_history)
    update.message.reply_text.assert_called_with("Уровень пошлости установлен на 80%.")

@pytest.mark.asyncio
async def test_lewdness_command_invalid_input():
    # Arrange
    update = MagicMock()
    update.effective_chat.id = 123
    update.message = AsyncMock()
    
    context = MagicMock()
    context.args = ["abc"]

    chat_history = ChatHistory(chat_id=123, messages=[], style="test", lewdness_level=50)

    # Act
    with patch('database.get_chat_history', AsyncMock(return_value=chat_history)) as mock_get_history, \
         patch('database.save_chat_history', AsyncMock()) as mock_save_history:
        await lewdness_command(update, context)

    # Assert
    mock_get_history.assert_called_once_with(123)
    mock_save_history.assert_not_called()
    update.message.reply_text.assert_called_with("Ошибка. Введите число от 0 до 100.")

@pytest.mark.asyncio
async def test_lewdness_command_get_level():
    # Arrange
    update = MagicMock()
    update.effective_chat.id = 123
    update.message = AsyncMock()
    
    context = MagicMock()
    context.args = []

    chat_history = ChatHistory(chat_id=123, messages=[], style="test", lewdness_level=75)

    # Act
    with patch('database.get_chat_history', AsyncMock(return_value=chat_history)) as mock_get_history:
        await lewdness_command(update, context)

    # Assert
    mock_get_history.assert_called_once_with(123)
    update.message.reply_text.assert_called_with("Текущий уровень пошлости: 75%.\nИспользование: /lewdness <0-100>")
