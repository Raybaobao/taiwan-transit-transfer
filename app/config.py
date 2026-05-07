"""
Configuration for Transit Router
系統設定
"""
import os

class Config:
    """Flask 設定"""
    
    # Secret Key
    SECRET_KEY = os.getenv('SECRET_KEY', 'transit-smart-transfer-2024')
    
    # TDX API Credentials
    TDX_CLIENT_ID = os.getenv('TDX_CLIENT_ID', '')
    TDX_CLIENT_SECRET = os.getenv('TDX_CLIENT_SECRET', '')
    
    # Redis
    REDIS_URL = os.getenv('REDIS_URL', '')
    
    # Cache TTL (seconds)
    STATION_CACHE_TTL = 86400    # 24小時
    TIMETABLE_CACHE_TTL = 3600    # 1小時
    ROUTE_CACHE_TTL = 300         # 5分鐘
    DELAY_CACHE_TTL = 60          # 1分鐘
    
    # Delay Monitor
    DELAY_CHECK_INTERVAL = 60     # 60秒檢查一次
    REROUTE_THRESHOLD = 10        # 10分鐘以上觸發重算
    
    # Router Settings
    MAX_TRANSFERS = 3             # 最大轉乘次數
    MAX_ROUTE_OPTIONS = 5          # 最多返回路線數
    MAX_ROUTE_DURATION = 180      # 最長乘車時間（分鐘）
    REVERSE_ROUTE_ENABLED = True   # 啟用繞路方案
    
    # Transfer Buffer (minutes)
    BUFFER_SAME_STATION = 5       # 同站轉乘
    BUFFER_WALKING = 10           # 步行轉乘
    BUFFER_BUS = 15               # 公車接駁

config = Config()

def get(key: str, default=None):
    """取得設定值"""
    return getattr(config, key, default)
