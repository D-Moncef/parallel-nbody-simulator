"""Placeholder for the agreed C API. No signatures are guessed here."""
from __future__ import annotations
import ctypes
import sys
from pathlib import Path

class CtypesBackend:
    def __init__(self, library_path: str | None = None):
        if library_path is None:
            names = {"Windows": "nbody.dll", "Darwin": "libnbody.dylib"}
            filename = names.get(sys.platform, "libnbody.so")
            library_path = str(Path(__file__).resolve().parents[2] / "build" / filename)
        path = Path(library_path)
        if not path.is_file():
            raise FileNotFoundError(f"C engine library not found: {path}")
        self.library = ctypes.CDLL(str(path)) if sys.platform == "win32" else ctypes.CDLL(str(path))
        raise NotImplementedError(
            "The shared library loaded, but ctypes signatures must be implemented "
            "against Person 1's finalized public header. Do not guess the ABI."
        )
