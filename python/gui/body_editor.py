from __future__ import annotations
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QDoubleSpinBox, QDialogButtonBox, QMessageBox
)
from python.models import Body

class BodyEditor(QDialog):
    def __init__(self, body: Body | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add body" if body is None else "Edit body")
        form = QFormLayout(self)
        self.fields = {}
        defaults = {
            "mass": 1.0 if body is None else body.mass,
            "x": 0.0 if body is None else body.position[0],
            "y": 0.0 if body is None else body.position[1],
            "z": 0.0 if body is None else body.position[2],
            "vx": 0.0 if body is None else body.velocity[0],
            "vy": 0.0 if body is None else body.velocity[1],
            "vz": 0.0 if body is None else body.velocity[2],
        }
        for key, value in defaults.items():
            spin = QDoubleSpinBox()
            spin.setDecimals(6)
            spin.setRange(0.000001 if key == "mass" else -1_000_000, 1_000_000)
            spin.setValue(value)
            self.fields[key] = spin
            form.addRow(key.upper(), spin)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._validate_accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _validate_accept(self):
        if self.fields["mass"].value() <= 0:
            QMessageBox.warning(self, "Invalid mass", "Mass must be greater than zero.")
            return
        self.accept()

    def body(self) -> Body:
        f = self.fields
        return Body(
            mass=f["mass"].value(),
            position=(f["x"].value(), f["y"].value(), f["z"].value()),
            velocity=(f["vx"].value(), f["vy"].value(), f["vz"].value()),
        )
