"""
Enhanced Dijkstra Algorithm for Taiwan Transit System
改良版 Dijkstra 演算法 - 多目標優化路徑搜尋
"""
import heapq
from typing import Dict, List, Optional, Tuple, Callable
from datetime import datetime, time, timedelta
from dataclasses import dataclass, field
from enum import Enum
from app.models import Station, TimetableEntry, Route, RouteSegment, TrainType, SearchMode, Price
from app.core.discount import DiscountCalculator

class TransferType(Enum):
    """轉乘類型"""
    NONE = 0           # 無需轉乘
    SAME_STATION = 1   # 同站轉乘（跨月台）
    WALKING = 2        # 步行轉乘（需走路）
    BUS = 3            # 公車接駁
    SHUTTLE = 4        # 接駁車

@dataclass
class Edge:
    """圖的邊（兩個車站之間的可行路段）"""
    from_station: str
    to_station: str
    train_type: TrainType
    train_number: str
    departure_time: time
    arrival_time: time
    duration_minutes: int
    price: int
    transfer_type: TransferType = TransferType.NONE
    buffer_minutes: int = 5  # 轉乘緩衝時間

@dataclass
class NodeState:
    """Dijkstra 演算法中的節點狀態"""
    station_id: str
    arrival_time: time
    total_cost: float
    total_time: int
    total_price: int
    transfer_count: int
    path: List[Edge]
    current_mode: Optional[TrainType] = None
    
    def __lt__(self, other):
        return self.total_cost < other.total_cost

@dataclass
class Weights:
    """權重配置"""
    time_weight: float = 1.0      # 時間權重
    price_weight: float = 1.0      # 票價權重
    transfer_penalty: float = 50.0 # 轉乘懲罰
    delay_risk_weight: float = 10.0  # 延遲風險權重
    buffer_penalty: float = 15.0   # 緩衝時間懲罰

