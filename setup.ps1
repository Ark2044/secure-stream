# SecureStream Setup Script for Windows
# Quick setup for SecureStream fraud detection system

Write-Host "🔐 SecureStream Setup" -ForegroundColor Cyan
Write-Host "====================" -ForegroundColor Cyan
Write-Host ""

# Check prerequisites
Write-Host "Checking prerequisites..." -ForegroundColor Yellow

$dockerInstalled = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerInstalled) {
    Write-Host "❌ Docker is not installed. Please install Docker Desktop first." -ForegroundColor Red
    exit 1
}

$dockerComposeInstalled = Get-Command docker-compose -ErrorAction SilentlyContinue
if (-not $dockerComposeInstalled) {
    Write-Host "❌ Docker Compose is not installed. Please install Docker Compose first." -ForegroundColor Red
    exit 1
}

Write-Host "✅ Docker and Docker Compose are installed" -ForegroundColor Green
Write-Host ""

# Check for .env file
if (-not (Test-Path .env)) {
    Write-Host "📝 Creating .env file from template..." -ForegroundColor Yellow
    Copy-Item .env.example .env
    Write-Host "⚠️  Please edit .env and add your CYBORGDB_API_KEY" -ForegroundColor Yellow
    Write-Host "   Get your API key from: https://cyborgdb.co" -ForegroundColor Yellow
    Write-Host ""
    Read-Host "Press Enter after you've added your API key"
}

# Validate API key
$envContent = Get-Content .env -Raw
if ($envContent -match "cyborg_your_api_key_here") {
    Write-Host "❌ Please set a valid CYBORGDB_API_KEY in .env file" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Environment configured" -ForegroundColor Green
Write-Host ""

# Create necessary directories
Write-Host "Creating directories..." -ForegroundColor Yellow
New-Item -ItemType Directory -Force -Path logs\cyborgdb | Out-Null
New-Item -ItemType Directory -Force -Path logs\api | Out-Null
New-Item -ItemType Directory -Force -Path models | Out-Null
Write-Host "✅ Directories created" -ForegroundColor Green
Write-Host ""

# Pull Docker images
Write-Host "Pulling Docker images (this may take a few minutes)..." -ForegroundColor Yellow
docker-compose pull

Write-Host "✅ Images pulled" -ForegroundColor Green
Write-Host ""

# Start services
Write-Host "Starting services..." -ForegroundColor Yellow
docker-compose up -d

Write-Host ""
Write-Host "⏳ Waiting for services to be healthy..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Check service health
Write-Host ""
Write-Host "Service Status:" -ForegroundColor Cyan
docker-compose ps

Write-Host ""
Write-Host "✅ SecureStream is running!" -ForegroundColor Green
Write-Host ""
Write-Host "📊 Access Points:" -ForegroundColor Cyan
Write-Host "  - API:        http://localhost:8080"
Write-Host "  - API Docs:   http://localhost:8080/docs"
Write-Host "  - Grafana:    http://localhost:3000 (admin/admin)"
Write-Host "  - Prometheus: http://localhost:9090"
Write-Host "  - CyborgDB:   http://localhost:8000"
Write-Host ""
Write-Host "🎯 Next Steps:" -ForegroundColor Cyan
Write-Host "  1. Run demo:       docker-compose exec securestream-api python demo/run_demo.py"
Write-Host "  2. Run benchmarks: docker-compose exec securestream-api python tests/benchmark_suite.py"
Write-Host "  3. View logs:      docker-compose logs -f securestream-api"
Write-Host ""
Write-Host "🛑 To stop:         docker-compose down" -ForegroundColor Yellow
Write-Host ""
