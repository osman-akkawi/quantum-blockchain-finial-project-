#!/usr/bin/env python3
"""
Enhanced Health Check System

Provides comprehensive health monitoring for all application components
including database, Redis, blockchain, and system resources.
"""

import time
import json
import psutil
import logging
import requests
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed

class HealthStatus(Enum):
    """Health check status levels"""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"

@dataclass
class HealthCheckResult:
    """Health check result data structure"""
    name: str
    status: HealthStatus
    message: str
    details: Dict[str, Any]
    timestamp: datetime
    duration_ms: float
    metadata: Dict[str, Any] = None

class HealthChecker:
    """Base health checker class"""
    
    def __init__(self, name: str, timeout: int = 30):
        self.name = name
        self.timeout = timeout
        self.last_result = None
        self.check_count = 0
        self.failure_count = 0
    
    def check(self) -> HealthCheckResult:
        """Perform health check"""
        start_time = time.time()
        self.check_count += 1
        
        try:
            result = self._perform_check()
            duration_ms = (time.time() - start_time) * 1000
            
            health_result = HealthCheckResult(
                name=self.name,
                status=result.get('status', HealthStatus.UNKNOWN),
                message=result.get('message', 'No message'),
                details=result.get('details', {}),
                timestamp=datetime.utcnow(),
                duration_ms=duration_ms,
                metadata={
                    'check_count': self.check_count,
                    'failure_count': self.failure_count,
                    'success_rate': (self.check_count - self.failure_count) / self.check_count * 100
                }
            )
            
            if health_result.status != HealthStatus.HEALTHY:
                self.failure_count += 1
            
            self.last_result = health_result
            return health_result
            
        except Exception as e:
            self.failure_count += 1
            duration_ms = (time.time() - start_time) * 1000
            
            error_result = HealthCheckResult(
                name=self.name,
                status=HealthStatus.CRITICAL,
                message=f"Health check failed: {str(e)}",
                details={'error': str(e), 'error_type': type(e).__name__},
                timestamp=datetime.utcnow(),
                duration_ms=duration_ms,
                metadata={
                    'check_count': self.check_count,
                    'failure_count': self.failure_count,
                    'success_rate': (self.check_count - self.failure_count) / self.check_count * 100
                }
            )
            
            self.last_result = error_result
            return error_result
    
    def _perform_check(self) -> Dict[str, Any]:
        """Override this method to implement specific health check logic"""
        raise NotImplementedError("Subclasses must implement _perform_check")

class DatabaseHealthChecker(HealthChecker):
    """Database health checker"""
    
    def __init__(self, database_manager, timeout: int = 10):
        super().__init__("database", timeout)
        self.db_manager = database_manager
    
    def _perform_check(self) -> Dict[str, Any]:
        """Check database health"""
        try:
            # Test basic connectivity
            start_time = time.time()
            result = self.db_manager.execute_query("SELECT 1 as health_check")
            query_time = (time.time() - start_time) * 1000
            
            if not result:
                return {
                    'status': HealthStatus.CRITICAL,
                    'message': 'Database query returned no results',
                    'details': {'query_time_ms': query_time}
                }
            
            # Check connection pool status
            pool_info = self._get_pool_info()
            
            # Check database size and performance
            db_stats = self._get_database_stats()
            
            # Determine status based on metrics
            status = HealthStatus.HEALTHY
            message = "Database is healthy"
            
            if query_time > 1000:  # > 1 second
                status = HealthStatus.WARNING
                message = "Database response time is slow"
            elif query_time > 5000:  # > 5 seconds
                status = HealthStatus.CRITICAL
                message = "Database response time is critical"
            
            return {
                'status': status,
                'message': message,
                'details': {
                    'query_time_ms': query_time,
                    'pool_info': pool_info,
                    'database_stats': db_stats
                }
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'Database health check failed: {str(e)}',
                'details': {'error': str(e)}
            }
    
    def _get_pool_info(self) -> Dict[str, Any]:
        """Get connection pool information"""
        try:
            if hasattr(self.db_manager, 'connection_pool'):
                pool = self.db_manager.connection_pool
                return {
                    'total_connections': pool.maxconn if hasattr(pool, 'maxconn') else 'unknown',
                    'available_connections': pool.qsize() if hasattr(pool, 'qsize') else 'unknown',
                    'pool_status': 'active'
                }
        except Exception:
            pass
        
        return {'pool_status': 'unavailable'}
    
    def _get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            # Get table count
            table_count_result = self.db_manager.execute_query(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'"
            )
            table_count = table_count_result[0][0] if table_count_result else 0
            
            # Get database size (PostgreSQL specific)
            size_result = self.db_manager.execute_query(
                "SELECT pg_size_pretty(pg_database_size(current_database()))"
            )
            db_size = size_result[0][0] if size_result else 'unknown'
            
            return {
                'table_count': table_count,
                'database_size': db_size
            }
        except Exception:
            return {'stats_available': False}

