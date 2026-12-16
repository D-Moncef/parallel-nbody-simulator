from python.performance.metrics import calculate_metrics, build_comparison_rows

def test_metrics():
    result = calculate_metrics(10.0, 2.5, 4)
    assert result["speedup"] == 4.0
    assert result["efficiency"] == 1.0

def test_comparison():
    rows = build_comparison_rows([
        {"bodies": 100, "threads": 1, "mode": "sequential", "elapsed_seconds": 8.0},
        {"bodies": 100, "threads": 4, "mode": "parallel", "elapsed_seconds": 2.0},
    ])
    assert rows[1]["speedup"] == 4.0
