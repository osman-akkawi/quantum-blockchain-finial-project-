#!/bin/bash
set -euo pipefail

# Production Setup Script for Quantum Blockchain
# This script automates the complete production setup

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="quantum-blockchain"
ENVIRONMENT="production"

# Functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_deps=()
    
    # Check required commands
    for cmd in docker docker-compose openssl git curl jq; do
        if ! command -v "$cmd" &> /dev/null; then
            missing_deps+=("$cmd")
        fi
    done
    
    if [ ${#missing_deps[@]} -ne 0 ]; then
        log_error "Missing dependencies: ${missing_deps[*]}"
        log_info "Please install missing dependencies and try again."
        exit 1
    fi
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        log_error "Docker daemon is not running"
        exit 1
    fi
    
    log_success "All prerequisites met"
}

# Generate secure secrets
generate_secrets() {
    log_info "Generating secure secrets..."
    
    # Generate secrets
    JWT_SECRET=$(openssl rand -base64 64 | tr -d '\n')
    DB_PASSWORD=$(openssl rand -base64 32 | tr -d '\n')
    REDIS_PASSWORD=$(openssl rand -base64 32 | tr -d '\n')
    ADMIN_PASSWORD=$(openssl rand -base64 32 | tr -d '\n')
    ENCRYPTION_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
    BACKUP_ENCRYPTION_KEY=$(python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
    
    # Create .env.production
    cat > .env.production << EOF
# Quantum Blockchain Production Configuration
# Generated on $(date)

# Environment
ENV=production
DEBUG=false
NODE_ID=$(uuidgen)

# Security
JWT_SECRET=${JWT_SECRET}
ADMIN_PASSWORD=${ADMIN_PASSWORD}
ENCRYPTION_KEY=${ENCRYPTION_KEY}
API_KEY_SALT=$(openssl rand -base64 32 | tr -d '\n')

# Database
DB_ENGINE=postgres
DB_HOST=postgres
DB_PORT=5432
DB_NAME=blockchain_prod
DB_USER=blockchain_user
DB_PASSWORD=${DB_PASSWORD}

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=${REDIS_PASSWORD}

# Blockchain
INITIAL_DIFFICULTY=4
BLOCK_REWARD=50.0
BLOCK_TIME_TARGET=600

# Network
P2P_PORT=8333
MAX_PEERS=125

# Backup
BACKUP_ENABLED=true
BACKUP_ENCRYPTION_KEY=${BACKUP_ENCRYPTION_KEY}
S3_BACKUP_ENABLED=false
S3_BACKUP_BUCKET=

# Monitoring
ENABLE_METRICS=true
METRICS_PORT=9090
GRAFANA_ADMIN_PASSWORD=${ADMIN_PASSWORD}

# CORS
CORS_ORIGINS=https://yourdomain.com
EOF
    
    chmod 600 .env.production
    log_success "Secrets generated and saved to .env.production"
}

# Setup SSL certificates
setup_ssl() {
    log_info "Setting up SSL certificates..."
    
    mkdir -p certs
    
    if [ ! -f "certs/cert.pem" ] || [ ! -f "certs/key.pem" ]; then
        log_warning "SSL certificates not found, generating self-signed certificates..."
        
        openssl req -x509 -newkey rsa:4096 \
            -keyout certs/key.pem \
            -out certs/cert.pem \
            -days 365 -nodes \
            -subj "/C=US/ST=State/L=City/O=Quantum Blockchain/CN=localhost"
        
        chmod 600 certs/key.pem
        chmod 644 certs/cert.pem
        
        log_warning "Self-signed certificates generated. Replace with proper certificates for production!"
    else
        log_success "SSL certificates found"
    fi
}

# Initialize database
initialize_database() {
    log_info "Initializing database..."
    
    # Create init script
    cat > init-db.sql << 'EOF'
-- Quantum Blockchain Database Initialization

-- Create blockchain user if not exists
DO
$do$
BEGIN
   IF NOT EXISTS (
      SELECT FROM pg_catalog.pg_user
      WHERE usename = 'blockchain_user') THEN
      CREATE USER blockchain_user WITH PASSWORD :'db_password';
   END IF;
END
$do$;

-- Create database if not exists
SELECT 'CREATE DATABASE blockchain_prod OWNER blockchain_user'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'blockchain_prod')\gexec

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE blockchain_prod TO blockchain_user;

-- Connect to blockchain_prod
\c blockchain_prod

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create schema
CREATE SCHEMA IF NOT EXISTS blockchain AUTHORIZATION blockchain_user;

-- Set search path
ALTER DATABASE blockchain_prod SET search_path TO blockchain, public;

-- Create initial tables are handled by the application
EOF
    
    log_success "Database initialization script created"
}

# Build Docker images
build_images() {
    log_info "Building Docker images..."
    
    # Build production image
    docker build -f Dockerfile.production -t ${PROJECT_NAME}:latest .
    
    # Tag for registry
    docker tag ${PROJECT_NAME}:latest ${PROJECT_NAME}:$(git rev-parse --short HEAD)
    
    log_success "Docker images built successfully"
}

# Deploy application
deploy_application() {
    log_info "Deploying application..."
    
    # Pull latest images
    docker-compose -f docker-compose.production.yml pull
    
    # Start services
    docker-compose -f docker-compose.production.yml up -d
    
    # Wait for services to be healthy
    log_info "Waiting for services to be healthy..."
    
    local max_attempts=30
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        if docker-compose -f docker-compose.production.yml ps | grep -q "(healthy)"; then
            log_success "All services are healthy"
            break
        fi
        
        if [ $attempt -eq $max_attempts ]; then
            log_error "Services failed to become healthy"
            docker-compose -f docker-compose.production.yml logs
            exit 1
        fi
        
        log_info "Attempt $attempt/$max_attempts - waiting for services..."
        sleep 10
        ((attempt++))
    done
}

# Setup monitoring
setup_monitoring() {
    log_info "Setting up monitoring..."
    
    # Start monitoring stack
    docker-compose -f monitoring.yml up -d
    
    log_success "Monitoring stack deployed"
    log_info "Grafana available at: http://localhost:3000"
    log_info "Prometheus available at: http://localhost:9090"
}

# Run post-deployment tests
run_tests() {
    log_info "Running post-deployment tests..."
    
    # Wait for API to be ready
    sleep 10
    
    # Test health endpoint
    if curl -sf http://localhost/health > /dev/null; then
        log_success "Health check passed"
    else
        log_error "Health check failed"
        exit 1
    fi
    
    # Test API endpoints
    local endpoints=("/api/blockchain/info" "/api/blocks?limit=1")
    
    for endpoint in "${endpoints[@]}"; do
        if curl -sf "http://localhost${endpoint}" > /dev/null; then
            log_success "Endpoint ${endpoint} is accessible"
        else
            log_warning "Endpoint ${endpoint} is not accessible"
        fi
    done
}

# Create first backup
create_initial_backup() {
    log_info "Creating initial backup..."
    
    docker exec blockchain-prod python -c "
from app.backup_system import BackupManager
from config import ProductionConfig
config = ProductionConfig()
backup_manager = BackupManager(config.__dict__)
result = backup_manager.create_backup('full')
print(f'Backup created: {result['name']}')
"
    
    log_success "Initial backup created"
}

# Main execution
main() {
    log_info "Starting Quantum Blockchain production setup..."
    
    cd "$SCRIPT_DIR"
    
    # Run setup steps
    check_prerequisites
    generate_secrets
    setup_ssl
    initialize_database
    build_images
    deploy_application
    setup_monitoring
    run_tests
    create_initial_backup
    
    log_success "Production setup completed successfully!"
    
    # Display summary
    echo
    echo "========================================"
    echo "Quantum Blockchain Production Deployment"
    echo "========================================"
    echo "Status: Running"
    echo "API URL: https://localhost"
    echo "Health: https://localhost/health"
    echo "Metrics: http://localhost:9090"
    echo "Grafana: http://localhost:3000"
    echo "========================================"
    echo
    echo "Next steps:"
    echo "1. Replace self-signed certificates with proper SSL certificates"
    echo "2. Configure DNS to point to your server"
    echo "3. Set up external monitoring and alerting"
    echo "4. Configure backup destinations (S3, etc.)"
    echo "5. Review and adjust security settings"
    echo "6. Set up log aggregation"
    echo "7. Configure auto-scaling if needed"
    echo
    echo "To view logs:"
    echo "  docker-compose -f docker-compose.production.yml logs -f"
    echo
    echo "To stop services:"
    echo "  docker-compose -f docker-compose.production.yml down"
    echo "========================================"
}

# Run main function
main "$@"