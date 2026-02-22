"""
Psychological Profile API
API endpoints for managing character psychological profiles and archetypes
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import json
import os

router = APIRouter()


class PsychologicalProfileUpdate(BaseModel):
    """Model for updating psychological profile"""
    archetype_id: Optional[str] = None
    empathy: Optional[int] = None
    critical_thinking: Optional[int] = None
    manipulativeness: Optional[int] = None
    vulnerability: Optional[int] = None


@router.get("/psychological-config")
async def get_psychological_config():
    """
    Get complete psychological configuration including:
    - Trait definitions
    - Archetype list
    - Slider labels for each archetype
    - Interpretation templates
    """
    try:
        # Load psychological config
        psych_config_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'psychological_profile_system',
            'config',
            'psychological_config.json'
        )
        
        with open(psych_config_path, 'r', encoding='utf-8') as f:
            psych_config = json.load(f)
        
        # Load archetypes config
        archetypes_config_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'psychological_profile_system',
            'config',
            'archetypes_config.json'
        )
        
        with open(archetypes_config_path, 'r', encoding='utf-8') as f:
            archetypes_config = json.load(f)
        
        # Combine configs
        return {
            "traits": psych_config.get("traits", {}),
            "archetypes": archetypes_config.get("archetypes", {}),
            "slider_labels": psych_config.get("archetype_slider_labels", {}),
            "interpretation_templates": psych_config.get("interpretation_templates", {})
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading config: {str(e)}")


@router.patch("/users/{user_id}/characters/{character_id}/psychological-profile")
async def update_psychological_profile(
    user_id: int,
    character_id: str,
    profile_update: PsychologicalProfileUpdate
):
    """
    Update user's psychological profile for a character
    Stores in database per user
    """
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
        from database import save_psychological_profile
        
        # Сохраняем в БД
        await save_psychological_profile(
            user_id=user_id,
            character_id=character_id,
            archetype_id=profile_update.archetype_id,
            empathy=profile_update.empathy if profile_update.empathy is not None else 50,
            critical_thinking=profile_update.critical_thinking if profile_update.critical_thinking is not None else 50,
            manipulativeness=profile_update.manipulativeness if profile_update.manipulativeness is not None else 50,
            vulnerability=profile_update.vulnerability if profile_update.vulnerability is not None else 50
        )
        
        return {
            "success": True,
            "user_id": user_id,
            "character_id": character_id,
            "message": "Psychological profile updated successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating profile: {str(e)}")


@router.get("/users/{user_id}/characters/{character_id}/psychological-profile")
async def get_character_psychological_profile(user_id: int, character_id: str):
    """
    Get user's psychological profile for a character from database
    """
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
        from database import get_psychological_profile
        
        # Получаем из БД
        profile = await get_psychological_profile(user_id, character_id)
        
        return {
            "user_id": user_id,
            "character_id": character_id,
            "archetype_id": profile.get('archetype_id'),
            "current_values": {
                "empathy": profile.get('empathy', 50),
                "critical_thinking": profile.get('critical_thinking', 50),
                "manipulativeness": profile.get('manipulativeness', 50),
                "vulnerability": profile.get('vulnerability', 50)
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting profile: {str(e)}")
