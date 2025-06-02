import time
import logging
import psutil
from typing import Dict, Any
from config import Config

logger = logging.getLogger(__name__)

class HealthChecker:
    """Comprehensive health check system"""
    
    def __init__(self, blockchain, db_manager):
        self.blockchain = blockchain
        self.db_manager = db_manager
        
    def get_system_health(self) -> Dict[str, Any]:
        """Get comprehensive system health status"""
        health_status = {
            "status": "healthy",
            "timestamp": time.time(),
            "version": "2.0.0",
            "environment": Config.ENV,
            "components": {},
            "metrics": {},
            "warnings": [],
            "errors": []
        }
        
        # Check database health
        health_status["components"]["database"] = self._check_database()
        
        # Check blockchain health
        health_status["components"]["blockchain"] = self._check_blockchain()
        
        # Check P2P network health
        health_status["components"]["p2p_network"] = self._check_p2p_network()
        
        # Check system resources
        health_status["components"]["system_resources"] = self._check_system_resources()
        
        # Check security systems
        health_status["components"]["security"] = self._check_security_systems()
        
        # Determine overall status
        health_status["status"] = self._determine_overall_status(health_status["components"])
        
        return health_status
    
    def _check_database(self) -> Dict[str, Any]:
        """Check database health"""
        try:
            status = {
                "status": "healthy",
                "connected": self.db_manager.is_connected,
                "engine": Config.DB_ENGINE,
                "response_time": None
            }
            
            # Test database response time
            start_time = time.time()
            with self.db_manager.get_connection() as conn:
                if Config.DB_ENGINE == 'postgres':
                    cursor = conn.cursor()
                    cursor.execute('SELECT 1')
                    cursor.fetchone()
                else:
                    cursor = conn.cursor()
                    cursor.execute('SELECT 1')
                    cursor.fetchone()
            
            response_time = (time.time() - start_time) * 1000  # ms
            status["response_time"] = response_time
            
            if response_time > 1000:  # 1 second
                status["status"] = "degraded"
                status["warning"] = "High database response time"
            
            return status
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e)
            }
    
    def _check_blockchain(self) -> Dict[str, Any]:
        """Check blockchain health"""
        try:
            status = {
                "status": "healthy",
                "chain_height": len(self.blockchain.chain),
                "difficulty": self.blockchain.difficulty,
                "mempool_size": self.blockchain.mempool.size(),
                "last_block_time": None
            }
            
            # Check last block time
            if len(self.blockchain.chain) > 0:
                last_block = self.blockchain.chain[-1]
                last_block_time = time.time() - last_block['timestamp']
                status["last_block_time"] = last_block_time
                
                # Warning if no block in 30 minutes
                if last_block_time > 1800:
                    status["status"] = "degraded"
                    status["warning"] = "No recent blocks"
            
            # Check mempool size
            if status["mempool_size"] > 10000:
                status["status"] = "degraded"
                status["warning"] = "Large mempool size"
            
            return status
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    def _check_p2p_network(self) -> Dict[str, Any]:
        """Check P2P network health"""
        try:
            p2p_network = getattr(self.blockchain, 'p2p_network', None)
            
            if not p2p_network:
                return {
                    "status": "disabled",
                    "running": False,
                    "connected_peers": 0
                }
            
            status = {
                "status": "healthy",
                "running": p2p_network.running,
                "connected_peers": len(p2p_network.connected_peers),
                "port": Config.P2P_PORT
            }
            
            if not p2p_network.running:
                status["status"] = "unhealthy"
                status["error"] = "P2P network not running"
            elif len(p2p_network.connected_peers) == 0:
                status["status"] = "degraded"
                status["warning"] = "No connected peers"
            
            return status
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    def _check_system_resources(self) -> Dict[str, Any]:
        """Check system resource usage"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            status = {
                "status": "healthy",
                "cpu_usage": cpu_percent,
                "memory_usage": memory.percent,
                "disk_usage": disk.percent,
                "available_memory": memory.available,
                "available_disk": disk.free
            }
            
            # Check thresholds
            if cpu_percent > 90:
                status["status"] = "degraded"
                status["warning"] = "High CPU usage"
            elif memory.percent > 90:
                status["status"] = "degraded"
                status["warning"] = "High memory usage"
            elif disk.percent > 90:
                status["status"] = "degraded"
                status["warning"] = "High disk usage"
            
            return status
            
        except Exception as e:
            return {
                "status": "unknown",
                "error": str(e)
            }
    
    def _check_security_systems(self) -> Dict[str, Any]:
        """Check security system health"""
        try:
            status = {
                "status": "healthy",
                "jwt_configured": bool(Config.JWT_SECRET),
                "https_enabled": Config.ENABLE_HTTPS,
                "rate_limiting": True,
                "cors_configured": len(Config.CORS_ORIGINS) > 0
            }
            
            warnings = []
            if not Config.JWT_SECRET:
                warnings.append("JWT secret not configured")
            if not Config.ENABLE_HTTPS and Config.ENV == 'production':
                warnings.append("HTTPS not enabled in production")
            if '*' in Config.CORS_ORIGINS:
                warnings.append("CORS allows all origins")
            
            if warnings:
                status["status"] = "degraded"
                status["warnings"] = warnings
            
            return status
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }
    
    def _determine_overall_status(self, components: Dict[str, Any]) -> str:
        """Determine overall system status"""
        statuses = [comp.get('status', 'unknown') for comp in components.values()]
        
        if 'unhealthy' in statuses:
            return 'unhealthy'
        elif 'degraded' in statuses:
            return 'degraded'
        elif 'unknown' in statuses:
            return 'unknown'
        else:
            return 'healthy'