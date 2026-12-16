
from dataclasses import dataclass, field
from enum import IntEnum
from typing import List, Tuple


# =========================================================
# ENUMERATIONS
# =========================================================

class ExecutionMode(IntEnum):
    SEQUENTIAL = 0
    PARALLEL = 1


class SimulationStatus(IntEnum):
    READY = 0
    RUNNING = 1
    PAUSED = 2
    COMPLETED = 3
    STOPPED = 4
    ERROR = 5


class SchedulingStrategy(IntEnum):
    STATIC_CONTIGUOUS = 0
    STATIC_CYCLIC = 1
    DYNAMIC = 2
    GUIDED = 3


class LoopStrategy(IntEnum):
    OUTER = 0
    INNER = 1
    COLLAPSED_2 = 2


# =========================================================
# BODY
# =========================================================

@dataclass
class BodyData:
    mass: float
    position: Tuple[float, float, float]
    velocity: Tuple[float, float, float]

    def validate(self):
        if self.mass <= 0:
            raise ValueError("Body mass must be positive.")

        if len(self.position) != 3:
            raise ValueError("Position must have exactly 3 components.")

        if len(self.velocity) != 3:
            raise ValueError("Velocity must have exactly 3 components.")


# =========================================================
# SIMULATION CONFIGURATION
# =========================================================

@dataclass
class SimulationConfigData:
    num_bodies: int
    num_steps: int
    num_threads: int
    execution_mode: ExecutionMode

    dt: float

    record_history: bool
    snapshot_interval: int

    scheduling_strategy: SchedulingStrategy
    scheduling_chunk_size: int

    loop_strategy: LoopStrategy

    def validate(self):
        if self.num_bodies <= 0:
            raise ValueError("Number of bodies must be positive.")

        if self.num_steps <= 0:
            raise ValueError("Number of steps must be positive.")

        if self.num_threads <= 0:
            raise ValueError("Number of threads must be positive.")

        if self.dt <= 0:
            raise ValueError("Time step must be positive.")

        if self.snapshot_interval <= 0:
            raise ValueError("Snapshot interval must be positive.")

        if self.scheduling_chunk_size <= 0:
            raise ValueError("Scheduling chunk size must be positive.")


# =========================================================
# SIMULATION STATISTICS
# =========================================================

@dataclass
class SimulationStatsData:
    elapsed_time: float
    completed_steps: int
    total_steps: int


# =========================================================
# SNAPSHOT INFORMATION
# =========================================================

@dataclass
class SnapshotInfoData:
    step: int
    simulation_time: float


@dataclass
class SnapshotData:
    info: SnapshotInfoData
    bodies: List[BodyData] = field(default_factory=list)
