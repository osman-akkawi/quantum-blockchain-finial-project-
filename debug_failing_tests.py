#!/usr/bin/env python3
"""
Debug the remaining failing tests
"""

import sys
import os
import traceback
import logging
import time

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from enhanced_mining import EnhancedMiningAlgorithm, ProgressiveDifficultyAdjustment

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_enhanced_mining_initialization():
    """Test that enhanced mining components initialize correctly"""
    try:
        print("Testing enhanced mining initialization...")
        
        # Test EnhancedMiningAlgorithm initialization
        mining_algo = EnhancedMiningAlgorithm()
        print(f"✓ EnhancedMiningAlgorithm created")
        
        # Check for expected attributes
        expected_attrs = ['memory_cache', 'cache_size', 'scrypt_params']
        missing_attrs = []
        
        for attr in expected_attrs:
            if hasattr(mining_algo, attr):
                print(f"  ✓ Has {attr}: {getattr(mining_algo, attr, 'N/A')}")
            else:
                print(f"  ✗ Missing {attr}")
                missing_attrs.append(attr)
        
        # Check actual attributes
        print("\nActual attributes:")
        for attr in dir(mining_algo):
            if not attr.startswith('_'):
                print(f"  - {attr}: {getattr(mining_algo, attr, 'N/A')}")
        
        # Test ProgressiveDifficultyAdjustment initialization
        diff_adjuster = ProgressiveDifficultyAdjustment()
        print(f"\n✓ ProgressiveDifficultyAdjustment created")
        
        expected_diff_attrs = ['adjustment_window', 'max_adjustment']
        for attr in expected_diff_attrs:
            if hasattr(diff_adjuster, attr):
                print(f"  ✓ Has {attr}: {getattr(diff_adjuster, attr)}")
            else:
                print(f"  ✗ Missing {attr}")
                missing_attrs.append(attr)
        
        if missing_attrs:
            print(f"\n⚠️ Missing attributes: {missing_attrs}")
            return False
        
        return True
        
    except Exception as e:
        print(f"✗ Enhanced mining initialization failed: {str(e)}")
        traceback.print_exc()
        return False

def test_hash_verification():
    """Test hash verification with enhanced mining"""
    try:
        print("\nTesting hash verification...")
        
        mining_algo = EnhancedMiningAlgorithm()
        
        # Create test data
        test_data = {
            'height': 1,
            'previous_hash': '0000000000000000000000000000000000000000000000000000000000000000',
            'timestamp': time.time(),
            'merkle_root': 'test_merkle_root',
            'difficulty': 2
        }
        
        print(f"Test data: {test_data}")
        
        # Mine with enhanced algorithm
        print("Starting mining...")
        success, nonce, block_hash = mining_algo.mine_block(test_data, 2, max_time=60)
        
        print(f"Mining result: success={success}, nonce={nonce}, hash={block_hash}")
        
        if success:
            print("Verifying hash...")
            
            # Simple verification test
            verification_result = mining_algo.verify_hash(test_data, nonce, block_hash, 2)
            
            if verification_result:
                print("✓ Hash verification passed")
                return True
            else:
                print("✗ Hash verification failed")
                return False
        else:
            print("✗ Enhanced mining failed during hash verification test")
            return False
            
    except Exception as e:
        print(f"✗ Hash verification test failed: {str(e)}")
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=== Debug Failing Tests ===")
    
    tests = [
        test_enhanced_mining_initialization,
        test_hash_verification
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n=== Results: {passed}/{total} tests passed ===")
    
    if passed == total:
        print("🎉 All debug tests passed!")
    else:
        print("⚠️ Some tests failed - check output above")