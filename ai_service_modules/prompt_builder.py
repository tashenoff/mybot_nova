"""
Prompt Builder
Responsible for constructing AI prompts from character data and context.
"""
import logging
from typing import Dict, Any, Optional
from ai_service_modules.prompts import SYSTEM_PROMPT_TEMPLATE

logger = logging.getLogger(__name__)


class PromptContext:
    """Container for all prompt building data."""

    def __init__(
        self,
        character: Dict[str, Any],
        lore_summary: str,
        time_context: Dict[str, str],
        memory_context: str,
        dynamic_history: str,
        proactive_instructions: str,
        lewdness_instruction: str,
        user_override: str
    ):
        self.character = character
        self.lore_summary = lore_summary
        self.time_context = time_context
        self.memory_context = memory_context
        self.dynamic_history = dynamic_history
        self.proactive_instructions = proactive_instructions
        self.lewdness_instruction = lewdness_instruction
        self.user_override = user_override

    @classmethod
    def from_chat_history(cls, chat_history, character_context):
        """Create PromptContext from chat history and character context."""
        return cls(
            character=character_context.character,
            lore_summary=character_context.lore_summary,
            time_context=character_context.time_context,
            memory_context=character_context.memory_context,
            dynamic_history=chat_history.character_dynamic_history or "Нет.",
            proactive_instructions=character_context.proactive_instructions,
            lewdness_instruction=character_context.lewdness_instruction,
            user_override=chat_history.user_style_override or ""
        )


class PromptBuilder:
    """Builds structured prompts for AI interactions."""

    def __init__(self):
        pass

    def build_system_prompt(self, context: PromptContext, underwear_description: str = "") -> str:
        """Build complete system prompt from context."""

        prompt_parts = context.character["prompt_parts"]

        # Format communication style with user override
        communication_style_final = prompt_parts.get("communication_style", "")
        if context.user_override:
            communication_style_final = f"{communication_style_final}\nВАЖНАЯ ИНСТРУКЦИЯ ОТ ПОЛЬЗОВАТЕЛЯ: {context.user_override}"

        # ИСПРАВЛЕНИЕ: Добавляем инструкцию против "воды" для средних max_tokens
        ai_settings = context.character.get("ai_text_generation_settings", {})
        max_tokens = ai_settings.get("max_tokens")
        
        brevity_instruction = ""
        if max_tokens and max_tokens <= 500:
            brevity_instruction = f"""
💬💬💬 КРИТИЧЕСКОЕ ПРАВИЛО - НЕТ ВОДЕ! #0.5 💬💬💬
ИЗБЕГАЙ ЛИШНИХ СЛОВ! БЕЗ "воды" и ненужных описаний!
Пиши ПРЯМО и ПО ДЕЛУ. Только суть действий и эмоций.
НЕ расписывай каждую деталь. Будь конкретной и сексуальной!
МАКСИМУМ краткости при максимуме эффекта!
💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬💬
"""
            logger.info(f"[NO_WATER] Добавлена инструкция против 'воды' для max_tokens={max_tokens}")

        final_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            persona=prompt_parts.get("persona", ""),
            traits=prompt_parts.get("traits", ""),
            backstory=prompt_parts.get("backstory", ""),
            underwear_description=underwear_description,
            world_name="",  # Deprecated
            world_description="",  # Deprecated
            lore_summary=context.lore_summary,
            interests=prompt_parts.get("interests", ""),
            dislikes=prompt_parts.get("dislikes", ""),
            communication_style=communication_style_final,
            time_of_day=context.time_context['time_of_day'],
            season_ru=context.time_context['season_ru'],
            season_en=context.time_context['season_en'],
            greeting=context.time_context['greeting'],
            current_clothing=context.time_context['current_clothing'],
            lewdness_instruction=context.lewdness_instruction,
            memory=context.memory_context,
            user_override=context.user_override,
            dynamic_history=context.dynamic_history,
            proactive_instructions=context.proactive_instructions,
            brevity_instruction=brevity_instruction
        ).strip()

        return final_prompt

    def get_underwear_description(self, character: Dict[str, Any]) -> str:
        """Extract and format underwear description from character."""
        character_id = character.get("id", "unknown")
        underwear_obj = character.get("image_prompt_template", {}).get("base_character", {}).get("underwear", {})

        logger.info(f"🩲 UNDERWEAR DEBUG для {character_id}: извлекаю данные underwear")
        logger.info(f"🩲 Raw underwear object: {underwear_obj}")

        if not underwear_obj:
            logger.warning(f"🩲 UNDERWEAR DEBUG для {character_id}: объект underwear пустой, используем black lace underwear")
            return "black lace underwear"

        type_desc = underwear_obj.get("type", "")
        color_desc = underwear_obj.get("color", "")
        details = underwear_obj.get("details", [])
        materials = underwear_obj.get("materials", "")

        logger.info(f"🩲 UNDERWEAR DEBUG для {character_id}:")
        logger.info(f"  - type: '{type_desc}'")
        logger.info(f"  - color: '{color_desc}'")
        logger.info(f"  - details: {details}")
        logger.info(f"  - materials: '{materials}'")

        desc_parts = []
        if type_desc:
            desc_parts.append(type_desc)
        if color_desc:
            desc_parts.append(color_desc)
        if details:
            desc_parts.append(", ".join(details))
        if materials:
            desc_parts.append(materials)

        final_description = ", ".join(desc_parts)
        logger.info(f"🩲 FINAL UNDERWEAR DESCRIPTION для {character_id}: '{final_description}'")

        return final_description
