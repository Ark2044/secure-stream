"""
Core fraud detection logic using encrypted similarity search
"""
import logging
from typing import List, Dict, Any, Optional
import numpy as np

from ..database.vector_operations import VectorOperations
from ..ml.embedding_service import get_embedding_service
from ..config import settings

logger = logging.getLogger(__name__)


class FraudDetector:
    """
    Core fraud detection engine
    
    Features:
    - Encrypted similarity search against known patterns
    - Multi-signal risk scoring
    - Dynamic threshold calculation
    - Alert generation and prioritization
    """
    
    def __init__(self, vector_ops: Optional[VectorOperations] = None):
        """
        Initialize fraud detector
        
        Args:
            vector_ops: Optional vector operations instance
        """
        self.vector_ops = vector_ops or VectorOperations()
        self.embedding_service = get_embedding_service()
        self.fraud_threshold = settings.fraud_threshold
    
    def score_transaction(self, transaction: Dict[str, Any]) -> Dict[str, Any]:
        """
        Score a single transaction for fraud risk
        
        Args:
            transaction: Transaction dictionary
        
        Returns:
            Fraud risk assessment with score and explanation
        """
        # Generate transaction embedding
        embedding = self.embedding_service.generate_transaction_embedding(transaction)
        
        # Find similar fraud patterns in encrypted space
        similar_patterns = self.vector_ops.find_similar_patterns(
            transaction_embedding=embedding,
            top_k=settings.similarity_top_k
        )
        
        # Calculate risk score
        risk_assessment = self._calculate_risk_score(
            transaction=transaction,
            similar_patterns=similar_patterns
        )
        
        # Generate alert if needed
        if risk_assessment["risk_score"] >= self.fraud_threshold:
            risk_assessment["alert"] = self._generate_alert(
                transaction=transaction,
                risk_assessment=risk_assessment
            )
        
        return risk_assessment
    
    def score_batch(self, transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Score multiple transactions in batch
        
        Args:
            transactions: List of transaction dictionaries
        
        Returns:
            List of risk assessments
        """
        # Generate embeddings in batch for efficiency
        embeddings = self.embedding_service.generate_batch_embeddings(transactions)
        
        # Batch search for similar patterns
        batch_results = self.vector_ops.batch_search(
            transaction_embeddings=embeddings,
            top_k=settings.similarity_top_k
        )
        
        # Calculate risk scores
        assessments = []
        for txn, similar_patterns in zip(transactions, batch_results):
            assessment = self._calculate_risk_score(
                transaction=txn,
                similar_patterns=similar_patterns
            )
            
            if assessment["risk_score"] >= self.fraud_threshold:
                assessment["alert"] = self._generate_alert(txn, assessment)
            
            assessments.append(assessment)
        
        return assessments
    
    def _calculate_risk_score(
        self,
        transaction: Dict[str, Any],
        similar_patterns: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive risk score
        
        Combines:
        - Similarity to known fraud patterns (encrypted search results)
        - Behavioral features (amount, velocity, etc.)
        
        Args:
            transaction: Transaction data
            similar_patterns: Similar fraud patterns from CyborgDB
        
        Returns:
            Risk assessment dictionary
        """
        # Similarity-based score (from encrypted vector search)
        similarity_score = 0.0
        if similar_patterns:
            # Weight by similarity scores and severity
            weighted_scores = []
            for pattern in similar_patterns[:5]:  # Top 5 patterns
                score = pattern.get("score", 0.0)
                severity_weight = self._get_severity_weight(
                    pattern.get("metadata", {}).get("severity", "low")
                )
                weighted_scores.append(score * severity_weight)
            
            similarity_score = np.mean(weighted_scores) if weighted_scores else 0.0
        
        # Behavioral score (rule-based features)
        behavioral_score = self._calculate_behavioral_score(transaction)
        
        # Combine scores with weights
        final_score = (
            settings.risk_score_weights_similarity * similarity_score +
            settings.risk_score_weights_behavioral * behavioral_score
        )
        
        # Determine risk level
        risk_level = self._get_risk_level(final_score)
        
        return {
            "transaction_id": transaction.get("transaction_id"),
            "risk_score": float(final_score),
            "risk_level": risk_level,
            "similarity_score": float(similarity_score),
            "behavioral_score": float(behavioral_score),
            "similar_patterns": [
                {
                    "pattern_id": p.get("id"),
                    "similarity": p.get("score"),
                    "pattern_type": p.get("metadata", {}).get("pattern_type"),
                    "severity": p.get("metadata", {}).get("severity")
                }
                for p in similar_patterns[:3]  # Top 3 for explanation
            ],
            "is_fraud": final_score >= self.fraud_threshold
        }
    
    def _calculate_behavioral_score(self, transaction: Dict[str, Any]) -> float:
        """
        Calculate behavioral risk score based on transaction features
        
        Args:
            transaction: Transaction data
        
        Returns:
            Behavioral risk score (0-1)
        """
        score = 0.0
        
        # High amount transactions
        amount = transaction.get("amount", 0)
        if amount > 1000:
            score += 0.3
        elif amount > 500:
            score += 0.2
        
        # Unusual location
        location = transaction.get("location", "domestic")
        if location == "foreign":
            score += 0.2
        elif location == "unusual":
            score += 0.15
        
        # High velocity (if provided)
        velocity_1h = transaction.get("velocity_1h", 0)
        if velocity_1h > 10:
            score += 0.3
        elif velocity_1h > 5:
            score += 0.15
        
        # New device/account
        if transaction.get("new_device", False):
            score += 0.2
        
        # Normalize to 0-1
        return min(score, 1.0)
    
    def _get_severity_weight(self, severity: str) -> float:
        """Get weight multiplier based on pattern severity"""
        weights = {
            "critical": 1.5,
            "high": 1.2,
            "medium": 1.0,
            "low": 0.8
        }
        return weights.get(severity, 1.0)
    
    def _get_risk_level(self, score: float) -> str:
        """Determine risk level from score"""
        if score >= 0.9:
            return "critical"
        elif score >= 0.75:
            return "high"
        elif score >= 0.5:
            return "medium"
        else:
            return "low"
    
    def _generate_alert(
        self,
        transaction: Dict[str, Any],
        risk_assessment: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate fraud alert
        
        Args:
            transaction: Transaction data
            risk_assessment: Risk assessment results
        
        Returns:
            Alert dictionary
        """
        return {
            "alert_id": f"alert_{transaction.get('transaction_id')}",
            "transaction_id": transaction.get("transaction_id"),
            "user_id": transaction.get("user_id"),
            "risk_score": risk_assessment["risk_score"],
            "risk_level": risk_assessment["risk_level"],
            "amount": transaction.get("amount"),
            "merchant": transaction.get("merchant_name"),
            "reason": self._generate_alert_reason(risk_assessment),
            "recommended_action": self._get_recommended_action(risk_assessment["risk_level"]),
            "requires_review": risk_assessment["risk_level"] in ["critical", "high"]
        }
    
    def _generate_alert_reason(self, risk_assessment: Dict[str, Any]) -> str:
        """Generate human-readable alert reason"""
        reasons = []
        
        if risk_assessment["similarity_score"] > 0.8:
            patterns = risk_assessment.get("similar_patterns", [])
            if patterns:
                pattern_types = [p.get("pattern_type") for p in patterns if p.get("pattern_type")]
                if pattern_types:
                    reasons.append(f"Similar to known {pattern_types[0]} patterns")
        
        if risk_assessment["behavioral_score"] > 0.7:
            reasons.append("Unusual behavioral indicators")
        
        if not reasons:
            reasons.append("Elevated risk score")
        
        return "; ".join(reasons)
    
    def _get_recommended_action(self, risk_level: str) -> str:
        """Get recommended action based on risk level"""
        actions = {
            "critical": "Block transaction and notify user immediately",
            "high": "Hold for manual review",
            "medium": "Flag for monitoring",
            "low": "Allow with logging"
        }
        return actions.get(risk_level, "Review")
