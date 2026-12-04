#!/usr/bin/env python3
"""Hook PostToolUse dla Claude Code: ruff na każdym edytowanym pliku .py.

Po edycji pliku uruchamia `ruff format`, a potem `ruff check`. Błędów nie
poprawia automatycznie, żeby nie zmieniać fragmentów pliku spoza edycji.
Jeśli zostały błędy, wypisuje je na stderr i kończy się kodem 2 – Claude
Code pokazuje wtedy ten tekst Claude'owi, który musi je poprawić.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PYTHON_SUFFIXES = (".py", ".pyi")
BLOCK = 2  # kod wyjścia, którego treść Claude Code przekazuje Claude'owi


def find_ruff(project_dir: Path) -> str | None:
    """Zwraca ścieżkę do ruff: najpierw z .venv projektu, potem z PATH."""
    candidates = (
        project_dir / ".venv" / "bin" / "ruff",
        project_dir / ".venv" / "Scripts" / "ruff.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ruff")


def run_ruff(ruff: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Uruchamia ruff i zwraca wynik bez rzucania wyjątku przy błędach."""
    return subprocess.run(
        [ruff, *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=50,
    )


def main() -> int:
    """Lintuje plik z wejścia hooka; zwraca kod wyjścia dla Claude Code."""
    payload = json.load(sys.stdin)
    file_path = payload.get("tool_input", {}).get("file_path", "")
    path = Path(file_path)
    if path.suffix not in PYTHON_SUFFIXES or not path.is_file():
        return 0

    project_dir = Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
    ruff = find_ruff(project_dir)
    if ruff is None:
        print(
            "Nie znaleziono ruff, więc reguły z CLAUDE.md nie są "
            "sprawdzane. Powiedz o tym użytkownikowi: trzeba zainstalować "
            "ruff w .venv (uv add --dev ruff).",
            file=sys.stderr,
        )
        return BLOCK

    run_ruff(ruff, "format", "--quiet", str(path))
    result = run_ruff(ruff, "check", "--output-format", "concise", str(path))
    if result.returncode != 0:
        print(
            f"ruff znalazł problemy w {path}. Popraw je zgodnie z regułami "
            f"z CLAUDE.md (nie wyciszaj ich przez noqa):\n{result.stdout}",
            file=sys.stderr,
        )
        return BLOCK
    return 0


if __name__ == "__main__":
    sys.exit(main())
