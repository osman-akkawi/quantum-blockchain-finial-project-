#!/usr/bin/env python3
"""
Debug individual enhanced mining integration tests
"""

import sys
import os
import traceback
import logging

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
        print(f"  - Has memory_cache: {hasattr(mining_algo, 'memory_cache')}")
        print(f"  - Has cache_size: {hasattr(mining_algo, 'cache_size')}")
        print(f"  - Has scrypt_params: {hasattr(mining_algo, 'scrypt_params')}")
        
        # Test ProgressiveDifficultyAdjustment initialization
        diff_adjuster = ProgressiveDifficultyAdjustment()
        print(f"✓ ProgressiveDifficultyAdjustment created")
        print(f"  - Has adjustment_window: {hasattr(diff_adjuster, 'adjustment_window')}")
        print(f"  - Has max_adjustment: {hasattr(diff_adjuster, 'max_adjustment')}")
        
        return True
        
    except Exception as e:
        print(f"✗ Enhanced mining initialization failed: {str(e)}")
        traceback.print_exc()
        return False

def test_mining_statistics():
    """Test mining statistics collection"""
    try:
        print("\nTesting mining statistics...")
        
        mining_algo = EnhancedMiningAlgorithm()
        
        # Get initial stats
        initial_stats = mining_algo.get_mining_stats()
        print(f"✓ Got initial stats: {initial_stats}")
        
        # Check required fields
        required_fields = ['total_blocks_mined', 'average_hashrate', 'total_mining_time']
        for field in required_fields:
            if field in initial_stats:
                print(f"  ✓ Has {field}: {initial_stats[field]}")
            else:
                print(f"  ✗ Missing {field}")
                return False
        
        return True
        
    except Exception as e:
        print(f"✗ Mining statistics test failed: {str(e)}")
        traceback.print_exc()
        return False

def test_progressive_difficulty_adjustment():
    """Test progressive difficulty adjustment"""
    try:
        print("\nTesting progressive difficulty adjustment...")
        
        diff_adjuster = ProgressiveDifficultyAdjustment()
        print(f"✓ ProgressiveDifficultyAdjustment created")
        
        # Create sample blocks for testing
        import time
        base_time = time.time() - 3600
        sample_blocks = []
        for i in range(2020):
            sample_blocks.append({
                'height': i,
                'timestamp': base_time + i * 600,  # 10 minute intervals
                'hash': f'hash_{i}'
            })
        
        # Test difficulty calculation
        new_difficulty = diff_adjuster.calculate_new_difficulty(
            blocks=sample_blocks,
            current_difficulty=2
        )
        print(f"✓ Difficulty adjustment calculated: {new_difficulty}")
        
        # Test difficulty estimation
        estimate = diff_adjuster.get_next_difficulty_estimate(
            recent_blocks=sample_blocks[-100:],
            current_difficulty=2
        )
        print(f"✓ Difficulty estimate: {estimate}")
        
        return True
        
    except Exception as e:
        print(f"✗ Progressive difficulty adjustment test failed: {str(e)}")
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=== Enhanced Mining Integration Debug Tests ===")
    
    tests = [
        test_enhanced_mining_initialization,
        test_mining_statistics,
        test_progressive_difficulty_adjustment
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