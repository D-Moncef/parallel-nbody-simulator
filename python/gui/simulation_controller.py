
from PySide6.QtCore import QObject, Signal

from python.interface.backend import SimulationBackend
from python.gui.workers import SimulationWorker


class SimulationController(QObject):
    """
    Coordinates simulation lifecycle operations between the GUI
    and the simulation backend.

    Simulation execution happens in SimulationWorker, not in the GUI thread.
    """

    simulation_started = Signal()
    simulation_finished = Signal()
    simulation_failed = Signal(str)

    status_updated = Signal(object)
    stats_updated = Signal(object)

    def __init__(self, backend: SimulationBackend, parent=None):
        super().__init__(parent)

        self.backend = backend
        self.worker = None

    def start(self):
        """Start the simulation in a background thread."""

        if self.worker is not None and self.worker.isRunning():
            raise RuntimeError("A simulation is already running.")

        self.worker = SimulationWorker(self.backend)

        self.worker.status_updated.connect(self.status_updated.emit)
        self.worker.stats_updated.connect(self.stats_updated.emit)
        self.worker.finished_successfully.connect(
            self._on_simulation_finished
        )
        self.worker.failed.connect(self._on_simulation_failed)

        self.worker.start()
        self.simulation_started.emit()

    def pause(self):
        """Request that the running simulation pauses."""

        if self.worker is None or not self.worker.isRunning():
            raise RuntimeError("No simulation is currently running.")

        self.backend.pause()

    def resume(self):
        """Resume a paused simulation."""

        if self.worker is None or not self.worker.isRunning():
            raise RuntimeError("No simulation is currently running.")

        self.backend.resume()

    def stop(self):
        """Request that the simulation stops."""

        if self.worker is None or not self.worker.isRunning():
            raise RuntimeError("No simulation is currently running.")

        self.backend.stop()

    def reset(self):
        """Restore the simulation to its original initial conditions."""

        if self.worker is not None and self.worker.isRunning():
            raise RuntimeError(
                "Cannot reset while the simulation worker is running."
            )

        self.backend.reset()

        self.status_updated.emit(self.backend.get_status())
        self.stats_updated.emit(self.backend.get_stats())

    def get_status(self):
        return self.backend.get_status()

    def get_stats(self):
        return self.backend.get_stats()

    def _on_simulation_finished(self):
        self.status_updated.emit(self.backend.get_status())
        self.stats_updated.emit(self.backend.get_stats())
        self.simulation_finished.emit()

    def _on_simulation_failed(self, message):
        self.simulation_failed.emit(message)
