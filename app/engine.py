"""
剑之心 (SwordHeart) - 战斗引擎 v2.1
实现交替选招机制、先手判定系统
"""

import random
import math
import logging
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from simpleeval import simple_eval, EvalWithCompoundTypes
from copy import deepcopy

from .loader import (
    GAME_DATA, DynamicObject, 
    get_character, get_skill, get_formula
)

# ============================================================
# 配置参数
# ============================================================
LOG_LEVEL = logging.INFO
RANDOM_SEED = None

# ============================================================
# 日志配置
# ============================================================
logger = logging.getLogger("SwordHeart.Engine")


# ============================================================
# 枚举定义
# ============================================================
class ReadLevel(Enum):
    """读招等级"""
    D = 0
    C = 1
    B = 2
    A = 3
    E = 4


class EffectTiming(Enum):
    """效果时机"""
    INSTANT = "instant"
    PERSISTENT = "persistent"
    CHARGE = "charge"


class RoundPhase(Enum):
    """回合阶段"""
    PREPARE = "prepare"
    JUDGE = "judge"
    END = "end"


# ============================================================
# 数据类
# ============================================================
@dataclass
class SelectedMove:
    """已选招式"""
    skill_id: str
    skill_name: str
    skill_type: str
    cost_bian: float
    cost_qi: float
    effects: List[Dict]
    remaining_bian_bonus: float = 0.0
    is_final: bool = False


@dataclass
class CombatantState:
    """战斗者状态 v2.1"""
    char_id: str
    name: str
    
    # 资源
    xue: int
    xue_max: int
    qi: int
    qi_max: int
    bian: float
    bian_max: float
    
    # 战斗状态
    momentum: float = 0.0
    buffs: List[Dict] = field(default_factory=list)
    debuffs: List[Dict] = field(default_factory=list)
    
    # 本回合选招
    selected_moves: List[SelectedMove] = field(default_factory=list)
    confirmed: bool = False
    bian_locked: bool = False
    
    # 先机值（由上回合最后招式决定）
    # 进=1, 中=0, 退=-1
    initiative: int = 0
    
    # 蓄力状态
    charge_bonus: float = 0.0
    
    # 成长
    xin_growth_pending: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "char_id": self.char_id,
            "name": self.name,
            "xue": self.xue,
            "xue_max": self.xue_max,
            "qi": self.qi,
            "qi_max": self.qi_max,
            "bian": round(self.bian, 2),
            "bian_max": self.bian_max,
            "momentum": round(self.momentum, 3),
            "buffs": self.buffs,
            "debuffs": self.debuffs,
            "selected_moves": [
                {
                    "skill_id": m.skill_id,
                    "skill_name": m.skill_name,
                    "skill_type": m.skill_type,
                    "cost_bian": round(m.cost_bian, 2),
                    "cost_qi": round(m.cost_qi, 2),
                    "remaining_bian_bonus": round(m.remaining_bian_bonus, 2),
                    "is_final": m.is_final
                } for m in self.selected_moves
            ],
            "confirmed": self.confirmed,
            "bian_locked": self.bian_locked,
            "initiative": self.initiative,
            "charge_bonus": self.charge_bonus,
            "xin_growth_pending": self.xin_growth_pending
        }


@dataclass
class ReadMoveResult:
    """读招结果"""
    level: ReadLevel
    visible_type: Optional[str] = None
    visible_name: Optional[str] = None
    visible_description: Optional[str] = None
    visible_effects: List[Dict] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level.name,
            "visible_type": self.visible_type,
            "visible_name": self.visible_name,
            "visible_description": self.visible_description,
            "visible_effects": self.visible_effects
        }


@dataclass
class CombatLog:
    """战斗日志"""
    phase: str
    actor: str
    action: str
    details: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "actor": self.actor,
            "action": self.action,
            "details": self.details
        }


