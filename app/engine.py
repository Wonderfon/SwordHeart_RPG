"""
剑之心 (SwordHeart) - 战斗引擎
实现核心战斗机制：势、心、变、进/退
使用 SimpleEval 安全执行 YAML 中定义的公式
"""

import random
import logging
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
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
RANDOM_SEED = None  # 设置为整数以固定随机数（调试用）

# ============================================================
# 日志配置
# ============================================================
logger = logging.getLogger("SwordHeart.Engine")


# ============================================================
# 战斗状态类
# ============================================================
@dataclass
class CombatantState:
    """战斗者状态"""
    char_id: str
    name: str
    current_hp: int
    max_hp: int
    current_bian: int
    max_bian: int
    momentum: float = 0.0
    buffs: List[Dict[str, Any]] = field(default_factory=list)
    debuffs: List[Dict[str, Any]] = field(default_factory=list)
    xin_growth_pending: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "char_id": self.char_id,
            "name": self.name,
            "current_hp": self.current_hp,
            "max_hp": self.max_hp,
            "current_bian": self.current_bian,
            "max_bian": self.max_bian,
            "momentum": round(self.momentum, 3),
            "buffs": self.buffs,
            "debuffs": self.debuffs,
            "xin_growth_pending": self.xin_growth_pending
        }


@dataclass
class CombatLog:
    """战斗日志条目"""
    round_num: int
    phase: str
    actor: str
    action: str
    details: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "round": self.round_num,
            "phase": self.phase,
            "actor": self.actor,
            "action": self.action,
            "details": self.details
        }


@dataclass
class CombatResult:
    """战斗回合结果"""
    success: bool
    attacker_state: CombatantState
    defender_state: CombatantState
    logs: List[CombatLog]
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "attacker": self.attacker_state.to_dict(),
            "defender": self.defender_state.to_dict(),
            "logs": [log.to_dict() for log in self.logs],
            "error": self.error
        }


# ============================================================
# 公式求值器
# ============================================================
class FormulaEvaluator:
    """
    安全的公式求值器
    使用 SimpleEval 执行 YAML 中定义的数学公式
    """
    
    def __init__(self):
        self.evaluator = EvalWithCompoundTypes()
        # 添加安全的数学函数
        self.evaluator.functions = {
            "max": max,
            "min": min,
            "abs": abs,
            "round": round,
            "int": int,
            "float": float,
        }
    
    def evaluate(self, formula: str, context: Dict[str, Any]) -> Any:
        """
        执行公式计算
        
        Args:
            formula: 公式字符串
            context: 变量上下文（如 user, target, mastery 等）
            
        Returns:
            计算结果
        """
        if not formula:
            return 0
        
        try:
            # 清理公式字符串
            formula = formula.strip()
            
            # 构建命名空间
            names = {}
            for key, value in context.items():
                if isinstance(value, DynamicObject):
                    names[key] = self._dynamic_to_accessor(value)
                else:
                    names[key] = value
            
            self.evaluator.names = names
            result = self.evaluator.eval(formula)
            
            logger.debug(f"公式计算: {formula} = {result}")
            return result
            
        except Exception as e:
            logger.error(f"公式计算错误: {formula}, 错误: {e}")
            raise FormulaError(f"公式计算失败: {formula}", str(e))
    
    def _dynamic_to_accessor(self, obj: DynamicObject) -> Dict[str, Any]:
        """将 DynamicObject 转换为可访问的字典结构"""
        result = {}
        for key, value in obj.__dict__.items():
            if isinstance(value, DynamicObject):
                result[key] = self._dynamic_to_accessor(value)
            else:
                result[key] = value
        return result


class FormulaError(Exception):
    """公式计算错误"""
    def __init__(self, message: str, detail: str = ""):
        self.message = message
        self.detail = detail
        super().__init__(f"{message}: {detail}")


