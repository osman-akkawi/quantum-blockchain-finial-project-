import logging
import logging.handlers
import os
from datetime import datetime
from config import Config

def setup_logging():
    """Setup production-ready logging configuration"""
    
    # Create logs directory if it doesn't exist
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO if Config.ENV == 'production' else logging.DEBUG)
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    )
    
    simple_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO if Config.ENV == 'production' else logging.DEBUG)
    console_handler.setFormatter(simple_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler for general logs
    general_log_file = os.path.join(log_dir, 'blockchain.log')
    file_handler = logging.handlers.RotatingFileHandler(
        general_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(file_handler)
    
    # Error log file
    error_log_file = os.path.join(log_dir, 'errors.log')
    error_handler = logging.handlers.RotatingFileHandler(
        error_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(error_handler)
    
    # Security log file
    security_log_file = os.path.join(log_dir, 'security.log')
    security_handler = logging.handlers.RotatingFileHandler(
        security_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=10  # Keep more security logs
    )
    security_handler.setLevel(logging.WARNING)
    security_handler.setFormatter(detailed_formatter)
    
    # Create security logger
    security_logger = logging.getLogger('security')
    security_logger.addHandler(security_handler)
    security_logger.setLevel(logging.WARNING)
    security_logger.propagate = False
    
    # Performance log file
    performance_log_file = os.path.join(log_dir, 'performance.log')
    performance_handler = logging.handlers.RotatingFileHandler(
        performance_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=3
    )
    performance_handler.setLevel(logging.INFO)
    performance_handler.setFormatter(detailed_formatter)
    
    # Create performance logger
    performance_logger = logging.getLogger('performance')
    performance_logger.addHandler(performance_handler)
    performance_logger.setLevel(logging.INFO)
    performance_logger.propagate = False
    
    # Audit log file
    audit_log_file = os.path.join(log_dir, 'audit.log')
    audit_handler = logging.handlers.RotatingFileHandler(
        audit_log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=10  # Keep more audit logs
    )
    audit_handler.setLevel(logging.INFO)
    audit_handler.setFormatter(detailed_formatter)
    
    # Create audit logger
    audit_logger = logging.getLogger('audit')
    audit_logger.addHandler(audit_handler)
    audit_logger.setLevel(logging.INFO)
    audit_logger.propagate = False
    
    # Suppress noisy third-party loggers in production
    if Config.ENV == 'production':
        logging.getLogger('urllib3').setLevel(logging.WARNING)
        logging.getLogger('requests').setLevel(logging.WARNING)
        logging.getLogger('werkzeug').setLevel(logging.WARNING)
    
    logging.info(f"Logging configured for {Config.ENV} environment")
    logging.info(f"Log files location: {log_dir}")

def get_security_logger():
    """Get security logger instance"""
    return logging.getLogger('security')

def get_performance_logger():
    """Get performance logger instance"""
    return logging.getLogger('performance')

def get_audit_logger():
    """Get audit logger instance"""
    return logging.getLogger('audit')

def log_security_event(event_type: str, details: dict, severity: str = 'WARNING'):
    """Log security events with structured format"""
    security_logger = get_security_logger()
    
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'event_type': event_type,
        'severity': severity,
        'details': details
    }
    
    if severity == 'CRITICAL':
        security_logger.critical(f"SECURITY: {log_entry}")
    elif severity == 'ERROR':
        security_logger.error(f"SECURITY: {log_entry}")
    else:
        security_logger.warning(f"SECURITY: {log_entry}")

def log_audit_event(action: str, user: str, resource: str, result: str, details: dict = None):
    """Log audit events with structured format"""
    audit_logger = get_audit_logger()
    
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'action': action,
        'user': user,
        'resource': resource,
        'result': result,
        'details': details or {}
    }
    
    audit_logger.info(f"AUDIT: {log_entry}")

def log_performance_metric(metric_name: str, value: float, unit: str, details: dict = None):
    """Log performance metrics"""
    performance_logger = get_performance_logger()
    
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'metric': metric_name,
        'value': value,
        'unit': unit,
        'details': details or {}
    }
    
    performance_logger.info(f"PERFORMANCE: {log_entry}")