# ============================================================
# 公式求值器
# ============================================================
class FormulaEvaluator:
    """安全的公式求值器"""
    
    def __init__(self):
        self.evaluator = EvalWithCompoundTypes()
        self.evaluator.functions = {
            "max": max,
            "min": min,
            "abs": abs,
            "round": round,
            "int": int,
            "float": float,
            "floor": math.floor,
            "ceil": math.ceil,
        }
    
    def evaluate(self, formula: str, context: Dict[str, Any]) -> Any:
        if not formula:
            return 0
        
        try:
            formula = str(formula).strip()
            
            names = {}
            for key, value in context.items():
                if isinstance(value, DynamicObject):
                    names[key] = self._dynamic_to_accessor(value)
                else:
                    names[key] = value
            
            self.evaluator.names = names
            result = self.evaluator.eval(formula)
            return result
            
        except Exception as e:
            logger.error(f"公式计算错误: {formula}, 错误: {e}")
            return 0
    
    def _dynamic_to_accessor(self, obj: DynamicObject) -> Dict[str, Any]:
        result = {}
        for key, value in obj.__dict__.items():
            if isinstance(value, DynamicObject):
                result[key] = self._dynamic_to_accessor(value)
            else:
                result[key] = value
        return result


# ============================================================
# 战斗引擎核心 v2.1
# ============================================================
class CombatEngine:
    """战斗引擎核心"""
    
    def __init__(self):
        self.evaluator = FormulaEvaluator()
        if RANDOM_SEED is not None:
            random.seed(RANDOM_SEED)
    
    # ----------------------------------------------------------
    # 初始化
    # ----------------------------------------------------------
    def create_combatant_state(self, char: DynamicObject) -> CombatantState:
        """从角色数据创建战斗状态"""
        resources = char.resources or DynamicObject()
        attributes = char.attributes or DynamicObject()
        
        xue_max = resources.xue_max or int(attributes.ti * 2)
        qi_max = resources.qi_max or int(attributes.ti * 2 + (attributes.xin or 0))
        bian_max = resources.bian_max or 10
        
        return CombatantState(
            char_id=char.id,
            name=char.name,
            xue=resources.xue or xue_max,
            xue_max=xue_max,
            qi=resources.qi or qi_max,
            qi_max=qi_max,
            bian=bian_max,
            bian_max=bian_max,
            momentum=0.0,
            initiative=0  # 首回合先机值为0
        )
    
    def reset_round(self, state: CombatantState) -> CombatantState:
        """重置回合状态"""
        # 记录本回合最后招式类型，更新先机值
        if state.selected_moves:
            last_move = state.selected_moves[-1]
            if last_move.skill_type == "advance":
                state.initiative = 1
            elif last_move.skill_type == "retreat":
                state.initiative = -1
            else:
                state.initiative = 0
        
        # 重置变值和选招
        state.bian = state.bian_max
        state.selected_moves = []
        state.confirmed = False
        state.bian_locked = False
        state.charge_bonus = 0.0
        
        # 清理过期buff/debuff
        state.buffs = [b for b in state.buffs if b.get('duration', 0) > 0]
        state.debuffs = [d for d in state.debuffs if d.get('duration', 0) > 0]
        
        return state
    
    # ----------------------------------------------------------
    # 先手判定
    # ----------------------------------------------------------
    def determine_first_actor(self, 
                              player_state: CombatantState,
                              enemy_state: CombatantState,
                              player_char: DynamicObject,
                              enemy_char: DynamicObject) -> str:
        """
        判定谁先手
        规则：
        1. 比较先机值（进=1, 中=0, 退=-1），高者先手
        2. 先机值相等时，比较"身"属性，高者先手
        3. 仍相等时，默认主角先手
        
        返回 "player" 或 "enemy"
        """
        player_initiative = player_state.initiative
        enemy_initiative = enemy_state.initiative
        
        # 1. 比较先机值
        if player_initiative > enemy_initiative:
            return "player"
        elif player_initiative < enemy_initiative:
            return "enemy"
        
        # 2. 先机值相等，比较身属性
        player_shen = player_char.attributes.shen or 0
        enemy_shen = enemy_char.attributes.shen or 0
        
        if player_shen > enemy_shen:
            return "player"
        elif player_shen < enemy_shen:
            return "enemy"
        
        # 3. 仍相等，默认主角先手
        return "player"
    
    # ----------------------------------------------------------
    # 读招系统
    # ----------------------------------------------------------
    def calculate_read_level(self, observer: DynamicObject, 
                             target: DynamicObject,
                             skill: DynamicObject,
                             observer_state: CombatantState) -> ReadLevel:
        """计算读招等级"""
        
        # 检查E级强制效果
        force_level = getattr(skill, 'force_read_level', None)
        if force_level is not None:
            try:
                return ReadLevel(force_level)
            except ValueError:
                pass
        
        # 获取属性
        obs_jue = observer.attributes.jue or 0
        obs_zhi = observer.attributes.zhi or 0
        tgt_shen = target.attributes.shen or 0
        skill_stealth = skill.stealth or 0
        
        # 检查知识tag匹配
        knowledge_bonus = 0
        skill_knowledge_tag = skill.knowledge_tag
        observer_knowledge = observer.knowledge_tags or []
        if skill_knowledge_tag and skill_knowledge_tag in observer_knowledge:
            knowledge_bonus = 1.5
        
        # 检查目标特殊tag
        target_tags = target.tags or []
        stealth_bonus = 0
        if "诡诈" in target_tags:
            stealth_bonus += 0.3
        if "虚实难辨" in target_tags:
            stealth_bonus += 0.4
        
        # 检查观察方buff
        read_buff = 0
        for buff in observer_state.buffs:
            if buff.get('special') == 'read_level_up':
                read_buff += buff.get('value', 0)
        
        # 计算等级分数
        score = (obs_jue * 0.02 + obs_zhi * 0.015) \
                - (tgt_shen * 0.01) \
                - (skill_stealth * 2) \
                - stealth_bonus \
                + knowledge_bonus \
                + read_buff
        
        # 转换为等级
        if score >= 3:
            return ReadLevel.A
        elif score >= 2:
            return ReadLevel.B
        elif score >= 1:
            return ReadLevel.C
        else:
            return ReadLevel.D
    
    def get_visible_move_info(self, skill: DynamicObject, 
                              level: ReadLevel) -> ReadMoveResult:
        """根据读招等级获取可见信息"""
        result = ReadMoveResult(level=level)
        
        if level == ReadLevel.D:
            return result
        
        if level.value >= ReadLevel.C.value:
            result.visible_type = skill.type
        
        if level.value >= ReadLevel.B.value:
            visible_effects = []
            for effect in (skill.effects or []):
                if effect.type in ['buff', 'debuff']:
                    visible_effects.append({
                        "type": effect.type,
                        "name": effect.name,
                        "description": getattr(effect, 'description', '')
                    })
            result.visible_effects = visible_effects
        
        if level.value >= ReadLevel.A.value:
            result.visible_name = skill.name
            result.visible_description = skill.description
            result.visible_effects = [
                {
                    "type": e.type,
                    "name": getattr(e, 'name', ''),
                    "description": getattr(e, 'description', ''),
                    "formula": getattr(e, 'formula', '')
                } for e in (skill.effects or [])
            ]
        
        return result
    
    # ----------------------------------------------------------
    # 蓄招阶段
    # ----------------------------------------------------------
    def calculate_skill_cost(self, skill: DynamicObject, 
                             char: DynamicObject,
                             mastery: int) -> Tuple[float, float]:
        """计算招式消耗"""
        context = {
            "user": char,
            "mastery": mastery
        }
        
        cost_bian = self.evaluator.evaluate(skill.cost_bian or "1", context)
        cost_qi = self.evaluator.evaluate(skill.cost_qi or "0", context)
        
        return max(0.5, float(cost_bian)), max(0, float(cost_qi))
    
    def can_select_move(self, state: CombatantState, 
                        skill: DynamicObject,
                        char: DynamicObject) -> Tuple[bool, str]:
        """检查是否可以选择招式"""
        if state.confirmed:
            return False, "已确定出招"
        
        if state.bian_locked:
            return False, "变招已锁定"
        
        # 处理 mastery
        if hasattr(char, 'mastery') and char.mastery:
            if hasattr(char.mastery, '__dict__'):
                mastery_dict = {k: v for k, v in char.mastery.__dict__.items() if not k.startswith('_')}
            elif isinstance(char.mastery, dict):
                mastery_dict = char.mastery
            else:
                mastery_dict = {}
        else:
            mastery_dict = {}
        
        mastery = mastery_dict.get(skill.id, 1)
        cost_bian, cost_qi = self.calculate_skill_cost(skill, char, mastery)
        
        if state.bian < cost_bian:
            return False, f"变值不足 (需要{cost_bian:.1f}, 当前{state.bian:.1f})"
        
        if state.qi < cost_qi:
            return False, f"气不足 (需要{cost_qi:.0f}, 当前{state.qi:.0f})"
        
        return True, ""
    
    def select_move(self, state: CombatantState,
                    char: DynamicObject,
                    skill: DynamicObject) -> Tuple[CombatantState, List[CombatLog]]:
        """选择招式"""
        logs = []
        
        # 处理 mastery
        if hasattr(char, 'mastery') and char.mastery:
            if hasattr(char.mastery, '__dict__'):
                mastery_dict = {k: v for k, v in char.mastery.__dict__.items() if not k.startswith('_')}
            elif isinstance(char.mastery, dict):
                mastery_dict = char.mastery
            else:
                mastery_dict = {}
        else:
            mastery_dict = {}
        
        mastery = mastery_dict.get(skill.id, 1)
        cost_bian, cost_qi = self.calculate_skill_cost(skill, char, mastery)
        
        # 扣除资源
        state.bian -= cost_bian
        state.qi -= cost_qi
        
        # 创建选招记录
        move = SelectedMove(
            skill_id=skill.id,
            skill_name=skill.name,
            skill_type=skill.type,
            cost_bian=cost_bian,
            cost_qi=cost_qi,
            effects=[e.to_dict() if hasattr(e, 'to_dict') else e.__dict__ 
                     for e in (skill.effects or [])]
        )
        state.selected_moves.append(move)
        
        logs.append(CombatLog(
            phase="select",
            actor=state.name,
            action=f"选择【{skill.name}】",
            details={
                "消耗变值": round(cost_bian, 2),
                "消耗气": round(cost_qi, 0),
                "剩余变值": round(state.bian, 2),
                "剩余气": state.qi
            }
        ))
        
        # 处理 persistent 效果
        for effect in (skill.effects or []):
            timing = getattr(effect, 'timing', 'instant')
            if timing == 'persistent':
                state, effect_logs = self._apply_persistent_effect(
                    state, char, effect
                )
                logs.extend(effect_logs)
        
        # 检查是否锁定变招
        if getattr(skill, 'lock_bian', False):
            state.bian_locked = True
            logs.append(CombatLog(
                phase="select",
                actor=state.name,
                action="变招锁定",
                details={"原因": f"【{skill.name}】效果"}
            ))
        
        return state, logs
    
    def _apply_persistent_effect(self, state: CombatantState,
                                  char: DynamicObject,
                                  effect: DynamicObject) -> Tuple[CombatantState, List[CombatLog]]:
        """应用持续效果"""
        logs = []
        effect_type = effect.type
        
        if effect_type == "buff":
            buff = {
                "name": effect.name,
                "description": getattr(effect, 'description', ''),
                "value": getattr(effect, 'value', 0),
                "duration": getattr(effect, 'duration', 1),
                "special": getattr(effect, 'special', None)
            }
            state.buffs.append(buff)
            logs.append(CombatLog(
                phase="effect",
                actor=state.name,
                action=f"获得增益【{effect.name}】",
                details={"value": buff['value']}
            ))
        
        elif effect_type == "debuff" and getattr(effect, 'target', 'enemy') == 'self':
            debuff = {
                "name": effect.name,
                "description": getattr(effect, 'description', ''),
                "value": getattr(effect, 'value', 0),
                "duration": getattr(effect, 'duration', 1)
            }
            state.debuffs.append(debuff)
        
        elif effect_type == "recover":
            target = getattr(effect, 'target', 'qi')
            formula = getattr(effect, 'formula', '10')
            amount = self.evaluator.evaluate(formula, {"user": char})
            
            if target == 'qi':
                state.qi = min(state.qi_max, state.qi + int(amount))
                logs.append(CombatLog(
                    phase="effect",
                    actor=state.name,
                    action=f"恢复气 +{int(amount)}",
                    details={"当前气": state.qi}
                ))
        
        elif effect_type == "charge":
            bonus = getattr(effect, 'bonus', 0.2)
            state.charge_bonus += bonus
            logs.append(CombatLog(
                phase="effect",
                actor=state.name,
                action=f"蓄力 +{int(bonus*100)}%",
                details={}
            ))
        
        return state, logs
    
    def confirm_moves(self, state: CombatantState) -> Tuple[CombatantState, List[CombatLog]]:
        """确定出招"""
        logs = []
        state.confirmed = True
        
        # 剩余变值加成到最后一个招式
        if state.selected_moves and state.bian > 0:
            bonus_formula = get_formula("remaining_bian_bonus_formula") or "1 + (remaining_bian * 0.05)"
            bonus = self.evaluator.evaluate(bonus_formula, {"remaining_bian": state.bian})
            state.selected_moves[-1].remaining_bian_bonus = bonus
            state.selected_moves[-1].is_final = True
            
            logs.append(CombatLog(
                phase="confirm",
                actor=state.name,
                action="确定出招",
                details={
                    "剩余变值": round(state.bian, 2),
                    "最终招式加成": f"+{int((bonus-1)*100)}%"
                }
            ))
        else:
            logs.append(CombatLog(
                phase="confirm",
                actor=state.name,
                action="确定出招",
                details={}
            ))
        
        return state, logs
    
    # ----------------------------------------------------------
    # 判定阶段
    # ----------------------------------------------------------
    def calculate_momentum(self, observer: DynamicObject,
                          target: DynamicObject) -> float:
        """计算势"""
        error_formula = get_formula("observation_error_formula") or "0.2"
        momentum_formula_str = get_formula("momentum_formula") or "(self_obs / max(1, enemy_obs)) - 1"
        
        error = self.evaluator.evaluate(error_formula, {"observer": observer})
        
        self_power = self._calculate_combat_power(observer)
        target_power = self._calculate_combat_power(target)
        
        observed_target = target_power * (1 + random.uniform(-error, error))
        
        momentum = self.evaluator.evaluate(momentum_formula_str, {
            "self_obs": self_power,
            "enemy_obs": observed_target
        })
        
        return max(-1.0, min(1.0, float(momentum)))
    
    def _calculate_combat_power(self, char: DynamicObject) -> float:
        formula = get_formula("combat_power_formula")
        if formula:
            return float(self.evaluator.evaluate(formula, {"char": char}))
        attrs = char.attributes
        return attrs.li * 1.5 + attrs.shen * 1.2 + attrs.ti * 1.0
    
    def execute_judgment(self, 
                         player_state: CombatantState,
                         enemy_state: CombatantState,
                         player_char: DynamicObject,
                         enemy_char: DynamicObject) -> Tuple[CombatantState, CombatantState, List[CombatLog]]:
        """执行判定阶段"""
        logs = []
        
        # 1. 更新势
        player_state.momentum = self.calculate_momentum(player_char, enemy_char)
        enemy_state.momentum = self.calculate_momentum(enemy_char, player_char)
        
        logs.append(CombatLog(
            phase="momentum",
            actor="系统",
            action="势的变化",
            details={
                f"{player_state.name}": round(player_state.momentum, 3),
                f"{enemy_state.name}": round(enemy_state.momentum, 3)
            }
        ))
        
        # 2. 计算双方防御值
        player_defense = self._calculate_defense(player_state)
        enemy_defense = self._calculate_defense(enemy_state)
        
        # 3. 结算玩家的 instant 效果
        player_total_damage = 0
        for move in player_state.selected_moves:
            damage, effect_logs = self._calculate_move_damage(
                move, player_char, player_state, enemy_defense
            )
            player_total_damage += damage
            logs.extend(effect_logs)
        
        # 4. 结算敌人的 instant 效果
        enemy_total_damage = 0
        for move in enemy_state.selected_moves:
            damage, effect_logs = self._calculate_move_damage(
                move, enemy_char, enemy_state, player_defense
            )
            enemy_total_damage += damage
            logs.extend(effect_logs)
        
        # 5. 应用伤害
        enemy_state.xue = max(0, enemy_state.xue - int(player_total_damage))
        player_state.xue = max(0, player_state.xue - int(enemy_total_damage))
        
        if player_total_damage > 0:
            logs.append(CombatLog(
                phase="damage",
                actor=player_state.name,
                action=f"造成 {int(player_total_damage)} 点伤害",
                details={"目标剩余血": enemy_state.xue}
            ))
        
        if enemy_total_damage > 0:
            logs.append(CombatLog(
                phase="damage",
                actor=enemy_state.name,
                action=f"造成 {int(enemy_total_damage)} 点伤害",
                details={"目标剩余血": player_state.xue}
            ))
        
        # 6. 处理治疗效果
        for move in player_state.selected_moves:
            heal_logs = self._apply_heal_effects(move, player_char, player_state)
            logs.extend(heal_logs)
        
        for move in enemy_state.selected_moves:
            heal_logs = self._apply_heal_effects(move, enemy_char, enemy_state)
            logs.extend(heal_logs)
        
        # 7. Buff/Debuff 持续时间减少
        for buff in player_state.buffs:
            buff['duration'] = buff.get('duration', 1) - 1
        for debuff in player_state.debuffs:
            debuff['duration'] = debuff.get('duration', 1) - 1
        for buff in enemy_state.buffs:
            buff['duration'] = buff.get('duration', 1) - 1
        for debuff in enemy_state.debuffs:
            debuff['duration'] = debuff.get('duration', 1) - 1
        
        # 8. 心的成长判定
        xin_threshold = get_formula("xin_growth_threshold") or -0.5
        xin_chance = get_formula("xin_growth_chance") or 0.15
        
        if player_state.momentum < xin_threshold:
            has_advance = any(m.skill_type == "advance" for m in player_state.selected_moves)
            if has_advance and random.random() < xin_chance:
                player_state.xin_growth_pending = True
                logs.append(CombatLog(
                    phase="growth",
                    actor=player_state.name,
                    action="磨练剑心",
                    details={"说明": "逆境中挺身而出，心性得到磨练"}
                ))
        
        return player_state, enemy_state, logs
    
    def _calculate_defense(self, state: CombatantState) -> float:
        """计算防御值"""
        base_defense = 0
        
        for buff in state.buffs:
            if 'defense' in buff.get('name', '').lower():
                base_defense += buff.get('value', 0)
        
        for move in state.selected_moves:
            if move.skill_type == "retreat":
                base_defense += 10
        
        return base_defense
    
    def _calculate_move_damage(self, move: SelectedMove,
                               char: DynamicObject,
                               state: CombatantState,
                               target_defense: float) -> Tuple[float, List[CombatLog]]:
        """计算招式伤害"""
        logs = []
        total_damage = 0
        
        for effect in move.effects:
            if effect.get('type') == 'damage' and effect.get('timing', 'instant') == 'instant':
                formula = effect.get('formula', '0')
                base_damage = self.evaluator.evaluate(formula, {
                    "user": char,
                    "momentum": state.momentum
                })
                
                if state.charge_bonus > 0:
                    base_damage *= (1 + state.charge_bonus)
                
                if move.remaining_bian_bonus > 0:
                    base_damage *= move.remaining_bian_bonus
                
                effective_formula = get_formula("effective_stat_formula")
                if effective_formula:
                    damage_mod = 1 + state.momentum * 0.2
                    base_damage *= damage_mod
                
                final_damage = max(0, base_damage - target_defense * 0.5)
                total_damage += final_damage
        
        return total_damage, logs
    
    def _apply_heal_effects(self, move: SelectedMove,
                            char: DynamicObject,
                            state: CombatantState) -> List[CombatLog]:
        """应用治疗效果"""
        logs = []
        
        for effect in move.effects:
            if effect.get('type') == 'heal' and effect.get('timing', 'instant') == 'instant':
                formula = effect.get('formula', '0')
                amount = self.evaluator.evaluate(formula, {"user": char})
                
                if effect.get('target') == 'xue':
                    old_xue = state.xue
                    state.xue = min(state.xue_max, state.xue + int(amount))
                    healed = state.xue - old_xue
                    if healed > 0:
                        logs.append(CombatLog(
                            phase="heal",
                            actor=state.name,
                            action=f"恢复 {healed} 点血",
                            details={"当前血": state.xue}
                        ))
        
        return logs
    
    # ----------------------------------------------------------
    # 获取可用招式
    # ----------------------------------------------------------
    def get_available_skills(self, state: CombatantState,
                             char: DynamicObject) -> List[Dict[str, Any]]:
        """获取当前可用的招式列表"""
        available = []
        
        # 处理 mastery
        if hasattr(char, 'mastery') and char.mastery:
            if hasattr(char.mastery, '__dict__'):
                mastery_dict = {k: v for k, v in char.mastery.__dict__.items() if not k.startswith('_')}
            elif isinstance(char.mastery, dict):
                mastery_dict = char.mastery
            else:
                mastery_dict = {}
        else:
            mastery_dict = {}
        
        for skill_id in mastery_dict.keys():
            skill = get_skill(skill_id)
            if skill:
                can_use, reason = self.can_select_move(state, skill, char)
                mastery = mastery_dict.get(skill_id, 1)
                cost_bian, cost_qi = self.calculate_skill_cost(skill, char, mastery)
                
                available.append({
                    "id": skill_id,
                    "name": skill.name,
                    "type": skill.type,
                    "category": skill.category,
                    "description": skill.description,
                    "cost_bian": round(cost_bian, 2),
                    "cost_qi": round(cost_qi, 0),
                    "mastery": mastery,
                    "can_use": can_use,
                    "reason": reason
                })
        
        # 添加通用招式
        for skill_id in ["skill_guard", "skill_meditate", "skill_charge"]:
            if skill_id not in mastery_dict:
                skill = get_skill(skill_id)
                if skill:
                    can_use, reason = self.can_select_move(state, skill, char)
                    cost_bian, cost_qi = self.calculate_skill_cost(skill, char, 1)
                    available.append({
                        "id": skill_id,
                        "name": skill.name,
                        "type": skill.type,
                        "category": skill.category,
                        "description": skill.description,
                        "cost_bian": round(cost_bian, 2),
                        "cost_qi": round(cost_qi, 0),
                        "mastery": 1,
                        "can_use": can_use,
                        "reason": reason
                    })
        
        return available


# ============================================================
# 全局引擎实例
# ============================================================
combat_engine = CombatEngine()