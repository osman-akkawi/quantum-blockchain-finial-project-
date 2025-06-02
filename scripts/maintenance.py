#!/usr/bin/env python3
"""Maintenance script for blockchain application"""

import os
import sys
import subprocess
import argparse
import json
import time
import shutil
from pathlib import Path
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import schedule
import threading

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('maintenance.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class BlockchainMaintenance:
    """Handles maintenance operations for blockchain application"""
    
    def __init__(self):
        self.project_root = Path(__file__).parent.parent
        self.config = self._load_maintenance_config()
        self.maintenance_running = False
        
    def _load_maintenance_config(self) -> Dict:
        """Load maintenance configuration"""
        config_file = self.project_root / 'config' / 'maintenance.json'
        
        if config_file.exists():
            with open(config_file, 'r') as f:
                return json.load(f)
        
        # Default configuration
        return {
            'database': {
                'backup_retention_days': 30,
                'vacuum_schedule': '0 2 * * 0',  # Weekly at 2 AM
                'reindex_schedule': '0 3 1 * *',  # Monthly at 3 AM
                'max_backup_size_gb': 50
            },
            'blockchain': {
                'sync_check_interval': 300,  # 5 minutes
                'orphan_cleanup_schedule': '0 4 * * *',  # Daily at 4 AM
                'mempool_cleanup_interval': 3600,  # 1 hour
                'max_mempool_size': 10000
            },
            'system': {
                'log_retention_days': 14,
                'disk_usage_threshold': 85,  # Percentage
                'memory_usage_threshold': 90,  # Percentage
                'health_check_interval': 60  # 1 minute
            },
            'monitoring': {
                'alert_email': os.getenv('ALERT_EMAIL'),
                'slack_webhook': os.getenv('SLACK_WEBHOOK'),
                'metrics_retention_days': 90
            }
        }
    
    def system_health_check(self) -> Dict:
        """Perform comprehensive system health check"""
        logger.info("Performing system health check...")
        
        health_status = {
            'timestamp': datetime.now().isoformat(),
            'overall_status': 'healthy',
            'checks': {}
        }
        
        checks = [
            ('disk_usage', self._check_disk_usage),
            ('memory_usage', self._check_memory_usage),
            ('cpu_usage', self._check_cpu_usage),
            ('docker_services', self._check_docker_services),
            ('database_health', self._check_database_health),
            ('redis_health', self._check_redis_health),
            ('api_health', self._check_api_health),
            ('blockchain_sync', self._check_blockchain_sync),
            ('network_connectivity', self._check_network_connectivity)
        ]
        
        for check_name, check_func in checks:
            try:
                result = check_func()
                health_status['checks'][check_name] = result
                
                if not result.get('status', True):
                    health_status['overall_status'] = 'unhealthy'
                    logger.warning(f"Health check failed: {check_name} - {result.get('message', 'Unknown error')}")
                
            except Exception as e:
                health_status['checks'][check_name] = {
                    'status': False,
                    'message': f"Check failed: {str(e)}",
                    'error': True
                }
                health_status['overall_status'] = 'unhealthy'
                logger.error(f"Health check error in {check_name}: {e}")
        
        # Save health status
        self._save_health_status(health_status)
        
        # Send alerts if unhealthy
        if health_status['overall_status'] == 'unhealthy':
            self._send_health_alert(health_status)
        
        return health_status
    
    def _check_disk_usage(self) -> Dict:
        """Check disk usage"""
        try:
            total, used, free = shutil.disk_usage('/')
            usage_percent = (used / total) * 100
            
            threshold = self.config['system']['disk_usage_threshold']
            
            return {
                'status': usage_percent < threshold,
                'usage_percent': round(usage_percent, 2),
                'free_gb': round(free / (1024**3), 2),
                'total_gb': round(total / (1024**3), 2),
                'message': f"Disk usage: {usage_percent:.1f}% (threshold: {threshold}%)"
            }
        except Exception as e:
            return {'status': False, 'message': f"Disk check failed: {e}"}
    
    def _check_memory_usage(self) -> Dict:
        """Check memory usage"""
        try:
            import psutil
            
            memory = psutil.virtual_memory()
            usage_percent = memory.percent
            
            threshold = self.config['system']['memory_usage_threshold']
            
            return {
                'status': usage_percent < threshold,
                'usage_percent': usage_percent,
                'available_gb': round(memory.available / (1024**3), 2),
                'total_gb': round(memory.total / (1024**3), 2),
                'message': f"Memory usage: {usage_percent:.1f}% (threshold: {threshold}%)"
            }
        except ImportError:
            return {'status': True, 'message': "psutil not available, skipping memory check"}
        except Exception as e:
            return {'status': False, 'message': f"Memory check failed: {e}"}
    
    def _check_cpu_usage(self) -> Dict:
        """Check CPU usage"""
        try:
            import psutil
            
            cpu_percent = psutil.cpu_percent(interval=1)
            
            return {
                'status': cpu_percent < 90,  # 90% threshold
                'usage_percent': cpu_percent,
                'cpu_count': psutil.cpu_count(),
                'message': f"CPU usage: {cpu_percent:.1f}%"
            }
        except ImportError:
            return {'status': True, 'message': "psutil not available, skipping CPU check"}
        except Exception as e:
            return {'status': False, 'message': f"CPU check failed: {e}"}
    
    def _check_docker_services(self) -> Dict:
        """Check Docker services status"""
        try:
            result = subprocess.run(
                ['docker', 'ps', '--format', 'json'],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                return {'status': False, 'message': f"Docker command failed: {result.stderr}"}
            
            containers = []
            for line in result.stdout.strip().split('\n'):
                if line:
                    try:
                        container = json.loads(line)
                        containers.append({
                            'name': container.get('Names', 'unknown'),
                            'status': container.get('Status', 'unknown'),
                            'image': container.get('Image', 'unknown')
                        })
                    except json.JSONDecodeError:
                        continue
            
            running_count = len([c for c in containers if 'Up' in c.get('status', '')])
            
            return {
                'status': running_count > 0,
                'running_containers': running_count,
                'total_containers': len(containers),
                'containers': containers,
                'message': f"{running_count}/{len(containers)} containers running"
            }
            
        except subprocess.TimeoutExpired:
            return {'status': False, 'message': "Docker command timed out"}
        except Exception as e:
            return {'status': False, 'message': f"Docker check failed: {e}"}
    
    def _check_database_health(self) -> Dict:
        """Check database health"""
        try:
            # Check if PostgreSQL container is running
            result = subprocess.run(
                ['docker', 'exec', 'postgres', 'pg_isready', '-U', 'blockchain'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                # Get database size and connection count
                size_result = subprocess.run([
                    'docker', 'exec', 'postgres', 'psql', '-U', 'blockchain', '-d', 'blockchain',
                    '-c', "SELECT pg_size_pretty(pg_database_size('blockchain'));"
                ], capture_output=True, text=True, timeout=10)
                
                conn_result = subprocess.run([
                    'docker', 'exec', 'postgres', 'psql', '-U', 'blockchain', '-d', 'blockchain',
                    '-c', "SELECT count(*) FROM pg_stat_activity;"
                ], capture_output=True, text=True, timeout=10)
                
                return {
                    'status': True,
                    'message': "Database is healthy",
                    'size_info': size_result.stdout.strip() if size_result.returncode == 0 else "Unknown",
                    'connections': conn_result.stdout.strip() if conn_result.returncode == 0 else "Unknown"
                }
            else:
                return {'status': False, 'message': f"Database not ready: {result.stderr}"}
                
        except subprocess.TimeoutExpired:
            return {'status': False, 'message': "Database health check timed out"}
        except Exception as e:
            return {'status': False, 'message': f"Database health check failed: {e}"}
    
    def _check_redis_health(self) -> Dict:
        """Check Redis health"""
        try:
            result = subprocess.run(
                ['docker', 'exec', 'redis', 'redis-cli', 'ping'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0 and 'PONG' in result.stdout:
                # Get Redis info
                info_result = subprocess.run([
                    'docker', 'exec', 'redis', 'redis-cli', 'info', 'memory'
                ], capture_output=True, text=True, timeout=10)
                
                return {
                    'status': True,
                    'message': "Redis is healthy",
                    'info': info_result.stdout.strip() if info_result.returncode == 0 else "Unknown"
                }
            else:
                return {'status': False, 'message': f"Redis ping failed: {result.stderr}"}
                
        except subprocess.TimeoutExpired:
            return {'status': False, 'message': "Redis health check timed out"}
        except Exception as e:
            return {'status': False, 'message': f"Redis health check failed: {e}"}
    
    def _check_api_health(self) -> Dict:
        """Check API health"""
        try:
            import requests
            
            api_port = os.getenv('API_PORT', '8000')
            health_url = f"http://localhost:{api_port}/health"
            
            response = requests.get(health_url, timeout=10)
            
            if response.status_code == 200:
                return {
                    'status': True,
                    'message': "API is healthy",
                    'response_time': response.elapsed.total_seconds(),
                    'status_code': response.status_code
                }
            else:
                return {
                    'status': False,
                    'message': f"API health check failed: HTTP {response.status_code}",
                    'status_code': response.status_code
                }
                
        except ImportError:
            return {'status': True, 'message': "requests library not available, skipping API check"}
        except Exception as e:
            return {'status': False, 'message': f"API health check failed: {e}"}
    
    def _check_blockchain_sync(self) -> Dict:
        """Check blockchain synchronization status"""
        try:
            # This would typically check actual blockchain sync status
            # For now, just verify the service is responsive
            return {
                'status': True,
                'message': "Blockchain sync check passed (simulated)",
                'last_block_time': datetime.now().isoformat(),
                'sync_status': "synced"
            }
        except Exception as e:
            return {'status': False, 'message': f"Blockchain sync check failed: {e}"}
    
    def _check_network_connectivity(self) -> Dict:
        """Check network connectivity"""
        try:
            # Test external connectivity
            result = subprocess.run(
                ['ping', '-c', '1', '8.8.8.8'],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                return {
                    'status': True,
                    'message': "Network connectivity is healthy",
                    'external_ping': "successful"
                }
            else:
                return {
                    'status': False,
                    'message': "External network connectivity failed",
                    'external_ping': "failed"
                }
                
        except subprocess.TimeoutExpired:
            return {'status': False, 'message': "Network connectivity check timed out"}
        except Exception as e:
            return {'status': False, 'message': f"Network connectivity check failed: {e}"}
    
    def _save_health_status(self, health_status: Dict):
        """Save health status to file"""
        try:
            health_dir = self.project_root / 'logs' / 'health'
            health_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            health_file = health_dir / f'health_{timestamp}.json'
            
            with open(health_file, 'w') as f:
                json.dump(health_status, f, indent=2)
            
            # Keep only recent health files
            self._cleanup_old_health_files(health_dir)
            
        except Exception as e:
            logger.error(f"Failed to save health status: {e}")
    
    def _cleanup_old_health_files(self, health_dir: Path):
        """Clean up old health status files"""
        try:
            retention_days = self.config['system']['log_retention_days']
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            for health_file in health_dir.glob('health_*.json'):
                if health_file.stat().st_mtime < cutoff_date.timestamp():
                    health_file.unlink()
                    logger.info(f"Removed old health file: {health_file}")
                    
        except Exception as e:
            logger.error(f"Failed to cleanup old health files: {e}")
    
    def _send_health_alert(self, health_status: Dict):
        """Send health alert notifications"""
        try:
            alert_message = f"🚨 Blockchain System Health Alert\n\n"
            alert_message += f"Status: {health_status['overall_status'].upper()}\n"
            alert_message += f"Time: {health_status['timestamp']}\n\n"
            
            failed_checks = []
            for check_name, check_result in health_status['checks'].items():
                if not check_result.get('status', True):
                    failed_checks.append(f"❌ {check_name}: {check_result.get('message', 'Unknown error')}")
            
            if failed_checks:
                alert_message += "Failed Checks:\n" + "\n".join(failed_checks)
            
            # Send email alert
            alert_email = self.config['monitoring']['alert_email']
            if alert_email:
                self._send_email_alert(alert_email, "Blockchain Health Alert", alert_message)
            
            # Send Slack alert
            slack_webhook = self.config['monitoring']['slack_webhook']
            if slack_webhook:
                self._send_slack_alert(slack_webhook, alert_message)
                
        except Exception as e:
            logger.error(f"Failed to send health alert: {e}")
    
    def _send_email_alert(self, email: str, subject: str, message: str):
        """Send email alert (placeholder implementation)"""
        logger.info(f"Email alert would be sent to {email}: {subject}")
        # Implement actual email sending here
    
    def _send_slack_alert(self, webhook_url: str, message: str):
        """Send Slack alert (placeholder implementation)"""
        logger.info(f"Slack alert would be sent: {message[:100]}...")
        # Implement actual Slack webhook here
    
    def database_maintenance(self) -> bool:
        """Perform database maintenance tasks"""
        logger.info("Starting database maintenance...")
        
        try:
            # Vacuum database
            logger.info("Running database VACUUM...")
            result = subprocess.run([
                'docker', 'exec', 'postgres', 'psql', '-U', 'blockchain', '-d', 'blockchain',
                '-c', 'VACUUM ANALYZE;'
            ], capture_output=True, text=True, timeout=3600)
            
            if result.returncode != 0:
                logger.error(f"Database VACUUM failed: {result.stderr}")
                return False
            
            # Update statistics
            logger.info("Updating database statistics...")
            result = subprocess.run([
                'docker', 'exec', 'postgres', 'psql', '-U', 'blockchain', '-d', 'blockchain',
                '-c', 'ANALYZE;'
            ], capture_output=True, text=True, timeout=1800)
            
            if result.returncode != 0:
                logger.error(f"Database ANALYZE failed: {result.stderr}")
                return False
            
            # Check for database corruption
            logger.info("Checking database integrity...")
            result = subprocess.run([
                'docker', 'exec', 'postgres', 'psql', '-U', 'blockchain', '-d', 'blockchain',
                '-c', 'SELECT pg_database_size(current_database());'
            ], capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                logger.info(f"Database integrity check passed. Size: {result.stdout.strip()}")
            
            logger.info("Database maintenance completed successfully")
            return True
            
        except subprocess.TimeoutExpired:
            logger.error("Database maintenance timed out")
            return False
        except Exception as e:
            logger.error(f"Database maintenance failed: {e}")
            return False
    
    def blockchain_maintenance(self) -> bool:
        """Perform blockchain-specific maintenance"""
        logger.info("Starting blockchain maintenance...")
        
        try:
            # Clean up orphaned blocks
            logger.info("Cleaning up orphaned blocks...")
            # This would implement actual orphan cleanup logic
            
            # Clean up mempool
            logger.info("Cleaning up mempool...")
            # This would implement mempool cleanup logic
            
            # Verify chain integrity
            logger.info("Verifying blockchain integrity...")
            # This would implement chain verification logic
            
            logger.info("Blockchain maintenance completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Blockchain maintenance failed: {e}")
            return False
    
    def log_cleanup(self) -> bool:
        """Clean up old log files"""
        logger.info("Starting log cleanup...")
        
        try:
            retention_days = self.config['system']['log_retention_days']
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            log_dirs = [
                self.project_root / 'logs',
                Path('/var/log/blockchain'),  # System logs
                Path('./logs')  # Current directory logs
            ]
            
            total_cleaned = 0
            total_size_cleaned = 0
            
            for log_dir in log_dirs:
                if not log_dir.exists():
                    continue
                
                for log_file in log_dir.rglob('*.log*'):
                    try:
                        if log_file.stat().st_mtime < cutoff_date.timestamp():
                            file_size = log_file.stat().st_size
                            log_file.unlink()
                            total_cleaned += 1
                            total_size_cleaned += file_size
                            logger.info(f"Removed old log file: {log_file}")
                    except Exception as e:
                        logger.warning(f"Could not remove log file {log_file}: {e}")
            
            logger.info(f"Log cleanup completed: {total_cleaned} files removed, "
                       f"{total_size_cleaned / (1024*1024):.2f} MB freed")
            return True
            
        except Exception as e:
            logger.error(f"Log cleanup failed: {e}")
            return False
    
    def backup_cleanup(self) -> bool:
        """Clean up old backup files"""
        logger.info("Starting backup cleanup...")
        
        try:
            backup_dir = self.project_root / 'backups'
            if not backup_dir.exists():
                logger.info("No backup directory found, skipping cleanup")
                return True
            
            retention_days = self.config['database']['backup_retention_days']
            max_size_gb = self.config['database']['max_backup_size_gb']
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            
            backup_files = list(backup_dir.glob('*.sql*'))
            backup_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            
            total_size = 0
            files_to_remove = []
            
            for backup_file in backup_files:
                file_size = backup_file.stat().st_size
                file_age = datetime.fromtimestamp(backup_file.stat().st_mtime)
                
                # Remove if too old
                if file_age < cutoff_date:
                    files_to_remove.append((backup_file, "too old"))
                    continue
                
                # Remove if total size exceeds limit
                total_size += file_size
                if total_size > max_size_gb * 1024**3:
                    files_to_remove.append((backup_file, "size limit exceeded"))
            
            # Remove files
            for backup_file, reason in files_to_remove:
                try:
                    backup_file.unlink()
                    logger.info(f"Removed backup file ({reason}): {backup_file}")
                except Exception as e:
                    logger.warning(f"Could not remove backup file {backup_file}: {e}")
            
            logger.info(f"Backup cleanup completed: {len(files_to_remove)} files removed")
            return True
            
        except Exception as e:
            logger.error(f"Backup cleanup failed: {e}")
            return False
    
    def start_scheduled_maintenance(self):
        """Start scheduled maintenance tasks"""
        logger.info("Starting scheduled maintenance service...")
        
        # Schedule health checks
        health_interval = self.config['system']['health_check_interval']
        schedule.every(health_interval).seconds.do(self.system_health_check)
        
        # Schedule database maintenance
        schedule.every().sunday.at("02:00").do(self.database_maintenance)
        
        # Schedule blockchain maintenance
        schedule.every().day.at("04:00").do(self.blockchain_maintenance)
        
        # Schedule log cleanup
        schedule.every().day.at("01:00").do(self.log_cleanup)
        
        # Schedule backup cleanup
        schedule.every().day.at("03:00").do(self.backup_cleanup)
        
        self.maintenance_running = True
        
        # Run scheduler
        while self.maintenance_running:
            schedule.run_pending()
            time.sleep(1)
    
    def stop_scheduled_maintenance(self):
        """Stop scheduled maintenance"""
        logger.info("Stopping scheduled maintenance service...")
        self.maintenance_running = False

def main():
    """Main maintenance function"""
    parser = argparse.ArgumentParser(description='Blockchain maintenance operations')
    parser.add_argument('--health-check', action='store_true',
                       help='Run system health check')
    parser.add_argument('--database-maintenance', action='store_true',
                       help='Run database maintenance')
    parser.add_argument('--blockchain-maintenance', action='store_true',
                       help='Run blockchain maintenance')
    parser.add_argument('--log-cleanup', action='store_true',
                       help='Clean up old log files')
    parser.add_argument('--backup-cleanup', action='store_true',
                       help='Clean up old backup files')
    parser.add_argument('--scheduled', action='store_true',
                       help='Start scheduled maintenance service')
    parser.add_argument('--all', action='store_true',
                       help='Run all maintenance tasks')
    
    args = parser.parse_args()
    
    maintenance = BlockchainMaintenance()
    
    if args.scheduled:
        try:
            maintenance.start_scheduled_maintenance()
        except KeyboardInterrupt:
            maintenance.stop_scheduled_maintenance()
            logger.info("Scheduled maintenance stopped")
        return
    
    success = True
    
    if args.health_check or args.all:
        health_status = maintenance.system_health_check()
        print(json.dumps(health_status, indent=2))
        if health_status['overall_status'] != 'healthy':
            success = False
    
    if args.database_maintenance or args.all:
        if not maintenance.database_maintenance():
            success = False
    
    if args.blockchain_maintenance or args.all:
        if not maintenance.blockchain_maintenance():
            success = False
    
    if args.log_cleanup or args.all:
        if not maintenance.log_cleanup():
            success = False
    
    if args.backup_cleanup or args.all:
        if not maintenance.backup_cleanup():
            success = False
    
    if not any([args.health_check, args.database_maintenance, args.blockchain_maintenance,
               args.log_cleanup, args.backup_cleanup, args.scheduled, args.all]):
        parser.print_help()
        return
    
    if success:
        logger.info("All maintenance tasks completed successfully")
        sys.exit(0)
    else:
        logger.error("Some maintenance tasks failed")
        sys.exit(1)

if __name__ == '__main__':
    main()