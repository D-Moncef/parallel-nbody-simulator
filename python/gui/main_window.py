
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QMessageBox,
    QFrame,
    QProgressBar,
)
from PySide6.QtCore import Signal

from pyvistaqt import QtInteractor

from python.gui.configuration_panel import ConfigurationPanel
from python.visualization.scene import Scene3D
from python.gui.benchmark_window import BenchmarkResultsWindow
from python.performance.results import PerformanceResults


class MainWindow(QMainWindow):
    create_simulation_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.controller = None
        self.playback_controller = None
        self.performance_results = PerformanceResults()
        self.benchmark_window = None

        self.setWindowTitle("N Body System Simulation")
        self.resize(1440, 920)
        self.setMinimumSize(1100, 720)
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #0b1020; color: #e6edf7; font-family: Segoe UI; font-size: 10pt; }
            QFrame#card { background: #111a2e; border: 1px solid #25334e; border-radius: 12px; }
            QLabel#eyebrow { color: #65d9c3; font-size: 9pt; font-weight: 700; letter-spacing: 1px; }
            QLabel#title { color: #f4f7ff; font-size: 19pt; font-weight: 700; }
            QLabel#muted { color: #94a3b8; }
            QPushButton { background: #1a2740; color: #e6edf7; border: 1px solid #324563; border-radius: 7px; padding: 8px 14px; font-weight: 600; }
            QPushButton:hover { background: #263957; border-color: #65d9c3; }
            QPushButton:pressed { background: #30496b; }
            QPushButton:disabled { color: #64748b; background: #101827; border-color: #202d42; }
            QSpinBox, QDoubleSpinBox, QComboBox { background: #0d1628; color: #e6edf7; border: 1px solid #30415f; border-radius: 5px; padding: 5px; min-height: 22px; }
            QCheckBox { spacing: 8px; }
            QProgressBar { background: #0a1220; border: 1px solid #273750; border-radius: 5px; height: 10px; text-align: center; }
            QProgressBar::chunk { background: #42cdb6; border-radius: 4px; }
        """)

        self._build_interface()
        self._connect_interface()

    def _build_interface(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(12)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("N Body System Simulation")
        title.setObjectName("title")
        titles.addWidget(title)
        header.addLayout(titles); header.addStretch()
        self.benchmark_button = QPushButton("Benchmark Results")
        self.benchmark_button.setMinimumHeight(42)
        header.addWidget(self.benchmark_button)
        self.create_button = QPushButton("New Simulation")
        self.create_button.setMinimumHeight(42)
        header.addWidget(self.create_button)
        main_layout.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(12)
        side = QVBoxLayout()
        side.setSpacing(10)
        self.configuration_panel = ConfigurationPanel()
        config_card = QFrame(); config_card.setObjectName("card")
        config_layout = QVBoxLayout(config_card)
        config_layout.setContentsMargins(14, 12, 14, 14)
        section = QLabel("SIMULATION SETUP"); section.setObjectName("eyebrow")
        config_layout.addWidget(section); config_layout.addWidget(self.configuration_panel)
        side.addWidget(config_card)

        stats_card = QFrame(); stats_card.setObjectName("card")
        stats_layout = QVBoxLayout(stats_card); stats_layout.setContentsMargins(14, 12, 14, 12)
        self.status_label = QLabel("READY  /  No simulation")
        self.status_label.setObjectName("eyebrow")
        self.stats_label = QLabel("Step 0 / 0     /     0.00 s")
        self.progress_bar = QProgressBar(); self.progress_bar.setRange(0, 1000); self.progress_bar.setValue(0); self.progress_bar.setTextVisible(False)
        self.frame_label = QLabel("FRAME  0 / 0"); self.frame_label.setObjectName("muted")
        stats_layout.addWidget(self.status_label); stats_layout.addWidget(self.stats_label); stats_layout.addWidget(self.progress_bar); stats_layout.addWidget(self.frame_label)
        side.addWidget(stats_card); side.addStretch()

        view_card = QFrame(); view_card.setObjectName("card")
        view_layout = QVBoxLayout(view_card); view_layout.setContentsMargins(6, 6, 6, 6)
        self.plotter = QtInteractor(view_card)
        view_layout.addWidget(self.plotter)
        self.scene = Scene3D(self.plotter)
        content.addLayout(side, 0); content.addWidget(view_card, 1)
        main_layout.addLayout(content, 1)

        controls = QHBoxLayout(); controls.setSpacing(8)
        for label, attr in [("Start simulation", "start_button"), ("Pause", "pause_button"), ("Resume", "resume_button"), ("Stop", "stop_button"), ("Reset", "reset_button")]:
            button = QPushButton(label); setattr(self, attr, button); controls.addWidget(button)
        controls.addSpacing(12)
        for label, attr in [("Previous frame", "previous_frame_button"), ("Play", "play_button"), ("Pause playback", "pause_playback_button"), ("Next frame", "next_frame_button"), ("Stop playback", "stop_playback_button")]:
            button = QPushButton(label); setattr(self, attr, button); controls.addWidget(button)
        main_layout.addLayout(controls)
        self._set_simulation_controls_enabled(False)
        self._set_playback_controls_enabled(False)

    def _connect_interface(self):
        self.create_button.clicked.connect(
            self._request_simulation_creation
        )
        self.benchmark_button.clicked.connect(self._show_benchmark_results)

        self.start_button.clicked.connect(self._start_simulation)
        self.pause_button.clicked.connect(self._pause_simulation)
        self.resume_button.clicked.connect(self._resume_simulation)
        self.stop_button.clicked.connect(self._stop_simulation)
        self.reset_button.clicked.connect(self._reset_simulation)

        self.previous_frame_button.clicked.connect(
            self._previous_frame
        )
        self.play_button.clicked.connect(self._play)
        self.pause_playback_button.clicked.connect(
            self._pause_playback
        )
        self.next_frame_button.clicked.connect(self._next_frame)
        self.stop_playback_button.clicked.connect(
            self._stop_playback
        )

    def _set_simulation_controls_enabled(self, enabled):
        self.start_button.setEnabled(enabled)
        self.pause_button.setEnabled(enabled)
        self.resume_button.setEnabled(enabled)
        self.stop_button.setEnabled(enabled)
        self.reset_button.setEnabled(enabled)

    def _set_playback_controls_enabled(self, enabled):
        self.previous_frame_button.setEnabled(enabled)
        self.play_button.setEnabled(enabled)
        self.pause_playback_button.setEnabled(enabled)
        self.next_frame_button.setEnabled(enabled)
        self.stop_playback_button.setEnabled(enabled)

    def _show_benchmark_results(self):
        if self.benchmark_window is None:
            self.benchmark_window = BenchmarkResultsWindow(
                self.performance_results, self
            )
        self.benchmark_window.refresh()
        self.benchmark_window.show()
        self.benchmark_window.raise_()
        self.benchmark_window.activateWindow()

    def _request_simulation_creation(self):
        try:
            config = self.configuration_panel.get_config()
            config.validate()
            self.create_simulation_requested.emit(config)

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Invalid configuration",
                str(exc),
            )

    def set_controller(self, controller):
        """Attach a newly created simulation controller."""

        self.controller = controller

        self.controller.simulation_finished.connect(
            self._on_simulation_finished
        )
        self.controller.simulation_failed.connect(
            self._on_simulation_failed
        )
        self.controller.status_updated.connect(
            self._on_status_updated
        )
        self.controller.stats_updated.connect(
            self._on_stats_updated
        )

        self._set_simulation_controls_enabled(True)
        self._set_playback_controls_enabled(False)

        self.playback_controller = None

        self.frame_label.setText("Frame: 0 / 0")
        self.status_label.setText("READY  /  Simulation created")
        self.stats_label.setText("Step 0 / 0     /     0.00 s")
        self.progress_bar.setValue(0)

    def set_playback_controller(self, playback_controller):
        """Attach playback for the current simulation."""

        self.playback_controller = playback_controller

        self.playback_controller.frame_changed.connect(
            self._on_frame_changed
        )
        self.playback_controller.playback_finished.connect(
            self._on_playback_finished
        )
        self.playback_controller.playback_error.connect(
            self._on_playback_error
        )

        self._set_playback_controls_enabled(True)

        self.frame_label.setText(
            f"Frame: 0 / {self.playback_controller.total_frames}"
        )

    # ---------------------------------------------------------
    # Simulation controls
    # ---------------------------------------------------------

    def _start_simulation(self):
        if self.controller is None:
            return

        try:
            self.controller.start()
        except Exception as exc:
            QMessageBox.warning(self, "Simulation error", str(exc))

    def _pause_simulation(self):
        if self.controller is None:
            return

        try:
            self.controller.pause()
        except Exception as exc:
            QMessageBox.warning(self, "Simulation error", str(exc))

    def _resume_simulation(self):
        if self.controller is None:
            return

        try:
            self.controller.resume()
        except Exception as exc:
            QMessageBox.warning(self, "Simulation error", str(exc))

    def _stop_simulation(self):
        if self.controller is None:
            return

        try:
            self.controller.stop()
        except Exception as exc:
            QMessageBox.warning(self, "Simulation error", str(exc))

    def _reset_simulation(self):
        if self.controller is None:
            return

        try:
            self.controller.reset()

            self.scene.clear_bodies()
            self._set_playback_controls_enabled(False)

            self.frame_label.setText("Frame: 0 / 0")
            self.status_label.setText("Status: Ready")

        except Exception as exc:
            QMessageBox.warning(self, "Simulation error", str(exc))

    # ---------------------------------------------------------
    # Playback controls
    # ---------------------------------------------------------

    def _play(self):
        if self.playback_controller is None:
            return

        try:
            self.playback_controller.play()
        except Exception as exc:
            QMessageBox.warning(self, "Playback error", str(exc))

    def _pause_playback(self):
        if self.playback_controller is not None:
            self.playback_controller.pause()

    def _stop_playback(self):
        if self.playback_controller is not None:
            try:
                self.playback_controller.stop()
            except Exception as exc:
                QMessageBox.warning(self, "Playback error", str(exc))

    def _next_frame(self):
        if self.playback_controller is not None:
            try:
                self.playback_controller.next_frame()
            except Exception as exc:
                QMessageBox.warning(self, "Playback error", str(exc))

    def _previous_frame(self):
        if self.playback_controller is not None:
            try:
                self.playback_controller.previous_frame()
            except Exception as exc:
                QMessageBox.warning(self, "Playback error", str(exc))

    # ---------------------------------------------------------
    # Signal handlers
    # ---------------------------------------------------------

    def _on_simulation_finished(self):
        self.status_label.setText("Status: Completed")

    def _on_simulation_failed(self, message):
        QMessageBox.critical(self, "Simulation failed", message)

    def _on_status_updated(self, status):
        self.status_label.setText(f"{status.name.replace(chr(95), ' ')}  /  Simulation")

    def _on_stats_updated(self, stats):
        self.stats_label.setText(
            f"Step {stats.completed_steps:,} / {stats.total_steps:,}     /     {stats.elapsed_time:.2f} s"
        )
        if stats.total_steps > 0:
            self.progress_bar.setValue(round(1000 * stats.completed_steps / stats.total_steps))

    def _on_frame_changed(self, frame_index):
        if self.playback_controller is None:
            return

        total = self.playback_controller.total_frames

        self.frame_label.setText(
            f"FRAME  {frame_index + 1:,} / {total:,}"
        )

    def _on_playback_finished(self):
        self.status_label.setText("Status: Playback finished")

    def _on_playback_error(self, message):
        QMessageBox.critical(self, "Playback error", message)

    def closeEvent(self, event):
        self.scene.close()
        super().closeEvent(event)
