"""
High-level vector operations for fraud detection
"""
import logging
from typing import List, Dict, Any, Optional
import numpy as np

from .cyborg_client import CyborgDBClient
from ..config import settings

logger = logging.getLogger(__name__)


class VectorOperations:
    """
    High-level vector operations for fraud pattern management
    
    Provides:
    - Batch embedding storage with metadata
    - K-NN search in encrypted space
    - Pattern management and updates
    """
    
    def __init__(self, cyborg_client: Optional[CyborgDBClient] = None):
        """
        Initialize vector operations
        
        Args:
            cyborg_client: Optional CyborgDB client (creates new if not provided)
        """
        self.client = cyborg_client or CyborgDBClient()
    
    def store_fraud_patterns(
        self,
        embeddings: np.ndarray,
        pattern_ids: List[str],
        pattern_metadata: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Store fraud pattern embeddings in encrypted vector database
        
        Args:
            embeddings: Pattern embeddings (n x dimension)
            pattern_ids: Unique identifiers for each pattern
            pattern_metadata: Metadata for each pattern (type, severity, etc.)
        
        Returns:
            Storage operation result
        """
        logger.info(f"Storing {len(pattern_ids)} fraud patterns")
        
        # Validate inputs
        if len(embeddings) != len(pattern_ids):
            raise ValueError("Number of embeddings must match number of IDs")
        
        if len(pattern_metadata) != len(pattern_ids):
            raise ValueError("Number of metadata entries must match number of IDs")
        
        # Batch upsert to CyborgDB
        result = self.client.upsert_vectors(
            vectors=embeddings,
            ids=pattern_ids,
            metadata=pattern_metadata
        )
        
        return result
    
    def find_similar_patterns(
        self,
        transaction_embedding: np.ndarray,
        top_k: Optional[int] = None,
        pattern_type_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Find similar fraud patterns for a transaction
        
        Args:
            transaction_embedding: Transaction embedding vector
            top_k: Number of similar patterns to return
            pattern_type_filter: Optional filter by pattern type
        
        Returns:
            List of similar patterns with similarity scores
        """
        top_k = top_k or settings.similarity_top_k
        
        # Prepare metadata filter if specified
        filter_metadata = None
        if pattern_type_filter:
            filter_metadata = {"pattern_type": pattern_type_filter}
        
        # Search in encrypted space
        results = self.client.search_similar(
            query_vector=transaction_embedding,
            top_k=top_k,
            filter_metadata=filter_metadata
        )
        
        logger.debug(f"Found {len(results)} similar patterns")
        
        return results
    
    def batch_search(
        self,
        transaction_embeddings: np.ndarray,
        top_k: Optional[int] = None
    ) -> List[List[Dict[str, Any]]]:
        """
        Batch search for multiple transactions
        
        Args:
            transaction_embeddings: Multiple transaction embeddings (n x dimension)
            top_k: Number of similar patterns per transaction
        
        Returns:
            List of result lists, one per transaction
        """
        results = []
        
        for embedding in transaction_embeddings:
            similar_patterns = self.find_similar_patterns(
                transaction_embedding=embedding,
                top_k=top_k
            )
            results.append(similar_patterns)
        
        return results
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector database"""
        return self.client.get_index_stats()
