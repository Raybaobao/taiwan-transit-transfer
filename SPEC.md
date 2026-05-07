# Smart Transit System - 台鐵高鐵智慧轉乘系統

## 1. Concept & Vision

一個整合台灣鐵路（TRA）與高速鐵路（THSR）的智慧轉乘導航系統，旨在解決現有導航工具在預算考量與即時延遲管理上的不足。系統以「CP值最大化」為核心概念，提供多維度優化的乘車建議，讓旅客能在時間、金錢、舒適度之間找到最佳平衡點。

設計靈感來自日本換乘案內的簡潔現代風格，搭配台灣在地的鐵道美學，打造一個直覺、快速、資訊豐富的使用體驗。

## 2. Design Language

### 2.1 Aesthetic Direction
採用「都會交通美學」— 結合台北捷運的專業形象與日本換乘案內的資訊清晰度。深色主題搭配亮眼的鐵道橘作為強調色，營造專業、可信賴的交通導航氛圍。

### 2.2 Color Palette
```css
--primary: #FF6B35;        /* 軌道橘 - 主要強調色 */
--primary-dark: #E55A2B;   /* 深橘 - hover state */
--secondary: #1E3A5F;     /* 深藍 - 標題、導航背景 */
--accent-train: #00A1A1;   /* 台鐵青 - 台鐵列車標示 */
--accent-hsr: #6B5CE7;     /* 高鐵紫 - 高鐵列車標示 */
--background: #0F1419;     /* 深炭 - 主背景 */
--surface: #1C2733;        /* 卡片背景 */
--surface-light: #2D3848;  /* 輸入框背景 */
--text-primary: #FFFFFF;   /* 主要文字 */
--text-secondary: #8899A6; /* 次要文字 */
--success: #17BF63;       /* 準點綠 */
--warning: #FFAD1F;        /* 延遲黃 */
--danger: #E0245E;         /* 嚴重延遲紅 */
```

### 2.3 Typography
- **標題**: Noto Sans TC 700 (繁體中文優化)
- **內文**: Noto Sans TC 400/500
- **數字/時間**: JetBrains Mono (等寬字體，數字清晰)
- **英文辅助**: Inter

### 2.4 Spatial System
- 基礎單位: 8px
- 卡片圓角: 16px
- 按鈕圓角: 12px
- 輸入框圓角: 8px
- 間距: 16px / 24px / 32px / 48px

### 2.5 Motion Philosophy
- 頁面載入: 卡片從下方fade-in，stagger 50ms
- 搜尋按鈕: scale 1.02 + 陰影加深
- 路線展開: height 0 → auto，300ms ease-out
- 延遲資訊: pulse動畫提醒注意
- 轉乘點切換: 淡入淡出 200ms

### 2.6 Visual Assets
- **圖示**: Lucide Icons (交通相關圖示)
- **列車圖示**: 自定義 SVG (台鐵、高鐵區分)
- **站台圖示**: 圓點 + 連接線的簡化月台視覺

## 3. Layout & Structure

### 3.1 頁面架構

```
┌─────────────────────────────────────────────────────────┐
│  Header: Logo + 即時延遲資訊bar                        │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  搜尋面板 (可折疊)                                │   │
│  │  [起點輸入] [目的地輸入] [日期時間] [身份選項]    │   │
│  │  [搜尋按鈕]                                      │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  篩選標籤: [經濟] [平衡] [極速] [少轉乘]         │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  路線卡片 1 (最佳推荐)                           │   │
│  │  ├─ 總時間: 1h 23m  總價格: $245  轉乘: 2次      │   │
│  │  └─ 路段明細 (可展開)                            │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  路線卡片 2                                      │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │  路線卡片 3                                      │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
├─────────────────────────────────────────────────────────┤
│  底部導航: [首頁] [收藏] [歷史] [設定]                  │
└─────────────────────────────────────────────────────────┘
```

### 3.2 即時延遲資訊Bar
- 橫向滾動顯示各線路延遲狀態
- 綠/黃/紅燈號表示延遲程度
- 點擊可看詳細資訊

