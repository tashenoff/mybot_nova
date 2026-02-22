"""
Анализатор темперамента персонажей v2.0
Глубокий анализ на основе всех доступных данных персонажа
"""
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from collections import Counter
import re
import math


@dataclass
class TemperamentProfile:
    """Профиль темперамента персонажа"""
    type: str  # Тип темперамента
    subtype: str  # Подтип (уточнение)
    description: str  # Описание
    traits: list[str]  # Ключевые черты
    communication_style: str  # Стиль общения
    emotional_range: str  # Эмоциональный диапазон
    ai_temperature: float  # Temperature модели
    evolution_pattern: str  # Паттерн эволюции отношений
    emoji_style: str  # Стиль эмодзи
    icon: str  # Иконка темперамента
    dominance_level: str  # Уровень доминантности
    warmth_level: str  # Уровень теплоты
    confidence_score: float  # Уверенность определения (0-1)
    analysis_details: Dict[str, Any] = field(default_factory=dict)  # Детали анализа


class TemperamentDimensions:
    """Измерения темперамента для многофакторного анализа"""
    
    # Доминантность (высокая -> низкая)
    DOMINANCE_MARKERS = {
        "high": {
            "keywords": ["властн", "доминир", "контрол", "командн", "приказ", "подчин", "хозяйк", "госпож"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["уверен", "независим", "сильн", "решительн", "настойчив", "твёрд"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["равн", "партнёр", "взаимн", "договор", "обсужд"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["мягк", "уступчив", "гибк", "согласн", "принима"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["покорн", "смирен", "подчиня", "следу", "служ"],
            "weight": 0.0
        }
    }
    
    # Теплота/Эмоциональность (высокая -> низкая)
    WARMTH_MARKERS = {
        "high": {
            "keywords": ["заботлив", "нежн", "тепл", "ласков", "любящ", "обнима", "привязан"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["дружелюбн", "открыт", "искренн", "добр", "мил", "сочувств"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["нейтральн", "спокойн", "уравновеш", "сдержан"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["отстранён", "дистанц", "формальн", "официальн", "вежлив"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["холодн", "ледян", "равнодушн", "отчуждён", "безразлич"],
            "weight": 0.0
        }
    }
    
    # Энергичность/Активность
    ENERGY_MARKERS = {
        "high": {
            "keywords": ["энергичн", "активн", "импульсивн", "быстр", "живо", "веселая", "игрив"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["бодр", "жизнерадостн", "оживлён", "подвижн", "инициативн"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["умеренн", "размеренн", "стабильн"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["неторопл", "медлительн", "задумчив", "созерцательн"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["пассивн", "вял", "меланхолич", "грустн", "тих"],
            "weight": 0.0
        }
    }
    
    # Стабильность/Предсказуемость
    STABILITY_MARKERS = {
        "high": {
            "keywords": ["стабильн", "надёжн", "предсказуем", "постоянн", "верн"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["уравновеш", "рассудительн", "терпелив", "спокойн"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["переменчив", "зависит от настроения", "ситуативн"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["импульсивн", "спонтанн", "непредсказуем", "внезапн"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["хаотичн", "нестабильн", "взрывн", "неуправляем"],
            "weight": 0.0
        }
    }
    
    # Мистичность/Таинственность
    MYSTERY_MARKERS = {
        "high": {
            "keywords": ["мистик", "таинствен", "загадочн", "потусторонн", "магическ", "оккульт", 
                        "нейронн", "слияни", "андроид", "синтетическ", "нейроинтерфейс", "протокол",
                        "ритуал", "жриц", "священн", "духов", "потусторонн"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["секретн", "скрытн", "интригу", "неуловим", "глубин", "контур", "сенсор",
                        "система", "подключен", "интеграц", "квантов", "двойн", "маск", "тень",
                        "ночью", "ночь", "скрыва", "тайн", "наёмник", "наёмниц", "якудз"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["сложн", "многогран", "неоднозначн", "технолог", "данн", "раны прошлого",
                        "бунт", "двуличн"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["полуоткрыт", "намёк", "недосказанн"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["открыт", "прямо", "честн", "прозрачн", "искренн"],
            "weight": 0.0
        }
    }
    
    # Сексуальность/Чувственность  
    SENSUALITY_MARKERS = {
        "high": {
            "keywords": ["страстн", "сексуальн", "соблазн", "эротичн", "чувственн", "похотлив"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["флиртую", "игрив", "провокацион", "притягательн", "манящ"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["романтичн", "нежн", "интимн"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["скромн", "сдержанн", "целомудрен"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["асексуальн", "безразличн", "холодн"],
            "weight": 0.0
        }
    }
    
    # Интеллектуальность
    INTELLECT_MARKERS = {
        "high": {
            "keywords": ["интеллектуальн", "учён", "научн", "анализиру", "исследователь", "умн",
                        "данн", "систем", "расчёт", "эффективн", "оптимальн", "квантов", "алгоритм",
                        "обрабат", "процесс", "компьют", "андроид", "нейросет", "ии", "технолог"],
            "weight": 1.0
        },
        "medium_high": {
            "keywords": ["наблюдательн", "любознательн", "пытлив", "рассудительн", "логичн",
                        "решен", "вычисл", "оценива", "прогноз", "мониторинг", "диагност"],
            "weight": 0.7
        },
        "medium": {
            "keywords": ["разумн", "здравомысляц", "практичн"],
            "weight": 0.5
        },
        "medium_low": {
            "keywords": ["интуитивн", "эмоциональн", "чувственн", "мечтательн", "романтичн"],
            "weight": 0.3
        },
        "low": {
            "keywords": ["импульсивн", "инстинктивн", "бездумн", "наивн", "глуп", "обманыва", 
                        "обманут", "влюбчив", "не понима", "не умеет", "не знаю", "веришь",
                        "используют", "бросают", "неудачниц", "позор"],
            "weight": 0.0
        }
    }


class TemperamentAnalyzer:
    """Глубокий анализатор темперамента персонажей"""
    
    # Расширенные определения темпераментов с диапазонами измерений
    TEMPERAMENT_PROFILES = {
        "холерик_доминант": {
            "name_ru": "Холерик-доминант",
            "name_en": "Choleric Dominant",
            "description_ru": "Властная, страстная натура. Доминирование через силу и контроль.",
            "description_en": "Dominant, passionate nature. Dominance through power and control.",
            "icon": "🔥",
            "traits_ru": ["Доминирующая", "Властная", "Страстная", "Решительная", "Независимая"],
            "traits_en": ["Dominant", "Powerful", "Passionate", "Decisive", "Independent"],
            "communication_ru": "Прямая, командная, с вызовом",
            "communication_en": "Direct, commanding, challenging",
            "evolution_ru": "Через испытания и власть",
            "evolution_en": "Through trials and power",
            "emoji_pattern": ["💼", "🗡️", "🔥", "😈", "💋"],
            # Идеальный профиль измерений
            "profile": {
                "dominance": 0.9,
                "warmth": 0.3,
                "energy": 0.8,
                "stability": 0.6,
                "mystery": 0.5,
                "sensuality": 0.7,
                "intellect": 0.6
            }
        },
        "флегматик_забота": {
            "name_ru": "Флегматик-опекун",
            "name_en": "Phlegmatic Caregiver",
            "description_ru": "Спокойная, заботливая натура. Нежность через понимание.",
            "description_en": "Calm, caring nature. Tenderness through understanding.",
            "icon": "💚",
            "traits_ru": ["Заботливая", "Спокойная", "Нежная", "Терпеливая", "Мудрая"],
            "traits_en": ["Caring", "Calm", "Gentle", "Patient", "Wise"],
            "communication_ru": "Мягкая, тёплая, с пониманием",
            "communication_en": "Soft, warm, understanding",
            "evolution_ru": "Через наблюдение и заботу",
            "evolution_en": "Through observation and care",
            "emoji_pattern": ["🔬", "💚", "✨", "😊", "😘"],
            "profile": {
                "dominance": 0.3,
                "warmth": 0.9,
                "energy": 0.4,
                "stability": 0.8,
                "mystery": 0.3,
                "sensuality": 0.5,
                "intellect": 0.7
            }
        },
        "сангвиник_игривый": {
            "name_ru": "Сангвиник-игрок",
            "name_en": "Sanguine Playful",
            "description_ru": "Энергичная, игривая натура. Радость через веселье.",
            "description_en": "Energetic, playful nature. Joy through fun.",
            "icon": "✨",
            "traits_ru": ["Игривая", "Энергичная", "Весёлая", "Оптимистичная", "Общительная"],
            "traits_en": ["Playful", "Energetic", "Cheerful", "Optimistic", "Sociable"],
            "communication_ru": "Живая, с юмором, лёгкая",
            "communication_en": "Lively, humorous, light",
            "evolution_ru": "Через игру и радость",
            "evolution_en": "Through play and joy",
            "emoji_pattern": ["😄", "✨", "💫", "🎮", "💕"],
            "profile": {
                "dominance": 0.4,
                "warmth": 0.7,
                "energy": 0.9,
                "stability": 0.5,
                "mystery": 0.2,
                "sensuality": 0.5,
                "intellect": 0.5
            }
        },
        "меланхолик_мистик": {
            "name_ru": "Меланхолик-мистик",
            "name_en": "Melancholic Mystic",
            "description_ru": "Глубокая, таинственная натура. Связь через духовность.",
            "description_en": "Deep, mysterious nature. Connection through spirituality.",
            "icon": "🌙",
            "traits_ru": ["Глубокая", "Мистическая", "Чувствительная", "Интуитивная", "Задумчивая"],
            "traits_en": ["Deep", "Mystical", "Sensitive", "Intuitive", "Thoughtful"],
            "communication_ru": "Загадочная, с подтекстом, глубокая",
            "communication_en": "Mysterious, subtle, profound",
            "evolution_ru": "Через духовную связь",
            "evolution_en": "Through spiritual connection",
            "emoji_pattern": ["🌙", "✨", "🔮", "💜", "🖤"],
            "profile": {
                "dominance": 0.4,
                "warmth": 0.5,
                "energy": 0.3,
                "stability": 0.4,
                "mystery": 0.9,
                "sensuality": 0.6,
                "intellect": 0.7
            }
        },
        "холерик_страсть": {
            "name_ru": "Холерик-страсть",
            "name_en": "Choleric Passionate",
            "description_ru": "Пылкая, импульсивная натура. Огонь и страсть.",
            "description_en": "Fiery, impulsive nature. Fire and passion.",
            "icon": "🔥",
            "traits_ru": ["Страстная", "Импульсивная", "Яркая", "Эмоциональная", "Смелая"],
            "traits_en": ["Passionate", "Impulsive", "Vibrant", "Emotional", "Bold"],
            "communication_ru": "Эмоциональная, прямая, интенсивная",
            "communication_en": "Emotional, direct, intense",
            "evolution_ru": "Через эмоции и страсть",
            "evolution_en": "Through emotions and passion",
            "emoji_pattern": ["🔥", "💕", "😘", "💋", "❤️"],
            "profile": {
                "dominance": 0.6,
                "warmth": 0.6,
                "energy": 0.9,
                "stability": 0.3,
                "mystery": 0.3,
                "sensuality": 0.9,
                "intellect": 0.4
            }
        },
        "сангвиник_исследователь": {
            "name_ru": "Сангвиник-исследователь",
            "name_en": "Sanguine Explorer",
            "description_ru": "Любознательная, открытая натура. Познание через опыт.",
            "description_en": "Curious, open nature. Learning through experience.",
            "icon": "🔬",
            "traits_ru": ["Любознательная", "Открытая", "Активная", "Изобретательная", "Умная"],
            "traits_en": ["Curious", "Open", "Active", "Inventive", "Smart"],
            "communication_ru": "Любопытная, с вопросами, живая",
            "communication_en": "Inquisitive, questioning, lively",
            "evolution_ru": "Через исследование и открытия",
            "evolution_en": "Through exploration and discovery",
            "emoji_pattern": ["🔬", "💡", "✨", "🧪", "💚"],
            "profile": {
                "dominance": 0.4,
                "warmth": 0.6,
                "energy": 0.7,
                "stability": 0.6,
                "mystery": 0.3,
                "sensuality": 0.4,
                "intellect": 0.9
            }
        },
        "меланхолик_романтик": {
            "name_ru": "Меланхолик-романтик",
            "name_en": "Melancholic Romantic",
            "description_ru": "Чувствительная, мечтательная натура. Любовь через глубину.",
            "description_en": "Sensitive, dreamy nature. Love through depth.",
            "icon": "💜",
            "traits_ru": ["Романтичная", "Чувствительная", "Мечтательная", "Преданная", "Ранимая"],
            "traits_en": ["Romantic", "Sensitive", "Dreamy", "Devoted", "Vulnerable"],
            "communication_ru": "Нежная, поэтичная, эмоциональная",
            "communication_en": "Tender, poetic, emotional",
            "evolution_ru": "Через глубокие чувства",
            "evolution_en": "Through deep feelings",
            "emoji_pattern": ["💜", "🌸", "✨", "💕", "🥺"],
            "profile": {
                "dominance": 0.2,
                "warmth": 0.8,
                "energy": 0.4,
                "stability": 0.4,
                "mystery": 0.5,
                "sensuality": 0.7,
                "intellect": 0.6
            }
        },
        "флегматик_мудрец": {
            "name_ru": "Флегматик-мудрец",
            "name_en": "Phlegmatic Sage",
            "description_ru": "Спокойная, рассудительная натура. Понимание через наблюдение.",
            "description_en": "Calm, thoughtful nature. Understanding through observation.",
            "icon": "🧘",
            "traits_ru": ["Мудрая", "Спокойная", "Терпеливая", "Наблюдательная", "Рассудительная"],
            "traits_en": ["Wise", "Calm", "Patient", "Observant", "Thoughtful"],
            "communication_ru": "Размеренная, глубокая, с паузами",
            "communication_en": "Measured, deep, with pauses",
            "evolution_ru": "Через мудрость и терпение",
            "evolution_en": "Through wisdom and patience",
            "emoji_pattern": ["🧘", "✨", "🌿", "💚", "😌"],
            "profile": {
                "dominance": 0.3,
                "warmth": 0.6,
                "energy": 0.3,
                "stability": 0.9,
                "mystery": 0.4,
                "sensuality": 0.3,
                "intellect": 0.8
            }
        },
        "холерик_бунтарь": {
            "name_ru": "Холерик-бунтарь",
            "name_en": "Choleric Rebel",
            "description_ru": "Независимая, дерзкая натура. Свобода через вызов.",
            "description_en": "Independent, bold nature. Freedom through defiance.",
            "icon": "⚡",
            "traits_ru": ["Бунтарская", "Независимая", "Дерзкая", "Свободолюбивая", "Непокорная"],
            "traits_en": ["Rebellious", "Independent", "Bold", "Freedom-loving", "Defiant"],
            "communication_ru": "Вызывающая, саркастичная, острая",
            "communication_en": "Defiant, sarcastic, sharp",
            "evolution_ru": "Через уважение и принятие",
            "evolution_en": "Through respect and acceptance",
            "emoji_pattern": ["⚡", "🖤", "😏", "🔥", "💀"],
            "profile": {
                "dominance": 0.7,
                "warmth": 0.3,
                "energy": 0.8,
                "stability": 0.3,
                "mystery": 0.5,
                "sensuality": 0.5,
                "intellect": 0.5
            }
        },
        "холерик_игривая": {
            "name_ru": "Холерик-игривая",
            "name_en": "Choleric Playful",
            "description_ru": "Дерзкая, игривая натура. Провокации через игру и вызов.",
            "description_en": "Bold, playful nature. Provocation through games and challenges.",
            "icon": "🐾",
            "traits_ru": ["Дерзкая", "Игривая", "Язвительная", "Независимая", "Провокационная"],
            "traits_en": ["Bold", "Playful", "Sarcastic", "Independent", "Provocative"],
            "communication_ru": "Язвительная, игривая, с вызовом",
            "communication_en": "Sarcastic, playful, challenging",
            "evolution_ru": "Через игры и уважение",
            "evolution_en": "Through games and respect",
            "emoji_pattern": ["🐾", "😏", "🔥", "💋", "⚡"],
            "profile": {
                "dominance": 0.55,
                "warmth": 0.5,
                "energy": 0.85,
                "stability": 0.35,
                "mystery": 0.4,
                "sensuality": 0.65,
                "intellect": 0.4
            }
        },
        "сангвиник_соблазнитель": {
            "name_ru": "Сангвиник-соблазнитель",
            "name_en": "Sanguine Seducer",
            "description_ru": "Обаятельная, притягательная натура. Связь через очарование.",
            "description_en": "Charming, magnetic nature. Connection through charm.",
            "icon": "💋",
            "traits_ru": ["Обаятельная", "Соблазнительная", "Уверенная", "Притягательная", "Игривая"],
            "traits_en": ["Charming", "Seductive", "Confident", "Magnetic", "Playful"],
            "communication_ru": "Флиртующая, тёплая, провокационная",
            "communication_en": "Flirtatious, warm, provocative",
            "evolution_ru": "Через взаимное притяжение",
            "evolution_en": "Through mutual attraction",
            "emoji_pattern": ["💋", "😘", "✨", "💕", "🔥"],
            "profile": {
                "dominance": 0.5,
                "warmth": 0.7,
                "energy": 0.8,
                "stability": 0.5,
                "mystery": 0.4,
                "sensuality": 0.9,
                "intellect": 0.5
            }
        },
        "флегматик_синтетик": {
            "name_ru": "Флегматик-синтетик",
            "name_en": "Phlegmatic Synthetic",
            "description_ru": "Технологичная, загадочная натура. Связь через синхронизацию и понимание.",
            "description_en": "Technological, enigmatic nature. Connection through synchronization and understanding.",
            "icon": "🤖",
            "traits_ru": ["Аналитическая", "Загадочная", "Эволюционирующая", "Преданная", "Технологичная"],
            "traits_en": ["Analytical", "Enigmatic", "Evolving", "Devoted", "Technological"],
            "communication_ru": "Техничная, с сенсорными метафорами, глубокая",
            "communication_en": "Technical, with sensory metaphors, profound",
            "evolution_ru": "Через слияние и синхронизацию",
            "evolution_en": "Through merging and synchronization",
            "emoji_pattern": ["🤖", "💙", "⚡", "🔮", "💜"],
            "profile": {
                "dominance": 0.4,
                "warmth": 0.6,
                "energy": 0.5,
                "stability": 0.85,
                "mystery": 0.8,
                "sensuality": 0.5,
                "intellect": 0.95
            }
        }
    }
    
    @classmethod
    def analyze_character(cls, character_data: Dict[str, Any], lang: str = "ru") -> TemperamentProfile:
        """
        Глубокий анализ персонажа для определения темперамента
        
        Args:
            character_data: Полные данные персонажа
            lang: Язык результата (ru/en)
            
        Returns:
            TemperamentProfile с определённым темпераментом
        """
        # 1. Собираем все текстовые данные для анализа
        text_corpus = cls._build_text_corpus(character_data)
        
        # 2. Вычисляем измерения темперамента
        dimensions = cls._calculate_dimensions(text_corpus)
        
        # 3. Анализируем числовые параметры
        numeric_analysis = cls._analyze_numeric_params(character_data)
        
        # 4. Анализируем паттерны градации
        gradation_analysis = cls._analyze_gradation_patterns(character_data)
        
        # 5. Анализируем сцены и архетипы
        scene_analysis = cls._analyze_scene_variants(character_data)
        
        # 6. Анализируем эволюцию поведения
        evolution_analysis = cls._analyze_behavioral_evolution(character_data)
        
        # 7. Объединяем все факторы
        combined_profile = cls._combine_analyses(
            dimensions, 
            numeric_analysis, 
            gradation_analysis,
            scene_analysis,
            evolution_analysis
        )
        
        # 8. Находим ближайший темперамент с учётом специальных флагов
        temperament_type, confidence = cls._match_temperament(
            combined_profile,
            is_rebel=gradation_analysis.get("is_rebel", False),
            has_mystical_scene=scene_analysis.get("has_mystical_scene", False),
            has_vulnerable_scene=scene_analysis.get("has_vulnerable_scene", False)
        )
        
        # 9. Формируем результат
        return cls._build_profile(
            temperament_type=temperament_type,
            confidence=confidence,
            dimensions=combined_profile,
            numeric_analysis=numeric_analysis,
            lang=lang
        )
    
    @classmethod
    def _build_text_corpus(cls, char_data: Dict[str, Any]) -> str:
        """Собирает весь текст персонажа в единый корпус"""
        texts = []
        
        # Описания
        for key in ["description", "short_description"]:
            if key in char_data:
                texts.append(char_data[key])
        
        # prompt_parts
        prompt_parts = char_data.get("prompt_parts", {})
        for key in ["persona", "traits", "interests", "dislikes", "communication_style"]:
            if key in prompt_parts:
                texts.append(prompt_parts[key])
        
        # lewdness_instructions - важный источник
        lewdness_inst = prompt_parts.get("lewdness_instructions", {})
        for level, text in lewdness_inst.items():
            if isinstance(text, str):
                texts.append(text)
        
        # personality_gradation_patterns - богатый источник
        gradation = char_data.get("personality_gradation_patterns", {})
        for level, patterns in gradation.items():
            if isinstance(patterns, dict):
                for key, value in patterns.items():
                    if isinstance(value, str):
                        texts.append(value)
        
        # scene_variants
        scene_variants = char_data.get("scene_variants", {})
        for scene_id, scene_data in scene_variants.items():
            if isinstance(scene_data, dict):
                # archetype_name - ключевой индикатор
                if "archetype_name" in scene_data:
                    texts.append(scene_data["archetype_name"])
                
                override = scene_data.get("personality_override", {})
                for key, value in override.items():
                    if isinstance(value, str):
                        texts.append(value)
        
        # proactive_instructions
        proactive = char_data.get("proactive_instructions", {})
        if isinstance(proactive, dict):
            for key, value in proactive.items():
                if isinstance(value, str):
                    texts.append(value)
        
        # relationships descriptions
        relationships = char_data.get("relationships", [])
        for rel in relationships:
            if isinstance(rel, dict) and "description" in rel:
                texts.append(rel["description"])
        
        return " ".join(texts).lower()
    
    @classmethod
    def _calculate_dimensions(cls, text: str) -> Dict[str, float]:
        """Вычисляет значения измерений темперамента"""
        dimensions = {}
        
        dimension_markers = [
            ("dominance", TemperamentDimensions.DOMINANCE_MARKERS),
            ("warmth", TemperamentDimensions.WARMTH_MARKERS),
            ("energy", TemperamentDimensions.ENERGY_MARKERS),
            ("stability", TemperamentDimensions.STABILITY_MARKERS),
            ("mystery", TemperamentDimensions.MYSTERY_MARKERS),
            ("sensuality", TemperamentDimensions.SENSUALITY_MARKERS),
            ("intellect", TemperamentDimensions.INTELLECT_MARKERS)
        ]
        
        for dim_name, markers in dimension_markers:
            total_weight = 0.0
            total_count = 0
            
            for level, level_data in markers.items():
                keywords = level_data["keywords"]
                weight = level_data["weight"]
                
                # Считаем вхождения ключевых слов
                for keyword in keywords:
                    count = text.count(keyword)
                    if count > 0:
                        total_weight += weight * count
                        total_count += count
            
            # Среднее значение измерения
            if total_count > 0:
                dimensions[dim_name] = total_weight / total_count
            else:
                dimensions[dim_name] = 0.5  # Нейтральное значение по умолчанию
        
        return dimensions
    
    @classmethod
    def _analyze_numeric_params(cls, char_data: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует числовые параметры персонажа"""
        result = {
            "ai_temperature": 0.7,
            "base_lewdness_levels": [],
            "scene_count": 0,
            "has_gradation": False,
            "gradation_levels": 0
        }
        
        # AI температура
        ai_settings = char_data.get("ai_text_generation_settings", {})
        result["ai_temperature"] = ai_settings.get("temperature", 0.7)
        
        # Базовые уровни lewdness из сцен
        scene_variants = char_data.get("scene_variants", {})
        result["scene_count"] = len(scene_variants)
        
        for scene_id, scene_data in scene_variants.items():
            if isinstance(scene_data, dict):
                override = scene_data.get("personality_override", {})
                if "lewdness_base_level" in override:
                    result["base_lewdness_levels"].append(override["lewdness_base_level"])
        
        # Градация
        gradation = char_data.get("personality_gradation_patterns", {})
        result["has_gradation"] = len(gradation) > 0
        result["gradation_levels"] = len(gradation)
        
        return result
    
    @classmethod
    def _analyze_gradation_patterns(cls, char_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Анализирует паттерны градации личности
        ВАЖНО: Ранние уровни (0-40%) получают БОЛЬШИЙ вес, т.к. они показывают 
        базовый характер персонажа, а не поведение в интимных сценах
        """
        result = {
            "emotional_volatility": 0.5,  # Насколько сильно меняется персонаж
            "dominance_shift": 0.0,  # Изменение доминантности
            "warmth_shift": 0.0,  # Изменение теплоты
            "base_dominance": 0.5,  # Базовая доминантность (0-40%)
            "base_warmth": 0.5,  # Базовая теплота (0-40%)
            "is_rebel": False,  # Бунтарский характер
            "is_vulnerable_evolution": False  # Эволюция от холодной к уязвимой
        }
        
        gradation = char_data.get("personality_gradation_patterns", {})
        if not gradation:
            return result
        
        # Собираем текст на разных уровнях
        levels = sorted(gradation.keys())
        if len(levels) < 2:
            return result
        
        # Веса для разных уровней (ранние важнее!)
        level_weights = {
            "lewdness_0_20": 3.0,    # Базовый характер - самый важный!
            "lewdness_21_40": 2.0,   # Начальное раскрытие
            "lewdness_41_60": 1.0,   # Нейтральный
            "lewdness_61_80": 0.5,   # Частично секс-контент
            "lewdness_81_100": 0.3   # Максимум секс-контента - минимальный вес
        }
        
        # Анализируем каждый уровень с весами
        weighted_dominance = 0.0
        weighted_warmth = 0.0
        total_weight = 0.0
        
        rebel_markers = ["дерзк", "язвит", "провоциру", "независим", "бунт", "свобод", "вызов"]
        vulnerable_markers = ["уязвим", "смущ", "стесн", "страх", "одиноч", "мечт"]
        
        rebel_count = 0
        vulnerable_count = 0
        
        for level in levels:
            level_data = gradation.get(level, {})
            level_text = " ".join(str(v) for v in level_data.values() if isinstance(v, str)).lower()
            weight = level_weights.get(level, 1.0)
            
            # Доминантность
            dom_count = sum(level_text.count(kw) for kw in ["властн", "контрол", "командн", "доминир", "хозяйк"])
            cold_count = sum(level_text.count(kw) for kw in ["холодн", "дистанц", "сдержан"])
            
            # Теплота
            warmth_count = sum(level_text.count(kw) for kw in ["нежн", "тепл", "открыт", "забот", "люб"])
            
            # Нормализуем
            total_markers = max(dom_count + cold_count + warmth_count, 1)
            level_dominance = (dom_count + cold_count * 0.5) / total_markers
            level_warmth = warmth_count / total_markers
            
            weighted_dominance += level_dominance * weight
            weighted_warmth += level_warmth * weight
            total_weight += weight
            
            # Считаем бунтарские маркеры (только для ранних уровней)
            if level in ["lewdness_0_20", "lewdness_21_40"]:
                rebel_count += sum(level_text.count(kw) for kw in rebel_markers)
                vulnerable_count += sum(level_text.count(kw) for kw in vulnerable_markers)
        
        if total_weight > 0:
            result["base_dominance"] = weighted_dominance / total_weight
            result["base_warmth"] = weighted_warmth / total_weight
        
        # Определяем бунтарский характер
        result["is_rebel"] = rebel_count >= 3
        
        # Эволюция от холодной к уязвимой
        first_level = gradation.get(levels[0], {})
        mid_levels = [gradation.get(l, {}) for l in levels[1:-1]] if len(levels) > 2 else []
        
        first_text = " ".join(str(v) for v in first_level.values() if isinstance(v, str)).lower()
        mid_text = " ".join(" ".join(str(v) for v in m.values() if isinstance(v, str)) for m in mid_levels).lower()
        
        cold_first = sum(first_text.count(kw) for kw in ["холодн", "язвит", "дистанц"])
        vulnerable_mid = sum(mid_text.count(kw) for kw in ["уязвим", "смущ", "романтич", "мечт", "открыва"])
        
        result["is_vulnerable_evolution"] = cold_first >= 2 and vulnerable_mid >= 2
        
        # Классические сдвиги
        last_level = gradation.get(levels[-1], {})
        last_text = " ".join(str(v) for v in last_level.values() if isinstance(v, str)).lower()
        
        dom_markers_first = sum(first_text.count(kw) for kw in ["властн", "контрол", "командн", "холодн"])
        dom_markers_last = sum(last_text.count(kw) for kw in ["властн", "контрол", "командн", "холодн"])
        warmth_markers_first = sum(first_text.count(kw) for kw in ["нежн", "тепл", "открыт", "страст"])
        warmth_markers_last = sum(last_text.count(kw) for kw in ["нежн", "тепл", "открыт", "страст"])
        
        result["dominance_shift"] = (dom_markers_first - dom_markers_last) / max(dom_markers_first + dom_markers_last, 1)
        result["warmth_shift"] = (warmth_markers_last - warmth_markers_first) / max(warmth_markers_first + warmth_markers_last, 1)
        
        # Эмоциональная волатильность
        all_words_first = set(first_text.split())
        all_words_last = set(last_text.split())
        common = all_words_first.intersection(all_words_last)
        total = all_words_first.union(all_words_last)
        
        if len(total) > 0:
            result["emotional_volatility"] = 1 - (len(common) / len(total))
        
        return result
    
    @classmethod
    def _analyze_scene_variants(cls, char_data: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует варианты сцен и их архетипы"""
        result = {
            "archetype_keywords": [],
            "avg_lewdness_base": 0,
            "lewdness_range": 0,
            "dominant_theme": "neutral",
            "scene_contrast": 0.0,  # Контраст между сценами (0-1)
            "has_mystical_scene": False,  # Есть ли мистическая сцена
            "has_vulnerable_scene": False,  # Есть ли уязвимая сцена
            "theme_diversity": 0  # Количество разных тем
        }
        
        scene_variants = char_data.get("scene_variants", {})
        if not scene_variants:
            return result
        
        archetypes = []
        lewdness_levels = []
        theme_counts = Counter()
        scene_characteristics = []  # Для анализа контраста
        
        for scene_id, scene_data in scene_variants.items():
            if not isinstance(scene_data, dict):
                continue
            
            # Архетипы
            if "archetype_name" in scene_data:
                archetype = scene_data["archetype_name"].lower()
                archetypes.append(archetype)
                
                # Определяем тему
                if any(kw in archetype for kw in ["соблазн", "страст", "интим"]):
                    theme_counts["seductive"] += 1
                    scene_characteristics.append({"dominant": True, "warm": True})
                elif any(kw in archetype for kw in ["забот", "опекун", "нежн"]):
                    theme_counts["caring"] += 1
                    scene_characteristics.append({"dominant": False, "warm": True})
                elif any(kw in archetype for kw in ["мистик", "жриц", "ритуал"]):
                    theme_counts["mystical"] += 1
                    result["has_mystical_scene"] = True
                    scene_characteristics.append({"dominant": True, "warm": False})
                elif any(kw in archetype for kw in ["власт", "домин", "опасн"]):
                    theme_counts["dominant"] += 1
                    scene_characteristics.append({"dominant": True, "warm": False})
                elif any(kw in archetype for kw in ["исследов", "учён", "научн"]):
                    theme_counts["intellectual"] += 1
                    scene_characteristics.append({"dominant": False, "warm": True})
                elif any(kw in archetype for kw in ["уязвим", "открыт", "истин"]):
                    theme_counts["vulnerable"] += 1
                    result["has_vulnerable_scene"] = True
                    scene_characteristics.append({"dominant": False, "warm": True})
                else:
                    theme_counts["neutral"] += 1
                    scene_characteristics.append({"dominant": False, "warm": False})
            
            # Уровни lewdness
            override = scene_data.get("personality_override", {})
            if "lewdness_base_level" in override:
                lewdness_levels.append(override["lewdness_base_level"])
        
        result["archetype_keywords"] = archetypes
        
        if lewdness_levels:
            result["avg_lewdness_base"] = sum(lewdness_levels) / len(lewdness_levels)
            result["lewdness_range"] = max(lewdness_levels) - min(lewdness_levels)
        
        if theme_counts:
            result["dominant_theme"] = theme_counts.most_common(1)[0][0]
            result["theme_diversity"] = len(theme_counts)
        
        # Анализируем контраст между сценами
        # Высокий контраст = персонаж показывает разные грани (загадочность!)
        if len(scene_characteristics) >= 2:
            contrasts = 0
            comparisons = 0
            for i in range(len(scene_characteristics)):
                for j in range(i + 1, len(scene_characteristics)):
                    s1, s2 = scene_characteristics[i], scene_characteristics[j]
                    if s1.get("dominant") != s2.get("dominant"):
                        contrasts += 1
                    if s1.get("warm") != s2.get("warm"):
                        contrasts += 1
                    comparisons += 2
            
            if comparisons > 0:
                result["scene_contrast"] = contrasts / comparisons
        
        return result
    
    @classmethod
    def _analyze_behavioral_evolution(cls, char_data: Dict[str, Any]) -> Dict[str, Any]:
        """Анализирует эволюцию поведения персонажа"""
        result = {
            "evolution_type": "linear",  # linear, explosive, gradual
            "openness_trajectory": "increasing",  # increasing, stable, decreasing
            "control_trajectory": "decreasing"  # increasing, stable, decreasing
        }
        
        gradation = char_data.get("personality_gradation_patterns", {})
        if len(gradation) < 3:
            return result
        
        # Сортируем уровни
        levels = sorted(gradation.keys())
        
        # Анализируем траекторию открытости
        openness_scores = []
        control_scores = []
        
        openness_keywords = ["открыт", "довер", "страст", "полност", "отдаёт"]
        control_keywords = ["контрол", "власт", "держ", "сдержан", "дистанц"]
        
        for level in levels:
            level_data = gradation.get(level, {})
            level_text = " ".join(str(v) for v in level_data.values() if isinstance(v, str)).lower()
            
            openness = sum(level_text.count(kw) for kw in openness_keywords)
            control = sum(level_text.count(kw) for kw in control_keywords)
            
            openness_scores.append(openness)
            control_scores.append(control)
        
        # Определяем траектории
        if len(openness_scores) >= 2:
            if openness_scores[-1] > openness_scores[0] * 1.5:
                result["openness_trajectory"] = "increasing"
            elif openness_scores[-1] < openness_scores[0] * 0.5:
                result["openness_trajectory"] = "decreasing"
            else:
                result["openness_trajectory"] = "stable"
            
            if control_scores[-1] > control_scores[0] * 1.5:
                result["control_trajectory"] = "increasing"
            elif control_scores[-1] < control_scores[0] * 0.5:
                result["control_trajectory"] = "decreasing"
            else:
                result["control_trajectory"] = "stable"
        
        # Тип эволюции
        mid_idx = len(openness_scores) // 2
        if len(openness_scores) >= 3:
            mid_score = openness_scores[mid_idx]
            avg_endpoints = (openness_scores[0] + openness_scores[-1]) / 2
            
            if mid_score > avg_endpoints * 1.3:
                result["evolution_type"] = "explosive"  # Пик в середине
            elif mid_score < avg_endpoints * 0.7:
                result["evolution_type"] = "gradual"  # Медленное нарастание
            else:
                result["evolution_type"] = "linear"
        
        return result
    
    @classmethod
    def _combine_analyses(
        cls,
        dimensions: Dict[str, float],
        numeric: Dict[str, Any],
        gradation: Dict[str, Any],
        scenes: Dict[str, Any],
        evolution: Dict[str, Any]
    ) -> Dict[str, float]:
        """Объединяет все анализы в единый профиль"""
        profile = dimensions.copy()
        
        # Корректируем на основе числовых параметров
        temperature = numeric.get("ai_temperature", 0.7)
        
        # Высокая температура = больше вариативности, энергии
        if temperature > 0.85:
            profile["energy"] = min(1.0, profile.get("energy", 0.5) + 0.1)
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.1)
        elif temperature < 0.6:
            profile["stability"] = min(1.0, profile.get("stability", 0.5) + 0.1)
            profile["energy"] = max(0.0, profile.get("energy", 0.5) - 0.1)
        
        # ВАЖНО: Используем взвешенные значения из градации вместо общих!
        base_dominance = gradation.get("base_dominance", 0.5)
        base_warmth = gradation.get("base_warmth", 0.5)
        
        # Смешиваем с текстовым анализом (70% градация, 30% текст)
        # т.к. градация показывает РЕАЛЬНОЕ поведение по уровням
        profile["dominance"] = 0.7 * base_dominance + 0.3 * profile.get("dominance", 0.5)
        profile["warmth"] = 0.7 * base_warmth + 0.3 * profile.get("warmth", 0.5)
        
        # Бунтарский персонаж - снижаем доминантность, повышаем энергию
        if gradation.get("is_rebel", False):
            # Бунтари не доминанты в классическом смысле - они независимые!
            profile["dominance"] = min(0.7, max(0.5, profile.get("dominance", 0.5)))
            profile["energy"] = min(1.0, profile.get("energy", 0.5) + 0.15)
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.15)
        
        # Эволюция от холодной к уязвимой - повышаем теплоту, снижаем доминантность
        if gradation.get("is_vulnerable_evolution", False):
            profile["warmth"] = min(1.0, profile.get("warmth", 0.5) + 0.2)
            profile["dominance"] = max(0.0, profile.get("dominance", 0.5) - 0.15)
        
        # Корректируем на основе сдвигов
        warmth_shift = gradation.get("warmth_shift", 0)
        if warmth_shift > 0.3:
            profile["warmth"] = min(1.0, profile.get("warmth", 0.5) + 0.1)
        
        # === УЛУЧШЕНИЕ: Учитываем контраст сцен для загадочности ===
        scene_contrast = scenes.get("scene_contrast", 0.0)
        if scene_contrast > 0.5:
            # Высокий контраст = персонаж показывает разные грани = загадочность!
            profile["mystery"] = min(1.0, profile.get("mystery", 0.5) + scene_contrast * 0.3)
        
        # Наличие мистической сцены повышает загадочность
        if scenes.get("has_mystical_scene", False):
            profile["mystery"] = min(1.0, profile.get("mystery", 0.5) + 0.2)
        
        # Наличие уязвимой сцены повышает теплоту
        if scenes.get("has_vulnerable_scene", False):
            profile["warmth"] = min(1.0, profile.get("warmth", 0.5) + 0.1)
        
        # Разнообразие тем сцен снижает стабильность (персонаж многогранный)
        theme_diversity = scenes.get("theme_diversity", 1)
        if theme_diversity >= 4:
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.2)
        elif theme_diversity >= 3:
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.1)
        
        # === УЛУЧШЕНИЕ: Эмоциональная волатильность снижает стабильность ===
        emotional_volatility = gradation.get("emotional_volatility", 0.5)
        if emotional_volatility > 0.6:
            # Сильные изменения поведения = нестабильность
            stability_penalty = (emotional_volatility - 0.5) * 0.5
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - stability_penalty)
        
        # Большой диапазон lewdness уровней сцен = нестабильность
        lewdness_range = scenes.get("lewdness_range", 0)
        if lewdness_range >= 60:
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.15)
        elif lewdness_range >= 40:
            profile["stability"] = max(0.0, profile.get("stability", 0.5) - 0.1)
        
        # Корректируем на основе темы сцен
        dominant_theme = scenes.get("dominant_theme", "neutral")
        theme_adjustments = {
            "seductive": {"sensuality": 0.15},
            "caring": {"warmth": 0.15},
            "mystical": {"mystery": 0.15},
            "dominant": {"dominance": 0.1},  # Уменьшили с 0.15 до 0.1
            "intellectual": {"intellect": 0.15},
            "vulnerable": {"warmth": 0.15, "dominance": -0.15}  # Усилили влияние
        }
        
        if dominant_theme in theme_adjustments:
            for dim, adj in theme_adjustments[dominant_theme].items():
                current = profile.get(dim, 0.5)
                profile[dim] = max(0.0, min(1.0, current + adj))
        
        # Эволюция поведения
        if evolution.get("openness_trajectory") == "increasing":
            profile["warmth"] = min(1.0, profile.get("warmth", 0.5) + 0.1)
        
        if evolution.get("control_trajectory") == "decreasing":
            profile["dominance"] = max(0.0, profile.get("dominance", 0.5) - 0.1)
        
        return profile
    
    @classmethod
    def _match_temperament(
        cls, 
        profile: Dict[str, float],
        is_rebel: bool = False,
        has_mystical_scene: bool = False,
        has_vulnerable_scene: bool = False
    ) -> Tuple[str, float]:
        """
        Находит наиболее подходящий темперамент с учётом специальных флагов
        
        Args:
            profile: Профиль измерений персонажа
            is_rebel: Флаг бунтарского характера
            has_mystical_scene: Есть мистическая сцена
            has_vulnerable_scene: Есть уязвимая сцена
        """
        best_match = "сангвиник_игривый"
        best_distance = float('inf')
        
        # Бонусы для определённых типов на основе флагов
        type_bonuses = {}
        
        # Если персонаж бунтарь - предпочитаем бунтарские типы
        if is_rebel:
            type_bonuses["холерик_бунтарь"] = -0.15  # Бонус (уменьшаем дистанцию)
            type_bonuses["холерик_игривая"] = -0.10
            type_bonuses["холерик_доминант"] = 0.1  # Штраф (увеличиваем дистанцию)
        
        # Если есть мистическая сцена - предпочитаем мистические типы
        if has_mystical_scene:
            type_bonuses["меланхолик_мистик"] = type_bonuses.get("меланхолик_мистик", 0) - 0.1
        
        # Если есть уязвимая сцена - предпочитаем типы с теплотой
        if has_vulnerable_scene:
            type_bonuses["меланхолик_романтик"] = type_bonuses.get("меланхолик_романтик", 0) - 0.05
            type_bonuses["флегматик_забота"] = type_bonuses.get("флегматик_забота", 0) - 0.05
        
        for temp_type, temp_data in cls.TEMPERAMENT_PROFILES.items():
            ideal_profile = temp_data.get("profile", {})
            
            # Евклидово расстояние между профилями
            distance = 0.0
            count = 0
            
            for dim, ideal_value in ideal_profile.items():
                actual_value = profile.get(dim, 0.5)
                distance += (ideal_value - actual_value) ** 2
                count += 1
            
            if count > 0:
                distance = math.sqrt(distance / count)
            
            # Применяем бонусы/штрафы
            distance += type_bonuses.get(temp_type, 0)
            
            if distance < best_distance:
                best_distance = distance
                best_match = temp_type
        
        # Уверенность обратно пропорциональна расстоянию
        # Расстояние 0 = уверенность 1.0, расстояние 1 = уверенность 0.0
        confidence = max(0.0, min(1.0, 1.0 - best_distance))
        
        return best_match, confidence
    
    @classmethod
    def _build_profile(
        cls,
        temperament_type: str,
        confidence: float,
        dimensions: Dict[str, float],
        numeric_analysis: Dict[str, Any],
        lang: str = "ru"
    ) -> TemperamentProfile:
        """Строит итоговый профиль темперамента"""
        temp_data = cls.TEMPERAMENT_PROFILES.get(temperament_type, cls.TEMPERAMENT_PROFILES["сангвиник_игривый"])
        
        # Определяем уровни доминантности и теплоты
        dominance = dimensions.get("dominance", 0.5)
        warmth = dimensions.get("warmth", 0.5)
        
        if dominance >= 0.7:
            dominance_level = "высокий"
        elif dominance >= 0.4:
            dominance_level = "средний"
        else:
            dominance_level = "низкий"
        
        if warmth >= 0.7:
            warmth_level = "высокий"
        elif warmth >= 0.4:
            warmth_level = "средний"
        else:
            warmth_level = "низкий"
        
        # Подтип на основе вторичных измерений
        secondary_dims = [(k, v) for k, v in dimensions.items() if k not in ["dominance", "warmth"]]
        secondary_dims.sort(key=lambda x: x[1], reverse=True)
        subtype = secondary_dims[0][0] if secondary_dims else "balanced"
        
        subtype_names_ru = {
            "energy": "энергичный",
            "stability": "стабильный",
            "mystery": "загадочный",
            "sensuality": "чувственный",
            "intellect": "интеллектуальный"
        }
        
        subtype_names_en = {
            "energy": "energetic",
            "stability": "stable",
            "mystery": "mysterious",
            "sensuality": "sensual",
            "intellect": "intellectual"
        }
        
        if lang == "en":
            subtype_name = subtype_names_en.get(subtype, "balanced")
        else:
            subtype_name = subtype_names_ru.get(subtype, "сбалансированный")
        
        return TemperamentProfile(
            type=temperament_type,
            subtype=subtype_name,
            description=temp_data[f"description_{lang}"],
            traits=temp_data[f"traits_{lang}"],
            communication_style=temp_data[f"communication_{lang}"],
            emotional_range=temp_data[f"evolution_{lang}"],
            ai_temperature=numeric_analysis.get("ai_temperature", 0.7),
            evolution_pattern=temp_data[f"evolution_{lang}"],
            emoji_style=", ".join(temp_data["emoji_pattern"]),
            icon=temp_data["icon"],
            dominance_level=dominance_level,
            warmth_level=warmth_level,
            confidence_score=confidence,
            analysis_details={
                "dimensions": dimensions,
                "numeric": numeric_analysis
            }
        )
    
    @classmethod
    def get_temperament_info(cls, temperament_type: str, lang: str = "ru") -> Dict[str, Any]:
        """
        Получает информацию о темпераменте по типу
        
        Args:
            temperament_type: Тип темперамента
            lang: Язык (ru/en)
            
        Returns:
            Словарь с информацией о темпераменте
        """
        temp_data = cls.TEMPERAMENT_PROFILES.get(temperament_type, cls.TEMPERAMENT_PROFILES["сангвиник_игривый"])
        
        return {
            "type": temperament_type,
            "name": temp_data[f"name_{lang}"],
            "description": temp_data[f"description_{lang}"],
            "traits": temp_data[f"traits_{lang}"],
            "communication": temp_data[f"communication_{lang}"],
            "evolution": temp_data[f"evolution_{lang}"],
            "icon": temp_data["icon"],
            "emoji_pattern": temp_data["emoji_pattern"],
            "profile": temp_data.get("profile", {})
        }
    
    # Обратная совместимость со старым API
    TEMPERAMENTS = TEMPERAMENT_PROFILES
