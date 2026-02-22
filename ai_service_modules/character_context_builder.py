"""
Character Context Builder
Builds character context information needed for prompt generation.
"""
import logging
from typing import Dict, Any, Optional, Tuple
from ai_service_modules.context_builder import build_time_context
from ai_service_modules.prompts import SYSTEM_PROMPT_TEMPLATE
from personality_system import personality_gradation_processor
from psychological_profile_system import PsychologicalProfileManager

logger = logging.getLogger(__name__)


class CharacterContext:
    """Container for character-related context data."""

    def __init__(
        self,
        character: Dict[str, Any],
        lore_summary: str,
        time_context: Dict[str, str],
        memory_context: str,
        proactive_instructions: str,
        lewdness_instruction: str,
        message_history: list
    ):
        self.character = character
        self.lore_summary = lore_summary
        self.time_context = time_context
        self.memory_context = memory_context
        self.proactive_instructions = proactive_instructions
        self.lewdness_instruction = lewdness_instruction
        self.message_history = message_history


class CharacterContextBuilder:
    """Builds character context for AI interactions."""

    def __init__(self, memory_manager, network_service):
        self.memory_manager = memory_manager
        self.network_service = network_service
        try:
            self.psychological_manager = PsychologicalProfileManager()
            logger.info("[PSYCHOLOGICAL_PROFILE] Manager initialized successfully")
        except Exception as e:
            logger.error(f"[PSYCHOLOGICAL_PROFILE] Failed to initialize manager: {e}")
            self.psychological_manager = None

    async def build_context(self, chat_history) -> CharacterContext:
        """Build complete character context."""
        character = chat_history.active_character
        if not character or "prompt_parts" not in character:
            raise ValueError("Invalid character data: missing prompt_parts")

        # Apply scene variants if available
        character = self._apply_scene_variants(character, chat_history)

        # Build components
        lore_summary = await self._build_lore_summary(character, chat_history)
        time_context = await build_time_context(chat_history, character)
        memory_context = await self.memory_manager.get_memory_context(chat_history)
        
        # 🆕 Добавляем контекст событий из БД
        events_context = await self._build_events_context(character, chat_history)
        if events_context:
            memory_context = f"{memory_context}\n\n{events_context}" if memory_context else events_context
        
        proactive_instructions = self._build_proactive_instructions(character)
        lewdness_instruction = self._determine_lewdness_instruction(character, chat_history)
        message_history = self._prepare_message_history(chat_history)

        return CharacterContext(
            character=character,
            lore_summary=lore_summary,
            time_context=time_context,
            memory_context=memory_context,
            proactive_instructions=proactive_instructions,
            lewdness_instruction=lewdness_instruction,
            message_history=message_history
        )

    def _get_current_scene_act(self, chat_history) -> int:
        """
        Определяет текущий акт сцены на основе ТЕКУЩЕГО lewdness_level.
        Каждая сцена (20% диапазон lewdness) делится на 4 акта с расширенным финалом.
        
        Returns:
            int: Номер акта (1-4)
        """
        # Используем lewdness_level (плавный 0-100), а НЕ relationship_progress (пороги)
        if not hasattr(chat_history, 'lewdness_level'):
            return 1
            
        lewdness = chat_history.lewdness_level
        
        # Вычисляем прогресс внутри текущей сцены (0-20%)
        # Например: lewdness=23 -> scene_progress=3, lewdness=47 -> scene_progress=7
        scene_progress = lewdness % 20
        
        # Определяем акт (расширенные диапазоны для лучшего попадания в финал)
        if scene_progress < 5:
            act = 1  # Начало: 0-4%
        elif scene_progress < 10:
            act = 2  # Развитие: 5-9%
        elif scene_progress < 16:
            act = 3  # Кульминация: 10-15% (РАСШИРЕНО)
        else:
            act = 4  # ФИНАЛ: 16-19% (РАСШИРЕНО для большего шанса попадания)
            
        print(f"\n{'='*60}")
        print(f"[SCENE_ACT_SYSTEM] 🎬 ОПРЕДЕЛЕНИЕ АКТА СЦЕНЫ")
        print(f"{'='*60}")
        print(f"Текущий lewdness level: {lewdness}%")
        print(f"Прогресс внутри сцены: {scene_progress}% (lewdness % 20)")
        print(f"Текущий акт: {act}/4")
        print(f"Диапазоны: Акт1[0-4], Акт2[5-9], Акт3[10-15], Акт4[16-19]")
        if act == 4:
            print(f"⚠️  ФИНАЛЬНЫЙ АКТ - сцена должна завершаться!")
        print(f"{'='*60}\n")
        
        return act

    def _apply_scene_variants(self, character: Dict[str, Any], chat_history) -> Dict[str, Any]:
        """Apply scene variant overrides to character."""
        if not hasattr(chat_history, 'active_scene_id') or not chat_history.active_scene_id:
            return character

        scene_id = chat_history.active_scene_id
        character = character.copy()
        prompt_parts = character["prompt_parts"].copy()

        # First, apply scene_variants from character file if they exist
        scene_variants = character.get("scene_variants", {})
        if scene_id in scene_variants:
            scene_variant = scene_variants[scene_id]
            personality_override = scene_variant.get("personality_override", {})
            archetype_name = scene_variant.get("archetype_name", "")

            prompt_parts.update(personality_override)
            logger.info(f"[SCENE_VARIANT] Applied archetype '{archetype_name}' for scene '{scene_id}'")

        # Then, load and apply ai_prompt from scenes.json with ACT SYSTEM
        try:
            from data_loader import load_scenes
            scenes = load_scenes()
            current_scene = next((s for s in scenes if s.get('id') == scene_id), None)
            
            if current_scene:
                # Определяем текущий акт сцены
                current_act = self._get_current_scene_act(chat_history)
                
                # Build scene context instructions
                scene_instructions = []
                
                # ОТКЛЮЧЕНО: Выбор промптов по актам (ai_prompt_act2, ai_prompt_act3, ai_prompt_act4_finale)
                # act_prompt_key = f'ai_prompt_act{current_act}'
                # if current_act == 4:
                #     act_prompt_key = 'ai_prompt_act4_finale'
                # 
                # # Пробуем получить промпт для конкретного акта
                # ai_prompt = current_scene.get(act_prompt_key, '')
                # 
                # # Если промпта для акта нет, используем общий ai_prompt
                # if not ai_prompt:
                #     ai_prompt = current_scene.get('ai_prompt', '')
                #     print(f"[SCENE_ACT_SYSTEM] ⚠️  Промпт для акта {current_act} не найден, используется общий ai_prompt")
                # else:
                #     print(f"[SCENE_ACT_SYSTEM] ✅ Применен промпт для акта {current_act}: {act_prompt_key}")
                
                # Используем только общий ai_prompt для всех актов
                ai_prompt = current_scene.get('ai_prompt', '')
                print(f"[SCENE_ACT_SYSTEM] ℹ️  Используется общий ai_prompt (промпты актов отключены)")
                
                if ai_prompt:
                    # Просто добавляем ai_prompt без информации об актах
                    scene_instructions.append(ai_prompt)
                    print(f"[SCENE_ACT_SYSTEM] 📝 Добавлен ai_prompt в промпт")
                
                # Add scene context instruction
                scene_name = current_scene.get('name', 'Неизвестная сцена')
                scene_prompt = current_scene.get('scene_prompt', '')
                
                if scene_prompt:
                    # Add instruction to consider scene context БЕЗ ЗАГОЛОВКОВ
                    context_instruction = f"Ты находишься в сцене '{scene_name}'. Учитывай атмосферу: {scene_prompt}. Создавай погружение в данную обстановку."
                    scene_instructions.append(context_instruction)
                    logger.info(f"[SCENE_CONTEXT] Added scene context for '{scene_id}': {scene_name}")
                
                # Apply all scene instructions to communication_style
                if scene_instructions:
                    current_style = prompt_parts.get("communication_style", "")
                    additional_instructions = "\n\n".join(scene_instructions)
                    
                    if current_style:
                        prompt_parts["communication_style"] = f"{current_style}\n\n{additional_instructions}"
                    else:
                        prompt_parts["communication_style"] = additional_instructions
                    
                    logger.info(f"[SCENE_AI_PROMPT] Applied scene instructions for '{scene_id}': {len(scene_instructions)} instruction(s)")
                    print(f"[SCENE_ACT_SYSTEM] ✅ Промпт успешно применен к communication_style")
                else:
                    logger.warning(f"[SCENE_AI_PROMPT] No scene instructions found for scene '{scene_id}'")
            else:
                logger.warning(f"[SCENE_AI_PROMPT] Scene '{scene_id}' not found in scenes.json")
                
        except Exception as e:
            logger.error(f"[SCENE_AI_PROMPT] Error loading ai_prompt for scene '{scene_id}': {e}")
            print(f"[SCENE_ACT_SYSTEM] ❌ Ошибка: {e}")

        character["prompt_parts"] = prompt_parts
        return character

    async def _build_lore_summary(self, character: Dict[str, Any], chat_history=None) -> str:
        """Build lore summary from network relations and role instructions."""
        character_id = character.get("id", character.get("name", "unknown").lower())
        relations = self.network_service.get_relations(character_id)
        
        # Получаем роль пользователя из БД
        user_role = ""
        world_id = character.get("world_id")
        
        if chat_history and world_id:
            from database import get_user_world_role
            try:
                user_role = await get_user_world_role(chat_history.chat_id, world_id) or ""
            except Exception as e:
                print(f"❌ Ошибка загрузки роли из БД: {e}")
                user_role = ""
        
        # ИСПРАВЛЕНИЕ: Если роль не установлена, получаем default_role из мира (worlds.json)
        if not user_role and world_id:
            # Получаем default_role из world_node через network_service
            world_node = self.network_service.graph.nodes.get(world_id)
            if world_node:
                user_role = world_node.get("default_role", "")
                if user_role:
                    print(f"ℹ️  Роль не найдена в БД, используем default_role из мира '{world_id}': '{user_role}'")
        
        print(f"\n{'='*60}")
        print(f"🎭 [ROLE_SYSTEM] ОПРЕДЕЛЕНИЕ РОЛИ ПОЛЬЗОВАТЕЛЯ")
        print(f"{'='*60}")
        print(f"Персонаж: {character.get('name', character_id)}")
        print(f"Character ID: {character_id}")
        print(f"World ID: {character.get('world_id')}")
        print(f"user_role из БД: '{user_role}' {'(пустая - будет использован default_role)' if not user_role else ''}")
        
        # Если это кастомная роль - загружаем детали из БД
        role_instruction = ""
        if user_role and user_role.startswith('custom_role_'):
            print(f"🎨 КАСТОМНАЯ роль обнаружена: {user_role}")
            try:
                from custom_roles_system import get_custom_roles_manager
                manager = get_custom_roles_manager()
                custom_role = await manager.repository.get_by_id(user_role)
                
                if custom_role:
                    role_name = custom_role.get('name', 'Кастомная роль')
                    user_name = custom_role.get('user_name', '')
                    role_description = custom_role.get('description', '')
                    role_tone = custom_role.get('tone', '')
                    role_hints = custom_role.get('context_hints', '')
                    
                    # Формируем подробную инструкцию для AI
                    if user_name:
                        role_instruction = f"Пользователь играет роль '{role_name}'. Обращайся к пользователю по имени: {user_name}.\n\n"
                    else:
                        role_instruction = f"Пользователь играет роль '{role_name}'.\n\n"
                    role_instruction += f"Описание роли: {role_description}\n\n"
                    
                    if role_tone:
                        role_instruction += f"Тон общения с этой ролью: {role_tone}\n\n"
                    
                    if role_hints:
                        role_instruction += f"Дополнительный контекст: {role_hints}\n\n"
                    
                    role_instruction += "ВАЖНО: Обращайся к пользователю согласно этой роли. Учитывай описание роли в своих ответах и поведении."
                    
                    print(f"✅ Загружена кастомная роль: {role_name}")
                    print(f"📝 Описание: {role_description[:100]}...")
                    print(f"✅ ИНСТРУКЦИЯ КАСТОМНОЙ РОЛИ сформирована ({len(role_instruction)} символов)")
                    print(f"{'='*60}\n")
                else:
                    print(f"⚠️  Кастомная роль не найдена в БД, используем базовую инструкцию")
                    print(f"{'='*60}\n")
                    # Fallback на базовую инструкцию из network_service
                    role_instruction = self.network_service.get_role_instruction(character_id, user_role)
            except Exception as e:
                print(f"❌ Ошибка загрузки кастомной роли: {e}")
                print(f"{'='*60}\n")
                # Fallback на базовую инструкцию
                role_instruction = self.network_service.get_role_instruction(character_id, user_role)
        else:
            # Встроенная роль - используем network_service
            role_instruction = self.network_service.get_role_instruction(character_id, user_role)
            
            if role_instruction:
                print(f"✅ Получена инструкция встроенной роли")
                print(f"📝 Превью инструкции: {role_instruction[:150]}...")
                print(f"{'='*60}\n")
            else:
                print(f"⚠️  Инструкция роли НЕ найдена")
                print(f"{'='*60}\n")
        
        if role_instruction:
            return f"{relations}\n\n{role_instruction}"
        
        return relations

    def _build_proactive_instructions(self, character: Dict[str, Any]) -> str:
        """Extract proactive instructions from character."""
        proactive = character.get("proactive_instructions", {})
        if isinstance(proactive, dict) and "general" in proactive:
            return proactive["general"]
        elif isinstance(proactive, str):
            return proactive
        return ""

    def _determine_lewdness_instruction(self, character: Dict[str, Any], chat_history) -> str:
        """Determine the appropriate lewdness instruction using new personality gradation system."""
        
        current_lewdness = getattr(chat_history, 'lewdness_level', 0)
        
        # ТОЛЬКО personality gradation система - без fallback к legacy
        personality_instruction = personality_gradation_processor.get_personality_pattern(
            character, current_lewdness
        )
        
        if personality_instruction:
            logger.info(f"[PERSONALITY_GRADATION] Using personality gradation for level {current_lewdness}")
            final_instruction = personality_instruction
        else:
            # Если personality gradation не сработала, принудительно создаем простую инструкцию
            logger.warning(f"[PERSONALITY_GRADATION] No pattern found, using basic instruction for level {current_lewdness}")
            final_instruction = f"Веди себя соответственно уровню lewdness {current_lewdness}."
        
        # Добавляем информацию о наготе из lewdness_variants если применимо  
        nudity_awareness = ""
        try:
            from ai_service_modules.lewdness_processor import lewdness_processor
            clothing_override, should_override = lewdness_processor.should_override_clothing(
                character, chat_history, "text_prompt"
            )
            
            if should_override and clothing_override:
                # Добавляем к инструкции информацию о том что персонаж должен знать о своем состоянии
                nudity_awareness = f"\n\nВАЖНО: Ты {clothing_override}. Ты полностью осознаешь это и ведешь себя соответственно. Это влияет на твое поведение, уверенность и то как ты описываешь свои действия."
                logger.info(f"[LEWDNESS] Added nudity awareness to instruction")
        except Exception as e:
            logger.error(f"[LEWDNESS] Error adding nudity awareness: {e}")
            
        return final_instruction + nudity_awareness

    def _determine_lewdness_instruction_legacy(self, character: Dict[str, Any], chat_history) -> str:
        """Legacy lewdness instruction logic for backwards compatibility."""
        
        # User-set lewdness имеет ВЫСШИЙ приоритет - игнорирует сцены и trust level
        user_set_lewdness = getattr(chat_history, 'user_set_lewdness', False)
        if hasattr(chat_history, 'lewdness_level') and chat_history.lewdness_level is not None and user_set_lewdness:
            effective_lewdness = chat_history.lewdness_level
            logger.info(f"[LEWDNESS_LEGACY] Using user-set lewdness (HIGHEST PRIORITY): {effective_lewdness}")
        else:
            # Check scene variant lewdness override
            scene_lewdness = character.get("prompt_parts", {}).get("lewdness_base_level")
            if scene_lewdness is not None:
                effective_lewdness = scene_lewdness
                logger.info(f"[LEWDNESS_LEGACY] Using scene variant lewdness: {effective_lewdness}")
            else:
                # Use trust-level based lewdness
                trust_level_str = str(getattr(chat_history, 'trust_level', 0))
                trust_config = character.get("trust_levels", {})
                if trust_level_str in trust_config:
                    effective_lewdness = trust_config[trust_level_str].get("lewdness_level", 0)
                else:
                    effective_lewdness = 0
                logger.info(f"[LEWDNESS_LEGACY] Using trust-level lewdness for level {trust_level_str}: {effective_lewdness}")

        # Map lewdness to instruction category
        lewdness_instructions = character.get("prompt_parts", {}).get("lewdness_instructions", {})
        lewdness_key = "low"  # default

        if effective_lewdness > 80:
            lewdness_key = "maximum"
        elif effective_lewdness > 50:
            lewdness_key = "high"
        elif effective_lewdness > 20:
            lewdness_key = "medium"

        base_instruction = lewdness_instructions.get(lewdness_key, lewdness_instructions.get("low", "Веди себя сдержанно."))
        
        return base_instruction

    async def _build_events_context(self, character: Dict[str, Any], chat_history) -> str:
        """
        Загружает события из БД и форматирует их для контекста AI.
        Фильтрует по роли пользователя и текущему lewdness уровню.
        """
        try:
            character_id = character.get("id", character.get("name", "unknown").lower())
            user_id = chat_history.chat_id
            current_lewdness = getattr(chat_history, 'lewdness_level', 0)
            
            # Получаем роль пользователя из БД
            user_role = ""
            world_id = character.get("world_id")
            if world_id:
                from database import get_user_world_role
                try:
                    user_role = await get_user_world_role(user_id, world_id) or ""
                except Exception as e:
                    logger.error(f"[EVENTS_CONTEXT] Error loading user role: {e}")
            
            print(f"\n{'='*60}")
            print(f"📖 [EVENTS_CONTEXT] ЗАГРУЗКА СОБЫТИЙ ИЗ БД")
            print(f"{'='*60}")
            print(f"User ID: {user_id}")
            print(f"Character: {character_id}")
            print(f"Role: {user_role or 'default'}")
            print(f"Current Lewdness: {current_lewdness}%")
            
            # Загружаем события из БД
            from shared_services import get_events_manager
            events_manager = get_events_manager()
            
            # ИСПРАВЛЕНИЕ: Используем правильный метод
            events = events_manager.get_unread_events_for_character(
                user_id, character_id, scene_id=None
            )
            
            if not events:
                print(f"ℹ️  Событий не найдено")
                print(f"{'='*60}\n")
                return ""
            
            print(f"📊 Всего событий загружено: {len(events)}")
            
            # Фильтруем события:
            # 1. По роли пользователя (если роль указана)
            # 2. По lewdness (только доступные события - lewdness_level <= current_lewdness)
            filtered_events = []
            for event in events:
                # Проверка роли
                event_role = event.get('role_id')
                if user_role and event_role and event_role != user_role:
                    continue  # Пропускаем события другой роли
                
                # Проверка lewdness
                event_lewdness = event.get('lewdness_level', 0)
                if event_lewdness > current_lewdness:
                    continue  # Пропускаем события будущего уровня
                
                filtered_events.append(event)
            
            print(f"✅ Отфильтровано событий: {len(filtered_events)}")
            
            if not filtered_events:
                print(f"ℹ️  Нет доступных событий для текущего контекста")
                print(f"{'='*60}\n")
                return ""
            
            # Сортируем по времени создания (от старых к новым)
            filtered_events.sort(key=lambda e: e.get('created_at', ''))
            
            # Берем последние 5-7 событий (чтобы не перегружать контекст)
            recent_events = filtered_events[-7:]
            
            # Форматируем события для промпта
            events_text_parts = []
            events_text_parts.append("=== ВАЖНЫЕ СОБЫТИЯ ВАШИХ ОТНОШЕНИЙ ===")
            events_text_parts.append("(Ты помнишь эти моменты и можешь упоминать их в разговоре)")
            events_text_parts.append("")
            
            for event in recent_events:
                marker = event.get('event_marker', 'Событие')
                title = event.get('event_title', '')
                description = event.get('event_description', '')
                lewdness = event.get('lewdness_level', 0)
                category = event.get('category_name', '')
                
                event_text = f"• {marker}"
                if title and title != marker:
                    event_text += f": {title}"
                if description:
                    event_text += f"\n  {description}"
                event_text += f" (уровень близости: {lewdness}%)"
                if category:
                    event_text += f" [{category}]"
                
                events_text_parts.append(event_text)
            
            events_text_parts.append("")
            events_text_parts.append("Используй эти события для создания более живого и последовательного диалога.")
            
            events_context = "\n".join(events_text_parts)
            
            print(f"📝 Сформирован контекст событий ({len(events_context)} символов)")
            print(f"📖 Preview: {events_context[:200]}...")
            print(f"{'='*60}\n")
            
            return events_context
            
        except Exception as e:
            logger.error(f"[EVENTS_CONTEXT] Error building events context: {e}")
            print(f"❌ [EVENTS_CONTEXT] Ошибка: {e}")
            import traceback
            traceback.print_exc()
            print(f"{'='*60}\n")
            return ""

    async def _build_psychological_instructions(self, character: Dict[str, Any], chat_history) -> str:
        """Build psychological profile instructions for character behavior from DATABASE."""
        character_name = character.get('name', 'Unknown')
        character_id = character.get('id', character_name.lower())
        user_id = chat_history.chat_id
        
        if not self.psychological_manager:
            print(f"⚠️  [PSYCHOLOGICAL_PROFILE] Manager not available for {character_name}, skipping")
            return ""
        
        try:
            # Получаем текущий lewdness для контекста
            current_lewdness = getattr(chat_history, 'lewdness_level', 0)
            scene_id = getattr(chat_history, 'active_scene_id', None)
            
            print(f"\n{'='*60}")
            print(f"🧠 [PSYCHOLOGICAL_PROFILE] START")
            print(f"{'='*60}")
            print(f"User ID: {user_id}")
            print(f"Character: {character_name} (id: {character_id})")
            print(f"Lewdness: {current_lewdness}/100")
            print(f"Scene: {scene_id or 'No scene'}")
            
            # 🔥 ЗАГРУЖАЕМ ПРОФИЛЬ ИЗ БД с fallback на character.json
            from database import get_psychological_profile
            
            # Получаем профиль пользователя из БД (используя await)
            db_profile = await get_psychological_profile(user_id, character_id)
            
            print(f"📊 DB Profile loaded:")
            print(f"  - Archetype: {db_profile.get('archetype_id', 'None')}")
            print(f"  - Empathy: {db_profile.get('empathy', 50)}")
            print(f"  - Critical Thinking: {db_profile.get('critical_thinking', 50)}")
            print(f"  - Manipulativeness: {db_profile.get('manipulativeness', 50)}")
            print(f"  - Vulnerability: {db_profile.get('vulnerability', 50)}")
            
            # Проверяем, настраивал ли пользователь профиль
            # Если archetype_id=None и все черты по 50 - это дефолт из БД, используем character.json
            is_default_profile = (
                db_profile.get('archetype_id') is None and
                db_profile.get('empathy', 50) == 50 and
                db_profile.get('critical_thinking', 50) == 50 and
                db_profile.get('manipulativeness', 50) == 50 and
                db_profile.get('vulnerability', 50) == 50
            )
            
            if is_default_profile:
                print(f"ℹ️  Используется профиль из character.json (пользователь не настраивал)")
                # Используем оригинальный character как есть
                character_with_profile = character
            else:
                print(f"✅ Применяем персональный профиль пользователя из БД")
                # Применяем профиль из БД к персонажу
                character_with_profile = character.copy()
                
                if db_profile.get('archetype_id'):
                    character_with_profile['archetype_id'] = db_profile['archetype_id']
                    print(f"  Archetype from DB: {db_profile['archetype_id']}")
                
                # Применяем trait значения из БД
                if 'psychological_profile' not in character_with_profile:
                    character_with_profile['psychological_profile'] = {}
                
                for trait in ['empathy', 'critical_thinking', 'manipulativeness', 'vulnerability']:
                    value = db_profile.get(trait, 50)
                    character_with_profile['psychological_profile'][trait] = {
                        'progression': {
                            '0-20': value,
                            '21-40': value,
                            '41-60': value,
                            '61-80': value,
                            '81-100': value
                        }
                    }
                    print(f"  {trait}: {value}")
            
            # Формируем контекст
            context = {
                'lewdness': current_lewdness,
                'scene_id': scene_id
            }
            
            # Генерируем психологические инструкции с профилем из БД
            instructions = self.psychological_manager.generate_prompt_instructions(
                character_with_profile, context
            )
            
            if instructions:
                print(f"✅ Generated {len(instructions)} characters of instructions")
                print(f"📝 Preview: {instructions[:200]}...")
                print(f"{'='*60}\n")
                return instructions
            else:
                print(f"ℹ️  No psychological instructions generated")
                print(f"{'='*60}\n")
                return ""
                
        except Exception as e:
            print(f"❌ [PSYCHOLOGICAL_PROFILE] Error: {e}")
            import traceback
            traceback.print_exc()
            print(f"{'='*60}\n")
            return ""

    def _prepare_message_history(self, chat_history) -> list:
        """Prepare recent message history for the current scene."""
        # ИСПРАВЛЕНИЕ: Используем character_id + role_id для правильного ключа
        char_id = chat_history.active_character.get('id', 'default')
        
        # Получаем role_id из current_role_id если он есть
        role_id = getattr(chat_history, 'current_role_id', None)
        
        # Создаем контекстный ключ с учетом роли
        from context_keys import get_character_context_key
        messages_key = get_character_context_key(char_id, role_id)
        
        print(f"📨 [CONTEXT_BUILDER] Получение истории для messages_key='{messages_key}'", flush=True)
        
        scene_messages = chat_history.messages_by_character.get(messages_key, [])
        print(f"📨 [CONTEXT_BUILDER] Найдено {len(scene_messages)} сообщений", flush=True)

        # Use MAX_HISTORY from config for backwards compatibility
        max_hist = 20  # fallback value
        try:
            from config import MAX_HISTORY
            max_hist = MAX_HISTORY
        except ImportError:
            pass

        # Convert to API format (last messages)
        recent_messages = []
        for msg in scene_messages[-max_hist:]:
            recent_messages.append({
                "role": msg.role,
                "content": msg.content
            })

        return recent_messages
