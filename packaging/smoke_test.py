"""Launch a frozen build and require a clean exit.

The workflow sets PNG_TO_GERBER_SMOKE=1, which makes the app construct its
window and return. QT_QPA_PLATFORM=offscreen lets that run without a display.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/png-to-gerber")
    name = "png-to-gerber.exe" if sys.platform == "win32" else "png-to-gerber"
    binary = folder / name
    if not binary.is_file():
        print(f"Missing executable: {binary}", file=sys.stderr)
        return 1

    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PNG_TO_GERBER_SMOKE"] = "1"
    proc = subprocess.Popen([str(binary)], env=env)
    try:
        code = proc.wait(timeout=90)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=15)
        print(f"{binary} did not exit within 90s.", file=sys.stderr)
        return 1
    if code != 0:
        print(f"{binary} exited with code {code}.", file=sys.stderr)
        return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
