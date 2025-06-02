#!/usr/bin/env python3
import sys
sys.path.append('.')
import json
from app.wallet import QuantumWallet
from app.blockchain import QuantumBlockchain
from app.crypto_utils import MultiDimensionalProof

# Create a new wallet
qb = QuantumBlockchain()
qw = QuantumWallet(qb)
result = qw.generate_wallet()
address = result['address']
wif = result['wif']
proofs = result['proofs']

print(f'Generated wallet address: {address}')
print(f'Generated proofs: {proofs}')
print()

# Test the verify_proof function directly with detailed debugging
mp = MultiDimensionalProof(qb.db_manager)

# Test dimension 0 (KNOWLEDGE)
proof_id = proofs['0']
print(f'Testing proof verification for dimension 0:')
print(f'Proof ID: {proof_id}')
print(f'WIF: {wif}')
print()

# Manually execute the same query as verify_proof
query = "SELECT type, data, expires_at FROM auth_proofs WHERE id = ?"
result_check = mp.db_manager.execute(query, (proof_id,), fetch='one')

print(f'Database query result: {result_check}')

if result_check:
    proof_type = result_check['type']
    proof_data_json = result_check['data']
    expires_at = result_check['expires_at']
    print(f'Proof type: {proof_type}')
    print(f'Proof data JSON: {repr(proof_data_json)}')
    print(f'Expires at: {expires_at}')
    
    # Test JSON parsing
    try:
        proof_data = json.loads(proof_data_json)
        print(f'JSON parsing successful: {proof_data}')
        
        # Now test the actual verify_proof function
        print('\nCalling verify_proof function:')
        try:
            verification_result = mp.verify_proof(wif, proof_id, 0)
            print(f'Verification result: {verification_result}')
        except Exception as e:
            print(f'Verification error: {e}')
            import traceback
            traceback.print_exc()
            
    except json.JSONDecodeError as e:
        print(f'JSON parsing failed: {e}')
        print(f'Raw data: {proof_data_json!r}')
else:
    print('No result from database query!')