from __future__ import annotations

import time
import numpy as np

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFormLayout, QGroupBox,
    QSpinBox, QDoubleSpinBox, QComboBox, QCheckBox, QPushButton, QLabel,
    QFileDialog, QMessageBox, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QSplitter, QSlider, QStatusBar, QToolBar,
    QFrame, QGridLayout, QAbstractItemView
)

from python.models import SimulationConfig, Body, load_bodies_json, save_bodies_json
from python.interface.mock_backend import MockBackend
from python.visualization.view3d import Scene3D
from python.visualization.projections import ProjectionPanel
from python.gui.body_editor import BodyEditor
from python.performance.benchmark import load_benchmark_csv, export_benchmark_csv

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    MPL_AVAILABLE = True
except Exception:
    MPL_AVAILABLE = False


class MetricCard(QFrame):
    def __init__(self, caption: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        self.caption = QLabel(caption.upper())
        self.caption.setObjectName("metricCaption")
        self.value = QLabel(value)
        self.value.setObjectName("metricValue")
        layout.addWidget(self.caption)
        layout.addWidget(self.value)

    def set_value(self, value: str):
        self.value.setText(value)


class MainWindow(QMainWindow):
    """Desktop GUI. Preview mode is deliberately separate from the C physics engine."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("N-Body Studio | Parallel 3D Simulator")
        self.resize(1480, 920)
        self.setMinimumSize(1120, 720)

        self.backend = MockBackend()
        self.bodies: list[Body] = []
        self.history: list[np.ndarray] = []
        self.history_index = 0
        self.benchmark_rows: list[dict] = []
        self.preview_started_at: float | None = None
        self._step_accumulator = 0.0

        self._build_ui()
        self._build_toolbar()
        self._build_timers()
        self._apply_style()
        self._create_preview()

    # ---------- UI construction ----------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(12, 10, 12, 8)
        outer.setSpacing(10)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        title = QLabel("N-BODY STUDIO")
        title.setObjectName("appTitle")
        subtitle = QLabel("Parallel 3D gravitational simulation workspace")
        subtitle.setObjectName("appSubtitle")
        heading.addWidget(title)
        heading.addWidget(subtitle)
        header.addLayout(heading)
        header.addStretch()
        self.backend_badge = QLabel("PREVIEW ENGINE")
        self.backend_badge.setObjectName("modeBadge")
        header.addWidget(self.backend_badge, alignment=Qt.AlignVCenter)
        outer.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        outer.addWidget(splitter, 1)

        self.left_panel = self._build_control_panel()
        splitter.addWidget(self.left_panel)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._build_simulation_tab(), "Simulation")
        self.projections = ProjectionPanel()
        self.tabs.addTab(self.projections, "2D projections")
        self.tabs.addTab(self._build_bodies_tab(), "Initial conditions")
        self.tabs.addTab(self._build_performance_tab(), "Performance")
        splitter.addWidget(self.tabs)
        splitter.setSizes([380, 1080])
        splitter.setStretchFactor(1, 1)

        footer = QHBoxLayout()
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("footerStatus")
        footer.addWidget(self.status_label)
        footer.addStretch()
        footer.addWidget(QLabel("PREVIEW ONLY · gravitational C engine not connected"))
        outer.addLayout(footer)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready — configure a system or load a body JSON file.")

    def _build_control_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(350)
        panel.setMaximumWidth(430)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(10)

        cfg_box = QGroupBox("Simulation configuration")
        form = QFormLayout(cfg_box)
        form.setVerticalSpacing(9)

        self.body_count = QSpinBox()
        self.body_count.setRange(1, 100000)
        self.body_count.setValue(128)
        self.steps = QSpinBox()
        self.steps.setRange(1, 10000000)
        self.steps.setValue(1000)
        self.dt = QDoubleSpinBox()
        self.dt.setDecimals(6)
        self.dt.setRange(0.000001, 10)
        self.dt.setValue(0.01)
        self.mode = QComboBox()
        self.mode.addItems(["Sequential", "Parallel"])
        self.threads = QSpinBox()
        self.threads.setRange(1, 256)
        self.threads.setValue(4)
        self.record = QCheckBox("Record simulation history")
        self.interval = QSpinBox()
        self.interval.setRange(1, 100000)
        self.interval.setValue(10)

        form.addRow("Number of bodies", self.body_count)
        form.addRow("Simulation steps", self.steps)
        form.addRow("Timestep (dt)", self.dt)
        form.addRow("Execution mode", self.mode)
        form.addRow("Pthreads workers", self.threads)
        form.addRow(self.record)
        form.addRow("Snapshot interval", self.interval)
        self.mode.currentTextChanged.connect(self._update_mode_controls)
        self.record.toggled.connect(self.interval.setEnabled)
        layout.addWidget(cfg_box)

        init_box = QGroupBox("Initial conditions")
        init_layout = QVBoxLayout(init_box)
        self.generate_btn = QPushButton("Generate random system")
        self.apply_count_btn = QPushButton("Apply number of bodies")
        self.import_btn = QPushButton("Import JSON configuration")
        self.export_bodies_btn = QPushButton("Export body configuration")
        for button, slot in [
            (self.generate_btn, self._create_preview),
            (self.apply_count_btn, self._apply_body_count),
            (self.import_btn, self._import_json),
            (self.export_bodies_btn, self._export_json),
        ]:
            init_layout.addWidget(button)
            button.clicked.connect(slot)
        layout.addWidget(init_box)

        playback_box = QGroupBox("Run controls")
        playback = QGridLayout(playback_box)
        self.start_btn = QPushButton("Start")
        self.pause_btn = QPushButton("Pause")
        self.resume_btn = QPushButton("Resume")
        self.stop_btn = QPushButton("Stop")
        self.reset_btn = QPushButton("Reset")
        self.start_btn.setObjectName("primaryButton")
        for button, slot, row, col in [
            (self.start_btn, self._start, 0, 0),
            (self.pause_btn, self._pause, 0, 1),
            (self.resume_btn, self._resume, 1, 0),
            (self.stop_btn, self._stop, 1, 1),
            (self.reset_btn, self._reset, 2, 0),
        ]:
            playback.addWidget(button, row, col)
            button.clicked.connect(slot)
        layout.addWidget(playback_box)

        speed_box = QGroupBox("Preview playback")
        speed_layout = QVBoxLayout(speed_box)
        speed_row = QHBoxLayout()
        speed_row.addWidget(QLabel("Playback speed"))
        self.speed = QComboBox()
        self.speed.addItems(["0.5×", "1×", "2×", "4×", "8×"])
        self.speed.setCurrentText("2×")
        speed_row.addWidget(self.speed)
        speed_layout.addLayout(speed_row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        speed_layout.addWidget(self.progress)
        self.step_label = QLabel("Step 0 / 1000")
        speed_layout.addWidget(self.step_label)
        layout.addWidget(speed_box)

        layout.addStretch()
        self._update_mode_controls()
        return panel

    def _build_simulation_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)

        cards = QHBoxLayout()
        self.card_bodies = MetricCard("Bodies", "128")
        self.card_steps = MetricCard("Completed steps", "0")
        self.card_threads = MetricCard("Workers", "1")
        self.card_elapsed = MetricCard("Preview elapsed", "—")
        for card in (self.card_bodies, self.card_steps, self.card_threads, self.card_elapsed):
            cards.addWidget(card)
        layout.addLayout(cards)

        scene_toolbar = QHBoxLayout()
        scene_hint = QLabel("3D view: each sphere represents one body; drag to rotate, scroll to zoom.")
        scene_hint.setObjectName("appSubtitle")
        scene_toolbar.addWidget(scene_hint)
        scene_toolbar.addStretch()
        self.camera_btn = QPushButton("Reset camera")
        scene_toolbar.addWidget(self.camera_btn)
        layout.addLayout(scene_toolbar)

        self.scene = Scene3D()
        self.camera_btn.clicked.connect(self.scene.reset_camera)
        layout.addWidget(self.scene, 1)

        playback_row = QHBoxLayout()
        playback_row.addWidget(QLabel("Recorded snapshot"))
        self.history_slider = QSlider(Qt.Horizontal)
        self.history_slider.setRange(0, 0)
        self.history_slider.valueChanged.connect(self._show_history_frame)
        playback_row.addWidget(self.history_slider, 1)
        self.replay_btn = QPushButton("Replay history")
        self.replay_btn.clicked.connect(self._replay_history)
        playback_row.addWidget(self.replay_btn)
        layout.addLayout(playback_row)
        return page

    def _build_bodies_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        intro = QLabel(
            "Inspect and edit the initial state. Select a row to edit or remove a body. "
            "Position and velocity values are initial conditions supplied to the C engine at integration time."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        actions = QHBoxLayout()
        self.add_body_btn = QPushButton("Add body")
        self.edit_body_btn = QPushButton("Edit selected")
        self.remove_body_btn = QPushButton("Remove selected")
        for btn, slot in [
            (self.add_body_btn, self._add_body),
            (self.edit_body_btn, self._edit_body),
            (self.remove_body_btn, self._remove_body),
        ]:
            actions.addWidget(btn)
            btn.clicked.connect(slot)
        actions.addStretch()
        layout.addLayout(actions)

        self.body_table = QTableWidget(0, 7)
        self.body_table.setHorizontalHeaderLabels(["Mass", "X", "Y", "Z", "Vx", "Vy", "Vz"])
        self.body_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.body_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.body_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.body_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.body_table, 1)
        self.body_count_info = QLabel("0 bodies")
        layout.addWidget(self.body_count_info)
        return page

    def _build_performance_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        note = QLabel(
            "Performance analysis uses measurements imported from the C engine. "
            "Do not use preview animation timings as benchmark results."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        self.import_bench_btn = QPushButton("Import C benchmark CSV")
        self.export_bench_btn = QPushButton("Export analyzed CSV")
        self.import_bench_btn.clicked.connect(self._import_benchmarks)
        self.export_bench_btn.clicked.connect(self._export_benchmarks)
        buttons.addWidget(self.import_bench_btn)
        buttons.addWidget(self.export_bench_btn)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.benchmark_table = QTableWidget(0, 7)
        self.benchmark_table.setHorizontalHeaderLabels(
            ["Bodies", "Steps", "Mode", "Threads", "Time (s)", "Speedup", "Efficiency"]
        )
        self.benchmark_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.benchmark_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.benchmark_table, 1)

        if MPL_AVAILABLE:
            self.figure = Figure(figsize=(8, 3.6), tight_layout=True)
            self.canvas = FigureCanvasQTAgg(self.figure)
            layout.addWidget(self.canvas, 1)
        else:
            self.figure = self.canvas = None
            layout.addWidget(QLabel("Matplotlib is not installed; benchmark chart unavailable."))

        self.perf_summary = QLabel("No benchmark data loaded.")
        self.perf_summary.setObjectName("performanceSummary")
        layout.addWidget(self.perf_summary)
        return page

    def _build_toolbar(self):
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        new_action = QAction("New random system", self)
        new_action.triggered.connect(self._create_preview)
        import_action = QAction("Import JSON", self)
        import_action.setShortcut(QKeySequence.Open)
        import_action.triggered.connect(self._import_json)
        export_action = QAction("Export JSON", self)
        export_action.setShortcut(QKeySequence.Save)
        export_action.triggered.connect(self._export_json)
        toolbar.addAction(new_action)
        toolbar.addSeparator()
        toolbar.addAction(import_action)
        toolbar.addAction(export_action)

    def _build_timers(self):
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)
        self.replay_timer = QTimer(self)
        self.replay_timer.setInterval(100)
        self.replay_timer.timeout.connect(self._next_history_frame)

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #0E1724; color: #E7EDF5; font-size: 13px; }
            QToolBar { background: #111E2D; border: 0; spacing: 8px; padding: 5px; }
            QToolButton { color: #E7EDF5; padding: 7px 10px; }
            QGroupBox { border: 1px solid #2C4055; border-radius: 9px; margin-top: 10px; padding: 10px; font-weight: 600; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #78DCCB; }
            QPushButton { background: #1B3045; border: 1px solid #35516C; border-radius: 7px; padding: 8px 10px; }
            QPushButton:hover { background: #294760; }
            QPushButton:pressed { background: #132638; }
            QPushButton#primaryButton { background: #087F78; border-color: #19A99B; font-weight: 700; }
            QPushButton#primaryButton:hover { background: #0B978D; }
            QSpinBox, QDoubleSpinBox, QComboBox { background: #142337; border: 1px solid #2C4055; border-radius: 6px; padding: 6px; min-height: 20px; }
            QTabWidget::pane { border: 1px solid #2C4055; border-radius: 8px; }
            QTabBar::tab { background: #142337; padding: 10px 18px; margin-right: 4px; border-top-left-radius: 6px; border-top-right-radius: 6px; }
            QTabBar::tab:selected { background: #203B51; color: #78DCCB; }
            QHeaderView::section { background: #1B3045; padding: 8px; border: 0; color: #AFC3D8; }
            QTableWidget { background: #111E2D; alternate-background-color: #152438; gridline-color: #2C4055; border: 1px solid #2C4055; }
            QProgressBar { background: #142337; border: 1px solid #2C4055; border-radius: 5px; text-align: center; min-height: 13px; }
            QProgressBar::chunk { background: #27A99B; border-radius: 4px; }
            QSlider::groove:horizontal { height: 5px; background: #2C4055; border-radius: 2px; }
            QSlider::handle:horizontal { background: #55CFC0; width: 14px; margin: -5px 0; border-radius: 7px; }
            QLabel#appTitle { font-size: 21px; font-weight: 800; letter-spacing: 1px; color: #F4F8FC; }
            QLabel#appSubtitle { color: #8FA6BC; font-size: 12px; }
            QLabel#modeBadge { color: #F4C46A; background: #3B3020; border: 1px solid #72582E; border-radius: 10px; padding: 6px 12px; font-weight: 700; }
            QLabel#metricCard { color: #E7EDF5; }
            QFrame#metricCard { background: #142337; border: 1px solid #2C4055; border-radius: 8px; }
            QLabel#metricCaption { color: #8FA6BC; font-size: 10px; font-weight: 700; }
            QLabel#metricValue { color: #78DCCB; font-size: 19px; font-weight: 700; }
            QLabel#footerStatus { color: #78DCCB; font-weight: 600; }
            QLabel#performanceSummary { background: #142337; border: 1px solid #2C4055; border-radius: 7px; padding: 9px; }
            QStatusBar { background: #0B1320; color: #91A6BA; }
        """)

    # ---------- Configuration and initial conditions ----------

    def _config(self) -> SimulationConfig:
        cfg = SimulationConfig(
            num_bodies=self.body_count.value(),
            num_steps=self.steps.value(),
            dt=self.dt.value(),
            execution_mode=self.mode.currentText().lower(),
            num_threads=self.threads.value(),
            record_history=self.record.isChecked(),
            snapshot_interval=self.interval.value(),
        )
        cfg.validate()
        return cfg

    def _update_mode_controls(self):
        parallel = self.mode.currentText() == "Parallel"
        self.threads.setEnabled(parallel)

    def _create_preview(self):
        self.timer.stop()
        self.replay_timer.stop()
        cfg = self._config()
        rng = np.random.default_rng(42)
        self.bodies = [
            Body(
                mass=float(rng.uniform(0.5, 2.0)),
                position=tuple(float(v) for v in rng.uniform(-10, 10, 3)),
                velocity=tuple(float(v) for v in rng.uniform(-0.08, 0.08, 3)),
            )
            for _ in range(cfg.num_bodies)
        ]
        self._rebuild_backend()
        self.history = [self.backend.snapshot()]
        self.history_index = 0
        self._refresh_all()
        self.statusBar().showMessage("Generated reproducible random preview conditions.")

    def _apply_body_count(self, show_message: bool = True):
        """Resize the initial-condition list to match the body-count control."""
        desired = self.body_count.value()
        current = len(self.bodies)
        if desired == current:
            if show_message:
                self.statusBar().showMessage(f"Body count already applied: {desired:,}.")
            return

        if desired < current:
            self.bodies = self.bodies[:desired]
        else:
            # Keep existing edited/imported bodies and append reproducible new ones.
            rng = np.random.default_rng(42000 + current + desired)
            for _ in range(desired - current):
                self.bodies.append(Body(
                    mass=float(rng.uniform(0.5, 2.0)),
                    position=tuple(float(v) for v in rng.uniform(-10, 10, 3)),
                    velocity=tuple(float(v) for v in rng.uniform(-0.08, 0.08, 3)),
                ))

        self._after_body_change()
        if show_message:
            self.statusBar().showMessage(
                f"Applied {desired:,} bodies. Existing bodies were preserved where possible."
            )

    def _rebuild_backend(self):
        cfg = self._config()
        cfg.num_bodies = len(self.bodies)
        self.body_count.setValue(len(self.bodies))
        self.backend.create(cfg, self.bodies)

    def _import_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import initial conditions", "", "JSON files (*.json)")
        if not path:
            return
        try:
            loaded = load_bodies_json(path)
            self.bodies = loaded
            self._rebuild_backend()
            self.history = [self.backend.snapshot()]
            self.history_index = 0
            self._refresh_all()
            self.statusBar().showMessage(f"Imported {len(loaded)} bodies from {path}.")
        except Exception as exc:
            QMessageBox.critical(self, "Import failed", str(exc))

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export initial conditions", "bodies.json", "JSON files (*.json)")
        if not path:
            return
        try:
            save_bodies_json(path, self.bodies)
            self.statusBar().showMessage(f"Exported body configuration to {path}.")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def _selected_body_index(self):
        row = self.body_table.currentRow()
        return row if 0 <= row < len(self.bodies) else None

    def _add_body(self):
        dialog = BodyEditor(parent=self)
        if dialog.exec():
            self.bodies.append(dialog.body())
            self._after_body_change()

    def _edit_body(self):
        index = self._selected_body_index()
        if index is None:
            QMessageBox.information(self, "Select a body", "Select a body row first.")
            return
        dialog = BodyEditor(self.bodies[index], self)
        if dialog.exec():
            self.bodies[index] = dialog.body()
            self._after_body_change()

    def _remove_body(self):
        index = self._selected_body_index()
        if index is None:
            QMessageBox.information(self, "Select a body", "Select a body row first.")
            return
        if len(self.bodies) == 1:
            QMessageBox.warning(self, "Cannot remove body", "A simulation must contain at least one body.")
            return
        del self.bodies[index]
        self._after_body_change()

    def _after_body_change(self):
        self.timer.stop()
        self.replay_timer.stop()
        self._rebuild_backend()
        self.history = [self.backend.snapshot()]
        self.history_index = 0
        self._refresh_all()

    # ---------- Preview run controls ----------

    def _start(self):
        try:
            if self.body_count.value() != len(self.bodies):
                self._apply_body_count(show_message=False)
            self._rebuild_backend()
            self.history = [self.backend.snapshot()]
            self.history_index = 0
            self.backend.run()
            self._step_accumulator = 0.0
            self.preview_started_at = time.perf_counter()
            self.timer.start()
            self.statusBar().showMessage("Preview running. This is not the C physics engine.")
            self._refresh_all()
        except Exception as exc:
            QMessageBox.warning(self, "Cannot start", str(exc))

    def _pause(self):
        self.backend.pause()
        self.timer.stop()
        self._refresh_all()
        self.statusBar().showMessage("Preview paused.")

    def _resume(self):
        self.backend.resume()
        if self.backend.status == "RUNNING":
            self.timer.start()
        self._refresh_all()

    def _stop(self):
        self.backend.stop()
        self.timer.stop()
        self._refresh_all()
        self.statusBar().showMessage("Preview stopped.")

    def _reset(self):
        self.timer.stop()
        self.replay_timer.stop()
        self.backend.reset()
        self.preview_started_at = None
        self.history = [self.backend.snapshot()]
        self.history_index = 0
        self._refresh_all()
        self.statusBar().showMessage("Simulation preview reset.")

    def _tick(self):
        multiplier = float(self.speed.currentText().replace("×", ""))
        self._step_accumulator += multiplier
        steps_to_advance = int(self._step_accumulator)
        self._step_accumulator -= steps_to_advance
        for _ in range(steps_to_advance):
            if self.backend.status != "RUNNING":
                break
            self.backend.advance_preview()
            stats = self.backend.stats()
            if self.record.isChecked() and (
                stats["completed_steps"] % self.interval.value() == 0
                or stats["status"] == "COMPLETED"
            ):
                self.history.append(self.backend.snapshot())
        self._refresh_all()
        if self.backend.status != "RUNNING":
            self.timer.stop()

    # ---------- Snapshot playback ----------

    def _show_history_frame(self, index: int):
        if not self.history:
            return
        self.history_index = max(0, min(index, len(self.history) - 1))
        self.scene.set_positions(self.history[self.history_index])
        self.statusBar().showMessage(
            f"Showing recorded preview snapshot {self.history_index + 1} of {len(self.history)}."
        )

    def _replay_history(self):
        if len(self.history) < 2:
            QMessageBox.information(
                self, "No history available",
                "Enable history recording and run a preview to create multiple snapshots."
            )
            return
        self.timer.stop()
        speed = float(self.speed.currentText().replace("×", ""))
        self.replay_timer.setInterval(max(20, int(200 / speed)))
        self.history_slider.setRange(0, len(self.history) - 1)
        self.history_slider.setValue(0)
        self.replay_timer.start()

    def _next_history_frame(self):
        next_index = self.history_slider.value() + 1
        if next_index >= len(self.history):
            self.replay_timer.stop()
            return
        self.history_slider.setValue(next_index)

    # ---------- Benchmark results ----------

    def _import_benchmarks(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import C-engine benchmark results", "", "CSV files (*.csv)")
        if not path:
            return
        try:
            self.benchmark_rows = load_benchmark_csv(path)
            self._render_benchmarks()
            self.statusBar().showMessage(f"Loaded {len(self.benchmark_rows)} benchmark measurements.")
        except Exception as exc:
            QMessageBox.critical(self, "Invalid benchmark file", str(exc))

    def _export_benchmarks(self):
        if not self.benchmark_rows:
            QMessageBox.information(self, "No data", "Import benchmark results first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export analyzed results", "benchmark_analysis.csv", "CSV files (*.csv)")
        if not path:
            return
        try:
            export_benchmark_csv(path, self.benchmark_rows)
            self.statusBar().showMessage(f"Exported benchmark analysis to {path}.")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def _render_benchmarks(self):
        rows = self.benchmark_rows
        self.benchmark_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            values = [
                row["bodies"], row["steps"], row["mode"], row["threads"],
                f'{row["elapsed_seconds"]:.6f}',
                "" if row["speedup"] is None else f'{row["speedup"]:.3f}×',
                "" if row["efficiency"] is None else f'{row["efficiency"]:.1%}',
            ]
            for j, value in enumerate(values):
                self.benchmark_table.setItem(i, j, QTableWidgetItem(str(value)))

        if self.figure is not None:
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            body_sizes = sorted({r["bodies"] for r in rows})
            for body_size in body_sizes:
                subset = sorted(
                    [r for r in rows if r["bodies"] == body_size and r["mode"] == "parallel"],
                    key=lambda r: r["threads"],
                )
                if subset:
                    ax.plot(
                        [r["threads"] for r in subset],
                        [r["elapsed_seconds"] for r in subset],
                        marker="o", linewidth=2, label=f"{body_size:,} bodies",
                    )
            ax.set_xlabel("Pthreads worker count")
            ax.set_ylabel("Execution time (seconds)")
            ax.set_title("Parallel execution time vs worker count")
            ax.grid(True, alpha=0.25)
            if ax.lines:
                ax.legend()
            self.canvas.draw()

        speedups = [r["speedup"] for r in rows if r["speedup"] is not None]
        summary = f"{len(rows)} measurements loaded."
        if speedups:
            summary += f" Best observed speedup: {max(speedups):.2f}×."
        else:
            summary += " No matching sequential baselines found."
        self.perf_summary.setText(summary)

    # ---------- Refresh and lifecycle ----------

    def _refresh_all(self):
        stats = self.backend.stats()
        positions = self.backend.snapshot()
        self.scene.set_positions(positions)
        self.projections.set_positions(positions)

        total = max(stats["total_steps"], 1)
        completed = stats["completed_steps"]
        self.progress.setMaximum(total)
        self.progress.setValue(completed)
        self.step_label.setText(f"Step {completed:,} / {stats['total_steps']:,}")

        self.card_bodies.set_value(f"{len(self.bodies):,}")
        self.card_steps.set_value(f"{completed:,}")
        workers = self.threads.value() if self.mode.currentText() == "Parallel" else 1
        self.card_threads.set_value(str(workers))
        elapsed = "—"
        if self.preview_started_at is not None and completed > 0:
            elapsed = f"{time.perf_counter() - self.preview_started_at:.2f}s"
        self.card_elapsed.set_value(elapsed)

        self.body_table.setRowCount(len(self.bodies))
        for i, body in enumerate(self.bodies):
            values = [body.mass, *body.position, *body.velocity]
            for j, value in enumerate(values):
                item = QTableWidgetItem(f"{value:.6g}")
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.body_table.setItem(i, j, item)
        self.body_count_info.setText(f"{len(self.bodies):,} bodies loaded")

        self.history_slider.blockSignals(True)
        self.history_slider.setRange(0, max(0, len(self.history) - 1))
        self.history_slider.setValue(min(self.history_index, max(0, len(self.history) - 1)))
        self.history_slider.blockSignals(False)

        state = stats["status"]
        self.status_label.setText(f"{state}  ·  {completed:,}/{stats['total_steps']:,} steps")
        self.start_btn.setEnabled(state not in ("RUNNING", "PAUSED"))
        self.pause_btn.setEnabled(state == "RUNNING")
        self.resume_btn.setEnabled(state == "PAUSED")
        self.stop_btn.setEnabled(state in ("RUNNING", "PAUSED"))
        self.reset_btn.setEnabled(state != "READY" or completed > 0)
        self.replay_btn.setEnabled(len(self.history) > 1)
        self.backend_badge.setText("PREVIEW ENGINE")
        self.setWindowTitle(f"N-Body Studio | {state.title()}")

    def closeEvent(self, event):
        self.timer.stop()
        self.replay_timer.stop()
        self.backend.close()
        super().closeEvent(event)
