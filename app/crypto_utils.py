import hashlib
import base58
import os
import time
import json
from typing import Tuple, Dict, Any
from ecdsa import SigningKey, SECP256k1, VerifyingKey
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.backends import default_backend
from config import AUTH_DIMENSIONS, DEFAULT_SECURITY_LEVEL
import logging

logger = logging.getLogger(__name__)

class CryptoUtils:
    @staticmethod
    def generate_key_pair() -> Tuple[str, str]:
        """Generate a new key pair (WIF private key, address)"""
        try:
            # Generate private key
            sk = SigningKey.generate(curve=SECP256k1)
            private_key = sk.to_string()
            
            # Create WIF format
            network_byte = b'\x80'  # Mainnet private key
            extended_key = network_byte + private_key
            wif = base58.b58encode_check(extended_key).decode()
            
            # Generate address
            vk = sk.get_verifying_key()
            public_key_bytes = vk.to_string()
            
            # Create Bitcoin-style address
            sha256_hash = hashlib.sha256(public_key_bytes).digest()
            ripemd160 = hashlib.new('ripemd160')
            ripemd160.update(sha256_hash)
            hashed_public_key = ripemd160.digest()
            
            # Add version byte and create address
            versioned_payload = b'\x00' + hashed_public_key
            address = base58.b58encode_check(versioned_payload).decode()
            
            return wif, address
        except Exception as e:
            logger.error(f"Key pair generation error: {str(e)}")
            raise
    
    @staticmethod
    def wif_to_private_key(wif: str) -> bytes:
        """Convert WIF to private key bytes"""
        try:
            decoded = base58.b58decode_check(wif)
            return decoded[1:]  # Remove network byte
        except Exception as e:
            logger.error(f"WIF conversion error: {str(e)}")
            raise
    
    @staticmethod
    def private_key_to_address(private_key: bytes) -> str:
        """Convert private key to address"""
        try:
            sk = SigningKey.from_string(private_key, curve=SECP256k1)
            vk = sk.get_verifying_key()
            public_key_bytes = vk.to_string()
            
            # Create Bitcoin-style address
            sha256_hash = hashlib.sha256(public_key_bytes).digest()
            ripemd160 = hashlib.new('ripemd160')
            ripemd160.update(sha256_hash)
            hashed_public_key = ripemd160.digest()
            
            # Add version byte and create address
            versioned_payload = b'\x00' + hashed_public_key
            address = base58.b58encode_check(versioned_payload).decode()
            
            return address
        except Exception as e:
            logger.error(f"Address generation error: {str(e)}")
            raise
    
    @staticmethod
    def sign_data(private_key: bytes, data: str) -> str:
        """Sign data with private key"""
        try:
            sk = SigningKey.from_string(private_key, curve=SECP256k1)
            data_hash = hashlib.sha256(data.encode()).digest()
            signature = sk.sign(data_hash)
            return base58.b58encode(signature).decode()
        except Exception as e:
            logger.error(f"Data signing error: {str(e)}")
            raise
    
    @staticmethod
    def verify_signature(address: str, signature: str, data: str) -> bool:
        """Verify signature against address"""
        try:
            # For demo purposes, we'll use a simplified verification
            # In production, you'd need proper signature verification
            signature_bytes = base58.b58decode(signature)
            data_hash = hashlib.sha256(data.encode()).digest()
            
            # This is a placeholder - implement proper ECDSA verification
            return len(signature_bytes) == 64 and len(data_hash) == 32
        except Exception:
            return False


