#!/usr/bin/env python3
"""
Quantum Blockchain Backend - Development Server
Run this file for development mode with hot reloading
"""

import os
import sys
from config import Config
from api import create_app, socketio

def main():
    """Run the development server"""
    print("🚀 Starting Quantum Blockchain Backend (Development Mode)")
    print(f"📍 Server will run on http://{Config.HOST}:{Config.API_PORT}")
    print("🔄 Auto-reload enabled for development")
    print("=" * 60)
    
    # Create Flask app
    app = create_app()
    
    # Run with Socket.IO support
    socketio.run(
        app,
        host=Config.HOST,
        port=Config.API_PORT,
        debug=Config.DEBUG,
        use_reloader=True,  # Enable reloader for development
        log_output=True
    )

if __name__ == '__main__':
    main()