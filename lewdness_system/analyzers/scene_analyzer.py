"""
Анализатор сцены для определения контекстного уровня пошлости.
Анализирует тип сцены, её настройки и контекст.
"""

import logging
import time
import sys
from typing import Dict, Any
from .base_analyzer import LewdnessAnalyzer

logger = logging.getLogger(__name__)


class SceneAnalyzer(LewdnessAnalyzer):
    """
    Анализирует контекст сцены для определения базового уровня пошлости:
    - Тип сцены (взрослая/обычная)
    - Настройки доступа (премиум/бесплатная)
    - Контекстуальные элементы сцены
    """
    
    async def analyze(self, context: Dict[str, Any]) -> float:
        """
        Анализирует контекст сцены.
        ИЗМЕНЕНО: Возвращает дельту для первого сообщения в сцене.
        
        Returns:
            float: Дельта lewdness от сцены (-5 до +15)
        """
        start_time = time.time()
        
        if not self.is_enabled():
            print(f"🔍 [SceneAnalyzer] ОТКЛЮЧЕН (enabled=False)", file=sys.stderr, flush=True)
            return 0.0
        
        print(f"🔍 [SceneAnalyzer] ЗАПУЩЕН для scene_id={context.get('scene_id')}", file=sys.stderr, flush=True)
            
        try:
            scene_id = context.get('scene_id')
            if not scene_id:
                return 0.0
                
            # Проверяем, это первое сообщение в сцене?
            session_data = context.get('session_data', {})
            message_count = session_data.get('message_count', 0)
            
            # Дельту от сцены применяем только в начале
            if message_count > 5:
                return 0.0  # После 5 сообщений сцена не влияет на дельту
                
            # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: сцена должна УСИЛИВАТЬ контент, а не создавать его
            # Проверяем, есть ли уже интимный контент в сообщении через другие анализаторы
            user_message = context.get('user_message', '')
            
            # Для простых приветствий и нейтральных сообщений - не применяем бонус сцены
            # Сцена влияет только когда есть реальный интимный контент
            simple_message = (
                len(user_message.strip()) < 20 and  # Короткое сообщение
                not any(char in user_message.lower() for char in ['?', '!', '.', '…']) or  # Простая структура
                user_message.strip().count(' ') < 2  # Мало слов
            )
            
            if simple_message:
                return 0.0  # Простые сообщения не получают бонус от сцены
                
            # Загружаем данные сцены
            scene_data = self._load_scene_data(scene_id)
            if not scene_data:
                return 0.0
            
            # Анализируем контент сцены для дельты
            scene_lewdness_delta = self._calculate_scene_delta(scene_data, context)
            
            # Ограничиваем дельту
            result = max(-5.0, min(15.0, scene_lewdness_delta))
            
            # Вычисляем время выполнения
            elapsed_time = time.time() - start_time
            
            # Логируем результат
            print(f"🔍 [SceneAnalyzer] ПРИМЕНЁН: delta={result:+.1f}, время={elapsed_time:.4f}с", file=sys.stderr, flush=True)
            
            self.log_analysis(context, result, {
                'scene_id': scene_id,
                'message_count': message_count,
                'scene_delta': scene_lewdness_delta,
                'is_early_message': message_count <= 5,
                'execution_time': elapsed_time
            })
            
            return result
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            print(f"❌ [SceneAnalyzer] ОШИБКА: {e}, время={elapsed_time:.4f}с", file=sys.stderr, flush=True)
            logger.error(f"❌ [SceneAnalyzer] Ошибка анализа: {e}")
            return 0.0
    
    def _load_scene_data(self, scene_id: str) -> Dict[str, Any]:
        """
        Загружает данные сцены по ID.
        
        Args:
            scene_id: ID сцены
            
        Returns:
            Dict с данными сцены или None
        """
        try:
            from data_loader import load_scenes
            scenes = load_scenes()
            
            for scene in scenes:
                if scene.get('id') == scene_id:
                    return scene
                    
        except Exception as e:
            logger.error(f"❌ [SceneAnalyzer] Ошибка загрузки сцены {scene_id}: {e}")
            
        return {}
    
    def _analyze_adult_content(self, scene_data: Dict[str, Any]) -> float:
        """
        Анализирует взрослый контент в сцене.
        
        Args:
            scene_data: Данные сцены
            
        Returns:
            float: Бонус за взрослый контент
        """
        if not scene_data:
            return 0.0
            
        # Проверяем флаг adult_content
        if scene_data.get('adult_content', False):
            adult_boost = self.weights.get('scene_factors', {}).get('adult_content_present', 20)
            return adult_boost
            
        # Анализируем название сцены на наличие маркеров +18
        scene_name = scene_data.get('name', '').lower()
        if '+18' in scene_name or 'adult' in scene_name:
            return 15  # Меньший бонус, если только в названии
            
        return 0.0
    
    def _analyze_premium_content(self, scene_data: Dict[str, Any]) -> float:
        """
        Анализирует премиум контент в сцене.
        
        Args:
            scene_data: Данные сцены
            
        Returns:
            float: Бонус за премиум контент
        """
        if not scene_data:
            return 0.0
            
        if scene_data.get('premium_required', False):
            premium_boost = self.weights.get('scene_factors', {}).get('premium_required', 15)
            return premium_boost
            
        return 0.0
    
    def _analyze_scene_setting(self, scene_data: Dict[str, Any]) -> float:
        """
        Анализирует сеттинг/атмосферу сцены.
        
        Args:
            scene_data: Данные сцены
            
        Returns:
            float: Модификатор в зависимости от сеттинга
        """
        if not scene_data:
            return 0.0
            
        scene_id = scene_data.get('id', '')
        scene_name = scene_data.get('name', '').lower()
        intro_text = scene_data.get('intro_text', '').lower()
        
        # Интимные локации
        intimate_keywords = [
            'bedroom', 'bed', 'спальня', 'кровать',
            'private', 'приват', 'личный',
            'intimate', 'интим', 'близость',
            'seduction', 'соблазн',
            'mansion', 'особняк'
        ]
        
        # Публичные локации
        public_keywords = [
            'class', 'урок', 'школа',
            'office', 'офис',
            'street', 'улица',
            'public', 'публич'
        ]
        
        # Нейтральные/романтические локации
        romantic_keywords = [
            'garden', 'сад',
            'restaurant', 'ресторан',
            'club', 'клуб',
            'cafe', 'кафе'
        ]
        
        combined_text = f"{scene_name} {intro_text}"
        
        # Проверяем на интимные локации
        if any(keyword in combined_text for keyword in intimate_keywords):
            intimate_boost = self.weights.get('scene_factors', {}).get('intimate_setting', 10)
            return intimate_boost
            
        # Проверяем на публичные локации (снижают lewdness)
        if any(keyword in combined_text for keyword in public_keywords):
            public_penalty = self.weights.get('scene_factors', {}).get('public_setting', -5)
            return public_penalty
            
        # Романтические локации дают небольшой бонус
        if any(keyword in combined_text for keyword in romantic_keywords):
            return 5.0
            
        return 0.0
    
    def _analyze_character_context(self, context: Dict[str, Any]) -> float:
        """
        Анализирует контекст персонажа в сцене.
        
        Args:
            context: Общий контекст
            
        Returns:
            float: Бонус за контекст персонажа
        """
        character_id = context.get('character_id')
        scene_id = context.get('scene_id')
        
        if not character_id or not scene_id:
            return 0.0
            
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
                
            # Проверяем scene_variants персонажа
            scene_variants = character.get('scene_variants', {})
            if scene_id in scene_variants:
                variant = scene_variants[scene_id]
                
                # Базовый уровень lewdness для этой сцены
                base_lewdness = variant.get('personality_override', {}).get('lewdness_base_level', 0)
                if base_lewdness > 0:
                    return min(20.0, base_lewdness / 5)  # Конвертируем в бонус
                    
            # Проверяем общие настройки персонажа
            lewdness_variants = character.get('lewdness_variants', {})
            if lewdness_variants:
                return 5.0  # Небольшой бонус за наличие lewdness настроек
                
        except Exception as e:
            logger.error(f"❌ [SceneAnalyzer] Ошибка анализа персонажа: {e}")
            
        return 0.0
    
    def _calculate_scene_delta(self, scene_data: Dict[str, Any], context: Dict[str, Any]) -> float:
        """
        Вычисляет дельту lewdness от сцены.
        
        Args:
            scene_data: Данные сцены
            context: Контекст
            
        Returns:
            float: Дельта от сцены
        """
        delta = 0.0
        
        # Базовый бонус от типа сцены
        if scene_data.get('adult_content', False):
            delta += 10.0  # Взрослый контент
        elif scene_data.get('premium_required', False):
            delta += 5.0   # Премиум контент
            
        # Бонус от настроек персонажа для сцены
        character_delta = self._analyze_character_context(context)
        delta += character_delta
        
        # Бонус от сеттинга сцены
        setting_delta = self._analyze_scene_setting(scene_data) / 2  # Ослабляем влияние
        delta += setting_delta
        
        return delta
