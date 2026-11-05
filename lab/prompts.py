"""The paper's own Python prompts, read from the pinned repository."""
import ast

from . import paths


def load():
    source = (paths.REPO / "programming_runs/generators/py_generate.py").read_text()
    constants = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                constants[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                pass
    return constants
