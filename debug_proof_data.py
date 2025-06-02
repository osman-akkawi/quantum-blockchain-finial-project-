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

# Check what's actually stored in the database
conn = sqlite3.connect('data/blockchain.db')
cursor = conn.cursor()

cursor.execute('SELECT id, type, data FROM auth_proofs WHERE address = ? ORDER BY type', (address,))
rows = cursor.fetchall()

print(f'Found {len(rows)} proofs in database:')
for row in rows:
    proof_id, proof_type, data = row
    print(f'Proof ID: {proof_id}')
    print(f'Type: {proof_type}')
    print(f'Data: {repr(data)}')
    print(f'Data length: {len(data) if data else "None"}')
    print('---')

conn.close()