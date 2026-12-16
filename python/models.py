from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any
import json

@dataclass
class Body:
    mass: float
    position: tuple[float, float, float]
    velocity: tuple[float, float, float]

    def validate(self) -> None:
        if self.mass <= 0:
            raise ValueError("Body mass must be greater than zero.")
        if len(self.position) != 3 or len(self.velocity) != 3:
            raise ValueError("Position and velocity must each contain X, Y and Z.")

@dataclass
class SimulationConfig:
    num_bodies: int = 128
    num_steps: int = 1000
    dt: float = 0.01
    execution_mode: str = "sequential"
    num_threads: int = 4
    record_history: bool = False
    snapshot_interval: int = 10

    def validate(self) -> None:
        if self.num_bodies < 1: raise ValueError("Number of bodies must be positive.")
        if self.num_steps < 1: raise ValueError("Number of steps must be positive.")
        if self.dt <= 0: raise ValueError("Timestep must be positive.")
        if self.num_threads < 1: raise ValueError("Thread count must be positive.")
        if self.snapshot_interval < 1: raise ValueError("Snapshot interval must be positive.")

def load_bodies_json(path: str) -> list[Body]:
    with open(path, "r", encoding="utf-8") as f:
        raw: Any = json.load(f)
    if not isinstance(raw, list):
        raise ValueError("JSON root must be a list of bodies.")
    bodies = []
    for i, item in enumerate(raw):
        try:
            body = Body(
                mass=float(item["mass"]),
                position=tuple(float(v) for v in item["position"]),
                velocity=tuple(float(v) for v in item["velocity"]),
            )
            body.validate()
            bodies.append(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid body at index {i}: {exc}") from exc
    if not bodies:
        raise ValueError("The JSON file contains no bodies.")
    return bodies

def save_bodies_json(path: str, bodies: list[Body]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(b) for b in bodies], f, indent=2)
