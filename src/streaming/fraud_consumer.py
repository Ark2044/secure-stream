"""
Kafka consumer for real-time fraud detection.
Processes transaction streams with low-latency encrypted vector search.
"""
import json
import time
import asyncio
from datetime import datetime
from typing import Dict, List, Optional
from collections import deque
from kafka import KafkaConsumer
from kafka.errors import KafkaError
import logging

from src.streaming.kafka_config import CONSUMER_CONFIG, TOPICS, ALERT_THRESHOLDS, PROCESSING_CONFIG
from src.database.cyborg_client import CyborgDBClient
from src.detection.fraud_detector import FraudDetector
from src.ml.fraud_patterns import FraudPatterns
from src.monitoring.metrics import MetricsCollector

logger = logging.getLogger(__name__)


class FraudDetectionConsumer:
    """
    Real-time fraud detection consumer.
    Processes transactions from Kafka with encrypted vector search.
    """
    
    def __init__(self, 
                 bootstrap_servers: str = "localhost:9092",
                 cyborgdb_url: str = "http://localhost:8000",
                 cyborgdb_key: str = "default-key"):
        """
        Initialize fraud detection consumer.
        
        Args:
            bootstrap_servers: Kafka broker addresses
            cyborgdb_url: CyborgDB API endpoint
            cyborgdb_key: CyborgDB API key
        """
        self.bootstrap_servers = bootstrap_servers
        self.consumer: Optional[KafkaConsumer] = None
        
        # Initialize fraud detection components
        self.cyborg_client = CyborgDBClient(
            base_url=cyborgdb_url,
            api_key=cyborgdb_key
        )
        self.fraud_detector = FraudDetector(self.cyborg_client)
        self.metrics = MetricsCollector()
        
        # Performance tracking
        self.total_processed = 0
        self.total_fraud_detected = 0
        self.total_high_risk = 0
        self.processing_times = deque(maxlen=1000)
        self.velocity_tracker: Dict[str, List[float]] = {}  # user_id -> [timestamps]
        
    async def initialize(self):
        """Initialize fraud detection system and load patterns."""
        logger.info("🔧 Initializing fraud detection system...")
        
        # Load fraud patterns into CyborgDB
        fraud_patterns = FraudPatterns()
        patterns = fraud_patterns.get_all_patterns()
        
        logger.info(f"📊 Loading {len(patterns)} fraud patterns into encrypted index...")
        await self.fraud_detector.initialize_patterns(patterns)
        
        logger.info("✅ Fraud detection system ready")
    
    def connect(self):
        """Connect to Kafka broker and subscribe to topics."""
        try:
            config = CONSUMER_CONFIG.copy()
            config["bootstrap_servers"] = self.bootstrap_servers
            config["value_deserializer"] = lambda v: json.loads(v.decode('utf-8')) if v else None
            
            self.consumer = KafkaConsumer(
                TOPICS["transactions"],
                **config
            )
            
            logger.info(f"✅ Connected to Kafka and subscribed to '{TOPICS['transactions']}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to Kafka: {e}")
            return False
    
    def check_velocity(self, user_id: str, timestamp: float) -> Dict:
        """
        Check transaction velocity for user.
        
        Args:
            user_id: User identifier
            timestamp: Transaction timestamp
            
        Returns:
            Dict with velocity metrics
        """
        if user_id not in self.velocity_tracker:
            self.velocity_tracker[user_id] = []
        
        # Add current transaction
        self.velocity_tracker[user_id].append(timestamp)
        
        # Clean up old transactions (> 60 seconds)
        cutoff = timestamp - 60
        self.velocity_tracker[user_id] = [
            t for t in self.velocity_tracker[user_id] if t > cutoff
        ]
        
        count = len(self.velocity_tracker[user_id])
        suspicious = count >= ALERT_THRESHOLDS["suspicious_velocity"]
        
        return {
            "transactions_per_minute": count,
            "is_suspicious": suspicious
        }
    
    async def process_transaction(self, transaction: Dict) -> Dict:
        """
        Process single transaction with fraud detection.
        
        Args:
            transaction: Transaction data
            
        Returns:
            Dict with fraud score and alert information
        """
        start_time = time.time()
        
        try:
            # Run fraud detection
            result = await self.fraud_detector.detect_fraud(transaction)
            
            # Check velocity
            timestamp = time.time()
            velocity = self.check_velocity(transaction["user_id"], timestamp)
            
            # Determine risk level
            fraud_score = result["fraud_score"]
            is_high_risk = fraud_score >= ALERT_THRESHOLDS["high_risk"]
            is_medium_risk = fraud_score >= ALERT_THRESHOLDS["medium_risk"]
            high_amount = transaction["amount"] >= ALERT_THRESHOLDS["high_amount"]
            
            # Build response
            response = {
                "transaction_id": transaction["transaction_id"],
                "fraud_score": fraud_score,
                "risk_level": "HIGH" if is_high_risk else ("MEDIUM" if is_medium_risk else "LOW"),
                "matched_patterns": result["matched_patterns"],
                "velocity": velocity,
                "high_amount_flag": high_amount,
                "processing_time_ms": (time.time() - start_time) * 1000,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Update metrics
            self.total_processed += 1
            if is_high_risk or is_medium_risk:
                self.total_fraud_detected += 1
            if is_high_risk:
                self.total_high_risk += 1
            
            processing_time = (time.time() - start_time) * 1000
            self.processing_times.append(processing_time)
            
            # Log alerts
            if is_high_risk:
                logger.warning(f"🚨 HIGH RISK: {transaction['transaction_id']} - Score: {fraud_score:.3f} - Amount: ${transaction['amount']:.2f}")
            elif velocity["is_suspicious"]:
                logger.warning(f"⚡ VELOCITY ALERT: User {transaction['user_id']} - {velocity['transactions_per_minute']} tx/min")
            
            # Record metrics
            self.metrics.record_detection(fraud_score, processing_time)
            
            return response
            
        except Exception as e:
            logger.error(f"❌ Error processing transaction {transaction.get('transaction_id', 'unknown')}: {e}")
            return {
                "transaction_id": transaction.get("transaction_id", "unknown"),
                "error": str(e),
                "processing_time_ms": (time.time() - start_time) * 1000
            }
    
    async def consume_stream(self, batch_mode: bool = True):
        """
        Consume and process transaction stream.
        
        Args:
            batch_mode: If True, process in small batches for efficiency
        """
        if not self.consumer:
            if not self.connect():
                return
        
        logger.info("🚀 Starting real-time fraud detection stream")
        logger.info(f"   Batch mode: {batch_mode}")
        logger.info(f"   Alert thresholds: High={ALERT_THRESHOLDS['high_risk']}, Medium={ALERT_THRESHOLDS['medium_risk']}")
        
        batch = []
        last_stats_time = time.time()
        
        try:
            for message in self.consumer:
                transaction = message.value
                
                if batch_mode:
                    batch.append(transaction)
                    
                    # Process batch when size reached or timeout
                    if len(batch) >= PROCESSING_CONFIG["max_batch_size"]:
                        await self.process_batch(batch)
                        batch = []
                        self.consumer.commit()
                else:
                    # Process immediately
                    result = await self.process_transaction(transaction)
                    self.consumer.commit()
                
                # Print stats every 30 seconds
                if time.time() - last_stats_time >= 30:
                    self.print_stats()
                    last_stats_time = time.time()
                    
        except KeyboardInterrupt:
            logger.info("⏸️ Consumer interrupted by user")
        except Exception as e:
            logger.error(f"❌ Consumer error: {e}")
        finally:
            # Process remaining batch
            if batch:
                await self.process_batch(batch)
            
            self.close()
    
    async def process_batch(self, transactions: List[Dict]):
        """Process a batch of transactions efficiently."""
        tasks = [self.process_transaction(tx) for tx in transactions]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Log batch summary
        high_risk = sum(1 for r in results if isinstance(r, dict) and r.get("risk_level") == "HIGH")
        if high_risk > 0:
            logger.warning(f"📊 Batch processed: {len(transactions)} transactions, {high_risk} HIGH RISK")
    
    def print_stats(self):
        """Print processing statistics."""
        if not self.processing_times:
            return
        
        avg_latency = sum(self.processing_times) / len(self.processing_times)
        p95_latency = sorted(self.processing_times)[int(len(self.processing_times) * 0.95)]
        p99_latency = sorted(self.processing_times)[int(len(self.processing_times) * 0.99)]
        
        fraud_rate = (self.total_fraud_detected / self.total_processed * 100) if self.total_processed > 0 else 0
        
        logger.info("=" * 70)
        logger.info("📊 REAL-TIME STATISTICS")
        logger.info(f"   Total processed: {self.total_processed}")
        logger.info(f"   Fraud detected: {self.total_fraud_detected} ({fraud_rate:.1f}%)")
        logger.info(f"   High risk: {self.total_high_risk}")
        logger.info(f"   Avg latency: {avg_latency:.2f}ms")
        logger.info(f"   P95 latency: {p95_latency:.2f}ms")
        logger.info(f"   P99 latency: {p99_latency:.2f}ms")
        logger.info("=" * 70)
    
    def close(self):
        """Close consumer and display final stats."""
        if self.consumer:
            self.consumer.close()
        
        logger.info("=" * 70)
        logger.info("📊 FINAL STATISTICS")
        logger.info(f"   Total processed: {self.total_processed}")
        logger.info(f"   Fraud detected: {self.total_fraud_detected}")
        logger.info(f"   High risk alerts: {self.total_high_risk}")
        
        if self.processing_times:
            avg_latency = sum(self.processing_times) / len(self.processing_times)
            logger.info(f"   Average latency: {avg_latency:.2f}ms")
        
        logger.info("=" * 70)


async def main():
    """Main entry point for standalone consumer."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    consumer = FraudDetectionConsumer(
        bootstrap_servers="localhost:9092",
        cyborgdb_url="http://localhost:8000",
        cyborgdb_key="default-key"
    )
    
    # Initialize fraud detection
    await consumer.initialize()
    
    # Start consuming
    await consumer.consume_stream(batch_mode=True)


if __name__ == "__main__":
    asyncio.run(main())
