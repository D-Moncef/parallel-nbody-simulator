
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Union

from python.interface.models import BodyData

from .body import validate_bodies
from .manual import (
    create_manual_system,
    create_manual_body_system,
)
from .generator import generate_random_system
from .json_loader import load_system_from_json


def prepare_manual_system(
    bodies: Iterable[BodyData],
) -> List[BodyData]:
    """Prepare a system from manually created BodyData objects."""

    system = create_manual_system(bodies)
    validate_bodies(system)

    return system


def prepare_dictionary_system(
    definitions: Iterable[dict],
) -> List[BodyData]:
    """Prepare a system from dictionary-based body definitions."""

    system = create_manual_body_system(definitions)
    validate_bodies(system)

    return system


def prepare_random_system(
    num_bodies: int,
    mass_range=(1.0, 10.0),
    position_range=(-10.0, 10.0),
    velocity_range=(-1.0, 1.0),
    seed: Optional[int] = None,
) -> List[BodyData]:
    """Prepare a randomly generated system."""

    system = generate_random_system(
        num_bodies=num_bodies,
        mass_range=mass_range,
        position_range=position_range,
        velocity_range=velocity_range,
        seed=seed,
    )

    validate_bodies(system)

    return system


def prepare_json_system(
    file_path: Union[str, Path],
) -> List[BodyData]:
    """Prepare a system loaded from a JSON file."""

    system = load_system_from_json(file_path)
    validate_bodies(system)

    return system


def validate_system_size(
    bodies: Sequence[BodyData],
    expected_num_bodies: int,
) -> None:
    """
    Ensure that the number of initial bodies matches
    the simulation configuration.
    """

    if len(bodies) != expected_num_bodies:
        raise ValueError(
            f"The simulation configuration expects "
            f"{expected_num_bodies} bodies, but the initial "
            f"system contains {len(bodies)}."
        )

    validate_bodies(bodies)
