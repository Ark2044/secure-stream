"""
CyborgDB client wrapper for encrypted vector operations
"""
import logging
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from tenacity import retry, stop_after_attempt, wait_exponential
import time

try:
    from cyborgdb import Client
    CYBORGDB_AVAILABLE = True
except ImportError:
    CYBORGDB_AVAILABLE = False
    logging.warning("CyborgDB SDK not available. Using mock implementation.")

from ..config import settings

logger = logging.getLogger(__name__)


class CyborgDBClient:
    """
    Wrapper for CyborgDB encrypted vector database operations
    
    Provides:
    - Index management
    - Encrypted vector upsert (batch operations)
    - Encrypted similarity search
    - Connection pooling and retry logic
    - Performance monitoring
    """
    
    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None, index_key: Optional[str] = None):
        """
        Initialize CyborgDB client
        
        Args:
            base_url: CyborgDB service URL (defaults to settings)
            api_key: CyborgDB API key (defaults to settings)
            index_key: Encryption key for the index (defaults to settings)
        """
        self.base_url = base_url or settings.cyborgdb_url
        self.api_key = api_key or settings.cyborgdb_api_key
        self.index_name = "fraud_patterns"
        self.dimension = settings.embedding_dimension
        self.index_key = index_key or settings.cyborgdb_index_key  # Use provided or from settings
        
        if not CYBORGDB_AVAILABLE:
            logger.warning("Running in mock mode - CyborgDB SDK not installed")
            self.client = None
            self.index = None
        else:
            self._initialize_client()
    
    def _initialize_client(self):
        """Initialize CyborgDB client and create/load index"""
        try:
            logger.info(f"Connecting to CyborgDB at {self.base_url}")
            self.client = Client(base_url=self.base_url, api_key=self.api_key)
            
            # Try to create index directly - this will initialize the database schema
            try:
                logger.info(f"Creating index: {self.index_name}")
                
                # Use provided index key or generate one
                if not self.index_key:
                    logger.warning("No index key provided, generating new key (this may cause issues on restart)")
                    self.index_key = self.client.generate_key(save=False)
                elif isinstance(self.index_key, str):
                    # Convert hex string to bytes
                    self.index_key = bytes.fromhex(self.index_key)
                    logger.info("Converted hex string index key to bytes")
                
                # Create index with the correct parameters
                self.index = self.client.create_index(
                    index_name=self.index_name,
                    index_key=self.index_key,
                    metric="cosine"
                )
                logger.info(f"Index '{self.index_name}' created successfully")
            except Exception as e:
                # If creation fails, try to load existing index
                error_msg = str(e)
                if "already exists" in error_msg.lower() or "duplicate" in error_msg.lower():
                    logger.info(f"Index already exists, attempting to load: {self.index_name}")
                    try:
                        self.index = self.client.load_index(self.index_name, self.index_key)
                        logger.info(f"Successfully loaded existing index: {self.index_name}")
                    except Exception as load_error:
                        # If loading fails due to key mismatch, delete and recreate
                        if "decrypt" in str(load_error).lower() or "key" in str(load_error).lower():
                            logger.warning(f"Key mismatch detected, deleting and recreating index: {self.index_name}")
                            try:
                                self.client.delete_index(self.index_name)
                                logger.info(f"Deleted old index: {self.index_name}")
                            except:
                                pass  # Index might not exist or delete might fail
                            
                            # Create fresh index with the persistent key
                            self.index = self.client.create_index(
                                index_name=self.index_name,
                                index_key=self.index_key,
                                metric="cosine"
                            )
                            logger.info(f"Recreated index '{self.index_name}' with persistent key")
                        else:
                            raise
                else:
                    raise
            
            logger.info("CyborgDB client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize CyborgDB client: {e}")
            raise
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def upsert_vectors(
        self,
        vectors: np.ndarray,
        ids: List[str],
        metadata: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Insert or update encrypted vectors in CyborgDB
        
        Args:
            vectors: Numpy array of shape (n, dimension)
            ids: List of unique identifiers for each vector
            metadata: Optional metadata for each vector
        
        Returns:
            Operation result with timing information
        """
        if not CYBORGDB_AVAILABLE or self.index is None:
            return self._mock_upsert(vectors, ids, metadata)
        
        start_time = time.time()
        
        try:
            # Convert numpy array to list of vectors
            vector_list = vectors.tolist() if isinstance(vectors, np.ndarray) else vectors
            
            # Prepare upsert data
            upsert_data = []
            for i, (vec, vec_id) in enumerate(zip(vector_list, ids)):
                item = {
                    "id": vec_id,
                    "vector": vec,
                }
                if metadata and i < len(metadata):
                    item["metadata"] = metadata[i]
                upsert_data.append(item)
            
            # Perform batch upsert
            result = self.index.upsert(upsert_data)
            
            elapsed = time.time() - start_time
            logger.info(f"Upserted {len(ids)} vectors in {elapsed:.3f}s")
            
            return {
                "success": True,
                "count": len(ids),
                "elapsed_seconds": elapsed,
                "result": result
            }
            
        except Exception as e:
            logger.error(f"Failed to upsert vectors: {e}")
            raise
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def search_similar(
        self,
        query_vector: np.ndarray,
        top_k: int = 10,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors in encrypted space
        
        Args:
            query_vector: Query embedding vector
            top_k: Number of nearest neighbors to return
            filter_metadata: Optional metadata filters
        
        Returns:
            List of similar items with scores and metadata
        """
        if not CYBORGDB_AVAILABLE or self.index is None:
            return self._mock_search(query_vector, top_k)
        
        start_time = time.time()
        
        try:
            # Convert to list if numpy array
            query_list = query_vector.tolist() if isinstance(query_vector, np.ndarray) else query_vector
            
            # Perform encrypted similarity search
            results = self.index.query(
                query_vectors=query_list,
                top_k=top_k
            )
            
            elapsed = time.time() - start_time
            logger.debug(f"Search completed in {elapsed*1000:.2f}ms (target: <1ms)")
            
            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "id": result.get("id"),
                    "score": result.get("score", 0.0),
                    "metadata": result.get("metadata", {})
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Failed to search similar vectors: {e}")
            raise
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get statistics about the current index"""
        if not CYBORGDB_AVAILABLE or self.index is None:
            return {"mock": True, "count": 0}
        
        try:
            stats = self.index.describe()
            return stats
        except Exception as e:
            logger.error(f"Failed to get index stats: {e}")
            return {"error": str(e)}
    
    def _mock_upsert(self, vectors, ids, metadata) -> Dict[str, Any]:
        """Mock upsert for testing without CyborgDB"""
        logger.warning("Using mock upsert - CyborgDB not available")
        return {
            "success": True,
            "count": len(ids),
            "elapsed_seconds": 0.001,
            "mock": True
        }
    
    def _mock_search(self, query_vector, top_k) -> List[Dict[str, Any]]:
        """Mock search for testing without CyborgDB"""
        logger.warning("Using mock search - CyborgDB not available")
        # Return dummy results
        return [
            {
                "id": f"mock_pattern_{i}",
                "score": 0.9 - (i * 0.05),
                "metadata": {"pattern_type": "mock", "severity": "high"}
            }
            for i in range(min(top_k, 5))
        ]
    
    def close(self):
        """Close the CyborgDB client connection"""
        if self.client:
            logger.info("Closing CyborgDB client")
            # CyborgDB client cleanup if needed
            self.client = None
            self.index = None
