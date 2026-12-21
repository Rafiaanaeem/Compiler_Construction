from pathlib import Path
import sys
from dataclasses import dataclass, field
from typing import Any

from synora_lexical_analyzer import SynoraScanner


# ============================================================
# 1. ABSTRACT SYNTAX TREE
# ============================================================

@dataclass
class ASTNode:
    """One node in the Abstract Syntax Tree."""
    kind: str
    line: int
    column: int
    value: Any = None
    children: list = field(default_factory=list)
    attributes: dict = field(default_factory=dict)

    def add_child(self, child):
        if child is not None:
            self.children.append(child)

    def to_dict(self):
        """Return a readable dictionary representation of this AST node."""
        return {
            "kind": self.kind,
            "line": self.line,
            "column": self.column,
            "value": self.value,
            "attributes": self.attributes,
            "children": [child.to_dict() for child in self.children],
        }


class ParseError(Exception):
    """Stores and displays a syntax error with its source location."""

    def __init__(self, message, token=None):
        self.message = message
        self.token = token
        if token is None:
            location = "at end of file"
        else:
            location = f"at line {token.line}, column {token.column}"
        super().__init__(f"Syntax error {location}: {message}")


# ============================================================
# 2. RECURSIVE DESCENT PARSER + AST GENERATION
# ============================================================

