"""
Скрипт для мониторинга переписки пользователей в реальном времени
Работает БЕЗ перезагрузки бота - читает данные прямо из базы данных

Использование:
    python monitor_user_chat.py --all                      # Мониторинг ВСЕХ пользователей
    python monitor_user_chat.py <user_id>                  # Мониторинг конкретного пользователя
    python monitor_user_chat.py <user_id> --history 50     # Показать последние 50 сообщений

Примеры:
    python monitor_user_chat.py --all                      # Мониторинг всех активных пользователей
    python monitor_user_chat.py 502843155                  # Мониторинг пользователя 502843155
    python monitor_user_chat.py 502843155 --history 20     # Показать 20 последних сообщений
"""
import asyncio
import sys
import json
from datetime import datetime
from database import get_db_connection, execute_query, DATABASE_URL, DB_TYPE

# Инициализация colorama для цветного вывода (опционально)
try:
    from colorama import init, Fore, Back, Style
    init(autoreset=True)
    COLORS_ENABLED = True
except ImportError:
    # Если colorama не установлен, работаем без цветов
    COLORS_ENABLED = False
    class DummyColor:
        def __getattr__(self, name):
            return ''
    Fore = DummyColor()
    Back = DummyColor()
    Style = DummyColor()

class ChatMonitor:
    def __init__(self, user_id: int = None, history_limit: int = 10, monitor: bool = True, watch_all: bool = False):
        self.user_id = user_id
        self.history_limit = history_limit
        self.monitor = monitor
        self.watch_all = watch_all
        self.last_message_counts = {}  # {user_id: count}
        self.running = True
        
    def colorize(self, text: str, color_code: str) -> str:
        """Добавляет цвет к тексту если colorama доступен"""
        if COLORS_ENABLED:
            return f"{color_code}{text}{Style.RESET_ALL}"
        return text
    
    def format_message(self, msg: dict, user_id: int = None, index: int = None) -> str:
        """Форматирует сообщение для красивого вывода"""
        role = msg.get('role', 'unknown')
        content = msg.get('content', '')
        timestamp = msg.get('timestamp', '')
        
        # Определяем цвет в зависимости от роли
        if role == 'user':
            role_colored = self.colorize(f"👤 {role.upper()}", Fore.CYAN)
            content_colored = self.colorize(content, Fore.WHITE)
        elif role == 'assistant':
            role_colored = self.colorize(f"🤖 {role.upper()}", Fore.GREEN)
            content_colored = self.colorize(content, Fore.LIGHTWHITE_EX)
        else:
            role_colored = self.colorize(f"❓ {role.upper()}", Fore.YELLOW)
            content_colored = self.colorize(content, Fore.WHITE)
        
        # Форматируем timestamp
        time_str = ""
        if timestamp:
            try:
                if isinstance(timestamp, str):
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                else:
                    dt = timestamp
                time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
            except:
                time_str = str(timestamp)
        
        time_colored = self.colorize(f"[{time_str}]", Fore.LIGHTBLACK_EX)
        
        # Собираем сообщение
        user_prefix = f"[USER {user_id}] " if user_id and self.watch_all else ""
        index_prefix = f"#{index} " if index is not None else ""
        separator = self.colorize("─" * 80, Fore.LIGHTBLACK_EX)
        
        return f"\n{separator}\n{user_prefix}{index_prefix}{time_colored} {role_colored}\n{content_colored}"
    
    async def get_all_active_users(self):
        """Получает список всех пользователей из базы"""
        async with get_db_connection() as conn:
            is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
            
            rows = await execute_query(
                conn,
                'SELECT chat_id FROM chat_histories',
                fetch_type="all"
            )
            
            if not rows:
                return []
            
            user_ids = []
            for row in rows:
                user_id = row[0] if is_postgresql else row['chat_id']
                user_ids.append(user_id)
            
            return user_ids
    
    async def get_chat_data(self, user_id: int):
        """Получает данные чата из базы данных"""
        async with get_db_connection() as conn:
            is_postgresql = DATABASE_URL and DB_TYPE == "postgresql"
            
            row = await execute_query(
                conn,
                'SELECT messages, active_character, lewdness_level FROM chat_histories WHERE chat_id = ?',
                (user_id,),
                "one"
            )
            
            if not row:
                return None, None, None
            
            if is_postgresql:
                messages_json = row[0]
                active_char_json = row[1]
                lewdness_level = int(row[2]) if row[2] is not None else 0
            else:
                messages_json = row['messages']
                active_char_json = row['active_character']
                lewdness_level = row['lewdness_level'] if row['lewdness_level'] is not None else 0
            
            messages = json.loads(messages_json) if messages_json else []
            active_character = json.loads(active_char_json) if active_char_json else None
            
            return messages, active_character, lewdness_level
    
    async def show_user_history(self, user_id: int):
        """Показывает последние N сообщений из истории пользователя"""
        messages, active_character, lewdness_level = await self.get_chat_data(user_id)
        
        if messages is None:
            print(self.colorize(f"❌ Пользователь {user_id} не найден в базе данных", Fore.RED))
            return False
        
        if not messages:
            if not self.watch_all:  # Не спамим если мониторим всех
                print(self.colorize(f"⚠️ У пользователя {user_id} нет сообщений", Fore.YELLOW))
            return True
        
        # Информация об активном персонаже
        char_name = "Не выбран"
        if active_character:
            char_name = active_character.get('name', 'Неизвестно')
        
        print(self.colorize("=" * 80, Fore.MAGENTA))
        print(self.colorize(f"📜 История чата пользователя {user_id}", Fore.MAGENTA))
        print(self.colorize(f"🎭 Активный персонаж: {char_name}", Fore.MAGENTA))
        print(self.colorize(f"💬 Всего сообщений: {len(messages)}", Fore.MAGENTA))
        print(self.colorize(f"🔥 Пошлость: {lewdness_level}/100", Fore.MAGENTA))
        print(self.colorize("=" * 80, Fore.MAGENTA))
        
        # Показываем последние N сообщений
        start_index = max(0, len(messages) - self.history_limit)
        recent_messages = messages[start_index:]
        
        for i, msg in enumerate(recent_messages, start=start_index + 1):
            print(self.format_message(msg, user_id if self.watch_all else None, i))
        
        print(self.colorize("\n" + "─" * 80, Fore.LIGHTBLACK_EX))
        
        self.last_message_counts[user_id] = len(messages)
        return True
    
    async def show_all_users_overview(self):
        """Показывает обзор всех пользователей"""
        user_ids = await self.get_all_active_users()
        
        if not user_ids:
            print(self.colorize("❌ В базе нет активных пользователей", Fore.RED))
            return False
        
        print(self.colorize("=" * 80, Fore.MAGENTA))
        print(self.colorize(f"👥 Мониторинг ВСЕХ пользователей ({len(user_ids)} активных)", Fore.MAGENTA))
        print(self.colorize("=" * 80, Fore.MAGENTA))
        
        # Инициализируем счетчики сообщений
        for user_id in user_ids:
            messages, active_character, lewdness_level = await self.get_chat_data(user_id)
            if messages:
                self.last_message_counts[user_id] = len(messages)
                
                char_name = "Не выбран"
                if active_character:
                    char_name = active_character.get('name', 'Неизвестно')
                
                print(self.colorize(f"👤 User {user_id}: {len(messages)} сообщений, персонаж: {char_name}, пошлость: {lewdness_level}/100", Fore.CYAN))
        
        print(self.colorize("=" * 80, Fore.MAGENTA))
        return True
    
    async def check_new_messages_single(self, user_id: int):
        """Проверяет наличие новых сообщений у конкретного пользователя"""
        messages, active_character, lewdness_level = await self.get_chat_data(user_id)
        
        if messages is None:
            return []
        
        current_count = len(messages)
        last_count = self.last_message_counts.get(user_id, 0)
        
        if current_count > last_count:
            # Есть новые сообщения
            new_messages = messages[last_count:]
            self.last_message_counts[user_id] = current_count
            return new_messages
        
        return []
    
    async def check_new_messages_all(self):
        """Проверяет наличие новых сообщений у всех пользователей"""
        user_ids = await self.get_all_active_users()
        all_new_messages = {}  # {user_id: [messages]}
        
        for user_id in user_ids:
            new_messages = await self.check_new_messages_single(user_id)
            if new_messages:
                all_new_messages[user_id] = new_messages
        
        return all_new_messages
    
    async def start_monitoring_single(self):
        """Запускает мониторинг одного пользователя"""
        print(self.colorize(f"\n🔍 Мониторинг пользователя {self.user_id} запущен!", Fore.GREEN))
        print(self.colorize("   Нажмите Ctrl+C для выхода\n", Fore.LIGHTBLACK_EX))
        
        try:
            while self.running:
                new_messages = await self.check_new_messages_single(self.user_id)
                
                if new_messages:
                    print(self.colorize(f"\n🆕 НОВЫЕ СООБЩЕНИЯ от пользователя {self.user_id}:", Fore.YELLOW + Style.BRIGHT))
                    for msg in new_messages:
                        print(self.format_message(msg))
                    print(self.colorize("─" * 80, Fore.LIGHTBLACK_EX))
                
                await asyncio.sleep(2)
                
        except KeyboardInterrupt:
            print(self.colorize("\n\n⏹️  Мониторинг остановлен", Fore.YELLOW))
            self.running = False
    
    async def start_monitoring_all(self):
        """Запускает мониторинг всех пользователей"""
        print(self.colorize("\n🔍 Мониторинг ВСЕХ пользователей запущен!", Fore.GREEN))
        print(self.colorize("   Нажмите Ctrl+C для выхода\n", Fore.LIGHTBLACK_EX))
        
        try:
            while self.running:
                all_new_messages = await self.check_new_messages_all()
                
                if all_new_messages:
                    for user_id, messages in all_new_messages.items():
                        # Получаем персонажа и lewdness для контекста
                        _, active_char, lewdness = await self.get_chat_data(user_id)
                        char_name = "Неизвестно"
                        if active_char:
                            char_name = active_char.get('name', 'Неизвестно')
                        
                        print(self.colorize(f"\n🆕 НОВЫЕ СООБЩЕНИЯ от пользователя {user_id} (персонаж: {char_name}, пошлость: {lewdness}/100):", Fore.YELLOW + Style.BRIGHT))
                        for msg in messages:
                            print(self.format_message(msg, user_id))
                        print(self.colorize("─" * 80, Fore.LIGHTBLACK_EX))
                
                await asyncio.sleep(2)
                
        except KeyboardInterrupt:
            print(self.colorize("\n\n⏹️  Мониторинг остановлен", Fore.YELLOW))
            self.running = False
    
    async def run(self):
        """Запускает мониторинг"""
        if self.watch_all:
            # Мониторинг всех пользователей
            success = await self.show_all_users_overview()
            if not success:
                return
            
            if self.monitor:
                await self.start_monitoring_all()
        else:
            # Мониторинг одного пользователя
            success = await self.show_user_history(self.user_id)
            if not success:
                return
            
            if self.monitor:
                await self.start_monitoring_single()

