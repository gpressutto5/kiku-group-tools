"""Loads the add-on folder as the package "kiku_group_tools" so its relative imports work."""

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(module: str):
    if "kiku_group_tools" not in sys.modules:
        spec = importlib.util.spec_from_file_location("kiku_group_tools", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
        package = importlib.util.module_from_spec(spec)
        sys.modules["kiku_group_tools"] = package
        spec.loader.exec_module(package)
    return importlib.import_module(f"kiku_group_tools.{module}")
