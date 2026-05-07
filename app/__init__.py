"""
Taiwan Transit Smart Transfer System - Flask Application Entry Point
智慧轉乘系統主程式
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from flask import Flask, render_template
from flask_cors import CORS
from flask_socketio import SocketIO

# Initialize SocketIO for real-time updates
socketio = SocketIO(cors_allowed_origins="*", async_mode='threading')

def create_app():
    """Application Factory Pattern"""
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    
    # Configuration
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'transit-smart-transfer-2024')
    app.config['TDX_CLIENT_ID'] = os.getenv('TDX_CLIENT_ID', '')
    app.config['TDX_CLIENT_SECRET'] = os.getenv('TDX_CLIENT_SECRET', '')
    
    # Enable CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    
    # Initialize SocketIO with app
    socketio.init_app(app)
    
    # Root route for frontend
    @app.route('/')
    def index():
        return render_template('index.html')
    
    # Register blueprints
    from app.api.routes import api_bp
    app.register_blueprint(api_bp, url_prefix='/api')
    
    # Register WebSocket handlers
    from app.api.websocket import register_handlers
    register_handlers(socketio)
    
    # Initialize services
    from app.services.cache_service import init_cache
    init_cache(app)
    
    return app

app = create_app()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
