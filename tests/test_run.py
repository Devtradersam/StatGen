import tempfile
import unittest
from pathlib import Path

import run


class ResolvePythonExecutableTests(unittest.TestCase):
    def test_prefers_workspace_venv_python(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root_dir = Path(tmp_dir)
            backend_dir = root_dir / "backend"
            backend_dir.mkdir(parents=True, exist_ok=True)

            venv_python = root_dir / "venv" / "bin" / "python3.11"
            venv_python.parent.mkdir(parents=True, exist_ok=True)
            venv_python.touch()

            resolved = run.resolve_python_executable(root_dir, backend_dir)

            self.assertEqual(str(venv_python), resolved)


if __name__ == "__main__":
    unittest.main()
