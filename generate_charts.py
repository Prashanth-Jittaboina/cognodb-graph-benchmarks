import os
import json
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
JSON_PATH = os.path.join(RESULTS_DIR, "benchmark_results.json")

def generate_all_charts():
    if not os.path.exists(JSON_PATH):
        print(f"No results JSON found at {JSON_PATH}. Run run_benchmark.py first.")
        return

    with open(JSON_PATH, "r") as f:
        data = json.load(f)

    results = data["results"]
    databases = [r["database"] for r in results]
    
    # Modern Styling Setup
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    sns.set_palette("husl")
    plt.rcParams.update({'font.sans-serif': 'Arial', 'font.family': 'sans-serif'})

    # 1. Ingest Throughput Chart
    plt.figure(figsize=(10, 5))
    ingest_rates = [r["ingest"]["edges_per_sec"] for r in results]
    bars = plt.bar(databases, ingest_rates, color=['#4F46E5', '#0EA5E9', '#10B981', '#F59E0B', '#EC4899'])
    plt.title("Data Ingestion Throughput (Relationships / Sec)", fontsize=14, fontweight='bold', pad=15)
    plt.ylabel("Relationships / Second", fontsize=12)
    plt.xlabel("Graph Database Engine", fontsize=12)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + (max(ingest_rates)*0.01),
                 f'{height:,.0f}', ha='center', va='bottom', fontweight='bold')
                 
    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS_DIR, "ingest_throughput.png"), dpi=300)
    plt.close()

    # 2. Traversal Latency Comparison Chart (1-hop, 2-hop, 3-hop p50)
    plt.figure(figsize=(12, 6))
    x = np.arange(len(databases))
    width = 0.25

    t1_p50 = [r["traversal_1hop"]["p50"] for r in results]
    t2_p50 = [r["traversal_2hop"]["p50"] for r in results]
    t3_p50 = [r["traversal_3hop"]["p50"] for r in results]

    plt.bar(x - width, t1_p50, width, label='1-Hop Traversal (p50)', color='#3B82F6')
    plt.bar(x, t2_p50, width, label='2-Hop Traversal (p50)', color='#F59E0B')
    plt.bar(x + width, t3_p50, width, label='3-Hop Traversal (p50)', color='#EF4444')

    plt.title("Graph Traversal Latency Comparison (Lower is Better)", fontsize=14, fontweight='bold', pad=15)
    plt.ylabel("p50 Latency (ms)", fontsize=12)
    plt.xticks(x, databases, rotation=15, ha='right')
    plt.legend()
    plt.yscale('log')
    plt.grid(True, which="both", ls="--", alpha=0.5)
    
    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS_DIR, "traversal_latencies.png"), dpi=300)
    plt.close()

    # 3. Lookup & Aggregation Latency Chart (p50 / p95)
    plt.figure(figsize=(12, 6))
    point_p50 = [r["point_lookup"]["p50"] for r in results]
    indexed_p50 = [r["indexed_lookup"]["p50"] for r in results]
    agg_p50 = [r["aggregation"]["p50"] for r in results]

    x = np.arange(len(databases))
    width = 0.25

    plt.bar(x - width, point_p50, width, label='Point Lookup (PK)', color='#10B981')
    plt.bar(x, indexed_p50, width, label='Indexed Lookup', color='#8B5CF6')
    plt.bar(x + width, agg_p50, width, label='Aggregation (Group-By)', color='#6366F1')

    plt.title("Point Lookup & Aggregation p50 Latencies (ms)", fontsize=14, fontweight='bold', pad=15)
    plt.ylabel("p50 Latency (ms)", fontsize=12)
    plt.xticks(x, databases, rotation=15, ha='right')
    plt.legend()
    plt.grid(axis='y', linestyle='--', alpha=0.7)

    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS_DIR, "lookup_latencies.png"), dpi=300)
    plt.close()

    # 4. Mixed Workload Concurrency Sweeps Line Chart
    plt.figure(figsize=(10, 5))
    clients = [1, 10, 40]
    
    for r in results:
        db_name = r["database"]
        mw = r["mixed_workload"]
        qps_vals = [mw.get("qps_1_clients", 0), mw.get("qps_10_clients", 0), mw.get("qps_40_clients", 0)]
        plt.plot(clients, qps_vals, marker='o', linewidth=2.5, label=db_name)

    plt.title("Mixed Workload Throughput vs Concurrency (QPS)", fontsize=14, fontweight='bold', pad=15)
    plt.xlabel("Concurrent Clients", fontsize=12)
    plt.ylabel("Sustained QPS (Queries / Sec)", fontsize=12)
    plt.xticks(clients)
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.7)

    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS_DIR, "mixed_workload_concurrency.png"), dpi=300)
    plt.close()

    print("Successfully generated all visual benchmark charts in results/")

if __name__ == "__main__":
    generate_all_charts()
