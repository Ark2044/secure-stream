#!/bin/bash

# SecureStream Setup Script
# Quick setup for SecureStream fraud detection system

set -e

echo "🔐 SecureStream Setup"
echo "===================="
echo ""

# Check prerequisites
echo "Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

echo "✅ Docker and Docker Compose are installed"
echo ""

# Check for .env file
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your CYBORGDB_API_KEY"
    echo "   Get your API key from: https://cyborgdb.co"
    echo ""
    read -p "Press Enter after you've added your API key..."
fi

# Validate API key
if grep -q "cyborg_your_api_key_here" .env; then
    echo "❌ Please set a valid CYBORGDB_API_KEY in .env file"
    exit 1
fi

echo "✅ Environment configured"
echo ""

# Create necessary directories
echo "Creating directories..."
mkdir -p logs/cyborgdb
mkdir -p logs/api
mkdir -p models
echo "✅ Directories created"
echo ""

# Pull Docker images
echo "Pulling Docker images (this may take a few minutes)..."
docker-compose pull

echo "✅ Images pulled"
echo ""

# Start services
echo "Starting services..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 10

# Check service health
echo ""
echo "Service Status:"
docker-compose ps

echo ""
echo "✅ SecureStream is running!"
echo ""
echo "📊 Access Points:"
echo "  - API:        http://localhost:8080"
echo "  - API Docs:   http://localhost:8080/docs"
echo "  - Grafana:    http://localhost:3000 (admin/admin)"
echo "  - Prometheus: http://localhost:9090"
echo "  - CyborgDB:   http://localhost:8000"
echo ""
echo "🎯 Next Steps:"
echo "  1. Run demo:       docker-compose exec securestream-api python demo/run_demo.py"
echo "  2. Run benchmarks: docker-compose exec securestream-api python tests/benchmark_suite.py"
echo "  3. View logs:      docker-compose logs -f securestream-api"
echo ""
echo "🛑 To stop:         docker-compose down"
echo ""
