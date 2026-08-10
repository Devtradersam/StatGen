import os
import subprocess
import sys
from pathlib import Path


def resolve_python_executable(root_dir: Path, backend_dir: Path) -> str:
    venv_python = root_dir / "venv" / "bin" / "python3.11"
    if venv_python.exists():
        return str(venv_python)

    return sys.executable


if __name__ == "__main__":
    root_dir = Path(__file__).resolve().parent
    backend_dir = root_dir / "backend"
    python_executable = resolve_python_executable(root_dir, backend_dir)
    os.chdir(backend_dir)
    subprocess.call([python_executable, str(backend_dir / "run.py")])
