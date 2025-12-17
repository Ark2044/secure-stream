"""
Embedding service for transaction feature extraction using MiniLM
"""
import logging
from typing import List, Dict, Any, Optional
import numpy as np
from functools import lru_cache

try:
    from sentence_transformers import SentenceTransformer
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    logging.warning("sentence-transformers not available. Using mock embeddings.")

from ..config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Transaction embedding generation using MiniLM
    
    Features:
    - MiniLM model loading (all-MiniLM-L6-v2)
    - Transaction text synthesis from structured data
    - Batch embedding generation
    - Caching for performance
    """
    
    def __init__(self, model_name: Optional[str] = None, cache_dir: Optional[str] = None):
        """
        Initialize embedding service
        
        Args:
            model_name: Sentence transformer model name
            cache_dir: Directory to cache downloaded models
        """
        self.model_name = model_name or settings.embedding_model
        self.cache_dir = cache_dir or settings.model_cache_dir
        self.dimension = settings.embedding_dimension
        
        if TRANSFORMERS_AVAILABLE:
            self._load_model()
        else:
            logger.warning("Running in mock mode - sentence-transformers not installed")
            self.model = None
    
    def _load_model(self):
        """Load the sentence transformer model"""
        try:
            logger.info(f"Loading embedding model: {self.model_name}")
            self.model = SentenceTransformer(
                self.model_name,
                cache_folder=self.cache_dir
            )
            logger.info(f"Model loaded successfully. Dimension: {self.model.get_sentence_embedding_dimension()}")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise
    
    def transaction_to_text(self, transaction: Dict[str, Any]) -> str:
        """
        Convert structured transaction data to text for embedding
        
        Args:
            transaction: Transaction dictionary with fields like amount, merchant, etc.
        
        Returns:
            Text representation of transaction
        """
        # Extract key fields
        amount = transaction.get("amount", 0)
        merchant = transaction.get("merchant_name", "unknown")
        category = transaction.get("merchant_category", "unknown")
        timestamp = transaction.get("timestamp", "")
        user_id = transaction.get("user_id", "unknown")
        location = transaction.get("location", "unknown")
        
        # Create descriptive text
        text = (
            f"Transaction of ${amount:.2f} at {merchant} "
            f"in category {category} "
            f"by user {user_id} "
            f"at location {location} "
            f"on {timestamp}"
        )
        
        return text
    
    def generate_embedding(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text
        
        Args:
            text: Input text
        
        Returns:
            Embedding vector
        """
        if not TRANSFORMERS_AVAILABLE or self.model is None:
            return self._mock_embedding()
        
        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise
    
    def generate_transaction_embedding(self, transaction: Dict[str, Any]) -> np.ndarray:
        """
        Generate embedding for a transaction
        
        Args:
            transaction: Transaction dictionary
        
        Returns:
            Transaction embedding vector
        """
        text = self.transaction_to_text(transaction)
        return self.generate_embedding(text)
    
    def generate_batch_embeddings(
        self,
        transactions: List[Dict[str, Any]],
        show_progress: bool = False
    ) -> np.ndarray:
        """
        Generate embeddings for multiple transactions (optimized for throughput)
        
        Args:
            transactions: List of transaction dictionaries
            show_progress: Whether to show progress bar
        
        Returns:
            Numpy array of embeddings (n x dimension)
        """
        if not TRANSFORMERS_AVAILABLE or self.model is None:
            return self._mock_batch_embeddings(len(transactions))
        
        try:
            # Convert all transactions to text
            texts = [self.transaction_to_text(txn) for txn in transactions]
            
            # Batch encode for efficiency
            embeddings = self.model.encode(
                texts,
                convert_to_numpy=True,
                show_progress_bar=show_progress,
                batch_size=settings.batch_size
            )
            
            logger.info(f"Generated {len(embeddings)} embeddings")
            return embeddings
            
        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            raise
    
    def _mock_embedding(self) -> np.ndarray:
        """Generate mock embedding for testing"""
        return np.random.randn(self.dimension).astype(np.float32)
    
    def _mock_batch_embeddings(self, count: int) -> np.ndarray:
        """Generate mock batch embeddings for testing"""
        return np.random.randn(count, self.dimension).astype(np.float32)


# Global embedding service instance
@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Get or create global embedding service instance"""
    return EmbeddingService()
