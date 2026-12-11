import sys
from pathlib import Path


def test_virtual_environment():
    project_root = Path(__file__).resolve().parents[1]
    expected_venv = project_root / ".venv"

    assert Path(sys.prefix).resolve() == expected_venv.resolve()
