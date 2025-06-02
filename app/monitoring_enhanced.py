from prometheus_client import Counter, Histogram, Gauge, Info
from prometheus_client.core import CollectorRegistry
from opentelemetry import trace
from opentelemetry.exporter.jaeger import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
import time
import psutil
import logging
from typing import Dict, Any, Callable
from functools import wraps
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Prometheus metrics
registry = CollectorRegistry()

# Counters
transaction_counter = Counter(
    'blockchain_transactions_total',
    'Total number of transactions processed',
    ['status', 'type'],
    registry=registry
)

block_counter = Counter(
    'blockchain_blocks_total',
    'Total number of blocks mined',
    ['miner'],
    registry=registry
)

error_counter = Counter(
    'blockchain_errors_total',
    'Total number of errors',
    ['component', 'error_type'],
    registry=registry
)

api_request_counter = Counter(
    'blockchain_api_requests_total',
    'Total API requests',
    ['method', 'endpoint', 'status'],
    registry=registry
)

# Histograms
transaction_duration = Histogram(
    'blockchain_transaction_duration_seconds',
    'Transaction processing duration',
    ['type'],
    buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=registry
)

block_mining_duration = Histogram(
    'blockchain_block_mining_duration_seconds',
    'Block mining duration',
    buckets=(1, 5, 10, 30, 60, 120, 300, 600),
    registry=registry
)

api_request_duration = Histogram(
    'blockchain_api_request_duration_seconds',
    'API request duration',
    ['method', 'endpoint'],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
    registry=registry
)

# Gauges
chain_height_gauge = Gauge(
    'blockchain_chain_height',
    'Current blockchain height',
    registry=registry
)

mempool_size_gauge = Gauge(
    'blockchain_mempool_size',
    'Current mempool size',
    registry=registry
)

peer_count_gauge = Gauge(
    'blockchain_peer_count',
    'Number of connected peers',
    registry=registry
)

system_cpu_gauge = Gauge(
    'blockchain_system_cpu_percent',
    'System CPU usage',
    registry=registry
)

system_memory_gauge = Gauge(
    'blockchain_system_memory_percent',
    'System memory usage',
    registry=registry
)

# Info
node_info = Info(
    'blockchain_node',
    'Node information',
    registry=registry
)

@dataclass
class MetricConfig:
    """Metric configuration"""
    enabled: bool = True
    push_gateway_url: Optional[str] = None
    push_interval: int = 60
    jaeger_endpoint: Optional[str] = None
    service_name: str = 'quantum-blockchain'

