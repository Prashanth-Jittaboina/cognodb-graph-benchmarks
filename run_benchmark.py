import os
import sys
import time
import json
import random
import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv

# Ensure root is in path
sys.path.append(os.path.dirname(__file__))

from dataset.dataset_loader import load_dataset
from adapters.cognodb_adapter import CognoDBAdapter
from adapters.kuzu_adapter import KuzuAdapter
from adapters.neo4j_adapter import Neo4jAdapter
from adapters.memgraph_adapter import MemgraphAdapter
from adapters.falkordb_adapter import FalkorDBAdapter

load_dotenv()

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

def calculate_percentiles(latencies):
    """Calculates p50 and p95 latencies in ms."""
    if not latencies:
        return {"p50": 0.0, "p95": 0.0}
    arr = np.array(latencies)
    return {
        "p50": round(float(np.percentile(arr, 50)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "mean": round(float(np.mean(arr)), 2),
        "min": round(float(np.min(arr)), 2),
        "max": round(float(np.max(arr)), 2)
    }

def run_mixed_workload_sweep(adapter, nodes, sample_nodes, client_counts=[1, 10, 40], duration_sec=2):
    """Runs concurrent read/write stress testing across client counts."""
    sweep_results = {}
    node_ids = [n["id"] for n in nodes]
    
    for clients in client_counts:
        total_ops = 0
        end_time = time.time() + duration_sec
        
        def worker():
            nonlocal total_ops
            local_ops = 0
            while time.time() < end_time:
                # 80% read, 20% write
                if random.random() < 0.8:
                    start_id = random.choice(sample_nodes)
                    adapter.traversal_1hop(start_id)
                else:
                    src = random.choice(node_ids)
                    tgt = random.choice(node_ids)
                    adapter.execute_write(src, tgt)
                local_ops += 1
            return local_ops
                
        with ThreadPoolExecutor(max_workers=clients) as executor:
            futures = [executor.submit(worker) for _ in range(clients)]
            for f in futures:
                total_ops += f.result()
                
        qps = round(total_ops / duration_sec, 2)
        sweep_results[f"qps_{clients}_clients"] = qps
        print(f"  [{adapter.name}] Mixed Workload ({clients} clients): {qps} QPS")
        
    return sweep_results

def benchmark_adapter(adapter, nodes, edges, iterations=100, warmup_iterations=20):
    """Executes full benchmark suite on a given database adapter."""
    print(f"\n==========================================")
    print(f" Starting Benchmark: {adapter.name}")
    print(f"==========================================")
    
    try:
        adapter.connect()
    except Exception as e:
        print(f"Could not connect to {adapter.name}: {e}")
        return None

    # Step 1: Data Ingestion Benchmark
    print("Clearing database...")
    adapter.clear_database()
    adapter.create_indexes()
    
    print(f"Ingesting {len(nodes):,} nodes and {len(edges):,} relationships...")
    ingest_metrics = adapter.ingest(nodes, edges)
    print(f"  Ingest Throughput: {ingest_metrics['nodes_per_sec']:.1f} nodes/sec | {ingest_metrics['edges_per_sec']:.1f} rels/sec (Total: {ingest_metrics['total_time_sec']:.2f}s)")
    
    # Random selection of seed nodes for traversal tests
    all_node_ids = [n["id"] for n in nodes]
    all_usernames = [n["username"] for n in nodes]
    sample_node_ids = random.sample(all_node_ids, min(100, len(all_node_ids)))

    # Step 2: Warmup Phase
    print(f"Warming up database engine ({warmup_iterations} iterations)...")
    for src in sample_node_ids[:warmup_iterations]:
        adapter.traversal_1hop(src)
        adapter.point_lookup(src)

    # Step 3: Traversals (1-hop, 2-hop, 3-hop)
    print(f"Benchmarking Traversals ({iterations} iterations)...")
    t1_latencies = [adapter.traversal_1hop(random.choice(sample_node_ids)) for _ in range(iterations)]
    t2_latencies = [adapter.traversal_2hop(random.choice(sample_node_ids)) for _ in range(iterations)]
    t3_latencies = [adapter.traversal_3hop(random.choice(sample_node_ids)) for _ in range(iterations)]

    # Step 4: Lookups (Point & Indexed)
    print(f"Benchmarking Lookups ({iterations} iterations)...")
    point_latencies = [adapter.point_lookup(random.choice(all_node_ids)) for _ in range(iterations)]
    indexed_latencies = [adapter.indexed_lookup(random.choice(all_usernames)) for _ in range(iterations)]

    # Step 5: Aggregation
    print(f"Benchmarking Aggregations ({iterations} iterations)...")
    agg_latencies = [adapter.aggregation() for _ in range(iterations)]

    # Step 6: Mixed Workload Concurrency Sweeps
    print("Benchmarking Mixed Workload Concurrency Sweeps...")
    mixed_results = run_mixed_workload_sweep(adapter, nodes, sample_node_ids, client_counts=[1, 10, 40], duration_sec=3)

    # Step 7: Resource Footprint
    footprint = adapter.get_footprint()

    adapter.close()

    metrics = {
        "database": adapter.name,
        "ingest": {
            "total_time_sec": round(ingest_metrics["total_time_sec"], 2),
            "nodes_per_sec": round(ingest_metrics["nodes_per_sec"], 1),
            "edges_per_sec": round(ingest_metrics["edges_per_sec"], 1),
        },
        "traversal_1hop": calculate_percentiles(t1_latencies),
        "traversal_2hop": calculate_percentiles(t2_latencies),
        "traversal_3hop": calculate_percentiles(t3_latencies),
        "point_lookup": calculate_percentiles(point_latencies),
        "indexed_lookup": calculate_percentiles(indexed_latencies),
        "aggregation": calculate_percentiles(agg_latencies),
        "mixed_workload": mixed_results,
        "footprint": footprint
    }
    
    return metrics

def run_all_benchmarks(iterations=100):
    nodes, edges, dataset_stats = load_dataset()

    # Initialize Adapters
    adapters = []

    # 1. CognoDB Cloud Adapter
    cognodb_uri = os.getenv("COGNODB_URI")
    cognodb_user = os.getenv("COGNODB_USER", "cognodb")
    cognodb_pass = os.getenv("COGNODB_PASSWORD")
    if cognodb_uri and cognodb_pass:
        adapters.append(CognoDBAdapter(cognodb_uri, cognodb_user, cognodb_pass, name="CognoDB Cloud"))

    # 2. Kùzu Graph DB (Capped Embedded Engine for strict hardware parity)
    adapters.append(KuzuAdapter(name="Kùzu DB (Capped Embedded)"))

    # 3. Neo4j AuraDB / Neo4j
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_pass = os.getenv("NEO4J_PASSWORD", "neo4j")
    adapters.append(Neo4jAdapter(neo4j_uri, neo4j_user, neo4j_pass, name="Neo4j AuraDB"))

    # 4. Memgraph
    memgraph_uri = os.getenv("MEMGRAPH_URI", "bolt://localhost:7687")
    adapters.append(MemgraphAdapter(memgraph_uri, name="Memgraph Cloud"))

    # 5. FalkorDB / RedisGraph
    adapters.append(FalkorDBAdapter(name="FalkorDB"))

    all_metrics = []
    
    for adapter in adapters:
        res = benchmark_adapter(adapter, nodes, edges, iterations=iterations)
        if res:
            all_metrics.append(res)

    output_payload = {
        "dataset": dataset_stats,
        "results": all_metrics
    }

    json_path = os.path.join(RESULTS_DIR, "benchmark_results.json")
    with open(json_path, "w") as f:
        json.dump(output_payload, f, indent=2)

    # Flatten into summary dataframe
    summary_rows = []
    for m in all_metrics:
        row = {
            "Database": m["database"],
            "Ingest (rels/sec)": m["ingest"]["edges_per_sec"],
            "Ingest Time (s)": m["ingest"]["total_time_sec"],
            "1-Hop p50 (ms)": m["traversal_1hop"]["p50"],
            "1-Hop p95 (ms)": m["traversal_1hop"]["p95"],
            "2-Hop p50 (ms)": m["traversal_2hop"]["p50"],
            "2-Hop p95 (ms)": m["traversal_2hop"]["p95"],
            "3-Hop p50 (ms)": m["traversal_3hop"]["p50"],
            "3-Hop p95 (ms)": m["traversal_3hop"]["p95"],
            "Point Lookup p50 (ms)": m["point_lookup"]["p50"],
            "Point Lookup p95 (ms)": m["point_lookup"]["p95"],
            "Indexed Lookup p50 (ms)": m["indexed_lookup"]["p50"],
            "Indexed Lookup p95 (ms)": m["indexed_lookup"]["p95"],
            "Aggregation p50 (ms)": m["aggregation"]["p50"],
            "Aggregation p95 (ms)": m["aggregation"]["p95"],
            "Mixed 10-Client (QPS)": m["mixed_workload"].get("qps_10_clients", 0),
            "Mixed 40-Client (QPS)": m["mixed_workload"].get("qps_40_clients", 0),
        }
        summary_rows.append(row)

    df = pd.DataFrame(summary_rows)
    csv_path = os.path.join(RESULTS_DIR, "benchmark_summary.csv")
    df.to_csv(csv_path, index=False)

    print("\n==========================================")
    print(" SUMMARY BENCHMARK RESULTS TABLE")
    print("==========================================")
    print(df.to_string(index=False))
    print(f"\nSaved raw JSON to {json_path}")
    print(f"Saved summary CSV to {csv_path}")

if __name__ == "__main__":
    run_all_benchmarks(iterations=50)
