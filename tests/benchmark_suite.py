"""
Comprehensive benchmarking suite for SecureStream
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import logging
import time
import numpy as np
from typing import List, Dict, Any
import argparse

from demo.transaction_generator import TransactionGenerator
from src.detection.fraud_detector import FraudDetector
from src.database.vector_operations import VectorOperations
from src.ml.fraud_patterns import FraudPatterns
from src.ml.embedding_service import get_embedding_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BenchmarkSuite:
    """
    Comprehensive benchmarking for SecureStream
    
    Tests:
    - CyborgDB query latency (validate sub-millisecond claim)
    - End-to-end fraud detection latency
    - Throughput stress testing (10K, 50K, 100K TPS)
    - Accuracy metrics (precision, recall, F1)
    """
    
    def __init__(self):
        """Initialize benchmark suite"""
        self.fraud_detector = None
        self.vector_ops = None
        self.embedding_service = None
        self.results = {}
    
    def setup(self):
        """Setup benchmark environment"""
        logger.info("Setting up benchmark environment...")
        
        # Initialize components
        self.vector_ops = VectorOperations()
        self.fraud_detector = FraudDetector(vector_ops=self.vector_ops)
        self.embedding_service = get_embedding_service()
        
        # Load fraud patterns
        patterns = FraudPatterns.get_all_patterns()
        pattern_texts = [
            f"{p['pattern_type']} {p['description']} severity {p['severity']}"
            for p in patterns
        ]
        pattern_dicts = [{"text": text} for text in pattern_texts]
        embeddings = self.embedding_service.generate_batch_embeddings(pattern_dicts)
        
        pattern_ids = [p["pattern_id"] for p in patterns]
        pattern_metadata = [
            {
                "pattern_type": p["pattern_type"],
                "severity": p["severity"],
                "description": p["description"]
            }
            for p in patterns
        ]
        
        self.vector_ops.store_fraud_patterns(
            embeddings=embeddings,
            pattern_ids=pattern_ids,
            pattern_metadata=pattern_metadata
        )
        
        logger.info("Setup complete")
    
    def benchmark_cyborgdb_query_latency(self, num_queries: int = 1000):
        """
        Benchmark CyborgDB encrypted query latency
        
        Target: Sub-millisecond queries
        """
        logger.info(f"Benchmarking CyborgDB query latency ({num_queries} queries)...")
        
        # Generate random query vectors
        query_vectors = np.random.randn(num_queries, self.embedding_service.dimension).astype(np.float32)
        
        latencies = []
        for query_vec in query_vectors:
            start = time.time()
            self.vector_ops.find_similar_patterns(query_vec, top_k=10)
            latency = time.time() - start
            latencies.append(latency * 1000)  # Convert to ms
        
        # Calculate statistics
        latencies = np.array(latencies)
        results = {
            "mean_ms": float(np.mean(latencies)),
            "median_ms": float(np.median(latencies)),
            "p95_ms": float(np.percentile(latencies, 95)),
            "p99_ms": float(np.percentile(latencies, 99)),
            "min_ms": float(np.min(latencies)),
            "max_ms": float(np.max(latencies)),
            "sub_millisecond_rate": float(np.sum(latencies < 1.0) / len(latencies) * 100)
        }
        
        self.results["cyborgdb_query_latency"] = results
        
        logger.info(f"CyborgDB Query Latency Results:")
        logger.info(f"  Mean: {results['mean_ms']:.3f}ms")
        logger.info(f"  Median: {results['median_ms']:.3f}ms")
        logger.info(f"  P95: {results['p95_ms']:.3f}ms")
        logger.info(f"  P99: {results['p99_ms']:.3f}ms")
        logger.info(f"  Sub-millisecond rate: {results['sub_millisecond_rate']:.1f}%")
        
        return results
    
    def benchmark_end_to_end_latency(self, num_transactions: int = 1000):
        """
        Benchmark end-to-end fraud detection latency
        
        Target: p99 < 100ms
        """
        logger.info(f"Benchmarking end-to-end latency ({num_transactions} transactions)...")
        
        # Generate transactions
        generator = TransactionGenerator(fraud_rate=0.1)
        transactions = generator.generate_batch(num_transactions)
        
        latencies = []
        for txn in transactions:
            start = time.time()
            self.fraud_detector.score_transaction(txn)
            latency = time.time() - start
            latencies.append(latency * 1000)  # Convert to ms
        
        # Calculate statistics
        latencies = np.array(latencies)
        results = {
            "mean_ms": float(np.mean(latencies)),
            "median_ms": float(np.median(latencies)),
            "p95_ms": float(np.percentile(latencies, 95)),
            "p99_ms": float(np.percentile(latencies, 99)),
            "min_ms": float(np.min(latencies)),
            "max_ms": float(np.max(latencies))
        }
        
        self.results["end_to_end_latency"] = results
        
        logger.info(f"End-to-End Latency Results:")
        logger.info(f"  Mean: {results['mean_ms']:.3f}ms")
        logger.info(f"  P95: {results['p95_ms']:.3f}ms")
        logger.info(f"  P99: {results['p99_ms']:.3f}ms")
        
        return results
    
    def benchmark_throughput(self, target_tps: int, duration_seconds: int = 60):
        """
        Benchmark throughput at target TPS
        
        Args:
            target_tps: Target transactions per second
            duration_seconds: How long to run the test
        """
        logger.info(f"Benchmarking throughput at {target_tps} TPS for {duration_seconds}s...")
        
        generator = TransactionGenerator(fraud_rate=0.1)
        
        processed = 0
        start_time = time.time()
        latencies = []
        
        while time.time() - start_time < duration_seconds:
            batch_start = time.time()
            
            # Generate batch
            batch_size = max(1, target_tps // 10)
            transactions = generator.generate_batch(batch_size)
            
            # Score batch
            batch_score_start = time.time()
            self.fraud_detector.score_batch(transactions)
            batch_latency = time.time() - batch_score_start
            
            processed += len(transactions)
            latencies.append(batch_latency)
            
            # Sleep to maintain target TPS
            batch_duration = time.time() - batch_start
            target_duration = batch_size / target_tps
            sleep_time = max(0, target_duration - batch_duration)
            
            if sleep_time > 0:
                time.sleep(sleep_time)
        
        actual_duration = time.time() - start_time
        actual_tps = processed / actual_duration
        
        results = {
            "target_tps": target_tps,
            "actual_tps": float(actual_tps),
            "total_processed": processed,
            "duration_seconds": float(actual_duration),
            "average_batch_latency_ms": float(np.mean(latencies) * 1000)
        }
        
        self.results[f"throughput_{target_tps}tps"] = results
        
        logger.info(f"Throughput Results:")
        logger.info(f"  Target TPS: {target_tps}")
        logger.info(f"  Actual TPS: {actual_tps:.0f}")
        logger.info(f"  Total Processed: {processed}")
        logger.info(f"  Duration: {actual_duration:.2f}s")
        
        return results
    
    def benchmark_accuracy(self, num_transactions: int = 1000):
        """
        Benchmark fraud detection accuracy
        
        Metrics: Precision, Recall, F1
        """
        logger.info(f"Benchmarking accuracy ({num_transactions} transactions)...")
        
        # Generate transactions with known labels
        generator = TransactionGenerator(fraud_rate=0.2)
        transactions = generator.generate_batch(num_transactions)
        
        # Score transactions
        results = self.fraud_detector.score_batch(transactions)
        
        # Calculate metrics
        true_positives = 0
        false_positives = 0
        true_negatives = 0
        false_negatives = 0
        
        for txn, result in zip(transactions, results):
            actual_fraud = txn.get("is_fraud", False)
            predicted_fraud = result["is_fraud"]
            
            if actual_fraud and predicted_fraud:
                true_positives += 1
            elif not actual_fraud and predicted_fraud:
                false_positives += 1
            elif not actual_fraud and not predicted_fraud:
                true_negatives += 1
            elif actual_fraud and not predicted_fraud:
                false_negatives += 1
        
        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        accuracy = (true_positives + true_negatives) / num_transactions
        
        accuracy_results = {
            "precision": float(precision),
            "recall": float(recall),
            "f1_score": float(f1),
            "accuracy": float(accuracy),
            "true_positives": true_positives,
            "false_positives": false_positives,
            "true_negatives": true_negatives,
            "false_negatives": false_negatives
        }
        
        self.results["accuracy"] = accuracy_results
        
        logger.info(f"Accuracy Results:")
        logger.info(f"  Precision: {precision:.3f}")
        logger.info(f"  Recall: {recall:.3f}")
        logger.info(f"  F1 Score: {f1:.3f}")
        logger.info(f"  Accuracy: {accuracy:.3f}")
        
        return accuracy_results
    
    def run_all_benchmarks(self):
        """Run all benchmarks"""
        logger.info("=" * 60)
        logger.info("SecureStream Comprehensive Benchmark Suite")
        logger.info("=" * 60)
        
        self.setup()
        
        # Run benchmarks
        self.benchmark_cyborgdb_query_latency(num_queries=1000)
        print()
        
        self.benchmark_end_to_end_latency(num_transactions=1000)
        print()
        
        self.benchmark_throughput(target_tps=1000, duration_seconds=30)
        print()
        
        self.benchmark_accuracy(num_transactions=1000)
        print()
        
        logger.info("=" * 60)
        logger.info("All benchmarks completed!")
        logger.info("=" * 60)
        
        return self.results


def main():
    """Main benchmark function"""
    parser = argparse.ArgumentParser(description="SecureStream Benchmark Suite")
    parser.add_argument("--tps", type=int, default=1000, help="Target TPS for throughput test")
    parser.add_argument("--duration", type=int, default=30, help="Duration for throughput test (seconds)")
    
    args = parser.parse_args()
    
    suite = BenchmarkSuite()
    results = suite.run_all_benchmarks()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
