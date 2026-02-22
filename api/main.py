from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from .schemas import (
    HealthResponse, Character, Gift, World, Scene, UserProfile, PricingResponse, 
    CreateInvoiceRequest, InvoiceResponse, CharacterClothingResponse, 
    ClothingSelectionRequest, ClothingSelectionResponse, ClothingPurchaseRequest, 
    ClothingPurchaseResponse
)
from .characters import get_characters, get_character
from .gifts import get_gifts, get_gift
from .worlds import get_worlds, get_world, get_world_characters
from .scenes import get_scenes, get_scene, get_character_scenes
from .users import get_user_profile, update_user_info, get_active_model_info
from .pricing import get_pricing, get_crystal_packs, get_subscription_plans, create_invoice
from .clothing import (
    get_character_clothing, set_character_clothing, clear_character_clothing,
    purchase_premium_clothing, get_user_clothing_stats, get_user_selected_clothing
)
from .achievements import get_world_achievement, get_all_worlds_achievements
from .micro_achievements import get_character_micro_achievements
from .games import router as games_router
from .psychological import router as psychological_router
from .chat import router as chat_router
from .user_chats import router as user_chats_router
from .image_generation import router as image_router
from .difficulty import router as difficulty_router
from .events import router as events_router
from .reset_progress import router as reset_progress_router
from .custom_roles import router as custom_roles_router
from typing import List, Dict, Optional
from pydantic import BaseModel
from datetime import datetime
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from config import ADMIN_USER_IDS, DEV_MODE, AUTO_REFILL_ENABLED, AUTO_REFILL_THRESHOLD, PHOTO_SESSION_BONUS_IMAGES, WEBAPP_URL

app = FastAPI(title="MyBot API", version="1.0.0")

# Формируем список разрешенных origins
allowed_origins = [
    "http://localhost:5173",  # Vite dev server
    "http://localhost:3000",  # React dev server (alternative)
    "http://127.0.0.1:5173",  # Alternative localhost format
    "http://127.0.0.1:3000",  # Alternative localhost format
    "https://fornt2.vercel.app",  # Production frontend
    "https://lonelymoon.ai",  # Production domain with SSL
    "https://www.lonelymoon.ai",  # Production domain with www
]

# Добавляем FRONTEND_URL из .env если он указан
if WEBAPP_URL:
    allowed_origins.append(WEBAPP_URL)
    print(f"✅ CORS: Разрешен origin из FRONTEND_URL: {WEBAPP_URL}")

# Add CORS middleware (ДОЛЖЕН БЫТЬ ПЕРВЫМ!)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],  # Разрешаем ВСЕ методы включая OPTIONS
    allow_headers=["*"],
    max_age=3600,  # Кеш preflight на 1 час
)

# Глобальный OPTIONS middleware - перехватывает ВСЕ OPTIONS запросы
class OptionsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return Response(
                status_code=200,
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Methods": "*",
                    "Access-Control-Allow-Headers": "*",
                    "Access-Control-Max-Age": "3600",
                }
            )
        return await call_next(request)

app.add_middleware(OptionsMiddleware)

# Include game routes
app.include_router(games_router)

# Include psychological profile routes  
app.include_router(psychological_router)

# Include chat routes
app.include_router(chat_router)

# Include user chats routes
app.include_router(user_chats_router)

# Include image generation routes
app.include_router(image_router)

# Include difficulty routes
app.include_router(difficulty_router)

# Include events routes
app.include_router(events_router)

# Include reset progress routes
app.include_router(reset_progress_router)

# Include custom roles routes
app.include_router(custom_roles_router)

# Mount static files - images directory
images_path = os.path.join(os.path.dirname(__file__), '..', 'images')
if os.path.exists(images_path):
    app.mount("/images", StaticFiles(directory=images_path), name="images")

@app.get("/", response_model=HealthResponse)
def read_root():
    """Health check endpoint."""
    return HealthResponse(status="ok", message="API is running")

@app.get("/characters", response_model=List[Character])
def read_characters(lang: Optional[str] = "ru"):
    """Получить список всех персонажей с поддержкой переводов."""
    return get_characters(lang=lang)

@app.get("/characters/{character_id}", response_model=Dict)
def read_character(character_id: str, lang: Optional[str] = "ru"):
    """Получить детали персонажа по ID с поддержкой переводов."""
    return get_character(character_id, lang=lang)

