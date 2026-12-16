
from PySide6.QtCore import QObject, Signal

from python.visualization.animator import SimulationAnimator


class PlaybackController(QObject):
    """Controls playback of recorded simulation snapshots."""

    frame_changed = Signal(int)
    playback_finished = Signal()
    playback_error = Signal(str)

    def __init__(self, animator: SimulationAnimator, parent=None):
        super().__init__(parent)

        self.animator = animator
        self._playing = False
        self._paused = False

        self.animator.frame_updated.connect(self._on_frame_updated)
        self.animator.animation_finished.connect(
            self._on_playback_finished
        )
        self.animator.animation_error.connect(
            self._on_playback_error
        )

    @property
    def current_frame(self) -> int:
        return self.animator.current_snapshot_index

    @property
    def total_frames(self) -> int:
        return self.animator.snapshot_count

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def is_paused(self) -> bool:
        return self._paused

    def play(self):
        """Start playback from the beginning."""

        if self._playing:
            return

        self.animator.start(0)
        self._playing = self.animator.is_active
        self._paused = False

    def pause(self):
        """Pause playback."""

        if not self._playing:
            return

        self.animator.pause()
        self._playing = False
        self._paused = True

    def resume(self):
        """Resume playback from the paused position."""

        if self._playing:
            return

        if self._paused and self.animator.is_active:
            self.animator.resume()
            self._playing = True
            self._paused = False
        else:
            # Playback has not started or has already finished.
            self.play()

    def stop(self):
        """Stop playback and display the first frame."""

        self.animator.stop()
        self._playing = False
        self._paused = False

        if self.animator.snapshot_count > 0:
            self.seek(0)

    def seek(self, frame_index: int):
        """Display a specific frame without continuous playback."""

        if self.animator.snapshot_count <= 0:
            raise RuntimeError("No recorded snapshots are available.")

        if not 0 <= frame_index < self.animator.snapshot_count:
            raise ValueError("Frame index is out of range.")

        self.animator.stop()
        self._playing = False
        self._paused = False

        self.animator.start(frame_index)
        self.animator.pause()

        self._paused = False

    def next_frame(self):
        """Display the next recorded frame."""

        if self.animator.snapshot_count <= 0:
            return

        next_index = self.current_frame + 1

        if next_index < self.animator.snapshot_count:
            self.seek(next_index)

    def previous_frame(self):
        """Display the previous recorded frame."""

        if self.animator.snapshot_count <= 0:
            return

        previous_index = max(0, self.current_frame - 1)
        self.seek(previous_index)

    def set_speed(self, frames_per_second: float):
        """Change playback speed."""

        if frames_per_second <= 0:
            raise ValueError("Playback speed must be positive.")

        interval_ms = max(1, round(1000 / frames_per_second))
        self.animator.set_interval(interval_ms)

    def _on_frame_updated(self, frame_index: int):
        self.frame_changed.emit(frame_index)

    def _on_playback_finished(self):
        self._playing = False
        self._paused = False
        self.playback_finished.emit()

    def _on_playback_error(self, message: str):
        self._playing = False
        self._paused = False
        self.playback_error.emit(message)
