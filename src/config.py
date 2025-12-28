"""
Configuration management for SecureStream
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # CyborgDB Configuration
    cyborgdb_url: str = Field(default="http://localhost:8000", env="CYBORGDB_URL")
    cyborgdb_api_key: str = Field(..., env="CYBORGDB_API_KEY")
    cyborgdb_index_key: Optional[str] = Field(default=None, env="CYBORGDB_INDEX_KEY")
    
    # Database Configuration
    postgres_connection_string: str = Field(
        default="postgresql://cyborguser:cyborgpass123@localhost:5432/cyborgdb",
        env="POSTGRES_CONNECTION_STRING"
    )
    
    # Kafka Configuration
    kafka_bootstrap_servers: str = Field(default="localhost:9092", env="KAFKA_BOOTSTRAP_SERVERS")
    kafka_topic_transactions: str = Field(default="transactions", env="KAFKA_TOPIC_TRANSACTIONS")
    kafka_topic_alerts: str = Field(default="fraud_alerts", env="KAFKA_TOPIC_ALERTS")
    kafka_consumer_group: str = Field(default="fraud-detection-group", env="KAFKA_CONSUMER_GROUP")
    kafka_consumer_threads: int = Field(default=4, env="KAFKA_CONSUMER_THREADS")
    
    # ML Model Configuration
    embedding_model: str = Field(default="all-MiniLM-L6-v2", env="EMBEDDING_MODEL")
    embedding_dimension: int = Field(default=384, env="EMBEDDING_DIMENSION")
    model_cache_dir: str = Field(default="./models", env="MODEL_CACHE_DIR")
    
    # Fraud Detection Configuration
    fraud_threshold: float = Field(default=0.35, env="FRAUD_THRESHOLD")
    similarity_top_k: int = Field(default=10, env="SIMILARITY_TOP_K")
    risk_score_weights_similarity: float = Field(default=0.6, env="RISK_SCORE_WEIGHTS_SIMILARITY")
    risk_score_weights_behavioral: float = Field(default=0.4, env="RISK_SCORE_WEIGHTS_BEHAVIORAL")
    
    # Performance Configuration
    batch_size: int = Field(default=100, env="BATCH_SIZE")
    max_workers: int = Field(default=4, env="MAX_WORKERS")
    
    # Monitoring Configuration
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    metrics_port: int = Field(default=8081, env="METRICS_PORT")
    
    # Application Configuration
    environment: str = Field(default="development", env="ENVIRONMENT")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
