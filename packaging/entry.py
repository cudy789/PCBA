"""Entry point for the frozen executable.

The repository launcher is main.py, which also puts src/ on the path so the
app can run without being installed. PyInstaller collects the package itself,
so the frozen build starts here.
"""

from png_to_gerber.gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
