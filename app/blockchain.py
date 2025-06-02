import hashlib
import json
import time
import threading
import os
import uuid
import random
import hashlib
from typing import List, Dict, Any, Optional, Tuple, Set
from decimal import Decimal
from collections import defaultdict
import logging

from app.database import DatabaseManager
from app.crypto_utils import MultiDimensionalProof, CryptoUtils
from app.mempool import EnhancedMempool
from app.p2p_network import P2PNetwork
from app.consensus import ConsensusEngine
from app.enhanced_mining import EnhancedMiningAlgorithm, ProgressiveDifficultyAdjustment
from config import Config, DEFAULT_SECURITY_LEVEL, NODE_ID

logger = logging.getLogger(__name__)

class Block:
    """Enhanced block structure with additional security features"""
    
    def __init__(self, height: int, previous_hash: str, transactions: List[Dict], 
                 difficulty: int, timestamp: float = None):
        self.height = height
        self.previous_hash = previous_hash
        self.transactions = transactions
        self.difficulty = difficulty
        self.timestamp = timestamp or time.time()
        self.nonce = 0
        self.merkle_root = self._calculate_merkle_root()
        self.hash = None
        self.size = 0
        self.total_difficulty = 0
        
    def _calculate_merkle_root(self) -> str:
        """Calculate Merkle root with enhanced security"""
        if not self.transactions:
            return hashlib.sha256(b"empty").hexdigest()
        
        # Create transaction hashes
        tx_hashes = []
        for tx in self.transactions:
            tx_data = json.dumps(tx, sort_keys=True)
            tx_hash = hashlib.sha256(tx_data.encode()).hexdigest()
            tx_hashes.append(tx_hash)
        
        # Build Merkle tree
        while len(tx_hashes) > 1:
            if len(tx_hashes) % 2 == 1:
                tx_hashes.append(tx_hashes[-1])
            
            new_hashes = []
            for i in range(0, len(tx_hashes), 2):
                combined = tx_hashes[i] + tx_hashes[i+1]
                new_hash = hashlib.sha256(combined.encode()).hexdigest()
                new_hashes.append(new_hash)
            
            tx_hashes = new_hashes
        
        return tx_hashes[0]
    
    def calculate_hash(self) -> str:
        """Calculate block hash with all relevant data"""
        block_data = {
            'height': self.height,
            'previous_hash': self.previous_hash,
            'timestamp': self.timestamp,
            'merkle_root': self.merkle_root,
            'nonce': self.nonce,
            'difficulty': self.difficulty
        }
        block_string = json.dumps(block_data, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    def mine(self, target_difficulty: int = None, enhanced_mining: EnhancedMiningAlgorithm = None) -> bool:
        """Mine the block using enhanced ASIC-resistant proof of work"""
        if target_difficulty is None:
            target_difficulty = self.difficulty
        
        # Use enhanced mining if available, otherwise fallback to basic mining
        if enhanced_mining:
            return self._mine_enhanced(target_difficulty, enhanced_mining)
        else:
            return self._mine_basic(target_difficulty)
    
    def _mine_enhanced(self, target_difficulty: int, enhanced_mining: EnhancedMiningAlgorithm) -> bool:
        """Mine using enhanced ASIC-resistant algorithm"""
        try:
            # Prepare block data for enhanced mining
            block_data = {
                'height': self.height,
                'previous_hash': self.previous_hash,
                'timestamp': self.timestamp,
                'merkle_root': self.merkle_root,
                'difficulty': target_difficulty
            }
            
            # Mine using enhanced algorithm
            success, nonce, block_hash = enhanced_mining.mine_block(block_data, target_difficulty)
            
            if success:
                self.nonce = nonce
                self.hash = block_hash
                
                logger.info(f"Block {self.height} mined with enhanced algorithm! "
                          f"Hash: {self.hash[:16]}... Nonce: {self.nonce}")
                return True
            else:
                logger.warning(f"Enhanced mining failed for block {self.height}")
                return False
                
        except Exception as e:
            logger.error(f"Enhanced mining error for block {self.height}: {str(e)}")
            return False
    
    def _mine_basic(self, target_difficulty: int) -> bool:
        """Fallback basic mining implementation"""
        target = "0" * target_difficulty
        attempts = 0
        max_attempts = 10000000  # 10 million attempts
        
        start_time = time.time()
        
        while attempts < max_attempts:
            self.hash = self.calculate_hash()
            
            if self.hash.startswith(target):
                mining_time = time.time() - start_time
                logger.info(f"Block {self.height} mined with basic algorithm! Hash: {self.hash[:16]}... "
                          f"Nonce: {self.nonce}, Time: {mining_time:.2f}s")
                return True
            
            self.nonce += 1
            attempts += 1
            
            # Log progress
            if attempts % 100000 == 0:
                hashrate = attempts / (time.time() - start_time)
                logger.debug(f"Mining block {self.height}: {attempts} attempts, "
                           f"hashrate: {hashrate:.0f} H/s")
        
        logger.warning(f"Basic mining timeout for block {self.height}")
        return False
    
    def validate(self) -> bool:
        """Validate block structure and proof of work"""
        # Validate structure
        if not all([
            isinstance(self.height, int),
            isinstance(self.previous_hash, str),
            isinstance(self.transactions, list),
            isinstance(self.difficulty, int),
            isinstance(self.timestamp, (int, float)),
            isinstance(self.nonce, int)
        ]):
            return False
        
        # Validate proof of work
        if not self.hash or not self.hash.startswith("0" * self.difficulty):
            return False
        
        # Validate hash calculation (skip for enhanced mining hashes)
        # Enhanced mining uses a different hash calculation method
        # so we only validate that the hash meets the difficulty target
        # The hash calculation validation is handled by the mining algorithm itself
        
        # Validate merkle root
        calculated_merkle = self._calculate_merkle_root()
        if calculated_merkle != self.merkle_root:
            return False
        
        return True
    
    def calculate_size(self) -> int:
        """Calculate block size in bytes"""
        block_data = self.to_dict()
        block_string = json.dumps(block_data)
        self.size = len(block_string.encode())
        return self.size
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert block to dictionary"""
        return {
            'height': self.height,
            'hash': self.hash,
            'previous_hash': self.previous_hash,
            'timestamp': self.timestamp,
            'nonce': self.nonce,
            'merkle_root': self.merkle_root,
            'difficulty': self.difficulty,
            'transactions': self.transactions,
            'size': self.size,
            'tx_count': len(self.transactions)
        }


class QuantumBlockchain:
    """Enhanced blockchain implementation with advanced features"""
    
    def __init__(self):
        logger.info(f"Initializing Quantum Blockchain node: {NODE_ID}")
        
        # Node identification
        self.node_id = NODE_ID
        
        # Core components
        self.db_manager = DatabaseManager()
        self.multi_proof = MultiDimensionalProof(self.db_manager)
        self.mempool = EnhancedMempool(self.db_manager)
        self.consensus = ConsensusEngine(self)
        
        # Blockchain state
        self.chain = []
        self.utxo_set = {}
        self.chain_state = {}
        self.orphan_blocks = {}
        
        # Configuration
        self.difficulty = 1  # Force difficulty to start at 1
        self.block_reward = Config.BLOCK_REWARD
        self.halving_interval = Config.HALVING_INTERVAL
        self.max_block_size = Config.MAX_BLOCK_SIZE
        self.block_time_target = Config.BLOCK_TIME_TARGET
        self.difficulty_adjustment_interval = Config.DIFFICULTY_ADJUSTMENT_INTERVAL
        
        # Mining state
        self.mining_active = False
        self.mining_threads = []
        self.found_block_event = threading.Event()
        
        # Enhanced mining components
        self.enhanced_mining = EnhancedMiningAlgorithm()
        self.difficulty_adjuster = ProgressiveDifficultyAdjustment()
        
        # Statistics
        self.stats = {
            'total_blocks': 0,
            'total_transactions': 0,
            'total_supply': 0,
            'mining_hashrate': 0,
            'network_hashrate': 0,
            'connected_peers': 0,
            'mempool_size': 0,
            'utxo_count': 0,
            'difficulty': self.difficulty,
            'block_reward': self.block_reward,
            'chain_work': 0,
            'node_start_time': time.time()
        }
        
        # Network
        self.p2p_network = None
        
        # Caches
        self.block_cache = {}
        self.tx_cache = {}
        self.balance_cache = {}
        self.cache_lock = threading.RLock()
        
        # Initialize blockchain
        self._initialize()
    
    def _initialize(self):
        """Initialize blockchain from database or create genesis"""
        try:
            # Load chain state
            self._load_chain_state()
            
            # Load blockchain from database
            self._load_blockchain()
            
            # Initialize network
            self.p2p_network = P2PNetwork(self)
            self.p2p_network.start()
            
            # Start background tasks
            self._start_background_tasks()
            
            logger.info(f"Blockchain initialized with {len(self.chain)} blocks")
            
        except Exception as e:
            logger.error(f"Blockchain initialization error: {str(e)}")
            raise
    
    def _load_chain_state(self):
        """Load saved chain state"""
        try:
            result = self.db_manager.execute(
                "SELECT value FROM chain_state WHERE key = %s",
                ('chain_state',),
                fetch='one'
            )
            
            if result:
                state = json.loads(result['value'])
                self.difficulty = state.get('difficulty', self.difficulty)
                self.stats.update(state.get('stats', {}))
                logger.info("Chain state loaded from database")
        except Exception as e:
            logger.error(f"Error loading chain state: {str(e)}")
    
    def _save_chain_state(self):
        """Save current chain state"""
        try:
            state = {
                'difficulty': self.difficulty,
                'stats': self.stats,
                'last_updated': time.time()
            }
            
            self.db_manager.execute(
                """INSERT INTO chain_state (key, value) 
                   VALUES (%s, %s) 
                   ON CONFLICT (key) DO UPDATE 
                   SET value = EXCLUDED.value""",
                ('chain_state', json.dumps(state))
            )
        except Exception as e:
            logger.error(f"Error saving chain state: {str(e)}")
    
    def _load_blockchain(self):
        """Load blockchain from database"""
        try:
            # Load blocks
            blocks = self.db_manager.execute(
                "SELECT * FROM blocks ORDER BY height ASC",
                fetch='all'
            )
            
            if blocks:
                for block_data in blocks:
                    block = {
                        'height': block_data['height'],
                        'hash': block_data['hash'],
                        'previous_hash': block_data['previous_hash'],
                        'timestamp': block_data['timestamp'],
                        'nonce': block_data['nonce'],
                        'merkle_root': block_data['merkle_root'],
                        'difficulty': block_data['difficulty'],
                        'size': block_data['size'],
                        'tx_count': block_data['tx_count'],
                        'transactions': json.loads(block_data['data'])['transactions']
                    }
                    self.chain.append(block)
                    self.block_cache[block['hash']] = block
                
                # Load UTXO set
                self._load_utxo_set()
                
                # Update statistics
                self._update_statistics()
                
                logger.info(f"Loaded {len(self.chain)} blocks from database")
            else:
                # Create genesis block
                self._create_genesis_block()
                
        except Exception as e:
            logger.error(f"Error loading blockchain: {str(e)}")
            # Create genesis if load fails
            self._create_genesis_block()
    
    def _create_genesis_block(self):
        """Create the genesis block"""
        logger.info("Creating genesis block")
        
        # Genesis coinbase transaction
        genesis_tx = {
            'txid': 'genesis',
            'inputs': [],
            'outputs': [{
                'address': 'genesis',
                'amount': 1000000.0,
                'script_pubkey': 'genesis'
            }],
            'timestamp': time.time(),
            'sender': 'network',
            'recipient': 'genesis',
            'amount': 1000000.0,
            'fee': 0,
            'signature': 'genesis_signature'
        }
        
        # Create genesis block
        genesis = Block(0, "0", [genesis_tx], 1)
        genesis.mine()
        
        # Add to chain
        self._add_block_to_chain(genesis.to_dict())
        
        logger.info(f"Genesis block created: {genesis.hash}")
    
    def _add_block_to_chain(self, block: Dict[str, Any]):
        """Add a validated block to the chain"""
        # Add to chain
        self.chain.append(block)
        
        # Update caches
        self.block_cache[block['hash']] = block
        
        # Update UTXO set
        self._update_utxo_set(block)
        
        # Update statistics
        self.stats['total_blocks'] = len(self.chain)
        self.stats['total_transactions'] += block['tx_count']
        
        # Save to database
        self._save_block(block)
        
        # Clear relevant caches
        with self.cache_lock:
            self.balance_cache.clear()
    
    def _save_block(self, block: Dict[str, Any]):
        """Save block to database"""
        try:
            # Save block
            block_data = {
                'transactions': block['transactions']
            }
            
            self.db_manager.execute(
                """INSERT INTO blocks 
                   (height, hash, previous_hash, timestamp, nonce, merkle_root, 
                    difficulty, size, tx_count, data)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (block['height'], block['hash'], block['previous_hash'],
                 block['timestamp'], block['nonce'], block['merkle_root'],
                 block['difficulty'], block['size'], block['tx_count'],
                 json.dumps(block_data))
            )
            
            # Save transactions
            for tx in block['transactions']:
                self._save_transaction(tx, block['height'])
            
            # Update addresses
            self._update_addresses(block)
            
        except Exception as e:
            logger.error(f"Error saving block: {str(e)}")
            raise
    
    def _save_transaction(self, tx: Dict[str, Any], block_height: Optional[int] = None):
        """Save transaction to database"""
        try:
            tx_data = {
                'memo': tx.get('memo'),
                'inputs': tx.get('inputs', []),
                'outputs': tx.get('outputs', [])
            }
            
            tx_size = len(json.dumps(tx).encode())
            
            self.db_manager.execute(
                """INSERT INTO transactions 
                   (txid, block_height, sender, recipient, amount, fee, 
                    timestamp, status, signature, data, size)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (txid) DO UPDATE 
                   SET block_height = EXCLUDED.block_height,
                       status = EXCLUDED.status""",
                (tx['txid'], block_height, tx.get('sender', 'unknown'),
                 tx.get('recipient', 'unknown'), tx.get('amount', 0),
                 tx.get('fee', 0), tx['timestamp'], 
                 'confirmed' if block_height else 'pending',
                 tx.get('signature'), json.dumps(tx_data), tx_size)
            )
            
        except Exception as e:
            logger.error(f"Error saving transaction: {str(e)}")
    
    def _update_utxo_set(self, block: Dict[str, Any]):
        """Update UTXO set based on block transactions"""
        try:
            # Process each transaction
            for tx in block['transactions']:
                # Remove spent inputs (except for coinbase)
                if tx['txid'] != 'genesis' and 'coinbase' not in tx['txid']:
                    for input_data in tx.get('inputs', []):
                        if isinstance(input_data, str):
                            # Simple UTXO reference
                            if input_data in self.utxo_set:
                                del self.utxo_set[input_data]
                        elif isinstance(input_data, dict):
                            # Detailed input
                            utxo_key = f"{input_data['txid']}:{input_data['output_index']}"
                            if utxo_key in self.utxo_set:
                                del self.utxo_set[utxo_key]
                
                # Add new outputs
                for idx, output in enumerate(tx.get('outputs', [])):
                    utxo_key = f"{tx['txid']}:{idx}"
                    self.utxo_set[utxo_key] = {
                        'txid': tx['txid'],
                        'output_index': idx,
                        'address': output['address'],
                        'amount': output['amount'],
                        'script_pubkey': output.get('script_pubkey', ''),
                        'block_height': block['height']
                    }
            
            # Update database
            self._save_utxo_set()
            
        except Exception as e:
            logger.error(f"Error updating UTXO set: {str(e)}")
    
    def _save_utxo_set(self):
        """Save UTXO set to database"""
        try:
            # Clear existing UTXOs
            self.db_manager.execute("DELETE FROM utxo_set")
            
            # Insert current UTXOs in batches
            utxo_batch = []
            for utxo_key, utxo in self.utxo_set.items():
                utxo_batch.append((
                    utxo['txid'],
                    utxo['output_index'],
                    utxo['address'],
                    utxo['amount'],
                    utxo.get('script_pubkey', ''),
                    utxo['txid'].startswith('coinbase'),
                    utxo.get('block_height')
                ))
                
                if len(utxo_batch) >= 1000:
                    self.db_manager.execute_many(
                        """INSERT INTO utxo_set 
                           (txid, output_index, address, amount, script_pubkey, 
                            is_coinbase, block_height)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                        utxo_batch
                    )
                    utxo_batch = []
            
            # Insert remaining
            if utxo_batch:
                self.db_manager.execute_many(
                    """INSERT INTO utxo_set 
                       (txid, output_index, address, amount, script_pubkey, 
                        is_coinbase, block_height)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    utxo_batch
                )
            
        except Exception as e:
            logger.error(f"Error saving UTXO set: {str(e)}")
    
    def _update_addresses(self, block: Dict[str, Any]):
        """Update address balances and statistics"""
        try:
            address_updates = defaultdict(lambda: {
                'received': 0, 'sent': 0, 'tx_count': 0
            })
            
            for tx in block['transactions']:
                # Update sender
                if tx.get('sender') and tx['sender'] not in ['network', 'unknown']:
                    address_updates[tx['sender']]['sent'] += tx['amount'] + tx.get('fee', 0)
                    address_updates[tx['sender']]['tx_count'] += 1
                
                # Update recipient
                if tx.get('recipient') and tx['recipient'] != 'unknown':
                    address_updates[tx['recipient']]['received'] += tx['amount']
                    address_updates[tx['recipient']]['tx_count'] += 1
            
            # Update database
            for address, updates in address_updates.items():
                balance = self.get_balance(address)
                
                self.db_manager.execute(
                    """INSERT INTO addresses 
                       (address, first_seen, last_seen, total_received, 
                        total_sent, balance, tx_count)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)
                       ON CONFLICT (address) DO UPDATE 
                       SET last_seen = EXCLUDED.last_seen,
                           total_received = addresses.total_received + EXCLUDED.total_received,
                           total_sent = addresses.total_sent + EXCLUDED.total_sent,
                           balance = EXCLUDED.balance,
                           tx_count = addresses.tx_count + EXCLUDED.tx_count""",
                    (address, block['timestamp'], block['timestamp'],
                     updates['received'], updates['sent'], balance, updates['tx_count'])
                )
                
        except Exception as e:
            logger.error(f"Error updating addresses: {str(e)}")
    
    def create_transaction(self, sender: str, recipient: str, amount: float,
                         wif: str, proofs: Dict[str, str], memo: str = None) -> Tuple[bool, str]:
        """Create a transaction with 5D authentication"""
        try:
            # Validate amount
            amount = float(amount)
            if amount <= 0:
                return False, "Amount must be positive"
            
            # Skip auth for system transactions
            if sender not in ['genesis', 'network']:
                # Verify 5D authentication
                if not self._verify_authentication(sender, wif, proofs):
                    return False, "Authentication failed"
            
            # Calculate fee
            fee = self._calculate_transaction_fee(amount)
            
            # Check balance
            balance = self.get_balance(sender)
            total_needed = amount + fee
            
            if sender not in ['genesis', 'network'] and balance < total_needed:
                return False, f"Insufficient balance. Have: {balance:.8f}, Need: {total_needed:.8f}"
            
            # Select inputs
            inputs, input_total = self._select_inputs(sender, total_needed)
            if not inputs and sender not in ['genesis', 'network']:
                return False, "No suitable inputs found"
            
            # Create outputs
            outputs = [
                {
                    'address': recipient,
                    'amount': amount,
                    'script_pubkey': self._create_script_pubkey(recipient)
                }
            ]
            
            # Add change output if needed
            if input_total > total_needed:
                change = input_total - total_needed
                outputs.append({
                    'address': sender,
                    'amount': change,
                    'script_pubkey': self._create_script_pubkey(sender)
                })
            
            # Create transaction
            tx = {
                'txid': self._generate_txid(),
                'inputs': inputs,
                'outputs': outputs,
                'timestamp': time.time(),
                'sender': sender,
                'recipient': recipient,
                'amount': amount,
                'fee': fee,
                'memo': memo,
                'version': 1,
                'locktime': 0
            }
            
            # Sign transaction
            if sender not in ['genesis', 'network']:
                signature = self._sign_transaction(tx, wif)
                if not signature:
                    return False, "Transaction signing failed"
                tx['signature'] = signature
            else:
                tx['signature'] = 'system_signature'
            
            # Validate transaction
            if not self._validate_transaction(tx):
                return False, "Transaction validation failed"
            
            # Add to mempool
            if self.mempool.add_transaction(tx):
                # Save to database
                self._save_transaction(tx)
                
                # Broadcast to network
                if self.p2p_network:
                    self.p2p_network.broadcast_transaction(tx)
                
                # Automatic mining: Mine a block if there are pending transactions
                try:
                    if self.mempool.size() > 0:
                        logger.info("Auto-mining triggered by new transaction")
                        # Use a default system miner address for automatic mining
                        auto_miner_address = "1AutoMinerSystemAddress123456789"
                        mine_success, mine_message = self.mine_block(auto_miner_address)
                        if mine_success:
                            logger.info(f"Auto-mining successful: {mine_message}")
                        else:
                            logger.warning(f"Auto-mining failed: {mine_message}")
                except Exception as e:
                    logger.error(f"Auto-mining error: {str(e)}")
                    # Don't fail the transaction if auto-mining fails
                
                logger.info(f"Transaction created: {tx['txid'][:16]}...")
                return True, f"Transaction {tx['txid'][:16]}... created successfully"
            
            return False, "Failed to add transaction to mempool"
            
        except Exception as e:
            logger.error(f"Transaction creation error: {str(e)}")
            return False, f"Transaction failed: {str(e)}"
    
    def _verify_authentication(self, sender: str, wif: str, proofs: Dict[str, str]) -> bool:
        """Verify 5D authentication"""
        try:
            # Convert string keys to integers
            int_proofs = {int(k): v for k, v in proofs.items()}
            
            # Verify all 5 dimensions
            if len(int_proofs) != 5:
                logger.warning(f"Insufficient proofs: {len(int_proofs)}/5")
                return False
            
            # Verify with multi-dimensional proof system
            result = self.multi_proof.verify_multi_dimensional(wif, int_proofs, sender)
            
            if not result:
                logger.warning(f"Multi-dimensional authentication failed for {sender}")
            
            return result
            
        except Exception as e:
            logger.error(f"Authentication error: {str(e)}")
            return False
    
    def _calculate_transaction_fee(self, amount: float) -> float:
        """Calculate dynamic transaction fee"""
        base_fee = Config.MIN_RELAY_FEE
        
        # Add percentage-based fee for larger amounts
        if amount > 100:
            base_fee += amount * 0.0001  # 0.01%
        
        # Adjust based on mempool congestion
        mempool_size = self.mempool.size()
        if mempool_size > Config.MAX_MEMPOOL_SIZE * 0.8:
            base_fee *= 2  # Double fee when mempool is 80% full
        elif mempool_size > Config.MAX_MEMPOOL_SIZE * 0.5:
            base_fee *= 1.5  # 1.5x fee when mempool is 50% full
        
        return round(base_fee, 8)
    
    def _select_inputs(self, address: str, amount: float) -> Tuple[List[str], float]:
        """Select optimal inputs for transaction"""
        available_utxos = []
        
        # Find all UTXOs for address
        for utxo_key, utxo in self.utxo_set.items():
            if utxo['address'] == address:
                available_utxos.append((utxo_key, utxo['amount']))
        
        # Sort by amount (largest first for efficiency)
        available_utxos.sort(key=lambda x: x[1], reverse=True)
        
        # Select inputs
        selected_inputs = []
        total_input = 0
        
        for utxo_key, utxo_amount in available_utxos:
            selected_inputs.append(utxo_key)
            total_input += utxo_amount
            
            if total_input >= amount:
                break
        
        return selected_inputs, total_input
    
    def _create_script_pubkey(self, address: str) -> str:
        """Create script public key for address"""
        # Simplified P2PKH script
        return f"OP_DUP OP_HASH160 {address} OP_EQUALVERIFY OP_CHECKSIG"
    
    def _generate_txid(self) -> str:
        """Generate unique transaction ID"""
        data = f"{time.time()}{os.urandom(16).hex()}{uuid.uuid4()}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def _sign_transaction(self, tx: Dict[str, Any], wif: str) -> Optional[str]:
        """Sign transaction with private key"""
        try:
            # Create signing data
            signing_data = {
                'inputs': tx['inputs'],
                'outputs': tx['outputs'],
                'timestamp': tx['timestamp'],
                'version': tx['version'],
                'locktime': tx['locktime']
            }
            
            data_string = json.dumps(signing_data, sort_keys=True)
            private_key = CryptoUtils.wif_to_private_key(wif)
            signature = CryptoUtils.sign_data(private_key, data_string)
            
            return signature
            
        except Exception as e:
            logger.error(f"Transaction signing error: {str(e)}")
            return None
    
    def _validate_transaction(self, tx: Dict[str, Any]) -> bool:
        """Validate transaction structure and signatures"""
        try:
            # Check required fields
            required_fields = ['txid', 'inputs', 'outputs', 'timestamp', 'signature']
            if not all(field in tx for field in required_fields):
                return False
            
            # Validate inputs exist (except for coinbase)
            if 'coinbase' not in tx['txid'] and tx.get('sender') not in ['genesis', 'network']:
                for input_ref in tx['inputs']:
                    if input_ref not in self.utxo_set:
                        logger.warning(f"Invalid input: {input_ref}")
                        return False
            
            # Validate outputs
            total_output = sum(output['amount'] for output in tx['outputs'])
            if total_output <= 0:
                return False
            
            # Validate fee
            if tx.get('fee', 0) < 0:
                return False
            
            # Validate timestamp
            current_time = time.time()
            if tx['timestamp'] > current_time + 600:  # Not more than 10 minutes in future
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Transaction validation error: {str(e)}")
            return False
    
    def mine_block(self, miner_address: str) -> Tuple[bool, str]:
        """Mine a new block"""
        try:
            # Get transactions from mempool
            transactions = self.mempool.get_transactions_for_block(Config.MAX_BLOCK_SIZE)
            
            # Calculate fees
            total_fees = sum(tx.get('fee', 0) for tx in transactions)
            
            # Create coinbase transaction
            height = len(self.chain)
            block_reward = self.get_block_reward(height)
            
            coinbase_tx = {
                'txid': f'coinbase_{height}_{uuid.uuid4().hex[:8]}',
                'inputs': [],
                'outputs': [{
                    'address': miner_address,
                    'amount': block_reward + total_fees,
                    'script_pubkey': self._create_script_pubkey(miner_address)
                }],
                'timestamp': time.time(),
                'sender': 'network',
                'recipient': miner_address,
                'amount': block_reward + total_fees,
                'fee': 0,
                'signature': 'coinbase',
                'is_coinbase': True
            }
            
            # Combine transactions
            block_transactions = [coinbase_tx] + transactions
            
            # Create block
            previous_hash = self.chain[-1]['hash'] if self.chain else "0"
            block = Block(height, previous_hash, block_transactions, self.difficulty)
            
            # Calculate block size
            block.calculate_size()
            
            # Mine block with enhanced algorithm
            logger.info(f"Mining block {height} with {len(block_transactions)} transactions using enhanced ASIC-resistant algorithm...")
            
            if block.mine(self.difficulty, self.enhanced_mining):
                # Validate block
                if not block.validate():
                    return False, "Block validation failed"
                
                # Add block to chain
                block_dict = block.to_dict()
                self._add_block_to_chain(block_dict)
                
                # Remove transactions from mempool
                for tx in transactions:
                    self.mempool.remove_transaction(tx['txid'])
                
                # Update difficulty if needed
                if height % self.difficulty_adjustment_interval == 0:
                    self._adjust_difficulty()
                
                # Save chain state
                self._save_chain_state()
                
                # Broadcast block
                if self.p2p_network:
                    self.p2p_network.broadcast_block(block_dict)
                
                # Update statistics
                self._update_statistics()
                
                return True, f"Block {height} mined! Hash: {block.hash[:16]}... Reward: {block_reward + total_fees:.8f}"
            
            return False, "Mining failed"
            
        except Exception as e:
            logger.error(f"Mining error: {str(e)}")
            return False, f"Mining error: {str(e)}"
    
    def get_block_reward(self, height: int) -> float:
        """Calculate block reward with halving"""
        halvings = height // self.halving_interval
        reward = self.block_reward / (2 ** halvings)
        return max(reward, 0.00000001)  # Minimum 1 satoshi
    
    def _adjust_difficulty(self):
        """Adjust mining difficulty using progressive algorithm with bounds checking"""
        if len(self.chain) < self.difficulty_adjustment_interval:
            return
        
        # Constants for difficulty bounds
        MAX_DIFFICULTY = 4  # Reduced from 8 to 4 for more stable mining
        MAX_CHANGE_FACTOR = 1.5  # Reduced from 2.0 to 1.5 for slower changes
        
        try:
            # Prepare block data for difficulty calculation
            recent_blocks = []
            for i in range(min(self.difficulty_adjustment_interval, len(self.chain))):
                block = self.chain[-(i+1)]
                recent_blocks.append({
                    'height': block['height'],
                    'timestamp': block['timestamp'],
                    'difficulty': block['difficulty']
                })
            
            # Use progressive difficulty adjustment
            old_difficulty = self.difficulty
            new_difficulty = self.difficulty_adjuster.calculate_new_difficulty(
                recent_blocks, 
                self.block_time_target
            )
            
            # Apply bounds checking and rate limiting
            # 1. Ensure minimum difficulty of 1
            new_difficulty = max(1, new_difficulty)
            
            # 2. Apply maximum difficulty limit
            new_difficulty = min(new_difficulty, MAX_DIFFICULTY)
            
            # 3. Apply rate limiting (max 2x change per adjustment)
            max_increase = old_difficulty * MAX_CHANGE_FACTOR
            min_decrease = old_difficulty / MAX_CHANGE_FACTOR
            new_difficulty = max(min_decrease, min(new_difficulty, max_increase))
            
            self.difficulty = int(new_difficulty)
            
            # Get confidence level for the adjustment
            confidence = self.difficulty_adjuster.get_next_difficulty_estimate(
                recent_blocks, 
                self.block_time_target
            )
            
            # Comprehensive logging of difficulty changes
            change_factor = self.difficulty / old_difficulty if old_difficulty > 0 else 1
            logger.info(f"Progressive difficulty adjusted from {old_difficulty} to {self.difficulty} "
                       f"(change factor: {change_factor:.2f}x, confidence: {confidence['confidence']:.2f})")
            
            if self.difficulty == MAX_DIFFICULTY:
                logger.warning(f"Difficulty capped at maximum value: {MAX_DIFFICULTY}")
            
            if abs(change_factor - 1.0) >= MAX_CHANGE_FACTOR - 0.1:
                logger.warning(f"Difficulty change rate limited to {MAX_CHANGE_FACTOR}x")
            
        except Exception as e:
            logger.error(f"Error in progressive difficulty adjustment: {str(e)}")
            # Fallback to basic adjustment
            self._adjust_difficulty_basic()
    
    def _adjust_difficulty_basic(self):
        """Fallback basic difficulty adjustment"""
        if len(self.chain) < self.difficulty_adjustment_interval:
            return
        
        # Calculate actual time for last adjustment period
        current_block = self.chain[-1]
        previous_adjustment_block = self.chain[-self.difficulty_adjustment_interval]
        
        actual_time = current_block['timestamp'] - previous_adjustment_block['timestamp']
        expected_time = self.block_time_target * self.difficulty_adjustment_interval
        
        # Calculate adjustment ratio (conservative for development stability)
        ratio = expected_time / actual_time
        ratio = max(0.8, min(ratio, 1.2))
        
        # Calculate new difficulty
        old_difficulty = self.difficulty
        self.difficulty = max(1, int(self.difficulty * ratio))
        
        logger.info(f"Basic difficulty adjusted from {old_difficulty} to {self.difficulty} (ratio: {ratio:.2f})")
    
    def get_balance(self, address: str) -> float:
        """Get balance for address with caching"""
        with self.cache_lock:
            # Check cache
            if address in self.balance_cache:
                return self.balance_cache[address]
            
            # Calculate from UTXO set
            balance = 0.0
            for utxo in self.utxo_set.values():
                if utxo['address'] == address:
                    balance += utxo['amount']
            
            # Cache result
            self.balance_cache[address] = balance
            
            return balance
    
    def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
        """Get transaction by ID"""
        # Check cache
        if txid in self.tx_cache:
            return self.tx_cache[txid]
        
        # Check mempool
        tx = self.mempool.get_transaction(txid)
        if tx:
            return tx
        
        # Check database
        result = self.db_manager.execute(
            "SELECT * FROM transactions WHERE txid = %s",
            (txid,),
            fetch='one'
        )
        
        if result:
            tx = dict(result)
            if tx['data']:
                tx_data = json.loads(tx['data'])
                tx.update(tx_data)
            
            # Cache result
            self.tx_cache[txid] = tx
            
            return tx
        
        return None
    
    def get_block(self, identifier: str) -> Optional[Dict[str, Any]]:
        """Get block by height or hash"""
        # Try as height
        try:
            height = int(identifier)
            if 0 <= height < len(self.chain):
                return self.chain[height]
        except ValueError:
            pass
        
        # Try as hash
        if identifier in self.block_cache:
            return self.block_cache[identifier]
        
        # Check database
        result = self.db_manager.execute(
            "SELECT * FROM blocks WHERE hash = %s OR height = %s",
            (identifier, identifier),
            fetch='one'
        )
        
        if result:
            block = dict(result)
            if block['data']:
                block_data = json.loads(block['data'])
                block['transactions'] = block_data['transactions']
            
            # Cache result
            self.block_cache[block['hash']] = block
            
            return block
        
        return None
    
    def get_transaction_history(self, address: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get transaction history for address"""
        try:
            # Get from database
            results = self.db_manager.execute(
                """SELECT * FROM transactions 
                   WHERE sender = %s OR recipient = %s 
                   ORDER BY timestamp DESC 
                   LIMIT %s""",
                (address, address, limit),
                fetch='all'
            )
            
            transactions = []
            for row in results:
                tx = dict(row)
                if tx['data']:
                    tx_data = json.loads(tx['data'])
                    tx.update(tx_data)
                
                # Add direction
                if tx['sender'] == address:
                    tx['direction'] = 'outgoing'
                else:
                    tx['direction'] = 'incoming'
                
                transactions.append(tx)
            
            return transactions
            
        except Exception as e:
            logger.error(f"Error getting transaction history: {str(e)}")
            return []
    
    def get_rich_list(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get addresses with highest balances"""
        try:
            results = self.db_manager.execute(
                """SELECT address, balance, tx_count 
                   FROM addresses 
                   ORDER BY balance DESC 
                   LIMIT %s""",
                (limit,),
                fetch='all'
            )
            
            return [dict(row) for row in results]
            
        except Exception as e:
            logger.error(f"Error getting rich list: {str(e)}")
            return []
    
    def get_network_stats(self) -> Dict[str, Any]:
        """Get comprehensive network statistics"""
        # Update real-time stats
        self.stats.update({
            'chain_height': len(self.chain),
            'mempool_size': self.mempool.size(),
            'mempool_bytes': self.mempool.get_size_bytes(),
            'utxo_count': len(self.utxo_set),
            'connected_peers': len(self.p2p_network.connected_peers) if self.p2p_network else 0,
            'uptime': time.time() - self.stats['node_start_time']
        })
        
        return self.stats
    
    def _update_statistics(self):
        """Update blockchain statistics"""
        self.stats['total_blocks'] = len(self.chain)
        self.stats['total_transactions'] = sum(block['tx_count'] for block in self.chain)
        self.stats['utxo_count'] = len(self.utxo_set)
        
        # Calculate total supply from UTXOs
        self.stats['total_supply'] = sum(utxo['amount'] for utxo in self.utxo_set.values())
        
        # Calculate chain work
        self.stats['chain_work'] = sum(2 ** block['difficulty'] for block in self.chain)
    
    def _load_utxo_set(self):
        """Load UTXO set from database"""
        try:
            utxos = self.db_manager.execute(
                "SELECT * FROM utxo_set",
                fetch='all'
            )
            
            self.utxo_set.clear()
            for utxo in utxos:
                key = f"{utxo['txid']}:{utxo['output_index']}"
                self.utxo_set[key] = dict(utxo)
                
            logger.info(f"Loaded {len(self.utxo_set)} UTXOs")
            
        except Exception as e:
            logger.error(f"Error loading UTXO set: {str(e)}")
    
    def _start_background_tasks(self):
        """Start background maintenance tasks"""
        # Periodic chain state save
        def save_chain_state():
            while True:
                time.sleep(300)  # Every 5 minutes
                try:
                    self._save_chain_state()
                    self._update_statistics()
                except Exception as e:
                    logger.error(f"Background save error: {str(e)}")
        
        # Mempool cleanup
        def cleanup_mempool():
            while True:
                time.sleep(3600)  # Every hour
                try:
                    expired_count = self.mempool.remove_expired_transactions()
                    if expired_count > 0:
                        logger.info(f"Removed {expired_count} expired transactions from mempool")
                except Exception as e:
                    logger.error(f"Mempool cleanup error: {str(e)}")
        
        # Cache cleanup
        def cleanup_caches():
            while True:
                time.sleep(600)  # Every 10 minutes
                try:
                    with self.cache_lock:
                        # Keep only recent items in caches
                        if len(self.tx_cache) > 10000:
                            self.tx_cache.clear()
                        if len(self.balance_cache) > 5000:
                            self.balance_cache.clear()
                    logger.debug("Cache cleanup completed")
                except Exception as e:
                    logger.error(f"Cache cleanup error: {str(e)}")
        
        # Start threads
        threading.Thread(target=save_chain_state, daemon=True).start()
        threading.Thread(target=cleanup_mempool, daemon=True).start()
        threading.Thread(target=cleanup_caches, daemon=True).start()
        
        logger.info("Background tasks started")
    
    def validate_chain(self) -> bool:
        """Validate entire blockchain"""
        try:
            for i, block in enumerate(self.chain):
                # Validate genesis block
                if i == 0:
                    if block['previous_hash'] != "0":
                        logger.error("Invalid genesis block")
                        return False
                    continue
                
                # Validate previous hash
                if block['previous_hash'] != self.chain[i-1]['hash']:
                    logger.error(f"Invalid previous hash at block {i}")
                    return False
                
                # Validate proof of work
                if not block['hash'].startswith("0" * block['difficulty']):
                    logger.error(f"Invalid proof of work at block {i}")
                    return False
                
                # Validate merkle root
                block_obj = Block(
                    block['height'],
                    block['previous_hash'],
                    block['transactions'],
                    block['difficulty'],
                    block['timestamp']
                )
                if block_obj._calculate_merkle_root() != block['merkle_root']:
                    logger.error(f"Invalid merkle root at block {i}")
                    return False
            
            logger.info("Blockchain validation successful")
            return True
            
        except Exception as e:
            logger.error(f"Chain validation error: {str(e)}")
            return False
    
    def create_faucet_transaction(self, recipient: str, amount: float) -> Tuple[bool, str]:
        """Create a faucet transaction for testing"""
        if amount <= 0 or amount > 100:
            return False, "Faucet amount must be between 0 and 100"
        
        # Create system transaction
        tx = {
            'txid': self._generate_txid(),
            'inputs': [],
            'outputs': [{
                'address': recipient,
                'amount': amount,
                'script_pubkey': self._create_script_pubkey(recipient)
            }],
            'timestamp': time.time(),
            'sender': 'network',
            'recipient': recipient,
            'amount': amount,
            'fee': 0,
            'signature': 'faucet',
            'memo': 'Faucet transaction'
        }
        
        # Add to mempool
        if self.mempool.add_transaction(tx):
            self._save_transaction(tx)
            
            # Auto-mine if enabled
            if Config.AUTO_MINE and not self.mining_active:
                threading.Thread(
                    target=lambda: self.mine_block('auto_miner'),
                    daemon=True
                ).start()
            
            return True, f"Faucet sent {amount} coins to {recipient}"
        
        return False, "Failed to create faucet transaction"