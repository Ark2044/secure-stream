# SecureStream Production Deployment Guide

## Overview

SecureStream is a production-ready, real-time fraud detection system that uses:
- **CyborgDB** for encrypted vector storage (AES-256-GCM)
- **Kafka** for high-throughput transaction streaming
- **PostgreSQL** for persistent encrypted data storage
- **FastAPI** for REST API endpoints
- **Prometheus + Grafana** for real-time monitoring

---

## 🚀 Quick Start (3 Commands)

```powershell
# 1. Configure environment
cp .env.example .env
# Edit .env - add your CYBORGDB_API_KEY

# 2. Start production system (100 TPS, 10% fraud)
.\start_production.ps1 -TPS 100 -FraudRate 0.10

# Done! System is streaming in real-time
```

**Access Points:**
- API Docs: http://localhost:8080/docs
- Grafana: http://localhost:3000 (admin/admin)
- Metrics: http://localhost:8080/api/v1/stream/stats
- Prometheus: http://localhost:9090

---

## Architecture

```
Transaction Sources → Kafka Producer → Kafka Broker (transactions topic)
                                              ↓
                                       Fraud Consumer
                                              ↓
                                    CyborgDB (encrypted search)
                                              ↓
                                       Fraud Alerts → Kafka (fraud_alerts topic)
                                              ↓
                                    Prometheus Metrics → Grafana Dashboards
```

## Quick Start (Production)

### 1. Configure Environment

```powershell
# Copy production example
cp .env.production.example .env

# Edit .env with your production credentials
notepad .env
```

### 2. Start Infrastructure

```powershell
# Start all services
docker-compose up -d

# Wait for health checks
Start-Sleep -Seconds 30

# Verify all services are running
docker-compose ps
```

### 3. Launch Production Streaming

```powershell
# Option A: Use deployment script (recommended)
.\start_production.ps1 -TPS 100 -FraudRate 0.10

# Option B: Manual startup
docker-compose exec securestream-api python production_deploy.py --tps 100 --fraud-rate 0.10
```

## Production Configuration

### Performance Tuning

Edit `.env` for your workload:

```bash
# High-throughput configuration (1000+ TPS)
BATCH_SIZE=200
MAX_WORKERS=16
KAFKA_CONSUMER_THREADS=16

# Low-latency configuration
BATCH_SIZE=50
MAX_WORKERS=4
KAFKA_CONSUMER_THREADS=4
```

### Kafka Configuration

For production Kafka cluster:

```yaml
# docker-compose.yml - Update Kafka service
environment:
  KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 3  # High availability
  KAFKA_MIN_INSYNC_REPLICAS: 2
  KAFKA_NUM_PARTITIONS: 12  # Match consumer threads
```

### CyborgDB Scaling

```bash
# Increase connection pool
CYBORGDB_MAX_CONNECTIONS=100

# Enable connection pooling
CYBORGDB_POOL_SIZE=20
```

## Monitoring

### Grafana Dashboards

Access at: `http://localhost:3000` (admin/admin)

Real-time metrics:
- **Transaction throughput** (TPS)
- **Fraud detection rate** (%)
- **Processing latency** (P50, P95, P99)
- **Alert generation** (high/medium/low risk)
- **Kafka lag** (consumer offset)

### Prometheus Queries

```promql
# Fraud detection rate
rate(fraud_detected_total[5m]) / rate(transactions_processed_total[5m])

# P99 latency
histogram_quantile(0.99, rate(processing_time_bucket[5m]))

# Kafka consumer lag
kafka_consumer_lag_total{topic="transactions"}
```

### Health Checks

```powershell
# API health
curl http://localhost:8080/api/v1/health

# Streaming stats
curl http://localhost:8080/api/v1/stream/stats

# System metrics
curl http://localhost:8080/api/v1/metrics
```

## Production Operations

### Scaling Consumers

```powershell
# Scale fraud detection consumers
docker-compose up -d --scale fraud-consumer=4

# Kafka will automatically rebalance partitions
```

### Log Management

```powershell
# View real-time logs
docker logs -f securestream-consumer

# Export logs for analysis
docker logs securestream-consumer > fraud_detection.log

# Rotate logs (in production use log rotation)
docker-compose restart securestream-api
```

### Database Maintenance

```powershell
# Check PostgreSQL vector count
docker exec securestream-postgres psql -U cyborguser -d cyborgdb -c "SELECT COUNT(*) FROM items;"

# Backup encrypted data
docker exec securestream-postgres pg_dump -U cyborguser cyborgdb > backup.sql

# Monitor disk usage
docker exec securestream-postgres df -h
```

