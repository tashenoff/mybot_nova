"""
Memory Manager for AI Service
Handles LangChain conversation memory, caching, and related operations.
"""
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from collections import OrderedDict
from langchain.memory import ConversationBufferWindowMemory
from langchain.schema import BaseMessage, HumanMessage, AIMessage
import json
import re
import asyncio
from models import ChatHistory
import database as db
from config import OPENROUTER_API_KEY, OPENROUTER_URL, MODEL_ID, MAX_TOKENS

logger = logging.getLogger(__name__)


class LRUCache:
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.cache = OrderedDict()

    def get(self, key: str):
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        return None

    def set(self, key: str, value):
        if key in self.cache:
            self.cache.move_to_end(key)
        else:
            if len(self.cache) >= self.max_size:
                oldest_key, _ = self.cache.popitem(last=False)
                logger.info(f"LRU cache evicted: {oldest_key}")
            self.cache[key] = value

    def clear(self, chat_id=None):
        if chat_id:
            keys_to_del = [k for k in list(self.cache) if k.startswith(f"{chat_id}_")]
            for k in keys_to_del:
                del self.cache[k]
            logger.info(f"Cleared {len(keys_to_del)} cache entries for chat {chat_id}")
        else:
            self.cache.clear()
            logger.info("Full LRU cache cleared")


