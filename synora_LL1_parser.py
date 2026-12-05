from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Iterable, Optional
import sys
import textwrap
from synora_lexical_analyzer import SynoraScanner
EPSILON = "ε"
EOF = "$"
SYNC = "SYNC"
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
        (">", "<additive-expression>"),                                 # P61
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
        ("not", "<unary-expression>"),                                   # P73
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
        ("<cast-expression>",),                                          # P83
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
NON_TERMINALS = set(GRAMMAR.keys())
TERMINALS = {
    symbol
    for productions in GRAMMAR.values()
    for production in productions
    for symbol in production
    if symbol and symbol not in NON_TERMINALS
}
TERMINALS.add(EOF)
# Calculate the FIRST set of a sequence of grammar symbols.
def first_of_sequence(
    sequence: tuple[str, ...],
    first_sets: dict[str, set[str]]
) -> set[str]:
    if not sequence:
        return {EPSILON}
    result = set()
    for symbol in sequence:
        if symbol not in GRAMMAR:
            result.add(symbol)
            return result
        result.update(first_sets[symbol] - {EPSILON})
        if EPSILON not in first_sets[symbol]:
            return result
    result.add(EPSILON)
    return result
# Calculate FIRST sets for all non-terminals.
def calculate_first_sets() -> dict[str, set[str]]:
    first = {
        nonterminal: set()
        for nonterminal in GRAMMAR
    }
    changed = True
    while changed:
        changed = False
        for nonterminal, productions in GRAMMAR.items():
            for production in productions:
                before = len(first[nonterminal])
                first[nonterminal].update(
                    first_of_sequence(production, first)
                )
                if len(first[nonterminal]) != before:
                    changed = True
    return first
# Calculate FOLLOW sets using the completed FIRST sets.
def calculate_follow_sets(
    first_sets: dict[str, set[str]]
) -> dict[str, set[str]]:
    follow = {
        nonterminal: set()
        for nonterminal in GRAMMAR
    }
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
                    suffix_first = first_of_sequence(
                        suffix,
                        first_sets
                    )
                    before = len(follow[symbol])
                    follow[symbol].update(
                        suffix_first - {EPSILON}
                    )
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
    # Format a production as a readable grammar rule.
    def __str__(self) -> str:
        right = " ".join(self.rhs) if self.rhs else EPSILON
        return f"P{self.number}: {self.lhs} -> {right}"
# Convert the grammar into numbered production objects.
def build_production_list() -> list[Production]:
    productions = []
    number = 1
    for lhs, alternatives in GRAMMAR.items():
        for rhs in alternatives:
            productions.append(
                Production(number, lhs, rhs)
            )
            number += 1
    if number - 1 != 100:
        raise RuntimeError(
            f"Expected 100 grammar productions, but found {number - 1}."
        )
    return productions
PRODUCTIONS = build_production_list()
FIRST = calculate_first_sets()
FOLLOW = calculate_follow_sets(FIRST)
# Build the predictive parsing table and add SYNC entries from FOLLOW sets.
def build_parsing_table():
    table = {
        nonterminal: {}
        for nonterminal in GRAMMAR
    }
    # First, insert normal production rules.
    for production in PRODUCTIONS:
        first_rhs = first_of_sequence(
            production.rhs,
            FIRST
        )
        for terminal in first_rhs - {EPSILON}:
            existing = table[production.lhs].get(terminal)
            if existing is not None:
                raise ValueError(
                    f"LL(1) conflict at M[{production.lhs}, {terminal}]: "
                    f"{existing} conflicts with {production}"
                )
            table[production.lhs][terminal] = production
        # Insert epsilon productions using FOLLOW.
        if EPSILON in first_rhs:
            for terminal in FOLLOW[production.lhs]:
                existing = table[production.lhs].get(terminal)
                if existing is not None:
                    raise ValueError(
                        f"LL(1) conflict at M[{production.lhs}, {terminal}]: "
                        f"{existing} conflicts with {production}"
                    )
                table[production.lhs][terminal] = production
    # Add SYNC to empty cells whose terminal belongs to FOLLOW.
    for nonterminal in GRAMMAR:
        for terminal in FOLLOW[nonterminal]:
            if terminal not in table[nonterminal]:
                table[nonterminal][terminal] = SYNC
    return table
