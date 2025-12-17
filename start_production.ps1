#!/usr/bin/env pwsh
# Production deployment script for Windows
# Starts the complete streaming fraud detection system

param(
    [int]$TPS = 100,
    [double]$FraudRate = 0.10,
    [switch]$NoDemo,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  SecureStream Production Deployment   " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if .env exists, create from example if not
if (-not (Test-Path ".env")) {
    Write-Host "⚠️  No .env file found. Creating from .env.example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "✅ Created .env file. Please configure it before running in production!" -ForegroundColor Green
    Write-Host ""
    pause
}

# Create log directories
Write-Host "📁 Creating log directories..." -ForegroundColor Blue
New-Item -ItemType Directory -Force -Path "logs/api" | Out-Null
New-Item -ItemType Directory -Force -Path "logs/cyborgdb" | Out-Null
New-Item -ItemType Directory -Force -Path "logs/producer" | Out-Null
New-Item -ItemType Directory -Force -Path "logs/consumer" | Out-Null
Write-Host "✅ Log directories ready" -ForegroundColor Green
Write-Host ""

# Clean up old containers if requested
if ($Clean) {
    Write-Host "🧹 Cleaning up old containers..." -ForegroundColor Yellow
    docker-compose down -v
    Write-Host "✅ Cleanup complete" -ForegroundColor Green
    Write-Host ""
}

# Start infrastructure
Write-Host "🚀 Starting infrastructure services..." -ForegroundColor Blue
docker-compose up -d postgres zookeeper kafka cyborgdb prometheus grafana

Write-Host "⏳ Waiting for services to be healthy..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

# Check service health
Write-Host "🔍 Checking service health..." -ForegroundColor Blue
$services = @("securestream-postgres", "securestream-zookeeper", "securestream-kafka", "securestream-cyborgdb")
foreach ($service in $services) {
    $status = docker inspect --format='{{.State.Status}}' $service 2>$null
    if ($status -eq "running") {
        Write-Host "  ✅ $service is running" -ForegroundColor Green
    } else {
        Write-Host "  ❌ $service is NOT running" -ForegroundColor Red
        exit 1
    }
}
Write-Host ""

# Start API
Write-Host "🌐 Starting API service..." -ForegroundColor Blue
docker-compose up -d securestream-api

Start-Sleep -Seconds 10

# Test API health
Write-Host "🔍 Testing API health..." -ForegroundColor Blue
try {
    $response = Invoke-RestMethod -Uri "http://localhost:8080/api/v1/health" -Method Get
    Write-Host "  ✅ API Status: $($response.status)" -ForegroundColor Green
    Write-Host "  ✅ CyborgDB Connected: $($response.cyborgdb_connected)" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️  API health check failed (may still be starting up)" -ForegroundColor Yellow
}
Write-Host ""

# Start production streaming
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Starting Production Streaming         " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Target TPS: $TPS" -ForegroundColor White
Write-Host "  Fraud Rate: $($FraudRate * 100)%" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if (-not $NoDemo) {
    Write-Host "🚀 Starting production deployment..." -ForegroundColor Blue
    docker-compose exec securestream-api python production_deploy.py --tps $TPS --fraud-rate $FraudRate
} else {
    Write-Host "✅ Infrastructure ready. Use the following commands:" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Start streaming:" -ForegroundColor Yellow
    Write-Host "    docker-compose exec securestream-api python production_deploy.py --tps $TPS --fraud-rate $FraudRate" -ForegroundColor White
    Write-Host ""
    Write-Host "  View producer logs:" -ForegroundColor Yellow
    Write-Host "    docker logs -f securestream-producer" -ForegroundColor White
    Write-Host ""
    Write-Host "  View consumer logs:" -ForegroundColor Yellow
    Write-Host "    docker logs -f securestream-consumer" -ForegroundColor White
    Write-Host ""
    Write-Host "  Monitor with Grafana:" -ForegroundColor Yellow
    Write-Host "    http://localhost:3000 (admin/admin)" -ForegroundColor White
    Write-Host ""
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Access Points                         " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  API Docs:    http://localhost:8080/docs" -ForegroundColor White
Write-Host "  Health:      http://localhost:8080/api/v1/health" -ForegroundColor White
Write-Host "  Metrics:     http://localhost:8080/api/v1/metrics" -ForegroundColor White
Write-Host "  Prometheus:  http://localhost:9090" -ForegroundColor White
Write-Host "  Grafana:     http://localhost:3000" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
