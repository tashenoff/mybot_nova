"""
Модуль фильтрации поз по типу сцены.
Предотвращает появление интимных поз в обычных сценах.
"""

import logging

logger = logging.getLogger(__name__)

# Интимные позы которые НЕ должны появляться в обычных сценах
INTIMATE_POSES = {
    "doggystyle",
    "suck", 
    "double_suck",  # Поза: сосет два члена
    "anal_oral_front",  # Поза: анал сзади + орал спереди
    "cum_in_mouth_kneeling",  # Поза: кончает в рот на коленях
    "show_breasts",  # Поза: показывает грудь руками
    "deep_throat_fucking",  # Поза: глубокий минет с трахом в горло
    "from_behind",
    "missionary",
    "cowgirl",
    "spooning",
    "reverse_cowgirl",
    "legs_up",
    "kneeling",  # может быть интимной в определенном контексте
    "lotus"
}

# Безопасные позы для любых сцен
SAFE_POSES = {
    "sitting",
    "standing_front", 
    "profile_view",
    "looking_over_shoulder",
    "standing_confident",
    "standing_elegant", 
    "standing_seductive",
    "standing_casual",
    "standing_pose",
    "turning_graceful",
    "lying_on_side",
    "standing_against_wall",
    "pose_side_elegant"
}

# Интимные сцены где разрешены любые позы
INTIMATE_SCENES = {
    "intimate_talk",     # Откровенный разговор +18
    "teacher_strict",    # Строгий урок +18 
    "teacher_seductive", # Урок соблазнения +18
    "streamer_f",        # Флиртовый режим +18
    "streamer_d",        # Донат за удовольствие +18
    "selena_hunt",       # Охота в ночи +18
    "v_sed",             # Танец с тьмой +18
    "blood_ritual",      # Кровавый ритуал +18
    "a_r_s",             # Соблазн в тенях Анубиса +18
    "mia_leak",          # Компромат на Мию +18
    "cat_stuck",         # Кошка в ловушке +18
    "emily_sed",         # Соблазн в особняке +18
    "cat_sed",           # Танец в тенях (соблазнительная)
    "moonlit_r",
    "club_conf",        # Ночь в клубе (провокационная)
    "shadow_me",         # Тени интриг (провокационная)
    "desert_sed",        # Танец под звёздами (соблазнительная)
    "bar_mishap", 
    "vampire_castle",# Пьяный переполох в баре
    "emily_library",      
    # Можно добавить другие интимные сцены
}

# Обычные сцены где интимные позы должны быть заблокированы
SAFE_SCENES = {
    "tavern_encounter",
    "private_lesson", 
  
    "random",
    "moscow_apartment",
    "sister_room",
    "trainer_intro",
    "art_class",
    "elf_forest_encounter",
    "moonlit_encounter",
    "boldino_autumn",
    "steppe_evening",
    "dragon_throne_hall",
    "forest_dual_encounter",
    "bunker_trade",
    "nika_club",
    "kris_scene",
    "mia_studio",
    "cyber_hub",
    "selena_training",
    "yu1i_exam",
    "kira_stalk",
    "kira_training",
    "viktor_d",
    "blood_oath",
    "viktor_tr",
    "nef_throne",
    "rit_of_ra",
    "neferit_tr"
}

def is_pose_allowed_in_scene(pose_name: str, scene_id: str) -> bool:
    """
    Проверяет, разрешена ли поза в данной сцене.
    
    Args:
        pose_name: Название позы
        scene_id: ID сцены
        
    Returns:
        True если поза разрешена, False если заблокирована
    """
    if not pose_name or not scene_id:
        return True
        
    # Если сцена интимная - разрешены все позы
    if scene_id in INTIMATE_SCENES:
        logger.info(f"🔓 [POSE_FILTER] Интимная сцена '{scene_id}' - все позы разрешены")
        return True
    
    # Если сцена обычная - проверяем позу
    if scene_id in SAFE_SCENES:
        if pose_name in INTIMATE_POSES:
            logger.warning(f"🚫 [POSE_FILTER] БЛОКИРОВАНА интимная поза '{pose_name}' в обычной сцене '{scene_id}'")
            return False
        else:
            logger.info(f"✅ [POSE_FILTER] Безопасная поза '{pose_name}' разрешена в сцене '{scene_id}'")
            return True
    
    # Для неизвестных сцен - осторожный подход, блокируем интимные позы
    if pose_name in INTIMATE_POSES:
        logger.warning(f"⚠️ [POSE_FILTER] БЛОКИРОВАНА интимная поза '{pose_name}' в неизвестной сцене '{scene_id}'")
        return False
    
    logger.info(f"✅ [POSE_FILTER] Поза '{pose_name}' разрешена в сцене '{scene_id}'")
    return True

def get_fallback_pose(scene_id: str) -> str:
    """
    Возвращает безопасную позу для замены заблокированной.
    
    Args:
        scene_id: ID сцены
        
    Returns:
        Название безопасной позы
    """
    # Для интимных сцен тоже можем вернуть что-то мягкое
    if scene_id in INTIMATE_SCENES:
        return "standing_seductive"
    
    # Для обычных сцен - нейтральная поза
    return "standing_elegant"

def filter_pose_for_scene(pose_name: str, scene_id: str) -> str:
    """
    Фильтрует позу для сцены. Если поза не разрешена, возвращает безопасную альтернативу.
    
    Args:
        pose_name: Название позы
        scene_id: ID сцены
        
    Returns:
        Разрешенное название позы (оригинал или замена)
    """
    if is_pose_allowed_in_scene(pose_name, scene_id):
        return pose_name
    
    fallback = get_fallback_pose(scene_id)
    logger.info(f"🔄 [POSE_FILTER] Заменяю '{pose_name}' на '{fallback}' для сцены '{scene_id}'")
    return fallback
