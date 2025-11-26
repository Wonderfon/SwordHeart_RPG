"""
剑之心 (SwordHeart) v2.0 - 数据驱动的中式武侠 RPG 引擎

新特性:
- 蓄招系统：回合内多次选招，剩余变值加成
- 读招系统：A/B/C/D/E五级模糊读招
- 三资源体系：血、气、变
- 剧情系统：Markdown剧情解析

模块说明:
- loader: YAML/Markdown 数据加载器
- engine: 战斗核心引擎 v2.0
- watcher: 文件热更新监听器
- main: FastAPI 应用入口
"""

__version__ = "2.0.0"
__author__ = "SwordHeart Team"

from .loader import GAME_DATA, load_all_data, DynamicObject, get_character, get_skill, get_formula
from .engine import combat_engine, CombatantState, ReadLevel, RoundPhase
from .watcher import file_watcher, async_watcher

__all__ = [
    # Loader
    "GAME_DATA",
    "load_all_data", 
    "DynamicObject",
    "get_character",
    "get_skill",
    "get_formula",
    # Engine
    "combat_engine",
    "CombatantState",
    "ReadLevel",
    "RoundPhase",
    # Watcher
    "file_watcher",
    "async_watcher"
]