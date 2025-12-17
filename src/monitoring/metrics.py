"""
Prometheus metrics collection for monitoring
"""
import logging
from typing import Dict, Any
import time
from collections import deque
from threading import Lock

try:
    from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST, REGISTRY
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    REGISTRY = None
    logging.warning("prometheus_client not available")

logger = logging.getLogger(__name__)


class MetricsCollector:
    """
    Collect and expose Prometheus metrics
    
    Metrics:
    - Request throughput (TPS)
    - Latency percentiles (p50, p95, p99)
    - CyborgDB query performance
    - Fraud detection rates
    - Error rates
    """
    
    def __init__(self):
        """Initialize metrics collector"""
        self.lock = Lock()
        self.start_time = time.time()
        
        # In-memory metrics storage
        self.request_count = 0
        self.error_count = 0
        self.fraud_count = 0
        self.latencies = deque(maxlen=10000)  # Keep last 10k latencies
        self.fraud_scores = deque(maxlen=10000)
        
        if PROMETHEUS_AVAILABLE:
            self._init_prometheus_metrics()
    
    def _init_prometheus_metrics(self):
        """Initialize Prometheus metrics"""
        # Check if metrics already exist
        try:
            # Try to get existing metrics from registry
            for collector in list(REGISTRY._collector_to_names.keys()):
                if hasattr(collector, '_name') and 'securestream' in collector._name:
                    return  # Metrics already initialized
        except:
            pass
        
        # Request metrics
        self.request_counter = Counter(
            'securestream_requests_total',
            'Total number of requests',
            ['endpoint', 'status']
        )
        
        self.request_latency = Histogram(
            'securestream_request_duration_seconds',
            'Request duration in seconds',
            ['endpoint'],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
        )
        
        # Fraud detection metrics
        self.fraud_score_histogram = Histogram(
            'securestream_fraud_score',
            'Distribution of fraud scores',
            buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
        )
        
        self.fraud_alerts = Counter(
            'securestream_fraud_alerts_total',
            'Total number of fraud alerts',
            ['risk_level']
        )
        
        # CyborgDB metrics
        self.cyborgdb_query_duration = Histogram(
            'securestream_cyborgdb_query_duration_seconds',
            'CyborgDB query duration',
            buckets=(0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1)
        )
        
        # System metrics
        self.active_requests = Gauge(
            'securestream_active_requests',
            'Number of active requests'
        )
        
        logger.info("Prometheus metrics initialized")
    
    def record_request(self, endpoint: str, duration: float, status: str = "success"):
        """
        Record a request
        
        Args:
            endpoint: API endpoint name
            duration: Request duration in seconds
            status: Request status (success/error)
        """
        with self.lock:
            self.request_count += 1
            self.latencies.append(duration)
            
            if status == "error":
                self.error_count += 1
        
        if PROMETHEUS_AVAILABLE:
            self.request_counter.labels(endpoint=endpoint, status=status).inc()
            self.request_latency.labels(endpoint=endpoint).observe(duration)
    
    def record_fraud_score(self, score: float, risk_level: str = None):
        """
        Record a fraud score
        
        Args:
            score: Fraud risk score (0-1)
            risk_level: Risk level if alert generated
        """
        with self.lock:
            self.fraud_scores.append(score)
            
            if score >= 0.75:  # Fraud threshold
                self.fraud_count += 1
        
        if PROMETHEUS_AVAILABLE:
            self.fraud_score_histogram.observe(score)
            
            if risk_level:
                self.fraud_alerts.labels(risk_level=risk_level).inc()
    
    def record_cyborgdb_query(self, duration: float):
        """
        Record CyborgDB query duration
        
        Args:
            duration: Query duration in seconds
        """
        if PROMETHEUS_AVAILABLE:
            self.cyborgdb_query_duration.observe(duration)
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get current metrics summary
        
        Returns:
            Dictionary of metrics
        """
        with self.lock:
            uptime = time.time() - self.start_time
            
            # Calculate latency percentiles
            sorted_latencies = sorted(self.latencies) if self.latencies else [0]
            p50_idx = int(len(sorted_latencies) * 0.50)
            p95_idx = int(len(sorted_latencies) * 0.95)
            p99_idx = int(len(sorted_latencies) * 0.99)
            
            return {
                "total_requests": self.request_count,
                "requests_per_second": self.request_count / uptime if uptime > 0 else 0,
                "average_latency_ms": (sum(self.latencies) / len(self.latencies) * 1000) if self.latencies else 0,
                "p50_latency_ms": sorted_latencies[p50_idx] * 1000 if sorted_latencies else 0,
                "p95_latency_ms": sorted_latencies[p95_idx] * 1000 if sorted_latencies else 0,
                "p99_latency_ms": sorted_latencies[p99_idx] * 1000 if sorted_latencies else 0,
                "fraud_detection_rate": (self.fraud_count / self.request_count * 100) if self.request_count > 0 else 0,
                "error_rate": (self.error_count / self.request_count * 100) if self.request_count > 0 else 0,
                "uptime_seconds": uptime
            }
    
    def export_prometheus(self) -> bytes:
        """Export metrics in Prometheus format"""
        if PROMETHEUS_AVAILABLE:
            return generate_latest()
        return b""


# Global metrics collector instance
metrics_collector = MetricsCollector()
