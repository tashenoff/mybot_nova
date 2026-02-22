
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, PreCheckoutQueryHandler
from functools import partial

# Импортируем новые обработчики
from .start_handler import start_command, reset_command
from .carousel_handler import world_carousel_callback, send_character_carousel, character_carousel_callback

from .base_handlers import (
    world_callback, 
    character_callback, 
    scene_callback, 
    game_mode_callback,
    back_to_worlds_callback, 
    back_to_characters_callback, 
    help_command,
    characters_command,
    premium_scene_callback,
    locked_scene_callback,
    scene_locked_info_callback
)
from .payment_handlers import (
    show_gifts_callback, pre_checkout_callback, successful_payment_callback,
    subscription_callback, subscription_command, subscription_pre_checkout_callback, subscription_successful_payment_callback
)
from .message_handlers import (
    handle_message, 
    regenerate_callback, 
    generate_image_callback,
)
from .voice_handler import handle_voice_message
from .story_handler import story_command
from .admin_handlers import give_command, balance_command
from .utility_handlers import style_command, memory_command, lewdness_command, force_image_command, clearmemory_command
from .webapp_handler import handle_webapp_data

from ai_service import AIService
from image_service import AIImageService
from utils import load_characters, load_greetings, load_gifts, load_scenes, load_worlds
import logging

logger = logging.getLogger(__name__)

