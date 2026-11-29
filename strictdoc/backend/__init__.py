"""
Deprecated alias of strictdoc.formats.

strictdoc/backend/ was renamed to strictdoc/formats/. User code, for example
a custom format, may still import strictdoc.backend.<module>. The finder
below returns the module strictdoc.formats.<module> for such an import, so
both names refer to the same module and the same classes.
"""

import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys
from types import ModuleType
from typing import Optional, Sequence

from strictdoc.helpers.deprecation_engine import DEPRECATION_ENGINE

OLD_PACKAGE = "strictdoc.backend"
NEW_PACKAGE = "strictdoc.formats"


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, new_name: str) -> None:
        self.new_name: str = new_name

    def create_module(
        self,
        spec: importlib.machinery.ModuleSpec,  # noqa: ARG002
    ) -> ModuleType:
        return importlib.import_module(self.new_name)

    def exec_module(self, module: ModuleType) -> None:
        # The module is already executed under its new name.
        pass


class _AliasFinder(importlib.abc.MetaPathFinder):
    def find_spec(
        self,
        fullname: str,
        path: Optional[Sequence[str]],  # noqa: ARG002
        target: Optional[ModuleType] = None,  # noqa: ARG002
    ) -> Optional[importlib.machinery.ModuleSpec]:
        if not fullname.startswith(OLD_PACKAGE + "."):
            return None
        new_name = NEW_PACKAGE + fullname[len(OLD_PACKAGE) :]
        try:
            new_spec = importlib.util.find_spec(new_name)
        except ModuleNotFoundError:
            return None
        if new_spec is None:
            return None
        return importlib.util.spec_from_loader(
            fullname,
            _AliasLoader(new_name),
            is_package=new_spec.submodule_search_locations is not None,
        )


def _is_alias_finder(finder: object) -> bool:
    # Compare by name, not by class: a reimport of this module creates a new
    # _AliasFinder class.
    return (
        type(finder).__name__ == _AliasFinder.__name__
        and type(finder).__module__ == __name__
    )


if not any(_is_alias_finder(finder_) for finder_ in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())

DEPRECATION_ENGINE.add_message(
    OLD_PACKAGE,
    (
        "WARNING: Importing from 'strictdoc.backend' is deprecated. "
        "The package was renamed to 'strictdoc.formats'. "
        "Replace 'strictdoc.backend.' with 'strictdoc.formats.' "
        "in the imports."
    ),
)
