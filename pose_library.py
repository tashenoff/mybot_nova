POSE_PATTERNS = {
    # Ключевые слова для поворота
    ("повернулась", "повернулся", "обернулась", "обернулся"): {
        "pose_name": None,  # Нет изображения позы, только текстовый промпт
        "pose_prompt": "looking over shoulder, profile view",
    },
    # Ключевые слова для вида сзади
    ("сзади", "со спины", "жопа", "жопу", "зад", "задницу", "ass"): {
        "pose_name": None,
        "pose_prompt": "from behind, view from behind, turned back",
    },
    # Вид сбоку
    ("сбоку", "в профиль"): {
        "pose_name": None,
        "pose_prompt": "profile view, side view",
    },
    # Поза на коленях
    ("на коленях", "на колени"): {
        "pose_name": None,
        "pose_prompt": "on knees, kneeling",
    },
    # Поза на четвереньках/раком
    ("doggystyle", "on all fours", "раком", "на четвереньках"): {
        "pose_name": "doggystyle",  # Имя позы для поиска в pose_library персонажа
        "pose_prompt": "doggystyle, on all fours, from behind",  # Фоллбэк если нет в pose_library
        "controlnet_model": "pose",  # Для ModelsLab ControlNet
        "controlnet_type": "pose",
        "negative_prompt_remove": []
    },
}

# Позы, которые считаются видом сзади, но не используют ControlNet
BACK_VIEW_POSES = ["from behind", "turned back"]

# Слова, описывающие переднюю часть тела, которые конфликтуют с видом сзади
FRONTAL_ANATOMY_KEYWORDS = [
    "грудь", "соски", "лицо", "глаза", "улыбка", "живот", "пупок", 
    "cleavage", "breasts", "face", "eyes", "smile", "belly", "navel"
]
