"""Unit tests for blockchain module"""
import unittest
import time
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock

import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from app.blockchain import Blockchain, Block
from app.enhanced_mining import EnhancedMiningAlgorithm
from config import Config


class TestBlockchain(unittest.TestCase):
    """Test cases for Blockchain class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.blockchain = Blockchain()
        self.blockchain.db_path = os.path.join(self.temp_dir, 'test_blockchain.db')
        
    def tearDown(self):
        """Clean up test fixtures"""
        if hasattr(self.blockchain, 'db_connection') and self.blockchain.db_connection:
            self.blockchain.db_connection.close()
        
    def test_genesis_block_creation(self):
        """Test genesis block is created correctly"""
        self.assertEqual(len(self.blockchain.chain), 1)
        genesis = self.blockchain.chain[0]
        self.assertEqual(genesis['height'], 0)
        self.assertEqual(genesis['previous_hash'], '0')
        self.assertIsNotNone(genesis['hash'])
        
    def test_difficulty_bounds_checking(self):
        """Test difficulty adjustment has proper bounds"""
        # Test maximum difficulty limit
        self.blockchain.difficulty = 10
        self.blockchain._adjust_difficulty()
        self.assertLessEqual(self.blockchain.difficulty, 8)  # MAX_DIFFICULTY should be 8
        
        # Test minimum difficulty limit
        self.blockchain.difficulty = 0
        self.blockchain._adjust_difficulty()
        self.assertGreaterEqual(self.blockchain.difficulty, 1)
        
    def test_transaction_creation_validation(self):
        """Test transaction creation with proper validation"""
        # Test invalid amount
        result = self.blockchain.create_transaction(
            sender="test_sender",
            recipient="test_recipient", 
            amount=-1,
            wif="test_wif",
            proofs=[],
            memo="test"
        )
        self.assertFalse(result[0])
        self.assertIn("amount", result[1].lower())
        
    def test_block_validation(self):
        """Test block validation logic"""
        # Create a valid block
        block_data = {
            'height': 1,
            'previous_hash': self.blockchain.chain[-1]['hash'],
            'transactions': [],
            'difficulty': 2,
            'timestamp': time.time()
        }
        
        block = Block(
            block_data['height'],
            block_data['previous_hash'],
            block_data['transactions'],
            block_data['difficulty'],
            block_data['timestamp']
        )
        
        # Test valid block
        self.assertTrue(self.blockchain._validate_block(block.__dict__))
        
    def test_mining_timeout_handling(self):
        """Test mining operations have timeout handling"""
        with patch.object(self.blockchain, 'mining_algorithm') as mock_mining:
            mock_mining.mine_block.return_value = (False, None, None)  # Simulate timeout
            
            result = self.blockchain.mine_block("test_miner")
            self.assertFalse(result[0])
            
    def test_utxo_management(self):
        """Test UTXO set management"""
        initial_utxo_count = len(self.blockchain.utxo_set)
        
        # Create a test transaction
        tx = {
            'txid': 'test_tx_001',
            'inputs': [],
            'outputs': [{
                'address': 'test_address',
                'amount': 10.0,
                'script_pubkey': 'test_script'
            }],
            'timestamp': time.time()
        }
        
        # Process transaction
        block = {
            'height': 1,
            'transactions': [tx]
        }
        
        self.blockchain._update_utxo_set(block)
        
        # Check UTXO was added
        self.assertGreater(len(self.blockchain.utxo_set), initial_utxo_count)
        
    def test_chain_validation(self):
        """Test blockchain validation"""
        # Test valid chain
        self.assertTrue(self.blockchain.validate_chain())
        
        # Test invalid chain (corrupt hash)
        if len(self.blockchain.chain) > 0:
            original_hash = self.blockchain.chain[-1]['hash']
            self.blockchain.chain[-1]['hash'] = 'invalid_hash'
            self.assertFalse(self.blockchain.validate_chain())
            self.blockchain.chain[-1]['hash'] = original_hash
            
    def test_balance_calculation(self):
        """Test balance calculation accuracy"""
        test_address = "test_address_123"
        
        # Initially should be 0
        balance = self.blockchain.get_balance(test_address)
        self.assertEqual(balance, 0.0)
        
        # Add some UTXOs
        self.blockchain.utxo_set[f"tx1:0"] = {
            'address': test_address,
            'amount': 10.0,
            'txid': 'tx1',
            'output_index': 0
        }
        
        balance = self.blockchain.get_balance(test_address)
        self.assertEqual(balance, 10.0)
        

class TestBlock(unittest.TestCase):
    """Test cases for Block class"""
    
    def test_block_creation(self):
        """Test block creation with valid parameters"""
        transactions = []
        block = Block(
            height=1,
            previous_hash="prev_hash",
            transactions=transactions,
            difficulty=2,
            timestamp=time.time()
        )
        
        self.assertEqual(block.height, 1)
        self.assertEqual(block.previous_hash, "prev_hash")
        self.assertEqual(block.difficulty, 2)
        self.assertIsNotNone(block.merkle_root)
        
    def test_merkle_root_calculation(self):
        """Test merkle root calculation"""
        transactions = [
            {'txid': 'tx1', 'data': 'test1'},
            {'txid': 'tx2', 'data': 'test2'}
        ]
        
        block = Block(
            height=1,
            previous_hash="prev_hash",
            transactions=transactions,
            difficulty=2,
            timestamp=time.time()
        )
        
        # Merkle root should be consistent
        root1 = block._calculate_merkle_root()
        root2 = block._calculate_merkle_root()
        self.assertEqual(root1, root2)
        
    def test_block_hash_calculation(self):
        """Test block hash calculation"""
        block = Block(
            height=1,
            previous_hash="prev_hash",
            transactions=[],
            difficulty=2,
            timestamp=1234567890
        )
        
        # Hash should be deterministic
        hash1 = block.calculate_hash()
        hash2 = block.calculate_hash()
        self.assertEqual(hash1, hash2)
        
        # Hash should change with different data
        block.timestamp = 1234567891
        hash3 = block.calculate_hash()
        self.assertNotEqual(hash1, hash3)
        

class TestDifficultyAdjustment(unittest.TestCase):
    """Test cases for difficulty adjustment algorithms"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.blockchain = Blockchain()
        
    def test_difficulty_adjustment_bounds(self):
        """Test difficulty adjustment respects bounds"""
        # Create blocks with varying timestamps to trigger adjustment
        for i in range(15):  # More than adjustment interval
            block = {
                'height': i + 1,
                'timestamp': time.time() + i * 10,  # 10 second intervals
                'difficulty': 2,
                'hash': f'hash_{i}',
                'previous_hash': 'prev_hash',
                'transactions': [],
                'merkle_root': 'merkle_root',
                'nonce': 0
            }
            self.blockchain.chain.append(block)
            
        original_difficulty = self.blockchain.difficulty
        self.blockchain._adjust_difficulty()
        
        # Difficulty should be within bounds
        self.assertGreaterEqual(self.blockchain.difficulty, 1)
        self.assertLessEqual(self.blockchain.difficulty, 8)  # MAX_DIFFICULTY
        
    def test_difficulty_change_rate_limiting(self):
        """Test difficulty changes are rate limited"""
        original_difficulty = self.blockchain.difficulty
        
        # Simulate extreme timing conditions
        for i in range(15):
            block = {
                'height': i + 1,
                'timestamp': time.time() + i * 1,  # Very fast blocks
                'difficulty': 2,
                'hash': f'hash_{i}',
                'previous_hash': 'prev_hash',
                'transactions': [],
                'merkle_root': 'merkle_root',
                'nonce': 0
            }
            self.blockchain.chain.append(block)
            
        self.blockchain._adjust_difficulty()
        
        # Change should not exceed 2x
        change_ratio = self.blockchain.difficulty / original_difficulty
        self.assertLessEqual(change_ratio, 2.0)
        self.assertGreaterEqual(change_ratio, 0.5)
        

if __name__ == '__main__':
    unittest.main()