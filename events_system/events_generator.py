"""
Генератор событий для ролей через AI с учетом lewdness
Создает динамические события на основе конфигурации роли и уровня пошлости
"""
import json
import random
import logging
from typing import Optional, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class EventsGenerator:
    """Генератор событий для ролей с учетом lewdness"""
    
    def __init__(self):
        self.config = self._load_config()
        self.settings = self.config.get('settings', {})
        self.roles = self.config.get('roles', {})
        # Кеш персональных событий персонажей
        self.character_events_cache = {}
        
    def _load_config(self) -> Dict[str, Any]:
        """Загружает конфигурацию событий"""
        config_path = Path(__file__).parent / 'config' / 'role_events_config.json'
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки конфигурации событий: {e}")
            return {}
    
    def _load_character_events(self, character_id: str, language: str = 'ru') -> Optional[Dict[str, Any]]:
        """
        Загружает персональные события для персонажа из локализованного файла
        
        Args:
            character_id: ID персонажа
            language: Язык ('ru' или 'en')
            
        Returns:
            Dict с конфигурацией событий персонажа или None если файл не найден
        """
        # Создаем ключ кеша с учетом языка
        cache_key = f"{character_id}_{language}"
        
        # Проверяем кеш
        if cache_key in self.character_events_cache:
            return self.character_events_cache[cache_key]
        
        # Путь к локализованному файлу событий
        events_path = Path(__file__).parent.parent / 'characters' / character_id / 'locales' / language / 'events.json'
        
        # Fallback на старую структуру если новой нет
        if not events_path.exists():
            old_events_path = Path(__file__).parent.parent / 'characters' / character_id / 'events.json'
            if old_events_path.exists():
                events_path = old_events_path
                logger.info(f"📁 Используется старая структура events.json для {character_id}")
            else:
                logger.debug(f"📁 Файл событий не найден для персонажа {character_id} (язык: {language})")
                self.character_events_cache[cache_key] = None
                return None
        
        try:
            with open(events_path, 'r', encoding='utf-8') as f:
                character_events = json.load(f)
                self.character_events_cache[cache_key] = character_events
                logger.info(f"✅ Загружены персональные события для персонажа {character_id} (язык: {language})")
                return character_events
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки событий для персонажа {character_id}: {e}")
            self.character_events_cache[cache_key] = None
            return None
    
    def _get_available_categories_from_config(self, lewdness_level: int, config: Dict[str, Any]) -> list:
        """
        Возвращает список категорий, доступных для текущего lewdness из заданной конфигурации
        
        Args:
            lewdness_level: Текущий уровень lewdness (0-100)
            config: Конфигурация событий (роль или персонаж)
            
        Returns:
            list: Список кортежей (category_id, category_data) доступных категорий
        """
        categories = config.get('categories', {})
        available = []
        
        for cat_id, cat_data in categories.items():
            lewdness_range = cat_data.get('lewdness_range', [0, 100])
            min_lew, max_lew = lewdness_range
            
            # Проверяем, попадает ли текущий lewdness в диапазон категории
            if min_lew <= lewdness_level <= max_lew:
                available.append((cat_id, cat_data))
        
        return available
    
    def _get_available_categories(self, lewdness_level: int, role_id: str) -> list:
        """
        Возвращает список категорий, доступных для текущего lewdness
        
        Args:
            lewdness_level: Текущий уровень lewdness (0-100)
            role_id: ID роли
            
        Returns:
            list: Список кортежей (category_id, category_data) доступных категорий
        """
        if role_id not in self.roles:
            return []
            
        categories = self.roles[role_id].get('categories', {})
        available = []
        
        for cat_id, cat_data in categories.items():
            lewdness_range = cat_data.get('lewdness_range', [0, 100])
            min_lew, max_lew = lewdness_range
            
            # Проверяем, попадает ли текущий lewdness в диапазон категории
            if min_lew <= lewdness_level <= max_lew:
                available.append((cat_id, cat_data))
        
        return available
    
    def should_generate_event(
        self, 
        role_id: Optional[str], 
        is_first_message: bool = False,
        events_count: int = 0,
        lewdness_level: int = 0,
        events_manager = None,
        scene_id: Optional[str] = None,
        chat_id: Optional[int] = None,
        character_id: Optional[str] = None
    ) -> bool:
        """
        Определяет, нужно ли генерировать событие
        ПРИОРИТЕТ: Персональные события персонажа → События роли
        
        Args:
            role_id: ID роли пользователя
            is_first_message: Первое ли это сообщение в диалоге
            events_count: Количество уже сгенерированных событий в сессии
            character_id: ID персонажа (для персональных событий)
            
        Returns:
            bool: True если нужно генерировать событие
        """
        print(f"🔍 [GENERATOR] should_generate_event вызван: role={role_id}, char={character_id}, first_msg={is_first_message}, count={events_count}", flush=True)
        
        # ПРИОРИТЕТ 1: Проверяем персональные события персонажа
        if character_id:
            # Для проверки should_generate используем русскую версию (язык не важен для enabled)
            character_events = self._load_character_events(character_id, language='ru')
            if character_events and character_events.get('enabled', False):
                logger.info(f"⭐ Проверяем персональные события для персонажа {character_id}")
                print(f"⭐ [GENERATOR] Используем персональные события персонажа {character_id}", flush=True)
                return self._should_generate_from_config(
                    character_events,
                    is_first_message,
                    events_count,
                    events_manager,
                    scene_id,
                    chat_id,
                    source_type='character',
                    source_id=character_id
                )
        
        # ПРИОРИТЕТ 2: Проверяем события роли
        # Проверяем глобальную настройку
        enabled = self.settings.get('enabled', True)
        print(f"🔍 [GENERATOR] Глобальная настройка enabled={enabled}", flush=True)
        if not enabled:
            print(f"❌ [GENERATOR] Генерация отключена глобально!", flush=True)
            return False
        
        # ТЕСТИРОВАНИЕ: Гарантированная генерация на первом сообщении в сцене
        first_message_guarantee = self.settings.get('first_message_guarantee', False)
        if first_message_guarantee and is_first_message:
            print(f"✅ [GENERATOR] ТЕСТ: Гарантированная генерация на первом сообщении!", flush=True)
            logger.info(f"🎯 ТЕСТИРОВАНИЕ: Гарантированная генерация события на первом сообщении")
            return True
            
        # Проверяем лимит событий за сессию
        max_events = self.settings.get('max_events_per_session', 5)
        print(f"🔍 [GENERATOR] Лимит событий: {events_count}/{max_events}", flush=True)
        if events_count >= max_events:
            print(f"❌ [GENERATOR] Достигнут лимит событий!", flush=True)
            logger.info(f"🚫 Достигнут лимит событий за сессию: {events_count}/{max_events}")
            return False
        
        
        # Если роль не указана, не генерируем
        print(f"🔍 [GENERATOR] Проверка роли: role_id={role_id}, в списке={role_id in self.roles if role_id else False}", flush=True)
        if not role_id or role_id not in self.roles:
            print(f"❌ [GENERATOR] Роль не найдена или не указана!", flush=True)
            return False
            
        role_config = self.roles[role_id]
        print(f"✅ [GENERATOR] Конфигурация роли загружена: {role_config}", flush=True)
        
        return self._should_generate_from_config(
            role_config,
            is_first_message,
            events_count,
            events_manager,
            scene_id,
            chat_id,
            source_type='role',
            source_id=role_id
        )
    
    def _should_generate_from_config(
        self,
        config: Dict[str, Any],
        is_first_message: bool,
        events_count: int,
        events_manager,
        scene_id: Optional[str],
        chat_id: Optional[int],
        source_type: str = 'role',
        source_id: str = ''
    ) -> bool:
        """
        Проверяет, нужно ли генерировать событие на основе конфигурации
        
        Args:
            config: Конфигурация (роль или персонаж)
            is_first_message: Первое ли сообщение
            events_count: Количество событий
            events_manager: Менеджер событий
            scene_id: ID сцены
            chat_id: ID чата
            source_type: Тип источника ('role' или 'character')
            source_id: ID источника
            
        Returns:
            bool: True если нужно генерировать событие
        """
        # Проверяем, включена ли конфигурация
        enabled = config.get('enabled', True)
        print(f"🔍 [GENERATOR] {source_type} {source_id} enabled={enabled}", flush=True)
        if not enabled:
            print(f"❌ [GENERATOR] {source_type} {source_id} отключен!", flush=True)
            return False
        
        # Определяем режим генерации
        generation_mode = config.get('generation_mode', 'random')
        print(f"🔍 [GENERATOR] {source_type} {source_id} режим: {generation_mode}", flush=True)
        
        if generation_mode == 'disabled':
            print(f"❌ [GENERATOR] Режим = disabled", flush=True)
            return False
        elif generation_mode == 'immediate':
            print(f"✅ [GENERATOR] Режим = immediate, генерируем!", flush=True)
            return True
        elif generation_mode == 'chat_start':
            result = is_first_message
            print(f"🔍 [GENERATOR] Режим = chat_start, is_first={is_first_message}, result={result}", flush=True)
            return result
        elif generation_mode == 'scene_once':
            # Режим "1 событие на сцену"
            if not scene_id or not events_manager or chat_id is None:
                print(f"❌ [GENERATOR] scene_once: не хватает данных (scene_id={scene_id}, events_manager={events_manager is not None}, chat_id={chat_id})", flush=True)
                return False
            
            has_event = events_manager.has_event_in_scene(chat_id, scene_id)
            should_gen = not has_event
            
            print(f"🎬 [GENERATOR] Режим = scene_once, scene={scene_id}, has_event={has_event}, result={should_gen}", flush=True)
            logger.info(f"🎬 scene_once check для {source_type} {source_id} в сцене {scene_id}: {should_gen}")
            return should_gen
        elif generation_mode == 'random':
            chance = config.get('random_chance', 0.3)
            rand_val = random.random()
            should_gen = rand_val < chance
            print(f"🎲 [GENERATOR] Режим = random, chance={chance}, rand={rand_val:.3f}, result={should_gen}", flush=True)
            logger.info(f"🎲 Random check для {source_type} {source_id}: {should_gen} (chance={chance})")
            return should_gen
        
        print(f"❌ [GENERATOR] Неизвестный режим генерации: {generation_mode}", flush=True)
        return False
    
    def get_event_prompt(
        self, 
        role_id: str, 
        lewdness_level: int = 0,
        context: str = "",
        character_id: Optional[str] = None,
        language: str = 'ru'
    ) -> Optional[Dict[str, Any]]:
        """
        Создает промпт для AI для генерации события с выбором категории по lewdness
        ПРИОРИТЕТ: Персональные события персонажа → События роли
        
        Args:
            role_id: ID роли пользователя
            lewdness_level: Текущий уровень lewdness (0-100)
            context: Текущий контекст разговора (опционально)
            character_id: ID персонажа (опционально, для персональных событий)
            language: Язык для генерации ('ru' или 'en')
            
        Returns:
            Dict с промптом и данными категории или None если роль не найдена
        """
        # ПРИОРИТЕТ 1: Проверяем персональные события персонажа
        if character_id:
            character_events = self._load_character_events(character_id, language=language)
            if character_events and character_events.get('enabled', False):
                logger.info(f"⭐ Используем ПЕРСОНАЛЬНЫЕ события для персонажа {character_id} (язык: {language})")
                return self._create_event_from_config(
                    character_events, 
                    lewdness_level, 
                    context,
                    source_type='character',
                    source_id=character_id,
                    language=language
                )
        
        # ПРИОРИТЕТ 2: Используем события роли
        if role_id not in self.roles:
            logger.warning(f"⚠️ Роль {role_id} не найдена в конфигурации событий")
            return None
            
        logger.info(f"📋 Используем события РОЛИ {role_id}")
        role_config = self.roles[role_id]
        
        return self._create_event_from_config(
            role_config,
            lewdness_level,
            context,
            source_type='role',
            source_id=role_id,
            language=language
        )
    
    def _create_event_from_config(
        self,
        config: Dict[str, Any],
        lewdness_level: int,
        context: str,
        source_type: str = 'role',
        source_id: str = '',
        language: str = 'ru'
    ) -> Optional[Dict[str, Any]]:
        """
        Создает промпт события из заданной конфигурации
        
        Args:
            config: Конфигурация событий (роль или персонаж)
            lewdness_level: Уровень lewdness
            context: Контекст разговора
            source_type: Тип источника ('role' или 'character')
            source_id: ID источника
            
        Returns:
            Dict с промптом и данными категории
        """
        # Получаем доступные категории для текущего lewdness
        available_categories = self._get_available_categories_from_config(lewdness_level, config)
        
        if not available_categories:
            logger.warning(f"⚠️ Нет доступных категорий для {source_type} {source_id} при lewdness={lewdness_level}")
            return None
        
        # Случайно выбираем одну из доступных категорий
        category_id, category_data = random.choice(available_categories)
        
        # Получаем темы для выбранной категории
        themes = category_data.get('themes', [])
        
        if not themes:
            logger.warning(f"⚠️ Нет тем для категории {category_id}")
            return None
        
        # Выбираем случайную тему
        selected_theme = random.choice(themes)
        
        tone = config.get('tone', '')
        hints = config.get('context_hints', '')
        
        # ВАЖНО: Получаем название категории с учетом языка
        category_name = category_data.get('name', category_id)
        if language == 'en' and 'translations' in category_data:
            en_translations = category_data.get('translations', {}).get('en', {})
            category_name = en_translations.get('name', category_name)
        
        # Получаем тон и hints с учетом языка
        if language == 'en' and 'translations' in config:
            en_translations = config.get('translations', {}).get('en', {})
            tone = en_translations.get('tone', tone)
            hints = en_translations.get('context_hints', hints)
        
        category_emoji = category_data.get('emoji', '')
        
        # Промпты на разных языках
        if language == 'en':
            prompt = f"""
EVENT GENERATION FOR {source_type.upper()} "{source_id.upper()}":

Category: {category_emoji} {category_name}
Lewdness level: {lewdness_level}/100
Event theme: {selected_theme}
Tone: {tone}
Context: {hints}

{"Current conversation context: " + context if context else ""}

Create a short but vivid event for category "{category_name}".

CORRECT FORMAT EXAMPLES:

Example 1 (for action event):
{{
  "event_marker": "Shootout at spaceport docks",
  "event_title": "Sudden attack on cargo pier",
  "event_description": "An unknown group opened fire on the guards of the third pier. Security systems detected the use of prohibited plasma weapons. The situation requires immediate intervention."
}}

Example 2 (for social event):
{{
  "event_marker": "Rumor about corporate scandal",
  "event_title": "Compromising information about the director",
  "event_description": "Rumors are spreading around the office about the director's secret affair with a representative of a competing company. The source of the information is unknown, but the details are too accurate to be fiction."
}}

IMPORTANT RULES:
1. DO NOT use template phrases like "short phrase", "event title", etc.
2. event_marker - specific short phrase (3-7 words)
3. event_title - specific title (5-10 words)
4. event_description - DETAILED event description (MINIMUM 5-7 sentences):
   - Describe what exactly happened
   - Add vivid details and atmosphere
   - Indicate consequences or importance of the event
   - Create intrigue or tension
   - Use vivid images and emotions
5. Event must match category {category_name} and theme: {selected_theme}
6. Use tone: {tone}
7. Make description rich and engaging, not a dry retelling

Create a SPECIFIC and DETAILED event NOW in JSON format (JSON only, no additional text):"""
        else:
            prompt = f"""
ГЕНЕРАЦИЯ СОБЫТИЯ ДЛЯ {source_type.upper()} "{source_id.upper()}":

Категория: {category_emoji} {category_name}
Уровень пошлости: {lewdness_level}/100
Тема события: {selected_theme}
Тон: {tone}
Контекст: {hints}

{"Текущий контекст разговора: " + context if context else ""}

Создай короткое, но яркое событие для категории "{category_name}".

ПРИМЕРЫ правильного формата:

Пример 1 (для экшн события):
{{
  "event_marker": "Перестрелка в доках космопорта",
  "event_title": "Внезапная атака на грузовой причал",
  "event_description": "Группа неизвестных открыла огонь по охране третьего причала. Системы безопасности зафиксировали использование запрещенного плазменного оружия. Ситуация требует немедленного вмешательства."
}}

Пример 2 (для социального события):
{{
  "event_marker": "Слухи о корпоративном скандале",
  "event_title": "Компрометирующая информация о директоре",
  "event_description": "По офису распространяются слухи о тайной связи директора с представителем конкурирующей компании. Источник информации неизвестен, но детали слишком точны, чтобы быть выдумкой."
}}

ВАЖНЫЕ ПРАВИЛА:
1. НЕ используй шаблонные фразы вроде "краткая фраза", "заголовок события" и т.п.
2. event_marker - конкретная короткая фраза (3-7 слов)
3. event_title - конкретный заголовок (5-10 слов)
4. event_description - ДЕТАЛЬНОЕ описание события (МИНИМУМ 5-7 предложений):
   - Опиши что конкретно произошло
   - Добавь яркие детали и атмосферу
   - Укажи последствия или важность события
   - Создай интригу или напряжение
   - Используй живые образы и эмоции
5. Событие должно соответствовать категории {category_name} и теме: {selected_theme}
6. Используй тон: {tone}
7. Делай описание насыщенным и захватывающим, а не сухим пересказом

Создай КОНКРЕТНОЕ и ДЕТАЛЬНОЕ событие СЕЙЧАС в JSON формате (только JSON, без дополнительного текста):"""
        
        logger.info(f"📝 Создан промпт для {source_type} {source_id}, lewdness={lewdness_level}, категория={category_id}")
        
        return {
            'prompt': prompt,
            'category_id': category_id,
            'category_name': category_name,
            'category_emoji': category_emoji
        }
    
    def parse_event_response(self, ai_response: str) -> Optional[Dict[str, str]]:
        """
        Парсит ответ AI и извлекает данные события
        
        Args:
            ai_response: Ответ от AI
            
        Returns:
            Dict с данными события или None если не удалось распарсить
        """
        try:
            # Ищем JSON в ответе
            start_idx = ai_response.find('{')
            end_idx = ai_response.rfind('}') + 1
            
            if start_idx == -1 or end_idx == 0:
                logger.error("❌ JSON не найден в ответе AI")
                return None
                
            json_str = ai_response[start_idx:end_idx]
            event_data = json.loads(json_str)
            
            # Проверяем наличие обязательных полей
            required_fields = ['event_marker', 'event_title', 'event_description']
            if not all(field in event_data for field in required_fields):
                logger.error(f"❌ Отсутствуют обязательные поля в событии: {event_data}")
                return None
                
            logger.info(f"✅ Событие успешно сгенерировано: {event_data['event_marker']}")
            return event_data
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Ошибка парсинга JSON события: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Ошибка обработки события: {e}")
            return None
    
    def get_role_config(self, role_id: str) -> Optional[Dict[str, Any]]:
        """Возвращает конфигурацию для роли"""
        return self.roles.get(role_id)
