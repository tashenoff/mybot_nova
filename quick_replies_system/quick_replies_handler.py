"""
Quick Replies Handler - обработчик взаимодействия с быстрыми ответами
"""
import logging
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import database as db

logger = logging.getLogger(__name__)


class QuickRepliesHandler:
    """Обработчик callback для быстрых ответов"""
    
    # Настройки по умолчанию (если конфиг не загружен)
    _config = None
    
    @classmethod
    def _load_config(cls):
        """Загружает конфигурацию из файла"""
        if cls._config is not None:
            return cls._config
        
        try:
            config_path = os.path.join(
                os.path.dirname(__file__),
                'config',
                'quick_replies_config.json'
            )
            with open(config_path, 'r', encoding='utf-8') as f:
                cls._config = json.load(f)
                logger.info(f"[QUICK_REPLIES] Загружен конфиг: {config_path}")
                return cls._config
        except Exception as e:
            logger.warning(f"[QUICK_REPLIES] Не удалось загрузить конфиг: {e}")
            # Дефолтные значения
            cls._config = {
                "success_emoji": {"enabled": False, "emoji": ""},
                "lewdness_bonus": {"correct_answer": 3}
            }
            return cls._config
    
    @classmethod
    def get_success_emoji(cls) -> str:
        """Возвращает эмодзи для правильного ответа"""
        config = cls._load_config()
        emoji_config = config.get('success_emoji', {})
        if emoji_config.get('enabled', False):
            return emoji_config.get('emoji', '💚')
        return ""
    
    @classmethod
    def get_lewdness_bonus(cls) -> int:
        """Возвращает бонус lewdness за правильный ответ"""
        config = cls._load_config()
        return config.get('lewdness_bonus', {}).get('correct_answer', 3)
    
    @classmethod
    def get_admin_bonus(cls) -> int:
        """Возвращает бонус lewdness за админский ответ"""
        config = cls._load_config()
        return config.get('admin_quick_reply', {}).get('bonus', 5)
    
    @staticmethod
    async def handle_quick_reply_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обрабатывает нажатие на кнопку быстрого ответа
        
        Callback data формат: "quick_reply_<index>_<is_correct>"
        """
        query = update.callback_query
        await query.answer()
        
        chat_id = query.message.chat_id
        user_id = query.from_user.id
        
        try:
            # Парсим callback data
            parts = query.data.split('_')
            if len(parts) < 4:
                logger.error(f"[QUICK_REPLIES] Неверный формат callback_data: {query.data}")
                return
            
            reply_index = int(parts[2])
            is_correct = parts[3] == 'true'
            
            logger.info(f"[QUICK_REPLIES] Callback от пользователя {user_id}, вариант {reply_index}, правильный: {is_correct}")
            
            # Получаем историю чата
            chat_history = await db.get_chat_history(chat_id, characters=context.bot_data.get('characters', []))
            
            # Получаем сохраненные варианты ответов
            quick_replies_data = getattr(chat_history, 'pending_quick_replies', None)
            if not quick_replies_data:
                logger.warning(f"[QUICK_REPLIES] Нет сохраненных вариантов для чата {chat_id}")
                await query.edit_message_reply_markup(reply_markup=None)
                return
            
            # Получаем текст выбранного варианта
            from .quick_replies_generator import QuickRepliesResult
            quick_replies = QuickRepliesResult.from_dict(quick_replies_data)
            
            selected_reply = next((r for r in quick_replies.replies if r.index == reply_index), None)
            if not selected_reply:
                logger.error(f"[QUICK_REPLIES] Не найден вариант с индексом {reply_index}")
                return
            
            selected_text = selected_reply.text
            
            # Убираем кнопки с оригинального сообщения
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception as e:
                logger.warning(f"[QUICK_REPLIES] Не удалось убрать кнопки: {e}")
            
            # Формируем сообщение для отправки
            message_text = selected_text
            success_emoji = QuickRepliesHandler.get_success_emoji()
            if is_correct:
                if success_emoji:
                    message_text = f"{success_emoji} {selected_text}"
                
                # 🎮 ПРИМЕНЯЕМ СИСТЕМУ СЛОЖНОСТИ К БОНУСУ
                old_lewdness = chat_history.lewdness_level
                
                # Проверяем, это ли админский вариант (индекс 3)
                is_admin_reply = reply_index == 3 and quick_replies.has_admin_reply
                base_bonus = QuickRepliesHandler.get_admin_bonus() if is_admin_reply else QuickRepliesHandler.get_lewdness_bonus()
                
                try:
                    # Получаем уровень сложности из БД
                    from database import get_user_difficulty
                    import json
                    import os
                    
                    character_id = chat_history.character_id
                    difficulty_level = await get_user_difficulty(user_id, character_id)
                    
                    # Загружаем конфиг системы сложности
                    config_path = os.path.join(
                        os.path.dirname(__file__), 
                        '..', 'lewdness_system', 'config', 'difficulty_config.json'
                    )
                    
                    with open(config_path, 'r', encoding='utf-8') as f:
                        diff_config = json.load(f)
                    
                    # Получаем множитель и лимит для уровня сложности
                    level_config = diff_config['levels'].get(difficulty_level, diff_config['levels']['normal'])
                    multiplier = level_config['multiplier']
                    max_increase = level_config['max_increase']
                    
                    # Применяем множитель к базовому бонусу
                    bonus_with_multiplier = base_bonus * multiplier
                    
                    # Ограничиваем максимальным приростом за сообщение
                    final_bonus = min(bonus_with_multiplier, max_increase)
                    
                    # Повышаем lewdness
                    new_lewdness = min(100, int(old_lewdness + final_bonus))
                    chat_history.lewdness_level = new_lewdness
                    
                    print(f"\n🎮 [QUICK_REPLY DIFFICULTY] Уровень: {difficulty_level}")
                    print(f"📊 [QUICK_REPLY] Базовый бонус: {base_bonus}, Множитель: {multiplier}x")
                    print(f"➕ [QUICK_REPLY] {base_bonus} × {multiplier} = {bonus_with_multiplier:.1f}, лимит: {max_increase}")
                    print(f"✅ [QUICK_REPLY] Lewdness: {old_lewdness} + {final_bonus:.1f} = {new_lewdness}\n")
                    
                    logger.info(f"[QUICK_REPLIES] ✅ Правильный ответ! Lewdness: {old_lewdness} -> {new_lewdness} (бонус: +{final_bonus:.1f}, уровень: {difficulty_level})")
                    
                    # Сохраняем изменения
                    await db.save_chat_history(chat_history)
                    
                except Exception as e:
                    # Fallback: используем базовый бонус без множителя
                    logger.error(f"[QUICK_REPLIES] Ошибка применения сложности: {e}")
                    chat_history.lewdness_level = min(100, old_lewdness + base_bonus)
                    await db.save_chat_history(chat_history)
                    logger.info(f"[QUICK_REPLIES] ✅ Правильный ответ (fallback)! Lewdness: {old_lewdness} -> {chat_history.lewdness_level}")
            
            # Отправляем выбранный вариант как сообщение от пользователя
            sent_message = await context.bot.send_message(
                chat_id=chat_id,
                text=message_text
            )
            
            # Очищаем сохраненные варианты и окончательно сохраняем
            chat_history.pending_quick_replies = None
            
            # ⚠️ НЕ вызываем handle_message! 
            # handle_message перезапишет lewdness который мы только что подняли!
            # Быстрые ответы - это система вопросов/ответов, они НЕ должны генерировать новый ответ персонажа
            
            # Финальное сохранение всех изменений
            await db.save_chat_history(chat_history)
            
            logger.info(f"[QUICK_REPLIES] ✅ Быстрый ответ обработан, финальный lewdness сохранен")
            
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка обработки callback: {e}", exc_info=True)
            await context.bot.send_message(
                chat_id=chat_id,
                text="Произошла ошибка при обработке ответа. Попробуйте написать сообщение вручную."
            )
    
    @staticmethod
    def create_quick_replies_keyboard(quick_replies_result) -> InlineKeyboardMarkup:
        """
        Создает клавиатуру с кнопками быстрых ответов
        
        Args:
            quick_replies_result: QuickRepliesResult с вариантами ответов
            
        Returns:
            InlineKeyboardMarkup с кнопками
        """
        buttons = []
        
        for reply in quick_replies_result.replies:
            callback_data = f"quick_reply_{reply.index}_{'true' if reply.is_correct else 'false'}"
            button = InlineKeyboardButton(
                text=f"💬 {reply.text}",
                callback_data=callback_data
            )
            buttons.append([button])  # Каждая кнопка в отдельном ряду
        
        return InlineKeyboardMarkup(buttons)
