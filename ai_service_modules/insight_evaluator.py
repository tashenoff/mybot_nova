"""
Insight Evaluator
Handles evaluation of user insights for riddle-based games.
"""
import json
import logging
from typing import Dict, Any, Tuple, Optional
from ai_service_modules.openrouter_client import OpenRouterClient

logger = logging.getLogger(__name__)


class InsightEvaluator:
    """Evaluates user insights for game modes like riddles."""

    def __init__(self, api_client: OpenRouterClient):
        self.api_client = api_client

    async def evaluate_insight(
        self,
        chat_history,
        user_message: str,
        game_mode: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Evaluate if the user understood the hint for a riddle game.
        Returns (decision, reasoning).
        """
        character = chat_history.active_character
        history = chat_history.character_dynamic_history
        rules = game_mode.get("rules", {})
        eval_prompt_template = rules.get("evaluation_prompt")

        if not character or not eval_prompt_template:
            return False, "System: Missing evaluation prompt or character data."

        # Build context for prompt
        prompt_context = {
            "dynamic_history": history or "(history not set)",
            "user_message": user_message
        }

        # Add riddle context for riddle challenges
        if rules.get("type") == "riddle_challenge":
            riddles = rules.get("items", [])
            current_index = getattr(chat_history, 'riddle_index', 0)

            if 0 <= current_index < len(riddles):
                riddle_data = riddles[current_index]
                prompt_context.update({
                    "current_riddle": riddle_data['riddle'],
                    "current_answer": riddle_data['answer']
                })
            else:
                return False, "System: No current riddle available for evaluation."

        # Format evaluation prompt
        eval_prompt = eval_prompt_template.format(**prompt_context)

        messages = [{'role': 'user', 'content': eval_prompt}]

        # Get character-specific model settings
        model_settings = character.get("ai_text_generation_settings") if character else None

        response = await self.api_client.make_request(
            messages,
            temperature=0,
            model_settings=model_settings
        )

        # Default result if AI fails
        decision = False
        reasoning = "(System: Could not analyze insight response.)"

        if response:
            decision, reasoning = self._parse_evaluation_response(response)
            logger.info(f"Insight evaluation (Chat {chat_history.chat_id}): {reasoning} -> {decision}")

        return decision, reasoning

    def _parse_evaluation_response(self, response: str) -> Tuple[bool, str]:
        """
        Parse JSON response from AI evaluation.
        """
        try:
            # Find JSON in response (may have extra text)
            start = response.find('{')
            end = response.rfind('}') + 1

            if start != -1 and end > 0:
                json_part = response[start:end]
                data = json.loads(json_part)

                reasoning = data.get("reasoning", "No reasoning provided.")
                decision_str = data.get("decision", "NEUTRAL")

                decision = (decision_str == "TRUST_INCREASED")

                return decision, reasoning
            else:
                logger.warning(f"Could not find JSON in evaluation response: '{response[:200]}...'")

        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"JSON parse error in insight evaluation: {e} - Response: '{response[:200]}...'")

        return False, "(System: Could not parse evaluation response.)"
