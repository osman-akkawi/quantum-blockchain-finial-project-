import os
import time
import json
import shutil
import tarfile
import subprocess
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import boto3
from cryptography.fernet import Fernet
import hashlib
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class BackupManager:
    """Comprehensive backup and recovery system"""
    
    def __init__(self, config):
        self.config = config
        self.backup_dir = Path(config.get('BACKUP_DIR', '/opt/backups'))
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Encryption
        self.encryption_key = config.get('BACKUP_ENCRYPTION_KEY')
        if self.encryption_key:
            self.cipher = Fernet(self.encryption_key.encode())
        else:
            self.cipher = None
        
        # S3 configuration
        self.s3_enabled = config.get('S3_BACKUP_ENABLED', False)
        if self.s3_enabled:
            self.s3_client = boto3.client('s3')
            self.s3_bucket = config.get('S3_BACKUP_BUCKET')
        
        # Retention policy
        self.retention_days = config.get('BACKUP_RETENTION_DAYS', 30)
        self.backup_types = ['full', 'incremental', 'differential']
    
    def create_backup(self, backup_type: str = 'full') -> Dict[str, Any]:
        """Create a backup"""
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        backup_name = f"blockchain_backup_{backup_type}_{timestamp}"
        backup_path = self.backup_dir / backup_name
        backup_path.mkdir(parents=True, exist_ok=True)
        
        backup_info = {
            'name': backup_name,
            'type': backup_type,
            'timestamp': timestamp,
            'status': 'in_progress',
            'components': {}
        }
        
        try:
            # Backup database
            logger.info("Backing up database...")
            db_backup = self._backup_database(backup_path)
            backup_info['components']['database'] = db_backup
            
            # Backup blockchain data
            logger.info("Backing up blockchain data...")
            blockchain_backup = self._backup_blockchain_data(backup_path)
            backup_info['components']['blockchain'] = blockchain_backup
            
            # Backup configuration
            logger.info("Backing up configuration...")
            config_backup = self._backup_configuration(backup_path)
            backup_info['components']['configuration'] = config_backup
            
            # Backup logs (optional)
            if self.config.get('BACKUP_LOGS', False):
                logger.info("Backing up logs...")
                logs_backup = self._backup_logs(backup_path)
                backup_info['components']['logs'] = logs_backup
            
            # Create manifest
            manifest = self._create_manifest(backup_info)
            manifest_path = backup_path / 'manifest.json'
            manifest_path.write_text(json.dumps(manifest, indent=2))
            
            # Compress backup
            logger.info("Compressing backup...")
            archive_path = self._compress_backup(backup_path)
            
            # Encrypt if enabled
            if self.cipher:
                logger.info("Encrypting backup...")
                encrypted_path = self._encrypt_backup(archive_path)
                archive_path.unlink()  # Remove unencrypted
                archive_path = encrypted_path
            
            # Upload to S3 if enabled
            if self.s3_enabled:
                logger.info("Uploading to S3...")
                self._upload_to_s3(archive_path)
            
            # Clean up temporary directory
            shutil.rmtree(backup_path)
            
            backup_info['status'] = 'completed'
            backup_info['size'] = archive_path.stat().st_size
            backup_info['path'] = str(archive_path)
            
            # Update backup catalog
            self._update_backup_catalog(backup_info)
            
            logger.info(f"Backup completed: {backup_name}")
            return backup_info
            
        except Exception as e:
            backup_info['status'] = 'failed'
            backup_info['error'] = str(e)
            logger.error(f"Backup failed: {e}")
            
            # Clean up
            if backup_path.exists():
                shutil.rmtree(backup_path)
            
            return backup_info
    
    def _backup_database(self, backup_path: Path) -> Dict[str, Any]:
        """Backup database"""
        db_backup_file = backup_path / 'database.sql.gz'
        
        # PostgreSQL backup command
        cmd = [
            'pg_dump',
            '-h', self.config.get('DB_HOST'),
            '-p', str(self.config.get('DB_PORT')),
            '-U', self.config.get('DB_USER'),
            '-d', self.config.get('DB_NAME'),
            '--no-password',
            '--clean',
            '--if-exists',
            '--create',
            '--format=custom',
            '--file', str(db_backup_file)
        ]
        
        # Set PGPASSWORD environment variable
        env = os.environ.copy()
        env['PGPASSWORD'] = self.config.get('DB_PASSWORD')
        
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise Exception(f"Database backup failed: {result.stderr}")
        
        return {
            'file': 'database.sql.gz',
            'size': db_backup_file.stat().st_size,
            'checksum': self._calculate_checksum(db_backup_file)
        }
    
    def _backup_blockchain_data(self, backup_path: Path) -> Dict[str, Any]:
        """Backup blockchain data files"""
        data_dir = Path(self.config.get('DATA_DIR', './data'))
        blockchain_backup_dir = backup_path / 'blockchain_data'
        
        # Copy blockchain data
        shutil.copytree(data_dir, blockchain_backup_dir, dirs_exist_ok=True)
        
        # Calculate total size
        total_size = sum(f.stat().st_size for f in blockchain_backup_dir.rglob('*') if f.is_file())
        
        return {
            'directory': 'blockchain_data',
            'size': total_size,
            'file_count': len(list(blockchain_backup_dir.rglob('*')))
        }
    
    def _backup_configuration(self, backup_path: Path) -> Dict[str, Any]:
        """Backup configuration files"""
        config_backup_dir = backup_path / 'config'
        config_backup_dir.mkdir(exist_ok=True)
        
        # List of configuration files to backup
        config_files = [
            '.env',
            '.env.production',
            'config.py',
            'docker-compose.yml',
            'docker-compose.prod.yml',
            'nginx.conf'
        ]
        
        backed_up = []
        for config_file in config_files:
            src = Path(config_file)
            if src.exists():
                dst = config_backup_dir / config_file
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                backed_up.append(config_file)
        
        return {
            'directory': 'config',
            'files': backed_up,
            'count': len(backed_up)
        }
    
    def _backup_logs(self, backup_path: Path) -> Dict[str, Any]:
        """Backup recent logs"""
        logs_dir = Path(self.config.get('LOG_DIR', './logs'))
        logs_backup_dir = backup_path / 'logs'
        logs_backup_dir.mkdir(exist_ok=True)
        
        # Only backup recent logs (last 7 days)
        cutoff_time = time.time() - (7 * 86400)
        backed_up = []
        
        for log_file in logs_dir.glob('*.log*'):
            if log_file.stat().st_mtime > cutoff_time:
                shutil.copy2(log_file, logs_backup_dir / log_file.name)
                backed_up.append(log_file.name)
        
        return {
            'directory': 'logs',
            'files': backed_up,
            'count': len(backed_up)
        }
    
    def _create_manifest(self, backup_info: Dict[str, Any]) -> Dict[str, Any]:
        """Create backup manifest"""
        manifest = {
            'version': '1.0',
            'created_at': datetime.utcnow().isoformat(),
            'backup_info': backup_info,
            'system_info': {
                'hostname': os.uname().nodename,
                'platform': os.uname().sysname,
                'architecture': os.uname().machine,
                'python_version': sys.version
            },
            'blockchain_info': {
                'version': '2.0.0',
                'network': self.config.get('NETWORK', 'mainnet')
            }
        }
        
        return manifest
    
    def _compress_backup(self, backup_path: Path) -> Path:
        """Compress backup directory"""
        archive_path = backup_path.with_suffix('.tar.gz')
        
        with tarfile.open(archive_path, 'w:gz') as tar:
            tar.add(backup_path, arcname=backup_path.name)
        
        return archive_path
    
    def _encrypt_backup(self, archive_path: Path) -> Path:
        """Encrypt backup archive"""
        encrypted_path = archive_path.with_suffix('.enc')
        
        with open(archive_path, 'rb') as f:
            data = f.read()
        
        encrypted_data = self.cipher.encrypt(data)
        
        with open(encrypted_path, 'wb') as f:
            f.write(encrypted_data)
        
        return encrypted_path
    
    def _upload_to_s3(self, file_path: Path):
        """Upload backup to S3"""
        key = f"backups/{file_path.name}"
        
        self.s3_client.upload_file(
            str(file_path),
            self.s3_bucket,
            key,
            ExtraArgs={
                'ServerSideEncryption': 'AES256',
                'StorageClass': 'STANDARD_IA'
            }
        )
    
    def _calculate_checksum(self, file_path: Path) -> str:
        """Calculate file checksum"""
        sha256_hash = hashlib.sha256()
        
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        return sha256_hash.hexdigest()
    
    def _update_backup_catalog(self, backup_info: Dict[str, Any]):
        """Update backup catalog"""
        catalog_path = self.backup_dir / 'backup_catalog.json'
        
        if catalog_path.exists():
            catalog = json.loads(catalog_path.read_text())
        else:
            catalog = {'backups': []}
        
        catalog['backups'].append(backup_info)
        catalog['last_updated'] = datetime.utcnow().isoformat()
        
        catalog_path.write_text(json.dumps(catalog, indent=2))
    
    def restore_backup(self, backup_name: str, components: List[str] = None) -> Dict[str, Any]:
        """Restore from backup"""
        restore_info = {
            'backup_name': backup_name,
            'status': 'in_progress',
            'components': {}
        }
        
        try:
            # Find backup
            backup_path = self._find_backup(backup_name)
            if not backup_path:
                raise Exception(f"Backup not found: {backup_name}")
            
            # Create restore directory
            restore_dir = self.backup_dir / f"restore_{int(time.time())}"
            restore_dir.mkdir(exist_ok=True)
            
            # Decrypt if needed
            if backup_path.suffix == '.enc':
                logger.info("Decrypting backup...")
                backup_path = self._decrypt_backup(backup_path, restore_dir)
            
            # Extract backup
            logger.info("Extracting backup...")
            self._extract_backup(backup_path, restore_dir)
            
            # Read manifest
            manifest_path = restore_dir / backup_name / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            
            # Restore components
            if not components:
                components = list(manifest['backup_info']['components'].keys())
            
            for component in components:
                if component == 'database':
                    logger.info("Restoring database...")
                    self._restore_database(restore_dir / backup_name)
                    restore_info['components']['database'] = 'restored'
                
                elif component == 'blockchain_data':
                    logger.info("Restoring blockchain data...")
                    self._restore_blockchain_data(restore_dir / backup_name)
                    restore_info['components']['blockchain_data'] = 'restored'
                
                elif component == 'configuration':
                    logger.info("Restoring configuration...")
                    self._restore_configuration(restore_dir / backup_name)
                    restore_info['components']['configuration'] = 'restored'
            
            # Clean up
            shutil.rmtree(restore_dir)
            
            restore_info['status'] = 'completed'
            logger.info(f"Restore completed: {backup_name}")
            
            return restore_info
            
        except Exception as e:
            restore_info['status'] = 'failed'
            restore_info['error'] = str(e)
            logger.error(f"Restore failed: {e}")
            return restore_info
    
    def _find_backup(self, backup_name: str) -> Optional[Path]:
        """Find backup file"""
        # Check local backups
        for ext in ['.tar.gz', '.tar.gz.enc']:
            backup_path = self.backup_dir / f"{backup_name}{ext}"
            if backup_path.exists():
                return backup_path
        
        # Check S3 if enabled
        if self.s3_enabled:
            # Download from S3
            for ext in ['.tar.gz', '.tar.gz.enc']:
                key = f"backups/{backup_name}{ext}"
                local_path = self.backup_dir / f"{backup_name}{ext}"
                
                try:
                    self.s3_client.download_file(
                        self.s3_bucket,
                        key,
                        str(local_path)
                    )
                    return local_path
                except:
                    continue
        
        return None
    
    def _decrypt_backup(self, encrypted_path: Path, output_dir: Path) -> Path:
        """Decrypt backup"""
        decrypted_path = output_dir / encrypted_path.stem
        
        with open(encrypted_path, 'rb') as f:
            encrypted_data = f.read()
        
        decrypted_data = self.cipher.decrypt(encrypted_data)
        
        with open(decrypted_path, 'wb') as f:
            f.write(decrypted_data)
        
        return decrypted_path
    
    def _extract_backup(self, archive_path: Path, output_dir: Path):
        """Extract backup archive"""
        with tarfile.open(archive_path, 'r:gz') as tar:
            tar.extractall(output_dir)
    
    def _restore_database(self, backup_dir: Path):
        """Restore database from backup"""
        db_backup_file = backup_dir / 'database.sql.gz'
        
        if not db_backup_file.exists():
            raise Exception("Database backup file not found")
        
        # PostgreSQL restore command
        cmd = [
            'pg_restore',
            '-h', self.config.get('DB_HOST'),
            '-p', str(self.config.get('DB_PORT')),
            '-U', self.config.get('DB_USER'),
            '-d', self.config.get('DB_NAME'),
            '--no-password',
            '--clean',
            '--if-exists',
            '--create',
            str(db_backup_file)
        ]
        
        # Set PGPASSWORD environment variable
        env = os.environ.copy()
        env['PGPASSWORD'] = self.config.get('DB_PASSWORD')
        
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise Exception(f"Database restore failed: {result.stderr}")
    
    def _restore_blockchain_data(self, backup_dir: Path):
        """Restore blockchain data"""
        blockchain_backup_dir = backup_dir / 'blockchain_data'
        data_dir = Path(self.config.get('DATA_DIR', './data'))
        
        if not blockchain_backup_dir.exists():
            raise Exception("Blockchain data backup not found")
        
        # Backup current data
        if data_dir.exists():
            backup_current = data_dir.with_suffix('.backup')
            shutil.move(data_dir, backup_current)
        
        # Restore data
        shutil.copytree(blockchain_backup_dir, data_dir)
    
    def _restore_configuration(self, backup_dir: Path):
        """Restore configuration files"""
        config_backup_dir = backup_dir / 'config'
        
        if not config_backup_dir.exists():
            raise Exception("Configuration backup not found")
        
        # Restore each config file
        for config_file in config_backup_dir.iterdir():
            if config_file.is_file():
                # Backup current file
                dst = Path(config_file.name)
                if dst.exists():
                    backup = dst.with_suffix('.backup')
                    shutil.copy2(dst, backup)
                
                # Restore file
                shutil.copy2(config_file, dst)
    
    def cleanup_old_backups(self):
        """Clean up old backups based on retention policy"""
        cutoff_time = time.time() - (self.retention_days * 86400)
        
        # Clean local backups
        for backup_file in self.backup_dir.glob('blockchain_backup_*.tar.gz*'):
            if backup_file.stat().st_mtime < cutoff_time:
                logger.info(f"Removing old backup: {backup_file.name}")
                backup_file.unlink()
        
        # Clean S3 backups if enabled
        if self.s3_enabled:
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix='backups/'
            )
            
            if 'Contents' in response:
                for obj in response['Contents']:
                    if obj['LastModified'].timestamp() < cutoff_time:
                        logger.info(f"Removing old S3 backup: {obj['Key']}")
                        self.s3_client.delete_object(
                            Bucket=self.s3_bucket,
                            Key=obj['Key']
                        )