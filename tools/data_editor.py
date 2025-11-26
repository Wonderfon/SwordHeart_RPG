#!/usr/bin/env python3
"""
剑之心 (SwordHeart) - 数据批量编辑工具
用于通过Python脚本批量创建、修改、删除游戏数据

使用方法:
1. 直接运行此脚本查看示例
2. 导入此模块在其他脚本中使用
3. 修改底部的 DEMO_MODE 和示例代码进行批量操作
"""

import os
import sys
import yaml
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass, field, asdict

# ============================================================
# 配置参数 - 在此处修改
# ============================================================

# 项目根目录 (自动检测，也可手动指定)
PROJECT_ROOT = Path(__file__).parent.parent if Path(__file__).parent.name == "tools" else Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"

# 是否启用演示模式 (True=只打印不执行, False=实际执行)
DEMO_MODE = True

# 是否自动备份
AUTO_BACKUP = True
BACKUP_DIR = PROJECT_ROOT / "backups"


# ============================================================
# 数据类定义
# ============================================================
@dataclass
class CharacterData:
    """角色数据结构"""
    id: str
    name: str
    title: str = ""
    description: str = ""
    attributes: Dict[str, int] = field(default_factory=lambda: {
        "li": 30, "shen": 30, "ti": 30, "zhi": 30, "jue": 30, "xin": 30
    })
    resources: Dict[str, int] = field(default_factory=lambda: {
        "xue": 100, "xue_max": 100, "qi": 80, "qi_max": 80, "bian_max": 10
    })
    knowledge_tags: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    mastery: Dict[str, int] = field(default_factory=dict)
    equipment: Dict[str, str] = field(default_factory=dict)
    ai_behavior: Optional[Dict[str, Any]] = None
    
    def to_yaml(self) -> str:
        data = asdict(self)
        # 移除None值
        data = {k: v for k, v in data.items() if v is not None}
        return yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False)


@dataclass
class SkillEffect:
    """招式效果"""
    type: str  # damage, buff, debuff, heal, recover, charge, momentum_shift
    timing: str = "instant"  # instant, persistent, charge
    name: str = ""
    formula: str = ""
    value: Optional[int] = None
    duration: Optional[int] = None
    target: str = "enemy"  # enemy, self
    description: str = ""
    special: Optional[str] = None
    bonus: Optional[float] = None


@dataclass
class SkillData:
    """招式数据结构"""
    id: str
    name: str
    type: str  # advance, retreat, neutral
    category: str = "基础"
    description: str = ""
    cost_bian: str = "2"
    cost_qi: str = "0"
    stealth: float = 0.0
    knowledge_tag: Optional[str] = None
    lock_bian: bool = False
    effects: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_effect(self, effect: SkillEffect):
        eff_dict = asdict(effect)
        eff_dict = {k: v for k, v in eff_dict.items() if v is not None and v != ""}
        self.effects.append(eff_dict)
        return self
    
    def to_yaml(self) -> str:
        data = asdict(self)
        data = {k: v for k, v in data.items() if v is not None}
        if not data.get('lock_bian'):
            del data['lock_bian']
        return yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False)


