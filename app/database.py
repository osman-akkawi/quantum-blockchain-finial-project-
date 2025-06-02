import os
import time
import json
import threading
import logging
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager
import psycopg2
import psycopg2.pool
import psycopg2.extras
import sqlite3
from config import Config

logger = logging.getLogger(__name__)

# Ensure data directory exists at module level
os.makedirs(Config.DATA_DIR, exist_ok=True)

class DatabaseManager:
    """Enhanced database manager with connection pooling and resilience"""
    
    def __init__(self):
        self.pool = None
        self.engine = Config.DB_ENGINE
        self.connection_lock = threading.RLock()
        self.is_connected = False
        self.retry_count = 0
        self.max_retries = 5
        self.retry_delay = 1
        self.connection = None  # Add this line - fixed the attribute error
        
        self._setup_connection()
    
    def _setup_connection(self):
        """Setup database connection with retry logic"""
        while self.retry_count < self.max_retries:
            try:
                if self.engine == 'postgres':
                    self._setup_postgres()
                else:
                    self._setup_sqlite()
                
                self._initialize_tables()
                self.is_connected = True
                logger.info(f"Database connected successfully ({self.engine})")
                return
                
            except Exception as e:
                self.retry_count += 1
                logger.error(f"Database connection attempt {self.retry_count} failed: {str(e)}")
                
                if self.retry_count >= self.max_retries:
                    logger.error("Max retries reached, falling back to SQLite")
                    self.engine = 'sqlite'
                    self._setup_sqlite()
                    self._initialize_tables()
                    self.is_connected = True
                    return
                
                time.sleep(self.retry_delay * self.retry_count)
    
    def _setup_postgres(self):
        """Setup PostgreSQL connection pool"""
        self.pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=5,
            maxconn=Config.DB_POOL_SIZE,
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            cursor_factory=psycopg2.extras.RealDictCursor
        )
    
    def _setup_sqlite(self):
        """Setup SQLite connection"""
        # Ensure the data directory exists
        os.makedirs(Config.DATA_DIR, exist_ok=True)
        
        db_path = os.path.join(Config.DATA_DIR, 'blockchain.db')
        
        # Create connection - fixed: store in self.connection
        self.connection = sqlite3.connect(
            db_path, 
            check_same_thread=False,
            timeout=30.0,
            isolation_level=None  # Autocommit mode
        )
        self.connection.row_factory = self._dict_factory
        
        # Enable WAL mode for better concurrency
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=NORMAL")
        self.connection.execute("PRAGMA temp_store=MEMORY")
        self.connection.execute("PRAGMA mmap_size=30000000000")
        
        logger.info(f"SQLite database created at: {db_path}")
        
    def _dict_factory(self, cursor, row):
        """Convert SQLite rows to dictionaries"""
        d = {}
        for idx, col in enumerate(cursor.description):
            d[col[0]] = row[idx]
        return d
    
    @contextmanager
    def get_connection(self):
        """Get a database connection from pool"""
        conn = None
        try:
            with self.connection_lock:
                if self.engine == 'postgres' and self.pool:
                    conn = self.pool.getconn()
                    yield conn
                else:
                    # For SQLite, use the shared connection
                    yield self.connection
        except Exception as e:
            logger.error(f"Connection error: {str(e)}")
            raise
        finally:
            if conn and self.engine == 'postgres' and self.pool:
                self.pool.putconn(conn)
    
    def execute(self, query: str, params: tuple = None, fetch: str = None):
        """Execute a query with automatic retry"""
        retry_count = 0
        while retry_count < 3:
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    
                    # Convert PostgreSQL style placeholders (%s) to SQLite style (?) if using SQLite
                    if self.engine == 'sqlite':
                        query = query.replace('%s', '?')
                        # Fix PostgreSQL-specific syntax for SQLite
                        query = query.replace('INSERT INTO', 'INSERT OR REPLACE INTO')
                        if 'ON CONFLICT' in query:
                            # Handle ON CONFLICT for SQLite
                            query = self._convert_on_conflict_to_sqlite(query)
                    
                    if params:
                        cursor.execute(query, params)
                    else:
                        cursor.execute(query)
                    
                    result = None
                    if fetch == 'one':
                        result = cursor.fetchone()
                    elif fetch == 'all':
                        result = cursor.fetchall()
                    
                    if self.engine == 'postgres':
                        conn.commit()
                    # SQLite commits automatically with isolation_level=None
                    
                    cursor.close()
                    return result
                    
            except Exception as e:
                retry_count += 1
                logger.error(f"Database execute error (attempt {retry_count}): {str(e)}")
                if retry_count >= 3:
                    raise
                time.sleep(retry_count * 0.5)
    
    def _convert_on_conflict_to_sqlite(self, query: str) -> str:
        """Convert PostgreSQL ON CONFLICT to SQLite compatible syntax"""
        # This is a simplified conversion - you might need to adjust based on your queries
        if 'ON CONFLICT' in query and 'DO UPDATE' in query:
            # Extract the base insert part
            insert_part = query.split('ON CONFLICT')[0].strip()
            # Convert to INSERT OR REPLACE
            if insert_part.startswith('INSERT INTO'):
                query = insert_part.replace('INSERT INTO', 'INSERT OR REPLACE INTO')
        elif 'ON CONFLICT' in query and 'DO NOTHING' in query:
            # Convert to INSERT OR IGNORE
            insert_part = query.split('ON CONFLICT')[0].strip()
            if insert_part.startswith('INSERT INTO'):
                query = insert_part.replace('INSERT INTO', 'INSERT OR IGNORE INTO')
        return query
    
    def execute_many(self, query: str, params_list: List[tuple]):
        """Execute multiple queries efficiently"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Convert PostgreSQL style placeholders (%s) to SQLite style (?) if using SQLite
                if self.engine == 'sqlite':
                    query = query.replace('%s', '?')
                    if 'ON CONFLICT' in query:
                        query = self._convert_on_conflict_to_sqlite(query)
                
                cursor.executemany(query, params_list)
                
                if self.engine == 'postgres':
                    conn.commit()
                    
                cursor.close()
                
        except Exception as e:
            logger.error(f"Database execute_many error: {str(e)}")
            raise
    
    def _initialize_tables(self):
        """Initialize all database tables with proper schemas"""
        if self.engine == 'postgres':
            self._initialize_postgres_tables()
        else:
            self._initialize_sqlite_tables()
    
    def _initialize_postgres_tables(self):
        """Initialize PostgreSQL tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Enable UUID extension
            cursor.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")
            
            # Blocks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS blocks (
                    height BIGINT PRIMARY KEY,
                    hash VARCHAR(64) UNIQUE NOT NULL,
                    previous_hash VARCHAR(64) NOT NULL,
                    timestamp BIGINT NOT NULL,
                    nonce BIGINT NOT NULL,
                    merkle_root VARCHAR(64) NOT NULL,
                    difficulty INTEGER NOT NULL,
                    total_difficulty NUMERIC(30, 0) DEFAULT 0,
                    size INTEGER NOT NULL,
                    tx_count INTEGER NOT NULL,
                    data JSONB NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks(hash)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_timestamp ON blocks(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_previous ON blocks(previous_hash)")
            
            # Transactions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    txid VARCHAR(64) PRIMARY KEY,
                    block_height BIGINT REFERENCES blocks(height) ON DELETE CASCADE,
                    sender VARCHAR(64),
                    recipient VARCHAR(64),
                    amount NUMERIC(20, 8) NOT NULL,
                    fee NUMERIC(20, 8) NOT NULL,
                    timestamp BIGINT NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    signature TEXT,
                    data JSONB,
                    size INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_sender ON transactions(sender)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_recipient ON transactions(recipient)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_block ON transactions(block_height)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_timestamp ON transactions(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_status ON transactions(status)")
            
            # Continue with other tables...
            # (Rest of the PostgreSQL table creation code remains the same)
            
            conn.commit()
            logger.info("PostgreSQL tables initialized")
    
    def _initialize_sqlite_tables(self):
        """Initialize SQLite tables"""
        cursor = self.connection.cursor()
        
        # Blocks table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS blocks (
                height INTEGER PRIMARY KEY,
                hash TEXT UNIQUE NOT NULL,
                previous_hash TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                nonce INTEGER NOT NULL,
                merkle_root TEXT NOT NULL,
                difficulty INTEGER NOT NULL,
                total_difficulty TEXT DEFAULT '0',
                size INTEGER NOT NULL,
                tx_count INTEGER NOT NULL,
                data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Transactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                txid TEXT PRIMARY KEY,
                block_height INTEGER,
                sender TEXT,
                recipient TEXT,
                amount REAL NOT NULL,
                fee REAL NOT NULL,
                timestamp INTEGER NOT NULL,
                status TEXT NOT NULL,
                signature TEXT,
                data TEXT,
                size INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                FOREIGN KEY (block_height) REFERENCES blocks(height)
            )
        """)
        
        # UTXO set table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS utxo_set (
                txid TEXT NOT NULL,
                output_index INTEGER NOT NULL,
                address TEXT NOT NULL,
                amount REAL NOT NULL,
                script_pubkey TEXT,
                is_coinbase INTEGER DEFAULT 0,
                block_height INTEGER,
                
                PRIMARY KEY (txid, output_index)
            )
        """)
        
        # Addresses table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS addresses (
                address TEXT PRIMARY KEY,
                first_seen INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                total_received REAL DEFAULT 0,
                total_sent REAL DEFAULT 0,
                balance REAL DEFAULT 0,
                tx_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Authentication proofs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS auth_proofs (
                id TEXT PRIMARY KEY,
                address TEXT NOT NULL,
                type INTEGER NOT NULL,
                data TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                expires_at INTEGER
            )
        """)
        
        # Dimension keys table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dimension_keys (
                dim_key_id TEXT PRIMARY KEY,
                key_data TEXT NOT NULL,
                address TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)
        
        # Wallet settings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS wallet_settings (
                address TEXT PRIMARY KEY,
                security_level INTEGER NOT NULL DEFAULT 5,
                proof_pathway TEXT,
                settings TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Network nodes table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS network_nodes (
                node_id TEXT PRIMARY KEY,
                host TEXT NOT NULL,
                port INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                version TEXT,
                services INTEGER DEFAULT 0,
                features TEXT,
                reputation_score INTEGER DEFAULT 100
            )
        """)
        
        # Mempool table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mempool (
                txid TEXT PRIMARY KEY,
                data TEXT NOT NULL,
                fee_rate REAL NOT NULL,
                size INTEGER NOT NULL,
                received_at INTEGER NOT NULL
            )
        """)
        
        # Chain state table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chain_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks(hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_blocks_timestamp ON blocks(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_sender ON transactions(sender)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_recipient ON transactions(recipient)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_block ON transactions(block_height)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_utxo_address ON utxo_set(address)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_auth_address ON auth_proofs(address)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_mempool_fee ON mempool(fee_rate DESC)")
        
        self.connection.commit()
        logger.info("SQLite tables initialized")
    
    def close(self):
        """Close database connections"""
        try:
            if self.engine == 'postgres' and self.pool:
                self.pool.closeall()
            elif self.engine == 'sqlite' and self.connection:
                self.connection.close()
            logger.info("Database connections closed")
        except Exception as e:
            logger.error(f"Error closing database: {str(e)}")