"""Deterministic UI preview backend. Not a physical N-body implementation."""
from __future__ import annotations
import numpy as np
from python.models import Body, SimulationConfig

class MockBackend:
    def __init__(self):
        self.config = None
        self.positions = np.empty((0, 3), dtype=np.float64)
        self.initial = self.positions.copy()
        self.velocities = self.positions.copy()
        self.completed_steps = 0
        self.status = "READY"

    def create(self, config: SimulationConfig, bodies: list[Body]) -> None:
        config.validate()
        if bodies and len(bodies) != config.num_bodies:
            config.num_bodies = len(bodies)
        self.config = config
        if bodies:
            self.positions = np.array([b.position for b in bodies], dtype=np.float64)
            self.velocities = np.array([b.velocity for b in bodies], dtype=np.float64)
        else:
            rng = np.random.default_rng(42)
            self.positions = rng.uniform(-10, 10, (config.num_bodies, 3))
            self.velocities = rng.uniform(-0.08, 0.08, (config.num_bodies, 3))
        self.initial = self.positions.copy()
        self.completed_steps = 0
        self.status = "READY"

    def advance_preview(self) -> None:
        if self.config is None or self.status != "RUNNING":
            return
        self.positions += self.velocities * self.config.dt
        self.completed_steps += 1
        if self.completed_steps >= self.config.num_steps:
            self.status = "COMPLETED"

    def run(self): self.status = "RUNNING"
    def pause(self):
        if self.status == "RUNNING": self.status = "PAUSED"
    def resume(self):
        if self.status == "PAUSED": self.status = "RUNNING"
    def stop(self): self.status = "STOPPED"
    def reset(self):
        self.positions = self.initial.copy()
        self.completed_steps = 0
        self.status = "READY"
    def snapshot(self): return self.positions.copy()
    def stats(self):
        total = self.config.num_steps if self.config else 0
        return {"status": self.status, "completed_steps": self.completed_steps,
                "total_steps": total, "elapsed_time": 0.0}
    def close(self): self.status = "STOPPED"