class MemoryManager:
    """Manages conversation memory using LangChain for chat history and characters."""
    
    def __init__(self):
        self.memory_cache = LRUCache(max_size=100)
        self.api_key = OPENROUTER_API_KEY
        self.api_url = OPENROUTER_URL
        self.model_id = MODEL_ID
        self.max_tokens = MAX_TOKENS
        self.client = None  # Will be set by AIService if needed for API calls
        self.pending_histories: Dict[int, ChatHistory] = {}
        self.save_scheduled = False
        self.save_interval = 5  # seconds

    def set_client(self, client):
        """Set the HTTP client for API calls (called by AIService)."""
        self.client = client

    async def _make_api_request(self, messages: list, temperature: float = 0.8) -> Optional[str]:
        """Make API request (using unified BaseAPIClient logic)."""
        if not self.client:
            logger.error("No HTTP client set for MemoryManager API call")
            return None

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        data = {
            "model": self.model_id,
            "max_tokens": self.max_tokens,
            "temperature": temperature,
            "top_p": 0.9,
            "messages": messages,
        }

        # Use the unified retry logic
        try:
            response_data = await self._execute_with_retry(data, headers, retries=3)
            if response_data is None:
                return None
            return self._process_successful_response(response_data)
        except Exception as e:
            logger.error(f"API request error: {e}")
            return None

    async def _execute_with_retry(self, data: Dict, headers: Dict, retries: int) -> Optional[Dict]:
        """Use unified retry logic from BaseAPIClient."""
        if not self.client:
            logger.error("No HTTP client set")
            return None

        backoff_factor = 1
        for attempt in range(retries):
            try:
                response = await self.client.post(self.api_url, headers=headers, json=data, timeout=30)

                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    logger.warning(f"Rate limited (attempt {attempt + 1}/{retries}). Retrying in {backoff_factor} seconds...")
                    await asyncio.sleep(backoff_factor)
                    backoff_factor *= 2
                    continue
                else:
                    logger.error(f"API error: {response.status_code} - {response.text}")
                    return None

            except asyncio.TimeoutError:
                logger.error("Request timeout")
                return None
            except Exception as e:
                logger.error(f"API request error: {e}")
                return None

        logger.error("All retry attempts exhausted")
        return None

    def _process_successful_response(self, response_data: Dict) -> Optional[str]:
        """Process successful API response."""
        if "choices" in response_data and len(response_data["choices"]) > 0:
            content = response_data["choices"][0]["message"]["content"]
            return content.strip() if content and content.strip() else None
        return None

    def _get_or_create_memory(self, chat_id: int, character_id: str, character_name: str = "AI", scene_id: str = None) -> ConversationBufferWindowMemory:
        """Get or create LangChain memory for chat, character, and scene."""
        # Если есть scene_id, включаем его в ключ для раздельной памяти архетипов
        if scene_id:
            memory_key = f"{chat_id}_{character_id}_{scene_id}"
        else:
            memory_key = f"{chat_id}_{character_id}"
        
        memory = self.memory_cache.get(memory_key)
        if memory is None:
            logger.debug(f"Cache miss for {memory_key}, size: {len(self.memory_cache.cache)}/{self.memory_cache.max_size}")
            memory = ConversationBufferWindowMemory(
                k=20,  # Store last 20 messages
                return_messages=False,
                ai_prefix=character_name,
                human_prefix="User"
            )
            self.memory_cache.set(memory_key, memory)
            logger.info(f"Created new LangChain memory for chat {chat_id}, character {character_id}")
        else:
            logger.debug(f"Cache hit for {memory_key}, size: {len(self.memory_cache.cache)}/{self.memory_cache.max_size}")
        
        return memory

    async def get_memory_context(self, chat_history: ChatHistory) -> str:
        """Get context from messages_by_character - показывает тот же источник что использует AI."""
        try:
            character = chat_history.active_character
            if character:
                character_name = character.get("name", "AI")
                character_id = character.get("id", "default")
            else:
                character_name = "AI"
                character_id = "default"
            
            # 🔧 ИСПРАВЛЕНИЕ: Используем ту же логику что и в character_context_builder.py
            if hasattr(chat_history, 'active_scene_id') and chat_history.active_scene_id:
                messages_key = f"{character_id}_{chat_history.active_scene_id}"
            else:
                messages_key = character_id
            
            logger.info(f"🧠 [/MEMORY] Ищем историю messages_by_character для ключа: {messages_key}")
            
            # Получаем сообщения из того же источника что использует AI
            scene_messages = chat_history.messages_by_character.get(messages_key, [])
            
            if scene_messages:
                # Форматируем сообщения в читаемый вид
                formatted_messages = []
                for msg in scene_messages:
                    role = "User" if msg.role == "user" else character_name
                    formatted_messages.append(f"{role}: {msg.content}")
                
                context = "\n".join(formatted_messages)
                logger.info(f"🧠 [/MEMORY] Найдена история в messages_by_character для {messages_key}: {len(scene_messages)} сообщений")
                return context
            
            # Если в messages_by_character нет данных, проверяем fallback в memory_states
            if messages_key in chat_history.memory_states:
                try:
                    saved_messages = chat_history.memory_states[messages_key].get("messages", [])
                    if saved_messages:
                        temp_memory = ConversationBufferWindowMemory(
                            k=100,
                            return_messages=False,
                            ai_prefix=character_name,
                            human_prefix="User"
                        )
                        
                        for msg in saved_messages:
                            if msg["type"] == "human":
                                temp_memory.chat_memory.add_user_message(msg["content"])
                            elif msg["type"] == "ai":
                                temp_memory.chat_memory.add_ai_message(msg["content"])
                        
                        memory_variables = temp_memory.load_memory_variables({})
                        context = memory_variables.get("history", "")
                        if context:
                            logger.info(f"🧠 [/MEMORY] Fallback: найдена память в memory_states для {messages_key}")
                            return context
                
                except Exception as e:
                    logger.error(f"Error restoring memory_states fallback for key {messages_key}: {e}")
            
            # Если ничего не найдено
            scene_name = "эта сцена"
            if hasattr(chat_history, 'active_scene_id') and chat_history.active_scene_id:
                scene_id = chat_history.active_scene_id
                if character.get('scene_variants', {}).get(scene_id):
                    scene_variant = character['scene_variants'][scene_id]
                    scene_name = scene_variant.get('archetype_name', scene_id)
                else:
                    scene_name = f"сцена {scene_id}"
                
                logger.info(f"🧠 [/MEMORY] Пустая память для сцены '{scene_name}'")
                return f"Пока ничего не помню о нашем разговоре в этой сцене ({scene_name})."
            else:
                logger.info(f"🧠 [/MEMORY] Пустая память для персонажа {character_id}")
                return "Пока ничего не помню о нашем разговоре."
            
        except Exception as e:
            logger.error(f"Error getting memory context: {e}")
            return "Пока ничего не помню о нашем разговоре."

    async def has_prior_conversation(self, chat_id: int, char_id: str, scene_id: str = None, chat_history: ChatHistory = None) -> bool:
        """Check for prior conversations with character in specific scene."""
        try:
            memory = self._get_or_create_memory(chat_id, char_id, "AI", scene_id)
            
            # ИСПРАВЛЕНО: Принимаем chat_history как параметр, чтобы НЕ создавать новый объект!
            if chat_history is None:
                logger.warning(f"has_prior_conversation: chat_history не передан, проверка может быть неточной!")
                return len(memory.chat_memory.messages) > 0
            
            # Ключ памяти с учетом сцены для изоляции архетипов
            memory_key = f"{char_id}_{scene_id}" if scene_id else char_id
            
            if memory_key in chat_history.memory_states:
                saved_messages = chat_history.memory_states[memory_key].get("messages", [])
                logger.info(f"has_prior_conversation: saved_messages len = {len(saved_messages)} for {memory_key} in chat {chat_id}")
                memory.chat_memory.messages = []
                for msg in saved_messages:
                    if msg["type"] == "human":
                        memory.chat_memory.add_user_message(msg["content"])
                    elif msg["type"] == "ai":
                        memory.chat_memory.add_ai_message(msg["content"])
            has_messages = len(memory.chat_memory.messages) > 0
            logger.info(f"has_prior_conversation for {memory_key} in chat {chat_id}: {has_messages} (len: {len(memory.chat_memory.messages)})")
            return has_messages
        except Exception as e:
            logger.error(f"Error checking prior conversations: {e}")
            return False

    async def extract_user_name_from_memory(self, chat_id: int, char_id: str, chat_history: ChatHistory = None) -> Optional[str]:
        """Extract user name from first human message in memory."""
        try:
            # ИСПРАВЛЕНО: Принимаем chat_history как параметр, чтобы НЕ создавать новый объект!
            if chat_history is None:
                logger.warning(f"extract_user_name_from_memory: chat_history не передан, создаем новый (может сбросить lewdness)!")
                chat_history = await db.get_chat_history(chat_id, characters=[])
            
            # Check cached name first
            if chat_history.user_name:
                logger.info(f"Cached user name '{chat_history.user_name}' for chat {chat_id}")
                return chat_history.user_name
            
            memory = self._get_or_create_memory(chat_id, char_id, "AI")
            if char_id in chat_history.memory_states:
                saved_messages = chat_history.memory_states[char_id].get("messages", [])
                memory.chat_memory.messages = []
                for msg in saved_messages:
                    if msg["type"] == "human":
                        memory.chat_memory.add_user_message(msg["content"])
                    elif msg["type"] == "ai":
                        memory.chat_memory.add_ai_message(msg["content"])
            
            human_messages = [msg for msg in memory.chat_memory.messages if msg.type == "human"]
            if human_messages:
                recent_human = human_messages[-5:]
                conversation_snippet = "\n".join([msg.content.strip() for msg in recent_human])
                
                # Fallback regex for name extraction
                pattern = re.compile(r"\b(?:я|меня|моё имя|зови меня|зовут)\s+([A-ZА-ЯЁ][a-zа-яё]+)\b", re.IGNORECASE)
                match = pattern.search(conversation_snippet)
                if match:
                    extracted_name = match.group(1)
                    chat_history.user_name = extracted_name
                    await self.schedule_save(chat_id, chat_history)
                    logger.info(f"Regex extracted and cached name '{extracted_name}' for chat {chat_id}, char {char_id}")
                    return extracted_name
                
                extract_prompt = (
                    f"From this conversation snippet, extract the user's name if they introduced themselves (e.g., 'Hi, I'm John' or similar). "
                    f"If clear name found, respond with JSON only: {{'name': 'extracted name', 'confidence': true, 'reason': 'brief reason'}}. "
                    f"If no clear name or just random message, {{'name': null, 'confidence': false, 'reason': 'no name found'}}. "
                    f"Conversation:\n{conversation_snippet}"
                )
                extract_messages = [{"role": "user", "content": extract_prompt}]
                ai_response = await self._make_api_request(extract_messages, temperature=0)
                
                if ai_response:
                    try:
                        start = ai_response.find('{')
                        end = ai_response.rfind('}') + 1
                        if start != -1 and end > 0:
                            json_part = ai_response[start:end]
                            data = json.loads(json_part)
                            extracted_name = data.get("name")
                            confidence = data.get("confidence", False)
                            if confidence and extracted_name:
                                chat_history.user_name = extracted_name
                                await self.schedule_save(chat_id, chat_history)
                                logger.info(f"AI extracted and cached name '{extracted_name}' for chat {chat_id}, char {char_id}: {data.get('reason', 'extracted')}")
                                return extracted_name
                            else:
                                logger.info(f"AI could not extract name: {data.get('reason', 'low confidence')}")
                        else:
                            logger.warning(f"Could not parse AI extraction response: {ai_response}")
                    except json.JSONDecodeError as e:
                        logger.error(f"JSON parse error in name extraction: {e}")
                
                logger.info(f"Name extraction failed for chat {chat_id}, char {char_id}")
            
            logger.info(f"User name not found in memory for chat {chat_id}, char {char_id}")
            return None
        except Exception as e:
            logger.error(f"Error extracting name from memory: {e}")
            return None

    async def schedule_save(self, chat_id: int, chat_history: ChatHistory):
        """Schedule a debounced save for the chat history."""
        self.pending_histories[chat_id] = chat_history
        if not self.save_scheduled:
            self.save_scheduled = True
            asyncio.create_task(self._save_loop())

    async def _save_loop(self):
        """Debounced save loop."""
        while self.pending_histories:
            await asyncio.sleep(self.save_interval)
            pending = list(self.pending_histories.items())
            for chat_id, chat_history in pending:
                try:
                    await db.save_chat_history(chat_history)
                    logger.info(f"Saved memory state for chat {chat_id}")
                    del self.pending_histories[chat_id]
                    logger.debug(f"Debounced save completed for chat {chat_id}")
                except Exception as e:
                    logger.error(f"Error in debounced save for chat {chat_id}: {e}")
                    del self.pending_histories[chat_id]  # Remove even on error to avoid infinite loop
            if self.pending_histories:
                await asyncio.sleep(self.save_interval)  # Brief pause before next batch
        self.save_scheduled = False

    async def update_memory_after_response(self, chat_history: ChatHistory, user_message: str, ai_response: str) -> Dict[str, Any]:
        """Update LangChain memory after response. Returns memory_state for DB save."""
        try:
            character = chat_history.active_character
            if character:
                character_name = character.get("name", "AI")
                character_id = character.get("id", "default")
            else:
                character_name = "AI"
                character_id = "default"
            
            # Получаем scene_id для раздельной памяти архетипов
            scene_id = getattr(chat_history, 'active_scene_id', None)
            memory = self._get_or_create_memory(chat_history.chat_id, character_id, character_name, scene_id)
            
            memory.save_context({"input": user_message}, {"output": ai_response})
            
            # Serialize memory state - СОХРАНЯЕМ СУЩЕСТВУЮЩИЕ ПОЛЯ!
            new_memory_state = {
                "messages": [
                    {"type": msg.type, "content": msg.content}
                    for msg in memory.chat_memory.messages
                ]
            }
            
            # Ключ памяти включает scene_id для раздельного хранения архетипов
            memory_key = f"{character_id}_{scene_id}" if scene_id else character_id
            
            # ВАЖНО: Сохраняем существующие поля (lewdness_level и др.)
            if memory_key in chat_history.memory_states:
                existing_state = chat_history.memory_states[memory_key]
                # Обновляем только messages, сохранив остальное
                new_memory_state.update(existing_state)
                new_memory_state["messages"] = new_memory_state["messages"]  # Обновляем messages
            
            chat_history.memory_states[memory_key] = new_memory_state
            logger.info(f"Updated LangChain memory for chat {chat_history.chat_id}, character {character_id}")
            
            await self.schedule_save(chat_history.chat_id, chat_history)
            
            return new_memory_state
            
        except Exception as e:
            logger.error(f"Error updating memory: {e}")
            return {}

    async def update_memory_after_image_prompt(self, chat_history: ChatHistory, cleaned_response: str):
        """Update memory after extracting image prompt (no user message)."""
        try:
            if not chat_history.messages or not chat_history.messages[-1].role == "assistant":
                return
            
            character = chat_history.active_character
            if character:
                character_id = character.get("id", "default")
                character_name = character.get("name", "AI")
            else:
                character_id = "default"
                character_name = "AI"
            
            # Получаем scene_id для раздельной памяти архетипов
            scene_id = getattr(chat_history, 'active_scene_id', None)
            memory = self._get_or_create_memory(chat_history.chat_id, character_id, character_name, scene_id)
            
            # Update last AI message
            if memory.chat_memory.messages and memory.chat_memory.messages[-1].type == "ai":
                memory.chat_memory.messages[-1].content = cleaned_response
            
            # Serialize and save state - СОХРАНЯЕМ СУЩЕСТВУЮЩИЕ ПОЛЯ!
            new_memory_state = {
                "messages": [
                    {"type": msg.type, "content": msg.content}
                    for msg in memory.chat_memory.messages
                ]
            }
            
            # Ключ памяти включает scene_id для раздельного хранения архетипов  
            memory_key = f"{character_id}_{scene_id}" if scene_id else character_id
            
            # ВАЖНО: Сохраняем существующие поля (lewdness_level и др.)
            if memory_key in chat_history.memory_states:
                existing_state = chat_history.memory_states[memory_key]
                # Обновляем только messages, сохранив остальное
                new_memory_state.update(existing_state)
                new_memory_state["messages"] = new_memory_state["messages"]  # Обновляем messages
            
            chat_history.memory_states[memory_key] = new_memory_state
            
            logger.info(f"Updated memory after image prompt for chat {chat_history.chat_id}, character {character_id}")
            
            await self.schedule_save(chat_history.chat_id, chat_history)
            
        except Exception as e:
            logger.error(f"Error updating memory after image: {e}")

    def clear_old_caches(self, chat_id: Optional[int] = None):
        """Clear cache for specific chat or all old/inactive."""
        self.memory_cache.clear(chat_id)
        logger.debug(f"Cache cleared for chat {chat_id or 'all'}, remaining size: {len(self.memory_cache.cache)}/{self.memory_cache.max_size}")
