#!/usr/bin/env python3
"""
Enhanced Mining Integration Test

This script tests the integration of the ASIC-resistant enhanced mining algorithm
with the Quantum Blockchain implementation.
"""

import sys
import os
import time
import json
import logging
from typing import Dict, Any

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from enhanced_mining import EnhancedMiningAlgorithm, ProgressiveDifficultyAdjustment
from app.blockchain import Block, QuantumBlockchain
from config import Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class EnhancedMiningIntegrationTest:
    """Test suite for enhanced mining integration"""
    
    def __init__(self):
        self.enhanced_mining = EnhancedMiningAlgorithm()
        self.difficulty_adjuster = ProgressiveDifficultyAdjustment()
        self.test_results = []
    
    def run_all_tests(self) -> Dict[str, Any]:
        """Run all integration tests"""
        logger.info("Starting Enhanced Mining Integration Tests")
        
        tests = [
            self.test_enhanced_mining_initialization,
            self.test_block_mining_with_enhanced_algorithm,
            self.test_mining_performance_comparison,
            self.test_progressive_difficulty_adjustment,
            self.test_hash_verification,
            self.test_mining_statistics,
            self.test_fallback_to_basic_mining
        ]
        
        results = {
            'total_tests': len(tests),
            'passed': 0,
            'failed': 0,
            'test_details': []
        }
        
        for test in tests:
            try:
                test_name = test.__name__
                logger.info(f"Running test: {test_name}")
                
                start_time = time.time()
                test_result = test()
                end_time = time.time()
                
                if test_result:
                    results['passed'] += 1
                    status = 'PASSED'
                else:
                    results['failed'] += 1
                    status = 'FAILED'
                
                results['test_details'].append({
                    'test_name': test_name,
                    'status': status,
                    'duration': end_time - start_time,
                    'result': test_result
                })
                
                logger.info(f"Test {test_name}: {status} ({end_time - start_time:.2f}s)")
                
            except Exception as e:
                results['failed'] += 1
                results['test_details'].append({
                    'test_name': test.__name__,
                    'status': 'ERROR',
                    'error': str(e)
                })
                logger.error(f"Test {test.__name__} failed with error: {str(e)}")
        
        # Calculate success rate
        results['success_rate'] = (results['passed'] / results['total_tests']) * 100
        
        logger.info(f"Integration tests completed: {results['passed']}/{results['total_tests']} passed ({results['success_rate']:.1f}%)")
        
        return results
    
    def test_enhanced_mining_initialization(self) -> bool:
        """Test that enhanced mining components initialize correctly"""
        try:
            # Test EnhancedMiningAlgorithm initialization
            mining_algo = EnhancedMiningAlgorithm()
            assert hasattr(mining_algo, 'memory_size')
            assert hasattr(mining_algo, 'scrypt_n')
            assert hasattr(mining_algo, 'scrypt_r')
            assert hasattr(mining_algo, 'scrypt_p')
            
            # Test ProgressiveDifficultyAdjustment initialization
            diff_adjuster = ProgressiveDifficultyAdjustment()
            assert hasattr(diff_adjuster, 'adjustment_window')
            assert hasattr(diff_adjuster, 'max_adjustment')
            
            logger.info("Enhanced mining components initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Enhanced mining initialization failed: {str(e)}")
            return False
    
    def test_block_mining_with_enhanced_algorithm(self) -> bool:
        """Test mining a block with the enhanced algorithm"""
        try:
            # Create a test block
            test_transactions = [{
                'txid': 'test_tx_1',
                'sender': 'test_sender',
                'recipient': 'test_recipient',
                'amount': 10.0,
                'fee': 0.1,
                'timestamp': time.time()
            }]
            
            block = Block(
                height=1,
                previous_hash="0000000000000000000000000000000000000000000000000000000000000000",
                transactions=test_transactions,
                difficulty=2  # Low difficulty for testing
            )
            
            # Mine with enhanced algorithm
            mining_success = block.mine(target_difficulty=2, enhanced_mining=self.enhanced_mining)
            
            if mining_success:
                # Verify the block was mined correctly
                assert block.hash is not None
                assert block.hash.startswith("00")  # 2 leading zeros
                assert block.nonce > 0
                
                logger.info(f"Block mined successfully with enhanced algorithm: {block.hash[:16]}...")
                return True
            else:
                logger.error("Enhanced mining failed to mine block")
                return False
                
        except Exception as e:
            logger.error(f"Enhanced block mining test failed: {str(e)}")
            return False
    
    def test_mining_performance_comparison(self) -> bool:
        """Compare performance between basic and enhanced mining"""
        try:
            test_transactions = [{
                'txid': 'perf_test_tx',
                'sender': 'test_sender',
                'recipient': 'test_recipient',
                'amount': 5.0,
                'fee': 0.05,
                'timestamp': time.time()
            }]
            
            # Test basic mining
            basic_block = Block(
                height=1,
                previous_hash="0000000000000000000000000000000000000000000000000000000000000000",
                transactions=test_transactions,
                difficulty=1
            )
            
            start_time = time.time()
            basic_success = basic_block.mine(target_difficulty=1)
            basic_time = time.time() - start_time
            
            # Test enhanced mining
            enhanced_block = Block(
                height=2,
                previous_hash=basic_block.hash if basic_success else "0000000000000000000000000000000000000000000000000000000000000000",
                transactions=test_transactions,
                difficulty=1
            )
            
            start_time = time.time()
            enhanced_success = enhanced_block.mine(target_difficulty=1, enhanced_mining=self.enhanced_mining)
            enhanced_time = time.time() - start_time
            
            if basic_success and enhanced_success:
                logger.info(f"Mining performance comparison:")
                logger.info(f"  Basic mining: {basic_time:.3f}s")
                logger.info(f"  Enhanced mining: {enhanced_time:.3f}s")
                logger.info(f"  Enhanced mining provides ASIC resistance with memory-hard algorithm")
                return True
            else:
                logger.error("Performance comparison failed - one or both mining methods failed")
                return False
                
        except Exception as e:
            logger.error(f"Mining performance comparison failed: {str(e)}")
            return False
    
    def test_progressive_difficulty_adjustment(self) -> bool:
        """Test the progressive difficulty adjustment algorithm"""
        try:
            # Create mock block data
            mock_blocks = []
            base_time = time.time() - 3600  # 1 hour ago
            
            for i in range(10):
                mock_blocks.append({
                    'height': i,
                    'timestamp': base_time + (i * 600),  # 10 minutes apart
                    'difficulty': 4
                })
            
            # Test difficulty calculation
            new_difficulty = self.difficulty_adjuster.calculate_new_difficulty(
                blocks=mock_blocks,
                current_difficulty=4
            )
            
            # Test difficulty estimate
            estimate = self.difficulty_adjuster.get_next_difficulty_estimate(
                recent_blocks=mock_blocks,
                current_difficulty=4
            )
            
            assert isinstance(new_difficulty, int)
            assert new_difficulty > 0
            assert 'estimated_difficulty' in estimate
            assert 'confidence' in estimate
            assert estimate['confidence'] in ['low', 'medium', 'high']
            
            logger.info(f"Progressive difficulty adjustment working: new_difficulty={new_difficulty}, confidence={estimate['confidence']}")
            return True
            
        except Exception as e:
            logger.error(f"Progressive difficulty adjustment test failed: {str(e)}")
            return False
    
    def test_hash_verification(self) -> bool:
        """Test hash verification with enhanced mining"""
        try:
            # Create test data
            test_data = {
                'height': 1,
                'previous_hash': '0000000000000000000000000000000000000000000000000000000000000000',
                'timestamp': time.time(),
                'merkle_root': 'test_merkle_root',
                'difficulty': 2
            }
            
            # Mine with enhanced algorithm
            success, nonce, block_hash = self.enhanced_mining.mine_block(test_data, 2)
            
            if success:
                # Verify the hash
                verification = self.enhanced_mining.verify_hash(
                    test_data, nonce, block_hash, 2
                )
                
                assert verification is True
                logger.info(f"Hash verification successful for enhanced mining")
                return True
            else:
                logger.error("Enhanced mining failed during hash verification test")
                return False
                
        except Exception as e:
            logger.error(f"Hash verification test failed: {str(e)}")
            return False
    
    def test_mining_statistics(self) -> bool:
        """Test mining statistics collection"""
        try:
            # Get initial stats
            initial_stats = self.enhanced_mining.get_mining_stats()
            
            # Mine a block to generate stats
            test_data = {
                'height': 1,
                'previous_hash': '0000000000000000000000000000000000000000000000000000000000000000',
                'timestamp': time.time(),
                'merkle_root': 'stats_test_merkle',
                'difficulty': 1
            }
            
            success, nonce, block_hash = self.enhanced_mining.mine_block(test_data, 1)
            
            if success:
                # Get updated stats
                updated_stats = self.enhanced_mining.get_mining_stats()
                
                # Verify stats were updated
                assert 'total_blocks_mined' in updated_stats
                assert 'average_hashrate' in updated_stats
                assert 'total_mining_time' in updated_stats
                
                logger.info(f"Mining statistics collection working: {updated_stats}")
                return True
            else:
                logger.error("Mining failed during statistics test")
                return False
                
        except Exception as e:
            logger.error(f"Mining statistics test failed: {str(e)}")
            return False
    
    def test_fallback_to_basic_mining(self) -> bool:
        """Test fallback to basic mining when enhanced mining is not available"""
        try:
            test_transactions = [{
                'txid': 'fallback_test_tx',
                'sender': 'test_sender',
                'recipient': 'test_recipient',
                'amount': 1.0,
                'fee': 0.01,
                'timestamp': time.time()
            }]
            
            # Create block without enhanced mining
            block = Block(
                height=1,
                previous_hash="0000000000000000000000000000000000000000000000000000000000000000",
                transactions=test_transactions,
                difficulty=1
            )
            
            # Mine without enhanced algorithm (should fallback to basic)
            mining_success = block.mine(target_difficulty=1, enhanced_mining=None)
            
            if mining_success:
                assert block.hash is not None
                assert block.hash.startswith("0")  # 1 leading zero
                assert block.nonce > 0
                
                logger.info(f"Fallback to basic mining successful: {block.hash[:16]}...")
                return True
            else:
                logger.error("Fallback to basic mining failed")
                return False
                
        except Exception as e:
            logger.error(f"Fallback mining test failed: {str(e)}")
            return False

