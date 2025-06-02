#!/usr/bin/env python3
import sys
sys.path.append('.')
import sqlite3
from app.wallet import QuantumWallet
from app.blockchain import QuantumBlockchain

# Create a new wallet
qb = QuantumBlockchain()
qw = QuantumWallet(qb)
result = qw.generate_wallet()
address = result['address']
proofs = result['proofs']

print(f'Generated wallet address: {address}')
print(f'Generated proofs: {proofs}')
print()

# Check database directly for each proof ID
conn = sqlite3.connect('data/blockchain.db')
cursor = conn.cursor()

for dimension, proof_id in proofs.items():
    print(f'\nChecking dimension {dimension} (proof_id: {proof_id}):')
    
    # Query exactly as the verify_proof function does
    cursor.execute("SELECT type, data, expires_at FROM auth_proofs WHERE id = ?", (proof_id,))
    result_check = cursor.fetchone()
    
    if result_check:
        proof_type, proof_data_json, expires_at = result_check
        print(f'  Found in database:')
        print(f'    Type: {proof_type}')
        print(f'    Data: {repr(proof_data_json)}')
        print(f'    Data length: {len(proof_data_json) if proof_data_json else "None"}')
        print(f'    Expires at: {expires_at}')
        
        if proof_data_json:
            try:
                import json
                parsed_data = json.loads(proof_data_json)
                print(f'    Parsed successfully: {parsed_data}')
            except json.JSONDecodeError as e:
                print(f'    JSON parsing failed: {e}')
                print(f'    Raw data: {proof_data_json!r}')
        else:
            print(f'    Data is None or empty!')
    else:
        print(f'  NOT FOUND in database!')
        
        # Check if there are any proofs for this address
        cursor.execute("SELECT id, type FROM auth_proofs WHERE address = ?", (address,))
        all_proofs = cursor.fetchall()
        print(f'  All proofs for address {address}: {all_proofs}')

conn.close()