"""
Archetype Interpreter - Generates prompts from archetypes and applies synergies
"""

from typing import Dict, Optional
from .archetype_loader import ArchetypeLoader


class ArchetypeInterpreter:
    """
    Interprets archetype data and generates prompt additions.
    Applies synergies based on psychological profile values.
    """
    
    def __init__(self, archetype_loader: Optional[ArchetypeLoader] = None):
        """
        Initialize the ArchetypeInterpreter.
        
        Args:
            archetype_loader: ArchetypeLoader instance. If None, creates new one.
        """
        self.loader = archetype_loader or ArchetypeLoader()
    
    def generate_archetype_prompt(
        self,
        archetype_id: str,
        character_name: str = "персонаж"
    ) -> str:
        """
        Generate base archetype prompt.
        
        Args:
            archetype_id: The archetype ID (e.g., 'caregiver')
            character_name: Name of the character for template substitution
            
        Returns:
            Archetype prompt string, or empty string if archetype not found
        """
        archetype = self.loader.load_archetype(archetype_id)
        if not archetype:
            return ""
        
        # Get prompt template and substitute character name
        template = archetype.get('prompt_template', '')
        return template.replace('{name}', character_name)
    
    def apply_synergies(
        self,
        archetype_id: str,
        psychological_profile: Dict[str, int]
    ) -> str:
        """
        Apply synergies based on psychological profile values.
        
        Args:
            archetype_id: The archetype ID
            psychological_profile: Dictionary with trait values (e.g., {'empathy': 75, ...})
            
        Returns:
            Synergy prompt additions based on trait values
        """
        archetype = self.loader.load_archetype(archetype_id)
        if not archetype or 'synergies' not in archetype:
            return ""
        
        synergies = archetype['synergies']
        synergy_prompts = []
        
        # Check each trait and apply corresponding synergies
        for trait, value in psychological_profile.items():
            # High values (> 70)
            if value > 70:
                high_key = f"high_{trait}"
                if high_key in synergies:
                    synergy_prompts.append(synergies[high_key])
            
            # Low values (< 30)
            elif value < 30:
                low_key = f"low_{trait}"
                if low_key in synergies:
                    synergy_prompts.append(synergies[low_key])
        
        return " ".join(synergy_prompts) if synergy_prompts else ""
    
    def get_full_archetype_context(
        self,
        archetype_id: str,
        character_name: str,
        psychological_profile: Dict[str, int]
    ) -> str:
        """
        Generate complete archetype context including base prompt and synergies.
        
        Args:
            archetype_id: The archetype ID
            character_name: Name of the character
            psychological_profile: Psychological trait values
            
        Returns:
            Complete archetype prompt with synergies applied
        """
        base_prompt = self.generate_archetype_prompt(archetype_id, character_name)
        synergies = self.apply_synergies(archetype_id, psychological_profile)
        
        if synergies:
            return f"{base_prompt} {synergies}"
        return base_prompt
    
    def get_archetype_info(self, archetype_id: str) -> Optional[Dict]:
        """
        Get complete archetype information.
        
        Args:
            archetype_id: The archetype ID
            
        Returns:
            Dictionary containing all archetype data
        """
        return self.loader.load_archetype(archetype_id)
