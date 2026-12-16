
from PySide6.QtCore import QObject, QTimer, Signal

from python.interface.backend import SimulationBackend
from python.visualization.scene import Scene3D


class SimulationAnimator(QObject):
    """
    Displays recorded simulation snapshots in the 3D scene.

    Physics calculations remain entirely in the C backend.
    """

    frame_updated = Signal(int)
    animation_finished = Signal()
    animation_error = Signal(str)

    def __init__(
        self,
        backend: SimulationBackend,
        scene: Scene3D,
        interval_ms: int = 33,
        parent=None,
    ):
        super().__init__(parent)

        if interval_ms <= 0:
            raise ValueError("Animation interval must be positive.")

        self.backend = backend
        self.scene = scene
        self.interval_ms = interval_ms

        self.timer = QTimer(self)
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self._update_frame)

        self.current_snapshot_index = -1
        self.snapshot_count = 0

        self._active = False
        self._paused = False

    @property
    def is_active(self):
        return self._active

    @property
    def is_paused(self):
        return self._paused

    def start(self, start_index: int = 0):
        """Start playback from a recorded snapshot."""

        if self._active:
            raise RuntimeError("The animator is already active.")

        count = self.backend.get_snapshot_count()

        if count <= 0:
            raise RuntimeError("No recorded snapshots are available.")

        if not 0 <= start_index < count:
            raise ValueError("Starting snapshot index is out of range.")

        self.snapshot_count = count
        self.current_snapshot_index = start_index - 1

        self._active = True
        self._paused = False

        self._update_frame()

        if self._active:
            self.timer.start()

    def pause(self):
        """Pause playback."""

        if not self._active:
            return

        self.timer.stop()
        self._paused = True

    def resume(self):
        """Resume paused playback."""

        if not self._active or not self._paused:
            return

        self._paused = False
        self.timer.start()

    def stop(self):
        """Stop playback."""

        self.timer.stop()
        self._active = False
        self._paused = False

    def set_interval(self, interval_ms: int):
        """Change the interval between displayed snapshots."""

        if interval_ms <= 0:
            raise ValueError("Animation interval must be positive.")

        self.interval_ms = interval_ms
        self.timer.setInterval(interval_ms)

    def _update_frame(self):
        if not self._active:
            return

        next_index = self.current_snapshot_index + 1

        if next_index >= self.snapshot_count:
            self.stop()
            self.animation_finished.emit()
            return

        try:
            snapshot = self.backend.get_recorded_snapshot(next_index)

            self.scene.update_bodies(snapshot.bodies)

            self.current_snapshot_index = next_index
            self.frame_updated.emit(next_index)

            if next_index == self.snapshot_count - 1:
                self.stop()
                self.animation_finished.emit()

        except Exception as exc:
            self.stop()
            self.animation_error.emit(str(exc))
