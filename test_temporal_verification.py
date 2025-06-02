import sqlite3
import time
import json
import hashlib
import os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from app.crypto_utils import CryptoUtils
from config import AUTH_DIMENSIONS

def test_temporal_verification():
    """Test temporal proof verification to find the issue"""
    
    # Get the failing proof from database
    conn = sqlite3.connect('data/blockchain.db')
    cursor = conn.cursor()
    
    address = '1Czz2PBff9jD176EBy3BYrBcCdWucGjWya'
    
    # Get the latest temporal proof
    cursor.execute('SELECT id, data FROM auth_proofs WHERE address = ? AND type = 1 ORDER BY created_at DESC LIMIT 1', (address,))
    result = cursor.fetchone()
    
    if not result:
        print("No temporal proof found")
        return
    
    proof_id, data_json = result
    proof_data = json.loads(data_json)
    
    print(f"Testing proof ID: {proof_id}")
    print(f"Stored temporal boundary: {proof_data['temporal_boundary']}")
    print(f"Stored salt: {proof_data['salt']}")
    
    # Calculate current temporal boundary
    current_time = int(time.time())
    current_boundary = current_time - (current_time % 3600)
    stored_boundary = proof_data['temporal_boundary']
    
    print(f"Current time: {current_time}")
    print(f"Current boundary: {current_boundary}")
    print(f"Boundary match: {current_boundary == stored_boundary}")
    
    # Test with a dummy private key (we need the actual WIF for real verification)
    # But let's see if we can reproduce the calculation
    
    # Let's check if there are multiple temporal proofs with different boundaries
    cursor.execute('SELECT id, data FROM auth_proofs WHERE address = ? AND type = 1', (address,))
    all_proofs = cursor.fetchall()
    
    print(f"\nFound {len(all_proofs)} temporal proofs:")
    boundaries = set()
    for i, (pid, pdata) in enumerate(all_proofs):
        data = json.loads(pdata)
        boundary = data['temporal_boundary']
        boundaries.add(boundary)
        print(f"  Proof {i+1}: boundary {boundary} ({time.ctime(boundary)})")
    
    print(f"\nUnique boundaries: {len(boundaries)}")
    print(f"Current boundary should be: {current_boundary} ({time.ctime(current_boundary)})")
    
    # Check if any proof has the current boundary
    current_boundary_exists = any(
        json.loads(pdata)['temporal_boundary'] == current_boundary 
        for _, pdata in all_proofs
    )
    
    print(f"Proof with current boundary exists: {current_boundary_exists}")
    
    if not current_boundary_exists:
        print("\nISSUE FOUND: No temporal proof exists for the current hour boundary!")
        print("This explains why verification fails - the system is looking for a proof")
        print("with the current hour boundary, but all stored proofs have older boundaries.")
        
        # Calculate time until next hour
        next_hour = (current_time // 3600 + 1) * 3600
        minutes_to_next_hour = (next_hour - current_time) / 60
        print(f"\nTime until next hour boundary: {minutes_to_next_hour:.1f} minutes")
        print("The temporal proof verification will fail until then, unless a new proof is generated.")
    
    conn.close()

if __name__ == "__main__":
    test_temporal_verification()