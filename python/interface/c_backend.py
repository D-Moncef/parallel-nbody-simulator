
import ctypes
import os
import platform
from pathlib import Path
from typing import Optional, Sequence

from .backend import SimulationBackend
from .models import (
    BodyData,
    ExecutionMode,
    LoopStrategy,
    SchedulingStrategy,
    SimulationConfigData,
    SimulationStatsData,
    SimulationStatus,
    SnapshotData,
    SnapshotInfoData,
)


# ============================================================
# C STRUCTURES
# These definitions must match engine/include/nbody.h exactly.
# ============================================================

class _CBody(ctypes.Structure):
    _fields_ = [
        ("mass", ctypes.c_double),
        ("position", ctypes.c_double * 3),
        ("velocity", ctypes.c_double * 3),
    ]


class _CSimulationConfig(ctypes.Structure):
    _fields_ = [
        ("num_bodies", ctypes.c_int32),
        ("num_steps", ctypes.c_int32),
        ("num_threads", ctypes.c_int32),
        ("execution_mode", ctypes.c_int32),
        ("dt", ctypes.c_double),
        ("record_history", ctypes.c_int32),
        ("snapshot_interval", ctypes.c_int32),
        ("scheduling_strategy", ctypes.c_int32),
        ("scheduling_chunk_size", ctypes.c_int32),
        ("loop_strategy", ctypes.c_int32),
    ]


class _CSimulationStats(ctypes.Structure):
    _fields_ = [
        ("elapsed_time", ctypes.c_double),
        ("completed_steps", ctypes.c_int32),
        ("total_steps", ctypes.c_int32),
    ]


class _CSnapshotInfo(ctypes.Structure):
    _fields_ = [
        ("step", ctypes.c_int32),
        ("simulation_time", ctypes.c_double),
    ]


# ============================================================
# ERROR HANDLING
# ============================================================

class CBackendError(RuntimeError):
    """Base exception for C backend errors."""


class CBackendLibraryError(CBackendError):
    """Raised when the shared library cannot be loaded."""


class CBackendCallError(CBackendError):
    """Raised when a C API function returns an error."""

    ERROR_MESSAGES = {
        1: "Invalid argument.",
        2: "Invalid simulation configuration.",
        3: "Memory allocation failed.",
        4: "Invalid simulation state.",
        5: "Buffer is too small.",
        6: "Requested index is out of range.",
        7: "Thread operation failed.",
        8: "Internal engine error.",
    }

    def __init__(self, function_name: str, error_code: int):
        message = self.ERROR_MESSAGES.get(
            error_code,
            "Unknown C backend error.",
        )

        super().__init__(
            f"{function_name} failed with error code "
            f"{error_code}: {message}"
        )

        self.function_name = function_name
        self.error_code = error_code


# ============================================================
# C BACKEND
# ============================================================