class DijkstraRouter:
    """
    改良版 Dijkstra 路徑搜尋引擎
    
    特色功能：
    1. 多目標優化（時間 vs 票價）
    2. 轉乘懲罰機制
    3. 方向過濾
    4. 反向轉乘評估
    5. 延遲風險考量
    """
    
    def __init__(
        self,
        stations: Dict[str, Station],
        timetables: Dict[str, List[TimetableEntry]],
        prices: Dict[Tuple[str, str], Price],
        delays: Dict[str, int],
        mode: SearchMode = SearchMode.BALANCED
    ):
        self.stations = stations
        self.timetables = timetables
        self.prices = prices
        self.delays = delays
        self.mode = mode
        self.weights = self._get_weights_for_mode(mode)
        
        # 預先計算的數據
        self._adjacency_cache: Dict[str, List[Edge]] = {}
        
    def _get_weights_for_mode(self, mode: SearchMode) -> Weights:
        """根據搜尋模式取得權重配置"""
        weights_map = {
            SearchMode.ECONOMY: Weights(
                time_weight=0.3,
                price_weight=1.0,
                transfer_penalty=60.0,
                delay_risk_weight=5.0,
                buffer_penalty=20.0
            ),
            SearchMode.BALANCED: Weights(
                time_weight=0.5,
                price_weight=0.5,
                transfer_penalty=50.0,
                delay_risk_weight=10.0,
                buffer_penalty=15.0
            ),
            SearchMode.EXPRESS: Weights(
                time_weight=1.0,
                price_weight=0.2,
                transfer_penalty=30.0,
                delay_risk_weight=15.0,
                buffer_penalty=10.0
            ),
            SearchMode.FEWER_TRANSFERS: Weights(
                time_weight=0.4,
                price_weight=0.3,
                transfer_penalty=100.0,  # 高轉乘懲罰
                delay_risk_weight=10.0,
                buffer_penalty=15.0
            )
        }
        return weights_map.get(mode, weights_map[SearchMode.BALANCED])
    
    def _time_to_minutes(self, t: time) -> int:
        """將 time 轉換為分鐘"""
        return t.hour * 60 + t.minute
    
    def _minutes_to_time(self, minutes: int) -> time:
        """將分鐘轉換為 time"""
        return time(minutes // 60 % 24, minutes % 60)
    
    def _calculate_transfer_penalty(
        self, 
        current_mode: Optional[TrainType], 
        new_mode: TrainType,
        transfer_type: TransferType
    ) -> float:
        """計算轉乘懲罰"""
        if current_mode is None or current_mode == new_mode:
            base_penalty = 0
        else:
            base_penalty = self.weights.transfer_penalty
        
        # 根據轉乘類型調整
        type_multiplier = {
            TransferType.NONE: 0,
            TransferType.SAME_STATION: 1.0,
            TransferType.WALKING: 1.5,
            TransferType.BUS: 2.0,
            TransferType.SHUTTLE: 1.8
        }
        
        return base_penalty * type_multiplier.get(transfer_type, 1.0)
    
    def _calculate_edge_weight(
        self,
        edge: Edge,
        node_state: Optional[NodeState],
        is_transfer: bool
    ) -> float:
        """計算單一邊的權重值"""
        # 時間成本
        time_cost = edge.duration_minutes
        
        # 票價成本
        price_cost = edge.price
        
        # 轉乘懲罰
        transfer_penalty = 0
        if is_transfer and node_state:
            transfer_penalty = self._calculate_transfer_penalty(
                node_state.current_mode,
                edge.train_type,
                edge.transfer_type
            )
            
            # 加入緩衝時間懲罰
            transfer_penalty += edge.buffer_minutes * self.weights.buffer_penalty / 5
        
        # 延遲風險
        delay_risk = 0
        if edge.train_number in self.delays:
            delay_minutes = self.delays[edge.train_number]
            delay_risk = delay_minutes * self.weights.delay_risk_weight
        
        # 組合總權重
        weighted_cost = (
            time_cost * self.weights.time_weight +
            price_cost * self.weights.price_weight / 10 +  # 票價除以10避免數量級差異
            transfer_penalty +
            delay_risk
        )
        
        return weighted_cost
    
    def _filter_by_direction(
        self,
        current_station: str,
        direction: int,  # 1 = 南向, -1 = 北向
        candidates: List[str]
    ) -> List[str]:
        """
        根據行駛方向過濾候選站
        
        Args:
            current_station: 當前所在站
            direction: 行駛方向 (1=南向遞增, -1=北向遞減)
            candidates: 候選站清單
        
        Returns:
            符合方向的站點清單
        """
        if current_station not in self.stations:
            return candidates
            
        current_mileage = self.stations[current_station].mileage
        
        filtered = []
        for station_id in candidates:
            if station_id not in self.stations:
                continue
            station = self.stations[station_id]
            # 計算相對里程差
            mileage_diff = (station.mileage - current_mileage) * direction
            # 只保留前進方向的站（允許小範圍的輕微繞路）
            if mileage_diff >= -5:  # 允許5公里範圍內的逆行
                filtered.append(station_id)
        
        return filtered
    
    def _generate_edges_from_timetable(
        self,
        from_station: str,
        departure_after: time,
        max_duration: int = 180  # 最長180分鐘
    ) -> List[Edge]:
        """根據班表生成可行邊"""
        edges = []
        
        # 取得從該站出發的所有班次
        timetable_key = f"{from_station}_departures"
        if timetable_key not in self.timetables:
            return edges
        
        departures = self.timetables[timetable_key]
        current_minutes = self._time_to_minutes(departure_after)
        
        for entry in departures:
            dep_minutes = self._time_to_minutes(entry.departure_time)
            
            # 只考慮未來出發的班次
            if dep_minutes < current_minutes:
                continue
                
            # 檢查是否在最大時間範圍內
            if dep_minutes - current_minutes > max_duration:
                break
            
            # 計算延遲
            delay = self.delays.get(entry.train_number, 0)
            actual_arrival = dep_minutes + entry.duration_minutes + delay
            
            # 取得票價
            price_key = (from_station, entry.station_to)
            price = self.prices.get(price_key)
            if price:
                price_value = price.base_price
            else:
                price_value = self._estimate_price(from_station, entry.station_to, entry.train_type)
            
            edge = Edge(
                from_station=from_station,
                to_station=entry.station_to,
                train_type=entry.train_type,
                train_number=entry.train_number,
                departure_time=self._minutes_to_time(dep_minutes + delay),
                arrival_time=self._minutes_to_time(actual_arrival),
                duration_minutes=entry.duration_minutes + delay,
                price=price_value,
                buffer_minutes=10 if entry.train_type == TrainType.TRA_LOCAL else 5
            )
            edges.append(edge)
        
        return edges
    
    def _estimate_price(
        self, 
        from_station: str, 
        to_station: str, 
        train_type: TrainType
    ) -> int:
        """估算票價"""
        # 簡化估算：根據里程
        if from_station in self.stations and to_station in self.stations:
            mileage = abs(
                self.stations[to_station].mileage - 
                self.stations[from_station].mileage
            )
            
            # 基本費率（每公里）
            if train_type == TrainType.THSR:
                base_rate = 4.5  # 高鐵約每公里4.5元
            else:
                base_rate = 2.0  # 台鐵約每公里2元
            
            return int(mileage * base_rate)
        
        return 100  # 預設值
    
    def find_route(
        self,
        origin: str,
        destination: str,
        departure_time: time,
        allow_reverse: bool = True
    ) -> List[Route]:
        """
        尋找最佳路線
        
        Args:
            origin: 起始站
            destination: 目的地
            departure_time: 出發時間
            allow_reverse: 是否允許繞路方案
        
        Returns:
            路線清單（按分數排序）
        """
        if origin not in self.stations or destination not in self.stations:
            return []
        
        # 取得行駛方向
        origin_station = self.stations[origin]
        dest_station = self.stations[destination]
        direction = 1 if dest_station.mileage > origin_station.mileage else -1
        
        # 搜尋正常方向的路線
        normal_routes = self._search_routes(
            origin, destination, departure_time, direction
        )
        
        # 如果允許且有必要，搜尋繞路方案
        reverse_routes = []
        if allow_reverse:
            reverse_routes = self._search_reverse_routes(
                origin, destination, departure_time, direction
            )
        
        # 合併並排序
        all_routes = normal_routes + reverse_routes
        all_routes.sort(key=lambda r: r.score, reverse=True)
        
        return all_routes[:5]  # 返回前5條路線
    
    def _search_routes(
        self,
        origin: str,
        destination: str,
        departure_time: time,
        direction: int,
        max_transfers: int = 3
    ) -> List[Route]:
        """搜尋指定方向的路線"""
        routes = []
        
        # 初始化優先隊列
        pq: List[Tuple[float, int, NodeState]] = []
        
        start_state = NodeState(
            station_id=origin,
            arrival_time=departure_time,
            total_cost=0,
            total_time=0,
            total_price=0,
            transfer_count=0,
            path=[],
            current_mode=None
        )
        
        heapq.heappush(pq, (0, 0, start_state))
        
        # 已訪問狀態 (station, time_window) -> best_cost
        visited: Dict[Tuple[str, int], float] = {}
        
        iteration = 0
        max_iterations = 10000
        
        while pq and iteration < max_iterations:
            iteration += 1
            
            current_cost, _, current_state = heapq.heappop(pq)
            
            # 終點檢查
            if current_state.station_id == destination:
                route = self._build_route(
                    current_state, self.mode, is_reverse=False
                )
                if route:
                    routes.append(route)
                continue
            
            # 時間窗口鍵（每10分鐘一格，避免過度細分）
            time_window = self._time_to_minutes(current_state.arrival_time) // 10
            
            # 檢查是否已訪問
            key = (current_state.station_id, time_window)
            if key in visited and visited[key] <= current_cost:
                continue
            visited[key] = current_cost
            
            # 生成可行邊
            candidate_edges = self._generate_edges_from_timetable(
                current_state.station_id,
                current_state.arrival_time
            )
            
            # 方向過濾
            if direction != 0:
                candidate_edges = [
                    e for e in candidate_edges
                    if self._is_forward_direction(
                        current_state.station_id, e.to_station, direction
                    )
                ]
            
            # 根據剩餘轉乘次數決定是否擴展
            remaining_transfers = max_transfers - current_state.transfer_count
            
            for edge in candidate_edges:
                is_transfer = (
                    current_state.current_mode is not None and
                    current_state.current_mode != edge.train_type
                )
                
                # 轉乘限制
                if is_transfer and remaining_transfers <= 0:
                    continue
                
                # 計算新權重
                edge_weight = self._calculate_edge_weight(
                    edge, current_state, is_transfer
                )
                
                new_cost = current_state.total_cost + edge_weight
                new_time = current_state.total_time + edge.duration_minutes
                new_price = current_state.total_price + edge.price
                new_transfers = current_state.transfer_count + (1 if is_transfer else 0)
                
                new_state = NodeState(
                    station_id=edge.to_station,
                    arrival_time=edge.arrival_time,
                    total_cost=new_cost,
                    total_time=new_time,
                    total_price=new_price,
                    transfer_count=new_transfers,
                    path=current_state.path + [edge],
                    current_mode=edge.train_type
                )
                
                # 加入優先隊列
                priority = new_cost
                heapq.heappush(pq, (priority, iteration, new_state))
        
        return routes
    
    def _is_forward_direction(
        self,
        current: str,
        target: str,
        direction: int
    ) -> bool:
        """判斷是否為前進方向"""
        if current not in self.stations or target not in self.stations:
            return True
        
        current_mileage = self.stations[current].mileage
        target_mileage = self.stations[target].mileage
        
        mileage_diff = target_mileage - current_mileage
        
        # 前進方向： mileage_diff * direction > 0
        # 或在容忍範圍內（5公里）
        return mileage_diff * direction >= -5
    
    def _search_reverse_routes(
        self,
        origin: str,
        destination: str,
        departure_time: time,
        primary_direction: int
    ) -> List[Route]:
        """
        搜尋繞路方案
        
        概念：有時先往反方向前進，搭乘直達車再折返，
        可能比在途中轉乘更快
        """
        routes = []
        
        # 找出主要的轉乘樞紐
        major_stations = [
            sid for sid, s in self.stations.items()
            if s.is_major_transfer and sid != origin and sid != destination
        ]
        
        # 評估是否值得繞路
        origin_station = self.stations[origin]
        dest_station = self.stations[destination]
        
        for hub in major_stations:
            hub_station = self.stations[hub]
            
            # 計算繞路距離
            direct_distance = abs(dest_station.mileage - origin_station.mileage)
            via_hub_distance = (
                abs(hub_station.mileage - origin_station.mileage) +
                abs(dest_station.mileage - hub_station.mileage)
            )
            
            # 只考慮合理的繞路（不超過直線的1.5倍）
            if via_hub_distance > direct_distance * 1.5:
                continue
            
            # 檢查是否有直達班次
            has_direct_thsr = self._has_direct_service(hub, destination, TrainType.THSR)
            has_direct_tra = self._has_direct_service(hub, destination, TrainType.TRA_EXPRESS)
            
            if has_direct_thsr or has_direct_tra:
                # 搜尋經過此樞紐的路線
                routes_via_hub = self._search_routes(
                    origin, hub, departure_time, primary_direction
                )
                
                for route in routes_via_hub:
                    if route.transfer_count <= 1:
                        # 計算從樞紐到目的地的班次
                        hub_arrival = route.segments[-1].arrival_time
                        
                        continuation = self._search_routes(
                            hub, destination, hub_arrival, primary_direction
                        )
                        
                        if continuation:
                            # 合併路線
                            combined = self._merge_routes(route, continuation[0])
                            combined.is_reverse_route = (
                                hub_station.mileage * primary_direction < 
                                origin_station.mileage * primary_direction
                            )
                            routes.append(combined)
        
        return routes
    
    def _has_direct_service(
        self,
        from_station: str,
        to_station: str,
        train_type: TrainType
    ) -> bool:
        """檢查是否有直達服務"""
        key = f"{from_station}_departures"
        if key not in self.timetables:
            return False
        
        for entry in self.timetables[key]:
            if entry.train_type == train_type and entry.station_to == to_station:
                return True
        return False
    
    def _merge_routes(self, route1: Route, route2: Route) -> Route:
        """合併兩段路線"""
        combined_segments = route1.segments + route2.segments
        
        # 計算轉乘點（去除重複）
        transfer_points = list(set(route1.transfer_points + route2.transfer_points))
        
        return Route(
            route_id=f"{route1.route_id}+{route2.route_id}",
            mode=self.mode,
            segments=combined_segments,
            total_time=route1.total_time + route2.total_time + 10,  # 加10分鐘轉乘
            total_price=route1.total_price + route2.total_price,
            transfer_count=route1.transfer_count + route2.transfer_count + 1,
            transfer_points=transfer_points,
            score=0  # 稍後計算
        )
    
    def _build_route(
        self,
        final_state: NodeState,
        mode: SearchMode,
        is_reverse: bool
    ) -> Route:
        """從最終狀態建構路線物件"""
        if not final_state.path:
            return None
        
        segments = []
        transfer_points = []
        current_train = None
        
        for i, edge in enumerate(final_state.path):
            is_new_transfer = (
                current_train is not None and 
                current_train != edge.train_type
            )
            
            if is_new_transfer:
                transfer_points.append(edge.from_station)
            
            segment = RouteSegment(
                segment_index=i,
                train_type=edge.train_type,
                train_number=edge.train_number,
                from_station=edge.from_station,
                to_station=edge.to_station,
                departure_time=edge.departure_time,
                arrival_time=edge.arrival_time,
                duration_minutes=edge.duration_minutes,
                price=edge.price,
                buffer_minutes=edge.buffer_minutes,
                delay_minutes=self.delays.get(edge.train_number, 0)
            )
            segments.append(segment)
            current_train = edge.train_type
        
        # 計算CP值分數
        score = self._calculate_score(
            final_state.total_time,
            final_state.total_price,
            final_state.transfer_count,
            mode
        )
        
        return Route(
            route_id=f"route_{hash(str(final_state.path))}",
            mode=mode,
            segments=segments,
            total_time=final_state.total_time,
            total_price=final_state.total_price,
            transfer_count=final_state.transfer_count,
            transfer_points=transfer_points,
            score=score,
            is_reverse_route=is_reverse
        )
    
    def _calculate_score(
        self,
        total_time: int,
        total_price: int,
        transfer_count: int,
        mode: SearchMode
    ) -> float:
        """
        計算CP值分數
        
        分數範圍 0-100，越高越好
        """
        # 基準值（可根據實際資料調整）
        BASELINE_TIME = 120  # 2小時為平均
        BASELINE_PRICE = 500  # 500元為平均
        
        if mode == SearchMode.EXPRESS:
            # 時間最重要
            time_score = max(0, 100 - (total_time - BASELINE_TIME) * 0.5)
            price_score = max(0, 100 - total_price / 10)
            score = time_score * 0.7 + price_score * 0.3
            
        elif mode == SearchMode.ECONOMY:
            # 票價最重要
            price_score = max(0, 100 - total_price / 5)
            time_score = max(0, 100 - total_time * 0.3)
            score = price_score * 0.7 + time_score * 0.3
            
        elif mode == SearchMode.FEWER_TRANSFERS:
            # 轉乘次數最重要
            transfer_score = max(0, 100 - transfer_count * 25)
            time_score = max(0, 100 - total_time * 0.2)
            price_score = max(0, 100 - total_price / 8)
            score = transfer_score * 0.5 + time_score * 0.25 + price_score * 0.25
            
        else:  # BALANCED
            time_score = max(0, 100 - total_time * 0.4)
            price_score = max(0, 100 - total_price / 6)
            transfer_score = max(0, 100 - transfer_count * 20)
            score = time_score * 0.35 + price_score * 0.35 + transfer_score * 0.3
        
        return min(100, max(0, score))
