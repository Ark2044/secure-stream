"""
Pydantic models for API request/response validation
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class TransactionRequest(BaseModel):
    """Transaction data for fraud scoring"""
    transaction_id: str = Field(..., description="Unique transaction identifier")
    user_id: str = Field(..., description="User identifier")
    amount: float = Field(..., ge=0, description="Transaction amount")
    merchant_name: str = Field(..., description="Merchant name")
    merchant_category: str = Field(..., description="Merchant category")
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="Transaction timestamp")
    location: str = Field(default="domestic", description="Transaction location")
    
    # Optional behavioral features
    velocity_1h: Optional[int] = Field(default=0, description="Number of transactions in last hour")
    velocity_24h: Optional[int] = Field(default=0, description="Number of transactions in last 24 hours")
    new_device: Optional[bool] = Field(default=False, description="Transaction from new device")
    
    class Config:
        json_schema_extra = {
            "example": {
                "transaction_id": "txn_12345",
                "user_id": "user_789",
                "amount": 150.50,
                "merchant_name": "Amazon",
                "merchant_category": "online_retail",
                "timestamp": "2024-01-15T10:30:00Z",
                "location": "domestic",
                "velocity_1h": 2,
                "new_device": False
            }
        }


class TransactionBatchRequest(BaseModel):
    """Batch of transactions for scoring"""
    transactions: List[TransactionRequest] = Field(..., description="List of transactions to score")


class SimilarPattern(BaseModel):
    """Similar fraud pattern information"""
    pattern_id: Optional[str] = None
    similarity: Optional[float] = None
    pattern_type: Optional[str] = None
    severity: Optional[str] = None


class FraudScoreResponse(BaseModel):
    """Fraud risk assessment response"""
    transaction_id: Optional[str] = None
    risk_score: float = Field(..., ge=0, le=1, description="Overall fraud risk score (0-1)")
    risk_level: str = Field(..., description="Risk level: low, medium, high, critical")
    similarity_score: float = Field(..., description="Score from encrypted similarity search")
    behavioral_score: float = Field(..., description="Score from behavioral features")
    similar_patterns: List[SimilarPattern] = Field(default_factory=list, description="Top similar fraud patterns")
    is_fraud: bool = Field(..., description="Whether transaction is flagged as fraud")
    alert: Optional[Dict[str, Any]] = Field(default=None, description="Alert details if fraud detected")


class BatchScoreResponse(BaseModel):
    """Batch scoring response"""
    results: List[FraudScoreResponse] = Field(..., description="Individual fraud assessments")
    total_processed: int = Field(..., description="Total transactions processed")
    processing_time_seconds: float = Field(..., description="Total processing time")


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    cyborgdb_connected: bool = Field(..., description="CyborgDB connection status")
    fraud_patterns_loaded: int = Field(..., description="Number of fraud patterns loaded")


class MetricsResponse(BaseModel):
    """System metrics response"""
    total_requests: int = Field(default=0, description="Total requests processed")
    requests_per_second: float = Field(default=0.0, description="Current requests per second")
    average_latency_ms: float = Field(default=0.0, description="Average request latency")
    p95_latency_ms: float = Field(default=0.0, description="95th percentile latency")
    p99_latency_ms: float = Field(default=0.0, description="99th percentile latency")
    fraud_detection_rate: float = Field(default=0.0, description="Percentage of transactions flagged as fraud")
    error_rate: float = Field(default=0.0, description="Error rate")
