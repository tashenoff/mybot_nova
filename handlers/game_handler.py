"""
Game Handler для мини-игр в боте
Обрабатывает запуск игр через WebApp и получение результатов
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import ContextTypes
import json
import random
import database as db
from config import WEBAPP_URL


def generate_safe_code():
    """Генерирует случайный 4-значный код для сейфа"""
    return [random.randint(0, 9) for _ in range(4)]


async def offer_safe_crack_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Предлагает пользователю игру взлома сейфа
    Вызывается когда AI упоминает сейф комиссара
    """
    user_id = update.effective_user.id
    
    # Генерируем код для сейфа
    code = generate_safe_code()
    
    # Сохраняем в БД
    async with db.get_db_connection() as conn:
        cursor = await conn.cursor()
        await cursor.execute('''
            INSERT OR REPLACE INTO game_sessions 
            (user_id, game_id, game_data, created_at)
            VALUES (?, ?, ?, datetime('now'))
        ''', (user_id, 'safe_crack', json.dumps({'code': code, 'scene_id': 'ayako_secret'})))
        await conn.commit()
    
    # URL игры
    game_url = f"{WEBAPP_URL}/games/safe-crack?user_id={user_id}&scene_id=ayako_secret"
    
    # Кнопка WebApp
    keyboard = [[
        InlineKeyboardButton(
            "🔓 Взломать сейф",
            web_app=WebAppInfo(url=game_url)
        )
    ]]
    
    # Описание игры
    game_description = (
        "🎮 **Мини-игра: Взлом сейфа**\n\n"
        "Комиссар держит компромат на Аяко в своём сейфе!\n"
        "🔢 Угадай 4-значный код\n"
        "⏱ У тебя 3 попытки\n"
        "🎁 Награда: спасёшь Аяко + её благодарность 💖"
    )
    
    # Отправляем описание и кнопку
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=game_description,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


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
        attempts_used = data.get('attempts_used', 0)
        
        if game_id != 'safe_crack':
            return
        
        # Удаляем игровую сессию и обновляем данные
        async with db.get_db_connection() as conn:
            cursor = await conn.cursor()
            await cursor.execute('DELETE FROM game_sessions WHERE user_id = ? AND game_id = ?', 
                          (user_id, game_id))
            
            if success:
                # ВАЖНО: Добавляем +10 LEWDNESS (пошлости)
                await cursor.execute('''
                    UPDATE character_progress 
                    SET lewdness = lewdness + 10
                    WHERE user_id = ? AND character_id = 'ayako_minami_character'
                ''', (user_id,))
                
                # Проверяем сколько попыток использовал
                attempt_text = ""
                if attempts_used == 1:
                    attempt_text = "С первой попытки! Впечатляюще."
                elif attempts_used == 2:
                    attempt_text = "Со второй попытки - неплохо."
                else:
                    attempt_text = "С третьей попытки, но главное результат."
                
                response = (
                    f"🎉 Отлично! Ты справился! {attempt_text}\n\n"
                    "*Аяко улыбается и прижимается к тебе*\n\n"
                    "Теперь комиссар у меня в кармане... "
                    "Ты мне нравишься всё больше.\n\n"
                    "**+10% близости с Аяко** 💖🔥"
                )
            else:
                response = (
                    "Хм, не получилось?\n\n"
                    "*Аяко задумчиво смотрит на тебя*\n\n"
                    "Ничего страшного, попробуешь ещё раз когда будешь готов."
                )
            
            await conn.commit()
        
        await update.message.reply_text(response)
        
    except Exception as e:
        print(f"Error handling game result: {e}")
        await update.message.reply_text(
            "Что-то пошло не так с игрой... Попробуй ещё раз."
        )


async def check_and_offer_game(message_text: str, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Проверяет нужно ли предложить игру на основе сообщения AI
    Вызывается после ответа AI
    """
    # Триггерные слова для игры
    triggers = ["сейф", "компромат", "взломать", "код", "взлом"]
    
    message_lower = message_text.lower()
    
    # Проверяем есть ли триггерные слова
    if any(trigger in message_lower for trigger in triggers):
        # Проверяем не предлагали ли уже игру недавно
        user_id = update.effective_user.id
        async with db.get_db_connection() as conn:
            cursor = await conn.cursor()
            
            await cursor.execute('''
                SELECT id FROM game_sessions 
                WHERE user_id = ? AND game_id = 'safe_crack'
                AND created_at > datetime('now', '-5 minutes')
            ''', (user_id,))
            
            recent_game = await cursor.fetchone()
        
        # Если недавно уже предлагали - не предлагаем снова
        if not recent_game:
            await offer_safe_crack_game(update, context)
            return True
    
    return False
