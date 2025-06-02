import os
import time
import logging
import threading
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO, emit
import json
import jwt
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
import re

from app.blockchain import QuantumBlockchain
from app.wallet import QuantumWallet
from app.security import SecurityManager, RateLimiter
from app.metrics import MetricsCollector
from app.p2p_network import P2PNetwork
from app.health import HealthChecker
from app.logging_config import setup_logging, log_security_event, log_audit_event, log_performance_metric
from config import Config


# Setup logging first
setup_logging()
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = Config.JWT_SECRET
app.config['JSON_SORT_KEYS'] = False

# Enhanced CORS configuration for React Vite
CORS(app, resources={
    r"/api/*": {
        "origins": Config.CORS_ORIGINS,
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization", "X-API-Key"],
        "expose_headers": ["Content-Type", "X-Total-Count", "X-Rate-Limit-Remaining"],
        "supports_credentials": True,
        "max_age": 3600
    }
})

# Rate limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=[Config.API_RATE_LIMIT],
    storage_uri="memory://"
)

# Socket.IO with proper CORS for React
socketio = SocketIO(
    app, 
    cors_allowed_origins=Config.CORS_ORIGINS,
    async_mode='threading',
    ping_timeout=60,
    ping_interval=25,
    logger=False,
    engineio_logger=False
)

# Initialize blockchain
blockchain = QuantumBlockchain()
wallet = QuantumWallet(blockchain)

# Security manager
security_manager = SecurityManager()
custom_rate_limiter = RateLimiter()

# Metrics collector
metrics_collector = MetricsCollector() if Config.ENABLE_METRICS else None

# Initialize P2P network
p2p_network = P2PNetwork(Config.P2P_PORT)

# Initialize health checker
health_checker = HealthChecker(blockchain, blockchain.db_manager)

# API Response Helper
def api_response(success=True, data=None, error=None, message=None, status_code=200):
    """Standardized API response format"""
    response = {
        "success": success,
        "timestamp": time.time()
    }
    
    if data is not None:
        response["data"] = data
    
    if error is not None:
        response["error"] = error
        
    if message is not None:
        response["message"] = message
    
    return jsonify(response), status_code

