"""
Kafka configuration for production streaming.
"""
import os
from typing import Dict

# Kafka broker configuration
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

# Topic configuration
TOPICS = {
    "transactions": "transactions",
    "fraud_alerts": "fraud_alerts",
    "high_risk_alerts": "high_risk_alerts",
    "metrics": "fraud_metrics"
}

# Producer configuration
PRODUCER_CONFIG: Dict = {
    "bootstrap_servers": KAFKA_BOOTSTRAP_SERVERS,
    "acks": "all",  # Wait for all replicas
    "retries": 3,
    "max_in_flight_requests_per_connection": 1,  # Ensure ordering
    "compression_type": "snappy",
    "linger_ms": 10,  # Small batching for low latency
    "batch_size": 16384,
    "value_serializer": lambda v: v.encode('utf-8') if isinstance(v, str) else v
}

# Consumer configuration
CONSUMER_CONFIG: Dict = {
    "bootstrap_servers": KAFKA_BOOTSTRAP_SERVERS,
    "group_id": "fraud-detection-group",
    "auto_offset_reset": "latest",  # Only process new transactions
    "enable_auto_commit": False,  # Manual commit for reliability
    "max_poll_records": 100,
    "session_timeout_ms": 30000,
    "value_deserializer": lambda v: v.decode('utf-8') if v else None
}

# Alert thresholds
ALERT_THRESHOLDS = {
    "high_risk": 0.8,  # Fraud score >= 0.8
    "medium_risk": 0.5,  # Fraud score >= 0.5
    "suspicious_velocity": 5,  # 5+ transactions in 60 seconds
    "high_amount": 10000  # Transactions >= $10k
}

# Processing configuration
PROCESSING_CONFIG = {
    "batch_timeout_ms": 100,  # Process batches every 100ms
    "max_batch_size": 50,
    "embedding_cache_size": 1000,
    "rate_limit_per_second": 1000
}
