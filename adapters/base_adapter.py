from abc import ABC, abstractmethod

class BaseAdapter(ABC):
    """Abstract Base Class for all Graph Database Adapters."""
    
    def __init__(self, name, config=None):
        self.name = name
        self.config = config or {}
        
    @abstractmethod
    def connect(self):
        """Establish database connection."""
        pass
        
    @abstractmethod
    def clear_database(self):
        """Wipe existing data from database instance."""
        pass
        
    @abstractmethod
    def create_indexes(self):
        """Create secondary/property indexes."""
        pass
        
    @abstractmethod
    def ingest(self, nodes, edges, batch_size=1000):
        """
        Batch ingest nodes and relationships.
        Returns dict: { 'nodes_per_sec': float, 'edges_per_sec': float, 'total_time_sec': float }
        """
        pass
        
    @abstractmethod
    def traversal_1hop(self, start_node_id):
        """Execute 1-hop traversal: MATCH (p:User {id: $id})-[:VOTED_FOR]->(f) RETURN count(f)"""
        pass
        
    @abstractmethod
    def traversal_2hop(self, start_node_id):
        """Execute 2-hop traversal: MATCH (p:User {id: $id})-[:VOTED_FOR*2]->(f) RETURN count(f)"""
        pass

    @abstractmethod
    def traversal_3hop(self, start_node_id):
        """Execute 3-hop traversal: MATCH (p:User {id: $id})-[:VOTED_FOR*3]->(f) RETURN count(f)"""
        pass

    @abstractmethod
    def point_lookup(self, node_id):
        """Point lookup by primary key ID: MATCH (u:User {id: $id}) RETURN u"""
        pass

    @abstractmethod
    def indexed_lookup(self, username_val):
        """Indexed property lookup: MATCH (u:User {username: $username}) RETURN u"""
        pass

    @abstractmethod
    def aggregation(self):
        """Group-by aggregation query: MATCH (u:User)-[r:VOTED_FOR]->() RETURN u.id, count(r) ORDER BY count(r) DESC LIMIT 10"""
        pass

    @abstractmethod
    def execute_write(self, src_id, tgt_id):
        """Single write transaction for mixed workload concurrent testing."""
        pass

    @abstractmethod
    def close(self):
        """Close connection pools."""
        pass

    def get_footprint(self):
        """Return resource footprint details."""
        return {
            "vCPU": "0.5 (Burstable)",
            "RAM": "512 MB",
            "Storage": "1 GB",
            "Notes": "Standard Free Tier Parity"
        }
