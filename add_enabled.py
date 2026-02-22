import json
import os

dir_path = 'characters'
for filename in os.listdir(dir_path):
    if filename.endswith('.json'):
        filepath = os.path.join(dir_path, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if 'enabled' not in data:
            data['enabled'] = True
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
