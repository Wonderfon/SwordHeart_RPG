"""
剑之心 (SwordHeart) - 战斗引擎 v2.2
重构势与心机制:
- 势是主观的,每人独立计算
- 心是抗压系数,决定如何处理势的心理压力
- 观察误差影响势判断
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
class ObservationResult:
    """观察结果"""
    observer_name: str
    target_name: str
    
    # 真实属性
    true_combat_power: float
    true_li: int
    true_shen: int
    true_ti: int
    
    # 观察到的属性(带误差)
    observed_combat_power: float
    observed_li: int
    observed_shen: int
    observed_ti: int
    
    # 误差率
    error_rate: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "observer": self.observer_name,
            "target": self.target_name,
            "true_power": round(self.true_combat_power, 1),
            "observed_power": round(self.observed_combat_power, 1),
            "error_rate": round(self.error_rate, 3),
            "details": {
                "真实力": self.true_li,
                "观察力": self.observed_li,
                "真实身": self.true_shen,
                "观察身": self.observed_shen,
            }
        }


@dataclass
class MomentumState:
    """势的状态(主观)"""
    char_name: str
    
    # 势值(-1.0 到 1.0)
    raw_momentum: float
    
    # 心的调节后的修正系数
    final_modifier: float
    
    # 心值影响说明
    xin_effect: str
    
    # 是否触发特殊状态
    is_advantageous: bool  # 优势
    is_disadvantageous: bool  # 劣势
    is_panicked: bool  # 恐慌(低心+大劣势)
    is_enlightened: bool  # 顿悟(高心+大劣势)
    
    def to_dict(self) -> Dict[str, Any]:
        status = "均势"
        if self.is_enlightened:
            status = "【顿悟】逆境激发"
        elif self.is_panicked:
            status = "【恐慌】心理崩溃"
        elif self.is_advantageous:
            status = "优势"
        elif self.is_disadvantageous:
            status = "劣势"
        
        return {
            "name": self.char_name,
            "raw_momentum": round(self.raw_momentum, 3),
            "final_modifier": round(self.final_modifier, 3),
            "status": status,
            "xin_effect": self.xin_effect
        }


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
    """战斗者状态 v2.2"""
    char_id: str
    name: str
    
    # 资源
    xue: int
    xue_max: int
    qi: int
    qi_max: int
    bian: float
    bian_max: float
    
    # 主观势状态
    momentum_state: Optional[MomentumState] = None
    
    # 观察结果(观察到的敌人)
    observation: Optional[ObservationResult] = None
    
    # 战斗状态
    buffs: List[Dict] = field(default_factory=list)
    debuffs: List[Dict] = field(default_factory=list)
    
    # 本回合选招
    selected_moves: List[SelectedMove] = field(default_factory=list)
    confirmed: bool = False
    bian_locked: bool = False
    
    # 先机值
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
            "momentum_state": self.momentum_state.to_dict() if self.momentum_state else None,
            "observation": self.observation.to_dict() if self.observation else None,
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
# 战斗引擎核心 v2.2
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
            initiative=0
        )
    
    def reset_round(self, state: CombatantState) -> CombatantState:
        """重置回合状态"""
        # 记录本回合最后招式类型,更新先机值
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
        规则:
        1. 比较先机值(进=1, 中=0, 退=-1),高者先手
        2. 先机值相等时,比较"身"属性,高者先手
        3. 仍相等时,默认主角先手
        
        返回 "player" 或 "enemy"
        """
        player_initiative = player_state.initiative
        enemy_initiative = enemy_state.initiative
        
        # 1. 比较先机值
        if player_initiative > enemy_initiative:
            return "player"
        elif player_initiative < enemy_initiative:
            return "enemy"
        
        # 2. 先机值相等,比较身属性
        player_shen = player_char.attributes.shen or 0
        enemy_shen = enemy_char.attributes.shen or 0
        
        if player_shen > enemy_shen:
            return "player"
        elif player_shen < enemy_shen:
            return "enemy"
        
        # 3. 仍相等,默认主角先手
        return "player"
    
    # ----------------------------------------------------------
    # 观察系统 (NEW)
    # ----------------------------------------------------------
    def observe_enemy(self, observer: DynamicObject, 
                     target: DynamicObject,
                     observer_state: Optional[CombatantState] = None,
                     target_state: Optional[CombatantState] = None) -> ObservationResult:
        """
        观察敌人,产生带误差的观察结果
        观察误差基于观察者的智和觉
        """
        # 计算观察误差率
        obs_zhi = observer.attributes.zhi or 0
        obs_jue = observer.attributes.jue or 0
        
        # 误差公式: 智和觉越高,误差越小
        error_formula = get_formula("observation_error_formula") or "max(0.05, 1.0 - (observer.attributes.zhi * 0.01 + observer.attributes.jue * 0.015))"
        error_rate = self.evaluator.evaluate(error_formula, {"observer": observer})
        error_rate = max(0.05, min(0.5, float(error_rate)))
        
        # 计算真实战斗力(考虑当前血气状态)
        true_power = self._calculate_combat_power(target, target_state)
        
        # 产生观察误差 (-error_rate 到 +error_rate)
        error_multiplier = 1 + random.uniform(-error_rate, error_rate)
        observed_power = true_power * error_multiplier
        
        # 观察到的属性也带误差
        true_li = target.attributes.li or 0
        true_shen = target.attributes.shen or 0
        true_ti = target.attributes.ti or 0
        
        observed_li = int(true_li * error_multiplier)
        observed_shen = int(true_shen * error_multiplier)
        observed_ti = int(true_ti * error_multiplier)
        
        return ObservationResult(
            observer_name=observer.name,
            target_name=target.name,
            true_combat_power=true_power,
            true_li=true_li,
            true_shen=true_shen,
            true_ti=true_ti,
            observed_combat_power=observed_power,
            observed_li=observed_li,
            observed_shen=observed_shen,
            observed_ti=observed_ti,
            error_rate=error_rate
        )
    
    # ----------------------------------------------------------
    # 势的计算系统 (重构)
    # ----------------------------------------------------------
    def calculate_momentum(self, 
                          observer: DynamicObject,
                          observer_observation: ObservationResult,
                          observer_state: CombatantState) -> MomentumState:
        """
        计算主观势
        关键: 势是基于观察结果计算的,不是真实属性
        """
        # 计算自己的战斗力评估(考虑当前状态)
        self_power = self._calculate_combat_power(observer, observer_state)
        
        # 计算眼中敌人的战斗力(观察值)
        enemy_power_observed = observer_observation.observed_combat_power
        
        # 计算原始势值
        # Raw_Momentum = (自己的战力 / 观察到的敌人战力) - 1
        raw_momentum = (self_power / max(1, enemy_power_observed)) - 1
        raw_momentum = max(-1.0, min(1.0, raw_momentum))
        
        # 获取心值
        xin = observer.attributes.xin or 50
        
        # 根据心值和势值,计算最终修正系数
        final_modifier, xin_effect, flags = self._calculate_xin_momentum_modifier(
            raw_momentum, xin
        )
        
        return MomentumState(
            char_name=observer.name,
            raw_momentum=raw_momentum,
            final_modifier=final_modifier,
            xin_effect=xin_effect,
            is_advantageous=flags['advantageous'],
            is_disadvantageous=flags['disadvantageous'],
            is_panicked=flags['panicked'],
            is_enlightened=flags['enlightened']
        )
    
    def _calculate_xin_momentum_modifier(self, 
                                         raw_momentum: float,
                                         xin: int) -> Tuple[float, str, Dict[str, bool]]:
        """
        根据心值和势值,计算最终修正系数
        
        核心逻辑:
        - 顺境: 低心者骄傲,高心者稳健
        - 逆境: 低心者恐慌,中心者坚韧,高心者顿悟
        
        返回: (修正系数, 说明文本, 状态标志)
        """
        flags = {
            'advantageous': False,
            'disadvantageous': False,
            'panicked': False,
            'enlightened': False
        }
        
        # 定义心值等级
        if xin >= 70:
            xin_level = "宗师"
        elif xin >= 50:
            xin_level = "侠客"
        else:
            xin_level = "凡人"
        
        # Case A: 顺境 (势 > 0)
        if raw_momentum > 0.2:
            flags['advantageous'] = True
            
            if xin_level == "凡人":
                # 低心: 骄傲自大,攻击虚高,防御下降
                final_modifier = raw_momentum * 1.3  # 放大优势
                xin_effect = f"【{xin_level}】顺境骄傲: 攻击提升但易露破绽"
            elif xin_level == "侠客":
                # 中心: 稳扎稳打
                final_modifier = raw_momentum * 0.8
                xin_effect = f"【{xin_level}】稳健发挥: 正常受益于优势"
            else:  # 宗师
                # 高心: 云淡风轻,微量加成
                final_modifier = raw_momentum * 0.6
                xin_effect = f"【{xin_level}】不骄不躁: 优势中保持冷静"
        
        # Case B: 逆境 (势 < -0.2)
        elif raw_momentum < -0.2:
            flags['disadvantageous'] = True
            
            if xin_level == "凡人":
                # 低心: 恐慌,劣势放大
                final_modifier = raw_momentum * 1.5  # 放大负面影响
                xin_effect = f"【{xin_level}】恐慌失措: 劣势被严重放大"
                if raw_momentum < -0.5:
                    flags['panicked'] = True
            elif xin_level == "侠客":
                # 中心: 坚韧,抵御部分压力
                final_modifier = raw_momentum * 0.5
                xin_effect = f"【{xin_level}】坚韧不屈: 抵御心理压力"
            else:  # 宗师
                # 高心: 顿悟/明镜,反转!
                final_modifier = abs(raw_momentum) * 0.3  # 劣势变优势!
                xin_effect = f"【{xin_level}】逆境顿悟: 劣势激发潜能!"
                if raw_momentum < -0.5:
                    flags['enlightened'] = True
        
        # Case C: 均势
        else:
            final_modifier = raw_momentum * 0.3
            xin_effect = f"【{xin_level}】势均力敌: 正常发挥"
        
        return final_modifier, xin_effect, flags
    
    def apply_momentum_to_stats(self, 
                                base_stats: Dict[str, int],
                                momentum_state: MomentumState) -> Dict[str, int]:
        """
        将势的修正应用到属性上
        
        返回最终发挥属性 (Effective Stats)
        """
        modifier = momentum_state.final_modifier
        
        effective_stats = {}
        for stat_name, base_value in base_stats.items():
            # 不同属性受势影响的程度可以不同
            if stat_name == 'li':  # 力量受影响较大
                effective_stats[stat_name] = int(base_value * (1 + modifier))
            elif stat_name == 'shen':  # 身法受影响中等
                effective_stats[stat_name] = int(base_value * (1 + modifier * 0.8))
            elif stat_name == 'ti':  # 体质受影响较小
                effective_stats[stat_name] = int(base_value * (1 + modifier * 0.3))
            else:
                effective_stats[stat_name] = base_value
        
        return effective_stats
    
    def get_attribute_breakdown(self,
                               char: DynamicObject,
                               state: CombatantState) -> Dict[str, Dict[str, int]]:
        """
        获取属性分解
        返回: {
            'li': {'base': 30, 'buff': 5, 'momentum': -3, 'final': 32},
            'shen': {...}
        }
        """
        breakdown = {}
        attrs = ['li', 'shen', 'ti', 'zhi', 'jue', 'xin']
        
        for attr in attrs:
            base_value = getattr(char.attributes, attr, 0)
            
            # 计算buff影响
            buff_modifier = 0
            for buff in state.buffs:
                buff_name = buff.get('name', '').lower()
                if attr in buff_name:  # 简化匹配，可以改进
                    buff_modifier += buff.get('value', 0)
            
            for debuff in state.debuffs:
                debuff_name = debuff.get('name', '').lower()
                if attr in debuff_name:
                    buff_modifier += debuff.get('value', 0)
            
            # 计算势心影响
            momentum_modifier = 0
            if state.momentum_state:
                modifier = state.momentum_state.final_modifier
                if attr == 'li':
                    momentum_modifier = int(base_value * modifier)
                elif attr == 'shen':
                    momentum_modifier = int(base_value * modifier * 0.8)
                elif attr == 'ti':
                    momentum_modifier = int(base_value * modifier * 0.3)
            
            final_value = base_value + buff_modifier + momentum_modifier
            
            breakdown[attr] = {
                'base': base_value,
                'buff': buff_modifier,
                'momentum': momentum_modifier,
                'final': final_value
            }
        
        return breakdown
    
    def _calculate_combat_power(self, char: DynamicObject, 
                                state: Optional[CombatantState] = None) -> float:
        """
        计算战斗力(个性化)
        
        关键改进:
        - 血、气、力、身等都是独立因素
        - 每个因素都有自己的权重
        - 不同角色的权重配置不同
        
        公式: 战力 = 力×w1 + 身×w2 + 体×w3 + 血×w4 + 气×w5 + ...
        """
        # 获取角色的战力权重配置
        weights = getattr(char, 'combat_power_weights', None)
        
        if weights:
            # 使用个性化权重
            if hasattr(weights, '__dict__'):
                weight_dict = weights.__dict__
            elif isinstance(weights, dict):
                weight_dict = weights
            else:
                weight_dict = {}
        else:
            # 默认权重
            weight_dict = {
                'li': 1.5,
                'shen': 1.2,
                'ti': 1.0,
                'zhi': 0.5,
                'jue': 0.5,
                'xin': 0.3,
                'xue': 0.8,  # 当前血量的权重
                'qi': 0.5    # 当前气量的权重
            }
        
        attrs = char.attributes
        power = 0
        
        # 属性贡献
        power += (attrs.li or 0) * weight_dict.get('li', 1.5)
        power += (attrs.shen or 0) * weight_dict.get('shen', 1.2)
        power += (attrs.ti or 0) * weight_dict.get('ti', 1.0)
        power += (attrs.zhi or 0) * weight_dict.get('zhi', 0.5)
        power += (attrs.jue or 0) * weight_dict.get('jue', 0.5)
        power += (attrs.xin or 0) * weight_dict.get('xin', 0.3)
        
        # 资源当前值贡献(关键!)
        if state:
            power += state.xue * weight_dict.get('xue', 0.8)
            power += state.qi * weight_dict.get('qi', 0.5)
        else:
            # 如果没有state,使用最大值
            resources = char.resources or DynamicObject()
            power += (resources.xue_max or 100) * weight_dict.get('xue', 0.8)
            power += (resources.qi_max or 80) * weight_dict.get('qi', 0.5)
        
        return max(1.0, power)
    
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
            action=f"选择「{skill.name}」",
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
                details={"原因": f"「{skill.name}」效果"}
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
                action=f"获得增益「{effect.name}」",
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
    # 判定阶段 (重构)
    # ----------------------------------------------------------
    def execute_judgment(self, 
                         player_state: CombatantState,
                         enemy_state: CombatantState,
                         player_char: DynamicObject,
                         enemy_char: DynamicObject) -> Tuple[CombatantState, CombatantState, List[CombatLog]]:
        """执行判定阶段"""
        logs = []
        
        # 1. 观察阶段 - 双方互相观察(传入当前状态)
        player_obs = self.observe_enemy(player_char, enemy_char, player_state, enemy_state)
        enemy_obs = self.observe_enemy(enemy_char, player_char, enemy_state, player_state)
        
        player_state.observation = player_obs
        enemy_state.observation = enemy_obs
        
        logs.append(CombatLog(
            phase="observation",
            actor="系统",
            action="双方观察对手",
            details={
                f"{player_state.name}观察": {
                    "真实战力": round(player_obs.true_combat_power, 1),
                    "观察战力": round(player_obs.observed_combat_power, 1),
                    "误差": f"{round((player_obs.observed_combat_power/player_obs.true_combat_power - 1)*100, 1)}%"
                },
                f"{enemy_state.name}观察": {
                    "真实战力": round(enemy_obs.true_combat_power, 1),
                    "观察战力": round(enemy_obs.observed_combat_power, 1),
                    "误差": f"{round((enemy_obs.observed_combat_power/enemy_obs.true_combat_power - 1)*100, 1)}%"
                }
            }
        ))
        
        # 2. 计算双方的主观势
        player_momentum = self.calculate_momentum(player_char, player_obs, player_state)
        enemy_momentum = self.calculate_momentum(enemy_char, enemy_obs, enemy_state)
        
        player_state.momentum_state = player_momentum
        enemy_state.momentum_state = enemy_momentum
        
        logs.append(CombatLog(
            phase="momentum",
            actor="系统",
            action="势的变化",
            details={
                f"{player_state.name}": {
                    "原始势": round(player_momentum.raw_momentum, 3),
                    "修正系数": round(player_momentum.final_modifier, 3),
                    "心志效果": player_momentum.xin_effect
                },
                f"{enemy_state.name}": {
                    "原始势": round(enemy_momentum.raw_momentum, 3),
                    "修正系数": round(enemy_momentum.final_modifier, 3),
                    "心志效果": enemy_momentum.xin_effect
                }
            }
        ))
        
        # 3. 应用势的修正到属性
        player_base_stats = {
            'li': player_char.attributes.li,
            'shen': player_char.attributes.shen,
            'ti': player_char.attributes.ti
        }
        player_effective_stats = self.apply_momentum_to_stats(player_base_stats, player_momentum)
        
        enemy_base_stats = {
            'li': enemy_char.attributes.li,
            'shen': enemy_char.attributes.shen,
            'ti': enemy_char.attributes.ti
        }
        enemy_effective_stats = self.apply_momentum_to_stats(enemy_base_stats, enemy_momentum)
        
        logs.append(CombatLog(
            phase="momentum",
            actor="系统",
            action="属性发挥",
            details={
                f"{player_state.name}": {
                    "基础力": player_base_stats['li'],
                    "实际力": player_effective_stats['li'],
                    "变化": f"{player_effective_stats['li'] - player_base_stats['li']:+d}"
                },
                f"{enemy_state.name}": {
                    "基础力": enemy_base_stats['li'],
                    "实际力": enemy_effective_stats['li'],
                    "变化": f"{enemy_effective_stats['li'] - enemy_base_stats['li']:+d}"
                }
            }
        ))
        
        # 4. 计算防御值
        player_defense = self._calculate_defense(player_state)
        enemy_defense = self._calculate_defense(enemy_state)
        
        # 5. 结算玩家的招式伤害(使用effective stats)
        player_total_damage = 0
        for move in player_state.selected_moves:
            damage, effect_logs = self._calculate_move_damage(
                move, player_char, player_state, enemy_defense, player_effective_stats
            )
            player_total_damage += damage
            logs.extend(effect_logs)
        
        # 6. 结算敌人的招式伤害(使用effective stats)
        enemy_total_damage = 0
        for move in enemy_state.selected_moves:
            damage, effect_logs = self._calculate_move_damage(
                move, enemy_char, enemy_state, player_defense, enemy_effective_stats
            )
            enemy_total_damage += damage
            logs.extend(effect_logs)
        
        # 7. 应用伤害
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
        
        # 8. 处理治疗效果
        for move in player_state.selected_moves:
            heal_logs = self._apply_heal_effects(move, player_char, player_state)
            logs.extend(heal_logs)
        
        for move in enemy_state.selected_moves:
            heal_logs = self._apply_heal_effects(move, enemy_char, enemy_state)
            logs.extend(heal_logs)
        
        # 9. Buff/Debuff 持续时间减少
        for buff in player_state.buffs:
            buff['duration'] = buff.get('duration', 1) - 1
        for debuff in player_state.debuffs:
            debuff['duration'] = debuff.get('duration', 1) - 1
        for buff in enemy_state.buffs:
            buff['duration'] = buff.get('duration', 1) - 1
        for debuff in enemy_state.debuffs:
            debuff['duration'] = debuff.get('duration', 1) - 1
        
        # 10. 心的成长判定
        xin_threshold = get_formula("xin_growth_threshold") or -0.5
        xin_chance = get_formula("xin_growth_chance") or 0.15
        xin_amount = get_formula("xin_growth_amount") or 1
        
        if player_state.momentum_state.raw_momentum < xin_threshold:
            has_advance = any(m.skill_type == "advance" for m in player_state.selected_moves)
            if has_advance and random.random() < xin_chance:
                old_xin = player_char.attributes.xin
                player_char.attributes.xin = old_xin + xin_amount
                player_state.xin_growth_pending = True
                logs.append(CombatLog(
                    phase="growth",
                    actor=player_state.name,
                    action="磨练剑心",
                    details={
                        "说明": "逆境中挺身而出,心性得到磨练",
                        "心": f"{old_xin} → {player_char.attributes.xin}"
                    }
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
                               target_defense: float,
                               effective_stats: Dict[str, int]) -> Tuple[float, List[CombatLog]]:
        """计算招式伤害(使用effective stats)"""
        logs = []
        total_damage = 0
        
        for effect in move.effects:
            if effect.get('type') == 'damage' and effect.get('timing', 'instant') == 'instant':
                formula = effect.get('formula', '0')
                
                # 创建一个临时角色对象,使用effective stats
                temp_char_dict = {}
                for key, value in char.__dict__.items():
                    if isinstance(value, DynamicObject):
                        temp_char_dict[key] = value.to_dict() if hasattr(value, 'to_dict') else value.__dict__
                    else:
                        temp_char_dict[key] = value
                
                # 替换属性为effective stats
                if 'attributes' in temp_char_dict:
                    for stat_name, stat_value in effective_stats.items():
                        temp_char_dict['attributes'][stat_name] = stat_value
                
                base_damage = self.evaluator.evaluate(formula, {
                    "user": temp_char_dict,
                    "momentum": state.momentum_state.raw_momentum if state.momentum_state else 0
                })
                
                if state.charge_bonus > 0:
                    base_damage *= (1 + state.charge_bonus)
                
                if move.remaining_bian_bonus > 0:
                    base_damage *= move.remaining_bian_bonus
                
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


# 示例角色YAML配置(添加到文档末尾作为参考):
"""
战力权重配置示例:

# 普通角色(默认)
# 战力 = 力×1.5 + 身×1.2 + 体×1.0 + 智×0.5 + 觉×0.5 + 心×0.3 + 血×0.8 + 气×0.5
combat_power_weights:
  li: 1.5
  shen: 1.2
  ti: 1.0
  zhi: 0.5
  jue: 0.5
  xin: 0.3
  xue: 0.8    # 血量权重(血少直接降低战力)
  qi: 0.5     # 气量权重

# 怕死的角色(血量权重极高)
# 战力 = ... + 血×2.5 + 气×0.4
# 血从100降到50 → 战力直接-125!
combat_power_weights:
  li: 1.5
  shen: 1.2
  ti: 1.0
  zhi: 0.5
  jue: 0.5
  xin: 0.3
  xue: 2.5    # 极高! 血少战力暴跌
  qi: 0.4

# 悍不畏死的角色(血量权重极低)
# 战力 = 力×2.5 + ... + 血×0.05 + 气×0.1
# 血从140降到20 → 战力只-6!
combat_power_weights:
  li: 2.5
  shen: 0.5
  ti: 1.5
  zhi: 0.2
  jue: 0.2
  xin: 1.0
  xue: 0.05   # 极低! 血少几乎不影响
  qi: 0.1

# 依赖内力的角色(气量权重极高)
# 战力 = ... + 血×0.3 + 气×2.0
# 气从150降到50 → 战力直接-200!
combat_power_weights:
  li: 0.8
  shen: 1.2
  ti: 0.8
  zhi: 1.0
  jue: 1.0
  xin: 0.5
  xue: 0.3
  qi: 2.0     # 极高! 气少战力暴跌
"""


# ============================================================
# 全局引擎实例
# ============================================================
combat_engine = CombatEngine()