
from abc import ABC, abstractmethod

from .models import (
    BodyData,
    SimulationConfigData,
    SimulationStatus,
    SimulationStatsData,
    SnapshotData,
)


class SimulationBackend(ABC):
    """
    Abstract interface for simulation backends.

    Concrete implementations:
        - CBackend: communicates with the C engine through ctypes.
        - MockBackend: used for testing and GUI development.
    """

    # =====================================================
    # SIMULATION LIFECYCLE
    # =====================================================

    @abstractmethod
    def create(
        self,
        config: SimulationConfigData,
        bodies: list[BodyData],
    ) -> None:
        """Create a simulation from configuration and initial bodies."""
        raise NotImplementedError

    @abstractmethod
    def run(self) -> None:
        """Run the simulation."""
        raise NotImplementedError

    @abstractmethod
    def pause(self) -> None:
        """Pause the simulation."""
        raise NotImplementedError

    @abstractmethod
    def resume(self) -> None:
        """Resume a paused simulation."""
        raise NotImplementedError

    @abstractmethod
    def stop(self) -> None:
        """Stop the simulation."""
        raise NotImplementedError

    @abstractmethod
    def reset(self) -> None:
        """Restore the original initial conditions."""
        raise NotImplementedError

    @abstractmethod
    def destroy(self) -> None:
        """Release simulation resources."""
        raise NotImplementedError

    # =====================================================
    # SIMULATION INFORMATION
    # =====================================================

    @abstractmethod
    def get_status(self) -> SimulationStatus:
        """Return the current simulation status."""
        raise NotImplementedError

    @abstractmethod
    def get_stats(self) -> SimulationStatsData:
        """Return simulation execution statistics."""
        raise NotImplementedError

    # =====================================================
    # SNAPSHOTS
    # =====================================================

    @abstractmethod
    def get_snapshot(self) -> SnapshotData:
        """Return the current simulation state."""
        raise NotImplementedError

    @abstractmethod
    def get_snapshot_count(self) -> int:
        """Return the number of recorded snapshots."""
        raise NotImplementedError

    @abstractmethod
    def get_recorded_snapshot(self, index: int) -> SnapshotData:
        """Return a previously recorded snapshot by index."""
        raise NotImplementedError
