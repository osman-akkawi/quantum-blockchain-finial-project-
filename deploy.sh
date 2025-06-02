#!/bin/bash

# Production Deployment Script for Blockchain Application
# This script automates the deployment process with security checks

set -euo pipefail  # Exit on error, undefined vars, pipe failures

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="blockchain-app"
DOCKER_COMPOSE_FILE="docker-compose.prod.yml"
ENV_FILE=".env.production"
BACKUP_DIR="./backups"
LOG_FILE="./logs/deployment.log"

# Functions
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
    log "INFO: $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
    log "SUCCESS: $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
    log "WARNING: $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
    log "ERROR: $1"
}

check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if Docker is installed and running
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    if ! docker info &> /dev/null; then
        log_error "Docker is not running"
        exit 1
    fi
    
    # Check if Docker Compose is installed
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    # Check if required files exist
    if [[ ! -f "$DOCKER_COMPOSE_FILE" ]]; then
        log_error "Docker Compose file not found: $DOCKER_COMPOSE_FILE"
        exit 1
    fi
    
    if [[ ! -f "$ENV_FILE" ]]; then
        log_error "Environment file not found: $ENV_FILE"
        exit 1
    fi
    
    log_success "Prerequisites check passed"
}

validate_environment() {
    log_info "Validating environment configuration..."
    
    # Source the environment file
    set -a
    source "$ENV_FILE"
    set +a
    
    # Check critical environment variables
    local required_vars=(
        "JWT_SECRET"
        "DB_PASSWORD"
        "REDIS_PASSWORD"
        "ADMIN_PASSWORD"
    )
    
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            missing_vars+=("$var")
        elif [[ "${!var}" == *"your-"* ]] || [[ "${!var}" == *"password-here"* ]]; then
            log_warning "$var appears to use default/template value"
        fi
    done
    
    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing required environment variables: ${missing_vars[*]}"
        exit 1
    fi
    
    # Validate JWT secret length
    if [[ ${#JWT_SECRET} -lt 32 ]]; then
        log_error "JWT_SECRET must be at least 32 characters long"
        exit 1
    fi
    
    # Check if environment is set to production
    if [[ "$ENV" != "production" ]]; then
        log_error "ENV must be set to 'production' for production deployment"
        exit 1
    fi
    
    log_success "Environment validation passed"
}

check_ssl_certificates() {
    log_info "Checking SSL certificates..."
    
    local cert_dir="./certs"
    local cert_file="$cert_dir/cert.pem"
    local key_file="$cert_dir/key.pem"
    
    if [[ ! -d "$cert_dir" ]]; then
        log_warning "SSL certificate directory not found: $cert_dir"
        log_info "Creating self-signed certificates for testing..."
        
        mkdir -p "$cert_dir"
        
        # Generate self-signed certificate
        openssl req -x509 -newkey rsa:4096 -keyout "$key_file" -out "$cert_file" \
            -days 365 -nodes -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
        
        chmod 600 "$key_file"
        chmod 644 "$cert_file"
        
        log_warning "Self-signed certificates created. Replace with proper certificates for production!"
    elif [[ ! -f "$cert_file" ]] || [[ ! -f "$key_file" ]]; then
        log_error "SSL certificate files not found in $cert_dir"
        exit 1
    else
        # Check certificate expiration
        local cert_expiry
        cert_expiry=$(openssl x509 -enddate -noout -in "$cert_file" | cut -d= -f2)
        local expiry_timestamp
        expiry_timestamp=$(date -d "$cert_expiry" +%s)
        local current_timestamp
        current_timestamp=$(date +%s)
        local days_until_expiry
        days_until_expiry=$(( (expiry_timestamp - current_timestamp) / 86400 ))
        
        if [[ $days_until_expiry -lt 30 ]]; then
            log_warning "SSL certificate expires in $days_until_expiry days"
        fi
        
        log_success "SSL certificates found and valid"
    fi
}

create_backup() {
    log_info "Creating backup..."
    
    local timestamp
    timestamp=$(date '+%Y%m%d_%H%M%S')
    local backup_name="backup_${timestamp}"
    local backup_path="$BACKUP_DIR/$backup_name"
    
    mkdir -p "$BACKUP_DIR"
    
    # Backup database if containers are running
    if docker-compose -f "$DOCKER_COMPOSE_FILE" ps | grep -q "Up"; then
        log_info "Backing up database..."
        
        # Create database backup
        docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T postgres pg_dump \
            -U blockchain_user blockchain_prod > "$backup_path.sql" 2>/dev/null || {
            log_warning "Database backup failed or no existing database"
            rm -f "$backup_path.sql"
        }
        
        # Backup Redis data
        docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T redis redis-cli \
            --rdb /data/backup.rdb BGSAVE > /dev/null 2>&1 || {
            log_warning "Redis backup failed"
        }
    fi
    
    # Backup application data
    if [[ -d "./data" ]]; then
        tar -czf "$backup_path.tar.gz" ./data 2>/dev/null || {
            log_warning "Application data backup failed"
        }
    fi
    
    # Clean old backups (keep last 10)
    find "$BACKUP_DIR" -name "backup_*" -type f | sort | head -n -10 | xargs rm -f 2>/dev/null || true
    
    log_success "Backup completed"
}

run_security_checks() {
    log_info "Running security checks..."
    
    # Check for security vulnerabilities in dependencies
    if command -v safety &> /dev/null; then
        log_info "Checking for known security vulnerabilities..."
        safety check --json > security_report.json 2>/dev/null || {
            log_warning "Security check failed or vulnerabilities found"
        }
    fi
    
    # Check file permissions
    log_info "Checking file permissions..."
    
    # Environment file should not be world-readable
    if [[ -f "$ENV_FILE" ]]; then
        local env_perms
        env_perms=$(stat -c "%a" "$ENV_FILE")
        if [[ "$env_perms" != "600" ]] && [[ "$env_perms" != "640" ]]; then
            log_warning "Environment file has permissive permissions: $env_perms"
            chmod 600 "$ENV_FILE"
            log_info "Fixed environment file permissions"
        fi
    fi
    
    # SSL key should be private
    if [[ -f "./certs/key.pem" ]]; then
        local key_perms
        key_perms=$(stat -c "%a" "./certs/key.pem")
        if [[ "$key_perms" != "600" ]]; then
            log_warning "SSL key has permissive permissions: $key_perms"
            chmod 600 "./certs/key.pem"
            log_info "Fixed SSL key permissions"
        fi
    fi
    
    log_success "Security checks completed"
}

build_and_deploy() {
    log_info "Building and deploying application..."
    
    # Pull latest images
    log_info "Pulling latest base images..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" pull
    
    # Build application image
    log_info "Building application image..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" build --no-cache blockchain-app
    
    # Stop existing containers gracefully
    log_info "Stopping existing containers..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" down --timeout 30
    
    # Start new containers
    log_info "Starting new containers..."
    docker-compose -f "$DOCKER_COMPOSE_FILE" up -d
    
    # Wait for services to be healthy
    log_info "Waiting for services to be healthy..."
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if docker-compose -f "$DOCKER_COMPOSE_FILE" ps | grep -q "(healthy)"; then
            log_success "Services are healthy"
            break
        fi
        
        if [[ $attempt -eq $max_attempts ]]; then
            log_error "Services failed to become healthy within timeout"
            docker-compose -f "$DOCKER_COMPOSE_FILE" logs
            exit 1
        fi
        
        log_info "Attempt $attempt/$max_attempts - waiting for services..."
        sleep 10
        ((attempt++))
    done
    
    log_success "Deployment completed successfully"
}

run_post_deployment_tests() {
    log_info "Running post-deployment tests..."
    
    # Test health endpoint
    local health_url="https://localhost/health"
    
    if command -v curl &> /dev/null; then
        log_info "Testing health endpoint..."
        
        local response
        response=$(curl -k -s -w "%{http_code}" "$health_url" || echo "000")
        local http_code="${response: -3}"
        
        if [[ "$http_code" == "200" ]]; then
            log_success "Health check passed"
        else
            log_warning "Health check failed with HTTP code: $http_code"
        fi
    fi
    
    # Test database connectivity
    log_info "Testing database connectivity..."
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T postgres pg_isready -U blockchain_user -d blockchain_prod &> /dev/null; then
        log_success "Database connectivity test passed"
    else
        log_warning "Database connectivity test failed"
    fi
    
    # Test Redis connectivity
    log_info "Testing Redis connectivity..."
    if docker-compose -f "$DOCKER_COMPOSE_FILE" exec -T redis redis-cli ping &> /dev/null; then
        log_success "Redis connectivity test passed"
    else
        log_warning "Redis connectivity test failed"
    fi
    
    log_success "Post-deployment tests completed"
}

show_deployment_info() {
    log_info "Deployment Information:"
    echo "==========================================="
    echo "Application: $APP_NAME"
    echo "Environment: production"
    echo "Timestamp: $(date)"
    echo "==========================================="
    
    # Show running containers
    echo "Running containers:"
    docker-compose -f "$DOCKER_COMPOSE_FILE" ps
    
    echo "==========================================="
    echo "Access URLs:"
    echo "  - HTTPS: https://localhost"
    echo "  - Health: https://localhost/health"
    echo "  - API: https://localhost/api"
    echo "==========================================="
    
    echo "Useful commands:"
    echo "  - View logs: docker-compose -f $DOCKER_COMPOSE_FILE logs -f"
    echo "  - Stop services: docker-compose -f $DOCKER_COMPOSE_FILE down"
    echo "  - Restart services: docker-compose -f $DOCKER_COMPOSE_FILE restart"
    echo "==========================================="
}

cleanup_on_failure() {
    log_error "Deployment failed. Cleaning up..."
    
    # Stop any running containers from this deployment
    docker-compose -f "$DOCKER_COMPOSE_FILE" down --timeout 30 2>/dev/null || true
    
    # Show logs for debugging
    log_info "Recent logs for debugging:"
    docker-compose -f "$DOCKER_COMPOSE_FILE" logs --tail=50 2>/dev/null || true
    
    exit 1
}

# Main deployment process
main() {
    log_info "Starting production deployment of $APP_NAME"
    
    # Set up error handling
    trap cleanup_on_failure ERR
    
    # Create logs directory
    mkdir -p "$(dirname "$LOG_FILE")"
    
    # Run deployment steps
    check_prerequisites
    validate_environment
    check_ssl_certificates
    run_security_checks
    create_backup
    build_and_deploy
    run_post_deployment_tests
    show_deployment_info
    
    log_success "Production deployment completed successfully!"
}

# Script entry point
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi