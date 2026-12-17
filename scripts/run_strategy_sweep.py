"""Run a bounded N-body Pthreads strategy sweep and write CSV results."""

import argparse
import csv
import itertools
import sys
import time
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from python.initialization.generator import generate_random_system
from python.interface.c_backend import CBackend
from python.interface.models import (
    ExecutionMode, LoopStrategy, SchedulingStrategy, SimulationConfigData,
)


def enum_name(value):
    return value.name.lower()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "experiments" / "results" / "strategy-sweep.csv")
    parser.add_argument("--bodies", type=int, nargs="+", default=[128, 256])
    parser.add_argument("--threads", type=int, nargs="+", default=[2, 4, 8])
    parser.add_argument("--chunks", type=int, nargs="+", default=[1, 16])
    parser.add_argument("--steps", type=int, default=200)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--library", type=Path, default=ROOT / "build" / "libnbody.dll")
    args = parser.parse_args()
    # Keep the Windows DLL search handle alive so libwinpthread can be found.
    dll_directory = os.add_dll_directory(str(args.library.resolve().parent)) if os.name == "nt" else None

    schedules = list(SchedulingStrategy)
    loops = list(LoopStrategy)
    rows = []
    total = len(args.bodies) * args.repeats * (1 + len(args.threads) * len(schedules) * len(loops) * len(args.chunks))
    done = 0

    for n in args.bodies:
        bodies = generate_random_system(n, seed=20261217 + n)
        # Same initial state and workload for sequential baseline and every parallel configuration.
        cases = [(ExecutionMode.SEQUENTIAL, 1, SchedulingStrategy.STATIC_CONTIGUOUS,
                  LoopStrategy.OUTER, 1)]
        cases += [(ExecutionMode.PARALLEL, threads, schedule, loop, chunk)
                  for threads, schedule, loop, chunk in itertools.product(
                      args.threads, schedules, loops, args.chunks)]

        for repeat in range(1, args.repeats + 1):
            for mode, threads, schedule, loop, chunk in cases:
                config = SimulationConfigData(
                    num_bodies=n, num_steps=args.steps, num_threads=threads,
                    execution_mode=mode, dt=0.01, record_history=False,
                    snapshot_interval=args.steps, scheduling_strategy=schedule,
                    scheduling_chunk_size=chunk, loop_strategy=loop,
                )
                backend = CBackend(str(args.library))
                try:
                    backend.create(config, bodies)
                    start = time.perf_counter()
                    backend.run()
                    wall = time.perf_counter() - start
                    stats = backend.get_stats()
                    rows.append({
                        "bodies": n, "steps": args.steps, "dt": config.dt,
                        "mode": mode.name.lower(), "threads": threads,
                        "scheduling": enum_name(schedule), "loop": enum_name(loop),
                        "chunk_size": chunk, "repeat": repeat,
                        "elapsed_seconds": f"{stats.elapsed_time:.9f}",
                        "wall_seconds": f"{wall:.9f}", "status": "ok",
                    })
                except Exception as exc:
                    rows.append({
                        "bodies": n, "steps": args.steps, "dt": config.dt,
                        "mode": mode.name.lower(), "threads": threads,
                        "scheduling": enum_name(schedule), "loop": enum_name(loop),
                        "chunk_size": chunk, "repeat": repeat,
                        "elapsed_seconds": "", "wall_seconds": "",
                        "status": f"error: {exc}",
                    })
                finally:
                    backend.destroy()
                done += 1
                print(f"[{done}/{total}] N={n} {mode.name.lower()} P={threads} {enum_name(schedule)} {enum_name(loop)} chunk={chunk}", flush=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["bodies", "steps", "dt", "mode", "threads", "scheduling", "loop",
              "chunk_size", "repeat", "elapsed_seconds", "wall_seconds", "status"]
    with args.output.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"CSV saved: {args.output}")
    if dll_directory is not None:
        dll_directory.close()


if __name__ == "__main__":
    main()
