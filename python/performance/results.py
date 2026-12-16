
import csv
import json

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class BenchmarkResult:
    """Stores the result of one benchmark execution."""

    num_bodies: int
    num_steps: int
    dt: float
    execution_mode: str
    num_threads: int
    elapsed_time: float

    scheduling_strategy: str = "static_contiguous"
    scheduling_chunk_size: int = 1
    loop_strategy: str = "outer"

    def validate(self):
        if self.num_bodies < 2:
            raise ValueError("A benchmark requires at least two bodies.")

        if self.num_steps < 1:
            raise ValueError("Number of steps must be positive.")

        if self.dt <= 0:
            raise ValueError("Time step must be positive.")

        if self.num_threads < 1:
            raise ValueError("Number of threads must be positive.")

        if self.elapsed_time <= 0:
            raise ValueError("Elapsed time must be positive.")


class PerformanceResults:
    """Stores and analyzes a collection of benchmark results."""

    def __init__(self):
        self.results: List[BenchmarkResult] = []

    def add_result(self, result: BenchmarkResult):
        result.validate()
        self.results.append(result)

    def get_speedup(self, parallel_result: BenchmarkResult) -> float:
        """Calculate speedup against a matching sequential benchmark."""

        baseline = self._find_sequential_baseline(parallel_result)

        if baseline is None:
            raise ValueError(
                "No matching sequential benchmark was found."
            )

        return baseline.elapsed_time / parallel_result.elapsed_time

    def get_efficiency(self, parallel_result: BenchmarkResult) -> float:
        """Calculate parallel efficiency as a percentage."""

        if parallel_result.execution_mode.lower() != "parallel":
            raise ValueError(
                "Efficiency is only defined here for parallel results."
            )

        speedup = self.get_speedup(parallel_result)

        return speedup / parallel_result.num_threads * 100.0

    def _find_sequential_baseline(
        self,
        parallel_result: BenchmarkResult,
    ) -> Optional[BenchmarkResult]:

        for result in self.results:
            if (
                result.execution_mode.lower() == "sequential"
                and result.num_bodies == parallel_result.num_bodies
                and result.num_steps == parallel_result.num_steps
                and result.dt == parallel_result.dt
            ):
                return result

        return None

    def export_csv(self, file_path):
        """Export all benchmark results to a CSV file."""

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        if not self.results:
            raise ValueError("There are no benchmark results to export.")

        fieldnames = list(asdict(self.results[0]).keys())

        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()

            for result in self.results:
                writer.writerow(asdict(result))

    def export_json(self, file_path):
        """Export all benchmark results to a JSON file."""

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = [asdict(result) for result in self.results]

        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)

            file.write("\n")

    def load_json(self, file_path):
        """Load benchmark results from a JSON file."""

        path = Path(file_path)

        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError("Benchmark JSON must contain a list.")

        loaded_results = []

        for item in data:
            if not isinstance(item, dict):
                raise ValueError("Each benchmark entry must be an object.")

            result = BenchmarkResult(**item)
            result.validate()
            loaded_results.append(result)

        self.results.extend(loaded_results)
