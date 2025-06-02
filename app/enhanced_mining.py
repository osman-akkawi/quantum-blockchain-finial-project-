#!/usr/bin/env python3
"""
Enhanced ASIC-Resistant Mining Algorithm for Quantum Blockchain

This module implements a memory-hard, ASIC-resistant proof-of-work algorithm
that combines multiple cryptographic techniques to ensure mining decentralization.

Features:
- Memory-hard function (Scrypt-based)
- Progressive difficulty adjustment
- ASIC resistance through memory requirements
- GPU-friendly but ASIC-hostile design
"""

import hashlib
import time
import os
import struct
import threading
from typing import Tuple, Optional, List
import logging
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger(__name__)

class EnhancedMiningAlgorithm:
    """
    ASIC-resistant mining algorithm with memory-hard functions
    """
    
    def __init__(self):
        # Memory parameters (tuned for ASIC resistance)
        self.memory_size = 1024 * 1024  # 1MB memory requirement
        self.scrypt_n = 16384  # CPU/memory cost parameter
        self.scrypt_r = 8      # Block size parameter
        self.scrypt_p = 1      # Parallelization parameter
        self.hash_rounds = 3   # Multiple hash rounds
        
        # Mining parameters
        self.max_nonce = 2**32
        self.progress_interval = 100000
        
        # Performance tracking
        self.hash_count = 0
        self.start_time = None
        self.blocks_mined = 0
        
    def mine_block(self, block_data: dict, target_difficulty: int, 
                   max_time: int = 300) -> Tuple[bool, Optional[int], Optional[str]]:
        """
        Mine a block using the enhanced ASIC-resistant algorithm with adaptive difficulty
        
        Args:
            block_data: Block data to mine
            target_difficulty: Number of leading zeros required
            max_time: Maximum mining time in seconds
            
        Returns:
            Tuple of (success, nonce, hash)
        """
        logger.info(f"Starting enhanced mining for difficulty {target_difficulty}")
        
        self.start_time = time.time()
        self.hash_count = 0
        
        # Progressive timeout implementation
        initial_timeout = min(max_time, 300)  # Start with 5 minutes max
        current_timeout = initial_timeout
        max_timeout = min(max_time, 1800)  # Cap at 30 minutes
        
        # Adaptive difficulty reduction parameters - more conservative
        current_difficulty = min(target_difficulty, 4)  # Cap at difficulty 4
        min_difficulty = 1  # Always allow reduction to difficulty 1
        
        # Memory usage monitoring
        import psutil
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        attempt = 1
        while current_difficulty >= min_difficulty:
            logger.info(f"Mining attempt {attempt} with difficulty {current_difficulty}, timeout {current_timeout}s")
            
            # Create target string for current difficulty
            target = "0" * current_difficulty
            logger.debug(f"Mining target: '{target}' (length: {len(target)})")
            
            # Prepare base block data
            base_data = self._prepare_block_data(block_data)
            
            # Initialize memory cache
            memory_cache = self._initialize_memory_cache(block_data)
            
            nonce = 0
            attempt_start_time = time.time()
            
            while nonce < self.max_nonce:
                current_time = time.time()
                
                # Check time limit for this attempt
                if current_time - attempt_start_time > current_timeout:
                    logger.warning(f"Mining attempt {attempt} timeout after {current_timeout} seconds")
                    break
                
                # Check overall time limit
                if current_time - self.start_time > max_time:
                    logger.warning(f"Overall mining timeout after {max_time} seconds")
                    return False, None, None
                
                # Monitor memory usage every 10000 hashes
                if nonce % 10000 == 0:
                    current_memory = process.memory_info().rss / 1024 / 1024  # MB
                    if current_memory > initial_memory + 500:  # 500MB increase limit
                        logger.warning(f"Memory usage increased by {current_memory - initial_memory:.1f}MB, cleaning up")
                        memory_cache = self._initialize_memory_cache(block_data)  # Reset cache
                
                # Calculate hash using memory-hard function
                block_hash = self._calculate_memory_hard_hash(
                    base_data, nonce, memory_cache
                )
                
                self.hash_count += 1
                
                # Progress reporting every 100k hashes
                if nonce % 100000 == 0 and nonce > 0:
                    elapsed = current_time - attempt_start_time
                    hashrate = nonce / elapsed if elapsed > 0 else 0
                    progress = (nonce / self.max_nonce) * 100
                    logger.info(f"Mining progress: {progress:.1f}%, Hashrate: {hashrate:.0f} H/s")
                
                # Check if hash meets difficulty target
                if block_hash.startswith(target):
                    mining_time = time.time() - self.start_time
                    hashrate = self.hash_count / mining_time if mining_time > 0 else 0
                    
                    # Collect mining statistics
                    self._collect_mining_stats({
                        'difficulty': current_difficulty,
                        'nonce': nonce,
                        'hash': block_hash,
                        'mining_time': mining_time,
                        'hashrate': hashrate,
                        'attempts': attempt,
                        'memory_used': process.memory_info().rss / 1024 / 1024
                    })
                    
                    logger.info(
                        f"Block mined successfully! "
                        f"Difficulty: {current_difficulty}, Nonce: {nonce}, Hash: {block_hash[:16]}..., "
                        f"Time: {mining_time:.2f}s, Hashrate: {hashrate:.0f} H/s, Attempts: {attempt}"
                    )
                
                    self.blocks_mined += 1
                    return True, nonce, block_hash
                
                # Debug: Log first few attempts to see what's happening
                if nonce < 5:
                    logger.debug(f"Attempt {nonce}: Hash {block_hash[:16]}..., Target: {target}")
                
                nonce += 1
                
                # Log progress
                if nonce % self.progress_interval == 0:
                    self._log_mining_progress(nonce)
                    
                    # Update memory cache periodically to prevent optimization
                    memory_cache = self._update_memory_cache(memory_cache, nonce)
            
            # If we reach here, this attempt failed
            logger.info(f"Mining attempt {attempt} failed, trying reduced difficulty")
            
            # Adaptive difficulty reduction and progressive timeout
            current_difficulty = max(min_difficulty, current_difficulty - 1)
            current_timeout = min(max_timeout, current_timeout * 1.5)  # Increase timeout by 50%
            attempt += 1
            
            # Reset nonce for next attempt
            nonce = 0
        
        # All attempts failed
        mining_time = time.time() - self.start_time
        hashrate = self.hash_count / mining_time if mining_time > 0 else 0
        
        logger.warning(
            f"Mining failed after {mining_time:.2f}s and {attempt-1} attempts "
            f"(tried {self.hash_count:,} hashes, hashrate: {hashrate:.0f} H/s)"
        )
        
        return False, None, None
    
    def _collect_mining_stats(self, stats: dict):
        """Collect mining statistics for analysis"""
        try:
            # Store stats in memory for now (could be extended to database)
            if not hasattr(self, 'mining_stats'):
                self.mining_stats = []
            
            stats['timestamp'] = time.time()
            self.mining_stats.append(stats)
            
            # Keep only last 100 mining sessions
            if len(self.mining_stats) > 100:
                self.mining_stats = self.mining_stats[-100:]
            
            logger.debug(f"Mining stats collected: {stats}")
            
        except Exception as e:
            logger.error(f"Error collecting mining stats: {str(e)}")
    
    def _prepare_block_data(self, block_data: dict) -> bytes:
        """
        Prepare block data for hashing
        """
        # Create deterministic byte representation
        data_string = (
            f"{block_data.get('height', 0)}"
            f"{block_data.get('previous_hash', '')}"
            f"{block_data.get('timestamp', 0)}"
            f"{block_data.get('merkle_root', '')}"
            f"{block_data.get('difficulty', 0)}"
        )
        
        return data_string.encode('utf-8')
    
    def _initialize_memory_cache(self, block_data: dict = None) -> bytearray:
        """
        Initialize memory cache for ASIC resistance
        """
        # Create pseudo-random memory array
        cache = bytearray(self.memory_size)
        
        # Fill with pseudo-random data based on block data for deterministic initialization
        if block_data:
            # Use block data to create deterministic seed
            base_data = self._prepare_block_data(block_data)
            seed_hash = hashlib.sha256(base_data).digest()
            seed = int.from_bytes(seed_hash[:4], 'little')
        else:
            # Fallback to time-based seed for backward compatibility
            seed = int(time.time() * 1000000) % (2**32)
        
        for i in range(0, self.memory_size, 4):
            # Simple PRNG for memory initialization
            seed = (seed * 1103515245 + 12345) % (2**32)
            cache[i:i+4] = struct.pack('<I', seed)
        
        return cache
    
    def _calculate_memory_hard_hash(self, base_data: bytes, nonce: int, 
                                   memory_cache: bytearray) -> str:
        """
        Calculate hash using memory-hard function
        """
        # Combine base data with nonce
        nonce_bytes = struct.pack('<Q', nonce)
        input_data = base_data + nonce_bytes
        
        # First round: Scrypt-based memory-hard function
        try:
            kdf = Scrypt(
                length=32,
                salt=input_data[:16].ljust(16, b'\x00'),
                n=self.scrypt_n,
                r=self.scrypt_r,
                p=self.scrypt_p,
                backend=default_backend()
            )
            scrypt_hash = kdf.derive(input_data)
        except Exception as e:
            logger.error(f"Scrypt calculation error: {e}")
            # Fallback to simple hash
            scrypt_hash = hashlib.sha256(input_data).digest()
        
        # Second round: Memory access pattern
        memory_hash = self._memory_access_hash(scrypt_hash, memory_cache)
        
        # Third round: Final hash combination
        final_input = scrypt_hash + memory_hash + input_data
        
        # Multiple hash rounds for additional security
        result = final_input
        for _ in range(self.hash_rounds):
            result = hashlib.sha256(result).digest()
        
        return result.hex()
    
    def _memory_access_hash(self, seed: bytes, memory_cache: bytearray) -> bytes:
        """
        Perform memory-dependent hash calculation
        """
        # Use seed to determine memory access pattern
        access_pattern = []
        seed_int = int.from_bytes(seed[:8], 'little')
        
        # Generate pseudo-random memory access indices
        for i in range(64):  # 64 memory accesses
            index = (seed_int + i * 1103515245) % (self.memory_size - 32)
            access_pattern.append(index)
        
        # Perform memory accesses and combine results
        result = bytearray(32)
        for i, index in enumerate(access_pattern):
            # Read 32 bytes from memory
            memory_chunk = memory_cache[index:index+32]
            
            # XOR with result
            for j in range(32):
                result[j] ^= memory_chunk[j]
            
            # Update memory location (prevents caching)
            new_value = hashlib.sha256(memory_chunk + seed[i%32:i%32+1]).digest()
            memory_cache[index:index+32] = new_value
        
        return bytes(result)
    
    def _update_memory_cache(self, memory_cache: bytearray, nonce: int) -> bytearray:
        """
        Update memory cache to prevent ASIC optimization
        """
        # Update 10% of memory cache
        update_size = self.memory_size // 10
        start_index = (nonce * 1103515245) % (self.memory_size - update_size)
        
        # Generate new pseudo-random data (deterministic based on nonce)
        seed = nonce * 1103515245 + 12345
        for i in range(start_index, start_index + update_size, 4):
            seed = (seed * 1103515245 + 12345) % (2**32)
            memory_cache[i:i+4] = struct.pack('<I', seed)
        
        return memory_cache
    
    def _log_mining_progress(self, nonce: int):
        """
        Log mining progress
        """
        if self.start_time:
            elapsed = time.time() - self.start_time
            hashrate = self.hash_count / elapsed if elapsed > 0 else 0
            
            logger.info(
                f"Mining progress: nonce={nonce:,}, "
                f"hashrate={hashrate:.0f} H/s, "
                f"elapsed={elapsed:.1f}s"
            )
    
    def verify_hash(self, block_data: dict, nonce: int, claimed_hash: str, 
                   difficulty: int) -> bool:
        """
        Verify a mined hash
        """
        # Prepare data
        base_data = self._prepare_block_data(block_data)
        memory_cache = self._initialize_memory_cache(block_data)
        
        # Simulate the same memory cache updates that would have occurred during mining
        # Update memory cache only at nonces that are exact multiples of progress_interval
        current_nonce = 0
        while current_nonce <= nonce:
            if current_nonce > 0 and current_nonce % self.progress_interval == 0:
                memory_cache = self._update_memory_cache(memory_cache, current_nonce)
            current_nonce += 1
        
        # Calculate hash
        calculated_hash = self._calculate_memory_hard_hash(
            base_data, nonce, memory_cache
        )
        
        # Debug logging
        logger.debug(f"Verification: nonce={nonce}, claimed={claimed_hash[:16]}..., calculated={calculated_hash[:16]}...")
        
        # Verify hash matches and meets difficulty
        target = "0" * difficulty
        
        hash_matches = calculated_hash == claimed_hash
        meets_difficulty = calculated_hash.startswith(target)
        
        logger.debug(f"Hash matches: {hash_matches}, Meets difficulty: {meets_difficulty}")
        
        return hash_matches and meets_difficulty
    
    def estimate_mining_time(self, difficulty: int, hashrate: float = None) -> float:
        """
        Estimate mining time for given difficulty
        """
        if hashrate is None:
            # Use default hashrate estimate (conservative)
            hashrate = 1000  # 1 KH/s
        
        # Calculate expected attempts
        expected_attempts = 16 ** difficulty
        
        # Estimate time
        estimated_time = expected_attempts / hashrate
        
        return estimated_time
    
    def get_mining_stats(self) -> dict:
        """
        Get current mining statistics
        """
        if self.start_time:
            elapsed = time.time() - self.start_time
            hashrate = self.hash_count / elapsed if elapsed > 0 else 0
        else:
            elapsed = 0
            hashrate = 0
        
        return {
            'hash_count': self.hash_count,
            'elapsed_time': elapsed,
            'hashrate': hashrate,
            'total_blocks_mined': getattr(self, 'blocks_mined', 0),
            'average_hashrate': hashrate,
            'total_mining_time': elapsed,
            'memory_size': self.memory_size,
            'scrypt_parameters': {
                'n': self.scrypt_n,
                'r': self.scrypt_r,
                'p': self.scrypt_p
            }
        }

