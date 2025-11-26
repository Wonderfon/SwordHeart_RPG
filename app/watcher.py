"""
剑之心 (SwordHeart) - 文件监听器
使用 watchdog 库监听 /data 目录变化，实现热更新
"""

import asyncio
import logging
import threading
from pathlib import Path
from typing import Callable, Set, Optional
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import (
    FileSystemEventHandler, 
    FileModifiedEvent,
    FileCreatedEvent,
    FileDeletedEvent
)

from .loader import DATA_DIR, reload_single_file, load_all_data

# ============================================================
# 配置参数
# ============================================================
DEBOUNCE_SECONDS = 0.5  # 防抖延迟（秒）
WATCH_EXTENSIONS = {'.yaml', '.yml', '.md'}  # 监听的文件扩展名
LOG_LEVEL = logging.INFO

# ============================================================
# 日志配置
# ============================================================
logger = logging.getLogger("SwordHeart.Watcher")


# ============================================================
# 文件变更事件处理器
# ============================================================
class DataFileHandler(FileSystemEventHandler):
    """
    数据文件变更事件处理器
    实现防抖机制，避免频繁触发重载
    """
    
    def __init__(self, callback: Optional[Callable[[Path, str], None]] = None):
        """
        Args:
            callback: 文件变更回调函数，参数为 (文件路径, 事件类型)
        """
        super().__init__()
        self.callback = callback
        self.pending_changes: Set[Path] = set()
        self.debounce_timer: Optional[threading.Timer] = None
        self.lock = threading.Lock()
        self.last_change_time = datetime.now()
        
        # 存储订阅者（用于 WebSocket 推送）
        self.subscribers: Set[Callable] = set()
    
    def add_subscriber(self, callback: Callable):
        """添加变更订阅者"""
        self.subscribers.add(callback)
    
    def remove_subscriber(self, callback: Callable):
        """移除变更订阅者"""
        self.subscribers.discard(callback)
    
    def _should_process(self, path: Path) -> bool:
        """判断文件是否应该被处理"""
        if path.suffix.lower() not in WATCH_EXTENSIONS:
            return False
        if path.name.startswith('.'):
            return False
        if '__pycache__' in str(path):
            return False
        return True
    
    def _schedule_reload(self, file_path: Path, event_type: str):
        """调度重载操作（带防抖）"""
        with self.lock:
            self.pending_changes.add((file_path, event_type))
            
            # 取消之前的定时器
            if self.debounce_timer:
                self.debounce_timer.cancel()
            
            # 创建新的防抖定时器
            self.debounce_timer = threading.Timer(
                DEBOUNCE_SECONDS, 
                self._execute_reload
            )
            self.debounce_timer.start()
    
    def _execute_reload(self):
        """执行实际的重载操作"""
        with self.lock:
            changes = list(self.pending_changes)
            self.pending_changes.clear()
        
        if not changes:
            return
        
        logger.info(f"检测到 {len(changes)} 个文件变更，开始热更新...")
        self.last_change_time = datetime.now()
        
        reload_results = []
        
        for file_path, event_type in changes:
            try:
                if event_type == "deleted":
                    # 文件删除需要完整重载
                    load_all_data()
                    reload_results.append({
                        "file": str(file_path),
                        "event": event_type,
                        "success": True,
                        "message": "完整重载完成"
                    })
                else:
                    # 单文件热更新
                    success = reload_single_file(file_path)
                    reload_results.append({
                        "file": str(file_path),
                        "event": event_type,
                        "success": success,
                        "message": "热更新成功" if success else "热更新失败"
                    })
                    
            except Exception as e:
                logger.error(f"热更新失败 [{file_path}]: {e}")
                reload_results.append({
                    "file": str(file_path),
                    "event": event_type,
                    "success": False,
                    "message": str(e)
                })
        
        # 通知所有订阅者
        change_info = {
            "timestamp": self.last_change_time.isoformat(),
            "changes": reload_results
        }
        
        for subscriber in self.subscribers:
            try:
                subscriber(change_info)
            except Exception as e:
                logger.error(f"通知订阅者失败: {e}")
        
        # 调用外部回调
        if self.callback:
            for file_path, event_type in changes:
                try:
                    self.callback(file_path, event_type)
                except Exception as e:
                    logger.error(f"回调执行失败: {e}")
    
    def on_modified(self, event):
        """文件修改事件"""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self._should_process(path):
            logger.debug(f"文件修改: {path}")
            self._schedule_reload(path, "modified")
    
    def on_created(self, event):
        """文件创建事件"""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self._should_process(path):
            logger.debug(f"文件创建: {path}")
            self._schedule_reload(path, "created")
    
    def on_deleted(self, event):
        """文件删除事件"""
        if event.is_directory:
            return
        path = Path(event.src_path)
        if self._should_process(path):
            logger.debug(f"文件删除: {path}")
            self._schedule_reload(path, "deleted")


