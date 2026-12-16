from __future__ import annotations

def calculate_metrics(sequential_seconds: float, parallel_seconds: float, threads: int) -> dict:
    if sequential_seconds <= 0 or parallel_seconds <= 0 or threads < 1:
        raise ValueError("Times and thread count must be positive.")
    speedup = sequential_seconds / parallel_seconds
    return {"speedup": speedup, "efficiency": speedup / threads}

def build_comparison_rows(records: list[dict]) -> list[dict]:
    """Each record: bodies, threads, mode, elapsed_seconds."""
    baseline = {}
    for row in records:
        if row["mode"] == "sequential":
            baseline[row["bodies"]] = row["elapsed_seconds"]
    result = []
    for row in records:
        seq = baseline.get(row["bodies"])
        item = dict(row)
        if seq and row["mode"] == "parallel":
            m = calculate_metrics(seq, row["elapsed_seconds"], row["threads"])
            item.update(m)
        else:
            item.update(speedup=None, efficiency=None)
        result.append(item)
    return result
