# 剑之心 (SwordHeart) - 开发工具

本目录包含用于游戏数据管理的Python工具脚本。

## 工具列表

### data_editor.py - 数据批量编辑工具

用于通过Python脚本批量创建、修改、删除游戏数据（角色、招式、公式、剧情）。

#### 基本用法

```python
from data_editor import DataEditor, CharacterData, SkillData

# 创建编辑器（演示模式，不实际修改文件）
editor = DataEditor(demo_mode=True)

# 切换到执行模式
editor = DataEditor(demo_mode=False)
```

#### 角色操作

```python
# 列出所有角色
chars = editor.list_characters()
for c in chars:
    print(f"{c['name']} ({c['id']})")

# 获取角色数据
hero = editor.get_character("player_01")

# 创建新角色
from data_editor import quick_create_character
new_char = quick_create_character(
    id="npc_blacksmith",
    name="铁匠老王",
    title="镇上铁匠",
    li=45, shen=20, ti=50, zhi=30, jue=25, xin=35,
    tags=["NPC", "商人"]
)
editor.create_character(new_char)

# 更新角色属性
editor.update_character("player_01", {
    "attributes": {"xin": 60},
    "tags": ["剑术天才", "历经磨练"]
})

# 删除角色
editor.delete_character("npc_test")
```

#### 招式操作

```python
# 列出所有招式
skills = editor.list_skills()

# 创建新招式
from data_editor import quick_create_skill, SkillEffect
skill = quick_create_skill(
    id="skill_flame_slash",
    name="烈焰斩",
    type="advance",
    category="火法",
    description="以火焰之力劈出一刀",
    damage_formula="user.attributes.li * 1.5",
    cost_bian="4",
    cost_qi="15"
)
# 添加额外效果
skill.add_effect(SkillEffect(
    type="debuff",
    timing="instant",
    target="enemy",
    name="灼烧",
    value=-5,
    duration=2
))
editor.create_skill(skill)

# 更新招式
editor.update_skill("skill_basic_slash", {"cost_bian": "1"})

# 删除招式
editor.delete_skill("skill_test")
```

#### 公式操作

```python
# 获取所有公式
formulas = editor.get_formulas()

# 更新/添加公式
editor.update_formula("new_damage_formula", "base_stat * 1.5 + bonus")

# 删除公式
editor.delete_formula("old_formula")
```

#### 剧情操作

```python
# 列出所有剧情
stories = editor.list_stories()

# 创建剧情
editor.create_story("chapter2", """
# 第二章：江湖风云

## 场景: 客栈密谈

**地点**: 悦来客栈二楼

**旁白**:
> 夜深人静，李逍遥被一阵敲门声惊醒。
""")

# 更新剧情
editor.update_story("chapter1", new_content)

# 删除剧情
editor.delete_story("test_chapter")
```

#### 批量操作

```python
# 批量更新角色
editor.batch_update_characters({
    "player_01": {"attributes": {"li": 35}},
    "enemy_bandit_01": {"attributes": {"li": 40}},
    "boss_heihu": {"attributes": {"li": 60}}
})

# 批量给角色添加标签
editor.batch_add_tag_to_characters(
    ["player_01", "boss_heihu"], 
    "剑客"
)

# 批量缩放属性（例如全体敌人力量+20%）
editor.batch_scale_attributes(
    ["enemy_bandit_01", "boss_heihu"],
    "li",
    1.2
)
```

#### 导出操作日志

```python
# 导出所有操作记录
log_file = editor.export_log("my_changes.yaml")
```

## 配置说明

在 `data_editor.py` 顶部可以修改以下配置：

```python
# 项目数据目录
DATA_DIR = PROJECT_ROOT / "data"

# 演示模式（True=只打印不执行）
DEMO_MODE = True

# 自动备份
AUTO_BACKUP = True
BACKUP_DIR = PROJECT_ROOT / "backups"
```

## 示例脚本

### 创建一组新敌人

```python
#!/usr/bin/env python3
from data_editor import DataEditor, quick_create_character

editor = DataEditor(demo_mode=False)

# 批量创建敌人
enemies = [
    ("enemy_wolf", "野狼", "山中野兽", 25, 40, 30, 5, 35, 10),
    ("enemy_bandit_archer", "山贼弓手", "黑风寨弓手", 20, 45, 25, 20, 30, 20),
    ("enemy_bandit_leader", "山贼头目", "黑风寨小头目", 40, 30, 45, 25, 25, 35),
]

for id, name, title, li, shen, ti, zhi, jue, xin in enemies:
    char = quick_create_character(
        id=id, name=name, title=title,
        li=li, shen=shen, ti=ti, zhi=zhi, jue=jue, xin=xin,
        tags=["敌人"]
    )
    editor.create_character(char)

print(f"创建了 {len(enemies)} 个敌人")
```

### 平衡性调整脚本

```python
#!/usr/bin/env python3
from data_editor import DataEditor

editor = DataEditor(demo_mode=False)

# 所有敌人生命值+20%
for char in editor.list_characters():
    data = editor.get_character(char['id'])
    if "敌人" in data.get('tags', []) or "山贼" in data.get('tags', []):
        current_xue = data.get('resources', {}).get('xue_max', 100)
        editor.update_character(char['id'], {
            'resources': {
                'xue': int(current_xue * 1.2),
                'xue_max': int(current_xue * 1.2)
            }
        })
```

## 注意事项

1. **备份**: 工具默认会自动备份被修改的文件到 `backups/` 目录
2. **演示模式**: 首次使用建议开启 `demo_mode=True` 预览操作
3. **热更新**: 修改文件后，运行中的服务器会自动检测并重载数据
4. **YAML格式**: 确保生成的YAML格式正确，工具会自动处理