PARSING_TABLE = build_parsing_table()
# Convert a lexer token into the terminal symbol used by the grammar.
def token_to_terminal(token: Any) -> str:
    if isinstance(token, str):
        return token
    token_type = getattr(token, "token_type", None)
    if hasattr(token_type, "value"):
        token_type = token_type.value
    text = getattr(token, "text", None)
    if text is None:
        raise TypeError(
            "Invalid token: expected a string or an object with .text."
        )
    lexeme = str(text)
    token_type = str(token_type).upper() if token_type is not None else ""
    if token_type in {
        "IDENTIFIER",
        "INTEGER_LITERAL",
        "DECIMAL_LITERAL",
        "STRING_LITERAL"
    }:
        return token_type
    if token_type in {"BOOLEAN_LITERAL", "LOGICAL_OPERATOR"}:
        return lexeme.lower()
    return lexeme.lower()
@dataclass
class Diagnostic:
    line: int
    column: int
    error: str
    why: str
    category: str = "Syntax"
@dataclass
class ParseResult:
    success: bool
    message: str
    trace: list[str]
    errors: list[Diagnostic]
    lexical_errors: Optional[list[Any]] = None
class SynoraLL1Parser:
    # Initialize the parser with tokens and its parsing state.
    def __init__(
        self,
        tokens: Iterable[Any],
        max_errors: int = 50
    ):
        self.original_tokens = list(tokens)
        self.terminals = [
            token_to_terminal(token)
            for token in self.original_tokens
        ]
        self.terminals.append(EOF)
        self.position = 0
        self.trace = []
        self.errors: list[Diagnostic] = []
        self.max_errors = max_errors
    # Return the original lexer token currently being examined.
    def current_token(self) -> Optional[Any]:
        if self.position < len(self.original_tokens):
            return self.original_tokens[self.position]
        return None
    # Return the grammar terminal at the current input position.
    def current_lookahead(self) -> str:
        return self.terminals[
            min(self.position, len(self.terminals) - 1)
        ]
    # Return the current token's line and column.
    def token_location(self) -> tuple[int, int]:
        token = self.current_token()
        if token is not None:
            return (
                getattr(token, "line", 1),
                getattr(token, "column", 1)
            )
        if self.original_tokens:
            last = self.original_tokens[-1]
            line = getattr(last, "line", 1)
            column = getattr(last, "column", 1)
            text = str(getattr(last, "text", ""))
            return line, column + len(text)
        return 1, 1
    # Add a structured syntax error with its explanation.
    def add_error(
        self,
        error: str,
        why: str
    ) -> None:
        if len(self.errors) >= self.max_errors:
            return
        line, column = self.token_location()
        self.errors.append(
            Diagnostic(
                line=line,
                column=column,
                error=error,
                why=why,
                category="Syntax"
            )
        )
    # Calculate FIRST for the symbols remaining on the parser stack.
    def first_of_stack(self, symbols: list[str]) -> set[str]:
        sequence = tuple(reversed(symbols))
        return first_of_sequence(sequence, FIRST)
    # Advance the input position by one token.
    def discard_token(self) -> None:
        if self.position < len(self.original_tokens):
            self.position += 1
    # Record a parser action in the parsing trace.
    def record_trace(
        self,
        stack: list[str],
        lookahead: str,
        action: str
    ) -> None:
        stack_text = " ".join(stack)
        self.trace.append(
            f"{stack_text:<65} {lookahead:<22} {action}"
        )
    # Parse tokens using LL(1), including SYNC/POP and panic-mode recovery.
    def parse(self, show_trace: bool = False) -> ParseResult:
        self.position = 0
        self.trace = []
        self.errors = []
        stack = [EOF, START_SYMBOL]
        self.trace.append(
            f"{'STACK':<65} {'LOOKAHEAD':<22} ACTION"
        )
        while stack and len(self.errors) < self.max_errors:
            top = stack[-1]
            lookahead = self.current_lookahead()
            stack_view = stack.copy()
            # Accept when both the stack and input reach EOF.
            if top == EOF:
                if lookahead == EOF:
                    stack.pop()
                    self.record_trace(
                        stack_view,
                        lookahead,
                        "ACCEPT"
                    )
                    break
                self.add_error(
                    f"Unexpected token '{lookahead}'.",
                    "The program has already ended, but additional "
                    "tokens were found after the end of the program."
                )
                self.discard_token()
                self.record_trace(
                    stack_view,
                    lookahead,
                    "DISCARD extra token"
                )
                continue
            # Match terminals directly with the input token.
            if top not in GRAMMAR:
                if top == lookahead:
                    stack.pop()
                    self.discard_token()
                    self.record_trace(
                        stack_view,
                        lookahead,
                        f"MATCH {top}"
                    )
                    continue
                # Insert a missing terminal if the next token can continue the stack.
                remaining_first = (
                    self.first_of_stack(stack[:-1])
                    if len(stack) > 1
                    else {EOF}
                )
                if lookahead == EOF or lookahead in remaining_first:
                    self.add_error(
                        f"Missing '{top}'.",
                        f"The grammar requires '{top}' here, but "
                        f"'{lookahead}' appeared. The expected symbol "
                        "may have been omitted."
                    )
                    stack.pop()
                    self.record_trace(
                        stack_view,
                        lookahead,
                        f"INSERT missing {top}"
                    )
                    continue
                # Discard an unexpected token and try matching again.
                self.add_error(
                    f"Expected '{top}', but found '{lookahead}'.",
                    f"The parser expected '{top}' at this position. "
                    f"'{lookahead}' is unexpected and may be an extra "
                    "or misplaced token."
                )
                self.discard_token()
                self.record_trace(
                    stack_view,
                    lookahead,
                    "DISCARD unexpected token"
                )
                continue
            # Look up the current non-terminal and lookahead in the parsing table.
            table_entry = PARSING_TABLE[top].get(lookahead)
            # Apply a production when a valid production entry is found.
            if isinstance(table_entry, Production):
                stack.pop()
                for symbol in reversed(table_entry.rhs):
                    stack.append(symbol)
                self.record_trace(
                    stack_view,
                    lookahead,
                    str(table_entry)
                )
                continue
            # Apply SYNC/POP when the lookahead belongs to FOLLOW.
            if table_entry == SYNC:
                self.add_error(
                    f"Cannot parse '{top}' before '{lookahead}'.",
                    f"'{lookahead}' belongs to FOLLOW({top}), meaning "
                    f"the construct <{top}> should have ended before "
                    "this token. The parser pops this non-terminal "
                    "to synchronize with the input."
                )
                stack.pop()
                self.record_trace(
                    stack_view,
                    lookahead,
                    f"SYNC / POP {top}"
                )
                continue
            # Report an invalid token when no parsing-table entry exists.
            expected = sorted(
                terminal
                for terminal, entry in PARSING_TABLE[top].items()
                if isinstance(entry, Production)
            )
            expected_text = ", ".join(
                repr(token) for token in expected
            )
            if not expected_text:
                expected_text = "(no valid starting tokens)"
            self.add_error(
                f"Unexpected '{lookahead}' while parsing {top}.",
                f"The parser expected one of these tokens to begin "
                f"{top}: {expected_text}. The current token cannot "
                "start this grammar construct."
            )
            # Panic-mode recovery: skip tokens until a production or SYNC entry is found.
            while True:
                lookahead = self.current_lookahead()
                if lookahead == EOF:
                    break
                recovery_entry = PARSING_TABLE[top].get(lookahead)
                if recovery_entry is not None:
                    break
                self.record_trace(
                    stack,
                    lookahead,
                    "SKIP during panic-mode recovery"
                )
                self.discard_token()
            lookahead = self.current_lookahead()
            recovery_entry = PARSING_TABLE[top].get(lookahead)
            # Resume parsing when a valid production is found.
            if isinstance(recovery_entry, Production):
                self.record_trace(
                    stack,
                    lookahead,
                    f"RESUME {top}"
                )
                continue
            # Pop the non-terminal when recovery reaches a SYNC entry.
            if recovery_entry == SYNC:
                self.record_trace(
                    stack,
                    lookahead,
                    f"SYNC / POP {top}"
                )
                stack.pop()
                continue
            # Pop the non-terminal at EOF to prevent an infinite loop.
            if lookahead == EOF:
                self.record_trace(
                    stack,
                    lookahead,
                    f"POP {top} at EOF"
                )
                stack.pop()
        # Report the error limit if parsing had to stop early.
        if len(self.errors) >= self.max_errors:
            line, column = self.token_location()
            self.errors.append(
                Diagnostic(
                    line=line,
                    column=column,
                    error="Maximum error limit reached.",
                    why=f"Parsing stopped after reaching the configured "
                        f"limit of {self.max_errors} syntax errors.",
                    category="Parser"
                )
            )
        # Report remaining tokens if the parser stopped before consuming them.
        while (
            self.position < len(self.original_tokens)
            and len(self.errors) < self.max_errors
        ):
            lookahead = self.current_lookahead()
            self.add_error(
                f"Unexpected extra token '{lookahead}'.",
                "The parser finished processing its grammar stack, "
                "but this token and the remaining input were not consumed."
            )
            self.discard_token()
        success = (
            not self.errors
            and self.position == len(self.original_tokens)
            and not stack
        )
        message = (
            "SYNORA source code is syntactically valid."
            if success
            else f"Parsing completed with {len(self.errors)} syntax error(s)."
        )
        result = ParseResult(
            success=success,
            message=message,
            trace=self.trace.copy(),
            errors=self.errors.copy()
        )
        if show_trace:
            print("\n".join(result.trace))
        return result
