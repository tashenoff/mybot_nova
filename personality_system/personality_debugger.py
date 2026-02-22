"""
Personality Debugger
Система отладки и логирования для градации личности персонажей.
"""

import logging
import json
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class PersonalityDebugger:
    """Отладчик для системы градации личности."""

    def __init__(self):
        """Инициализация отладчика."""
        self.enabled = True
        self.detailed_logging = True
        self.log_pattern_content = False  # Логировать ли полное содержание паттернов

    def debug_personality_selection(
        self,
        character_id: str,
        lewdness_level: int,
        pattern_found: bool,
        pattern_source: str,
        pattern_preview: str,
        execution_time_ms: float = 0.0
    ):
        """
        Логирование выбора паттерна личности.
        
        Args:
            character_id: ID персонажа
            lewdness_level: Уровень lewdness
            pattern_found: Найден ли паттерн
            pattern_source: Источник паттерна (custom/fallback/legacy)
            pattern_preview: Превью паттерна (первые 100 символов)
            execution_time_ms: Время выполнения в миллисекундах
        """
        if not self.enabled:
            return

        # Определяем диапазон
        range_key = self._get_range_key(lewdness_level)
        emoji = self._get_range_emoji(lewdness_level)
        
        if pattern_found:
            logger.info(
                f"🎭 [PERSONALITY_DEBUG] Character: {character_id}, "
                f"Lewdness: {lewdness_level} {emoji}, "
                f"Range: {range_key}, "
                f"Source: {pattern_source}, "
                f"Time: {execution_time_ms:.1f}ms"
            )
            
            if self.detailed_logging:
                logger.debug(
                    f"📝 [PERSONALITY_PATTERN] {character_id} -> {pattern_preview}"
                )
        else:
            logger.warning(
                f"❌ [PERSONALITY_DEBUG] NO PATTERN FOUND for {character_id} "
                f"at lewdness {lewdness_level} {emoji} (range: {range_key})"
            )

    def debug_pattern_validation(
        self,
        character_id: str,
        validation_result: Dict[str, Any]
    ):
        """
        Логирование результатов валидации паттернов.
        
        Args:
            character_id: ID персонажа
            validation_result: Результат валидации
        """
        if not self.enabled:
            return

        valid = validation_result.get('valid', False)
        errors = validation_result.get('errors', [])
        warnings = validation_result.get('warnings', [])
        missing_ranges = validation_result.get('missing_ranges', [])

        status = "✅ VALID" if valid else "❌ INVALID"
        
        logger.info(
            f"🔍 [PERSONALITY_VALIDATION] Character: {character_id}, "
            f"Status: {status}, "
            f"Errors: {len(errors)}, "
            f"Warnings: {len(warnings)}, "
            f"Missing: {len(missing_ranges)}"
        )

        if self.detailed_logging:
            for error in errors:
                logger.error(f"❌ [VALIDATION_ERROR] {character_id}: {error}")
            
            for warning in warnings:
                logger.warning(f"⚠️ [VALIDATION_WARNING] {character_id}: {warning}")
            
            for missing in missing_ranges:
                logger.warning(f"❓ [MISSING_RANGE] {character_id}: {missing}")

    def debug_system_state(
        self,
        system_enabled: bool,
        active_characters: int,
        total_patterns_loaded: int
    ):
        """
        Логирование состояния системы.
        
        Args:
            system_enabled: Включена ли система
            active_characters: Количество активных персонажей
            total_patterns_loaded: Всего загружено паттернов
        """
        if not self.enabled:
            return

        status = "🟢 ENABLED" if system_enabled else "🔴 DISABLED"
        
        logger.info(
            f"🎛️ [PERSONALITY_SYSTEM] Status: {status}, "
            f"Characters: {active_characters}, "
            f"Patterns: {total_patterns_loaded}"
        )

    def debug_instruction_generation(
        self,
        character_id: str,
        lewdness_level: int,
        instruction_length: int,
        has_behavioral_pattern: bool,
        has_communication_style: bool,
        has_decision_making: bool,
        has_emotional_expression: bool
    ):
        """
        Логирование генерации инструкции.
        
        Args:
            character_id: ID персонажа
            lewdness_level: Уровень lewdness
            instruction_length: Длина сгенерированной инструкции
            has_behavioral_pattern: Есть ли поведенческий паттерн
            has_communication_style: Есть ли стиль общения
            has_decision_making: Есть ли принятие решений
            has_emotional_expression: Есть ли эмоциональное выражение
        """
        if not self.enabled or not self.detailed_logging:
            return

        components = []
        if has_behavioral_pattern:
            components.append("Behavior")
        if has_communication_style:
            components.append("Communication")
        if has_decision_making:
            components.append("Decisions")
        if has_emotional_expression:
            components.append("Emotions")

        components_str = "+".join(components) if components else "None"
        
        logger.debug(
            f"📋 [INSTRUCTION_GEN] {character_id} (L{lewdness_level}): "
            f"Length: {instruction_length}, "
            f"Components: [{components_str}]"
        )

    def debug_character_analysis(
        self,
        character_id: str,
        detected_personality_type: str,
        confidence_score: float,
        analysis_details: Dict[str, Any]
    ):
        """
        Логирование анализа типа личности персонажа.
        
        Args:
            character_id: ID персонажа
            detected_personality_type: Определенный тип личности
            confidence_score: Уровень уверенности (0.0-1.0)
            analysis_details: Детали анализа
        """
        if not self.enabled:
            return

        confidence_emoji = "🎯" if confidence_score > 0.8 else "🤔" if confidence_score > 0.5 else "❓"
        
        logger.info(
            f"🔬 [PERSONALITY_ANALYSIS] {character_id}: "
            f"Type: {detected_personality_type}, "
            f"Confidence: {confidence_score:.2f} {confidence_emoji}"
        )

        if self.detailed_logging and analysis_details:
            for key, value in analysis_details.items():
                logger.debug(f"📊 [ANALYSIS_DETAIL] {character_id}.{key}: {value}")

    def debug_pattern_content(
        self,
        character_id: str,
        range_key: str,
        pattern_content: Dict[str, str]
    ):
        """
        Логирование полного содержания паттерна (только при включенном детальном логировании).
        
        Args:
            character_id: ID персонажа
            range_key: Ключ диапазона
            pattern_content: Содержимое паттерна
        """
        if not self.enabled or not self.log_pattern_content:
            return

        logger.debug(f"📄 [PATTERN_CONTENT] {character_id}.{range_key}:")
        for component, content in pattern_content.items():
            logger.debug(f"  {component}: {content[:200]}...")

    def create_debug_report(
        self,
        character_id: str,
        session_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Создает детальный отчет для отладки.
        
        Args:
            character_id: ID персонажа
            session_data: Данные сессии
            
        Returns:
            Dict: Отчет отладки
        """
        if not self.enabled:
            return {}

        timestamp = datetime.now().isoformat()
        
        report = {
            "timestamp": timestamp,
            "character_id": character_id,
            "personality_system": {
                "enabled": True,
                "detailed_logging": self.detailed_logging,
                "log_pattern_content": self.log_pattern_content
            },
            "session": session_data
        }
        
        if self.detailed_logging:
            logger.debug(f"📊 [DEBUG_REPORT] Generated for {character_id}")
            
        return report

    def _get_range_key(self, lewdness_level: int) -> str:
        """Определяет ключ диапазона по уровню lewdness."""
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

    def _get_range_emoji(self, lewdness_level: int) -> str:
        """Возвращает эмодзи для уровня lewdness."""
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

    def set_enabled(self, enabled: bool):
        """Включает/выключает отладку."""
        self.enabled = enabled
        logger.info(f"🎛️ [PERSONALITY_DEBUG] Debug {'enabled' if enabled else 'disabled'}")

    def set_detailed_logging(self, enabled: bool):
        """Включает/выключает детальное логирование."""
        self.detailed_logging = enabled
        logger.info(f"📝 [PERSONALITY_DEBUG] Detailed logging {'enabled' if enabled else 'disabled'}")

    def set_pattern_content_logging(self, enabled: bool):
        """Включает/выключает логирование содержимого паттернов."""
        self.log_pattern_content = enabled
        logger.info(f"📄 [PERSONALITY_DEBUG] Pattern content logging {'enabled' if enabled else 'disabled'}")


# Глобальный экземпляр для использования в системе
personality_debugger = PersonalityDebugger()


def get_personality_debugger() -> PersonalityDebugger:
    """Возвращает глобальный экземпляр отладчика."""
    return personality_debugger