# ============================================================
# 文件监听器管理类
# ============================================================
class FileWatcher:
    """
    文件监听器管理类
    """
    
    def __init__(self, data_dir: Path = None):
        self.data_dir = data_dir or DATA_DIR
        self.observer: Optional[Observer] = None
        self.handler = DataFileHandler()
        self.is_running = False
    
    def start(self):
        """启动文件监听"""
        if self.is_running:
            logger.warning("文件监听器已在运行")
            return
        
        if not self.data_dir.exists():
            logger.warning(f"数据目录不存在，创建: {self.data_dir}")
            self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.observer = Observer()
        self.observer.schedule(
            self.handler, 
            str(self.data_dir), 
            recursive=True
        )
        self.observer.start()
        self.is_running = True
        
        logger.info(f"文件监听器已启动，监听目录: {self.data_dir}")
    
    def stop(self):
        """停止文件监听"""
        if not self.is_running:
            return
        
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=5)
            self.observer = None
        
        self.is_running = False
        logger.info("文件监听器已停止")
    
    def add_subscriber(self, callback: Callable):
        """添加变更订阅者"""
        self.handler.add_subscriber(callback)
    
    def remove_subscriber(self, callback: Callable):
        """移除变更订阅者"""
        self.handler.remove_subscriber(callback)
    
    @property
    def last_change_time(self) -> datetime:
        """获取最后变更时间"""
        return self.handler.last_change_time


# ============================================================
# 全局监听器实例
# ============================================================
file_watcher = FileWatcher()


# ============================================================
# 异步包装器（用于 FastAPI）
# ============================================================
class AsyncFileWatcher:
    """
    异步文件监听器包装
    提供 async/await 接口
    """
    
    def __init__(self):
        self.watcher = file_watcher
        self.change_queue: asyncio.Queue = None
        self._loop: asyncio.AbstractEventLoop = None
    
    async def start(self):
        """异步启动监听"""
        self._loop = asyncio.get_running_loop()
        self.change_queue = asyncio.Queue()
        
        def on_change(change_info):
            if self._loop and self.change_queue:
                self._loop.call_soon_threadsafe(
                    self.change_queue.put_nowait,
                    change_info
                )
        
        self.watcher.add_subscriber(on_change)
        self.watcher.start()
    
    async def stop(self):
        """异步停止监听"""
        self.watcher.stop()
    
    async def wait_for_change(self, timeout: float = None):
        """
        等待下一个文件变更
        
        Args:
            timeout: 超时时间（秒）
            
        Returns:
            变更信息字典，超时返回 None
        """
        try:
            if timeout:
                return await asyncio.wait_for(
                    self.change_queue.get(),
                    timeout=timeout
                )
            else:
                return await self.change_queue.get()
        except asyncio.TimeoutError:
            return None


# ============================================================
# 全局异步监听器实例
# ============================================================
async_watcher = AsyncFileWatcher()


# ============================================================
# 主函数（独立运行测试）
# ============================================================
if __name__ == "__main__":
    import time
    
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("=" * 60)
    print("剑之心 (SwordHeart) - 文件监听器测试")
    print("=" * 60)
    print(f"监听目录: {DATA_DIR}")
    print("修改 /data 目录下的文件以测试热更新...")
    print("按 Ctrl+C 退出")
    print("=" * 60)
    
    def on_change(change_info):
        print(f"\n📁 检测到变更:")
        for change in change_info.get("changes", []):
            status = "✅" if change["success"] else "❌"
            print(f"  {status} [{change['event']}] {change['file']}")
    
    watcher = FileWatcher()
    watcher.add_subscriber(on_change)
    
    try:
        watcher.start()
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n停止监听...")
        watcher.stop()
        print("已退出")