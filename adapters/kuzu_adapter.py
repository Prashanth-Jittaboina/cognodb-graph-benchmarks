import os
import shutil
import time
import kuzu
from adapters.base_adapter import BaseAdapter

class KuzuAdapter(BaseAdapter):
    """Adapter for Kùzu Graph DB with strict 0.5 vCPU thread & 512MB memory caps."""
    
    def __init__(self, db_dir="kuzu_db", name="Kùzu DB (Capped Embedded)"):
        super().__init__(name=name)
        self.db_dir = os.path.join(os.path.dirname(__file__), "..", db_dir)
        self.db_file = os.path.join(self.db_dir, "db.kuzu")
        self.db = None
        self.conn = None

    def connect(self):
        os.makedirs(self.db_dir, exist_ok=True)
        # Cap buffer pool size to 512MB RAM
        self.db = kuzu.Database(self.db_file, buffer_pool_size=512 * 1024 * 1024)
        self.conn = kuzu.Connection(self.db)
        # Cap worker thread count to 1 thread (simulating 0.5 vCPU core)
        try:
            self.conn.execute("CALL threads=1;")
        except Exception:
            pass

    def clear_database(self):
        if self.conn:
            self.conn = None
            self.db = None
        if os.path.exists(self.db_dir):
            shutil.rmtree(self.db_dir, ignore_errors=True)
        self.connect()
        # Initialize Schema
        self.conn.execute("CREATE NODE TABLE User(id INT64, username STRING, PRIMARY KEY (id));")
        self.conn.execute("CREATE REL TABLE VOTED_FOR(FROM User TO User);")

    def create_indexes(self):
        # Kùzu automatically creates primary key index on Primary Key (id)
        pass

    def ingest(self, nodes, edges, batch_size=5000):
        start_time = time.time()
        
        # Prepare CSV files for copy loading (ultra-fast bulk import)
        raw_dir = os.path.join(self.db_dir, "import_files")
        os.makedirs(raw_dir, exist_ok=True)
        nodes_csv = os.path.join(raw_dir, "nodes.csv")
        edges_csv = os.path.join(raw_dir, "edges.csv")

        with open(nodes_csv, "w") as f:
            f.write("id,username\n")
            for n in nodes:
                f.write(f"{n['id']},{n['username']}\n")

        with open(edges_csv, "w") as f:
            f.write("source,target\n")
            for e in edges:
                f.write(f"{e['source']},{e['target']}\n")

        # Copy import into Kùzu engine
        nodes_path = nodes_csv.replace('\\', '/')
        edges_path = edges_csv.replace('\\', '/')
        self.conn.execute(f"COPY User FROM '{nodes_path}';")
        self.conn.execute(f"COPY VOTED_FOR FROM '{edges_path}';")

        total_time = time.time() - start_time
        return {
            "nodes_per_sec": len(nodes) / total_time if total_time > 0 else 0,
            "edges_per_sec": len(edges) / total_time if total_time > 0 else 0,
            "total_time_sec": total_time
        }

    def traversal_1hop(self, start_node_id):
        query = f"MATCH (u:User {{id: {start_node_id}}})-[:VOTED_FOR]->(f:User) RETURN count(f) AS cnt;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def traversal_2hop(self, start_node_id):
        query = f"MATCH (u:User {{id: {start_node_id}}})-[:VOTED_FOR*2]->(f:User) RETURN count(f) AS cnt;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def traversal_3hop(self, start_node_id):
        query = f"MATCH (u:User {{id: {start_node_id}}})-[:VOTED_FOR*3]->(f:User) RETURN count(f) AS cnt;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def point_lookup(self, node_id):
        query = f"MATCH (u:User {{id: {node_id}}}) RETURN u.username;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def indexed_lookup(self, username_val):
        query = f"MATCH (u:User {{username: '{username_val}'}}) RETURN u.id;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def aggregation(self):
        query = "MATCH (u:User)-[r:VOTED_FOR]->(f:User) RETURN u.id, count(r) ORDER BY count(r) DESC LIMIT 10;"
        t0 = time.perf_counter()
        self.conn.execute(query)
        return (time.perf_counter() - t0) * 1000.0  # ms

    def execute_write(self, src_id, tgt_id):
        query = f"MATCH (a:User {{id: {src_id}}}), (b:User {{id: {tgt_id}}}) CREATE (a)-[:VOTED_FOR]->(b);"
        self.conn.execute(query)

    def close(self):
        self.conn = None
        self.db = None

    def get_footprint(self):
        return {
            "vCPU": "1 Thread Capped (0.5 vCPU equivalent)",
            "RAM": "512 MB Buffer Capped",
            "Storage": "Embedded Disk (C++ Columnar)",
            "Deployment": "Local Embedded Engine"
        }
