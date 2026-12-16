from __future__ import annotations
import csv
from pathlib import Path

FIELDS = ["bodies", "steps", "mode", "threads", "elapsed_seconds", "speedup", "efficiency"]

def export_csv(path: str, records: list[dict]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