@app.get("/characters/{character_id}/temperament")
def read_character_temperament(character_id: str, lang: Optional[str] = "ru"):
    """Получить темперамент персонажа."""
    from .characters import get_character_temperament
    return get_character_temperament(character_id, lang=lang)

@app.get("/gifts", response_model=List[Gift])
def read_gifts(language: str = 'ru'):
    """Получить список всех подарков."""
    return get_gifts(language=language)

@app.get("/gifts/history")
async def get_gifts_history(user_id: int, character_id: Optional[str] = None):
    """Получить историю подарков пользователя."""
    try:
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
        import database as db
        
        if character_id:
            # Получаем историю для конкретного персонажа
            gifts = await db.get_gift_history(user_id, character_id)
        else:
            # Получаем всю историю подарков пользователя
            gifts = await db.get_all_user_gifts(user_id)
        
        return {"gifts": gifts}
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении истории подарков: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении истории подарков: {str(e)}")

@app.get("/gifts/{gift_id}", response_model=Gift)
def read_gift(gift_id: str):
    """Получить детали подарка по ID."""
    return get_gift(gift_id)

@app.get("/worlds", response_model=List[World])
def read_worlds(lang: Optional[str] = "ru"):
    """Получить список всех миров с поддержкой переводов."""
    return get_worlds(lang=lang)

@app.get("/worlds/{world_id}", response_model=World)
def read_world(world_id: str, lang: Optional[str] = "ru"):
    """Получить детали мира по ID с поддержкой переводов."""
    return get_world(world_id, lang=lang)

class SelectRoleRequest(BaseModel):
    role_id: str

@app.post("/worlds/{world_id}/select-role/{user_id}")
async def select_user_role(world_id: str, user_id: int, request: SelectRoleRequest):
    """Установить роль пользователя для мира."""
    try:
        import sys
        import os
        import traceback
        import json
        
        print(f"🎭 [ROLE] Запрос: world_id={world_id}, user_id={user_id}, role_id={request.role_id}")
        
        sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
        import database as db
        
        print(f"🎭 [ROLE] Database импортирован")
        
        # Проверяем что мир существует
        world = get_world(world_id)
        if not world:
            raise HTTPException(status_code=404, detail="Мир не найден")
        
        print(f"🎭 [ROLE] Мир найден: {world.name}, roles={world.roles}")
        
        # Проверяем что роль существует (встроенная или кастомная)
        if request.role_id.startswith('custom_role_'):
            # Для кастомных ролей просто проверяем формат ID
            # Валидация владельца произойдёт при использовании роли
            print(f"🎭 [ROLE] Кастомная роль обнаружена: {request.role_id}")
        elif world.roles:
            # Для встроенных ролей проверяем в списке ролей мира
            role_exists = any(role.id == request.role_id for role in world.roles)
            if not role_exists:
                raise HTTPException(status_code=400, detail="Роль не найдена в этом мире")
            print(f"🎭 [ROLE] Встроенная роль валидна")
        
        # Сохраняем роль в БД
        print(f"🎭 [ROLE] Вызов set_user_world_role...")
        result = await db.set_user_world_role(user_id, world_id, request.role_id)
        print(f"🎭 [ROLE] Роль сохранена, result={result}")
        
        # 🎮 АВТОМАТИЧЕСКАЯ УСТАНОВКА DIFFICULTY ИЗ РОЛИ
        # Загружаем worlds.json чтобы проверить есть ли у роли параметр difficulty
        worlds_file = os.path.join(os.path.dirname(__file__), '..', 'worlds.json')
        if os.path.exists(worlds_file):
            with open(worlds_file, 'r', encoding='utf-8') as f:
                worlds_data = json.load(f)
            
            # Находим текущий мир
            world_data = next((w for w in worlds_data if w.get('id') == world_id), None)
            if world_data and 'roles' in world_data:
                role_data = world_data['roles'].get(request.role_id)
                if role_data and 'difficulty' in role_data:
                    difficulty_level = role_data['difficulty']
                    print(f"🎮 [ROLE] Найден difficulty={difficulty_level} для роли {request.role_id}")
                    
                    # Получаем всех персонажей этого мира
                    world_characters = get_world_characters(world_id)
                    
                    # Устанавливаем difficulty для каждого персонажа мира
                    for character in world_characters:
                        await db.set_user_difficulty(user_id, character.id, difficulty_level)
                        print(f"✅ [ROLE] Установлен difficulty={difficulty_level} для персонажа {character.id}")
                    
                    print(f"🎮 [ROLE] Difficulty применен к {len(world_characters)} персонажам")
        
        return {
            "success": True,
            "message": "Роль успешно установлена",
            "world_id": world_id,
            "role_id": request.role_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"❌ [ROLE] Ошибка: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Ошибка при установке роли: {str(e)}")

