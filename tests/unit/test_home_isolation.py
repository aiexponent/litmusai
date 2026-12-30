"""The test run never sees the developer's own home folder."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_home_is_the_isolated_folder(isolated_home: Path) -> None:
    assert Path.home() == isolated_home


def test_subprocesses_get_the_isolated_home(isolated_home: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", "from pathlib import Path; print(Path.home())"],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert Path(result.stdout.strip()) == isolated_home
