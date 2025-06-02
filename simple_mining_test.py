#!/usr/bin/env python3
"""
Simple Enhanced Mining Test

A simplified test to verify the enhanced mining integration works correctly.
"""

import sys
import os
import time
import logging

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_enhanced_mining_import():
    """Test importing enhanced mining components"""
    try:
        from enhanced_mining import EnhancedMiningAlgorithm, ProgressiveDifficultyAdjustment
        logger.info("✓ Enhanced mining modules imported successfully")
        return True
    except Exception as e:
        logger.error(f"✗ Failed to import enhanced mining: {str(e)}")
        return False

def test_blockchain_import():
    """Test importing blockchain components"""
    try:
        from app.blockchain import Block
        logger.info("✓ Blockchain modules imported successfully")
        return True
    except Exception as e:
        logger.error(f"✗ Failed to import blockchain: {str(e)}")
        return False

def test_enhanced_mining_basic():
    """Test basic enhanced mining functionality"""
    try:
        from enhanced_mining import EnhancedMiningAlgorithm
        
        # Initialize mining algorithm
        mining_algo = EnhancedMiningAlgorithm()
        logger.info("✓ Enhanced mining algorithm initialized")
        
        # Test basic mining with simple data
        test_data = {
            'height': 1,
            'previous_hash': '0' * 64,
            'timestamp': time.time(),
            'merkle_root': 'test_merkle',
            'difficulty': 1
        }
        
        logger.info("Testing enhanced mining with difficulty 1...")
        success, nonce, block_hash = mining_algo.mine_block(test_data, 1)
        
        if success:
            logger.info(f"✓ Enhanced mining successful: hash={block_hash[:16]}..., nonce={nonce}")
            return True
        else:
            logger.error(f"✗ Enhanced mining failed")
            return False
            
    except Exception as e:
        logger.error(f"✗ Enhanced mining test failed: {str(e)}")
        return False

def test_block_mining_integration():
    """Test block mining with enhanced algorithm"""
    try:
        from app.blockchain import Block
        from enhanced_mining import EnhancedMiningAlgorithm
        
        # Create enhanced mining instance
        enhanced_mining = EnhancedMiningAlgorithm()
        
        # Create a simple test block
        test_transactions = [{
            'txid': 'simple_test_tx',
            'sender': 'test_sender',
            'recipient': 'test_recipient',
            'amount': 1.0,
            'fee': 0.01,
            'timestamp': time.time()
        }]
        
        block = Block(
            height=1,
            previous_hash='0' * 64,
            transactions=test_transactions,
            difficulty=1
        )
        
        logger.info("Testing block mining with enhanced algorithm...")
        
        # Mine the block
        start_time = time.time()
        success = block.mine(target_difficulty=1, enhanced_mining=enhanced_mining)
        mining_time = time.time() - start_time
        
        if success:
            logger.info(f"✓ Block mining successful in {mining_time:.2f}s")
            logger.info(f"  Block hash: {block.hash[:16]}...")
            logger.info(f"  Nonce: {block.nonce}")
            
            # Validate the block
            if block.validate():
                logger.info("✓ Block validation successful")
                return True
            else:
                logger.error("✗ Block validation failed")
                return False
        else:
            logger.error("✗ Block mining failed")
            return False
            
    except Exception as e:
        logger.error(f"✗ Block mining integration test failed: {str(e)}")
        return False

def test_difficulty_adjustment():
    """Test progressive difficulty adjustment"""
    try:
        from enhanced_mining import ProgressiveDifficultyAdjustment
        
        # Initialize difficulty adjuster
        diff_adjuster = ProgressiveDifficultyAdjustment()
        logger.info("✓ Progressive difficulty adjuster initialized")
        
        # Create mock block data
        mock_blocks = []
        base_time = time.time() - 3600  # 1 hour ago
        
        for i in range(5):
            mock_blocks.append({
                'height': i,
                'timestamp': base_time + (i * 600),  # 10 minutes apart
                'difficulty': 2
            })
        
        # Test difficulty calculation
        current_difficulty = 2
        new_difficulty = diff_adjuster.calculate_new_difficulty(mock_blocks, current_difficulty)
        
        logger.info(f"✓ Difficulty adjustment calculated: {new_difficulty}")
        
        # Test difficulty estimate
        estimate = diff_adjuster.get_next_difficulty_estimate(mock_blocks, current_difficulty)
        logger.info(f"✓ Difficulty estimate: {estimate['estimated_difficulty']} (confidence: {estimate['confidence']})")
        
        return True
        
    except Exception as e:
        logger.error(f"✗ Difficulty adjustment test failed: {str(e)}")
        return False

def main():
    """Run all simple tests"""
    print("\n" + "="*50)
    print("SIMPLE ENHANCED MINING INTEGRATION TEST")
    print("="*50)
    
    tests = [
        ("Import Enhanced Mining", test_enhanced_mining_import),
        ("Import Blockchain", test_blockchain_import),
        ("Enhanced Mining Basic", test_enhanced_mining_basic),
        ("Block Mining Integration", test_block_mining_integration),
        ("Difficulty Adjustment", test_difficulty_adjustment)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\nRunning: {test_name}")
        print("-" * 30)
        
        try:
            if test_func():
                passed += 1
                print(f"Result: PASSED")
            else:
                print(f"Result: FAILED")
        except Exception as e:
            print(f"Result: ERROR - {str(e)}")
    
    print("\n" + "="*50)
    print("SUMMARY")
    print("="*50)
    print(f"Tests Passed: {passed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        print("Enhanced mining integration is working correctly.")
        return True
    else:
        print(f"\n⚠️  {total-passed} TEST(S) FAILED")
        print("Please review the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)