@app.get("/worlds/{world_id}/user-role/{user_id}")
async def get_user_role(world_id: str, user_id: int):
    """Получить текущую роль пользователя для мира."""
    try:
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
        import database as db
        
        role_id = await db.get_user_world_role(user_id, world_id)
        
        # Если роли нет, вернем default_role из мира
        if not role_id:
            world = get_world(world_id)
            role_id = world.default_role if world.default_role else None
        
        return {
            "world_id": world_id,
            "user_id": user_id,
            "role_id": role_id
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении роли: {str(e)}")

@app.get("/worlds/{world_id}/characters", response_model=List[Character])
def read_world_characters(world_id: str, lang: Optional[str] = "ru"):
    """Получить список персонажей конкретного мира (только enabled) с поддержкой переводов."""
    return get_world_characters(world_id, lang=lang)

@app.get("/scenes", response_model=List[Scene])
async def read_scenes(request: Request, include_adult_content: Optional[bool] = None, lang: Optional[str] = "ru"):
    """Получить список всех сцен с возможностью фильтрации по возрастным ограничениям и поддержкой переводов."""
    base_url = f"{request.url.scheme}://{request.url.netloc}"
    return await get_scenes(include_adult_content, base_url=base_url, lang=lang)

@app.get("/scenes/{scene_id}", response_model=Scene)
async def read_scene(request: Request, scene_id: str, lang: Optional[str] = "ru"):
    """Получить детали сцены по ID с поддержкой переводов."""
    base_url = f"{request.url.scheme}://{request.url.netloc}"
    return await get_scene(scene_id, base_url=base_url, lang=lang)

@app.get("/characters/{character_id}/scenes", response_model=List[Scene])
async def read_character_scenes(request: Request, character_id: str, include_adult_content: Optional[bool] = None, lang: Optional[str] = "ru", user_id: Optional[int] = None):
    """Получить доступные сцены для персонажа по ID с возможностью фильтрации по возрастным ограничениям, прогрессу разблокировки и поддержкой переводов."""
    base_url = f"{request.url.scheme}://{request.url.netloc}"
    return await get_character_scenes(character_id, include_adult_content, base_url=base_url, lang=lang, user_id=user_id)

@app.get("/characters/{character_id}/latest-unlocked-scene/{user_id}")
async def get_latest_unlocked_scene(request: Request, character_id: str, user_id: int, lang: Optional[str] = "ru"):
    """Получить последнюю доступную (разблокированную) сцену для персонажа."""
    try:
        base_url = f"{request.url.scheme}://{request.url.netloc}"
        
        # Получаем все сцены персонажа с учетом разблокировки
        scenes = await get_character_scenes(
            character_id, 
            include_adult_content=True, 
            base_url=base_url, 
            lang=lang, 
            user_id=user_id
        )
        
        if not scenes:
            raise HTTPException(status_code=404, detail="Нет доступных сцен для этого персонажа")
        
        # Фильтруем только разблокированные сцены
        unlocked_scenes = [scene for scene in scenes if not getattr(scene, 'is_locked', False)]
        
        if not unlocked_scenes:
            # Если нет разблокированных сцен, возвращаем первую (базовую) сцену
            # которая должна быть доступна с самого начала
            return scenes[0]
        
        # Возвращаем последнюю разблокированную сцену
        # (предполагается что сцены отсортированы по порядку разблокировки)
        return unlocked_scenes[-1]
        
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении последней разблокированной сцены: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении сцены: {str(e)}")

class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    username: Optional[str] = None

@app.get("/user/{user_id}/profile", response_model=UserProfile)
async def get_profile(user_id: int):
    """Получить профиль пользователя с информацией о подписке."""
    try:
        profile_data = await get_user_profile(user_id)
        return profile_data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении профиля: {str(e)}")

@app.put("/user/{user_id}/profile", response_model=UserProfile)
async def update_profile(user_id: int, update_data: UserUpdateRequest):
    """Обновить информацию профиля пользователя."""
    try:
        updated_profile = await update_user_info(
            user_id=user_id,
            full_name=update_data.full_name,
            username=update_data.username
        )
        return updated_profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при обновлении профиля: {str(e)}")

@app.get("/user/{user_id}/active-model")
async def get_user_active_model(user_id: int, character_id: Optional[str] = None):
    """
    Получить информацию об активной AI модели для пользователя.
    Если указан character_id, вернет модель для этого персонажа.
    """
    try:
        model_info = await get_active_model_info(user_id, character_id)
        return model_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при получении информации о модели: {str(e)}")

@app.post("/gifts/{gift_id}/buy")
async def buy_gift_with_crystals(gift_id: str, chat_id: int):
    """Покупка подарка за кристаллы."""
    try:
        # Получаем подарок
        gift = get_gift(gift_id)
        if not gift:
            raise HTTPException(status_code=404, detail="Подарок не найден")
        
        # Импортируем нужные функции
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
        
        import database as db
        from ai_service import AIService
        from ai_service_modules.gift_reactions import generate_gift_reaction
        from utils import track_event
        import asyncio
        import logging
        
        logger = logging.getLogger(__name__)
        
        # Автопополнение для админов в dev режиме
        if DEV_MODE and AUTO_REFILL_ENABLED and chat_id in ADMIN_USER_IDS:
            current_balance = await db.get_crystal_balance(chat_id)
            if current_balance < AUTO_REFILL_THRESHOLD:
                await db.add_or_get_user(chat_id)
                needed = AUTO_REFILL_THRESHOLD - current_balance
                await db.update_crystal_balance(chat_id, needed)
                logger.info(f"💎 Автопополнение кристаллов для админа {chat_id}: +{needed} (до {AUTO_REFILL_THRESHOLD})")
        
        # Проверяем баланс кристаллов
        crystal_balance = await db.get_crystal_balance(chat_id)
        if crystal_balance < gift.crystal_price:
            raise HTTPException(
                status_code=400, 
                detail=f"Недостаточно кристаллов. У вас: {crystal_balance}, нужно: {gift.crystal_price}"
            )
        
        # Списываем кристаллы
        new_balance = await db.update_crystal_balance(chat_id, -gift.crystal_price)
        logger.info(f"💎 Списано {gift.crystal_price} кристаллов с баланса пользователя {chat_id}. Новый баланс: {new_balance}")
        
        # Загружаем данные для генерации реакции
        from utils import load_characters
        characters = load_characters()
        
        # Получаем историю чата
        chat_history = await db.get_chat_history(chat_id, characters)
        
        # Обновляем lewdness и relationship progress
        character_id = None
        new_lewdness = 0
        threshold_unlocked = False
        new_threshold = None
        
        if chat_history.active_character:
            character_id = chat_history.active_character.get('id')
            
            # Получаем текущий lewdness через lewdness persistence
            from lewdness_system.lewdness_persistence import lewdness_persistence
            
            # Получаем role_id из chat_history если есть
            role_id = getattr(chat_history, 'current_role_id', None)
            
            current_lewdness = lewdness_persistence.load_lewdness_from_memory(
                chat_history, character_id, None, default_lewdness=0, role_id=role_id
            )
            
            # Добавляем lewdness_boost от подарка
            new_lewdness = min(100, current_lewdness + gift.lewdness_boost)
            
            # Сохраняем новый lewdness
            lewdness_persistence.save_lewdness_to_memory(
                chat_history, character_id, None, new_lewdness, role_id=role_id
            )
            
            # Проверяем и обновляем relationship пороги (с учетом роли!)
            from relationship_system.progress_manager import relationship_progress_manager
            threshold_unlocked, new_threshold = await relationship_progress_manager.check_and_update_threshold(
                chat_id, character_id, new_lewdness, role_id
            )
            
            logger.info(f"💝 Подарок {gift.name}: lewdness {current_lewdness} -> {new_lewdness} (+{gift.lewdness_boost})")
            if threshold_unlocked:
                logger.info(f"🔓 Разблокирован новый порог relationship: {new_threshold}")
        
        # Используем единый экземпляр AI сервиса
        from shared_services import get_ai_service
        ai_service = get_ai_service()
        
        # Устанавливаем HTTP клиент для memory_manager
        import httpx
        async with httpx.AsyncClient() as http_client:
            ai_service.memory_manager.set_client(http_client)
            
        # Генерируем реакцию на подарок
        gift_memory_prompt = gift.memory_prompt
        reaction_text = await generate_gift_reaction(ai_service, chat_history, gift_memory_prompt)
        
        # Добавляем сообщения в историю чата
        from models import ChatMessage
        from context_keys import get_character_context_key
        
        # Используем context_key с учетом роли
        message_key = get_character_context_key(character_id, role_id)
        
        # Инициализируем messages_by_character если нужно
        if not hasattr(chat_history, 'messages_by_character'):
            chat_history.messages_by_character = {}
        if message_key not in chat_history.messages_by_character:
            chat_history.messages_by_character[message_key] = []
        
        # 1. Сообщение с подарком (от пользователя)
        gift_message = ChatMessage(
            role="gift",
            content="",  # Пустое, визуал на фронте
            timestamp=datetime.now(),
            metadata={
                "is_gift": True,
                "gift_name": gift.name,
                "gift_image": gift.image,
                "lewdness_boost": gift.lewdness_boost
            }
        )
        
        chat_history.messages_by_character[message_key].append(gift_message)
        
        # 2. Реакция персонажа (от ассистента)
        reaction_message = ChatMessage(
            role="assistant",
            content=reaction_text,
            timestamp=datetime.now()
        )
        
        chat_history.messages_by_character[message_key].append(reaction_message)
        
        logger.info(f"💬 Добавлены сообщения с подарком в историю чата для {character_id}")
        
        # Сохраняем подарок в историю БД с учетом роли
        await db.save_gift_to_history(
            chat_id,
            character_id,
            gift_id,
            gift.name,
            gift.crystal_price,
            gift.lewdness_boost,
            context_key=message_key
        )
        
        # Обновляем память персонажа - используем тот же ключ, что и в основном чате
        memory_manager = ai_service.memory_manager
        character = chat_history.active_character
        if character:
            character_id = character.get("id", "default")
            # Получаем scene_id из chat_history для корректного ключа памяти
            scene_id = getattr(chat_history, 'active_scene_id', None)
            
            # Обновляем память с правильным ключом
            await memory_manager.update_memory_after_response(
                chat_history,
                f"Пользователь подарил {gift.name} ({gift.effect_description})",
                reaction_text
            )
            
            logger.info(f"💾 Подарок сохранен в память для персонажа {character_id}, сцена: {scene_id}")
        else:
            logger.warning("❌ Нет активного персонажа для сохранения подарка в память")
        
        # Добавляем бонусные генерации для фото-сессии
        if gift_id == 'photo_session':
            await db.add_bonus_images_today(chat_id, PHOTO_SESSION_BONUS_IMAGES)
            logger.info(f"Added {PHOTO_SESSION_BONUS_IMAGES} bonus images for chat {chat_id} (photo_session gift)")
        
        # Сохраняем историю
        await db.save_chat_history(chat_history)
        
        # Трекинг покупки подарка
        track_event(str(chat_id), 'gift_purchased_crystals', {
            'gift_id': gift_id,
            'gift_name': gift.name,
            'crystal_price': gift.crystal_price,
            'character_id': chat_history.active_character.get('id') if chat_history.active_character else None,
            'character_name': chat_history.active_character.get('name') if chat_history.active_character else None
        })
        
        # Отправляем сообщение в Telegram
        from config import TELEGRAM_TOKEN
        import httpx
        
        if TELEGRAM_TOKEN and reaction_text:
            try:
                # Отправляем реакцию персонажа в чат
                telegram_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
                message_data = {
                    "chat_id": chat_id,
                    "text": reaction_text,
                    "parse_mode": "HTML"
                }
                
                async with httpx.AsyncClient() as client:
                    telegram_response = await client.post(telegram_url, json=message_data)
                    
                if telegram_response.status_code == 200:
                    logger.info(f"Сообщение с реакцией на подарок отправлено в чат {chat_id}")
                else:
                    logger.warning(f"Не удалось отправить сообщение в чат {chat_id}: {telegram_response.status_code}")
                    
            except Exception as e:
                logger.error(f"Ошибка при отправке сообщения в Telegram: {e}")
        
        # НЕ закрываем AI сервис - он общий для бота и API
        
        result = {
            "success": True,
            "message": "Подарок успешно куплен!",
            "gift_name": gift.name,
            "crystal_price": gift.crystal_price,
            "new_crystal_balance": new_balance,
            "reaction": reaction_text,
            "lewdness_boost": gift.lewdness_boost,
            "new_lewdness": new_lewdness,
            "threshold_unlocked": threshold_unlocked,
            "new_threshold": new_threshold if threshold_unlocked else None
        }
        
        # 🏆 Проверяем достижение за первый подарок
        try:
            from micro_achievements_system.manager import micro_achievement_manager
            from micro_achievements_system.detectors.gift_detector import GiftDetector
            
            detector_context = {
                'gift_id': gift_id
            }
            
            gift_detector = GiftDetector()
            character_id = chat_history.active_character.get('id') if chat_history.active_character else 'unknown'
            
            if await gift_detector.check(chat_id, character_id, detector_context):
                unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                    chat_id, character_id, 'first_gift'
                )
                
                if unlocked and achievement:
                    logger.info(f"🏆 Разблокировано достижение first_gift для user={chat_id}, char={character_id}")
                    
                    # Добавляем информацию о достижении в ответ
                    result['achievement_unlocked'] = {
                        'id': achievement['id'],
                        'name': achievement.get('name', {}).get('ru', 'Первый подарок'),
                        'icon': achievement.get('icon', '🎁'),
                        'reward_crystals': achievement.get('reward_crystals', 0)
                    }
        except Exception as e:
            logger.error(f"Ошибка при проверке достижения за подарок: {e}", exc_info=True)
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error buying gift with crystals: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при покупке подарка: {str(e)}")

