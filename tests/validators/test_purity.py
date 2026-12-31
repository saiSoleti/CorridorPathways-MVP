"""validators/ imports nothing from the rest of the app and does no I/O."""

import ast
import sys
from pathlib import Path

import app.validators

PKG = Path(app.validators.__file__).parent
FORBIDDEN_STDLIB = {"os", "socket", "subprocess", "urllib", "http", "sqlite3", "asyncio", "io"}


def _imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


def test_validators_only_import_stdlib_or_themselves():
    offenders = []
    for path in PKG.glob("*.py"):
        for mod in _imports(path):
            top = mod.split(".")[0]
            if mod.startswith("app.validators"):
                continue
            if top == "app" or top not in sys.stdlib_module_names or top in FORBIDDEN_STDLIB:
                offenders.append(f"{path.name}: {mod}")
    assert not offenders, offenders
