"""Test suite. Run either way:

    python -m unittest discover -s tests -v     (standard unittest output)
    python tests/test_checker.py                (readable pass/fail table)

Each case: (name, source, kind, details)
  kind    : 'valid' | 'lexical' | 'syntax' | 'semantic'
  details : for lexical/syntax -> (line, col) the error must be reported at
            for semantic       -> (number_of_errors, substring_of_first_error)
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import main as cli  # noqa: E402
from checker import check_source  # noqa: E402
from checker.tree import format_tree  # noqa: E402

DECLS = (
    "int f(int a) { return a + 1; }\n"
    "int g(int a) { return a * 2; }\n"
    "int add(int a, int b) { return a + b; }\n"
)

PDF_EXAMPLE = """int f(int a) {
    return a + 1;
}
int g(int b) {
    return f(b) * 2;
}
int h(int c) {
    return g(f(c));
}
int result = h(5);
"""

DEEP_VALID = DECLS + "int r = " + ("f(" * 25) + "5" + (")" * 25) + ";"

CASES = [
    # ---------------- valid ----------------
    ("PDF example program", PDF_EXAMPLE, "valid", None),
    ("empty program", "", "valid", None),
    ("whitespace only", "   \n\t\r\n  ", "valid", None),
    ("function with no parameters", "void f() { }", "valid", None),
    ("function with two parameters", "int add(int a, int b) { return a + b; }", "valid", None),
    ("simple call statement", DECLS + "f(5);", "valid", None),
    ("call with multiple arguments", DECLS + "add(2, 3);", "valid", None),
    ("three-level nesting", DECLS + "int r = g(f(g(5)));", "valid", None),
    ("deeply nested calls (25 levels)", DEEP_VALID, "valid", None),
    ("nested call in argument list", DECLS + "int r = add(2, add(3, g(4)));", "valid", None),
    ("nested call with variables", DECLS + "int k(int a) { int t = f(a); return add(t, g(a)); }", "valid", None),
    ("arithmetic precedence", DECLS + "int r = f(1) + g(2) * 3;", "valid", None),
    ("parenthesized expression", "int r = (1 + 2) * 3;", "valid", None),
    ("float function", "float half(float x) { return x * 0.5; }\nfloat y = half(3.0);", "valid", None),
    ("local assignment", "int m(int a) { int t = 1; t = t + a; return t; }", "valid", None),
    ("global visible in function", "int base = 10;\nint addb(int a) { return a + base; }", "valid", None),
    ("recursive call (not executed)", "int fact(int n) { return n * fact(n); }", "valid", None),
    ("void call statement w/ nested arg", DECLS + "void p(int a) { }\np(g(f(5)));", "valid", None),

    # ---------------- lexical ----------------
    ("illegal character '@'", "int x = 5 @ 3;", "lexical", (1, 11)),
    ("malformed number '123abc'", "int x = 123abc;", "lexical", (1, 9)),
    ("malformed number trailing dot '12.'", "float x = 12.;", "lexical", (1, 11)),
    ("malformed number multiple dots '1.2.3'", "float x = 1.2.3;", "lexical", (1, 11)),

    # ---------------- syntax ----------------
    ("missing closing paren (nested call)", "calculate(add(2, multiply(3, 4);", "syntax", (1, 32)),
    ("incomplete nested call at EOF", "g(f(5)", "syntax", (1, 7)),
    ("missing closing paren in declaration", "int f(int a { }", "syntax", (1, 13)),
    ("missing semicolon", "void f() {\n  x = 1\n}", "syntax", (3, 1)),
    ("extra comma (trailing)", "f(1,);", "syntax", (1, 5)),
    ("extra comma (leading)", "f(,1);", "syntax", (1, 3)),
    ("missing comma between arguments", "f(1 2);", "syntax", (1, 5)),
    ("extra closing parenthesis", "f(1));", "syntax", (1, 5)),
    ("missing opening paren in call", "f 1);", "syntax", (1, 3)),
    ("missing opening paren in declaration", "int f int a) { }", "syntax", (1, 7)),
    ("unsupported data type", "double f() { }", "syntax", (1, 1)),
    ("void parameter", "void f(void a) { }", "syntax", (1, 8)),
    ("void variable", "void x = 1;", "syntax", (1, 1)),
    ("return without value", "int f() { return; }", "syntax", (1, 17)),
    ("missing closing brace", "int f() {\n x = 1;\n", "syntax", (3, 1)),
    ("assignment at top level", "x = 5;", "syntax", (1, 3)),
    ("nested function declaration", "int f() { int g() { } }", "syntax", (1, 11)),
    ("nested void function declaration", "int f() { void g() { } }", "syntax", (1, 11)),

    # ---------------- semantic ----------------
    ("undefined function", DECLS + "int r = zzz(1);", "semantic", (1, "undeclared function")),
    ("too many arguments", DECLS + "int r = f(1, 2);", "semantic", (1, "expects 1 argument")),
    ("too few arguments", DECLS + "int r = add(1);", "semantic", (1, "expects 2 argument")),
    ("incompatible argument type", DECLS + "float x = 1.5;\nint r = f(x);", "semantic", (1, "expected 'int' but got 'float'")),
    ("deeply nested wrong type", DECLS + "float half(float x) { return x * 0.5; }\nint r = f(half(2.0));", "semantic", (1, "expected 'int' but got 'float'")),
    ("void result used in nested call", DECLS + "void p(int a) { }\nint r = f(p(1));", "semantic", (1, "cannot be used in an expression")),
    ("return type mismatch", "int bad(float x) { return x; }", "semantic", (1, "Return type mismatch")),
    ("void function returns value", "void bad() { return 1; }", "semantic", (1, "cannot return a value")),
    ("undeclared variable", "int bad() { return q; }", "semantic", (1, "undeclared variable")),
    ("duplicate function", "int f(int a) { return a; }\nint f(int b) { return b; }", "semantic", (1, "already declared")),
    ("duplicate parameter", "int f(int a, float a) { return a; }", "semantic", (1, "Duplicate parameter")),
    ("redeclared variable", "int bad() { int a = 1; int a = 2; return a; }", "semantic", (1, "already declared")),
    ("redeclared variable preserves type", "int bad() { int a = 1; float a = 2.0; return a; }", "semantic", (1, "already declared")),
    ("duplicate global variable", "int x = 1;\nint x = 2;", "semantic", (1, "already declared")),
    ("assignment type mismatch", "int f() { int x = 1; x = 1.5; return x; }", "semantic", (1, "Type mismatch: cannot assign")),
    ("assignment to undeclared variable", "int f() { x = 1; return 0; }", "semantic", (1, "Assignment to undeclared variable")),
    ("call before declaration", "int r = later(1);\nint later(int a) { return a; }", "semantic", (1, "undeclared function")),
    ("mixed int/float arithmetic", "float x = 1.5;\nint r = 1 + x;", "semantic", (1, "Type mismatch in '+'")),
    ("two errors reported together", DECLS + "int r = f(1, 2);\nint s = nope(3);", "semantic", (2, "expects 1 argument")),
]


def evaluate(source):
    """Return (kind, errors) as produced by the real implementation."""
    _, errors = check_source(source)
    if not errors:
        return "valid", errors
    cat = errors[0].category
    kind = {"LEXICAL ERROR": "lexical", "SYNTAX ERROR": "syntax", "SEMANTIC ERROR": "semantic"}[cat]
    return kind, errors


def verdict(kind_expected, details, source):
    """Return (passed, actual_description)."""
    kind, errors = evaluate(source)
    if kind != kind_expected:
        return False, kind if kind == "valid" else f"{kind} at {errors[0].line}:{errors[0].col}"
    if kind == "valid":
        return True, "valid"
    if kind in ("lexical", "syntax"):
        pos = (errors[0].line, errors[0].col)
        return pos == details, f"{kind} at {pos[0]}:{pos[1]}"
    count, fragment = details
    ok = len(errors) == count and fragment in errors[0].message
    return ok, f"{len(errors)} semantic error(s): {errors[0].message}"


class CheckerTests(unittest.TestCase):
    def test_all_cases(self):
        for name, source, kind, details in CASES:
            with self.subTest(name):
                ok, actual = verdict(kind, details, source)
                self.assertTrue(ok, f"{name}: expected {kind} {details}, got {actual}")

    def test_extreme_nesting_controlled_error(self):
        source = DECLS + "int r = " + ("f(" * 250) + "5" + (")" * 250) + ";"
        program, errors = check_source(source)
        self.assertIsNone(program)
        self.assertEqual(len(errors), 1)
        self.assertIn("Maximum nesting depth exceeded", errors[0].message)

    def test_tree_formatting_unicode_and_ascii(self):
        program, errors = check_source(PDF_EXAMPLE)
        self.assertEqual(errors, [])
        unicode_tree = format_tree(program)
        ascii_tree = format_tree(program, ascii_only=True)
        self.assertIn("Call g", unicode_tree)
        self.assertIn("Call f", unicode_tree)
        self.assertIn("├──", unicode_tree)
        self.assertIn("|--", ascii_tree)
        ascii_tree.encode("ascii")

    def test_cli_modes_and_exit_codes(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        valid_file = os.path.join(repo_root, "examples", "valid_program.src")
        invalid_file = os.path.join(repo_root, "examples", "invalid_missing_paren.src")
        semantic_file = os.path.join(repo_root, "examples", "semantic_errors.src")

        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main([valid_file, "--tree"])
        self.assertEqual(rc, 0)
        self.assertIn("Result: VALID (syntax and semantics)", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main([invalid_file])
        self.assertEqual(rc, 1)
        self.assertIn("SYNTAX ERROR", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main(["--syntax-only", semantic_file])
        self.assertEqual(rc, 0)
        self.assertIn("Result: VALID (syntax only)", out.getvalue())

        out = io.StringIO()
        with patch.object(sys, "stdin", io.StringIO("g(f(5));")), redirect_stdout(out):
            rc = cli.main([])
        self.assertEqual(rc, 1)
        self.assertIn("SEMANTIC ERROR", out.getvalue())

        err = io.StringIO()
        with redirect_stderr(err):
            rc = cli.main([os.path.join(repo_root, "examples", "missing_file.src")])
        self.assertEqual(rc, 1)
        self.assertIn("Error reading input", err.getvalue())


def report() -> int:
    print(f"{'#':>2}  {'STATUS':6}  {'TEST':40} {'EXPECTED':22} ACTUAL")
    failed = 0
    for i, (name, source, kind, details) in enumerate(CASES, 1):
        ok, actual = verdict(kind, details, source)
        failed += not ok
        exp = kind if details is None else f"{kind} {details}"
        print(f"{i:>2}  {'PASS' if ok else 'FAIL':6}  {name:40} {exp:22} {actual}")
    print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(report())
