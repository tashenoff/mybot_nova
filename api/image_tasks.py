"""
Background image generation tasks for web frontend
"""
import logging
import asyncio
from typing import Dict, Optional
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ImageTask:
    """Класс для хранения информации о задаче генерации"""
    
    def __init__(self, task_id: str, user_id: int, character_id: str, scene_id: Optional[str], prompt: str):
        self.task_id = task_id
        self.user_id = user_id
        self.character_id = character_id
        self.scene_id = scene_id
        self.prompt = prompt
        self.status = TaskStatus.PENDING
        self.progress = 0
        self.image_url: Optional[str] = None
        self.error: Optional[str] = None
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
    
    def to_dict(self):
        return {
            "task_id": self.task_id,
            "status": self.status,
            "progress": self.progress,
            "image_url": self.image_url,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


class ImageTaskManager:
    """Менеджер задач генерации изображений"""
    
    def __init__(self):
        self.tasks: Dict[str, ImageTask] = {}
        logger.info("ImageTaskManager инициализирован")
    
    def create_task(self, task_id: str, user_id: int, character_id: str, 
                    scene_id: Optional[str], prompt: str) -> ImageTask:
        """Создать новую задачу"""
        task = ImageTask(task_id, user_id, character_id, scene_id, prompt)
        self.tasks[task_id] = task
        logger.info(f"[TASK] Создана задача {task_id} для пользователя {user_id}")
        return task
    
    def get_task(self, task_id: str) -> Optional[ImageTask]:
        """Получить задачу по ID"""
        return self.tasks.get(task_id)
    
    def update_progress(self, task_id: str, progress: int):
        """Обновить прогресс задачи"""
        task = self.tasks.get(task_id)
        if task:
            task.progress = progress
            task.updated_at = datetime.now()
    
    def update_prompt(self, task_id: str, prompt: str):
        """Обновить промпт задачи (для случая auto -> реальный промпт)"""
        task = self.tasks.get(task_id)
        if task:
            task.prompt = prompt
            task.updated_at = datetime.now()
            logger.info(f"[TASK] Промпт задачи {task_id} обновлен")
    
    def complete_task(self, task_id: str, image_url: str):
        """Завершить задачу успешно"""
        task = self.tasks.get(task_id)
        if task:
            task.status = TaskStatus.COMPLETED
            task.progress = 100
            task.image_url = image_url
            task.updated_at = datetime.now()
            logger.info(f"[TASK] Задача {task_id} завершена успешно")
    
    def fail_task(self, task_id: str, error: str):
        """Завершить задачу с ошибкой"""
        task = self.tasks.get(task_id)
        if task:
            task.status = TaskStatus.FAILED
            task.error = error
            task.updated_at = datetime.now()
            logger.error(f"[TASK] Задача {task_id} завершена с ошибкой: {error}")
    
    def cleanup_old_tasks(self, max_age_seconds: int = 3600):
        """Очистить старые задачи (старше 1 часа по умолчанию)"""
        now = datetime.now()
        to_remove = []
        
        for task_id, task in self.tasks.items():
            age = (now - task.created_at).total_seconds()
            if age > max_age_seconds:
                to_remove.append(task_id)
        
        for task_id in to_remove:
            del self.tasks[task_id]
            logger.info(f"[TASK] Удалена старая задача {task_id}")


# Глобальный менеджер задач
task_manager = ImageTaskManager()
