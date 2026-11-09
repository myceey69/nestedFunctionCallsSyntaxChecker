"""Token definitions for the Nested Function Calls Syntax Checker."""
from dataclasses import dataclass
from enum import Enum, auto


class TT(Enum):
    """Token types (the terminals of the grammar)."""
    # keywords
    INT = auto()
    FLOAT = auto()
    VOID = auto()
    RETURN = auto()
    # lexical categories from the PDF: 'var' and 'num'
    IDENT = auto()   # 'var' (also used for FunctionName)
    NUM = auto()     # 'num'
    # punctuation / operators
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    COMMA = auto()
    SEMI = auto()
    ASSIGN = auto()
    PLUS = auto()
    STAR = auto()
    EOF = auto()


KEYWORDS = {
    "int": TT.INT,
    "float": TT.FLOAT,
    "void": TT.VOID,
    "return": TT.RETURN,
}

SYMBOLS = {
    "(": TT.LPAREN, ")": TT.RPAREN,
    "{": TT.LBRACE, "}": TT.RBRACE,
    ",": TT.COMMA, ";": TT.SEMI,
    "=": TT.ASSIGN, "+": TT.PLUS, "*": TT.STAR,
}

# Human-readable names used in error messages.
DISPLAY = {
    TT.INT: "'int'", TT.FLOAT: "'float'", TT.VOID: "'void'", TT.RETURN: "'return'",
    TT.IDENT: "identifier", TT.NUM: "number",
    TT.LPAREN: "'('", TT.RPAREN: "')'", TT.LBRACE: "'{'", TT.RBRACE: "'}'",
    TT.COMMA: "','", TT.SEMI: "';'", TT.ASSIGN: "'='",
    TT.PLUS: "'+'", TT.STAR: "'*'", TT.EOF: "end of input",
}


@dataclass(frozen=True)
class Token:
    type: TT
    lexeme: str
    line: int
    col: int

    def describe(self) -> str:
        """Text for the 'Found:' line of a diagnostic."""
        if self.type in (TT.IDENT, TT.NUM):
            return f"{DISPLAY[self.type]} '{self.lexeme}'"
        return DISPLAY[self.type]
