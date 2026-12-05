"""Command-line interface.

    python main.py program.src            check a file
    python main.py program.src --tree     also print the AST / call tree
    python main.py --syntax-only file     skip the semantic stage
    python main.py --gui [file]           launch the Tkinter desktop GUI
    cat program.src | python main.py      read standard input
"""
import argparse
import sys

from checker import check_source
from checker.tree import format_tree


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Nested Function Calls Syntax Checker")
    ap.add_argument("file", nargs="?", help="source file (default: standard input)")
    ap.add_argument("--tree", action="store_true", help="print the AST when the program is valid")
    ap.add_argument("--syntax-only", action="store_true", help="skip semantic validation")
    ap.add_argument("--gui", action="store_true", help="launch the graphical user interface")
    args = ap.parse_args(argv)

    if args.gui:
        from gui import launch_gui
        return launch_gui(args.file)

    try:
        if args.file:
            with open(args.file, encoding="utf-8") as fh:
                source = fh.read()
        else:
            source = sys.stdin.read()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"Error reading input: {exc}", file=sys.stderr)
        return 1

    program, errors = check_source(source, syntax_only=args.syntax_only)

    if errors:
        print("\n\n".join(e.format() for e in errors))
        return 1

    if args.tree:
        tree_text = format_tree(program)
        encoding = sys.stdout.encoding or "utf-8"
        try:
            tree_text.encode(encoding)
        except (UnicodeEncodeError, LookupError):
            tree_text = format_tree(program, ascii_only=True)
        print(tree_text)
        print()
    scope = "syntax only" if args.syntax_only else "syntax and semantics"
    print(f"Result: VALID ({scope})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
