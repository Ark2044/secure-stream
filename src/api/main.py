"""
FastAPI application for SecureStream fraud detection
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, List
import numpy as np

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from .models import (
    TransactionRequest,
    TransactionBatchRequest,
    FraudScoreResponse,
    BatchScoreResponse,
    HealthResponse,
    MetricsResponse
)
from ..detection.fraud_detector import FraudDetector
from ..database.vector_operations import VectorOperations
from ..database.cyborg_client import CyborgDBClient
from ..ml.fraud_patterns import FraudPatterns
from ..ml.embedding_service import get_embedding_service
from ..monitoring.metrics import metrics_collector
from ..streaming.transaction_producer import TransactionStreamProducer
from ..streaming.fraud_consumer import FraudDetectionConsumer
from ..config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global instances
fraud_detector: FraudDetector = None
vector_ops: VectorOperations = None
stream_producer: TransactionStreamProducer = None
stream_consumer: FraudDetectionConsumer = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global fraud_detector, vector_ops, stream_producer, stream_consumer
    
    logger.info("Starting SecureStream API...")
    
    # Initialize components
    try:
        # Initialize vector operations with CyborgDB client
        cyborg_client = CyborgDBClient(
            base_url=settings.cyborgdb_url,
            api_key=settings.cyborgdb_api_key
        )
        vector_ops = VectorOperations(cyborg_client=cyborg_client)
        
        # Initialize fraud detector
        fraud_detector = FraudDetector(vector_ops=vector_ops)
        
        # Load fraud patterns into CyborgDB
        await initialize_fraud_patterns(vector_ops, fraud_detector)
        
        # Initialize streaming components
        stream_producer = TransactionStreamProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            fraud_rate=0.15
        )
        stream_consumer = FraudDetectionConsumer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            cyborgdb_url=settings.cyborgdb_url,
            cyborgdb_key=settings.cyborgdb_api_key
        )
        
        logger.info("SecureStream API started successfully")
    except Exception as e:
        logger.error(f"Failed to initialize application: {e}")
        raise
    
    yield
    
    # Cleanup
    logger.info("Shutting down SecureStream API...")
    if stream_producer:
        stream_producer.close()
    if stream_consumer:
        stream_consumer.close()


app = FastAPI(
    title="SecureStream Fraud Detection API",
    description="Privacy-preserving fraud detection using CyborgDB encrypted vector search",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def initialize_fraud_patterns(vector_ops: VectorOperations, fraud_detector: FraudDetector):
    """Initialize fraud patterns in CyborgDB"""
    try:
        logger.info("Loading fraud patterns into CyborgDB...")
        
        # Get all fraud patterns
        fraud_patterns_obj = FraudPatterns()
        patterns = fraud_patterns_obj.get_all_patterns()
        
        # Generate embeddings for all patterns
        embedding_service = get_embedding_service()
        
        # Convert patterns to transaction format for embedding
        pattern_embeddings = []
        pattern_ids = []
        pattern_metadata = []
        
        for pattern in patterns:
            # Use pattern as transaction to generate embedding
            embedding = embedding_service.generate_transaction_embedding(pattern)
            pattern_embeddings.append(embedding)
            
            pattern_ids.append(pattern.get("pattern_id", pattern.get("id", f"pattern_{len(pattern_ids)}")))
            pattern_metadata.append({
                "pattern_type": pattern.get("pattern_type", "unknown"),
                "severity": pattern.get("severity", "medium"),
                "description": pattern.get("description", "")
            })
        
        # Store in CyborgDB
        embeddings_array = np.array(pattern_embeddings)
        result = vector_ops.store_fraud_patterns(
            embeddings=embeddings_array,
            pattern_ids=pattern_ids,
            pattern_metadata=pattern_metadata
        )
        
        logger.info(f"Successfully stored {len(patterns)} fraud patterns in CyborgDB")
        
    except Exception as e:
        logger.error(f"Failed to initialize fraud patterns: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # Don't fail startup - patterns can be loaded later


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        # Check CyborgDB connection
        stats = {"count": 0}  # Simplified for now
        
        return HealthResponse(
            status="healthy",
            version="1.0.0",
            cyborgdb_connected=fraud_detector is not None,
            fraud_patterns_loaded=stats.get("count", 0) if stats else 0
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            version="1.0.0",
            cyborgdb_connected=False,
            fraud_patterns_loaded=0
        )


@app.post("/api/v1/transactions/score", response_model=FraudScoreResponse)
async def score_transaction(request: TransactionRequest):
    """
    Score a single transaction for fraud risk
    
    Returns fraud risk assessment with encrypted similarity search results
    """
    start_time = time.time()
    
    try:
        # Convert request to transaction dict
        transaction = request.model_dump()
        
        # Score transaction
        risk_assessment = fraud_detector.score_transaction(transaction)
        
        # Record metrics
        elapsed = time.time() - start_time
        metrics_collector.record_request(
            endpoint="score_transaction",
            duration=elapsed,
            status="success"
        )
        metrics_collector.record_fraud_score(risk_assessment["risk_score"])
        
        logger.info(
            f"Scored transaction {transaction.get('transaction_id')} "
            f"with risk score {risk_assessment['risk_score']:.3f} in {elapsed*1000:.2f}ms"
        )
        
        return FraudScoreResponse(
            transaction_id=risk_assessment["transaction_id"],
            risk_score=risk_assessment["risk_score"],
            similarity_score=risk_assessment.get("similarity_score", 0.0),
            behavioral_score=risk_assessment.get("behavioral_score", 0.0),
            similar_patterns=risk_assessment.get("similar_patterns", []),
            risk_level=risk_assessment.get("risk_level", "LOW"),
            is_fraud=risk_assessment.get("is_fraud", False),
            alert=risk_assessment.get("alert")
        )
        
    except Exception as e:
        logger.error(f"Failed to score transaction: {e}")
        metrics_collector.record_request(
            endpoint="score_transaction",
            duration=time.time() - start_time,
            status="error"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to score transaction: {str(e)}"
        )


@app.post("/api/v1/transactions/batch", response_model=BatchScoreResponse)
async def score_batch(request: TransactionBatchRequest):
    """
    Score multiple transactions in batch
    
    More efficient than individual scoring for high throughput
    """
    start_time = time.time()
    
    try:
        # Convert requests to transaction dicts
        transactions = [txn.model_dump() for txn in request.transactions]
        
        # Score batch
        assessments = fraud_detector.score_batch(transactions)
        
        # Record metrics
        elapsed = time.time() - start_time
        metrics_collector.record_request(
            endpoint="score_batch",
            duration=elapsed,
            status="success"
        )
        
        for assessment in assessments:
            metrics_collector.record_fraud_score(assessment["risk_score"])
        
        logger.info(
            f"Scored {len(transactions)} transactions in {elapsed*1000:.2f}ms "
            f"({len(transactions)/elapsed:.0f} TPS)"
        )
        
        return BatchScoreResponse(
            results=[FraudScoreResponse(**a) for a in assessments],
            total_processed=len(assessments),
            processing_time_seconds=elapsed
        )
        
    except Exception as e:
        logger.error(f"Failed to score batch: {e}")
        metrics_collector.record_request(
            endpoint="score_batch",
            duration=time.time() - start_time,
            status="error"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to score batch: {str(e)}"
        )


@app.get("/api/v1/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Get system performance metrics"""
    try:
        metrics = metrics_collector.get_metrics()
        return MetricsResponse(**metrics)
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get metrics: {str(e)}"
        )


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "SecureStream Fraud Detection API",
        "version": "1.0.0",
        "description": "Privacy-preserving fraud detection using CyborgDB encrypted vector search",
        "docs": "/docs",
        "health": "/api/v1/health"
    }


