"""Symbol tables used by the semantic stage."""
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class FunctionSymbol:
    name: str
    return_type: str
    param_types: List[str]
    line: int
    col: int


class Scope:
    """A variable scope; lookups walk up to the parent (global) scope."""

    def __init__(self, parent: Optional["Scope"] = None):
        self.vars: Dict[str, str] = {}
        self.parent = parent

    def declare(self, name: str, type_name: str) -> None:
        self.vars[name] = type_name

    def declared_here(self, name: str) -> bool:
        return name in self.vars

    def lookup(self, name: str) -> Optional[str]:
        scope: Optional[Scope] = self
        while scope is not None:
            if name in scope.vars:
                return scope.vars[name]
            scope = scope.parent
        return None
