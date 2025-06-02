#!/usr/bin/env python3
"""
Development startup script with proper initialization
"""
import os
import sys
import time
import logging

# Ensure we're in the right directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def check_requirements():
    """Check if all requirements are installed"""
    try:
        import flask
        import flask_cors
        import flask_socketio
        import jwt
        import psutil
        import cryptography
        logger.info("[OK] All core requirements are installed")
    except ImportError as e:
        logger.error(f"[ERROR] Missing requirement: {e}")
        logger.error("Run: pip install -r requirements.txt")
        sys.exit(1)

def initialize_directories():
    """Create necessary directories"""
    directories = ['data', 'logs', 'tmp']
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        logger.info(f"[OK] Directory '{directory}' is ready")

def main():
    """Main startup function"""
    print("""
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║                    QUANTUM BLOCKCHAIN v2.0                            ║
║                     Development Server                                ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝
    """)
    
    logger.info("Starting development server initialization...")
    
    # Check requirements
    check_requirements()
    
    # Initialize directories
    initialize_directories()
    
    # Import and run the application
    try:
        from api import create_app, socketio
        from config import Config
        
        app = create_app()
        
        logger.info(f"[OK] Starting server on http://{Config.HOST}:{Config.API_PORT}")
        logger.info("[OK] WebSocket support enabled")
        logger.info("[OK] CORS configured for React development")
        logger.info("\nPress CTRL+C to stop the server\n")
        
        socketio.run(
            app,
            host=Config.HOST,
            port=Config.API_PORT,
            debug=Config.DEBUG,
            use_reloader=True,
            log_output=False
        )
        
    except KeyboardInterrupt:
        logger.info("\nShutting down gracefully...")
    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()