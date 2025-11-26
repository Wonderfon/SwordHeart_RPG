#!/usr/bin/env python3
"""
剑之心 (SwordHeart) - 批量编辑示例脚本
演示如何使用 data_editor.py 进行批量数据操作

使用方法:
1. 将此文件放在 tools/ 目录下
2. 修改下方配置参数
3. 运行: python example_batch_edit.py
"""

import sys
from pathlib import Path

# 添加 tools 目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from data_editor import (
    DataEditor, 
    CharacterData, SkillData, SkillEffect,
    quick_create_character, quick_create_skill
)

# ============================================================
# 配置参数 - 在此处修改
# ============================================================

# 演示模式: True=只打印不执行, False=实际执行
DEMO_MODE = True

# 要执行的操作 (设为 True 启用)
OPERATIONS = {
    "list_all": True,           # 列出所有现有数据
    "create_enemies": False,    # 创建新敌人
    "create_skills": False,     # 创建新招式
    "balance_adjust": False,    # 平衡性调整
    "add_tags": False,          # 批量添加标签
}

# ============================================================
# 操作实现
# ============================================================

def list_all_data(editor: DataEditor):
    """列出所有现有数据"""
    print("\n" + "=" * 50)
    print("【现有角色】")
    print("=" * 50)
    for char in editor.list_characters():
        data = editor.get_character(char['id'])
        attrs = data.get('attributes', {})
        res = data.get('resources', {})
        print(f"  {char['name']:10} ({char['id']:20})")
        print(f"    属性: 力{attrs.get('li',0):2} 身{attrs.get('shen',0):2} "
              f"体{attrs.get('ti',0):2} 智{attrs.get('zhi',0):2} "
              f"觉{attrs.get('jue',0):2} 心{attrs.get('xin',0):2}")
        print(f"    资源: 血{res.get('xue_max',0):3} 气{res.get('qi_max',0):3} 变{res.get('bian_max',0):2}")
    
    print("\n" + "=" * 50)
    print("【现有招式】")
    print("=" * 50)
    for skill in editor.list_skills():
        type_name = {'advance': '进', 'retreat': '退', 'neutral': '中'}.get(skill['type'], '?')
        print(f"  [{type_name}] {skill['name']:12} ({skill['id']})")
    
    print("\n" + "=" * 50)
    print("【现有剧情】")
    print("=" * 50)
    for story in editor.list_stories():
        print(f"  📜 {story}")


def create_new_enemies(editor: DataEditor):
    """创建新敌人"""
    print("\n【创建新敌人】")
    
    enemies = [
        # (id, name, title, li, shen, ti, zhi, jue, xin, tags)
        ("enemy_wolf", "野狼", "山中野兽", 25, 40, 30, 5, 35, 10, ["野兽", "敌人"]),
        ("enemy_bandit_archer", "山贼弓手", "黑风寨弓手", 20, 45, 25, 20, 30, 20, ["山贼", "敌人", "远程"]),
        ("enemy_elite_guard", "精锐护卫", "黑风寨精锐", 45, 35, 50, 25, 30, 40, ["山贼", "敌人", "精英"]),
    ]
    
    for id, name, title, li, shen, ti, zhi, jue, xin, tags in enemies:
        char = quick_create_character(
            id=id, name=name, title=title,
            li=li, shen=shen, ti=ti, zhi=zhi, jue=jue, xin=xin,
            tags=tags
        )
        # 设置AI行为
        char.ai_behavior = {
            "aggression": 0.7,
            "preferred_stance": "advance",
            "confirm_threshold": 0.3
        }
        editor.create_character(char)


