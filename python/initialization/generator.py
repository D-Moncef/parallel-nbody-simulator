
import math
import random
from typing import List, Optional, Tuple

from python.interface.models import BodyData
from .body import create_body, validate_bodies


def _validate_range(
    value: Tuple[float, float],
    name: str,
) -> Tuple[float, float]:
    """Validate a finite, ordered numerical range."""

    if len(value) != 2:
        raise ValueError(
            f"{name} must contain exactly two values."
        )

    minimum = float(value[0])
    maximum = float(value[1])

    if not math.isfinite(minimum) or not math.isfinite(maximum):
        raise ValueError(
            f"{name} values must be finite."
        )

    if minimum > maximum:
        raise ValueError(
            f"{name} minimum cannot exceed its maximum."
        )

    return minimum, maximum


def generate_random_system(
    num_bodies: int,
    mass_range: Tuple[float, float] = (1.0, 10.0),
    position_range: Tuple[float, float] = (-10.0, 10.0),
    velocity_range: Tuple[float, float] = (-1.0, 1.0),
    seed: Optional[int] = None,
) -> List[BodyData]:
    """
    Generate a system of bodies using uniform random distributions.

    Parameters
    ----------
    num_bodies:
        Number of bodies to generate.

    mass_range:
        Minimum and maximum body masses.

    position_range:
        Minimum and maximum values for each position coordinate.

    velocity_range:
        Minimum and maximum values for each velocity component.

    seed:
        Optional random seed for reproducible generation.

    Returns
    -------
    List[BodyData]
        Generated and validated initial conditions.

    Notes
    -----
    This function generates initial conditions only.
    It does not calculate gravitational forces or simulate motion.
    """

    if isinstance(num_bodies, bool) or not isinstance(num_bodies, int):
        raise TypeError(
            "num_bodies must be an integer."
        )

    if num_bodies < 1:
        raise ValueError(
            "At least one body must be generated."
        )

    mass_min, mass_max = _validate_range(
        mass_range,
        "mass_range",
    )

    position_min, position_max = _validate_range(
        position_range,
        "position_range",
    )

    velocity_min, velocity_max = _validate_range(
        velocity_range,
        "velocity_range",
    )

    if mass_min <= 0:
        raise ValueError(
            "Generated body masses must be positive."
        )

    rng = random.Random(seed)

    bodies = []

    for _ in range(num_bodies):

        mass = rng.uniform(mass_min, mass_max)

        position = tuple(
            rng.uniform(position_min, position_max)
            for _ in range(3)
        )

        velocity = tuple(
            rng.uniform(velocity_min, velocity_max)
            for _ in range(3)
        )

        bodies.append(
            create_body(
                mass=mass,
                position=position,
                velocity=velocity,
            )
        )

    validate_bodies(bodies)

    return bodies
