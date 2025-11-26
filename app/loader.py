"""
剑之心 (SwordHeart) - 数据加载器 v2.0
负责从 /data 目录加载 YAML/Markdown 文件到内存
支持动态属性扩展，兼容新版数据结构（血/气/变）
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

# ============================================================
# 配置参数
# ============================================================
DATA_DIR = Path(__file__).parent.parent / "data"
LOG_LEVEL = logging.INFO

# ============================================================
# 日志配置
# ============================================================
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("SwordHeart.Loader")


# ============================================================
# 动态对象类
# ============================================================
class DynamicObject:
    """
    动态对象类，支持从字典创建对象并允许任意属性访问
    """
    
    def __init__(self, data: Dict[str, Any] = None, **kwargs):
        if data:
            for key, value in data.items():
                if isinstance(value, dict):
                    setattr(self, key, DynamicObject(value))
                elif isinstance(value, list):
                    setattr(self, key, [
                        DynamicObject(item) if isinstance(item, dict) else item 
                        for item in value
                    ])
                else:
                    setattr(self, key, value)
        for key, value in kwargs.items():
            setattr(self, key, value)
    
    def __getattr__(self, name: str) -> Any:
        return None
    
    def __repr__(self) -> str:
        attrs = {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
        return f"DynamicObject({attrs})"
    
    def to_dict(self) -> Dict[str, Any]:
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, DynamicObject):
                result[key] = value.to_dict()
            elif isinstance(value, list):
                result[key] = [
                    item.to_dict() if isinstance(item, DynamicObject) else item
                    for item in value
                ]
            else:
                result[key] = value
        return result
    
    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


# ============================================================
# 游戏数据存储类
# ============================================================
@dataclass
class GameData:
    characters: Dict[str, DynamicObject] = field(default_factory=dict)
    skills: Dict[str, DynamicObject] = field(default_factory=dict)
    formulas: DynamicObject = field(default_factory=DynamicObject)
    stories: Dict[str, str] = field(default_factory=dict)
    last_loaded: datetime = field(default_factory=datetime.now)
    load_errors: List[Dict[str, str]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "characters": {k: v.to_dict() for k, v in self.characters.items()},
            "skills": {k: v.to_dict() for k, v in self.skills.items()},
            "formulas": self.formulas.to_dict() if self.formulas else {},
            "stories": self.stories,
            "last_loaded": self.last_loaded.isoformat(),
            "load_errors": self.load_errors
        }


# ============================================================
# 全局游戏数据实例
# ============================================================
GAME_DATA = GameData()


# ============================================================
# 加载函数
# ============================================================
def load_yaml_file(file_path: Path) -> Optional[Any]:
    """安全加载单个 YAML 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
            logger.debug(f"成功加载: {file_path}")
            return data
    except yaml.YAMLError as e:
        error_msg = f"YAML 解析错误 [{file_path}]: {e}"
        logger.error(error_msg)
        GAME_DATA.load_errors.append({
            "file": str(file_path),
            "error": str(e),
            "type": "yaml_parse_error"
        })
        return None
    except Exception as e:
        error_msg = f"文件读取错误 [{file_path}]: {e}"
        logger.error(error_msg)
        GAME_DATA.load_errors.append({
            "file": str(file_path),
            "error": str(e),
            "type": "file_read_error"
        })
        return None


