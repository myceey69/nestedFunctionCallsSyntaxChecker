"""Recursive-descent parser for the corrected grammar.

Grammar (corrected; see README for the original PDF grammar):

    Program      -> TopLevel*
    TopLevel     -> FunctionDecl | VarDecl | CallStmt
    FunctionDecl -> ReturnType IDENT '(' ParamList ')' Block
    ParamList    -> Param (',' Param)* | epsilon
    Param        -> Type IDENT
    Block        -> '{' Stmt* '}'
    Stmt         -> VarDecl | Assign | CallStmt | ReturnStmt
    VarDecl      -> Type IDENT '=' Expr ';'
    Assign       -> IDENT '=' Expr ';'
    CallStmt     -> FunctionCall ';'
    ReturnStmt   -> 'return' Expr ';'
    Expr         -> Term ('+' Term)*
    Term         -> Factor ('*' Factor)*
    Factor       -> NUM | IDENT | FunctionCall | '(' Expr ')'
    FunctionCall -> IDENT '(' ArgList ')'
    ArgList      -> Expr (',' Expr)* | epsilon

Nested calls come from the mutual recursion
    parse_expr -> parse_term -> parse_factor -> parse_call -> parse_arg_list -> parse_expr
"""
from typing import List, Optional

from . import ast_nodes as ast
from .errors import CheckerError, SYNTAX
from .tokens import DISPLAY, TT, Token

