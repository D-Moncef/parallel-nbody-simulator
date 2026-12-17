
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
        body_color: str = "#8fffea",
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

        self.plotter.set_background("#080d18", top="#17243b")
        self.plotter.add_axes(line_width=2, color="#90a4bd")
        self.plotter.show_grid(color="#25334b")
        self.plotter.enable_anti_aliasing("fxaa")
        self._trail_actor = None
        self._trail_histories = []
        self._trail_length = 55
        self._trail_colors = np.asarray([
            (65, 220, 198), (255, 190, 92), (255, 112, 126),
            (123, 164, 255), (202, 132, 255), (128, 224, 135),
            (255, 144, 76), (92, 205, 255),
        ], dtype=np.float64)
        self._background_rgb = np.asarray((8, 13, 24), dtype=np.float64)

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
        self._trail_histories = [[point.copy()] for point in positions]
        self._body_mesh = pv.PolyData(positions)
        body_ids = np.arange(len(positions), dtype=np.float64)
        self._body_mesh["body_id"] = body_ids

        sphere = pv.Sphere(radius=self.body_radius, theta_resolution=16, phi_resolution=16)
        glyphs = self._body_mesh.glyph(geom=sphere, scale=False)
        palette = ["#41dcc6", "#ffbe5c", "#ff7080", "#7ba4ff", "#ca84ff", "#80e087", "#ff904c", "#5ccfff"]
        self._body_actor = self.plotter.add_mesh(
            glyphs, scalars="body_id", cmap=palette,
            clim=(0, max(1, len(positions) - 1)), show_scalar_bar=False,
            smooth_shading=True, ambient=0.25, diffuse=0.8,
            specular=0.35, specular_power=18,
        )
        self._draw_trails()

        self.plotter.reset_camera()
        self.plotter.render()

    def update_bodies(self, bodies):
        positions = self._extract_positions(bodies)

        if self._body_mesh is None:
            self.set_bodies(bodies)
            return

        if len(positions) != self._body_count:
            raise ValueError("The number of bodies cannot change.")

        for history, point in zip(self._trail_histories, positions):
            history.append(point.copy())
            if len(history) > self._trail_length:
                del history[:-self._trail_length]
        self._body_mesh.points = positions
        glyphs = self._body_mesh.glyph(
            geom=pv.Sphere(radius=self.body_radius, theta_resolution=16, phi_resolution=16),
            scale=False,
        )
        if self._body_actor is not None:
            self.plotter.remove_actor(self._body_actor)
        palette = ["#41dcc6", "#ffbe5c", "#ff7080", "#7ba4ff", "#ca84ff", "#80e087", "#ff904c", "#5ccfff"]
        self._body_actor = self.plotter.add_mesh(
            glyphs, scalars="body_id", cmap=palette,
            clim=(0, max(1, self._body_count - 1)), show_scalar_bar=False,
            smooth_shading=True, ambient=0.25, diffuse=0.8,
            specular=0.35, specular_power=18,
        )
        self._draw_trails()
        self.plotter.render()

    def clear_bodies(self):
        if self._body_actor is not None:
            self.plotter.remove_actor(self._body_actor)

        self._body_actor = None
        if self._trail_actor is not None:
            self.plotter.remove_actor(self._trail_actor)
        self._trail_actor = None
        self._body_mesh = None
        self._body_count = 0
        self._trail_histories = []

    def _draw_trails(self):
        if self._trail_actor is not None:
            self.plotter.remove_actor(self._trail_actor)
            self._trail_actor = None

        points = []
        lines = []
        colors = []
        point_offset = 0
        for body_index, history in enumerate(self._trail_histories):
            if len(history) < 2:
                continue
            color = self._trail_colors[body_index % len(self._trail_colors)]
            samples = np.asarray(history, dtype=np.float64)
            fade = np.linspace(0.04, 0.82, len(samples) - 1)
            for segment_index in range(len(samples) - 1):
                points.extend((samples[segment_index], samples[segment_index + 1]))
                lines.extend((2, point_offset, point_offset + 1))
                point_offset += 2
                # Blend old segments into the scene background so they fade away.
                segment_color = self._background_rgb + fade[segment_index] * (color - self._background_rgb)
                colors.append(np.clip(segment_color, 0, 255).astype(np.uint8))

        if not points:
            return

        trail_mesh = pv.PolyData(np.asarray(points, dtype=np.float64))
        # Remove PolyData point-vertex cells so cell colors map only to segments.
        trail_mesh.verts = np.empty(0, dtype=np.int64)
        trail_mesh.lines = np.asarray(lines, dtype=np.int64)
        trail_mesh.cell_data["trail_rgb"] = np.asarray(colors, dtype=np.uint8)
        self._trail_actor = self.plotter.add_mesh(
            trail_mesh, scalars="trail_rgb", rgb=True, preference="cell",
            line_width=2, render_lines_as_tubes=True, lighting=False,
        )

    def close(self):
        self.clear_bodies()

