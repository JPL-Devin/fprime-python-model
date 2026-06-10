"""FPP lexer that tokenizes source into tokens, preserving comments."""

from dataclasses import dataclass
from enum import Enum, auto
from typing import List


class TokenKind(Enum):
    # Literals
    LITERAL_INT = auto()
    LITERAL_FLOAT = auto()
    LITERAL_STRING = auto()

    # Identifier
    IDENTIFIER = auto()

    # Annotations and comments
    PRE_ANNOTATION = auto()   # @ ...
    POST_ANNOTATION = auto()  # @< ...
    COMMENT = auto()          # # ...

    # Symbols
    LPAREN = auto()     # (
    RPAREN = auto()     # )
    LBRACE = auto()     # {
    RBRACE = auto()     # }
    LBRACKET = auto()   # [
    RBRACKET = auto()   # ]
    COLON = auto()      # :
    SEMI = auto()       # ;
    COMMA = auto()      # ,
    DOT = auto()        # .
    EQUALS = auto()     # =
    PLUS = auto()       # +
    MINUS = auto()      # -
    STAR = auto()       # *
    SLASH = auto()      # /
    RARROW = auto()     # ->
    BACKSLASH = auto()  # \ (line continuation)

    # Structural
    EOL = auto()        # end of line (newline)
    EOF = auto()        # end of file

    # Keywords (all FPP reserved words)
    KW_ACTION = auto()
    KW_ACTIVE = auto()
    KW_ACTIVITY = auto()
    KW_ALWAYS = auto()
    KW_ARRAY = auto()
    KW_ASSERT = auto()
    KW_ASYNC = auto()
    KW_AT = auto()
    KW_BASE = auto()
    KW_BLOCK = auto()
    KW_BOOL = auto()
    KW_CHANGE = auto()
    KW_CHOICE = auto()
    KW_COMMAND = auto()
    KW_COMPONENT = auto()
    KW_CONNECTIONS = auto()
    KW_CONSTANT = auto()
    KW_CONTAINER = auto()
    KW_CPU = auto()
    KW_DEFAULT = auto()
    KW_DIAGNOSTIC = auto()
    KW_DICTIONARY = auto()
    KW_DO = auto()
    KW_DROP = auto()
    KW_ELSE = auto()
    KW_ENTER = auto()
    KW_ENTRY = auto()
    KW_ENUM = auto()
    KW_EVENT = auto()
    KW_EVERY = auto()
    KW_EXIT = auto()
    KW_EXTERNAL = auto()
    KW_F32 = auto()
    KW_F64 = auto()
    KW_FALSE = auto()
    KW_FATAL = auto()
    KW_FORMAT = auto()
    KW_GET = auto()
    KW_GROUP = auto()
    KW_GUARD = auto()
    KW_GUARDED = auto()
    KW_HEALTH = auto()
    KW_HIGH = auto()
    KW_HOOK = auto()
    KW_I8 = auto()
    KW_I16 = auto()
    KW_I32 = auto()
    KW_I64 = auto()
    KW_ID = auto()
    KW_IF = auto()
    KW_IMPLEMENTS = auto()
    KW_IMPORT = auto()
    KW_INCLUDE = auto()
    KW_INITIAL = auto()
    KW_INPUT = auto()
    KW_INSTANCE = auto()
    KW_INTERFACE = auto()
    KW_INTERNAL = auto()
    KW_LOCATE = auto()
    KW_LOW = auto()
    KW_MACHINE = auto()
    KW_MATCH = auto()
    KW_MODULE = auto()
    KW_OMIT = auto()
    KW_ON = auto()
    KW_OPCODE = auto()
    KW_ORANGE = auto()
    KW_OUTPUT = auto()
    KW_PACKET = auto()
    KW_PACKETS = auto()
    KW_PARAM = auto()
    KW_PASSIVE = auto()
    KW_PHASE = auto()
    KW_PORT = auto()
    KW_PRIORITY = auto()
    KW_PRODUCT = auto()
    KW_QUEUE = auto()
    KW_QUEUED = auto()
    KW_RECORD = auto()
    KW_RECV = auto()
    KW_RED = auto()
    KW_REF = auto()
    KW_REG = auto()
    KW_REQUEST = auto()
    KW_RESP = auto()
    KW_SAVE = auto()
    KW_SEND = auto()
    KW_SERIAL = auto()
    KW_SET = auto()
    KW_SEVERITY = auto()
    KW_SIGNAL = auto()
    KW_SIZE = auto()
    KW_SIZEOF = auto()
    KW_STACK = auto()
    KW_STATE = auto()
    KW_STRING = auto()
    KW_STRUCT = auto()
    KW_SYNC = auto()
    KW_TELEMETRY = auto()
    KW_TEXT = auto()
    KW_THROTTLE = auto()
    KW_TIME = auto()
    KW_TOPOLOGY = auto()
    KW_TRUE = auto()
    KW_TYPE = auto()
    KW_U8 = auto()
    KW_U16 = auto()
    KW_U32 = auto()
    KW_U64 = auto()
    KW_UNMATCHED = auto()
    KW_UPDATE = auto()
    KW_WARNING = auto()
    KW_WITH = auto()
    KW_YELLOW = auto()