@app.post("/api/v1/stream/start")
async def start_stream(
    transactions_per_second: int = 10,
    duration_seconds: int = 300,
    fraud_rate: float = 0.15
):
    """
    Start streaming transactions to Kafka
    
    Args:
        transactions_per_second: Target TPS (default: 10)
        duration_seconds: Stream duration (default: 300s = 5 minutes)
        fraud_rate: Fraud injection rate 0.0-1.0 (default: 0.15)
    """
    try:
        if not stream_producer:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Streaming producer not initialized"
            )
        
        # Start streaming in background
        import asyncio
        asyncio.create_task(
            stream_producer.stream_transactions(
                transactions_per_second=transactions_per_second,
                duration_seconds=duration_seconds,
                burst_mode=True
            )
        )
        
        return {
            "status": "streaming_started",
            "transactions_per_second": transactions_per_second,
            "duration_seconds": duration_seconds,
            "fraud_rate": fraud_rate,
            "kafka_topic": "transactions"
        }
        
    except Exception as e:
        logger.error(f"Failed to start stream: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start stream: {str(e)}"
        )


@app.post("/api/v1/stream/consume/start")
async def start_consumer():
    """Start real-time fraud detection consumer"""
    try:
        if not stream_consumer:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Streaming consumer not initialized"
            )
        
        # Initialize consumer
        await stream_consumer.initialize()
        
        # Start consuming in background
        import asyncio
        asyncio.create_task(stream_consumer.consume_stream(batch_mode=True))
        
        return {
            "status": "consumer_started",
            "kafka_topic": "transactions",
            "batch_mode": True
        }
        
    except Exception as e:
        logger.error(f"Failed to start consumer: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start consumer: {str(e)}"
        )


@app.get("/api/v1/stream/stats")
async def get_stream_stats():
    """Get real-time streaming statistics"""
    try:
        producer_stats = {
            "total_sent": stream_producer.total_sent if stream_producer else 0,
            "total_errors": stream_producer.total_errors if stream_producer else 0
        }
        
        consumer_stats = {
            "total_processed": stream_consumer.total_processed if stream_consumer else 0,
            "total_fraud_detected": stream_consumer.total_fraud_detected if stream_consumer else 0,
            "total_high_risk": stream_consumer.total_high_risk if stream_consumer else 0,
            "avg_latency_ms": sum(stream_consumer.processing_times) / len(stream_consumer.processing_times) if stream_consumer and stream_consumer.processing_times else 0
        }
        
        return {
            "producer": producer_stats,
            "consumer": consumer_stats
        }
        
    except Exception as e:
        logger.error(f"Failed to get stream stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get stream stats: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
