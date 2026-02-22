"""
Archetype Loader - Loads and manages character archetypes from configuration
"""

import json
import os
from typing import Dict, Optional, List
from pathlib import Path


class ArchetypeLoader:
    """
    Loads character archetypes from the archetypes configuration file.
    Provides methods to retrieve archetypes by ID and list all available archetypes.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the ArchetypeLoader.
        
        Args:
            config_path: Path to archetypes_config.json. If None, uses default location.
        """
        if config_path is None:
            # Default path relative to this file
            current_dir = Path(__file__).parent
            config_path = current_dir / '../config/archetypes_config.json'
        
        self.config_path = Path(config_path)
        self._archetypes: Optional[Dict] = None
        
    def _load_config(self) -> Dict:
        """
        Load the archetypes configuration file.
        
        Returns:
            Dictionary containing all archetypes
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            json.JSONDecodeError: If config file is invalid JSON
        """
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Archetypes config file not found at: {self.config_path}"
            )
            
        with open(self.config_path, 'r', encoding='utf-8') as file:
            config = json.load(file)
            
        return config.get('archetypes', {})
    
    def get_archetypes(self) -> Dict:
        """
        Get all archetypes. Cached after first load.
        
        Returns:
            Dictionary of all archetypes
        """
        if self._archetypes is None:
            self._archetypes = self._load_config()
        return self._archetypes
    
    def load_archetype(self, archetype_id: str) -> Optional[Dict]:
        """
        Load a specific archetype by ID.
        
        Args:
            archetype_id: The ID of the archetype (e.g., 'caregiver', 'jester')
            
        Returns:
            Dictionary containing archetype data, or None if not found
        """
        archetypes = self.get_archetypes()
        return archetypes.get(archetype_id)
    
    def get_all_archetype_ids(self) -> List[str]:
        """
        Get list of all available archetype IDs.
        
        Returns:
            List of archetype IDs
        """
        archetypes = self.get_archetypes()
        return list(archetypes.keys())
    
    def get_archetype_names(self) -> Dict[str, str]:
        """
        Get mapping of archetype IDs to their display names.
        
        Returns:
            Dictionary mapping archetype_id to name
        """
        archetypes = self.get_archetypes()
        return {
            archetype_id: archetype.get('name', archetype_id)
            for archetype_id, archetype in archetypes.items()
        }
    
    def reload(self):
        """
        Force reload of archetypes from configuration file.
        Useful for development/testing.
        """
        self._archetypes = None
        self.get_archetypes()
