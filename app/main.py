"""
剑之心 (SwordHeart) - FastAPI 主入口
提供 REST API 和 WebSocket 实时更新
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 导入内部模块
from .loader import GAME_DATA, load_all_data, DATA_DIR
from .engine import combat_engine, simulate_round, preview_combat, CombatantState
from .watcher import async_watcher, file_watcher

# ============================================================
# 配置参数
# ============================================================
APP_TITLE = "剑之心 (SwordHeart)"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "数据驱动的中式武侠 RPG 引擎"
HOST = "0.0.0.0"
PORT = 8000
DEBUG = True
LOG_LEVEL = logging.INFO

# 路径配置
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
# Pydantic 模型（请求/响应）
# ============================================================
class CombatPreviewRequest(BaseModel):
    """战斗预览请求"""
    attacker_id: str
    defender_id: str
    skill_id: str


class SimulateRoundRequest(BaseModel):
    """战斗回合模拟请求"""
    attacker_id: str
    defender_id: str
    skill_id: str
    round_num: int = 1
    attacker_state: Optional[Dict[str, Any]] = None
    defender_state: Optional[Dict[str, Any]] = None


class FormulaTestRequest(BaseModel):
    """公式测试请求"""
    formula: str
    context: Dict[str, Any] = {}


# ============================================================
# WebSocket 连接管理
# ============================================================
class ConnectionManager:
    """WebSocket 连接管理器"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket 连接建立，当前连接数: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        logger.info(f"WebSocket 连接断开，当前连接数: {len(self.active_connections)}")
    
    async def broadcast(self, message: Dict[str, Any]):
        """广播消息到所有连接"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        
        for conn in disconnected:
            self.active_connections.remove(conn)


manager = ConnectionManager()


# ============================================================
# 应用生命周期管理
# ============================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动和关闭时的处理"""
    # 启动时
    logger.info("=" * 60)
    logger.info(f"{APP_TITLE} v{APP_VERSION} 启动中...")
    logger.info("=" * 60)
    
    # 加载游戏数据
    load_all_data()
    
    # 启动文件监听
    await async_watcher.start()
    
    # 启动变更广播任务
    asyncio.create_task(broadcast_changes())
    
    logger.info(f"服务已启动: http://localhost:{PORT}")
    logger.info(f"Dashboard: http://localhost:{PORT}/dashboard/")
    logger.info(f"API 文档: http://localhost:{PORT}/docs")
    
    yield
    
    # 关闭时
    logger.info("服务关闭中...")
    await async_watcher.stop()
    logger.info("服务已关闭")


async def broadcast_changes():
    """广播文件变更到 WebSocket 客户端"""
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
# FastAPI 应用实例
# ============================================================
app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 静态文件服务
# ============================================================
if DASHBOARD_DIR.exists():
    app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")


# ============================================================
# API 路由
# ============================================================

# ---------- 数据接口 ----------

