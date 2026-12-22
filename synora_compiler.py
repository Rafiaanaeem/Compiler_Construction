import sys
from pathlib import Path
from dataclasses import dataclass, field
from synora_lexical_analyzer import SynoraScanner
from synora_parser import SynoraParser


@dataclass
class Symbol:
    name: str
    symbol_type: str
    line: int
    column: int
    parameters: list = field(default_factory=list)
    return_type: str = None


class SymbolTable:
    """Stores declared variables and functions across nested scopes."""

    def __init__(self):
        self.scopes = [{}]
        self.scope_names = ["global"]
        self.completed_scopes = []

    def enter_scope(self, name="local"):
        """Create a new scope for a function or local block."""
        self.scopes.append({})
        self.scope_names.append(name)

    def exit_scope(self):
        """Save the current scope before leaving it."""
        if len(self.scopes) > 1:
            self.completed_scopes.append(
                (self.scope_names[-1], self.scopes[-1].copy())
            )
            self.scopes.pop()
            self.scope_names.pop()

    def declare(self, symbol):
        """Add a symbol to the current scope unless it already exists."""
        if symbol.name in self.scopes[-1]:
            return False
        self.scopes[-1][symbol.name] = symbol
        return True

    def lookup(self, name):
        """Find a symbol by searching from the current scope outward."""
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def lookup_current_scope(self, name):
        """Find a symbol only in the current scope."""
        return self.scopes[-1].get(name)

    def display(self):
        """Display all global and completed local scopes."""
        print("\n========== SYMBOL TABLE ==========")

        all_scopes = [
            ("global", self.scopes[0])
        ] + self.completed_scopes

        for scope_name, symbols in all_scopes:
            print(f"\nScope: {scope_name}")
            print("-" * 75)
            print(f"{'Name':<18}{'Type':<18}{'Parameters':<20}{'Return Type':<15}")
            print("-" * 75)

            if not symbols:
                print("No symbols declared.")
                continue

            for symbol in symbols.values():
                if symbol.symbol_type == "function":
                    symbol_type = "function"
                    parameters = ", ".join(symbol.parameters)
                    return_type = symbol.return_type or "None"
                else:
                    symbol_type = symbol.symbol_type
                    parameters = "-"
                    return_type = "-"

                print(
                    f"{symbol.name:<18}"
                    f"{symbol_type:<18}"
                    f"{parameters:<20}"
                    f"{return_type:<15}"
                )

        print("-" * 75)



class SemanticError:

    def __init__(self, message, line, column):
        self.message = message
        self.line = line
        self.column = column

    def __str__(self):
        return (
            f"Line {self.line}, Column {self.column}: "
            f"{self.message}"
        )


