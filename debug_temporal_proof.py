import sqlite3
import time
import json

def debug_temporal_proofs():
    conn = sqlite3.connect('data/blockchain.db')
    cursor = conn.cursor()
    
    address = '1Czz2PBff9jD176EBy3BYrBcCdWucGjWya'
    current_time = int(time.time())
    
    print(f"Current time: {current_time}")
    print(f"Current time readable: {time.ctime(current_time)}")
    print(f"Debugging temporal proofs for address: {address}")
    print("="*60)
    
    # Get all temporal proofs (type = 1)
    cursor.execute('SELECT id, type, expires_at, created_at, data FROM auth_proofs WHERE address = ? AND type = 1', (address,))
    proofs = cursor.fetchall()
    
    if not proofs:
        print("No temporal proofs found for this address")
    else:
        for i, proof in enumerate(proofs):
            proof_id, proof_type, expires_at, created_at, data_json = proof
            print(f"\nProof {i+1}:")
            print(f"  ID: {proof_id[:32]}...")
            print(f"  Type: {proof_type}")
            print(f"  Created: {created_at} ({time.ctime(created_at) if created_at else 'N/A'})")
            print(f"  Expires: {expires_at} ({time.ctime(expires_at) if expires_at else 'Never'})")
            
            if expires_at:
                is_expired = current_time > expires_at
                time_diff = expires_at - current_time
                print(f"  Expired: {is_expired}")
                if not is_expired:
                    hours_left = time_diff / 3600
                    print(f"  Time left: {hours_left:.2f} hours")
                else:
                    hours_ago = -time_diff / 3600
                    print(f"  Expired {hours_ago:.2f} hours ago")
            
            # Parse and show proof data
            try:
                data = json.loads(data_json)
                print(f"  Temporal boundary: {data.get('temporal_boundary', 'N/A')}")
                print(f"  Salt: {data.get('salt', 'N/A')[:16]}...")
            except:
                print("  Could not parse proof data")
    
    # Check all proofs for this address
    print("\n" + "="*60)
    print("All proofs for this address:")
    cursor.execute('SELECT type, COUNT(*) FROM auth_proofs WHERE address = ? GROUP BY type', (address,))
    proof_counts = cursor.fetchall()
    
    dimension_names = {0: 'KNOWLEDGE', 1: 'TEMPORAL', 2: 'NETWORK', 3: 'BEHAVIORAL', 4: 'CONTEXTUAL'}
    
    for proof_type, count in proof_counts:
        print(f"  {dimension_names.get(proof_type, f'Unknown({proof_type})')}: {count} proofs")
    
    conn.close()

if __name__ == "__main__":
    debug_temporal_proofs()