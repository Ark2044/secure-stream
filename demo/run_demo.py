"""
Interactive demo script for SecureStream
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import logging
import time
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from demo.transaction_generator import TransactionGenerator
from src.detection.fraud_detector import FraudDetector
from src.database.vector_operations import VectorOperations
from src.ml.fraud_patterns import FraudPatterns
from src.ml.embedding_service import get_embedding_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

console = Console()


def initialize_system():
    """Initialize SecureStream components"""
    console.print("\n[bold cyan]🔐 SecureStream: Privacy-Preserving Fraud Detection[/bold cyan]\n")
    console.print("Initializing system components...\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        # Initialize vector operations
        task1 = progress.add_task("Connecting to CyborgDB...", total=None)
        vector_ops = VectorOperations()
        progress.update(task1, completed=True)
        
        # Load fraud patterns
        task2 = progress.add_task("Loading fraud patterns...", total=None)
        patterns = FraudPatterns.get_all_patterns()
        embedding_service = get_embedding_service()
        
        # Generate embeddings for patterns
        pattern_texts = [
            f"{p['pattern_type']} {p['description']} severity {p['severity']}"
            for p in patterns
        ]
        pattern_dicts = [{"text": text} for text in pattern_texts]
        embeddings = embedding_service.generate_batch_embeddings(pattern_dicts)
        
        # Store in CyborgDB
        pattern_ids = [p["pattern_id"] for p in patterns]
        pattern_metadata = [
            {
                "pattern_type": p["pattern_type"],
                "severity": p["severity"],
                "description": p["description"]
            }
            for p in patterns
        ]
        
        result = vector_ops.store_fraud_patterns(
            embeddings=embeddings,
            pattern_ids=pattern_ids,
            pattern_metadata=pattern_metadata
        )
        progress.update(task2, completed=True)
        
        # Initialize fraud detector
        task3 = progress.add_task("Initializing fraud detector...", total=None)
        fraud_detector = FraudDetector(vector_ops=vector_ops)
        progress.update(task3, completed=True)
    
    console.print(f"\n✅ System initialized with {len(patterns)} fraud patterns\n")
    
    return fraud_detector, vector_ops


def run_demo(fraud_detector: FraudDetector, num_transactions: int = 50):
    """Run interactive fraud detection demo"""
    console.print(f"[bold]Generating and scoring {num_transactions} transactions...[/bold]\n")
    
    # Generate transactions
    generator = TransactionGenerator(fraud_rate=0.15)  # 15% fraud rate for demo
    transactions = generator.generate_batch(num_transactions)
    
    # Score transactions
    results = fraud_detector.score_batch(transactions)
    
    # Display results
    display_results(transactions, results)
    
    # Show statistics
    display_statistics(results)


def display_results(transactions, results):
    """Display fraud detection results in a table"""
    table = Table(title="Fraud Detection Results (Top 20)")
    
    table.add_column("Transaction ID", style="cyan")
    table.add_column("Amount", justify="right", style="green")
    table.add_column("Merchant", style="yellow")
    table.add_column("Risk Score", justify="right")
    table.add_column("Risk Level", justify="center")
    table.add_column("Is Fraud", justify="center")
    
    # Sort by risk score (highest first)
    sorted_results = sorted(
        zip(transactions, results),
        key=lambda x: x[1]["risk_score"],
        reverse=True
    )
    
    for txn, result in sorted_results[:20]:
        risk_score = result["risk_score"]
        risk_level = result["risk_level"]
        is_fraud = result["is_fraud"]
        
        # Color code risk level
        if risk_level == "critical":
            level_color = "[bold red]CRITICAL[/bold red]"
        elif risk_level == "high":
            level_color = "[red]HIGH[/red]"
        elif risk_level == "medium":
            level_color = "[yellow]MEDIUM[/yellow]"
        else:
            level_color = "[green]LOW[/green]"
        
        fraud_indicator = "🚨" if is_fraud else "✅"
        
        table.add_row(
            txn["transaction_id"],
            f"${txn['amount']:.2f}",
            txn["merchant_name"][:20],
            f"{risk_score:.3f}",
            level_color,
            fraud_indicator
        )
    
    console.print(table)


def display_statistics(results):
    """Display fraud detection statistics"""
    total = len(results)
    fraud_count = sum(1 for r in results if r["is_fraud"])
    
    # Count by risk level
    risk_levels = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for r in results:
        risk_levels[r["risk_level"]] += 1
    
    # Average scores
    avg_risk_score = sum(r["risk_score"] for r in results) / total
    avg_similarity = sum(r["similarity_score"] for r in results) / total
    avg_behavioral = sum(r["behavioral_score"] for r in results) / total
    
    stats_text = f"""
[bold]Detection Statistics:[/bold]

Total Transactions: {total}
Fraud Detected: {fraud_count} ({fraud_count/total*100:.1f}%)

Risk Level Distribution:
  🔴 Critical: {risk_levels['critical']}
  🟠 High: {risk_levels['high']}
  🟡 Medium: {risk_levels['medium']}
  🟢 Low: {risk_levels['low']}

Average Scores:
  Overall Risk: {avg_risk_score:.3f}
  Similarity Score: {avg_similarity:.3f}
  Behavioral Score: {avg_behavioral:.3f}
"""
    
    console.print(Panel(stats_text, title="📊 Statistics", border_style="blue"))


def main():
    """Main demo function"""
    try:
        # Initialize system
        fraud_detector, vector_ops = initialize_system()
        
        # Run demo
        run_demo(fraud_detector, num_transactions=50)
        
        console.print("\n[bold green]✨ Demo completed successfully![/bold green]\n")
        
    except Exception as e:
        console.print(f"\n[bold red]❌ Error: {e}[/bold red]\n")
        logger.exception("Demo failed")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
