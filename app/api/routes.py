"""
API Routes for Transit Router
API 路由端點
"""
import asyncio
from flask import Blueprint, request, jsonify
from datetime import datetime, time, timedelta
from typing import Dict, List
import uuid

from app.models import Station, TimetableEntry, Route, RouteSegment, TrainType, SearchMode, PassengerType, Price
from app.services.tdx_client import get_tdx_client
from app.services.delay_monitor import get_delay_monitor
from app.services.cache_service import get_cache_service, generate_cache_key
from app.core.dijkstra import DijkstraRouter
from app.core.discount import DiscountCalculator

api_bp = Blueprint('api', __name__)

# 全域資料
_STATIONS: Dict[str, Station] = {}
_TIMETABLES: Dict[str, List[TimetableEntry]] = {}
_PRICES: Dict[tuple, Price] = {}
_delays: Dict[str, int] = {}

def _parse_time(time_str: str) -> time:
    """Parse time string to time object"""
    parts = time_str.split(':')
    return time(int(parts[0]), int(parts[1]))

def _calculate_arrival_time(dep: str, dur: int) -> time:
    """Calculate arrival time from departure time and duration"""
    dep_parts = dep.split(':')
    dep_hours = int(dep_parts[0])
    dep_mins = int(dep_parts[1])
    total_mins = dep_hours * 60 + dep_mins + dur
    return time((total_mins // 60) % 24, total_mins % 60)

def _init_data():
    """初始化資料"""
    global _STATIONS, _TIMETABLES, _PRICES
    
    if not _STATIONS:
        client = get_tdx_client()
        
        # 嘗試從 TDX API 取得資料
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # 取得車站
            tra_stations = loop.run_until_complete(client.get_tra_stations())
            thsr_stations = loop.run_until_complete(client.get_thsr_stations())
            
            if tra_stations:
                _STATIONS = {s.id: s for s in tra_stations}
            if thsr_stations:
                _STATIONS.update({s.id: s for s in thsr_stations})
            
            # 取得票價
            thsr_prices = loop.run_until_complete(client.get_thsr_fares())
            if thsr_prices:
                _PRICES = thsr_prices
            
            loop.close()
        except Exception as e:
            print(f"TDX API Error: {e}")
        
        # 如果沒有從 API 取得資料，使用離線資料
        if not _STATIONS:
            _STATIONS = {s.id: s for s in client._get_offline_tra_stations()}
            _STATIONS.update({s.id: s for s in client._get_offline_thsr_stations()})
        
        # 建立班表資料
        _TIMETABLES = _generate_demo_timetable()
        _PRICES = _generate_prices()


def _generate_demo_timetable() -> Dict[str, List[TimetableEntry]]:
    """產生更完整的示範用班表"""
    timetable = {}
    
    # ========== 台鐵班次 (台北-高雄) ==========
    # 台鐵區間車 - 每30分鐘一班
    for hour in range(6, 23):
        for minute in [0, 30]:
            dep_time = f"{hour:02d}:{minute:02d}"
            train_no = f"3{hour:02d}{minute:02d}"
            
            # 台北 -> 板橋
            entries = [
                ("3120", "TRA_1000", "TRA_1030", dep_time, 12),
                ("3121", "TRA_1030", "TRA_1080", dep_time, 25),
                ("3122", "TRA_1080", "TRA_1130", dep_time, 30),
                ("3123", "TRA_1130", "TRA_1180", dep_time, 50),
                ("3124", "TRA_1180", "TRA_1230", dep_time, 20),
                ("3125", "TRA_1230", "TRA_1280", dep_time, 40),
                ("3126", "TRA_1280", "TRA_1330", dep_time, 25),
                ("3127", "TRA_1330", "TRA_1380", dep_time, 45),
                ("3128", "TRA_1380", "TRA_1430", dep_time, 35),
            ]
            
            for train_no, from_st, to_st, dep, dur in entries:
                key = f"{from_st}_departures"
                if key not in timetable:
                    timetable[key] = []
                
                entry = TimetableEntry(
                    id=f"{train_no}_{from_st}",
                    train_type=TrainType.TRA_LOCAL,
                    train_number=train_no,
                    station_from=from_st,
                    station_to=to_st,
                    departure_time=_parse_time(dep),
                    arrival_time=_calculate_arrival_time(dep, dur),
                    duration_minutes=dur,
                    days_of_week=[0,1,2,3,4,5,6],
                    running_days=[]
                )
                timetable[key].append(entry)
    
    # 台鐵自強號 - 每2小時一班
    for hour in range(6, 22, 2):
        for minute in [0]:
            dep_time = f"{hour:02d}:{minute:02d}"
            train_no = f"1{hour:02d}0"
            
            entries = [
                ("1201", "TRA_1000", "TRA_1430", dep_time, 180),
            ]
            
            for train_no, from_st, to_st, dep, dur in entries:
                key = f"{from_st}_departures"
                if key not in timetable:
                    timetable[key] = []
                
                entry = TimetableEntry(
                    id=f"{train_no}_{from_st}",
                    train_type=TrainType.TRA_EXPRESS,
                    train_number=train_no,
                    station_from=from_st,
                    station_to=to_st,
                    departure_time=_parse_time(dep),
                    arrival_time=_calculate_arrival_time(dep, dur),
                    duration_minutes=dur,
                    days_of_week=[0,1,2,3,4,5,6],
                    running_days=[]
                )
                timetable[key].append(entry)
    
    # ========== 高鐵班次 ==========
    # 高鐵 - 每30分鐘一班
    for hour in range(6, 23):
        for minute in [0, 30]:
            dep_time = f"{hour:02d}:{minute:02d}"
            train_no = f"08{hour:02d}{minute:02d}"
            
            entries = [
                ("0830", "THSR_02", "THSR_07", dep_time, 60),
                ("0831", "THSR_02", "THSR_12", dep_time, 90),
                ("0832", "THSR_07", "THSR_12", dep_time, 45),
                ("0833", "THSR_12", "THSR_02", dep_time, 90),
                ("0834", "THSR_07", "THSR_02", dep_time, 60),
            ]
            
            for train_no, from_st, to_st, dep, dur in entries:
                key = f"{from_st}_departures"
                if key not in timetable:
                    timetable[key] = []
                
                entry = TimetableEntry(
                    id=f"{train_no}_{from_st}",
                    train_type=TrainType.THSR,
                    train_number=train_no,
                    station_from=from_st,
                    station_to=to_st,
                    departure_time=_parse_time(dep),
                    arrival_time=_calculate_arrival_time(dep, dur),
                    duration_minutes=dur,
                    days_of_week=[0,1,2,3,4,5,6],
                    running_days=[]
                )
                timetable[key].append(entry)
    
    return timetable


def _generate_prices() -> Dict[tuple, Price]:
    """產生票價資料"""
    prices = {}
    
    # 台鐵票價（根據里程計算）
    tra_prices = [
        ("TRA_1000", "TRA_1030", 40),  # 台北-板橋
        ("TRA_1000", "TRA_1080", 85),  # 台北-桃園
        ("TRA_1000", "TRA_1130", 160), # 台北-新竹
        ("TRA_1000", "TRA_1180", 280), # 台北-台中
        ("TRA_1000", "TRA_1230", 330), # 台北-彰化
        ("TRA_1000", "TRA_1280", 420), # 台北-斗六
        ("TRA_1000", "TRA_1330", 470), # 台北-嘉義
        ("TRA_1000", "TRA_1380", 610), # 台北-台南
        ("TRA_1000", "TRA_1430", 730), # 台北-高雄
        ("TRA_1180", "TRA_1430", 420), # 台中-高雄
        ("TRA_1380", "TRA_1430", 130), # 台南-高雄
    ]
    
    for from_id, to_id, price in tra_prices:
        prices[(from_id, to_id)] = Price(
            from_station=from_id,
            to_station=to_id,
            train_type=TrainType.TRA_LOCAL,
            base_price=price
        )
        prices[(to_id, from_id)] = Price(
            from_station=to_id,
            to_station=from_id,
            train_type=TrainType.TRA_LOCAL,
            base_price=price
        )
    
    # 高鐵票價
    thsr_prices = [
        ("THSR_02", "THSR_07", 700),   # 台北-台中
        ("THSR_02", "THSR_12", 1490), # 台北-左營
        ("THSR_07", "THSR_12", 790),   # 台中-左營
        ("THSR_04", "THSR_07", 540),   # 桃園-台中
        ("THSR_04", "THSR_12", 1090),  # 桃園-左營
        ("THSR_02", "THSR_04", 160),   # 台北-桃園
        ("THSR_05", "THSR_07", 300),   # 新竹-台中
        ("THSR_10", "THSR_12", 300),   # 嘉義-左營
    ]
    
    for from_id, to_id, price in thsr_prices:
        prices[(from_id, to_id)] = Price(
            from_station=from_id,
            to_station=to_id,
            train_type=TrainType.THSR,
            base_price=price
        )
        prices[(to_id, from_id)] = Price(
            from_station=to_id,
            to_station=from_id,
            train_type=TrainType.THSR,
            base_price=price
        )
    
    return prices


@api_bp.route('/health', methods=['GET'])
def health_check():
    """健康檢查"""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


@api_bp.route('/stations', methods=['GET'])
def get_stations():
    """取得車站清單"""
    _init_data()
    
    station_type = request.args.get('type', 'ALL').upper()
    
    stations = []
    for station in _STATIONS.values():
        if station_type == 'ALL':
            stations.append({
                "id": station.id,
                "code": station.code,
                "name_zh": station.name_zh,
                "name_en": station.name_en,
                "type": [t.value for t in station.type],
                "county": station.county,
                "mileage": station.mileage
            })
        elif station_type == 'TRA' and TrainType.TRA_LOCAL in station.type:
            stations.append({
                "id": station.id,
                "name_zh": station.name_zh,
                "type": "TRA",
                "mileage": station.mileage
            })
        elif station_type == 'THSR' and TrainType.THSR in station.type:
            stations.append({
                "id": station.id,
                "name_zh": station.name_zh,
                "type": "THSR",
                "mileage": station.mileage
            })
    
    return jsonify({"stations": stations})


@api_bp.route('/search', methods=['POST'])
def search_routes():
    """搜尋路線"""
    _init_data()
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing request body"}), 400
    
    origin = data.get('origin')
    destination = data.get('destination')
    datetime_str = data.get('datetime')
    depart_or_arrive = data.get('depart_or_arrive', 'depart')
    passenger_type_str = data.get('passenger_type', 'adult')
    mode_str = data.get('mode', 'balanced')
    
    if not origin or not destination:
        return jsonify({"error": "Origin and destination are required"}), 400
    
    try:
        search_time = datetime.fromisoformat(datetime_str.replace('Z', '+00:00')) if datetime_str else datetime.now()
        departure_time = search_time.time()
    except ValueError:
        return jsonify({"error": "Invalid datetime format"}), 400
    
    passenger_type = PassengerType(passenger_type_str)
    mode = SearchMode(mode_str)
    
    # 找站點ID
    origin_id = _find_station_id(origin)
    dest_id = _find_station_id(destination)
    
    if not origin_id:
        return jsonify({"error": f"Station not found: {origin}"}), 404
    if not dest_id:
        return jsonify({"error": f"Station not found: {destination}"}), 404
    
    # 檢查快取
    cache = get_cache_service()
    cache_key = generate_cache_key(origin_id, dest_id, departure_time.isoformat(), mode.value)
    cached_result = cache.get(cache_key)
    if cached_result:
        return jsonify(cached_result)
    
    # 取得延遲資訊
    monitor = get_delay_monitor()
    delays = monitor.get_all_delays()
    _delays.update(delays)
    
    # 執行 Dijkstra 搜尋
    router = DijkstraRouter(
        stations=_STATIONS,
        timetables=_TIMETABLES,
        prices=_PRICES,
        delays=_delays,
        mode=mode
    )
    
    routes = router.find_route(origin_id, dest_id, departure_time)
    
    # 應用折扣
    result_routes = []
    for route in routes:
        discounted_price = route.total_price
        for seg in route.segments:
            seg_price = DiscountCalculator.apply_discount(
                seg.price, passenger_type, seg.train_type
            )
            discounted_price = discounted_price - seg.price + seg_price
            seg.price = seg_price
        route.total_price = discounted_price
        
        result_routes.append(route.to_dict())
    
    # 包裝結果
    search_id = str(uuid.uuid4())
    result = {
        "search_id": search_id,
        "query": {
            "origin": origin,
            "origin_id": origin_id,
            "destination": destination,
            "destination_id": dest_id,
            "datetime": search_time.isoformat(),
            "depart_or_arrive": depart_or_arrive,
            "passenger_type": passenger_type.value,
            "mode": mode.value
        },
        "routes": result_routes,
        "delays": _delays,
        "cached_at": datetime.now().isoformat()
    }
    
    # 快取結果
    cache.set(cache_key, result, ttl_seconds=300)
    
    return jsonify(result)


@api_bp.route('/delays', methods=['GET'])
def get_delays():
    """取得即時延遲資訊"""
    monitor = get_delay_monitor()
    delays = monitor.get_all_delays()
    status = monitor.get_status_summary()
    
    return jsonify({
        "delays": delays,
        "status": status,
        "last_update": datetime.now().isoformat()
    })


@api_bp.route('/prices', methods=['GET'])
def get_prices():
    """取得票價表"""
    _init_data()
    
    from_station = request.args.get('from')
    to_station = request.args.get('to')
    
    if from_station and to_station:
        from_id = _find_station_id(from_station)
        to_id = _find_station_id(to_station)
        
        if from_id and to_id:
            price = _PRICES.get((from_id, to_id))
            if price:
                return jsonify({
                    "from": from_station,
                    "to": to_station,
                    "base_price": price.base_price,
                    "train_type": price.train_type.value,
                    "discounts": {
                        pt.value: DiscountCalculator.apply_discount(
                            price.base_price, PassengerType(pt.value), price.train_type
                        )
                        for pt in PassengerType
                    }
                })
    
    return jsonify({"error": "Price not found"}), 404


def _find_station_id(name: str) -> str:
    """根據名稱找站點ID"""
    name_lower = name.lower()
    
    for station in _STATIONS.values():
        if station.name_zh == name or station.name_en.lower() == name_lower:
            return station.id
        if name_lower in station.name_zh.lower() or name_lower in station.name_en.lower():
            return station.id
    
    # 嘗試部分匹配
    for station in _STATIONS.values():
        if name_lower in station.name_zh.lower():
            return station.id
    
    return None