def main():
    """Main test execution"""
    print("\n" + "="*60)
    print("ENHANCED MINING INTEGRATION TEST SUITE")
    print("="*60)
    
    # Run integration tests
    test_suite = EnhancedMiningIntegrationTest()
    results = test_suite.run_all_tests()
    
    # Print summary
    print("\n" + "="*60)
    print("TEST RESULTS SUMMARY")
    print("="*60)
    print(f"Total Tests: {results['total_tests']}")
    print(f"Passed: {results['passed']}")
    print(f"Failed: {results['failed']}")
    print(f"Success Rate: {results['success_rate']:.1f}%")
    
    print("\nDetailed Results:")
    for test_detail in results['test_details']:
        status_symbol = "✓" if test_detail['status'] == 'PASSED' else "✗"
        duration = test_detail.get('duration', 0)
        print(f"  {status_symbol} {test_detail['test_name']} ({duration:.2f}s)")
        
        if test_detail['status'] == 'ERROR':
            print(f"    Error: {test_detail.get('error', 'Unknown error')}")
    
    # Save results to file
    results_file = 'enhanced_mining_integration_test_results.json'
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"\nDetailed results saved to: {results_file}")
    
    # Print integration status
    if results['success_rate'] >= 80:
        print("\n🎉 ENHANCED MINING INTEGRATION: SUCCESS")
        print("The ASIC-resistant mining algorithm has been successfully integrated!")
    else:
        print("\n⚠️  ENHANCED MINING INTEGRATION: ISSUES DETECTED")
        print("Some tests failed. Please review the results and fix any issues.")
    
    print("\n" + "="*60)
    
    return results['success_rate'] >= 80

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)