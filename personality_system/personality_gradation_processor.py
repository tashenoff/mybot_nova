"""
Personality Gradation Processor
Отдельный модуль для управления градацией поведения персонажей в зависимости от уровня lewdness.
"""

import logging
import time
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Импортируем debugger для автоматического логирования
try:
    from .personality_debugger import personality_debugger
except ImportError:
    personality_debugger = None


class PersonalityGradationProcessor:
    """
    Процессор для обработки градации личности персонажей на основе lewdness уровня.
    
    Использует паттерны поведения, заданные в профиле персонажа, включая fallback шаблоны.
    """

    def __init__(self):
        """Инициализация процессора."""
        self.enabled = True

    def get_lewdness_range(self, lewdness_level: int) -> str:
        """
        Определяет диапазон lewdness для поиска паттерна.
        
        Args:
            lewdness_level: Уровень lewdness (0-100)
            
        Returns:
            str: Ключ диапазона ('lewdness_0_20', 'lewdness_21_40', etc.)
        """
        if lewdness_level <= 20:
            return 'lewdness_0_20'
        elif lewdness_level <= 40:
            return 'lewdness_21_40'
        elif lewdness_level <= 60:
            return 'lewdness_41_60'
        elif lewdness_level <= 80:
            return 'lewdness_61_80'
        else:
            return 'lewdness_81_100'

    def get_personality_pattern(
        self, 
        character: Dict[str, Any], 
        lewdness_level: int
    ) -> Optional[str]:
        """
        Получает инструкцию поведения для персонажа на основе уровня lewdness.
        
        Args:
            character: Данные персонажа
            lewdness_level: Уровень lewdness (0-100)
            
        Returns:
            Optional[str]: Инструкция поведения или None если не найдена
        """
        start_time = time.time()
        character_id = character.get('id', 'unknown')
        
        try:
            # Проверяем включена ли система для персонажа
            if not self._is_enabled_for_character(character):
                if personality_debugger:
                    personality_debugger.debug_personality_selection(
                        character_id, lewdness_level, False, "disabled", 
                        "System disabled for character"
                    )
                logger.info(f"🎭 [PERSONALITY_GRADATION] System disabled for {character_id}")
                return None

            range_key = self.get_lewdness_range(lewdness_level)
            pattern_source = "none"
            instruction = None
            
            # Проверяем есть ли кастомные паттерны в персонаже
            custom_patterns = character.get('personality_gradation_patterns', {})
            
            if custom_patterns and range_key in custom_patterns:
                pattern = custom_patterns[range_key]
                pattern_source = "custom"
                instruction = self._build_instruction_from_pattern(pattern, lewdness_level)
                
                # Логирование с эмодзи и деталями
                emoji = self._get_range_emoji(lewdness_level)
                behavioral_preview = pattern.get('behavioral_pattern', '')[:80] + "..." if len(pattern.get('behavioral_pattern', '')) > 80 else pattern.get('behavioral_pattern', '')
                print(f"🎭 [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> CUSTOM pattern")
                print(f"📝 [BEHAVIOR_CHANGE] {behavioral_preview}")
                logger.info(f"🎭 [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> CUSTOM pattern")
                
            elif character.get('personality_fallback_patterns', {}).get(range_key):
                # Проверяем есть ли fallback паттерны в персонаже
                fallback_patterns = character.get('personality_fallback_patterns', {})
                pattern = fallback_patterns[range_key]
                pattern_source = "fallback"
                instruction = self._build_instruction_from_pattern(pattern, lewdness_level)
                
                # Логирование с эмодзи и деталями  
                emoji = self._get_range_emoji(lewdness_level)
                behavioral_preview = pattern.get('behavioral_pattern', '')[:80] + "..." if len(pattern.get('behavioral_pattern', '')) > 80 else pattern.get('behavioral_pattern', '')
                print(f"🎭 [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> FALLBACK pattern")
                print(f"📝 [BEHAVIOR_CHANGE] {behavioral_preview}")
                logger.info(f"🎭 [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> FALLBACK pattern")
            
            if instruction:
                # Успешное получение паттерна
                execution_time = (time.time() - start_time) * 1000
                preview = instruction[:100].replace('\n', ' ') + "..." if len(instruction) > 100 else instruction.replace('\n', ' ')
                
                if personality_debugger:
                    personality_debugger.debug_personality_selection(
                        character_id, lewdness_level, True, pattern_source, 
                        preview, execution_time
                    )
                
                return instruction
            
            # Если паттернов нет, возвращаем None
            emoji = self._get_range_emoji(lewdness_level)
            print(f"❌ [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> NO PATTERNS FOUND")
            logger.warning(f"❌ [PERSONALITY_GRADATION] {character_id} -> {emoji} Level {lewdness_level} -> NO PATTERNS FOUND")
            
            if personality_debugger:
                personality_debugger.debug_personality_selection(
                    character_id, lewdness_level, False, "none", 
                    "No patterns found"
                )
            
            return None
            
        except Exception as e:
            logger.error(f"❌ [PERSONALITY_GRADATION] ERROR for {character_id} at level {lewdness_level}: {e}")
            return None

    def _get_range_emoji(self, lewdness_level: int) -> str:
        """Возвращает эмодзи для уровня lewdness, используя lewdness_manager для консистентности."""
        try:
            # Используем lewdness_manager для получения консистентного эмодзи
            from lewdness_system import lewdness_manager
            emoji = lewdness_manager.get_level_name(lewdness_level)
            return emoji if emoji != 'unknown' else '😇'
        except Exception as e:
            logger.warning(f"Не удалось получить эмодзи из lewdness_manager: {e}")
            # Fallback к старой логике если lewdness_manager недоступен
            if lewdness_level <= 20:
                return '😇'
            elif lewdness_level <= 40:
                return '😉'
            elif lewdness_level <= 60:
                return '💕'
            elif lewdness_level <= 80:
                return '🔥'
            else:
                return '🍑'

    def _build_instruction_from_pattern(self, pattern: Dict[str, str], lewdness_level: int = 0) -> str:
        """
        Собирает финальную инструкцию из паттерна.
        
        Args:
            pattern: Паттерн поведения
            lewdness_level: Уровень lewdness для маркера
            
        Returns:
            str: Сформированная инструкция
        """
        instruction_parts = []
        
        # Основной паттерн поведения
        behavioral_pattern = pattern.get('behavioral_pattern', '')
        if behavioral_pattern:
            instruction_parts.append(behavioral_pattern)
        
        # Стиль общения
        communication_style = pattern.get('communication_style', '')
        if communication_style:
            instruction_parts.append(f"Стиль общения: {communication_style}")
        
        # Принятие решений
        decision_making = pattern.get('decision_making', '')
        if decision_making:
            instruction_parts.append(f"Принятие решений: {decision_making}")
        
        # Выражение эмоций
        emotional_expression = pattern.get('emotional_expression', '')
        if emotional_expression:
            instruction_parts.append(f"Эмоциональное выражение: {emotional_expression}")
        
        # ИСПРАВЛЕНИЕ: Добавляем interests и dislikes
        interests = pattern.get('interests', '')
        if interests:
            instruction_parts.append(f"Что тебе интересно на этом уровне: {interests}")
        
        dislikes = pattern.get('dislikes', '')
        if dislikes:
            instruction_parts.append(f"Что тебе НЕ нравится на этом уровне: {dislikes}")
        
        final_instruction = '\n\n'.join(instruction_parts)
        
        return final_instruction

    def _is_enabled_for_character(self, character: Dict[str, Any]) -> bool:
        """
        Проверяет, включена ли система градации для персонажа.
        
        Args:
            character: Данные персонажа
            
        Returns:
            bool: True если система включена
        """
        # Проверяем глобальную настройку
        if not self.enabled:
            return False
        
        # Проверяем настройку персонажа
        character_enabled = character.get('personality_gradation_enabled', True)
        if not character_enabled:
            return False
        
        # Проверяем есть ли хотя бы какие-то паттерны
        has_custom_patterns = bool(character.get('personality_gradation_patterns'))
        has_fallback_patterns = bool(character.get('personality_fallback_patterns'))
        
        return has_custom_patterns or has_fallback_patterns

    def get_available_ranges(self) -> list:
        """
        Возвращает список доступных диапазонов lewdness.
        
        Returns:
            list: Список ключей диапазонов
        """
        return [
            'lewdness_0_20',
            'lewdness_21_40', 
            'lewdness_41_60',
            'lewdness_61_80',
            'lewdness_81_100'
        ]

    def get_range_description(self, range_key: str) -> str:
        """
        Возвращает описание диапазона lewdness.
        
        Args:
            range_key: Ключ диапазона
            
        Returns:
            str: Описание диапазона
        """
        descriptions = {
            'lewdness_0_20': '😇 Невинное общение (0-20)',
            'lewdness_21_40': '😉 Легкий флирт, намеки (21-40)',
            'lewdness_41_60': '💕 Романтические темы (41-60)',
            'lewdness_61_80': '🔥 Откровенные разговоры (61-80)',
            'lewdness_81_100': '🍑 Максимальная пошлость (81-100)'
        }
        return descriptions.get(range_key, 'Неизвестный диапазон')

    def validate_character_patterns(self, character: Dict[str, Any]) -> Dict[str, Any]:
        """
        Проверяет корректность паттернов в персонаже.
        
        Args:
            character: Данные персонажа
            
        Returns:
            Dict[str, Any]: Результат валидации с ошибками и предупреждениями
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'missing_ranges': []
        }
        
        custom_patterns = character.get('personality_gradation_patterns', {})
        fallback_patterns = character.get('personality_fallback_patterns', {})
        
        all_ranges = self.get_available_ranges()
        
        # Проверяем кастомные паттерны
        if custom_patterns:
            for range_key in all_ranges:
                if range_key not in custom_patterns:
                    result['missing_ranges'].append(range_key)
            
            for range_key, pattern in custom_patterns.items():
                if range_key not in all_ranges:
                    result['errors'].append(f"Неизвестный диапазон в кастомных паттернах: {range_key}")
                
                if not isinstance(pattern, dict):
                    result['errors'].append(f"Паттерн {range_key} должен быть словарем")
                    continue
                
                required_fields = ['behavioral_pattern']
                for field in required_fields:
                    if not pattern.get(field):
                        result['warnings'].append(f"Отсутствует обязательное поле '{field}' в паттерне {range_key}")
        
        # Проверяем fallback паттерны
        if fallback_patterns:
            for range_key in all_ranges:
                if range_key not in fallback_patterns and range_key not in custom_patterns:
                    result['missing_ranges'].append(range_key)
        
        # Если нет ни кастомных, ни fallback паттернов
        if not custom_patterns and not fallback_patterns:
            result['errors'].append("Отсутствуют паттерны поведения (нужны personality_gradation_patterns или personality_fallback_patterns)")
        
        if result['errors']:
            result['valid'] = False
        
        return result

    def set_enabled(self, enabled: bool):
        """
        Включает или выключает систему градации.
        
        Args:
            enabled: Новое состояние системы
        """
        self.enabled = enabled
        logger.info(f"[PERSONALITY_GRADATION] System {'enabled' if enabled else 'disabled'}")


# Глобальный экземпляр
personality_gradation_processor = PersonalityGradationProcessor()