class SynoraSemanticAnalyzer:

    NUMERIC_TYPES = {"whole", "decimal"}

    def __init__(self):
        self.symbol_table = SymbolTable()
        self.errors = []
        self.current_function = None
        self.current_return_type = None
        self.loop_depth = 0

    def report(self, message, node):
        self.errors.append(
            SemanticError(message, node.line, node.column)
        )

    def analyze(self, root):

        # Register function signatures before analyzing bodies.
        for statement in root.children:
            if statement.kind == "function":
                self.register_function(statement)

        for statement in root.children:
            if statement.kind == "function":
                self.analyze_function(statement)
            else:
                self.analyze_statement(statement)

        return self.errors

    def register_function(self, node):
        name = node.attributes["name"]

        if self.symbol_table.lookup_current_scope(name):
            self.report(f"Duplicate function declaration '{name}'.", node)
            return

        parameters = [
            parameter["type"]
            for parameter in node.attributes["parameters"]
        ]

        symbol = Symbol(
            name,
            "function",
            node.line,
            node.column,
            parameters,
            node.attributes["return_type"]
        )

        self.symbol_table.declare(symbol)

    def analyze_function(self, node):
        name = node.attributes["name"]

        self.current_function = name
        self.current_return_type = node.attributes["return_type"]

        self.symbol_table.enter_scope(name)

        for parameter in node.attributes["parameters"]:
            symbol = Symbol(
                parameter["name"],
                parameter["type"],
                parameter["line"],
                parameter["column"]
            )

            if not self.symbol_table.declare(symbol):
                self.report(
                    f"Duplicate parameter '{parameter['name']}'.",
                    node
                )

        for statement in node.children:
            self.analyze_statement(statement)

        self.symbol_table.exit_scope()
        self.current_function = None
        self.current_return_type = None

    def analyze_statement(self, node):

        if node.kind == "declaration":
            self.analyze_declaration(node)

        elif node.kind == "assignment":
            self.analyze_assignment(node)

        elif node.kind == "array_declaration":
            name = node.attributes["name"]
            if node.attributes["size"] <= 0:
                self.report("Array size must be greater than 0.", node)
            symbol = Symbol(name, node.attributes["element_type"] + "[]",
                            node.line, node.column)
            if not self.symbol_table.declare(symbol):
                self.report(f"Variable '{name}' is already declared.", node)

        elif node.kind == "array_assignment":
            name = node.attributes["name"]
            element_type = self.check_array(name, node.children[0], node)
            actual_type = self.infer_expression_type(node.children[1])
            if "unknown" not in {element_type, actual_type} and not self.is_assignable(element_type, actual_type):
                self.report(f"Cannot store '{actual_type}' in array '{name}' of type '{element_type}'.", node)

        elif node.kind == "output":
            self.infer_expression_type(node.children[0])

        elif node.kind == "input":
            symbol = self.symbol_table.lookup(node.value)

            if symbol is None:
                self.report(
                    f"Variable '{node.value}' has not been declared.",
                    node
                )
            elif symbol.symbol_type == "function":
                self.report("Cannot use a function as an input variable.", node)
            elif symbol.symbol_type.endswith("[]"):
                self.report("Cannot read a whole array with 'ask'.", node)

        elif node.kind == "conditional":
            self.analyze_condition(node.children[0], "when")

            self.analyze_block(node.attributes["then_body"], "when")

            self.analyze_block(node.attributes["else_body"], "otherwise")

        elif node.kind == "while":
            self.analyze_condition(node.children[0], "while")
            self.loop_depth += 1

            self.analyze_block(node.attributes["body"], "while")

            self.loop_depth -= 1

        elif node.kind == "repeat":
            count_type = self.infer_expression_type(node.children[0])

            if count_type not in {"whole", "unknown"}:
                self.report("Repeat count must have type 'whole'.", node)

            self.loop_depth += 1

            self.analyze_block(node.attributes["body"], "repeat")

            self.loop_depth -= 1

        elif node.kind == "switch":
            self.analyze_switch(node)

        elif node.kind == "return":
            self.analyze_return(node)

        elif node.kind == "call_statement":
            self.infer_expression_type(node.children[0])

    def analyze_block(self, statements, name):
        self.symbol_table.enter_scope(name)
        for statement in statements:
            self.analyze_statement(statement)
        self.symbol_table.exit_scope()

    def analyze_declaration(self, node):
        name = node.attributes["name"]
        declared_type = node.attributes["declared_type"]
        actual_type = self.infer_expression_type(node.children[0])

        if declared_type is None:
            declared_type = actual_type

        if declared_type == "unknown" or actual_type == "unknown":
            return

        if not self.is_assignable(declared_type, actual_type):
            self.report(
                f"Cannot initialize '{name}' of type '{declared_type}' "
                f"with '{actual_type}'.",
                node
            )
            return

        symbol = Symbol(
            name,
            declared_type,
            node.line,
            node.column
        )

        if not self.symbol_table.declare(symbol):
            self.report(f"Variable '{name}' is already declared.", node)

    def analyze_assignment(self, node):
        name = node.attributes["name"]
        symbol = self.symbol_table.lookup(name)

        if symbol is None:
            self.report(f"Variable '{name}' has not been declared.", node)
            self.infer_expression_type(node.children[0])
            return

        if symbol.symbol_type == "function":
            self.report(f"'{name}' is a function, not a variable.", node)
            return

        actual_type = self.infer_expression_type(node.children[0])

        if not self.is_assignable(symbol.symbol_type, actual_type):
            self.report(
                f"Cannot assign '{actual_type}' to '{name}' "
                f"of type '{symbol.symbol_type}'.",
                node
            )

    def analyze_condition(self, expression, construct):
        actual_type = self.infer_expression_type(expression)

        if actual_type not in {"flag", "unknown"}:
            self.report(
                f"The condition of '{construct}' must be flag, "
                f"not '{actual_type}'.",
                expression
            )

    def analyze_switch(self, node):
        switch_type = self.infer_expression_type(node.children[0])
        seen = set()

        for case in node.children[1:]:
            literal = case.children[0]
            case_type = self.infer_expression_type(literal)

            if (
                switch_type != "unknown"
                and case_type != "unknown"
                and not self.compatible_types(switch_type, case_type)
            ):
                self.report("Switch and case types do not match.", case)

            key = (case_type, literal.value)

            if key in seen:
                self.report("Duplicate switch case value.", case)

            seen.add(key)

            self.analyze_block(case.attributes["body"], "case")

        self.analyze_block(node.attributes["default_body"], "default")

    def analyze_return(self, node):
        if self.current_function is None:
            self.report("'give' can only be used inside a function.", node)
            if node.children:
                self.infer_expression_type(node.children[0])
            return

        expected = self.current_return_type

        if expected == "void":
            if node.children:
                self.report("Void function cannot return a value.", node)
            return

        if not node.children:
            self.report("A non-void function must return a value.", node)
            return

        actual = self.infer_expression_type(node.children[0])

        if not self.is_assignable(expected, actual):
            self.report(
                f"Function '{self.current_function}' must return "
                f"'{expected}', not '{actual}'.",
                node
            )

    def infer_expression_type(self, node):
        if node is None:
            return "unknown"

        if node.kind == "literal":
            return node.attributes["literal_type"]

        if node.kind == "identifier":
            symbol = self.symbol_table.lookup(node.value)

            if symbol is None:
                self.report(
                    f"Variable '{node.value}' has not been declared.",
                    node
                )
                return "unknown"

            if symbol.symbol_type == "function":
                self.report(
                    f"Function '{node.value}' must be called.",
                    node
                )
                return "unknown"

            if symbol.symbol_type.endswith("[]"):
                self.report(f"Array '{node.value}' must be used with an index.", node)
                return "unknown"

            return symbol.symbol_type

        if node.kind == "array_access":
            return self.check_array(node.value, node.children[0], node)

        if node.kind == "unary":
            operand = self.infer_expression_type(node.children[0])

            if node.value == "not":
                if operand not in {"flag", "unknown"}:
                    self.report("'not' requires a flag operand.", node)
                return "flag"

            if operand not in self.NUMERIC_TYPES | {"unknown"}:
                self.report("Unary '-' requires a numeric operand.", node)
                return "unknown"

            return operand

        if node.kind == "binary":
            return self.check_binary(node)

        if node.kind == "cast":
            source = self.infer_expression_type(node.children[0])
            target = node.value

            valid = {
                "whole": {"whole", "decimal"},
                "decimal": {"whole", "decimal"},
                "text": {"whole", "decimal", "text", "flag"},
                "flag": {"flag"}
            }

            if source != "unknown" and source not in valid[target]:
                self.report(
                    f"Cannot cast '{source}' to '{target}'.",
                    node
                )
                return "unknown"

            return target

        if node.kind == "function_call":
            return self.check_function_call(node)

        return "unknown"

    def check_array(self, name, index, node):
        """Check an array name and its index; return the element type."""
        index_type = self.infer_expression_type(index)
        symbol = self.symbol_table.lookup(name)

        if symbol is None:
            self.report(f"Array '{name}' has not been declared.", node)
            return "unknown"

        if not symbol.symbol_type.endswith("[]"):
            self.report(f"'{name}' is not an array.", node)
            return "unknown"

        if index_type not in {"whole", "unknown"}:
            self.report("Array index must have type 'whole'.", node)

        return symbol.symbol_type[:-2]

    def check_binary(self, node):
        operator = node.value

        left = self.infer_expression_type(node.children[0])
        right = self.infer_expression_type(node.children[1])

        if "unknown" in {left, right}:
            return "unknown"

        if operator in {"+", "-", "*", "/"}:
            if left in self.NUMERIC_TYPES and right in self.NUMERIC_TYPES:
                if operator == "/" or "decimal" in {left, right}:
                    return "decimal"
                return "whole"

            if operator == "+" and left == right == "text":
                return "text"

            self.report(f"Invalid operands for '{operator}'.", node)
            return "unknown"

        if operator == "%":
            if left == right == "whole":
                return "whole"

            self.report("'%' requires two whole operands.", node)
            return "unknown"

        if operator in {"and", "or"}:
            if left == right == "flag":
                return "flag"

            self.report(f"'{operator}' requires two flag operands.", node)
            return "unknown"

        if operator in {"<", "<=", ">", ">="}:
            if (
                left in self.NUMERIC_TYPES and right in self.NUMERIC_TYPES
            ) or left == right == "text":
                return "flag"

            self.report(f"Invalid operands for '{operator}'.", node)
            return "unknown"

        if operator in {"==", "!="}:
            if self.compatible_types(left, right):
                return "flag"

            self.report(
                f"Cannot compare '{left}' with '{right}'.",
                node
            )
            return "unknown"

        return "unknown"

    def check_function_call(self, node):
        name = node.value
        symbol = self.symbol_table.lookup(name)

        actual_types = [
            self.infer_expression_type(argument)
            for argument in node.children
        ]

        if symbol is None:
            self.report(f"Function '{name}' has not been declared.", node)
            return "unknown"

        if symbol.symbol_type != "function":
            self.report(f"'{name}' is not a function.", node)
            return "unknown"

        if len(actual_types) != len(symbol.parameters):
            self.report(
                f"Function '{name}' expects {len(symbol.parameters)} "
                f"arguments but received {len(actual_types)}.",
                node
            )
            return symbol.return_type

        for index, (actual, expected) in enumerate(
            zip(actual_types, symbol.parameters), start=1
        ):
            if not self.is_assignable(expected, actual):
                self.report(
                    f"Argument {index} of '{name}' must be "
                    f"'{expected}', not '{actual}'.",
                    node
                )

        return symbol.return_type

    @staticmethod
    def compatible_types(left, right):
        if left == right:
            return True

        return (
            left in {"whole", "decimal"}
            and right in {"whole", "decimal"}
        )

    @staticmethod
    def is_assignable(target, source):
        return (
            target == source
            or (target == "decimal" and source == "whole")
        )

