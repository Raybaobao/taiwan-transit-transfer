"""
Discount Calculator for Taiwan Transit System
台灣鐵路票價折扣計算模組
"""
from app.models import PassengerType, TrainType

class DiscountCalculator:
    """
    票價折扣計算器
    
    支援的乘客類型：
    - 全票 (adult): 無折扣
    - 學生票 (student): 學生證優惠
    - 敬老票 (elderly): 65歲以上
    - 愛心票 (disabled): 身心障礙者
    - 來回票 (round_trip): 來回優惠
    
    支援的列車類型：
    - 高鐵 (THSR): 特定折扣
    - 台鐵區間車 (TRA_LOCAL): 基本票價
    - 台鐵自強/莒光 (TRA_EXPRESS): 復興號折扣
    """
    
    # 折扣率表
    DISCOUNT_RATES = {
        PassengerType.ADULT: {
            TrainType.THSR: 1.0,
            TrainType.TRA_LOCAL: 1.0,
            TrainType.TRA_EXPRESS: 1.0,
            TrainType.TRA_FAST: 1.0,
            TrainType.TRA_PARKING: 1.0,
        },
        PassengerType.STUDENT: {
            TrainType.THSR: 0.75,      # 高鐵75折
            TrainType.TRA_LOCAL: 0.5,   # 區間車5折
            TrainType.TRA_EXPRESS: 0.5, # 對號車5折
            TrainType.TRA_FAST: 0.5,
            TrainType.TRA_PARKING: 0.5,
        },
        PassengerType.ELDERLY: {
            TrainType.THSR: 0.5,       # 高鐵5折
            TrainType.TRA_LOCAL: 0.5,   # 區間車5折
            TrainType.TRA_EXPRESS: 0.5,
            TrainType.TRA_FAST: 0.5,
            TrainType.TRA_PARKING: 0.5,
        },
        PassengerType.DISABLED: {
            TrainType.THSR: 0.5,        # 高鐵5折
            TrainType.TRA_LOCAL: 0.5,   # 區間車5折
            TrainType.TRA_EXPRESS: 0.5,
            TrainType.TRA_FAST: 0.5,
            TrainType.TRA_PARKING: 0.5,
        },
        PassengerType.ROUND_TRIP: {
            TrainType.THSR: 0.95,       # 高鐵來回95折
            TrainType.TRA_LOCAL: 0.9,   # 區間車來回9折
            TrainType.TRA_EXPRESS: 0.95, # 對號車來回95折
            TrainType.TRA_FAST: 0.95,
            TrainType.TRA_PARKING: 0.9,
        }
    }
    
    # 最低票價（元）
    MINIMUM_PRICES = {
        TrainType.THSR: 40,      # 高鐵最低40元
        TrainType.TRA_LOCAL: 15, # 台鐵最低15元
        TrainType.TRA_EXPRESS: 40,
        TrainType.TRA_FAST: 40,
        TrainType.TRA_PARKING: 30,
    }
    
    # 附加費用（部分班次有額外費用）
    ADDITIONAL_FEES = {
        TrainType.THSR: 0,        # 無附加費用
        TrainType.TRA_LOCAL: 0,
        TrainType.TRA_EXPRESS: 10, # 自強號附加費
        TrainType.TRA_FAST: 5,     # 區間快車附加費
        TrainType.TRA_PARKING: 0,
    }
    
    @classmethod
    def apply_discount(
        cls,
        base_price: int,
        passenger_type: PassengerType,
        train_type: TrainType
    ) -> int:
        """
        計算折扣後的票價
        
        Args:
            base_price: 原始票價
            passenger_type: 乘客類型
            train_type: 列車類型
        
        Returns:
            折扣後票價（向下取整至元）
        """
        # 取得折扣率
        discount_rate = cls.DISCOUNT_RATES.get(
            passenger_type, 
            cls.DISCOUNT_RATES[PassengerType.ADULT]
        ).get(
            train_type,
            1.0
        )
        
        # 計算折扣後票價
        discounted_price = base_price * discount_rate
        
        # 加上附加費用
        additional_fee = cls.ADDITIONAL_FEES.get(train_type, 0)
        final_price = discounted_price + additional_fee
        
        # 檢查最低票價
        minimum_price = cls.MINIMUM_PRICES.get(train_type, 0)
        final_price = max(final_price, minimum_price)
        
        # 四捨五入至元
        return round(final_price)
    
    @classmethod
    def get_discount_rate(
        cls,
        passenger_type: PassengerType,
        train_type: TrainType
    ) -> float:
        """取得特定組合的折扣率"""
        return cls.DISCOUNT_RATES.get(
            passenger_type,
            cls.DISCOUNT_RATES[PassengerType.ADULT]
        ).get(train_type, 1.0)
    
    @classmethod
    def get_discount_description(
        cls,
        passenger_type: PassengerType
    ) -> str:
        """取得折扣說明"""
        descriptions = {
            PassengerType.ADULT: "全票",
            PassengerType.STUDENT: "學生票（5-75折）",
            PassengerType.ELDERLY: "敬老票（5折）",
            PassengerType.DISABLED: "愛心票（5折）",
            PassengerType.ROUND_TRIP: "來回票（9-95折）",
        }
        return descriptions.get(passenger_type, "全票")
    
    @classmethod
    def calculate_round_trip_price(
        cls,
        one_way_price: int,
        train_type: TrainType
    ) -> int:
        """計算來回票價格"""
        round_trip_rate = cls.DISCOUNT_RATES[PassengerType.ROUND_TRIP][train_type]
        return round(one_way_price * 2 * round_trip_rate)
    
    @classmethod
    def calculate_group_discount(
        cls,
        tickets: list,
        group_size: int = 10
    ) -> dict:
        """
        計算團體票折扣
        
        Args:
            tickets: 票券清單 [(票價, 乘客類型, 列車類型), ...]
            group_size: 團體人數
        
        Returns:
            {"original_total": int, "discounted_total": int, "savings": int}
        """
        original_total = 0
        discounted_total = 0
        
        for price, passenger_type, train_type in tickets:
            original_total += price
            discounted = cls.apply_discount(price, passenger_type, train_type)
            discounted_total += discounted
        
        # 團體折扣（滿10人打9折）
        if len(tickets) >= group_size:
            discounted_total = round(discounted_total * 0.9)
        
        return {
            "original_total": original_total,
            "discounted_total": discounted_total,
            "savings": original_total - discounted_total,
            "discount_percentage": round((1 - discounted_total/original_total) * 100, 1)
        }
    
    @classmethod
    def get_transfer_discount(
        cls,
        from_train_type: TrainType,
        to_train_type: TrainType
    ) -> float:
        """
        取得轉乘優惠折扣
        
        某些轉乘組合有特殊優惠
        """
        # 台鐵區間車轉乘自強號
        if (from_train_type == TrainType.TRA_LOCAL and 
            to_train_type == TrainType.TRA_EXPRESS):
            return 0.95  # 轉乘優惠95折
        
        # 高鐵轉乘台鐵
        if from_train_type == TrainType.THSR:
            return 0.9  # 高鐵轉台鐵9折
        
        return 1.0  # 無優惠


