"""
Простой модуль для умного сопоставления поз и сцен через метаданные.
Читает compatible_objects из поз и scene_objects из сцен для подбора подходящих поз.
"""

import json
import random
import logging
from typing import Dict, List, Set, Optional

logger = logging.getLogger(__name__)

class PoseSceneMatcher:
    """Система сопоставления поз и сцен через метаданные объектов"""
    
    def __init__(self, poses_file: str = None, scenes_file: str = None):
        self.poses_data = {}
        self.scenes_data = []
        
        # Загружаем данные из файлов если указаны
        if poses_file:
            self.load_poses(poses_file)
        if scenes_file:
            self.load_scenes(scenes_file)
    
    def load_poses(self, poses_file: str):
        """Загружает данные поз из JSON файла"""
        try:
            with open(poses_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.poses_data = data.get('global_poses', {})
            logger.info(f"✅ Загружено {len(self.poses_data)} поз из {poses_file}")
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки поз из {poses_file}: {e}")
            self.poses_data = {}
    
    def load_scenes(self, scenes_file: str):
        """Загружает данные сцен из JSON файла"""
        try:
            with open(scenes_file, 'r', encoding='utf-8') as f:
                self.scenes_data = json.load(f)
            logger.info(f"✅ Загружено {len(self.scenes_data)} сцен из {scenes_file}")
        except Exception as e:
            logger.error(f"❌ Ошибка загрузки сцен из {scenes_file}: {e}")
            self.scenes_data = []
    
    def get_scene_objects(self, scene_id: str) -> Set[str]:
        """Получает список объектов для сцены из object_prompts"""
        for scene in self.scenes_data:
            if scene.get('id') == scene_id:
                object_prompts = scene.get('object_prompts', {})
                return set(object_prompts.keys())  # Ключи - это объекты
        
        logger.warning(f"⚠️ Не найдены объекты для сцены '{scene_id}'")
        return set()
    
    def get_scene_object_prompt(self, scene_id: str, object_name: str) -> str:
        """Получает английский перевод объекта для промпта"""
        for scene in self.scenes_data:
            if scene.get('id') == scene_id:
                object_prompts = scene.get('object_prompts', {})
                return object_prompts.get(object_name, f"on {object_name}")
        
        return f"on {object_name}"  # Fallback
    
    def get_pose_compatible_objects(self, pose_name: str) -> Set[str]:
        """Получает список совместимых объектов для позы"""
        pose_data = self.poses_data.get(pose_name, {})
        return set(pose_data.get('compatible_objects', []))
    
    def find_compatible_poses(self, scene_id: str, available_poses: List[str] = None) -> List[str]:
        """
        Находит позы, совместимые с объектами сцены
        
        Args:
            scene_id: ID сцены
            available_poses: Список доступных поз (если None, используются все позы)
            
        Returns:
            Список совместимых поз
        """
        if available_poses is None:
            available_poses = list(self.poses_data.keys())
        
        scene_objects = self.get_scene_objects(scene_id)
        if not scene_objects:
            logger.info(f"🔄 Нет метаданных для сцены '{scene_id}', возвращаем все доступные позы")
            return available_poses
        
        compatible_poses = []
        
        for pose_name in available_poses:
            pose_objects = self.get_pose_compatible_objects(pose_name)
            
            # Если у позы нет метаданных, считаем её универсальной
            if not pose_objects:
                compatible_poses.append(pose_name)
                logger.debug(f"➕ Поза '{pose_name}' универсальная (нет метаданных)")
                continue
            
            # Проверяем пересечение объектов
            intersection = scene_objects.intersection(pose_objects)
            if intersection:
                compatible_poses.append(pose_name)
                logger.debug(f"✅ Поза '{pose_name}' совместима через объекты: {list(intersection)}")
        
        logger.info(f"🎯 Найдено {len(compatible_poses)} совместимых поз для сцены '{scene_id}': {compatible_poses}")
        return compatible_poses
    
    def select_best_pose(self, scene_id: str, available_poses: List[str] = None) -> str:
        """
        Выбирает лучшую позу для сцены
        
        Args:
            scene_id: ID сцены
            available_poses: Список доступных поз
            
        Returns:
            Название выбранной позы
        """
        if available_poses is None:
            available_poses = list(self.poses_data.keys())
        
        if not available_poses:
            logger.error("❌ Нет доступных поз")
            return "sitting"  # Fallback
        
        compatible_poses = self.find_compatible_poses(scene_id, available_poses)
        
        if not compatible_poses:
            # Если нет совместимых поз, выбираем случайную из доступных
            selected = random.choice(available_poses)
            logger.warning(f"🔄 Нет совместимых поз для '{scene_id}', выбрана случайная: '{selected}'")
            return selected
        
        # Выбираем случайную совместимую позу
        selected = random.choice(compatible_poses)
        logger.info(f"🎯 Выбрана поза '{selected}' для сцены '{scene_id}'")
        return selected
    
    def get_pose_suggestions(self, scene_id: str, count: int = 3) -> List[str]:
        """Возвращает несколько вариантов поз для выбора"""
        compatible_poses = self.find_compatible_poses(scene_id)
        
        if len(compatible_poses) <= count:
            return compatible_poses
        
        # Возвращаем случайную выборку
        return random.sample(compatible_poses, count)

def test_matcher():
    """Простой тест системы сопоставления"""
    matcher = PoseSceneMatcher('mybot/pose.json', 'mybot/scenes.json')
    
    # Тест для сцены учителя
    teacher_scene = "private_lesson"
    compatible = matcher.find_compatible_poses(teacher_scene)
    best_pose = matcher.select_best_pose(teacher_scene)
    
    print(f"\n🧪 ТЕСТ ДЛЯ СЦЕНЫ '{teacher_scene}':")
    print(f"   Объекты сцены: {list(matcher.get_scene_objects(teacher_scene))}")
    print(f"   Совместимые позы: {compatible}")
    print(f"   Выбранная поза: {best_pose}")
    
    # Тест для сцены якудзы
    yakuza_scene = "club_conf"
    compatible = matcher.find_compatible_poses(yakuza_scene)
    best_pose = matcher.select_best_pose(yakuza_scene)
    
    print(f"\n🧪 ТЕСТ ДЛЯ СЦЕНЫ '{yakuza_scene}':")
    print(f"   Объекты сцены: {list(matcher.get_scene_objects(yakuza_scene))}")
    print(f"   Совместимые позы: {compatible}")
    print(f"   Выбранная поза: {best_pose}")

# Глобальный экземпляр для использования в других модулях
pose_scene_matcher = PoseSceneMatcher()

if __name__ == "__main__":
    # Запуск теста при выполнении модуля напрямую
    test_matcher()