def load_markdown_file(file_path: Path) -> Optional[str]:
    """加载 Markdown 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            logger.debug(f"成功加载剧情: {file_path}")
            return content
    except Exception as e:
        error_msg = f"剧情文件读取错误 [{file_path}]: {e}"
        logger.error(error_msg)
        GAME_DATA.load_errors.append({
            "file": str(file_path),
            "error": str(e),
            "type": "markdown_read_error"
        })
        return None


def _migrate_character_data(data: Dict) -> Dict:
    """
    迁移旧版角色数据到新版格式
    兼容 combat_state -> resources
    """
    if 'resources' not in data and 'combat_state' in data:
        cs = data['combat_state']
        attrs = data.get('attributes', {})
        data['resources'] = {
            'xue': cs.get('current_hp', attrs.get('ti', 50) * 2),
            'xue_max': cs.get('max_hp', attrs.get('ti', 50) * 2),
            'qi': cs.get('current_qi', attrs.get('ti', 50) * 2),
            'qi_max': cs.get('max_qi', attrs.get('ti', 50) * 2),
            'bian_max': attrs.get('bian_pool', 10)
        }
    
    # 确保 resources 存在
    if 'resources' not in data:
        attrs = data.get('attributes', {})
        data['resources'] = {
            'xue': attrs.get('ti', 50) * 2,
            'xue_max': attrs.get('ti', 50) * 2,
            'qi': attrs.get('ti', 50) * 2 + attrs.get('xin', 0),
            'qi_max': attrs.get('ti', 50) * 2 + attrs.get('xin', 0),
            'bian_max': attrs.get('bian_pool', 10)
        }
    
    # 确保 knowledge_tags 存在
    if 'knowledge_tags' not in data:
        data['knowledge_tags'] = []
    
    return data


def _migrate_skill_data(data: Dict) -> Dict:
    """
    迁移旧版招式数据到新版格式
    兼容 cost_formula -> cost_bian
    """
    # cost_formula -> cost_bian
    if 'cost_formula' in data and 'cost_bian' not in data:
        data['cost_bian'] = data['cost_formula']
    
    # 确保 cost_qi 存在
    if 'cost_qi' not in data:
        data['cost_qi'] = "0"
    
    # 确保 stealth 存在
    if 'stealth' not in data:
        data['stealth'] = 0.0
    
    # 迁移 effects 的 timing
    if 'effects' in data:
        for effect in data['effects']:
            if isinstance(effect, dict) and 'timing' not in effect:
                effect['timing'] = 'instant'
    
    return data


def load_characters(characters_dir: Path) -> Dict[str, DynamicObject]:
    """加载所有角色定义"""
    characters = {}
    
    if not characters_dir.exists():
        logger.warning(f"角色目录不存在: {characters_dir}")
        return characters
    
    for file_path in characters_dir.glob("*.yaml"):
        data = load_yaml_file(file_path)
        if data and isinstance(data, dict):
            # 迁移数据格式
            data = _migrate_character_data(data)
            
            char_id = data.get('id', file_path.stem)
            characters[char_id] = DynamicObject(data)
            logger.info(f"加载角色: {data.get('name', char_id)} ({char_id})")
    
    return characters


def load_skills(skills_dir: Path) -> Dict[str, DynamicObject]:
    """加载所有招式定义"""
    skills = {}
    
    if not skills_dir.exists():
        logger.warning(f"招式目录不存在: {skills_dir}")
        return skills
    
    for file_path in skills_dir.glob("*.yaml"):
        data = load_yaml_file(file_path)
        if data:
            # 支持单个招式或招式列表
            if isinstance(data, list):
                for skill_data in data:
                    if isinstance(skill_data, dict):
                        skill_data = _migrate_skill_data(skill_data)
                        skill_id = skill_data.get('id', f"skill_{len(skills)}")
                        skills[skill_id] = DynamicObject(skill_data)
                        logger.info(f"加载招式: {skill_data.get('name', skill_id)}")
            elif isinstance(data, dict):
                data = _migrate_skill_data(data)
                skill_id = data.get('id', file_path.stem)
                skills[skill_id] = DynamicObject(data)
                logger.info(f"加载招式: {data.get('name', skill_id)}")
    
    return skills


def load_formulas(config_dir: Path) -> DynamicObject:
    """加载全局公式配置"""
    formulas_file = config_dir / "formulas.yaml"
    
    if not formulas_file.exists():
        logger.warning(f"公式配置文件不存在: {formulas_file}")
        return DynamicObject()
    
    data = load_yaml_file(formulas_file)
    if data and isinstance(data, dict):
        logger.info(f"加载公式配置: {len(data)} 条")
        return DynamicObject(data)
    
    return DynamicObject()


def load_stories(story_dir: Path) -> Dict[str, str]:
    """加载所有剧情脚本"""
    stories = {}
    
    if not story_dir.exists():
        logger.warning(f"剧情目录不存在: {story_dir}")
        return stories
    
    for file_path in story_dir.glob("*.md"):
        content = load_markdown_file(file_path)
        if content:
            story_id = file_path.stem
            stories[story_id] = content
            logger.info(f"加载剧情: {story_id}")
    
    return stories


def load_all_data(data_dir: Path = None) -> GameData:
    """加载所有游戏数据"""
    global GAME_DATA
    
    if data_dir is None:
        data_dir = DATA_DIR
    
    logger.info(f"开始加载游戏数据: {data_dir}")
    
    GAME_DATA.load_errors = []
    
    GAME_DATA.characters = load_characters(data_dir / "characters")
    GAME_DATA.skills = load_skills(data_dir / "skills")
    GAME_DATA.formulas = load_formulas(data_dir / "config")
    GAME_DATA.stories = load_stories(data_dir / "story")
    GAME_DATA.last_loaded = datetime.now()
    
    logger.info(f"数据加载完成:")
    logger.info(f"  - 角色: {len(GAME_DATA.characters)}")
    logger.info(f"  - 招式: {len(GAME_DATA.skills)}")
    logger.info(f"  - 剧情: {len(GAME_DATA.stories)}")
    logger.info(f"  - 错误: {len(GAME_DATA.load_errors)}")
    
    return GAME_DATA


def reload_single_file(file_path: Path) -> bool:
    """重新加载单个文件（用于热更新）"""
    global GAME_DATA
    
    try:
        relative_path = file_path.relative_to(DATA_DIR)
    except ValueError:
        return False
        
    parts = relative_path.parts
    
    logger.info(f"热更新文件: {file_path}")
    
    try:
        if parts[0] == "characters" and file_path.suffix == ".yaml":
            data = load_yaml_file(file_path)
            if data:
                data = _migrate_character_data(data)
                char_id = data.get('id', file_path.stem)
                GAME_DATA.characters[char_id] = DynamicObject(data)
                return True
                
        elif parts[0] == "skills" and file_path.suffix == ".yaml":
            data = load_yaml_file(file_path)
            if data:
                if isinstance(data, list):
                    for skill_data in data:
                        skill_data = _migrate_skill_data(skill_data)
                        skill_id = skill_data.get('id')
                        if skill_id:
                            GAME_DATA.skills[skill_id] = DynamicObject(skill_data)
                else:
                    data = _migrate_skill_data(data)
                    skill_id = data.get('id', file_path.stem)
                    GAME_DATA.skills[skill_id] = DynamicObject(data)
                return True
                
        elif parts[0] == "config" and file_path.name == "formulas.yaml":
            data = load_yaml_file(file_path)
            if data:
                GAME_DATA.formulas = DynamicObject(data)
                return True
                
        elif parts[0] == "story" and file_path.suffix == ".md":
            content = load_markdown_file(file_path)
            if content:
                story_id = file_path.stem
                GAME_DATA.stories[story_id] = content
                return True
                
    except Exception as e:
        logger.error(f"热更新失败 [{file_path}]: {e}")
        return False
    
    return False


def get_character(char_id: str) -> Optional[DynamicObject]:
    """获取角色对象"""
    return GAME_DATA.characters.get(char_id)


def get_skill(skill_id: str) -> Optional[DynamicObject]:
    """获取招式对象"""
    return GAME_DATA.skills.get(skill_id)


def get_formula(formula_name: str) -> Optional[Any]:
    """获取公式"""
    return getattr(GAME_DATA.formulas, formula_name, None)


# ============================================================
# 主函数
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("剑之心 (SwordHeart) - 数据加载器测试")
    print("=" * 60)
    
    data = load_all_data()
    
    print("\n已加载的角色:")
    for char_id, char in data.characters.items():
        res = char.resources
        print(f"  - {char.name} (血:{res.xue_max}, 气:{res.qi_max}, 变:{res.bian_max})")
    
    print("\n已加载的招式:")
    for skill_id, skill in data.skills.items():
        print(f"  - {skill.name} ({skill.type}) [变:{skill.cost_bian}, 气:{skill.cost_qi}]")