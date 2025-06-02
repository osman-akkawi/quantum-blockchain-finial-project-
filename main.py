#!/usr/bin/env python3
"""
Quantum Blockchain - Enterprise Grade Blockchain Platform
Superior to Bitcoin with 5D Authentication System
"""

import os
import sys
import signal
import logging
import threading
import time
from config import Config, NODE_ID
from api import create_app, socketio, blockchain

# Setup logging
def setup_logging():
    """Configure logging"""
    Config.ensure_directories()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # File handler
    file_handler = logging.FileHandler(
        os.path.join(Config.LOG_DIR, 'quantum_blockchain.log')
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if Config.DEBUG else logging.INFO)
    console_handler.setFormatter(formatter)
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if Config.DEBUG else logging.INFO)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # Reduce noise from libraries
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    logging.getLogger('engineio').setLevel(logging.WARNING)
    logging.getLogger('socketio').setLevel(logging.WARNING)

def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger = logging.getLogger(__name__)
    logger.info(f"Received signal {signum}, shutting down...")
    
    # Stop P2P network
    if blockchain.p2p_network:
        blockchain.p2p_network.stop()
    
    # Save blockchain state
    blockchain._save_chain_state()
    
    # Close database
    blockchain.db_manager.close()
    
    sys.exit(0)

def print_banner():
    """Print startup banner"""
    banner = f"""\033[36m
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║                    QUANTUM BLOCKCHAIN v2.0                            ║
║                                                                       ║
║             Enterprise-Grade Blockchain Platform                      ║
║              Superior to Bitcoin & All Others                         ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝\033[0m

\033[32m✓ 5-Dimensional Authentication System
✓ Advanced Consensus Mechanism  
✓ Enterprise Security Features
✓ High Performance Architecture
✓ Flutter-Ready API\033[0m

Configuration:
├─ Environment: {Config.ENV}
├─ API Port: {Config.API_PORT}
├─ P2P Port: {Config.P2P_PORT}
├─ Database: {Config.DB_ENGINE}
├─ Auto-Mining: {Config.AUTO_MINE}
└─ Node ID: {NODE_ID[:8]}...

Blockchain Status:
├─ Height: {len(blockchain.chain)}
├─ Difficulty: {blockchain.difficulty}
├─ Total Supply: {blockchain.stats.get('total_supply', 0):.8f}
└─ Mempool: {blockchain.mempool.size()} transactions

Starting services...
"""
    print(banner)

def main():
    """Main entry point"""
    # Setup logging
    setup_logging()
    logger = logging.getLogger(__name__)
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        # Print banner
        print_banner()
        
        # Create Flask app
        app = create_app()
        
        logger.info("Starting Quantum Blockchain...")
        
        # Start with Socket.IO
        socketio.run(
            app,
            host=Config.HOST,
            port=Config.API_PORT,
            debug=Config.DEBUG,
            use_reloader=False,
            log_output=False
        )
        
    except KeyboardInterrupt:
        logger.info("Shutdown requested")
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Quantum Blockchain stopped")

if __name__ == '__main__':
    main()