### 3.3 響應式策略
- Desktop (>1024px): 雙欄佈局，搜尋面板固定頂部
- Tablet (768-1024px): 單欄，側邊面板
- Mobile (<768px): 全寬卡片，底部固定搜尋按鈕

## 4. Features & Interactions

### 4.1 核心功能

#### 4.1.1 起點/目的地輸入
- 自動完成式搜尋
- 支援站名、地址、最近站點
- 常用地點一鍵輸入
- 交換起點/目的地按鈕

#### 4.1.2 身份選項
- 全票（無折扣）
- 來回票（95折）
- 學生票（大學以下，5折）
- 敬老票（65歲以上，5折）
- 愛心票（身心障礙，5折）
- 定期票（月票，區間車）

#### 4.1.3 日期時間選擇
- 今日/明日快捷鍵
- 精確時間選擇（每15分鐘一格）
- 「到達時間」或「出發時間」切換

#### 4.1.4 搜尋模式（標籤切換）
- **經濟**: 票價為主要考量
- **平衡**: 時間與票價加權平衡
- **極速**: 時間為主要考量
- **少轉乘**: 轉乘次數最少

### 4.2 路線卡片互動

#### 4.2.1 卡片結構
```
┌────────────────────────────────────────────────────┐
│ 🚌 台鐵區間車 3127次                    25分鐘   │
│ [台北] ────────────────────────────── [松湖]      │
│                                                    │
│ ⚡ 高鐵 0833次                        1小時10分   │
│ [新竹] ══════════════════════════════ [台中]     │
│                                                    │
│ 🚌 台鐵區間車 2122次                    15分鐘   │
│ [新烏日] ───────────────────────────── [員林]      │
└────────────────────────────────────────────────────┘
```

#### 4.2.2 展開行為
- 點擊卡片: 展開顯示詳細路段
- 點擊路段: 高亮顯示在下方地圖區
- 長按/右鍵: 加入書籤、分享

#### 4.2.3 狀態顯示
- 準點: 綠色勾號
- 輕微延遲 (<10分鐘): 黃色驚嘆號 + 延誤時間
- 嚴重延遲 (>10分鐘): 紅色驚嘆號 + 建議替代方案

### 4.3 特殊邏輯提示
- 當系統發現「繞路反而更快」的情況時
- 當有優惠套票可用時
- 當轉乘需要額外緩衝時間時（如公車接駁）

### 4.4 錯誤處理
- 找不到路線: 顯示類似路線建議 + 建議輸入替代站
- API連線失敗: 顯示離線快取資料 + 最後更新時間
- 輸入無效: 即時驗證 + 修正建議

## 5. Component Inventory

### 5.1 Header
- **預設**: 深色背景，白色Logo，搜尋列
- **滑動時**: 縮小高度，隱藏部分元素
- **延遲警示**: 出現時header閃爍警告

### 5.2 SearchPanel
- **預設**: 展開狀態，輸入框可見
- **載入中**: 輸入框disabled，顯示spinner
- **錯誤**: 輸入框紅色邊框，顯示錯誤訊息

### 5.3 FilterTabs
- **預設**: 第一個tab選中，底線指示
- **hover**: 背景微亮
- **active**: 底部橘色邊線，文字高亮

### 5.4 RouteCard
- **預設**: 白色/深色背景，顯示摘要資訊
- **hover**: 輕微上浮 + 陰影加深
- **expanded**: 展開顯示完整路段
- **warning**: 黃色/紅色邊框提示延遲
- **selected**: 橘色左邊框

### 5.5 StationNode
- **預設**: 圓點 + 站名
- **current**: 放大 + pulse動畫
- **transfer**: 雙色圓點表示轉乘站

### 5.6 DelayBadge
- **on-time**: 綠色，顯示「準點」
- **minor-delay**: 黃色，顯示「延誤X分」
- **major-delay**: 紅色，顯示「嚴重延誤」

