"""
Хендлеры для управления отладкой системы lewdness.
Позволяют включать/выключать отладку и просматривать результаты.
"""

import json
import logging
from typing import Dict, Any, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler, CommandHandler

from lewdness_system.debugger import get_lewdness_debugger

logger = logging.getLogger(__name__)


class LewdnessDebugHandlers:
    """Хендлеры для управления отладкой lewdness."""
    
    def __init__(self):
        """Инициализация хендлеров."""
        self.debugger = get_lewdness_debugger()
    
    async def debug_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Команда /debug для управления отладкой lewdness.
        
        Использование:
        /debug - показать текущий статус
        /debug on - включить отладку
        /debug on detailed - включить детальную отладку
        /debug off - выключить отладку
        /debug status - показать статус и сводку
        /debug clear - очистить данные сессии
        """
        user_id = update.effective_user.id
        
        # Проверка прав администратора (добавьте свою логику)
        if not await self._check_admin_permissions(user_id):
            await update.message.reply_text("❌ У вас нет прав для управления отладкой")
            return
            
        # Парсим аргументы команды
        args = context.args or []
        command = args[0].lower() if args else 'status'
        
        if command == 'on':
            detailed = len(args) > 1 and args[1].lower() == 'detailed'
            log_to_file = len(args) > 2 and args[2].lower() == 'file'
            
            self.debugger.enable(detailed=detailed, log_to_file=log_to_file)
            
            status_text = "✅ Отладка lewdness включена\n"
            status_text += f"📊 Детальный режим: {'Да' if detailed else 'Нет'}\n"
            status_text += f"📁 Запись в файл: {'Да' if log_to_file else 'Нет'}\n\n"
            status_text += "Теперь вы будете видеть подробную информацию о том, "
            status_text += "почему система изменяет уровень lewdness."
            
            await update.message.reply_text(status_text)
            
        elif command == 'off':
            self.debugger.disable()
            await update.message.reply_text("❌ Отладка lewdness выключена")
            
        elif command == 'status':
            status_text = await self._get_debug_status()
            await update.message.reply_text(status_text)
            
        elif command == 'clear':
            self.debugger.clear_session_data()
            await update.message.reply_text("🧹 Данные отладки сессии очищены")
            
        elif command == 'summary':
            limit = int(args[1]) if len(args) > 1 and args[1].isdigit() else 10
            summary = self.debugger.get_debug_summary(limit)
            
            # Разбиваем длинное сообщение на части если нужно
            if len(summary) > 4000:
                summary = summary[:4000] + "\n...(сообщение обрезано)"
                
            await update.message.reply_text(f"```\n{summary}\n```", parse_mode='Markdown')
            
        else:
            help_text = (
                "🐛 УПРАВЛЕНИЕ ОТЛАДКОЙ LEWDNESS\n\n"
                "Команды:\n"
                "/debug on - включить отладку\n"
                "/debug on detailed - включить детальную отладку\n"
                "/debug on detailed file - + запись в файл\n"
                "/debug off - выключить отладку\n"
                "/debug status - показать статус\n"
                "/debug summary [N] - показать последние N записей\n"
                "/debug clear - очистить данные сессии\n\n"
                "После включения отладки в консоли будет показываться информация "
                "о том, почему система принимает решения об изменении lewdness."
            )
            await update.message.reply_text(help_text)
    
    async def _get_debug_status(self) -> str:
        """Получает текущий статус отладки."""
        debugger = self.debugger
        
        status_text = "🐛 СТАТУС ОТЛАДКИ LEWDNESS\n\n"
        status_text += f"📊 Статус: {'Включена' if debugger.is_enabled() else 'Выключена'}\n"
        
        if debugger.is_enabled():
            status_text += f"📈 Детальный режим: {'Да' if debugger.detailed_mode else 'Нет'}\n"
            status_text += f"📁 Запись в файл: {'Да' if debugger.log_to_file else 'Нет'}\n"
            status_text += f"📋 Записей в сессии: {len(debugger.session_debug_data)}\n"
            
            if debugger.session_debug_data:
                last_entry = debugger.session_debug_data[-1]
                status_text += f"\n📝 Последняя запись:\n"
                status_text += f"   ⏰ {last_entry['timestamp'][:19]}\n"
                status_text += f"   📊 {last_entry['previous_lewdness']} → {last_entry['final_result']} ({last_entry['delta']:+d})\n"
                status_text += f"   🎯 {last_entry['level_change']}\n"
                status_text += f"   🧠 {last_entry['decision_summary']}"
                
        return status_text
    
    async def _check_admin_permissions(self, user_id: int) -> bool:
        """
        Проверяет права администратора для управления отладкой.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            bool: Есть ли права администратора
        """
        # TODO: Реализовать проверку админских прав
        # Здесь должна быть ваша логика проверки прав
        # Например, проверка в БД или список администраторов
        
        # Временная заглушка - возвращаем True для всех
        # В продакшене замените на реальную проверку прав!
        return True
    
    async def debug_inline_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик inline кнопок для отладки."""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        user_id = update.effective_user.id
        
        if not await self._check_admin_permissions(user_id):
            await query.edit_message_text("❌ У вас нет прав для управления отладкой")
            return
            
        if data == "debug_enable":
            self.debugger.enable()
            await query.edit_message_text("✅ Отладка lewdness включена")
            
        elif data == "debug_disable":
            self.debugger.disable() 
            await query.edit_message_text("❌ Отладка lewdness выключена")
            
        elif data == "debug_enable_detailed":
            self.debugger.enable(detailed=True)
            await query.edit_message_text("✅ Детальная отладка lewdness включена")
            
        elif data == "debug_status":
            status = await self._get_debug_status()
            keyboard = self._get_debug_keyboard()
            await query.edit_message_text(status, reply_markup=keyboard)
            
        elif data == "debug_clear":
            self.debugger.clear_session_data()
            await query.edit_message_text("🧹 Данные отладки очищены")
    
    def _get_debug_keyboard(self) -> InlineKeyboardMarkup:
        """Создает клавиатуру для управления отладкой."""
        keyboard = [
            [
                InlineKeyboardButton("🟢 Включить", callback_data="debug_enable"),
                InlineKeyboardButton("🔴 Выключить", callback_data="debug_disable")
            ],
            [
                InlineKeyboardButton("📈 Детальный режим", callback_data="debug_enable_detailed"),
                InlineKeyboardButton("📊 Статус", callback_data="debug_status")
            ],
            [
                InlineKeyboardButton("🧹 Очистить", callback_data="debug_clear")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    async def debug_panel_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /debug_panel - показывает панель управления отладкой."""
        user_id = update.effective_user.id
        
        if not await self._check_admin_permissions(user_id):
            await update.message.reply_text("❌ У вас нет прав для управления отладкой")
            return
            
        status = await self._get_debug_status()
        keyboard = self._get_debug_keyboard()
        
        await update.message.reply_text(
            f"{status}\n\n👆 Нажмите кнопки для управления:",
            reply_markup=keyboard
        )


def get_debug_handlers():
    """
    Возвращает список хендлеров для регистрации в приложении.
    
    Returns:
        list: Список хендлеров
    """
    debug_handlers = LewdnessDebugHandlers()
    
    return [
        CommandHandler("debug", debug_handlers.debug_command),
        CommandHandler("debug_panel", debug_handlers.debug_panel_command),
        CallbackQueryHandler(debug_handlers.debug_inline_callback, pattern="^debug_")
    ]


# Функция для прямого управления отладкой из кода
def toggle_lewdness_debug(enabled: bool = None, detailed: bool = False, log_to_file: bool = False) -> str:
    """
    Программно управляет отладкой lewdness.
    
    Args:
        enabled: Включить/выключить (None = переключить)
        detailed: Включить детальный режим
        log_to_file: Включить запись в файл
        
    Returns:
        str: Статус операции
    """
    debugger = get_lewdness_debugger()
    
    if enabled is None:
        enabled = not debugger.is_enabled()
        
    if enabled:
        debugger.enable(detailed=detailed, log_to_file=log_to_file)
        return f"✅ Отладка включена (detailed={detailed}, file={log_to_file})"
    else:
        debugger.disable()
        return "❌ Отладка выключена"


def get_lewdness_debug_status() -> Dict[str, Any]:
    """
    Получает статус отладки в виде словаря.
    
    Returns:
        dict: Статус отладки
    """
    debugger = get_lewdness_debugger()
    
    return {
        'enabled': debugger.is_enabled(),
        'detailed_mode': debugger.detailed_mode,
        'log_to_file': debugger.log_to_file,
        'session_entries': len(debugger.session_debug_data),
        'last_entry_timestamp': debugger.session_debug_data[-1]['timestamp'] if debugger.session_debug_data else None
    }
