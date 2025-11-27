"""
剑之心 (SwordHeart) - FastAPI 主入口 v2.1
修复交替选招机制，严格控制行动顺序
"""

import asyncio
import logging
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
from datetime import datetime

import yaml
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .loader import GAME_DATA, load_all_data, DATA_DIR, get_character, get_skill
from .engine import (
    combat_engine, CombatantState, ReadLevel, RoundPhase,
    MomentumState, ObservationResult  # 新增这两个
)
from .watcher import async_watcher, file_watcher

# ============================================================
# 配置参数
# ============================================================
APP_TITLE = "剑之心 (SwordHeart)"
APP_VERSION = "2.1.0"
APP_DESCRIPTION = "数据驱动的中式武侠 RPG 引擎"
HOST = "0.0.0.0"
PORT = 8000
DEBUG = True
LOG_LEVEL = logging.INFO

BASE_DIR = Path(__file__).parent.parent
DASHBOARD_DIR = BASE_DIR / "dashboard"

# ============================================================
# 日志配置
# ============================================================
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("SwordHeart.API")


# ============================================================
# Pydantic 模型
# ============================================================
class InitCombatRequest(BaseModel):
    player_id: str
    enemy_id: str


class SelectMoveRequest(BaseModel):
    skill_id: str
    actor: str  # "player" or "enemy"
    current_actor: str  # 前端认为的当前行动者
    player_state: Dict[str, Any]
    enemy_state: Dict[str, Any]


class ConfirmMovesRequest(BaseModel):
    actor: str  # "player" or "enemy"
    current_actor: str  # 前端认为的当前行动者
    player_state: Dict[str, Any]
    enemy_state: Dict[str, Any]


class ReadMoveRequest(BaseModel):
    observer_id: str
    target_id: str
    skill_id: str
    observer_state: Optional[Dict[str, Any]] = None


class ExecuteJudgmentRequest(BaseModel):
    player_id: str
    enemy_id: str
    player_state: Dict[str, Any]
    enemy_state: Dict[str, Any]


class SaveFileRequest(BaseModel):
    file_type: str
    file_id: str
    content: str


# ============================================================
# 文件查找辅助函数
# ============================================================
def find_character_file(char_id: str) -> Optional[Path]:
    """根据角色ID查找对应的YAML文件"""
    char_dir = DATA_DIR / "characters"
    if not char_dir.exists():
        return None
    
    # 先尝试直接匹配文件名
    direct_path = char_dir / f"{char_id}.yaml"
    if direct_path.exists():
        return direct_path
    
    # 遍历所有yaml文件，检查内部ID
    for file_path in char_dir.glob("*.yaml"):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
                if isinstance(data, dict) and data.get('id') == char_id:
                    return file_path
        except Exception:
            continue
    
    return None


def find_skill_file(skill_id: str) -> Optional[tuple]:
    """
    根据招式ID查找对应的YAML文件
    返回 (文件路径, 是否列表格式, 列表中的索引)
    """
    skill_dir = DATA_DIR / "skills"
    if not skill_dir.exists():
        return None
    
    # 先尝试直接匹配文件名
    direct_path = skill_dir / f"{skill_id}.yaml"
    if direct_path.exists():
        return (direct_path, False, -1)
    
    # 遍历所有yaml文件
    for file_path in skill_dir.glob("*.yaml"):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
                
                if isinstance(data, list):
                    # 列表格式，查找匹配的招式
                    for idx, skill in enumerate(data):
                        if isinstance(skill, dict) and skill.get('id') == skill_id:
                            return (file_path, True, idx)
                elif isinstance(data, dict) and data.get('id') == skill_id:
                    return (file_path, False, -1)
        except Exception:
            continue
    
    return None


# ============================================================
# WebSocket 连接管理
# ============================================================
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket 连接建立，当前连接数: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket 连接断开，当前连接数: {len(self.active_connections)}")
    
    async def broadcast(self, message: Dict[str, Any]):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            if conn in self.active_connections:
                self.active_connections.remove(conn)


