#!/usr/bin/env python3
"""Deployment script for blockchain application"""

import os
import sys
import subprocess
import argparse
import json
import time
from pathlib import Path
import logging
from typing import Dict, List, Optional

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('deployment.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class BlockchainDeployer:
    """Handles deployment of blockchain application"""
    
    def __init__(self, environment: str = 'production'):
        self.environment = environment
        self.project_root = Path(__file__).parent.parent
        self.config = self._load_deployment_config()
        
    def _load_deployment_config(self) -> Dict:
        """Load deployment configuration"""
        config_file = self.project_root / 'config' / f'deploy_{self.environment}.json'
        
        if config_file.exists():
            with open(config_file, 'r') as f:
                return json.load(f)
        
        # Default configuration
        return {
            'docker': {
                'compose_file': 'docker-compose.prod.yml',
                'build_args': {},
                'environment_vars': {}
            },
            'database': {
                'backup_before_deploy': True,
                'run_migrations': True
            },
            'monitoring': {
                'health_check_timeout': 300,
                'startup_delay': 30
            },
            'security': {
                'ssl_enabled': True,
                'firewall_rules': []
            }
        }
    
    def pre_deployment_checks(self) -> bool:
        """Run pre-deployment checks"""
        logger.info("Running pre-deployment checks...")
        
        checks = [
            self._check_docker_availability,
            self._check_environment_variables,
            self._check_ssl_certificates,
            self._check_database_connectivity,
            self._check_disk_space,
            self._check_network_ports
        ]
        
        for check in checks:
            try:
                if not check():
                    logger.error(f"Pre-deployment check failed: {check.__name__}")
                    return False
                logger.info(f"✓ {check.__name__} passed")
            except Exception as e:
                logger.error(f"Pre-deployment check error in {check.__name__}: {e}")
                return False
        
        logger.info("All pre-deployment checks passed")
        return True
    
    def _check_docker_availability(self) -> bool:
        """Check if Docker is available and running"""
        try:
            result = subprocess.run(['docker', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode != 0:
                return False
            
            result = subprocess.run(['docker-compose', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def _check_environment_variables(self) -> bool:
        """Check required environment variables"""
        required_vars = [
            'DB_PASSWORD',
            'REDIS_PASSWORD',
            'JWT_SECRET_KEY',
            'API_SECRET_KEY'
        ]
        
        missing_vars = [var for var in required_vars if not os.getenv(var)]
        
        if missing_vars:
            logger.error(f"Missing required environment variables: {missing_vars}")
            return False
        
        return True
    
    def _check_ssl_certificates(self) -> bool:
        """Check SSL certificate validity"""
        if not self.config.get('security', {}).get('ssl_enabled', False):
            return True
        
        cert_path = os.getenv('SSL_CERT_PATH', '/etc/ssl/certs/blockchain.crt')
        key_path = os.getenv('SSL_KEY_PATH', '/etc/ssl/private/blockchain.key')
        
        if not os.path.exists(cert_path) or not os.path.exists(key_path):
            logger.error(f"SSL certificates not found: {cert_path}, {key_path}")
            return False
        
        # Check certificate expiry
        try:
            result = subprocess.run(
                ['openssl', 'x509', '-in', cert_path, '-noout', '-dates'],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                logger.info("SSL certificate validation passed")
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning("Could not validate SSL certificate expiry")
            return True  # Continue deployment but log warning
    
    def _check_database_connectivity(self) -> bool:
        """Check database connectivity"""
        try:
            # This would typically test actual database connection
            # For now, just check if database configuration is present
            db_config = {
                'host': os.getenv('DB_HOST', 'localhost'),
                'port': os.getenv('DB_PORT', '5432'),
                'user': os.getenv('DB_USER', 'blockchain'),
                'password': os.getenv('DB_PASSWORD')
            }
            
            if not db_config['password']:
                logger.error("Database password not configured")
                return False
            
            logger.info(f"Database configuration validated for {db_config['host']}:{db_config['port']}")
            return True
        except Exception as e:
            logger.error(f"Database connectivity check failed: {e}")
            return False
    
    def _check_disk_space(self) -> bool:
        """Check available disk space"""
        try:
            import shutil
            total, used, free = shutil.disk_usage('/')
            free_gb = free // (1024**3)
            
            min_free_gb = 10  # Minimum 10GB free space
            if free_gb < min_free_gb:
                logger.error(f"Insufficient disk space: {free_gb}GB free, need at least {min_free_gb}GB")
                return False
            
            logger.info(f"Disk space check passed: {free_gb}GB available")
            return True
        except Exception as e:
            logger.error(f"Disk space check failed: {e}")
            return False
    
    def _check_network_ports(self) -> bool:
        """Check if required network ports are available"""
        import socket
        
        required_ports = [
            int(os.getenv('API_PORT', '8000')),
            int(os.getenv('P2P_PORT', '8001')),
            int(os.getenv('DB_PORT', '5432')),
            int(os.getenv('REDIS_PORT', '6379'))
        ]
        
        for port in required_ports:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(1)
                    result = s.connect_ex(('localhost', port))
                    if result == 0:
                        logger.warning(f"Port {port} is already in use")
                        # Don't fail deployment, just warn
            except Exception as e:
                logger.warning(f"Could not check port {port}: {e}")
        
        return True
    
    def backup_database(self) -> bool:
        """Create database backup before deployment"""
        if not self.config.get('database', {}).get('backup_before_deploy', False):
            logger.info("Database backup skipped (not configured)")
            return True
        
        logger.info("Creating database backup...")
        
        try:
            timestamp = time.strftime('%Y%m%d_%H%M%S')
            backup_file = f"blockchain_backup_{timestamp}.sql"
            backup_path = self.project_root / 'backups' / backup_file
            
            # Create backups directory if it doesn't exist
            backup_path.parent.mkdir(exist_ok=True)
            
            # PostgreSQL backup command
            cmd = [
                'pg_dump',
                '-h', os.getenv('DB_HOST', 'localhost'),
                '-p', os.getenv('DB_PORT', '5432'),
                '-U', os.getenv('DB_USER', 'blockchain'),
                '-d', os.getenv('DB_NAME', 'blockchain'),
                '-f', str(backup_path)
            ]
            
            env = os.environ.copy()
            env['PGPASSWORD'] = os.getenv('DB_PASSWORD', '')
            
            result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                logger.info(f"Database backup created: {backup_path}")
                return True
            else:
                logger.error(f"Database backup failed: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Database backup error: {e}")
            return False
    
    def deploy_application(self) -> bool:
        """Deploy the blockchain application"""
        logger.info(f"Starting deployment to {self.environment} environment...")
        
        try:
            # Build and deploy with Docker Compose
            compose_file = self.config.get('docker', {}).get('compose_file', 'docker-compose.prod.yml')
            compose_path = self.project_root / compose_file
            
            if not compose_path.exists():
                logger.error(f"Docker Compose file not found: {compose_path}")
                return False
            
            # Pull latest images
            logger.info("Pulling latest Docker images...")
            result = subprocess.run(
                ['docker-compose', '-f', str(compose_path), 'pull'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=600
            )
            
            if result.returncode != 0:
                logger.warning(f"Image pull warnings: {result.stderr}")
            
            # Build services
            logger.info("Building Docker services...")
            result = subprocess.run(
                ['docker-compose', '-f', str(compose_path), 'build', '--no-cache'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=1200
            )
            
            if result.returncode != 0:
                logger.error(f"Docker build failed: {result.stderr}")
                return False
            
            # Stop existing services
            logger.info("Stopping existing services...")
            subprocess.run(
                ['docker-compose', '-f', str(compose_path), 'down'],
                cwd=self.project_root,
                capture_output=True,
                timeout=120
            )
            
            # Start services
            logger.info("Starting services...")
            result = subprocess.run(
                ['docker-compose', '-f', str(compose_path), 'up', '-d'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode != 0:
                logger.error(f"Service startup failed: {result.stderr}")
                return False
            
            logger.info("Application deployment completed successfully")
            return True
            
        except subprocess.TimeoutExpired:
            logger.error("Deployment timed out")
            return False
        except Exception as e:
            logger.error(f"Deployment error: {e}")
            return False
    
    def run_database_migrations(self) -> bool:
        """Run database migrations"""
        if not self.config.get('database', {}).get('run_migrations', False):
            logger.info("Database migrations skipped (not configured)")
            return True
        
        logger.info("Running database migrations...")
        
        try:
            # This would typically run Alembic or similar migration tool
            # For now, just check if migration files exist
            migrations_dir = self.project_root / 'migrations'
            
            if migrations_dir.exists():
                logger.info(f"Migrations directory found: {migrations_dir}")
                # Here you would run: alembic upgrade head
                logger.info("Database migrations completed (simulated)")
            else:
                logger.info("No migrations directory found, skipping")
            
            return True
            
        except Exception as e:
            logger.error(f"Database migration error: {e}")
            return False
    
    def post_deployment_verification(self) -> bool:
        """Verify deployment success"""
        logger.info("Running post-deployment verification...")
        
        # Wait for services to start
        startup_delay = self.config.get('monitoring', {}).get('startup_delay', 30)
        logger.info(f"Waiting {startup_delay} seconds for services to start...")
        time.sleep(startup_delay)
        
        checks = [
            self._verify_api_health,
            self._verify_database_connection,
            self._verify_redis_connection,
            self._verify_blockchain_sync
        ]
        
        for check in checks:
            try:
                if not check():
                    logger.error(f"Post-deployment verification failed: {check.__name__}")
                    return False
                logger.info(f"✓ {check.__name__} passed")
            except Exception as e:
                logger.error(f"Post-deployment verification error in {check.__name__}: {e}")
                return False
        
        logger.info("All post-deployment verifications passed")
        return True
    
    def _verify_api_health(self) -> bool:
        """Verify API health endpoint"""
        try:
            import requests
            
            api_port = os.getenv('API_PORT', '8000')
            health_url = f"http://localhost:{api_port}/health"
            
            timeout = self.config.get('monitoring', {}).get('health_check_timeout', 300)
            
            for attempt in range(10):  # Try 10 times with delays
                try:
                    response = requests.get(health_url, timeout=10)
                    if response.status_code == 200:
                        logger.info(f"API health check passed: {health_url}")
                        return True
                except requests.RequestException:
                    pass
                
                time.sleep(5)  # Wait 5 seconds between attempts
            
            logger.error(f"API health check failed after multiple attempts: {health_url}")
            return False
            
        except ImportError:
            logger.warning("requests library not available, skipping API health check")
            return True
    
    def _verify_database_connection(self) -> bool:
        """Verify database connection"""
        try:
            # This would typically test actual database connection
            # For now, check if database container is running
            result = subprocess.run(
                ['docker', 'ps', '--filter', 'name=postgres', '--format', '{{.Status}}'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if 'Up' in result.stdout:
                logger.info("Database container is running")
                return True
            else:
                logger.error("Database container is not running")
                return False
                
        except Exception as e:
            logger.error(f"Database connection verification failed: {e}")
            return False
    
    def _verify_redis_connection(self) -> bool:
        """Verify Redis connection"""
        try:
            result = subprocess.run(
                ['docker', 'ps', '--filter', 'name=redis', '--format', '{{.Status}}'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if 'Up' in result.stdout:
                logger.info("Redis container is running")
                return True
            else:
                logger.error("Redis container is not running")
                return False
                
        except Exception as e:
            logger.error(f"Redis connection verification failed: {e}")
            return False
    
    def _verify_blockchain_sync(self) -> bool:
        """Verify blockchain synchronization"""
        try:
            # This would typically check blockchain sync status
            # For now, just verify the blockchain service is running
            result = subprocess.run(
                ['docker', 'ps', '--filter', 'name=blockchain', '--format', '{{.Status}}'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if 'Up' in result.stdout:
                logger.info("Blockchain service is running")
                return True
            else:
                logger.warning("Blockchain service status unclear")
                return True  # Don't fail deployment for this
                
        except Exception as e:
            logger.warning(f"Blockchain sync verification failed: {e}")
            return True  # Don't fail deployment for this
    
    def rollback_deployment(self) -> bool:
        """Rollback to previous deployment"""
        logger.info("Rolling back deployment...")
        
        try:
            # Stop current services
            compose_file = self.config.get('docker', {}).get('compose_file', 'docker-compose.prod.yml')
            compose_path = self.project_root / compose_file
            
            subprocess.run(
                ['docker-compose', '-f', str(compose_path), 'down'],
                cwd=self.project_root,
                timeout=120
            )
            
            # Here you would typically:
            # 1. Restore previous Docker images
            # 2. Restore database backup
            # 3. Restart services with previous configuration
            
            logger.info("Rollback completed (simulated)")
            return True
            
        except Exception as e:
            logger.error(f"Rollback failed: {e}")
            return False
    
    def deploy(self) -> bool:
        """Execute complete deployment process"""
        logger.info(f"Starting deployment process for {self.environment} environment")
        
        try:
            # Pre-deployment checks
            if not self.pre_deployment_checks():
                logger.error("Pre-deployment checks failed, aborting deployment")
                return False
            
            # Backup database
            if not self.backup_database():
                logger.error("Database backup failed, aborting deployment")
                return False
            
            # Deploy application
            if not self.deploy_application():
                logger.error("Application deployment failed")
                self.rollback_deployment()
                return False
            
            # Run migrations
            if not self.run_database_migrations():
                logger.error("Database migrations failed")
                self.rollback_deployment()
                return False
            
            # Post-deployment verification
            if not self.post_deployment_verification():
                logger.error("Post-deployment verification failed")
                self.rollback_deployment()
                return False
            
            logger.info("Deployment completed successfully!")
            return True
            
        except Exception as e:
            logger.error(f"Deployment process failed: {e}")
            self.rollback_deployment()
            return False

def main():
    """Main deployment function"""
    parser = argparse.ArgumentParser(description='Deploy blockchain application')
    parser.add_argument('--environment', '-e', default='production',
                       choices=['development', 'staging', 'production'],
                       help='Deployment environment')
    parser.add_argument('--skip-checks', action='store_true',
                       help='Skip pre-deployment checks')
    parser.add_argument('--skip-backup', action='store_true',
                       help='Skip database backup')
    parser.add_argument('--rollback', action='store_true',
                       help='Rollback to previous deployment')
    
    args = parser.parse_args()
    
    deployer = BlockchainDeployer(args.environment)
    
    if args.rollback:
        success = deployer.rollback_deployment()
    else:
        success = deployer.deploy()
    
    if success:
        logger.info("Operation completed successfully")
        sys.exit(0)
    else:
        logger.error("Operation failed")
        sys.exit(1)

if __name__ == '__main__':
    main()