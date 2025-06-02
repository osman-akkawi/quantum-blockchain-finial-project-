#!/usr/bin/env python3
"""
Blockchain Application Enhancement Script

This script implements comprehensive enhancements for production readiness:
- Performance optimizations
- Security hardening
- Error handling improvements
- Configuration management
- Monitoring enhancements
- Database optimizations

Usage:
    python enhance_application.py [options]
"""

import os
import sys
import json
import time
import logging
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ApplicationEnhancer:
    """Comprehensive application enhancement system"""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.config = self._load_config()
        self.enhancements = {
            'performance': False,
            'security': False,
            'error_handling': False,
            'monitoring': False,
            'database': False,
            'configuration': False,
            'testing': False,
            'documentation': False
        }
    
    def _load_config(self) -> Dict[str, Any]:
        """Load enhancement configuration"""
        config_file = self.project_root / 'config' / 'enhancement.json'
        if config_file.exists():
            with open(config_file, 'r') as f:
                return json.load(f)
        
        # Default configuration
        return {
            'performance': {
                'enable_caching': True,
                'optimize_database': True,
                'enable_compression': True,
                'connection_pooling': True
            },
            'security': {
                'enable_rate_limiting': True,
                'enhance_authentication': True,
                'secure_headers': True,
                'input_validation': True
            },
            'monitoring': {
                'enable_metrics': True,
                'health_checks': True,
                'performance_monitoring': True,
                'error_tracking': True
            },
            'database': {
                'add_indexes': True,
                'optimize_queries': True,
                'connection_pooling': True,
                'backup_automation': True
            }
        }
    
    def enhance_performance(self) -> bool:
        """Implement performance optimizations"""
        logger.info("Implementing performance enhancements...")
        
        try:
            # 1. Add Redis caching layer
            self._add_redis_caching()
            
            # 2. Optimize database connections
            self._optimize_database_connections()
            
            # 3. Enable response compression
            self._enable_compression()
            
            # 4. Implement connection pooling
            self._implement_connection_pooling()
            
            # 5. Add query optimization
            self._optimize_queries()
            
            self.enhancements['performance'] = True
            logger.info("Performance enhancements completed")
            return True
            
        except Exception as e:
            logger.error(f"Performance enhancement failed: {e}")
            return False
    
    def _add_redis_caching(self):
        """Add Redis caching layer"""
        cache_config = '''
# Redis Caching Configuration
class CacheManager:
    def __init__(self, redis_client):
        self.redis = redis_client
        self.default_ttl = 3600  # 1 hour
    
    def get(self, key: str):
        """Get cached value"""
        try:
            value = self.redis.get(key)
            return json.loads(value) if value else None
        except Exception:
            return None
    
    def set(self, key: str, value: Any, ttl: int = None):
        """Set cached value"""
        try:
            ttl = ttl or self.default_ttl
            self.redis.setex(key, ttl, json.dumps(value))
            return True
        except Exception:
            return False
    
    def delete(self, key: str):
        """Delete cached value"""
        try:
            self.redis.delete(key)
            return True
        except Exception:
            return False
    
    def cache_blockchain_data(self, height: int, data: Dict):
        """Cache blockchain data"""
        key = f"blockchain:block:{height}"
        return self.set(key, data, ttl=86400)  # 24 hours
    
    def get_cached_balance(self, address: str):
        """Get cached balance"""
        key = f"balance:{address}"
        return self.get(key)
    
    def cache_balance(self, address: str, balance: float):
        """Cache balance"""
        key = f"balance:{address}"
        return self.set(key, balance, ttl=300)  # 5 minutes
'''
        
        cache_file = self.project_root / 'app' / 'cache_manager.py'
        with open(cache_file, 'w') as f:
            f.write(cache_config)
        
        logger.info("Redis caching layer added")
    
    def _optimize_database_connections(self):
        """Optimize database connection handling"""
        db_optimization = '''
# Database Connection Optimization
import psycopg2.pool
from contextlib import contextmanager

class OptimizedDatabaseManager:
    def __init__(self, config):
        self.config = config
        self.connection_pool = None
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Initialize connection pool"""
        try:
            self.connection_pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=5,
                maxconn=20,
                host=self.config['host'],
                database=self.config['database'],
                user=self.config['user'],
                password=self.config['password'],
                port=self.config['port']
            )
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
            raise
    
    @contextmanager
    def get_connection(self):
        """Get connection from pool"""
        conn = None
        try:
            conn = self.connection_pool.getconn()
            yield conn
        finally:
            if conn:
                self.connection_pool.putconn(conn)
    
    def execute_query(self, query: str, params: tuple = None):
        """Execute query with connection pooling"""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                if query.strip().upper().startswith('SELECT'):
                    return cursor.fetchall()
                conn.commit()
                return cursor.rowcount
'''
        
        db_file = self.project_root / 'app' / 'optimized_database.py'
        with open(db_file, 'w') as f:
            f.write(db_optimization)
        
        logger.info("Database connection optimization added")
    
    def _enable_compression(self):
        """Enable response compression"""
        compression_config = '''
# Response Compression Middleware
from flask import Flask
from flask_compress import Compress

def enable_compression(app: Flask):
    """Enable gzip compression for responses"""
    compress = Compress()
    compress.init_app(app)
    
    # Configure compression settings
    app.config['COMPRESS_MIMETYPES'] = [
        'text/html',
        'text/css',
        'text/xml',
        'application/json',
        'application/javascript'
    ]
    app.config['COMPRESS_LEVEL'] = 6
    app.config['COMPRESS_MIN_SIZE'] = 500
    
    return app
'''
        
        compression_file = self.project_root / 'app' / 'compression.py'
        with open(compression_file, 'w') as f:
            f.write(compression_config)
        
        logger.info("Response compression enabled")
    
    def _implement_connection_pooling(self):
        """Implement advanced connection pooling"""
        pooling_config = '''
# Advanced Connection Pooling
import threading
import time
from queue import Queue, Empty
from typing import Optional, Any

class ConnectionPool:
    def __init__(self, create_connection_func, max_connections=20, min_connections=5):
        self.create_connection = create_connection_func
        self.max_connections = max_connections
        self.min_connections = min_connections
        self.pool = Queue(maxsize=max_connections)
        self.active_connections = 0
        self.lock = threading.Lock()
        
        # Initialize minimum connections
        for _ in range(min_connections):
            self._add_connection()
    
    def _add_connection(self):
        """Add new connection to pool"""
        try:
            conn = self.create_connection()
            self.pool.put(conn)
            self.active_connections += 1
        except Exception as e:
            logger.error(f"Failed to create connection: {e}")
    
    def get_connection(self, timeout=30):
        """Get connection from pool"""
        try:
            return self.pool.get(timeout=timeout)
        except Empty:
            with self.lock:
                if self.active_connections < self.max_connections:
                    self._add_connection()
                    return self.pool.get(timeout=5)
            raise Exception("Connection pool exhausted")
    
    def return_connection(self, conn):
        """Return connection to pool"""
        if conn and not conn.closed:
            self.pool.put(conn)
        else:
            with self.lock:
                self.active_connections -= 1
                if self.active_connections < self.min_connections:
                    self._add_connection()
'''
        
        pooling_file = self.project_root / 'app' / 'connection_pool.py'
        with open(pooling_file, 'w') as f:
            f.write(pooling_config)
        
        logger.info("Advanced connection pooling implemented")
    
    def _optimize_queries(self):
        """Add query optimization utilities"""
        query_optimization = '''
# Query Optimization Utilities
import time
from functools import wraps
from typing import Dict, List, Any

class QueryOptimizer:
    def __init__(self):
        self.query_cache = {}
        self.query_stats = {}
    
    def cache_query_result(self, query: str, params: tuple, result: Any, ttl: int = 300):
        """Cache query result"""
        cache_key = self._generate_cache_key(query, params)
        self.query_cache[cache_key] = {
            'result': result,
            'timestamp': time.time(),
            'ttl': ttl
        }
    
    def get_cached_result(self, query: str, params: tuple):
        """Get cached query result"""
        cache_key = self._generate_cache_key(query, params)
        cached = self.query_cache.get(cache_key)
        
        if cached and (time.time() - cached['timestamp']) < cached['ttl']:
            return cached['result']
        
        # Remove expired cache
        if cached:
            del self.query_cache[cache_key]
        
        return None
    
    def _generate_cache_key(self, query: str, params: tuple) -> str:
        """Generate cache key for query"""
        return f"{hash(query)}_{hash(params)}"
    
    def track_query_performance(self, query: str, execution_time: float):
        """Track query performance"""
        if query not in self.query_stats:
            self.query_stats[query] = {
                'count': 0,
                'total_time': 0,
                'avg_time': 0,
                'max_time': 0
            }
        
        stats = self.query_stats[query]
        stats['count'] += 1
        stats['total_time'] += execution_time
        stats['avg_time'] = stats['total_time'] / stats['count']
        stats['max_time'] = max(stats['max_time'], execution_time)
    
    def get_slow_queries(self, threshold: float = 1.0) -> List[Dict]:
        """Get queries slower than threshold"""
        slow_queries = []
        for query, stats in self.query_stats.items():
            if stats['avg_time'] > threshold:
                slow_queries.append({
                    'query': query[:100] + '...' if len(query) > 100 else query,
                    'avg_time': stats['avg_time'],
                    'max_time': stats['max_time'],
                    'count': stats['count']
                })
        return sorted(slow_queries, key=lambda x: x['avg_time'], reverse=True)

def query_performance_monitor(func):
    """Decorator to monitor query performance"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        execution_time = time.time() - start_time
        
        # Log slow queries
        if execution_time > 1.0:
            logger.warning(f"Slow query detected: {func.__name__} took {execution_time:.2f}s")
        
        return result
    return wrapper
'''
        
        query_file = self.project_root / 'app' / 'query_optimizer.py'
        with open(query_file, 'w') as f:
            f.write(query_optimization)
        
        logger.info("Query optimization utilities added")
    
    def enhance_security(self) -> bool:
        """Implement security enhancements"""
        logger.info("Implementing security enhancements...")
        
        try:
            # 1. Enhanced rate limiting
            self._implement_advanced_rate_limiting()
            
            # 2. Input validation and sanitization
            self._add_input_validation()
            
            # 3. Security headers
            self._add_security_headers()
            
            # 4. Enhanced authentication
            self._enhance_authentication()
            
            # 5. API security
            self._implement_api_security()
            
            self.enhancements['security'] = True
            logger.info("Security enhancements completed")
            return True
            
        except Exception as e:
            logger.error(f"Security enhancement failed: {e}")
            return False
    
    def _implement_advanced_rate_limiting(self):
        """Implement advanced rate limiting"""
        rate_limiting = '''
# Advanced Rate Limiting
import time
import redis
from functools import wraps
from flask import request, jsonify
from typing import Dict, Optional

class AdvancedRateLimiter:
    def __init__(self, redis_client):
        self.redis = redis_client
        self.rules = {
            'default': {'requests': 100, 'window': 3600},  # 100 requests per hour
            'auth': {'requests': 10, 'window': 300},       # 10 auth attempts per 5 minutes
            'mining': {'requests': 1, 'window': 60},       # 1 mining request per minute
            'transaction': {'requests': 50, 'window': 3600} # 50 transactions per hour
        }
    
    def is_allowed(self, identifier: str, rule_type: str = 'default') -> tuple[bool, Dict]:
        """Check if request is allowed"""
        rule = self.rules.get(rule_type, self.rules['default'])
        key = f"rate_limit:{rule_type}:{identifier}"
        
        try:
            current = self.redis.get(key)
            if current is None:
                # First request
                self.redis.setex(key, rule['window'], 1)
                return True, {'remaining': rule['requests'] - 1, 'reset_time': time.time() + rule['window']}
            
            current = int(current)
            if current >= rule['requests']:
                ttl = self.redis.ttl(key)
                return False, {'remaining': 0, 'reset_time': time.time() + ttl}
            
            # Increment counter
            self.redis.incr(key)
            ttl = self.redis.ttl(key)
            return True, {'remaining': rule['requests'] - current - 1, 'reset_time': time.time() + ttl}
            
        except Exception as e:
            logger.error(f"Rate limiting error: {e}")
            return True, {'remaining': rule['requests'], 'reset_time': time.time() + rule['window']}
    
    def get_client_identifier(self, request) -> str:
        """Get client identifier for rate limiting"""
        # Try to get user ID first
        user_id = getattr(request, 'user_id', None)
        if user_id:
            return f"user:{user_id}"
        
        # Fall back to IP address
        return f"ip:{request.remote_addr}"

def rate_limit(rule_type: str = 'default'):
    """Rate limiting decorator"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            limiter = AdvancedRateLimiter(redis_client)
            identifier = limiter.get_client_identifier(request)
            
            allowed, info = limiter.is_allowed(identifier, rule_type)
            if not allowed:
                return jsonify({
                    'error': 'Rate limit exceeded',
                    'reset_time': info['reset_time']
                }), 429
            
            # Add rate limit headers
            response = func(*args, **kwargs)
            if hasattr(response, 'headers'):
                response.headers['X-RateLimit-Remaining'] = str(info['remaining'])
                response.headers['X-RateLimit-Reset'] = str(int(info['reset_time']))
            
            return response
        return wrapper
    return decorator
'''
        
        rate_limit_file = self.project_root / 'app' / 'advanced_rate_limiting.py'
        with open(rate_limit_file, 'w') as f:
            f.write(rate_limiting)
        
        logger.info("Advanced rate limiting implemented")
    
    def _add_input_validation(self):
        """Add comprehensive input validation"""
        validation = '''
# Input Validation and Sanitization
import re
import html
import json
from typing import Any, Dict, List, Optional
from cerberus import Validator

class InputValidator:
    def __init__(self):
        self.schemas = {
            'wallet_address': {
                'type': 'string',
                'regex': r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$',
                'required': True
            },
            'transaction_amount': {
                'type': 'float',
                'min': 0.00000001,
                'max': 21000000,
                'required': True
            },
            'private_key': {
                'type': 'string',
                'minlength': 64,
                'maxlength': 64,
                'regex': r'^[a-fA-F0-9]{64}$',
                'required': True
            },
            'proof': {
                'type': 'string',
                'minlength': 32,
                'maxlength': 256,
                'required': True
            }
        }
    
    def validate_wallet_address(self, address: str) -> bool:
        """Validate wallet address format"""
        if not address or not isinstance(address, str):
            return False
        return bool(re.match(r'^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$', address))
    
    def validate_transaction_amount(self, amount: float) -> bool:
        """Validate transaction amount"""
        try:
            amount = float(amount)
            return 0.00000001 <= amount <= 21000000
        except (ValueError, TypeError):
            return False
    
    def validate_private_key(self, private_key: str) -> bool:
        """Validate private key format"""
        if not private_key or not isinstance(private_key, str):
            return False
        return bool(re.match(r'^[a-fA-F0-9]{64}$', private_key))
    
    def sanitize_input(self, data: Any) -> Any:
        """Sanitize input data"""
        if isinstance(data, str):
            # HTML escape
            data = html.escape(data)
            # Remove null bytes
            data = data.replace('\x00', '')
            # Limit length
            if len(data) > 10000:
                data = data[:10000]
        elif isinstance(data, dict):
            return {k: self.sanitize_input(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.sanitize_input(item) for item in data]
        
        return data
    
    def validate_json_schema(self, data: Dict, schema_name: str) -> tuple[bool, List[str]]:
        """Validate data against JSON schema"""
        if schema_name not in self.schemas:
            return False, [f"Unknown schema: {schema_name}"]
        
        validator = Validator(self.schemas[schema_name])
        is_valid = validator.validate(data)
        errors = validator.errors if not is_valid else []
        
        return is_valid, errors
    
    def validate_request_data(self, data: Dict, required_fields: List[str]) -> tuple[bool, List[str]]:
        """Validate request data"""
        errors = []
        
        # Check required fields
        for field in required_fields:
            if field not in data:
                errors.append(f"Missing required field: {field}")
        
        # Validate specific fields
        if 'address' in data and not self.validate_wallet_address(data['address']):
            errors.append("Invalid wallet address format")
        
        if 'amount' in data and not self.validate_transaction_amount(data['amount']):
            errors.append("Invalid transaction amount")
        
        if 'wif' in data and not self.validate_private_key(data['wif']):
            errors.append("Invalid private key format")
        
        return len(errors) == 0, errors

def validate_input(required_fields: List[str] = None):
    """Input validation decorator"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            validator = InputValidator()
            
            # Get request data
            if request.is_json:
                data = request.get_json()
            else:
                data = request.form.to_dict()
            
            # Sanitize input
            data = validator.sanitize_input(data)
            
            # Validate required fields
            if required_fields:
                is_valid, errors = validator.validate_request_data(data, required_fields)
                if not is_valid:
                    return jsonify({'error': 'Validation failed', 'details': errors}), 400
            
            # Add validated data to request
            request.validated_data = data
            
            return func(*args, **kwargs)
        return wrapper
    return decorator
'''
        
        validation_file = self.project_root / 'app' / 'input_validation.py'
        with open(validation_file, 'w') as f:
            f.write(validation)
        
        logger.info("Input validation and sanitization added")
    
    def _add_security_headers(self):
        """Add security headers middleware"""
        security_headers = '''
# Security Headers Middleware
from flask import Flask, request, g
from functools import wraps

class SecurityHeaders:
    def __init__(self, app: Flask = None):
        self.app = app
        if app:
            self.init_app(app)
    
    def init_app(self, app: Flask):
        """Initialize security headers"""
        app.after_request(self.add_security_headers)
    
    def add_security_headers(self, response):
        """Add security headers to response"""
        # Content Security Policy
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' https:; "
            "connect-src 'self' ws: wss:;"
        )
        
        # X-Frame-Options
        response.headers['X-Frame-Options'] = 'DENY'
        
        # X-Content-Type-Options
        response.headers['X-Content-Type-Options'] = 'nosniff'
        
        # X-XSS-Protection
        response.headers['X-XSS-Protection'] = '1; mode=block'
        
        # Strict-Transport-Security (HTTPS only)
        if request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        
        # Referrer Policy
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # Permissions Policy
        response.headers['Permissions-Policy'] = (
            "geolocation=(), microphone=(), camera=(), "
            "payment=(), usb=(), magnetometer=(), gyroscope=()"
        )
        
        return response

def require_https(func):
    """Require HTTPS for sensitive endpoints"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not request.is_secure and not app.debug:
            return jsonify({'error': 'HTTPS required'}), 400
        return func(*args, **kwargs)
    return wrapper
'''
        
        headers_file = self.project_root / 'app' / 'security_headers.py'
        with open(headers_file, 'w') as f:
            f.write(security_headers)
        
        logger.info("Security headers middleware added")
    
    def _enhance_authentication(self):
        """Enhance authentication system"""
        auth_enhancement = '''
# Enhanced Authentication System
import jwt
import time
import secrets
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from werkzeug.security import check_password_hash, generate_password_hash

class EnhancedAuthManager:
    def __init__(self, secret_key: str, redis_client):
        self.secret_key = secret_key
        self.redis = redis_client
        self.token_expiry = 3600  # 1 hour
        self.refresh_token_expiry = 86400 * 7  # 7 days
    
    def generate_tokens(self, user_id: str, permissions: List[str] = None) -> Dict[str, str]:
        """Generate access and refresh tokens"""
        now = datetime.utcnow()
        
        # Access token
        access_payload = {
            'user_id': user_id,
            'permissions': permissions or [],
            'iat': now,
            'exp': now + timedelta(seconds=self.token_expiry),
            'type': 'access'
        }
        access_token = jwt.encode(access_payload, self.secret_key, algorithm='HS256')
        
        # Refresh token
        refresh_payload = {
            'user_id': user_id,
            'iat': now,
            'exp': now + timedelta(seconds=self.refresh_token_expiry),
            'type': 'refresh',
            'jti': secrets.token_urlsafe(32)  # Unique token ID
        }
        refresh_token = jwt.encode(refresh_payload, self.secret_key, algorithm='HS256')
        
        # Store refresh token
        self.redis.setex(f"refresh_token:{refresh_payload['jti']}", 
                        self.refresh_token_expiry, user_id)
        
        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'expires_in': self.token_expiry
        }
    
    def verify_token(self, token: str, token_type: str = 'access') -> Optional[Dict]:
        """Verify and decode token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=['HS256'])
            
            if payload.get('type') != token_type:
                return None
            
            # Check if refresh token is still valid in Redis
            if token_type == 'refresh':
                jti = payload.get('jti')
                if not jti or not self.redis.exists(f"refresh_token:{jti}"):
                    return None
            
            return payload
            
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    def refresh_access_token(self, refresh_token: str) -> Optional[Dict[str, str]]:
        """Refresh access token using refresh token"""
        payload = self.verify_token(refresh_token, 'refresh')
        if not payload:
            return None
        
        user_id = payload['user_id']
        # Get user permissions (would typically come from database)
        permissions = self.get_user_permissions(user_id)
        
        return self.generate_tokens(user_id, permissions)
    
    def revoke_token(self, token: str) -> bool:
        """Revoke a token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=['HS256'])
            
            if payload.get('type') == 'refresh':
                jti = payload.get('jti')
                if jti:
                    self.redis.delete(f"refresh_token:{jti}")
            
            # Add to blacklist
            exp = payload.get('exp', time.time())
            ttl = max(0, int(exp - time.time()))
            if ttl > 0:
                self.redis.setex(f"blacklist:{token}", ttl, "revoked")
            
            return True
            
        except jwt.InvalidTokenError:
            return False
    
    def is_token_blacklisted(self, token: str) -> bool:
        """Check if token is blacklisted"""
        return self.redis.exists(f"blacklist:{token}")
    
    def get_user_permissions(self, user_id: str) -> List[str]:
        """Get user permissions (implement based on your user system)"""
        # This would typically query your user database
        return ['read', 'write']  # Default permissions

def require_auth(permissions: List[str] = None):
    """Authentication decorator with permission checking"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get('Authorization')
            if not auth_header or not auth_header.startswith('Bearer '):
                return jsonify({'error': 'Authentication required'}), 401
            
            token = auth_header.split(' ')[1]
            auth_manager = EnhancedAuthManager(app.config['SECRET_KEY'], redis_client)
            
            # Check if token is blacklisted
            if auth_manager.is_token_blacklisted(token):
                return jsonify({'error': 'Token revoked'}), 401
            
            # Verify token
            payload = auth_manager.verify_token(token)
            if not payload:
                return jsonify({'error': 'Invalid or expired token'}), 401
            
            # Check permissions
            if permissions:
                user_permissions = payload.get('permissions', [])
                if not any(perm in user_permissions for perm in permissions):
                    return jsonify({'error': 'Insufficient permissions'}), 403
            
            # Add user info to request
            request.user_id = payload['user_id']
            request.user_permissions = payload.get('permissions', [])
            
            return func(*args, **kwargs)
        return wrapper
    return decorator
'''
        
        auth_file = self.project_root / 'app' / 'enhanced_auth.py'
        with open(auth_file, 'w') as f:
            f.write(auth_enhancement)
        
        logger.info("Enhanced authentication system added")
    
    def _implement_api_security(self):
        """Implement API security measures"""
        api_security = '''
# API Security Measures
import hashlib
import hmac
import time
from flask import request, jsonify
from functools import wraps

class APISecurityManager:
    def __init__(self, api_keys: Dict[str, Dict]):
        self.api_keys = api_keys  # {api_key: {"secret": secret, "permissions": [...]}}
    
    def verify_api_signature(self, api_key: str, signature: str, timestamp: str, body: str) -> bool:
        """Verify API request signature"""
        if api_key not in self.api_keys:
            return False
        
        # Check timestamp (prevent replay attacks)
        try:
            request_time = int(timestamp)
            current_time = int(time.time())
            if abs(current_time - request_time) > 300:  # 5 minutes tolerance
                return False
        except ValueError:
            return False
        
        # Generate expected signature
        secret = self.api_keys[api_key]['secret']
        message = f"{timestamp}{body}"
        expected_signature = hmac.new(
            secret.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    
    def get_api_permissions(self, api_key: str) -> List[str]:
        """Get API key permissions"""
        return self.api_keys.get(api_key, {}).get('permissions', [])

def require_api_signature(func):
    """Require API signature verification"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')
        signature = request.headers.get('X-Signature')
        timestamp = request.headers.get('X-Timestamp')
        
        if not all([api_key, signature, timestamp]):
            return jsonify({'error': 'Missing API authentication headers'}), 401
        
        body = request.get_data(as_text=True)
        security_manager = APISecurityManager(app.config.get('API_KEYS', {}))
        
        if not security_manager.verify_api_signature(api_key, signature, timestamp, body):
            return jsonify({'error': 'Invalid API signature'}), 401
        
        # Add API info to request
        request.api_key = api_key
        request.api_permissions = security_manager.get_api_permissions(api_key)
        
        return func(*args, **kwargs)
    return wrapper

def require_api_permission(permission: str):
    """Require specific API permission"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            api_permissions = getattr(request, 'api_permissions', [])
            if permission not in api_permissions:
                return jsonify({'error': f'API permission required: {permission}'}), 403
            return func(*args, **kwargs)
        return wrapper
    return decorator
'''
        
        api_security_file = self.project_root / 'app' / 'api_security.py'
        with open(api_security_file, 'w') as f:
            f.write(api_security)
        
        logger.info("API security measures implemented")
    
    def enhance_monitoring(self) -> bool:
        """Implement enhanced monitoring"""
        logger.info("Implementing monitoring enhancements...")
        
        try:
            # 1. Advanced metrics collection
            self._implement_advanced_metrics()
            
            # 2. Health check enhancements
            self._enhance_health_checks()
            
            # 3. Performance monitoring
            self._add_performance_monitoring()
            
            # 4. Error tracking
            self._implement_error_tracking()
            
            # 5. Alerting system
            self._add_alerting_system()
            
            self.enhancements['monitoring'] = True
            logger.info("Monitoring enhancements completed")
            return True
            
        except Exception as e:
            logger.error(f"Monitoring enhancement failed: {e}")
            return False
    
    def _implement_advanced_metrics(self):
        """Implement advanced metrics collection"""
        metrics = '''
# Advanced Metrics Collection
import time
import psutil
from typing import Dict, List, Any
from collections import defaultdict, deque
from threading import Lock

class AdvancedMetricsCollector:
    def __init__(self):
        self.metrics = defaultdict(list)
        self.counters = defaultdict(int)
        self.gauges = defaultdict(float)
        self.histograms = defaultdict(lambda: deque(maxlen=1000))
        self.lock = Lock()
        
        # Performance metrics
        self.request_times = deque(maxlen=1000)
        self.error_counts = defaultdict(int)
        self.endpoint_metrics = defaultdict(lambda: {
            'count': 0,
            'total_time': 0,
            'errors': 0
        })
    
    def record_request(self, endpoint: str, method: str, status_code: int, duration: float):
        """Record request metrics"""
        with self.lock:
            key = f"{method}:{endpoint}"
            self.endpoint_metrics[key]['count'] += 1
            self.endpoint_metrics[key]['total_time'] += duration
            
            if status_code >= 400:
                self.endpoint_metrics[key]['errors'] += 1
                self.error_counts[status_code] += 1
            
            self.request_times.append(duration)
            self.histograms['request_duration'].append(duration)
    
    def record_blockchain_metrics(self, height: int, difficulty: float, hash_rate: float):
        """Record blockchain-specific metrics"""
        with self.lock:
            self.gauges['blockchain_height'] = height
            self.gauges['blockchain_difficulty'] = difficulty
            self.gauges['hash_rate'] = hash_rate
            
            self.histograms['difficulty_history'].append(difficulty)
            self.histograms['hash_rate_history'].append(hash_rate)
    
    def record_system_metrics(self):
        """Record system performance metrics"""
        with self.lock:
            # CPU and Memory
            self.gauges['cpu_percent'] = psutil.cpu_percent()
            memory = psutil.virtual_memory()
            self.gauges['memory_percent'] = memory.percent
            self.gauges['memory_available'] = memory.available
            
            # Disk usage
            disk = psutil.disk_usage('/')
            self.gauges['disk_percent'] = (disk.used / disk.total) * 100
            
            # Network I/O
            network = psutil.net_io_counters()
            self.counters['bytes_sent'] = network.bytes_sent
            self.counters['bytes_recv'] = network.bytes_recv
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary"""
        with self.lock:
            summary = {
                'timestamp': time.time(),
                'system': {
                    'cpu_percent': self.gauges.get('cpu_percent', 0),
                    'memory_percent': self.gauges.get('memory_percent', 0),
                    'disk_percent': self.gauges.get('disk_percent', 0)
                },
                'blockchain': {
                    'height': self.gauges.get('blockchain_height', 0),
                    'difficulty': self.gauges.get('blockchain_difficulty', 0),
                    'hash_rate': self.gauges.get('hash_rate', 0)
                },
                'requests': {
                    'total': sum(m['count'] for m in self.endpoint_metrics.values()),
                    'errors': sum(m['errors'] for m in self.endpoint_metrics.values()),
                    'avg_duration': self._calculate_average(self.request_times)
                },
                'endpoints': dict(self.endpoint_metrics)
            }
            
            return summary
    
    def _calculate_average(self, values: deque) -> float:
        """Calculate average of values"""
        if not values:
            return 0.0
        return sum(values) / len(values)
    
    def get_performance_percentiles(self) -> Dict[str, float]:
        """Get performance percentiles"""
        if not self.request_times:
            return {}
        
        sorted_times = sorted(self.request_times)
        length = len(sorted_times)
        
        return {
            'p50': sorted_times[int(length * 0.5)],
            'p90': sorted_times[int(length * 0.9)],
            'p95': sorted_times[int(length * 0.95)],
            'p99': sorted_times[int(length * 0.99)]
        }
'''
        
        metrics_file = self.project_root / 'app' / 'advanced_metrics.py'
        with open(metrics_file, 'w') as f:
            f.write(metrics)
        
        logger.info("Advanced metrics collection implemented")
    
    def run_all_enhancements(self) -> Dict[str, bool]:
        """Run all enhancements"""
        logger.info("Starting comprehensive application enhancement...")
        
        results = {}
        
        # Performance enhancements
        results['performance'] = self.enhance_performance()
        
        # Security enhancements
        results['security'] = self.enhance_security()
        
        # Monitoring enhancements
        results['monitoring'] = self.enhance_monitoring()
        
        # Generate enhancement report
        self._generate_enhancement_report(results)
        
        return results
    
    def _generate_enhancement_report(self, results: Dict[str, bool]):
        """Generate enhancement report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'enhancements': results,
            'summary': {
                'total': len(results),
                'successful': sum(results.values()),
                'failed': len(results) - sum(results.values())
            }
        }
        
        report_file = self.project_root / 'reports' / f'enhancement_report_{int(time.time())}.json'
        report_file.parent.mkdir(exist_ok=True)
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Enhancement report generated: {report_file}")

def main():
    """Main enhancement script"""
    parser = argparse.ArgumentParser(description='Blockchain Application Enhancement Script')
    parser.add_argument('--project-root', default='.', help='Project root directory')
    parser.add_argument('--performance', action='store_true', help='Run performance enhancements only')
    parser.add_argument('--security', action='store_true', help='Run security enhancements only')
    parser.add_argument('--monitoring', action='store_true', help='Run monitoring enhancements only')
    parser.add_argument('--all', action='store_true', help='Run all enhancements')
    
    args = parser.parse_args()
    
    enhancer = ApplicationEnhancer(args.project_root)
    
    if args.all or not any([args.performance, args.security, args.monitoring]):
        results = enhancer.run_all_enhancements()
    else:
        results = {}
        if args.performance:
            results['performance'] = enhancer.enhance_performance()
        if args.security:
            results['security'] = enhancer.enhance_security()
        if args.monitoring:
            results['monitoring'] = enhancer.enhance_monitoring()
    
    # Print results
    print("\n=== Enhancement Results ===")
    for enhancement, success in results.items():
        status = "✅ SUCCESS" if success else "❌ FAILED"
        print(f"{enhancement.capitalize()}: {status}")
    
    success_rate = sum(results.values()) / len(results) * 100 if results else 0
    print(f"\nOverall Success Rate: {success_rate:.1f}%")
    
    return 0 if all(results.values()) else 1

if __name__ == '__main__':
    sys.exit(main())