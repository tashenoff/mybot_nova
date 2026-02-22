
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from handlers.base_handlers import help_command, start_command

@pytest.mark.asyncio
async def test_help_command():
    # Arrange
    update = MagicMock()
    update.effective_user.id = 123
    update.message = AsyncMock()
    
    context = MagicMock()
    context.bot = AsyncMock()

    # Act
    with patch('database.add_or_get_user', new_callable=AsyncMock) as mock_add_or_get_user:
        mock_add_or_get_user.return_value = {'stars_balance': 10}
        await help_command(update, context)

    # Assert
    update.message.reply_text.assert_called_once()
    call_args = update.message.reply_text.call_args
    text = call_args[0][0]
    assert "Ваш баланс: 10 звезд" in text
    assert "Venice AI - Помощь" in text

@pytest.mark.asyncio
async def test_help_command_no_balance():
    # Arrange
    update = MagicMock()
    update.effective_user.id = 1234
    update.message = AsyncMock()
    context = MagicMock()

    # Act
    with patch('database.add_or_get_user', new_callable=AsyncMock) as mock_add_or_get_user:
        mock_add_or_get_user.return_value = {}
        await help_command(update, context)

    # Assert
    update.message.reply_text.assert_called_once()
    call_args = update.message.reply_text.call_args
    text = call_args[0][0]
    assert "Ваш баланс: 0 звезд" in text

@pytest.mark.asyncio
async def test_start_command_with_image():
    # Arrange
    update = MagicMock()
    update.effective_user.id = 456
    update.message = AsyncMock()
    context = MagicMock()

    characters = [{
        "id": "char1",
        "name": "Character 1",
        "image": "path/to/image.jpg"
    }]

    # Act
    with patch('database.add_or_get_user', new_callable=AsyncMock) as mock_add_or_get_user, \
         patch('builtins.open', MagicMock()):
        await start_command(update, context, characters)

    # Assert
    mock_add_or_get_user.assert_called_once_with(456)
    update.message.reply_photo.assert_called_once()
    call_args = update.message.reply_photo.call_args
    assert "Привет! 🤖 Я бот Venice AI 18+." in call_args[1]['caption']
    assert call_args[1]['reply_markup'] is not None

@pytest.mark.asyncio
async def test_start_command_no_image():
    # Arrange
    update = MagicMock()
    update.effective_user.id = 789
    update.message = AsyncMock()
    context = MagicMock()

    characters = [{
        "id": "char1",
        "name": "Character 1"
    }]

    # Act
    with patch('database.add_or_get_user', new_callable=AsyncMock) as mock_add_or_get_user:
        await start_command(update, context, characters)

    # Assert
    mock_add_or_get_user.assert_called_once_with(789)
    update.message.reply_text.assert_called_once()
    call_args = update.message.reply_text.call_args
    assert "Привет! 🤖 Я бот Venice AI 18+." in call_args[0][0]
    assert call_args[1]['reply_markup'] is not None
