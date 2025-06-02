import time
import threading
from typing import Dict, Any
from collections import defaultdict, deque
import logging

logger = logging.getLogger(__name__)

class MetricsCollector:
    """Collect and expose metrics for monitoring"""
    
    def __init__(self):
        self.counters = defaultdict(int)
        self.gauges = defaultdict(float)
        self.histograms = defaultdict(list)
        self.timers = defaultdict(list)
        
        # Rolling windows for rates
        self.rolling_windows = defaultdict(lambda: deque(maxlen=3600))  # 1 hour
        
        self.lock = threading.RLock()
        
        # Start collection thread
        threading.Thread(target=self._collect_system_metrics, daemon=True).start()
    
    def increment(self, metric: str, value: int = 1):
        """Increment a counter"""
        with self.lock:
            self.counters[metric] += value
    
    def gauge(self, metric: str, value: float):
        """Set a gauge value"""
        with self.lock:
            self.gauges[metric] = value
    
    def histogram(self, metric: str, value: float):
        """Add value to histogram"""
        with self.lock:
            self.histograms[metric].append(value)
            
            # Keep only last 10000 values
            if len(self.histograms[metric]) > 10000:
                self.histograms[metric] = self.histograms[metric][-10000:]
    
    def timer(self, metric: str, duration: float):
        """Record timer value"""
        with self.lock:
            self.timers[metric].append(duration)
            
            # Keep only last 10000 values
            if len(self.timers[metric]) > 10000:
                self.timers[metric] = self.timers[metric][-10000:]
    
    def record_request(self, endpoint: str, method: str, status: int, duration: float):
        """Record API request metrics"""
        self.increment(f'api_requests_total')
        self.increment(f'api_requests_{method}_{status}')
        self.timer(f'api_request_duration_{endpoint}', duration)
        
        # Record in rolling window for rate calculation
        with self.lock:
            self.rolling_windows['requests'].append(time.time())
    
    def record_transaction_amount(self, amount: float):
        """Record transaction amount"""
        self.histogram('transaction_amounts', amount)
        self.increment('transaction_volume', int(amount * 100000000))  # In satoshis
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all metrics"""
        with self.lock:
            # Calculate rates
            current_time = time.time()
            request_times = list(self.rolling_windows['requests'])
            recent_requests = [t for t in request_times if current_time - t < 60]
            
            # Calculate percentiles for histograms
            percentiles = {}
            for metric, values in self.histograms.items():
                if values:
                    sorted_values = sorted(values)
                    percentiles[metric] = {
                        'p50': sorted_values[len(sorted_values) // 2],
                        'p95': sorted_values[int(len(sorted_values) * 0.95)],
                        'p99': sorted_values[int(len(sorted_values) * 0.99)]
                    }
            
            return {
                'counters': dict(self.counters),
                'gauges': dict(self.gauges),
                'rates': {
                    'requests_per_minute': len(recent_requests)
                },
                'percentiles': percentiles
            }
    
    def _collect_system_metrics(self):
        """Collect system metrics periodically"""
        while True:
            try:
                # CPU usage
                import psutil
                self.gauge('system_cpu_percent', psutil.cpu_percent())
                
                # Memory usage
                memory = psutil.virtual_memory()
                self.gauge('system_memory_percent', memory.percent)
                self.gauge('system_memory_available_mb', memory.available / 1024 / 1024)
                
                # Disk usage
                disk = psutil.disk_usage('/')
                self.gauge('system_disk_percent', disk.percent)
                
                time.sleep(10)
                
            except Exception as e:
                logger.error(f"Error collecting system metrics: {str(e)}")
                time.sleep(60)