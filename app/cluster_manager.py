import asyncio
import aioredis
from typing import Dict, List, Any, Optional, Set
import msgpack
import hashlib
import time
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class NodeInfo:
    """Information about a cluster node"""
    node_id: str
    host: str
    port: int
    role: str  # master, replica, validator
    shard_id: Optional[int] = None
    last_heartbeat: float = 0
    status: str = 'unknown'

class ClusterManager:
    """Manages blockchain cluster for horizontal scaling"""
    
    def __init__(self, node_id: str, redis_url: str):
        self.node_id = node_id
        self.redis_url = redis_url
        self.redis = None
        self.nodes: Dict[str, NodeInfo] = {}
        self.shard_count = 4  # Number of shards
        self.replication_factor = 3
        self.heartbeat_interval = 5
        self.heartbeat_timeout = 15
        
    async def initialize(self):
        """Initialize cluster manager"""
        self.redis = await aioredis.create_redis_pool(self.redis_url)
        
        # Register this node
        await self._register_node()
        
        # Start heartbeat
        asyncio.create_task(self._heartbeat_loop())
        
        # Start node discovery
        asyncio.create_task(self._discovery_loop())
    
    async def _register_node(self):
        """Register this node in the cluster"""
        node_info = {
            'node_id': self.node_id,
            'host': os.getenv('NODE_HOST', 'localhost'),
            'port': int(os.getenv('NODE_PORT', 8333)),
            'role': os.getenv('NODE_ROLE', 'replica'),
            'shard_id': self._calculate_shard_assignment(),
            'last_heartbeat': time.time(),
            'status': 'active'
        }
        
        await self.redis.hset(
            'cluster:nodes',
            self.node_id,
            msgpack.packb(node_info)
        )
    
    def _calculate_shard_assignment(self) -> int:
        """Calculate which shard this node should handle"""
        # Simple hash-based assignment
        node_hash = int(hashlib.sha256(self.node_id.encode()).hexdigest(), 16)
        return node_hash % self.shard_count
    
    async def _heartbeat_loop(self):
        """Send periodic heartbeats"""
        while True:
            try:
                await self.redis.hset(
                    f'cluster:heartbeat:{self.node_id}',
                    'timestamp',
                    str(time.time())
                )
                await self.redis.expire(
                    f'cluster:heartbeat:{self.node_id}',
                    self.heartbeat_timeout
                )
                
                await asyncio.sleep(self.heartbeat_interval)
                
            except Exception as e:
                logger.error(f"Heartbeat error: {e}")
                await asyncio.sleep(self.heartbeat_interval)
    
    async def _discovery_loop(self):
        """Discover and monitor cluster nodes"""
        while True:
            try:
                # Get all nodes
                nodes_data = await self.redis.hgetall('cluster:nodes')
                
                for node_id, data in nodes_data.items():
                    node_id = node_id.decode()
                    node_info = msgpack.unpackb(data)
                    
                    # Check heartbeat
                    heartbeat = await self.redis.get(f'cluster:heartbeat:{node_id}')
                    if heartbeat:
                        node_info['last_heartbeat'] = float(heartbeat)
                        node_info['status'] = 'active'
                    else:
                        node_info['status'] = 'inactive'
                    
                    self.nodes[node_id] = NodeInfo(**node_info)
                
                # Remove stale nodes
                current_time = time.time()
                for node_id, node in list(self.nodes.items()):
                    if current_time - node.last_heartbeat > self.heartbeat_timeout * 2:
                        del self.nodes[node_id]
                        await self.redis.hdel('cluster:nodes', node_id)
                
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"Discovery error: {e}")
                await asyncio.sleep(10)
    
    def get_shard_for_key(self, key: str) -> int:
        """Determine which shard should handle a key"""
        key_hash = int(hashlib.sha256(key.encode()).hexdigest(), 16)
        return key_hash % self.shard_count
    
    async def get_nodes_for_shard(self, shard_id: int) -> List[NodeInfo]:
        """Get all nodes responsible for a shard"""
        nodes = []
        for node in self.nodes.values():
            if node.shard_id == shard_id and node.status == 'active':
                nodes.append(node)
        
        return sorted(nodes, key=lambda n: n.role == 'master', reverse=True)
    
    async def route_request(self, key: str, operation: str, data: Any) -> Any:
        """Route request to appropriate node"""
        shard_id = self.get_shard_for_key(key)
        nodes = await self.get_nodes_for_shard(shard_id)
        
        if not nodes:
            raise Exception(f"No nodes available for shard {shard_id}")
        
        # Try master first, then replicas
        for node in nodes:
            try:
                result = await self._send_request(node, operation, data)
                return result
            except Exception as e:
                logger.error(f"Request to {node.node_id} failed: {e}")
                continue
        
        raise Exception("All nodes failed")
    
    async def _send_request(self, node: NodeInfo, operation: str, data: Any) -> Any:
        """Send request to a specific node"""
        # This would use gRPC or HTTP to communicate
        # Simplified for example
        pass
    
    async def replicate_data(self, key: str, data: Any):
        """Replicate data across nodes"""
        shard_id = self.get_shard_for_key(key)
        nodes = await self.get_nodes_for_shard(shard_id)
        
        # Replicate to N nodes
        replication_tasks = []
        for node in nodes[:self.replication_factor]:
            if node.node_id != self.node_id:
                task = asyncio.create_task(
                    self._replicate_to_node(node, key, data)
                )
                replication_tasks.append(task)
        
        # Wait for majority
        if replication_tasks:
            done, pending = await asyncio.wait(
                replication_tasks,
                return_when=asyncio.FIRST_COMPLETED
            )
            
            # Cancel pending tasks
            for task in pending:
                task.cancel()
    
    async def _replicate_to_node(self, node: NodeInfo, key: str, data: Any):
        """Replicate data to a specific node"""
        # Implementation would use actual network protocol
        pass
    
    async def handle_node_failure(self, failed_node_id: str):
        """Handle node failure and reassign work"""
        failed_node = self.nodes.get(failed_node_id)
        if not failed_node:
            return
        
        logger.warning(f"Node {failed_node_id} failed, reassigning work")
       
       # Find all keys assigned to failed node
        if failed_node.role == 'master':
           # Promote a replica to master
           shard_nodes = await self.get_nodes_for_shard(failed_node.shard_id)
           for node in shard_nodes:
               if node.role == 'replica' and node.status == 'active':
                   await self._promote_to_master(node)
                   break
       
       # Trigger rebalancing
        await self._rebalance_cluster()
   
    async def _promote_to_master(self, node: NodeInfo):
       """Promote replica to master"""
       node.role = 'master'
       await self.redis.hset(
           'cluster:nodes',
           node.node_id,
           msgpack.packb(node.__dict__)
       )
       
       logger.info(f"Promoted {node.node_id} to master for shard {node.shard_id}")
   
    async def _rebalance_cluster(self):
       """Rebalance data across cluster"""
       # This would implement consistent hashing or similar
       # to redistribute data when nodes join/leave
       pass