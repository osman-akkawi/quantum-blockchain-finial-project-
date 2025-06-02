import heapq
import time
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
import threading
import asyncio
from sortedcontainers import SortedList
import logging

logger = logging.getLogger(__name__)

@dataclass(order=True)
class TransactionPriority:
    """Transaction with priority for heap operations"""
    priority: float = field(compare=True)
    timestamp: float = field(compare=False)
    tx: Dict[str, Any] = field(compare=False)

class OptimizedMempool:
    """Optimized mempool with efficient transaction selection"""
    
    def __init__(self, max_size: int = 50000, max_bytes: int = 300000000):
        self.max_size = max_size
        self.max_bytes = max_bytes
        
        # Primary storage
        self.transactions: Dict[str, Dict[str, Any]] = {}
        
        # Priority queue for fee ordering
        self.priority_queue: List[TransactionPriority] = []
        
        # Indexes for fast lookup
        self.by_sender: Dict[str, Set[str]] = {}
        self.by_recipient: Dict[str, Set[str]] = {}
        self.by_fee_rate: SortedList = SortedList()
        
        # Transaction dependencies
        self.dependencies: Dict[str, Set[str]] = {}
        self.dependents: Dict[str, Set[str]] = {}
        
        # Size tracking
        self.total_size = 0
        self.total_bytes = 0
        
        # Thread safety
        self.lock = threading.RLock()
        
        # Statistics
        self.stats = {
            'added': 0,
            'removed': 0,
            'rejected': 0,
            'expired': 0
        }
    
    def add_transaction(self, tx: Dict[str, Any]) -> Tuple[bool, str]:
        """Add transaction to mempool"""
        with self.lock:
            txid = tx['txid']
            
            # Check if already exists
            if txid in self.transactions:
                return False, "Transaction already in mempool"
            
            # Calculate size and fee rate
            tx_size = len(json.dumps(tx))
            fee = tx.get('fee', 0)
            fee_rate = fee / (tx_size / 1000.0)  # Fee per KB
            
            # Check mempool limits
            if self.total_size >= self.max_size:
                # Try to evict lower fee transactions
                if not self._evict_transactions(1):
                    self.stats['rejected'] += 1
                    return False, "Mempool full"
            
            if self.total_bytes + tx_size > self.max_bytes:
                # Try to evict by size
                if not self._evict_by_size(tx_size):
                    self.stats['rejected'] += 1
                    return False, "Mempool size limit reached"
            
            # Validate dependencies
            for input_ref in tx.get('inputs', []):
                if isinstance(input_ref, dict):
                    parent_txid = input_ref.get('txid')
                    if parent_txid and parent_txid not in self.transactions:
                        # Parent not in mempool, check if confirmed
                        # This would need blockchain reference
                        pass
            
            # Add to mempool
            tx_entry = {
                **tx,
                'fee_rate': fee_rate,
                'size': tx_size,
                'received_at': time.time()
            }
            
            self.transactions[txid] = tx_entry
            self.total_size += 1
            self.total_bytes += tx_size
            
            # Update indexes
            self._update_indexes_add(tx_entry)
            
            # Add to priority queue
            priority = -fee_rate  # Negative for max heap behavior
            heapq.heappush(
                self.priority_queue,
                TransactionPriority(priority, time.time(), tx_entry)
            )
            
            self.stats['added'] += 1
            
            return True, "Transaction added to mempool"
    
    def _update_indexes_add(self, tx: Dict[str, Any]):
        """Update indexes when adding transaction"""
        txid = tx['txid']
        
        # Sender index
        sender = tx.get('sender')
        if sender:
            if sender not in self.by_sender:
                self.by_sender[sender] = set()
            self.by_sender[sender].add(txid)
        
        # Recipient index
        recipient = tx.get('recipient')
        if recipient:
            if recipient not in self.by_recipient:
                self.by_recipient[recipient] = set()
            self.by_recipient[recipient].add(txid)
        
        # Fee rate index
        self.by_fee_rate.add((tx['fee_rate'], txid))
        
        # Dependencies
        for input_ref in tx.get('inputs', []):
            if isinstance(input_ref, dict):
                parent_txid = input_ref.get('txid')
                if parent_txid and parent_txid in self.transactions:
                    if parent_txid not in self.dependents:
                        self.dependents[parent_txid] = set()
                    self.dependents[parent_txid].add(txid)
                    
                    if txid not in self.dependencies:
                        self.dependencies[txid] = set()
                    self.dependencies[txid].add(parent_txid)
    
    def remove_transaction(self, txid: str) -> bool:
        """Remove transaction from mempool"""
        with self.lock:
            if txid not in self.transactions:
                return False
            
            tx = self.transactions[txid]
            
            # Remove from main storage
            del self.transactions[txid]
            self.total_size -= 1
            self.total_bytes -= tx['size']
            
            # Update indexes
            self._update_indexes_remove(tx)
            
            # Remove dependents
            if txid in self.dependents:
                for dependent_txid in self.dependents[txid]:
                    self.remove_transaction(dependent_txid)
                del self.dependents[txid]
            
            self.stats['removed'] += 1
            
            return True
    
    def _update_indexes_remove(self, tx: Dict[str, Any]):
        """Update indexes when removing transaction"""
        txid = tx['txid']
        
        # Sender index
        sender = tx.get('sender')
        if sender and sender in self.by_sender:
            self.by_sender[sender].discard(txid)
            if not self.by_sender[sender]:
                del self.by_sender[sender]
        
        # Recipient index
        recipient = tx.get('recipient')
        if recipient and recipient in self.by_recipient:
            self.by_recipient[recipient].discard(txid)
            if not self.by_recipient[recipient]:
                del self.by_recipient[recipient]
        
        # Fee rate index
        self.by_fee_rate.discard((tx['fee_rate'], txid))
        
        # Dependencies
        if txid in self.dependencies:
            for parent_txid in self.dependencies[txid]:
                if parent_txid in self.dependents:
                    self.dependents[parent_txid].discard(txid)
            del self.dependencies[txid]
    
    def get_transactions_for_block(self, max_size: int, max_count: int = 1000) -> List[Dict[str, Any]]:
        """Get optimal set of transactions for next block"""
        with self.lock:
            selected_txs = []
            selected_size = 0
            selected_txids = set()
            
            # Sort by fee rate (already in sorted list)
            for fee_rate, txid in reversed(self.by_fee_rate):
                if txid in selected_txids:
                    continue
                
                tx = self.transactions.get(txid)
                if not tx:
                    continue
                
                # Check size limit
                if selected_size + tx['size'] > max_size:
                    continue
                
                # Check count limit
                if len(selected_txs) >= max_count:
                    break
                
                # Check dependencies
                can_include = True
                if txid in self.dependencies:
                    for dep_txid in self.dependencies[txid]:
                        if dep_txid not in selected_txids:
                            can_include = False
                            break
                
                if can_include:
                    selected_txs.append(tx)
                    selected_size += tx['size']
                    selected_txids.add(txid)
            
            return selected_txs
    
    def _evict_transactions(self, count: int) -> bool:
        """Evict lowest fee transactions"""
        if len(self.by_fee_rate) < count:
            return False
        
        evicted = 0
        for fee_rate, txid in list(self.by_fee_rate)[:count]:
            if self.remove_transaction(txid):
                evicted += 1
        
        return evicted >= count
    
    def _evict_by_size(self, required_size: int) -> bool:
        """Evict transactions to free up space"""
        freed_size = 0
        
        for fee_rate, txid in list(self.by_fee_rate):
            if freed_size >= required_size:
                return True
            
            tx = self.transactions.get(txid)
            if tx:
                freed_size += tx['size']
                self.remove_transaction(txid)
        
        return freed_size >= required_size
    
    def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
        """Get transaction by ID"""
        with self.lock:
            return self.transactions.get(txid)
    
    def get_transactions_by_address(self, address: str) -> List[Dict[str, Any]]:
        """Get all transactions for an address"""
        with self.lock:
            txids = set()
            
            # From sender
            if address in self.by_sender:
                txids.update(self.by_sender[address])
            
            # From recipient
            if address in self.by_recipient:
                txids.update(self.by_recipient[address])
            
            return [self.transactions[txid] for txid in txids if txid in self.transactions]
    
    def cleanup_expired(self, max_age: int = 86400) -> int:
        """Remove expired transactions"""
        with self.lock:
            current_time = time.time()
            expired_txids = []
            
            for txid, tx in self.transactions.items():
                if current_time - tx['received_at'] > max_age:
                    expired_txids.append(txid)
            
            for txid in expired_txids:
                self.remove_transaction(txid)
                self.stats['expired'] += 1
            
            return len(expired_txids)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get mempool statistics"""
        with self.lock:
            if not self.transactions:
                return {
                    'size': 0,
                    'bytes': 0,
                    'total_fees': 0,
                    'min_fee_rate': 0,
                    'max_fee_rate': 0,
                    'avg_fee_rate': 0,
                    **self.stats
                }
            
            fee_rates = [tx['fee_rate'] for tx in self.transactions.values()]
            total_fees = sum(tx.get('fee', 0) for tx in self.transactions.values())
            
            return {
                'size': self.total_size,
                'bytes': self.total_bytes,
                'total_fees': total_fees,
                'min_fee_rate': min(fee_rates),
                'max_fee_rate': max(fee_rates),
                'avg_fee_rate': sum(fee_rates) / len(fee_rates),
                'by_sender_count': len(self.by_sender),
                'by_recipient_count': len(self.by_recipient),
                **self.stats
            }