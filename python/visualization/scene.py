
import numpy as np
import pyvista as pv

from pyvistaqt import QtInteractor

from python.interface.models import BodyData
from python.initialization.body import validate_bodies


class Scene3D:
    """Manages an embedded 3D visualization of an N-body system."""

    def __init__(
        self,
        plotter: QtInteractor,
        body_radius: float = 0.15,
        background_color: str = "black",
        body_color: str = "white",
    ):
        if not np.isfinite(body_radius) or body_radius <= 0:
            raise ValueError("Body radius must be positive and finite.")

        self.plotter = plotter
        self.body_radius = float(body_radius)
        self.background_color = background_color
        self.body_color = body_color

        self._body_actor = None
        self._body_mesh = None
        self._body_count = 0

        self.plotter.set_background(background_color)
        self.plotter.add_axes()
        self.plotter.show_grid()

    @staticmethod
    def _extract_positions(bodies):
        bodies = list(bodies)
        validate_bodies(bodies)

        return np.asarray(
            [body.position for body in bodies],
            dtype=np.float64,
        )

    def set_bodies(self, bodies):
        positions = self._extract_positions(bodies)

        self.clear_bodies()

        self._body_count = len(positions)
        self._body_mesh = pv.PolyData(positions)

        sphere = pv.Sphere(radius=self.body_radius)
        glyphs = self._body_mesh.glyph(geom=sphere, scale=False)

        self._body_actor = self.plotter.add_mesh(
            glyphs,
            color=self.body_color,
            smooth_shading=True,
        )

        self.plotter.reset_camera()
        self.plotter.render()

    def update_bodies(self, bodies):
        positions = self._extract_positions(bodies)

        if self._body_mesh is None:
            self.set_bodies(bodies)
            return

        if len(positions) != self._body_count:
            raise ValueError("The number of bodies cannot change.")

        self._body_mesh.points = positions

        glyphs = self._body_mesh.glyph(
            geom=pv.Sphere(radius=self.body_radius),
            scale=False,
        )

        if self._body_actor is not None:
            self.plotter.remove_actor(self._body_actor)

        self._body_actor = self.plotter.add_mesh(
            glyphs,
            color=self.body_color,
            smooth_shading=True,
        )

        self.plotter.render()

    def clear_bodies(self):
        if self._body_actor is not None:
            self.plotter.remove_actor(self._body_actor)

        self._body_actor = None
        self._body_mesh = None
        self._body_count = 0

    def close(self):
        self.clear_bodies()
