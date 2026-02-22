import networkx as nx
import json
import os
from collections import defaultdict
from data_loader import load_worlds, load_characters

class CharacterNetwork:
    def __init__(self):
        self.graph = nx.Graph()  # Простой ненаправленный граф
        self.load_worlds()  # Сначала миры
        self.load_characters()

    def load_worlds(self):
        """Загружает миры из worlds.json как узлы."""
        worlds_file = "worlds.json"
        if os.path.exists(worlds_file):
            with open(worlds_file, "r", encoding="utf-8") as f:
                worlds = json.load(f)
                for world_data in worlds:
                    world_id = world_data.get("id", "").lower()
                    node_data = {
                        "name": world_data.get("name", world_id),
                        "description": world_data.get("description", ""),
                        "roles": world_data.get("roles", {}),
                        "default_role": world_data.get("default_role", ""),
                        "legends": world_data.get("legends", []),
                        "rumors": world_data.get("rumors", []),
                        "events": world_data.get("events", []),
                        "type": "world"
                    }
                    self.graph.add_node(world_id, **node_data)
            print(f"Загружено {len(worlds)} миров как узлы.")
        else:
            print("worlds.json не найден.")

    def load_characters(self):
        """Загружает всех персонажей из characters/."""
        characters_dir = "characters"
        all_chars = []
        if os.path.exists(characters_dir):
            # Ищем подпапки персонажей
            for item in os.listdir(characters_dir):
                item_path = os.path.join(characters_dir, item)
                if os.path.isdir(item_path):
                    # Ищем character.json ИЛИ config.json в подпапке (новая структура)
                    char_file = os.path.join(item_path, "character.json")
                    if not os.path.exists(char_file):
                        char_file = os.path.join(item_path, "config.json")
                    
                    if os.path.exists(char_file):
                        char_name = item  # Имя папки = ID персонажа
                        filepath = char_file
                        with open(filepath, "r", encoding="utf-8") as f:
                            char_data = json.load(f)
                            if char_data.get('enabled', True):
                                # Добавляем узел с базовыми атрибутами
                                node_data = {
                                    "name": char_data.get("name", char_name),
                                    "description": char_data.get("description", ""),
                                    "persona": char_data.get("prompt_parts", {}).get("persona", ""),
                                    "traits": char_data.get("prompt_parts", {}).get("traits", ""),
                                    "interests": char_data.get("prompt_parts", {}).get("interests", ""),
                                    "type": "character",
                                    "world_id": char_data.get("world_id", "unknown")
                                }
                                self.graph.add_node(char_name, **node_data)
                                
                                # Динамически добавляем связи из "relationships"
                                relationships = char_data.get("relationships", [])
                                for rel in relationships:
                                    if isinstance(rel, str):
                                        target = rel.lower()
                                        if target in self.graph.nodes:
                                            self.graph.add_edge(char_name, target, relation="knows")
                                    elif isinstance(rel, dict):
                                        target = rel.get("character", "").lower()
                                        if target in self.graph.nodes:
                                            rel_type = rel.get("type", "knows")
                                            description = rel.get("description", "")
                                            edge_data = {"relation": rel_type}
                                            if description:
                                                edge_data["description"] = description
                                            self.graph.add_edge(char_name, target, **edge_data)
                                
                                # Автоматическая связь с миром по world_id
                                world_id = char_data.get("world_id", "").lower()
                                if world_id and world_id in self.graph:
                                    world_name = self.graph.nodes[world_id].get("name", world_id)
                                    world_desc = self.graph.nodes[world_id].get("description", "")
                                    legends = self.graph.nodes[world_id].get("legends", [])
                                    rumors = self.graph.nodes[world_id].get("rumors", [])
                                    events = self.graph.nodes[world_id].get("events", [])
                                    legends_str = "; ".join(legends) if legends else ""
                                    rumors_str = "; ".join(rumors) if rumors else ""
                                    events_str = "; ".join(events) if events else ""
                                    edge_desc = f"Живёт в {world_name}: {world_desc}"
                                    if legends_str:
                                        edge_desc += f". Легенды: {legends_str}"
                                    if rumors_str:
                                        edge_desc += f". Слухи: {rumors_str}"
                                    if events_str:
                                        edge_desc += f". События: {events_str}"
                                    self.graph.add_edge(char_name, world_id, relation="located_in", description=edge_desc)
                                
                                all_chars.append(char_name)
        
        # Создаем автоматические связи между персонажами одного мира
        world_characters = defaultdict(list)
        for char_name in all_chars:
            if char_name in self.graph.nodes:
                world_id = self.graph.nodes[char_name].get('world_id', 'unknown')
                world_characters[world_id].append(char_name)
        
        # Связываем всех персонажей внутри каждого мира
        for world_id, characters in world_characters.items():
            if len(characters) > 1:  # Если в мире больше одного персонажа
                for i, char1 in enumerate(characters):
                    for char2 in characters[i+1:]:
                        # Проверяем, нет ли уже связи между персонажами
                        if not self.graph.has_edge(char1, char2):
                            world_name = "неизвестный мир"
                            if world_id in self.graph.nodes:
                                world_name = self.graph.nodes[world_id].get('name', world_id)
                            self.graph.add_edge(char1, char2, 
                                               relation="живут_в_одном_мире", 
                                               description=f"Оба персонажа обитают в мире: {world_name}")
        
        num_nodes = len(self.graph.nodes)
        num_edges = len(self.graph.edges)
        num_chars = len([n for n in self.graph.nodes if self.graph.nodes[n].get('type') == 'character'])
        num_worlds = len([n for n in self.graph.nodes if self.graph.nodes[n].get('type') == 'world'])
        print(f"Граф инициализирован: {num_nodes} узлов ({num_chars} персонажей + {num_worlds} миров), {num_edges} связей (динамически из JSON + автоматические связи по мирам).")

    def reload(self):
        """Перезагружает все данные в графе."""
        self.graph.clear()
        self.load_worlds()
        self.load_characters()
        print("Граф персонажей перезагружен.")

    def get_role_instruction(self, char_name, role_id=""):
        """
        Получить инструкцию роли для персонажа из мира.
        
        Args:
            char_name: имя персонажа (например, "ayako")
            role_id: ID роли пользователя (например, "detective", "yakuza")
                    Если пустой, используется default_role из мира
        
        Returns:
            str: Инструкция для ИИ как относиться к пользователю с этой ролью
        """
        print(f"\n{'='*60}")
        print(f"🎭 [NETWORK_SERVICE] GET_ROLE_INSTRUCTION")
        print(f"{'='*60}")
        print(f"Запрошен персонаж: {char_name}")
        print(f"Переданная role_id: '{role_id}' {'(пустая)' if not role_id else ''}")
        
        if char_name not in self.graph:
            print(f"❌ Персонаж '{char_name}' не найден в графе")
            print(f"{'='*60}\n")
            return ""
        
        # Получаем world_id персонажа
        world_id = self.graph.nodes[char_name].get('world_id', '').lower()
        print(f"World ID персонажа: {world_id}")
        
        if not world_id or world_id not in self.graph:
            print(f"❌ World ID некорректный или не найден в графе")
            print(f"{'='*60}\n")
            return ""
        
        # Получаем данные мира
        world_node = self.graph.nodes[world_id]
        world_name = world_node.get('name', world_id)
        roles = world_node.get('roles', {})
        
        print(f"Мир: {world_name}")
        print(f"Доступные роли в мире: {list(roles.keys())}")
        
        if not roles:
            print(f"⚠️  В мире {world_name} нет ролей")
            print(f"{'='*60}\n")
            return ""
        
        # Если role_id не указан, используем default
        original_role_id = role_id
        if not role_id:
            role_id = world_node.get('default_role', '')
            print(f"➡️  role_id пустая, используем default_role: '{role_id}'")
        
        # Проверяем, это кастомная роль?
        if role_id and role_id.startswith('custom_role_'):
            print(f"🎨 Обнаружена КАСТОМНАЯ роль: {role_id}")
            print(f"📝 Вернем общую инструкцию для кастомной роли")
            print(f"{'='*60}\n")
            # Для кастомных ролей возвращаем базовую инструкцию
            # Подробности роли будут загружены в ai_service
            return f"Пользователь играет кастомную роль. Относись к нему согласно его описанию роли."
        
        if not role_id or role_id not in roles:
            print(f"❌ Роль '{role_id}' не найдена в мире")
            print(f"{'='*60}\n")
            return ""
        
        # Получаем инструкции для этой роли и персонажа
        role_data = roles[role_id]
        role_name = role_data.get('name', role_id)
        character_instructions = role_data.get('character_instructions', {})
        
        print(f"✅ Роль найдена: {role_name} (id: {role_id})")
        print(f"Персонажи с инструкциями: {list(character_instructions.keys())}")
        
        # Ищем инструкцию для этого персонажа
        instruction = character_instructions.get(char_name, "")
        
        if instruction:
            print(f"✅ ИНСТРУКЦИЯ НАЙДЕНА для {char_name}")
            print(f"📝 Длина инструкции: {len(instruction)} символов")
            print(f"📝 Превью: {instruction[:200]}...")
            print(f"{'='*60}\n")
        else:
            print(f"⚠️  Инструкция для персонажа '{char_name}' не найдена в роли '{role_id}'")
            print(f"{'='*60}\n")
        
        return instruction

    def get_relations(self, char_name):
        """Получить связи персонажа (включая миры)."""
        if char_name not in self.graph:
            return f"Персонаж {char_name} не найден в сети."
        
        # ИСПРАВЛЕНО: НЕ перезагружаем данные автоматически! Это сбрасывало lewdness!
        # self.reload()  # УДАЛЕНО: это вызывало проблемы с сохранением состояния чата
        
        relations = []
        for neighbor, data in self.graph[char_name].items():
            rel_type = data.get("relation", "knows")
            desc = data.get("description", "")
            neighbor_type = self.graph.nodes[neighbor].get("type", "character")
            if neighbor_type == "world":
                prefix = "Мир: "
            else:
                prefix = ""
            if desc:
                relations.append(f"{prefix}{neighbor} ({rel_type}: {desc})")
            else:
                relations.append(f"{prefix}{neighbor} ({rel_type})")
        
        if not relations:
            return f"У {char_name} нет известных связей."
        
        return f"Связи {char_name}: {', '.join(relations)}"

# Глобальный экземпляр для импорта в handlers
network = CharacterNetwork()