class EnhancedMonitoring:
    """Enhanced monitoring with metrics and tracing"""
    
    def __init__(self, config: MetricConfig):
        self.config = config
        self.tracer = None
        
        if config.enabled:
            self._setup_tracing()
            self._setup_metrics_push()
    
    def _setup_tracing(self):
        """Setup distributed tracing"""
        if not self.config.jaeger_endpoint:
            return
        
        trace.set_tracer_provider(TracerProvider())
        tracer_provider = trace.get_tracer_provider()
        
        # Create Jaeger exporter
        jaeger_exporter = JaegerExporter(
            agent_host_name=self.config.jaeger_endpoint.split(':')[0],
            agent_port=int(self.config.jaeger_endpoint.split(':')[1]),
            service_name=self.config.service_name,
        )
        
        # Add span processor
        span_processor = BatchSpanProcessor(jaeger_exporter)
        tracer_provider.add_span_processor(span_processor)
        
        self.tracer = trace.get_tracer(__name__)
        
        # Instrument frameworks
        FlaskInstrumentor().instrument()
        RequestsInstrumentor().instrument()
        SQLAlchemyInstrumentor().instrument()
    
    def _setup_metrics_push(self):
        """Setup metrics push to Prometheus Pushgateway"""
        if not self.config.push_gateway_url:
            return
        
        from prometheus_client import push_to_gateway
        
        def push_metrics():
            while True:
                try:
                    push_to_gateway(
                        self.config.push_gateway_url,
                        job=self.config.service_name,
                        registry=registry
                    )
                except Exception as e:
                    logger.error(f"Failed to push metrics: {e}")
                
                time.sleep(self.config.push_interval)
        
        import threading
        push_thread = threading.Thread(target=push_metrics, daemon=True)
        push_thread.start()
    
    def track_transaction(self, tx_type: str = 'standard'):
        """Decorator to track transaction metrics"""
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                with transaction_duration.labels(type=tx_type).time():
                    try:
                        result = func(*args, **kwargs)
                        transaction_counter.labels(
                            status='success',
                            type=tx_type
                        ).inc()
                        return result
                    except Exception as e:
                        transaction_counter.labels(
                            status='failed',
                            type=tx_type
                        ).inc()
                        raise
            
            return wrapper
        return decorator
    
    def track_api_request(self, endpoint: str):
        """Decorator to track API request metrics"""
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                from flask import request
                
                start_time = time.time()
                method = request.method
                
                try:
                    result = func(*args, **kwargs)
                    status = result[1] if isinstance(result, tuple) else 200
                    
                    api_request_counter.labels(
                        method=method,
                        endpoint=endpoint,
                        status=status
                    ).inc()
                    
                    return result
                    
                except Exception as e:
                    api_request_counter.labels(
                        method=method,
                        endpoint=endpoint,
                        status=500
                    ).inc()
                    raise
                    
                finally:
                    duration = time.time() - start_time
                    api_request_duration.labels(
                        method=method,
                        endpoint=endpoint
                    ).observe(duration)
            
            return wrapper
        return decorator
    
    def track_block_mining(self, miner: str):
        """Track block mining metrics"""
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                with block_mining_duration.time():
                    try:
                        result = func(*args, **kwargs)
                        if result[0]:  # Success
                            block_counter.labels(miner=miner).inc()
                        return result
                    except Exception as e:
                        error_counter.labels(
                            component='mining',
                            error_type=type(e).__name__
                        ).inc()
                        raise
            
            return wrapper
        return decorator
    
    def update_system_metrics(self):
        """Update system resource metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            system_cpu_gauge.set(cpu_percent)
            
            # Memory usage
            memory = psutil.virtual_memory()
            system_memory_gauge.set(memory.percent)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            
            # Network I/O
            network = psutil.net_io_counters()
            
        except Exception as e:
            logger.error(f"Failed to update system metrics: {e}")
    
    def update_blockchain_metrics(self, blockchain):
        """Update blockchain-specific metrics"""
        try:
            # Chain height
            chain_height_gauge.set(len(blockchain.chain))
            
            # Mempool size
            mempool_size_gauge.set(blockchain.mempool.size())
            
            # Peer count
            if blockchain.p2p_network:
                peer_count_gauge.set(len(blockchain.p2p_network.connected_peers))
            
            # Node info
            node_info.info({
                'version': '2.0.0',
                'node_id': blockchain.node_id,
                'network': 'mainnet',
                'role': 'full_node'
            })
            
        except Exception as e:
            logger.error(f"Failed to update blockchain metrics: {e}")
    
    def create_span(self, name: str, attributes: Dict[str, Any] = None):
        """Create a new trace span"""
        if not self.tracer:
            return None
        
        span = self.tracer.start_span(name)
        
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, str(value))
        
        return span

class HealthMonitor:
    """Advanced health monitoring"""
    
    def __init__(self):
        self.checks = {}
        self.check_results = {}
        self.check_history = {}
    
    def register_check(self, name: str, check_func: Callable, 
                     interval: int = 60, timeout: int = 10):
       """Register a health check"""
       self.checks[name] = {
           'func': check_func,
           'interval': interval,
           'timeout': timeout,
           'last_run': 0
       }
       self.check_history[name] = []
   
    async def run_checks(self):
       """Run all registered health checks"""
       current_time = time.time()
       results = {}
       
       for name, check in self.checks.items():
           # Check if it's time to run
           if current_time - check['last_run'] < check['interval']:
               # Use cached result
               results[name] = self.check_results.get(name, {
                   'status': 'unknown',
                   'message': 'Check not yet run'
               })
               continue
           
           # Run check with timeout
           try:
               import asyncio
               result = await asyncio.wait_for(
                   check['func'](),
                   timeout=check['timeout']
               )
               
               results[name] = result
               self.check_results[name] = result
               check['last_run'] = current_time
               
               # Update history
               self.check_history[name].append({
                   'timestamp': current_time,
                   'status': result['status']
               })
               
               # Keep only last 100 results
               self.check_history[name] = self.check_history[name][-100:]
               
           except asyncio.TimeoutError:
               results[name] = {
                   'status': 'unhealthy',
                   'message': 'Check timed out'
               }
           except Exception as e:
               results[name] = {
                   'status': 'unhealthy',
                   'message': str(e)
               }
       
       return results
   
    def get_check_history(self, name: str, duration: int = 3600) -> List[Dict]:
       """Get check history for the last duration seconds"""
       if name not in self.check_history:
           return []
       
       cutoff = time.time() - duration
       return [
           entry for entry in self.check_history[name]
           if entry['timestamp'] > cutoff
       ]
   
    def calculate_uptime(self, name: str, duration: int = 86400) -> float:
       """Calculate uptime percentage for a check"""
       history = self.get_check_history(name, duration)
       
       if not history:
           return 0.0
       
       healthy_count = sum(
           1 for entry in history 
           if entry['status'] == 'healthy'
       )
       
       return (healthy_count / len(history)) * 100

# Custom metrics for business logic
class BusinessMetrics:
   """Business-specific metrics"""
   
   def __init__(self):
       self.transaction_volume = Gauge(
           'blockchain_transaction_volume_total',
           'Total transaction volume in coins',
           registry=registry
       )
       
       self.unique_addresses = Gauge(
           'blockchain_unique_addresses_total',
           'Total unique addresses',
           registry=registry
       )
       
       self.average_block_time = Gauge(
           'blockchain_average_block_time_seconds',
           'Average time between blocks',
           registry=registry
       )
       
       self.network_hashrate = Gauge(
           'blockchain_network_hashrate',
           'Estimated network hashrate',
           registry=registry
       )
       
       self.fee_revenue = Counter(
           'blockchain_fee_revenue_total',
           'Total fee revenue',
           registry=registry
       )
   
   def update_metrics(self, blockchain):
       """Update business metrics"""
       try:
           # Transaction volume
           total_volume = sum(
               tx.get('amount', 0) 
               for block in blockchain.chain 
               for tx in block.get('transactions', [])
           )
           self.transaction_volume.set(total_volume)
           
           # Unique addresses
           unique_addrs = set()
           for block in blockchain.chain:
               for tx in block.get('transactions', []):
                   if tx.get('sender'):
                       unique_addrs.add(tx['sender'])
                   if tx.get('recipient'):
                       unique_addrs.add(tx['recipient'])
           
           self.unique_addresses.set(len(unique_addrs))
           
           # Average block time
           if len(blockchain.chain) > 1:
               recent_blocks = blockchain.chain[-100:]
               if len(recent_blocks) > 1:
                   time_diffs = []
                   for i in range(1, len(recent_blocks)):
                       diff = recent_blocks[i]['timestamp'] - recent_blocks[i-1]['timestamp']
                       time_diffs.append(diff)
                   
                   avg_time = sum(time_diffs) / len(time_diffs)
                   self.average_block_time.set(avg_time)
           
           # Network hashrate estimation
           if hasattr(blockchain, 'difficulty') and self.average_block_time._value:
               # Simplified estimation
               hashrate = (2 ** blockchain.difficulty) / self.average_block_time._value
               self.network_hashrate.set(hashrate)
           
       except Exception as e:
           logger.error(f"Failed to update business metrics: {e}")