"""
Lewdness Variants Processor
Централизованная обработка lewdness_variants для консистентности между текстовым и графическим контекстом.
"""
import logging
import json
import os
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

# Загружаем глобальный конфиг lewdness_variants
def load_global_lewdness_variants() -> Dict[str, Any]:
    """Загружает глобальный конфиг lewdness_variants из файла."""
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "characters",
        "lewdness_variants_config.json"
    )
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            return config.get("variants", {})
    except Exception as e:
        logger.error(f"Failed to load global lewdness_variants config: {e}")
        return {}

# Глобальный конфиг lewdness_variants
GLOBAL_LEWDNESS_VARIANTS = load_global_lewdness_variants()


class LewdnessProcessor:
    """Процессор для обработки lewdness_variants в персонажах."""

    @staticmethod
    def determine_effective_lewdness(chat_history, character: Dict[str, Any]) -> int:
        """Определяет эффективный уровень lewdness на основе настроек и контекста."""
        # User-set lewdness имеет ВЫСШИЙ приоритет - игнорирует сцены и trust level
        user_set_lewdness = getattr(chat_history, 'user_set_lewdness', False)
        if hasattr(chat_history, 'lewdness_level') and chat_history.lewdness_level is not None and user_set_lewdness:
            effective_lewdness = chat_history.lewdness_level
            print(f"[LEWDNESS_PROCESSOR] Using user-set lewdness (HIGHEST PRIORITY): {effective_lewdness}")
        else:
            # Check scene variant lewdness override
            scene_lewdness = character.get("prompt_parts", {}).get("lewdness_base_level")
            if scene_lewdness is not None:
                effective_lewdness = scene_lewdness
                print(f"[LEWDNESS_PROCESSOR] Using scene variant lewdness: {effective_lewdness}")
            else:
                # Use trust-level based lewdness
                trust_level_str = str(getattr(chat_history, 'trust_level', 0))
                trust_config = character.get("trust_levels", {})
                if trust_level_str in trust_config:
                    effective_lewdness = trust_config[trust_level_str].get("lewdness_level", 0)
                    print(f"[LEWDNESS_PROCESSOR] Using trust-level lewdness for level {trust_level_str}: {effective_lewdness}")
                elif hasattr(chat_history, 'lewdness_level') and chat_history.lewdness_level is not None:
                    # Fallback: для персонажей без trust_levels используем прямое значение lewdness_level
                    effective_lewdness = chat_history.lewdness_level
                    print(f"[LEWDNESS_PROCESSOR] Using direct lewdness_level (no trust_levels configured): {effective_lewdness}")
                else:
                    effective_lewdness = 0
                    print(f"[LEWDNESS_PROCESSOR] No lewdness source found, defaulting to 0")

        return effective_lewdness

    @staticmethod
    def process_lewdness_variants(
        character: Dict[str, Any], 
        effective_lewdness: int,
        context: str = "general"
    ) -> Tuple[Optional[str], bool]:
        """
        Обрабатывает lewdness_variants для персонажа.
        
        Args:
            character: Данные персонажа
            effective_lewdness: Эффективный уровень lewdness
            context: Контекст использования ("text_prompt", "image_prompt", "general")
            
        Returns:
            Tuple[variant_result, is_nude]: Результат варианта и флаг наготы
        """
        # Используем глобальный конфиг вместо индивидуального из персонажа
        lewdness_variants = GLOBAL_LEWDNESS_VARIANTS
        
        print(f"\n🔥🔥🔥 [LEWDNESS_PROCESSOR] process_lewdness_variants CALLED")
        print(f"🔥 Character ID: {character.get('id', 'UNKNOWN')}")
        print(f"🔥 Effective lewdness: {effective_lewdness}")
        print(f"🔥 Context: {context}")
        print(f"🔥 Global variants loaded: {bool(lewdness_variants)}")
        
        if not lewdness_variants:
            print(f"❌ [LEWDNESS_PROCESSOR] No global lewdness_variants found")
            return None, False
        
        print(f"✅ [LEWDNESS_PROCESSOR] Found variants: {list(lewdness_variants.keys())}")
        
        # Сортируем variants по threshold по убыванию, чтобы проверять сначала высокие пороги
        sorted_variants = sorted(lewdness_variants.items(), 
                                key=lambda x: x[1].get("threshold", 0), 
                                reverse=True)
        
        for variant_name, variant_config in sorted_variants:
            threshold = variant_config.get("threshold", 100)
            low_variant = variant_config.get("low", "")
            high_variant = variant_config.get("high", "")
            
            logger.info(f"[LEWDNESS_PROCESSOR] Checking variant '{variant_name}':")
            logger.info(f"[LEWDNESS_PROCESSOR]   - threshold: {threshold}")
            logger.info(f"[LEWDNESS_PROCESSOR]   - low: '{low_variant}'")
            logger.info(f"[LEWDNESS_PROCESSOR]   - high: '{high_variant}'")
            logger.info(f"[LEWDNESS_PROCESSOR]   - condition (lewdness >= threshold): {effective_lewdness >= threshold}")
            
            if effective_lewdness >= threshold and high_variant:
                # Высокий уровень lewdness
                is_nude = high_variant == "nude" or "nude" in high_variant.lower()
                
                if context == "text_prompt" and is_nude:
                    result = "полностью обнажена"
                else:
                    result = high_variant
                
                logger.info(f"[LEWDNESS_PROCESSOR] ✅ Applied HIGH variant for '{variant_name}': '{result}' (is_nude: {is_nude})")
                return result, is_nude
            
            elif low_variant:
                # Низкий уровень lewdness
                is_nude = low_variant == "nude" or "nude" in low_variant.lower()
                
                if context == "text_prompt" and is_nude:
                    result = "полностью обнажена"
                else:
                    result = low_variant
                
                logger.info(f"[LEWDNESS_PROCESSOR] ✅ Applied LOW variant for '{variant_name}': '{result}' (is_nude: {is_nude})")
                return result, is_nude
        
        logger.info(f"[LEWDNESS_PROCESSOR] ❌ No applicable variants found")
        return None, False

    @staticmethod
    def should_override_clothing(
        character: Dict[str, Any], 
        chat_history,
        context: str = "text_prompt"
    ) -> Tuple[Optional[str], bool]:
        """
        Определяет, должна ли lewdness_variants переопределить одежду.
        
        Returns:
            Tuple[clothing_override, should_override]: Замена одежды и флаг переопределения
        """
        effective_lewdness = LewdnessProcessor.determine_effective_lewdness(chat_history, character)
        variant_result, is_nude = LewdnessProcessor.process_lewdness_variants(
            character, effective_lewdness, context
        )
        
        if variant_result and is_nude:
            logger.info(f"[LEWDNESS_PROCESSOR] Clothing override: '{variant_result}' (nude detected)")
            return variant_result, True
        
        return None, False


# Singleton instance
lewdness_processor = LewdnessProcessor()
