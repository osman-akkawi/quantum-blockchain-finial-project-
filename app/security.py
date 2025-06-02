import time
import logging
import hashlib
import hmac
import os
from typing import Dict, Set, Optional, Any
from collections import defaultdict
import threading

logger = logging.getLogger(__name__)

class SecurityManager:
    """Enhanced security manager for the blockchain"""
    
    def __init__(self):
        self.ip_blacklist: Set[str] = set()
        self.ip_whitelist: Set[str] = set()
        self.failed_attempts: Dict[str, Dict] = {}
        self.suspicious_patterns: Dict[str, list] = defaultdict(list)
        
        self.max_failed_attempts = 5
        self.block_duration = 3600  # 1 hour
        self.pattern_window = 300  # 5 minutes
        
        self.lock = threading.RLock()
    
    def is_ip_allowed(self, ip: str) -> bool:
        """Check if IP is allowed"""
        with self.lock:
            # Check whitelist first
            if ip in self.ip_whitelist:
                return True
            
            # Check blacklist
            if ip in self.ip_blacklist:
                return False
            
            # Check failed attempts
            if ip in self.failed_attempts:
                attempts = self.failed_attempts[ip]
                if attempts['count'] >= self.max_failed_attempts:
                    # Check if block has expired
                    if time.time() - attempts['first_attempt'] > self.block_duration:
                        del self.failed_attempts[ip]
                    else:
                        return False
            
            return True
    
    def record_failed_attempt(self, ip: str, reason: str = "authentication"):
        """Record a failed attempt"""
        with self.lock:
            current_time = time.time()
            
            if ip not in self.failed_attempts:
                self.failed_attempts[ip] = {
                    'count': 0,
                    'first_attempt': current_time,
                    'reasons': []
                }
            
            self.failed_attempts[ip]['count'] += 1
            self.failed_attempts[ip]['last_attempt'] = current_time
            self.failed_attempts[ip]['reasons'].append(reason)
            
            # Auto-blacklist if too many attempts
            if self.failed_attempts[ip]['count'] >= self.max_failed_attempts:
                self.blacklist_ip(ip, self.block_duration)
                logger.warning(f"IP {ip} blacklisted due to {self.failed_attempts[ip]['count']} failed attempts")
    
    def blacklist_ip(self, ip: str, duration: int = None):
        """Add IP to blacklist"""
        with self.lock:
            self.ip_blacklist.add(ip)
            
            if duration:
                # Schedule removal
                threading.Timer(
                    duration,
                    lambda: self.ip_blacklist.discard(ip)
                ).start()
    
    def whitelist_ip(self, ip: str):
        """Add IP to whitelist"""
        with self.lock:
            self.ip_whitelist.add(ip)
            
            # Remove from blacklist if present
            self.ip_blacklist.discard(ip)
            
            # Clear failed attempts
            if ip in self.failed_attempts:
                del self.failed_attempts[ip]
    
    def detect_suspicious_pattern(self, ip: str, pattern_type: str, data: Any):
        """Detect suspicious patterns"""
        with self.lock:
            current_time = time.time()
            
            # Add to pattern history
            self.suspicious_patterns[ip].append({
                'type': pattern_type,
                'data': data,
                'timestamp': current_time
            })
            
            # Clean old patterns
            self.suspicious_patterns[ip] = [
                p for p in self.suspicious_patterns[ip]
                if current_time - p['timestamp'] < self.pattern_window
            ]
            
            # Check for suspicious patterns
            patterns = self.suspicious_patterns[ip]
            
            # Rapid requests
            if len(patterns) > 100:
                self.record_failed_attempt(ip, "rapid_requests")
                return True
            
            # Multiple failed auth attempts
            auth_failures = [p for p in patterns if p['type'] == 'auth_failure']
            if len(auth_failures) > 3:
                self.record_failed_attempt(ip, "multiple_auth_failures")
                return True
            
            # Large transaction attempts
            large_tx = [p for p in patterns if p['type'] == 'large_transaction']
            if len(large_tx) > 5:
                self.record_failed_attempt(ip, "suspicious_transaction_pattern")
                return True
            
            return False
    
    def generate_api_key(self, user_id: str) -> str:
        """Generate secure API key"""
        data = f"{user_id}:{time.time()}:{os.urandom(16).hex()}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def verify_api_key(self, api_key: str, expected_hash: str) -> bool:
        """Verify API key"""
        return hmac.compare_digest(api_key, expected_hash)


class RateLimiter:
    """Custom rate limiter with sliding window"""
    
    def __init__(self):
        self.requests: Dict[str, list] = defaultdict(list)
        self.limits = {
            'default': (100, 60),  # 100 requests per 60 seconds
            'wallet': (10, 3600),  # 10 wallet operations per hour
            'mining': (5, 3600),   # 5 mining attempts per hour
            'faucet': (3, 3600)    # 3 faucet uses per hour
        }
        self.lock = threading.RLock()
    
    def check_rate_limit(self, identifier: str, category: str = 'default') -> bool:
        """Check if request is within rate limit"""
        with self.lock:
            limit, window = self.limits.get(category, self.limits['default'])
            current_time = time.time()
            
            # Clean old requests
            self.requests[identifier] = [
                t for t in self.requests[identifier]
                if current_time - t < window
            ]
            
            # Check limit
            if len(self.requests[identifier]) >= limit:
                return False
            
            # Record request
            self.requests[identifier].append(current_time)
            
            return True
    
    def get_remaining(self, identifier: str, category: str = 'default') -> int:
        """Get remaining requests"""
        with self.lock:
            limit, window = self.limits.get(category, self.limits['default'])
            current_time = time.time()
            
            # Count recent requests
            recent_requests = [
                t for t in self.requests[identifier]
                if current_time - t < window
            ]
            
            return max(0, limit - len(recent_requests))