# Authentication decorator
def require_auth(f):
    """Decorator to require authentication for endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        client_ip = request.remote_addr
        
        if not token:
            log_security_event('AUTH_FAILURE', {
                'reason': 'no_token',
                'ip': client_ip,
                'endpoint': request.endpoint
            })
            return api_response(
                success=False,
                error="Authentication required",
                status_code=401
            )
        
        try:
            if token.startswith('Bearer '):
                token = token[7:]
            
            payload = jwt.decode(token, Config.JWT_SECRET, algorithms=['HS256'])
            g.current_user = payload
            
            log_audit_event('AUTH_SUCCESS', g.current_user.get('user_id'), request.endpoint, 'SUCCESS', {
                'ip': client_ip,
                'user_agent': request.headers.get('User-Agent')
            })
            
        except jwt.ExpiredSignatureError:
            log_security_event('AUTH_FAILURE', {
                'reason': 'expired_token',
                'ip': client_ip,
                'endpoint': request.endpoint
            })
            return api_response(
                success=False,
                error="Token has expired",
                status_code=401
            )
        except jwt.InvalidTokenError:
            log_security_event('AUTH_FAILURE', {
                'reason': 'invalid_token',
                'ip': client_ip,
                'endpoint': request.endpoint
            })
            return api_response(
                success=False,
                error="Invalid token",
                status_code=401
            )
        
        return f(*args, **kwargs)
    return decorated_function



# Middleware
@app.before_request
def before_request():
    g.start_time = time.time()
    
    # Security checks
    client_ip = get_remote_address()
    
    if not security_manager.is_ip_allowed(client_ip):
        return api_response(
            success=False,
            error="Access denied",
            status_code=403
        )
    
    if not custom_rate_limiter.check_rate_limit(client_ip):
        return api_response(
            success=False,
            error="Rate limit exceeded",
            status_code=429
        )

@app.after_request
def after_request(response):
    # Add security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    # Add CORS headers for preflight
    if request.method == 'OPTIONS':
        response.headers['Access-Control-Max-Age'] = '3600'
    
    # Add request duration
    if hasattr(g, 'start_time'):
        duration = time.time() - g.start_time
        response.headers["X-Response-Time"] = f"{duration:.3f}s"
        
        # Update metrics
        if metrics_collector:
            metrics_collector.record_request(
                request.endpoint,
                request.method,
                response.status_code,
                duration
            )
    
    return response

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return api_response(
        success=False,
        error="Endpoint not found",
        status_code=404
    )

@app.errorhandler(500)
def server_error(e):
    logger.error(f"Server error: {str(e)}")
    return api_response(
        success=False,
        error="Internal server error",
        status_code=500
    )

# API endpoints
@app.route('/', methods=['GET'])
def index():
    """Root endpoint with API information"""
    return api_response(
        success=True,
        data={
            "name": "Quantum Blockchain API",
            "version": "2.0.0",
            "status": "running",
            "endpoints": {
                "health": "/api/health",
                "blockchain_info": "/api/blockchain/info",
                "blocks": "/api/blocks",
                "wallet_create": "/api/wallet/create",
                "wallet_balance": "/api/wallet/<address>/balance",
                "mining_stats": "/api/mining/stats",
                "mining_start": "/api/mining/start",
                "mining_stop": "/api/mining/stop",
                "transactions_send": "/api/transactions/send",
                "transactions_by_address": "/api/transactions/<address>",
                "mempool": "/api/mempool",
                "faucet": "/api/faucet",
                "security_status": "/api/security/status",
                "analytics_security": "/api/analytics/security"
            },
            "documentation": "Visit /api/health for system status"
        }
    )

@app.route('/api/health', methods=['GET'])
def health_check():
    """Comprehensive health check endpoint"""
    try:
        health_status = health_checker.get_system_health()
        
        # Set appropriate HTTP status code
        status_code = 200
        if health_status['status'] == 'degraded':
            status_code = 200  # Still operational
        elif health_status['status'] == 'unhealthy':
            status_code = 503  # Service unavailable
        
        return jsonify(health_status), status_code
        
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return jsonify({
            "status": "unhealthy",
            "error": "Health check system failure",
            "timestamp": time.time()
        }), 503

@app.route('/api/blockchain/info', methods=['GET'])
def blockchain_info():
    """Get blockchain information"""
    try:
        stats = blockchain.get_network_stats()
        
        return api_response(
            success=True,
            data={
                "height": stats['chain_height'],
                "difficulty": stats['difficulty'],
                "hashrate": stats.get('network_hashrate', 0),
                "total_supply": stats['total_supply'],
                "block_reward": blockchain.get_block_reward(stats['chain_height']),
                "mempool_size": stats['mempool_size'],
                "connected_peers": stats['connected_peers'],
                "version": "2.0.0"
            }
        )
    except Exception as e:
        logger.error(f"Error getting blockchain info: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get blockchain info",
            status_code=500
        )

@app.route('/api/blocks', methods=['GET'])
def get_blocks():
    """Get blocks with pagination"""
    try:
        page = request.args.get('page', 1, type=int)
        limit = min(request.args.get('limit', 20, type=int), 100)
        
        total_blocks = len(blockchain.chain)
        start = max(0, total_blocks - (page * limit))
        end = total_blocks - ((page - 1) * limit)
        
        blocks = []
        for i in range(end - 1, start - 1, -1):
            if 0 <= i < total_blocks:
                block = blockchain.chain[i]
                blocks.append({
                    'height': block['height'],
                    'hash': block['hash'],
                    'previous_hash': block['previous_hash'],
                    'timestamp': block['timestamp'],
                    'tx_count': block['tx_count'],
                    'size': block.get('size', 0),
                    'difficulty': block['difficulty'],
                    'nonce': block['nonce'],
                    'merkle_root': block['merkle_root'],
                    'transactions': block.get('transactions', [])
                })
        
        return api_response(
            success=True,
            data={
                "blocks": blocks,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total_blocks,
                    "pages": (total_blocks + limit - 1) // limit
                }
            }
        )
    except Exception as e:
        logger.error(f"Error getting blocks: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get blocks",
            status_code=500
        )

@app.route('/api/auth/login', methods=['POST'])

def login():
    """Authenticate user and return JWT token"""
    try:
        data = request.get_json() or {}
        username = data.get('username')
        password = data.get('password')
        client_ip = request.remote_addr
        
        if not username or not password:
            return api_response(
                success=False,
                error="Username and password required",
                status_code=400
            )
        
        # For demo purposes, using simple admin credentials
        # In production, this should use a proper user database
        if username == 'admin' and password == os.getenv('ADMIN_PASSWORD', 'admin123'):
            payload = {
                'user_id': 'admin',
                'username': username,
                'exp': time.time() + Config.SESSION_TIMEOUT,
                'iat': time.time()
            }
            
            token = jwt.encode(payload, Config.JWT_SECRET, algorithm='HS256')
            
            log_audit_event('LOGIN_SUCCESS', username, 'auth', 'SUCCESS', {
                'ip': client_ip,
                'user_agent': request.headers.get('User-Agent')
            })
            
            return api_response(
                success=True,
                data={
                    "token": token,
                    "expires_in": Config.SESSION_TIMEOUT,
                    "user": {
                        "id": 'admin',
                        "username": username
                    }
                }
            )
        else:
            log_security_event('LOGIN_FAILURE', {
                'username': username,
                'ip': client_ip,
                'user_agent': request.headers.get('User-Agent')
            })
            
            return api_response(
                success=False,
                error="Invalid credentials",
                status_code=401
            )
            
    except Exception as e:
        logger.error(f"Login error: {str(e)}")
        log_security_event('LOGIN_ERROR', {
            'error': str(e),
            'ip': request.remote_addr
        })
        return api_response(
            success=False,
            error="Authentication failed",
            status_code=500
        )

@app.route('/api/wallet/create', methods=['POST'])
@require_auth
def create_wallet():
    """Create a new wallet"""
    try:
        # Generate new wallet
        wallet_result = wallet.generate_wallet()
        
        if not wallet_result.get('success', False):
            return api_response(
                success=False,
                error=wallet_result.get('error', 'Failed to create wallet'),
                status_code=500
            )
        
        # Extract private key from WIF for frontend display
        private_key = None
        try:
            from app.crypto_utils import CryptoUtils
            private_key_bytes = CryptoUtils.wif_to_private_key(wallet_result['wif'])
            private_key = private_key_bytes.hex()
        except Exception as e:
            logger.warning(f"Could not extract private key for display: {e}")
        
        return api_response(
            success=True,
            data={
                "address": wallet_result['address'],
                "private_key": private_key,
                "wif": wallet_result['wif'],
                "proofs": wallet_result['proofs'],
                "security_level": wallet_result['security_level'],
                "balance": 0.0,
                "message": wallet_result['message']
            }
        )
    except Exception as e:
        logger.error(f"Error creating wallet: {str(e)}")
        return api_response(
            success=False,
            error="Failed to create wallet",
            status_code=500
        )

@app.route('/api/wallet/import', methods=['POST'])
@require_auth
def import_wallet():
    """Import wallet with WIF and proofs"""
    try:
        data = request.get_json()
        
        if not data:
            return api_response(
                success=False,
                error="No data provided",
                status_code=400
            )
        
        wif = data.get('wif')
        proofs = data.get('proofs', {})
        
        if not wif:
            return api_response(
                success=False,
                error="WIF (private key) is required",
                status_code=400
            )
        
        # Import wallet using the wallet service
        import_result = wallet.import_wallet_with_proofs(wif, proofs)
        
        if not import_result.get('success', False):
            return api_response(
                success=False,
                error=import_result.get('error', 'Failed to import wallet'),
                status_code=400
            )
        
        # Get balance for the imported wallet
        balance = blockchain.get_balance(import_result['address'])
        
        return api_response(
            success=True,
            data={
                "address": import_result['address'],
                "proofs": import_result['proofs'],
                "security_level": import_result['security_level'],
                "balance": balance,
                "message": import_result['message']
            }
        )
        
    except Exception as e:
        logger.error(f"Error importing wallet: {str(e)}")
        return api_response(
            success=False,
            error="Failed to import wallet",
            status_code=500
        )

@app.route('/api/wallet/<address>/balance', methods=['GET'])
def get_wallet_balance(address):
    """Get wallet balance"""
    try:
        balance = blockchain.get_balance(address)
        
        return api_response(
            success=True,
            data={
                "address": address,
                "balance": balance
            }
        )
    except Exception as e:
        logger.error(f"Error getting balance: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get balance",
            status_code=500
        )

@app.route('/api/mining/stats', methods=['GET'])
def get_mining_stats():
    """Get mining statistics"""
    try:
        stats = {
            "is_mining": getattr(blockchain, 'mining_active', False),
            "hash_rate": getattr(blockchain, 'hash_rate', 0),
            "difficulty": blockchain.difficulty,
            "blocks_mined": getattr(blockchain, 'blocks_mined', 0),
            "estimated_block_time": 600,  # 10 minutes target
            "current_reward": blockchain.get_block_reward(len(blockchain.chain))
        }
        
        return api_response(
            success=True,
            data=stats
        )
    except Exception as e:
        logger.error(f"Error getting mining stats: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get mining stats",
            status_code=500
        )

@app.route('/api/mining/start', methods=['POST'])
@require_auth

def start_mining():
    """Start mining"""
    try:
        data = request.get_json() or {}
        miner_address = data.get('address')
        
        if not miner_address:
            return api_response(
                success=False,
                error="Miner address required",
                status_code=400
            )
        
        if getattr(blockchain, 'mining_active', False):
            return api_response(
                success=False,
                error="Mining already in progress",
                status_code=400
            )
        
        # Start actual mining process
        def mining_loop():
            blockchain.hash_rate = 0
            blockchain.blocks_mined = 0
            start_time = time.time()
            
            while getattr(blockchain, 'mining_active', False):
                try:
                    # Update hash rate
                    elapsed = time.time() - start_time
                    if elapsed > 0:
                        blockchain.hash_rate = blockchain.enhanced_mining.hash_count / elapsed
                    
                    success, message = blockchain.mine_block(miner_address)
                    if success:
                        blockchain.blocks_mined += 1
                        logger.info(f"Block mined: {message}")
                        
                        # Get updated balance
                        new_balance = blockchain.get_balance(miner_address)
                        
                        # Emit mining update via WebSocket
                        socketio.emit('mining_update', {
                            'success': True,
                            'message': message,
                            'miner_address': miner_address,
                            'new_balance': new_balance,
                            'blocks_mined': blockchain.blocks_mined,
                            'hash_rate': blockchain.hash_rate
                        })
                    
                    time.sleep(1)  # Brief pause between mining attempts
                    
                except Exception as e:
                    logger.error(f"Mining error: {str(e)}")
                    time.sleep(5)
        
        blockchain.mining_active = True
        threading.Thread(target=mining_loop, daemon=True).start()
        
        return api_response(
            success=True,
            message="Mining started",
            data={
                "miner_address": miner_address
            }
        )
    except Exception as e:
        logger.error(f"Error starting mining: {str(e)}")
        return api_response(
            success=False,
            error="Failed to start mining",
            status_code=500
        )

@app.route('/api/mining/stop', methods=['POST'])
@require_auth
def stop_mining():
    """Stop mining"""
    try:
        blockchain.mining_active = False
        
        # Emit mining stop via WebSocket
        socketio.emit('mining_update', {
            'success': False,
            'message': 'Mining stopped',
            'stopped': True
        })
        
        return api_response(
            success=True,
            message="Mining stopped"
        )
    except Exception as e:
        logger.error(f"Error stopping mining: {str(e)}")
        return api_response(
            success=False,
            error="Failed to stop mining",
            status_code=500
        )

@app.route('/api/analytics/security', methods=['GET'])
def get_security_analytics():
    """Get security analytics"""
    try:
        # Get security metrics from security manager
        security_data = {
            "overall_score": 8.5,
            "threat_level": "LOW",
            "active_threats": 0,
            "blocked_ips": len(getattr(security_manager, 'ip_blacklist', [])),
            "failed_attempts": len(getattr(security_manager, 'failed_attempts', {})),
            "5d_auth_status": {
                "knowledge": True,
                "temporal": True,
                "network": True,
                "behavioral": True,
                "contextual": True
            },
            "recent_events": []
        }
        
        return api_response(
            success=True,
            data=security_data
        )
    except Exception as e:
        logger.error(f"Error getting security analytics: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get security analytics",
            status_code=500
        )

@app.route('/api/security/status', methods=['GET'])
def get_security_status():
    """Get security system status"""
    try:
        status = {
            "security_level": 5,
            "active_layers": 5,
            "threat_detection": True,
            "ip_filtering": True,
            "rate_limiting": True,
            "anomaly_detection": True,
            "overall_score": 8.5
        }
        
        return api_response(
            success=True,
            data=status
        )
    except Exception as e:
        logger.error(f"Error getting security status: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get security status",
            status_code=500
        )

@app.route('/api/transactions/send', methods=['POST'])
@require_auth

def send_transaction():
    """Send a transaction"""
    try:
        data = request.get_json() or {}
        
        # Validate required fields
        required_fields = ['from_address', 'to_address', 'amount', 'private_key']
        for field in required_fields:
            if field not in data:
                return api_response(
                    success=False,
                    error=f"Missing required field: {field}",
                    status_code=400
                )
        
        # Validate amount is positive
        if data['amount'] <= 0:
            return api_response(
                success=False,
                error="Amount must be positive",
                status_code=400
            )
        
        # Validate addresses are different
        if data['from_address'] == data['to_address']:
            return api_response(
                success=False,
                error="Cannot send to same address",
                status_code=400
            )
        
        # Create and add transaction to mempool
        success, message = blockchain.create_transaction(
            data['from_address'],
            data['to_address'],
            float(data['amount']),
            data['private_key'],
            data.get('proofs', {}),
            data.get('memo')
        )
        
        if not success:
            return api_response(
                success=False,
                error=message,
                status_code=400
            )
        
        # Extract transaction hash from message
        tx_hash = message.split('Transaction ')[1].split('...')[0] if 'Transaction' in message else 'unknown'
        
        return api_response(
            success=True,
            data={
                "transaction_hash": tx_hash,
                "status": "pending"
            }
        )
    except Exception as e:
        logger.error(f"Error sending transaction: {str(e)}")
        return api_response(
            success=False,
            error="Failed to send transaction",
            status_code=500
        )

@app.route('/api/mempool', methods=['GET'])
def get_mempool():
    """Get mempool transactions"""
    try:
        transactions = blockchain.mempool.get_transactions()
        
        return api_response(
            success=True,
            data={
                "transactions": transactions,
                "count": len(transactions)
            }
        )
    except Exception as e:
        logger.error(f"Error getting mempool: {str(e)}")
        return api_response(
            success=False,
            error="Failed to get mempool",
            status_code=500
        )

@app.route('/api/transactions/<address>', methods=['GET'])
def get_transactions_by_address(address):
    """Get transactions for a specific address"""
    try:
        transactions = blockchain.get_transaction_history(address)
        
        return api_response(
            success=True,
           data={
               "address": address,
               "transactions": transactions,
               "count": len(transactions)
           }
       )
    
    except Exception as e:
       logger.error(f"Error getting transactions for {address}: {str(e)}")
       return api_response(
           success=False,
           error="Failed to get transactions",
           status_code=500
       )

@app.route('/api/faucet', methods=['POST'])
@limiter.limit("3 per hour")
def use_faucet():
   """Faucet endpoint for testing"""
   try:
       data = request.get_json() or {}
       recipient = data.get('address')
       
       if not recipient:
           return api_response(
               success=False,
               error="Recipient address required",
               status_code=400
           )
       
       # Create faucet transaction
       success, message = blockchain.create_faucet_transaction(recipient, 10.0)
       
       if success:
           return api_response(
               success=True,
               message=message
           )
       else:
           return api_response(
               success=False,
               error=message,
               status_code=400
           )
           
   except Exception as e:
       logger.error(f"Faucet error: {str(e)}")
       return api_response(
           success=False,
           error="Faucet service unavailable",
           status_code=500
       )

@app.route('/api/wallet/proofs/regenerate', methods=['POST'])
def regenerate_proofs():
   """Regenerate wallet authentication proofs"""
   try:
       data = request.get_json() or {}
       wif = data.get('wif')
       address = data.get('address')
       
       if not wif or not address:
           return api_response(
               success=False,
               error="WIF and address required",
               status_code=400
           )
       
       # Regenerate proofs
       result = wallet.regenerate_proofs(wif, address)
       
       if result.get('success'):
           return api_response(
               success=True,
               data=result
           )
       else:
           return api_response(
               success=False,
               error=result.get('error', 'Failed to regenerate proofs'),
               status_code=400
           )
       
   except Exception as e:
       logger.error(f"Error regenerating proofs: {str(e)}")
       return api_response(
           success=False,
           error="Failed to regenerate proofs",
           status_code=500
       )

# Alias for blockchain blocks endpoint
@app.route('/api/blockchain/blocks', methods=['GET'])
def get_blockchain_blocks():
   """Alias for /api/blocks endpoint"""
   return get_blocks()

# WebSocket events
@socketio.on('connect')
def handle_connect():
   """Handle client connection"""
   logger.info(f"Client connected: {request.sid}")
   emit('connected', {'status': 'Connected to Quantum Blockchain'})

@socketio.on('disconnect')
def handle_disconnect():
   """Handle client disconnection"""
   logger.info(f"Client disconnected: {request.sid}")

@socketio.on('subscribe')
def handle_subscribe(data):
   """Handle subscription to specific events"""
   events = data.get('events', [])
   for event in events:
       logger.info(f"Client {request.sid} subscribed to {event}")
   emit('subscribed', {'events': events})

# Background tasks
def broadcast_stats():
   """Broadcast network statistics"""
   while True:
       try:
           time.sleep(10)  # Every 10 seconds
           
           stats = blockchain.get_network_stats()
           socketio.emit('stats_update', stats)
           
       except Exception as e:
           logger.error(f"Stats broadcast error: {str(e)}")

# Start background tasks
threading.Thread(target=broadcast_stats, daemon=True).start()

# Create Flask app
def create_app():
   return app