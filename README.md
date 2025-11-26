# ⚔️ 剑之心 (SwordHeart) RPG Engine v2.0

<div align="center">

**一个数据驱动的中式武侠 RPG 引擎**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![Vue.js](https://img.shields.io/badge/Vue.js-3-brightgreen.svg)](https://vuejs.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[特性](#-核心特性) • [快速开始](#-快速开始) • [文档](#-文档目录) • [开发](#-开发指南)

</div>

---

## 📖 项目简介

剑之心是一个**配置即代码 (Configuration as Code)** 的武侠RPG游戏引擎。通过编辑 YAML/Markdown 文件即可管理游戏内容（角色、招式、剧情、核心公式），无需修改代码。

### 设计理念

- **数据驱动**: 所有游戏内容都通过配置文件定义
- **热更新**: 修改配置文件后自动生效，无需重启服务
- **可视化**: 提供 Web Dashboard 进行数据管理和测试
- **扩展性**: 支持动态属性扩展，轻松添加新机制

---

## ✨ 核心特性

### 🎯 v2.0 新特性

#### 蓄招系统
- 回合内**多次选择招式**，构建连招
- 每个招式消耗**变值**和**气**
- 可随时"确定出招"结束蓄招阶段
- 剩余变值**加成最后一个招式**（约+5%/点）

#### 读招系统（五级模糊度）

| 等级 | 可见内容 | 条件 |
|------|----------|------|
| **A级** | 招式名+描述+全部效果 | 拥有对应知识标签 |
| **B级** | 进/退/中 + buff效果 | 觉+智较高 |
| **C级** | 仅进/退/中 | 觉+智一般 |
| **D级** | 完全未知（???） | 觉+智低 或 对方隐蔽性高 |
| **E级** | 特殊强制效果 | 剧情/特殊机制 |

#### 三资源体系
- **血（生命）**: 归零即战败
- **气（内力）**: 施展招式的能量
- **变（变招余地）**: 每回合重置，限制蓄招次数

#### 剧情系统
- Markdown 格式剧情脚本
- 支持对话、选项、分支
- 属性检定和标签要求
- 无缝衔接战斗系统

---

## 🚀 快速开始

### 环境要求

- Python 3.10+
- 现代浏览器（Chrome/Firefox/Edge）

### 安装步骤

```bash
# 1. 克隆项目
git clone <repository-url>
cd SwordHeart_RPG

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动服务器
python run.py
```

### 访问界面

服务启动后，打开浏览器访问：

- 🎮 **战斗试玩**: http://localhost:8000/dashboard/gameplay.html
- 📊 **数据仪表盘**: http://localhost:8000/dashboard/
- 📜 **剧情模式**: http://localhost:8000/dashboard/story.html
- 📖 **API 文档**: http://localhost:8000/docs

---

## 📁 项目结构

```
SwordHeart_RPG/
├── app/                    # 后端核心代码
│   ├── __init__.py        # 模块初始化
│   ├── main.py            # FastAPI 应用入口
│   ├── engine.py          # 战斗引擎核心
│   ├── loader.py          # 数据加载器
│   └── watcher.py         # 文件热更新监听
│
├── dashboard/             # 前端界面
│   ├── index.html         # 数据仪表盘（数据管理+编辑）
│   ├── gameplay.html      # 战斗界面（玩家 vs AI）
│   └── story.html         # 剧情模式（对话+选择）
│
├── data/                  # 【用户编辑区域】游戏数据
│   ├── config/
│   │   └── formulas.yaml  # 全局公式配置
│   ├── characters/        # 角色定义
│   │   ├── hero.yaml
│   │   ├── bandit.yaml
│   │   └── boss_heihu.yaml
│   ├── skills/            # 招式定义
│   │   ├── taiji_sword.yaml
│   │   ├── basic_punch.yaml
│   │   └── boss_skills.yaml
│   └── story/             # 剧情脚本
│       └── chapter1.md
│
├── tools/                 # 开发工具（可选）
│   ├── data_editor.py     # 批量编辑工具
│   └── example_batch_edit.py
│
├── requirements.txt       # Python 依赖
├── run.py                # 启动脚本
└── README.md             # 本文档
```

---

## 📚 文档目录

### 数据格式文档

#### 角色定义 (`/data/characters/*.yaml`)

```yaml
id: "player_01"
name: "李逍遥"
title: "蜀山弟子"
description: "天资聪颖的剑术天才"

# 基础属性
attributes:
  li: 30      # 力：伤害基础
  shen: 40    # 身：速度/闪避/影响被读招难度
  ti: 50      # 体：生命与内力上限基础
  zhi: 25     # 智：观察力/读招能力
  jue: 60     # 觉：直觉/读招能力/势判断
  xin: 50     # 心：逆境稳定性

# 战斗资源
resources:
  xue: 100          # 血（当前）
  xue_max: 100      # 血上限
  qi: 80            # 气（当前）
  qi_max: 80        # 气上限
  bian_max: 10      # 变值上限

# 知识标签（用于A级读招）
knowledge_tags:
  - "太极剑法"
  - "蜀山剑法"

# 经历标签（剧情判定/战斗修正）
tags:
  - "剑术天才"
  - "初出茅庐"

# 招式熟练度
mastery:
  skill_taiji_guard: 5
  skill_basic_slash: 10
```

#### 招式定义 (`/data/skills/*.yaml`)

```yaml
id: "skill_taiji_guard"
name: "揽雀尾"
type: "retreat"           # advance(进)/retreat(退)/neutral(中)
category: "太极剑法"
description: "太极剑法起手式，以静制动"

# 消耗
cost_bian: "max(1, 3 - (mastery * 0.2))"  # 变值消耗（支持公式）
cost_qi: "5"              # 气消耗

# 读招相关
stealth: 0.1              # 隐蔽性（0-1）
knowledge_tag: "太极剑法"  # 需要此标签才能A级读招
lock_bian: false          # 是否锁定变招（使用后无法继续选招）

# 效果列表
effects:
  - type: "damage"        # 类型：damage/buff/debuff/heal/recover/charge
    timing: "instant"     # 时机：instant(判定阶段)/persistent(选中立即)/charge(蓄力)
    name: "借力反击"
    formula: "user.attributes.li * 0.5"
  
  - type: "buff"
    timing: "persistent"
    name: "defense_up"
    description: "防御姿态"
    value: 20
    duration: 1           # 持续回合数
```

#### 全局公式 (`/data/config/formulas.yaml`)

```yaml
# 读招等级计算（返回0-4对应D/C/B/A级）
read_move_level_formula: >
  min(3, max(0, 
    floor(
      (observer.attributes.jue * 0.02 + observer.attributes.zhi * 0.015)
      - (target.attributes.shen * 0.01)
      - (skill_stealth * 2)
      + knowledge_bonus
    )
  ))

# 势（Momentum）计算
momentum_formula: >
  (self_obs / max(1, enemy_obs)) - 1

# 实际发挥属性（受心和势影响）
effective_stat_formula: >
  base_stat * (1 + momentum * (100 / max(1, user.attributes.xin)))

# 剩余变值加成（每点+5%）
remaining_bian_bonus_formula: >
  1 + (remaining_bian * 0.05)
```

#### 剧情脚本 (`/data/story/*.md`)

```markdown
# 第一章：初入江湖

---

## 场景: 余杭镇外

**地点**: 余杭镇官道

**描述**: 晨曦初露，薄雾笼罩着余杭镇外的官道。

**旁白**:
> 天边泛起鱼肚白，晨雾如轻纱般笼罩着蜿蜒的山路。

**李逍遥** (自语):
> 终于下山了...师父说江湖险恶，也不知这余杭镇有什么有趣的事。

---

## 场景: 遭遇山贼

**黑风寨喽啰** (凶狠):
> 此路是我开，此树是我栽！

### 选项 A: 战斗
- **文本**: "在下身无分文，还请各位让条路。"（手按剑柄）
- **结果**: `trigger: combat_bandit_01`

### 选项 B: 智取
- **文本**: "几位好汉，在下蜀山弟子，不知可否交个朋友？"
- **结果**: `trigger: dialogue_negotiate`
- **标签要求**: `["蜀山弟子"]`
- **属性检定**: `zhi >= 20`
```

---

## 🎮 核心战斗机制

### 回合流程

```
1. 蓄招阶段 (Prepare Phase)
   ├─ 玩家选择招式 → 消耗变值和气
   ├─ 可多次选招，构建连招
   ├─ persistent 效果立即生效（buff/恢复气）
   └─ 点击"确定出招"或变值耗尽/被锁定

2. 读招阶段 (Read Phase)
   ├─ 根据双方属性计算读招等级
   ├─ A级：完全看清（知识标签匹配）
   ├─ B级：看到进/退/中 + buff效果
   ├─ C级：仅看到进/退/中
   └─ D级：完全未知（???）

3. 判定阶段 (Judgment Phase)
   ├─ 更新势（Momentum）
   ├─ 结算所有 instant 效果（伤害/治疗）
   ├─ 应用剩余变值加成到最后一招
   ├─ 更新血、气状态
   └─ 检查战斗结束

4. 回合结束
   ├─ 变值重置为上限
   ├─ buff/debuff 持续时间-1
   └─ 进入下一回合
```

### 效果时机说明

| timing | 说明 | 示例效果 |
|--------|------|----------|
| `instant` | 判定阶段结算 | 伤害、治疗、势变化 |
| `persistent` | 选中时立即生效 | buff、恢复气、蓄力 |
| `charge` | 蓄力状态，增强下一招 | 蓄力 +30% |

---

## 🔌 API 接口文档

### 数据管理接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/data` | GET | 获取所有游戏数据 |
| `/api/data/characters` | GET | 获取所有角色 |
| `/api/data/skills` | GET | 获取所有招式 |
| `/api/data/formulas` | GET | 获取公式配置 |
| `/api/reload` | POST | 手动重载数据 |

### 战斗接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/combat/init` | POST | 初始化战斗 |
| `/api/combat/select_move` | POST | 选择招式（蓄招） |
| `/api/combat/confirm` | POST | 确定出招 |
| `/api/combat/read_move` | POST | 读招判定 |
| `/api/combat/judgment` | POST | 执行判定阶段 |

### 文件编辑接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/file/{type}/{id}` | GET | 获取文件原始内容 |
| `/api/save` | POST | 保存文件 |
| `/api/delete/{type}/{id}` | DELETE | 删除文件 |

### 剧情接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/story/parse/{id}` | GET | 解析剧情文件 |

完整 API 文档：http://localhost:8000/docs

---

## 🛠️ 开发指南

### 修改游戏内容

#### 方法1: Web界面编辑
1. 访问数据仪表盘
2. 点击右上角"编辑模式"
3. 选择要编辑的文件
4. 直接修改YAML/Markdown内容
5. 点击"保存"

#### 方法2: 直接编辑文件
1. 使用任意文本编辑器打开 `/data` 目录下的文件
2. 修改后保存
3. 文件监听器会自动检测变更并热更新

#### 方法3: 使用批量编辑工具（推荐批量操作）

```python
from tools.data_editor import DataEditor, quick_create_character

editor = DataEditor(demo_mode=False)

# 创建新角色
char = quick_create_character(
    id="new_hero",
    name="新英雄",
    title="侠客",
    li=40, shen=35, ti=45, zhi=30, jue=35, xin=40
)
editor.create_character(char)

# 批量更新
editor.batch_update_characters({
    "player_01": {"attributes": {"xin": 60}},
    "enemy_bandit_01": {"attributes": {"li": 40}}
})
```

详见：[tools/README_tools.md](tools/README_tools.md)

### 添加新属性

系统支持动态属性扩展。例如添加"魅力"属性：

```yaml
# 在角色文件中直接添加
attributes:
  li: 30
  # ... 其他属性
  mei: 50  # 新属性：魅力
```

公式中可以直接使用：`user.attributes.mei * 0.5`

### 自定义公式

所有公式支持：
- 基础运算：`+` `-` `*` `/` `%`
- 函数：`max()` `min()` `abs()` `round()` `floor()` `ceil()`
- 变量：`user` `observer` `target` `mastery` `momentum` 等

示例：
```yaml
cost_bian: "max(1, 5 - (user.attributes.shen * 0.02) - (mastery * 0.3))"
```

---

## 🎨 前端界面说明

### 数据仪表盘 (`index.html`)

- **左侧**: 资源树（角色/招式/公式/剧情）
- **中间**: 内容查看/编辑区
- **右侧**: 公式沙盒（实时测试读招等级）
- **功能**: 数据管理、在线编辑、热更新

### 战斗界面 (`gameplay.html`)

- **顶部**: 双方血、气、变状态条 + 势显示
- **左侧**: 玩家已选招式列表
- **中间**: 战斗日志（按阶段分类）
- **右侧**: 敌方动向（读招结果）
- **底部**: 可用招式卡片（显示消耗和可用性）

### 剧情模式 (`story.html`)

- **中心**: 对话框（旁白、角色对话）
- **底部**: 选项按钮（带属性/标签检定）
- **上方**: 场景标题和描述
- **底部**: 玩家状态栏

---

## 📊 配置参数

### 服务器配置 (`run.py`)

```python
HOST = "127.0.0.1"      # 监听地址
PORT = 8000             # 端口号
DEBUG = True            # 调试模式（自动重载）
LOG_LEVEL = "info"      # 日志级别
```

### 文件监听配置 (`app/watcher.py`)

```python
DEBOUNCE_SECONDS = 0.5           # 防抖延迟
WATCH_EXTENSIONS = {'.yaml', '.yml', '.md'}  # 监听文件类型
```

### 战斗引擎配置 (`app/engine.py`)

```python
RANDOM_SEED = None      # 随机种子（None=随机，整数=固定）
```

---

## 🔧 常见问题

### Q: 修改YAML后没有生效？
A: 检查文件格式是否正确。推荐使用数据仪表盘的编辑模式，会自动验证YAML格式。

### Q: 如何添加新招式？
A: 三种方式：
1. 数据仪表盘 → 招式 → 点击"+"按钮
2. 直接在 `/data/skills/` 创建新YAML文件
3. 使用 `tools/data_editor.py` 批量创建

### Q: 战斗中看不到敌人招式？
A: 这是读招系统的设计。根据你的智和觉属性，可能只能看到部分信息（D/C/B/A级）。

### Q: 如何备份数据？
A: 使用批量编辑工具时会自动备份到 `backups/` 目录。也可手动复制 `/data` 目录。

### Q: 可以多人同时编辑吗？
A: 支持。文件监听会检测所有变更。但建议使用版本控制系统（Git）管理数据文件。

---

## 🚧 开发路线图

### v2.1 计划
- [ ] 装备系统
- [ ] 技能树系统
- [ ] 剧情分支可视化编辑器
- [ ] 战斗回放功能

### v3.0 计划
- [ ] 多角色队伍战斗
- [ ] 世界地图系统
- [ ] 存档系统
- [ ] 音效和背景音乐

---

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE)

---

## 🙏 致谢

感谢所有为本项目做出贡献的开发者！

---

<div align="center">

**Made with ❤️ for Chinese Wuxia RPG enthusiasts**

⚔️ 江湖路远，愿你仗剑天涯 ⚔️

</div>