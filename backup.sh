#!/bin/bash

# Blockchain Application Backup and Restore Script
# This script provides comprehensive backup and restore functionality

set -euo pipefail

# Configuration
APP_NAME="quantum-blockchain"
BACKUP_DIR="/opt/backups/blockchain"
S3_BUCKET="blockchain-backups"
RETENTION_DAYS=30
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="blockchain_backup_${DATE}"
LOG_FILE="/var/log/backup.log"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log_info() {
    log "INFO: $1"
    echo -e "${BLUE}INFO: $1${NC}"
}

log_success() {
    log "SUCCESS: $1"
    echo -e "${GREEN}SUCCESS: $1${NC}"
}

log_warning() {
    log "WARNING: $1"
    echo -e "${YELLOW}WARNING: $1${NC}"
}

log_error() {
    log "ERROR: $1"
    echo -e "${RED}ERROR: $1${NC}"
}

# Check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root"
        exit 1
    fi
}

# Create backup directory
create_backup_dir() {
    log_info "Creating backup directory: $BACKUP_DIR/$BACKUP_NAME"
    mkdir -p "$BACKUP_DIR/$BACKUP_NAME"
    chmod 700 "$BACKUP_DIR/$BACKUP_NAME"
}

# Backup database
backup_database() {
    log_info "Starting database backup..."
    
    local db_backup_file="$BACKUP_DIR/$BACKUP_NAME/database.sql.gz"
    
    # Get database credentials from environment
    local db_host="${POSTGRES_HOST:-localhost}"
    local db_port="${POSTGRES_PORT:-5432}"
    local db_name="${POSTGRES_DB:-blockchain_prod}"
    local db_user="${POSTGRES_USER:-postgres}"
    
    # Create database dump
    if docker-compose -f docker-compose.prod.yml exec -T postgres pg_dump \
        -h "$db_host" -p "$db_port" -U "$db_user" -d "$db_name" \
        --no-password --verbose --clean --if-exists --create | gzip > "$db_backup_file"; then
        log_success "Database backup completed: $db_backup_file"
        
        # Verify backup integrity
        if gunzip -t "$db_backup_file"; then
            log_success "Database backup integrity verified"
        else
            log_error "Database backup integrity check failed"
            return 1
        fi
    else
        log_error "Database backup failed"
        return 1
    fi
}

# Backup Redis data
backup_redis() {
    log_info "Starting Redis backup..."
    
    local redis_backup_file="$BACKUP_DIR/$BACKUP_NAME/redis.rdb"
    
    # Create Redis backup
    if docker-compose -f docker-compose.prod.yml exec -T redis redis-cli BGSAVE; then
        # Wait for backup to complete
        sleep 5
        
        # Copy Redis dump file
        if docker cp "$(docker-compose -f docker-compose.prod.yml ps -q redis)":/data/dump.rdb "$redis_backup_file"; then
            log_success "Redis backup completed: $redis_backup_file"
        else
            log_error "Redis backup copy failed"
            return 1
        fi
    else
        log_error "Redis backup failed"
        return 1
    fi
}

# Backup application data
backup_application_data() {
    log_info "Starting application data backup..."
    
    local app_backup_dir="$BACKUP_DIR/$BACKUP_NAME/application"
    mkdir -p "$app_backup_dir"
    
    # Backup configuration files
    log_info "Backing up configuration files..."
    cp -r .env* "$app_backup_dir/" 2>/dev/null || true
    cp -r docker-compose*.yml "$app_backup_dir/" 2>/dev/null || true
    cp -r nginx.conf "$app_backup_dir/" 2>/dev/null || true
    cp -r monitoring/ "$app_backup_dir/" 2>/dev/null || true
    
    # Backup SSL certificates
    if [[ -d "certs" ]]; then
        log_info "Backing up SSL certificates..."
        cp -r certs/ "$app_backup_dir/"
    fi
    
    # Backup logs
    if [[ -d "logs" ]]; then
        log_info "Backing up logs..."
        tar -czf "$app_backup_dir/logs.tar.gz" logs/
    fi
    
    # Backup blockchain data
    if docker volume ls | grep -q blockchain_data; then
        log_info "Backing up blockchain data..."
        docker run --rm -v blockchain_data:/data -v "$app_backup_dir":/backup \
            alpine tar -czf /backup/blockchain_data.tar.gz -C /data .
    fi
    
    log_success "Application data backup completed"
}

