# Nested Function Calls Syntax Checker (Python 3)

A lexer + recursive-descent parser + semantic checker for a small C-like language
with function declarations, nested function calls and argument validation.
Pure standard library, no dependencies. Tested with Python 3.8+.

## Project layout

```
nestedFunctionCallsSyntaxChecker/
├── main.py                  command-line interface
├── checker/
│   ├── __init__.py          check_source(): runs lexer -> parser -> semantic stage
│   ├── tokens.py            token types, keywords, symbols
│   ├── lexer.py             source text -> tokens (with line/column)
│   ├── parser.py            recursive-descent parser -> AST (syntax stage)
│   ├── ast_nodes.py         AST node classes
│   ├── symbols.py           function symbol + variable scope tables
│   ├── semantic.py          argument count/type checks, return types (semantic stage)
│   ├── errors.py            CheckerError + diagnostic formatting
│   └── tree.py              optional AST / call-tree printer
├── tests/test_checker.py    59 table cases + 3 CLI/tree/depth tests (62 checks total)
└── examples/                sample programs
```

## Run

```
python main.py examples/valid_program.src            # check a file
python main.py examples/valid_program.src --tree     # also print the call tree
python main.py examples/invalid_missing_paren.src    # shows a syntax error
python main.py --syntax-only examples/semantic_errors.src
echo "g(f(5));" | python main.py                     # standard input
```
Exit code is 0 for valid programs and 1 otherwise.

## Test

```
python tests/test_checker.py                     # pass/fail table
python -m unittest discover -s tests -v          # standard unittest
```

## Grammar

### Original grammar from the PDF (kept for comparison)
```
Program      -> FunctionDecl FunctionCall
FunctionDecl -> ReturnType FunctionName '(' ParamList ')' Block
ReturnType   -> 'int' | 'float' | 'void'
ParamList    -> Param | Param ',' ParamList | ε
Param        -> Type 'var'
Type         -> 'int' | 'float'
Block        -> '{' StmtList '}'
StmtList     -> Stmt | Stmt StmtList
Stmt         -> Assign | FunctionCall
Assign       -> 'var' '=' Expr ';'
Expr         -> 'var' | 'num' | FunctionCall
FunctionCall -> FunctionName '(' ArgList ')' ';'
ArgList      -> Expr | Expr ',' ArgList | ε
FunctionName -> 'var'
```

### Corrected grammar implemented here
```
Program      -> TopLevel*
TopLevel     -> FunctionDecl | VarDecl | CallStmt
FunctionDecl -> ReturnType IDENT '(' ParamList ')' Block
ParamList    -> Param (',' Param)* | ε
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
ArgList      -> Expr (',' Expr)* | ε
```
(`ReturnType`, `Type`, `FunctionName` unchanged; `IDENT` = the PDF's `var`, `NUM` = `num`.)

Changes, each fixing an inconsistency between the PDF's grammar and its own example:
multiple top-level items; `;` moved out of `FunctionCall` into `CallStmt`; `return`;
`+`/`*` expressions; typed declarations such as `int result = h(5);`.
Two choices not forced by the PDF: empty function bodies are allowed, and
parenthesized expressions `( Expr )` are accepted. Both are easy to remove.

## Semantic rules (strict, no implicit conversions)

The PDF does not define any type-conversion rules, so none are invented:
`int` and `float` never convert implicitly. Functions must be declared before
they are called (a function may call itself). Argument count and types must
match exactly, `void` calls cannot be used inside expressions, return values
must match the return type, and both operands of `+`/`*` must have the same type.

## Known limitations

* Syntax errors stop at the first one (no error recovery); semantic errors are all reported.
* No check that a non-void function returns on every path.
* Numbers containing '.' are `float`, otherwise `int`; no exponents or negative literals (no unary minus in the PDF). Malformed literals such as `12.` or `12abc` are rejected as lexical errors.
* No comments, strings, `if`/`while`, or nested function declarations.
* Deeply nested calls are bounded by Python's recursion limit (~160 call levels under the default limit of 1000, since each nested call uses 6 parser frames); exceeding it reports a controlled `Maximum nesting depth exceeded` error rather than crashing.
* On consoles that cannot encode Unicode box-drawing characters (such as Windows `cp1252`), `--tree` automatically falls back to ASCII connectors (`|--`, `` `-- ``).
* Calls are checked syntactically and semantically only; nothing is ever executed.
