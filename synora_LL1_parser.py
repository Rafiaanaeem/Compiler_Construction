
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Iterable, Optional
import sys

EPSILON = "ε"
EOF = "$"
START_SYMBOL = "<program>"

GRAMMAR: dict[str, list[tuple[str, ...]]] = {
    "<program>": [
        ("begin", "<top-level-list>", "finish"),                         # P1
    ],
    "<top-level-list>": [
        ("<top-level-item>", "<top-level-list>"),                        # P2
        (),                                                               # P3
    ],
    "<top-level-item>": [
        ("<statement>",),                                                # P4
        ("<function-definition>",),                                      # P5
    ],
    "<statement>": [
        ("<declaration>",),                                              # P6
        ("<typed-declaration>",),                                        # P7
        ("<assignment>",),                                               # P8
        ("<call-statement>",),                                           # P9
        ("<output>",),                                                   # P10
        ("<input>",),                                                    # P11
        ("<conditional>",),                                              # P12
        ("<while-loop>",),                                               # P13
        ("<repeat-loop>",),                                              # P14
        ("<switch-statement>",),                                         # P15
        ("<return-statement>",),                                         # P16
    ],
    "<statement-list>": [
        ("<statement>", "<statement-list>"),                             # P17
        (),                                                               # P18
    ],
    "<declaration>": [
        ("make", "IDENTIFIER", "=", "<expression>", ";"),                # P19
    ],
    "<typed-declaration>": [
        ("<type>", "IDENTIFIER", "=", "<expression>", ";"),              # P20
    ],
    "<assignment>": [
        ("set", "IDENTIFIER", "=", "<expression>", ";"),                 # P21
    ],
    "<call-statement>": [
        ("IDENTIFIER", "(", "<argument-list>", ")", ";"),                # P22
    ],
    "<output>": [
        ("show", "<expression>", ";"),                                   # P23
    ],
    "<input>": [
        ("ask", "IDENTIFIER", ";"),                                      # P24
    ],
    "<conditional>": [
        ("when", "<expression>", "do", "<statement-list>",
         "<otherwise-part>", "stop"),                                    # P25
    ],
    "<otherwise-part>": [
        ("otherwise", "<statement-list>"),                               # P26
        (),                                                               # P27
    ],
    "<while-loop>": [
        ("while", "<expression>", "do", "<statement-list>", "stop"),     # P28
    ],
    "<repeat-loop>": [
        ("repeat", "<expression>", "times", "<statement-list>", "stop"), # P29
    ],
    "<switch-statement>": [
        ("switch", "<expression>", "<case-list>",
         "<default-part>", "stop"),                                      # P30
    ],
    "<case-list>": [
        ("case", "<literal>", "do", "<statement-list>", "<case-tail>"),  # P31
    ],
    "<case-tail>": [
        ("case", "<literal>", "do", "<statement-list>",
         "<case-tail>"),                                                  # P32
        (),                                                               # P33
    ],
    "<default-part>": [
        ("default", "do", "<statement-list>"),                           # P34
        (),                                                               # P35
    ],
    "<function-definition>": [
        ("define", "<return-type>", "IDENTIFIER", "(",
         "<parameter-list>", ")", "<statement-list>", "stop"),           # P36
    ],
    "<return-type>": [
        ("<type>",),                                                      # P37
        ("void",),                                                        # P38
    ],
    "<parameter-list>": [
        ("<parameter>", "<parameter-tail>"),                             # P39
        (),                                                               # P40
    ],
    "<parameter>": [
        ("<type>", "IDENTIFIER"),                                        # P41
    ],
    "<parameter-tail>": [
        (",", "<parameter>", "<parameter-tail>"),                        # P42
        (),                                                               # P43
    ],
    "<return-statement>": [
        ("give", "<return-value>", ";"),                                 # P44
    ],
    "<return-value>": [
        ("<expression>",),                                               # P45
        (),                                                               # P46
    ],
    "<expression>": [
        ("<or-expression>",),                                             # P47
    ],
    "<or-expression>": [
        ("<and-expression>", "<or-tail>"),                               # P48
    ],
    "<or-tail>": [
        ("or", "<and-expression>", "<or-tail>"),                         # P49
        (),                                                               # P50
    ],
    "<and-expression>": [
        ("<equality-expression>", "<and-tail>"),                         # P51
    ],
    "<and-tail>": [
        ("and", "<equality-expression>", "<and-tail>"),                  # P52
        (),                                                               # P53
    ],
    "<equality-expression>": [
        ("<relational-expression>", "<equality-tail>"),                  # P54
    ],
    "<equality-tail>": [
        ("==", "<relational-expression>"),                               # P55
        ("!=", "<relational-expression>"),                               # P56
        (),                                                               # P57
    ],
    "<relational-expression>": [
        ("<additive-expression>", "<relational-tail>"),                  # P58
    ],
    "<relational-tail>": [
        ("<", "<additive-expression>"),                                  # P59
        ("<=", "<additive-expression>"),                                 # P60
        (">", "<additive-expression>"),                                  # P61
        (">=", "<additive-expression>"),                                 # P62
        (),                                                               # P63
    ],
    "<additive-expression>": [
        ("<multiplicative-expression>", "<additive-tail>"),              # P64
    ],
    "<additive-tail>": [
        ("+", "<multiplicative-expression>", "<additive-tail>"),         # P65
        ("-", "<multiplicative-expression>", "<additive-tail>"),         # P66
        (),                                                               # P67
    ],
    "<multiplicative-expression>": [
        ("<unary-expression>", "<multiplicative-tail>"),                 # P68
    ],
    "<multiplicative-tail>": [
        ("*", "<unary-expression>", "<multiplicative-tail>"),            # P69
        ("/", "<unary-expression>", "<multiplicative-tail>"),            # P70
        ("%", "<unary-expression>", "<multiplicative-tail>"),            # P71
        (),                                                               # P72
    ],
    "<unary-expression>": [
        ("not", "<unary-expression>"),                                    # P73
        ("-", "<unary-expression>"),                                     # P74
        ("<primary>",),                                                  # P75
    ],
    "<primary>": [
        ("<identifier-primary>",),                                       # P76
        ("INTEGER_LITERAL",),                                            # P77
        ("DECIMAL_LITERAL",),                                            # P78
        ("STRING_LITERAL",),                                             # P79
        ("true",),                                                        # P80
        ("false",),                                                       # P81
        ("(", "<expression>", ")"),                                      # P82
        ("<cast-expression>",),                                           # P83
    ],
    "<identifier-primary>": [
        ("IDENTIFIER", "<identifier-suffix>"),                           # P84
    ],
    "<identifier-suffix>": [
        ("(", "<argument-list>", ")"),                                   # P85
        (),                                                               # P86
    ],
    "<argument-list>": [
        ("<expression>", "<argument-tail>"),                             # P87
        (),                                                               # P88
    ],
    "<argument-tail>": [
        (",", "<expression>", "<argument-tail>"),                        # P89
        (),                                                               # P90
    ],
    "<cast-expression>": [
        ("<type>", "(", "<expression>", ")"),                            # P91
    ],
    "<type>": [
        ("whole",),                                                       # P92
        ("decimal",),                                                     # P93
        ("text",),                                                        # P94
        ("flag",),                                                        # P95
    ],
    "<literal>": [
        ("INTEGER_LITERAL",),                                             # P96
        ("DECIMAL_LITERAL",),                                             # P97
        ("STRING_LITERAL",),                                              # P98
        ("true",),                                                        # P99
        ("false",),                                                       # P100
    ],
}

