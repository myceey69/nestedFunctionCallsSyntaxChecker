"""AST node classes. Every node keeps its source position for diagnostics."""
from dataclasses import dataclass, field
from typing import List, Union


@dataclass
class Num:
    value: str
    line: int
    col: int


@dataclass
class Var:
    name: str
    line: int
    col: int


@dataclass
class BinOp:
    op: str
    left: "Expr"
    right: "Expr"
    line: int
    col: int


@dataclass
class Call:
    name: str
    args: List["Expr"]
    line: int
    col: int


Expr = Union[Num, Var, BinOp, Call]


@dataclass
class VarDecl:
    type_name: str
    name: str
    init: Expr
    line: int
    col: int


@dataclass
class Assign:
    name: str
    value: Expr
    line: int
    col: int


@dataclass
class CallStmt:
    call: Call
    line: int
    col: int


@dataclass
class Return:
    value: Expr
    line: int
    col: int


Stmt = Union[VarDecl, Assign, CallStmt, Return]


@dataclass
class Param:
    type_name: str
    name: str
    line: int
    col: int


@dataclass
class FunctionDecl:
    return_type: str
    name: str
    params: List[Param]
    body: List[Stmt]
    line: int
    col: int


@dataclass
class Program:
    items: List[Union[FunctionDecl, VarDecl, CallStmt]] = field(default_factory=list)
