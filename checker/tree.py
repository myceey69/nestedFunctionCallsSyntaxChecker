"""Optional: render the AST (nested calls included) as a text tree."""
from . import ast_nodes as ast


def _label_children(n):
    if isinstance(n, ast.Program):
        return "Program", n.items
    if isinstance(n, ast.FunctionDecl):
        params = ", ".join(f"{p.type_name} {p.name}" for p in n.params)
        return f"FunctionDecl {n.return_type} {n.name}({params})", n.body
    if isinstance(n, ast.VarDecl):
        return f"VarDecl {n.type_name} {n.name}", [n.init]
    if isinstance(n, ast.Assign):
        return f"Assign {n.name}", [n.value]
    if isinstance(n, ast.CallStmt):
        return "CallStmt", [n.call]
    if isinstance(n, ast.Return):
        return "Return", [n.value]
    if isinstance(n, ast.Call):
        return f"Call {n.name}", n.args
    if isinstance(n, ast.BinOp):
        return f"BinOp {n.op}", [n.left, n.right]
    if isinstance(n, ast.Num):
        return f"Num {n.value}", []
    return f"Var {n.name}", []


def format_tree(node, prefix: str = "", is_last: bool = True, is_root: bool = True,
                ascii_only: bool = False) -> str:
    label, children = _label_children(node)
    if is_root:
        out = [label]
        child_prefix = ""
    else:
        branch = ("`-- " if is_last else "|-- ") if ascii_only else ("└── " if is_last else "├── ")
        vert = "|   " if ascii_only else "│   "
        out = [prefix + branch + label]
        child_prefix = prefix + ("    " if is_last else vert)
    for i, c in enumerate(children):
        out.append(format_tree(c, child_prefix, i == len(children) - 1, False, ascii_only=ascii_only))
    return "\n".join(out)