class RedisHealthChecker(HealthChecker):
    """Redis health checker"""
    
    def __init__(self, redis_client, timeout: int = 5):
        super().__init__("redis", timeout)
        self.redis = redis_client
    
    def _perform_check(self) -> Dict[str, Any]:
        """Check Redis health"""
        try:
            # Test basic connectivity
            start_time = time.time()
            pong = self.redis.ping()
            ping_time = (time.time() - start_time) * 1000
            
            if not pong:
                return {
                    'status': HealthStatus.CRITICAL,
                    'message': 'Redis ping failed',
                    'details': {'ping_time_ms': ping_time}
                }
            
            # Get Redis info
            redis_info = self.redis.info()
            
            # Check memory usage
            memory_usage = redis_info.get('used_memory_human', 'unknown')
            memory_peak = redis_info.get('used_memory_peak_human', 'unknown')
            
            # Check connected clients
            connected_clients = redis_info.get('connected_clients', 0)
            
            # Determine status
            status = HealthStatus.HEALTHY
            message = "Redis is healthy"
            
            if ping_time > 100:  # > 100ms
                status = HealthStatus.WARNING
                message = "Redis response time is slow"
            elif ping_time > 1000:  # > 1 second
                status = HealthStatus.CRITICAL
                message = "Redis response time is critical"
            
            return {
                'status': status,
                'message': message,
                'details': {
                    'ping_time_ms': ping_time,
                    'memory_usage': memory_usage,
                    'memory_peak': memory_peak,
                    'connected_clients': connected_clients,
                    'redis_version': redis_info.get('redis_version', 'unknown')
                }
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'Redis health check failed: {str(e)}',
                'details': {'error': str(e)}
            }

class BlockchainHealthChecker(HealthChecker):
    """Blockchain health checker"""
    
    def __init__(self, blockchain_manager, timeout: int = 15):
        super().__init__("blockchain", timeout)
        self.blockchain = blockchain_manager
    
    def _perform_check(self) -> Dict[str, Any]:
        """Check blockchain health"""
        try:
            # Check blockchain height
            current_height = self.blockchain.get_blockchain_height()
            
            # Check last block timestamp
            last_block = self.blockchain.get_latest_block()
            last_block_time = last_block.get('timestamp') if last_block else None
            
            # Calculate time since last block
            time_since_last_block = None
            if last_block_time:
                time_since_last_block = time.time() - last_block_time
            
            # Check mining status
            mining_status = getattr(self.blockchain, 'is_mining', lambda: False)()
            
            # Check peer connections
            peer_count = len(getattr(self.blockchain, 'peers', []))
            
            # Determine status
            status = HealthStatus.HEALTHY
            message = "Blockchain is healthy"
            
            if time_since_last_block and time_since_last_block > 3600:  # > 1 hour
                status = HealthStatus.WARNING
                message = "No new blocks for over 1 hour"
            elif time_since_last_block and time_since_last_block > 7200:  # > 2 hours
                status = HealthStatus.CRITICAL
                message = "No new blocks for over 2 hours"
            
            if peer_count == 0:
                status = HealthStatus.WARNING
                message = "No peer connections"
            
            return {
                'status': status,
                'message': message,
                'details': {
                    'blockchain_height': current_height,
                    'last_block_time': last_block_time,
                    'time_since_last_block_seconds': time_since_last_block,
                    'mining_status': mining_status,
                    'peer_count': peer_count
                }
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'Blockchain health check failed: {str(e)}',
                'details': {'error': str(e)}
            }

