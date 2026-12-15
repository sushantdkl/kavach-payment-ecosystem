"""Source dependencies point inward: presentation and infrastructure -> application -> domain."""

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "src" / "kavach_pay"
MAY_USE = {
    "domain": {"domain"},
    "application": {"application", "domain"},
    "infrastructure": {"infrastructure", "application", "domain"},
    "presentation": {"presentation", "application", "domain"},
}
STANDARD_LIBRARY_ONLY = {"domain", "application"}


def imports(path: Path):
    """(layer, None) for our own code and (None, package) for everything else."""
    package = path.relative_to(ROOT).parts[:-1]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = package[: len(package) - node.level + 1]
            names = [node.module] if node.module else [a.name for a in node.names]
            yield from (((*base, *n.split("."))[0], None) for n in names)
        elif isinstance(node, ast.ImportFrom):
            yield None, node.module.split(".")[0]
        elif isinstance(node, ast.Import):
            yield from ((None, a.name.split(".")[0]) for a in node.names)


@pytest.mark.parametrize("layer", MAY_USE)
def test_layer_imports_only_what_it_may(layer):
    files = list((ROOT / layer).rglob("*.py"))
    assert len(files) > 1
    for path in files:
        for target, package in imports(path):
            if target:
                assert target in MAY_USE[layer], f"{path.name} imports {target}"
            elif layer in STANDARD_LIBRARY_ONLY:
                assert package in sys.stdlib_module_names, f"{path.name} imports {package}"