@app.get("/api/data")
async def get_all_data():
    """获取所有已加载的游戏数据"""
    return {
        "success": True,
        "data": GAME_DATA.to_dict(),
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/data/characters")
async def get_characters():
    """获取所有角色"""
    return {
        "success": True,
        "data": {k: v.to_dict() for k, v in GAME_DATA.characters.items()}
    }


@app.get("/api/data/characters/{char_id}")
async def get_character(char_id: str):
    """获取指定角色"""
    char = GAME_DATA.characters.get(char_id)
    if not char:
        raise HTTPException(status_code=404, detail=f"角色不存在: {char_id}")
    return {
        "success": True,
        "data": char.to_dict()
    }


@app.get("/api/data/skills")
async def get_skills():
    """获取所有招式"""
    return {
        "success": True,
        "data": {k: v.to_dict() for k, v in GAME_DATA.skills.items()}
    }


@app.get("/api/data/skills/{skill_id}")
async def get_skill(skill_id: str):
    """获取指定招式"""
    skill = GAME_DATA.skills.get(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail=f"招式不存在: {skill_id}")
    return {
        "success": True,
        "data": skill.to_dict()
    }


@app.get("/api/data/formulas")
async def get_formulas():
    """获取所有公式配置"""
    return {
        "success": True,
        "data": GAME_DATA.formulas.to_dict() if GAME_DATA.formulas else {}
    }


@app.get("/api/data/stories")
async def get_stories():
    """获取所有剧情"""
    return {
        "success": True,
        "data": GAME_DATA.stories
    }


@app.get("/api/data/stories/{story_id}")
async def get_story(story_id: str):
    """获取指定剧情"""
    story = GAME_DATA.stories.get(story_id)
    if not story:
        raise HTTPException(status_code=404, detail=f"剧情不存在: {story_id}")
    return {
        "success": True,
        "data": story
    }


# ---------- 战斗接口 ----------

@app.post("/api/combat/preview")
async def combat_preview(request: CombatPreviewRequest):
    """
    战斗预览 - 计算但不执行
    用于 Dashboard 的公式沙盒
    """
    try:
        result = preview_combat(
            request.attacker_id,
            request.defender_id,
            request.skill_id
        )
        return result
    except Exception as e:
        logger.error(f"战斗预览失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/combat/simulate_round")
async def api_simulate_round(request: SimulateRoundRequest):
    """
    模拟一个战斗回合
    """
    try:
        # 构建状态对象
        attacker_state = None
        defender_state = None
        
        if request.attacker_state:
            attacker_state = CombatantState(**request.attacker_state)
        if request.defender_state:
            defender_state = CombatantState(**request.defender_state)
        
        result = simulate_round(
            request.attacker_id,
            request.defender_id,
            request.skill_id,
            attacker_state,
            defender_state,
            request.round_num
        )
        
        return result.to_dict()
        
    except Exception as e:
        logger.error(f"战斗模拟失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/formula/test")
async def test_formula(request: FormulaTestRequest):
    """
    测试公式计算
    """
    try:
        from .engine import FormulaEvaluator
        from .loader import DynamicObject
        
        evaluator = FormulaEvaluator()
        
        # 将上下文中的字典转换为 DynamicObject
        context = {}
        for key, value in request.context.items():
            if isinstance(value, dict):
                context[key] = DynamicObject(value)
            else:
                context[key] = value
        
        result = evaluator.evaluate(request.formula, context)
        
        return {
            "success": True,
            "formula": request.formula,
            "result": result
        }
        
    except Exception as e:
        return {
            "success": False,
            "formula": request.formula,
            "error": str(e)
        }


# ---------- 系统接口 ----------

@app.get("/api/status")
async def get_status():
    """获取系统状态"""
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
        },
        "errors": GAME_DATA.load_errors
    }


@app.post("/api/reload")
async def reload_data():
    """手动触发数据重载"""
    try:
        load_all_data()
        return {
            "success": True,
            "message": "数据重载完成",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------- WebSocket ----------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket 端点
    用于实时推送文件变更通知
    """
    await manager.connect(websocket)
    
    # 发送初始状态
    await websocket.send_json({
        "type": "connected",
        "message": "WebSocket 连接成功",
        "timestamp": datetime.now().isoformat()
    })
    
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_json()
            
            if data.get("type") == "ping":
                await websocket.send_json({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                })
            elif data.get("type") == "get_data":
                await websocket.send_json({
                    "type": "data",
                    "data": GAME_DATA.to_dict()
                })
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ---------- 首页重定向 ----------

@app.get("/", response_class=HTMLResponse)
async def root():
    """根路径重定向到 Dashboard"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta http-equiv="refresh" content="0; url=/dashboard/index.html" />
        <title>剑之心 - 跳转中...</title>
    </head>
    <body>
        <p>正在跳转到 Dashboard...</p>
        <p>如果没有自动跳转，请点击 <a href="/dashboard/index.html">这里</a></p>
    </body>
    </html>
    """


@app.get("/favicon.ico")
async def favicon():
    """返回空的 favicon 避免 404"""
    # 返回一个简单的 SVG 图标
    svg_icon = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
        <text y=".9em" font-size="90">⚔️</text>
    </svg>'''
    from fastapi.responses import Response
    return Response(content=svg_icon, media_type="image/svg+xml")


# ============================================================
# 主函数
# ============================================================
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print(f"{APP_TITLE} v{APP_VERSION}")
    print("=" * 60)
    print(f"启动服务: http://{HOST}:{PORT}")
    print(f"API 文档: http://localhost:{PORT}/docs")
    print("=" * 60)
    
    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=DEBUG
    )