# ============================================================
# 编辑器核心类
# ============================================================
class DataEditor:
    """数据编辑器"""
    
    def __init__(self, data_dir: Path = None, demo_mode: bool = True):
        self.data_dir = data_dir or DATA_DIR
        self.demo_mode = demo_mode
        self.changes_log = []
        
        # 确保目录存在
        self._ensure_dirs()
    
    def _ensure_dirs(self):
        """确保必要目录存在"""
        dirs = [
            self.data_dir / "characters",
            self.data_dir / "skills", 
            self.data_dir / "config",
            self.data_dir / "story"
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)
    
    def _log(self, action: str, details: str):
        """记录操作日志"""
        self.changes_log.append({
            "time": datetime.now().isoformat(),
            "action": action,
            "details": details,
            "demo": self.demo_mode
        })
        prefix = "[DEMO] " if self.demo_mode else "[EXEC] "
        print(f"{prefix}{action}: {details}")
    
    def _backup_file(self, file_path: Path):
        """备份文件"""
        if AUTO_BACKUP and file_path.exists():
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = BACKUP_DIR / f"{file_path.stem}_{timestamp}{file_path.suffix}"
            shutil.copy(file_path, backup_path)
            self._log("BACKUP", f"{file_path.name} -> {backup_path.name}")
    
    # ----------------------------------------------------------
    # 角色操作
    # ----------------------------------------------------------
    def create_character(self, char: CharacterData) -> bool:
        """创建新角色"""
        file_path = self.data_dir / "characters" / f"{char.id}.yaml"
        
        if file_path.exists():
            self._log("ERROR", f"角色已存在: {char.id}")
            return False
        
        content = char.to_yaml()
        self._log("CREATE_CHARACTER", f"{char.name} ({char.id})")
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        return True
    
    def update_character(self, char_id: str, updates: Dict[str, Any]) -> bool:
        """更新角色属性"""
        file_path = self.data_dir / "characters" / f"{char_id}.yaml"
        
        if not file_path.exists():
            self._log("ERROR", f"角色不存在: {char_id}")
            return False
        
        self._backup_file(file_path)
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        # 递归更新
        def deep_update(base, update):
            for k, v in update.items():
                if isinstance(v, dict) and k in base and isinstance(base[k], dict):
                    deep_update(base[k], v)
                else:
                    base[k] = v
        
        deep_update(data, updates)
        
        self._log("UPDATE_CHARACTER", f"{char_id}: {list(updates.keys())}")
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        return True
    
    def delete_character(self, char_id: str) -> bool:
        """删除角色"""
        file_path = self.data_dir / "characters" / f"{char_id}.yaml"
        
        if not file_path.exists():
            self._log("ERROR", f"角色不存在: {char_id}")
            return False
        
        self._backup_file(file_path)
        self._log("DELETE_CHARACTER", char_id)
        
        if not self.demo_mode:
            file_path.unlink()
        
        return True
    
    def list_characters(self) -> List[str]:
        """列出所有角色"""
        chars = []
        char_dir = self.data_dir / "characters"
        for f in char_dir.glob("*.yaml"):
            with open(f, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
                chars.append({
                    "id": data.get('id', f.stem),
                    "name": data.get('name', ''),
                    "file": f.name
                })
        return chars
    
    def get_character(self, char_id: str) -> Optional[Dict]:
        """获取角色数据"""
        file_path = self.data_dir / "characters" / f"{char_id}.yaml"
        if not file_path.exists():
            return None
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    # ----------------------------------------------------------
    # 招式操作
    # ----------------------------------------------------------
    def create_skill(self, skill: SkillData) -> bool:
        """创建新招式（单独文件）"""
        file_path = self.data_dir / "skills" / f"{skill.id}.yaml"
        
        content = skill.to_yaml()
        self._log("CREATE_SKILL", f"{skill.name} ({skill.id})")
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        return True
    
    def create_skills_batch(self, skills: List[SkillData], filename: str) -> bool:
        """批量创建招式到一个文件"""
        file_path = self.data_dir / "skills" / f"{filename}.yaml"
        
        self._backup_file(file_path)
        
        skills_data = [yaml.safe_load(s.to_yaml()) for s in skills]
        
        self._log("CREATE_SKILLS_BATCH", f"{len(skills)} 个招式 -> {filename}.yaml")
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(skills_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        return True
    
    def update_skill(self, skill_id: str, updates: Dict[str, Any]) -> bool:
        """更新招式"""
        # 先查找招式所在文件
        skill_file = None
        skill_index = None
        
        for f in (self.data_dir / "skills").glob("*.yaml"):
            with open(f, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
                if isinstance(data, list):
                    for i, skill in enumerate(data):
                        if skill.get('id') == skill_id:
                            skill_file = f
                            skill_index = i
                            break
                elif isinstance(data, dict) and data.get('id') == skill_id:
                    skill_file = f
                    skill_index = -1  # 单个招式
                    break
            if skill_file:
                break
        
        if not skill_file:
            self._log("ERROR", f"招式不存在: {skill_id}")
            return False
        
        self._backup_file(skill_file)
        
        with open(skill_file, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if skill_index == -1:
            # 单个招式文件
            for k, v in updates.items():
                data[k] = v
        else:
            # 招式列表
            for k, v in updates.items():
                data[skill_index][k] = v
        
        self._log("UPDATE_SKILL", f"{skill_id}: {list(updates.keys())}")
        
        if not self.demo_mode:
            with open(skill_file, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        return True
    
    def delete_skill(self, skill_id: str) -> bool:
        """删除招式"""
        for f in (self.data_dir / "skills").glob("*.yaml"):
            with open(f, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
                
            if isinstance(data, list):
                original_len = len(data)
                data = [s for s in data if s.get('id') != skill_id]
                if len(data) < original_len:
                    self._backup_file(f)
                    self._log("DELETE_SKILL", skill_id)
                    if not self.demo_mode:
                        if data:
                            with open(f, 'w', encoding='utf-8') as file:
                                yaml.dump(data, file, allow_unicode=True, default_flow_style=False)
                        else:
                            f.unlink()
                    return True
            elif isinstance(data, dict) and data.get('id') == skill_id:
                self._backup_file(f)
                self._log("DELETE_SKILL", skill_id)
                if not self.demo_mode:
                    f.unlink()
                return True
        
        self._log("ERROR", f"招式不存在: {skill_id}")
        return False
    
    def list_skills(self) -> List[Dict]:
        """列出所有招式"""
        skills = []
        for f in (self.data_dir / "skills").glob("*.yaml"):
            with open(f, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
                if isinstance(data, list):
                    for s in data:
                        skills.append({
                            "id": s.get('id'),
                            "name": s.get('name'),
                            "type": s.get('type'),
                            "file": f.name
                        })
                elif isinstance(data, dict):
                    skills.append({
                        "id": data.get('id'),
                        "name": data.get('name'),
                        "type": data.get('type'),
                        "file": f.name
                    })
        return skills
    
    # ----------------------------------------------------------
    # 公式配置操作
    # ----------------------------------------------------------
    def update_formula(self, formula_name: str, formula_value: Any) -> bool:
        """更新公式配置"""
        file_path = self.data_dir / "config" / "formulas.yaml"
        
        if not file_path.exists():
            data = {}
        else:
            self._backup_file(file_path)
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f) or {}
        
        data[formula_name] = formula_value
        
        self._log("UPDATE_FORMULA", f"{formula_name}")
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        return True
    
    def delete_formula(self, formula_name: str) -> bool:
        """删除公式"""
        file_path = self.data_dir / "config" / "formulas.yaml"
        
        if not file_path.exists():
            return False
        
        self._backup_file(file_path)
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        
        if formula_name in data:
            del data[formula_name]
            self._log("DELETE_FORMULA", formula_name)
            
            if not self.demo_mode:
                with open(file_path, 'w', encoding='utf-8') as f:
                    yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
            return True
        
        return False
    
    def get_formulas(self) -> Dict:
        """获取所有公式"""
        file_path = self.data_dir / "config" / "formulas.yaml"
        if not file_path.exists():
            return {}
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    
    # ----------------------------------------------------------
    # 剧情操作
    # ----------------------------------------------------------
    def create_story(self, story_id: str, content: str) -> bool:
        """创建剧情"""
        file_path = self.data_dir / "story" / f"{story_id}.md"
        
        self._log("CREATE_STORY", story_id)
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        return True
    
    def update_story(self, story_id: str, content: str) -> bool:
        """更新剧情"""
        file_path = self.data_dir / "story" / f"{story_id}.md"
        
        self._backup_file(file_path)
        self._log("UPDATE_STORY", story_id)
        
        if not self.demo_mode:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        
        return True
    
    def delete_story(self, story_id: str) -> bool:
        """删除剧情"""
        file_path = self.data_dir / "story" / f"{story_id}.md"
        
        if not file_path.exists():
            return False
        
        self._backup_file(file_path)
        self._log("DELETE_STORY", story_id)
        
        if not self.demo_mode:
            file_path.unlink()
        
        return True
    
    def list_stories(self) -> List[str]:
        """列出所有剧情"""
        return [f.stem for f in (self.data_dir / "story").glob("*.md")]
    
    # ----------------------------------------------------------
    # 批量操作
    # ----------------------------------------------------------
    def batch_update_characters(self, updates: Dict[str, Dict[str, Any]]) -> int:
        """批量更新角色 {char_id: {updates}}"""
        success = 0
        for char_id, char_updates in updates.items():
            if self.update_character(char_id, char_updates):
                success += 1
        return success
    
    def batch_add_tag_to_characters(self, char_ids: List[str], tag: str) -> int:
        """批量给角色添加标签"""
        success = 0
        for char_id in char_ids:
            char = self.get_character(char_id)
            if char:
                tags = char.get('tags', [])
                if tag not in tags:
                    tags.append(tag)
                    if self.update_character(char_id, {'tags': tags}):
                        success += 1
        return success
    
    def batch_scale_attributes(self, char_ids: List[str], attr: str, multiplier: float) -> int:
        """批量缩放角色属性"""
        success = 0
        for char_id in char_ids:
            char = self.get_character(char_id)
            if char and 'attributes' in char and attr in char['attributes']:
                new_val = int(char['attributes'][attr] * multiplier)
                if self.update_character(char_id, {'attributes': {attr: new_val}}):
                    success += 1
        return success
    
    # ----------------------------------------------------------
    # 导出操作日志
    # ----------------------------------------------------------
    def export_log(self, file_path: str = None) -> str:
        """导出操作日志"""
        if file_path is None:
            file_path = f"edit_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.yaml"
        
        with open(file_path, 'w', encoding='utf-8') as f:
            yaml.dump(self.changes_log, f, allow_unicode=True, default_flow_style=False)
        
        return file_path


# ============================================================
# 便捷函数
# ============================================================
def quick_create_character(
    id: str,
    name: str,
    title: str = "",
    li: int = 30, shen: int = 30, ti: int = 30,
    zhi: int = 30, jue: int = 30, xin: int = 30,
    knowledge_tags: List[str] = None,
    tags: List[str] = None
) -> CharacterData:
    """快速创建角色数据"""
    return CharacterData(
        id=id,
        name=name,
        title=title,
        attributes={"li": li, "shen": shen, "ti": ti, "zhi": zhi, "jue": jue, "xin": xin},
        resources={
            "xue": ti * 2, "xue_max": ti * 2,
            "qi": ti * 2 + xin, "qi_max": ti * 2 + xin,
            "bian_max": 10
        },
        knowledge_tags=knowledge_tags or [],
        tags=tags or []
    )


def quick_create_skill(
    id: str,
    name: str,
    type: str,  # advance, retreat, neutral
    damage_formula: str = None,
    cost_bian: str = "2",
    cost_qi: str = "0",
    category: str = "基础",
    description: str = ""
) -> SkillData:
    """快速创建招式数据"""
    skill = SkillData(
        id=id,
        name=name,
        type=type,
        category=category,
        description=description,
        cost_bian=cost_bian,
        cost_qi=cost_qi
    )
    if damage_formula:
        skill.add_effect(SkillEffect(
            type="damage",
            timing="instant",
            name=f"{name}伤害",
            formula=damage_formula
        ))
    return skill


# ============================================================
# 示例脚本
# ============================================================
def run_examples():
    """运行示例（演示模式）"""
    print("=" * 60)
    print("剑之心 (SwordHeart) - 数据批量编辑工具")
    print("=" * 60)
    print(f"数据目录: {DATA_DIR}")
    print(f"演示模式: {DEMO_MODE}")
    print("=" * 60)
    
    editor = DataEditor(demo_mode=DEMO_MODE)
    
    # 示例1: 列出现有数据
    print("\n【现有角色】")
    for char in editor.list_characters():
        print(f"  - {char['name']} ({char['id']})")
    
    print("\n【现有招式】")
    for skill in editor.list_skills():
        print(f"  - {skill['name']} ({skill['id']}) [{skill['type']}]")
    
    # 示例2: 创建新角色
    print("\n【创建新角色示例】")
    new_char = quick_create_character(
        id="npc_merchant",
        name="王掌柜",
        title="杂货商人",
        li=15, shen=20, ti=30, zhi=45, jue=35, xin=40,
        tags=["商人", "NPC"]
    )
    editor.create_character(new_char)
    
    # 示例3: 创建新招式
    print("\n【创建新招式示例】")
    new_skill = quick_create_skill(
        id="skill_thunder_palm",
        name="雷震掌",
        type="advance",
        category="雷法",
        description="以雷霆之力震击敌人",
        damage_formula="user.attributes.li * 1.2 + user.attributes.zhi * 0.3",
        cost_bian="3",
        cost_qi="10"
    )
    new_skill.add_effect(SkillEffect(
        type="debuff",
        timing="instant",
        target="enemy",
        name="麻痹",
        description="被雷电麻痹",
        value=-5,
        duration=1
    ))
    editor.create_skill(new_skill)
    
    # 示例4: 批量更新角色属性
    print("\n【批量更新角色示例】")
    editor.batch_update_characters({
        "player_01": {"attributes": {"xin": 55}},
        "enemy_bandit_01": {"attributes": {"li": 40}}
    })
    
    # 示例5: 更新公式
    print("\n【更新公式示例】")
    editor.update_formula("test_formula", "base_stat * 1.5")
    
    print("\n" + "=" * 60)
    print("示例执行完成！")
    print(f"共记录 {len(editor.changes_log)} 条操作")
    if DEMO_MODE:
        print("注意: 当前为演示模式，未实际修改文件")
        print("设置 DEMO_MODE = False 后重新运行以执行实际操作")
    print("=" * 60)


# ============================================================
# 主程序入口
# ============================================================
if __name__ == "__main__":
    run_examples()