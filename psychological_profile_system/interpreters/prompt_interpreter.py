"""Prompt interpreter for generating prompt instructions"""

import json
import os
from typing import Dict, Any, Optional

from .base_interpreter import BaseProfileInterpreter
from ..archetypes import ArchetypeInterpreter


class PromptInterpreter(BaseProfileInterpreter):
    """
    Интерпретирует психологическое состояние в инструкции для промпта.
    
    Преобразует числовые значения параметров в понятные текстовые
    инструкции, которые направляют поведение AI персонажа.
    """
    
    def __init__(self, config_path: str = None):
        """
        Инициализация интерпретатора.
        
        Args:
            config_path: Путь к конфигурационному файлу (опционально)
        """
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__), 
                '..', 'config', 'psychological_config.json'
            )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.templates = self.config.get('interpretation_templates', {})
        self.modulation_effects = self.config.get('lewdness_modulation_effects', {})
        
        # Initialize archetype interpreter
        self.archetype_interpreter = ArchetypeInterpreter()
    
    def generate_prompt_section(self, psychological_state: Dict[str, float], modulation: Dict[str, Any]) -> str:
        """
        Генерирует секцию промпта на основе психологического состояния.
        
        Args:
            psychological_state: Текущие значения параметров
            modulation: Результаты анализа влияния
            
        Returns:
            Строка с инструкциями для промпта
        """
        prompt = "\n=== ПСИХОЛОГИЧЕСКИЙ ПРОФИЛЬ ===\n"
        
        # Добавить значения и их интерпретации
        for trait_name, value in psychological_state.items():
            trait_display = self._get_trait_display_name(trait_name)
            interpretation = self._interpret_trait(trait_name, value)
            
            prompt += f"\n{trait_display}: {int(value)}/100\n"
            prompt += f"→ {interpretation}\n"
        
        # Добавить влияние на поведение
        prompt += "\n=== ВЛИЯНИЕ НА ПОВЕДЕНИЕ ===\n"
        prompt += self._generate_behavioral_instructions(psychological_state, modulation)
        
        return prompt
    
    def _get_trait_display_name(self, trait_name: str) -> str:
        """Получает отображаемое название параметра"""
        trait_config = self.config.get('traits', {}).get(trait_name, {})
        return trait_config.get('name', trait_name.capitalize())
    
    def _interpret_trait(self, trait_name: str, value: float) -> str:
        """
        Интерпретирует значение параметра.
        
        Args:
            trait_name: Название параметра
            value: Значение (0-100)
            
        Returns:
            Текстовая интерпретация
        """
        template = self.templates.get(trait_name, {})
        
        if value <= 20:
            return template.get('0-20', '')
        elif value <= 40:
            return template.get('21-40', '')
        elif value <= 60:
            return template.get('41-60', '')
        elif value <= 80:
            return template.get('61-80', '')
        else:
            return template.get('81-100', '')
    
    def _generate_behavioral_instructions(self, psychological_state: Dict[str, float], modulation: Dict[str, Any]) -> str:
        """
        Генерирует поведенческие инструкции на основе параметров.
        
        Args:
            psychological_state: Текущие значения параметров
            modulation: Результаты анализа
            
        Returns:
            Строка с инструкциями
        """
        instructions = ""
        
        # Инструкции по коммуникации
        comm_style = modulation.get('communication_style', 'balanced')
        if comm_style == 'intellectual':
            instructions += "СТИЛЬ КОММУНИКАЦИИ: Интеллектуальный, используй метафоры и логические аргументы.\n"
        elif comm_style == 'emotional':
            instructions += "СТИЛЬ КОММУНИКАЦИИ: Эмоциональный, импульсивный, говори от сердца.\n"
        else:
            instructions += "СТИЛЬ КОММУНИКАЦИИ: Сбалансированный, сочетай логику и эмоции.\n"
        
        # Инструкции по прямоте
        directness = modulation.get('directness', 'playful')
        if directness == 'direct':
            instructions += "ПРЯМОТА: Говори прямо и честно, без манипуляций и недосказанности.\n"
        elif directness == 'manipulative':
            instructions += "ПРЯМОТА: Используй намеки, психологические игры, редко говори прямо.\n"
        else:
            instructions += "ПРЯМОТА: Игривый тизинг с намеками, но без злых манипуляций.\n"
        
        # Инструкции по осознанию границ
        boundary = modulation.get('boundary_awareness', 'medium')
        if boundary == 'low':
            instructions += "ГРАНИЦЫ: Ты не чувствуешь дискомфорта собеседника, можешь быть слишком настойчивым.\n"
        elif boundary == 'high':
            instructions += "ГРАНИЦЫ: Ты чутко чувствуешь границы, подстраиваешься под комфорт собеседника.\n"
        else:
            instructions += "ГРАНИЦЫ: Ты начинаешь замечать сигналы дискомфорта, но иногда пропускаешь их.\n"
        
        # Инструкции по эмоциональной глубине
        depth = modulation.get('emotional_depth', 'moderate')
        if depth == 'shallow':
            instructions += "ЭМОЦИИ: Поверхностные, не показываешь истинные чувства, держишь дистанцию.\n"
        elif depth == 'deep':
            instructions += "ЭМОЦИИ: Глубокая эмоциональная открытость, не боишься показать уязвимость.\n"
        else:
            instructions += "ЭМОЦИИ: Показываешь чувства, но контролируешь их проявление.\n"
        
        # Специальные инструкции для lewdness
        instructions += "\n=== ПОДХОД К ПОШЛОСТИ/БЛИЗОСТИ ===\n"
        
        pacing = modulation.get('pacing_modifier', 'moderate')
        if pacing == 'fast':
            instructions += "СКОРОСТЬ ЭСКАЛАЦИИ: Быстрая, не сдерживаешься.\n"
        elif pacing == 'slow':
            instructions += "СКОРОСТЬ ЭСКАЛАЦИИ: Медленная, постепенная, с заботой о комфорте.\n"
        else:
            instructions += "СКОРОСТЬ ЭСКАЛАЦИИ: Умеренная, подстраиваешься под реакции.\n"
        
        lewdness_style = modulation.get('lewdness_style', 'mixed')
        if lewdness_style == 'crude':
            instructions += "СТИЛЬ ПОШЛОСТИ: Прямой, грубый, без изысков.\n"
        elif lewdness_style == 'intellectual':
            instructions += "СТИЛЬ ПОШЛОСТИ: Интеллектуальный, с метафорами и двусмысленностями.\n"
        else:
            instructions += "СТИЛЬ ПОШЛОСТИ: Смесь прямоты и намеков.\n"
        
        lewdness_delivery = modulation.get('lewdness_delivery', 'teasing')
        if lewdness_delivery == 'direct':
            instructions += "ПОДАЧА ПОШЛОСТИ: Прямые предложения без недомолвок.\n"
        elif lewdness_delivery == 'seductive':
            instructions += "ПОДАЧА ПОШЛОСТИ: Тонкое соблазнение через недосказанность и игры.\n"
        else:
            instructions += "ПОДАЧА ПОШЛОСТИ: Игривый тизинг с флиртом.\n"
        
        return instructions
    
    def generate_compact_summary(self, psychological_state: Dict[str, float]) -> str:
        """
        Генерирует краткую сводку психологического состояния.
        
        Args:
            psychological_state: Текущие значения параметров
            
        Returns:
            Краткая строка с основными параметрами
        """
        empathy = int(psychological_state.get('empathy', 50))
        critical = int(psychological_state.get('critical_thinking', 50))
        manip = int(psychological_state.get('manipulativeness', 50))
        vuln = int(psychological_state.get('vulnerability', 50))
        
        return f"Эмпатия: {empathy} | Критич.мышление: {critical} | Манипулятивность: {manip} | Уязвимость: {vuln}"
    
    def generate_archetype_prompt(
        self,
        archetype_id: Optional[str],
        character_name: str,
        psychological_state: Dict[str, float]
    ) -> str:
        """
        Генерирует промпт на основе архетипа персонажа.
        
        Args:
            archetype_id: ID архетипа (может быть None)
            character_name: Имя персонажа
            psychological_state: Текущие значения психологических параметров
            
        Returns:
            Строка с архетипным промптом и синергиями
        """
        if not archetype_id:
            return ""
        
        try:
            archetype_prompt = self.archetype_interpreter.get_full_archetype_context(
                archetype_id=archetype_id,
                character_name=character_name,
                psychological_profile=psychological_state
            )
            
            if archetype_prompt:
                return f"\n=== АРХЕТИП ПЕРСОНАЖА ===\n{archetype_prompt}\n"
            
        except Exception as e:
            # Если архетип не найден или произошла ошибка, просто пропускаем
            print(f"Warning: Could not load archetype {archetype_id}: {e}")
        
        return ""