manager = ConnectionManager()


# ============================================================
# 应用生命周期
# ============================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 60)
    logger.info(f"{APP_TITLE} v{APP_VERSION} 启动中...")
    logger.info("=" * 60)
    
    load_all_data()
    await async_watcher.start()
    asyncio.create_task(broadcast_changes())
    
    logger.info(f"服务已启动: http://localhost:{PORT}")
    logger.info(f"Dashboard: http://localhost:{PORT}/dashboard/")
    logger.info(f"API 文档: http://localhost:{PORT}/docs")
    
    yield
    
    logger.info("服务关闭中...")
    await async_watcher.stop()
    logger.info("服务已关闭")


async def broadcast_changes():
    while True:
        try:
            change_info = await async_watcher.wait_for_change(timeout=1.0)
            if change_info:
                await manager.broadcast({
                    "type": "data_reload",
                    "data": change_info
                })
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"广播变更失败: {e}")


# ============================================================
# FastAPI 应用
# ============================================================
app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if DASHBOARD_DIR.exists():
    app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")


# ============================================================
# 数据接口
# ============================================================
@app.get("/api/data")
async def get_all_data():
    return {
        "success": True,
        "data": GAME_DATA.to_dict(),
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/data/characters")
async def get_characters():
    return {
        "success": True,
        "data": {k: v.to_dict() for k, v in GAME_DATA.characters.items()}
    }


@app.get("/api/data/characters/{char_id}")
async def get_character_api(char_id: str):
    char = GAME_DATA.characters.get(char_id)
    if not char:
        raise HTTPException(status_code=404, detail=f"角色不存在: {char_id}")
    return {"success": True, "data": char.to_dict()}


@app.get("/api/data/skills")
async def get_skills():
    return {
        "success": True,
        "data": {k: v.to_dict() for k, v in GAME_DATA.skills.items()}
    }


@app.get("/api/data/skills/{skill_id}")
async def get_skill_api(skill_id: str):
    skill = GAME_DATA.skills.get(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail=f"招式不存在: {skill_id}")
    return {"success": True, "data": skill.to_dict()}


@app.get("/api/data/formulas")
async def get_formulas():
    return {
        "success": True,
        "data": GAME_DATA.formulas.to_dict() if GAME_DATA.formulas else {}
    }


@app.get("/api/data/stories")
async def get_stories():
    return {"success": True, "data": GAME_DATA.stories}


# ============================================================
# 文件编辑接口 - 修复版
# ============================================================
@app.get("/api/file/{file_type}/{file_id}")
async def get_file_content(file_type: str, file_id: str):
    """获取文件原始内容 - 修复版，支持ID查找"""
    try:
        if file_type == "character":
            file_path = find_character_file(file_id)
            if not file_path:
                raise HTTPException(status_code=404, detail=f"角色文件不存在: {file_id}")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "path": str(file_path),
                "filename": file_path.name,
                "file_id": file_path.stem
            }
        
        elif file_type == "skill":
            result = find_skill_file(file_id)
            if not result:
                raise HTTPException(status_code=404, detail=f"招式文件不存在: {file_id}")
            
            file_path, is_list, idx = result
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "path": str(file_path),
                "filename": file_path.name,
                "file_id": file_path.stem,
                "is_list": is_list,
                "skill_index": idx
            }
        
        elif file_type == "formula":
            file_path = DATA_DIR / "config" / "formulas.yaml"
            if not file_path.exists():
                raise HTTPException(status_code=404, detail="公式配置文件不存在")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "path": str(file_path),
                "filename": file_path.name
            }
        
        elif file_type == "story":
            file_path = DATA_DIR / "story" / f"{file_id}.md"
            if not file_path.exists():
                raise HTTPException(status_code=404, detail=f"剧情文件不存在: {file_id}")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "path": str(file_path),
                "filename": file_path.name
            }
        
        else:
            raise HTTPException(status_code=400, detail=f"未知文件类型: {file_type}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"读取文件失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/save")
async def save_file(request: SaveFileRequest):
    """保存文件内容"""
    try:
        file_type = request.file_type
        file_id = request.file_id
        content = request.content
        
        # 确定文件路径
        if file_type == "character":
            # 先查找已存在的文件
            existing = find_character_file(file_id)
            if existing:
                file_path = existing
            else:
                file_path = DATA_DIR / "characters" / f"{file_id}.yaml"
        
        elif file_type == "skill":
            result = find_skill_file(file_id)
            if result:
                file_path = result[0]
            else:
                file_path = DATA_DIR / "skills" / f"{file_id}.yaml"
        
        elif file_type == "formula":
            file_path = DATA_DIR / "config" / "formulas.yaml"
        
        elif file_type == "story":
            file_path = DATA_DIR / "story" / f"{file_id}.md"
        
        else:
            raise HTTPException(status_code=400, detail=f"未知文件类型: {file_type}")
        
        # 验证YAML格式
        if file_type != "story":
            try:
                yaml.safe_load(content)
            except yaml.YAMLError as e:
                raise HTTPException(status_code=400, detail=f"YAML格式错误: {e}")
        
        # 确保目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 写入文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        logger.info(f"文件保存成功: {file_path}")
        
        # 触发热更新
        from .loader import reload_single_file
        reload_single_file(file_path)
        
        return {
            "success": True,
            "message": f"文件保存成功: {file_path.name}",
            "path": str(file_path)
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"保存文件失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/delete/{file_type}/{file_id}")
async def delete_file(file_type: str, file_id: str):
    """删除文件"""
    try:
        if file_type == "character":
            file_path = find_character_file(file_id)
        elif file_type == "skill":
            result = find_skill_file(file_id)
            file_path = result[0] if result else None
        elif file_type == "story":
            file_path = DATA_DIR / "story" / f"{file_id}.md"
            if not file_path.exists():
                file_path = None
        else:
            raise HTTPException(status_code=400, detail=f"不支持删除此类型: {file_type}")
        
        if not file_path or not file_path.exists():
            raise HTTPException(status_code=404, detail=f"文件不存在: {file_id}")
        
        file_path.unlink()
        logger.info(f"文件删除成功: {file_path}")
        
        load_all_data()
        
        return {
            "success": True,
            "message": f"文件删除成功: {file_path.name}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除文件失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# 战斗接口 v2.2 - 适配势与心机制
# ============================================================
@app.post("/api/combat/init")
async def init_combat(request: InitCombatRequest):
    """
    初始化战斗
    新增: 第一回合就计算势
    """
    player_char = get_character(request.player_id)
    enemy_char = get_character(request.enemy_id)
    
    if not player_char:
        raise HTTPException(status_code=404, detail=f"玩家角色不存在: {request.player_id}")
    if not enemy_char:
        raise HTTPException(status_code=404, detail=f"敌人角色不存在: {request.enemy_id}")
    
    player_state = combat_engine.create_combatant_state(player_char)
    enemy_state = combat_engine.create_combatant_state(enemy_char)
    
    # ✨ 新增: 第一回合就进行观察和计算势(传入状态以考虑血气)
    player_obs = combat_engine.observe_enemy(player_char, enemy_char, player_state, enemy_state)
    enemy_obs = combat_engine.observe_enemy(enemy_char, player_char, enemy_state, player_state)
    
    player_state.observation = player_obs
    enemy_state.observation = enemy_obs
    
    player_momentum = combat_engine.calculate_momentum(player_char, player_obs, player_state)
    enemy_momentum = combat_engine.calculate_momentum(enemy_char, enemy_obs, enemy_state)
    
    player_state.momentum_state = player_momentum
    enemy_state.momentum_state = enemy_momentum
    
    # 计算属性分解
    player_breakdown = combat_engine.get_attribute_breakdown(player_char, player_state)
    enemy_breakdown = combat_engine.get_attribute_breakdown(enemy_char, enemy_state)
    
    # 首回合先手判定
    first_actor = combat_engine.determine_first_actor(
        player_state, enemy_state, player_char, enemy_char
    )
    
    player_skills = combat_engine.get_available_skills(player_state, player_char)
    enemy_skills = combat_engine.get_available_skills(enemy_state, enemy_char)
    
    # 生成初始日志
    init_logs = [
        {
            "phase": "start",
            "actor": "系统",
            "action": f"战斗开始! {player_state.name} VS {enemy_state.name}",
            "details": {
                "先手": first_actor == 'player' and player_state.name or enemy_state.name
            }
        },
        {
            "phase": "observation",
            "actor": "系统",
            "action": "双方观察对手",
            "details": {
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
        },
        {
            "phase": "momentum",
            "actor": "系统",
            "action": "势的初始判定",
            "details": {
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
        }
    ]
    
    return {
        "success": True,
        "player": player_state.to_dict(),
        "enemy": enemy_state.to_dict(),
        "player_skills": player_skills,
        "enemy_skills": enemy_skills,
        "player_breakdown": player_breakdown,  # 新增
        "enemy_breakdown": enemy_breakdown,    # 新增
        "current_actor": first_actor,
        "round": 1,
        "phase": "prepare",
        "init_logs": init_logs  # 初始日志
    }


@app.post("/api/combat/select_move")
async def select_move(request: SelectMoveRequest):
    """
    选择招式(真正的交替选招)
    关键:选1招后立即切换行动者
    """
    try:
        from .engine import SelectedMove
        
        actor = request.actor
        current_actor = request.current_actor
        
        # ● 验证:只有当前行动者才能选招
        if actor != current_actor:
            return {
                "success": False,
                "error": f"现在不是你的回合!(当前行动者: {current_actor})",
                "player": request.player_state,
                "enemy": request.enemy_state,
                "current_actor": current_actor
            }
        
        # 重建状态
        player_state = _rebuild_combatant_state(request.player_state)
        enemy_state = _rebuild_combatant_state(request.enemy_state)
        
        # 获取角色和招式
        player_char = get_character(request.player_state['char_id'])
        enemy_char = get_character(request.enemy_state['char_id'])
        
        if actor == "player":
            char = player_char
            state = player_state
        else:
            char = enemy_char
            state = enemy_state
        
        skill = get_skill(request.skill_id)
        
        if not skill:
            raise HTTPException(status_code=404, detail=f"招式不存在: {request.skill_id}")
        
        # 检查是否可以选择
        can_use, reason = combat_engine.can_select_move(state, skill, char)
        if not can_use:
            return {
                "success": False,
                "error": reason,
                "player": player_state.to_dict(),
                "enemy": enemy_state.to_dict(),
                "current_actor": current_actor
            }
        
        # 选择招式
        state, logs = combat_engine.select_move(state, char, skill)
        
        # 更新对应状态
        if actor == "player":
            player_state = state
        else:
            enemy_state = state
        
        # 获取双方可用招式
        player_skills = combat_engine.get_available_skills(player_state, player_char)
        enemy_skills = combat_engine.get_available_skills(enemy_state, enemy_char)
        
        # 计算属性分解
        player_breakdown = combat_engine.get_attribute_breakdown(player_char, player_state)
        enemy_breakdown = combat_engine.get_attribute_breakdown(enemy_char, enemy_state)
        
        # ●●● 关键改动:选招后立即切换行动者
        next_actor = "enemy" if actor == "player" else "player"
        
        # 检查对方是否已经锁定(变值耗尽或已确定)
        opponent_state = enemy_state if actor == "player" else player_state
        if opponent_state.confirmed or opponent_state.bian < 0.5:
            # 对方已锁定,继续当前玩家行动
            next_actor = actor
        
        return {
            "success": True,
            "player": player_state.to_dict(),
            "enemy": enemy_state.to_dict(),
            "player_skills": player_skills,
            "enemy_skills": enemy_skills,
            "player_breakdown": player_breakdown,
            "enemy_breakdown": enemy_breakdown,
            "logs": [log.to_dict() for log in logs],
            "current_actor": next_actor,  # ● 立即切换行动者
            "both_locked": player_state.confirmed and enemy_state.confirmed
        }
    
    except Exception as e:
        logger.error(f"选择招式失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/combat/confirm")
async def confirm_moves(request: ConfirmMovesRequest):
    """
    确定出招(标记不再选招)
    确认后也要切换行动者(除非双方都已确定)
    """
    try:
        actor = request.actor
        current_actor = request.current_actor
        
        # ● 验证:只有当前行动者才能确认
        if actor != current_actor:
            return {
                "success": False,
                "error": f"现在不是你的回合!(当前行动者: {current_actor})",
                "player": request.player_state,
                "enemy": request.enemy_state,
                "current_actor": current_actor
            }
        
        player_state = _rebuild_combatant_state(request.player_state)
        enemy_state = _rebuild_combatant_state(request.enemy_state)
        
        player_char = get_character(request.player_state['char_id'])
        enemy_char = get_character(request.enemy_state['char_id'])
        
        if actor == "player":
            player_state, logs = combat_engine.confirm_moves(player_state)
        else:
            enemy_state, logs = combat_engine.confirm_moves(enemy_state)
        
        # 检查双方是否都已确定
        both_confirmed = player_state.confirmed and enemy_state.confirmed
        
        # 计算属性分解
        player_breakdown = combat_engine.get_attribute_breakdown(player_char, player_state)
        enemy_breakdown = combat_engine.get_attribute_breakdown(enemy_char, enemy_state)
        
        # ● 关键逻辑:确定后切换到对方(除非双方都已确定)
        if both_confirmed:
            next_actor = current_actor  # 双方都确定,保持不变,等待判定
        else:
            next_actor = "enemy" if actor == "player" else "player"
        
        return {
            "success": True,
            "player": player_state.to_dict(),
            "enemy": enemy_state.to_dict(),
            "player_breakdown": player_breakdown,
            "enemy_breakdown": enemy_breakdown,
            "logs": [log.to_dict() for log in logs],
            "both_confirmed": both_confirmed,
            "ready_for_judgment": both_confirmed,
            "current_actor": next_actor  # ● 切换行动者
        }
    
    except Exception as e:
        logger.error(f"确定出招失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/combat/read_move")
async def read_move(request: ReadMoveRequest):
    """读招"""
    observer = get_character(request.observer_id)
    target = get_character(request.target_id)
    skill = get_skill(request.skill_id)
    
    if not all([observer, target, skill]):
        raise HTTPException(status_code=404, detail="角色或招式不存在")
    
    if request.observer_state:
        observer_state = _rebuild_combatant_state(request.observer_state)
    else:
        observer_state = combat_engine.create_combatant_state(observer)
    
    level = combat_engine.calculate_read_level(observer, target, skill, observer_state)
    result = combat_engine.get_visible_move_info(skill, level)
    
    return {
        "success": True,
        "read_result": result.to_dict()
    }


@app.post("/api/combat/judgment")
async def execute_judgment(request: ExecuteJudgmentRequest):
    """
    执行判定阶段
    势会在这里重新计算
    """
    try:
        player_char = get_character(request.player_id)
        enemy_char = get_character(request.enemy_id)
        
        if not player_char or not enemy_char:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        player_state = _rebuild_combatant_state(request.player_state)
        enemy_state = _rebuild_combatant_state(request.enemy_state)
        
        # 执行判定(会重新计算观察和势)
        player_state, enemy_state, logs = combat_engine.execute_judgment(
            player_state, enemy_state, player_char, enemy_char
        )
        
        # 检查战斗结束
        battle_end = False
        winner = None
        if player_state.xue <= 0:
            battle_end = True
            winner = enemy_state.name
        elif enemy_state.xue <= 0:
            battle_end = True
            winner = player_state.name
        
        # 准备下一回合
        next_first_actor = "player"
        if not battle_end:
            # 计算下回合先手
            next_first_actor = combat_engine.determine_first_actor(
                player_state, enemy_state, player_char, enemy_char
            )
            # 重置回合
            player_state = combat_engine.reset_round(player_state)
            enemy_state = combat_engine.reset_round(enemy_state)
        
        player_skills = combat_engine.get_available_skills(player_state, player_char)
        enemy_skills = combat_engine.get_available_skills(enemy_state, enemy_char)
        
        # 计算属性分解
        player_breakdown = combat_engine.get_attribute_breakdown(player_char, player_state)
        enemy_breakdown = combat_engine.get_attribute_breakdown(enemy_char, enemy_state)
        
        return {
            "success": True,
            "player": player_state.to_dict(),
            "enemy": enemy_state.to_dict(),
            "player_skills": player_skills,
            "enemy_skills": enemy_skills,
            "player_breakdown": player_breakdown,
            "enemy_breakdown": enemy_breakdown,
            "logs": [log.to_dict() for log in logs],
            "battle_end": battle_end,
            "winner": winner,
            "next_first_actor": next_first_actor
        }
    
    except Exception as e:
        logger.error(f"判定失败: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

def _rebuild_combatant_state(data: Dict) -> CombatantState:
    """从字典重建战斗状态"""
    from .engine import SelectedMove, MomentumState, ObservationResult
    
    state = CombatantState(**{
        k: v for k, v in data.items()
        if k in ['char_id', 'name', 'xue', 'xue_max', 'qi', 'qi_max', 
                 'bian', 'bian_max', 'confirmed', 'bian_locked', 
                 'initiative', 'charge_bonus', 'xin_growth_pending']
    })
    
    # 重建势状态
    if data.get('momentum_state'):
        mom_data = data['momentum_state']
        state.momentum_state = MomentumState(
            char_name=mom_data['name'],
            raw_momentum=mom_data['raw_momentum'],
            final_modifier=mom_data['final_modifier'],
            xin_effect=mom_data.get('xin_effect', ''),
            is_advantageous=False,
            is_disadvantageous=False,
            is_panicked=False,
            is_enlightened=False
        )
    
    # 重建观察结果
    if data.get('observation'):
        obs_data = data['observation']
        state.observation = ObservationResult(
            observer_name=obs_data.get('observer', ''),
            target_name=obs_data.get('target', ''),
            true_combat_power=obs_data.get('true_power', 0),
            true_li=0, true_shen=0, true_ti=0,
            observed_combat_power=obs_data.get('observed_power', 0),
            observed_li=0, observed_shen=0, observed_ti=0,
            error_rate=obs_data.get('error_rate', 0)
        )
    
    state.selected_moves = []
    state.buffs = data.get('buffs', [])
    state.debuffs = data.get('debuffs', [])
    
    for move_data in data.get('selected_moves', []):
        skill = get_skill(move_data['skill_id'])
        state.selected_moves.append(SelectedMove(
            skill_id=move_data['skill_id'],
            skill_name=move_data['skill_name'],
            skill_type=move_data['skill_type'],
            cost_bian=move_data['cost_bian'],
            cost_qi=move_data['cost_qi'],
            effects=[e.to_dict() if hasattr(e, 'to_dict') else e.__dict__
                     for e in (skill.effects or [])] if skill else [],
            remaining_bian_bonus=move_data.get('remaining_bian_bonus', 0),
            is_final=move_data.get('is_final', False)
        ))
    
    return state

# ============================================================
# 剧情接口
# ============================================================
@app.get("/api/story/parse/{story_id}")
async def parse_story(story_id: str):
    """解析剧情文件"""
    story_content = GAME_DATA.stories.get(story_id)
    if not story_content:
        raise HTTPException(status_code=404, detail=f"剧情不存在: {story_id}")
    
    parsed = _parse_story_markdown(story_content)
    return {
        "success": True,
        "story_id": story_id,
        "scenes": parsed
    }


def _parse_story_markdown(content: str) -> List[Dict]:
    """解析剧情Markdown"""
    scenes = []
    current_scene = None
    current_dialogue = []
    
    lines = content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        if line.startswith('## 场景:') or line.startswith('## 对话:') or line.startswith('## 事件:'):
            if current_scene:
                current_scene['dialogues'] = current_dialogue
                scenes.append(current_scene)
            
            scene_type = line.split(':')[0].replace('## ', '')
            scene_id = line.split(':')[1].strip() if ':' in line else ''
            current_scene = {
                "type": scene_type,
                "id": scene_id,
                "content": [],
                "dialogues": [],
                "choices": []
            }
            current_dialogue = []
        
        elif line.startswith('**描述**:') or line.startswith('**地点**:'):
            key = line.split('**')[1].replace(':', '')
            value = line.split(':')[-1].strip()
            if current_scene:
                current_scene[key.lower()] = value
        
        elif line.startswith('**') and '**:' in line or line.startswith('**') and '** (' in line:
            match = re.match(r'\*\*(.+?)\*\*\s*(?:\((.+?)\))?:', line)
            if match and current_scene:
                speaker = match.group(1)
                emotion = match.group(2) if match.group(2) else None
                i += 1
                if i < len(lines):
                    dialogue_line = lines[i].strip()
                    if dialogue_line.startswith('>'):
                        dialogue_line = dialogue_line[1:].strip()
                    current_dialogue.append({
                        "speaker": speaker,
                        "emotion": emotion,
                        "text": dialogue_line
                    })
        
        elif line.startswith('>') and current_scene:
            text = line[1:].strip()
            if current_dialogue and current_dialogue[-1].get('speaker') in ['旁白', None]:
                current_dialogue[-1]['text'] += ' ' + text
            else:
                current_dialogue.append({
                    "speaker": "旁白",
                    "text": text
                })
        
        elif line.startswith('### 选项') and current_scene:
            i += 1
            while i < len(lines) and lines[i].strip().startswith('-'):
                option_line = lines[i].strip()[1:].strip()
                if '**文本**:' in option_line:
                    option_text = option_line.split('**文本**:')[1].strip().strip('"')
                    choice = {"text": option_text}
                    
                    i += 1
                    while i < len(lines) and lines[i].strip().startswith('-'):
                        prop_line = lines[i].strip()[1:].strip()
                        if '**结果**:' in prop_line:
                            choice['result'] = prop_line.split('**结果**:')[1].strip()
                        elif '**标签要求**:' in prop_line:
                            choice['requires_tag'] = prop_line.split('**标签要求**:')[1].strip()
                        elif '**属性检定**:' in prop_line:
                            choice['check'] = prop_line.split('**属性检定**:')[1].strip()
                        i += 1
                    
                    current_scene['choices'].append(choice)
                    continue
                i += 1
            continue
        
        i += 1
    
    if current_scene:
        current_scene['dialogues'] = current_dialogue
        scenes.append(current_scene)
    
    return scenes


# ============================================================
# 系统接口
# ============================================================
@app.get("/api/status")
async def get_status():
    return {
        "success": True,
        "status": "running",
        "version": APP_VERSION,
        "data_dir": str(DATA_DIR),
        "last_loaded": GAME_DATA.last_loaded.isoformat(),
        "stats": {
            "characters": len(GAME_DATA.characters),
            "skills": len(GAME_DATA.skills),
            "stories": len(GAME_DATA.stories),
            "load_errors": len(GAME_DATA.load_errors)
        }
    }


@app.post("/api/reload")
async def reload_data():
    load_all_data()
    return {
        "success": True,
        "message": "数据重载完成",
        "timestamp": datetime.now().isoformat()
    }


# ============================================================
# WebSocket
# ============================================================
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    await websocket.send_json({
        "type": "connected",
        "message": "WebSocket 连接成功"
    })
    
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ============================================================
# 首页和favicon
# ============================================================
@app.get("/", response_class=HTMLResponse)
async def root():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta http-equiv="refresh" content="0; url=/dashboard/index.html" />
        <title>剑之心 - 跳转中...</title>
    </head>
    <body>
        <p>正在跳转...</p>
    </body>
    </html>
    """


@app.get("/favicon.ico")
async def favicon():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">⚔️</text></svg>'
    return Response(content=svg, media_type="image/svg+xml")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=DEBUG)