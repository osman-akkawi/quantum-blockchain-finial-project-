#!/usr/bin/env python3
import sys
sys.path.append('.')
from app.wallet import QuantumWallet
from app.blockchain import QuantumBlockchain
from app.crypto_utils import MultiDimensionalProof

# Create blockchain and wallet
qb = QuantumBlockchain()
qw = QuantumWallet(qb)

# Generate a new wallet
print('Generating new wallet...')
result = qw.generate_wallet()
address = result['address']
wif = result['wif']
proofs = result['proofs']

print(f'Generated wallet address: {address}')
print(f'Number of proofs generated: {len(proofs)}')
print(f'Proof IDs: {list(proofs.keys())}')
print()

# Test multi-dimensional authentication directly
print('Testing multi-dimensional authentication...')
mp = MultiDimensionalProof(qb.db_manager)

try:
    # Test the multi-dimensional verification
    auth_result = mp.verify_multi_dimensional(wif, proofs, address)
    
    if auth_result:
        print('✅ Multi-dimensional authentication: PASSED')
        print('All 5 proof dimensions verified successfully:')
        
        # Test each individual proof
        for dimension, proof_id in proofs.items():
            individual_result = mp.verify_proof(wif, proof_id, int(dimension))
            status = '✅ PASSED' if individual_result else '❌ FAILED'
            print(f'  - Dimension {dimension}: {status}')
            
    else:
        print('❌ Multi-dimensional authentication: FAILED')
        
except Exception as e:
    print(f'❌ Authentication error: {e}')
    import traceback
    traceback.print_exc()

print()
print('Testing with faucet transaction...')
try:
    # Use faucet to add funds and test transaction
    faucet_result = qb.create_faucet_transaction(address, 1.0)
    
    if faucet_result[0]:  # Success
        print(f'✅ Faucet transaction successful: {faucet_result[1]}')
        
        # Now try a regular transaction
        tx_result = qb.create_transaction(
            sender=address,
            recipient='1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2',
            amount=0.001,
            wif=wif,
            proofs=proofs
        )
        
        if tx_result[0]:  # Success
            print(f'✅ Regular transaction successful: {tx_result[1]}')
            print('✅ Complete multi-dimensional authentication workflow: PASSED')
        else:
            print(f'❌ Regular transaction failed: {tx_result[1]}')
    else:
        print(f'❌ Faucet transaction failed: {faucet_result[1]}')
        
except Exception as e:
    print(f'❌ Transaction error: {e}')
    import traceback
    traceback.print_exc()