"""
API endpoints для мини-игр
"""
from fastapi import APIRouter, HTTPException
import database as db
import json

router = APIRouter(prefix="/api/games", tags=["games"])


@router.get("/safe-crack/code")
async def get_safe_crack_code(user_id: int, scene_id: str):
    """
    Получает код для игры взлома сейфа из БД
    """
    try:
        async with db.get_db_connection() as conn:
            cursor = await conn.cursor()
            
            await cursor.execute('''
                SELECT game_data FROM game_sessions
                WHERE user_id = ? AND game_id = 'safe_crack'
            ''', (user_id,))
            
            result = await cursor.fetchone()
            
            if not result:
                raise HTTPException(status_code=404, detail="Game session not found")
            
            game_data = json.loads(result[0])
            code = game_data.get('code', [0, 0, 0, 0])
            
            return {
                "code": code,
                "scene_id": game_data.get('scene_id')
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/safe-crack/result")
async def submit_safe_crack_result(
    user_id: int,
    success: bool,
    scene_id: str,
    attempts_used: int = 0
):
    """
    Отправка результата игры взлома сейфа
    """
    try:
        async with db.get_db_connection() as conn:
            cursor = await conn.cursor()
            
            # Удаляем игровую сессию
            await cursor.execute(
                'DELETE FROM game_sessions WHERE user_id = ? AND game_id = ?',
                (user_id, 'safe_crack')
            )
            
            if success:
                # Добавляем +10 LEWDNESS
                await cursor.execute('''
                    UPDATE character_progress 
                    SET lewdness = lewdness + 10
                    WHERE user_id = ? AND character_id = 'ayako_minami_character'
                ''', (user_id,))
                
                # Формируем текст благодарности
                attempt_text = ""
                if attempts_used == 1:
                    attempt_text = "С первой попытки! Впечатляюще."
                elif attempts_used == 2:
                    attempt_text = "Со второй попытки - неплохо."
                else:
                    attempt_text = "С третьей попытки, но главное результат."
                
                response_text = (
                    f"🎉 Отлично! Ты справился! {attempt_text}\n\n"
                    "*Аяко улыбается и прижимается к тебе*\n\n"
                    "Теперь комиссар у меня в кармане... "
                    "Ты мне нравишься всё больше.\n\n"
                    "**+10% близости с Аяко** 💖🔥"
                )
            else:
                response_text = (
                    "Хм, не получилось?\n\n"
                    "*Аяко задумчиво смотрит на тебя*\n\n"
                    "Ничего страшного, попробуешь ещё раз когда будешь готов."
                )
            
            await conn.commit()
            
            # Отправляем сообщение в Telegram
            from config import TELEGRAM_TOKEN
            import httpx
            
            if TELEGRAM_TOKEN:
                telegram_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
                message_data = {
                    "chat_id": user_id,
                    "text": response_text,
                    "parse_mode": "Markdown"
                }
                
                async with httpx.AsyncClient() as client:
                    await client.post(telegram_url, json=message_data)
            
            return {
                "success": True,
                "message": response_text,
                "lewdness_added": 10 if success else 0
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
