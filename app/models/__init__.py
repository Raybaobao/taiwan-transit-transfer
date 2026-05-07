"""
Data Models for Taiwan Transit System
台灣轉乘系統資料模型
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List
from datetime import datetime, time

class TrainType(Enum):
    """列車類型"""
    THSR = "THSR"              # 高鐵
    TRA_LOCAL = "TRA_LOCAL"    # 台鐵區間車
    TRA_FAST = "TRA_FAST"      # 台鐵快車
    TRA_EXPRESS = "TRA_EXPRESS" # 台鐵自強/莒光
    TRA_PARKING = "TRA_PARKING" # 台鐵區間快車

class PassengerType(Enum):
    """乘客類型"""
    ADULT = "adult"           # 全票
    STUDENT = "student"       # 學生票
    ELDERLY = "elderly"       # 敬老票 (65+)
    DISABLED = "disabled"     # 愛心票
    ROUND_TRIP = "round_trip" # 來回票

class SearchMode(Enum):
    """搜尋模式"""
    ECONOMY = "economy"       # 經濟模式 - 票價優先
    BALANCED = "balanced"     # 平衡模式 - 時間與票價平衡
    EXPRESS = "express"       # 極速模式 - 時間優先
    FEWER_TRANSFERS = "fewer_transfers"  # 少轉乘模式

@dataclass
class Station:
    """車站資料"""
    id: str                          # 唯一識別碼 (e.g., "TRA_1000")
    code: str                        # 車站代碼 (e.g., "1000")
    name_zh: str                     # 中文名稱
    name_en: str                     # 英文名稱
    type: List[TrainType]            # 站點類型 (TRA, THSR, 或兩者)
    latitude: float
    longitude: float
    county: str                      # 所屬縣市
    line: str                         # 所屬線路
    mileage: float                    # 里程數（南北向，相對值）
    transfer_stations: List[str] = field(default_factory=list)  # 可轉乘的其他站
    
    @property
    def is_major_transfer(self) -> bool:
        """是否為主要轉乘站"""
        return len(self.type) > 1 or len(self.transfer_stations) > 0

@dataclass
class TimetableEntry:
    """班表資料"""
    id: str
    train_type: TrainType
    train_number: str                # 列車車次
    station_from: str               # 起始站ID
    station_to: str                 # 終點站ID
    departure_time: time
    arrival_time: time
    duration_minutes: int
    days_of_week: List[int]         # 適用星期 (0=周一)
    running_days: List[str]          # 特定運行日期
    stops: List[str] = field(default_factory=list)  # 途經站清單
    
    def is_available_at(self, check_time: time, check_date: datetime = None) -> bool:
        """檢查班次是否在指定時間可用"""
        # 檢查星期
        if check_date:
            weekday = check_date.weekday()
            if weekday not in self.days_of_week:
                return False
        return True

@dataclass 
class Price:
    """票價資料"""
    from_station: str
    to_station: str
    train_type: TrainType
    base_price: int                 # 全票價格 (元)
    
    def calculate_discounted_price(self, passenger_type: PassengerType) -> int:
        """根據乘客類型計算折扣後票價"""
        from app.core.discount import DiscountCalculator
        return DiscountCalculator.apply_discount(self.base_price, passenger_type, self.train_type)

@dataclass
class DelayInfo:
    """延遲資訊"""
    station: str                     # 車站ID
    train_number: str               # 車次
    train_type: TrainType
    delay_minutes: int              # 延遲分鐘數
    reason: str                     # 延遲原因
    updated_at: datetime
    
    @property
    def severity(self) -> str:
        """延遲嚴重程度"""
        if self.delay_minutes <= 3:
            return "minor"          # 輕微
        elif self.delay_minutes <= 10:
            return "moderate"       # 中度
        else:
            return "major"           # 嚴重

@dataclass
class RouteSegment:
    """路線分段"""
    segment_index: int              # 段落順序
    train_type: TrainType
    train_number: str               # 車次
    from_station: str               # 起站
    to_station: str                 # 訖站
    departure_time: time
    arrival_time: time
    duration_minutes: int
    price: int                      # 該段票價
    platform: Optional[str] = None  # 月台
    delay_minutes: int = 0         # 延遲分鐘
    buffer_minutes: int = 5         # 轉乘緩衝時間
    
    @property
    def display_name(self) -> str:
        """顯示名稱"""
        names = {
            TrainType.THSR: "高鐵",
            TrainType.TRA_LOCAL: "區間車",
            TrainType.TRA_FAST: "區間快車",
            TrainType.TRA_EXPRESS: "自強/莒光"
        }
        return names.get(self.train_type, "列車")

@dataclass
class Route:
    """完整路線"""
    route_id: str
    mode: SearchMode                 # 搜尋模式
    segments: List[RouteSegment]     # 路線分段
    total_time: int                 # 總時間（分鐘）
    total_price: int                # 總票價（元）
    transfer_count: int             # 轉乘次數
    transfer_points: List[str]      # 轉乘站清單
    score: float                    # CP值分數
    is_reverse_route: bool = False  # 是否為繞路方案
    
    def to_dict(self) -> dict:
        """轉換為字典格式"""
        return {
            "id": self.route_id,
            "mode": self.mode.value,
            "segments": [
                {
                    "train_type": s.train_type.value,
                    "train_number": s.train_number,
                    "from_station": s.from_station,
                    "to_station": s.to_station,
                    "departure_time": s.departure_time.strftime("%H:%M"),
                    "arrival_time": s.arrival_time.strftime("%H:%M"),
                    "duration_minutes": s.duration_minutes,
                    "price": s.price,
                    "delay_minutes": s.delay_minutes
                }
                for s in self.segments
            ],
            "total_time": self.total_time,
            "total_price": self.total_price,
            "transfer_count": self.transfer_count,
            "transfer_points": self.transfer_points,
            "score": round(self.score, 1),
            "is_reverse_route": self.is_reverse_route
        }
