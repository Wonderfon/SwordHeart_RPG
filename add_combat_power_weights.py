#!/usr/bin/env python3
"""
剑之心 (SwordHeart) - 批量添加战力权重配置
使用 data_editor.py 批量更新角色数据

使用方法:
1. 修改下方配置参数
2. 直接运行: python add_combat_power_weights.py
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from tools.data_editor import DataEditor, CharacterData, quick_create_character

# ============================================================
# 配置参数 - 在此处修改
# ============================================================

# 演示模式: True=只打印不执行, False=实际执行
DEMO_MODE = False

# 要执行的操作
OPERATIONS = {
    "update_existing": True,     # 更新现有角色(添加战力权重)
    "create_examples": False,    # 创建示例角色(怕死刺客、狂战士等)
    "list_before": True,         # 操作前列出现有角色
    "list_after": True,          # 操作后列出角色(查看变化)
}

# 战力权重预设模板
WEIGHT_PRESETS = {
    # 均衡型(默认)
    "balanced": {
        "li": 1.5,
        "shen": 1.2,
        "ti": 1.0,
        "zhi": 0.5,
        "jue": 0.5,
        "xin": 0.3,
        "xue_ratio": 0.8,
        "qi_ratio": 0.5
    },
    
    # 怕死型(血量影响大)
    "coward": {
        "li": 1.5,
        "shen": 1.2,
        "ti": 1.0,
        "zhi": 0.5,
        "jue": 0.5,
        "xin": 0.3,
        "xue_ratio": 2.0,  # 血少战力暴跌
        "qi_ratio": 0.5
    },
    
    # 悍不畏死型(血量影响小)
    "fearless": {
        "li": 1.8,
        "shen": 1.0,
        "ti": 0.5,
        "zhi": 0.3,
        "jue": 0.5,
        "xin": 0.8,
        "xue_ratio": 0.2,  # 血少也不怕
        "qi_ratio": 0.3
    },
    
    # 气宗型(依赖内力)
    "qi_master": {
        "li": 1.0,
        "shen": 1.5,
        "ti": 0.8,
        "zhi": 0.8,
        "jue": 0.8,
        "xin": 0.5,
        "xue_ratio": 0.6,
        "qi_ratio": 1.8   # 气少战力大减
    },
    
    # 外家型(依赖力量体质)
    "external": {
        "li": 2.0,
        "shen": 0.8,
        "ti": 1.5,
        "zhi": 0.4,
        "jue": 0.4,
        "xin": 0.5,
        "xue_ratio": 0.7,
        "qi_ratio": 0.3   # 不依赖内力
    },
    
    # 剑客型(依赖身法和觉)
    "swordsman": {
        "li": 1.5,
        "shen": 1.5,
        "ti": 1.0,
        "zhi": 0.6,
        "jue": 0.8,
        "xin": 0.4,
        "xue_ratio": 1.0,
        "qi_ratio": 0.6
    }
}

# 角色权重分配方案
# 格式: "角色ID": "权重预设名" 或 "角色ID": {自定义权重字典}
CHARACTER_WEIGHTS = {
    # 现有角色
    "player_01": "swordsman",              # 李逍遥 - 剑客型
    "enemy_bandit_01": "coward",           # 山贼 - 怕死型
    "boss_heihu": {                        # 黑虎 - 自定义(刀客型)
        "li": 2.0,
        "shen": 0.8,
        "ti": 1.5,
        "zhi": 0.6,
        "jue": 0.5,
        "xin": 0.5,
        "xue_ratio": 0.6,  # 老江湖,不太怕受伤
        "qi_ratio": 0.4
    },
}

# 要创建的示例角色
NEW_CHARACTERS = [
    # (id, name, title, li, shen, ti, zhi, jue, xin, tags, weight_preset)
    ("npc_coward_assassin", "胆小鬼·影刺", "贪生怕死的刺客", 
     35, 60, 30, 40, 50, 25, ["刺客", "怕死", "贪生怕死"], "coward"),
    
    ("npc_berserker", "铁头·疯虎", "悍不畏死的狂战士",
     60, 20, 70, 10, 15, 80, ["狂战士", "悍不畏死", "越战越勇"], "fearless"),
    
    ("npc_qi_master", "云游子", "气宗高手",
     25, 45, 40, 55, 60, 70, ["气宗", "以气御剑"], "qi_master"),
]


# ============================================================
# 脚本主逻辑
# ============================================================
def print_banner():
    """打印横幅"""
    print("=" * 70)
    print("剑之心 (SwordHeart) - 批量添加战力权重配置")
    print("=" * 70)
    print(f"演示模式: {'开启 (不实际修改文件)' if DEMO_MODE else '关闭 (将实际修改文件!)'}")
    print("=" * 70)
    print()


def list_characters(editor: DataEditor, title: str):
    """列出所有角色及其权重配置"""
    print(f"\n{'='*70}")
    print(f"{title}")
    print(f"{'='*70}")
    
    chars = editor.list_characters()
    for char_info in chars:
        char_data = editor.get_character(char_info['id'])
        if not char_data:
            continue
        
        attrs = char_data.get('attributes', {})
        res = char_data.get('resources', {})
        weights = char_data.get('combat_power_weights', None)
        
        print(f"\n{char_data.get('name', '?'):12} ({char_info['id']})")
        print(f"  属性: 力{attrs.get('li',0):2} 身{attrs.get('shen',0):2} "
              f"体{attrs.get('ti',0):2} 智{attrs.get('zhi',0):2} "
              f"觉{attrs.get('jue',0):2} 心{attrs.get('xin',0):2}")
        print(f"  资源: 血{res.get('xue_max',0):3} 气{res.get('qi_max',0):3} 变{res.get('bian_max',0):2}")
        
        if weights:
            print(f"  权重: ✓ 已配置")
            print(f"        血权重={weights.get('xue_ratio', 0.8):.1f} "
                  f"气权重={weights.get('qi_ratio', 0.5):.1f}")
        else:
            print(f"  权重: ✗ 未配置 (将使用默认值)")


def update_existing_characters(editor: DataEditor):
    """更新现有角色,添加战力权重"""
    print(f"\n{'='*70}")
    print("【更新现有角色】")
    print(f"{'='*70}")
    
    success_count = 0
    
    for char_id, weight_config in CHARACTER_WEIGHTS.items():
        char = editor.get_character(char_id)
        if not char:
            print(f"  ✗ 角色不存在: {char_id}")
            continue
        
        # 获取权重配置
        if isinstance(weight_config, str):
            # 使用预设
            if weight_config not in WEIGHT_PRESETS:
                print(f"  ✗ 未知预设: {weight_config}")
                continue
            weights = WEIGHT_PRESETS[weight_config]
            preset_name = weight_config
        else:
            # 自定义权重
            weights = weight_config
            preset_name = "自定义"
        
        # 更新角色
        update_data = {
            "combat_power_weights": weights
        }
        
        if editor.update_character(char_id, update_data):
            success_count += 1
            print(f"  ✓ {char.get('name', char_id):12} - 应用权重: {preset_name}")
            print(f"      血权重={weights['xue_ratio']:.1f}, 气权重={weights['qi_ratio']:.1f}")
    
    print(f"\n更新完成: {success_count}/{len(CHARACTER_WEIGHTS)} 个角色")
    return success_count


def create_example_characters(editor: DataEditor):
    """创建示例角色"""
    print(f"\n{'='*70}")
    print("【创建示例角色】")
    print(f"{'='*70}")
    
    success_count = 0
    
    for char_tuple in NEW_CHARACTERS:
        id, name, title, li, shen, ti, zhi, jue, xin, tags, weight_preset = char_tuple
        
        # 创建角色数据
        char = quick_create_character(
            id=id,
            name=name,
            title=title,
            li=li, shen=shen, ti=ti, zhi=zhi, jue=jue, xin=xin,
            tags=tags
        )
        
        # 添加战力权重
        if weight_preset in WEIGHT_PRESETS:
            char_dict = {
                "id": char.id,
                "name": char.name,
                "title": char.title,
                "description": char.description,
                "attributes": char.attributes,
                "resources": char.resources,
                "knowledge_tags": char.knowledge_tags,
                "tags": char.tags,
                "mastery": char.mastery,
                "equipment": char.equipment,
                "combat_power_weights": WEIGHT_PRESETS[weight_preset]
            }
            
            # 使用字典直接创建YAML
            import yaml
            yaml_content = yaml.dump(char_dict, allow_unicode=True, 
                                    default_flow_style=False, sort_keys=False)
            
            # 保存文件
            file_path = PROJECT_ROOT / "data" / "characters" / f"{id}.yaml"
            
            print(f"  ✓ 创建 {name:12} ({id})")
            print(f"      权重预设: {weight_preset}")
            print(f"      血权重={WEIGHT_PRESETS[weight_preset]['xue_ratio']:.1f}, "
                  f"气权重={WEIGHT_PRESETS[weight_preset]['qi_ratio']:.1f}")
            
            if not DEMO_MODE:
                file_path.parent.mkdir(parents=True, exist_ok=True)
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(yaml_content)
            
            success_count += 1
        else:
            print(f"  ✗ 未知预设: {weight_preset}")
    
    print(f"\n创建完成: {success_count}/{len(NEW_CHARACTERS)} 个角色")
    return success_count


def main():
    """主函数"""
    print_banner()
    
    # 创建编辑器
    editor = DataEditor(demo_mode=DEMO_MODE)
    
    # 操作前列出
    if OPERATIONS["list_before"]:
        list_characters(editor, "【操作前】现有角色")
    
    # 更新现有角色
    if OPERATIONS["update_existing"]:
        update_existing_characters(editor)
    
    # 创建示例角色
    if OPERATIONS["create_examples"]:
        create_example_characters(editor)
    
    # 操作后列出
    if OPERATIONS["list_after"]:
        list_characters(editor, "【操作后】现有角色")
    
    # 总结
    print(f"\n{'='*70}")
    print(f"操作完成！共记录 {len(editor.changes_log)} 条操作")
    
    if DEMO_MODE:
        print()
        print("⚠️  当前为演示模式，文件未被修改")
        print("   设置 DEMO_MODE = False 后重新运行以执行实际操作")
    else:
        print()
        print("✅ 文件已修改，服务器将自动热更新")
        print("   访问 http://localhost:8000/dashboard/gameplay.html 测试战斗")
    
    print(f"{'='*70}")
    
    # 可选：导出日志
    if not DEMO_MODE:
        log_file = editor.export_log("combat_power_weights_update.yaml")
        print(f"\n📋 操作日志已导出: {log_file}")


# ============================================================
# 运行
# ============================================================
if __name__ == "__main__":
    main()