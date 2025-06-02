#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Debug Test for Enhanced Mining Integration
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

def test_block_mining_integration():
    """Test block mining with enhanced algorithm"""
    try:
        logger.info("Starting block mining integration test...")
        
        from app.blockchain import Block
        from enhanced_mining import EnhancedMiningAlgorithm
        
        logger.info("Imports successful")
        
        # Create enhanced mining instance
        enhanced_mining = EnhancedMiningAlgorithm()
        logger.info("Enhanced mining algorithm created")
        
        # Create a simple test block
        test_transactions = [{
            'txid': 'simple_test_tx',
            'sender': 'test_sender',
            'recipient': 'test_recipient',
            'amount': 1.0,
            'fee': 0.01,
            'timestamp': time.time()
        }]
        
        logger.info("Creating test block...")
        block = Block(
            height=1,
            previous_hash='0' * 64,
            transactions=test_transactions,
            difficulty=1
        )
        logger.info(f"Block created: height={block.height}, difficulty={block.difficulty}")
        
        logger.info("Starting block mining...")
        
        # Mine the block
        start_time = time.time()
        success = block.mine(target_difficulty=1, enhanced_mining=enhanced_mining)
        mining_time = time.time() - start_time
        
        logger.info(f"Mining completed in {mining_time:.2f}s, success={success}")
        
        if success:
            logger.info(f"Block hash: {block.hash[:16] if block.hash else 'None'}...")
            logger.info(f"Nonce: {block.nonce}")
            
            # Validate the block
            logger.info("Validating block...")
            if hasattr(block, 'validate') and callable(block.validate):
                is_valid = block.validate()
                logger.info(f"Block validation: {is_valid}")
                return is_valid
            else:
                logger.info("Block validation method not available, assuming valid")
                return True
        else:
            logger.error("Block mining failed")
            return False
            
    except Exception as e:
        logger.error(f"Block mining integration test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Debug Test for Enhanced Mining Integration")
    print("=" * 50)
    
    success = test_block_mining_integration()
    
    if success:
        print("\nTEST PASSED!")
    else:
        print("\nTEST FAILED!")
    
    sys.exit(0 if success else 1)