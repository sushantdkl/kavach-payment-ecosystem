"""Source dependencies point inward, and the algorithms use no libraries."""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "src" / "kavach_ai"
MAY_USE = {
    "domain": {"domain"},
    "application": {"application", "domain"},
    "infrastructure": {"infrastructure", "application", "domain"},
    "presentation": {"presentation", "application", "domain"},
}


def imports(path: Path):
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
    for path in (ROOT / layer).rglob("*.py"):
        for target, package in imports(path):
            if target:
                assert target in MAY_USE[layer], f"{path.name} imports {target}"
            elif layer in ("domain", "application"):
                assert package in sys.stdlib_module_names, f"{path.name} imports {package}"


def test_nothing_touches_the_payment_platform():
    for path in ROOT.rglob("*.py"):
        assert all(package != "kavach_pay" for _, package in imports(path))


def test_the_api_starts_without_the_learning_libraries():
    code = "import sys, kavach_ai.bootstrap.api as _\n"
    code += "print('sklearn' in sys.modules, 'numpy' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.split() == ["False", "False"]