# Calculate the FIRST set for a sequence of grammar symbols.
def first_of_sequence(
    sequence: tuple[str, ...],
    first_sets: dict[str, set[str]],
) -> set[str]:
    if not sequence:
        return {EPSILON}

    result: set[str] = set()

    for symbol in sequence:
        if symbol not in GRAMMAR:  # terminal
            result.add(symbol)
            return result

        result.update(first_sets[symbol] - {EPSILON})

        if EPSILON not in first_sets[symbol]:
            return result

    result.add(EPSILON)
    return result

# Calculate FIRST sets for every non-terminal in the grammar.
def calculate_first_sets() -> dict[str, set[str]]:
    first = {nonterminal: set() for nonterminal in GRAMMAR}

    changed = True
    while changed:
        changed = False

        for nonterminal, productions in GRAMMAR.items():
            for production in productions:
                before = len(first[nonterminal])
                first[nonterminal].update(first_of_sequence(production, first))
                if len(first[nonterminal]) != before:
                    changed = True

    return first

# Calculate FOLLOW sets using the completed FIRST sets.
def calculate_follow_sets(
    first_sets: dict[str, set[str]],
) -> dict[str, set[str]]:
    follow = {nonterminal: set() for nonterminal in GRAMMAR}
    follow[START_SYMBOL].add(EOF)

    changed = True
    while changed:
        changed = False

        for lhs, productions in GRAMMAR.items():
            for production in productions:
                for index, symbol in enumerate(production):
                    if symbol not in GRAMMAR:
                        continue

                    suffix = production[index + 1:]
                    suffix_first = first_of_sequence(suffix, first_sets)

                    before = len(follow[symbol])
                    follow[symbol].update(suffix_first - {EPSILON})

                    if EPSILON in suffix_first:
                        follow[symbol].update(follow[lhs])

                    if len(follow[symbol]) != before:
                        changed = True

    return follow

