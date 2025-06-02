import json
import time
import logging
from typing import Dict, Any, Optional, List
from app.crypto_utils import CryptoUtils, MultiDimensionalProof
from config import AUTH_DIMENSIONS, DEFAULT_SECURITY_LEVEL

logger = logging.getLogger(__name__)

class QuantumWallet:
    """Enhanced wallet with multi-dimensional authentication"""
    
    def __init__(self, blockchain):
        self.blockchain = blockchain
        self.multi_proof = blockchain.multi_proof
    
    def generate_wallet(self) -> Dict[str, Any]:
        """Generate new wallet with 5D authentication"""
        try:
            # Generate key pair
            wif, address = CryptoUtils.generate_key_pair()
            private_key = CryptoUtils.wif_to_private_key(wif)
            
            # Generate all 5 dimensional proofs
            proofs = self._generate_all_proofs(private_key, address)
            
            # Create proof pathway
            self._create_proof_pathway(address)
            
            # Store wallet data
            self._store_wallet_data(address, proofs)
            
            logger.info(f"Generated wallet: {address}")
            
            return {
                'success': True,
                'wif': wif,
                'address': address,
                'proofs': proofs,
                'security_level': DEFAULT_SECURITY_LEVEL,
                'message': 'Wallet generated with maximum security (5D authentication)'
            }
            
        except Exception as e:
            logger.error(f"Wallet generation error: {str(e)}")
            return {
                'success': False,
                'error': f'Wallet generation failed: {str(e)}'
            }
    
    def import_wallet_with_proofs(self, wif: str, proofs: Dict[str, str]) -> Dict[str, Any]:
        """Import wallet with existing proofs"""
        try:
            # Validate WIF
            private_key = CryptoUtils.wif_to_private_key(wif)
            address = CryptoUtils.private_key_to_address(private_key)
            
            # Verify all proofs
            if not self._verify_all_proofs(wif, proofs, address):
                return {
                    'success': False,
                    'error': 'Invalid authentication proofs'
                }
            
            # Create proof pathway
            self._create_proof_pathway(address)
            
            # Store wallet data
            self._store_wallet_data(address, proofs)
            
            logger.info(f"Imported wallet: {address}")
            
            return {
                'success': True,
                'address': address,
                'proofs': proofs,
                'security_level': DEFAULT_SECURITY_LEVEL,
                'message': 'Wallet imported successfully'
            }
            
        except Exception as e:
            logger.error(f"Wallet import error: {str(e)}")
            return {
                'success': False,
                'error': f'Wallet import failed: {str(e)}'
            }
    
    def regenerate_proofs(self, wif: str, address: str) -> Dict[str, Any]:
        """Regenerate authentication proofs"""
        try:
            # Validate WIF matches address
            private_key = CryptoUtils.wif_to_private_key(wif)
            derived_address = CryptoUtils.private_key_to_address(private_key)
            
            if derived_address != address:
                return {
                    'success': False,
                    'error': 'WIF does not match address'
                }
            
            # Generate new proofs
            proofs = self._generate_all_proofs(private_key, address)
            
            # Update wallet data
            self._store_wallet_data(address, proofs)
            
            logger.info(f"Regenerated proofs for: {address}")
            
            return {
                'success': True,
                'address': address,
                'proofs': proofs,
                'message': 'Proofs regenerated successfully'
            }
            
        except Exception as e:
            logger.error(f"Proof regeneration error: {str(e)}")
            return {
                'success': False,
                'error': f'Proof regeneration failed: {str(e)}'
            }
    
    def _generate_all_proofs(self, private_key: bytes, address: str) -> Dict[str, str]:
        """Generate all 5 dimensional proofs"""
        proofs = {}
        
        # Knowledge proof (dimension 0)
        knowledge_proof, _ = self.multi_proof.generate_knowledge_proof(private_key)
        proofs[str(AUTH_DIMENSIONS["KNOWLEDGE"])] = knowledge_proof
        
        # Temporal proof (dimension 1) - 24 hours
        temporal_proof, _ = self.multi_proof.generate_temporal_proof(private_key, 86400)
        proofs[str(AUTH_DIMENSIONS["TEMPORAL"])] = temporal_proof
        
        # Network proof (dimension 2)
        network_factors = [
            self.blockchain.node_id,
            str(len(self.blockchain.chain)),
            str(int(time.time()))
        ]
        network_proof, _ = self.multi_proof.generate_network_proof(private_key, network_factors)
        proofs[str(AUTH_DIMENSIONS["NETWORK"])] = network_proof
        
        # Behavioral proof (dimension 3)
        tx_history = self.blockchain.get_transaction_history(address)
        behavioral_proof, _ = self.multi_proof.generate_behavioral_proof(
            private_key, 
            address,
            len(tx_history)
        )
        proofs[str(AUTH_DIMENSIONS["BEHAVIORAL"])] = behavioral_proof
        
        # Contextual proof (dimension 4)
        context_data = {
            'wallet_type': 'quantum',
            'chain_height': len(self.blockchain.chain),
            'timestamp': time.time()
        }
        contextual_proof, _ = self.multi_proof.generate_contextual_proof(
            private_key,
            context_data
        )
        proofs[str(AUTH_DIMENSIONS["CONTEXTUAL"])] = contextual_proof
        
        return proofs
    
    def _verify_all_proofs(self, wif: str, proofs: Dict[str, str], address: str) -> bool:
        """Verify all dimensional proofs"""
        try:
            # Convert string keys to integers
            int_proofs = {int(k): v for k, v in proofs.items()}
            
            # Check we have all 5 dimensions
            if len(int_proofs) != 5:
                return False
            
            # Verify with multi-dimensional proof system
            return self.multi_proof.verify_multi_dimensional(wif, int_proofs, address)
            
        except Exception as e:
            logger.error(f"Proof verification error: {str(e)}")
            return False
    
    def _create_proof_pathway(self, address: str):
        """Create proof pathway for address"""
        try:
            pathway = {
                'address': address,
                'security_level': DEFAULT_SECURITY_LEVEL,
                'required_dimensions': 5,
                'dimensions': list(AUTH_DIMENSIONS.values()),
                'created_at': time.time()
            }
            
            self.blockchain.db_manager.execute(
                """INSERT INTO wallet_settings 
                   (address, security_level, proof_pathway)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (address) DO UPDATE 
                   SET security_level = EXCLUDED.security_level,
                       proof_pathway = EXCLUDED.proof_pathway""",
                (address, DEFAULT_SECURITY_LEVEL, json.dumps(pathway))
            )
            
        except Exception as e:
            logger.error(f"Error creating proof pathway: {str(e)}")
    
    def _store_wallet_data(self, address: str, proofs: Dict[str, str]):
        """Store wallet data in database"""
        try:
            settings = {
                'proofs': proofs,
                'created_at': time.time(),
                'last_updated': time.time()
            }
            
            self.blockchain.db_manager.execute(
                """UPDATE wallet_settings 
                   SET settings = %s 
                   WHERE address = %s""",
                (json.dumps(settings), address)
            )
            
        except Exception as e:
            logger.error(f"Error storing wallet data: {str(e)}")