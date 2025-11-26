# 第一章：初入江湖

---

## 场景: scene_village_entrance

**地点**: 余杭镇外

**描述**:
晨曦初露，薄雾笼罩着余杭镇外的官道。远处传来几声鸡鸣，一个青衫少年正沿着蜿蜒的山路缓步而来。

---

## 对话: dialogue_intro

**旁白**:
> 少年名叫李逍遥，自幼在蜀山习剑，如今学成下山，欲行走江湖，见识这大千世界。

**李逍遥** (thinking):
> 师父说江湖险恶，让我小心行事。不知这余杭镇可有什么有趣的事物？

---

## 事件: event_bandit_encounter

**触发条件**:
```yaml
conditions:
  - type: "location"
    value: "scene_village_entrance"
  - type: "flag"
    name: "first_visit"
    value: true
```

**描述**:
突然，路旁的树丛中窜出几个黑衣大汉，为首一人手持开山斧，恶狠狠地拦住了去路。

**黑风寨喽啰**:
> 此路是我开，此树是我栽！要想从此过，留下买路财！

**选项**:

### 选项 A: 战斗
- **文本**: "在下身无分文，还请让条路。"（拔剑准备战斗）
- **结果**: `trigger: combat_bandit_01`
- **标签要求**: 无

### 选项 B: 智取
- **文本**: "这位好汉，在下蜀山弟子，不如交个朋友？"
- **结果**: `trigger: dialogue_negotiate`
- **标签要求**: `["蜀山弟子"]`
- **属性检定**: `zhi >= 20`

### 选项 C: 逃跑
- **文本**: "好汉饶命！"（转身就跑）
- **结果**: `trigger: scene_escape`
- **属性检定**: `shen >= 35`

---

## 战斗: combat_bandit_01

**敌人**: 
- enemy_bandit_01

**战斗描述**:
> 山贼见少年不识抬举，怒喝一声，挥斧便砍！

**胜利后果**:
```yaml
on_victory:
  - type: "dialogue"
    target: "dialogue_victory"
  - type: "set_flag"
    name: "defeated_first_bandit"
    value: true
  - type: "give_item"
    item: "碎银五两"
  - type: "give_exp"
    amount: 50
```

**失败后果**:
```yaml
on_defeat:
  - type: "dialogue"
    target: "dialogue_defeat"
  - type: "scene_change"
    target: "scene_village_inn"
  - type: "set_hp"
    value: 1
```

---

## 对话: dialogue_victory

**旁白**:
> 山贼被打得落花流水，抱头鼠窜。

**黑风寨喽啰** (defeated):
> 好...好厉害！大侠饶命！

**李逍遥**:
> 滚！日后若再为非作歹，定不轻饶！

**获得物品提示**:
> 🎁 获得了「碎银五两」

---

## 对话: dialogue_negotiate

**黑风寨喽啰** (surprised):
> 蜀山？那个蜀山？！

**李逍遥** (confident):
> 正是。蜀山御剑门下，李逍遥。

**黑风寨喽啰** (scared):
> 原...原来是蜀山高人！小的有眼不识泰山，这就让路，这就让路！

**旁白**:
> 几个山贼互相看了一眼，灰溜溜地退回了树林。

```yaml
on_complete:
  - type: "set_flag"
    name: "intimidated_bandits"
    value: true
  - type: "add_tag"
    tag: "江湖初闯"
```

---

## 场景: scene_village_inn

**地点**: 余杭镇·悦来客栈

**描述**:
悦来客栈是余杭镇最大的客栈，人来人往，热闹非凡。店小二殷勤地招呼着客人。

**后续章节**: `chapter2.md`