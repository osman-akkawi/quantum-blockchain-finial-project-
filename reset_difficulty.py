#!/usr/bin/env python3
"""
Script to reset blockchain difficulty to 1
"""

import sqlite3
import json
import os

def reset_difficulty():
    """Reset blockchain difficulty to 1 in the database"""
    db_path = 'data/blockchain.db'
    
    if not os.path.exists(db_path):
        print(f"Database file {db_path} not found")
        return
    
    try:
        # Connect to database
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check current chain state
        cursor.execute("SELECT value FROM chain_state WHERE key = 'chain_state'")
        result = cursor.fetchone()
        
        if result:
            # Update existing chain state
            state = json.loads(result['value'])
            state['difficulty'] = 1
            state['stats']['difficulty'] = 1
            
            cursor.execute(
                "UPDATE chain_state SET value = ? WHERE key = 'chain_state'",
                (json.dumps(state),)
            )
            print("Updated existing chain state - difficulty reset to 1")
        else:
            # Create new chain state
            state = {
                'difficulty': 1,
                'stats': {'difficulty': 1},
                'last_updated': time.time()
            }
            
            cursor.execute(
                "INSERT INTO chain_state (key, value) VALUES ('chain_state', ?)",
                (json.dumps(state),)
            )
            print("Created new chain state - difficulty set to 1")
        
        # Also update the latest block's difficulty if it exists
        cursor.execute("SELECT MAX(height) as max_height FROM blocks")
        result = cursor.fetchone()
        
        if result and result['max_height'] is not None:
            cursor.execute(
                "UPDATE blocks SET difficulty = 1 WHERE height = ?",
                (result['max_height'],)
            )
            print(f"Updated block {result['max_height']} difficulty to 1")
        
        # Commit changes
        conn.commit()
        conn.close()
        
        print("\n✅ Difficulty successfully reset to 1!")
        print("You can now restart the blockchain server.")
        
    except Exception as e:
        print(f"❌ Error resetting difficulty: {str(e)}")
        if conn:
            conn.close()

if __name__ == "__main__":
    reset_difficulty()