# Display FIRST and FOLLOW sets for every non-terminal.
def print_first_follow() -> None:
    print("\n========== FIRST SETS ==========")
    for nonterminal in GRAMMAR:
        values = ", ".join(sorted(FIRST[nonterminal]))
        print(f"FIRST({nonterminal}) = {{ {values} }}")
    print("\n========== FOLLOW SETS ==========")
    for nonterminal in GRAMMAR:
        values = ", ".join(sorted(FOLLOW[nonterminal]))
        print(f"FOLLOW({nonterminal}) = {{ {values} }}")
# Display the LL(1) parsing table, including its SYNC entries.
def print_parsing_table() -> None:
    terminals = sorted({
        terminal
        for row in PARSING_TABLE.values()
        for terminal in row
    })
    print("\n========== LL(1) PARSING TABLE ==========")
    print(
        f"{'NON-TERMINAL':<28}"
        + "".join(f"{terminal:<18}" for terminal in terminals)
    )
    for nonterminal, row in PARSING_TABLE.items():
        cells = []
        for terminal in terminals:
            entry = row.get(terminal)
            if isinstance(entry, Production):
                value = f"P{entry.number}"
            elif entry == SYNC:
                value = "SYNC"
            else:
                value = "-"
            cells.append(f"{value:<18}")
        print(
            f"{nonterminal:<28}"
            + "".join(cells)
        )
