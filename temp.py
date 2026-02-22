from utils import load_characters
chars = load_characters()
print([c['id'] for c in chars])