def create_new_skills(editor: DataEditor):
    """创建新招式"""
    print("\n【创建新招式】")
    
    # 创建一个进攻招式
    flame_slash = quick_create_skill(
        id="skill_flame_slash",
        name="烈焰斩",
        type="advance",
        category="火法",
        description="以火焰之力劈出一刀，灼烧敌人",
        damage_formula="user.attributes.li * 1.4 + user.attributes.zhi * 0.3",
        cost_bian="4",
        cost_qi="15"
    )
    flame_slash.stealth = 0.2
    flame_slash.knowledge_tag = "火法"
    flame_slash.add_effect(SkillEffect(
        type="debuff",
        timing="instant",
        target="enemy",
        name="灼烧",
        description="被火焰灼烧，持续受伤",
        value=-5,
        duration=2
    ))
    editor.create_skill(flame_slash)
    
    # 创建一个防御招式
    iron_wall = quick_create_skill(
        id="skill_iron_wall",
        name="铁壁",
        type="retreat",
        category="外功",
        description="凝聚内力形成防护，大幅减少受到的伤害",
        cost_bian="3",
        cost_qi="10"
    )
    iron_wall.add_effect(SkillEffect(
        type="buff",
        timing="persistent",
        name="defense_up",
        description="铁壁防御",
        value=40,
        duration=1
    ))
    editor.create_skill(iron_wall)
    
    # 创建一个特殊招式
    shadow_step = quick_create_skill(
        id="skill_shadow_step",
        name="影步",
        type="neutral",
        category="身法",
        description="身形如鬼魅般移动，难以捕捉",
        cost_bian="2",
        cost_qi="8"
    )
    shadow_step.stealth = 0.5  # 高隐蔽性
    shadow_step.add_effect(SkillEffect(
        type="buff",
        timing="persistent",
        name="dodge_up",
        description="影步闪避",
        value=25,
        duration=1
    ))
    shadow_step.add_effect(SkillEffect(
        type="buff",
        timing="persistent",
        name="read_level_up",
        description="洞察先机",
        special="read_level_up",
        value=1,
        duration=1
    ))
    editor.create_skill(shadow_step)


def balance_adjustment(editor: DataEditor):
    """平衡性调整"""
    print("\n【平衡性调整】")
    
    # 1. 所有敌人血量+15%
    print("  调整敌人血量...")
    for char in editor.list_characters():
        data = editor.get_character(char['id'])
        tags = data.get('tags', [])
        if "敌人" in tags or "山贼" in tags:
            res = data.get('resources', {})
            current_xue = res.get('xue_max', 100)
            new_xue = int(current_xue * 1.15)
            editor.update_character(char['id'], {
                'resources': {
                    'xue': new_xue,
                    'xue_max': new_xue
                }
            })
    
    # 2. 提升主角初始心属性
    print("  调整主角属性...")
    editor.update_character("player_01", {
        'attributes': {'xin': 55}
    })
    
    # 3. 降低某些招式消耗
    print("  调整招式消耗...")
    editor.update_skill("skill_taiji_guard", {"cost_bian": "max(1, 2.5 - (mastery * 0.2))"})


def batch_add_tags(editor: DataEditor):
    """批量添加标签"""
    print("\n【批量添加标签】")
    
    # 给所有山贼添加"黑风寨"标签
    count = editor.batch_add_tag_to_characters(
        ["enemy_bandit_01", "boss_heihu"],
        "黑风寨"
    )
    print(f"  添加标签完成，影响 {count} 个角色")


# ============================================================
# 主程序
# ============================================================
def main():
    print("=" * 60)
    print("剑之心 (SwordHeart) - 批量编辑示例")
    print("=" * 60)
    print(f"演示模式: {'开启 (不实际修改文件)' if DEMO_MODE else '关闭 (将实际修改文件!)'}")
    print("=" * 60)
    
    editor = DataEditor(demo_mode=DEMO_MODE)
    
    if OPERATIONS["list_all"]:
        list_all_data(editor)
    
    if OPERATIONS["create_enemies"]:
        create_new_enemies(editor)
    
    if OPERATIONS["create_skills"]:
        create_new_skills(editor)
    
    if OPERATIONS["balance_adjust"]:
        balance_adjustment(editor)
    
    if OPERATIONS["add_tags"]:
        batch_add_tags(editor)
    
    print("\n" + "=" * 60)
    print(f"操作完成！共记录 {len(editor.changes_log)} 条操作")
    if DEMO_MODE:
        print("⚠️  当前为演示模式，文件未被修改")
        print("   设置 DEMO_MODE = False 后重新运行以执行实际操作")
    else:
        print("✅ 文件已修改，服务器将自动热更新")
    print("=" * 60)
    
    # 可选：导出日志
    # editor.export_log()


if __name__ == "__main__":
    main()