@app.get("/subscription/{subscription_type}/invoice")
async def create_subscription_invoice(subscription_type: str, chat_id: int):
    """Создать ссылку на инвойс для покупки подписки через WebApp."""
    try:
        # Загружаем конфигурацию
        from config import TELEGRAM_TOKEN
        from .pricing import get_subscription_plan_by_id
        import httpx
        
        # Проверяем наличие TELEGRAM_TOKEN
        if not TELEGRAM_TOKEN:
            raise HTTPException(status_code=500, detail="TELEGRAM_TOKEN не настроен")
        
        # Получаем план подписки из pricing.json
        try:
            plan = get_subscription_plan_by_id(subscription_type)
        except HTTPException:
            raise HTTPException(status_code=400, detail=f"Неизвестный тип подписки: {subscription_type}")
        
        # Для Telegram Stars provider_token должен быть пустой строкой
        provider_token = ""
        
        # Подготавливаем данные для создания инвойса
        title = plan.name
        description = plan.description
        payload = f"subscription-{subscription_type}-{chat_id}"
        
        # Создаем инвойс через Telegram Bot API
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/createInvoiceLink"
        
        invoice_data = {
            "title": title,
            "description": description,
            "payload": payload,
            "provider_token": provider_token,
            "currency": "XTR",
            "prices": [{"label": title, "amount": plan.price}]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=invoice_data)
            result = response.json()
            
            if not result.get("ok"):
                raise HTTPException(status_code=400, detail=f"Ошибка создания инвойса: {result.get('description')}")
            
            invoice_link = result["result"]
            
            return {
                "invoice_link": invoice_link,
                "subscription_type": subscription_type,
                "title": title,
                "price": plan.price,
                "description": description
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при создании инвойса подписки: {str(e)}")

# Новые endpoints для кристаллов и ценообразования
@app.get("/pricing", response_model=PricingResponse)
def read_pricing():
    """Получить все данные о ценах (кристаллы и подписки)."""
    return get_pricing()

@app.get("/crystals")
def read_crystal_packs():
    """Получить список пакетов кристаллов."""
    return get_crystal_packs()

@app.get("/crystals/{crystal_id}/invoice")
async def create_crystal_invoice(crystal_id: str, chat_id: int):
    """Создать ссылку на инвойс для покупки кристаллов через WebApp."""
    try:
        # Получаем пакет кристаллов
        crystal_packs = get_crystal_packs()
        crystal_pack = None
        for pack in crystal_packs:
            # pack is a Pydantic object, need to use dict access or attribute access
            if hasattr(pack, 'id') and pack.id == crystal_id:
                crystal_pack = pack
                break
            elif isinstance(pack, dict) and pack.get('id') == crystal_id:
                crystal_pack = pack
                break
        
        if not crystal_pack:
            raise HTTPException(status_code=404, detail="Пакет кристаллов не найден")
        
        # Загружаем конфигурацию
        from config import TELEGRAM_TOKEN
        import httpx
        
        # Проверяем наличие TELEGRAM_TOKEN
        if not TELEGRAM_TOKEN:
            raise HTTPException(status_code=500, detail="TELEGRAM_TOKEN не настроен")
        
        # Для Telegram Stars (XTR) provider_token должен быть пустой строкой
        provider_token = ""
        
        # Подготавливаем данные для создания инвойса - безопасный доступ к полям
        try:
            if hasattr(crystal_pack, 'name'):
                pack_name = crystal_pack.name
                pack_description = crystal_pack.description
                pack_price = crystal_pack.price
                pack_id = crystal_pack.id
            else:
                pack_name = crystal_pack['name']
                pack_description = crystal_pack['description']
                pack_price = crystal_pack['price']
                pack_id = crystal_pack['id']
        except (AttributeError, KeyError):
            pack_name = 'Кристаллы'
            pack_description = 'Пакет кристаллов'
            pack_price = 100
            pack_id = crystal_id
        
        title = f"Кристаллы: {pack_name}"
        description = pack_description
        payload = f"crystal-{pack_id}-{chat_id}"
        
        # Создаем инвойс через Telegram Bot API
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/createInvoiceLink"
        
        invoice_data = {
            "title": title,
            "description": description,
            "payload": payload,
            "provider_token": provider_token,
            "currency": "XTR",
            "prices": [{"label": title, "amount": pack_price}]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=invoice_data)
            result = response.json()
            
            if not result.get("ok"):
                raise HTTPException(status_code=400, detail=f"Ошибка создания инвойса: {result.get('description')}")
            
            invoice_link = result["result"]
            
            return {
                "invoice_link": invoice_link,
                "crystal_id": crystal_id,
                "crystal_name": pack_name,
                "price": pack_price,
                "description": pack_description
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при создании инвойса кристаллов: {str(e)}")

@app.get("/subscriptions")
def read_subscription_plans():
    """Получить список планов подписки."""
    return get_subscription_plans()

@app.post("/invoice", response_model=InvoiceResponse)
async def create_purchase_invoice(request: CreateInvoiceRequest):
    """Создать инвойс для покупки кристаллов или подписки."""
    try:
        from config import TELEGRAM_TOKEN, PAYMENT_PROVIDER_TOKEN
        
        if not TELEGRAM_TOKEN:
            raise HTTPException(status_code=500, detail="TELEGRAM_TOKEN не настроен")
        
        # Для Telegram Stars provider_token должен быть пустой строкой
        provider_token = ""
        
        invoice_response = await create_invoice(request, TELEGRAM_TOKEN, provider_token)
        return invoice_response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при создании инвойса: {str(e)}")

# Эндпоинты для системы одежды

@app.get("/characters/{character_id}/clothing/{user_id}", response_model=CharacterClothingResponse)
async def get_character_clothing_endpoint(character_id: str, user_id: int):
    """Получить одежду персонажа для пользователя с учетом доступности."""
    return await get_character_clothing(user_id, character_id)

@app.post("/characters/{character_id}/clothing/{user_id}", response_model=ClothingSelectionResponse)
async def set_character_clothing_endpoint(character_id: str, user_id: int, request: ClothingSelectionRequest):
    """Установить выбор одежды пользователя для персонажа."""
    result = await set_character_clothing(user_id, character_id, request.clothing_id)
    
    # 🏆 Проверяем достижение за смену одежды
    try:
        from micro_achievements_system.manager import micro_achievement_manager
        from micro_achievements_system.detectors.wardrobe_detector import WardrobeDetector
        
        detector_context = {
            'character_id': character_id,
            'clothing_id': request.clothing_id
        }
        
        wardrobe_detector = WardrobeDetector()
        if await wardrobe_detector.check(user_id, character_id, detector_context):
            unlocked, achievement = await micro_achievement_manager.unlock_achievement(
                user_id, character_id, 'first_wardrobe_change'
            )
            
            if unlocked and achievement:
                import logging
                logger = logging.getLogger(__name__)
                logger.info(f"🏆 Разблокировано достижение first_wardrobe_change для user={user_id}, char={character_id}")
                
                # Добавляем информацию о достижении в ответ
                result['achievement_unlocked'] = {
                    'id': achievement['id'],
                    'name': achievement.get('name', {}).get('ru', 'Достижение разблокировано'),
                    'icon': achievement.get('icon', '🏆'),
                    'reward_crystals': achievement.get('reward_crystals', 0)
                }
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при проверке достижения за смену одежды: {e}", exc_info=True)
    
    return result

@app.delete("/characters/{character_id}/clothing/{user_id}", response_model=ClothingSelectionResponse)
async def clear_character_clothing_endpoint(character_id: str, user_id: int):
    """Очистить выбор одежды пользователя для персонажа."""
    return await clear_character_clothing(user_id, character_id)

@app.post("/characters/{character_id}/clothing/{user_id}/purchase", response_model=ClothingPurchaseResponse)
async def purchase_premium_clothing_endpoint(character_id: str, user_id: int, request: ClothingPurchaseRequest):
    """Купить премиум одежду за кристаллы."""
    return await purchase_premium_clothing(user_id, request.character_id, request.clothing_id)

@app.get("/user/{user_id}/clothing/stats")
async def get_user_clothing_stats_endpoint(user_id: int):
    """Получить статистику одежды пользователя."""
    return await get_user_clothing_stats(user_id)

@app.get("/user/{user_id}/clothing/selected")
async def get_user_selected_clothing_endpoint(user_id: int):
    """Получить выбранную одежду для всех персонажей пользователя."""
    return await get_user_selected_clothing(user_id)

# Эндпоинты для системы достижений

@app.get("/worlds/{world_id}/achievements/{user_id}")
async def get_world_achievement_endpoint(world_id: str, user_id: int, lang: Optional[str] = "ru"):
    """Получить информацию о достижении пользователя для мира."""
    try:
        achievement = await get_world_achievement(user_id, world_id, lang)
        return achievement
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении достижения мира: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении достижения: {str(e)}")

@app.get("/achievements/{user_id}")
async def get_all_achievements_endpoint(user_id: int, lang: Optional[str] = "ru"):
    """Получить все достижения пользователя по всем мирам."""
    try:
        achievements = await get_all_worlds_achievements(user_id, lang)
        return {"achievements": achievements}
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении всех достижений: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении достижений: {str(e)}")

# Эндпоинты для системы микро-достижений

@app.get("/characters/{character_id}/micro-achievements/{user_id}")
async def get_character_micro_achievements_endpoint(character_id: str, user_id: int, lang: Optional[str] = "ru"):
    """Получить микро-достижения пользователя для персонажа."""
    try:
        achievements = await get_character_micro_achievements(user_id, character_id, lang)
        return achievements
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении микро-достижений: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при получении микро-достижений: {str(e)}")

# Эндпоинты для системы подарков
# (перенесен выше к другим /gifts эндпоинтам)

@app.get("/clothing/all")
async def get_all_clothing(request: Request, lang: Optional[str] = "ru"):
    """Получить все доступные костюмы для галереи с поддержкой переводов."""
    try:
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
        
        # Используем ClothingDataLoader вместо прямого чтения
        from clothing_system.clothing_data_loader import clothing_loader
        from utils import load_characters
        from translation_helper import translate_clothing_item
        
        # Формируем базовый URL для изображений
        base_url = f"{request.url.scheme}://{request.url.netloc}"
        
        # Загружаем информацию о персонажах для названий
        characters = load_characters()
        character_names = {char.get('id'): char.get('name', char.get('id')) for char in characters}
        
        all_costumes = []
        
        # Получаем список всех персонажей и загружаем их костюмы
        for character in characters:
            character_id = character.get('id')
            
            # Загружаем костюмы для персонажа через ClothingDataLoader
            character_clothing = clothing_loader.get_character_clothing(character_id)
            
            if character_clothing:
                for item in character_clothing:
                    # Применяем переводы к элементу одежды
                    translated_item = translate_clothing_item(item, lang)
                    
                    # Формируем полный URL для превью
                    preview_url = translated_item.get('preview_url', '')
                    if preview_url and not preview_url.startswith('http'):
                        # Убираем ведущий слеш если есть
                        if preview_url.startswith('/'):
                            preview_url = preview_url[1:]
                        preview_url = f"{base_url}/{preview_url}"
                    
                    costume = {
                        "id": translated_item.get("id"),
                        "name": translated_item.get("name"),
                        "description": translated_item.get("description"),
                        "preview_url": preview_url,
                        "is_premium": translated_item.get("is_premium", False),
                        "character_id": character_id,
                        "character_name": character_names.get(character_id, character_id),
                        "clothing_type": translated_item.get("clothing_type"),
                        "accessories": translated_item.get("accessories", [])
                    }
                    all_costumes.append(costume)
        
        return {"costumes": all_costumes}
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Ошибка при получении всех костюмов: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка при загрузке костюмов: {str(e)}")