### 5.7 BottomNav
- **預設**: 4個圖示 + 標籤
- **active**: 圖示填充 + 橘色
- **badge**: 有未讀通知時顯示紅點

## 6. Technical Approach

### 6.1 System Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                         Frontend (HTML/CSS/JS)                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │ SearchUI │  │RouteView │  │DelayBar  │  │ FilterUI │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
│       │             │             │             │            │
│       └─────────────┴─────────────┴─────────────┘            │
│                           │                                   │
│                    REST API / WebSocket                       │
└─────────────────────────────┬───────────────────────────────────┘
                              │
┌─────────────────────────────┴───────────────────────────────────┐
│                     Backend (Python Flask)                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    API Gateway                            │   │
│  │   /api/search  /api/delays  /api/stations  /api/prices   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────┐  ┌─────┴─────┐  ┌──────────────────┐     │
│  │  Route Engine    │  │ TDX Cache │  │ Delay Monitor     │     │
│  │  (Dijkstra+)     │  │ (Redis)   │  │ (WebSocket Push)  │     │
│  └─────────────────┘  └───────────┘  └────────────────────┘     │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │              Data Layer (PostgreSQL + Redis)            │    │
│  │   - Static: Stations, Timetables, Prices                 │    │
│  │   - Dynamic: Real-time Delays, Occupancy                 │    │
│  │   - Cache: Route Results, Search History                  │    │
│  └─────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────┴───────────────────────────────────┐
│                    External APIs                                 │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐   │
│  │  TDX TRA API     │  │  TDX THSR API    │  │  TDX Bus API  │   │
│  │  (Real-time)     │  │  (Real-time)     │  │  (Transfer)   │   │
│  └──────────────────┘  └──────────────────┘  └───────────────┘   │
└───────────────────────────────────────────────────────────────────┘
```

### 6.2 Backend Technology Stack
- **Framework**: Flask 3.x + Python 3.11+
- **Database**: PostgreSQL (靜態資料) + Redis (快取)
- **Task Queue**: Celery + Redis (背景任務)
- **WebSocket**: Flask-SocketIO (即時更新)
- **API Client**: httpx (非同步HTTP)

### 6.3 Data Models

#### Station
```python
class Station:
    id: str              # e.g., "TRA_1000"
    code: str            # e.g., "1000"
    name_zh: str         # e.g., "台北"
    name_en: str         # e.g., "Taipei"
    type: enum           # TRA, THSR, BOTH
    latitude: float
    longitude: float
    county: str
    line: str            # 所屬線路
    mileage: float        # 里程數（用於方向計算）
```

#### Timetable
```python
class Timetable:
    id: str
    train_type: enum     # THSR, TRA_LOCAL, TRA_EXPRESS, TRA_FAST
    train_number: str
    station_from: str
    station_to: str
    departure_time: time
    arrival_time: time
    duration_minutes: int
    days_of_week: list   # 適用日
```

#### Price
```python
class Price:
    from_station: str
    to_station: str
    train_type: enum
    base_price: int      # 全票價格
```

#### DelayInfo
```python
class DelayInfo:
    station: str
    train_number: str
    delay_minutes: int
    reason: str
    updated_at: datetime
```

### 6.4 Dijkstra Algorithm Enhancement

#### Weight Calculation
```python
def calculate_edge_weight(
    time_cost: int,      # 時間（分鐘）
    price_cost: int,     # 票價（元）
    transfer_penalty: int, # 轉乘成本
    delay_risk: float,   # 延遲風險 0-1
    mode: str            # 'economy', 'balanced', 'express'
) -> float:
    if mode == 'economy':
        return price_cost + transfer_penalty * 50 + delay_risk * 100
    elif mode == 'express':
        return time_cost + transfer_penalty * 30 + delay_risk * 50
    else:  # balanced
        return (price_cost * 0.5 + time_cost * 0.5 + 
                transfer_penalty * 40 + delay_risk * 75)
