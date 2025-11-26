"""
剑之心 (SwordHeart) - 数据驱动的中式武侠 RPG 引擎

模块说明:
- loader: YAML/Markdown 数据加载器
- engine: 战斗核心引擎
- watcher: 文件热更新监听器
- main: FastAPI 应用入口
"""

__version__ = "1.0.0"
__author__ = "SwordHeart Team"

from .loader import GAME_DATA, load_all_data, DynamicObject
from .engine import combat_engine, simulate_round, preview_combat
from .watcher import file_watcher, async_watcher

__all__ = [
    "GAME_DATA",
    "load_all_data", 
    "DynamicObject",
    "combat_engine",
    "simulate_round",
    "preview_combat",
    "file_watcher",
    "async_watcher"
]