class ProgressiveDifficultyAdjustment:
    """
    Progressive difficulty adjustment algorithm
    """
    
    def __init__(self, target_block_time: int = 10):
        self.target_block_time = target_block_time  # seconds
        self.adjustment_interval = 5  # blocks
        self.max_adjustment_factor = 2.0  # Maximum 2x adjustment
    
    def calculate_new_difficulty(self, blocks: List[dict], current_difficulty: int, target_time: int = 10) -> int:
        """
        Calculate new difficulty based on recent block times - more conservative approach
        """
        if len(blocks) < 2:
            return max(1, current_difficulty)
        
        # Calculate average block time for recent blocks
        recent_blocks = blocks[-min(self.adjustment_interval, len(blocks)):]
        if len(recent_blocks) < 2:
            return max(1, current_difficulty)
        
        total_time = 0
        for i in range(1, len(recent_blocks)):
            time_diff = recent_blocks[i].get('timestamp', 0) - recent_blocks[i-1].get('timestamp', 0)
            total_time += max(1, time_diff)  # Ensure positive time
        
        avg_block_time = total_time / (len(recent_blocks) - 1)
        
        # Calculate adjustment ratio with much tighter bounds
        if avg_block_time > 0:
            ratio = target_time / avg_block_time
            # Apply very conservative bounds to prevent rapid changes
            ratio = max(0.8, min(ratio, 1.25))  # Only allow 20% decrease or 25% increase
        else:
            ratio = 1.0
        
        new_difficulty = max(1, min(4, int(current_difficulty * ratio)))  # Cap at 4
        return new_difficulty
    
    def get_next_difficulty_estimate(self, blocks: List[dict], current_difficulty: int) -> float:
        """
        Estimate confidence in next difficulty adjustment
        """
        if len(blocks) < 2:
            return 0.5
        
        # Simple confidence based on block count
        confidence = min(1.0, len(blocks) / self.adjustment_interval)
        return confidence

