import asyncio
import json
import argparse
import os
import sqlite3  # For sync DB if needed, but we'll use async
from typing import Dict, List, Optional
from datetime import datetime
from models import ChatHistory
from database import get_chat_history, save_chat_history  # Async functions

# JSON encoder для обработки datetime объектов
def json_serial(obj):
    """JSON serializer for objects not serializable by default json code"""
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")

# Load all characters dynamically
def load_characters():
    characters = []
    char_dir = 'characters'
    if os.path.exists(char_dir):
        # Load from root .json files
        for file in os.listdir(char_dir):
            if file.endswith('.json'):
                with open(os.path.join(char_dir, file), 'r', encoding='utf-8') as f:
                    char_data = json.load(f)
                    characters.append(char_data)
        
        # Load from subdirectories with character.json
        for item in os.listdir(char_dir):
            item_path = os.path.join(char_dir, item)
            if os.path.isdir(item_path):
                char_file = os.path.join(item_path, 'character.json')
                if os.path.exists(char_file):
                    with open(char_file, 'r', encoding='utf-8') as f:
                        char_data = json.load(f)
                        characters.append(char_data)
    else:
        print(f"Warning: Directory {char_dir} not found. Using empty list.")
    return characters

async def get_memory_for_chat(chat_id: int, character_id: str, characters: List[Dict]) -> Optional[Dict]:
    """Get memory for specific chat_id and character_id."""
    chat_history = await get_chat_history(chat_id, characters)
    if not chat_history:
        return None
    
    # Static memory
    static_memory = {}
    char_data = next((c for c in characters if c.get('id') == character_id), None)
    if char_data:
        static_memory = dict(char_data)
    
    # Dynamic memory for this character
    dynamic = chat_history.memory_states.get(character_id, {'messages': []})
    dynamic.update({
        'trust_level': chat_history.trust_level,
        'lewdness_level': chat_history.lewdness_level,
        'character_dynamic_history': chat_history.character_dynamic_history,
        'history_generation_status': chat_history.history_generation_status,
        'user_name': chat_history.user_name,
        'riddle_index': getattr(chat_history, 'riddle_index', 0),
        'active_game_mode_id': chat_history.active_game_mode_id,
        'messages': [msg.__dict__ for msg in chat_history.messages] if hasattr(chat_history, 'messages') and chat_history.messages else [],  # Short-term
        'all_chat_messages': [msg.__dict__ for msg in getattr(chat_history, 'messages', [])]  # Full chat messages
    })
    
    # If active_character matches, add overrides
    if chat_history.active_character and chat_history.active_character.get('id') == character_id:
        static_memory['current_session_state'] = {'active_character_overrides': dict(chat_history.active_character)}
    
    full_memory = {
        'chat_id': chat_id,
        'character_id': character_id,
        'static': static_memory,
        'dynamic': dynamic
    }
    return full_memory

async def aggregate_all_chats(character_id: str, characters: List[Dict]) -> Dict:
    """Aggregate memory across all chats for the character."""
    # Get all chat_ids from DB
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT chat_id FROM chat_histories')
    all_chat_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    all_memories = []
    for chat_id in all_chat_ids:
        memory = await get_memory_for_chat(chat_id, character_id, characters)
        if memory:
            all_memories.append(memory)
    
    return {
        'character_id': character_id,
        'aggregated_over_all_chats': len(all_chat_ids),
        'memories_per_chat': all_memories
    }

async def main(args):
    characters = load_characters()
    if not characters:
        print("No characters loaded. Exiting.")
        return
    
    character_id = args.character
    char_data = next((c for c in characters if c.get('id') == character_id), None)
    if not char_data:
        print(f"Character '{character_id}' not found in characters/*.json")
        return
    
    if args.all_chats:
        full_data = await aggregate_all_chats(character_id, characters)
        output_file = f'{character_id}_all_chats_memory.json'
    elif args.chat_id:
        full_data = await get_memory_for_chat(args.chat_id, character_id, characters)
        if not full_data:
            print(f"No data for chat_id {args.chat_id} and character '{character_id}'")
            return
        output_file = f'{character_id}_memory_chat_{args.chat_id}.json'
    else:
        print("Error: Provide --chat_id or --all-chats")
        return
    
    # Output
    print(json.dumps(full_data, ensure_ascii=False, indent=2, default=json_serial))
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(full_data, f, ensure_ascii=False, indent=2, default=json_serial)
    print(f"\nFull memory saved to {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="View character memory in JSON from DB.")
    parser.add_argument("--character", required=True, help="Character ID (e.g., sidorovich)")
    parser.add_argument("--chat_id", type=int, help="Specific chat_id (user session)")
    parser.add_argument("--all-chats", action="store_true", help="Aggregate over all chats (may be slow/large)")
    args = parser.parse_args()
    
    # Run async
    asyncio.run(main(args))
