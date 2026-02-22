"""
Умный анализатор поз персонажа для оптимизации промптов
Определяет видимость лица и исключает конфликтующие промпты
"""
import logging
import re
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class PoseAnalysisResult:
    """Результат анализа позы персонажа"""
    is_face_visible: bool = True
    is_back_view: bool = False
    is_side_view: bool = False
    is_looking_down: bool = False
    is_covering_face: bool = False
    pose_type: str = "standard"  # standard, doggy, bent_over, etc.
    excluded_negative_prompts: List[str] = None
    confidence_score: float = 0.0
    analysis_notes: str = ""
    
    def __post_init__(self):
        if self.excluded_negative_prompts is None:
            self.excluded_negative_prompts = []

class PoseAnalyzer:
    """Умный анализатор поз без хардкода"""
    
    def __init__(self):
        # Промты для исключения при разных условиях
        self.face_related_negatives = {
            "bad eyes", "asymmetric eyes", "deformed eyes", "extra eyes", 
            "missing eyes", "crossed eyes", "blank eyes", "empty eyes",
            "bad face", "deformed face", "ugly face", "extra faces",
            "missing face", "blurred face", "face out of frame"
        }
        
        self.mouth_related_negatives = {
            "bad mouth", "deformed mouth", "extra mouth", "missing mouth",
            "ugly mouth", "deformed lips", "extra lips", "missing lips"
        }
        
        # Кэш для оптимизации
        self.analysis_cache = {}
        
    async def analyze_pose(
        self, 
        text_prompt: str,
        pose_prompt: str = "",
        detailed_pose_prompt: str = "",
        scene_context: str = ""
    ) -> PoseAnalysisResult:
        """
        Главная функция: анализирует позу и определяет видимость лица
        """
        # Создаем ключ для кэша
        cache_key = hash(f"{text_prompt}_{pose_prompt}_{detailed_pose_prompt}")
        if cache_key in self.analysis_cache:
            return self.analysis_cache[cache_key]
        
        logger.info(f"🧠 [POSE_ANALYZER] Анализ позы...")
        logger.info(f"🧠 [POSE_ANALYZER] Text: '{text_prompt[:100]}'")
        logger.info(f"🧠 [POSE_ANALYZER] Pose: '{pose_prompt[:100]}'")
        
        # Объединяем все промпты для анализа
        combined_text = self._combine_prompts(text_prompt, pose_prompt, detailed_pose_prompt, scene_context)
        
        # Получаем AI анализ
        ai_analysis = await self._get_ai_pose_analysis(combined_text)
        
        # Проводим базовый анализ по ключевым словам
        basic_analysis = self._basic_pose_analysis(combined_text)
        
        # Объединяем результаты
        result = self._combine_analysis_results(ai_analysis, basic_analysis)
        
        # Определяем исключенные негативные промпты
        result.excluded_negative_prompts = self._determine_excluded_negatives(result)
        
        # Кэшируем результат
        self.analysis_cache[cache_key] = result
        
        logger.info(f"✅ [POSE_ANALYZER] Анализ завершен:")
        logger.info(f"✅ [POSE_ANALYZER]   Face visible: {result.is_face_visible}")
        logger.info(f"✅ [POSE_ANALYZER]   Back view: {result.is_back_view}")
        logger.info(f"✅ [POSE_ANALYZER]   Pose type: {result.pose_type}")
        if result.excluded_negative_prompts:
            logger.info(f"✅ [POSE_ANALYZER]   Excluded negatives: {result.excluded_negative_prompts}")
        
        return result
    
    def _combine_prompts(self, text_prompt: str, pose_prompt: str, detailed_pose_prompt: str, scene_context: str) -> str:
        """Объединяет все промпты для анализа"""
        parts = [text_prompt, pose_prompt, detailed_pose_prompt, scene_context]
        return " ".join(filter(None, parts)).lower()
    
    async def _get_ai_pose_analysis(self, combined_text: str) -> Dict:
        """Получает AI анализ позы"""
        try:
            analysis_prompt = f"""Проанализируй позу персонажа и определи видимость лица.

ТЕКСТ ДЛЯ АНАЛИЗА: "{combined_text}"

ЗАДАЧИ:
1. Видно ли лицо персонажа? (да/нет)
2. Стоит ли персонаж спиной к зрителю? (да/нет)  
3. Повернут ли персонаж боком? (да/нет)
4. Смотрит ли персонаж вниз? (да/нет)
5. Закрывает ли что-то лицо? (руки, волосы, предметы) (да/нет)
6. Какой тип позы? (стандартная/раком/наклонилась/лежит/другое)

ВАЖНО: 
- При позе "раком" или "doggy style" лицо обычно не видно или повернуто
- При "bent over" лицо может быть не видно
- При виде "from behind" или "back view" лицо точно не видно
- При "looking down" глаза плохо видны
- При закрытых глазах или руках у лица - лицо/глаза не видны

ФОРМАТ ОТВЕТА:
FACE_VISIBLE: да/нет
BACK_VIEW: да/нет
SIDE_VIEW: да/нет
LOOKING_DOWN: да/нет
FACE_COVERED: да/нет
POSE_TYPE: тип_позы
CONFIDENCE: 0.1-1.0
NOTES: пояснение"""

            from ai_service import AIService
            ai_service = AIService()
            
            result = await ai_service._make_api_request(
                [{"role": "user", "content": analysis_prompt}], 
                temperature=0.3  # Низкая температура для точности
            )
            
            if result:
                return self._parse_ai_pose_result(result)
            else:
                return {}
                
        except Exception as e:
            logger.error(f"❌ [POSE_ANALYZER] Ошибка AI анализа: {e}")
            return {}
    
    def _parse_ai_pose_result(self, ai_result: str) -> Dict:
        """Парсит результат AI анализа позы"""
        analysis = {}
        
        try:
            lines = ai_result.strip().split('\n')
            
            for line in lines:
                line = line.strip()
                if ':' not in line:
                    continue
                    
                key, value = line.split(':', 1)
                key = key.strip().upper()
                value = value.strip().lower()
                
                if key == 'FACE_VISIBLE':
                    analysis['face_visible'] = value in ['да', 'yes', 'true']
                elif key == 'BACK_VIEW':
                    analysis['back_view'] = value in ['да', 'yes', 'true']
                elif key == 'SIDE_VIEW':
                    analysis['side_view'] = value in ['да', 'yes', 'true']
                elif key == 'LOOKING_DOWN':
                    analysis['looking_down'] = value in ['да', 'yes', 'true']
                elif key == 'FACE_COVERED':
                    analysis['face_covered'] = value in ['да', 'yes', 'true']
                elif key == 'POSE_TYPE':
                    analysis['pose_type'] = value
                elif key == 'CONFIDENCE':
                    try:
                        analysis['confidence'] = float(value)
                    except:
                        analysis['confidence'] = 0.5
                elif key == 'NOTES':
                    analysis['notes'] = value
                    
        except Exception as e:
            logger.error(f"❌ [POSE_ANALYZER] Ошибка парсинга AI результата: {e}")
            
        return analysis
    
    def _basic_pose_analysis(self, combined_text: str) -> Dict:
        """Базовый анализ по ключевым словам как фолбэк"""
        analysis = {
            'face_visible': True,
            'back_view': False,
            'side_view': False,
            'looking_down': False,
            'face_covered': False,
            'pose_type': 'standard',
            'confidence': 0.7
        }
        
        text = combined_text.lower()
        
        # Проверяем вид сзади
        back_view_indicators = [
            'back view', 'from behind', 'сзади', 'спиной', 
            'doggy style', 'doggy position', 'раком',
            'bent over from behind', 'ass view', 'rear view'
        ]
        
        for indicator in back_view_indicators:
            if indicator in text:
                analysis['back_view'] = True
                analysis['face_visible'] = False
                analysis['pose_type'] = 'behind_view'
                break
        
        # Проверяем позы, где лицо может быть не видно или требует специальной обработки
        face_hidden_poses = [
            'doggy style', 'doggy position', 'раком',
            'bent over', 'наклонилась', 'looking down',
            'смотрит вниз', 'head down', 'голова опущена',
            'hands covering face', 'руки закрывают лицо'
        ]
        
        # НОВОЕ: Проверяем оральную активность
        oral_activity_indicators = [
            'oral sex', 'performing oral', 'blowjob', 'fellatio',
            'deep throat', 'deepthroat', 'oral', 'giving head',
            'минет', 'орал', 'сосет', 'в рот'
        ]
        
        # Сначала проверяем оральную активность (приоритет)
        for oral_indicator in oral_activity_indicators:
            if oral_indicator in text:
                analysis['face_visible'] = True  # Лицо видно при оральной активности
                analysis['pose_type'] = 'oral_activity'
                analysis['confidence'] = 0.9
                logger.info(f"🔍 [BASIC_ANALYSIS] Обнаружена оральная активность: {oral_indicator}")
                return analysis  # Возвращаем сразу, не проверяем другие позы
        
        # Затем проверяем позы с невидимым лицом
        for pose in face_hidden_poses:
            if pose in text:
                if 'doggy' in pose or 'раком' in pose:
                    analysis['face_visible'] = False
                    analysis['pose_type'] = 'doggy'
                elif 'bent over' in pose or 'наклонилась' in pose:
                    analysis['face_visible'] = False
                    analysis['pose_type'] = 'bent_over'
                elif 'looking down' in pose or 'смотрит вниз' in pose:
                    analysis['looking_down'] = True
                    analysis['face_visible'] = False
                elif 'hands covering' in pose or 'руки закрывают' in pose:
                    analysis['face_covered'] = True
                    analysis['face_visible'] = False
                break
        
        # Проверяем боковой вид
        side_view_indicators = [
            'side view', 'profile view', 'в профиль', 'сбоку',
            'от сбоку', 'боком'
        ]
        
        for indicator in side_view_indicators:
            if indicator in text:
                analysis['side_view'] = True
                # При боковом виде лицо обычно видно, но глаза могут быть не полностью видны
                break
        
        return analysis
    
    def _combine_analysis_results(self, ai_analysis: Dict, basic_analysis: Dict) -> PoseAnalysisResult:
        """Объединяет результаты AI и базового анализа"""
        
        # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Если базовый анализ обнаружил оральную активность, доверяем ему!
        if basic_analysis.get('pose_type') == 'oral_activity':
            result = PoseAnalysisResult(
                is_face_visible=basic_analysis.get('face_visible', True),
                is_back_view=basic_analysis.get('back_view', False),
                is_side_view=basic_analysis.get('side_view', False),
                is_looking_down=basic_analysis.get('looking_down', False),
                is_covering_face=basic_analysis.get('face_covered', False),
                pose_type='oral_activity',  # Принудительно устанавливаем
                confidence_score=0.95,  # Высокая уверенность
                analysis_notes='Обнаружена оральная активность (базовый анализ)'
            )
            logger.info(f"🔥 [POSE_ANALYZER] Принудительно используем результат базового анализа - oral_activity")
            return result
        
        # Если AI анализ успешен, используем его как основу
        if ai_analysis and ai_analysis.get('confidence', 0) > 0.5:
            result = PoseAnalysisResult(
                is_face_visible=ai_analysis.get('face_visible', True),
                is_back_view=ai_analysis.get('back_view', False),
                is_side_view=ai_analysis.get('side_view', False),
                is_looking_down=ai_analysis.get('looking_down', False),
                is_covering_face=ai_analysis.get('face_covered', False),
                pose_type=ai_analysis.get('pose_type', 'standard'),
                confidence_score=ai_analysis.get('confidence', 0.5),
                analysis_notes=ai_analysis.get('notes', 'AI анализ')
            )
        else:
            # Используем базовый анализ как фолбэк
            result = PoseAnalysisResult(
                is_face_visible=basic_analysis.get('face_visible', True),
                is_back_view=basic_analysis.get('back_view', False),
                is_side_view=basic_analysis.get('side_view', False),
                is_looking_down=basic_analysis.get('looking_down', False),
                is_covering_face=basic_analysis.get('face_covered', False),
                pose_type=basic_analysis.get('pose_type', 'standard'),
                confidence_score=basic_analysis.get('confidence', 0.7),
                analysis_notes='Базовый анализ (AI недоступен)'
            )
        
        return result
    
    def _determine_excluded_negatives(self, analysis: PoseAnalysisResult) -> List[str]:
        """Определяет какие негативные промпты нужно исключить"""
        excluded = []
        
        # КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: При минете исключаем asymmetric eyes!
        if analysis.pose_type in ['oral', 'blowjob', 'oral_activity']:
            excluded.extend(['asymmetric eyes'])
            logger.info(f"🚫 [POSE_ANALYZER] Минет - исключаем asymmetric eyes (естественная асимметрия при наклоне головы)")
        
        # Исключаем промпты глаз ТОЛЬКО когда лицо НЕ ВИДНО
        if not analysis.is_face_visible:
            excluded.extend(self.face_related_negatives)
            logger.info(f"🚫 [POSE_ANALYZER] Лицо не видно - исключаем промпты лица/глаз")
        
        # При виде сзади точно исключаем лицевые промпты
        if analysis.is_back_view:
            excluded.extend(self.face_related_negatives)
            logger.info(f"🚫 [POSE_ANALYZER] Вид сзади - исключаем промпты лица/глаз")
        
        # Если лицо закрыто, исключаем лицевые промпты  
        if analysis.is_covering_face:
            excluded.extend(self.face_related_negatives)
            logger.info(f"🚫 [POSE_ANALYZER] Лицо закрыто - исключаем промпты лица/глаз")
        
        return list(set(excluded))  # Убираем дубликаты
    
    def get_suggested_negative_additions(self, analysis: PoseAnalysisResult) -> List[str]:
        """Возвращает рекомендуемые ДОПОЛНИТЕЛЬНЫЕ негативные промпты для конкретной позы"""
        additions = []
        
        # НОВАЯ СТРАТЕГИЯ: убираем негативы и используем только четкие позитивные описания
        if analysis.pose_type in ['oral', 'blowjob', 'oral_activity']:
            additions.extend([
                # Убираем все негативные промпты - они не работают!
                # Используем только четкие ПОЗИТИВНЫЕ описания анатомии
            ])
            logger.info(f"➕ [POSE_ANALYZER] Убрали негативные промпты (не работают)")
        
        return additions
    
    def get_suggested_positive_additions(self, analysis: PoseAnalysisResult) -> List[str]:
        """Возвращает рекомендуемые ДОПОЛНИТЕЛЬНЫЕ положительные промпты для улучшения позы"""
        additions = []
        
        # Убрана логика автоматического добавления 'penetration visible' для doggy style
        # AI сам решает что показывать на основе контекста
        
        return additions
    
    def should_exclude_negative_prompt(self, negative_prompt: str, analysis: PoseAnalysisResult) -> bool:
        """Проверяет, нужно ли исключить конкретный негативный промпт"""
        return any(excluded in negative_prompt.lower() for excluded in analysis.excluded_negative_prompts)
    
    def filter_negative_prompt(self, negative_prompt: str, analysis: PoseAnalysisResult) -> str:
        """Фильтрует негативный промпт, удаляя конфликтующие части"""
        if not analysis.excluded_negative_prompts:
            return negative_prompt
        
        # Разбиваем промпт на части
        prompt_parts = [part.strip() for part in negative_prompt.split(',')]
        filtered_parts = []
        
        for part in prompt_parts:
            # Проверяем, содержит ли часть исключенные элементы
            should_exclude = False
            for excluded in analysis.excluded_negative_prompts:
                if excluded.lower() in part.lower():
                    should_exclude = True
                    logger.info(f"� [POSE_ANALYZER] Исключаем '{part}' (содержит '{excluded}')")
                    break
            
            if not should_exclude:
                filtered_parts.append(part)
        
        filtered_prompt = ", ".join(filtered_parts)
        
        if filtered_prompt != negative_prompt:
            logger.info(f"✂️ [POSE_ANALYZER] Фильтрация negative prompt:")
            logger.info(f"✂️ [POSE_ANALYZER]   До:  '{negative_prompt}'")
            logger.info(f"✂️ [POSE_ANALYZER]   После: '{filtered_prompt}'")
        
        return filtered_prompt
    
    def clear_cache(self):
        """Очищает кэш анализа"""
        self.analysis_cache.clear()
        logger.info("🧹 [POSE_ANALYZER] Кэш очищен")

# Глобальный экземпляр анализатора поз
pose_analyzer = PoseAnalyzer()