# ============================================================
# 战斗引擎核心
# ============================================================
class CombatEngine:
    """
    战斗引擎核心类
    实现观察、势、变、进退等核心机制
    """
    
    def __init__(self):
        self.evaluator = FormulaEvaluator()
        if RANDOM_SEED is not None:
            random.seed(RANDOM_SEED)
    
    def create_combatant_state(self, char: DynamicObject) -> CombatantState:
        """从角色数据创建战斗状态"""
        combat_state = char.combat_state or DynamicObject()
        attributes = char.attributes or DynamicObject()
        
        return CombatantState(
            char_id=char.id,
            name=char.name,
            current_hp=combat_state.current_hp or int(attributes.ti * 2),
            max_hp=combat_state.max_hp or int(attributes.ti * 2),
            current_bian=combat_state.current_bian or attributes.bian_pool or 10,
            max_bian=attributes.bian_pool or 10,
            momentum=0.0
        )
    
    def calculate_observation_error(self, observer: DynamicObject) -> float:
        """
        计算观察误差
        智(zhi)和觉(jue)越高，误差越小
        """
        formula = get_formula("observation_error_formula")
        if not formula:
            return 0.2  # 默认 20% 误差
        
        context = {"observer": observer}
        try:
            error = self.evaluator.evaluate(formula, context)
            return max(0.05, min(1.0, float(error)))
        except FormulaError:
            return 0.2
    
    def calculate_combat_power(self, char: DynamicObject) -> float:
        """计算角色战斗力"""
        formula = get_formula("combat_power_formula")
        if not formula:
            attrs = char.attributes
            return attrs.li * 1.5 + attrs.shen * 1.2 + attrs.ti * 1.0
        
        context = {"char": char}
        try:
            return float(self.evaluator.evaluate(formula, context))
        except FormulaError:
            return 100.0
    
    def observe_opponent(self, observer: DynamicObject, target: DynamicObject) -> float:
        """
        观察对手战斗力（带误差）
        """
        actual_power = self.calculate_combat_power(target)
        error_margin = self.calculate_observation_error(observer)
        
        # 应用随机误差
        error_factor = 1 + random.uniform(-error_margin, error_margin)
        observed_power = actual_power * error_factor
        
        logger.debug(f"{observer.name} 观察 {target.name}: "
                    f"实际={actual_power:.1f}, 误差={error_margin:.2%}, "
                    f"观察值={observed_power:.1f}")
        
        return observed_power
    
    def calculate_momentum(self, self_obs: float, enemy_obs: float) -> float:
        """
        计算势值
        正值=优势，负值=劣势
        """
        formula = get_formula("momentum_formula")
        if not formula:
            return (self_obs / max(1, enemy_obs)) - 1
        
        context = {
            "self_obs": self_obs,
            "enemy_obs": enemy_obs
        }
        try:
            momentum = self.evaluator.evaluate(formula, context)
            return max(-1.0, min(1.0, float(momentum)))
        except FormulaError:
            return 0.0
    
    def calculate_effective_stat(self, base_stat: float, 
                                  user: DynamicObject, 
                                  momentum: float) -> float:
        """
        计算受势影响后的实际属性
        心(xin)越高，势的波动影响越小
        """
        formula = get_formula("effective_stat_formula")
        if not formula:
            xin = user.attributes.xin or 50
            return base_stat * (1 + momentum * (100 / max(1, xin)))
        
        context = {
            "base_stat": base_stat,
            "user": user,
            "momentum": momentum
        }
        try:
            return float(self.evaluator.evaluate(formula, context))
        except FormulaError:
            return base_stat
    
    def calculate_skill_cost(self, skill: DynamicObject, 
                             user: DynamicObject, 
                             mastery: int) -> float:
        """计算招式变值消耗"""
        formula = skill.cost_formula
        if not formula:
            return 2  # 默认消耗
        
        context = {
            "user": user,
            "mastery": mastery
        }
        try:
            cost = self.evaluator.evaluate(formula, context)
            return max(1, float(cost))  # 最低消耗 1
        except FormulaError:
            return 2
    
    def calculate_damage(self, effect: DynamicObject,
                         user: DynamicObject,
                         target: DynamicObject,
                         momentum: float) -> float:
        """计算伤害"""
        formula = effect.formula if hasattr(effect, 'formula') else None
        if not formula:
            return user.attributes.li * 0.5
        
        # 计算有效属性
        effective_li = self.calculate_effective_stat(
            user.attributes.li, user, momentum
        )
        
        context = {
            "user": user,
            "target": target,
            "momentum": momentum,
            "effective_li": effective_li
        }
        try:
            base_damage = self.evaluator.evaluate(formula, context)
            # 应用势的额外修正
            damage_mod = 1 + (momentum * 0.2)
            return max(0, float(base_damage) * damage_mod)
        except FormulaError:
            return effective_li * 0.5
    
    def simulate_round(self, 
                       attacker_id: str,
                       defender_id: str,
                       skill_id: str,
                       attacker_state: Optional[CombatantState] = None,
                       defender_state: Optional[CombatantState] = None,
                       round_num: int = 1) -> CombatResult:
        """
        模拟一个战斗回合
        
        Args:
            attacker_id: 攻击者角色ID
            defender_id: 防御者角色ID
            skill_id: 使用的招式ID
            attacker_state: 攻击者当前状态（可选）
            defender_state: 防御者当前状态（可选）
            round_num: 当前回合数
            
        Returns:
            CombatResult 战斗结果
        """
        logs = []
        
        # 获取角色数据
        attacker = get_character(attacker_id)
        defender = get_character(defender_id)
        skill = get_skill(skill_id)
        
        if not attacker:
            return CombatResult(
                success=False,
                attacker_state=None,
                defender_state=None,
                logs=logs,
                error=f"找不到攻击者: {attacker_id}"
            )
        
        if not defender:
            return CombatResult(
                success=False,
                attacker_state=None,
                defender_state=None,
                logs=logs,
                error=f"找不到防御者: {defender_id}"
            )
        
        if not skill:
            return CombatResult(
                success=False,
                attacker_state=None,
                defender_state=None,
                logs=logs,
                error=f"找不到招式: {skill_id}"
            )
        
        # 初始化战斗状态
        if attacker_state is None:
            attacker_state = self.create_combatant_state(attacker)
        if defender_state is None:
            defender_state = self.create_combatant_state(defender)
        
        # ========================================
        # 阶段 1: 观察阶段
        # ========================================
        logs.append(CombatLog(
            round_num=round_num,
            phase="observation",
            actor=attacker.name,
            action="观察对手",
            details={}
        ))
        
        # 双方互相观察
        attacker_sees_defender = self.observe_opponent(attacker, defender)
        attacker_sees_self = self.calculate_combat_power(attacker)
        defender_sees_attacker = self.observe_opponent(defender, attacker)
        defender_sees_self = self.calculate_combat_power(defender)
        
        # ========================================
        # 阶段 2: 势的更新
        # ========================================
        attacker_momentum = self.calculate_momentum(
            attacker_sees_self, attacker_sees_defender
        )
        defender_momentum = self.calculate_momentum(
            defender_sees_self, defender_sees_attacker
        )
        
        attacker_state.momentum = attacker_momentum
        defender_state.momentum = defender_momentum
        
        logs.append(CombatLog(
            round_num=round_num,
            phase="momentum",
            actor="系统",
            action="势的变化",
            details={
                f"{attacker.name}的势": round(attacker_momentum, 3),
                f"{defender.name}的势": round(defender_momentum, 3)
            }
        ))
        
        # ========================================
        # 阶段 3: 变值判定
        # ========================================
        mastery = attacker.mastery.get(skill_id, 1) if attacker.mastery else 1
        skill_cost = self.calculate_skill_cost(skill, attacker, mastery)
        
        skill_success = True
        if attacker_state.current_bian < skill_cost:
            skill_success = False
            logs.append(CombatLog(
                round_num=round_num,
                phase="bian_check",
                actor=attacker.name,
                action="变值不足",
                details={
                    "需要": round(skill_cost, 1),
                    "当前": attacker_state.current_bian,
                    "结果": "招式发动失败，改为普通攻击"
                }
            ))
            # 使用普通攻击
            skill = get_skill("skill_basic_slash") or skill
            skill_cost = 1
        else:
            logs.append(CombatLog(
                round_num=round_num,
                phase="bian_check",
                actor=attacker.name,
                action=f"发动【{skill.name}】",
                details={
                    "消耗变值": round(skill_cost, 1),
                    "剩余变值": round(attacker_state.current_bian - skill_cost, 1)
                }
            ))
        
        # 扣除变值
        attacker_state.current_bian = max(0, attacker_state.current_bian - skill_cost)
        
        # ========================================
        # 阶段 4: 效果结算
        # ========================================
        total_damage = 0
        effects_applied = []
        
        for effect in (skill.effects or []):
            effect_type = effect.type if hasattr(effect, 'type') else None
            
            if effect_type == "damage":
                damage = self.calculate_damage(
                    effect, attacker, defender, attacker_momentum
                )
                total_damage += damage
                effects_applied.append({
                    "type": "damage",
                    "name": effect.name or "伤害",
                    "value": round(damage, 1)
                })
                
            elif effect_type == "buff":
                buff = {
                    "name": effect.name,
                    "description": effect.description or "",
                    "value": effect.value or 0,
                    "duration": effect.duration or 1
                }
                attacker_state.buffs.append(buff)
                effects_applied.append({
                    "type": "buff",
                    "name": effect.name,
                    "value": effect.value
                })
                
            elif effect_type == "debuff":
                target_who = effect.target if hasattr(effect, 'target') else "enemy"
                debuff = {
                    "name": effect.name,
                    "description": effect.description or "",
                    "value": effect.value or 0,
                    "duration": effect.duration or 1
                }
                if target_who == "self":
                    attacker_state.debuffs.append(debuff)
                else:
                    defender_state.debuffs.append(debuff)
                effects_applied.append({
                    "type": "debuff",
                    "target": target_who,
                    "name": effect.name
                })
                
            elif effect_type == "heal":
                heal_formula = effect.formula if hasattr(effect, 'formula') else "10"
                try:
                    heal_amount = self.evaluator.evaluate(
                        heal_formula, {"user": attacker}
                    )
                    attacker_state.current_hp = min(
                        attacker_state.max_hp,
                        attacker_state.current_hp + int(heal_amount)
                    )
                    effects_applied.append({
                        "type": "heal",
                        "value": round(heal_amount, 1)
                    })
                except FormulaError:
                    pass
        
        # 应用伤害
        defender_state.current_hp = max(0, defender_state.current_hp - int(total_damage))
        
        logs.append(CombatLog(
            round_num=round_num,
            phase="effect",
            actor=attacker.name,
            action=f"【{skill.name}】命中",
            details={
                "总伤害": round(total_damage, 1),
                "目标剩余HP": defender_state.current_hp,
                "效果": effects_applied
            }
        ))
        
        # ========================================
        # 阶段 5: 心的成长判定
        # ========================================
        xin_threshold = get_formula("xin_growth_threshold") or -0.5
        xin_chance = get_formula("xin_growth_chance") or 0.15
        
        if (attacker_momentum < xin_threshold and 
            skill.type == "advance" and
            random.random() < xin_chance):
            attacker_state.xin_growth_pending = True
            logs.append(CombatLog(
                round_num=round_num,
                phase="xin_growth",
                actor=attacker.name,
                action="磨练剑心",
                details={
                    "说明": "逆境中挺身而出，心性得到磨练",
                    "当前势": round(attacker_momentum, 3)
                }
            ))
        
        # ========================================
        # 阶段 6: 变值恢复
        # ========================================
        bian_recovery_formula = get_formula("bian_recovery_formula")
        if bian_recovery_formula:
            try:
                recovery = self.evaluator.evaluate(
                    bian_recovery_formula, {"user": attacker}
                )
                attacker_state.current_bian = min(
                    attacker_state.max_bian,
                    attacker_state.current_bian + int(recovery)
                )
            except FormulaError:
                pass
        
        return CombatResult(
            success=True,
            attacker_state=attacker_state,
            defender_state=defender_state,
            logs=logs
        )
    
    def preview_combat(self,
                       attacker_id: str,
                       defender_id: str,
                       skill_id: str) -> Dict[str, Any]:
        """
        预览战斗计算结果（不实际执行）
        用于 Dashboard 的公式沙盒
        """
        attacker = get_character(attacker_id)
        defender = get_character(defender_id)
        skill = get_skill(skill_id)
        
        if not all([attacker, defender, skill]):
            return {
                "success": False,
                "error": "角色或招式不存在"
            }
        
        # 观察值
        attacker_sees_defender = self.observe_opponent(attacker, defender)
        attacker_sees_self = self.calculate_combat_power(attacker)
        
        # 势
        momentum = self.calculate_momentum(attacker_sees_self, attacker_sees_defender)
        
        # 变值消耗
        mastery = attacker.mastery.get(skill_id, 1) if attacker.mastery else 1
        skill_cost = self.calculate_skill_cost(skill, attacker, mastery)
        
        # 预估伤害
        estimated_damage = 0
        for effect in (skill.effects or []):
            if hasattr(effect, 'type') and effect.type == "damage":
                estimated_damage += self.calculate_damage(
                    effect, attacker, defender, momentum
                )
        
        return {
            "success": True,
            "attacker": {
                "id": attacker.id,
                "name": attacker.name,
                "combat_power": round(self.calculate_combat_power(attacker), 1),
                "observation_error": f"{self.calculate_observation_error(attacker):.1%}"
            },
            "defender": {
                "id": defender.id,
                "name": defender.name,
                "combat_power": round(self.calculate_combat_power(defender), 1),
                "observed_power": round(attacker_sees_defender, 1)
            },
            "skill": {
                "id": skill.id,
                "name": skill.name,
                "type": skill.type,
                "mastery": mastery,
                "cost": round(skill_cost, 2)
            },
            "calculation": {
                "momentum": round(momentum, 3),
                "momentum_description": "优势" if momentum > 0 else "劣势" if momentum < 0 else "均势",
                "estimated_damage": round(estimated_damage, 1),
                "can_use": attacker.attributes.bian_pool >= skill_cost
            }
        }


# ============================================================
# 全局引擎实例
# ============================================================
combat_engine = CombatEngine()


# ============================================================
# 便捷函数
# ============================================================
def simulate_round(attacker_id: str, defender_id: str, skill_id: str,
                   attacker_state: CombatantState = None,
                   defender_state: CombatantState = None,
                   round_num: int = 1) -> CombatResult:
    """模拟战斗回合的便捷函数"""
    return combat_engine.simulate_round(
        attacker_id, defender_id, skill_id,
        attacker_state, defender_state, round_num
    )


def preview_combat(attacker_id: str, defender_id: str, skill_id: str) -> Dict[str, Any]:
    """预览战斗的便捷函数"""
    return combat_engine.preview_combat(attacker_id, defender_id, skill_id)