def calculate_total_price(
    segments: list,
    passenger_type: PassengerType
) -> dict:
    """
    計算多段路線的總票價
    
    Args:
        segments: 路線分段清單
        passenger_type: 乘客類型
    
    Returns:
        {"segments": [...], "subtotal": int, "total": int}
    """
    segment_prices = []
    running_total = 0
    
    for i, segment in enumerate(segments):
        # 檢查轉乘優惠
        if i > 0:
            prev_type = segments[i-1].get('train_type')
            curr_type = segment.get('train_type')
            if prev_type and curr_type:
                transfer_discount = DiscountCalculator.get_transfer_discount(
                    TrainType(prev_type) if isinstance(prev_type, str) else prev_type,
                    TrainType(curr_type) if isinstance(curr_type, str) else curr_type
                )
            else:
                transfer_discount = 1.0
        else:
            transfer_discount = 1.0
        
        # 計算該段票價
        base_price = segment.get('price', 0)
        train_type = segment.get('train_type', TrainType.TRA_LOCAL)
        if isinstance(train_type, str):
            train_type = TrainType(train_type)
        
        discounted_price = DiscountCalculator.apply_discount(
            base_price,
            passenger_type,
            train_type
        )
        
        # 應用轉乘優惠
        final_price = round(discounted_price * transfer_discount)
        running_total += final_price
        
        segment_prices.append({
            "segment_index": i,
            "base_price": base_price,
            "discounted_price": discounted_price,
            "final_price": final_price,
            "transfer_discount": transfer_discount
        })
    
    return {
        "segments": segment_prices,
        "subtotal": sum(s['final_price'] for s in segment_prices),
        "total": running_total
    }
