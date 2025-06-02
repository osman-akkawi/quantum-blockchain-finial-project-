# Blockchain Application - Production Ready

A secure, scalable blockchain implementation with enhanced mining algorithms, comprehensive security features, and production-ready deployment configurations.

## 🚀 Features

### Core Blockchain Features
- **ASIC-Resistant Mining**: Memory-hard proof-of-work using Scrypt
- **Progressive Difficulty Adjustment**: Dynamic difficulty scaling
- **Consensus Engine**: Robust blockchain validation and fork resolution
- **P2P Network**: Distributed peer-to-peer communication
- **Transaction Mempool**: Efficient transaction management
- **Wallet System**: Secure wallet creation and management

### Security Features
- **JWT Authentication**: Secure API access with token-based auth
- **Rate Limiting**: Protection against abuse and DDoS
- **Input Validation**: Comprehensive data sanitization
- **Security Headers**: CORS, CSP, HSTS, and more
- **Audit Logging**: Complete security event tracking
- **SSL/TLS Support**: End-to-end encryption

### Production Features
- **Health Monitoring**: Comprehensive system health checks
- **Metrics Collection**: Performance and system metrics
- **Database Pooling**: Optimized database connections
- **Error Handling**: Robust error management and logging
- **Docker Support**: Containerized deployment
- **Load Balancing**: Nginx reverse proxy with SSL termination

## 📋 Prerequisites

### System Requirements
- **OS**: Linux (Ubuntu 20.04+ recommended) or Windows with WSL2
- **Memory**: Minimum 4GB RAM (8GB+ recommended)
- **Storage**: 20GB+ available space
- **CPU**: 2+ cores recommended

### Software Dependencies
- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **OpenSSL**: For SSL certificate generation
- **curl**: For health checks and testing

## 🛠️ Installation

### 1. Clone Repository
```bash
git clone <repository-url>
cd blockchain-app
```

### 2. Environment Configuration
```bash
# Copy production environment template
cp .env.production .env

# Edit environment variables (CRITICAL - Change all default passwords!)
nano .env
```

### 3. SSL Certificates

#### Option A: Self-Signed (Development/Testing)
```bash
mkdir -p certs
openssl req -x509 -newkey rsa:4096 -keyout certs/key.pem -out certs/cert.pem \
    -days 365 -nodes -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
chmod 600 certs/key.pem
chmod 644 certs/cert.pem
```

#### Option B: Let's Encrypt (Production)
```bash
# Install certbot
sudo apt-get install certbot

# Generate certificates
sudo certbot certonly --standalone -d yourdomain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem certs/cert.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem certs/key.pem
sudo chown $USER:$USER certs/*.pem
chmod 600 certs/key.pem
```

### 4. Deploy Application
```bash
# Make deployment script executable
chmod +x deploy.sh

# Run production deployment
./deploy.sh
```

## 🔧 Configuration

### Critical Environment Variables

| Variable | Description | Example |
|----------|-------------|----------|
| `JWT_SECRET` | JWT signing secret (32+ chars) | `your-super-secure-jwt-secret-key` |
| `DB_PASSWORD` | PostgreSQL password | `secure-db-password-123` |
| `REDIS_PASSWORD` | Redis password | `secure-redis-password-456` |
| `ADMIN_PASSWORD` | Admin user password | `secure-admin-password-789` |
| `CORS_ORIGINS` | Allowed CORS origins | `https://yourdomain.com` |

### Security Configuration

| Variable | Description | Default |
|----------|-------------|----------|
| `ENABLE_HTTPS` | Enable HTTPS | `true` |
| `SESSION_TIMEOUT` | Session timeout (seconds) | `3600` |
| `MAX_LOGIN_ATTEMPTS` | Max failed login attempts | `5` |
| `LOCKOUT_DURATION` | Account lockout duration | `900` |
| `RATE_LIMIT_PER_MINUTE` | API rate limit | `60` |

### Blockchain Configuration

| Variable | Description | Default |
|----------|-------------|----------|
| `MINING_REWARD` | Block mining reward | `50` |
| `BLOCK_TIME` | Target block time (seconds) | `600` |
| `DIFFICULTY_ADJUSTMENT_INTERVAL` | Blocks between difficulty adjustment | `2016` |
| `MAX_BLOCK_SIZE` | Maximum block size (bytes) | `1048576` |
| `MEMPOOL_MAX_SIZE` | Maximum mempool transactions | `10000` |

## 🚀 Deployment

### Production Deployment

1. **Prepare Environment**
   ```bash
   # Ensure all prerequisites are installed
   ./deploy.sh --check-only
   ```

2. **Deploy Application**
   ```bash
   # Full production deployment
   ./deploy.sh
   ```

3. **Verify Deployment**
   ```bash
   # Check service status
   docker-compose -f docker-compose.prod.yml ps
   
   # Test health endpoint
   curl -k https://localhost/health
   ```

### Manual Deployment Steps

If you prefer manual deployment:

```bash
# 1. Build and start services
docker-compose -f docker-compose.prod.yml up -d --build

# 2. Check logs
docker-compose -f docker-compose.prod.yml logs -f

# 3. Test connectivity
curl -k https://localhost/health
```

## 📊 Monitoring

### Health Checks

- **Application Health**: `GET /health`
- **Database Status**: Included in health response
- **Redis Status**: Included in health response
- **System Resources**: CPU, memory, disk usage

### Logs

Logs are stored in the `./logs` directory:

- `blockchain.log`: General application logs
- `errors.log`: Error logs
- `security.log`: Security events
- `audit.log`: User actions and API calls
- `performance.log`: Performance metrics

### Metrics

