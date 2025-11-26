#!/usr/bin/env python3
"""
剑之心 (SwordHeart) - 启动脚本
直接运行此文件启动服务器，无需命令行参数
"""

# ============================================================
# 配置参数 (在此处修改，无需使用命令行参数)
# ============================================================

# 服务器配置
HOST = "127.0.0.1"      # 监听地址 (0.0.0.0 = 所有接口)
PORT = 8000             # 端口号
DEBUG = True            # 调试模式 (自动重载)

# 日志配置
LOG_LEVEL = "info"      # 日志级别: debug, info, warning, error

# ============================================================
# 启动代码 (通常无需修改)
# ============================================================

import os
import sys
from pathlib import Path

def setup_environment():
    """设置运行环境"""
    # 确保项目根目录在 Python 路径中
    project_root = Path(__file__).parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    # 创建必要的目录结构
    data_dir = project_root / "data"
    dirs_to_create = [
        data_dir / "characters",
        data_dir / "skills",
        data_dir / "config",
        data_dir / "story",
        project_root / "dashboard"
    ]
    
    for dir_path in dirs_to_create:
        dir_path.mkdir(parents=True, exist_ok=True)
    
    return project_root


def print_banner():
    """打印启动横幅"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║     ⚔️  剑之心 (SwordHeart) RPG Engine v2.0  ⚔️              ║
║                                                              ║
║     数据驱动的中式武侠 RPG 引擎                                ║
║     新增：蓄招系统 | 读招系统 | 血/气/变资源                    ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """主函数"""
    import uvicorn
    
    # 设置环境
    project_root = setup_environment()
    
    # 打印横幅
    print_banner()
    
    # 打印启动信息
    print(f"📂 项目目录: {project_root}")
    print(f"🌐 服务地址: http://{HOST}:{PORT}")
    print(f"📊 Dashboard: http://{HOST}:{PORT}/dashboard/")
    print(f"🎮 战斗试玩: http://{HOST}:{PORT}/dashboard/gameplay.html")
    print(f"📜 剧情模式: http://{HOST}:{PORT}/dashboard/story.html")
    print(f"📖 API 文档: http://{HOST}:{PORT}/docs")
    print(f"🔄 调试模式: {'开启' if DEBUG else '关闭'}")
    print()
    print("=" * 60)
    print("v2.0 新特性: 蓄招系统 | 读招等级 | 血/气/变资源")
    print("修改 /data 目录下的 YAML 文件将自动热更新")
    print("按 Ctrl+C 停止服务器")
    print("=" * 60)
    print()
    
    # 启动服务器
    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=DEBUG,
        log_level=LOG_LEVEL
    )


if __name__ == "__main__":
    main()