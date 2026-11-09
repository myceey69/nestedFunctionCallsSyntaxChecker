"""Error type shared by the lexer, parser and semantic checker."""
from typing import Optional

LEXICAL = "LEXICAL ERROR"
SYNTAX = "SYNTAX ERROR"
SEMANTIC = "SEMANTIC ERROR"


class CheckerError(Exception):
    """A single diagnostic with a real source position."""

    def __init__(self, category: str, message: str, line: int, col: int,
                 expected: Optional[str] = None, found: Optional[str] = None):
        super().__init__(message)
        self.category = category
        self.message = message
        self.line = line
        self.col = col
        self.expected = expected
        self.found = found

    def format(self) -> str:
        lines = [self.category, "", f"Line: {self.line}", f"Column: {self.col}", "",
                 f"Error: {self.message}"]
        if self.expected:
            lines.append(f"Expected: {self.expected}")
        if self.found:
            lines.append(f"Found: {self.found}")
        result = "SEMANTIC ERROR" if self.category == SEMANTIC else "INVALID SYNTAX"
        lines += ["", f"Result: {result}"]
        return "\n".join(lines)
