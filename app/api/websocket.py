"""
WebSocket Handlers for Real-time Updates
WebSocket 處理器 - 即時更新
"""
from flask_socketio import emit, join_room, leave_room
from app.services.delay_monitor import get_delay_monitor, DelayAlert

# 連線的客户端
_connected_clients = set()


def register_handlers(socketio):
    """註冊 WebSocket 事件處理器"""
    
    @socketio.on('connect')
    def handle_connect():
        """處理客戶端連線"""
        from flask import request
        client_id = request.sid
        _connected_clients.add(client_id)
        print(f"Client connected: {client_id}")
        emit('connected', {'sid': client_id})
    
    @socketio.on('disconnect')
    def handle_disconnect():
        """處理客戶端斷線"""
        from flask import request
        client_id = request.sid
        _connected_clients.discard(client_id)
        print(f"Client disconnected: {client_id}")
    
    @socketio.on('subscribe_delays')
    def handle_subscribe_delays(data):
        """訂閱延遲更新"""
        from flask import request
        lines = data.get('lines', ['TRA', 'THSR'])
        room = f"delays_{'-'.join(sorted(lines))}"
        join_room(room)
        print(f"Client {request.sid} subscribed to {room}")
        emit('subscribed', {'room': room})
    
    @socketio.on('unsubscribe_delays')
    def handle_unsubscribe_delays(data):
        """取消訂閱延遲更新"""
        from flask import request
        lines = data.get('lines', ['TRA', 'THSR'])
        room = f"delays_{'-'.join(sorted(lines))}"
        leave_room(room)
        emit('unsubscribed', {'room': room})
    
    @socketio.on('search_updates')
    def handle_search_updates(data):
        """訂閱特定搜尋結果更新"""
        search_id = data.get('search_id')
        if search_id:
            room = f"search_{search_id}"
            join_room(room)
            emit('subscribed', {'room': room, 'search_id': search_id})
    
    # 註冊延遲監控回呼
    monitor = get_delay_monitor()
    monitor.add_listener(lambda alerts: _broadcast_delay_updates(socketio, alerts))


def _broadcast_delay_updates(socketio, alerts: list):
    """廣播延遲更新至所有訂閱的客戶端"""
    if not alerts:
        return
    
    # 格式化警示資料
    alert_data = []
    for alert in alerts:
        alert_data.append({
            "train_number": alert.train_number,
            "delay_minutes": alert.delay_minutes,
            "severity": alert.severity,
            "reason": alert.reason,
            "timestamp": alert.timestamp.isoformat()
        })
    
    # 廣播至所有連線客戶端
    socketio.emit('delay_update', {
        "alerts": alert_data,
        "count": len(alerts)
    }, broadcast=True)
    
    # 根據線路分別廣播
    tra_alerts = [a for a in alert_data if 'THSR' not in a['train_number']]
    thsr_alerts = [a for a in alert_data if 'THSR' in a['train_number']]
    
    if tra_alerts:
        socketio.emit('delay_update', {
            "alerts": tra_alerts,
            "line": "TRA"
        }, room='delays_TRA')
    
    if thsr_alerts:
        socketio.emit('delay_update', {
            "alerts": thsr_alerts,
            "line": "THSR"
        }, room='delays_THSR')


def notify_route_update(socketio, search_id: str, new_route: dict):
    """通知特定路線更新"""
    room = f"search_{search_id}"
    socketio.emit('route_update', {
        "search_id": search_id,
        "route": new_route
    }, room=room)


def notify_reroute_needed(socketio, search_id: str, affected_trains: list, message: str):
    """通知需要重新計算路線"""
    room = f"search_{search_id}"
    socketio.emit('reroute_needed', {
        "search_id": search_id,
        "affected_trains": affected_trains,
        "message": message
    }, room=room)