@dataclass(frozen=True)
class Production:
    number: int
    lhs: str
    rhs: tuple[str, ...]

    # Format this grammar production as a readable production rule.
    def __str__(self) -> str:
        right = " ".join(self.rhs) if self.rhs else EPSILON
        return f"P{self.number}: {self.lhs} -> {right}"

# Convert the grammar into numbered production objects.
def build_production_list() -> list[Production]:
    productions: list[Production] = []
    number = 1

    for lhs, alternatives in GRAMMAR.items():
        for rhs in alternatives:
            productions.append(Production(number, lhs, rhs))
            number += 1

    if number - 1 != 100:
        raise RuntimeError(
            f"Expected 100 grammar productions, but found {number - 1}."
        )

    return productions

PRODUCTIONS = build_production_list()
FIRST = calculate_first_sets()
FOLLOW = calculate_follow_sets(FIRST)

# Build the LL(1) table and detect parsing conflicts.
def build_parsing_table() -> dict[str, dict[str, Production]]:
    table: dict[str, dict[str, Production]] = {
        nonterminal: {} for nonterminal in GRAMMAR
    }

    for production in PRODUCTIONS:
        first_rhs = first_of_sequence(production.rhs, FIRST)

        for terminal in first_rhs - {EPSILON}:
            existing = table[production.lhs].get(terminal)
            if existing is not None:
                raise ValueError(
                    "LL(1) conflict at "
                    f"M[{production.lhs}, {terminal}]: "
                    f"{existing} conflicts with {production}"
                )
            table[production.lhs][terminal] = production

        if EPSILON in first_rhs:
            for terminal in FOLLOW[production.lhs]:
                existing = table[production.lhs].get(terminal)
                if existing is not None:
                    raise ValueError(
                        "LL(1) conflict at "
                        f"M[{production.lhs}, {terminal}]: "
                        f"{existing} conflicts with {production}"
                    )
                table[production.lhs][terminal] = production

    return table

PARSING_TABLE = build_parsing_table()

# Convert a lexer token into the terminal used by the grammar.
def token_to_terminal(token: Any) -> str:
    if isinstance(token, str):
        return token

    token_type = getattr(token, "token_type", None)
    text = getattr(token, "text", None)

    if text is None:
        raise TypeError(
            "Invalid token: expected a string or an object with .text."
        )

    lexeme = str(text)

    if token_type in {
        "IDENTIFIER",
        "INTEGER_LITERAL",
        "DECIMAL_LITERAL",
        "STRING_LITERAL",
    }:
        return token_type

    if token_type == "BOOLEAN_LITERAL":
        return lexeme.lower()

    if token_type == "LOGICAL_OPERATOR":
        return lexeme.lower()

    return lexeme.lower() if lexeme.lower() in {
        "begin", "finish", "make", "set", "show", "ask", "when", "do",
        "otherwise", "stop", "while", "repeat", "times", "switch",
        "case", "default", "define", "void", "whole", "decimal", "text",
        "flag", "give", "or", "and", "not", "true", "false",
    } else lexeme