Metrics are available at:
- Prometheus format: `GET /metrics`
- JSON format: `GET /api/metrics`

## 🔒 Security

### Security Features

1. **Authentication & Authorization**
   - JWT-based authentication
   - Role-based access control
   - Session management

2. **Network Security**
   - HTTPS/TLS encryption
   - CORS protection
   - Rate limiting
   - DDoS protection

3. **Data Protection**
   - Input validation and sanitization
   - SQL injection prevention
   - XSS protection
   - CSRF protection

4. **Infrastructure Security**
   - Container security
   - Non-root user execution
   - Resource limits
   - Security headers

### Security Best Practices

1. **Change Default Passwords**
   ```bash
   # Generate secure passwords
   openssl rand -base64 32  # For JWT_SECRET
   openssl rand -base64 24  # For other passwords
   ```

2. **Regular Updates**
   ```bash
   # Update dependencies
   pip install --upgrade -r requirements.txt
   
   # Update Docker images
   docker-compose pull
   ```

3. **Monitor Security Logs**
   ```bash
   # Watch security events
   tail -f logs/security.log
   
   # Check for failed login attempts
   grep "LOGIN_FAILURE" logs/security.log
   ```

4. **SSL Certificate Renewal**
   ```bash
   # Check certificate expiration
   openssl x509 -enddate -noout -in certs/cert.pem
   
   # Renew Let's Encrypt certificates
   sudo certbot renew
   ```

## 🔧 API Documentation

### Authentication

```bash
# Login to get JWT token
curl -X POST https://localhost/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your-password"}'

# Use token in subsequent requests
curl -H "Authorization: Bearer <token>" https://localhost/api/blockchain/info
```

### Core Endpoints

| Endpoint | Method | Description | Auth Required |
|----------|--------|-------------|---------------|
| `/health` | GET | System health check | No |
| `/api/auth/login` | POST | User authentication | No |
| `/api/blockchain/info` | GET | Blockchain information | No |
| `/api/blocks` | GET | Get blocks with pagination | No |
| `/api/wallet/create` | POST | Create new wallet | Yes |
| `/api/transactions/send` | POST | Send transaction | Yes |
| `/api/mining/start` | POST | Start mining | Yes |
| `/api/mining/stop` | POST | Stop mining | Yes |

### Example API Calls

```bash
# Get blockchain info
curl https://localhost/api/blockchain/info

# Get recent blocks
curl https://localhost/api/blocks?limit=10

# Send transaction (requires auth)
curl -X POST https://localhost/api/transactions/send \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "from_address": "sender_address",
    "to_address": "recipient_address",
    "amount": 10.5,
    "private_key": "sender_private_key"
  }'
```

## 🛠️ Maintenance

### Backup

```bash
# Manual backup
mkdir -p backups
timestamp=$(date +%Y%m%d_%H%M%S)

# Backup database
docker-compose -f docker-compose.prod.yml exec postgres pg_dump \
  -U blockchain_user blockchain_prod > backups/db_backup_$timestamp.sql

# Backup application data
tar -czf backups/data_backup_$timestamp.tar.gz data/
```

### Updates

```bash
# Update application
git pull origin main
./deploy.sh

# Update dependencies only
docker-compose -f docker-compose.prod.yml build --no-cache
docker-compose -f docker-compose.prod.yml up -d
```

### Troubleshooting

```bash
# Check service status
docker-compose -f docker-compose.prod.yml ps

# View logs
docker-compose -f docker-compose.prod.yml logs -f [service_name]

# Restart services
docker-compose -f docker-compose.prod.yml restart

# Check resource usage
docker stats

# Test database connection
docker-compose -f docker-compose.prod.yml exec postgres \
  psql -U blockchain_user -d blockchain_prod -c "SELECT version();"
```

## 📈 Performance Tuning

### Database Optimization

```sql
-- Connect to database
psql -U blockchain_user -d blockchain_prod

-- Check database size
SELECT pg_size_pretty(pg_database_size('blockchain_prod'));

-- Analyze query performance
EXPLAIN ANALYZE SELECT * FROM blocks ORDER BY height DESC LIMIT 10;

-- Update statistics
ANALYZE;
```

### Application Tuning

1. **Adjust worker processes** in `docker-compose.prod.yml`
2. **Tune database connection pool** via `DB_POOL_SIZE`
3. **Configure Redis memory** via Redis configuration
4. **Adjust rate limits** based on usage patterns

## 🧪 Testing

### Run Tests

```bash
# Install test dependencies
pip install pytest pytest-cov pytest-mock

# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest test_enhanced_mining_integration.py
```

### Load Testing

```bash
# Install Apache Bench
sudo apt-get install apache2-utils

# Test API endpoints
ab -n 1000 -c 10 https://localhost/api/blockchain/info

# Test with authentication
ab -n 100 -c 5 -H "Authorization: Bearer <token>" \
   https://localhost/api/blocks
```

## 📝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For support and questions:

1. Check the troubleshooting section
2. Review logs in `./logs/` directory
3. Open an issue on GitHub
4. Contact the development team

## 🔄 Changelog

### Version 2.0.0 (Production Ready)
- ✅ Enhanced security with JWT authentication
- ✅ Comprehensive input validation
- ✅ Production-ready Docker configuration
- ✅ SSL/TLS support with Nginx
- ✅ Health monitoring and metrics
- ✅ Audit logging and security events
- ✅ Rate limiting and DDoS protection
- ✅ Database connection pooling
- ✅ Automated deployment script
- ✅ Comprehensive documentation

### Version 1.0.0 (Initial Release)
- Basic blockchain functionality
- ASIC-resistant mining
- P2P network
- Wallet system
- REST API