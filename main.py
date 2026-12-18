#!/usr/bin/env python3
"""Direct entry point for running Cursor Shuffle from source.

``--version`` is answered without importing PySide6 at all, so version
checks (and packaging scripts) stay instant even without a display.
"""
import os
import sys
from pathlib import Path

if "--version" in sys.argv[1:] or "-v" in sys.argv[1:]:
    from cursor_shuffle import APP_NAME, APP_VERSION

    print(f"{APP_NAME} {APP_VERSION}")
    sys.exit(0)

try:
    import PySide6.QtWidgets  # noqa: F401
except ModuleNotFoundError:
    root_dir = Path(__file__).resolve().parent
    venv_python = root_dir / ".venv" / "bin" / "python"
    run_script = root_dir / "run.sh"

    if venv_python.is_file() and Path(sys.executable).resolve() != venv_python.resolve():
        os.execv(str(venv_python), [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]])
    elif run_script.is_file():
        os.execv("/bin/bash", ["/bin/bash", str(run_script), *sys.argv[1:]])
    else:
        # On Windows, try the venv there
        win_venv = root_dir / ".venv" / "Scripts" / "python.exe"
        if win_venv.is_file() and Path(sys.executable).resolve() != win_venv.resolve():
            os.execv(str(win_venv), [str(win_venv), str(Path(__file__).resolve()), *sys.argv[1:]])
        sys.exit("Missing dependency: PySide6. Run ./run.sh or pip install -r requirements.txt")

from cursor_shuffle.app import main

if __name__ == "__main__":
    main()