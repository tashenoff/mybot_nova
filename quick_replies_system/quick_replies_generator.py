"""
Quick Replies Generator - генератор AI-подсказок для ответов пользователя
"""
import logging
import json
import random
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class QuickReply:
    """Структура для одного варианта быстрого ответа"""
    text: str
    is_correct: bool
    index: int


@dataclass
class QuickRepliesResult:
    """Результат генерации быстрых ответов"""
    replies: List[QuickReply]
    correct_index: int
    has_admin_reply: bool = False
    
    def to_dict(self) -> Dict:
        """Конвертация в словарь для сериализации"""
        return {
            'replies': [{'text': r.text, 'is_correct': r.is_correct, 'index': r.index} for r in self.replies],
            'correct_index': self.correct_index,
            'has_admin_reply': self.has_admin_reply
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'QuickRepliesResult':
        """Создание из словаря"""
        replies = [QuickReply(r['text'], r['is_correct'], r['index']) for r in data['replies']]
        return cls(replies=replies, correct_index=data['correct_index'])


class QuickRepliesGenerator:
    """Генератор контекстных вариантов ответов для пользователя"""
    
    def __init__(self, api_client):
        """
        Args:
            api_client: OpenRouterClient для запросов к AI
        """
        self.api_client = api_client
        self._config = None
        logger.info("[QUICK_REPLIES] Инициализирован генератор быстрых ответов")
    
    def _load_config(self):
        """Загружает конфигурацию из файла"""
        if self._config is not None:
            return self._config
        
        try:
            import os
            config_path = os.path.join(
                os.path.dirname(__file__),
                'config',
                'quick_replies_config.json'
            )
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = json.load(f)
                logger.info(f"[QUICK_REPLIES] Загружен конфиг: {config_path}")
                return self._config
        except Exception as e:
            logger.warning(f"[QUICK_REPLIES] Не удалось загрузить конфиг: {e}")
            self._config = {
                "admin_quick_reply": {"enabled": True, "bonus": 5, "emoji": "⭐"}
            }
            return self._config
    
    def add_admin_reply(self, result: QuickRepliesResult, language: str = "ru") -> QuickRepliesResult:
        """
        Добавляет 4-й админский вариант к существующим быстрым ответам
        
        Args:
            result: Существующий QuickRepliesResult с 3 вариантами
            language: Язык ('ru' или 'en')
            
        Returns:
            QuickRepliesResult с 4 вариантами
        """
        config = self._load_config()
        admin_config = config.get('admin_quick_reply', {})
        
        if not admin_config.get('enabled', True):
            return result
        
        emoji = admin_config.get('emoji', '⭐')
        admin_text = f"{emoji} Идеальный ответ" if language == "ru" else f"{emoji} Perfect answer"
        
        # Добавляем админский вариант
        admin_reply = QuickReply(text=admin_text, is_correct=True, index=3)
        result.replies.append(admin_reply)
        result.has_admin_reply = True
        
        logger.info(f"[QUICK_REPLIES] ✅ Добавлен админский вариант: {admin_text}")
        
        return result
    
    def _build_generation_prompt(self, chat_history, bot_response: str, language: str = "ru") -> str:
        """
        Создает промпт для генерации вариантов ответов
        
        Args:
            chat_history: История чата с активным персонажем
            bot_response: Последний ответ бота
            language: Язык для генерации ('ru' или 'en')
            
        Returns:
            Промпт для AI
        """
        character = chat_history.active_character
        if not character:
            logger.warning("[QUICK_REPLIES] Нет активного персонажа для генерации")
            return ""
        
        character_name = character.get('name', 'персонаж')
        character_interests = character.get('interests', [])
        character_dislikes = character.get('dislikes', [])
        
        # Проверяем role-specific hints
        user_role = getattr(chat_history, 'current_role_id', None)
        role_hints = character.get('role_quick_replies_hints', {})
        
        if user_role and user_role in role_hints:
            quick_replies_hint = role_hints[user_role]
            logger.info(f"[QUICK_REPLIES] Используется hint для роли '{user_role}': {quick_replies_hint[:50]}...")
        else:
            quick_replies_hint = character.get('quick_replies_generation_hint', '')
            if user_role:
                logger.info(f"[QUICK_REPLIES] Hint для роли '{user_role}' не найден, используется общий hint")
        
        # Формируем контекст интересов
        interests_text = ", ".join(character_interests[:5]) if character_interests else "неизвестны"
        dislikes_text = ", ".join(character_dislikes[:3]) if character_dislikes else "неизвестны"
        
        # Получаем последние 3 сообщения для контекста
        recent_messages = []
        for msg in chat_history.messages[-6:]:  # Последние 3 пары сообщений
            role_name = "Пользователь" if msg.role == "user" else character_name
            recent_messages.append(f"{role_name}: {msg.content}")
        
        context = "\n".join(recent_messages) if recent_messages else "Нет контекста"
        
        # Определяем тип вариантов в зависимости от hint
        if quick_replies_hint:
            variants_instruction = f"""1. ПРАВИЛЬНЫЙ вариант - ответ, который соответствует интересам персонажа, поддерживает тему разговора
2. НЕЙТРАЛЬНЫЙ - обычный ответ, не особо связанный с интересами
3. СТЕБАЮЩИЙ/ДЕРЗКИЙ - {quick_replies_hint} ВАЖНО: добавь смайлик 😏 в конец этого варианта для обозначения"""
        else:
            variants_instruction = """1. ПРАВИЛЬНЫЙ вариант - ответ, который соответствует интересам персонажа, поддерживает тему разговора, проявляет внимание к персонажу
2. НЕЙТРАЛЬНЫЙ-1 - обычный ответ, не особо связанный с интересами
3. НЕЙТРАЛЬНЫЙ-2 - другой обычный ответ, может быть немного не в тему или поверхностный"""
        
        # Определяем язык для промпта
        lang_instruction = "in RUSSIAN language" if language == "ru" else "in ENGLISH language"
        lang_example = "на русском" if language == "ru" else "in English"
        
        prompt = f"""CRITICAL: You MUST respond with ONLY a JSON object. NO explanations, NO text outside JSON, NO markdown.

Character: "{character_name}"
Last bot message: {bot_response}
Character likes: {interests_text}
Character dislikes: {dislikes_text}

TASK: Generate 3 short user reply options (3-7 words each) {lang_instruction}:
{variants_instruction}

RESPONSE FORMAT - ONLY THIS JSON, NOTHING ELSE:
{{
  "correct": "правильный вариант {lang_example}",
  "neutral_1": "нейтральный вариант {lang_example}",
  "neutral_2": "другой вариант {lang_example}"
}}

RESPOND WITH JSON ONLY. NO EXTRA TEXT."""
        
        return prompt
    
    async def generate(self, chat_history, bot_response: str, language: str = "ru") -> Optional[QuickRepliesResult]:
        """
        Генерирует варианты быстрых ответов
        
        Args:
            chat_history: История чата
            bot_response: Последний ответ бота
            language: Язык для генерации ('ru' или 'en')
            
        Returns:
            QuickRepliesResult с вариантами или None при ошибке
        """
        try:
            # Проверяем, включена ли генерация быстрых ответов
            config = self._load_config()
            qr_config = config.get('quick_replies_generation', {})
            if not qr_config.get('enabled', True):
                logger.info("[QUICK_REPLIES] ❌ Генерация быстрых ответов отключена в конфигурации")
                return None
            
            logger.info(f"[QUICK_REPLIES] Генерация вариантов для чата {chat_history.chat_id}")
            
            # Проверяем наличие персонажа
            if not chat_history.active_character:
                logger.warning("[QUICK_REPLIES] Нет активного персонажа")
                return None
            
            # Строим промпт
            prompt = self._build_generation_prompt(chat_history, bot_response, language)
            if not prompt:
                return None
            
            # Запрос к AI с system message для строгого следования инструкциям
            # Определяем язык для system message
            lang_name = "Russian" if language == "ru" else "English"
            messages = [
                {
                    "role": "system",
                    "content": f"You are a helpful assistant that ALWAYS responds ONLY in valid JSON format. You must write text in {lang_name} language. Never write explanatory text outside JSON, only pure JSON output."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
            response = await self.api_client.make_request(
                messages=messages,
                temperature=0.3,  # Понижаем температуру для более предсказуемого вывода
                model_settings={"max_tokens": 300}
            )
            
            if not response:
                logger.error("[QUICK_REPLIES] AI не вернул ответ")
                return None
            
            # Парсим JSON
            try:
                # Очищаем ответ от markdown если есть
                cleaned_response = response.strip()
                if cleaned_response.startswith('```json'):
                    cleaned_response = cleaned_response[7:]
                if cleaned_response.startswith('```'):
                    cleaned_response = cleaned_response[3:]
                if cleaned_response.endswith('```'):
                    cleaned_response = cleaned_response[:-3]
                cleaned_response = cleaned_response.strip()
                
                data = json.loads(cleaned_response)
                
                # Проверяем уникальность вариантов
                texts = [data['correct'], data['neutral_1'], data['neutral_2']]
                if len(texts) != len(set(texts)):
                    logger.warning(f"[QUICK_REPLIES] Обнаружены дубликаты в вариантах: {texts}")
                    # Если есть дубликаты, используем fallback
                    return await self.generate_simple_variants(bot_response)
                
                # Создаем варианты
                variants = [
                    QuickReply(text=data['correct'], is_correct=True, index=0),
                    QuickReply(text=data['neutral_1'], is_correct=False, index=1),
                    QuickReply(text=data['neutral_2'], is_correct=False, index=2)
                ]
                
                # Перемешиваем варианты случайным образом
                random.shuffle(variants)
                
                # Обновляем индексы после перемешивания
                for i, variant in enumerate(variants):
                    variant.index = i
                
                # Находим новый индекс правильного ответа
                correct_index = next(i for i, v in enumerate(variants) if v.is_correct)
                
                result = QuickRepliesResult(replies=variants, correct_index=correct_index)
                
                logger.info(f"[QUICK_REPLIES] ✅ Сгенерированы варианты: {[r.text for r in variants]}")
                logger.info(f"[QUICK_REPLIES] Правильный вариант на позиции {correct_index}")
                
                return result
                
            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"[QUICK_REPLIES] Ошибка парсинга JSON: {e}")
                logger.error(f"[QUICK_REPLIES] Ответ AI: {response}")
                logger.warning("[QUICK_REPLIES] Использую fallback на простые варианты")
                return await self.generate_simple_variants(bot_response)
                
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка генерации: {e}", exc_info=True)
            logger.warning("[QUICK_REPLIES] Использую fallback на простые варианты")
            return await self.generate_simple_variants(bot_response)
    
    async def generate_simple_variants(self, bot_response: str) -> Optional[QuickRepliesResult]:
        """
        Генерирует простые варианты ответов без контекста персонажа
        Fallback метод на случай отсутствия персонажа
        
        Args:
            bot_response: Последний ответ бота
            
        Returns:
            QuickRepliesResult с простыми вариантами
        """
        try:
            # Простые универсальные варианты
            variants = [
                QuickReply(text="Расскажи подробнее", is_correct=True, index=0),
                QuickReply(text="Понятно", is_correct=False, index=1),
                QuickReply(text="Что дальше?", is_correct=False, index=2)
            ]
            
            random.shuffle(variants)
            for i, variant in enumerate(variants):
                variant.index = i
            
            correct_index = next(i for i, v in enumerate(variants) if v.is_correct)
            
            return QuickRepliesResult(replies=variants, correct_index=correct_index)
            
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка генерации простых вариантов: {e}")
            return None
    
    async def generate_for_scene_transition(self, chat_history, unlocked_scene: dict) -> Optional[QuickRepliesResult]:
        """
        Генерирует варианты для перехода на разблокированную сцену
        
        Args:
            chat_history: История чата
            unlocked_scene: Разблокированная сцена с полями 'name', 'intro_text', 'scene_type'
            
        Returns:
            QuickRepliesResult с вариантами перехода
        """
        try:
            logger.info(f"[QUICK_REPLIES] Генерация вариантов для перехода на сцену {unlocked_scene.get('id')}")
            
            if not chat_history.active_character:
                return None
            
            character_name = chat_history.active_character.get('name', 'персонаж')
            scene_name = unlocked_scene.get('name', 'новая сцена')
            scene_type = unlocked_scene.get('scene_type', 'location')
            
            # Варианты зависят от типа сцены
            if scene_type == 'event':
                # Для событий - более срочные варианты
                variants = [
                    QuickReply(text=f"Конечно, {character_name}!", is_correct=True, index=0),
                    QuickReply(text="Сейчас не время", is_correct=False, index=1),
                    QuickReply(text="Что случилось?", is_correct=False, index=2)
                ]
            else:
                # Для локаций - более спокойные варианты
                variants = [
                    QuickReply(text="Да, пойдём!", is_correct=True, index=0),
                    QuickReply(text="Может позже?", is_correct=False, index=1),
                    QuickReply(text="Расскажи подробнее", is_correct=False, index=2)
                ]
            
            # Перемешиваем
            random.shuffle(variants)
            for i, variant in enumerate(variants):
                variant.index = i
            
            correct_index = next(i for i, v in enumerate(variants) if v.is_correct)
            
            result = QuickRepliesResult(replies=variants, correct_index=correct_index)
            logger.info(f"[QUICK_REPLIES] ✅ Варианты перехода: {[r.text for r in variants]}")
            
            return result
            
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка генерации для перехода: {e}", exc_info=True)
            return None
    
    async def generate_from_intro(self, chat_history, intro_text: str, language: str = "ru") -> Optional[QuickRepliesResult]:
        """
        Генерирует варианты быстрых ответов на основе intro текста сцены
        
        Args:
            chat_history: История чата
            intro_text: Текст intro сцены
            language: Язык для генерации ('ru' или 'en')
            
        Returns:
            QuickRepliesResult с вариантами или None при ошибке
        """
        try:
            # Проверяем, включена ли генерация быстрых ответов
            config = self._load_config()
            qr_config = config.get('quick_replies_generation', {})
            if not qr_config.get('enabled', True):
                logger.info("[QUICK_REPLIES] ❌ Генерация быстрых ответов отключена в конфигурации")
                return None
            
            logger.info(f"[QUICK_REPLIES] Генерация вариантов для intro текста")
            
            # Проверяем наличие персонажа
            if not chat_history.active_character:
                logger.warning("[QUICK_REPLIES] Нет активного персонажа")
                return None
            
            character = chat_history.active_character
            character_name = character.get('name', 'персонаж')
            character_interests = character.get('interests', [])
            character_dislikes = character.get('dislikes', [])
            quick_replies_hint = character.get('quick_replies_generation_hint', '')
            
            # Формируем контекст интересов
            interests_text = ", ".join(character_interests[:5]) if character_interests else "неизвестны"
            dislikes_text = ", ".join(character_dislikes[:3]) if character_dislikes else "неизвестны"
            
            # Определяем тип вариантов в зависимости от hint
            if quick_replies_hint:
                variants_instruction = f"""1. ПРАВИЛЬНЫЙ вариант - ответ, который соответствует интересам персонажа, естественно продолжает ситуацию
2. НЕЙТРАЛЬНЫЙ - обычный ответ на ситуацию
3. СТЕБАЮЩИЙ/ДЕРЗКИЙ - {quick_replies_hint} ВАЖНО: добавь смайлик 😏 в конец этого варианта для обозначения"""
            else:
                variants_instruction = """1. ПРАВИЛЬНЫЙ вариант - ответ, который естественно продолжает ситуацию, проявляет интерес
2. НЕЙТРАЛЬНЫЙ-1 - обычный нейтральный ответ на ситуацию
3. НЕЙТРАЛЬНЫЙ-2 - другой обычный ответ, может быть более сдержанным"""
            
            # Определяем язык для промпта
            lang_instruction = "in RUSSIAN language" if language == "ru" else "in ENGLISH language"
            lang_example = "на русском" if language == "ru" else "in English"
            
            prompt = f"""CRITICAL: You MUST respond with ONLY a JSON object. NO explanations, NO text outside JSON, NO markdown.

SITUATION: {character_name} says/does: {intro_text}

Character "{character_name}" likes: {interests_text}
Character "{character_name}" dislikes: {dislikes_text}

TASK: Generate 3 short USER RESPONSE options (3-7 words each) {lang_instruction}.
CRITICAL: These are what the USER would say/respond to {character_name}, NOT what {character_name} would say!
The USER is responding TO the situation described above.

{variants_instruction}

RESPONSE FORMAT - ONLY THIS JSON, NOTHING ELSE:
{{
  "correct": "что ПОЛЬЗОВАТЕЛЬ ответит (3-7 слов {lang_example})",
  "neutral_1": "другой ответ ПОЛЬЗОВАТЕЛЯ (3-7 слов {lang_example})",
  "neutral_2": "третий ответ ПОЛЬЗОВАТЕЛЯ (3-7 слов {lang_example})"
}}

RESPOND WITH JSON ONLY. NO EXTRA TEXT."""
            
            # Определяем язык для system message
            lang_name = "Russian" if language == "ru" else "English"
            # Запрос к AI с system message для строгого следования инструкциям
            messages = [
                {
                    "role": "system",
                    "content": f"You are a helpful assistant that ALWAYS responds ONLY in valid JSON format. You must write text in {lang_name} language. Never write explanatory text outside JSON, only pure JSON output."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
            response = await self.api_client.make_request(
                messages=messages,
                temperature=0.3,  # Понижаем температуру для более предсказуемого вывода
                model_settings={"max_tokens": 300}
            )
            
            if not response:
                logger.error("[QUICK_REPLIES] AI не вернул ответ для intro")
                return None
            
            # Парсим JSON
            try:
                # Очищаем ответ от markdown если есть
                cleaned_response = response.strip()
                if cleaned_response.startswith('```json'):
                    cleaned_response = cleaned_response[7:]
                if cleaned_response.startswith('```'):
                    cleaned_response = cleaned_response[3:]
                if cleaned_response.endswith('```'):
                    cleaned_response = cleaned_response[:-3]
                cleaned_response = cleaned_response.strip()
                
                data = json.loads(cleaned_response)
                
                # Проверяем уникальность вариантов
                texts = [data['correct'], data['neutral_1'], data['neutral_2']]
                if len(texts) != len(set(texts)):
                    logger.warning(f"[QUICK_REPLIES] Обнаружены дубликаты в вариантах intro: {texts}")
                    # Если есть дубликаты, используем fallback
                    return await self.generate_simple_variants(intro_text[:100] if intro_text else "")
                
                # Создаем варианты
                variants = [
                    QuickReply(text=data['correct'], is_correct=True, index=0),
                    QuickReply(text=data['neutral_1'], is_correct=False, index=1),
                    QuickReply(text=data['neutral_2'], is_correct=False, index=2)
                ]
                
                # Перемешиваем варианты случайным образом
                random.shuffle(variants)
                
                # Обновляем индексы после перемешивания
                for i, variant in enumerate(variants):
                    variant.index = i
                
                # Находим новый индекс правильного ответа
                correct_index = next(i for i, v in enumerate(variants) if v.is_correct)
                
                result = QuickRepliesResult(replies=variants, correct_index=correct_index)
                
                logger.info(f"[QUICK_REPLIES] ✅ Сгенерированы варианты для intro: {[r.text for r in variants]}")
                logger.info(f"[QUICK_REPLIES] Правильный вариант на позиции {correct_index}")
                
                return result
                
            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"[QUICK_REPLIES] Ошибка парсинга JSON для intro: {e}")
                logger.error(f"[QUICK_REPLIES] Ответ AI: {response}")
                logger.warning("[QUICK_REPLIES] Использую fallback на простые варианты для intro")
                return await self.generate_simple_variants(intro_text[:100])
                
        except Exception as e:
            logger.error(f"[QUICK_REPLIES] Ошибка генерации для intro: {e}", exc_info=True)
            logger.warning("[QUICK_REPLIES] Использую fallback на простые варианты для intro")
            return await self.generate_simple_variants(intro_text[:100] if intro_text else "")