KEYWORDS = {
    "action": TokenKind.KW_ACTION,
    "active": TokenKind.KW_ACTIVE,
    "activity": TokenKind.KW_ACTIVITY,
    "always": TokenKind.KW_ALWAYS,
    "array": TokenKind.KW_ARRAY,
    "assert": TokenKind.KW_ASSERT,
    "async": TokenKind.KW_ASYNC,
    "at": TokenKind.KW_AT,
    "base": TokenKind.KW_BASE,
    "block": TokenKind.KW_BLOCK,
    "bool": TokenKind.KW_BOOL,
    "change": TokenKind.KW_CHANGE,
    "choice": TokenKind.KW_CHOICE,
    "command": TokenKind.KW_COMMAND,
    "component": TokenKind.KW_COMPONENT,
    "connections": TokenKind.KW_CONNECTIONS,
    "constant": TokenKind.KW_CONSTANT,
    "container": TokenKind.KW_CONTAINER,
    "cpu": TokenKind.KW_CPU,
    "default": TokenKind.KW_DEFAULT,
    "diagnostic": TokenKind.KW_DIAGNOSTIC,
    "dictionary": TokenKind.KW_DICTIONARY,
    "do": TokenKind.KW_DO,
    "drop": TokenKind.KW_DROP,
    "else": TokenKind.KW_ELSE,
    "enter": TokenKind.KW_ENTER,
    "entry": TokenKind.KW_ENTRY,
    "enum": TokenKind.KW_ENUM,
    "event": TokenKind.KW_EVENT,
    "every": TokenKind.KW_EVERY,
    "exit": TokenKind.KW_EXIT,
    "external": TokenKind.KW_EXTERNAL,
    "F32": TokenKind.KW_F32,
    "F64": TokenKind.KW_F64,
    "false": TokenKind.KW_FALSE,
    "fatal": TokenKind.KW_FATAL,
    "format": TokenKind.KW_FORMAT,
    "get": TokenKind.KW_GET,
    "group": TokenKind.KW_GROUP,
    "guard": TokenKind.KW_GUARD,
    "guarded": TokenKind.KW_GUARDED,
    "health": TokenKind.KW_HEALTH,
    "high": TokenKind.KW_HIGH,
    "hook": TokenKind.KW_HOOK,
    "I8": TokenKind.KW_I8,
    "I16": TokenKind.KW_I16,
    "I32": TokenKind.KW_I32,
    "I64": TokenKind.KW_I64,
    "id": TokenKind.KW_ID,
    "if": TokenKind.KW_IF,
    "implements": TokenKind.KW_IMPLEMENTS,
    "import": TokenKind.KW_IMPORT,
    "include": TokenKind.KW_INCLUDE,
    "initial": TokenKind.KW_INITIAL,
    "input": TokenKind.KW_INPUT,
    "instance": TokenKind.KW_INSTANCE,
    "interface": TokenKind.KW_INTERFACE,
    "internal": TokenKind.KW_INTERNAL,
    "locate": TokenKind.KW_LOCATE,
    "low": TokenKind.KW_LOW,
    "machine": TokenKind.KW_MACHINE,
    "match": TokenKind.KW_MATCH,
    "module": TokenKind.KW_MODULE,
    "omit": TokenKind.KW_OMIT,
    "on": TokenKind.KW_ON,
    "opcode": TokenKind.KW_OPCODE,
    "orange": TokenKind.KW_ORANGE,
    "output": TokenKind.KW_OUTPUT,
    "packet": TokenKind.KW_PACKET,
    "packets": TokenKind.KW_PACKETS,
    "param": TokenKind.KW_PARAM,
    "passive": TokenKind.KW_PASSIVE,
    "phase": TokenKind.KW_PHASE,
    "port": TokenKind.KW_PORT,
    "priority": TokenKind.KW_PRIORITY,
    "product": TokenKind.KW_PRODUCT,
    "queue": TokenKind.KW_QUEUE,
    "queued": TokenKind.KW_QUEUED,
    "record": TokenKind.KW_RECORD,
    "recv": TokenKind.KW_RECV,
    "red": TokenKind.KW_RED,
    "ref": TokenKind.KW_REF,
    "reg": TokenKind.KW_REG,
    "request": TokenKind.KW_REQUEST,
    "resp": TokenKind.KW_RESP,
    "save": TokenKind.KW_SAVE,
    "send": TokenKind.KW_SEND,
    "serial": TokenKind.KW_SERIAL,
    "set": TokenKind.KW_SET,
    "severity": TokenKind.KW_SEVERITY,
    "signal": TokenKind.KW_SIGNAL,
    "size": TokenKind.KW_SIZE,
    "sizeof": TokenKind.KW_SIZEOF,
    "stack": TokenKind.KW_STACK,
    "state": TokenKind.KW_STATE,
    "string": TokenKind.KW_STRING,
    "struct": TokenKind.KW_STRUCT,
    "sync": TokenKind.KW_SYNC,
    "telemetry": TokenKind.KW_TELEMETRY,
    "text": TokenKind.KW_TEXT,
    "throttle": TokenKind.KW_THROTTLE,
    "time": TokenKind.KW_TIME,
    "topology": TokenKind.KW_TOPOLOGY,
    "true": TokenKind.KW_TRUE,
    "type": TokenKind.KW_TYPE,
    "U8": TokenKind.KW_U8,
    "U16": TokenKind.KW_U16,
    "U32": TokenKind.KW_U32,
    "U64": TokenKind.KW_U64,
    "unmatched": TokenKind.KW_UNMATCHED,
    "update": TokenKind.KW_UPDATE,
    "warning": TokenKind.KW_WARNING,
    "with": TokenKind.KW_WITH,
    "yellow": TokenKind.KW_YELLOW,
}

