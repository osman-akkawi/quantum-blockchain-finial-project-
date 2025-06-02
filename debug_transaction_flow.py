#!/usr/bin/env python3
import sys
sys.path.append('.')
import json
from app.wallet import QuantumWallet
from app.blockchain import QuantumBlockchain
from app.crypto_utils import MultiDimensionalProof, CryptoUtils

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

# Test multi-dimensional verification directly
print('Testing multi-dimensional verification:')
mp = MultiDimensionalProof(qb.db_manager)

# Convert string keys to integers
int_proofs = {int(k): v for k, v in proofs.items()}
print(f'Integer proofs: {int_proofs}')

try:
    verification_result = mp.verify_multi_dimensional(wif, int_proofs, address)
    print(f'Multi-dimensional verification result: {verification_result}')
except Exception as e:
    print(f'Multi-dimensional verification error: {e}')
    import traceback
    traceback.print_exc()

print()
print('Testing individual proof verification:')

# Test each proof individually
for dimension, proof_id in proofs.items():
    print(f'\nTesting dimension {dimension} (proof_id: {proof_id}):')
    try:
        result = mp.verify_proof(wif, proof_id, int(dimension))
        print(f'  Verification result: {result}')
    except Exception as e:
        print(f'  Verification error: {e}')
        import traceback
        traceback.print_exc()