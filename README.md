# Smart Transit - 台鐵高鐵智慧轉乘系統

一個整合台灣鐵路（TRA）與高速鐵路（THSR）的智慧轉乘導航系統，旨在解決現有導航工具在預算考量與即時延遲管理上的不足。

## 功能特色

### 核心功能
- **多目標優化搜尋**：根據使用者需求提供「經濟」、「平衡」、「極速」、「少轉乘」四種路線建議
- **即時延遲資訊**：串接交通部 TDX API，即時顯示列車誤點資訊
- **智能轉乘推薦**：改良版 Dijkstra 演算法，計算最佳轉乘路徑

### 特殊邏輯
- **方向過濾**：自動過濾不合理的乘車方向（例如從中正大學出發往北，優先考慮雲林高鐵而非嘉義高鐵）
- **反向轉乘評估**：計算「先過站再折返」是否比直達更有效率
- **緩衝機制**：針對需要接駁公車的轉乘點，設定 10-15 分鐘的額外安全緩衝

### 票價折扣
支援多種乘客身份折扣：
- 全票（無折扣）
- 學生票（5-75折）
- 敬老票（65歲以上，5折）
- 愛心票（身心障礙，5折）
- 來回票（9-95折）

## 技術架構

```
┌─────────────────────────────────────────────────────────────┐
│                      Frontend (HTML/CSS/JS)                   │
│              深色主題 UI，響應式設計，即時互動                  │
└────────────────────────────┬────────────────────────────────┘
                             │ REST API / WebSocket
┌────────────────────────────┴────────────────────────────────┐
│                   Backend (Python Flask)                     │
│  ┌─────────────┐  ┌───────────┐  ┌──────────────────┐     │
│  │ Route Engine │  │ TDX Cache │  │ Delay Monitor    │     │
│  │ (Dijkstra+)  │  │  (Redis)  │  │ (WebSocket Push) │     │
│  └─────────────┘  └───────────┘  └──────────────────┘     │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────┴────────────────────────────────┐
│                    External APIs                              │
│         TDX API (交通部觀光局資料服務平台)                     │
└─────────────────────────────────────────────────────────────┘
```

## 安裝與執行

### 前置需求
- Python 3.11+
- (可選) Redis server

### 安裝步驟

1. 複製專案
```bash
git clone <repository-url>
cd smart-transit
```

2. 建立虛擬環境
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows
```

3. 安裝依賴
```bash
pip install -r requirements.txt
```

4. 設定環境變數（可選）
```bash
# 建立 .env 檔案
echo "TDX_CLIENT_ID=your_client_id" > .env
echo "TDX_CLIENT_SECRET=your_client_secret" >> .env
echo "REDIS_URL=redis://localhost:6379" >> .env
```

5. 執行伺服器
```bash
python run.py
```

6. 開啟瀏覽器
```
http://localhost:5000
```

## API 文件

### 取得車站清單
```
GET /api/stations?type=ALL
```

Response:
```json
{
  "stations": [
    {
      "id": "TRA_1000",
      "name_zh": "台北",
      "name_en": "Taipei",
      "type": ["TRA"],
      "mileage": 181
    }
  ]
}
```

### 搜尋路線
```
POST /api/search
Content-Type: application/json

{
  "origin": "台北",
  "destination": "高雄",
  "datetime": "2024-01-15T14:30:00",
  "depart_or_arrive": "depart",
  "passenger_type": "adult",
  "mode": "balanced"
}
```

Response:
```json
{
  "search_id": "uuid",
  "routes": [
    {
      "id": "route_1",
      "mode": "balanced",
      "total_time": 95,
      "total_price": 975,
      "transfer_count": 1,
      "score": 85.5,
      "segments": [...]
    }
  ],
  "delays": {...}
}
```

### 取得延遲資訊
```
GET /api/delays?lines=TRA,THSR
```

## Dijkstra 演算法改進

### 權重計算
```python
def calculate_edge_weight(time_cost, price_cost, transfer_penalty, delay_risk, mode):
    if mode == 'economy':
        return price_cost + transfer_penalty * 50 + delay_risk * 100
    elif mode == 'express':
        return time_cost + transfer_penalty * 30 + delay_risk * 50
    else:  # balanced
        return (price_cost * 0.5 + time_cost * 0.5 +
                transfer_penalty * 40 + delay_risk * 75)
```

### CP值分數計算
```python
def calculate_score(total_time, total_price, transfer_count, mode):
    BASELINE_TIME = 120  # 2小時為平均
    BASELINE_PRICE = 500  # 500元為平均

    if mode == 'express':
        time_score = max(0, 100 - (total_time - BASELINE_TIME) * 0.5)
        price_score = max(0, 100 - total_price / 10)
        return time_score * 0.7 + price_score * 0.3
    # ... 其他模式
```

## 專案結構

```
smart-transit/
├── app/
│   ├── __init__.py           # Flask app factory
│   ├── config.py             # 設定檔案
│   ├── api/
│   │   ├── routes.py         # API 端點
│   │   └── websocket.py      # WebSocket 處理
│   ├── core/
│   │   ├── dijkstra.py       # 改良版 Dijkstra 演算法
│   │   └── discount.py        # 票價折扣計算
│   ├── models/
│   │   └── __init__.py       # 資料模型
│   └── services/
│       ├── tdx_client.py     # TDX API 客戶端
│       ├── cache_service.py  # 快取服務
│       └── delay_monitor.py  # 延遲監控
├── static/
│   ├── css/style.css         # 樣式表
│   └── js/app.js             # 前端應用
├── templates/
│   └── index.html            # 主頁面
├── run.py                    # 啟動腳本
├── requirements.txt          # Python 依賴
└── SPEC.md                   # 規格文件
```

## 動態重劃機制

當接收到台鐵即時誤點資訊時，系統會：

1. **延遲檢測**：每 60 秒輪詢 TDX API
2. **閾值判斷**：延遲 > 10 分鐘觸發重算
3. **路線更新**：透過 WebSocket 推送更新至客戶端
4. **使用者通知**：顯示 Toast 提示使用者路線已變更

## 票價計算公式

```python
# 基本票價 × 折扣率 + 附加費用
final_price = base_price × discount_rate + additional_fee

# 最低票價保障
final_price = max(final_price, minimum_price[train_type])
```

折扣率表：
| 乘客類型 | 高鐵 | 台鐵區間車 | 台鐵對號車 |
|---------|------|-----------|-----------|
| 全票 | 100% | 100% | 100% |
| 學生票 | 75% | 50% | 50% |
| 敬老票 | 50% | 50% | 50% |
| 愛心票 | 50% | 50% | 50% |
| 來回票 | 95% | 90% | 95% |

## 授權

MIT License