class MultiDimensionalProof:
    """Manages multi-dimensional authentication proofs"""
    
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.dimension_keys = {}
        
    def generate_dimension_key(self, private_key: bytes, dimension: int) -> bytes:
        """Generate a key for a specific dimension"""
        try:
            dim_key = f"{dimension}:{private_key.hex()}"
            
            if dim_key in self.dimension_keys:
                return bytes.fromhex(self.dimension_keys[dim_key])
            
            # Use HKDF for key derivation
            dimension_salt = hashlib.sha256(f"quantum-blockchain-dimension-{dimension}".encode()).digest()
            info = f"dimension-{dimension}-{int(time.time() // 86400)}".encode()  # Daily rotation
            
            hkdf = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=dimension_salt,
                info=info,
                backend=default_backend()
            )
            key = hkdf.derive(private_key)
            self.dimension_keys[dim_key] = key.hex()
            
            return key
        except Exception as e:
            logger.error(f"Dimension key generation error: {str(e)}")
            raise
    
    def generate_knowledge_proof(self, private_key: bytes) -> Tuple[str, str]:
        """Generate knowledge dimension proof"""
        try:
            salt = os.urandom(16)
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["KNOWLEDGE"])
            derived_key = kdf.derive(dimension_key)
            proof_id = hashlib.sha256(derived_key).hexdigest()
            
            # Store proof in database
            address = CryptoUtils.private_key_to_address(private_key)
            proof_data = {
                "type": AUTH_DIMENSIONS["KNOWLEDGE"],
                "salt": salt.hex(),
                "created_at": time.time()
            }
            
            self._store_proof(proof_id, address, AUTH_DIMENSIONS["KNOWLEDGE"], proof_data)
            
            return proof_id, salt.hex()
        except Exception as e:
            logger.error(f"Knowledge proof generation error: {str(e)}")
            raise
    
    def generate_temporal_proof(self, private_key: bytes, validity_period: int = 86400) -> Tuple[str, str]:
        """Generate temporal dimension proof"""
        try:
            salt = os.urandom(16)
            current_time = int(time.time())
            temporal_boundary = current_time - (current_time % 3600)  # Hour boundary
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["TEMPORAL"])
            temporal_input = dimension_key + str(temporal_boundary).encode()
            derived_key = kdf.derive(temporal_input)
            proof_id = hashlib.sha256(derived_key).hexdigest()
            
            # Store proof with expiration
            address = CryptoUtils.private_key_to_address(private_key)
            proof_data = {
                "type": AUTH_DIMENSIONS["TEMPORAL"],
                "salt": salt.hex(),
                "created_at": current_time,
                "expires_at": current_time + validity_period,
                "temporal_boundary": temporal_boundary
            }
            
            self._store_proof(proof_id, address, AUTH_DIMENSIONS["TEMPORAL"], proof_data, current_time + validity_period)
            
            return proof_id, salt.hex()
        except Exception as e:
            logger.error(f"Temporal proof generation error: {str(e)}")
            raise
    
    def generate_network_proof(self, private_key: bytes, network_factors: list = None) -> Tuple[str, str]:
        """Generate network dimension proof"""
        try:
            salt = os.urandom(16)
            
            if not network_factors:
                network_factors = [
                    "node1", "node2", "node3",  # Default network factors
                    str(int(time.time() // 3600))  # Hour-based factor
                ]
            
            network_context = ":".join(network_factors).encode()
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=50000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["NETWORK"])
            network_input = dimension_key + network_context
            derived_key = kdf.derive(network_input)
            proof_id = hashlib.sha256(derived_key).hexdigest()
            
            # Store proof
            address = CryptoUtils.private_key_to_address(private_key)
            proof_data = {
                "type": AUTH_DIMENSIONS["NETWORK"],
                "salt": salt.hex(),
                "created_at": time.time(),
                "network_factors": network_factors
            }
            
            self._store_proof(proof_id, address, AUTH_DIMENSIONS["NETWORK"], proof_data)
            
            return proof_id, salt.hex()
        except Exception as e:
            logger.error(f"Network proof generation error: {str(e)}")
            raise
    
    def generate_behavioral_proof(self, private_key: bytes, address: str = None, behavior_data: Any = None) -> Tuple[str, str]:
        """Generate behavioral dimension proof"""
        try:
            salt = os.urandom(16)
            
            # Use behavior data if provided, otherwise generate simple behavior hash
            if behavior_data is not None:
                behavior_hash = hashlib.sha256(f"behavior_{behavior_data}_{time.time()}".encode()).hexdigest()
            else:
                behavior_hash = hashlib.sha256(f"behavior_{time.time()}".encode()).hexdigest()
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=75000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["BEHAVIORAL"])
            behavior_input = dimension_key + behavior_hash.encode()
            derived_key = kdf.derive(behavior_input)
            proof_id = hashlib.sha256(derived_key).hexdigest()
            
            # Store proof
            if not address:
                address = CryptoUtils.private_key_to_address(private_key)
            
            proof_data = {
                "type": AUTH_DIMENSIONS["BEHAVIORAL"],
                "salt": salt.hex(),
                "created_at": time.time(),
                "behavior_hash": behavior_hash
            }
            
            self._store_proof(proof_id, address, AUTH_DIMENSIONS["BEHAVIORAL"], proof_data)
            
            return proof_id, salt.hex()
        except Exception as e:
            logger.error(f"Behavioral proof generation error: {str(e)}")
            raise
    
    def generate_contextual_proof(self, private_key: bytes, context_data: dict = None) -> Tuple[str, str]:
        """Generate contextual dimension proof"""
        try:
            salt = os.urandom(16)
            
            if not context_data:
                context_data = {
                    "timestamp": time.time(),
                    "platform": "quantum_blockchain"
                }
            
            context_str = json.dumps(context_data, sort_keys=True).encode()
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=60000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["CONTEXTUAL"])
            context_input = dimension_key + context_str
            derived_key = kdf.derive(context_input)
            proof_id = hashlib.sha256(derived_key).hexdigest()
            
            # Store proof
            address = CryptoUtils.private_key_to_address(private_key)
            proof_data = {
                "type": AUTH_DIMENSIONS["CONTEXTUAL"],
                "salt": salt.hex(),
                "created_at": time.time(),
                "context": context_data
            }
            
            self._store_proof(proof_id, address, AUTH_DIMENSIONS["CONTEXTUAL"], proof_data)
            
            return proof_id, salt.hex()
        except Exception as e:
            logger.error(f"Contextual proof generation error: {str(e)}")
            raise
    
    def _store_proof(self, proof_id: str, address: str, proof_type: int, proof_data: dict, expires_at: float = None):
        """Store proof in database"""
        try:
            query = """
                INSERT OR REPLACE INTO auth_proofs 
                (id, address, type, data, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """
            params = (
                proof_id,
                address,
                proof_type,
                json.dumps(proof_data),
                proof_data["created_at"],
                expires_at
            )
            self.db_manager.execute(query, params)
        except Exception as e:
            logger.error(f"Error storing proof: {str(e)}")
            raise
    
    def verify_proof(self, wif: str, proof_id: str, dimension_type: int = None) -> bool:
        """Verify a dimension proof"""
        try:
            # Get proof from database
            query = "SELECT type, data, expires_at FROM auth_proofs WHERE id = ?"
            result = self.db_manager.execute(query, (proof_id,), fetch='one')
            
            if not result:
                return False
            
            # Handle dictionary result from database manager
            proof_type = result['type']
            proof_data_json = result['data']
            expires_at = result['expires_at']
            proof_data = json.loads(proof_data_json)
            
            # Check dimension type if specified
            if dimension_type is not None and proof_type != dimension_type:
                return False
            
            # Check expiration
            if expires_at and time.time() > expires_at:
                return False
            
            # Verify proof based on type
            private_key = CryptoUtils.wif_to_private_key(wif)
            
            if proof_type == AUTH_DIMENSIONS["KNOWLEDGE"]:
                return self._verify_knowledge_proof(private_key, proof_id, proof_data)
            elif proof_type == AUTH_DIMENSIONS["TEMPORAL"]:
                return self._verify_temporal_proof(private_key, proof_id, proof_data)
            elif proof_type == AUTH_DIMENSIONS["NETWORK"]:
                return self._verify_network_proof(private_key, proof_id, proof_data)
            elif proof_type == AUTH_DIMENSIONS["BEHAVIORAL"]:
                return self._verify_behavioral_proof(private_key, proof_id, proof_data)
            elif proof_type == AUTH_DIMENSIONS["CONTEXTUAL"]:
                return self._verify_contextual_proof(private_key, proof_id, proof_data)
            
            return False
        except Exception as e:
            logger.error(f"Error verifying proof: {str(e)}")
            return False
    
    def _verify_knowledge_proof(self, private_key: bytes, proof_id: str, proof_data: dict) -> bool:
        """Verify knowledge dimension proof"""
        try:
            salt = bytes.fromhex(proof_data["salt"])
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["KNOWLEDGE"])
            derived_key = kdf.derive(dimension_key)
            calculated_proof = hashlib.sha256(derived_key).hexdigest()
            
            return calculated_proof == proof_id
        except Exception as e:
            logger.error(f"Knowledge proof verification error: {str(e)}")
            return False
    
    def _verify_temporal_proof(self, private_key: bytes, proof_id: str, proof_data: dict) -> bool:
        """Verify temporal dimension proof"""
        try:
            salt = bytes.fromhex(proof_data["salt"])
            temporal_boundary = proof_data["temporal_boundary"]
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["TEMPORAL"])
            temporal_input = dimension_key + str(temporal_boundary).encode()
            derived_key = kdf.derive(temporal_input)
            calculated_proof = hashlib.sha256(derived_key).hexdigest()
            
            return calculated_proof == proof_id
        except Exception as e:
            logger.error(f"Temporal proof verification error: {str(e)}")
            return False
    
    def _verify_network_proof(self, private_key: bytes, proof_id: str, proof_data: dict) -> bool:
        """Verify network dimension proof"""
        try:
            salt = bytes.fromhex(proof_data["salt"])
            network_factors = proof_data["network_factors"]
            
            network_context = ":".join(network_factors).encode()
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=50000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["NETWORK"])
            network_input = dimension_key + network_context
            derived_key = kdf.derive(network_input)
            calculated_proof = hashlib.sha256(derived_key).hexdigest()
            
            return calculated_proof == proof_id
        except Exception as e:
            logger.error(f"Network proof verification error: {str(e)}")
            return False
    
    def _verify_behavioral_proof(self, private_key: bytes, proof_id: str, proof_data: dict) -> bool:
        """Verify behavioral dimension proof"""
        try:
            salt = bytes.fromhex(proof_data["salt"])
            behavior_hash = proof_data["behavior_hash"]
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=75000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["BEHAVIORAL"])
            behavior_input = dimension_key + behavior_hash.encode()
            derived_key = kdf.derive(behavior_input)
            calculated_proof = hashlib.sha256(derived_key).hexdigest()
            
            return calculated_proof == proof_id
        except Exception as e:
            logger.error(f"Behavioral proof verification error: {str(e)}")
            return False
    
    def _verify_contextual_proof(self, private_key: bytes, proof_id: str, proof_data: dict) -> bool:
        """Verify contextual dimension proof"""
        try:
            salt = bytes.fromhex(proof_data["salt"])
            context_data = proof_data["context"]
            
            context_str = json.dumps(context_data, sort_keys=True).encode()
            
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=60000,
                backend=default_backend()
            )
            
            dimension_key = self.generate_dimension_key(private_key, AUTH_DIMENSIONS["CONTEXTUAL"])
            context_input = dimension_key + context_str
            derived_key = kdf.derive(context_input)
            calculated_proof = hashlib.sha256(derived_key).hexdigest()
            
            return calculated_proof == proof_id
        except Exception as e:
            logger.error(f"Contextual proof verification error: {str(e)}")
            return False
    
    def verify_multi_dimensional(self, wif: str, proofs: dict, address: str) -> bool:
        """Verify all required dimension proofs"""
        try:
            # Check if we have all 5 dimensions
            if len(proofs) < 5:
                logger.warning(f"Insufficient proofs: {len(proofs)}/5 required")
                return False
            
            # Verify each dimension
            for dimension_type, proof_id in proofs.items():
                if not self.verify_proof(wif, proof_id, int(dimension_type)):
                    logger.warning(f"Failed verification for dimension {dimension_type}")
                    return False
            
            return True
        except Exception as e:
            logger.error(f"Multi-dimensional verification error: {str(e)}")
            return False