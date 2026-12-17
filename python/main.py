
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from python.gui.main_window import MainWindow
from python.gui.simulation_controller import SimulationController

from python.interface.c_backend import CBackend
from python.performance.results import BenchmarkResult
from python.initialization.converter import prepare_random_system

from python.visualization.animator import SimulationAnimator
from python.visualization.playback import PlaybackController


def main():
    app = QApplication(sys.argv)
    window = MainWindow()

    backend = None
    controller = None
    animator = None
    playback_controller = None

    def dispose_current_simulation():
        """Safely dispose of the currently loaded simulation."""
        nonlocal backend, controller, animator, playback_controller

        if animator is not None:
            animator.stop()
            animator.deleteLater()
            animator = None

        playback_controller = None

        if controller is not None:
            worker = controller.worker

            if worker is not None and worker.isRunning():
                try:
                    backend.stop()
                except Exception:
                    pass

                worker.wait()

            controller.deleteLater()
            controller = None

        if backend is not None:
            try:
                backend.destroy()
            except Exception:
                pass

            backend = None

        window.scene.clear_bodies()

    def create_simulation(config):
        nonlocal backend, controller

        new_backend = None

        try:
            config.validate()

            # Dispose of the previous simulation, if one exists.
            dispose_current_simulation()

            # Generate initial body conditions.
            bodies = prepare_random_system(
                num_bodies=config.num_bodies,
                seed=42,
            )

            # Create and initialize the C backend.
            new_backend = CBackend()
            new_backend.create(config, bodies)

            # Display initial positions.
            window.scene.set_bodies(bodies)

            # Create the GUI controller.
            new_controller = SimulationController(
                new_backend,
                parent=window,
            )

            window.set_controller(new_controller)

            backend = new_backend
            controller = new_controller

            # Create playback after the simulation finishes.
            def setup_playback():
                nonlocal animator, playback_controller

                try:
                    snapshot_count = backend.get_snapshot_count()

                    if snapshot_count <= 0:
                        QMessageBox.information(
                            window,
                            "Playback unavailable",
                            "No recorded snapshots are available. "
                            "Enable history recording before running "
                            "the simulation.",
                        )
                        return

                    animator = SimulationAnimator(
                        backend=backend,
                        scene=window.scene,
                        interval_ms=33,
                        parent=window,
                    )

                    playback_controller = PlaybackController(
                        animator,
                        parent=window,
                    )

                    window.set_playback_controller(
                        playback_controller
                    )

                except Exception as exc:
                    QMessageBox.critical(
                        window,
                        "Playback initialization failed",
                        str(exc),
                    )

            def record_benchmark_result():
                stats = new_backend.get_stats()
                if stats.completed_steps < stats.total_steps or stats.elapsed_time <= 0:
                    return
                result = BenchmarkResult(
                    num_bodies=config.num_bodies,
                    num_steps=config.num_steps,
                    dt=config.dt,
                    execution_mode=config.execution_mode.name.lower(),
                    num_threads=(config.num_threads if config.execution_mode.name.lower() == "parallel" else 1),
                    elapsed_time=stats.elapsed_time,
                    scheduling_strategy=config.scheduling_strategy.name.lower(),
                    scheduling_chunk_size=config.scheduling_chunk_size,
                    loop_strategy=config.loop_strategy.name.lower(),
                )
                window.performance_results.add_result(result)
                if window.benchmark_window is not None:
                    window.benchmark_window.refresh()

            new_controller.simulation_finished.connect(record_benchmark_result)
            new_controller.simulation_finished.connect(setup_playback)

        except Exception as exc:
            if new_backend is not None:
                try:
                    new_backend.destroy()
                except Exception:
                    pass

            backend = None
            controller = None

            window.scene.clear_bodies()

            QMessageBox.critical(
                window,
                "Simulation creation failed",
                str(exc),
            )

    def cleanup():
        dispose_current_simulation()

    window.create_simulation_requested.connect(create_simulation)
    app.aboutToQuit.connect(cleanup)

    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