TYPE_TOKENS = (TT.INT, TT.FLOAT)
STARTS_EXPR = (TT.IDENT, TT.NUM, TT.LPAREN)


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------------
    # token helpers
    # ------------------------------------------------------------------
    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, k: int = 1) -> Token:
        return self.tokens[min(self.pos + k, len(self.tokens) - 1)]

    def advance(self) -> Token:
        tok = self.cur
        if tok.type != TT.EOF:
            self.pos += 1
        return tok

    def fail(self, message: str, expected: List[TT], token: Optional[Token] = None):
        tok = token or self.cur
        exp = " or ".join(DISPLAY[t] for t in expected) if expected else None
        raise CheckerError(SYNTAX, message, tok.line, tok.col, expected=exp, found=tok.describe())

    def expect(self, tt: TT, message: Optional[str] = None) -> Token:
        if self.cur.type == tt:
            return self.advance()
        self.fail(message or f"Expected {DISPLAY[tt]}", [tt])

    def expect_semi(self) -> None:
        if self.cur.type == TT.SEMI:
            self.advance()
        elif self.cur.type == TT.RPAREN:
            self.fail("Extra closing parenthesis ')' (or missing ';')", [TT.SEMI])
        else:
            self.fail("Missing ';' at end of statement", [TT.SEMI])

    # ------------------------------------------------------------------
    # program / top level
    # ------------------------------------------------------------------
    def parse_program(self) -> ast.Program:
        items = []
        try:
            while self.cur.type != TT.EOF:
                items.append(self.parse_top_level())
        except RecursionError:
            self.fail("Maximum nesting depth exceeded", [])
        return ast.Program(items)

    def parse_top_level(self):
        t = self.cur
        if t.type in (TT.INT, TT.FLOAT, TT.VOID):
            # 'int f (' is a function; 'int x =' is a variable declaration.
            if self.peek(2).type == TT.LPAREN:
                return self.parse_function_decl()
            if t.type == TT.VOID:
                self.fail("'void' can only be used as a function return type", [TT.INT, TT.FLOAT])
            return self.parse_var_decl()
        if t.type == TT.IDENT:
            nxt = self.peek(1)
            if nxt.type == TT.LPAREN:
                return self.parse_call_stmt()
            if nxt.type == TT.ASSIGN:
                self.fail("Assignments are only allowed inside function bodies; "
                          "use a typed declaration at top level", [TT.LPAREN], token=nxt)
            if nxt.type == TT.IDENT:
                self.fail(f"Unknown type '{t.lexeme}' (supported types: int, float, void)", [], token=t)
            self.fail(f"Expected '(' after function name '{t.lexeme}'", [TT.LPAREN], token=nxt)
        self.fail("Expected a function declaration, variable declaration or function call",
                  [TT.INT, TT.FLOAT, TT.VOID, TT.IDENT])

    # ------------------------------------------------------------------
    # function declarations
    # ------------------------------------------------------------------
    def parse_function_decl(self) -> ast.FunctionDecl:
        ret = self.advance()
        name = self.expect(TT.IDENT, "Expected a function name")
        self.expect(TT.LPAREN)
        params = self.parse_param_list()
        body = self.parse_block()
        return ast.FunctionDecl(ret.lexeme, name.lexeme, params, body, ret.line, ret.col)

    def parse_param_list(self) -> List[ast.Param]:
        """ParamList -> Param (',' Param)* | epsilon ; consumes the closing ')'."""
        params: List[ast.Param] = []
        if self.cur.type != TT.RPAREN:
            params.append(self.parse_param())
            while self.cur.type == TT.COMMA:
                self.advance()
                params.append(self.parse_param())
        if self.cur.type != TT.RPAREN:
            if self.cur.type in TYPE_TOKENS:
                msg = "Missing comma between parameters"
            else:
                msg = "Missing closing parenthesis ')' in parameter list"
            self.fail(msg, [TT.COMMA, TT.RPAREN])
        self.advance()
        return params

    def parse_param(self) -> ast.Param:
        t = self.cur
        if t.type == TT.VOID:
            self.fail("'void' is not a valid parameter type", [TT.INT, TT.FLOAT])
        if t.type not in TYPE_TOKENS:
            msg = ("Extra comma: a parameter is missing after ','"
                   if self.tokens[self.pos - 1].type == TT.COMMA else "Expected a parameter type")
            self.fail(msg, [TT.INT, TT.FLOAT])
        self.advance()
        name = self.expect(TT.IDENT, "Expected a parameter name")
        return ast.Param(t.lexeme, name.lexeme, t.line, t.col)

    # ------------------------------------------------------------------
    # blocks and statements
    # ------------------------------------------------------------------
    def parse_block(self) -> List[ast.Stmt]:
        self.expect(TT.LBRACE, "Expected '{' to start the function body")
        stmts = []
        while self.cur.type != TT.RBRACE:
            if self.cur.type == TT.EOF:
                self.fail("Missing closing brace '}'", [TT.RBRACE])
            stmts.append(self.parse_stmt())
        self.advance()
        return stmts

    def parse_stmt(self):
        t = self.cur
        if t.type in (TT.INT, TT.FLOAT):
            if self.peek(2).type == TT.LPAREN:
                self.fail("Nested function declarations are not supported", [])
            return self.parse_var_decl()
        if t.type == TT.VOID:
            if self.peek(2).type == TT.LPAREN:
                self.fail("Nested function declarations are not supported", [])
            self.fail("'void' cannot be used as a variable type", [TT.INT, TT.FLOAT])
        if t.type == TT.RETURN:
            return self.parse_return()
        if t.type == TT.IDENT:
            nxt = self.peek(1)
            if nxt.type == TT.ASSIGN:
                return self.parse_assign()
            if nxt.type == TT.LPAREN:
                return self.parse_call_stmt()
            if nxt.type == TT.IDENT:
                self.fail(f"Unknown type '{t.lexeme}' (supported types: int, float, void)", [], token=t)
            self.fail(f"Expected '=' or '(' after identifier '{t.lexeme}'",
                      [TT.ASSIGN, TT.LPAREN], token=nxt)
        self.fail("Invalid statement", [TT.INT, TT.FLOAT, TT.RETURN, TT.IDENT, TT.RBRACE])

    def parse_var_decl(self) -> ast.VarDecl:
        typ = self.advance()
        name = self.expect(TT.IDENT, "Expected a variable name")
        if self.cur.type != TT.ASSIGN:
            self.fail("Expected '=' after variable name (or '(' to declare a function)",
                      [TT.ASSIGN, TT.LPAREN])
        self.advance()
        init = self.parse_expr()
        self.expect_semi()
        return ast.VarDecl(typ.lexeme, name.lexeme, init, typ.line, typ.col)

    def parse_assign(self) -> ast.Assign:
        name = self.advance()
        self.advance()  # '='
        value = self.parse_expr()
        self.expect_semi()
        return ast.Assign(name.lexeme, value, name.line, name.col)

    def parse_return(self) -> ast.Return:
        kw = self.advance()
        value = self.parse_expr()
        self.expect_semi()
        return ast.Return(value, kw.line, kw.col)

    def parse_call_stmt(self) -> ast.CallStmt:
        call = self.parse_call()
        self.expect_semi()
        return ast.CallStmt(call, call.line, call.col)

    # ------------------------------------------------------------------
    # expressions (this is where nesting happens)
    # ------------------------------------------------------------------
    def parse_expr(self):
        left = self.parse_term()
        while self.cur.type == TT.PLUS:
            op = self.advance()
            right = self.parse_term()
            left = ast.BinOp("+", left, right, op.line, op.col)
        return left

    def parse_term(self):
        left = self.parse_factor()
        while self.cur.type == TT.STAR:
            op = self.advance()
            right = self.parse_factor()
            left = ast.BinOp("*", left, right, op.line, op.col)
        return left

    def parse_factor(self):
        t = self.cur
        if t.type == TT.NUM:
            self.advance()
            return ast.Num(t.lexeme, t.line, t.col)
        if t.type == TT.IDENT:
            if self.peek(1).type == TT.LPAREN:
                return self.parse_call()      # <-- recursion into a nested call
            self.advance()
            return ast.Var(t.lexeme, t.line, t.col)
        if t.type == TT.LPAREN:
            self.advance()
            inner = self.parse_expr()
            self.expect(TT.RPAREN, "Missing closing parenthesis ')' in expression")
            return inner
        if t.type == TT.COMMA:
            self.fail("Unexpected comma: an argument is missing before it", [])
        if self.tokens[self.pos - 1].type == TT.COMMA:
            self.fail("Extra comma: an argument is missing after ','", [])
        self.fail("Expected an expression", [TT.IDENT, TT.NUM, TT.LPAREN])

    def parse_call(self) -> ast.Call:
        name = self.expect(TT.IDENT, "Expected a function name")
        self.expect(TT.LPAREN, f"Expected '(' after function name '{name.lexeme}'")
        args = self.parse_arg_list()
        if self.cur.type != TT.RPAREN:
            if self.cur.type in STARTS_EXPR:
                msg = f"Missing comma between arguments in call to '{name.lexeme}'"
            else:
                msg = f"Missing closing parenthesis ')' in call to '{name.lexeme}'"
            self.fail(msg, [TT.COMMA, TT.RPAREN])
        self.advance()
        return ast.Call(name.lexeme, args, name.line, name.col)

    def parse_arg_list(self) -> List[ast.Expr]:
        """ArgList -> Expr (',' Expr)* | epsilon  (stops before ')')."""
        args: List[ast.Expr] = []
        if self.cur.type == TT.RPAREN:
            return args
        args.append(self.parse_expr())
        while self.cur.type == TT.COMMA:
            self.advance()
            args.append(self.parse_expr())
        return args