@dataclass
class ParseResult:
    success: bool
    message: str
    trace: list[str]
    errors: list[str]
    lexical_errors: list[Any] = None

class SyntaxErrorLL1(Exception):
    """Raised for fatal parser setup/input errors, not ordinary syntax errors."""

class SynoraLL1Parser:
    # Initialize the parser with tokens and prepare its parsing state.
    def __init__(self, tokens: Iterable[Any], max_errors: int = 50):
        self.original_tokens = list(tokens)
        self.terminals = [token_to_terminal(t) for t in self.original_tokens]
        self.terminals.append(EOF)
        self.position = 0
        self.trace: list[str] = []
        self.errors: list[str] = []
        self.max_errors = max_errors

    # Return the original token currently being examined.
    def current_token(self) -> Optional[Any]:
        if self.position < len(self.original_tokens):
            return self.original_tokens[self.position]
        return None

    # Return the grammar terminal at the current input position.
    def current_lookahead(self) -> str:
        return self.terminals[min(self.position, len(self.terminals) - 1)]

    # Return the current token location for syntax error messages.
    def token_location(self) -> str:
        token = self.current_token()
        if token is None:
            if self.original_tokens:
                last = self.original_tokens[-1]
                return f"after line {getattr(last, 'line', '?')}, column {getattr(last, 'column', '?')}"
            return "at the start of input"
        return f"line {getattr(token, 'line', '?')}, column {getattr(token, 'column', '?')}"

    # Add a syntax error message without exceeding the configured error limit.
    def add_error(self, message: str) -> None:
        if len(self.errors) < self.max_errors:
            self.errors.append(f"Syntax error {self.token_location()}: {message}")

    # Calculate the FIRST set of the pending parser-stack symbols.
    def first_of_stack(self, symbols: list[str]) -> set[str]:
        sequence = tuple(reversed(symbols))
        return first_of_sequence(sequence, FIRST)

    # Parse the token stream with the LL(1) table and recover from syntax errors.
    def parse(self, show_trace: bool = False) -> ParseResult:
        self.position = 0
        self.trace = [f"{'STACK':<55} {'LOOKAHEAD':<22} ACTION"]
        self.errors = []
        stack = [EOF, START_SYMBOL]

        while stack and len(self.errors) < self.max_errors:
            top = stack[-1]
            lookahead = self.current_lookahead()
            stack_view = " ".join(stack)

            if top == EOF:
                if lookahead == EOF:
                    stack.pop()
                    self.trace.append(f"{stack_view:<55} {lookahead:<22} ACCEPT")
                    break
                self.add_error(f"unexpected token {lookahead!r}; expected end of input '$'.")
                self.position += 1
                self.trace.append(f"{stack_view:<55} {lookahead:<22} DISCARD extra token")
                continue

            if top not in GRAMMAR:
                if top == lookahead:
                    stack.pop()
                    self.position += 1
                    self.trace.append(f"{stack_view:<55} {lookahead:<22} MATCH {top}")
                    continue

                remaining_first = self.first_of_stack(stack[:-1]) if len(stack) > 1 else {EOF}
                if lookahead == EOF or lookahead in remaining_first:
                    self.add_error(f"missing {top!r} before {lookahead!r}.")
                    stack.pop()
                    self.trace.append(f"{stack_view:<55} {lookahead:<22} INSERT missing {top}")
                    continue

                self.add_error(f"expected {top!r}, but found {lookahead!r}; discarding unexpected token.")
                self.position += 1
                self.trace.append(f"{stack_view:<55} {lookahead:<22} DISCARD token")
                continue

            production = PARSING_TABLE[top].get(lookahead)
            if production is not None:
                stack.pop()
                for symbol in reversed(production.rhs):
                    stack.append(symbol)
                self.trace.append(f"{stack_view:<55} {lookahead:<22} {production}")
                continue

            expected = sorted(PARSING_TABLE[top].keys())
            expected_text = ", ".join(repr(x) for x in expected) or "(none)"
            self.add_error(
                f"no rule for {top} with lookahead {lookahead!r}. Expected one of: {expected_text}."
            )

            # Panic mode: discard until this nonterminal can proceed, or until
            sync_tokens = FOLLOW[top] | {EOF}
            while self.current_lookahead() not in PARSING_TABLE[top] and self.current_lookahead() not in sync_tokens:
                if self.current_lookahead() == EOF:
                    break
                self.trace.append(f"{' '.join(stack):<55} {self.current_lookahead():<22} SKIP during recovery")
                self.position += 1

            lookahead = self.current_lookahead()
            if lookahead in PARSING_TABLE[top]:
                self.trace.append(f"{' '.join(stack):<55} {lookahead:<22} RESUME {top}")
                continue

            if lookahead in sync_tokens:
                stack.pop()
                self.trace.append(f"{' '.join(stack + [top]):<55} {lookahead:<22} POP {top} (sync)")
                continue

        if len(self.errors) >= self.max_errors:
            self.errors.append(f"Stopped after reaching the limit of {self.max_errors} syntax errors.")

        success = not self.errors and self.position == len(self.original_tokens) and not stack
        message = (
            "SYNORA source code is syntactically valid."
            if success else f"Parsing completed with {len(self.errors)} syntax error(s)."
        )
        result = ParseResult(success, message, self.trace.copy(), self.errors.copy())
        if show_trace:
            print("\n".join(result.trace))
        return result

