"""
Главный менеджер системы lewdness.
Координирует работу анализаторов и калькулятора.
"""

import json
import logging
import os
import time
from typing import Dict, Any, Optional

from .analyzers import TextAnalyzer, BehaviorAnalyzer, SceneAnalyzer, CharacterPreferenceAnalyzer
from .calculators import WeightedCalculator
from .debugger import get_lewdness_debugger

logger = logging.getLogger(__name__)


class LewdnessManager:
    """
    Главный менеджер системы lewdness.
    Обеспечивает единый интерфейс для вычисления уровня пошлости.
    """
    
    def __init__(self):
        """Инициализация менеджера."""
        self.config = None
        self.weights = None
        self.analyzers = {}
        self.calculator = None
        self._initialized = False
        self.reason_translations = None
        
    def _load_config(self):
        """Загружает конфигурации из JSON файлов."""
        try:
            config_dir = os.path.join(os.path.dirname(__file__), 'config')
            
            # Загружаем основную конфигурацию
            config_path = os.path.join(config_dir, 'lewdness_config.json')
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
                
            # Загружаем веса
            weights_path = os.path.join(config_dir, 'weights_config.json')
            with open(weights_path, 'r', encoding='utf-8') as f:
                self.weights = json.load(f)
            
            # Загружаем переводы причин
            translations_path = os.path.join(config_dir, 'reason_translations.json')
            with open(translations_path, 'r', encoding='utf-8') as f:
                self.reason_translations = json.load(f)
                
            print("✅ [LewdnessManager] Конфигурации загружены", flush=True)
            
        except Exception as e:
            print(f"❌ [LewdnessManager] Ошибка загрузки конфигурации: {e}", flush=True)
            # Устанавливаем значения по умолчанию
            self._set_default_config()
    
    def _set_default_config(self):
        """Устанавливает минимальную конфигурацию по умолчанию."""
        self.config = {
            "analyzers": {
                "enabled": ["text_analyzer", "behavior_analyzer", "scene_analyzer"],
                "text_analyzer": {"enabled": True},
                "behavior_analyzer": {"enabled": True},
                "scene_analyzer": {"enabled": True}
            },
            "calculator": "weighted_calculator",
            "limits": {
                "default_max_lewdness": 80,
                "premium_max_lewdness": 100
            }
        }
        
        self.weights = {
            "analyzer_weights": {
                "text_analyzer": 0.4,
                "behavior_analyzer": 0.3,
                "scene_analyzer": 0.3
            }
        }
    
    def _initialize_analyzers(self):
        """Инициализирует анализаторы."""
        try:
            analyzer_configs = self.config.get('analyzers', {})
            enabled_analyzers = analyzer_configs.get('enabled', [])
            
            if 'text_analyzer' in enabled_analyzers:
                text_config = analyzer_configs.get('text_analyzer', {})
                self.analyzers['text_analyzer'] = TextAnalyzer(text_config, self.weights)
                
            if 'behavior_analyzer' in enabled_analyzers:
                behavior_config = analyzer_configs.get('behavior_analyzer', {})
                self.analyzers['behavior_analyzer'] = BehaviorAnalyzer(behavior_config, self.weights)
                
            if 'scene_analyzer' in enabled_analyzers:
                scene_config = analyzer_configs.get('scene_analyzer', {})
                self.analyzers['scene_analyzer'] = SceneAnalyzer(scene_config, self.weights)
                
            if 'character_preference_analyzer' in enabled_analyzers:
                preference_config = analyzer_configs.get('character_preference_analyzer', {})
                self.analyzers['character_preference_analyzer'] = CharacterPreferenceAnalyzer(preference_config, self.weights)
                
            print(f"✅ [LewdnessManager] Инициализированы анализаторы: {list(self.analyzers.keys())}", flush=True)
            
        except Exception as e:
            print(f"❌ [LewdnessManager] Ошибка инициализации анализаторов: {e}", flush=True)
    
    def _initialize_calculator(self):
        """Инициализирует калькулятор."""
        try:
            calculator_type = self.config.get('calculator', 'weighted_calculator')
            
            if calculator_type == 'weighted_calculator':
                self.calculator = WeightedCalculator(self.config, self.weights)
            else:
                # Используем взвешенный калькулятор по умолчанию
                print(f"⚠️ [LewdnessManager] Неизвестный калькулятор: {calculator_type}, используем weighted_calculator", flush=True)
                self.calculator = WeightedCalculator(self.config, self.weights)
                
            print(f"✅ [LewdnessManager] Инициализирован калькулятор: {self.calculator.get_name()}", flush=True)
            
        except Exception as e:
            print(f"❌ [LewdnessManager] Ошибка инициализации калькулятора: {e}", flush=True)
            # Создаем базовый калькулятор
            self.calculator = WeightedCalculator(self.config or {}, self.weights or {})
    
    def initialize(self):
        """Инициализирует систему lewdness."""
        if self._initialized:
            return
            
        try:
            print("🚀 [LewdnessManager] Инициализация системы lewdness...", flush=True)
            
            # Загружаем конфигурации
            self._load_config()
            
            # Инициализируем анализаторы
            self._initialize_analyzers()
            
            # Инициализируем калькулятор
            self._initialize_calculator()
            
            self._initialized = True
            print("✅ [LewdnessManager] Система lewdness успешно инициализирована", flush=True)
            
        except Exception as e:
            print(f"❌ [LewdnessManager] Критическая ошибка инициализации: {e}", flush=True)
            self._initialized = False
    
    async def calculate_lewdness(
        self,
        user_message: str,
        user_id: int,
        character_id: str,
        scene_id: str = None,
        session_data: Dict[str, Any] = None,
        history_data: Dict[str, Any] = None,
        previous_lewdness: int = 0,
        user_is_premium: bool = False,
        trust_level: int = 0
    ) -> tuple:
        """
        Вычисляет уровень lewdness для данного контекста.
        
        Args:
            user_message: Сообщение пользователя
            user_id: ID пользователя
            character_id: ID персонажа
            scene_id: ID сцены (опционально)
            session_data: Данные текущей сессии
            history_data: Исторические данные пользователя
            previous_lewdness: Предыдущий уровень lewdness
            user_is_premium: Премиум статус пользователя
            trust_level: Уровень доверия
            
        Returns:
            int: Уровень lewdness от 0 до 100
        """
        calc_start = time.time()
        
        # Проверяем флаг is_roleplay_bot для персонажа
        try:
            from data_loader import load_characters
            characters = load_characters()
            
            character = None
            for char in characters:
                if char.get('id') == character_id:
                    character = char
                    break
            
            if character:
                is_roleplay_bot = character.get('is_roleplay_bot', True)
                if not is_roleplay_bot:
                    print(f"⏭️ [LewdnessManager] Персонаж {character_id} имеет is_roleplay_bot=false, пропускаем расчет lewdness", flush=True)
                    return previous_lewdness, {
                        'summary_ru': 'Расчет отключен для этого персонажа',
                        'summary_en': 'Calculation disabled for this character',
                        'analyzer_contributions': {},
                        'difficulty_multiplier': 1.0,
                        'delta': 0
                    }
        except Exception as e:
            print(f"⚠️ [LewdnessManager] Не удалось проверить is_roleplay_bot: {e}", flush=True)
        
        # Инициализируем систему если нужно
        if not self._initialized:
            self.initialize()
            
        if not self._initialized:
            print("❌ [LewdnessManager] Система не инициализирована", flush=True)
            return previous_lewdness
            
        try:
            step_start = time.time()
            # 🎮 Получаем настройки сложности из БД
            try:
                from database import get_user_difficulty
                import json as json_lib
                
                difficulty_level = await get_user_difficulty(user_id, character_id)
                
                # Загружаем конфиг сложности
                difficulty_config_path = os.path.join(
                    os.path.dirname(__file__), 
                    'config', 
                    'difficulty_config.json'
                )
                
                difficulty_multiplier = 1.0
                difficulty_max_increase = 4
                
                if os.path.exists(difficulty_config_path):
                    with open(difficulty_config_path, 'r', encoding='utf-8') as f:
                        diff_config = json_lib.load(f)
                        levels = diff_config.get('levels', {})
                        level_config = levels.get(difficulty_level, {})
                        difficulty_multiplier = level_config.get('multiplier', 1.0)
                        difficulty_max_increase = level_config.get('max_increase', 4)
                        
                print(f"🎮 [DifficultySystem] Уровень: {difficulty_level}, множитель: {difficulty_multiplier}x, макс прирост: {difficulty_max_increase}", flush=True)
                
            except Exception as e:
                print(f"⚠️ [DifficultySystem] Не удалось загрузить сложность: {e}", flush=True)
                difficulty_multiplier = 1.0
                difficulty_max_increase = 4
            
            print(f"⏱️ [LEWDNESS_PERF] Загрузка сложности: {time.time() - step_start:.2f}с", flush=True)
            
            # Формируем контекст для анализаторов
            context = {
                'user_message': user_message,
                'user_id': user_id,
                'character_id': character_id,
                'scene_id': scene_id,
                'session_data': session_data or {},
                'history_data': history_data or {},
                'previous_lewdness': previous_lewdness,
                'current_lewdness_level': previous_lewdness,  # ДОБАВЛЕНО для динамических interests
                'user_is_premium': user_is_premium,
                'trust_level': trust_level,
                'current_time': time.time(),
                'last_interaction_time': session_data.get('last_interaction_time', time.time()) if session_data else time.time(),
                # 🎮 Добавляем параметры сложности
                'difficulty_multiplier': difficulty_multiplier,
                'difficulty_max_increase': difficulty_max_increase
            }
            
            # Запускаем анализаторы ПАРАЛЛЕЛЬНО для ускорения
            import asyncio
            step_start = time.time()
            analyzer_results = {}
            
            # Создаём задачи для параллельного выполнения
            tasks = {}
            for analyzer_name, analyzer in self.analyzers.items():
                if analyzer.is_enabled():
                    tasks[analyzer_name] = analyzer.analyze(context)
            
            # Запускаем все задачи параллельно
            if tasks:
                results = await asyncio.gather(*tasks.values(), return_exceptions=True)
                
                # Обрабатываем результаты
                for (analyzer_name, _), result in zip(tasks.items(), results):
                    if isinstance(result, Exception):
                        print(f"❌ [LewdnessManager] Ошибка анализатора {analyzer_name}: {result}", flush=True)
                        analyzer_results[analyzer_name] = 0.0
                    else:
                        analyzer_results[analyzer_name] = result
                        print(f"✅ [LEWDNESS_PERF] Анализатор {analyzer_name}: {result}", flush=True)
            
            print(f"⏱️ [LEWDNESS_PERF] Все анализаторы (параллельно): {time.time() - step_start:.2f}с", flush=True)
                        
            # Если нет результатов анализаторов, возвращаем предыдущий уровень
            if not analyzer_results:
                print("⚠️ [LewdnessManager] Нет результатов анализаторов", flush=True)
                return previous_lewdness
                
            # Вычисляем итоговый результат
            step_start = time.time()
            calculation_details = {}
            if self.calculator:
                result = self.calculator.calculate(analyzer_results, context)
                # Получаем детали вычисления для отладки
                if hasattr(self.calculator, '_last_calculation_details'):
                    calculation_details = self.calculator._last_calculation_details
            else:
                print("❌ [LewdnessManager] Калькулятор не инициализирован", flush=True)
                return previous_lewdness
            
            print(f"⏱️ [LEWDNESS_PERF] Вычисление результата: {time.time() - step_start:.2f}с", flush=True)
                
            # Отладка lewdness вычисления
            try:
                debugger = get_lewdness_debugger()
                debugger.debug_lewdness_calculation(
                    user_message=user_message,
                    context=context,
                    analyzer_results=analyzer_results,
                    final_result=result,
                    calculation_details=calculation_details
                )
            except Exception as e:
                print(f"❌ [LewdnessManager] Ошибка отладки: {e}", flush=True)
                
            # Генерируем причину изменения
            reason_data = self._generate_reason_data(
                analyzer_results, calculation_details, 
                difficulty_multiplier, previous_lewdness, result
            )
            
            # Логируем итоговый результат
            level_name = self.get_level_name(result)
            print(f"🎯 [LewdnessManager] Итоговый результат: {result} ({level_name})", flush=True)
            print(f"📝 [LewdnessManager] Причина: {reason_data.get('summary_ru', 'N/A')}", flush=True)
            print(f"⏱️ [LEWDNESS_PERF] ОБЩЕЕ время calculate_lewdness: {time.time() - calc_start:.2f}с", flush=True)
            
            return result, reason_data
            
        except Exception as e:
            print(f"❌ [LewdnessManager] Критическая ошибка вычисления: {e}", flush=True)
            return previous_lewdness, {'summary_ru': 'Ошибка', 'summary_en': 'Error'}
    
    def get_level_name(self, lewdness_value: int) -> str:
        """
        Возвращает название уровня по значению lewdness.
        
        Args:
            lewdness_value: Значение lewdness
            
        Returns:
            str: Название уровня
        """
        if not self._initialized or not self.config:
            # Используем fallback из конфигурации если возможно
            try:
                config_dir = os.path.join(os.path.dirname(__file__), 'config')
                config_path = os.path.join(config_dir, 'lewdness_config.json')
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                fallback_levels = config_data.get('fallback_levels', {})
                
                for level_name, level_config in fallback_levels.items():
                    min_val = level_config.get('min', 0)
                    max_val = level_config.get('max', 100)
                    if min_val <= lewdness_value <= max_val:
                        return level_name
            except Exception as e:
                print(f"⚠️ Не удалось загрузить fallback уровни: {e}", flush=True)
            
            return 'unknown'
            
        levels = self.config.get('levels', {})
        
        # Если основные уровни недоступны, используем fallback
        if not levels:
            fallback_levels = self.config.get('fallback_levels', {})
            levels = fallback_levels
        
        for level_name, level_config in levels.items():
            min_val = level_config.get('min', 0)
            max_val = level_config.get('max', 100)
            
            if min_val <= lewdness_value <= max_val:
                return level_name
                
        return 'unknown'
    
    def get_level_description(self, lewdness_value: int) -> str:
        """
        Возвращает описание уровня по значению lewdness.
        
        Args:
            lewdness_value: Значение lewdness
            
        Returns:
            str: Описание уровня
        """
        if not self._initialized or not self.config:
            return 'Неизвестный уровень'
            
        levels = self.config.get('levels', {})
        level_name = self.get_level_name(lewdness_value)
        
        if level_name in levels:
            return levels[level_name].get('description', 'Без описания')
            
        return 'Неизвестный уровень'
    
    def get_character_lewdness_instruction(self, character_id: str, lewdness_value: int) -> str:
        """
        Получает инструкцию lewdness для персонажа на основе текущего уровня.
        
        Args:
            character_id: ID персонажа
            lewdness_value: Текущий уровень lewdness
            
        Returns:
            str: Инструкция для персонажа
        """
        try:
            from data_loader import load_characters
            characters = load_characters()
            
            character = None
            for char in characters:
                if char.get('id') == character_id:
                    character = char
                    break
                    
            if not character:
                return ""
                
            # Получаем инструкции lewdness
            lewdness_instructions = character.get('lewdness_instructions', {})
            if not lewdness_instructions:
                # Проверяем старый формат в prompt_parts
                prompt_parts = character.get('prompt_parts', {})
                lewdness_instructions = prompt_parts.get('lewdness_instructions', {})
            
            # Определяем что использовать based на уровне
            if lewdness_value >= 81:
                return lewdness_instructions.get('maximum', '')
            elif lewdness_value >= 61:
                return lewdness_instructions.get('high', '')
            elif lewdness_value >= 41:
                return lewdness_instructions.get('medium', '')
            else:
                return lewdness_instructions.get('low', '')
                
        except Exception as e:
            print(f"❌ [LewdnessManager] Ошибка получения инструкции персонажа: {e}", flush=True)
            return ""
    
    def _generate_reason_data(
        self, analyzer_results: Dict[str, float], calculation_details: Dict[str, Any],
        difficulty_multiplier: float, previous_lewdness: int, new_lewdness: int
    ) -> Dict[str, Any]:
        """Генерирует причину изменения lewdness с переводами из JSON."""
        delta = new_lewdness - previous_lewdness
        text_d = analyzer_results.get('text_analyzer', 0)
        behavior_d = analyzer_results.get('behavior_analyzer', 0)
        scene_d = analyzer_results.get('scene_analyzer', 0)
        pref_d = analyzer_results.get('character_preference_analyzer', 0)
        
        # Собираем ключи причин
        reason_keys = []
        
        if abs(text_d) > 0.5:
            if text_d > 10: reason_keys.append('passionate_message')
            elif text_d > 5: reason_keys.append('flirting')
            elif text_d > 0: reason_keys.append('positive')
            elif text_d < -5: reason_keys.append('cold_rejection')
            elif text_d < 0: reason_keys.append('neutral')
        
        if abs(behavior_d) > 0.5:
            reason_keys.append('interest' if behavior_d > 0 else 'reserved')
        
        if abs(scene_d) > 0.5:
            reason_keys.append('good_setting' if scene_d > 0 else 'bad_setting')
        
        if abs(pref_d) > 0.5:
            reason_keys.append('matched' if pref_d > 0 else 'against')
        
        if difficulty_multiplier != 1.0:
            reason_keys.append('boosted' if difficulty_multiplier > 1 else 'limited')
        
        # Генерируем текст используя загруженные переводы
        if not reason_keys:
            if delta == 0:
                summary_ru = self.reason_translations.get('no_change', {}).get('ru', 'Без изменений')
                summary_en = self.reason_translations.get('no_change', {}).get('en', 'No change')
            else:
                change_ru = self.reason_translations.get('change', {}).get('ru', 'Изменение на')
                change_en = self.reason_translations.get('change', {}).get('en', 'Changed by')
                summary_ru = f"{change_ru} {delta:+d}%"
                summary_en = f"{change_en} {delta:+d}%"
        else:
            parts_ru = [self.reason_translations.get(k, {}).get('ru', k) for k in reason_keys]
            parts_en = [self.reason_translations.get(k, {}).get('en', k) for k in reason_keys]
            summary_ru = f"{' • '.join(parts_ru)} ({delta:+d}%)"
            summary_en = f"{' • '.join(parts_en)} ({delta:+d}%)"
        
        return {
            'analyzer_contributions': {
                'text': round(text_d, 1), 'behavior': round(behavior_d, 1),
                'scene': round(scene_d, 1), 'preference': round(pref_d, 1)
            },
            'difficulty_multiplier': difficulty_multiplier,
            'delta': delta,
            'summary_ru': summary_ru,
            'summary_en': summary_en
        }
    
    def is_initialized(self) -> bool:
        """Проверяет, инициализирована ли система."""
        return self._initialized