# Run the lexer and parser and return their results.
def parse_source(
    source_code: str,
    show_trace: bool = False
) -> ParseResult:
    scanner = SynoraScanner(source_code)
    tokens, lexical_errors = scanner.scan()
    parser = SynoraLL1Parser(tokens)
    result = parser.parse(show_trace=show_trace)
    result.lexical_errors = list(lexical_errors)
    return result
# Display errors in a readable table with line, column, error, and explanation.
def print_error_table(errors: list[Diagnostic]) -> None:
    if not errors:
        print("\nParsing successful!")
        return
    headers = [
        "Line",
        "Column",
        "Error",
        "Why this happens"
    ]
    widths = [8, 8, 42, 65]
    separator = (
        "+"
        + "+".join("-" * (width + 2) for width in widths)
        + "+"
    )
    print("\nParsing completed. Errors found:\n")
    print(separator)
    print(
        "| "
        + " | ".join(
            headers[i].ljust(widths[i])
            for i in range(len(headers))
        )
        + " |"
    )
    print(separator)
    for error in errors:
        values = [
            str(error.line),
            str(error.column),
            error.error,
            error.why
        ]
        wrapped_columns = []
        for i, value in enumerate(values):
            wrapped = textwrap.wrap(
                value,
                width=widths[i]
            )
            wrapped_columns.append(wrapped or [""])
        max_lines = max(
            len(column)
            for column in wrapped_columns
        )
        for line_index in range(max_lines):
            row = []
            for i, column in enumerate(wrapped_columns):
                value = (
                    column[line_index]
                    if line_index < len(column)
                    else ""
                )
                row.append(value.ljust(widths[i]))
            print("| " + " | ".join(row) + " |")
        print(separator)
    print(f"\nTotal errors: {len(errors)}")
# Read a SYNORA file, run parsing, and display the final result.
def main() -> None:
    file_path = input(
        "Enter SYNORA source file path: "
    ).strip().strip('"')
    try:
        with open(
            file_path,
            "r",
            encoding="utf-8-sig"
        ) as source_file:
            source = source_file.read()
        result = parse_source(
            source,
            show_trace=False
        )
        all_errors: list[Diagnostic] = []
        # Convert lexical errors into the common diagnostic format.
        for error in result.lexical_errors or []:
            all_errors.append(
                Diagnostic(
                    line=getattr(error, "line", 1),
                    column=getattr(error, "column", 1),
                    error=f"Lexical error: {error.message}",
                    why=(
                        f"The lexer could not recognize "
                        f"{getattr(error, 'text', '')!r} "
                        "as a valid SYNORA token. Check its spelling "
                        "and the language's lexical rules."
                    ),
                    category="Lexical"
                )
            )
        # Add syntax errors after lexical errors.
        all_errors.extend(result.errors)
        # Display the success message or the complete error table.
        if not all_errors and result.success:
            print("\nParsing successful!")
        else:
            print_error_table(all_errors)
            sys.exit(1)
    except FileNotFoundError:
        print("\nError: Source file not found.")
        sys.exit(1)
    except ImportError as error:
        print(f"\nImport error: {error}")
        print(
            "Make sure synora_lexical_analyzer.py "
            "is in the same folder."
        )
        sys.exit(1)
    except (OSError, ValueError, TypeError) as error:
        print(f"\nError: {error}")
        sys.exit(1)
if __name__ == "__main__":
    main()
