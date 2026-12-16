
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QMessageBox,
)
from PySide6.QtCore import Signal

from pyvistaqt import QtInteractor

from python.gui.configuration_panel import ConfigurationPanel
from python.visualization.scene import Scene3D


class MainWindow(QMainWindow):
    create_simulation_requested = Signal(object)

    def __init__(self):
        super().__init__()

        self.controller = None
        self.playback_controller = None

        self.setWindowTitle("Parallel N-Body Simulator")
        self.resize(1400, 850)

        self._build_interface()
        self._connect_interface()

    def _build_interface(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        # Simulation configuration.
        self.configuration_panel = ConfigurationPanel()
        main_layout.addWidget(self.configuration_panel)

        self.create_button = QPushButton("New Simulation")
        main_layout.addWidget(self.create_button)

        # Embedded 3D visualization.
        self.plotter = QtInteractor(central_widget)
        main_layout.addWidget(self.plotter, stretch=1)

        self.scene = Scene3D(self.plotter)

        # Simulation controls.
        simulation_layout = QHBoxLayout()

        self.start_button = QPushButton("Start Simulation")
        self.pause_button = QPushButton("Pause Simulation")
        self.resume_button = QPushButton("Resume Simulation")
        self.stop_button = QPushButton("Stop Simulation")
        self.reset_button = QPushButton("Reset Simulation")

        for button in [
            self.start_button,
            self.pause_button,
            self.resume_button,
            self.stop_button,
            self.reset_button,
        ]:
            simulation_layout.addWidget(button)

        main_layout.addLayout(simulation_layout)

        # Playback controls.
        playback_layout = QHBoxLayout()

        self.previous_frame_button = QPushButton("Previous Frame")
        self.play_button = QPushButton("Play")
        self.pause_playback_button = QPushButton("Pause Playback")
        self.next_frame_button = QPushButton("Next Frame")
        self.stop_playback_button = QPushButton("Stop Playback")

        for button in [
            self.previous_frame_button,
            self.play_button,
            self.pause_playback_button,
            self.next_frame_button,
            self.stop_playback_button,
        ]:
            playback_layout.addWidget(button)

        self.frame_label = QLabel("Frame: 0 / 0")
        playback_layout.addWidget(self.frame_label)

        main_layout.addLayout(playback_layout)

        # Status and statistics.
        self.status_label = QLabel("Status: No simulation")
        self.stats_label = QLabel("Steps: 0 / 0 | Elapsed: 0.00 s")

        main_layout.addWidget(self.status_label)
        main_layout.addWidget(self.stats_label)

        self._set_simulation_controls_enabled(False)
        self._set_playback_controls_enabled(False)

    def _connect_interface(self):
        self.create_button.clicked.connect(
            self._request_simulation_creation
        )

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
        self.status_label.setText("Status: Ready")
        self.stats_label.setText("Steps: 0 / 0 | Elapsed: 0.00 s")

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
        self.status_label.setText(f"Status: {status.name}")

    def _on_stats_updated(self, stats):
        self.stats_label.setText(
            f"Steps: {stats.completed_steps} / {stats.total_steps} "
            f"| Elapsed: {stats.elapsed_time:.2f} s"
        )

    def _on_frame_changed(self, frame_index):
        if self.playback_controller is None:
            return

        total = self.playback_controller.total_frames

        self.frame_label.setText(
            f"Frame: {frame_index + 1} / {total}"
        )

    def _on_playback_finished(self):
        self.status_label.setText("Status: Playback finished")

    def _on_playback_error(self, message):
        QMessageBox.critical(self, "Playback error", message)

    def closeEvent(self, event):
        self.scene.close()
        super().closeEvent(event)