class SynoraParser:
    TYPE_WORDS = {"whole", "decimal", "text", "flag"}
    LITERAL_TYPES = {
        "INTEGER_LITERAL", "DECIMAL_LITERAL",
        "STRING_LITERAL", "BOOLEAN_LITERAL",
    }
    STATEMENT_STARTS = {
        "make", "whole", "decimal", "text", "flag", "set",
        "show", "ask", "when", "while", "repeat", "switch", "give",
    }

    def __init__(self, tokens):
        self.tokens = tokens
        self.position = 0
        self.errors = []
        self.ast = None

    # -------------------- AST helper --------------------

    @staticmethod
    def make_node(kind, token=None, value=None, children=None, **attributes):
        """Create a node using the source location of its leading token."""
        line = getattr(token, "line", 0) if token is not None else 0
        column = getattr(token, "column", 0) if token is not None else 0
        return ASTNode(
            kind=kind,
            line=line,
            column=column,
            value=value,
            children=list(children) if children is not None else [],
            attributes=attributes,
        )

    # -------------------- token utilities --------------------

    def current(self):
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def lookahead(self, offset=1):
        index = self.position + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def at_end(self):
        return self.current() is None

    def token_text(self):
        token = self.current()
        return token.text if token is not None else None

    def check_text(self, text):
        token = self.current()
        return token is not None and token.text == text

    def check_type(self, token_type):
        token = self.current()
        return token is not None and token.token_type == token_type

    def advance(self):
        token = self.current()
        if token is not None:
            self.position += 1
        return token

    def error(self, message):
        raise ParseError(message, self.current())

    # -------------------- error recovery --------------------

    def record_error(self, error):
        self.errors.append(error)

    def synchronize(self, stop_words=None):
        """Skip malformed input to a statement boundary or block terminator."""
        if stop_words is None:
            stop_words = set()
        start_position = self.position

        while not self.at_end():
            word = self.token_text()
            if word in stop_words:
                return
            if word == ";":
                self.advance()
                return
            if self.position > start_position and (
                word in self.STATEMENT_STARTS or self.check_type("IDENTIFIER")
            ):
                return
            self.advance()

        if self.position == start_position and not self.at_end():
            self.advance()

    def expect(self, expected_text):
        if not self.check_text(expected_text):
            self.error(f"Expected {expected_text!r}, found {self.token_text()!r}.")
        return self.advance()

    def expect_type(self, expected_type):
        if not self.check_type(expected_type):
            token = self.current()
            found = "end of file" if token is None else f"{token.text!r} ({token.token_type})"
            self.error(f"Expected token type {expected_type}, found {found}.")
        return self.advance()

    # ========================================================
    # 3. PROGRAM AND TOP-LEVEL ITEMS
    # ========================================================

    def parse(self):
        """Parse the complete program and return its AST root node."""
        try:
            self.ast = self.parse_program()
        except ParseError as error:
            self.record_error(error)
            self.ast = self.make_node("program", self.current())

        if not self.at_end():
            self.record_error(ParseError(
                f"Unexpected token {self.token_text()!r} after program end.",
                self.current(),
            ))
        return self.ast

    def parse_program(self):
        """<program> ::= begin <top-level-items> finish"""
        start_token = self.current()
        statements = []
        try:
            self.expect("begin")
        except ParseError as error:
            self.record_error(error)

        while not self.check_text("finish") and not self.at_end():
            before = self.position
            try:
                if self.check_text("define"):
                    statements.append(self.parse_function_definition())
                else:
                    statements.append(self.parse_statement())
            except ParseError as error:
                self.record_error(error)
                self.synchronize({"finish", "define"})
                # If recovery stopped at a new function keyword, leave it for
                # the next iteration. Otherwise guarantee forward progress.
                if self.position == before and not self.at_end() and not self.check_text("finish"):
                    if self.check_text("define"):
                        continue
                    self.advance()

        try:
            self.expect("finish")
        except ParseError as error:
            self.record_error(error)

        return self.make_node("program", start_token, children=statements)

    # ========================================================
    # 4. STATEMENTS AND STATEMENT LISTS
    # ========================================================

    def parse_statement_list(self, stop_words):
        statements = []
        while not self.at_end() and self.token_text() not in stop_words:
            before = self.position
            try:
                statements.append(self.parse_statement())
            except ParseError as error:
                self.record_error(error)
                self.synchronize(stop_words)
                if self.position == before and not self.at_end() and self.token_text() not in stop_words:
                    self.advance()
        return statements

    def parse_statement(self):
        token = self.current()
        if token is None:
            self.error("Expected a statement, found end of file.")
        word = token.text

        if word == "make":
            return self.parse_declaration()
        if word in self.TYPE_WORDS:
            return self.parse_typed_declaration()
        if word == "set":
            return self.parse_assignment()
        if word == "show":
            return self.parse_output()
        if word == "ask":
            return self.parse_input()
        if word == "when":
            return self.parse_conditional()
        if word == "while":
            return self.parse_while_loop()
        if word == "repeat":
            return self.parse_repeat_loop()
        if word == "switch":
            return self.parse_switch()
        if word == "give":
            return self.parse_return_statement()
        if token.token_type == "IDENTIFIER":
            return self.parse_call_statement()
        self.error(f"Token {word!r} cannot start a statement.")

    # ========================================================
    # 5. DECLARATIONS, ASSIGNMENTS, AND CALL STATEMENTS
    # ========================================================

    def parse_declaration(self):
        start = self.expect("make")
        name = self.expect_type("IDENTIFIER")
        self.expect("=")
        expression = self.parse_expression()
        self.expect(";")
        return self.make_node(
            "declaration", start, children=[expression],
            name=name.text, declared_type=None, inferred=True,
        )

    def parse_typed_declaration(self):
        type_token = self.parse_type()
        name = self.expect_type("IDENTIFIER")
        self.expect("=")
        expression = self.parse_expression()
        self.expect(";")
        return self.make_node(
            "declaration", type_token, children=[expression],
            name=name.text, declared_type=type_token.text, inferred=False,
        )

    def parse_assignment(self):
        start = self.expect("set")
        name = self.expect_type("IDENTIFIER")
        self.expect("=")
        expression = self.parse_expression()
        self.expect(";")
        return self.make_node("assignment", start, children=[expression], name=name.text)

    def parse_call_statement(self):
        call = self.parse_function_call()
        self.expect(";")
        return self.make_node("call_statement", call_token_from_node(call), children=[call])

    # ========================================================
    # 6. INPUT AND OUTPUT
    # ========================================================

    def parse_output(self):
        start = self.expect("show")
        expression = self.parse_expression()
        self.expect(";")
        return self.make_node("output", start, children=[expression])

    def parse_input(self):
        start = self.expect("ask")
        name = self.expect_type("IDENTIFIER")
        self.expect(";")
        return self.make_node("input", start, value=name.text)

    # ========================================================
    # 7. CONDITIONALS AND LOOPS
    # ========================================================

    def parse_conditional(self):
        start = self.expect("when")
        condition = self.parse_expression()
        self.expect("do")
        then_body = self.parse_statement_list({"otherwise", "stop"})
        else_body = []
        if self.check_text("otherwise"):
            self.advance()
            else_body = self.parse_statement_list({"stop"})
        self.expect("stop")
        return self.make_node(
            "conditional", start, children=[condition],
            then_body=then_body, else_body=else_body,
        )

    def parse_while_loop(self):
        start = self.expect("while")
        condition = self.parse_expression()
        self.expect("do")
        body = self.parse_statement_list({"stop"})
        self.expect("stop")
        return self.make_node("while", start, children=[condition], body=body)

    def parse_repeat_loop(self):
        start = self.expect("repeat")
        count = self.parse_expression()
        self.expect("times")
        body = self.parse_statement_list({"stop"})
        self.expect("stop")
        return self.make_node("repeat", start, children=[count], body=body)

    # ========================================================
    # 8. SWITCH, CASE, AND DEFAULT
    # ========================================================

    def parse_switch(self):
        start = self.expect("switch")
        switch_expression = self.parse_expression()
        if not self.check_text("case"):
            self.error("A switch statement must contain at least one case.")

        cases = []
        while self.check_text("case"):
            case_start = self.advance()
            literal = self.parse_literal()
            self.expect("do")
            body = self.parse_statement_list({"case", "default", "stop"})
            cases.append(self.make_node("case", case_start, children=[literal], body=body))

        default_body = []
        if self.check_text("default"):
            self.advance()
            self.expect("do")
            default_body = self.parse_statement_list({"stop"})

        self.expect("stop")
        return self.make_node(
            "switch", start, children=[switch_expression] + cases,
            default_body=default_body,
        )

    def parse_literal(self):
        token = self.current()
        if token is None:
            self.error("Expected a literal, found end of file.")
        if token.token_type not in self.LITERAL_TYPES:
            self.error("A case label must be an integer, decimal, string, or Boolean literal.")
        self.advance()
        return self.literal_node(token)

    # ========================================================
    # 9. FUNCTIONS AND RETURN STATEMENTS
    # ========================================================

    def parse_function_definition(self):
        start = self.expect("define")
        return_type = self.parse_return_type()
        name = self.expect_type("IDENTIFIER")
        self.expect("(")
        parameters = self.parse_parameter_list()
        self.expect(")")
        body = self.parse_statement_list({"stop"})
        self.expect("stop")
        return self.make_node(
            "function", start, children=body,
            name=name.text, return_type=return_type, parameters=parameters,
        )

    def parse_return_type(self):
        if self.check_text("void"):
            return self.advance().text
        return self.parse_type().text

    def parse_parameter_list(self):
        parameters = []
        if self.check_text(")"):
            return parameters
        while True:
            type_token = self.parse_type()
            name = self.expect_type("IDENTIFIER")
            parameters.append({
                "name": name.text,
                "type": type_token.text,
                "line": name.line,
                "column": name.column,
            })
            if not self.check_text(","):
                break
            self.advance()
            if self.check_text(")"):
                self.error("Expected a parameter after ','.")
        return parameters

    def parse_return_statement(self):
        start = self.expect("give")
        children = []
        if not self.check_text(";"):
            children.append(self.parse_expression())
        self.expect(";")
        return self.make_node("return", start, children=children)

    # ========================================================
    # 10. EXPRESSIONS (PRECEDENCE IS PRESERVED)
    # ========================================================

    def parse_expression(self):
        return self.parse_or()

    def parse_or(self):
        node = self.parse_and()
        while self.check_text("or"):
            operator = self.advance()
            right = self.parse_and()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
        return node

    def parse_and(self):
        node = self.parse_equality()
        while self.check_text("and"):
            operator = self.advance()
            right = self.parse_equality()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
        return node

    def parse_equality(self):
        node = self.parse_relational()
        if self.token_text() in {"==", "!="}:
            operator = self.advance()
            right = self.parse_relational()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
            if self.token_text() in {"==", "!="}:
                self.error("Equality operators are non-associative; use parentheses to make the intended comparison clear.")
        return node

    def parse_relational(self):
        node = self.parse_additive()
        if self.token_text() in {"<", "<=", ">", ">="}:
            operator = self.advance()
            right = self.parse_additive()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
            if self.token_text() in {"<", "<=", ">", ">="}:
                self.error("Relational operators are non-associative; chained comparisons are not allowed.")
        return node

    def parse_additive(self):
        node = self.parse_multiplicative()
        while self.token_text() in {"+", "-"}:
            operator = self.advance()
            right = self.parse_multiplicative()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
        return node

    def parse_multiplicative(self):
        node = self.parse_unary()
        while self.token_text() in {"*", "/", "%"}:
            operator = self.advance()
            right = self.parse_unary()
            node = self.make_node("binary", operator, value=operator.text, children=[node, right])
        return node

    def parse_unary(self):
        if self.check_text("not") or self.check_text("-"):
            operator = self.advance()
            operand = self.parse_unary()
            return self.make_node("unary", operator, value=operator.text, children=[operand])
        return self.parse_primary()

    # ========================================================
    # 11. PRIMARY EXPRESSIONS, IDENTIFIERS, AND CASTS
    # ========================================================

    def parse_primary(self):
        token = self.current()
        if token is None:
            self.error("Expected an expression, found end of file.")

        if self.check_text("("):
            self.advance()
            expression = self.parse_expression()
            self.expect(")")
            return expression

        if token.text in self.TYPE_WORDS and self.lookahead() is not None and self.lookahead().text == "(":
            type_token = self.advance()
            self.expect("(")
            expression = self.parse_expression()
            self.expect(")")
            return self.make_node("cast", type_token, value=type_token.text, children=[expression])

        if token.token_type == "IDENTIFIER":
            if self.lookahead() is not None and self.lookahead().text == "(":
                return self.parse_function_call()
            self.advance()
            return self.make_node("identifier", token, value=token.text)

        if token.token_type in self.LITERAL_TYPES:
            self.advance()
            return self.literal_node(token)

        self.error(f"Unexpected token {token.text!r} in expression.")

    def literal_node(self, token):
        raw = token.text
        if token.token_type == "INTEGER_LITERAL":
            value, literal_type = int(raw), "whole"
        elif token.token_type == "DECIMAL_LITERAL":
            value, literal_type = float(raw), "decimal"
        elif token.token_type == "STRING_LITERAL":
            value, literal_type = raw[1:-1], "text"
        else:
            value, literal_type = raw.lower() == "true", "flag"
        return self.make_node("literal", token, value=value, literal_type=literal_type)

    # ========================================================
    # 12. FUNCTION CALLS AND ARGUMENTS
    # ========================================================

    def parse_function_call(self):
        name = self.expect_type("IDENTIFIER")
        self.expect("(")
        arguments = self.parse_argument_list()
        self.expect(")")
        return self.make_node("function_call", name, value=name.text, children=arguments)

    def parse_argument_list(self):
        arguments = []
        if self.check_text(")"):
            return arguments
        while True:
            arguments.append(self.parse_expression())
            if not self.check_text(","):
                break
            self.advance()
            if self.check_text(")"):
                self.error("Expected an argument after ','.")
        return arguments

    # ========================================================
    # 13. DATA TYPES
    # ========================================================

    def parse_type(self):
        token = self.current()
        if token is None or token.text not in self.TYPE_WORDS:
            self.error("Expected a data type: whole, decimal, text, or flag.")
        return self.advance()


