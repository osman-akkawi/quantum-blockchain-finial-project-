#!/usr/bin/env python3
"""
Enhanced Error Handling System

Provides comprehensive error handling, logging, and recovery mechanisms
for the blockchain application.
"""

import sys
import time
import json
import logging
import traceback
from typing import Dict, Any, Optional, Callable, List
from functools import wraps
from datetime import datetime
from enum import Enum
from flask import request, jsonify, current_app

class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    """Error categories"""
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    DATABASE = "database"
    BLOCKCHAIN = "blockchain"
    NETWORK = "network"
    SYSTEM = "system"
    BUSINESS_LOGIC = "business_logic"
    EXTERNAL_API = "external_api"

class EnhancedErrorHandler:
    """Enhanced error handling with recovery mechanisms"""
    
    def __init__(self, app=None, redis_client=None):
        self.app = app
        self.redis = redis_client
        self.error_stats = {}
        self.recovery_strategies = {}
        self.circuit_breakers = {}
        
        if app:
            self.init_app(app)
    
    def init_app(self, app):
        """Initialize error handler with Flask app"""
        self.app = app
        
        # Register error handlers
        app.errorhandler(400)(self.handle_bad_request)
        app.errorhandler(401)(self.handle_unauthorized)
        app.errorhandler(403)(self.handle_forbidden)
        app.errorhandler(404)(self.handle_not_found)
        app.errorhandler(429)(self.handle_rate_limit)
        app.errorhandler(500)(self.handle_internal_error)
        app.errorhandler(Exception)(self.handle_generic_exception)
    
    def handle_bad_request(self, error):
        """Handle 400 Bad Request errors"""
        return self._create_error_response(
            error_code="BAD_REQUEST",
            message="Invalid request data",
            status_code=400,
            category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.LOW
        )
    
    def handle_unauthorized(self, error):
        """Handle 401 Unauthorized errors"""
        return self._create_error_response(
            error_code="UNAUTHORIZED",
            message="Authentication required",
            status_code=401,
            category=ErrorCategory.AUTHENTICATION,
            severity=ErrorSeverity.MEDIUM
        )
    
    def handle_forbidden(self, error):
        """Handle 403 Forbidden errors"""
        return self._create_error_response(
            error_code="FORBIDDEN",
            message="Insufficient permissions",
            status_code=403,
            category=ErrorCategory.AUTHORIZATION,
            severity=ErrorSeverity.MEDIUM
        )
    
    def handle_not_found(self, error):
        """Handle 404 Not Found errors"""
        return self._create_error_response(
            error_code="NOT_FOUND",
            message="Resource not found",
            status_code=404,
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.LOW
        )
    
    def handle_rate_limit(self, error):
        """Handle 429 Rate Limit errors"""
        return self._create_error_response(
            error_code="RATE_LIMIT_EXCEEDED",
            message="Rate limit exceeded. Please try again later.",
            status_code=429,
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.MEDIUM
        )
    
    def handle_internal_error(self, error):
        """Handle 500 Internal Server errors"""
        return self._create_error_response(
            error_code="INTERNAL_ERROR",
            message="Internal server error",
            status_code=500,
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.HIGH,
            details=str(error) if current_app.debug else None
        )
    
    def handle_generic_exception(self, error):
        """Handle generic exceptions"""
        error_type = type(error).__name__
        
        # Log the full traceback
        logging.error(f"Unhandled exception: {error_type}", exc_info=True)
        
        return self._create_error_response(
            error_code="UNEXPECTED_ERROR",
            message=f"An unexpected error occurred: {error_type}",
            status_code=500,
            category=ErrorCategory.SYSTEM,
            severity=ErrorSeverity.CRITICAL,
            details=str(error) if current_app.debug else None
        )
    
    def _create_error_response(self, error_code: str, message: str, status_code: int,
                             category: ErrorCategory, severity: ErrorSeverity,
                             details: str = None) -> tuple:
        """Create standardized error response"""
        
        error_id = self._generate_error_id()
        timestamp = datetime.utcnow().isoformat()
        
        # Log error
        self._log_error(error_id, error_code, message, category, severity, details)
        
        # Update error statistics
        self._update_error_stats(error_code, category, severity)
        
        # Check if recovery is needed
        self._check_recovery_needed(category, severity)
        
        response_data = {
            "error": {
                "id": error_id,
                "code": error_code,
                "message": message,
                "category": category.value,
                "severity": severity.value,
                "timestamp": timestamp
            }
        }
        
        if details and current_app.debug:
            response_data["error"]["details"] = details
        
        return jsonify(response_data), status_code
    
    def _generate_error_id(self) -> str:
        """Generate unique error ID"""
        import uuid
        return str(uuid.uuid4())[:8]
    
    def _log_error(self, error_id: str, error_code: str, message: str,
                  category: ErrorCategory, severity: ErrorSeverity, details: str = None):
        """Log error with structured format"""
        
        log_data = {
            "error_id": error_id,
            "error_code": error_code,
            "message": message,
            "category": category.value,
            "severity": severity.value,
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": getattr(request, 'id', None),
            "user_id": getattr(request, 'user_id', None),
            "endpoint": request.endpoint if request else None,
            "method": request.method if request else None,
            "ip_address": request.remote_addr if request else None
        }
        
        if details:
            log_data["details"] = details
        
        # Log based on severity
        if severity == ErrorSeverity.CRITICAL:
            logging.critical(json.dumps(log_data))
        elif severity == ErrorSeverity.HIGH:
            logging.error(json.dumps(log_data))
        elif severity == ErrorSeverity.MEDIUM:
            logging.warning(json.dumps(log_data))
        else:
            logging.info(json.dumps(log_data))
    
    def _update_error_stats(self, error_code: str, category: ErrorCategory, severity: ErrorSeverity):
        """Update error statistics"""
        if not self.redis:
            return
        
        try:
            # Increment error counters
            self.redis.incr(f"error_count:{error_code}")
            self.redis.incr(f"error_category:{category.value}")
            self.redis.incr(f"error_severity:{severity.value}")
            
            # Set expiry for counters (24 hours)
            self.redis.expire(f"error_count:{error_code}", 86400)
            self.redis.expire(f"error_category:{category.value}", 86400)
            self.redis.expire(f"error_severity:{severity.value}", 86400)
            
        except Exception as e:
            logging.error(f"Failed to update error stats: {e}")
    
    def _check_recovery_needed(self, category: ErrorCategory, severity: ErrorSeverity):
        """Check if automatic recovery is needed"""
        if severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            recovery_strategy = self.recovery_strategies.get(category)
            if recovery_strategy:
                try:
                    recovery_strategy()
                except Exception as e:
                    logging.error(f"Recovery strategy failed for {category.value}: {e}")
    
    def register_recovery_strategy(self, category: ErrorCategory, strategy: Callable):
        """Register recovery strategy for error category"""
        self.recovery_strategies[category] = strategy
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get error statistics"""
        if not self.redis:
            return {}
        
        try:
            stats = {}
            
            # Get error counts by category
            for category in ErrorCategory:
                count = self.redis.get(f"error_category:{category.value}")
                stats[f"category_{category.value}"] = int(count) if count else 0
            
            # Get error counts by severity
            for severity in ErrorSeverity:
                count = self.redis.get(f"error_severity:{severity.value}")
                stats[f"severity_{severity.value}"] = int(count) if count else 0
            
            return stats
            
        except Exception as e:
            logging.error(f"Failed to get error statistics: {e}")
            return {}

class CircuitBreaker:
    """Circuit breaker pattern implementation"""
    
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
    
    def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        if self.state == 'OPEN':
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = 'HALF_OPEN'
            else:
                raise Exception("Circuit breaker is OPEN")
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e
    
    def _on_success(self):
        """Handle successful call"""
        self.failure_count = 0
        self.state = 'CLOSED'
    
    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = 'OPEN'

class RetryMechanism:
    """Retry mechanism with exponential backoff"""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    def retry(self, func: Callable, *args, **kwargs):
        """Execute function with retry logic"""
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    delay = min(self.base_delay * (2 ** attempt), self.max_delay)
                    time.sleep(delay)
                    logging.warning(f"Retry attempt {attempt + 1} after {delay}s delay")
        
        raise last_exception

def with_error_handling(category: ErrorCategory = ErrorCategory.SYSTEM,
                       severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                       retry_attempts: int = 0,
                       circuit_breaker: bool = False):
    """Decorator for enhanced error handling"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                # Apply circuit breaker if enabled
                if circuit_breaker:
                    breaker = CircuitBreaker()
                    return breaker.call(func, *args, **kwargs)
                
                # Apply retry mechanism if specified
                if retry_attempts > 0:
                    retry_mechanism = RetryMechanism(max_retries=retry_attempts)
                    return retry_mechanism.retry(func, *args, **kwargs)
                
                return func(*args, **kwargs)
                
            except Exception as e:
                # Log error with context
                error_handler = EnhancedErrorHandler()
                error_id = error_handler._generate_error_id()
                
                error_handler._log_error(
                    error_id=error_id,
                    error_code=type(e).__name__,
                    message=str(e),
                    category=category,
                    severity=severity,
                    details=traceback.format_exc()
                )
                
                # Re-raise the exception
                raise e
        
        return wrapper
    return decorator

