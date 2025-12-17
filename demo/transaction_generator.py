"""
Realistic transaction generator for testing and demo
"""
import random
import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta
import time

from src.ml.fraud_patterns import FraudPatterns

logger = logging.getLogger(__name__)


class TransactionGenerator:
    """
    Generate realistic transaction data for testing
    
    Features:
    - Normal transaction patterns (Pareto distribution)
    - Fraud injection (10+ fraud scenarios)
    - Configurable throughput (1K-100K TPS)
    - Realistic merchant/user data
    """
    
    def __init__(self, fraud_rate: float = 0.05):
        """
        Initialize transaction generator
        
        Args:
            fraud_rate: Percentage of transactions that should be fraudulent (0-1)
        """
        self.fraud_rate = fraud_rate
        self.transaction_counter = 0
        
        # Merchant data
        self.merchants = [
            ("Amazon", "online_retail"),
            ("Walmart", "retail"),
            ("Starbucks", "food_beverage"),
            ("Shell", "gas_station"),
            ("Apple Store", "electronics"),
            ("Target", "retail"),
            ("McDonald's", "food_beverage"),
            ("Best Buy", "electronics"),
            ("Whole Foods", "grocery"),
            ("Netflix", "subscription"),
            ("Uber", "transportation"),
            ("Airbnb", "travel"),
            ("Delta Airlines", "travel"),
            ("Hilton", "hotel"),
            ("CVS Pharmacy", "pharmacy")
        ]
        
        self.locations = ["domestic", "domestic", "domestic", "foreign", "unusual"]
    
    def generate_normal_transaction(self) -> Dict[str, Any]:
        """
        Generate a normal (non-fraudulent) transaction
        
        Returns:
            Transaction dictionary
        """
        self.transaction_counter += 1
        
        # Select merchant
        merchant_name, merchant_category = random.choice(self.merchants)
        
        # Generate amount (Pareto distribution - most transactions are small)
        amount = min(random.paretovariate(1.5) * 20, 5000)
        amount = round(amount, 2)
        
        # Generate user ID
        user_id = f"user_{random.randint(1000, 9999)}"
        
        # Location (mostly domestic)
        location = random.choices(
            self.locations,
            weights=[70, 20, 5, 3, 2]  # Heavily weighted toward domestic
        )[0]
        
        # Velocity (normal users have low velocity)
        velocity_1h = random.choices([0, 1, 2, 3], weights=[50, 30, 15, 5])[0]
        velocity_24h = random.choices([1, 2, 3, 5, 10], weights=[30, 30, 20, 15, 5])[0]
        
        return {
            "transaction_id": f"txn_{self.transaction_counter:08d}",
            "user_id": user_id,
            "amount": amount,
            "merchant_name": merchant_name,
            "merchant_category": merchant_category,
            "timestamp": datetime.utcnow().isoformat(),
            "location": location,
            "velocity_1h": velocity_1h,
            "velocity_24h": velocity_24h,
            "new_device": random.random() < 0.05,  # 5% from new devices
            "is_fraud": False
        }
    
    def generate_fraud_transaction(self) -> Dict[str, Any]:
        """
        Generate a fraudulent transaction based on known patterns
        
        Returns:
            Fraudulent transaction dictionary
        """
        return FraudPatterns.generate_fraud_transaction()
    
    def generate_transaction(self) -> Dict[str, Any]:
        """
        Generate a single transaction (normal or fraud based on fraud_rate)
        
        Returns:
            Transaction dictionary
        """
        if random.random() < self.fraud_rate:
            return self.generate_fraud_transaction()
        else:
            return self.generate_normal_transaction()
    
    def generate_batch(self, count: int) -> List[Dict[str, Any]]:
        """
        Generate a batch of transactions
        
        Args:
            count: Number of transactions to generate
        
        Returns:
            List of transaction dictionaries
        """
        return [self.generate_transaction() for _ in range(count)]
    
    def generate_stream(
        self,
        target_tps: int,
        duration_seconds: int,
        callback=None
    ) -> List[Dict[str, Any]]:
        """
        Generate a continuous stream of transactions at target TPS
        
        Args:
            target_tps: Target transactions per second
            duration_seconds: How long to generate for
            callback: Optional callback function to call for each transaction
        
        Returns:
            List of all generated transactions
        """
        logger.info(f"Generating transaction stream at {target_tps} TPS for {duration_seconds}s")
        
        transactions = []
        start_time = time.time()
        batch_size = max(1, target_tps // 10)  # Generate in batches
        
        while time.time() - start_time < duration_seconds:
            batch_start = time.time()
            
            # Generate batch
            batch = self.generate_batch(batch_size)
            transactions.extend(batch)
            
            # Call callback if provided
            if callback:
                for txn in batch:
                    callback(txn)
            
            # Sleep to maintain target TPS
            batch_duration = time.time() - batch_start
            target_duration = batch_size / target_tps
            sleep_time = max(0, target_duration - batch_duration)
            
            if sleep_time > 0:
                time.sleep(sleep_time)
        
        actual_duration = time.time() - start_time
        actual_tps = len(transactions) / actual_duration
        
        logger.info(
            f"Generated {len(transactions)} transactions in {actual_duration:.2f}s "
            f"({actual_tps:.0f} TPS)"
        )
        
        return transactions
