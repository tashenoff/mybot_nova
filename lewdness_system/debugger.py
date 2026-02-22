"""
Модуль отладки системы lewdness.
Предоставляет детальную информацию о принятии решений каждым компонентом системы.
"""

import json
import logging
import os
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class LewdnessDebugger:
    """
    Отладчик системы lewdness.
    Собирает и анализирует информацию о принятии решений.
    """
    
    def __init__(self):
        """Инициализация отладчика."""
        self.enabled = False
        self.detailed_mode = False
        self.log_to_file = False
        self.session_debug_data = []
        self.debug_config = self._load_debug_config()
        
    def _load_debug_config(self) -> Dict[str, Any]:
        """Загружает конфигурацию отладки."""
        try:
            config_path = os.path.join(os.path.dirname(__file__), 'config', 'debug_config.json')
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.enabled = config.get('enabled', False)
                    self.detailed_mode = config.get('detailed_mode', False)
                    self.log_to_file = config.get('log_to_file', False)
                    return config
        except Exception as e:
            logger.error(f"❌ [LewdnessDebugger] Ошибка загрузки конфигурации: {e}")
            
        # Значения по умолчанию
        return {
            'enabled': False,
            'detailed_mode': False,
            'log_to_file': False,
            'max_session_entries': 50,
            'retain_days': 7
        }
    
    def enable(self, detailed: bool = False, log_to_file: bool = False):
        """
        Включает отладку.
        
        Args:
            detailed: Включить детальный режим
            log_to_file: Писать отладку в файл
        """
        self.enabled = True
        self.detailed_mode = detailed
        self.log_to_file = log_to_file
        logger.info(f"✅ [LewdnessDebugger] Отладка включена (detailed={detailed}, file={log_to_file})")
        
    def disable(self):
        """Выключает отладку."""
        self.enabled = False
        self.detailed_mode = False
        self.log_to_file = False
        logger.info("❌ [LewdnessDebugger] Отладка выключена")
        
    def is_enabled(self) -> bool:
        """Проверяет, включена ли отладка."""
        return self.enabled
        
    def debug_lewdness_calculation(
        self,
        user_message: str,
        context: Dict[str, Any],
        analyzer_results: Dict[str, float],
        final_result: int,
        calculation_details: Dict[str, Any]
    ):
        """
        Отладка полного процесса вычисления lewdness.
        
        Args:
            user_message: Сообщение пользователя
            context: Контекст вычисления
            analyzer_results: Результаты анализаторов
            final_result: Итоговый результат
            calculation_details: Детали вычислений
        """
        if not self.enabled:
            return
            
        debug_entry = {
            'timestamp': datetime.now().isoformat(),
            'user_message': user_message[:100] + ('...' if len(user_message) > 100 else ''),
            'user_id': context.get('user_id'),
            'character_id': context.get('character_id'),
            'scene_id': context.get('scene_id'),
            'previous_lewdness': context.get('previous_lewdness', 0),
            'final_result': final_result,
            'delta': final_result - context.get('previous_lewdness', 0),
            'level_change': self._determine_level_change(context.get('previous_lewdness', 0), final_result),
            'analyzer_results': analyzer_results,
            'calculation_details': calculation_details,
            'decision_summary': self._create_decision_summary(analyzer_results, calculation_details, context)
        }
        
        # Добавляем детальную информацию если включен детальный режим
        if self.detailed_mode:
            debug_entry['detailed_analysis'] = self._create_detailed_analysis(
                analyzer_results, calculation_details, context
            )
            
        # Сохраняем в сессию
        self.session_debug_data.append(debug_entry)
        
        # Ограничиваем количество записей в сессии
        max_entries = self.debug_config.get('max_session_entries', 50)
        if len(self.session_debug_data) > max_entries:
            self.session_debug_data = self.session_debug_data[-max_entries:]
            
        # Выводим в консоль
        self._print_debug_summary(debug_entry)
        
        # Сохраняем в файл если включено
        if self.log_to_file:
            self._save_debug_to_file(debug_entry)
            
    def _determine_level_change(self, previous: int, current: int) -> str:
        """Определяет изменение уровня lewdness."""
        levels = [
            (0, 20, "innocent"),
            (21, 40, "flirty"), 
            (41, 60, "romantic"),
            (61, 80, "intimate"),
            (81, 100, "explicit")
        ]
        
        prev_level = None
        curr_level = None
        
        for min_val, max_val, name in levels:
            if min_val <= previous <= max_val:
                prev_level = name
            if min_val <= current <= max_val:
                curr_level = name
                
        if prev_level != curr_level:
            return f"{prev_level} → {curr_level}"
        else:
            return f"остался {curr_level}"
            
    def _create_decision_summary(
        self, 
        analyzer_results: Dict[str, float], 
        calculation_details: Dict[str, Any],
        context: Dict[str, Any]
    ) -> str:
        """Создает краткое объяснение принятого решения."""
        delta = calculation_details.get('normalized_delta', 0)
        previous = context.get('previous_lewdness', 0)
        
        if abs(delta) < 0.5:
            return "Нет значительных изменений - обычное сообщение"
            
        # Получаем взвешенные значения из детальных данных
        analyzer_details = calculation_details.get('analyzer_details', {})
        
        # Определяем основной фактор изменения
        main_factors = []
        
        # Анализ текста - используем взвешенное если есть, иначе как раньше
        text_raw = analyzer_results.get('text_analyzer', 0)
        if analyzer_details and 'text_analyzer' in analyzer_details:
            text_weighted = analyzer_details['text_analyzer'].get('weighted_delta', 0)
            if abs(text_weighted) > 2:  # Значимый вклад
                if text_raw > 5:
                    main_factors.append(f"флиртующий тон текста (взв. {text_weighted:+.1f})")
                elif text_raw < -5:
                    main_factors.append(f"отказ или холодность (взв. {text_weighted:+.1f})")
        else:
            # Fallback к старой логике если нет analyzer_details
            if text_raw > 5:
                main_factors.append(f"флиртующий тон текста (+{text_raw:.1f})")
            elif text_raw < -5:
                main_factors.append(f"отказ или холодность ({text_raw:.1f})")
            
        # Анализ поведения
        behavior_raw = analyzer_results.get('behavior_analyzer', 0)
        if analyzer_details and 'behavior_analyzer' in analyzer_details:
            behavior_weighted = analyzer_details['behavior_analyzer'].get('weighted_delta', 0)
            if abs(behavior_weighted) > 1 and behavior_raw > 2:
                main_factors.append(f"выбор интимной сцены (взв. {behavior_weighted:+.1f})")
        else:
            if behavior_raw > 2:
                main_factors.append(f"выбор интимной сцены (+{behavior_raw:.1f})")
            
        # Анализ сцены
        scene_raw = analyzer_results.get('scene_analyzer', 0) 
        if analyzer_details and 'scene_analyzer' in analyzer_details:
            scene_weighted = analyzer_details['scene_analyzer'].get('weighted_delta', 0)
            if abs(scene_weighted) > 1 and scene_raw > 2:
                main_factors.append(f"взрослая сцена (взв. {scene_weighted:+.1f})")
        else:
            if scene_raw > 2:
                main_factors.append(f"взрослая сцена (+{scene_raw:.1f})")
            
        if main_factors:
            if delta > 0:
                return f"Повышение из-за: {', '.join(main_factors)}"
            else:
                return f"Снижение из-за: {', '.join(main_factors)}"
        else:
            return f"Изменение на {delta:+.1f} (смешанные факторы)"
            
    def _create_detailed_analysis(
        self,
        analyzer_results: Dict[str, float],
        calculation_details: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Создает детальный анализ для отладки."""
        return {
            'text_analysis': self._analyze_text_component(analyzer_results, context),
            'behavior_analysis': self._analyze_behavior_component(analyzer_results, context),
            'scene_analysis': self._analyze_scene_component(analyzer_results, context),
            'calculation_breakdown': calculation_details,
            'context_factors': {
                'user_premium': context.get('user_is_premium', False),
                'trust_level': context.get('trust_level', 0),
                'session_time': context.get('session_data', {}).get('duration_minutes', 0),
                'message_count': context.get('session_data', {}).get('message_count', 0)
            }
        }
        
    def _analyze_text_component(self, analyzer_results: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует компонент текстового анализатора."""
        text_delta = analyzer_results.get('text_analyzer', 0)
        user_message = context.get('user_message', '')
        
        analysis = {
            'delta': text_delta,
            'message_length': len(user_message),
            'interpretation': 'нейтральная'
        }
        
        if text_delta > 10:
            analysis['interpretation'] = 'сильно флиртующая/возбуждающая'
        elif text_delta > 5:
            analysis['interpretation'] = 'флиртующая'
        elif text_delta > 1:
            analysis['interpretation'] = 'слегка игривая'
        elif text_delta < -10:
            analysis['interpretation'] = 'резко отрицательная'
        elif text_delta < -5:
            analysis['interpretation'] = 'холодная/отказ'
        elif text_delta < -1:
            analysis['interpretation'] = 'сдержанная'
            
        return analysis
        
    def _analyze_behavior_component(self, analyzer_results: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует компонент анализатора поведения."""
        behavior_delta = analyzer_results.get('behavior_analyzer', 0)
        scene_id = context.get('scene_id')
        
        return {
            'delta': behavior_delta,
            'current_scene': scene_id,
            'interpretation': 'взрослая сцена' if behavior_delta > 3 else 'обычная сцена'
        }
        
    def _analyze_scene_component(self, analyzer_results: Dict[str, float], context: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует компонент анализатора сцены."""
        scene_delta = analyzer_results.get('scene_analyzer', 0)
        
        return {
            'delta': scene_delta,
            'interpretation': 'интимная обстановка' if scene_delta > 0 else 'нейтральная обстановка'
        }
        
    def _print_debug_summary(self, debug_entry: Dict[str, Any]):
        """Выводит краткую отладочную информацию в консоль."""
        delta = debug_entry['delta']
        level_change = debug_entry['level_change']
        decision = debug_entry['decision_summary']
        
        # В detailed режиме показываем все, в обычном только >= 1
        show_threshold = 0.1 if self.detailed_mode else 1.0
        
        if abs(delta) >= show_threshold:
            if delta > 0:
                direction_emoji = "🔺"
            elif delta < 0:
                direction_emoji = "🔻"
            else:
                direction_emoji = "🔄"  # Нет изменений
                
            print(f"\n{direction_emoji} LEWDNESS DEBUG {direction_emoji}")
            print(f"📝 Сообщение: {debug_entry['user_message']}")
            print(f"📊 Изменение: {debug_entry['previous_lewdness']} → {debug_entry['final_result']} ({delta:+.1f})")
            print(f"🎯 Уровень: {level_change}")
            print(f"🧠 Причина: {decision}")
            
            if self.detailed_mode:
                print(f"📈 Анализаторы:")
                for analyzer, result in debug_entry['analyzer_results'].items():
                    if abs(result) > 0.01:  # Показываем даже очень маленькие значения в detailed
                        print(f"   • {analyzer}: {result:+.1f}")
                        
                # Показываем дополнительную информацию в детальном режиме
                calc_details = debug_entry.get('calculation_details', {})
                if calc_details:
                    normalized_delta = calc_details.get('normalized_delta', 0)
                    print(f"🔢 Normalized delta: {normalized_delta:+.1f}")
                    
                    analyzer_details = calc_details.get('analyzer_details', {})
                    if analyzer_details:
                        print(f"⚖️ Взвешенные значения:")
                        for analyzer, details in analyzer_details.items():
                            weighted = details.get('weighted_delta', 0)
                            weight = details.get('weight', 0)
                            print(f"   • {analyzer}: {weighted:+.1f} (вес {weight})")
                            
            print("─" * 50)
            
    def _save_debug_to_file(self, debug_entry: Dict[str, Any]):
        """Сохраняет отладочную информацию в файл."""
        try:
            debug_dir = os.path.join(os.path.dirname(__file__), 'debug_logs')
            os.makedirs(debug_dir, exist_ok=True)
            
            today = datetime.now().strftime('%Y-%m-%d')
            log_file = os.path.join(debug_dir, f'lewdness_debug_{today}.json')
            
            # Читаем существующие записи
            entries = []
            if os.path.exists(log_file):
                with open(log_file, 'r', encoding='utf-8') as f:
                    entries = json.load(f)
                    
            # Добавляем новую запись
            entries.append(debug_entry)
            
            # Сохраняем
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(entries, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"❌ [LewdnessDebugger] Ошибка сохранения в файл: {e}")
            
    def get_session_debug_data(self) -> List[Dict[str, Any]]:
        """Возвращает отладочные данные текущей сессии."""
        return self.session_debug_data.copy()
        
    def clear_session_data(self):
        """Очищает отладочные данные сессии."""
        self.session_debug_data.clear()
        
    def get_debug_summary(self, limit: int = 10) -> str:
        """
        Возвращает краткую сводку последних отладочных записей.
        
        Args:
            limit: Количество последних записей
            
        Returns:
            str: Форматированная сводка
        """
        if not self.session_debug_data:
            return "Нет данных отладки в текущей сессии"
            
        recent_entries = self.session_debug_data[-limit:]
        summary_lines = ["🐛 СВОДКА ОТЛАДКИ LEWDNESS:", ""]
        
        for entry in recent_entries:
            delta = entry['delta']
            direction = "▲" if delta > 0 else "▼" if delta < 0 else "─"
            summary_lines.append(
                f"{direction} {entry['previous_lewdness']} → {entry['final_result']} | {entry['decision_summary']}"
            )
            
        return "\n".join(summary_lines)


# Глобальный инстанс отладчика
_debugger_instance = None

def get_lewdness_debugger() -> LewdnessDebugger:
    """Возвращает глобальный инстанс отладчика lewdness."""
    global _debugger_instance
    if _debugger_instance is None:
        _debugger_instance = LewdnessDebugger()
    return _debugger_instance
