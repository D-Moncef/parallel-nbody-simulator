
import math
from typing import Sequence, Tuple

from python.interface.models import BodyData


def create_body(
    mass: float,
    position: Sequence[float],
    velocity: Sequence[float],
) -> BodyData:
    """
    Create a validated body.

    Parameters
    ----------
    mass:
        Body mass. Must be positive and finite.

    position:
        Initial position (x, y, z).

    velocity:
        Initial velocity (vx, vy, vz).

    Returns
    -------
    BodyData
        Validated body instance.
    """

    body = BodyData(
        mass=float(mass),
        position=tuple(float(value) for value in position),
        velocity=tuple(float(value) for value in velocity),
    )

    validate_body(body)

    return body


def validate_body(body: BodyData) -> None:
    """
    Validate a body's mass, position, and velocity.
    """

    if not isinstance(body, BodyData):
        raise TypeError(
            "body must be an instance of BodyData."
        )

    if not math.isfinite(body.mass) or body.mass <= 0:
        raise ValueError(
            "Body mass must be a positive finite number."
        )

    _validate_vector(body.position, "position")
    _validate_vector(body.velocity, "velocity")


def _validate_vector(
    vector: Tuple[float, float, float],
    name: str,
) -> None:

    if len(vector) != 3:
        raise ValueError(
            f"{name} must contain exactly three coordinates."
        )

    for value in vector:
        if not math.isfinite(value):
            raise ValueError(
                f"Every component of {name} must be finite."
            )


def validate_bodies(bodies: Sequence[BodyData]) -> None:
    """
    Validate a collection of bodies.

    An empty collection is rejected because a simulation
    requires at least one body.
    """

    if not bodies:
        raise ValueError(
            "At least one body is required."
        )

    for index, body in enumerate(bodies):
        try:
            validate_body(body)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid body at index {index}: {exc}"
            ) from exc
