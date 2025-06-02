import sqlite3
import time
import json
import hashlib
import os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from app.crypto_utils import CryptoUtils, MultiDimensionalProof
from config import AUTH_DIMENSIONS

def debug_verification_detailed():
    """Debug the exact verification process"""
    
    address = '1Czz2PBff9jD176EBy3BYrBcCdWucGjWya'
    
    # Get the latest temporal proof from database
    conn = sqlite3.connect('data/blockchain.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, data FROM auth_proofs WHERE address = ? AND type = 1 ORDER BY created_at DESC LIMIT 1', (address,))
    result = cursor.fetchone()
    
    if not result:
        print("No temporal proof found")
        return
    
    proof_id, data_json = result
    proof_data = json.loads(data_json)
    
    print(f"Testing verification for proof: {proof_id}")
    print(f"Proof data: {proof_data}")
    
    # We need to simulate the verification without the actual private key
    # Let's check if there are any issues with the database query or data format
    
    # Test the database query that verify_proof uses
    query = "SELECT type, data, expires_at FROM auth_proofs WHERE id = ?"
    cursor.execute(query, (proof_id,))
    db_result = cursor.fetchone()
    
    if not db_result:
        print("ERROR: Proof not found in database when querying by ID")
        return
    
    proof_type, proof_data_json, expires_at = db_result
    print(f"\nDatabase query result:")
    print(f"  Type: {proof_type}")
    print(f"  Expires at: {expires_at}")
    print(f"  Current time: {time.time()}")
    print(f"  Is expired: {expires_at and time.time() > expires_at}")
    
    # Parse the proof data
    try:
        parsed_data = json.loads(proof_data_json)
        print(f"  Parsed data: {parsed_data}")
    except Exception as e:
        print(f"ERROR: Could not parse proof data: {e}")
        return
    
    # Check if the type matches
    if proof_type != AUTH_DIMENSIONS["TEMPORAL"]:
        print(f"ERROR: Type mismatch. Expected {AUTH_DIMENSIONS['TEMPORAL']}, got {proof_type}")
        return
    
    # Check expiration
    if expires_at and time.time() > expires_at:
        print("ERROR: Proof has expired")
        return
    
    print("\nAll basic checks passed. The issue might be in the cryptographic verification.")
    
    # Let's check if there are multiple proofs with the same ID (shouldn't happen)
    cursor.execute('SELECT COUNT(*) FROM auth_proofs WHERE id = ?', (proof_id,))
    count = cursor.fetchone()[0]
    print(f"Number of proofs with this ID: {count}")
    
    # Check if there are any encoding issues with the salt
    try:
        salt_hex = parsed_data["salt"]
        salt_bytes = bytes.fromhex(salt_hex)
        print(f"Salt hex: {salt_hex}")
        print(f"Salt bytes length: {len(salt_bytes)}")
    except Exception as e:
        print(f"ERROR: Salt parsing failed: {e}")
    
    # Check temporal boundary
    try:
        temporal_boundary = parsed_data["temporal_boundary"]
        print(f"Temporal boundary: {temporal_boundary}")
        print(f"Temporal boundary type: {type(temporal_boundary)}")
    except Exception as e:
        print(f"ERROR: Temporal boundary parsing failed: {e}")
    
    conn.close()
    
    print("\n" + "="*60)
    print("CONCLUSION:")
    print("The temporal proof data appears to be correctly stored and formatted.")
    print("The verification failure is likely due to one of these reasons:")
    print("1. The private key/WIF being used doesn't match the address")
    print("2. There's an issue in the dimension key generation")
    print("3. The proof was generated with different parameters than verification expects")
    print("4. There's a bug in the PBKDF2 or hashing process")
    print("\nTo fix this, you should:")
    print("1. Regenerate ALL 5 proofs with the correct private key")
    print("2. Make sure you're using the same WIF that was used to generate the proofs")
    print("3. Clear old proofs from the database if needed")

if __name__ == "__main__":
    debug_verification_detailed()