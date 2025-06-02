import asyncio
import asyncpg
from typing import List, Dict, Any, Optional
import redis
from contextlib import asynccontextmanager
import msgpack
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class OptimizedDatabaseManager:
    """Optimized database manager with connection pooling and caching"""
    
    def __init__(self, config):
        self.config = config
        self.pool = None
        self.redis = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD,
            decode_responses=True,
            connection_pool_kwargs={
                'max_connections': 50,
                'socket_keepalive': True,
                'socket_keepalive_options': {
                    1: 1,  # TCP_KEEPIDLE
                    2: 1,  # TCP_KEEPINTVL
                    3: 1,  # TCP_KEEPCNT
                }
            }
        )
        self.cache_ttl = 300  # 5 minutes
    
    async def initialize(self):
        """Initialize connection pool"""
        self.pool = await asyncpg.create_pool(
            host=self.config.DB_HOST,
            port=self.config.DB_PORT,
            user=self.config.DB_USER,
            password=self.config.DB_PASSWORD,
            database=self.config.DB_NAME,
            min_size=10,
            max_size=self.config.DB_POOL_SIZE,
            max_queries=50000,
            max_inactive_connection_lifetime=300,
            command_timeout=60,
            ssl='require'
        )
        
        # Create prepared statements
        await self._prepare_statements()
    
    async def _prepare_statements(self):
        """Prepare common SQL statements"""
        async with self.pool.acquire() as conn:
            # Prepare common queries
            await conn.execute('''
                PREPARE get_block_by_height AS
                SELECT * FROM blocks WHERE height = $1
            ''')
            
            await conn.execute('''
                PREPARE get_block_by_hash AS
                SELECT * FROM blocks WHERE hash = $1
            ''')
            
            await conn.execute('''
               PREPARE get_transaction AS
               SELECT * FROM transactions WHERE txid = $1
           ''')
           
            await conn.execute('''
               PREPARE insert_block AS
               INSERT INTO blocks 
               (height, hash, previous_hash, timestamp, nonce, merkle_root, 
                difficulty, size, tx_count, data)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
           ''')
           
            await conn.execute('''
               PREPARE get_utxos_for_address AS
               SELECT * FROM utxo_set WHERE address = $1
           ''')
           
            await conn.execute('''
               PREPARE update_address_balance AS
               UPDATE addresses 
               SET balance = $2, last_seen = $3, tx_count = tx_count + 1
               WHERE address = $1
           ''')
   
    @asynccontextmanager
    async def acquire(self):
       """Acquire database connection"""
       async with self.pool.acquire() as connection:
           yield connection
   
    async def get_block(self, identifier: str) -> Optional[Dict[str, Any]]:
       """Get block with caching"""
       cache_key = f"block:{identifier}"
       
       # Check cache
       cached = self.redis.get(cache_key)
       if cached:
           return msgpack.unpackb(cached.encode('latin-1'), raw=False)
       
       async with self.acquire() as conn:
           # Try as height
           try:
               height = int(identifier)
               result = await conn.fetchrow(
                   'EXECUTE get_block_by_height($1)', height
               )
           except ValueError:
               # Try as hash
               result = await conn.fetchrow(
                   'EXECUTE get_block_by_hash($1)', identifier
               )
           
           if result:
               block_data = dict(result)
               # Cache result
               self.redis.setex(
                   cache_key,
                   self.cache_ttl,
                   msgpack.packb(block_data).decode('latin-1')
               )
               return block_data
           
           return None
   
    async def get_blocks_range(self, start: int, end: int) -> List[Dict[str, Any]]:
       """Get range of blocks efficiently"""
       async with self.acquire() as conn:
           results = await conn.fetch('''
               SELECT * FROM blocks 
               WHERE height >= $1 AND height <= $2
               ORDER BY height ASC
           ''', start, end)
           
           return [dict(row) for row in results]
   
    async def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
       """Get transaction with caching"""
       cache_key = f"tx:{txid}"
       
       # Check cache
       cached = self.redis.get(cache_key)
       if cached:
           return msgpack.unpackb(cached.encode('latin-1'), raw=False)
       
       async with self.acquire() as conn:
           result = await conn.fetchrow(
               'EXECUTE get_transaction($1)', txid
           )
           
           if result:
               tx_data = dict(result)
               # Cache result
               self.redis.setex(
                   cache_key,
                   self.cache_ttl,
                   msgpack.packb(tx_data).decode('latin-1')
               )
               return tx_data
           
           return None
   
    async def insert_block(self, block: Dict[str, Any]) -> bool:
       """Insert block with transaction batching"""
       async with self.acquire() as conn:
           async with conn.transaction():
               # Insert block
               await conn.execute(
                   'EXECUTE insert_block($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)',
                   block['height'], block['hash'], block['previous_hash'],
                   block['timestamp'], block['nonce'], block['merkle_root'],
                   block['difficulty'], block['size'], block['tx_count'],
                   json.dumps(block['data'])
               )
               
               # Batch insert transactions
               if block['transactions']:
                   await conn.executemany('''
                       INSERT INTO transactions 
                       (txid, block_height, sender, recipient, amount, fee, 
                        timestamp, status, signature, data, size)
                       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                   ''', [
                       (
                           tx['txid'], block['height'], tx.get('sender'),
                           tx.get('recipient'), tx.get('amount', 0),
                           tx.get('fee', 0), tx['timestamp'], 'confirmed',
                           tx.get('signature'), json.dumps(tx.get('data', {})),
                           len(json.dumps(tx))
                       )
                       for tx in block['transactions']
                   ])
               
               # Update UTXO set
               await self._update_utxo_set(conn, block)
               
               # Update address balances
               await self._update_address_balances(conn, block)
               
               return True
   
    async def _update_utxo_set(self, conn, block: Dict[str, Any]):
       """Update UTXO set efficiently"""
       # Collect all UTXOs to remove and add
       utxos_to_remove = []
       utxos_to_add = []
       
       for tx in block['transactions']:
           # Remove spent UTXOs
           if 'inputs' in tx and tx['txid'] != 'coinbase':
               for input_ref in tx['inputs']:
                   if isinstance(input_ref, dict):
                       utxos_to_remove.append((
                           input_ref['txid'],
                           input_ref['output_index']
                       ))
           
           # Add new UTXOs
           for idx, output in enumerate(tx.get('outputs', [])):
               utxos_to_add.append((
                   tx['txid'], idx, output['address'],
                   output['amount'], output.get('script_pubkey', ''),
                   tx['txid'].startswith('coinbase'),
                   block['height']
               ))
       
       # Batch remove spent UTXOs
       if utxos_to_remove:
           await conn.executemany(
               'DELETE FROM utxo_set WHERE txid = $1 AND output_index = $2',
               utxos_to_remove
           )
       
       # Batch insert new UTXOs
       if utxos_to_add:
           await conn.executemany('''
               INSERT INTO utxo_set 
               (txid, output_index, address, amount, script_pubkey, 
                is_coinbase, block_height)
               VALUES ($1, $2, $3, $4, $5, $6, $7)
           ''', utxos_to_add)
   
    async def _update_address_balances(self, conn, block: Dict[str, Any]):
       """Update address balances efficiently"""
       address_updates = defaultdict(lambda: {'sent': 0, 'received': 0})
       
       for tx in block['transactions']:
           if tx.get('sender') and tx['sender'] not in ['network', 'unknown']:
               address_updates[tx['sender']]['sent'] += tx['amount'] + tx.get('fee', 0)
           
           if tx.get('recipient'):
               address_updates[tx['recipient']]['received'] += tx['amount']
       
       # Batch update addresses
       for address, updates in address_updates.items():
           # Get current balance from UTXO set
           balance_result = await conn.fetchval('''
               SELECT COALESCE(SUM(amount), 0) 
               FROM utxo_set 
               WHERE address = $1
           ''', address)
           
           await conn.execute(
               'EXECUTE update_address_balance($1, $2, $3)',
               address, float(balance_result), block['timestamp']
           )
   
    async def get_address_balance(self, address: str) -> float:
       """Get address balance from UTXO set"""
       cache_key = f"balance:{address}"
       
       # Check cache
       cached = self.redis.get(cache_key)
       if cached:
           return float(cached)
       
       async with self.acquire() as conn:
           result = await conn.fetchval('''
               SELECT COALESCE(SUM(amount), 0) 
               FROM utxo_set 
               WHERE address = $1
           ''', address)
           
           balance = float(result)
           
           # Cache for short time
           self.redis.setex(cache_key, 60, str(balance))
           
           return balance
   
    async def get_address_utxos(self, address: str) -> List[Dict[str, Any]]:
       """Get UTXOs for address"""
       async with self.acquire() as conn:
           results = await conn.fetch(
               'EXECUTE get_utxos_for_address($1)', address
           )
           
           return [dict(row) for row in results]
   
    async def get_mempool_transactions(self, limit: int = 100) -> List[Dict[str, Any]]:
       """Get mempool transactions sorted by fee"""
       async with self.acquire() as conn:
           results = await conn.fetch('''
               SELECT * FROM mempool 
               ORDER BY fee_rate DESC, received_at ASC
               LIMIT $1
           ''', limit)
           
           return [dict(row) for row in results]
   
    async def cleanup_expired_data(self):
       """Clean up expired data"""
       async with self.acquire() as conn:
           # Clean expired mempool transactions
           await conn.execute('''
               DELETE FROM mempool 
               WHERE received_at < $1
           ''', time.time() - 86400)  # 24 hours
           
           # Clean expired auth proofs
           await conn.execute('''
               DELETE FROM auth_proofs 
               WHERE expires_at IS NOT NULL AND expires_at < $1
           ''', time.time())
   
    async def get_statistics(self) -> Dict[str, Any]:
       """Get optimized statistics"""
       cache_key = "blockchain:stats"
       
       # Check cache
       cached = self.redis.get(cache_key)
       if cached:
           return json.loads(cached)
       
       async with self.acquire() as conn:
           # Use single query with CTEs
           result = await conn.fetchrow('''
               WITH block_stats AS (
                   SELECT 
                       COUNT(*) as total_blocks,
                       MAX(height) as max_height,
                       SUM(tx_count) as total_transactions
                   FROM blocks
               ),
               utxo_stats AS (
                   SELECT 
                       COUNT(*) as utxo_count,
                       SUM(amount) as total_supply
                   FROM utxo_set
               ),
               address_stats AS (
                   SELECT COUNT(*) as total_addresses
                   FROM addresses
               ),
               mempool_stats AS (
                   SELECT 
                       COUNT(*) as mempool_size,
                       COALESCE(SUM(size), 0) as mempool_bytes
                   FROM mempool
               )
               SELECT 
                   b.total_blocks,
                   b.max_height,
                   b.total_transactions,
                   u.utxo_count,
                   u.total_supply,
                   a.total_addresses,
                   m.mempool_size,
                   m.mempool_bytes
               FROM block_stats b, utxo_stats u, address_stats a, mempool_stats m
           ''')
           
           stats = dict(result) if result else {}
           
           # Cache for 1 minute
           self.redis.setex(cache_key, 60, json.dumps(stats, default=str))
           
           return stats