def main():
    """Run scanning, parsing, and then semantic analysis on a SYNORA file."""
    if len(sys.argv) != 2:
        print("Usage: python semantic_analyzer.py program.syn")
        return 2

    path = Path(sys.argv[1])
    if path.suffix.lower() != ".syn":
        print("Error: SYNORA source files must use the .syn extension.")
        return 2

    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        print(f"Error reading source file: {error}")
        return 2

    print("\n========== LEXICAL ANALYSIS ==========")
    scanner = SynoraScanner(source)
    tokens, lexical_errors = scanner.scan()

    if lexical_errors:
        for error in lexical_errors:
            print(
                f"Line {error.line}, Column {error.column}: "
                f"{error.message} | {error.text!r}"
            )
        print("\nLexical analysis failed. Syntax and semantic analysis were skipped.")
        return 1

    print(f"Lexical analysis successful. {len(tokens)} tokens found.")

    print("\n========== SYNTAX ANALYSIS + AST GENERATION ==========")
    parser = SynoraParser(tokens)
    ast = parser.parse()

    if parser.errors:
        print(f"\n{len(parser.errors)} syntax error(s) found:")
        for number, error in enumerate(parser.errors, start=1):
            print(f"{number}. {error}")
        print("\nSemantic analysis skipped because syntax errors were found.")
        return 1

    print("Syntax analysis successful. AST generated successfully.")

    print("\n========== SEMANTIC ANALYSIS ==========")
    analyzer = SynoraSemanticAnalyzer()
    errors = analyzer.analyze(ast)
    analyzer.symbol_table.display()

    if errors:
        print(f"\n{len(errors)} semantic error(s) found:")
        for number, error in enumerate(errors, start=1):
            print(f"{number}. {error}")
        print("\nSemantic analysis failed.")
        return 1

    print("No semantic errors found. Semantic analysis successful.")
    print("\nSYNORA program is lexically, syntactically, and semantically correct.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())