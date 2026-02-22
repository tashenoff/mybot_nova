from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from datetime import datetime

class CharacterRelationship(BaseModel):
    character: str
    type: str
    description: str

class Character(BaseModel):
    id: str
    name: str
    sort_order: int
    world_id: str
    description: str
    short_description: Optional[str]
    image: str
    video: Optional[str] = None
    intro_image: Optional[str] = None
    home_image: Optional[str] = None
    avatar_url: Optional[str] = None
    enabled: bool
    premium_only: bool
    is_roleplay_bot: Optional[bool] = False
    relationships: Optional[List[CharacterRelationship]] = None
    chat_color: Optional[str] = None
    accent_color: Optional[str] = None

class Gift(BaseModel):
    id: str
    icon: str
    name: str
    crystal_price: int
    lewdness_boost: int
    image: str
    effect_description: str
    memory_prompt: str

class GiftHistoryItem(BaseModel):
    id: int
    user_id: int
    character_id: str
    gift_id: str
    gift_name: str
    crystal_price: int
    lewdness_boost: int
    purchased_at: datetime

class WorldRole(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    image: Optional[str] = None

class World(BaseModel):
    id: str
    name: str
    description: str
    image: str
    roles: Optional[List[WorldRole]] = None
    default_role: Optional[str] = None

class Scene(BaseModel):
    model_config = ConfigDict(extra='ignore')
    
    id: str
    name: str
    image: str
    intro_text: Optional[str] = None
    return_text: Optional[str] = None
    character_id: Optional[str] = None
    ai_prompt: Optional[str] = None
    ai_prompt_act1: Optional[str] = None
    ai_prompt_act2: Optional[str] = None
    ai_prompt_act3: Optional[str] = None
    ai_prompt_act4_finale: Optional[str] = None
    scene_prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    adult_content: Optional[bool] = False
    translations: Optional[dict] = None
    locked_name: Optional[str] = None
    unlock_threshold: Optional[int] = None
    pose_id: Optional[str] = None
    scene_type: Optional[str] = None
    object_prompts: Optional[dict] = None
    premium_required: Optional[bool] = False
    game_trigger: Optional[str] = None
    is_locked: Optional[bool] = False  # Добавлено для фронтенда - показывает заблокирована ли сцена

class Subscription(BaseModel):
    subscription_type: str
    is_premium: bool
    expires_at: Optional[datetime]
    created_at: datetime
    days_remaining: Optional[int]

class CrystalPack(BaseModel):
    id: str
    name: str
    description: str
    price: int
    crystal_amount: int
    image: str
    popular: Optional[bool] = False
    best_value: Optional[bool] = False

class SubscriptionPlan(BaseModel):
    id: str
    name: str
    description: str
    price: int
    duration_days: int
    features: List[str]
    image: str

class UserProfile(BaseModel):
    user_id: int
    user_full_name: Optional[str]
    user_username: Optional[str]
    stars_balance: int
    crystal_balance: int
    subscription: Subscription
    free_images_today: int
    bonus_images_today: int
    messages_today: int
    free_messages_limit: int
    created_at: datetime

class PricingResponse(BaseModel):
    crystals: List[CrystalPack]
    subscriptions: List[SubscriptionPlan]
    settings: dict

class CreateInvoiceRequest(BaseModel):
    item_type: str  # "crystal" or "subscription"
    item_id: str
    chat_id: int

class InvoiceResponse(BaseModel):
    invoice_url: str
    payload: str

class ClothingItem(BaseModel):
    id: str
    name: str
    description: str
    prompt_keywords: List[str]
    preview_url: str
    is_premium: bool
    price_id: Optional[str]
    price_crystals: Optional[int]
    is_available: bool
    is_purchased: bool

class CharacterClothingResponse(BaseModel):
    character_id: str
    items: List[ClothingItem]
    current_selection: Optional[str]
    user_has_premium: bool

class ClothingSelectionRequest(BaseModel):
    clothing_id: str

class ClothingSelectionResponse(BaseModel):
    success: bool
    message: str

class ClothingPurchaseRequest(BaseModel):
    character_id: str
    clothing_id: str

class ClothingPurchaseResponse(BaseModel):
    success: bool
    message: str
    crystal_cost: Optional[int]
    new_balance: Optional[int]

class HealthResponse(BaseModel):
    status: str
    message: str
