
from typing import Iterable, List

from python.interface.models import BodyData
from .body import create_body, validate_bodies


def create_manual_system(
    bodies: Iterable[BodyData],
) -> List[BodyData]:
    """
    Create a system from manually defined BodyData objects.

    The bodies are copied so that the returned system does not
    share mutable collection state with the caller.
    """

    system = list(bodies)

    validate_bodies(system)

    return [
        create_body(
            mass=body.mass,
            position=body.position,
            velocity=body.velocity,
        )
        for body in system
    ]


def create_manual_body_system(
    body_definitions: Iterable[dict],
) -> List[BodyData]:
    """
    Create a system from dictionaries.

    Each dictionary must contain:
        mass
        position
        velocity

    Example:
        {
            "mass": 10,
            "position": (0, 0, 0),
            "velocity": (0, 1, 0)
        }
    """

    system = []

    for index, definition in enumerate(body_definitions):

        if not isinstance(definition, dict):
            raise TypeError(
                f"Body definition at index {index} must be a dictionary."
            )

        required_fields = {
            "mass",
            "position",
            "velocity",
        }

        missing_fields = required_fields - definition.keys()

        if missing_fields:
            raise ValueError(
                f"Body definition at index {index} is missing: "
                f"{', '.join(sorted(missing_fields))}"
            )

        try:
            body = create_body(
                mass=definition["mass"],
                position=definition["position"],
                velocity=definition["velocity"],
            )

        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid body definition at index {index}: {exc}"
            ) from exc

        system.append(body)

    validate_bodies(system)

    return system