def print_help():
    """Показывает справку по использованию"""
    help_text = """
╔══════════════════════════════════════════════════════════════════════════════╗
║                     📊 Мониторинг чата пользователей                         ║
╚══════════════════════════════════════════════════════════════════════════════╝

Использование:
    python monitor_user_chat.py --all [опции]          # Мониторинг ВСЕХ пользователей
    python monitor_user_chat.py <user_id> [опции]      # Мониторинг одного пользователя

Опции:
    --history N      Показать последние N сообщений (по умолчанию: 10)
    --no-monitor     Показать только историю без мониторинга
    --help, -h       Показать эту справку

Примеры:
    python monitor_user_chat.py --all
        → Мониторинг ВСЕХ активных пользователей в реальном времени

    python monitor_user_chat.py 502843155
        → Показать 10 последних сообщений пользователя и начать мониторинг

    python monitor_user_chat.py 502843155 --history 50
        → Показать 50 последних сообщений и начать мониторинг

    python monitor_user_chat.py --all --no-monitor
        → Только показать обзор всех пользователей без мониторинга

    python monitor_user_chat.py 502843155 --history 100 --no-monitor
        → Показать последние 100 сообщений без мониторинга

Функции:
    ✅ Работает БЕЗ перезагрузки бота
    ✅ Цветной вывод для удобства чтения
    ✅ Мониторинг одного или ВСЕХ пользователей
    ✅ Мониторинг новых сообщений в реальном времени
    ✅ Показ истории переписки
    ✅ Информация об активном персонаже
    """
    print(help_text)

