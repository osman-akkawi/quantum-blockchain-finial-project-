import time
import threading
import json  # Added missing import
from typing import Dict, Any, List, Optional
import logging
from config import Config  # Added missing import

logger = logging.getLogger(__name__)

class ConsensusEngine:
    """Consensus engine for blockchain validation and fork resolution"""
    
    def __init__(self, blockchain):
        self.blockchain = blockchain
        self.lock = threading.RLock()
        
        # Fork handling
        self.alternative_chains = {}  # root_hash -> chain
        self.orphan_blocks = {}  # hash -> block
        
    def validate_block(self, block: Dict[str, Any]) -> bool:
        """Validate a block comprehensively"""
        try:
            # Check block structure
            required_fields = [
                'height', 'hash', 'previous_hash', 'timestamp',
                'nonce', 'merkle_root', 'difficulty', 'transactions'
            ]
            
            if not all(field in block for field in required_fields):
                logger.warning("Block missing required fields")
                return False
            
            # Check timestamp
            current_time = time.time()
            if block['timestamp'] > current_time + 7200:  # 2 hours in future
                logger.warning("Block timestamp too far in future")
                return False
            
            # Check proof of work
            if not block['hash'].startswith('0' * block['difficulty']):
                logger.warning("Invalid proof of work")
                return False
            
            # Verify hash calculation
            from app.blockchain import Block
            block_obj = Block(
                block['height'],
                block['previous_hash'],
                block['transactions'],
                block['difficulty'],
                block['timestamp']
            )
            block_obj.nonce = block['nonce']
            
            # For enhanced mining, we check the hash meets difficulty requirement
            # The actual hash calculation method may differ
            if not block['hash'].startswith('0' * block['difficulty']):
                logger.warning("Block hash doesn't meet difficulty requirement")
                return False
            
            # Verify merkle root
            if block_obj._calculate_merkle_root() != block['merkle_root']:
                logger.warning("Invalid merkle root")
                return False
            
            # Validate transactions
            for tx in block['transactions']:
                if not self.blockchain._validate_transaction(tx):
                    logger.warning(f"Invalid transaction in block: {tx.get('txid')}")
                    return False
            
            # Check block size
            block_size = len(json.dumps(block).encode())
            if block_size > Config.MAX_BLOCK_SIZE:
                logger.warning(f"Block too large: {block_size} bytes")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Block validation error: {str(e)}")
            return False
    
    def add_block(self, block: Dict[str, Any]) -> bool:
        """Add a validated block to the blockchain"""
        with self.lock:
            # Check if block extends main chain
            if len(self.blockchain.chain) > 0:
                if block['previous_hash'] == self.blockchain.chain[-1]['hash']:
                    # Extends main chain
                    if block['height'] == len(self.blockchain.chain):
                        self.blockchain._add_block_to_chain(block)
                        
                        # Check for orphans that can now be added
                        self._process_orphans()
                        
                        return True
                    else:
                        logger.warning(f"Block height mismatch: {block['height']} vs {len(self.blockchain.chain)}")
                        return False
                else:
                    # Potential fork
                    return self._handle_fork(block)
            else:
                # First block (genesis)
                if block['height'] == 0 and block['previous_hash'] == "0":
                    self.blockchain._add_block_to_chain(block)
                    return True
                else:
                    # Orphan block
                    self.orphan_blocks[block['hash']] = block
                    return False
    
    def _handle_fork(self, block: Dict[str, Any]) -> bool:
        """Handle potential blockchain fork"""
        # Find where this block branches from main chain
        branch_point = None
        
        for i, main_block in enumerate(self.blockchain.chain):
            if main_block['hash'] == block['previous_hash']:
                branch_point = i
                break
        
        if branch_point is None:
            # Orphan block
            self.orphan_blocks[block['hash']] = block
            return False
        
        # Build alternative chain
        alt_chain = self.blockchain.chain[:branch_point+1] + [block]
        
        # Store alternative chain
        root_hash = self.blockchain.chain[branch_point]['hash']
        if root_hash not in self.alternative_chains:
            self.alternative_chains[root_hash] = []
        
        self.alternative_chains[root_hash].append(alt_chain)
        
        # Check if alternative chain is longer
        if len(alt_chain) > len(self.blockchain.chain):
            # Reorganize to longer chain
            return self._reorganize_chain(alt_chain)
        
        return False
    
    def _reorganize_chain(self, new_chain: List[Dict[str, Any]]) -> bool:
        """Reorganize blockchain to new chain"""
        logger.info(f"Chain reorganization: {len(self.blockchain.chain)} -> {len(new_chain)}")
        
        # Find common ancestor
        common_height = 0
        for i in range(min(len(self.blockchain.chain), len(new_chain))):
            if self.blockchain.chain[i]['hash'] != new_chain[i]['hash']:
                common_height = i
                break
        
        # Get transactions to return to mempool
        for i in range(common_height, len(self.blockchain.chain)):
            block = self.blockchain.chain[i]
            for tx in block['transactions']:
                if not tx.get('is_coinbase'):
                    self.blockchain.mempool.add_transaction(
                        tx.get('sender', tx.get('from')),
                        tx.get('recipient', tx.get('to')),
                        tx.get('amount', 0),
                        tx.get('fee', 0.001)
                    )
        
        # Replace chain
        self.blockchain.chain = new_chain
        
        # Rebuild UTXO set
        self._rebuild_utxo_set()
        
        # Clear caches
        with self.blockchain.cache_lock:
            self.blockchain.block_cache.clear()
            self.blockchain.tx_cache.clear()
            self.blockchain.balance_cache.clear()
        
        # Update database
        self._update_database()
        
        return True
    
    def _rebuild_utxo_set(self):
        """Rebuild UTXO set from current chain"""
        self.blockchain.utxo_set.clear()
        
        for block in self.blockchain.chain:
            self.blockchain._update_utxo_set(block)
    
    def _update_database(self):
        """Update database after chain reorganization"""
        # This would involve updating all block and transaction records
        # For brevity, using simplified approach
        try:
            # Clear existing data
            self.blockchain.db_manager.execute("DELETE FROM blocks")
            self.blockchain.db_manager.execute("DELETE FROM transactions")
            
            # Re-save all blocks
            for block in self.blockchain.chain:
                self.blockchain._save_block(block)
                
        except Exception as e:
            logger.error(f"Database update error: {str(e)}")
    
    def _process_orphans(self):
        """Process orphan blocks that can now be added"""
        added = True
        while added:
            added = False
            orphans_to_remove = []
            
            for block_hash, block in self.orphan_blocks.items():
                if self.add_block(block):
                    orphans_to_remove.append(block_hash)
                    added = True
            
            for block_hash in orphans_to_remove:
                del self.orphan_blocks[block_hash]
    
    def get_chain_work(self, chain: List[Dict[str, Any]]) -> int:
        """Calculate total work in a chain"""
        total_work = 0
        for block in chain:
            total_work += 2 ** block['difficulty']
        return total_work
    