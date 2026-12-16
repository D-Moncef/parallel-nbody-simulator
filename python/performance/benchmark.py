"""Benchmark record validation and import/export helpers.

Only timings measured by the C engine should be labelled as real benchmark results.
This module intentionally does not time the mock preview backend.
"""
from __future__ import annotations
import csv
from pathlib import Path
from python.performance.metrics import build_comparison_rows

REQUIRED = {"bodies", "steps", "mode", "threads", "elapsed_seconds"}

def load_benchmark_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError("Missing CSV columns: " + ", ".join(sorted(missing)))
        rows = []
        for line, raw in enumerate(reader, start=2):
            try:
                row = {
                    "bodies": int(raw["bodies"]),
                    "steps": int(raw["steps"]),
                    "mode": raw["mode"].strip().lower(),
                    "threads": int(raw["threads"]),
                    "elapsed_seconds": float(raw["elapsed_seconds"]),
                }
                if row["mode"] not in {"sequential", "parallel"}:
                    raise ValueError("mode must be sequential or parallel")
                if min(row["bodies"], row["steps"], row["threads"]) < 1 or row["elapsed_seconds"] <= 0:
                    raise ValueError("numeric values must be positive")
                rows.append(row)
            except Exception as exc:
                raise ValueError(f"Invalid CSV row {line}: {exc}") from exc
    return build_comparison_rows(rows)

def export_benchmark_csv(path: str, rows: list[dict]) -> None:
    fields = ["bodies", "steps", "mode", "threads", "elapsed_seconds", "speedup", "efficiency"]
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
