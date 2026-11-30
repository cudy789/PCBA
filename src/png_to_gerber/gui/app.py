"""Application entry point."""

from __future__ import annotations

import os
import sys


def _windows_app_id() -> None:
    """Keep the taskbar icon on this app instead of python.exe."""
    if sys.platform != "win32":
        return
    import ctypes

    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("png-to-gerber")


def main() -> int:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from png_to_gerber import __version__

    from .main_window import MainWindow
    from .theme import apply_dark_theme

    _windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("PNG to Gerber")
    app.setApplicationDisplayName("PNG to Gerber")
    app.setApplicationVersion(__version__)
    apply_dark_theme(app)
    window = MainWindow()
    window.show()
    # Release builds set this, build the real window, and exit. A crash then
    # fails the job instead of leaving an error dialog open.
    if os.environ.get("PNG_TO_GERBER_SMOKE") == "1":
        app.processEvents()
        return 0
    if len(sys.argv) > 1:
        window.load_image(sys.argv[1])
    # After the window is on screen, so the guide pops up over a painted program.
    # The smoke check above returns first and never schedules this.
    QTimer.singleShot(0, window.offer_startup_tutorial)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