# Backup Docker volumes
backup_volumes() {
    log_info "Starting Docker volumes backup..."
    
    local volumes_backup_dir="$BACKUP_DIR/$BACKUP_NAME/volumes"
    mkdir -p "$volumes_backup_dir"
    
    # Get list of volumes
    local volumes=$(docker volume ls --filter name="${APP_NAME}" --format "{{.Name}}")
    
    for volume in $volumes; do
        log_info "Backing up volume: $volume"
        docker run --rm -v "$volume":/data -v "$volumes_backup_dir":/backup \
            alpine tar -czf "/backup/${volume}.tar.gz" -C /data .
    done
    
    log_success "Docker volumes backup completed"
}

# Create backup metadata
create_backup_metadata() {
    log_info "Creating backup metadata..."
    
    local metadata_file="$BACKUP_DIR/$BACKUP_NAME/metadata.json"
    
    cat > "$metadata_file" << EOF
{
    "backup_name": "$BACKUP_NAME",
    "timestamp": "$(date -Iseconds)",
    "version": "$(git rev-parse HEAD 2>/dev/null || echo 'unknown')",
    "environment": "production",
    "hostname": "$(hostname)",
    "backup_type": "full",
    "components": {
        "database": true,
        "redis": true,
        "application_data": true,
        "docker_volumes": true
    },
    "size_bytes": $(du -sb "$BACKUP_DIR/$BACKUP_NAME" | cut -f1),
    "checksum": "$(find "$BACKUP_DIR/$BACKUP_NAME" -type f -exec sha256sum {} \; | sha256sum | cut -d' ' -f1)"
}
EOF
    
    log_success "Backup metadata created: $metadata_file"
}

# Compress backup
compress_backup() {
    log_info "Compressing backup..."
    
    local compressed_backup="$BACKUP_DIR/${BACKUP_NAME}.tar.gz"
    
    if tar -czf "$compressed_backup" -C "$BACKUP_DIR" "$BACKUP_NAME"; then
        # Remove uncompressed backup
        rm -rf "$BACKUP_DIR/$BACKUP_NAME"
        log_success "Backup compressed: $compressed_backup"
        
        # Set proper permissions
        chmod 600 "$compressed_backup"
        
        echo "$compressed_backup"
    else
        log_error "Backup compression failed"
        return 1
    fi
}

# Upload to S3 (optional)
upload_to_s3() {
    local backup_file="$1"
    
    if command -v aws >/dev/null 2>&1 && [[ -n "${S3_BUCKET:-}" ]]; then
        log_info "Uploading backup to S3..."
        
        if aws s3 cp "$backup_file" "s3://$S3_BUCKET/$(basename "$backup_file")"; then
            log_success "Backup uploaded to S3: s3://$S3_BUCKET/$(basename "$backup_file")"
        else
            log_warning "S3 upload failed, backup is still available locally"
        fi
    else
        log_info "S3 upload skipped (AWS CLI not available or S3_BUCKET not set)"
    fi
}

# Clean old backups
clean_old_backups() {
    log_info "Cleaning old backups (older than $RETENTION_DAYS days)..."
    
    # Clean local backups
    find "$BACKUP_DIR" -name "blockchain_backup_*.tar.gz" -mtime +$RETENTION_DAYS -delete
    
    # Clean S3 backups (if configured)
    if command -v aws >/dev/null 2>&1 && [[ -n "${S3_BUCKET:-}" ]]; then
        aws s3 ls "s3://$S3_BUCKET/" | while read -r line; do
            local file_date=$(echo "$line" | awk '{print $1" "$2}')
            local file_name=$(echo "$line" | awk '{print $4}')
            
            if [[ "$file_name" =~ blockchain_backup_.*\.tar\.gz ]]; then
                local file_timestamp=$(date -d "$file_date" +%s)
                local cutoff_timestamp=$(date -d "$RETENTION_DAYS days ago" +%s)
                
                if [[ $file_timestamp -lt $cutoff_timestamp ]]; then
                    aws s3 rm "s3://$S3_BUCKET/$file_name"
                    log_info "Deleted old S3 backup: $file_name"
                fi
            fi
        done
    fi
    
    log_success "Old backups cleaned"
}

