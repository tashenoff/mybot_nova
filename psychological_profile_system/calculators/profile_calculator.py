"""Profile calculator for calculating psychological parameters"""

import json
import os
from typing import Dict, Any

from .base_calculator import BaseProfileCalculator


class ProfileCalculator(BaseProfileCalculator):
    """
    Рассчитывает психологические параметры персонажа на основе lewdness и других факторов.
    
    Поддерживает:
    - Статичные параметры (константные значения)
    - Динамические параметры (изменяются с lewdness через progression)
    - Базовые значения по умолчанию
    """
    
    def __init__(self, config_path: str = None):
        """
        Инициализация калькулятора.
        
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
        
        self.trait_definitions = self.config.get('traits', {})
    
    def calculate(self, character_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, float]:
        """
        Рассчитывает текущие психологические параметры персонажа.
        
        Args:
            character_data: Данные персонажа из character.json
            context: Контекст взаимодействия
                - lewdness: текущий уровень lewdness (0-100)
                - scene_id: ID текущей сцены (опционально)
                
        Returns:
            Словарь с текущими значениями психологических параметров
        """
        current_lewdness = context.get('lewdness', 0)
        profile = character_data.get('psychological_profile', {})
        
        # Если профиль не определен, вернуть значения по умолчанию
        if not profile:
            return self._get_default_values()
        
        result = {}
        
        for trait_name in ['empathy', 'critical_thinking', 'manipulativeness', 'vulnerability']:
            trait_config = profile.get(trait_name, {})
            
            # Если параметр константный (не меняется)
            if trait_config.get('constant', False):
                result[trait_name] = trait_config.get('base', self._get_trait_default(trait_name))
                continue
            
            # Если есть progression (изменение по lewdness)
            if 'progression' in trait_config:
                result[trait_name] = self._calculate_from_progression(
                    trait_config['progression'], 
                    current_lewdness
                )
            else:
                # Базовое значение или default из конфига
                result[trait_name] = trait_config.get('base', self._get_trait_default(trait_name))
        
        return result
    
    def _calculate_from_progression(self, progression: Dict[str, int], lewdness: int) -> float:
        """
        Рассчитывает значение параметра на основе lewdness из progression.
        
        Args:
            progression: Словарь с диапазонами lewdness и значениями
            lewdness: Текущий уровень lewdness
            
        Returns:
            Значение параметра для текущего lewdness
        """
        lewdness_range = self._get_lewdness_range(lewdness)
        return progression.get(lewdness_range, 50)
    
    def _get_trait_default(self, trait_name: str) -> float:
        """
        Получает значение по умолчанию для параметра из конфига.
        
        Args:
            trait_name: Название параметра
            
        Returns:
            Значение по умолчанию
        """
        trait_def = self.trait_definitions.get(trait_name, {})
        return trait_def.get('default', 50)
    
    def _get_default_values(self) -> Dict[str, float]:
        """
        Возвращает все параметры со значениями по умолчанию.
        
        Returns:
            Словарь со значениями по умолчанию для всех параметров
        """
        return {
            trait_name: trait_data.get('default', 50)
            for trait_name, trait_data in self.trait_definitions.items()
        }
    
    def validate_profile(self, profile: Dict[str, Any]) -> bool:
        """
        Валидирует психологический профиль персонажа.
        
        Args:
            profile: Психологический профиль из character.json
            
        Returns:
            True если профиль валидный, False иначе
        """
        for trait_name, trait_config in profile.items():
            # Проверка, что trait существует в конфиге
            if trait_name not in self.trait_definitions:
                return False
            
            # Если есть progression, проверяем его структуру
            if 'progression' in trait_config:
                progression = trait_config['progression']
                required_ranges = ['0-20', '21-40', '41-60', '61-80', '81-100']
                
                for range_key in required_ranges:
                    if range_key not in progression:
                        return False
                    
                    value = progression[range_key]
                    if not isinstance(value, (int, float)) or value < 0 or value > 100:
                        return False
            
            # Если есть base, проверяем значение
            if 'base' in trait_config:
                base = trait_config['base']
                if not isinstance(base, (int, float)) or base < 0 or base > 100:
                    return False
        
        return True
