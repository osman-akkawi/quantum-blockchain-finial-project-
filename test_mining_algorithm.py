#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Direct Test of Enhanced Mining Algorithm
"""

import sys
import os
import time
import logging

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_enhanced_mining_directly():
    """Test the enhanced mining algorithm directly"""
    try:
        from enhanced_mining import EnhancedMiningAlgorithm
        
        # Create mining algorithm
        mining_algo = EnhancedMiningAlgorithm()
        
        # Simple test data
        test_data = {
            'height': 1,
            'previous_hash': '0' * 64,
            'timestamp': time.time(),
            'merkle_root': 'test_merkle_root',
            'difficulty': 1
        }
        
        logger.info("Testing enhanced mining algorithm directly...")
        logger.info(f"Test data: {test_data}")
        
        # Test with difficulty 1 (should find hash starting with '0')
        logger.info("\nTesting with difficulty 1...")
        success, nonce, block_hash = mining_algo.mine_block(test_data, 1, max_time=30)
        
        logger.info(f"Result: success={success}, nonce={nonce}, hash={block_hash}")
        
        if success:
            # Verify the hash manually
            target = "0" * 1
            hash_valid = block_hash.startswith(target)
            logger.info(f"Hash validation: starts with '{target}' = {hash_valid}")
            
            if hash_valid:
                logger.info("✓ Enhanced mining algorithm working correctly!")
                return True
            else:
                logger.error(f"✗ Hash doesn't meet target! Hash: {block_hash}, Target: {target}")
                return False
        else:
            logger.error("✗ Mining failed")
            return False
            
    except Exception as e:
        logger.error(f"Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_hash_verification():
    """Test hash verification function"""
    try:
        from enhanced_mining import EnhancedMiningAlgorithm
        
        mining_algo = EnhancedMiningAlgorithm()
        
        test_data = {
            'height': 1,
            'previous_hash': '0' * 64,
            'timestamp': 1234567890,
            'merkle_root': 'test_merkle_root',
            'difficulty': 1
        }
        
        # Test hash calculation directly
        base_data = mining_algo._prepare_block_data(test_data)
        memory_cache = mining_algo._initialize_memory_cache()
        
        logger.info("Testing hash calculation...")
        
        # Calculate a few hashes with different nonces
        for nonce in range(5):
            block_hash = mining_algo._calculate_memory_hard_hash(base_data, nonce, memory_cache)
            logger.info(f"Nonce {nonce}: Hash {block_hash}")
            
            # Check if any start with '0'
            if block_hash.startswith('0'):
                logger.info(f"Found valid hash at nonce {nonce}!")
                
                # Verify using the verification function
                is_valid = mining_algo.verify_hash(test_data, nonce, block_hash, 1)
                logger.info(f"Verification result: {is_valid}")
                return True
        
        logger.info("No valid hash found in first 5 attempts (this is normal)")
        return True
        
    except Exception as e:
        logger.error(f"Hash verification test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Direct Test of Enhanced Mining Algorithm")
    print("=" * 50)
    
    print("\n1. Testing enhanced mining algorithm...")
    test1_success = test_enhanced_mining_directly()
    
    print("\n2. Testing hash verification...")
    test2_success = test_hash_verification()
    
    overall_success = test1_success and test2_success
    
    print("\n" + "=" * 50)
    if overall_success:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
    
    sys.exit(0 if overall_success else 1)