def register_handlers(app: Application):
    ai_service = app.bot_data["ai_service"]
    ai_image_service = app.bot_data["ai_image_service"]
    characters = app.bot_data["characters"]
    worlds = app.bot_data["worlds"]
    scenes = load_scenes()
    gifts = load_gifts()
    greetings = load_greetings()

    # Partial functions to pass extra arguments to handlers
    start_handler = partial(start_command, worlds=worlds, characters=characters)
    reset_handler = partial(reset_command, worlds=worlds, characters=characters)
    
    # Карусели не нуждаются в partial, так как используют bot_data
    world_carousel_handler = world_carousel_callback
    character_carousel_handler = character_carousel_callback
    world_handler = partial(world_callback, characters=characters, worlds=worlds)
    character_handler = partial(character_callback, characters=characters, greetings=greetings, scenes=scenes)
    scene_handler = partial(scene_callback, scenes=scenes, ai_service=ai_service, characters=characters)
    premium_scene_handler = partial(premium_scene_callback, scenes=scenes)
    locked_scene_handler = partial(locked_scene_callback, scenes=scenes, characters=characters)
    scene_locked_info_handler = scene_locked_info_callback
    back_to_worlds_handler = partial(back_to_worlds_callback, worlds=worlds, characters=characters)
    back_to_characters_handler = partial(back_to_characters_callback, characters=characters, worlds=worlds)
    game_mode_handler = partial(game_mode_callback, characters=characters, scenes=scenes)
    
    show_gifts_handler = partial(show_gifts_callback, gifts=gifts)
    pre_checkout_handler = partial(pre_checkout_callback, gifts=gifts)
    successful_payment_handler = partial(successful_payment_callback, gifts=gifts, ai_service=ai_service)

    message_handler = partial(handle_message, scenes=scenes)
    voice_handler = partial(handle_voice_message, scenes=scenes)
    regenerate_handler = partial(regenerate_callback)
    story_handler = partial(story_command, characters=characters)

    give_handler = partial(give_command, gifts=gifts, ai_service=ai_service)
    balance_handler = balance_command

    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("reset", partial(reset_command, worlds=app.bot_data['worlds'], characters=app.bot_data['characters'])))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("characters", characters_command))
    # Команда /gifts удалена - теперь подарки доступны только через WebApp кнопку "show_gifts"
    app.add_handler(CommandHandler("give", give_handler))
    app.add_handler(CommandHandler("balance", balance_handler))
    app.add_handler(CommandHandler("style", style_command))
    app.add_handler(CommandHandler("memory", memory_command))
    app.add_handler(CommandHandler("clearmemory", clearmemory_command))
    app.add_handler(CommandHandler("lewdness", lewdness_command))
    app.add_handler(CommandHandler("story", story_handler))
    app.add_handler(CommandHandler("force_image", force_image_command))
    app.add_handler(CommandHandler("subscription", subscription_command))

    app.add_handler(CallbackQueryHandler(world_carousel_handler, pattern="^show_world_"))
    app.add_handler(CallbackQueryHandler(character_carousel_handler, pattern="^show_char_"))
    app.add_handler(CallbackQueryHandler(world_handler, pattern="^world_"))
    app.add_handler(CallbackQueryHandler(character_handler, pattern="^char_"))
    app.add_handler(CallbackQueryHandler(scene_handler, pattern="^scene_"))
    app.add_handler(CallbackQueryHandler(premium_scene_handler, pattern="^premium_scene_"))
    app.add_handler(CallbackQueryHandler(locked_scene_handler, pattern="^locked_scene_"))
    app.add_handler(CallbackQueryHandler(scene_locked_info_handler, pattern="^scene_locked_info$"))
    app.add_handler(CallbackQueryHandler(game_mode_handler, pattern="^gamemode_"))
    app.add_handler(CallbackQueryHandler(show_gifts_handler, pattern="^show_gifts"))
    # Старый gift_purchase_handler удален - теперь подарки покупаются только через WebApp
    app.add_handler(CallbackQueryHandler(regenerate_handler, pattern="^regenerate"))
    app.add_handler(CallbackQueryHandler(regenerate_callback, pattern="^retry_message"))
    app.add_handler(CallbackQueryHandler(back_to_worlds_handler, pattern="^back_to_worlds$"))
    app.add_handler(CallbackQueryHandler(back_to_characters_handler, pattern="^back_to_characters_"))
    app.add_handler(CallbackQueryHandler(generate_image_callback, pattern="^generate_image"))
    app.add_handler(CallbackQueryHandler(subscription_callback, pattern="^show_subscription"))

    # Обработчик WebApp данных - теперь только для общих действий (подарки теперь покупаются через API)
    def webapp_handler(update, context):
        """Обработчик для общих данных от веб-приложения (закрепление персонажей и т.д.)."""
        return handle_webapp_data(update, context)
    
    # Используем правильный фильтр для web_app_data
    from telegram.ext import filters as tg_filters
    import json
    
    logger.info("Registering WEB_APP_DATA handler...")
    app.add_handler(MessageHandler(tg_filters.StatusUpdate.WEB_APP_DATA, webapp_handler))
    logger.info("WEB_APP_DATA handler registered successfully")
    
    # Объединенные обработчики для подарков и подписок
    def combined_pre_checkout_handler(update, context):
        query = update.pre_checkout_query
        if query.invoice_payload.startswith('gift-'):
            return pre_checkout_handler(update, context)
        elif query.invoice_payload.startswith('subscription-'):
            return subscription_pre_checkout_callback(update, context)
        elif query.invoice_payload.startswith('crystal-'):
            # Для кристаллов всегда разрешаем оплату
            return query.answer(ok=True)
        else:
            return query.answer(ok=False, error_message="Неизвестный тип платежа.")
    
    def combined_successful_payment_handler(update, context):
        payment_info = update.message.successful_payment
        if payment_info.invoice_payload.startswith('gift-'):
            return successful_payment_handler(update, context)
        elif payment_info.invoice_payload.startswith('subscription-'):
            return subscription_successful_payment_callback(update, context)
        elif payment_info.invoice_payload.startswith('crystal-'):
            return successful_payment_handler(update, context)  # Используем тот же обработчик, он уже поддерживает кристаллы
        else:
            logger.error(f"Unknown payment type: {payment_info.invoice_payload}")
    
    app.add_handler(PreCheckoutQueryHandler(combined_pre_checkout_handler))
    app.add_handler(MessageHandler(tg_filters.SUCCESSFUL_PAYMENT, combined_successful_payment_handler))
    app.add_handler(MessageHandler(tg_filters.VOICE, voice_handler))
    app.add_handler(MessageHandler(tg_filters.TEXT & ~tg_filters.COMMAND, message_handler))

    logger.info("All handlers registered.")
