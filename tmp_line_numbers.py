from pathlib import Path
for i,line in enumerate(Path('characters/loki/config.json').read_text(encoding='utf-8').splitlines(),1):
    print(f"{i}: {line}")
