# ⚔️ 剑之心 (SwordHeart) RPG Engine

一个**数据驱动**的中式武侠 RPG 引擎，通过编辑 YAML/Markdown 文件即可管理游戏内容，无需修改代码。

## ✨ 核心特性

- **配置即代码**: 所有游戏内容（角色、招式、公式、剧情）均通过 YAML/MD 文件定义
- **热更新**: 修改数据文件后自动重载，无需重启服务器
- **可视化调试**: Web Dashboard 实时查看数据和测试公式
- **安全公式**: 使用 SimpleEval 安全执行字符串公式，支持动态计算

## 🎮 核心战斗机制

| 概念 | 说明 |
|------|------|
| **势 (Momentum)** | 基于观察的优劣势判断，受智(zhi)和觉(jue)影响 |
| **心 (Heart)** | 固定属性，决定在不同"势"下的发挥稳定性 |
| **变 (Variation)** | 招式资源池，消耗由公式动态计算 |
| **进/退 (Stance)** | 招式类型，逆境中使用"进"类招式可磨练剑心 |

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务器

```bash
python run.py
```

或使用 uvicorn:

```bash
uvicorn app.main:app --reload
```

### 3. 访问界面

- **Dashboard**: http://localhost:8000/dashboard/
- **试玩界面**: http://localhost:8000/dashboard/gameplay.html
- **API 文档**: http://localhost:8000/docs

## 📁 目录结构

```
/SwordHeart_RPG
├── /app                    # 后端核心代码
│   ├── __init__.py
│   ├── main.py            # FastAPI 入口
│   ├── engine.py          # 战斗计算核心
│   ├── loader.py          # YAML/MD 加载器
│   └── watcher.py         # 文件监听器
├── /dashboard             # 前端代码
│   ├── index.html         # 仪表盘
│   └── gameplay.html      # 试玩界面
├── /data                  # 【用户编辑区域】
│   ├── /config
│   │   └── formulas.yaml  # 全局公式配置
│   ├── /characters
│   │   ├── hero.yaml      # 主角
│   │   └── bandit.yaml    # 敌人
│   ├── /skills
│   │   ├── taiji_sword.yaml
│   │   └── basic_punch.yaml
│   └── /story
│       └── chapter1.md
├── requirements.txt
├── run.py                 # 启动脚本
└── README.md
```

## 📝 数据格式示例

### 角色定义 (`/data/characters/*.yaml`)

```yaml
id: "player_01"
name: "李逍遥"
attributes:
  li: 30       # 力：伤害基础
  shen: 40     # 身：闪避与速度
  ti: 50       # 体：生命上限
  zhi: 25      # 智：精密观察
  jue: 60      # 觉：直觉/势判断
  xin: 50      # 心：势的抗性系数
  bian_pool: 10 # 变：变值上限

mastery:
  skill_taiji_guard: 5
  skill_basic_slash: 10
```

### 招式定义 (`/data/skills/*.yaml`)

```yaml
id: "skill_taiji_guard"
name: "揽雀尾"
type: "retreat"  # advance (进), retreat (退), neutral (中)
description: "太极剑法起手式，以静制动。"

cost_formula: "max(1, 4 - (user.attributes.zhi * 0.05) - (mastery * 0.2))"

effects:
  - type: "damage"
    formula: "user.attributes.li * 0.5 + user.attributes.shen * 0.3"
  - type: "buff"
    name: "defense_up"
    value: 20
    duration: 2
```

### 公式配置 (`/data/config/formulas.yaml`)

```yaml
# 观察误差计算
observation_error_formula: >
  max(0.05, 1.0 - (observer.attributes.zhi * 0.01 + observer.attributes.jue * 0.015))

# 势的计算
momentum_formula: >
  (self_obs / max(1, enemy_obs)) - 1

# 实际发挥属性
effective_stat_formula: >
  base_stat * (1 + momentum * (100 / max(1, user.attributes.xin)))
```

## 🔌 API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/data` | GET | 获取所有游戏数据 |
| `/api/data/characters` | GET | 获取所有角色 |
| `/api/data/skills` | GET | 获取所有招式 |
| `/api/data/formulas` | GET | 获取公式配置 |
| `/api/combat/preview` | POST | 战斗预览计算 |
| `/api/combat/simulate_round` | POST | 模拟战斗回合 |
| `/api/formula/test` | POST | 测试公式计算 |
| `/api/reload` | POST | 手动重载数据 |
| `/ws` | WebSocket | 实时数据更新推送 |

## 🛠️ 公式变量说明

在公式中可使用以下变量：

| 变量 | 说明 |
|------|------|
| `user` | 发动者角色对象 |
| `target` | 目标角色对象 |
| `user.attributes.xx` | 发动者属性 |
| `mastery` | 招式熟练度等级 |
| `momentum` | 当前势值 |
| `base_stat` | 基础属性值 |

支持的函数: `max()`, `min()`, `abs()`, `round()`, `int()`, `float()`

## 🎨 Dashboard 功能

### 数据仪表盘
- 左侧资源树：浏览角色、招式、公式、剧情
- 中间查看器：查看选中资源的详细信息
- 右侧公式沙盒：实时测试战斗计算

### 试玩界面
- 选择对战双方角色
- 实时显示势的变化
- 招式卡片显示动态消耗
- 战斗日志详细记录

## 📜 License

MIT License