# Keep the source token location for a call_statement node without storing
# token objects inside the AST.
def call_token_from_node(node):
    class SourceLocation:
        pass
    token = SourceLocation()
    token.line = node.line
    token.column = node.column
    return token


# ============================================================
# 14. STANDALONE SYNTAX-ANALYSIS ENTRY POINT
# ============================================================

def main():
    if len(sys.argv) != 2:
        print("Usage: python synora_parser.py program.syn")
        return 2

    path = Path(sys.argv[1])
    if path.suffix.lower() != ".syn":
        print("Error: SYNORA source files must use the .syn extension.")
        return 2

    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        print(f"Error reading source file: {exc}")
        return 2

    # Phase 1: lexical analysis (scanner remains in its own module).
    scanner = SynoraScanner(source)
    tokens, lexical_errors = scanner.scan()
    if lexical_errors:
        print("\nSYNORA LEXICAL ERRORS")
        for error in lexical_errors:
            print(f"Line {error.line}, Column {error.column}: {error.message} | {error.text!r}")
        print("\nParsing stopped because lexical errors were found.")
        return 1

    # Phase 2: syntax analysis and AST construction.
    parser = SynoraParser(tokens)
    ast = parser.parse()
    print("\nSYNORA SYNTAX ANALYSIS")
    if parser.errors:
        print(f"\n{len(parser.errors)} syntax error(s) found:\n")
        for number, error in enumerate(parser.errors, start=1):
            print(f"{number}. {error}")
        return 1

    print("Parsing successful.")
    print("No syntax errors found.")
    print("AST generated successfully.")
    print(f"Top-level AST nodes: {len(ast.children)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
