from huggingface_hub import HfApi, create_repo
import os

# Параметры
repo_id = "alessses2/outlined_vibrant_anime_style_flux"
model_file = "mybot/models/aidmaNSFWunlock-FLUX-PonyStyle-v0.1.safetensors"

# Инициализация API
api = HfApi()

print("Начинаю загрузку модели на Hugging Face...")
print(f"Репозиторий: {repo_id}")
print(f"Файл: {model_file}")

# Создание репозитория (если не существует)
try:
    create_repo(repo_id=repo_id, repo_type="model", exist_ok=True)
    print(f"✓ Репозиторий {repo_id} готов")
except Exception as e:
    print(f"Репозиторий уже существует или создан: {e}")

# Загрузка файла
try:
    api.upload_file(
        path_or_fileobj=model_file,
        path_in_repo="aidmaNSFWunlock-FLUX-PonyStyle-v0.1.safetensors",
        repo_id=repo_id,
        repo_type="model"
    )
    print(f"✓ Файл успешно загружен!")
    print(f"Ссылка на модель: https://huggingface.co/{repo_id}")
except Exception as e:
    print(f"✗ Ошибка при загрузке: {e}")