# Display the calculated FIRST and FOLLOW sets.
def print_first_follow() -> None:
    print("\n========== FIRST SETS ==========")
    for nonterminal in GRAMMAR:
        values = ", ".join(sorted(FIRST[nonterminal]))
        print(f"FIRST({nonterminal}) = {{ {values} }}")

    print("\n========== FOLLOW SETS ==========")
    for nonterminal in GRAMMAR:
        values = ", ".join(sorted(FOLLOW[nonterminal]))
        print(f"FOLLOW({nonterminal}) = {{ {values} }}")

# Display the LL(1) parsing table in a readable format.
def print_parsing_table() -> None:
    terminals = sorted({
        terminal
        for row in PARSING_TABLE.values()
        for terminal in row
    })

    print("\n========== LL(1) PARSING TABLE ==========")
    print(f"{'NON-TERMINAL':<28}" + "".join(f"{t:<18}" for t in terminals))
    for nonterminal, row in PARSING_TABLE.items():
        cells = []
        for terminal in terminals:
            production = row.get(terminal)
            cells.append(f"{('P' + str(production.number)) if production else 'ERROR':<18}")
        print(f"{nonterminal:<28}" + "".join(cells))

# Run the SYNORA lexer and parser, then combine their diagnostics.
def parse_source(source_code: str, show_trace: bool = False) -> ParseResult:
    try:
        from synora_lexical_analyzer import SynoraScanner
    except ImportError as exc:
        raise ImportError(
            "Could not import SynoraScanner. Keep this parser file beside "
            "synora_lexical_analyzer.py."
        ) from exc

    scanner = SynoraScanner(source_code)
    tokens, lexical_errors = scanner.scan()
    parser = SynoraLL1Parser(tokens)
    result = parser.parse(show_trace=show_trace)
    result.lexical_errors = list(lexical_errors)
    if lexical_errors:
        result.message += f" Also found {len(lexical_errors)} lexical error(s)."
    return result

if __name__ == "__main__":
    file_path = input("Enter SYNORA source file path: ").strip().strip('"')

    try:
        with open(file_path, "r", encoding="utf-8-sig") as source_file:
            source = source_file.read()

        result = parse_source(source, show_trace=False)
        all_errors = []

        for error in result.lexical_errors or []:
            all_errors.append(
                f"Line {error.line}, column {error.column}: "
                f"{error.message} (token: {error.text!r})"
            )

        all_errors.extend(result.errors)

        if not all_errors and result.success:
            print("\nParsing successful!")
        else:
            print("\nParsing completed. Errors found:")
            for index, error in enumerate(all_errors, start=1):
                print(f"{index}. {error}")

        if all_errors or not result.success:
            sys.exit(1)

    except (OSError, ImportError, ValueError) as error:
        print(f"\nError: {error}")
        sys.exit(1)
