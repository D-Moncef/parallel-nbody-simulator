
import json
from pathlib import Path
from typing import List, Union

from python.interface.models import BodyData
from .manual import create_manual_body_system


def load_system_from_json(
    file_path: Union[str, Path],
) -> List[BodyData]:
    """
    Load initial body conditions from a JSON file.

    Expected structure:
        {
            "bodies": [
                {
                    "mass": 10.0,
                    "position": [0, 0, 0],
                    "velocity": [0, 1, 0]
                }
            ]
        }
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"JSON configuration file not found: {path}"
        )

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON file: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            "The JSON root must be an object."
        )

    if "bodies" not in data:
        raise ValueError(
            "The JSON configuration must contain a 'bodies' field."
        )

    if not isinstance(data["bodies"], list):
        raise ValueError(
            "The 'bodies' field must be a list."
        )

    return create_manual_body_system(data["bodies"])


def save_system_to_json(
    bodies: List[BodyData],
    file_path: Union[str, Path],
) -> None:
    """
    Save a collection of bodies to a JSON configuration file.
    """

    from .body import validate_bodies

    validate_bodies(bodies)

    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "bodies": [
            {
                "mass": body.mass,
                "position": list(body.position),
                "velocity": list(body.velocity),
            }
            for body in bodies
        ]
    }

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)

        file.write("\n")
