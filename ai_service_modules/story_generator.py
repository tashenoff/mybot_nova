"""
Story Generator
Handles generation of game mode stories and related AI interactions.
"""
import logging
from typing import Dict, Any, Optional
from ai_service_modules.openrouter_client import OpenRouterClient

logger = logging.getLogger(__name__)


class StoryGenerator:
    """Generates dynamic stories for game modes."""

    def __init__(self, api_client: OpenRouterClient):
        self.api_client = api_client

    async def generate_story(self, game_mode: Dict[str, Any]) -> Optional[str]:
        """
        Generate a unique story for a character using the game mode's prompt.
        """
        # Extract story prompt from game mode
        history_prompt = game_mode.get("rules", {}).get("dynamic_history_prompt")
        if not history_prompt:
            logger.warning("No dynamic_history_prompt found in game mode")
            return None

        logger.info("Generating dynamic story for game mode")

        messages = [{"role": "user", "content": history_prompt}]

        raw_story = await self.api_client.make_request(messages, temperature=0.8)

        if raw_story:
            processed_story = self._process_story_response(raw_story)
            if processed_story:
                logger.info(f"Successfully generated story: {processed_story[:100]}...")
                return processed_story

        logger.error("Failed to generate or process story")
        return None

    def _process_story_response(self, raw_response: str) -> Optional[str]:
        """
        Process AI response to extract the first valid story.
        """
        lines = raw_response.split('\n')

        # Filter out empty lines and unwanted patterns
        story_lines = [
            line.strip()
            for line in lines
            if line.strip() and
            "Версия" not in line and
            "Конечно" not in line and
            not line.strip().startswith("**")
        ]

        # Find the first story section
        first_story = []
        is_parsing_story = False

        for line in story_lines:
            # Check for numbered or bulleted list items
            if not is_parsing_story and line.rstrip(".").strip().replace("*", "").isdigit():
                is_parsing_story = True
            elif is_parsing_story and (line.startswith(("1.", "2.", "*", "-")) or line.rstrip(".").strip().replace("*", "").isdigit()):
                # Found the start of a new story, we're done
                break

            if is_parsing_story:
                cleaned_line = line.lstrip("1. ").lstrip("**").rstrip("**")
                first_story.append(cleaned_line)

        # Fallback: use the first non-empty line if no numbered sections found
        if not first_story and story_lines:
            first_story = [story_lines[0]]

        final_story = "\n".join(first_story).strip()

        return final_story if final_story else None
