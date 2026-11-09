"""Nested Function Calls Syntax Checker."""
from typing import List, Optional, Tuple

from .ast_nodes import Program
from .errors import CheckerError
from .lexer import tokenize
from .parser import Parser
from .semantic import SemanticChecker


def check_source(source: str, syntax_only: bool = False) -> Tuple[Optional[Program], List[CheckerError]]:
    """Run lexer -> parser -> semantic checker.

    Syntax/lexical errors stop at the first one (no error recovery) and the
    semantic stage is skipped. Semantic errors are all collected.
    """
    try:
        program = Parser(tokenize(source)).parse_program()
    except CheckerError as err:
        return None, [err]
    if syntax_only:
        return program, []
    return program, SemanticChecker().check(program)
