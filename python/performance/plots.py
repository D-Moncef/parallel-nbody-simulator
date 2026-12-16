
from pathlib import Path
from typing import Optional

import matplotlib.pyplot as plt

from python.performance.results import PerformanceResults, BenchmarkResult


class PerformancePlots:
    """Generates graphs from benchmark results."""

    def __init__(self, results: PerformanceResults):
        self.results = results

    def _get_parallel_results(self):
        return [
            result
            for result in self.results.results
            if result.execution_mode.lower() == "parallel"
        ]

    def _get_sequential_results(self):
        return [
            result
            for result in self.results.results
            if result.execution_mode.lower() == "sequential"
        ]

    @staticmethod
    def _save_figure(fig, save_path: Optional[str]):
        if save_path is not None:
            path = Path(save_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(path, dpi=300, bbox_inches="tight")

    def plot_execution_time(self, save_path=None, show=True):
        """Plot execution time against thread count."""

        parallel_results = self._get_parallel_results()

        if not parallel_results:
            raise ValueError("No parallel benchmark results are available.")

        fig, ax = plt.subplots()

        strategies = sorted({
            (
                result.scheduling_strategy,
                result.loop_strategy,
            )
            for result in parallel_results
        })

        for scheduling, loop in strategies:
            selected = [
                result
                for result in parallel_results
                if result.scheduling_strategy == scheduling
                and result.loop_strategy == loop
            ]

            selected.sort(key=lambda result: result.num_threads)

            ax.plot(
                [result.num_threads for result in selected],
                [result.elapsed_time for result in selected],
                marker="o",
                label=f"{scheduling} / {loop}",
            )

        ax.set_xlabel("Number of threads")
        ax.set_ylabel("Execution time (seconds)")
        ax.set_title("Parallel execution time")
        ax.grid(True)
        ax.legend()

        self._save_figure(fig, save_path)

        if show:
            plt.show()

        return fig

    def plot_speedup(self, save_path=None, show=True):
        """Plot speedup against thread count."""

        parallel_results = self._get_parallel_results()

        if not parallel_results:
            raise ValueError("No parallel benchmark results are available.")

        fig, ax = plt.subplots()

        strategies = sorted({
            (
                result.scheduling_strategy,
                result.loop_strategy,
            )
            for result in parallel_results
        })

        for scheduling, loop in strategies:
            selected = [
                result
                for result in parallel_results
                if result.scheduling_strategy == scheduling
                and result.loop_strategy == loop
            ]

            selected.sort(key=lambda result: result.num_threads)

            thread_counts = []
            speedups = []

            for result in selected:
                thread_counts.append(result.num_threads)
                speedups.append(self.results.get_speedup(result))

            ax.plot(
                thread_counts,
                speedups,
                marker="o",
                label=f"{scheduling} / {loop}",
            )

        ax.set_xlabel("Number of threads")
        ax.set_ylabel("Speedup")
        ax.set_title("Parallel speedup")
        ax.grid(True)
        ax.legend()

        self._save_figure(fig, save_path)

        if show:
            plt.show()

        return fig

    def plot_efficiency(self, save_path=None, show=True):
        """Plot parallel efficiency against thread count."""

        parallel_results = self._get_parallel_results()

        if not parallel_results:
            raise ValueError("No parallel benchmark results are available.")

        fig, ax = plt.subplots()

        strategies = sorted({
            (
                result.scheduling_strategy,
                result.loop_strategy,
            )
            for result in parallel_results
        })

        for scheduling, loop in strategies:
            selected = [
                result
                for result in parallel_results
                if result.scheduling_strategy == scheduling
                and result.loop_strategy == loop
            ]

            selected.sort(key=lambda result: result.num_threads)

            thread_counts = []
            efficiencies = []

            for result in selected:
                thread_counts.append(result.num_threads)
                efficiencies.append(self.results.get_efficiency(result))

            ax.plot(
                thread_counts,
                efficiencies,
                marker="o",
                label=f"{scheduling} / {loop}",
            )

        ax.set_xlabel("Number of threads")
        ax.set_ylabel("Parallel efficiency (%)")
        ax.set_title("Parallel efficiency")
        ax.grid(True)
        ax.legend()

        self._save_figure(fig, save_path)

        if show:
            plt.show()

        return fig

    def close_all(self):
        """Close all Matplotlib figures."""

        plt.close("all")