def safe_execute(func: Callable, default_value=None, log_errors: bool = True):
    """Safely execute function with error handling"""
    try:
        return func()
    except Exception as e:
        if log_errors:
            logging.error(f"Safe execution failed: {e}", exc_info=True)
        return default_value

class ErrorRecoveryManager:
    """Manages automatic error recovery strategies"""
    
    def __init__(self):
        self.recovery_strategies = {}
    
    def register_database_recovery(self):
        """Register database recovery strategy"""
        def database_recovery():
            logging.info("Attempting database recovery...")
            # Implement database connection reset, pool refresh, etc.
            pass
        
        self.recovery_strategies[ErrorCategory.DATABASE] = database_recovery
    
    def register_blockchain_recovery(self):
        """Register blockchain recovery strategy"""
        def blockchain_recovery():
            logging.info("Attempting blockchain recovery...")
            # Implement blockchain resync, node reconnection, etc.
            pass
        
        self.recovery_strategies[ErrorCategory.BLOCKCHAIN] = blockchain_recovery
    
    def register_network_recovery(self):
        """Register network recovery strategy"""
        def network_recovery():
            logging.info("Attempting network recovery...")
            # Implement network reconnection, endpoint switching, etc.
            pass
        
        self.recovery_strategies[ErrorCategory.NETWORK] = network_recovery
    
    def execute_recovery(self, category: ErrorCategory):
        """Execute recovery strategy for category"""
        strategy = self.recovery_strategies.get(category)
        if strategy:
            try:
                strategy()
                logging.info(f"Recovery successful for category: {category.value}")
            except Exception as e:
                logging.error(f"Recovery failed for category {category.value}: {e}")

# Global error handler instance
error_handler = EnhancedErrorHandler()
recovery_manager = ErrorRecoveryManager()

# Register default recovery strategies
recovery_manager.register_database_recovery()
recovery_manager.register_blockchain_recovery()
recovery_manager.register_network_recovery()