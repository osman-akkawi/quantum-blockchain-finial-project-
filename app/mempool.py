import time
import threading
import heapq
import json  # Added missing import
from typing import Dict, List, Any, Optional
from collections import defaultdict
import logging


from config import Config

logger = logging.getLogger(__name__)

class EnhancedMempool:
    """Enhanced mempool with fee prioritization and transaction management"""
    
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.transactions = {}  # txid -> transaction
        self.tx_by_fee = []  # Min heap of (-fee_rate, txid)
        self.tx_by_time = {}  # txid -> timestamp
        self.tx_by_sender = defaultdict(set)  # sender -> set of txids
        self.tx_by_recipient = defaultdict(set)  # recipient -> set of txids
        self.tx_dependencies = defaultdict(set)  # txid -> set of dependent txids
        
        self.lock = threading.RLock()
        self.size_bytes = 0
        self.max_size = Config.MAX_MEMPOOL_SIZE
        self.min_relay_fee = Config.MIN_RELAY_FEE
        self.expiry_time = Config.MEMPOOL_EXPIRY
        
        # Load mempool from database
        self._load_from_db()
    
    def _load_from_db(self):
        """Load mempool from database on startup"""
        try:
            results = self.db_manager.execute(
                "SELECT txid, data FROM mempool",
                fetch='all'
            )
            
            if results:
                for row in results:
                    tx = json.loads(row['data'])
                    self.add_transaction(tx, save_to_db=False)
                
                logger.info(f"Loaded {len(results)} transactions from mempool")
                
        except Exception as e:
            logger.error(f"Error loading mempool: {str(e)}")
    
    def add_transaction(self, tx: Dict[str, Any], save_to_db: bool = True) -> bool:
        """Add transaction to mempool with validation"""
        with self.lock:
            txid = tx['txid']
            
            # Check if already exists
            if txid in self.transactions:
                return False
            
            # Calculate fee rate
            tx_size = len(json.dumps(tx).encode())
            fee = tx.get('fee', 0)
            fee_rate = fee / (tx_size / 1000)  # Fee per KB
            
            # Check minimum fee
            if fee_rate < self.min_relay_fee and tx.get('sender') != 'network':
                logger.warning(f"Transaction {txid} rejected: fee too low")
                return False
            
            # Check mempool size
            if self.size() >= self.max_size:
                # Remove lowest fee transaction
                if not self._evict_transaction():
                    logger.warning(f"Mempool full, cannot add transaction {txid}")
                    return False
            
            # Add to mempool
            self.transactions[txid] = tx
            self.tx_by_time[txid] = time.time()
            self.size_bytes += tx_size
            
            # Add to fee heap
            heapq.heappush(self.tx_by_fee, (-fee_rate, txid))
            
            # Update indices
            sender = tx.get('sender')
            if sender:
                self.tx_by_sender[sender].add(txid)
            
            recipient = tx.get('recipient')
            if recipient:
                self.tx_by_recipient[recipient].add(txid)
            
            # Track dependencies
            for input_ref in tx.get('inputs', []):
                if isinstance(input_ref, dict):
                    parent_txid = input_ref.get('txid')
                    if parent_txid and parent_txid in self.transactions:
                        self.tx_dependencies[parent_txid].add(txid)
            
            # Save to database
            if save_to_db:
                self._save_transaction(tx, fee_rate)
            
            logger.debug(f"Added transaction {txid} to mempool")
            return True
    
    def _save_transaction(self, tx: Dict[str, Any], fee_rate: float):
        """Save transaction to database"""
        try:
            tx_size = len(json.dumps(tx).encode())
            
            self.db_manager.execute(
                """INSERT INTO mempool (txid, data, fee_rate, size, received_at)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (txid) DO NOTHING""",
                (tx['txid'], json.dumps(tx), fee_rate, tx_size, time.time())
            )
        except Exception as e:
            logger.error(f"Error saving mempool transaction: {str(e)}")
    
    def remove_transaction(self, txid: str) -> bool:
        """Remove transaction from mempool"""
        with self.lock:
            if txid not in self.transactions:
                return False
            
            tx = self.transactions[txid]
            
            # Remove from indices
            sender = tx.get('sender')
            if sender and txid in self.tx_by_sender[sender]:
                self.tx_by_sender[sender].remove(txid)
                if not self.tx_by_sender[sender]:
                    del self.tx_by_sender[sender]
            
            recipient = tx.get('recipient')
            if recipient and txid in self.tx_by_recipient[recipient]:
                self.tx_by_recipient[recipient].remove(txid)
                if not self.tx_by_recipient[recipient]:
                    del self.tx_by_recipient[recipient]
            
            # Remove dependencies
            if txid in self.tx_dependencies:
                # Remove dependent transactions
                for dependent_txid in self.tx_dependencies[txid]:
                    self.remove_transaction(dependent_txid)
                del self.tx_dependencies[txid]
            
            # Remove from mempool
            del self.transactions[txid]
            del self.tx_by_time[txid]
            
            # Update size
            tx_size = len(json.dumps(tx).encode())
            self.size_bytes -= tx_size
            
            # Remove from database
            try:
                self.db_manager.execute(
                    "DELETE FROM mempool WHERE txid = %s",
                    (txid,)
                )
            except Exception as e:
                logger.error(f"Error removing transaction from db: {str(e)}")
            
            return True
    
    def _evict_transaction(self) -> bool:
        """Evict lowest fee transaction"""
        with self.lock:
            # Clean up fee heap
            while self.tx_by_fee:
                fee_rate, txid = heapq.heappop(self.tx_by_fee)
                if txid in self.transactions:
                    self.remove_transaction(txid)
                    return True
            
            return False
    
    def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
        """Get transaction by ID"""
        with self.lock:
            return self.transactions.get(txid)
    
    def get_transactions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get transactions sorted by fee rate"""
        with self.lock:
            # Get transactions with fee rates
            tx_list = []
            for txid, tx in self.transactions.items():
                tx_size = len(json.dumps(tx).encode())
                fee_rate = tx.get('fee', 0) / (tx_size / 1000)
                tx_list.append((fee_rate, tx))
            
            # Sort by fee rate (highest first)
            tx_list.sort(key=lambda x: x[0], reverse=True)
            
            # Return limited list
            return [tx for _, tx in tx_list[:limit]]
    
    def get_transactions_for_block(self, max_size: int) -> List[Dict[str, Any]]:
        """Get transactions for next block with size limit"""
        with self.lock:
            selected_txs = []
            total_size = 0
            
            # Get sorted transactions
            sorted_txs = self.get_transactions(limit=self.size())
            
            for tx in sorted_txs:
                tx_size = len(json.dumps(tx).encode())
                
                # Check size limit
                if total_size + tx_size > max_size:
                    continue
                
                # Check dependencies
                can_include = True
                for input_ref in tx.get('inputs', []):
                    if isinstance(input_ref, dict):
                        parent_txid = input_ref.get('txid')
                        if parent_txid and parent_txid in self.transactions:
                            # Parent must be included first
                            parent_included = any(
                                t['txid'] == parent_txid for t in selected_txs
                            )
                            if not parent_included:
                                can_include = False
                                break
                
                if can_include:
                    selected_txs.append(tx)
                    total_size += tx_size
            
            return selected_txs
    
    def remove_expired_transactions(self) -> int:
        """Remove expired transactions"""
        with self.lock:
            current_time = time.time()
            expired_txids = []
            
            for txid, timestamp in self.tx_by_time.items():
                if current_time - timestamp > self.expiry_time:
                    expired_txids.append(txid)
            
            for txid in expired_txids:
                self.remove_transaction(txid)
            
            return len(expired_txids)
    
    def get_transactions_by_address(self, address: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get transactions involving an address"""
        with self.lock:
            txids = set()
            
            # Get transactions where address is sender
            if address in self.tx_by_sender:
                txids.update(self.tx_by_sender[address])
            
            # Get transactions where address is recipient
            if address in self.tx_by_recipient:
                txids.update(self.tx_by_recipient[address])
            
            # Get transaction data
            transactions = []
            for txid in txids:
                if txid in self.transactions:
                    transactions.append(self.transactions[txid])
            
            # Sort by timestamp
            transactions.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
            
            return transactions[:limit]
    
    def size(self) -> int:
        """Get number of transactions in mempool"""
        with self.lock:
            return len(self.transactions)
    
    def get_size_bytes(self) -> int:
        """Get total size of mempool in bytes"""
        with self.lock:
            return self.size_bytes
    
    def get_stats(self) -> Dict[str, Any]:
        """Get mempool statistics"""
        with self.lock:
            total_fees = sum(tx.get('fee', 0) for tx in self.transactions.values())
            
            # Calculate fee rate distribution
            fee_rates = []
            for tx in self.transactions.values():
                tx_size = len(json.dumps(tx).encode())
                fee_rate = tx.get('fee', 0) / (tx_size / 1000)
                fee_rates.append(fee_rate)
            
            fee_rates.sort()
            
            return {
                'size': self.size(),
                'bytes': self.size_bytes,
                'total_fees': total_fees,
                'min_fee_rate': fee_rates[0] if fee_rates else 0,
                'max_fee_rate': fee_rates[-1] if fee_rates else 0,
                'avg_fee_rate': sum(fee_rates) / len(fee_rates) if fee_rates else 0,
                'median_fee_rate': fee_rates[len(fee_rates) // 2] if fee_rates else 0
            }
    
    def clear(self):
        """Clear all transactions from mempool"""
        with self.lock:
            self.transactions.clear()
            self.tx_by_fee.clear()
            self.tx_by_time.clear()
            self.tx_by_sender.clear()
            self.tx_by_recipient.clear()
            self.tx_dependencies.clear()
            self.size_bytes = 0
            
            # Clear database
            try:
                self.db_manager.execute("DELETE FROM mempool")
            except Exception as e:
                logger.error(f"Error clearing mempool database: {str(e)}")