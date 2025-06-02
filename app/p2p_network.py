import socket
import threading
import json
import time
import random
import struct
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
import logging

from config import Config, NODE_ID

logger = logging.getLogger(__name__)

class P2PNetwork:
    """Enhanced P2P network implementation"""
    
    def __init__(self, blockchain):
        self.blockchain = blockchain
        self.node_id = NODE_ID
        self.peers = set(Config.INITIAL_PEERS)
        self.connected_peers = {}  # peer_id -> peer_info
        self.peer_sockets = {}  # peer_id -> socket
        self.peer_lock = threading.RLock()
        
        self.server_socket = None
        self.port = Config.P2P_PORT
        self.running = False
        
        # Network statistics
        self.message_stats = defaultdict(int)
        self.peer_stats = defaultdict(lambda: {
            'messages_sent': 0,
            'messages_received': 0,
            'bytes_sent': 0,
            'bytes_received': 0,
            'last_seen': 0,
            'latency': 0
        })
        
        # Message handlers
        self.message_handlers = {
            'handshake': self._handle_handshake,
            'ping': self._handle_ping,
            'pong': self._handle_pong,
            'getblocks': self._handle_getblocks,
            'blocks': self._handle_blocks,
            'inv': self._handle_inv,
            'getdata': self._handle_getdata,
            'tx': self._handle_tx,
            'block': self._handle_block,
            'addr': self._handle_addr,
            'getaddr': self._handle_getaddr
        }
    
    def start(self):
        """Start P2P network"""
        if self.running:
            return
        
        self.running = True
        
        # Start server
        server_thread = threading.Thread(target=self._start_server, daemon=True)
        server_thread.start()
        
        # Connect to initial peers
        connect_thread = threading.Thread(target=self._connect_to_peers, daemon=True)
        connect_thread.start()
        
        # Start maintenance tasks
        maintenance_thread = threading.Thread(target=self._maintenance_loop, daemon=True)
        maintenance_thread.start()
        
        logger.info(f"P2P network started on port {self.port}")
    
    def _start_server(self):
        """Start TCP server"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('0.0.0.0', self.port))
            self.server_socket.listen(Config.MAX_PEERS)
            
            logger.info(f"P2P server listening on port {self.port}")
            
            while self.running:
                try:
                    client_socket, address = self.server_socket.accept()
                    
                    # Handle new connection
                    threading.Thread(
                        target=self._handle_peer_connection,
                        args=(client_socket, address, False),
                        daemon=True
                    ).start()
                    
                except Exception as e:
                    if self.running:
                        logger.error(f"Error accepting connection: {str(e)}")
                        
        except Exception as e:
            logger.error(f"Server error: {str(e)}")
    
    def _connect_to_peers(self):
        """Connect to known peers"""
        while self.running:
            try:
                # Get peers we're not connected to
                with self.peer_lock:
                    connected_addresses = set(
                        peer['address'] for peer in self.connected_peers.values()
                    )
                    peers_to_connect = self.peers - connected_addresses
                    current_peer_count = len(self.connected_peers)
                
                # Limit connections
                if current_peer_count >= Config.MAX_PEERS:
                    time.sleep(30)
                    continue
                
                # Connect to random peers
                for peer_address in random.sample(
                    list(peers_to_connect), 
                    min(len(peers_to_connect), 5)
                ):
                    try:
                        host, port = peer_address.split(':')
                        port = int(port)
                        
                        # Create socket
                        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        sock.settimeout(10)
                        
                        # Connect
                        sock.connect((host, port))
                        
                        # Handle connection
                        threading.Thread(
                            target=self._handle_peer_connection,
                            args=(sock, (host, port), True),
                            daemon=True
                        ).start()
                        
                    except Exception as e:
                        logger.debug(f"Failed to connect to {peer_address}: {str(e)}")
                
                # Wait before next connection attempt
                time.sleep(10)
                
            except Exception as e:
                logger.error(f"Connection loop error: {str(e)}")
                time.sleep(5)
    
    def _handle_peer_connection(self, sock: socket.socket, address: tuple, 
                               outgoing: bool):
        """Handle peer connection"""
        peer_id = None
        
        try:
            # Set socket options
            sock.settimeout(Config.PEER_TIMEOUT)
            
            # Send handshake
            handshake = {
                'version': 1,
                'node_id': self.node_id,
                'height': len(self.blockchain.chain),
                'services': 1,  # Full node
                'timestamp': time.time()
            }
            
            self._send_message(sock, 'handshake', handshake)
            
            # Receive handshake
            msg_type, payload = self._receive_message(sock)
            if msg_type != 'handshake':
                logger.warning(f"Expected handshake, got {msg_type}")
                sock.close()
                return
            
            peer_id = payload['node_id']
            
            # Check if already connected
            with self.peer_lock:
                if peer_id in self.connected_peers:
                    logger.debug(f"Already connected to {peer_id}")
                    sock.close()
                    return
                
                # Add peer
                self.connected_peers[peer_id] = {
                    'address': f"{address[0]}:{address[1]}",
                    'version': payload['version'],
                    'height': payload['height'],
                    'services': payload['services'],
                    'connected_at': time.time(),
                    'last_seen': time.time(),
                    'outgoing': outgoing
                }
                
                self.peer_sockets[peer_id] = sock
            
            logger.info(f"Connected to peer {peer_id[:8]}... at {address[0]}:{address[1]}")
            
            # Send initial messages
            self._send_message(sock, 'getaddr', {})
            
            # Start message loop
            while self.running:
                try:
                    msg_type, payload = self._receive_message(sock)
                    
                    # Update stats
                    self.peer_stats[peer_id]['messages_received'] += 1
                    self.peer_stats[peer_id]['last_seen'] = time.time()
                    self.message_stats[msg_type] += 1
                    
                    # Handle message
                    if msg_type in self.message_handlers:
                        self.message_handlers[msg_type](peer_id, payload)
                    else:
                        logger.warning(f"Unknown message type: {msg_type}")
                        
                except socket.timeout:
                    # Send ping
                    self._send_message(sock, 'ping', {'nonce': random.randint(0, 2**64)})
                    
                except Exception as e:
                    logger.error(f"Message handling error: {str(e)}")
                    break
                    
        except Exception as e:
            logger.error(f"Peer connection error: {str(e)}")
            
        finally:
            # Clean up
            with self.peer_lock:
                if peer_id and peer_id in self.connected_peers:
                    del self.connected_peers[peer_id]
                    del self.peer_sockets[peer_id]
            
            try:
                sock.close()
            except:
                pass
            
            if peer_id:
                logger.info(f"Disconnected from peer {peer_id[:8]}...")
    
    def _send_message(self, sock: socket.socket, msg_type: str, payload: Dict[str, Any]):
        """Send message to peer"""
        try:
            # Create message
            message = {
                'type': msg_type,
                'payload': payload
            }
            
            # Serialize
            data = json.dumps(message).encode()
            
            # Send length prefix
            sock.send(struct.pack('>I', len(data)))
            
            # Send data
            sock.send(data)
            
        except Exception as e:
            logger.error(f"Send message error: {str(e)}")
            raise
    
    def _receive_message(self, sock: socket.socket) -> Tuple[str, Dict[str, Any]]:
        """Receive message from peer"""
        try:
            # Receive length
            length_data = self._receive_all(sock, 4)
            if not length_data:
                raise ConnectionError("Connection closed")
            
            length = struct.unpack('>I', length_data)[0]
            
            # Validate length
            if length > 10 * 1024 * 1024:  # 10MB max
                raise ValueError(f"Message too large: {length}")
            
            # Receive data
            data = self._receive_all(sock, length)
            if not data:
                raise ConnectionError("Connection closed")
            
            # Parse message
            message = json.loads(data.decode())
            
            return message['type'], message['payload']
            
        except Exception as e:
            logger.error(f"Receive message error: {str(e)}")
            raise
    
    def _receive_all(self, sock: socket.socket, length: int) -> bytes:
        """Receive exact amount of data"""
        data = b''
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                return None
            data += chunk
        return data
    
    def broadcast_transaction(self, tx: Dict[str, Any]):
        """Broadcast transaction to peers"""
        inv_message = {
            'type': 'tx',
            'hashes': [tx['txid']]
        }
        
        self._broadcast_message('inv', inv_message)
    
    def broadcast_block(self, block: Dict[str, Any]):
        """Broadcast block to peers"""
        inv_message = {
            'type': 'block',
            'hashes': [block['hash']]
        }
        
        self._broadcast_message('inv', inv_message)
    
    def _broadcast_message(self, msg_type: str, payload: Dict[str, Any]):
        """Broadcast message to all peers"""
        with self.peer_lock:
            for peer_id, sock in self.peer_sockets.items():
                try:
                    self._send_message(sock, msg_type, payload)
                    self.peer_stats[peer_id]['messages_sent'] += 1
                except Exception as e:
                    logger.error(f"Failed to send to {peer_id}: {str(e)}")
    
    # Message handlers
    def _handle_handshake(self, peer_id: str, payload: Dict[str, Any]):
        """Handle handshake message"""
        # Update peer info
        with self.peer_lock:
            if peer_id in self.connected_peers:
                self.connected_peers[peer_id].update({
                    'height': payload['height'],
                    'version': payload['version'],
                    'services': payload['services']
                })
    
    def _handle_ping(self, peer_id: str, payload: Dict[str, Any]):
        """Handle ping message"""
        # Send pong
        sock = self.peer_sockets.get(peer_id)
        if sock:
            self._send_message(sock, 'pong', {'nonce': payload['nonce']})
    
    def _handle_pong(self, peer_id: str, payload: Dict[str, Any]):
        """Handle pong message"""
        # Update latency
        with self.peer_lock:
            if peer_id in self.connected_peers:
                self.connected_peers[peer_id]['last_seen'] = time.time()
    
    def _handle_getblocks(self, peer_id: str, payload: Dict[str, Any]):
        """Handle getblocks request"""
        start_height = payload.get('start_height', 0)
        end_height = payload.get('end_height', start_height + 500)
        
        # Limit blocks
        end_height = min(end_height, start_height + 500)
        end_height = min(end_height, len(self.blockchain.chain))
        
        # Get blocks
        blocks = []
        for height in range(start_height, end_height):
            if height < len(self.blockchain.chain):
                blocks.append(self.blockchain.chain[height])
        
        # Send blocks
        sock = self.peer_sockets.get(peer_id)
        if sock:
            self._send_message(sock, 'blocks', {'blocks': blocks})
    
    def _handle_blocks(self, peer_id: str, payload: Dict[str, Any]):
        """Handle blocks message"""
        blocks = payload.get('blocks', [])
        
        for block in blocks:
            # Validate and add block
            if self.blockchain.consensus.validate_block(block):
                self.blockchain.consensus.add_block(block)
    
    def _handle_inv(self, peer_id: str, payload: Dict[str, Any]):
        """Handle inventory message"""
        inv_type = payload.get('type')
        hashes = payload.get('hashes', [])
        
        # Request unknown items
        unknown_hashes = []
        
        for hash_val in hashes:
            if inv_type == 'tx':
                if not self.blockchain.get_transaction(hash_val):
                    unknown_hashes.append(hash_val)
            elif inv_type == 'block':
                if not self.blockchain.get_block(hash_val):
                    unknown_hashes.append(hash_val)
        
        # Request data
        if unknown_hashes:
            sock = self.peer_sockets.get(peer_id)
            if sock:
                self._send_message(sock, 'getdata', {
                    'type': inv_type,
                    'hashes': unknown_hashes
                })
    
    def _handle_getdata(self, peer_id: str, payload: Dict[str, Any]):
        """Handle getdata request"""
        data_type = payload.get('type')
        hashes = payload.get('hashes', [])
        
        sock = self.peer_sockets.get(peer_id)
        if not sock:
            return
        
        for hash_val in hashes:
            if data_type == 'tx':
                tx = self.blockchain.get_transaction(hash_val)
                if tx:
                    self._send_message(sock, 'tx', tx)
            elif data_type == 'block':
                block = self.blockchain.get_block(hash_val)
                if block:
                    self._send_message(sock, 'block', block)
    
    def _handle_tx(self, peer_id: str, payload: Dict[str, Any]):
        """Handle transaction message"""
        # Validate and add to mempool
        if self.blockchain._validate_transaction(payload):
            self.blockchain.mempool.add_transaction(payload)
    
    def _handle_block(self, peer_id: str, payload: Dict[str, Any]):
        """Handle block message"""
        # Validate and add block
        if self.blockchain.consensus.validate_block(payload):
            self.blockchain.consensus.add_block(payload)
    
    def _handle_addr(self, peer_id: str, payload: Dict[str, Any]):
        """Handle address message"""
        addresses = payload.get('addresses', [])
        
        # Add new addresses
        for addr in addresses:
            if self._is_valid_address(addr) and addr not in self.peers:
                self.peers.add(addr)
        
        # Limit peer list size
        if len(self.peers) > 1000:
            self.peers = set(random.sample(list(self.peers), 1000))
    
    def _handle_getaddr(self, peer_id: str, payload: Dict[str, Any]):
        """Handle getaddr request"""
        # Send random selection of known peers
        addresses = random.sample(list(self.peers), min(len(self.peers), 100))
        
        sock = self.peer_sockets.get(peer_id)
        if sock:
            self._send_message(sock, 'addr', {'addresses': addresses})
    
    def _is_valid_address(self, address: str) -> bool:
        """Validate peer address format"""
        try:
            parts = address.split(':')
            if len(parts) != 2:
                return False
            
            host, port = parts
            port = int(port)
            
            # Basic validation
            if port < 1 or port > 65535:
                return False
            
            # Could add more validation here
            return True
            
        except:
            return False
    
    def _maintenance_loop(self):
        """Periodic maintenance tasks"""
        while self.running:
            try:
                time.sleep(30)  # Run every 30 seconds
                
                # Clean up dead connections
                with self.peer_lock:
                    current_time = time.time()
                    dead_peers = []
                    
                    for peer_id, peer_info in self.connected_peers.items():
                        if current_time - peer_info['last_seen'] > Config.PEER_TIMEOUT:
                            dead_peers.append(peer_id)
                    
                    for peer_id in dead_peers:
                        logger.info(f"Removing inactive peer {peer_id[:8]}...")
                        if peer_id in self.peer_sockets:
                            try:
                                self.peer_sockets[peer_id].close()
                            except:
                                pass
                            del self.peer_sockets[peer_id]
                        del self.connected_peers[peer_id]
                
                # Request blocks if behind
                if self.connected_peers:
                    our_height = len(self.blockchain.chain)
                    max_peer_height = max(
                        peer['height'] for peer in self.connected_peers.values()
                    )
                    
                    if max_peer_height > our_height:
                        # Request blocks from random peer
                        peer_id = random.choice(list(self.connected_peers.keys()))
                        sock = self.peer_sockets.get(peer_id)
                        
                        if sock:
                            self._send_message(sock, 'getblocks', {
                                'start_height': our_height,
                                'end_height': our_height + 500
                            })
                
            except Exception as e:
                logger.error(f"Maintenance loop error: {str(e)}")
    
    def get_peer_info(self) -> List[Dict[str, Any]]:
        """Get information about connected peers"""
        with self.peer_lock:
            peer_info = []
            
            for peer_id, info in self.connected_peers.items():
                stats = self.peer_stats.get(peer_id, {})
                
                peer_info.append({
                    'id': peer_id[:8] + '...',
                    'address': info['address'],
                    'version': info['version'],
                    'height': info['height'],
                    'connected_at': info['connected_at'],
                    'last_seen': info['last_seen'],
                    'messages_sent': stats.get('messages_sent', 0),
                    'messages_received': stats.get('messages_received', 0),
                    'latency': stats.get('latency', 0)
                })
            
            return peer_info
    
    def stop(self):
        """Stop P2P network"""
        self.running = False
        
        # Close all connections
        with self.peer_lock:
            for sock in self.peer_sockets.values():
                try:
                    sock.close()
                except:
                    pass
        
        # Close server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("P2P network stopped")