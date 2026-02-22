"""
Константы для сервиса генерации изображений
"""

class ImageConstants:
    """Константы для работы с изображениями"""
    
    # Ключевые слова для анализа промптов
    CLOTHING_KEYWORDS = [
        "underwear", "panties", "lingerie", "bra", "bikini", "swimsuit",
        "dress", "blouse", "skirt", "stockings",
        "нижнее белье", "трусики", "лифчик", "бикини", "купальник",
        "платье", "блузка", "юбка", "чулки"
    ]
    
    NUDITY_KEYWORDS = [
        "nude", "naked", "topless", "bottomless", 
        "голая", "обнаженная", "топлес"
    ]
    
    NEGATION_KEYWORDS = [
        "without", "no ", "not wearing", 
        "без", "не носит"
    ]
    
    BACK_VIEW_KEYWORDS = [
        "back turned", "from behind", "view from behind",
        "вид со спины", "со спины", "doggystyle", "on all fours",
        "раком", "на четвереньках"
    ]
    
    # Настройки по умолчанию
    DEFAULT_NEGATIVE_PROMPT = (
        "(bad eyes:1.2), (asymmetric eyes:1.1), (deformed:1.2), (bad anatomy:1.2), (extra limbs:1.2), (missing limbs:1.2), (mutated hands and fingers:1.3), (bad hands:1.2), (extra fingers:1.2), (cloned face:1.2), (duplicate:1.2), (low quality:1.3), (blurry:1.3), jpeg artifacts, signature, watermark, text, error"
    )
    
    WAVESPEED_NEGATIVE_PROMPT = (
        "(bad eyes:1.2), (asymmetric eyes:1.1), "
        "overly realistic, photorealistic, skin pores, censored, mosaic, blurry genital, smooth crotch, patch,"
        "(bad hands:1.3), (extra fingers:1.3), (fused fingers:1.3), poorly drawn, bad anatomy, deformed, error, "
        "text, watermark, signature"
    )
    
    # Модели по умолчанию  
    WAVESPEED_DEFAULT_MODEL = "flux-dev-lora-ultra-fast"
    
    # Таймауты и лимиты
    API_TIMEOUT = 120.0
    MAX_RETRIES = 3
    BASE_DELAY = 1.0
    MAX_POLLS = 30
