import csv
from dataclasses import asdict
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class BenchmarkResultsWindow(QWidget):
    """Interactive view of completed sequential and parallel runs."""

    FILTERS = [
        ("Bodies", "num_bodies"),
        ("Steps", "num_steps"),
        ("Time step", "dt"),
        ("Scheduling", "scheduling_strategy"),
        ("Loop strategy", "loop_strategy"),
        ("Chunk size", "scheduling_chunk_size"),
    ]

    def __init__(self, results, parent=None):
        super().__init__(parent, Qt.Window)
        self.results = results
        self.setWindowTitle("Benchmark Results")
        self.resize(1180, 820)
        self.setMinimumSize(900, 650)
        self.setStyleSheet("""
            QWidget { background: #0b1020; color: #e6edf7; font-family: Segoe UI; }
            QComboBox, QPushButton { background: #1a2740; color: #e6edf7; border: 1px solid #324563; border-radius: 6px; padding: 7px 10px; }
            QComboBox { min-width: 110px; }
            QPushButton:hover { background: #263957; border-color: #65d9c3; }
            QTableWidget { background: #10192b; alternate-background-color: #141f34; gridline-color: #293953; border: 1px solid #293953; }
            QHeaderView::section { background: #17243b; color: #9ce9dc; border: 0; padding: 6px; }
            QTabWidget::pane { border: 1px solid #293953; }
            QTabBar::tab { background: #111a2e; padding: 8px 18px; }
            QTabBar::tab:selected { background: #1a2740; color: #65d9c3; }
        """)

        layout = QVBoxLayout(self)
        heading = QLabel("Benchmark Results")
        heading.setStyleSheet("font-size: 19pt; font-weight: 700; color: #f4f7ff; padding: 4px;")
        layout.addWidget(heading)

        filter_row = QHBoxLayout()
        self.filters = {}
        for label, key in self.FILTERS:
            filter_row.addWidget(QLabel(label))
            combo = QComboBox()
            combo.currentIndexChanged.connect(self.refresh)
            self.filters[key] = combo
            filter_row.addWidget(combo)
        filter_row.addStretch()
        self.export_button = QPushButton("Export filtered CSV")
        self.export_button.clicked.connect(self.export_csv)
        filter_row.addWidget(self.export_button)
        layout.addLayout(filter_row)

        self.summary = QLabel("No benchmark runs recorded yet. Complete simulations to populate this view.")
        self.summary.setStyleSheet("color: #94a3b8; padding: 4px;")
        layout.addWidget(self.summary)

        self.tabs = QTabWidget()
        self.canvases = {}
        for name in ("Runtime", "Speedup", "Efficiency"):
            figure = Figure(figsize=(8, 4), tight_layout=True, facecolor="#0b1020")
            canvas = FigureCanvasQTAgg(figure)
            self.canvases[name] = (figure, canvas)
            self.tabs.addTab(canvas, name)
        layout.addWidget(self.tabs, 2)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels([
            "Bodies", "Steps", "Mode", "Threads", "Time (s)",
            "Speedup", "Efficiency", "Scheduling", "Loop", "Chunk",
        ])
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)
        self.refresh()

    def _populate_filters(self):
        all_results = self.results.results
        for key, combo in self.filters.items():
            current = combo.currentData()
            values = sorted({getattr(result, key) for result in all_results}, key=str)
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("All", None)
            for value in values:
                combo.addItem(str(value).replace("_", " ").title() if isinstance(value, str) else str(value), value)
            index = combo.findData(current)
            combo.setCurrentIndex(max(0, index))
            combo.blockSignals(False)

    def _filtered(self):
        selected = {key: combo.currentData() for key, combo in self.filters.items()}
        return [result for result in self.results.results
                if all(value is None or getattr(result, key) == value
                       for key, value in selected.items())]

    def _metrics(self, result):
        if result.execution_mode.lower() != "parallel":
            return None, None
        try:
            speedup = self.results.get_speedup(result)
            return speedup, self.results.get_efficiency(result)
        except ValueError:
            return None, None

    def refresh(self, *_):
        self._populate_filters()
        rows = self._filtered()
        self.summary.setText(
            f"{len(rows)} runs shown / {len(self.results.results)} total. "
            "Speedup uses a sequential run with matching bodies, steps, and dt."
            if rows else
            "No matching runs. Complete simulations with the selected settings, or clear filters."
        )
        self._update_table(rows)
        self._update_charts(rows)

    def _update_table(self, rows):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for row_index, result in enumerate(rows):
            speedup, efficiency = self._metrics(result)
            values = [
                result.num_bodies, result.num_steps, result.execution_mode.title(),
                result.num_threads, f"{result.elapsed_time:.6f}",
                f"{speedup:.3f}" if speedup is not None else "?",
                f"{efficiency:.1f}%" if efficiency is not None else "?",
                result.scheduling_strategy.replace("_", " ").title(),
                result.loop_strategy.replace("_", " ").title(),
                result.scheduling_chunk_size,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column in (0, 1, 3, 4, 5, 6, 9):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row_index, column, item)
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()

    @staticmethod
    def _style_axis(axis, title, xlabel, ylabel):
        axis.set_facecolor("#10192b")
        axis.set_title(title, color="#e6edf7", pad=12)
        axis.set_xlabel(xlabel, color="#aab8cb")
        axis.set_ylabel(ylabel, color="#aab8cb")
        axis.tick_params(colors="#aab8cb")
        axis.grid(True, color="#293953", alpha=0.7)
        for spine in axis.spines.values():
            spine.set_color("#293953")

    def _update_charts(self, rows):
        parallel = [r for r in rows if r.execution_mode.lower() == "parallel"]
        groups = {}
        for result in parallel:
            key = (
                result.num_bodies, result.num_steps, result.dt,
                result.scheduling_strategy, result.loop_strategy,
                result.scheduling_chunk_size,
            )
            groups.setdefault(key, []).append(result)

        for name, (figure, canvas) in self.canvases.items():
            figure.clear()
            axis = figure.add_subplot(111)
            if name == "Runtime":
                self._style_axis(axis, "Execution time by thread count", "Threads", "Seconds")
                for key, group in sorted(groups.items()):
                    group.sort(key=lambda r: r.num_threads)
                    label = f"N={key[0]}, S={key[1]} / {key[3]} / {key[4]} / chunk {key[5]}"
                    axis.plot([r.num_threads for r in group], [r.elapsed_time for r in group], marker="o", label=label)
                baselines = [r for r in self.results.results if r.execution_mode.lower() == "sequential"]
                workloads = sorted({(r.num_bodies, r.num_steps, r.dt) for r in rows})
                for workload in workloads:
                    baseline = next((r for r in baselines if (r.num_bodies, r.num_steps, r.dt) == workload), None)
                    if baseline is not None:
                        axis.scatter([1], [baseline.elapsed_time], marker="D", color="#f4c66a", label=f"Sequential N={workload[0]}, S={workload[1]}")
            elif name == "Speedup":
                self._style_axis(axis, "Parallel speedup", "Threads", "Speedup (sequential / parallel)")
                for key, group in sorted(groups.items()):
                    points = [(r.num_threads, self._metrics(r)[0]) for r in group]
                    points = sorted((thread, speedup) for thread, speedup in points if speedup is not None)
                    if points:
                        axis.plot([p[0] for p in points], [p[1] for p in points], marker="o", label=f"N={key[0]}, S={key[1]} / {key[3]} / {key[4]} / chunk {key[5]}")
                if parallel:
                    axis.plot([1, max(r.num_threads for r in parallel)], [1, max(r.num_threads for r in parallel)], color="#94a3b8", linestyle=":", label="Ideal scaling")
            else:
                self._style_axis(axis, "Parallel efficiency", "Threads", "Efficiency (%)")
                for key, group in sorted(groups.items()):
                    points = [(r.num_threads, self._metrics(r)[1]) for r in group]
                    points = sorted((thread, efficiency) for thread, efficiency in points if efficiency is not None)
                    if points:
                        axis.plot([p[0] for p in points], [p[1] for p in points], marker="o", label=f"N={key[0]}, S={key[1]} / {key[3]} / {key[4]} / chunk {key[5]}")
                axis.axhline(100, color="#94a3b8", linestyle=":", label="100% efficiency")
            if axis.lines:
                legend = axis.legend(fontsize=8, facecolor="#17243b", edgecolor="#293953")
                for label in legend.get_texts():
                    label.set_color("#dbe6f5")
            figure.tight_layout()
            canvas.draw_idle()

    def export_csv(self):
        rows = self._filtered()
        if not rows:
            QMessageBox.information(self, "No results", "There are no benchmark rows to export for these filters.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export benchmark results", "benchmark-results.csv", "CSV files (*.csv)")
        if not path:
            return
        fields = list(asdict(rows[0]).keys()) + ["speedup", "efficiency_percent"]
        try:
            with Path(path).open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                for result in rows:
                    row = asdict(result)
                    speedup, efficiency = self._metrics(result)
                    row["speedup"] = "" if speedup is None else speedup
                    row["efficiency_percent"] = "" if efficiency is None else efficiency
                    writer.writerow(row)
        except OSError as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

