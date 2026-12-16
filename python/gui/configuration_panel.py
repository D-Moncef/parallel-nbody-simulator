
from PySide6.QtWidgets import (
    QWidget,
    QFormLayout,
    QSpinBox,
    QDoubleSpinBox,
    QComboBox,
    QCheckBox,
)

from python.interface.models import (
    ExecutionMode,
    SimulationConfigData,
    SchedulingStrategy,
    LoopStrategy,
)


class ConfigurationPanel(QWidget):
    """Widget for configuring an N-body simulation."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.layout = QFormLayout(self)

        # Number of bodies
        self.num_bodies = QSpinBox()
        self.num_bodies.setRange(2, 1_000_000)
        self.num_bodies.setValue(100)

        # Number of simulation steps
        self.num_steps = QSpinBox()
        self.num_steps.setRange(1, 2_147_483_647)
        self.num_steps.setValue(1000)

        # Number of worker threads
        self.num_threads = QSpinBox()
        self.num_threads.setRange(1, 256)
        self.num_threads.setValue(4)

        # Time step
        self.dt = QDoubleSpinBox()
        self.dt.setDecimals(8)
        self.dt.setRange(0.00000001, 1_000_000)
        self.dt.setValue(0.01)

        # Execution mode
        self.execution_mode = QComboBox()
        self.execution_mode.addItem(
            "Sequential", ExecutionMode.SEQUENTIAL
        )
        self.execution_mode.addItem(
            "Parallel", ExecutionMode.PARALLEL
        )

        # History recording
        self.record_history = QCheckBox()
        self.record_history.setChecked(True)

        # Snapshot interval
        self.snapshot_interval = QSpinBox()
        self.snapshot_interval.setRange(1, 2_147_483_647)
        self.snapshot_interval.setValue(10)

        # Scheduling strategy
        self.scheduling_strategy = QComboBox()
        self.scheduling_strategy.addItem(
            "Static contiguous", SchedulingStrategy.STATIC_CONTIGUOUS
        )
        self.scheduling_strategy.addItem(
            "Static cyclic", SchedulingStrategy.STATIC_CYCLIC
        )
        self.scheduling_strategy.addItem(
            "Dynamic", SchedulingStrategy.DYNAMIC
        )
        self.scheduling_strategy.addItem(
            "Guided", SchedulingStrategy.GUIDED
        )

        # Scheduling chunk size
        self.scheduling_chunk_size = QSpinBox()
        self.scheduling_chunk_size.setRange(1, 1_000_000)
        self.scheduling_chunk_size.setValue(1)

        # Loop parallelization strategy
        self.loop_strategy = QComboBox()
        self.loop_strategy.addItem("Outer loop", LoopStrategy.OUTER)
        self.loop_strategy.addItem("Inner loop", LoopStrategy.INNER)
        self.loop_strategy.addItem(
            "Collapsed 2D", LoopStrategy.COLLAPSED_2
        )

        # Add widgets to the form
        self.layout.addRow("Number of bodies:", self.num_bodies)
        self.layout.addRow("Number of steps:", self.num_steps)
        self.layout.addRow("Number of threads:", self.num_threads)
        self.layout.addRow("Time step (dt):", self.dt)
        self.layout.addRow("Execution mode:", self.execution_mode)
        self.layout.addRow("Record history:", self.record_history)
        self.layout.addRow("Snapshot interval:", self.snapshot_interval)
        self.layout.addRow("Scheduling strategy:", self.scheduling_strategy)
        self.layout.addRow("Scheduling chunk size:", self.scheduling_chunk_size)
        self.layout.addRow("Loop strategy:", self.loop_strategy)

    def get_config(self) -> SimulationConfigData:
        """Return the current widget values as a configuration object."""

        return SimulationConfigData(
            num_bodies=self.num_bodies.value(),
            num_steps=self.num_steps.value(),
            num_threads=self.num_threads.value(),
            execution_mode=self.execution_mode.currentData(),
            dt=self.dt.value(),
            record_history=self.record_history.isChecked(),
            snapshot_interval=self.snapshot_interval.value(),
            scheduling_strategy=self.scheduling_strategy.currentData(),
            scheduling_chunk_size=self.scheduling_chunk_size.value(),
            loop_strategy=self.loop_strategy.currentData(),
        )

    def set_config(self, config: SimulationConfigData):
        """Load an existing configuration into the widget."""

        self.num_bodies.setValue(config.num_bodies)
        self.num_steps.setValue(config.num_steps)
        self.num_threads.setValue(config.num_threads)
        self.dt.setValue(config.dt)

        self.execution_mode.setCurrentIndex(
            self.execution_mode.findData(config.execution_mode)
        )

        self.record_history.setChecked(config.record_history)
        self.snapshot_interval.setValue(config.snapshot_interval)

        self.scheduling_strategy.setCurrentIndex(
            self.scheduling_strategy.findData(config.scheduling_strategy)
        )

        self.scheduling_chunk_size.setValue(config.scheduling_chunk_size)

        self.loop_strategy.setCurrentIndex(
            self.loop_strategy.findData(config.loop_strategy)
        )
