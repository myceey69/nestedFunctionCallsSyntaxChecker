"""Lexical analysis: source text -> list of tokens with line/column info."""
from typing import List

from .errors import CheckerError, LEXICAL
from .tokens import KEYWORDS, SYMBOLS, TT, Token


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    i, n = 0, len(source)
    line, col = 1, 1

    while i < n:
        ch = source[i]

        # --- whitespace ---------------------------------------------------
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue
        if ch in " \t\r":
            i += 1
            col += 1
            continue

        start_col = col

        # --- identifiers and keywords ('var', int, float, void, return) ---
        if ch.isascii() and (ch.isalpha() or ch == "_"):
            j = i
            while j < n and source[j].isascii() and (source[j].isalnum() or source[j] == "_"):
                j += 1
            lexeme = source[i:j]
            tokens.append(Token(KEYWORDS.get(lexeme, TT.IDENT), lexeme, line, start_col))

        # --- numbers ('num'): 123 or 12.5 ---------------------------------
        elif ch.isascii() and ch.isdigit():
            j = i
            while j < n and source[j].isascii() and source[j].isdigit():
                j += 1
            if j + 1 < n and source[j] == "." and source[j + 1].isascii() and source[j + 1].isdigit():
                j += 1
                while j < n and source[j].isascii() and source[j].isdigit():
                    j += 1
            if j < n and (source[j] == "." or (source[j].isascii() and (source[j].isalpha() or source[j] == "_"))):
                while j < n and (source[j] == "." or (source[j].isascii() and (source[j].isalnum() or source[j] == "_"))):
                    j += 1
                bad = source[i:j]
                raise CheckerError(LEXICAL, f"Malformed number literal '{bad}'",
                                   line, start_col, found=repr(bad))
            tokens.append(Token(TT.NUM, source[i:j], line, start_col))

        # --- single-character symbols -------------------------------------
        elif ch in SYMBOLS:
            j = i + 1
            tokens.append(Token(SYMBOLS[ch], ch, line, start_col))

        else:
            raise CheckerError(LEXICAL, f"Unexpected character {ch!r}", line, col,
                               found=repr(ch))

        col += j - i
        i = j

    tokens.append(Token(TT.EOF, "", line, col))
    return tokens
