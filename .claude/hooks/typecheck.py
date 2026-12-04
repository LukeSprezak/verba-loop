#!/usr/bin/env python3
"""Hook Stop dla Claude Code: mypy na całym projekcie przed zakończeniem tury.

Działa na końcu tury, a nie po każdej edycji, bo zmiana rozłożona na kilka
edycji przejściowo nie przechodzi sprawdzania typów. Gdy mypy znajdzie błędy,
wypisuje je na stderr i kończy się kodem 2 – Claude musi je poprawić.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

BLOCK = 2  # kod wyjścia, którego treść Claude Code przekazuje Claude'owi


def main() -> int:
    """Uruchamia mypy; zwraca kod wyjścia dla Claude Code."""
    payload = json.load(sys.stdin)
    project_dir = Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
    result = subprocess.run(
        [str(project_dir / ".venv" / "bin" / "mypy")],
        capture_output=True,
        text=True,
        check=False,
        timeout=50,
        cwd=project_dir,
    )
    if result.returncode == 0:
        return 0
    # Second failure in a row: stop blocking so a type error Claude cannot fix does not loop forever.
    if payload.get("stop_hook_active"):
        print(json.dumps({"systemMessage": f"mypy nadal zgłasza błędy:\n{result.stdout}"}))
        return 0
    print(
        f"mypy znalazł błędy typów. Popraw je przed zakończeniem (bez type: ignore bez uzasadnienia):\n{result.stdout}",
        file=sys.stderr,
    )
    return BLOCK


if __name__ == "__main__":
    sys.exit(main())
