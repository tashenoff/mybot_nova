"""Psychological Profile Manager - центральная точка управления системой"""

from typing import Dict, Any, Optional
import logging

from .calculators.profile_calculator import ProfileCalculator
from .analyzers.trait_analyzer import TraitAnalyzer
from .interpreters.prompt_interpreter import PromptInterpreter

logger = logging.getLogger(__name__)


class PsychologicalProfileManager:
    """
    Центральный менеджер системы психологического профиля.
    
    Координирует работу всех подсистем:
    - Calculator: рассчитывает текущие значения параметров
    - Analyzer: анализирует влияние параметров на поведение
    - Interpreter: переводит параметры в инструкции для промпта
    """
    
    def __init__(self):
        """Инициализация менеджера и всех подсистем"""
        try:
            self.calculator = ProfileCalculator()
            self.analyzer = TraitAnalyzer()
            self.interpreter = PromptInterpreter()
            logger.info("Psychological Profile Manager initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing Psychological Profile Manager: {e}")
            raise
    
    def get_current_state(
        self, 
        character_data: Dict[str, Any], 
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Получает полное текущее психологическое состояние персонажа.
        
        Args:
            character_data: Данные персонажа из character.json
            context: Контекст взаимодействия
                - lewdness: текущий уровень lewdness (0-100)
                - scene_id: ID текущей сцены (опционально)
                
        Returns:
            Словарь с полным состоянием:
            {
                'state': психологические параметры,
                'modulation': влияние на поведение,
                'summary': краткая сводка
            }
        """
        try:
            # Рассчитать психологические параметры
            psychological_state = self.calculator.calculate(character_data, context)
            
            # Проанализировать влияние параметров
            modulation = self.analyzer.analyze(psychological_state, context)
            
            # Создать краткую сводку
            summary = self.interpreter.generate_compact_summary(psychological_state)
            
            return {
                'state': psychological_state,
                'modulation': modulation,
                'summary': summary
            }
        except Exception as e:
            logger.error(f"Error getting current state: {e}")
            # Вернуть дефолтные значения при ошибке
            return self._get_default_state()
    
    def generate_prompt_instructions(
        self, 
        character_data: Dict[str, Any], 
        context: Dict[str, Any]
    ) -> str:
        """
        Генерирует инструкции для промпта на основе психологического профиля.
        
        Args:
            character_data: Данные персонажа из character.json
            context: Контекст взаимодействия
                - lewdness: текущий уровень lewdness (0-100)
                
        Returns:
            Строка с инструкциями для добавления в промпт
        """
        try:
            state_data = self.get_current_state(character_data, context)
            
            # Генерировать архетипный промпт (если архетип указан)
            archetype_prompt = ""
            archetype_id = character_data.get('archetype_id')
            if archetype_id:
                character_name = character_data.get('name', 'персонаж')
                archetype_prompt = self.interpreter.generate_archetype_prompt(
                    archetype_id=archetype_id,
                    character_name=character_name,
                    psychological_state=state_data['state']
                )
            
            # Генерировать инструкции психологического профиля
            instructions = self.interpreter.generate_prompt_section(
                state_data['state'],
                state_data['modulation']
            )
            
            # Добавить поведенческие рекомендации
            behavioral_guideline = self.analyzer.get_behavioral_guideline(state_data['state'])
            if behavioral_guideline:
                instructions += f"\n=== ПОВЕДЕНЧЕСКИЕ РЕКОМЕНДАЦИИ ===\n{behavioral_guideline}\n"
            
            # Объединить архетип + психологический профиль
            full_instructions = archetype_prompt + instructions
            
            return full_instructions
        except Exception as e:
            logger.error(f"Error generating prompt instructions: {e}")
            return ""
    
    def validate_character_profile(self, character_data: Dict[str, Any]) -> bool:
        """
        Валидирует психологический профиль персонажа.
        
        Args:
            character_data: Данные персонажа из character.json
            
        Returns:
            True если профиль валидный, False иначе
        """
        try:
            profile = character_data.get('psychological_profile', {})
            
            # Если профиль отсутствует, это нормально (будут использованы defaults)
            if not profile:
                return True
            
            # Валидация структуры
            is_valid = self.calculator.validate_profile(profile)
            
            if not is_valid:
                logger.warning(f"Invalid psychological profile for character {character_data.get('id', 'unknown')}")
            
            return is_valid
        except Exception as e:
            logger.error(f"Error validating profile: {e}")
            return False
    
    def get_parameter_info(self, parameter_name: str) -> Optional[Dict[str, Any]]:
        """
        Получает информацию о конкретном психологическом параметре.
        
        Args:
            parameter_name: Название параметра (empathy, critical_thinking, etc.)
            
        Returns:
            Словарь с информацией о параметре или None
        """
        try:
            traits = self.calculator.trait_definitions
            return traits.get(parameter_name)
        except Exception as e:
            logger.error(f"Error getting parameter info: {e}")
            return None
    
    def _get_default_state(self) -> Dict[str, Any]:
        """
        Возвращает дефолтное состояние при ошибках.
        
        Returns:
            Словарь с дефолтными значениями
        """
        default_values = {
            'empathy': 50,
            'critical_thinking': 50,
            'manipulativeness': 50,
            'vulnerability': 50
        }
        
        return {
            'state': default_values,
            'modulation': {
                'boundary_awareness': 'medium',
                'communication_style': 'balanced',
                'directness': 'playful',
                'emotional_depth': 'moderate',
                'pacing_modifier': 'moderate',
                'lewdness_style': 'mixed',
                'lewdness_delivery': 'teasing'
            },
            'summary': self.interpreter.generate_compact_summary(default_values)
        }
    
    def get_all_parameters(self) -> Dict[str, Dict[str, Any]]:
        """
        Получает информацию обо всех доступных параметрах.
        
        Returns:
            Словарь с информацией о всех параметрах
        """
        return self.calculator.trait_definitions.copy()