# Symbols that suppress following newlines (per FPP spec)
NEWLINE_SUPPRESSORS = {
    TokenKind.LPAREN,
    TokenKind.STAR,
    TokenKind.PLUS,
    TokenKind.COMMA,
    TokenKind.MINUS,
    TokenKind.RARROW,
    TokenKind.SLASH,
    TokenKind.COLON,
    TokenKind.SEMI,
    TokenKind.EQUALS,
    TokenKind.LBRACKET,
    TokenKind.LBRACE,
}


@dataclass
class Token:
    kind: TokenKind
    value: str
    line: int
    col: int

    def is_keyword(self) -> bool:
        return self.kind.name.startswith("KW_")

    def keyword_text(self) -> str:
        assert self.is_keyword()
        return self.value


class LexError(Exception):
    def __init__(self, msg: str, line: int, col: int):
        super().__init__(f"{line}:{col}: {msg}")
        self.line = line
        self.col = col


class Lexer:
    """Tokenize FPP source, preserving comments and annotations."""

    def __init__(self, source: str):
        self._source = source
        self._pos = 0
        self._line = 1
        self._col = 1

    def _peek(self, offset: int = 0) -> str:
        i = self._pos + offset
        if i >= len(self._source):
            return ""
        return self._source[i]

    def _advance(self) -> str:
        ch = self._source[self._pos]
        self._pos += 1
        if ch == "\n":
            self._line += 1
            self._col = 1
        else:
            self._col += 1
        return ch

    def _match(self, expected: str) -> bool:
        if self._pos < len(self._source) and self._source[self._pos] == expected:
            self._advance()
            return True
        return False

    def _at_end(self) -> bool:
        return self._pos >= len(self._source)

    def _skip_spaces(self):
        while not self._at_end() and self._peek() == " ":
            self._advance()

    def _read_to_eol(self) -> str:
        result = []
        while not self._at_end() and self._peek() != "\n" and self._peek() != "\r":
            result.append(self._advance())
        return "".join(result)

    def _read_string(self) -> str:
        assert self._peek() == '"'
        self._advance()  # opening "

        # Check for triple-quoted string
        if self._peek() == '"' and self._peek(1) == '"':
            self._advance()  # second "
            self._advance()  # third "
            return self._read_triple_string()

        result = []
        while not self._at_end():
            ch = self._peek()
            if ch == '"':
                self._advance()
                return "".join(result)
            if ch == '\\':
                self._advance()
                next_ch = self._advance()
                result.append('\\')
                result.append(next_ch)
            elif ch == '\n' or ch == '\r':
                raise LexError("Unterminated string literal", self._line, self._col)
            else:
                result.append(self._advance())
        raise LexError("Unterminated string literal", self._line, self._col)

    def _read_triple_string(self) -> str:
        lines = []
        current_line: List[str] = []
        while not self._at_end():
            if self._peek() == '"' and self._peek(1) == '"' and self._peek(2) == '"':
                self._advance()
                self._advance()
                self._advance()
                lines.append("".join(current_line))
                return '"""\n' + "\n".join(lines) + '"""'
            ch = self._advance()
            if ch == '\n':
                lines.append("".join(current_line))
                current_line = []
            elif ch == '\r':
                if self._peek() == '\n':
                    self._advance()
                lines.append("".join(current_line))
                current_line = []
            else:
                current_line.append(ch)
        raise LexError("Unterminated triple-quoted string", self._line, self._col)

    def _read_number(self) -> Token:
        start_line, start_col = self._line, self._col
        result = []

        # Handle hex literals
        if self._peek() == '0' and self._peek(1) in ('x', 'X'):
            result.append(self._advance())  # 0
            result.append(self._advance())  # x
            while not self._at_end() and (self._peek().isalnum() or self._peek() == '_'):
                result.append(self._advance())
            return Token(TokenKind.LITERAL_INT, "".join(result), start_line, start_col)

        is_float = False
        while not self._at_end() and (self._peek().isdigit() or self._peek() == '_'):
            result.append(self._advance())

        if not self._at_end() and self._peek() == '.' and self._peek(1) != '.':
            is_float = True
            result.append(self._advance())  # .
            while not self._at_end() and (self._peek().isdigit() or self._peek() == '_'):
                result.append(self._advance())

        if not self._at_end() and self._peek() in ('e', 'E'):
            is_float = True
            result.append(self._advance())
            if not self._at_end() and self._peek() in ('+', '-'):
                result.append(self._advance())
            while not self._at_end() and (self._peek().isdigit() or self._peek() == '_'):
                result.append(self._advance())

        kind = TokenKind.LITERAL_FLOAT if is_float else TokenKind.LITERAL_INT
        return Token(kind, "".join(result), start_line, start_col)

    def _read_ident_or_keyword(self) -> Token:
        start_line, start_col = self._line, self._col
        result = []

        # Handle escaped keywords ($identifier)
        escaped = False
        if self._peek() == '$':
            escaped = True
            self._advance()

        while not self._at_end() and (self._peek().isalnum() or self._peek() == '_'):
            result.append(self._advance())

        text = "".join(result)

        if escaped:
            return Token(TokenKind.IDENTIFIER, "$" + text, start_line, start_col)

        kind = KEYWORDS.get(text, TokenKind.IDENTIFIER)
        return Token(kind, text, start_line, start_col)

    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []

        while not self._at_end():
            self._skip_spaces()
            if self._at_end():
                break

            start_line, start_col = self._line, self._col
            ch = self._peek()

            # Newline
            if ch == '\r':
                self._advance()
                if self._peek() == '\n':
                    self._advance()
                tokens.append(Token(TokenKind.EOL, "\n", start_line, start_col))
                continue

            if ch == '\n':
                self._advance()
                tokens.append(Token(TokenKind.EOL, "\n", start_line, start_col))
                continue

            # Line continuation
            if ch == '\\':
                if self._peek(1) == '\n':
                    self._advance()  # backslash
                    self._advance()  # newline
                    continue
                if self._peek(1) == '\r':
                    self._advance()  # backslash
                    self._advance()  # CR
                    if self._peek() == '\n':
                        self._advance()  # LF
                    continue
                # Backslash not followed by newline - treat as token
                self._advance()
                tokens.append(Token(TokenKind.BACKSLASH, "\\", start_line, start_col))
                continue

            # Comments
            if ch == '#':
                text = self._read_to_eol()
                tokens.append(Token(TokenKind.COMMENT, text, start_line, start_col))
                continue

            # Annotations
            if ch == '@':
                self._advance()
                if self._peek() == '<':
                    self._advance()
                    # Skip leading whitespace after @<
                    while not self._at_end() and self._peek() == ' ':
                        self._advance()
                    text = self._read_to_eol()
                    tokens.append(Token(TokenKind.POST_ANNOTATION, text, start_line, start_col))
                else:
                    # Skip leading whitespace after @
                    while not self._at_end() and self._peek() == ' ':
                        self._advance()
                    text = self._read_to_eol()
                    tokens.append(Token(TokenKind.PRE_ANNOTATION, text, start_line, start_col))
                continue

            # Strings
            if ch == '"':
                string_val = self._read_string()
                tokens.append(Token(TokenKind.LITERAL_STRING, string_val, start_line, start_col))
                continue

            # Numbers (including leading dot for floats like .5)
            if ch.isdigit():
                tokens.append(self._read_number())
                continue

            if ch == '.' and self._peek(1).isdigit():
                tokens.append(self._read_number())
                continue

            # Identifiers and keywords
            if ch.isalpha() or ch == '_' or ch == '$':
                tokens.append(self._read_ident_or_keyword())
                continue

            # Two-character symbols
            if ch == '-' and self._peek(1) == '>':
                self._advance()
                self._advance()
                tokens.append(Token(TokenKind.RARROW, "->", start_line, start_col))
                continue

            # Single-character symbols
            symbol_map = {
                '(': TokenKind.LPAREN,
                ')': TokenKind.RPAREN,
                '{': TokenKind.LBRACE,
                '}': TokenKind.RBRACE,
                '[': TokenKind.LBRACKET,
                ']': TokenKind.RBRACKET,
                ':': TokenKind.COLON,
                ';': TokenKind.SEMI,
                ',': TokenKind.COMMA,
                '.': TokenKind.DOT,
                '=': TokenKind.EQUALS,
                '+': TokenKind.PLUS,
                '-': TokenKind.MINUS,
                '*': TokenKind.STAR,
                '/': TokenKind.SLASH,
            }
            if ch in symbol_map:
                self._advance()
                tokens.append(Token(symbol_map[ch], ch, start_line, start_col))
                continue

            # Tab characters
            if ch == '\t':
                self._advance()
                continue

            raise LexError(f"Unexpected character: {ch!r}", start_line, start_col)

        tokens.append(Token(TokenKind.EOF, "", self._line, self._col))
        return tokens


def tokenize(source: str) -> List[Token]:
    return Lexer(source).tokenize()