# Restore database
restore_database() {
    local backup_file="$1"
    
    log_info "Restoring database from: $backup_file"
    
    # Stop application to prevent database access
    docker-compose -f docker-compose.prod.yml stop blockchain-app
    
    # Restore database
    if gunzip -c "$backup_file" | docker-compose -f docker-compose.prod.yml exec -T postgres \
        psql -U "${POSTGRES_USER:-postgres}" -d postgres; then
        log_success "Database restored successfully"
    else
        log_error "Database restore failed"
        return 1
    fi
    
    # Restart application
    docker-compose -f docker-compose.prod.yml start blockchain-app
}

# Restore Redis
restore_redis() {
    local backup_file="$1"
    
    log_info "Restoring Redis from: $backup_file"
    
    # Stop Redis
    docker-compose -f docker-compose.prod.yml stop redis
    
    # Copy backup file to Redis container
    local redis_container=$(docker-compose -f docker-compose.prod.yml ps -q redis)
    docker cp "$backup_file" "$redis_container":/data/dump.rdb
    
    # Start Redis
    docker-compose -f docker-compose.prod.yml start redis
    
    log_success "Redis restored successfully"
}

# Restore application data
restore_application_data() {
    local backup_dir="$1"
    
    log_info "Restoring application data from: $backup_dir"
    
    # Restore configuration files
    if [[ -d "$backup_dir/application" ]]; then
        cp -r "$backup_dir/application/"*.env* . 2>/dev/null || true
        cp -r "$backup_dir/application/"docker-compose*.yml . 2>/dev/null || true
        cp -r "$backup_dir/application/nginx.conf" . 2>/dev/null || true
        cp -r "$backup_dir/application/monitoring/" . 2>/dev/null || true
        
        # Restore SSL certificates
        if [[ -d "$backup_dir/application/certs" ]]; then
            cp -r "$backup_dir/application/certs/" .
        fi
        
        # Restore logs
        if [[ -f "$backup_dir/application/logs.tar.gz" ]]; then
            tar -xzf "$backup_dir/application/logs.tar.gz"
        fi
        
        # Restore blockchain data
        if [[ -f "$backup_dir/application/blockchain_data.tar.gz" ]]; then
            docker volume create blockchain_data
            docker run --rm -v blockchain_data:/data -v "$backup_dir/application":/backup \
                alpine tar -xzf /backup/blockchain_data.tar.gz -C /data
        fi
    fi
    
    log_success "Application data restored successfully"
}

# Restore Docker volumes
restore_volumes() {
    local backup_dir="$1"
    
    log_info "Restoring Docker volumes from: $backup_dir"
    
    if [[ -d "$backup_dir/volumes" ]]; then
        for volume_backup in "$backup_dir/volumes/"*.tar.gz; do
            if [[ -f "$volume_backup" ]]; then
                local volume_name=$(basename "$volume_backup" .tar.gz)
                log_info "Restoring volume: $volume_name"
                
                docker volume create "$volume_name"
                docker run --rm -v "$volume_name":/data -v "$backup_dir/volumes":/backup \
                    alpine tar -xzf "/backup/$(basename "$volume_backup")" -C /data
            fi
        done
    fi
    
    log_success "Docker volumes restored successfully"
}

# Full backup
full_backup() {
    log_info "Starting full backup..."
    
    create_backup_dir
    backup_database
    backup_redis
    backup_application_data
    backup_volumes
    create_backup_metadata
    
    local compressed_backup
    compressed_backup=$(compress_backup)
    
    upload_to_s3 "$compressed_backup"
    clean_old_backups
    
    log_success "Full backup completed: $compressed_backup"
    echo "Backup file: $compressed_backup"
}

# Full restore
full_restore() {
    local backup_file="$1"
    
    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi
    
    log_info "Starting full restore from: $backup_file"
    
    # Extract backup
    local restore_dir="/tmp/restore_$(date +%s)"
    mkdir -p "$restore_dir"
    
    if tar -xzf "$backup_file" -C "$restore_dir"; then
        local backup_name=$(ls "$restore_dir")
        local backup_path="$restore_dir/$backup_name"
        
        # Verify backup metadata
        if [[ -f "$backup_path/metadata.json" ]]; then
            log_info "Backup metadata found, verifying..."
            cat "$backup_path/metadata.json"
        fi
        
        # Restore components
        if [[ -f "$backup_path/database.sql.gz" ]]; then
            restore_database "$backup_path/database.sql.gz"
        fi
        
        if [[ -f "$backup_path/redis.rdb" ]]; then
            restore_redis "$backup_path/redis.rdb"
        fi
        
        restore_application_data "$backup_path"
        restore_volumes "$backup_path"
        
        # Cleanup
        rm -rf "$restore_dir"
        
        log_success "Full restore completed successfully"
    else
        log_error "Failed to extract backup file"
        exit 1
    fi
}

