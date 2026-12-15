#!/usr/bin/env python3
import os
import sys
from pathlib import Path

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
        sys.exit("Missing dependency: PySide6. Run ./run.sh or pip install -r requirements.txt")

"""Direct entry point for running Cursor Manager from source."""
from cursorpack_manager.app import main

if __name__ == "__main__":
    main()
