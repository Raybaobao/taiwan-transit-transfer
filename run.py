"""
Taiwan Transit Smart Transfer System
Flask Application Entry Point
"""
from app import app, socketio

if __name__ == '__main__':
    print("=" * 60)
    print("  Smart Transit - Taiwan Railway & THSR Route Finder")
    print("=" * 60)
    print("\n  Server starting at http://localhost:5000")
    print("  API Endpoints:")
    print("    - GET  /api/stations        - List all stations")
    print("    - POST /api/search          - Search routes")
    print("    - GET  /api/delays          - Get delay information")
    print("    - GET  /api/prices          - Get ticket prices")
    print("\n  WebSocket Events:")
    print("    - delay_update             - Real-time delay updates")
    print("    - route_update             - Route change notifications")
    print("\n  Press Ctrl+C to stop the server")
    print("=" * 60 + "\n")
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)
