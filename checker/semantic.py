"""Semantic validation (a separate stage that runs only after parsing succeeds).

Rules (strict, no implicit conversions - the PDF does not define any):
  * a function must be declared before it is called (a function may call itself);
  * argument count and argument types must match the parameters exactly;
  * a void function cannot be used inside an expression and cannot return a value;
  * a return value must match the declared return type;
  * variables must be declared before use; names are unique within a scope;
  * both operands of '+' / '*' must have the same type.
Unlike syntax errors, all semantic errors are collected rather than stopping at the first.
"""
from typing import Dict, List, Optional

from . import ast_nodes as ast
from .errors import CheckerError, SEMANTIC
from .symbols import FunctionSymbol, Scope


class SemanticChecker:
    def __init__(self) -> None:
        self.functions: Dict[str, FunctionSymbol] = {}
        self.errors: List[CheckerError] = []
        self.global_scope = Scope()
        self.scope = self.global_scope
        self.current_return: Optional[str] = None

    # ------------------------------------------------------------------
    def error(self, node, message: str) -> None:
        self.errors.append(CheckerError(SEMANTIC, message, node.line, node.col))

    def check(self, program: ast.Program) -> List[CheckerError]:
        try:
            for item in program.items:
                if isinstance(item, ast.FunctionDecl):
                    self.check_function(item)
                elif isinstance(item, ast.VarDecl):
                    self.check_var_decl(item)
                else:
                    self.check_call(item.call, in_expr=False)
        except RecursionError:
            self.errors.append(CheckerError(SEMANTIC, "Maximum nesting depth exceeded", 1, 1))
        return self.errors

    # ------------------------------------------------------------------
    def check_function(self, fn: ast.FunctionDecl) -> None:
        if fn.name in self.functions:
            self.error(fn, f"Function '{fn.name}' is already declared "
                           f"(line {self.functions[fn.name].line})")
        else:
            # Registered BEFORE the body is checked so recursion is allowed.
            self.functions[fn.name] = FunctionSymbol(
                fn.name, fn.return_type, [p.type_name for p in fn.params], fn.line, fn.col)

        self.scope = Scope(parent=self.global_scope)
        self.current_return = fn.return_type
        for p in fn.params:
            if self.scope.declared_here(p.name):
                self.error(p, f"Duplicate parameter name '{p.name}' in function '{fn.name}'")
            else:
                self.scope.declare(p.name, p.type_name)
        for stmt in fn.body:
            self.check_stmt(stmt)
        self.scope = self.global_scope
        self.current_return = None

    def check_stmt(self, stmt) -> None:
        if isinstance(stmt, ast.VarDecl):
            self.check_var_decl(stmt)
        elif isinstance(stmt, ast.Assign):
            target = self.scope.lookup(stmt.name)
            value_t = self.expr_type(stmt.value)
            if target is None:
                self.error(stmt, f"Assignment to undeclared variable '{stmt.name}'")
            elif value_t is not None and value_t != target:
                self.error(stmt, f"Type mismatch: cannot assign '{value_t}' value to "
                                 f"'{target}' variable '{stmt.name}'")
        elif isinstance(stmt, ast.CallStmt):
            self.check_call(stmt.call, in_expr=False)
        elif isinstance(stmt, ast.Return):
            value_t = self.expr_type(stmt.value)
            if self.current_return == "void":
                self.error(stmt, "A void function cannot return a value")
            elif value_t is not None and value_t != self.current_return:
                self.error(stmt, f"Return type mismatch: function returns "
                                 f"'{self.current_return}' but value is '{value_t}'")

    def check_var_decl(self, decl: ast.VarDecl) -> None:
        init_t = self.expr_type(decl.init)
        if self.scope.declared_here(decl.name):
            self.error(decl, f"Variable '{decl.name}' is already declared in this scope")
        else:
            self.scope.declare(decl.name, decl.type_name)
        if init_t is not None and init_t != decl.type_name:
            self.error(decl, f"Type mismatch: cannot initialize '{decl.type_name}' "
                             f"variable '{decl.name}' with '{init_t}' value")

    # ------------------------------------------------------------------
    def expr_type(self, e) -> Optional[str]:
        """Return 'int'/'float', or None if unknown (an error was already reported)."""
        if isinstance(e, ast.Num):
            return "float" if "." in e.value else "int"
        if isinstance(e, ast.Var):
            t = self.scope.lookup(e.name)
            if t is None:
                self.error(e, f"Use of undeclared variable '{e.name}'")
            return t
        if isinstance(e, ast.BinOp):
            lt, rt = self.expr_type(e.left), self.expr_type(e.right)
            if lt is None or rt is None:
                return None
            if lt != rt:
                self.error(e, f"Type mismatch in '{e.op}': operands are '{lt}' and '{rt}'")
                return None
            return lt
        return self.check_call(e, in_expr=True)

    def check_call(self, call: ast.Call, in_expr: bool) -> Optional[str]:
        arg_types = [self.expr_type(a) for a in call.args]   # visits nested calls first
        sym = self.functions.get(call.name)
        if sym is None:
            self.error(call, f"Call to undeclared function '{call.name}'")
            return None
        if len(call.args) != len(sym.param_types):
            self.error(call, f"Function '{call.name}' expects {len(sym.param_types)} "
                             f"argument(s) but {len(call.args)} were given")
        else:
            for i, (at, pt) in enumerate(zip(arg_types, sym.param_types), start=1):
                if at is not None and at != pt:
                    self.error(call.args[i - 1], f"Argument {i} of call to '{call.name}': "
                                                 f"expected '{pt}' but got '{at}'")
        if in_expr and sym.return_type == "void":
            self.error(call, f"void function '{call.name}' cannot be used in an expression")
            return None
        return sym.return_type