class CBackend(SimulationBackend):
    """
    Python interface to the compiled N-body C shared library.

    The C engine performs all simulation calculations.
    Python only manages the API, configuration, and returned data.
    """

    SUCCESS = 0

    def __init__(self, library_path: Optional[str] = None):
        self._library_path = self._find_library(library_path)
        self._library = self._load_library(self._library_path)

        self._simulation = ctypes.c_void_p()
        self._num_bodies = 0
        self._config = None

        self._configure_functions()

    # --------------------------------------------------------
    # LIBRARY DISCOVERY
    # --------------------------------------------------------

    @staticmethod
    def _find_library(
        library_path: Optional[str] = None,
    ) -> Path:

        if library_path is not None:
            path = Path(library_path).expanduser().resolve()

            if not path.is_file():
                raise CBackendLibraryError(
                    f"Shared library not found: {path}"
                )

            return path

        environment_path = os.environ.get("NBODY_LIBRARY_PATH")

        if environment_path:
            path = Path(environment_path).expanduser().resolve()

            if not path.is_file():
                raise CBackendLibraryError(
                    "NBODY_LIBRARY_PATH points to a missing file: "
                    f"{path}"
                )

            return path

        system = platform.system()

        if system == "Windows":
            filenames = ["nbody.dll", "libnbody.dll"]

        elif system == "Darwin":
            filenames = ["libnbody.dylib"]

        else:
            filenames = ["libnbody.so"]

        project_root = Path(__file__).resolve().parents[2]
        build_directory = project_root / "build"

        candidates = []

        for filename in filenames:
            candidates.extend([
                build_directory / filename,
                build_directory / "Release" / filename,
                build_directory / "Debug" / filename,
                build_directory / "lib" / filename,
            ])

        for candidate in candidates:
            if candidate.is_file():
                return candidate.resolve()

        searched_paths = "\n".join(
            str(path) for path in candidates
        )

        raise CBackendLibraryError(
            "Could not find the N-body shared library.\n"
            "Build the C project first, or provide its path "
            "when creating CBackend.\n\n"
            f"Searched locations:\n{searched_paths}\n\n"
            "You can also set the NBODY_LIBRARY_PATH "
            "environment variable."
        )

    @staticmethod
    def _load_library(path: Path):
        try:
            # CDLL uses the C calling convention.
            return ctypes.CDLL(str(path))

        except OSError as exc:
            raise CBackendLibraryError(
                f"Could not load shared library: {path}\n{exc}"
            ) from exc

    # --------------------------------------------------------
    # FUNCTION SIGNATURES
    # --------------------------------------------------------

    def _configure_functions(self):

        library = self._library

        # nbody_create
        library.nbody_create.argtypes = [
            ctypes.POINTER(_CSimulationConfig),
            ctypes.POINTER(_CBody),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        library.nbody_create.restype = ctypes.c_int32

        # nbody_destroy
        library.nbody_destroy.argtypes = [
            ctypes.c_void_p,
        ]
        library.nbody_destroy.restype = ctypes.c_int32

        # Lifecycle controls
        for function_name in (
            "nbody_run",
            "nbody_pause",
            "nbody_resume",
            "nbody_stop",
            "nbody_reset",
        ):
            function = getattr(library, function_name)
            function.argtypes = [ctypes.c_void_p]
            function.restype = ctypes.c_int32

        # nbody_get_status
        library.nbody_get_status.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int32),
        ]
        library.nbody_get_status.restype = ctypes.c_int32

        # nbody_get_stats
        library.nbody_get_stats.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_CSimulationStats),
        ]
        library.nbody_get_stats.restype = ctypes.c_int32

        # nbody_copy_snapshot
        library.nbody_copy_snapshot.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_CBody),
            ctypes.c_int32,
            ctypes.POINTER(_CSnapshotInfo),
        ]
        library.nbody_copy_snapshot.restype = ctypes.c_int32

        # nbody_get_snapshot_count
        library.nbody_get_snapshot_count.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int32),
        ]
        library.nbody_get_snapshot_count.restype = ctypes.c_int32

        # nbody_copy_recorded_snapshot
        library.nbody_copy_recorded_snapshot.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int32,
            ctypes.POINTER(_CBody),
            ctypes.c_int32,
            ctypes.POINTER(_CSnapshotInfo),
        ]
        library.nbody_copy_recorded_snapshot.restype = ctypes.c_int32

    # --------------------------------------------------------
    # INTERNAL HELPERS
    # --------------------------------------------------------

    def _check_result(
        self,
        result: int,
        function_name: str,
    ):
        if result != self.SUCCESS:
            raise CBackendCallError(function_name, result)

    def _require_simulation(self):
        if not self._simulation.value:
            raise CBackendError(
                "No simulation has been created."
            )

    @staticmethod
    def _body_to_c(body: BodyData) -> _CBody:
        body.validate()

        return _CBody(
            mass=body.mass,
            position=(ctypes.c_double * 3)(*body.position),
            velocity=(ctypes.c_double * 3)(*body.velocity),
        )

    @staticmethod
    def _body_from_c(body: _CBody) -> BodyData:
        return BodyData(
            mass=body.mass,
            position=tuple(body.position),
            velocity=tuple(body.velocity),
        )

    @staticmethod
    def _config_to_c(
        config: SimulationConfigData,
    ) -> _CSimulationConfig:

        config.validate()

        return _CSimulationConfig(
            num_bodies=config.num_bodies,
            num_steps=config.num_steps,
            num_threads=config.num_threads,
            execution_mode=int(config.execution_mode),
            dt=config.dt,
            record_history=int(config.record_history),
            snapshot_interval=config.snapshot_interval,
            scheduling_strategy=int(config.scheduling_strategy),
            scheduling_chunk_size=config.scheduling_chunk_size,
            loop_strategy=int(config.loop_strategy),
        )

    def _copy_bodies(self) -> ctypes.Array:
        return (_CBody * self._num_bodies)()

    def _make_snapshot(
        self,
        c_bodies,
        c_info: _CSnapshotInfo,
    ) -> SnapshotData:

        bodies = [
            self._body_from_c(c_bodies[i])
            for i in range(self._num_bodies)
        ]

        info = SnapshotInfoData(
            step=c_info.step,
            simulation_time=c_info.simulation_time,
        )

        return SnapshotData(
            info=info,
            bodies=bodies,
        )

    # --------------------------------------------------------
    # SIMULATION CREATION
    # --------------------------------------------------------

    def create(
        self,
        config: SimulationConfigData,
        bodies: Sequence[BodyData],
    ) -> None:

        if self._simulation.value:
            raise CBackendError(
                "A simulation already exists. "
                "Destroy it before creating another one."
            )

        if len(bodies) != config.num_bodies:
            raise ValueError(
                f"Configuration expects {config.num_bodies} bodies, "
                f"but {len(bodies)} were provided."
            )

        c_config = self._config_to_c(config)

        c_bodies = (
            _CBody * len(bodies)
        )(
            *[
                self._body_to_c(body)
                for body in bodies
            ]
        )

        new_simulation = ctypes.c_void_p()

        result = self._library.nbody_create(
            ctypes.byref(c_config),
            c_bodies,
            ctypes.byref(new_simulation),
        )

        self._check_result(result, "nbody_create")

        if not new_simulation.value:
            raise CBackendError(
                "nbody_create succeeded but returned a null simulation."
            )

        self._simulation = new_simulation
        self._num_bodies = config.num_bodies
        self._config = config

    # --------------------------------------------------------
    # SIMULATION LIFECYCLE
    # --------------------------------------------------------

    def run(self) -> None:
        self._require_simulation()

        result = self._library.nbody_run(
            self._simulation
        )

        self._check_result(result, "nbody_run")

    def pause(self) -> None:
        self._require_simulation()

        result = self._library.nbody_pause(
            self._simulation
        )

        self._check_result(result, "nbody_pause")

    def resume(self) -> None:
        self._require_simulation()

        result = self._library.nbody_resume(
            self._simulation
        )

        self._check_result(result, "nbody_resume")

    def stop(self) -> None:
        self._require_simulation()

        result = self._library.nbody_stop(
            self._simulation
        )

        self._check_result(result, "nbody_stop")

    def reset(self) -> None:
        self._require_simulation()

        result = self._library.nbody_reset(
            self._simulation
        )

        self._check_result(result, "nbody_reset")

    def destroy(self) -> None:

        if not self._simulation.value:
            return

        result = self._library.nbody_destroy(
            self._simulation
        )

        self._check_result(result, "nbody_destroy")

        self._simulation = ctypes.c_void_p()
        self._num_bodies = 0
        self._config = None

    # --------------------------------------------------------
    # SIMULATION INFORMATION
    # --------------------------------------------------------

    def get_status(self) -> SimulationStatus:
        self._require_simulation()

        status = ctypes.c_int32()

        result = self._library.nbody_get_status(
            self._simulation,
            ctypes.byref(status),
        )

        self._check_result(result, "nbody_get_status")

        try:
            return SimulationStatus(status.value)

        except ValueError as exc:
            raise CBackendError(
                f"C engine returned unknown status: {status.value}"
            ) from exc

    def get_stats(self) -> SimulationStatsData:
        self._require_simulation()

        stats = _CSimulationStats()

        result = self._library.nbody_get_stats(
            self._simulation,
            ctypes.byref(stats),
        )

        self._check_result(result, "nbody_get_stats")

        return SimulationStatsData(
            elapsed_time=stats.elapsed_time,
            completed_steps=stats.completed_steps,
            total_steps=stats.total_steps,
        )

    # --------------------------------------------------------
    # LIVE SNAPSHOT
    # --------------------------------------------------------

    def get_snapshot(self) -> SnapshotData:
        self._require_simulation()

        c_bodies = self._copy_bodies()
        c_info = _CSnapshotInfo()

        result = self._library.nbody_copy_snapshot(
            self._simulation,
            c_bodies,
            self._num_bodies,
            ctypes.byref(c_info),
        )

        self._check_result(result, "nbody_copy_snapshot")

        return self._make_snapshot(c_bodies, c_info)

    # --------------------------------------------------------
    # RECORDED SNAPSHOTS
    # --------------------------------------------------------

    def get_snapshot_count(self) -> int:
        self._require_simulation()

        count = ctypes.c_int32()

        result = self._library.nbody_get_snapshot_count(
            self._simulation,
            ctypes.byref(count),
        )

        self._check_result(result, "nbody_get_snapshot_count")

        return count.value

    def get_recorded_snapshot(
        self,
        index: int,
    ) -> SnapshotData:

        self._require_simulation()

        if index < 0:
            raise IndexError(
                "Snapshot index cannot be negative."
            )

        c_bodies = self._copy_bodies()
        c_info = _CSnapshotInfo()

        result = self._library.nbody_copy_recorded_snapshot(
            self._simulation,
            index,
            c_bodies,
            self._num_bodies,
            ctypes.byref(c_info),
        )

        self._check_result(
            result,
            "nbody_copy_recorded_snapshot",
        )

        return self._make_snapshot(c_bodies, c_info)

    # --------------------------------------------------------
    # CONTEXT MANAGER SUPPORT
    # --------------------------------------------------------

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.destroy()
        return False