### Kafka Management

```powershell
# List topics
docker exec securestream-kafka kafka-topics --list --bootstrap-server localhost:9092

# Check topic lag
docker exec securestream-kafka kafka-consumer-groups --describe --group fraud-detection-group --bootstrap-server localhost:9092

# Reset consumer offset (careful!)
docker exec securestream-kafka kafka-consumer-groups --reset-offsets --to-earliest --group fraud-detection-group --topic transactions --execute --bootstrap-server localhost:9092
```

## API Usage

### Stream Control

```bash
# Start transaction stream (100 TPS, 10% fraud)
POST http://localhost:8080/api/v1/stream/start
{
  "transactions_per_second": 100,
  "duration_seconds": 3600,
  "fraud_rate": 0.10
}

# Start fraud detection consumer
POST http://localhost:8080/api/v1/stream/consume/start

# Get streaming statistics
GET http://localhost:8080/api/v1/stream/stats
```

### Transaction Scoring

```bash
# Score single transaction
POST http://localhost:8080/api/v1/transactions/score
{
  "transaction_id": "tx_12345",
  "user_id": "user_789",
  "amount": 5000.00,
  "merchant": "Online Store",
  "location": "New York",
  "device": "mobile"
}

# Batch scoring (high throughput)
POST http://localhost:8080/api/v1/transactions/batch
{
  "transactions": [...]
}
```

## Performance Benchmarks

### Expected Performance (Default Configuration)

| Metric | Value |
|--------|-------|
| Throughput | 100-500 TPS per consumer |
| Latency (P50) | 15-25ms |
| Latency (P95) | 40-60ms |
| Latency (P99) | 80-120ms |
| Fraud Detection Accuracy | >95% |

### High-Performance Configuration

```bash
# Environment variables for 1000+ TPS
BATCH_SIZE=200
MAX_WORKERS=16
KAFKA_CONSUMER_THREADS=16
KAFKA_NUM_PARTITIONS=16

# Expected: 1000-2000 TPS with 30ms P95 latency
```

## Troubleshooting

### Kafka Connection Issues

```powershell
# Check Kafka health
docker exec securestream-kafka kafka-broker-api-versions --bootstrap-server localhost:9092

# Test connectivity
docker exec securestream-api python -c "from kafka import KafkaProducer; p = KafkaProducer(bootstrap_servers='kafka:9092'); print('Connected')"
```

### CyborgDB Issues

```powershell
# Check CyborgDB logs
docker logs securestream-cyborgdb

# Test connection
curl http://localhost:8000/health

# Verify encryption key
docker exec securestream-postgres psql -U cyborguser -d cyborgdb -c "SELECT index_name FROM config;"
```

### Consumer Lag

```bash
# If consumer is falling behind:

1. Scale consumers:
   docker-compose up -d --scale fraud-consumer=4

2. Increase batch size:
   BATCH_SIZE=200

3. Add Kafka partitions:
   docker exec securestream-kafka kafka-topics --alter --topic transactions --partitions 16 --bootstrap-server localhost:9092
```

## Security

### Production Checklist

- [ ] Change default passwords in `.env`
- [ ] Use strong `CYBORGDB_API_KEY`
- [ ] Enable TLS for Kafka (see Confluent docs)
- [ ] Enable authentication for PostgreSQL
- [ ] Restrict Grafana access
- [ ] Enable firewall rules
- [ ] Regular security updates
- [ ] Monitor access logs

### Encrypted Data

All transaction embeddings are encrypted with AES-256-GCM before storage:
- Keys never leave CyborgDB
- Queries executed on encrypted data
- Zero-knowledge architecture

## Disaster Recovery

### Backup Strategy

```powershell
# Backup PostgreSQL (encrypted vectors)
docker exec securestream-postgres pg_dump -U cyborguser cyborgdb | gzip > backup_$(date +%Y%m%d).sql.gz

# Backup Kafka topics (if needed)
docker exec securestream-kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic transactions --from-beginning --max-messages 1000000 > kafka_backup.json
```

### Recovery

```powershell
# Restore PostgreSQL
gunzip -c backup_20241208.sql.gz | docker exec -i securestream-postgres psql -U cyborguser cyborgdb

# Restart services
docker-compose restart cyborgdb fraud-consumer
```

## Support

- CyborgDB Documentation: https://docs.cyborg.co
- Kafka Documentation: https://kafka.apache.org/documentation/
- Issues: Create GitHub issue with logs

## License

See LICENSE file for details.