```

#### Direction Filter
```python
def filter_by_direction(stations: list, origin: str, dest: str) -> list:
    origin_station = get_station(origin)
    dest_station = get_station(dest)
    origin_mileage = get_mileage(origin_station)
    dest_mileage = get_mileage(dest_station)
    
    # 判斷方向（以縱貫線為基準，南向遞增）
    direction = 1 if dest_mileage > origin_mileage else -1
    
    return [s for s in stations if (s.mileage - origin_mileage) * direction >= 0]
```

### 6.5 TDX API Integration

#### Authentication
```python
# OAuth2 Client Credentials Flow
TDX_CLIENT_ID = os.getenv("TDX_CLIENT_ID")
TDX_CLIENT_SECRET = os.getenv("TDX_CLIENT_SECRET")

async def get_tdx_token() -> str:
    # Cache token, refresh before expiry
    ...
```

#### Endpoints
- TRA 即時列車位置: `/v2/Rail/TRA/LiveTrainDelay`
- TRA 班表: `/v2/Rail/TRA/GeneralTimetable`
- THSR 班表: `/v2/Rail/THSR/GeneralTimetable`
- 票價: `/v2/Rail/TRA/StationFare`, `/v2/Rail/THSR/StationFare`

### 6.6 Dynamic Rerouting Trigger

```python
# 當接收到新延遲資訊時觸發
@celery.task
def check_and_reroute(search_id: str, affected_route: dict):
    current_delays = get_current_delays()
    original_route = get_route(search_id)
    
    for segment in original_route.segments:
        if segment.train_number in affected_delays:
            delay = affected_delays[segment.train_number]
            if delay > 10:  # 超過10分鐘
                # 重新計算該路段及之後的路線
                new_segments = recalculate_from(
                    original_route, 
                    segment.index,
                    current_delays
                )
                # 推送更新到客戶端
                emit_route_update(search_id, new_segments)
```

## 7. API Endpoints

### 7.1 Search Routes
```
POST /api/search
{
    "origin": "台北",
    "destination": "高雄",
    "datetime": "2024-01-15T14:30:00",
    "depart_or_arrive": "depart",
    "passenger_type": "adult",
    "mode": "balanced"
}

Response: {
    "search_id": "uuid",
    "routes": [
        {
            "id": "route_1",
            "mode": "balanced",
            "total_time": 95,
            "total_price": 975,
            "transfers": 1,
            "score": 85.5,
            "segments": [...]
        }
    ],
    "delays": {...},
    "cached_at": "2024-01-15T14:30:05Z"
}
```

### 7.2 Real-time Delays
```
GET /api/delays?lines= TRA,THSR

Response: {
    "TRA": [
        {"station": "台北", "delay_minutes": 5, "reason": "號誌故障"}
    ],
    "THSR": []
}
```

### 7.3 Stations
```
GET /api/stations?type=TRA,THSR

Response: {
    "stations": [
        {"id": "TRA_1000", "name": "台北", "type": "TRA"},
        {"id": "THSR_0990", "name": "南港", "type": "THSR"}
    ]
}
```

## 8. File Structure

```
smart-transit/
├── SPEC.md
├── README.md
├── requirements.txt
├── app/
│   ├── __init__.py
│   ├── main.py                 # Flask app entry
│   ├── config.py               # Configuration
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py           # API endpoints
│   │   └── websocket.py         # WebSocket handlers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── dijkstra.py         # Enhanced Dijkstra algorithm
│   │   ├── route_optimizer.py  # Route calculation logic
│   │   ├── direction_filter.py # Direction filtering
│   │   └── discount.py          # Discount calculation
│   ├── services/
│   │   ├── __init__.py
│   │   ├── tdx_client.py       # TDX API client
│   │   ├── cache_service.py    # Redis caching
│   │   └── delay_monitor.py    # Real-time delay monitoring
│   ├── models/
│   │   ├── __init__.py
│   │   ├── station.py
│   │   ├── timetable.py
│   │   └── price.py
│   └── data/
│       ├── stations.json       # Static station data
│       └── prices.json         # Static price data
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
└── templates/
    └── index.html
```
