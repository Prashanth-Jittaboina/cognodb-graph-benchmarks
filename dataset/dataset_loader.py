import os
import gzip
import urllib.request
import pandas as pd

DATASET_URL = "https://snap.stanford.edu/data/wiki-Vote.txt.gz"
RAW_DIR = os.path.join(os.path.dirname(__file__), "raw")
GZ_PATH = os.path.join(RAW_DIR, "wiki-Vote.txt.gz")
TXT_PATH = os.path.join(RAW_DIR, "wiki-Vote.txt")

def download_dataset():
    """Downloads SNAP wiki-Vote dataset if not already present."""
    os.makedirs(RAW_DIR, exist_ok=True)
    if not os.path.exists(TXT_PATH):
        if not os.path.exists(GZ_PATH):
            print(f"Downloading dataset from {DATASET_URL}...")
            urllib.request.urlretrieve(DATASET_URL, GZ_PATH)
            print("Download complete.")
        
        print("Extracting dataset...")
        with gzip.open(GZ_PATH, 'rb') as f_in:
            with open(TXT_PATH, 'wb') as f_out:
                f_out.write(f_in.read())
        print("Extraction complete.")

def load_dataset(max_edges=None):
    """
    Parses SNAP wiki-Vote into nodes and edges lists.
    Returns:
        nodes: list of dicts [{'id': int, 'label': 'User', 'username': str}]
        edges: list of dicts [{'source': int, 'target': int, 'type': 'VOTED_FOR'}]
        stats: dict summarizing node and edge counts
    """
    download_dataset()
    
    unique_nodes = set()
    edges = []
    
    print("Parsing graph dataset...")
    with open(TXT_PATH, 'r') as f:
        for line in f:
            if line.startswith('#'):
                continue
            parts = line.strip().split()
            if len(parts) >= 2:
                src, tgt = int(parts[0]), int(parts[1])
                unique_nodes.add(src)
                unique_nodes.add(tgt)
                edges.append({'source': src, 'target': tgt, 'type': 'VOTED_FOR'})
                if max_edges and len(edges) >= max_edges:
                    break
                    
    nodes = [{'id': node_id, 'label': 'User', 'username': f"user_{node_id}"} for node_id in unique_nodes]
    
    stats = {
        "dataset_name": "SNAP wiki-Vote",
        "nodes_count": len(nodes),
        "edges_count": len(edges),
        "source": DATASET_URL
    }
    
    print(f"Loaded Graph Dataset: {stats['nodes_count']:,} nodes, {stats['edges_count']:,} relationships.")
    return nodes, edges, stats

if __name__ == "__main__":
    nodes, edges, stats = load_dataset()
    print("Sample Node:", nodes[0])
    print("Sample Edge:", edges[0])
