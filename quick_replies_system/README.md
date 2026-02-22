## Quick Replies System - Система быстрых AI-ответов

Модульная система для генерации контекстных вариантов ответов пользователя с элементами геймификации.

## Архитектура

### Компоненты:

1. **QuickRepliesGenerator** (`quick_replies_generator.py`)
   - Генерирует 3 варианта ответов через AI
   - 1 правильный (соответствует интересам персонажа)
   - 2 нейтральных
   - Варианты перемешиваются случайно

2. **QuickRepliesHandler** (`quick_replies_handler.py`)
   - Обрабатывает нажатия на кнопки
   - Начисляет +5 lewdness за правильный выбор
   - Отправляет выбранный текст как сообщение пользователя

3. **Models Integration**
   - `pending_quick_replies` в `MediaState` для хранения вариантов
   - Сериализация/десериализация в database.py

## Использование

### 1. Инициализация в ai_service.py

```python
from quick_replies_system import QuickRepliesGenerator

class AIService:
    def __init__(self):
        # ... другие инициализации
        self.quick_replies_generator = QuickRepliesGenerator(self.api_client)
```

### 2. Интеграция в message_handlers.py

```python
async def _send_bot_response(...):
    # После генерации ответа и до отправки
    
    # Генерируем quick replies
    quick_replies = await context.bot_data['ai_service'].quick_replies_generator.generate(
        chat_history, reply
    )
    
    if quick_replies:
        # Сохраняем в chat_history
        chat_history.pending_quick_replies = quick_replies.to_dict()
        
        # Добавляем кнопки к клавиатуре
        from quick_replies_system.quick_replies_handler import QuickRepliesHandler
        quick_keyboard = QuickRepliesHandler.create_quick_replies_keyboard(quick_replies)
        
        # Объединяем с существующими кнопками
        # ... добавляем ряды из quick_keyboard к button_rows
```

### 3. Регистрация в main.py

```python
from quick_replies_system.quick_replies_handler import QuickRepliesHandler

# В функции main():
application.add_handler(CallbackQueryHandler(
    QuickRepliesHandler.handle_quick_reply_callback,
    pattern="^quick_reply_"
))
```

## Механика

- **Правильный ответ**: +5 к lewdness, показывается 💚
- **Неправильный ответ**: без изменений (скрыто от пользователя)
- Варианты перемешиваются, чтобы правильный не был всегда на одном месте

## Настройки

В `QuickRepliesHandler`:
- `LEWDNESS_BONUS = 5` - бонус за правильный ответ
- `SUCCESS_EMOJI = "💚"` - эмодзи для правильного выбора

## Требования

- OpenRouterClient для AI запросов
- Telegram inline keyboard support
- ChatHistory с pending_quick_replies поддержкой
