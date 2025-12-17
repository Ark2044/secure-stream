"""
Production deployment script for real-time fraud detection.
Orchestrates Kafka producer and consumer for continuous monitoring.
"""
import asyncio
import logging
import signal
import sys
from datetime import datetime

from src.streaming.transaction_producer import TransactionStreamProducer
from src.streaming.fraud_consumer import FraudDetectionConsumer
from src.config import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/production_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class ProductionDeployment:
    """Manages production deployment of streaming fraud detection"""
    
    def __init__(self):
        self.producer = None
        self.consumer = None
        self.running = False
        
    async def start(self, 
                   transactions_per_second: int = 100,
                   fraud_rate: float = 0.10):
        """
        Start production fraud detection system.
        
        Args:
            transactions_per_second: Target TPS for production load
            fraud_rate: Expected fraud rate in production (default 10%)
        """
        logger.info("=" * 80)
        logger.info("🚀 STARTING PRODUCTION FRAUD DETECTION SYSTEM")
        logger.info("=" * 80)
        logger.info(f"   Target TPS: {transactions_per_second}")
        logger.info(f"   Expected fraud rate: {fraud_rate * 100:.1f}%")
        logger.info(f"   Kafka brokers: {settings.kafka_bootstrap_servers}")
        logger.info(f"   CyborgDB endpoint: {settings.cyborgdb_url}")
        logger.info("=" * 80)
        
        # Initialize producer
        self.producer = TransactionStreamProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            fraud_rate=fraud_rate
        )
        
        if not self.producer.connect():
            logger.error("❌ Failed to connect producer to Kafka")
            return
        
        # Initialize consumer
        self.consumer = FraudDetectionConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            cyborgdb_url=settings.cyborgdb_url,
            cyborgdb_key=settings.cyborgdb_api_key
        )
        
        await self.consumer.initialize()
        
        if not self.consumer.connect():
            logger.error("❌ Failed to connect consumer to Kafka")
            return
        
        self.running = True
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        try:
            # Run producer and consumer concurrently
            await asyncio.gather(
                self._run_producer(transactions_per_second),
                self._run_consumer(),
                self._monitor_performance()
            )
        except Exception as e:
            logger.error(f"❌ Production error: {e}")
        finally:
            await self.stop()
    
    async def _run_producer(self, tps: int):
        """Run transaction producer continuously"""
        logger.info(f"📤 Producer started: {tps} TPS")
        
        while self.running:
            try:
                await self.producer.stream_transactions(
                    transactions_per_second=tps,
                    duration_seconds=60,  # 1 minute batches
                    burst_mode=True  # Simulate realistic burst patterns
                )
            except Exception as e:
                logger.error(f"Producer error: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _run_consumer(self):
        """Run fraud detection consumer continuously"""
        logger.info("📥 Consumer started: Real-time fraud detection active")
        
        while self.running:
            try:
                await self.consumer.consume_stream(batch_mode=True)
            except Exception as e:
                logger.error(f"Consumer error: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _monitor_performance(self):
        """Monitor and log system performance"""
        logger.info("📊 Performance monitor started")
        
        while self.running:
            await asyncio.sleep(60)  # Log stats every minute
            
            try:
                # Producer stats
                producer_success_rate = 0
                if self.producer:
                    total = self.producer.total_sent + self.producer.total_errors
                    if total > 0:
                        producer_success_rate = (self.producer.total_sent / total) * 100
                
                # Consumer stats
                consumer_fraud_rate = 0
                avg_latency = 0
                if self.consumer:
                    if self.consumer.total_processed > 0:
                        consumer_fraud_rate = (self.consumer.total_fraud_detected / self.consumer.total_processed) * 100
                    
                    if self.consumer.processing_times:
                        avg_latency = sum(self.consumer.processing_times) / len(self.consumer.processing_times)
                
                logger.info("=" * 80)
                logger.info("📊 PRODUCTION METRICS (Last Minute)")
                logger.info(f"   Producer: {self.producer.total_sent if self.producer else 0} sent, {producer_success_rate:.2f}% success")
                logger.info(f"   Consumer: {self.consumer.total_processed if self.consumer else 0} processed, {consumer_fraud_rate:.2f}% fraud detected")
                logger.info(f"   Latency: {avg_latency:.2f}ms avg")
                logger.info(f"   High risk alerts: {self.consumer.total_high_risk if self.consumer else 0}")
                logger.info("=" * 80)
                
            except Exception as e:
                logger.error(f"Monitor error: {e}")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"⏸️ Received signal {signum}, initiating graceful shutdown...")
        self.running = False
    
    async def stop(self):
        """Stop all components gracefully"""
        logger.info("🛑 Stopping production system...")
        
        self.running = False
        
        if self.producer:
            self.producer.close()
        
        if self.consumer:
            self.consumer.close()
        
        logger.info("✅ Production system stopped")


async def main():
    """Main entry point for production deployment"""
    
    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description="SecureStream Production Deployment")
    parser.add_argument("--tps", type=int, default=100, help="Transactions per second (default: 100)")
    parser.add_argument("--fraud-rate", type=float, default=0.10, help="Expected fraud rate 0.0-1.0 (default: 0.10)")
    args = parser.parse_args()
    
    # Validate arguments
    if args.tps <= 0:
        logger.error("TPS must be positive")
        sys.exit(1)
    
    if not 0.0 <= args.fraud_rate <= 1.0:
        logger.error("Fraud rate must be between 0.0 and 1.0")
        sys.exit(1)
    
    # Start production system
    deployment = ProductionDeployment()
    await deployment.start(
        transactions_per_second=args.tps,
        fraud_rate=args.fraud_rate
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("⏸️ Interrupted by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)
