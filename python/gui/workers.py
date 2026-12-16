
from PySide6.QtCore import QThread, Signal

from python.interface.backend import SimulationBackend
from python.interface.models import SimulationStatsData, SimulationStatus


class SimulationWorker(QThread):
    """
    Runs the simulation in a background thread.

    The GUI must never call backend.run() directly because it is blocking.
    This worker executes it and emits signals when progress or completion
    information becomes available.
    """

    finished_successfully = Signal()
    failed = Signal(str)
    status_updated = Signal(object)
    stats_updated = Signal(object)

    def __init__(self, backend: SimulationBackend):
        super().__init__()

        self.backend = backend

    def run(self):
        try:
            self.backend.run()

            status = self.backend.get_status()
            stats = self.backend.get_stats()

            self.status_updated.emit(status)
            self.stats_updated.emit(stats)
            self.finished_successfully.emit()

        except Exception as exc:
            self.failed.emit(str(exc))

    def request_pause(self):
        self.backend.pause()

    def request_resume(self):
        self.backend.resume()

    def request_stop(self):
        self.backend.stop()