async def main():
    # Проверяем аргументы
    if len(sys.argv) < 2 or '--help' in sys.argv or '-h' in sys.argv:
        print_help()
        sys.exit(0)
    
    # Проверяем флаг --all
    watch_all = '--all' in sys.argv
    
    if watch_all:
        user_id = None
        start_idx = 2  # Начинаем парсить опции после --all
    else:
        # Парсим user_id
        try:
            user_id = int(sys.argv[1])
            start_idx = 2
        except ValueError:
            print("❌ Ошибка: User ID должен быть числом или используйте --all для мониторинга всех")
            print("Используйте --help для справки")
            sys.exit(1)
    
    # Парсим опции
    history_limit = 10
    monitor = True
    
    i = start_idx
    while i < len(sys.argv):
        arg = sys.argv[i]
        
        if arg == '--all':
            # Уже обработано
            i += 1
        elif arg == '--history':
            if i + 1 < len(sys.argv):
                try:
                    history_limit = int(sys.argv[i + 1])
                    i += 2
                except ValueError:
                    print("❌ Ошибка: --history должен быть числом")
                    sys.exit(1)
            else:
                print("❌ Ошибка: --history требует числовой аргумент")
                sys.exit(1)
        elif arg == '--no-monitor':
            monitor = False
            i += 1
        else:
            print(f"❌ Неизвестная опция: {arg}")
            print("Используйте --help для справки")
            sys.exit(1)
    
    # Создаем и запускаем монитор
    monitor_instance = ChatMonitor(user_id, history_limit, monitor, watch_all)
    
    try:
        await monitor_instance.run()
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
