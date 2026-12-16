from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    MPL_AVAILABLE = True
except Exception:
    MPL_AVAILABLE = False

class ProjectionPanel(QWidget):
    """Read-only XY, XZ and YZ projections of the latest engine snapshot."""
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.figure = None
        self.canvas = None
        self.axes = []
        if MPL_AVAILABLE:
            self.figure = Figure(figsize=(9, 6), tight_layout=True)
            self.canvas = FigureCanvasQTAgg(self.figure)
            self.axes = [self.figure.add_subplot(221), self.figure.add_subplot(222), self.figure.add_subplot(223)]
            layout.addWidget(self.canvas)
        else:
            layout.addWidget(QLabel("Install matplotlib to enable 2D projections."))

    def set_positions(self, positions: np.ndarray):
        if self.figure is None:
            return
        p = np.asarray(positions, dtype=float)
        if p.ndim != 2 or p.shape[1] != 3 or len(p) == 0:
            return
        pairs = [(0, 1, "XY projection"), (0, 2, "XZ projection"), (1, 2, "YZ projection")]
        for ax, (a, b, title) in zip(self.axes, pairs):
            ax.clear()
            ax.scatter(p[:, a], p[:, b], s=12, alpha=0.8)
            ax.set_xlabel("XYZ"[a])
            ax.set_ylabel("XYZ"[b])
            ax.set_title(title)
            ax.grid(True, alpha=0.2)
            ax.set_aspect("equal", adjustable="datalim")
        self.canvas.draw_idle()
