"""The setup and start scripts are not run by the other tests, so at least check that they are valid Python."""
import ast
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"


@pytest.mark.parametrize("script", sorted(TOOLS.glob("*.py")), ids=lambda path: path.name)
def test_tool_scripts_are_valid_python(script):
    ast.parse(script.read_text(encoding="utf-8-sig"), filename=str(script))
