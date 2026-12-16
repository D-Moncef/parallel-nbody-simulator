from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from python.gui.main_window import MainWindow

def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Parallel 3D N-Body Simulator")
    window = MainWindow()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
