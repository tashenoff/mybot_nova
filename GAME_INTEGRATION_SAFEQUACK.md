# 🔓 Интеграция игры "Взлом сейфа" для Аяко

## Обзор

Игра "Взлом сейфа" - это мини-игра для персонажа Аяко Минами, которая появляется на сцене 2 "Встреча на крыше" (`ayako_secret`).

## Фронтенд (✅ ГОТОВ)

- **Файл:** `front/src/games/SafeCrack.jsx`
- **URL:** `https://your-webapp.vercel.app/games/SafeCrack`
- **Функционал:**
  - 4 барабана с цифрами (0-9)
  - 3 попытки на взлом
  - Цветовая система подсказок
  - Слайдер с 3 фото компромата при победе
  - Интеграция с Telegram WebApp

## Backend (⚠️ НУЖНО РЕАЛИЗОВАТЬ)

### 1. Модификация scenes.json

Добавить в `mybot/characters/ayako_minami_character/scenes.json` для сцены `ayako_secret`:

```json
{
  "id": "ayako_secret",
  "name": "🌙 Встреча на крыше",
  "unlock_threshold": 20,
  
  "game_challenge": {
    "game_id": "safe_crack",
    "optional": true,
    "trigger_lewdness": 25,
    "ai_prompt_addition": "Когда lewdness достигнет 25%, предложи игроку взломать сейф комиссара: 'Слушай, у меня к тебе дело... Комиссар держит на меня компромат в сейфе. Поможешь достать?'",
    "success_reward": {
      "lewdness": 20,
      "message": "Отлично! Ты справился! *прижимается* Теперь комиссар у меня в кармане... Ты мне нравишься всё больше."
    },
    "failure": {
      "message": "Хм, не получилось? Ничего, попробуешь ещё раз когда будешь готов."
    }
  }
}
```

### 2. Создать Game Handler

**Файл:** `mybot/handlers/game_handler.py`

```python
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import ContextTypes
import json
import random
from mybot.database import get_db_connection
from mybot.config import WEBAPP_URL

# Генерация случайного кода для игры
def generate_safe_code():
    """Генерирует случайный 4-значный код"""
    return [random.randint(0, 9) for _ in range(4)]

# Предложить игру пользователю
async def offer_safe_crack_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Предлагает пользователю игру взлома сейфа
    Вызывается когда AI упоминает сейф комиссара
    """
    user_id = update.effective_user.id
    
    # Генерируем код для сейфа
    code = generate_safe_code()
    
    # Сохраняем в БД
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO game_sessions 
        (user_id, game_id, game_data, created_at)
        VALUES (?, ?, ?, datetime('now'))
    ''', (user_id, 'safe_crack', json.dumps({'code': code, 'scene_id': 'ayako_secret'})))
    conn.commit()
    conn.close()
    
    # URL игры
    game_url = f"{WEBAPP_URL}/games/SafeCrack?user_id={user_id}&scene_id=ayako_secret"
    
    # Кнопка WebApp
    keyboard = [[
        InlineKeyboardButton(
            "🔓 Взломать сейф комиссара",
            web_app=WebAppInfo(url=game_url)
        )
    ]]
    
    await update.message.reply_text(
        "Вот сейф комиссара. Думаешь справишься с кодом?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# Обработка результата игры
async def handle_game_result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обрабатывает результат игры, полученный из WebApp
    """
    try:
        # Получаем данные из WebApp
        web_app_data = update.effective_message.web_app_data.data
        data = json.loads(web_app_data)
        
        user_id = update.effective_user.id
        success = data.get('success', False)
        game_id = data.get('game_id')
        scene_id = data.get('scene_id')
        
        if game_id != 'safe_crack':
            return
        
        # Удаляем игровую сессию
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM game_sessions WHERE user_id = ? AND game_id = ?', 
                      (user_id, game_id))
        
        if success:
            # ВАЖНО: Добавляем +20 LEWDNESS (пошлости)
            cursor.execute('''
                UPDATE character_progress 
                SET lewdness = lewdness + 20
                WHERE user_id = ? AND character_id = 'ayako_minami_character'
            ''', (user_id,))
            
            response = (
                "🎉 Отлично! Ты справился!\n\n"
                "*Аяко улыбается и прижимается к тебе*\n\n"
                "Теперь комиссар у меня в кармане... "
                "Ты мне нравишься всё больше.\n\n"
                "**+20% пошлости с Аяко** 💖🔥"
            )
        else:
            response = (
                "Хм, не получилось?\n\n"
                "*Аяко задумчиво смотрит на тебя*\n\n"
                "Ничего страшного, попробуешь ещё раз когда будешь готов."
            )
        
        conn.commit()
        conn.close()
        
        await update.message.reply_text(response)
        
    except Exception as e:
        print(f"Error handling game result: {e}")
        await update.message.reply_text(
            "Что-то пошло не так с игрой..."
        )
```

