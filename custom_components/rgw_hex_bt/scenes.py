"""
Scenes (эффекты) для MeRGBW устройств.
Основано на анализе RESULT3.MD из Android приложения.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List


@dataclass
class SceneData:
    """Данные сцены для устройства"""
    name: str           # Название для Home Assistant
    index: int          # Индекс сцены для устройства (16-бит)
    speed: int          # Скорость анимации (0-100)
    description: str    # Описание эффекта


class SceneManager:
    """Менеджер сцен для MeRGBW устройств"""
    
    # Classic сцены (группа 0 из Android приложения)
    CLASSIC_SCENES = [
        SceneData("Symphony", 2, 50, "Симфония цветов"),
        SceneData("Energy", 3, 50, "Энергичная анимация"),
        SceneData("Jump", 4, 50, "Прыгающие огни"),
        SceneData("Vitality", 7, 35, "Жизненная сила"),
        SceneData("Accumulation", 16, 50, "Накопление света"),
        SceneData("Chase", 23, 20, "Погоня огней"),
        SceneData("Space Time", 45, 15, "Пространство-время"),
        SceneData("Ephemeral", 35, 50, "Эфемерное свечение"),
        SceneData("Flow", 55, 30, "Плавное течение"),
        SceneData("Forest", 13, 80, "Лесные огни"),
        SceneData("Neon Lights", 48, 50, "Неоновые огни"),
        SceneData("Green Jade", 71, 50, "Зеленый нефрит"),
        SceneData("Running", 91, 50, "Бегущие огни"),
        SceneData("Pink Light", 109, 30, "Розовый свет"),
        SceneData("Alarm", 113, 15, "Тревожные огни"),
        SceneData("Aurora", 59, 100, "Северное сияние"),
        SceneData("Rainbow", 26, 100, "Радуга"),
        SceneData("Melody", 32, 0, "Мелодия света"),
    ]
    
    # Festival сцены (группа 1 из Android приложения) 
    FESTIVAL_SCENES = [
        SceneData("Christmas", 8, 35, "Рождественские огни"),
        SceneData("Halloween", 11, 80, "Хэллоуинская атмосфера"),
        SceneData("Valentine", 102, 100, "День влюбленных"),
        SceneData("New Year", 5, 35, "Новогоднее настроение"),
        SceneData("Candlelight", 116, 100, "Свечи"),
        SceneData("Birthday", 3, 100, "День рождения"),
        SceneData("Ghost", 111, 29, "Привидения"),
        SceneData("Party", 6, 35, "Вечеринка"),
        SceneData("Carnival", 8, 20, "Карнавал"),
        SceneData("Disco", 4, 15, "Диско"),
        SceneData("Sweet", 102, 100, "Сладкое настроение"),
        SceneData("Romantic", 12, 80, "Романтика"),
        SceneData("Dating", 11, 50, "Свидание"),
        SceneData("Ball", 29, 0, "Бал"),
        SceneData("Game", 26, 50, "Игровое настроение"),
    ]
    
    def __init__(self):
        # Создаем общий индекс всех сцен по имени
        self._scenes_by_name: Dict[str, SceneData] = {}
        
        # Заполняем индекс
        for scene in self.CLASSIC_SCENES + self.FESTIVAL_SCENES:
            self._scenes_by_name[scene.name] = scene
    
    def get_all_scene_names(self) -> List[str]:
        """Возвращает список всех доступных названий сцен"""
        return list(self._scenes_by_name.keys())
    
    def get_scene_by_name(self, name: str) -> SceneData | None:
        """Получить данные сцены по названию"""
        return self._scenes_by_name.get(name)
    
    def get_classic_scenes(self) -> List[SceneData]:
        """Получить все классические сцены"""
        return self.CLASSIC_SCENES.copy()
    
    def get_festival_scenes(self) -> List[SceneData]:
        """Получить все праздничные сцены"""
        return self.FESTIVAL_SCENES.copy()
    
    def is_valid_scene(self, name: str) -> bool:
        """Проверить, существует ли сцена с таким названием"""
        return name in self._scenes_by_name


# Глобальный экземпляр менеджера сцен
scene_manager = SceneManager()