# List available backups
list_backups() {
    log_info "Available local backups:"
    ls -la "$BACKUP_DIR/"blockchain_backup_*.tar.gz 2>/dev/null || log_info "No local backups found"
    
    if command -v aws >/dev/null 2>&1 && [[ -n "${S3_BUCKET:-}" ]]; then
        log_info "Available S3 backups:"
        aws s3 ls "s3://$S3_BUCKET/" | grep blockchain_backup_ || log_info "No S3 backups found"
    fi
}

# Verify backup
verify_backup() {
    local backup_file="$1"
    
    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi
    
    log_info "Verifying backup: $backup_file"
    
    # Check if file is a valid tar.gz
    if tar -tzf "$backup_file" >/dev/null 2>&1; then
        log_success "Backup file is valid"
        
        # Extract and check metadata
        local temp_dir="/tmp/verify_$(date +%s)"
        mkdir -p "$temp_dir"
        
        tar -xzf "$backup_file" -C "$temp_dir"
        local backup_name=$(ls "$temp_dir")
        
        if [[ -f "$temp_dir/$backup_name/metadata.json" ]]; then
            log_info "Backup metadata:"
            cat "$temp_dir/$backup_name/metadata.json"
        fi
        
        # Verify database backup
        if [[ -f "$temp_dir/$backup_name/database.sql.gz" ]]; then
            if gunzip -t "$temp_dir/$backup_name/database.sql.gz"; then
                log_success "Database backup is valid"
            else
                log_error "Database backup is corrupted"
            fi
        fi
        
        rm -rf "$temp_dir"
    else
        log_error "Backup file is corrupted or invalid"
        exit 1
    fi
}

# Show usage
show_usage() {
    echo "Usage: $0 {backup|restore|list|verify|help} [options]"
    echo ""
    echo "Commands:"
    echo "  backup                 Create a full backup"
    echo "  restore <backup_file>  Restore from backup file"
    echo "  list                   List available backups"
    echo "  verify <backup_file>   Verify backup integrity"
    echo "  help                   Show this help message"
    echo ""
    echo "Environment Variables:"
    echo "  BACKUP_DIR            Backup directory (default: /opt/backups/blockchain)"
    echo "  S3_BUCKET             S3 bucket for remote backups"
    echo "  RETENTION_DAYS        Backup retention period (default: 30)"
    echo "  POSTGRES_HOST         PostgreSQL host"
    echo "  POSTGRES_PORT         PostgreSQL port"
    echo "  POSTGRES_DB           PostgreSQL database name"
    echo "  POSTGRES_USER         PostgreSQL username"
    echo ""
    echo "Examples:"
    echo "  $0 backup"
    echo "  $0 restore /opt/backups/blockchain/blockchain_backup_20231201_120000.tar.gz"
    echo "  $0 list"
    echo "  $0 verify /opt/backups/blockchain/blockchain_backup_20231201_120000.tar.gz"
}

# Main function
main() {
    # Create log directory
    mkdir -p "$(dirname "$LOG_FILE")"
    
    # Create backup directory
    mkdir -p "$BACKUP_DIR"
    
    case "${1:-}" in
        backup)
            check_root
            full_backup
            ;;
        restore)
            if [[ -z "${2:-}" ]]; then
                log_error "Backup file path required for restore"
                show_usage
                exit 1
            fi
            check_root
            full_restore "$2"
            ;;
        list)
            list_backups
            ;;
        verify)
            if [[ -z "${2:-}" ]]; then
                log_error "Backup file path required for verification"
                show_usage
                exit 1
            fi
            verify_backup "$2"
            ;;
        help|--help|-h)
            show_usage
            ;;
        *)
            log_error "Invalid command: ${1:-}"
            show_usage
            exit 1
            ;;
    esac
}

# Run main function
main "$@"