class SystemHealthChecker(HealthChecker):
    """System resource health checker"""
    
    def __init__(self, timeout: int = 5):
        super().__init__("system", timeout)
    
    def _perform_check(self) -> Dict[str, Any]:
        """Check system health"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_available = memory.available
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            disk_free = disk.free
            
            # Network I/O
            network = psutil.net_io_counters()
            
            # Load average (Unix-like systems)
            load_avg = None
            try:
                load_avg = psutil.getloadavg()
            except AttributeError:
                # Windows doesn't have load average
                pass
            
            # Determine status
            status = HealthStatus.HEALTHY
            message = "System is healthy"
            warnings = []
            
            if cpu_percent > 80:
                warnings.append(f"High CPU usage: {cpu_percent}%")
                status = HealthStatus.WARNING
            elif cpu_percent > 95:
                warnings.append(f"Critical CPU usage: {cpu_percent}%")
                status = HealthStatus.CRITICAL
            
            if memory_percent > 85:
                warnings.append(f"High memory usage: {memory_percent}%")
                status = HealthStatus.WARNING
            elif memory_percent > 95:
                warnings.append(f"Critical memory usage: {memory_percent}%")
                status = HealthStatus.CRITICAL
            
            if disk_percent > 90:
                warnings.append(f"High disk usage: {disk_percent:.1f}%")
                status = HealthStatus.WARNING
            elif disk_percent > 98:
                warnings.append(f"Critical disk usage: {disk_percent:.1f}%")
                status = HealthStatus.CRITICAL
            
            if warnings:
                message = "; ".join(warnings)
            
            details = {
                'cpu_percent': cpu_percent,
                'memory_percent': memory_percent,
                'memory_available_bytes': memory_available,
                'disk_percent': disk_percent,
                'disk_free_bytes': disk_free,
                'network_bytes_sent': network.bytes_sent,
                'network_bytes_recv': network.bytes_recv
            }
            
            if load_avg:
                details['load_average'] = load_avg
            
            return {
                'status': status,
                'message': message,
                'details': details
            }
            
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'System health check failed: {str(e)}',
                'details': {'error': str(e)}
            }

class ExternalServiceHealthChecker(HealthChecker):
    """External service health checker"""
    
    def __init__(self, service_name: str, url: str, timeout: int = 10):
        super().__init__(f"external_{service_name}", timeout)
        self.service_name = service_name
        self.url = url
    
    def _perform_check(self) -> Dict[str, Any]:
        """Check external service health"""
        try:
            start_time = time.time()
            response = requests.get(self.url, timeout=self.timeout)
            response_time = (time.time() - start_time) * 1000
            
            status = HealthStatus.HEALTHY
            message = f"{self.service_name} is healthy"
            
            if response.status_code != 200:
                status = HealthStatus.CRITICAL
                message = f"{self.service_name} returned status {response.status_code}"
            elif response_time > 5000:  # > 5 seconds
                status = HealthStatus.WARNING
                message = f"{self.service_name} response time is slow"
            
            return {
                'status': status,
                'message': message,
                'details': {
                    'status_code': response.status_code,
                    'response_time_ms': response_time,
                    'url': self.url
                }
            }
            
        except requests.exceptions.Timeout:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'{self.service_name} request timed out',
                'details': {'timeout_seconds': self.timeout, 'url': self.url}
            }
        except Exception as e:
            return {
                'status': HealthStatus.CRITICAL,
                'message': f'{self.service_name} health check failed: {str(e)}',
                'details': {'error': str(e), 'url': self.url}
            }

class HealthCheckManager:
    """Manages all health checks"""
    
    def __init__(self):
        self.checkers: List[HealthChecker] = []
        self.check_history: List[Dict[str, HealthCheckResult]] = []
        self.max_history = 100
    
    def register_checker(self, checker: HealthChecker):
        """Register a health checker"""
        self.checkers.append(checker)
        logging.info(f"Registered health checker: {checker.name}")
    
    def run_all_checks(self, parallel: bool = True) -> Dict[str, HealthCheckResult]:
        """Run all health checks"""
        results = {}
        
        if parallel and len(self.checkers) > 1:
            # Run checks in parallel
            with ThreadPoolExecutor(max_workers=len(self.checkers)) as executor:
                future_to_checker = {executor.submit(checker.check): checker for checker in self.checkers}
                
                for future in as_completed(future_to_checker):
                    checker = future_to_checker[future]
                    try:
                        result = future.result()
                        results[checker.name] = result
                    except Exception as e:
                        logging.error(f"Health check failed for {checker.name}: {e}")
                        results[checker.name] = HealthCheckResult(
                            name=checker.name,
                            status=HealthStatus.CRITICAL,
                            message=f"Health check execution failed: {str(e)}",
                            details={'error': str(e)},
                            timestamp=datetime.utcnow(),
                            duration_ms=0
                        )
        else:
            # Run checks sequentially
            for checker in self.checkers:
                try:
                    result = checker.check()
                    results[checker.name] = result
                except Exception as e:
                    logging.error(f"Health check failed for {checker.name}: {e}")
                    results[checker.name] = HealthCheckResult(
                        name=checker.name,
                        status=HealthStatus.CRITICAL,
                        message=f"Health check execution failed: {str(e)}",
                        details={'error': str(e)},
                        timestamp=datetime.utcnow(),
                        duration_ms=0
                    )
        
        # Store results in history
        self.check_history.append(results)
        if len(self.check_history) > self.max_history:
            self.check_history.pop(0)
        
        return results
    
    def get_overall_status(self, results: Dict[str, HealthCheckResult] = None) -> HealthStatus:
        """Get overall system health status"""
        if results is None:
            results = self.run_all_checks()
        
        if not results:
            return HealthStatus.UNKNOWN
        
        statuses = [result.status for result in results.values()]
        
        if HealthStatus.CRITICAL in statuses:
            return HealthStatus.CRITICAL
        elif HealthStatus.WARNING in statuses:
            return HealthStatus.WARNING
        elif all(status == HealthStatus.HEALTHY for status in statuses):
            return HealthStatus.HEALTHY
        else:
            return HealthStatus.UNKNOWN
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get comprehensive health summary"""
        results = self.run_all_checks()
        overall_status = self.get_overall_status(results)
        
        summary = {
            'overall_status': overall_status.value,
            'timestamp': datetime.utcnow().isoformat(),
            'checks': {},
            'statistics': {
                'total_checks': len(results),
                'healthy': sum(1 for r in results.values() if r.status == HealthStatus.HEALTHY),
                'warning': sum(1 for r in results.values() if r.status == HealthStatus.WARNING),
                'critical': sum(1 for r in results.values() if r.status == HealthStatus.CRITICAL),
                'unknown': sum(1 for r in results.values() if r.status == HealthStatus.UNKNOWN)
            }
        }
        
        for name, result in results.items():
            summary['checks'][name] = {
                'status': result.status.value,
                'message': result.message,
                'duration_ms': result.duration_ms,
                'details': result.details,
                'metadata': result.metadata
            }
        
        return summary
    
    def get_health_trends(self, hours: int = 24) -> Dict[str, Any]:
        """Get health trends over time"""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        trends = {}
        for checker in self.checkers:
            checker_name = checker.name
            trends[checker_name] = {
                'success_rate': checker.metadata.get('success_rate', 0) if checker.last_result else 0,
                'total_checks': checker.check_count,
                'failures': checker.failure_count,
                'last_status': checker.last_result.status.value if checker.last_result else 'unknown'
            }
        
        return trends

# Global health check manager
health_manager = HealthCheckManager()