"""
Kafka producer for streaming transaction data.
Simulates real-world transaction streams from multiple sources.
"""
import json
import time
import asyncio
from datetime import datetime
from typing import Optional, Dict
from kafka import KafkaProducer
from kafka.errors import KafkaError
import logging

from src.streaming.kafka_config import PRODUCER_CONFIG, TOPICS
from demo.transaction_generator import TransactionGenerator

logger = logging.getLogger(__name__)


class TransactionStreamProducer:
    """
    Produces transaction events to Kafka in real-time.
    Simulates multiple transaction sources with realistic patterns.
    """
    
    def __init__(self, bootstrap_servers: str = "localhost:9092", fraud_rate: float = 0.15):
        """
        Initialize the transaction producer.
        
        Args:
            bootstrap_servers: Kafka broker addresses
            fraud_rate: Percentage of fraudulent transactions (0.0-1.0)
        """
        self.bootstrap_servers = bootstrap_servers
        self.fraud_rate = fraud_rate
        self.producer: Optional[KafkaProducer] = None
        self.generator = TransactionGenerator(fraud_rate=fraud_rate)
        self.total_sent = 0
        self.total_errors = 0
        
    def connect(self):
        """Establish connection to Kafka broker."""
        try:
            config = PRODUCER_CONFIG.copy()
            config["bootstrap_servers"] = self.bootstrap_servers
            config["value_serializer"] = lambda v: json.dumps(v).encode('utf-8')
            
            self.producer = KafkaProducer(**config)
            logger.info(f"✅ Connected to Kafka broker at {self.bootstrap_servers}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to connect to Kafka: {e}")
            return False
    
    def send_transaction(self, transaction: Dict) -> bool:
        """
        Send a single transaction to Kafka.
        
        Args:
            transaction: Transaction data dictionary
            
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.producer:
            logger.error("Producer not connected")
            return False
        
        try:
            # Add metadata
            transaction["timestamp"] = datetime.utcnow().isoformat()
            transaction["producer_id"] = "stream-producer-1"
            
            # Send to Kafka
            future = self.producer.send(
                TOPICS["transactions"],
                value=transaction,
                key=transaction["transaction_id"].encode('utf-8')
            )
            
            # Wait for confirmation (with timeout)
            record_metadata = future.get(timeout=1)
            
            self.total_sent += 1
            
            if self.total_sent % 100 == 0:
                logger.info(f"📊 Sent {self.total_sent} transactions (Partition: {record_metadata.partition}, Offset: {record_metadata.offset})")
            
            return True
            
        except KafkaError as e:
            self.total_errors += 1
            logger.error(f"❌ Kafka error sending transaction: {e}")
            return False
        except Exception as e:
            self.total_errors += 1
            logger.error(f"❌ Error sending transaction: {e}")
            return False
    
    async def stream_transactions(self, 
                                  transactions_per_second: int = 10,
                                  duration_seconds: Optional[int] = None,
                                  burst_mode: bool = False):
        """
        Stream transactions continuously at specified rate.
        
        Args:
            transactions_per_second: Target TPS
            duration_seconds: Optional duration limit (None = infinite)
            burst_mode: If True, simulate burst patterns
        """
        if not self.producer:
            if not self.connect():
                return
        
        logger.info(f"🚀 Starting transaction stream: {transactions_per_second} TPS")
        logger.info(f"   Fraud rate: {self.fraud_rate*100:.1f}%")
        if duration_seconds:
            logger.info(f"   Duration: {duration_seconds}s")
        
        start_time = time.time()
        interval = 1.0 / transactions_per_second
        
        try:
            while True:
                # Check duration limit
                if duration_seconds and (time.time() - start_time) >= duration_seconds:
                    logger.info(f"✅ Completed {duration_seconds}s stream")
                    break
                
                # Generate and send transaction
                transaction = self.generator.generate_transaction()
                self.send_transaction(transaction)
                
                # Burst mode: occasionally send bursts
                if burst_mode and self.total_sent % 100 == 0:
                    logger.info("💥 Burst mode: sending 20 rapid transactions")
                    for _ in range(20):
                        burst_tx = self.generator.generate_transaction()
                        self.send_transaction(burst_tx)
                
                # Rate limiting
                await asyncio.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("⏸️ Stream interrupted by user")
        except Exception as e:
            logger.error(f"❌ Stream error: {e}")
        finally:
            self.close()
    
    def close(self):
        """Close producer connection and display stats."""
        if self.producer:
            self.producer.flush()
            self.producer.close()
            
            logger.info("=" * 60)
            logger.info("📊 Producer Statistics:")
            logger.info(f"   Total sent: {self.total_sent}")
            logger.info(f"   Total errors: {self.total_errors}")
            success_rate = (self.total_sent / (self.total_sent + self.total_errors)) * 100 if (self.total_sent + self.total_errors) > 0 else 0
            logger.info(f"   Success rate: {success_rate:.2f}%")
            logger.info("=" * 60)


async def main():
    """Main entry point for standalone producer."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    producer = TransactionStreamProducer(
        bootstrap_servers="localhost:9092",
        fraud_rate=0.15
    )
    
    # Stream at 10 TPS for 5 minutes with burst patterns
    await producer.stream_transactions(
        transactions_per_second=10,
        duration_seconds=300,
        burst_mode=True
    )


if __name__ == "__main__":
    asyncio.run(main())
