"""
Fraud pattern library with known fraud signatures
"""
import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta
import random

logger = logging.getLogger(__name__)


class FraudPatterns:
    """
    Library of known fraud patterns for detection
    
    Pattern types:
    - Account takeover
    - Card testing
    - Velocity abuse
    - Geographic anomalies
    - Refund abuse
    """
    
    @staticmethod
    def get_all_patterns() -> List[Dict[str, Any]]:
        """Get all known fraud patterns"""
        return [
            # Account Takeover Patterns
            {
                "pattern_id": "ato_001",
                "pattern_type": "account_takeover",
                "severity": "critical",
                "description": "Rapid succession of small transactions followed by large withdrawal",
                "amount": 50.0,
                "merchant_category": "online_retail",
                "velocity_1h": 5,
                "location": "unusual"
            },
            {
                "pattern_id": "ato_002",
                "pattern_type": "account_takeover",
                "severity": "high",
                "description": "Login from new device + immediate high-value transaction",
                "amount": 500.0,
                "merchant_category": "electronics",
                "new_device": True,
                "location": "foreign"
            },
            
            # Card Testing Patterns
            {
                "pattern_id": "card_test_001",
                "pattern_type": "card_testing",
                "severity": "medium",
                "description": "Multiple small transactions to verify card validity",
                "amount": 1.0,
                "merchant_category": "online_retail",
                "velocity_10m": 10,
                "declined_rate": 0.7
            },
            {
                "pattern_id": "card_test_002",
                "pattern_type": "card_testing",
                "severity": "medium",
                "description": "Sequential small amounts at same merchant",
                "amount": 0.50,
                "merchant_name": "test_merchant",
                "velocity_5m": 5,
                "sequential": True
            },
            
            # Velocity Abuse
            {
                "pattern_id": "velocity_001",
                "pattern_type": "velocity_abuse",
                "severity": "high",
                "description": "Unusually high transaction frequency",
                "velocity_1h": 20,
                "velocity_24h": 50,
                "amount_total_1h": 5000.0
            },
            {
                "pattern_id": "velocity_002",
                "pattern_type": "velocity_abuse",
                "severity": "high",
                "description": "Multiple high-value transactions in short time",
                "velocity_30m": 5,
                "amount": 1000.0,
                "merchant_category": "cash_advance"
            },
            
            # Geographic Anomalies
            {
                "pattern_id": "geo_001",
                "pattern_type": "geographic_anomaly",
                "severity": "critical",
                "description": "Impossible travel - transactions in distant locations",
                "location_distance_km": 5000,
                "time_between_txn_minutes": 30,
                "location": "foreign"
            },
            {
                "pattern_id": "geo_002",
                "pattern_type": "geographic_anomaly",
                "severity": "high",
                "description": "First foreign transaction with high value",
                "location": "foreign",
                "first_foreign": True,
                "amount": 800.0
            },
            
            # Refund Abuse
            {
                "pattern_id": "refund_001",
                "pattern_type": "refund_abuse",
                "severity": "medium",
                "description": "High refund rate pattern",
                "refund_rate_30d": 0.8,
                "merchant_category": "online_retail",
                "amount": 200.0
            },
            {
                "pattern_id": "refund_002",
                "pattern_type": "refund_abuse",
                "severity": "medium",
                "description": "Purchase-refund cycling",
                "refund_cycle_count": 5,
                "merchant_name": "same_merchant",
                "amount": 150.0
            },
            
            # Synthetic Identity
            {
                "pattern_id": "synthetic_001",
                "pattern_type": "synthetic_identity",
                "severity": "critical",
                "description": "New account with immediate high-value activity",
                "account_age_days": 1,
                "amount": 1500.0,
                "merchant_category": "luxury_goods"
            },
            {
                "pattern_id": "synthetic_002",
                "pattern_type": "synthetic_identity",
                "severity": "high",
                "description": "Unusual spending pattern for account age",
                "account_age_days": 7,
                "amount": 2000.0,
                "velocity_24h": 10
            },
            
            # Money Laundering Indicators
            {
                "pattern_id": "aml_001",
                "pattern_type": "money_laundering",
                "severity": "critical",
                "description": "Structured transactions just below reporting threshold",
                "amount": 9500.0,
                "merchant_category": "cash_advance",
                "structured": True
            },
            {
                "pattern_id": "aml_002",
                "pattern_type": "money_laundering",
                "severity": "high",
                "description": "Rapid movement of funds across accounts",
                "amount": 5000.0,
                "transfer_chain_length": 3,
                "time_span_hours": 2
            }
        ]
    
    @staticmethod
    def generate_fraud_transaction(pattern_type: str = None) -> Dict[str, Any]:
        """
        Generate a synthetic fraudulent transaction based on a pattern
        
        Args:
            pattern_type: Type of fraud pattern to generate (random if None)
        
        Returns:
            Fraudulent transaction dictionary
        """
        patterns = FraudPatterns.get_all_patterns()
        
        if pattern_type:
            matching = [p for p in patterns if p["pattern_type"] == pattern_type]
            if matching:
                pattern = random.choice(matching)
            else:
                pattern = random.choice(patterns)
        else:
            pattern = random.choice(patterns)
        
        # Generate transaction based on pattern
        transaction = {
            "transaction_id": f"fraud_{pattern['pattern_id']}_{random.randint(1000, 9999)}",
            "user_id": f"user_{random.randint(1000, 9999)}",
            "amount": pattern.get("amount", 100.0) * random.uniform(0.8, 1.2),
            "merchant_name": pattern.get("merchant_name", f"merchant_{random.randint(100, 999)}"),
            "merchant_category": pattern.get("merchant_category", "general"),
            "timestamp": datetime.utcnow().isoformat(),
            "location": pattern.get("location", "domestic"),
            "is_fraud": True,
            "fraud_pattern": pattern["pattern_type"],
            "fraud_severity": pattern["severity"],
            "pattern_id": pattern["pattern_id"]
        }
        
        return transaction
