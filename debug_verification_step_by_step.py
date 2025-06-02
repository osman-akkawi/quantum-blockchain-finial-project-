#!/usr/bin/env python3
import sys
sys.path.append('.')
import sqlite3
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
print(f'Generated proofs from wallet: {proofs}')
print()

# Check what's in the database
conn = sqlite3.connect('data/blockchain.db')
cursor = conn.cursor()

cursor.execute('SELECT id, type, data FROM auth_proofs WHERE address = ? ORDER BY type', (address,))
rows = cursor.fetchall()

print(f'Proofs in database:')
db_proofs = {}
for row in rows:
    proof_id, proof_type, data = row
    db_proofs[proof_type] = proof_id
    print(f'Type {proof_type}: {proof_id}')

print()
print('Comparing wallet proofs vs database proofs:')
for dimension, wallet_proof_id in proofs.items():
    db_proof_id = db_proofs.get(int(dimension))
    match = wallet_proof_id == db_proof_id
    print(f'Dimension {dimension}: Wallet={wallet_proof_id}, DB={db_proof_id}, Match={match}')

print()
print('Testing verification for dimension 1:')

# Test verification manually
mp = MultiDimensionalProof(qb.db_manager)
proof_id_to_verify = proofs['1']  # This is what the wallet thinks is the proof ID

print(f'Attempting to verify proof ID: {proof_id_to_verify}')

# Check if this proof ID exists in database
cursor.execute('SELECT type, data, expires_at FROM auth_proofs WHERE id = ?', (proof_id_to_verify,))
result_check = cursor.fetchone()

if result_check:
    proof_type, proof_data_json, expires_at = result_check
    print(f'Found proof in database:')
    print(f'  Type: {proof_type}')
    print(f'  Data: {proof_data_json}')
    print(f'  Expires at: {expires_at}')
    
    try:
        proof_data = json.loads(proof_data_json)
        print(f'  Parsed data successfully: {proof_data}')
    except json.JSONDecodeError as e:
        print(f'  JSON parsing failed: {e}')
else:
    print('Proof ID not found in database!')

conn.close()