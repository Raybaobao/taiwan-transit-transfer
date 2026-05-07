"""
TDX (Transport Data eXchange) API Client
交通部 TDX 平台 API 客戶端
"""
import os
import httpx
import asyncio
from datetime import datetime, time
from typing import Dict, List, Optional
from app.models import Station, TimetableEntry, Price, DelayInfo, TrainType

class TDXClient:
    """
    TDX API Client
    
    Responsible for:
    1. OAuth2 authentication for Access Token
    2. Cache management
    3. API request handling
    """
    
    BASE_URL = "https://tdx.transportdata.tw/api/basic/v2"
    AUTH_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
    
    # TDX v3 API URLs
    TRA_TIMETABLE_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/TRA/GeneralTrainTimetable"
    THSR_FARE_URL = "https://tdx.transportdata.tw/api/basic/v2/Rail/THSR/Fare"
    TRA_LIVE_BOARD_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/TRA/TrainLiveBoard"
    TRA_STATION_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/TRA/Station"
    THSR_STATION_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/THSR/Station"
    THSR_TIMETABLE_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/THSR/GeneralTrainTimetable"
    THSR_LIVE_BOARD_URL = "https://tdx.transportdata.tw/api/basic/v3/Rail/THSR/LiveTrainDelay"
    
    def __init__(self, client_id: str = None, client_secret: str = None):
        self.client_id = client_id or os.getenv('TDX_CLIENT_ID', '')
        self.client_secret = client_secret or os.getenv('TDX_CLIENT_SECRET', '')
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None
        self._cache: Dict[str, tuple] = {}  # {key: (data, expires_at)}
        
    async def _get_access_token(self) -> str:
        """取得或刷新 Access Token"""
        # 檢查快取
        if (self._access_token and self._token_expires_at and 
            datetime.now() < self._token_expires_at):
            return self._access_token
        
        # 如果沒有憑證，回傳 None（將使用離線資料）
        if not self.client_id or not self.client_secret:
            print("Warning: TDX credentials not configured, using offline data")
            return None
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    self.AUTH_URL,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret
                    },
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                response.raise_for_status()
                data = response.json()
                
                self._access_token = data["access_token"]
                expires_in = data.get("expires_in", 3600)
                self._token_expires_at = datetime.now().timestamp() + expires_in - 300
                
                return self._access_token
            except httpx.HTTPError as e:
                print(f"TDX Auth Error: {e}")
                return None
    
    def _get_cached(self, key: str) -> Optional[any]:
        """取得快取值"""
        if key in self._cache:
            data, expires_at = self._cache[key]
            if datetime.now().timestamp() < expires_at:
                return data
            del self._cache[key]
        return None
    
    def _set_cache(self, key: str, data: any, ttl_seconds: int = 3600):
        """設定快取值"""
        self._cache[key] = (data, datetime.now().timestamp() + ttl_seconds)
    
    async def _request(
        self, 
        url: str, 
        params: Dict = None,
        cache_ttl: int = 300
    ) -> Optional[dict]:
        """發送 API 請求"""
        # 檢查快取
        cache_key = f"{url}:{str(params)}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached
        
        # 取得 token
        token = await self._get_access_token()
        if not token:
            return None
        
        headers = {"Authorization": f"Bearer {token}"}
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(url, params=params, headers=headers)
                response.raise_for_status()
                data = response.json()
                
                # 快取結果
                self._set_cache(cache_key, data, cache_ttl)
                return data
            except httpx.HTTPError as e:
                print(f"TDX API Error: {e}")
                return None
    
    # ========== TRA API ==========
    
    async def get_tra_stations(self) -> List[Station]:
        """取得台鐵車站清單"""
        data = await self._request(
            self.TRA_STATION_URL,
            cache_ttl=86400
        )
        
        if not data:
            return self._get_offline_tra_stations()
        
        stations = []
        for item in data.get('Stations', []):
            station = Station(
                id=f"TRA_{item.get('StationUID', '')}",
                code=item.get('StationCode', ''),
                name_zh=item.get('StationName', {}).get('Zh_tw', ''),
                name_en=item.get('StationName', {}).get('En', ''),
                type=[TrainType.TRA_LOCAL],
                latitude=item.get('StationPosition', {}).get('PositionLat', 0),
                longitude=item.get('StationPosition', {}).get('PositionLon', 0),
                county=item.get('CountyName', ''),
                line=item.get('RouteName', {}).get('Zh_tw', ''),
                mileage=self._estimate_mileage(item.get('StationName', {}).get('Zh_tw', ''))
            )
            stations.append(station)
        
        return stations if stations else self._get_offline_tra_stations()
    
    async def get_tra_timetable(self, date: datetime = None) -> List[TimetableEntry]:
        """取得台鐵班表"""
        if date is None:
            date = datetime.now()
        
        params = {
            "TrainDate": date.strftime('%Y-%m-%d')
        }
        
        data = await self._request(
            self.TRA_TIMETABLE_URL,
            params=params,
            cache_ttl=3600
        )
        
        if not data:
            return []
        
        entries = []
        for item in data.get('TrainTimetables', []):
            train_info = item.get('TrainInfo', {})
            train_number = train_info.get('TrainNo', '')
            train_type = self._parse_tra_train_type(train_info.get('TrainTypeCode', ''))
            
            for stop in item.get('StopTimes', []):
                entry = TimetableEntry(
                    id=f"{train_number}_{stop.get('StationCode', '')}",
                    train_type=train_type,
                    train_number=train_number,
                    station_from=stop.get('StationCode', ''),
                    station_to="",  # Will be set from destination
                    departure_time=self._parse_time(stop.get('DepartureTime', '00:00')),
                    arrival_time=self._parse_time(stop.get('ArrivalTime', '00:00')),
                    duration_minutes=0,
                    days_of_week=[0,1,2,3,4,5,6],
                    running_days=[]
                )
                entries.append(entry)
        
        return entries
    
    async def get_tra_live_board(self) -> List[DelayInfo]:
        """取得台鐵即時列車資訊"""
        data = await self._request(
            self.TRA_LIVE_BOARD_URL,
            cache_ttl=60
        )
        
        if not data:
            return self._get_demo_delays()
        
        delays = []
        for item in data.get('TrainLiveBoard', []):
            delay = DelayInfo(
                station=item.get('StationCode', ''),
                train_number=item.get('TrainNo', ''),
                train_type=TrainType.TRA_LOCAL,
                delay_minutes=int(item.get('DelayTime', 0) or 0),
                reason=item.get('Message', '未知原因'),
                updated_at=datetime.now()
            )
            delays.append(delay)
        
        return delays if delays else self._get_demo_delays()
    
    # ========== THSR API ==========
    
    async def get_thsr_stations(self) -> List[Station]:
        """取得高鐵車站清單"""
        data = await self._request(
            self.THSR_STATION_URL,
            cache_ttl=86400
        )
        
        if not data:
            return self._get_offline_thsr_stations()
        
        stations = []
        for item in data.get('Stations', []):
            station = Station(
                id=f"THSR_{item.get('StationUID', '')}",
                code=item.get('StationCode', ''),
                name_zh=item.get('StationName', {}).get('Zh_tw', ''),
                name_en=item.get('StationName', {}).get('En', ''),
                type=[TrainType.THSR],
                latitude=item.get('StationPosition', {}).get('PositionLat', 0),
                longitude=item.get('StationPosition', {}).get('PositionLon', 0),
                county=item.get('CountyName', ''),
                line="高鐵",
                mileage=self._estimate_mileage(item.get('StationName', {}).get('Zh_tw', ''))
            )
            stations.append(station)
        
        return stations if stations else self._get_offline_thsr_stations()
    
    async def get_thsr_fares(self) -> Dict[tuple, Price]:
        """取得高鐵票價"""
        data = await self._request(
            self.THSR_FARE_URL,
            cache_ttl=86400
        )
        
        if not data:
            return {}
        
        prices = {}
        for item in data.get('Fares', []):
            from_st = f"THSR_{item.get('OriginStationCode', '')}"
            to_st = f"THSR_{item.get('DestinationStationCode', '')}"
            
            price = Price(
                from_station=from_st,
                to_station=to_st,
                train_type=TrainType.THSR,
                base_price=int(item.get('Price', 0))
            )
            prices[(from_st, to_st)] = price
            prices[(to_st, from_st)] = Price(
                from_station=to_st,
                to_station=from_st,
                train_type=TrainType.THSR,
                base_price=int(item.get('Price', 0))
            )
        
        return prices
    
    async def get_thsr_timetable(self, date: datetime = None) -> List[TimetableEntry]:
        """取得高鐵班表"""
        if date is None:
            date = datetime.now()
        
        params = {
            "TrainDate": date.strftime('%Y-%m-%d')
        }
        
        data = await self._request(
            self.THSR_TIMETABLE_URL,
            params=params,
            cache_ttl=3600
        )
        
        if not data:
            return []
        
        entries = []
        for item in data.get('TrainTimetables', []):
            train_info = item.get('TrainInfo', {})
            train_number = train_info.get('TrainNo', '')
            
            for stop in item.get('StopTimes', []):
                entry = TimetableEntry(
                    id=f"{train_number}_{stop.get('StationCode', '')}",
                    train_type=TrainType.THSR,
                    train_number=train_number,
                    station_from=stop.get('StationCode', ''),
                    station_to="",
                    departure_time=self._parse_time(stop.get('DepartureTime', '00:00')),
                    arrival_time=self._parse_time(stop.get('ArrivalTime', '00:00')),
                    duration_minutes=0,
                    days_of_week=[0,1,2,3,4,5,6],
                    running_days=[]
                )
                entries.append(entry)
        
        return entries
    
    async def get_thsr_live_delays(self) -> List[DelayInfo]:
        """取得高鐵即時延遲資訊"""
        data = await self._request(
            self.THSR_LIVE_BOARD_URL,
            cache_ttl=60
        )
        
        if not data:
            return []
        
        delays = []
        for item in data:
            delay = DelayInfo(
                station=item.get('StationCode', ''),
                train_number=item.get('TrainNo', ''),
                train_type=TrainType.THSR,
                delay_minutes=int(item.get('DelayTime', 0) or 0),
                reason=item.get('DelayReason', '未知原因'),
                updated_at=datetime.now()
            )
            delays.append(delay)
        
        return delays
    
    # ========== Helper Methods ==========
    
    def _parse_time(self, time_str: str) -> time:
        """解析時間字串"""
        if not time_str:
            return time(0, 0)
        parts = time_str.split(':')
        return time(int(parts[0]), int(parts[1]))
    
    def _parse_tra_train_type(self, type_code: str) -> TrainType:
        """解析台鐵列車類型"""
        type_map = {
            '1': TrainType.TRA_LOCAL,
            '2': TrainType.TRA_EXPRESS,
            '3': TrainType.TRA_EXPRESS,
            '4': TrainType.TRA_FAST,
            '5': TrainType.TRA_PARKING,
        }
        return type_map.get(type_code, TrainType.TRA_LOCAL)
    
    def _estimate_mileage(self, station_name: str) -> float:
        """估算里程數（用於方向判斷）"""
        mileage_map = {
            "基隆": 0, "八堵": 5, "暖暖": 10, "瑞芳": 19, "貢寮": 29,
            "雙溪": 37, "福隆": 42, "牡丹": 48, "大里": 54, "石城": 59,
            "頭城": 67, "礁溪": 74, "四城": 79, "宜蘭": 86, "羅東": 93,
            "冬山": 99, "蘇澳": 107, "新城": 124, "花蓮": 139, "吉安": 144,
            "南港": 171, "松山": 175, "台北": 181, "萬華": 187,
            "板橋": 195, "樹林": 205, "桃園": 227, "中壢": 239,
            "新竹": 285, "苗栗": 303, "台中": 357, "彰化": 376,
            "斗六": 458, "嘉義": 491, "台南": 556, "高雄": 608,
            "屏東": 621, "潮州": 639, "枋寮": 674,
            "南港": 170, "台北": 180, "板橋": 195, "桃園": 225,
            "新竹": 285, "苗栗": 315, "台中": 350, "彰化": 380,
            "雲林": 410, "嘉義": 440, "台南": 480, "左營": 510,
        }
        return mileage_map.get(station_name, 300)
    
    # ========== Offline Data ==========
    
    def _get_offline_tra_stations(self) -> List[Station]:
        """取得離線台鐵車站資料"""
        stations = []
        station_data = [
            ("1000", "台北", "Taipei", 181),
            ("1030", "板橋", "Banqiao", 195),
            ("1080", "桃園", "Taoyuan", 227),
            ("1130", "新竹", "Hsinchu", 285),
            ("1180", "台中", "Taichung", 357),
            ("1230", "彰化", "Changhua", 376),
            ("1280", "斗六", "Douliu", 458),
            ("1330", "嘉義", "Chiayi", 491),
            ("1380", "台南", "Tainan", 556),
            ("1430", "高雄", "Kaohsiung", 608),
            ("1440", "屏東", "Pingtung", 621),
            ("1450", "潮州", "Chaozhou", 639),
        ]
        
        for code, name_zh, name_en, mileage in station_data:
            station = Station(
                id=f"TRA_{code}",
                code=code,
                name_zh=name_zh,
                name_en=name_en,
                type=[TrainType.TRA_LOCAL],
                latitude=25.0 + mileage * 0.02,
                longitude=121.5,
                county="",
                line="縱貫線",
                mileage=mileage
            )
            stations.append(station)
        
        return stations
    
    def _get_offline_thsr_stations(self) -> List[Station]:
        """取得離線高鐵車站資料"""
        stations = []
        station_data = [
            ("01", "南港", "Nangang", 170),
            ("02", "台北", "Taipei", 180),
            ("03", "板橋", "Banqiao", 195),
            ("04", "桃園", "Taoyuan", 225),
            ("05", "新竹", "Hsinchu", 285),
            ("06", "苗栗", "Miaoli", 315),
            ("07", "台中", "Taichung", 350),
            ("08", "彰化", "Changhua", 380),
            ("09", "雲林", "Yunlin", 410),
            ("10", "嘉義", "Chiayi", 440),
            ("11", "台南", "Tainan", 480),
            ("12", "左營", "Zuoying", 510),
        ]
        
        for code, name_zh, name_en, mileage in station_data:
            station = Station(
                id=f"THSR_{code}",
                code=code,
                name_zh=name_zh,
                name_en=name_en,
                type=[TrainType.THSR],
                latitude=25.0 + mileage * 0.02,
                longitude=121.5,
                county="",
                line="高鐵",
                mileage=mileage
            )
            stations.append(station)
        
        return stations
    
    def _get_demo_delays(self) -> List[DelayInfo]:
        """取得示範用延遲資料"""
        delays = []
        current_time = datetime.now()
        
        demo_delays = [
            ("3127", TrainType.TRA_LOCAL, 5, "號誌故障"),
            ("1252", TrainType.TRA_EXPRESS, 12, "旅客滯留"),
            ("0833", TrainType.THSR, 0, None),
            ("0840", TrainType.THSR, 8, "氣候因素"),
        ]
        
        for train_number, train_type, minutes, reason in demo_delays:
            if minutes > 0:
                delay = DelayInfo(
                    station="",
                    train_number=train_number,
                    train_type=train_type,
                    delay_minutes=minutes,
                    reason=reason or "未知原因",
                    updated_at=current_time
                )
                delays.append(delay)
        
        return delays


# 單例模式
_tdx_client: Optional[TDXClient] = None

def get_tdx_client() -> TDXClient:
    """取得 TDX 客戶端實例"""
    global _tdx_client
    if _tdx_client is None:
        _tdx_client = TDXClient()
    return _tdx_client
