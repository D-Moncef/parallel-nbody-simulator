# Parallel 3D N-Body Simulator — Python Application

This is the Person 2 application scaffold. It includes a PySide6 GUI, a mock backend,
JSON initial-condition import, a PyVista visualization adapter, and performance metric
helpers.

## Important boundary

`MockBackend` is **UI preview data only**. It uses deterministic linear motion to test
the controls and visualization. It does not implement gravity, the N-body algorithm,
or the lab's sequential/Pthreads engines. Those remain in the C engine.

The `ctypes_backend.py` intentionally does not guess function signatures. Complete it
only after Person 1 supplies the finalized public header and API contract.

## Setup

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\\Scripts\\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m python.main
```

If PyVista/PyVistaQt is unavailable, the GUI still opens with a placeholder in the 3D tab.

## Structure

- `python/models.py`: configuration and body models, JSON validation.
- `python/interface/`: backend contract, mock backend, future ctypes adapter.
- `python/gui/`: main PySide6 window and controls.
- `python/visualization/`: PyVista 3D scene.
- `python/performance/`: speedup/efficiency calculations and CSV export.

## Next integration step

Ask the C developer for the finalized header and confirm:
- exported function signatures and calling convention;
- struct field order and integer widths;
- buffer lengths and snapshot copy semantics;
- pause/stop/reset thread-safety;
- whether `nbody_run` blocks and how background execution is expected;
- benchmark timing boundaries and error reporting.


## GUI features

- Configure body count, timestep, step count, execution mode and worker count.
- Generate a reproducible random preview system.
- Add, edit and remove individual bodies.
- Import/export body initial conditions as JSON.
- Start, pause, resume, stop and reset the preview.
- Record preview snapshots and replay them with the history slider.
- View XY, XZ and YZ projections of the current positions.
- Import measured C-engine benchmark CSV data, calculate speedup/efficiency,
  visualize parallel time versus worker count, and export analyzed CSV.

The preview is not a gravitational solver. Its simple deterministic motion is
only for exercising GUI workflows. The benchmark tab expects measured C-engine
results and deliberately does not time the preview.


## GUI fixes in this build

- The body-count control is applied to the actual initial-condition list.
  Increasing the count preserves existing bodies and appends generated bodies;
  decreasing it truncates the list. Starting also applies a changed count.
- Run controls are enabled/disabled according to READY, RUNNING, PAUSED,
  STOPPED and COMPLETED states. Pause stops the preview timer; Resume restarts it.
- History replay uses the selected playback speed.
- The 3D panel explains its controls, uses larger sphere-rendered points, and
  provides a Reset camera button.

**Scientific limitation:** this build still uses the lightweight UI preview backend.
It does not calculate Newtonian gravity. The 3D scene shows body positions from
that preview backend; real gravitational motion requires integration with the
C sequential/Pthreads engine through the agreed ctypes API.
