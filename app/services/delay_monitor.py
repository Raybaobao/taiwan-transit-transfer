"""
Real-time Delay Monitor Service
即時延遲監控服務 - 處理動態重劃觸發
"""
import asyncio
import threading
from datetime import datetime, time
from typing import Dict, List, Callable, Optional
from dataclasses import dataclass
from app.models import DelayInfo, TrainType
from app.services.tdx_client import get_tdx_client

@dataclass
class DelayAlert:
    """延遲警示"""
    train_number: str
    delay_minutes: int
    severity: str  # 'minor', 'moderate', 'major'
    affected_routes: List[str]  # 受影響的路線ID
    timestamp: datetime
    reason: str

class DelayMonitor:
    """
    即時延遲監控器
    
    功能：
    1. 定期輪詢 TDX API 取得最新延遲資訊
    2. 監控特定路線是否受影響
    3. 觸發路線重新計算
    4. 推送更新至客戶端（透過 WebSocket）
    """
    
    def __init__(self):
        self._delays: Dict[str, DelayInfo] = {}  # train_number -> DelayInfo
        self._listeners: List[Callable] = []     # 回呼函式清單
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._last_update: Optional[datetime] = None
        
        # 延遲閾值
        self.REROUTE_THRESHOLD = 10  # 超過10分鐘觸發重算
        self.ALERT_THRESHOLD = 5     # 超過5分鐘發出警示
        
    def start(self, interval_seconds: int = 60):
        """啟動監控服務"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(
            target=self._monitor_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self._thread.start()
        print(f"Delay Monitor started (interval: {interval_seconds}s)")
    
    def stop(self):
        """停止監控服務"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        print("Delay Monitor stopped")
    
    def _monitor_loop(self, interval: int):
        """監控迴圈（執行緒）"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        while self._running:
            try:
                loop.run_until_complete(self._fetch_and_process_delays())
            except Exception as e:
                print(f"Monitor error: {e}")
            finally:
                asyncio.sleep(interval)
        
        loop.close()
    
    async def _fetch_and_process_delays(self):
        """取得並處理延遲資訊"""
        client = get_tdx_client()
        
        # 取得台鐵與高鐵延遲
        tra_delays = await client.get_tra_live_delays()
        thsr_delays = await client.get_thsr_live_delays()
        
        all_delays = tra_delays + thsr_delays
        
        # 找出新增或變化的延遲
        new_delays = {}
        changed = []
        
        for delay in all_delays:
            key = delay.train_number
            new_delays[key] = delay
            
            # 檢查是否為新延遲或變化
            if key not in self._delays:
                changed.append(delay)
            elif abs(delay.delay_minutes - self._delays[key].delay_minutes) >= 3:
                changed.append(delay)
        
        # 更新延遲資料
        with self._lock:
            self._delays = new_delays
            self._last_update = datetime.now()
        
        # 通知監聽者
        if changed:
            alerts = self._create_alerts(changed)
            self._notify_listeners(alerts)
    
    def _create_alerts(self, changed_delays: List[DelayInfo]) -> List[DelayAlert]:
        """從變化的延遲建立警示"""
        alerts = []
        
        for delay in changed_delays:
            severity = "minor" if delay.delay_minutes <= 3 else \
                     "moderate" if delay.delay_minutes <= 10 else "major"
            
            alert = DelayAlert(
                train_number=delay.train_number,
                delay_minutes=delay.delay_minutes,
                severity=severity,
                affected_routes=[],  # 待實作：關聯受影響路線
                timestamp=datetime.now(),
                reason=delay.reason
            )
            alerts.append(alert)
        
        return alerts
    
    def _notify_listeners(self, alerts: List[DelayAlert]):
        """通知所有監聽者"""
        for listener in self._listeners:
            try:
                listener(alerts)
            except Exception as e:
                print(f"Listener error: {e}")
    
    def add_listener(self, callback: Callable[[List[DelayAlert]], None]):
        """新增監聽者"""
        self._listeners.append(callback)
    
    def remove_listener(self, callback: Callable):
        """移除監聽者"""
        if callback in self._listeners:
            self._listeners.remove(callback)
    
    def get_delay(self, train_number: str) -> Optional[int]:
        """取得特定車次的延遲分鐘數"""
        with self._lock:
            if train_number in self._delays:
                return self._delays[train_number].delay_minutes
        return 0
    
    def get_all_delays(self) -> Dict[str, int]:
        """取得所有延遲資訊"""
        with self._lock:
            return {k: v.delay_minutes for k, v in self._delays.items()}
    
    def get_delays_by_line(self, line: TrainType) -> List[DelayInfo]:
        """依線路取得延遲"""
        with self._lock:
            return [v for v in self._delays.values() if v.train_type == line]
    
    def check_reroute_needed(self, train_number: str) -> bool:
        """檢查是否需要重新計算路線"""
        delay = self.get_delay(train_number)
        return delay is not None and delay >= self.REROUTE_THRESHOLD
    
    def get_status_summary(self) -> dict:
        """取得延遲狀態摘要"""
        with self._lock:
            tra_delays = [d for d in self._delays.values() if d.train_type == TrainType.TRA_LOCAL]
            thsr_delays = [d for d in self._delays.values() if d.train_type == TrainType.THSR]
            
            def summarize(delays):
                if not delays:
                    return {"count": 0, "average": 0, "max": 0, "delayed": 0}
                
                delayed = [d for d in delays if d.delay_minutes > 0]
                return {
                    "count": len(delays),
                    "delayed_count": len(delayed),
                    "average": sum(d.delay_minutes for d in delayed) / max(len(delayed), 1),
                    "max": max((d.delay_minutes for d in delayed), default=0),
                    "status": "warning" if any(d.delay_minutes >= 10 for d in delayed) else "normal"
                }
            
            return {
                "tra": summarize(tra_delays),
                "thsr": summarize(thsr_delays),
                "last_update": self._last_update.isoformat() if self._last_update else None
            }


# 單例實例
_delay_monitor: Optional[DelayMonitor] = None

def get_delay_monitor() -> DelayMonitor:
    """取得延遲監控器實例"""
    global _delay_monitor
    if _delay_monitor is None:
        _delay_monitor = DelayMonitor()
    return _delay_monitor


def trigger_reroute(
    search_id: str,
    affected_trains: List[str],
    current_delays: Dict[str, int]
) -> dict:
    """
    觸發路線重新計算
    
    當收到延遲資訊時，呼叫此函式重新計算受影響的路線
    
    Args:
        search_id: 搜尋請求ID
        affected_trains: 受影響的車次清單
        current_delays: 當前延遲資訊
    
    Returns:
        重新計算後的新路線
    """
    # 這裡應該觸發 Celery 任務或直接呼叫路由引擎
    # 簡化實作：返回提示資訊
    
    reroute_trains = [t for t in affected_trains if current_delays.get(t, 0) >= 10]
    
    return {
        "search_id": search_id,
        "reroute_required": len(reroute_trains) > 0,
        "affected_trains": reroute_trains,
        "message": f"有 {len(reroute_trains)} 個車次延遲超過10分鐘，建議重新搜尋"
    }
