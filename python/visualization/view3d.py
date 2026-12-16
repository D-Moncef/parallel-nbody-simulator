from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

try:
    import pyvista as pv
    from pyvistaqt import QtInteractor
    PYVISTA_AVAILABLE = True
except Exception:
    PYVISTA_AVAILABLE = False


class Scene3D(QWidget):
    """3D point-cloud view of body positions supplied by the simulation backend."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.plotter = None
        self._cloud = None
        self._actor = None
        self._has_camera = False

        if PYVISTA_AVAILABLE:
            self.plotter = QtInteractor(self)
            layout.addWidget(self.plotter.interactor)
            self.plotter.set_background("#0E1724")
            self.plotter.add_axes(
                line_width=2,
                labels_off=False,
                x_color="#F59E0B",
                y_color="#34D399",
                z_color="#60A5FA",
            )
            self.plotter.show_grid(
                color="#34485D",
                xlabel="X position",
                ylabel="Y position",
                zlabel="Z position",
            )
            self.plotter.add_text(
                "Each sphere = one body  |  Drag: rotate  |  Scroll: zoom",
                position="upper_left",
                font_size=10,
                color="#C8D5E2",
            )
        else:
            message = QLabel(
                "3D renderer unavailable. Install PyVista and PyVistaQt in this environment."
            )
            message.setWordWrap(True)
            layout.addWidget(message)

    def set_positions(self, positions: np.ndarray):
        if self.plotter is None:
            return
        points = np.asarray(positions, dtype=float)
        if points.ndim != 2 or points.shape[1] != 3 or len(points) == 0:
            return

        if self._cloud is None or self._cloud.n_points != len(points):
            self.plotter.clear()
            self.plotter.add_axes(
                line_width=2,
                x_color="#F59E0B",
                y_color="#34D399",
                z_color="#60A5FA",
            )
            self.plotter.show_grid(color="#34485D")
            self.plotter.add_text(
                f"{len(points):,} bodies",
                position="upper_left",
                font_size=11,
                color="#C8D5E2",
            )
            self._cloud = pv.PolyData(points.copy())
            self._actor = self.plotter.add_mesh(
                self._cloud,
                color="#62D6C5",
                point_size=14,
                render_points_as_spheres=True,
                lighting=False,
            )
            self.reset_camera()
        else:
            self._cloud.points = points
            self.plotter.render()

    def reset_camera(self):
        if self.plotter is not None and self._cloud is not None:
            self.plotter.reset_camera()
            self.plotter.render()

    def closeEvent(self, event):
        if self.plotter is not None:
            self.plotter.close()
        super().closeEvent(event)
