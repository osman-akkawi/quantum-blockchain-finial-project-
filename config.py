import os
import sys
import uuid
import logging
from dotenv import load_dotenv

# Setup logger
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Node identity
NODE_ID = str(uuid.uuid4())

# Authentication dimensions
AUTH_DIMENSIONS = {
    "KNOWLEDGE": 0,
    "TEMPORAL": 1,
    "NETWORK": 2,
    "BEHAVIORAL": 3,
    "CONTEXTUAL": 4
}

# Security levels
SECURITY_LEVELS = {
    1: {"dimensions": 1, "description": "Basic security"},
    2: {"dimensions": 2, "description": "Standard security"},
    3: {"dimensions": 3, "description": "Enhanced security"},
    4: {"dimensions": 4, "description": "High security"},
    5: {"dimensions": 5, "description": "Maximum security"}
}

# Always use maximum security
DEFAULT_SECURITY_LEVEL = 5

class Config:
    """Enhanced configuration for production-grade blockchain"""
    
    # Environment
    ENV = os.getenv('BLOCKCHAIN_ENV', 'development')
    DEBUG = os.getenv('DEBUG', 'False').lower() in ('true', '1', 't')
    
    # Network settings
    HOST = os.getenv('HOST', '0.0.0.0')
    API_PORT = int(os.getenv('API_PORT', 5000))
    PORT = API_PORT  # Add PORT alias for compatibility
    P2P_PORT = int(os.getenv('P2P_PORT', 8333))
    
    # Database settings
    DB_ENGINE = os.getenv('DB_ENGINE', 'sqlite')
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 5432))
    DB_USER = os.getenv('DB_USER', 'blockchain_user')
    DB_PASSWORD = os.getenv('DB_PASSWORD', 'secure_password_here')
    DB_NAME = os.getenv('DB_NAME', 'quantum_blockchain')
    
    # Redis settings
    REDIS_HOST = os.getenv('REDIS_HOST', '')
    REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
    REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
    REDIS_DB = int(os.getenv('REDIS_DB', 0))
    
    # Blockchain settings - PRODUCTION OPTIMIZED CONFIG
    INITIAL_DIFFICULTY = int(os.getenv('INITIAL_DIFFICULTY', 4 if ENV == 'production' else 2))
    BLOCK_REWARD = float(os.getenv('BLOCK_REWARD', 1.0))
    HALVING_INTERVAL = int(os.getenv('HALVING_INTERVAL', 210000))
    MAX_BLOCK_SIZE = int(os.getenv('MAX_BLOCK_SIZE', 1048576))
    BLOCK_TIME_TARGET = int(os.getenv('BLOCK_TIME_TARGET', 600 if ENV == 'production' else 5))  # 10 minutes for production, 5 seconds for development
    DIFFICULTY_ADJUSTMENT_INTERVAL = int(os.getenv('DIFFICULTY_ADJUSTMENT_INTERVAL', 2016 if ENV == 'production' else 10))  # Every 2016 blocks for production, 10 for development
    
    # Environment-specific configuration validation
    @classmethod
    def validate_config(cls):
        """Validate configuration based on environment"""
        if cls.ENV == 'production':
            # Production validation
            if cls.INITIAL_DIFFICULTY < 4:
                raise ValueError("Production difficulty too low - minimum 4 required")
            if cls.BLOCK_TIME_TARGET < 60:
                raise ValueError("Production block time too fast - minimum 60 seconds required")
            if cls.JWT_SECRET == 'dev_jwt_secret_change_in_production':
                raise ValueError("Production JWT secret not set - change from default")
        
        logger.info(f"Configuration validated for {cls.ENV} environment")
    
    # Configuration hot-reloading support
    @classmethod
    def reload_config(cls):
        """Reload configuration from environment variables"""
        import importlib
        importlib.reload(sys.modules[__name__])
        logger.info("Configuration reloaded")
    
    # Mining settings
    AUTO_MINE = os.getenv('AUTO_MINE', 'True').lower() in ('true', '1', 't')
    MINING_THREADS = int(os.getenv('MINING_THREADS', 4))
    
    # Security settings
    JWT_SECRET = os.getenv('JWT_SECRET', 'dev_jwt_secret_change_in_production')
    if ENV == 'production' and JWT_SECRET == 'dev_jwt_secret_change_in_production':
        raise ValueError("JWT_SECRET must be set for production")
    
    API_RATE_LIMIT = os.getenv('API_RATE_LIMIT', '100 per minute')
    MAX_TRANSACTION_SIZE = int(os.getenv('MAX_TRANSACTION_SIZE', 100000))
    
    # CORS settings - Updated for React Vite
    CORS_ORIGINS = os.getenv('CORS_ORIGINS', 'http://localhost:5173,http://localhost:3000').split(',')
    ENABLE_HTTPS = os.getenv('ENABLE_HTTPS', 'False').lower() in ('true', '1', 't')
    SSL_CERT_PATH = os.getenv('SSL_CERT_PATH')
    SSL_KEY_PATH = os.getenv('SSL_KEY_PATH')
    SESSION_TIMEOUT = int(os.getenv('SESSION_TIMEOUT', 3600))
    MAX_LOGIN_ATTEMPTS = int(os.getenv('MAX_LOGIN_ATTEMPTS', 5))
    LOCKOUT_DURATION = int(os.getenv('LOCKOUT_DURATION', 900))
    
    # P2P Network settings
    MAX_PEERS = int(os.getenv('MAX_PEERS', 125))
    PEER_DISCOVERY_INTERVAL = int(os.getenv('PEER_DISCOVERY_INTERVAL', 300))
    PEER_PING_INTERVAL = int(os.getenv('PEER_PING_INTERVAL', 60))
    PEER_TIMEOUT = int(os.getenv('PEER_TIMEOUT', 120))
    INITIAL_PEERS = os.getenv('INITIAL_PEERS', '').split(',') if os.getenv('INITIAL_PEERS') else []
    
    # Mempool settings
    MAX_MEMPOOL_SIZE = int(os.getenv('MAX_MEMPOOL_SIZE', 50000))
    MEMPOOL_EXPIRY = int(os.getenv('MEMPOOL_EXPIRY', 86400))
    MIN_RELAY_FEE = float(os.getenv('MIN_RELAY_FEE', 0.00001))
    
    # Performance settings
    CACHE_TTL = int(os.getenv('CACHE_TTL', 300))
    DB_POOL_SIZE = int(os.getenv('DB_POOL_SIZE', 20))
    DB_POOL_MAX_OVERFLOW = int(os.getenv('DB_POOL_MAX_OVERFLOW', 40))
    
    # Monitoring settings
    ENABLE_METRICS = os.getenv('ENABLE_METRICS', 'True').lower() in ('true', '1', 't')
    METRICS_PORT = int(os.getenv('METRICS_PORT', 9090))
    
    # Paths
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    LOG_DIR = os.path.join(BASE_DIR, 'logs')
    TEMP_DIR = os.path.join(BASE_DIR, 'tmp')
    
    @classmethod
    def get_db_url(cls):
        """Get database URL"""
        if cls.DB_ENGINE == 'postgres':
            return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"
        else:
            return f"sqlite:///{os.path.join(cls.DATA_DIR, 'blockchain.db')}"
    
    @classmethod
    def ensure_directories(cls):
        """Ensure all required directories exist"""
        for dir_path in [cls.DATA_DIR, cls.LOG_DIR, cls.TEMP_DIR]:
            os.makedirs(dir_path, exist_ok=True)

# Ensure directories on import
Config.ensure_directories()