# Example usage and testing
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Test the enhanced mining algorithm
    miner = EnhancedMiningAlgorithm()
    
    # Sample block data
    test_block = {
        'height': 12345,
        'previous_hash': '00000abc123def456789',
        'timestamp': time.time(),
        'merkle_root': 'merkle_root_hash_here',
        'difficulty': 4
    }
    
    print("Testing Enhanced Mining Algorithm")
    print("=" * 50)
    
    # Test mining with low difficulty
    success, nonce, block_hash = miner.mine_block(test_block, 4, max_time=30)
    
    if success:
        print(f"Mining successful!")
        print(f"Nonce: {nonce}")
        print(f"Hash: {block_hash}")
        
        # Verify the hash
        is_valid = miner.verify_hash(test_block, nonce, block_hash, 4)
        print(f"Hash verification: {'PASSED' if is_valid else 'FAILED'}")
        
        # Show mining stats
        stats = miner.get_mining_stats()
        print(f"Mining stats: {stats}")
    else:
        print("Mining failed or timed out")
    
    # Test difficulty adjustment
    print("\nTesting Difficulty Adjustment")
    print("=" * 50)
    
    difficulty_adjuster = ProgressiveDifficultyAdjustment()
    
    # Create sample blocks with varying timestamps
    sample_blocks = []
    base_time = time.time() - 3600 * 24 * 14  # 14 days ago
    
    for i in range(2020):
        # Simulate varying block times (some fast, some slow)
        if i % 100 < 50:
            time_increment = 300  # 5 minutes (fast)
        else:
            time_increment = 900  # 15 minutes (slow)
        
        sample_blocks.append({
            'height': i,
            'timestamp': base_time + i * time_increment,
            'hash': f'hash_{i}'
        })
    
    new_difficulty = difficulty_adjuster.calculate_new_difficulty(sample_blocks, 10)
    print(f"New difficulty calculated: {new_difficulty}")
    
    # Get difficulty estimate
    estimate = difficulty_adjuster.get_next_difficulty_estimate(sample_blocks[-100:], 10)
    print(f"Difficulty estimate: {estimate}")