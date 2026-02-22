"""
Взвешенный калькулятор lewdness.
Комбинирует результаты анализаторов с учетом весов из конфигурации.
"""

import logging
import json
import os
from typing import Dict, Any
from .base_calculator import LewdnessCalculator

logger = logging.getLogger(__name__)


class WeightedCalculator(LewdnessCalculator):
    """
    Взвешенный калькулятор для вычисления итогового уровня lewdness.
    Использует веса из конфигурации для комбинирования результатов разных анализаторов.
    """
    
    def __init__(self, config: Dict[str, Any], weights: Dict[str, Any]):
        """Инициализация калькулятора с config и weights."""
        super().__init__(config, weights)
        self._difficulty_config = None
        self._load_difficulty_config()
    
    def _load_difficulty_config(self):
        """Загружает конфигурацию системы сложности."""
        try:
            config_path = os.path.join(
                os.path.dirname(__file__), 
                '..', 'config', 'difficulty_config.json'
            )
            
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    self._difficulty_config = json.load(f)
                logger.info("📊 [DifficultySystem] Конфигурация загружена")
            else:
                logger.warning(f"⚠️ [DifficultySystem] Конфиг не найден: {config_path}")
                self._difficulty_config = None
        except Exception as e:
            logger.error(f"❌ [DifficultySystem] Ошибка загрузки конфига: {e}")
            self._difficulty_config = None
    
    async def _get_difficulty_multiplier(self, user_id: int, character_id: str) -> float:
        """
        Получает множитель сложности для пользователя и персонажа.
        
        Returns:
            float: Множитель (0.6 для hard, 1.0 для normal, 1.8 для easy)
        """
        if not self._difficulty_config:
            return 1.0
        
        try:
            # Импортируем здесь, чтобы избежать циклических зависимостей
            from database import get_user_difficulty
            
            difficulty_level = await get_user_difficulty(user_id, character_id)
            
            levels_config = self._difficulty_config.get('levels', {})
            level_config = levels_config.get(difficulty_level, {})
            
            multiplier = level_config.get('multiplier', 1.0)
            
            logger.info(f"🎮 [DifficultySystem] Уровень: {difficulty_level}, множитель: {multiplier}x")
            
            return multiplier
            
        except Exception as e:
            logger.error(f"❌ [DifficultySystem] Ошибка получения множителя: {e}")
            return 1.0
    
    async def _get_difficulty_max_increase(self, user_id: int, character_id: str) -> int:
        """
        Получает максимальный прирост lewdness за сообщение для текущей сложности.
        
        Returns:
            int: Максимальный прирост (3 для hard, 4 для normal, 8 для easy)
        """
        if not self._difficulty_config:
            return 4
        
        try:
            from database import get_user_difficulty
            
            difficulty_level = await get_user_difficulty(user_id, character_id)
            
            levels_config = self._difficulty_config.get('levels', {})
            level_config = levels_config.get(difficulty_level, {})
            
            max_increase = level_config.get('max_increase', 4)
            
            return max_increase
            
        except Exception as e:
            logger.error(f"❌ [DifficultySystem] Ошибка получения max_increase: {e}")
            return 4
    
    def calculate(self, analyzer_results: Dict[str, float], context: Dict[str, Any]) -> int:
        """
        НАКОПИТЕЛЬНАЯ ЛОГИКА: добавляет дельты анализаторов к предыдущему уровню.
        
        Args:
            analyzer_results: Дельты от анализаторов (-20 до +20)
            context: Контекст вычисления
            
        Returns:
            int: Накопленный уровень lewdness от 0 до 100
        """
        try:
            # Получаем предыдущий накопленный уровень
            previous_lewdness = context.get('previous_lewdness', 0)
            
            print(f"\n{'='*60}")
            print(f"🔢 [LEWDNESS CALC] Предыдущий lewdness: {previous_lewdness}")
            
            # Получаем веса анализаторов
            analyzer_weights = self.weights.get('analyzer_weights', {})
            
            # Вычисляем суммарную дельту от всех анализаторов
            total_delta = 0.0
            total_weight = 0.0
            
            analyzer_details = {}
            
            print(f"📊 [ANALYZERS] Результаты анализаторов:")
            
            for analyzer_name, delta in analyzer_results.items():
                if analyzer_name in analyzer_weights:
                    weight = analyzer_weights[analyzer_name]
                    weighted_delta = delta * weight
                    total_delta += weighted_delta
                    total_weight += weight
                    
                    analyzer_details[analyzer_name] = {
                        'delta': delta,
                        'weight': weight,
                        'weighted_delta': weighted_delta
                    }
                    print(f"  └─ {analyzer_name}: delta={delta:+.2f}, вес={weight:.2f}, взвешенная={weighted_delta:+.2f}")
            
            # Нормализуем дельту
            if total_weight > 0:
                normalized_delta = total_delta / total_weight
            else:
                normalized_delta = 0.0
            
            print(f"📐 [NORMALIZED] Нормализованная дельта: {normalized_delta:+.2f}")
            
            # 🎮 ПРИМЕНЯЕМ МНОЖИТЕЛЬ СЛОЖНОСТИ
            difficulty_multiplier = context.get('difficulty_multiplier', 1.0)
            if difficulty_multiplier != 1.0:
                original_delta = normalized_delta
                normalized_delta = normalized_delta * difficulty_multiplier
                print(f"🎮 [DIFFICULTY] Дельта {original_delta:+.2f} × {difficulty_multiplier} = {normalized_delta:+.2f}")
            else:
                print(f"🎮 [DIFFICULTY] Множитель: {difficulty_multiplier} (без изменений)")
                
            # НАКОПЛЕНИЕ: добавляем дельту к предыдущему уровню
            accumulated_lewdness = previous_lewdness + normalized_delta
            print(f"➕ [ACCUMULATION] {previous_lewdness} + {normalized_delta:+.2f} = {accumulated_lewdness:.2f}")
            
            # 🎯 ОГРАНИЧЕНИЕ МАКСИМАЛЬНОГО ПРИРОСТА (зависит от сложности)
            MAX_LEWDNESS_INCREASE = context.get('difficulty_max_increase', 4)
            print(f"🎯 [MAX_INCREASE] Лимит прироста: +{MAX_LEWDNESS_INCREASE}")
            if accumulated_lewdness > previous_lewdness + MAX_LEWDNESS_INCREASE:
                old_value = accumulated_lewdness
                accumulated_lewdness = previous_lewdness + MAX_LEWDNESS_INCREASE
                print(f"⚠️ [LIMIT] Ограничен прирост: {old_value:.2f} → {accumulated_lewdness:.2f}")
            
            # Применяем дополнительные модификаторы
            modified_lewdness = self._apply_modifiers(accumulated_lewdness, context, normalized_delta)
            print(f"🔧 [MODIFIERS] После модификаторов: {modified_lewdness:.2f}")
            
            # Ограничиваем диапазон 0-100
            result_int = max(0, min(100, int(round(modified_lewdness))))
            
            # Применяем лимиты пользователя
            limited_result = self.apply_limits(result_int, context)
            
            # Применяем затухание по времени
            final_result = self.apply_decay(limited_result, context)
            
            print(f"✅ [FINAL] Итоговый lewdness: {final_result}")
            print(f"{'='*60}\n")
            
            # Логируем накопление
            calculation_details = {
                'previous_lewdness': previous_lewdness,
                'analyzer_details': analyzer_details,
                'total_delta': total_delta,
                'normalized_delta': normalized_delta,
                'accumulated': accumulated_lewdness,
                'modified_lewdness': modified_lewdness,
                'limited_result': limited_result,
                'final_result': final_result
            }
            
            # Сохраняем детали для отладки
            self._last_calculation_details = calculation_details
            
            self.log_calculation(analyzer_results, final_result, context, calculation_details)
            
            # Лог накопления
            if abs(normalized_delta) > 0.1:
                logger.info(f"🔄 [ACCUMULATION] {previous_lewdness} + {normalized_delta:+.1f} = {final_result}")
            
            return final_result
            
        except Exception as e:
            logger.error(f"❌ [WeightedCalculator] Ошибка вычисления: {e}")
            # Возвращаем предыдущий уровень в случае ошибки
            return context.get('previous_lewdness', 0)
    
    def _apply_smoothing(self, current_lewdness: float, previous_lewdness: int, context: Dict[str, Any]) -> float:
        """
        Применяет сглаживание между текущим и предыдущим уровнем.
        
        Args:
            current_lewdness: Текущий вычисленный уровень
            previous_lewdness: Предыдущий уровень
            context: Контекст
            
        Returns:
            float: Сглаженный уровень
        """
        # Если это первое вычисление, возвращаем текущий
        if previous_lewdness == 0:
            return current_lewdness
            
        # Получаем коэффициенты сглаживания
        smoothing_factor = 0.7  # 70% текущий, 30% предыдущий
        
        # Если уровень сильно растет, ограничиваем скорость роста
        max_increase_per_message = 15
        if current_lewdness > previous_lewdness + max_increase_per_message:
            current_lewdness = previous_lewdness + max_increase_per_message
            
        # Если уровень падает, позволяем более быстрое снижение
        max_decrease_per_message = 25
        if current_lewdness < previous_lewdness - max_decrease_per_message:
            current_lewdness = previous_lewdness - max_decrease_per_message
            
        # Применяем сглаживание
        smoothed = current_lewdness * smoothing_factor + previous_lewdness * (1 - smoothing_factor)
        
        return smoothed
    
    def _apply_modifiers(self, base_lewdness: float, context: Dict[str, Any], delta: float = 0.0) -> float:
        """
        Применяет дополнительные модификаторы к базовому уровню.
        
        Args:
            base_lewdness: Базовый уровень lewdness
            context: Контекст с дополнительными данными
            delta: Дельта изменения для дополнительной логики
            
        Returns:
            float: Модифицированный уровень
        """
        modified_lewdness = base_lewdness
        
        # Модификатор доверия
        trust_bonus = self._calculate_trust_modifier(context)
        modified_lewdness += trust_bonus
        
        # Модификатор длительности сессии
        session_bonus = self._calculate_session_modifier(context)
        modified_lewdness += session_bonus
        
        # Модификатор персонажа
        character_modifier = self._calculate_character_modifier(context)
        modified_lewdness += character_modifier
        
        return modified_lewdness
    
    def _calculate_trust_modifier(self, context: Dict[str, Any]) -> float:
        """
        Вычисляет модификатор доверия.
        ИСПРАВЛЕНО: НЕ добавляет бонус автоматически!
        
        Returns:
            float: Бонус/штраф за уровень доверия (0.0)
        """
        # ОТКЛЮЧЕНО: Уровень доверия НЕ должен автоматически повышать lewdness
        # Lewdness должен зависеть только от контента сообщений
        
        return 0.0
    
    def _calculate_session_modifier(self, context: Dict[str, Any]) -> float:
        """
        Вычисляет модификатор сессии.
        ИСПРАВЛЕНО: НЕ добавляет бонус просто за количество сообщений!
        
        Returns:
            float: Бонус за активность в сессии (0.0)
        """
        # ОТКЛЮЧЕНО: Количество сообщений НЕ должно автоматически повышать lewdness
        # Lewdness должен зависеть только от контента сообщений
        
        return 0.0
    
    def _calculate_character_modifier(self, context: Dict[str, Any]) -> float:
        """
        Вычисляет модификатор персонажа.
        ИСПРАВЛЕНО: lewdness_base_level применяется только в первом сообщении сцены!
        
        Returns:
            float: Модификатор на основе настроек персонажа
        """
        character_id = context.get('character_id')
        scene_id = context.get('scene_id')
        
        if not character_id or not scene_id:
            return 0.0
        
        # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: lewdness_base_level это БАЗОВЫЙ уровень для сцены,
        # а не бонус к каждому сообщению. Применяем только когда previous_lewdness = 0
        # или когда первое сообщение в сцене
        previous_lewdness = context.get('previous_lewdness', 0)
        session_data = context.get('session_data', {})
        message_count = session_data.get('message_count', 0)
        
        # Применяем character modifier только если:
        # 1. Это первое сообщение в сцене (message_count = 1)
        # 2. И это не простое приветствие
        if message_count != 1:
            return 0.0  # Не первое сообщение - не применяем
            
        # Проверяем, простое ли это сообщение
        user_message = context.get('user_message', '').strip().lower()
        if len(user_message) < 15 and user_message.count(' ') < 2:
            return 0.0  # Простые сообщения не активируют базовый уровень сцены
            
        try:
            # Загружаем данные персонажа  
            from data_loader import load_characters
            characters = load_characters()
            
            character = None
            for char in characters:
                if char.get('id') == character_id:
                    character = char
                    break
                    
            if not character:
                return 0.0
                
            # Проверяем scene_variants для базового уровня lewdness
            scene_variants = character.get('scene_variants', {})
            if scene_id in scene_variants:
                variant = scene_variants[scene_id]
                base_level = variant.get('personality_override', {}).get('lewdness_base_level', 0)
                
                # Конвертируем базовый уровень в модификатор
                if base_level > 0:
                    return min(base_level / 10, 10.0)  # Максимум +10 от персонажа
                    
        except Exception as e:
            logger.error(f"❌ [WeightedCalculator] Ошибка модификатора персонажа: {e}")
            
        return 0.0
