#!/usr/bin/env python3
import sys
sys.path.append('.')
from app.wallet import QuantumWallet
from app.blockchain import QuantumBlockchain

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

# Test transaction
print('Testing transaction...')
try:
    # Create a simple transaction
    transaction_data = {
        'from': address,
        'to': '1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2',  # Example address
        'amount': 0.001,
        'fee': 0.0001
    }
    
    # Attempt to create and sign transaction using blockchain
    tx_result = qb.create_transaction(
        sender=address,
        recipient=transaction_data['to'],
        amount=transaction_data['amount'],
        wif=wif,
        proofs=proofs
    )
    
    if tx_result and 'transaction_id' in tx_result:
        print(f'✅ Transaction successful!')
        print(f'Transaction ID: {tx_result["transaction_id"]}')
        print(f'Multi-dimensional authentication: PASSED')
    else:
        print(f'❌ Transaction failed: {tx_result}')
        
except Exception as e:
    print(f'❌ Transaction error: {e}')
    import traceback
    traceback.print_exc()