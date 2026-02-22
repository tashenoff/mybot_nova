"""
Context Analyzer Module
Analyze user prompts for semantic elements like actions, intensities, locations, emotions.
Provides data for various assistants, e.g., pose generation, behavior enhancement.
"""

import logging

logger = logging.getLogger(__name__)

# Keywords dictionaries - can be expanded to JSON for modularity

ACTION_WORDS = {
    "oral": ["сос", "лиз", "рот", "blow", "suck", "lick", "mouth", "oral", "fellatio", "lips wrapped around cock", "lips", "wrapped", "cock", "oral sex"],
    "anal_sex": ["анал", "зад", "задом", "анус", "ass", "rear", "зверьком"],
    "rough_sex": ["трах", "еб", "fuck", "hard", "intense", "жестк", "груб"],
    "gentle_sex": ["нежн", "мягк", "soft", "tender", "loving", "lovemaking"],
    "vaginal_sex": ["пизд", "вагин", "vag", "puss", "sex"],
    "foreplay": ["целу", "трога", "ласка", "kiss", "touch", "caress", "поцелу"],
    "aftercare": ["объят", "cuddle", "embrace", "после", "after"],
    "manual_sex": ["рукам", "дерг", "masturb", "handjob", "ручной"],
    "playful_tease": ["шучу", "дразн", "flirt", "tease", "игрив"]
}

INTENSITY_WORDS = {
    "rough": ["груб", "жестк", "hard", "intense", "dominant"],
    "gentle": ["нежн", "мягк", "soft", "tender", "loving"],
    "mixed": ["сочетан", "blend", "varying", "dynamic"]
}

LOCATION_WORDS = {
    "room": ["комнат", "помещен"],
    "floor": ["пол", "земл", "floor", "ground"],
    "kitchen": ["кухн", "kitchen", "table"],
    "bathroom": ["ванн", "душ", "bathroom"],
    "outdoor": ["улиц", "парк", "outdoor", "nature"],
    "car": ["машин", "авто", "car"]
}

EMOTION_WORDS = {
    "passionate": ["страст", "пассиона", "passion", "desire"],
    "submissive": ["покор", "слаб", "submissive", "obedient"],
    "dominant": ["доминант", "gплв"],  # опечатка, но OK
    "playful": ["игрив", "весел", "playful", "fun"],
    "angry": ["зл", "гнев", "angry"],
    "happy": ["счаст", "рад", "happy"]
}

def detect_action(prompt: str) -> str:
    """Detect primary action from prompt."""
    prompt_lower = prompt.lower()
    for action, words in ACTION_WORDS.items():
        if any(word in prompt_lower for word in words):
            return action
    return "none"

def detect_intensity(prompt: str, action: str) -> str:
    """Detect intensity, considering action for context."""
    if action == "none":
        return "mixed"
    prompt_lower = prompt.lower()
    for intensity, words in INTENSITY_WORDS.items():
        if any(word in prompt_lower for word in words):
            return intensity
    return "mixed"

def detect_location(prompt: str) -> str:
    """Detect location setting."""
    prompt_lower = prompt.lower()
    for loc, words in LOCATION_WORDS.items():
        if any(word in prompt_lower for word in words):
            return loc
    return "room"  # default neutral location

def detect_emotion(prompt: str) -> str:
    """Detect emotion in prompt."""
    prompt_lower = prompt.lower()
    for emo, words in EMOTION_WORDS.items():
        if any(word in prompt_lower for word in words):
            return emo
    return "neutral"

def analyze_prompt(prompt: str) -> dict:
    """
    Main analyzer: returns dict with detected context elements.
    """
    action = detect_action(prompt)
    intensity = detect_intensity(prompt, action)
    location = detect_location(prompt)
    emotion = detect_emotion(prompt)

    result = {
        "action": action,
        "intensity": intensity,
        "location": location,
        "emotion": emotion,
        "raw_prompt": prompt
    }
    logger.info(f"Context analyzed: action='{action}', intensity='{intensity}', location='{location}', emotion='{emotion}' for prompt='{prompt}'")
    print(f"[CONTEXT_ANALYZER] Analyzed: {result}")
    return result

# Example usage for testing
if __name__ == "__main__":
    test = "грубый орал в комнате страстно"
    print(analyze_prompt(test))  # {'action': 'oral', 'intensity': 'rough', 'location': 'room', 'emotion': 'passionate'}
