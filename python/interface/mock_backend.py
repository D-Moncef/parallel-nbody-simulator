
import threading
import time
from typing import Optional, Sequence

from .backend import SimulationBackend
from .models import (
    BodyData,
    SimulationConfigData,
    SimulationStatsData,
    SimulationStatus,
    SnapshotData,
    SnapshotInfoData,
)


class MockBackendError(RuntimeError):
    """Raised when the mock backend receives an invalid operation."""


class MockBackend(SimulationBackend):
    """
    Lightweight backend for testing the Python application.

    This backend does not perform N-body physics.
    It simulates the lifecycle and produces snapshots using
    the supplied initial body positions and velocities.
    """

    def __init__(self):
        self._config: Optional[SimulationConfigData] = None
        self._initial_bodies = []
        self._bodies = []

        self._status = SimulationStatus.READY
        self._completed_steps = 0
        self._elapsed_time = 0.0

        self._snapshots = []

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()

        self._worker: Optional[threading.Thread] = None
        self._created = False

    # --------------------------------------------------------
    # INTERNAL HELPERS
    # --------------------------------------------------------

    def _require_simulation(self):
        if not self._created:
            raise MockBackendError(
                "No simulation has been created."
            )

    @staticmethod
    def _copy_body(body: BodyData) -> BodyData:
        return BodyData(
            mass=body.mass,
            position=tuple(body.position),
            velocity=tuple(body.velocity),
        )

    def _copy_bodies(self):
        return [
            self._copy_body(body)
            for body in self._bodies
        ]

    def _record_snapshot(self):
        if not self._config.record_history:
            return

        info = SnapshotInfoData(
            step=self._completed_steps,
            simulation_time=self._completed_steps * self._config.dt,
        )

        self._snapshots.append(
            SnapshotData(
                info=info,
                bodies=self._copy_bodies(),
            )
        )

    # --------------------------------------------------------
    # SIMULATION CREATION
    # --------------------------------------------------------

    def create(
        self,
        config: SimulationConfigData,
        bodies: Sequence[BodyData],
    ) -> None:

        with self._lock:
            if self._created:
                raise MockBackendError(
                    "A simulation already exists. "
                    "Destroy it before creating another one."
                )

            config.validate()

            if len(bodies) != config.num_bodies:
                raise ValueError(
                    f"Configuration expects {config.num_bodies} bodies, "
                    f"but {len(bodies)} were provided."
                )

            for body in bodies:
                body.validate()

            self._config = config

            self._initial_bodies = [
                self._copy_body(body)
                for body in bodies
            ]

            self._bodies = [
                self._copy_body(body)
                for body in bodies
            ]

            self._completed_steps = 0
            self._elapsed_time = 0.0
            self._status = SimulationStatus.READY

            self._snapshots = []
            self._stop_event.clear()
            self._pause_event.clear()

            self._created = True

            # Record the initial configuration as snapshot zero.
            self._record_snapshot()

    # --------------------------------------------------------
    # SIMULATION EXECUTION
    # --------------------------------------------------------

    def run(self) -> None:
        self._require_simulation()

        with self._lock:
            if self._status not in (
                SimulationStatus.READY,
                SimulationStatus.PAUSED,
            ):
                raise MockBackendError(
                    f"Cannot run simulation in state {self._status.name}."
                )

            if self._worker is not None and self._worker.is_alive():
                raise MockBackendError(
                    "The simulation worker is already running."
                )

            self._status = SimulationStatus.RUNNING
            self._stop_event.clear()
            self._pause_event.clear()

        start_time = time.perf_counter()

        try:
            while self._completed_steps < self._config.num_steps:

                if self._stop_event.is_set():
                    with self._lock:
                        self._status = SimulationStatus.STOPPED
                    return

                if self._pause_event.is_set():
                    with self._lock:
                        self._status = SimulationStatus.PAUSED

                    while self._pause_event.is_set():
                        if self._stop_event.wait(0.01):
                            with self._lock:
                                self._status = SimulationStatus.STOPPED
                            return

                    with self._lock:
                        self._status = SimulationStatus.RUNNING

                self._advance_mock_step()

                with self._lock:
                    self._completed_steps += 1

                    if (
                        self._config.record_history
                        and self._completed_steps
                        % self._config.snapshot_interval == 0
                    ):
                        self._record_snapshot()

                # Prevent the mock from finishing instantly.
                time.sleep(0.001)

            with self._lock:
                self._status = SimulationStatus.COMPLETED

        finally:
            with self._lock:
                self._elapsed_time += time.perf_counter() - start_time

    def _advance_mock_step(self):
        """
        Simple constant-velocity movement.

        This is only for GUI testing. It is not an N-body
        physics implementation.
        """
        dt = self._config.dt

        with self._lock:
            updated_bodies = []

            for body in self._bodies:
                new_position = tuple(
                    body.position[axis] + body.velocity[axis] * dt
                    for axis in range(3)
                )

                updated_bodies.append(
                    BodyData(
                        mass=body.mass,
                        position=new_position,
                        velocity=body.velocity,
                    )
                )

            self._bodies = updated_bodies

    # --------------------------------------------------------
    # SIMULATION CONTROL
    # --------------------------------------------------------

    def pause(self) -> None:
        self._require_simulation()

        with self._lock:
            if self._status != SimulationStatus.RUNNING:
                raise MockBackendError(
                    "Only a running simulation can be paused."
                )

            self._pause_event.set()

    def resume(self) -> None:
        self._require_simulation()

        with self._lock:
            if self._status != SimulationStatus.PAUSED:
                raise MockBackendError(
                    "Only a paused simulation can be resumed."
                )

            self._pause_event.clear()

    def stop(self) -> None:
        self._require_simulation()

        with self._lock:
            if self._status not in (
                SimulationStatus.RUNNING,
                SimulationStatus.PAUSED,
            ):
                raise MockBackendError(
                    "Only a running or paused simulation can be stopped."
                )

            self._stop_event.set()
            self._pause_event.clear()

    def reset(self) -> None:
        self._require_simulation()

        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                raise MockBackendError(
                    "Cannot reset while the simulation worker is active."
                )

            self._bodies = [
                self._copy_body(body)
                for body in self._initial_bodies
            ]

            self._completed_steps = 0
            self._elapsed_time = 0.0
            self._status = SimulationStatus.READY

            self._snapshots = []
            self._stop_event.clear()
            self._pause_event.clear()

            self._record_snapshot()

    def destroy(self) -> None:
        if not self._created:
            return

        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                raise MockBackendError(
                    "Cannot destroy while the simulation worker is active."
                )

            self._config = None
            self._initial_bodies = []
            self._bodies = []
            self._snapshots = []

            self._completed_steps = 0
            self._elapsed_time = 0.0

            self._status = SimulationStatus.READY
            self._created = False

    # --------------------------------------------------------
    # SIMULATION INFORMATION
    # --------------------------------------------------------

    def get_status(self) -> SimulationStatus:
        self._require_simulation()

        with self._lock:
            return self._status

    def get_stats(self) -> SimulationStatsData:
        self._require_simulation()

        with self._lock:
            return SimulationStatsData(
                elapsed_time=self._elapsed_time,
                completed_steps=self._completed_steps,
                total_steps=self._config.num_steps,
            )

    # --------------------------------------------------------
    # SNAPSHOTS
    # --------------------------------------------------------

    def get_snapshot(self) -> SnapshotData:
        self._require_simulation()

        with self._lock:
            info = SnapshotInfoData(
                step=self._completed_steps,
                simulation_time=self._completed_steps * self._config.dt,
            )

            return SnapshotData(
                info=info,
                bodies=self._copy_bodies(),
            )

    def get_snapshot_count(self) -> int:
        self._require_simulation()

        with self._lock:
            return len(self._snapshots)

    def get_recorded_snapshot(self, index: int) -> SnapshotData:
        self._require_simulation()

        with self._lock:
            if index < 0 or index >= len(self._snapshots):
                raise IndexError(
                    f"Snapshot index {index} is out of range."
                )

            snapshot = self._snapshots[index]

            return SnapshotData(
                info=SnapshotInfoData(
                    step=snapshot.info.step,
                    simulation_time=snapshot.info.simulation_time,
                ),
                bodies=[
                    self._copy_body(body)
                    for body in snapshot.bodies
                ],
            )

    # --------------------------------------------------------
    # BACKGROUND EXECUTION
    # --------------------------------------------------------

    def start_background(self) -> None:
        """
        Convenience method for testing the mock backend.

        The GUI will eventually use its own worker abstraction,
        shared by both CBackend and MockBackend.
        """
        self._require_simulation()

        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                raise MockBackendError(
                    "A background simulation is already active."
                )

            self._worker = threading.Thread(
                target=self.run,
                name="MockNBodySimulation",
                daemon=True,
            )

            self._worker.start()

    def wait(self, timeout: Optional[float] = None) -> None:
        if self._worker is not None:
            self._worker.join(timeout)
