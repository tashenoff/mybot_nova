"""
Обработчик команд системы сложности.
Управляет уровнями сложности для каждого персонажа.
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from database import (
    get_user_difficulty, 
    set_user_difficulty, 
    get_character_stats,
    get_chat_history
)
from data_loader import load_characters

logger = logging.getLogger(__name__)


async def difficulty_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Команда /difficulty - управление уровнем сложности персонажа.
    
    Использование:
    /difficulty - показать текущие настройки всех персонажей
    /difficulty <character_id> - показать настройки конкретного персонажа
    /difficulty <character_id> <level> - установить уровень (easy/normal/hard)
    """
    user_id = update.effective_user.id
    
    try:
        # Загружаем персонажей
        characters = load_characters()
        char_dict = {char['id']: char for char in characters}
        
        # Парсим аргументы
        args = context.args if context.args else []
        
        # Если нет аргументов - показываем меню выбора персонажа
        if len(args) == 0:
            await show_character_selection(update, user_id, char_dict)
            return
        
        character_id = args[0]
        
        # Проверяем существование персонажа
        if character_id not in char_dict:
            await update.message.reply_text(
                f"❌ Персонаж '{character_id}' не найден.\n"
                f"Используйте /difficulty для просмотра доступных персонажей."
            )
            return
        
        character = char_dict[character_id]
        character_name = character.get('name', character_id)
        
        # Если указан только персонаж - показываем его статистику
        if len(args) == 1:
            await show_character_difficulty(update, user_id, character_id, character_name)
            return
        
        # Если указан уровень - устанавливаем
        level = args[1].lower()
        
        valid_levels = ['easy', 'normal', 'hard']
        if level not in valid_levels:
            await update.message.reply_text(
                f"❌ Неверный уровень сложности: {level}\n"
                f"Доступные уровни: easy, normal, hard"
            )
            return
        
        # Устанавливаем сложность
        success = await set_user_difficulty(user_id, character_id, level)
        
        if success:
            level_emojis = {
                'easy': '💕',
                'normal': '😏',
                'hard': '🔥'
            }
            level_names = {
                'easy': 'Романтик',
                'normal': 'Соблазнитель',
                'hard': 'Мастер'
            }
            
            emoji = level_emojis.get(level, '⚙️')
            level_name = level_names.get(level, level)
            
            await update.message.reply_text(
                f"✅ Уровень сложности для {character_name} установлен\n\n"
                f"{emoji} **{level_name.upper()}**\n\n"
                f"Новые настройки вступят в силу при следующем сообщении."
            )
        else:
            await update.message.reply_text(
                f"❌ Не удалось установить уровень сложности"
            )
            
    except Exception as e:
        logger.error(f"Ошибка в difficulty_command: {e}")
        await update.message.reply_text(
            "❌ Произошла ошибка при обработке команды"
        )


async def show_character_selection(update: Update, user_id: int, char_dict: dict):
    """Показывает меню выбора персонажа для настройки сложности."""
    
    # Получаем текущие настройки сложности для всех персонажей
    from database import get_user_difficulties
    user_difficulties = await get_user_difficulties(user_id)
    
    level_emojis = {
        'easy': '💕',
        'normal': '😏',
        'hard': '🔥'
    }
    
    message = "🎮 **НАСТРОЙКА СЛОЖНОСТИ**\n\n"
    message += "Выберите персонажа для настройки:\n\n"
    
    for char_id, char in char_dict.items():
        char_name = char.get('name', char_id)
        current_level = user_difficulties.get(char_id, 'normal')
        emoji = level_emojis.get(current_level, '⚙️')
        
        message += f"{emoji} {char_name}: `{current_level}`\n"
    
    message += "\n📝 **Использование:**\n"
    message += "`/difficulty <character_id> <level>`\n\n"
    message += "**Уровни:**\n"
    message += "💕 `easy` - Романтик (быстрый прогресс)\n"
    message += "😏 `normal` - Соблазнитель (средний)\n"
    message += "🔥 `hard` - Мастер (медленный, доступ к финалу)\n\n"
    message += "**Пример:** `/difficulty ayako_minami easy`"
    
    await update.message.reply_text(message, parse_mode='Markdown')


async def show_character_difficulty(update: Update, user_id: int, character_id: str, character_name: str):
    """Показывает детальную информацию о сложности персонажа."""
    
    try:
        # Получаем текущую сложность
        current_level = await get_user_difficulty(user_id, character_id)
        
        # Получаем статистику
        stats = await get_character_stats(user_id, character_id)
        
        level_emojis = {
            'easy': '💕',
            'normal': '😏',
            'hard': '🔥'
        }
        
        level_names = {
            'easy': 'Романтик',
            'normal': 'Соблазнитель',
            'hard': 'Мастер'
        }
        
        level_descriptions = {
            'easy': 'Быстрый прогресс (+80% к скорости)',
            'normal': 'Стандартный прогресс',
            'hard': 'Медленный прогресс (-40% к скорости)\n🔓 Доступ к финальной сцене'
        }
        
        emoji = level_emojis.get(current_level, '⚙️')
        level_name = level_names.get(current_level, current_level)
        level_desc = level_descriptions.get(current_level, '')
        
        message = f"🎮 {character_name}\n\n"
        message += f"📊 Текущий уровень:\n"
        message += f"{emoji} {level_name.upper()}\n"
        message += f"{level_desc}\n\n"
        
        message += f"📈 Статистика:\n"
        message += f"• Lewdness: {stats['lewdness']}/100\n"
        message += f"• Сообщений: {stats['message_count']}\n"
        message += f"• Макс. порог: {stats['max_threshold']}\n"
        
        if stats['current_scene']:
            message += f"• Текущая сцена: {stats['current_scene']}\n"
        
        message += f"\n📝 Изменить уровень:\n"
        message += f"/difficulty {character_id} <level>\n\n"
        message += f"Доступные уровни: easy, normal, hard"
        
        await update.message.reply_text(message)
        
    except Exception as e:
        logger.error(f"Ошибка в show_character_difficulty: {e}")
        await update.message.reply_text(
            "❌ Не удалось загрузить статистику персонажа"
        )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Команда /stats - показывает статистику по персонажу.
    
    Использование:
    /stats <character_id>
    """
    user_id = update.effective_user.id
    
    try:
        args = context.args if context.args else []
        
        if len(args) == 0:
            await update.message.reply_text(
                "📊 **СТАТИСТИКА ПЕРСОНАЖА**\n\n"
                "Использование: `/stats <character_id>`\n\n"
                "Пример: `/stats ayako_minami`",
                parse_mode='Markdown'
            )
            return
        
        character_id = args[0]
        
        # Загружаем персонажей
        characters = load_characters()
        char_dict = {char['id']: char for char in characters}
        
        if character_id not in char_dict:
            await update.message.reply_text(
                f"❌ Персонаж '{character_id}' не найден"
            )
            return
        
        character = char_dict[character_id]
        character_name = character.get('name', character_id)
        
        # Получаем детальную статистику
        await show_character_difficulty(update, user_id, character_id, character_name)
        
    except Exception as e:
        logger.error(f"Ошибка в stats_command: {e}")
        await update.message.reply_text(
            "❌ Произошла ошибка при получении статистики"
        )
