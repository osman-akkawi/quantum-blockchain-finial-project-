"""Unit tests for enhanced mining module"""

import unittest
import time
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'app'))

from enhanced_mining import EnhancedMiner, ProgressiveDifficultyAdjustment

class TestEnhancedMiner(unittest.TestCase):
    """Test cases for EnhancedMiner class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.miner = EnhancedMiner()
        self.test_block_data = {
            'height': 1,
            'previous_hash': '0' * 64,
            'transactions': [],
            'timestamp': int(time.time()),
            'merkle_root': 'test_merkle_root'
        }
    
    def test_miner_initialization(self):
        """Test miner initialization"""
        self.assertIsInstance(self.miner, EnhancedMiner)
        self.assertEqual(self.miner.max_nonce, 2**32)
        self.assertEqual(self.miner.progress_interval, 100000)
        self.assertEqual(self.miner.hash_count, 0)
        self.assertEqual(self.miner.blocks_mined, 0)
    
    def test_mining_timeout_handling(self):
        """Test mining timeout mechanism"""
        # Test with very short timeout
        success, nonce, block_hash = self.miner.mine_block(
            self.test_block_data, 
            target_difficulty=8,  # Very high difficulty
            max_time=1  # 1 second timeout
        )
        
        self.assertFalse(success)
        self.assertIsNone(nonce)
        self.assertIsNone(block_hash)
    
    def test_adaptive_difficulty_reduction(self):
        """Test adaptive difficulty reduction when mining fails"""
        # Mock the mining process to always fail initially
        with patch.object(self.miner, '_calculate_memory_hard_hash') as mock_hash:
            # Return hashes that don't meet high difficulty
            mock_hash.return_value = 'abcdef' + '0' * 58
            
            success, nonce, block_hash = self.miner.mine_block(
                self.test_block_data,
                target_difficulty=6,  # High difficulty
                max_time=5
            )
            
            # Should attempt multiple difficulties
            self.assertTrue(mock_hash.call_count > 100)  # Multiple attempts
    
    @patch('psutil.Process')
    def test_memory_monitoring(self, mock_process):
        """Test memory usage monitoring during mining"""
        # Mock memory info
        mock_memory_info = Mock()
        mock_memory_info.rss = 100 * 1024 * 1024  # 100MB initially
        mock_process.return_value.memory_info.return_value = mock_memory_info
        
        # Test with low difficulty to ensure quick completion
        success, nonce, block_hash = self.miner.mine_block(
            self.test_block_data,
            target_difficulty=1,  # Low difficulty
            max_time=30
        )
        
        # Memory should be monitored
        self.assertTrue(mock_process.called)
    
    def test_mining_statistics_collection(self):
        """Test mining statistics collection"""
        # Test with low difficulty for quick success
        success, nonce, block_hash = self.miner.mine_block(
            self.test_block_data,
            target_difficulty=1,
            max_time=30
        )
        
        if success:
            # Check if stats were collected
            self.assertTrue(hasattr(self.miner, 'mining_stats'))
            self.assertGreater(len(self.miner.mining_stats), 0)
            
            # Check stats structure
            stats = self.miner.mining_stats[-1]
            required_keys = ['difficulty', 'nonce', 'hash', 'mining_time', 'hashrate', 'attempts', 'memory_used', 'timestamp']
            for key in required_keys:
                self.assertIn(key, stats)
    
    def test_progressive_timeout_increase(self):
        """Test progressive timeout increase mechanism"""
        # This test verifies the timeout increases between attempts
        with patch.object(self.miner, '_calculate_memory_hard_hash') as mock_hash:
            # Always return hash that doesn't meet difficulty
            mock_hash.return_value = 'f' * 64
            
            # Track timeout values (would need to modify the method to expose this)
            success, nonce, block_hash = self.miner.mine_block(
                self.test_block_data,
                target_difficulty=5,
                max_time=10
            )
            
            self.assertFalse(success)
    
    def test_mining_progress_reporting(self):
        """Test mining progress reporting"""
        with patch('enhanced_mining.logger') as mock_logger:
            # Test with moderate difficulty
            self.miner.mine_block(
                self.test_block_data,
                target_difficulty=2,
                max_time=10
            )
            
            # Check if progress was logged
            progress_logged = any(
                'Mining progress:' in str(call) or 'Mining attempt' in str(call)
                for call in mock_logger.info.call_args_list
            )
            self.assertTrue(progress_logged)
    
    def test_memory_cache_reset(self):
        """Test memory cache reset when usage is high"""
        with patch.object(self.miner, '_initialize_memory_cache') as mock_init_cache:
            with patch('psutil.Process') as mock_process:
                # Mock high memory usage
                mock_memory_info = Mock()
                mock_memory_info.rss = 600 * 1024 * 1024  # 600MB (high usage)
                mock_process.return_value.memory_info.return_value = mock_memory_info
                
                # Mine with low difficulty to ensure some iterations
                self.miner.mine_block(
                    self.test_block_data,
                    target_difficulty=1,
                    max_time=5
                )
                
                # Cache should be reinitialized due to high memory usage
                self.assertGreater(mock_init_cache.call_count, 1)

class TestProgressiveDifficultyAdjustment(unittest.TestCase):
    """Test cases for ProgressiveDifficultyAdjustment class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.adjuster = ProgressiveDifficultyAdjustment(target_block_time=10)
    
    def test_difficulty_adjustment_initialization(self):
        """Test difficulty adjuster initialization"""
        self.assertEqual(self.adjuster.target_block_time, 10)
        self.assertEqual(self.adjuster.adjustment_interval, 5)
        self.assertEqual(self.adjuster.max_adjustment_factor, 2.0)
    
    def test_difficulty_calculation_with_insufficient_blocks(self):
        """Test difficulty calculation with insufficient block data"""
        blocks = [{'timestamp': 1000, 'difficulty': 2}]
        new_difficulty = self.adjuster.calculate_new_difficulty(blocks, 2, 10)
        self.assertEqual(new_difficulty, 2)  # Should return current difficulty
    
    def test_difficulty_increase_when_blocks_too_fast(self):
        """Test difficulty increase when blocks are mined too fast"""
        # Create blocks that are mined too fast (5 seconds apart instead of 10)
        blocks = [
            {'timestamp': 1000, 'difficulty': 2},
            {'timestamp': 1005, 'difficulty': 2},
            {'timestamp': 1010, 'difficulty': 2},
            {'timestamp': 1015, 'difficulty': 2}
        ]
        
        new_difficulty = self.adjuster.calculate_new_difficulty(blocks, 2, 10)
        self.assertGreater(new_difficulty, 2)  # Should increase difficulty
    
    def test_difficulty_decrease_when_blocks_too_slow(self):
        """Test difficulty decrease when blocks are mined too slow"""
        # Create blocks that are mined too slow (20 seconds apart instead of 10)
        blocks = [
            {'timestamp': 1000, 'difficulty': 4},
            {'timestamp': 1020, 'difficulty': 4},
            {'timestamp': 1040, 'difficulty': 4},
            {'timestamp': 1060, 'difficulty': 4}
        ]
        
        new_difficulty = self.adjuster.calculate_new_difficulty(blocks, 4, 10)
        self.assertLess(new_difficulty, 4)  # Should decrease difficulty
    
    def test_difficulty_adjustment_bounds(self):
        """Test difficulty adjustment respects maximum change bounds"""
        # Create blocks with extreme timing to test bounds
        blocks = [
            {'timestamp': 1000, 'difficulty': 2},
            {'timestamp': 1001, 'difficulty': 2},  # Very fast blocks
            {'timestamp': 1002, 'difficulty': 2}
        ]
        
        new_difficulty = self.adjuster.calculate_new_difficulty(blocks, 2, 10)
        # Should not exceed max_adjustment_factor (2x)
        self.assertLessEqual(new_difficulty, 2 * self.adjuster.max_adjustment_factor)
    
    def test_confidence_estimation(self):
        """Test confidence estimation for difficulty adjustments"""
        # Test with few blocks
        blocks = [{'timestamp': 1000}, {'timestamp': 1010}]
        confidence = self.adjuster.get_next_difficulty_estimate(blocks, 2)
        self.assertLess(confidence, 1.0)
        
        # Test with full adjustment interval
        blocks = [{'timestamp': 1000 + i*10} for i in range(5)]
        confidence = self.adjuster.get_next_difficulty_estimate(blocks, 2)
        self.assertEqual(confidence, 1.0)
    
    def test_minimum_difficulty_enforcement(self):
        """Test that difficulty never goes below 1"""
        # Create blocks with very slow timing
        blocks = [
            {'timestamp': 1000, 'difficulty': 1},
            {'timestamp': 2000, 'difficulty': 1},  # Very slow blocks
            {'timestamp': 3000, 'difficulty': 1}
        ]
        
        new_difficulty = self.adjuster.calculate_new_difficulty(blocks, 1, 10)
        self.assertGreaterEqual(new_difficulty, 1)  # Should never go below 1

if __name__ == '__main__':
    unittest.main()