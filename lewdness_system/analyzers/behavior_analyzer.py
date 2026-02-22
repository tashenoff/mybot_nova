"""
Анализатор поведения пользователя для определения уровня пошлости.
Анализирует действия пользователя, выбор контента, время сессии.
"""

import logging
import time
from typing import Dict, Any
from .base_analyzer import LewdnessAnalyzer

logger = logging.getLogger(__name__)


class BehaviorAnalyzer(LewdnessAnalyzer):
    """
    Анализирует поведенческие паттерны пользователя:
    - Выбор сцен (взрослых/обычных)
    - Время проведенное в диалоге
    - Частоту посещений персонажа
    - Предпочтения в изображениях
    """
    
    async def analyze(self, context: Dict[str, Any]) -> float:
        """
        Анализирует поведенческие метрики пользователя.
        ИЗМЕНЕНО: Возвращает дельту изменения, а не абсолютный уровень.
        
        Returns:
            float: Дельта изменения lewdness от -10 до +10
        """
        if not self.is_enabled():
            return 0.0
            
        try:
            session_data = context.get('session_data', {})
            history_data = context.get('history_data', {})
            
            # Анализ выбора сцен (только текущей, не истории)
            scene_delta = self._analyze_current_scene(context)
            
            # Анализ времени сессии
            session_delta = self._analyze_session_delta(session_data)
            
            # Анализ взаимодействия
            engagement_delta = self._analyze_engagement_delta(session_data)
            
            # Суммируем дельты
            total_delta = scene_delta + session_delta + engagement_delta
            
            # Ограничиваем дельту от -10 до +10
            result = max(-10.0, min(10.0, total_delta))
            
            # Логируем результат
            self.log_analysis(context, result, {
                'scene_delta': scene_delta,
                'session_delta': session_delta, 
                'engagement_delta': engagement_delta,
                'total_delta': total_delta
            })
            
            return result
            
        except Exception as e:
            logger.error(f"❌ [BehaviorAnalyzer] Ошибка анализа: {e}")
            return 0.0
    
    def _analyze_current_scene(self, context: Dict[str, Any]) -> float:
        """
        Анализирует ТЕКУЩУЮ сцену для определения дельты.
        
        Returns:
            float: Дельта от сцены (-5 до +5)
        """
        scene_id = context.get('scene_id')
        if not scene_id:
            return 0.0
        
        # Получаем фактор пошлости сцены
        scene_factor = self._get_scene_lewdness_factor(scene_id)
        
        # Конвертируем в дельту: более откровенные сцены дают больший бонус
        if scene_factor >= 0.8:  # Взрослая сцена
            return 5.0
        elif scene_factor >= 0.6:  # Премиум сцена
            return 3.0
        elif scene_factor >= 0.4:  # Романтическая сцена
            return 1.0
        else:  # Обычная сцена
            return 0.0
    
    def _analyze_session_delta(self, session_data: Dict[str, Any]) -> float:
        """
        Анализирует дельту от длительности сессии.
        ИСПРАВЛЕНО: НЕ повышает lewdness от обычного общения!
        
        Returns:
            float: Дельта от времени (обычно 0.0)
        """
        # ОТКЛЮЧЕНО: обычное общение НЕ должно повышать lewdness
        # Только действительно долгие сессии с активным интимным контентом
        # должны влиять на уровень, но это будет обрабатываться другими анализаторами
        
        return 0.0  # Больше не повышаем lewdness от количества сообщений
    
    def _analyze_engagement_delta(self, session_data: Dict[str, Any]) -> float:
        """
        Анализирует дельту от взаимодействия в текущей сессии.
        ИСПРАВЛЕНО: НЕ повышает lewdness от обычного общения!
        
        Returns:
            float: Дельта от взаимодействия (обычно 0.0)
        """
        # ОТКЛЮЧЕНО: активное общение само по себе НЕ должно повышать lewdness
        # Lewdness должен повышаться только от интимного контента, а не от объема переписки
        
        return 0.0  # Больше не повышаем lewdness от количества сообщений
    
    def _get_scene_lewdness_factor(self, scene_id: str) -> float:
        """
        Получает фактор пошлости сцены.
        
        Args:
            scene_id: ID сцены
            
        Returns:
            float: Фактор сцены (0.0-1.0)
        """
        try:
            # Попытка загрузить данные сцены
            from data_loader import load_scenes
            scenes = load_scenes()
            
            for scene in scenes:
                if scene.get('id') == scene_id:
                    if scene.get('adult_content', False):
                        return 0.8  # Высокий фактор для взрослого контента
                    elif scene.get('premium_required', False):
                        return 0.6  # Средний фактор для премиум контента
                    else:
                        return 0.2  # Низкий фактор для обычных сцен
                        
        except Exception as e:
            logger.error(f"❌ [BehaviorAnalyzer] Ошибка получения данных сцены: {e}")
            
        return 0.0
    
    def _is_adult_scene(self, scene_id: str) -> bool:
        """Проверяет, является ли сцена взрослой."""
        return self._get_scene_lewdness_factor(scene_id) >= 0.8
    
    def _is_premium_scene(self, scene_id: str) -> bool:
        """Проверяет, является ли сцена премиум."""
        return self._get_scene_lewdness_factor(scene_id) >= 0.6