### 3. Создать таблицу game_sessions

**SQL миграция:** `mybot/migrations/add_game_sessions.sql`

```sql
CREATE TABLE IF NOT EXISTS game_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    game_id TEXT NOT NULL,
    game_data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, game_id)
);

CREATE INDEX idx_game_sessions_user ON game_sessions(user_id);
```

### 4. Регистрация handlers

В `mybot/main.py`:

```python
from mybot.handlers.game_handler import handle_game_result

# В функции main(), после других handlers:
application.add_handler(MessageHandler(
    filters.StatusUpdate.WEB_APP_DATA, 
    handle_game_result
))
```

### 5. AI Prompt интеграция

В `mybot/ai_service.py`, когда генерируется промпт для сцены `ayako_secret`:

```python
# Проверяем lewdness
if current_lewdness >= 25:
    # Добавляем в промпт упоминание игры
    prompt += """
    
    ВАЖНО: Если пользователь заговорит о помощи или делах, 
    предложи ему взломать сейф комиссара, где хранится компромат на тебя.
    Скажи что-то вроде: 'Слушай, у меня к тебе дело... 
    Комиссар держит на меня компромат в сейфе. Поможешь достать?'
    
    После этого бот автоматически отправит кнопку с игрой.
    """
    
    # Проверяем нужно ли показать кнопку игры
    # (логика определения когда AI упомянул сейф)
    if "сейф" in last_message.lower() or "компромат" in last_message.lower():
        await offer_safe_crack_game(update, context)
```

## Статичные изображения компромата

Разместить 3 изображения:
- `front/public/images/ayako/compromise1.jpg`
- `front/public/images/ayako/compromise2.jpg`
- `front/public/images/ayako/compromise3.jpg`

Обновить в `front/src/games/SafeCrack.jsx`:

```javascript
const compromisePhotos = [
  '/images/ayako/compromise1.jpg',
  '/images/ayako/compromise2.jpg',
  '/images/ayako/compromise3.jpg'
];
```

## Тестирование

### Локально:

1. Запустить фронтенд: `cd front && npm run dev`
2. Открыть: `http://localhost:5173/games/SafeCrack?user_id=test&scene_id=ayako_secret`
3. Протестировать:
   - Взлом кода (правильный: 3729)
   - Просмотр компромата
   - Возврат к персонажу

### В Telegram:

1. Достичь сцены 2 с Аяко (20+ trust)
2. Довести lewdness до 25%
3. AI должна предложить взломать сейф
4. Нажать кнопку "🔓 Взломать сейф"
5. Пройти игру
6. Проверить +20 reputation

## Важные моменты

### ⚠️ КРИТИЧНО:
- **URL игры:** `/games/SafeCrack` (с большой S и C!)
- **Награда:** +20 **LEWDNESS** (пошлости), НЕ reputation или trust!
- **Код сейфа:** Должен генерироваться случайно для каждой игры
- **Фото компромата:** Статичные файлы, не генерируются

### 📊 Метрики:
- Процент успешных прохождений
- Среднее количество попыток
- Процент отказов от игры

## Дальнейшие улучшения

1. **Подсказки за кристаллы** - если провалил 3 попытки
2. **Разные коды** - для разных уровней сложности
3. **Таймер** - ограничение времени на попытку
4. **Звуковые эффекты** - клик, победа, поражение
5. **Анимации** - вращение барабанов

## Поддержка

При проблемах проверить:
1. WEBAPP_URL в конфиге указан правильно
2. Таблица game_sessions создана
3. WebApp данные обрабатываются в main.py
4. Lewdness обновляется (не reputation или trust!)
