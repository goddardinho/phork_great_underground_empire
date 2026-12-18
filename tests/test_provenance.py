"""Guards against typos and invention: message text in ported code must come from the MDL source.

The hand-ported routines copy their messages out of the source. This checks, mechanically,
that every message literal passed to tell() or open_close() occurs in zork_mtl_source/
(ignoring punctuation and whitespace, since the source wraps and splits strings).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from tests.helpers import MDL_DIR, needs_source

PORTED = sorted(Path(__file__).parent.parent.glob("src/phork/actions/*.py")) + sorted(
    Path(__file__).parent.parent.glob("src/phork/engine/*.py")
)

pytestmark = needs_source


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def source_text() -> str:
    return squash(
        "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in MDL_DIR.glob("*.mud"))
    )


def messages_in(path: Path) -> list[str]:
    """String literals passed to tell(), open_close() or jigs_up() (including pieces of
    f-strings), and the values of dictionaries named *_MESSAGES."""
    found: list[str] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id.endswith("_MESSAGES")
            and node.value is not None
        ):
            found += [
                n.value
                for n in ast.walk(node.value)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and squash(n.value)
            ]
            continue
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name not in {"tell", "open_close", "jigs_up"}:
            continue
        for arg in node.args:
            found += [
                n.value
                for n in ast.walk(arg)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and squash(n.value)
            ]
    return found


@pytest.mark.parametrize("path", PORTED, ids=lambda p: p.name)
def test_ported_messages_occur_in_the_source(path: Path) -> None:
    source = source_text()
    missing = [m for m in messages_in(path) if squash(m) not in source]
    assert not missing, f"not found in the MDL source: {missing}"
