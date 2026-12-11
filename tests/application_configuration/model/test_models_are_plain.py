import ast
from pathlib import Path

import pycraftcore.application_configuration.model as model_package

MODEL_FOLDER = Path(model_package.__file__).parent


def _imported_roots(source: Path) -> set[str]:
    tree = ast.parse(source.read_text())
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_the_configuration_models_never_import_pydantic():
    offenders = sorted(
        str(source.relative_to(MODEL_FOLDER))
        for source in MODEL_FOLDER.rglob("*.py")
        if {"pydantic", "pydantic_core"} & _imported_roots(source)
    )

    assert offenders == []
