from pathlib import Path
import sys
import subprocess

from synora_lexical_analyzer import SynoraScanner
from synora_parser import SynoraParser
from synora_compiler import SynoraSemanticAnalyzer
class SynoraCodeGenerator:

    CPP_TYPES = {
        "whole": "int",
        "decimal": "double",
        "text": "std::string",
        "flag": "bool",
        "void": "void",
    }

    BINARY_OPS = {
        "or": "||",
        "and": "&&",
        "==": "==",
        "!=": "!=",
        "<": "<",
        "<=": "<=",
        ">": ">",
        ">=": ">=",
        "+": "+",
        "-": "-",
        "*": "*",
        "/": "/",
        "%": "%",
    }

    # Initialize the code generator.
    def __init__(self):
        self.scopes = [{}]
        self.functions = {}
        self.hoisted_globals = set()
        self.temp_counter = 0
        self.used_names = set()

    # Create a new variable scope.
    def enter_scope(self):
        self.scopes.append({})

    # Remove the current variable scope.
    def exit_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()

    # Store a variable and its data type.
    def declare_var(self, name, syn_type):
        self.scopes[-1][name] = syn_type

    # Search for a variable in available scopes.
    def lookup_var(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return "unknown"

    # Collect names to avoid temporary variable collisions.
    def collect_names(self, node):
        if node is None:
            return

        if node.kind == "identifier":
            self.used_names.add(node.value)

        if node.kind in {"declaration", "assignment", "function"}:
            self.used_names.add(node.attributes["name"])

        if node.kind == "input":
            self.used_names.add(node.value)

        if node.kind == "function":
            for param in node.attributes["parameters"]:
                self.used_names.add(param["name"])

        for child in node.children:
            self.collect_names(child)

        for key in ("then_body", "else_body", "body", "default_body"):
            for stmt in node.attributes.get(key, []):
                self.collect_names(stmt)

    # Generate a unique temporary variable name.
    def next_temp(self, prefix):
        while True:
            name = f"synora_{prefix}_{self.temp_counter}"
            self.temp_counter += 1

            if name not in self.used_names:
                self.used_names.add(name)
                return name

    # Determine the data type of an expression.
    def infer_type(self, node):
        if node is None:
            return "unknown"

        if node.kind == "literal":
            return node.attributes["literal_type"]

        if node.kind == "identifier":
            return self.lookup_var(node.value)

        if node.kind == "unary":
            if node.value == "not":
                return "flag"
            return self.infer_type(node.children[0])

        if node.kind == "cast":
            return node.value

        if node.kind == "function_call":
            info = self.functions.get(node.value)
            return info["return_type"] if info else "unknown"

        if node.kind == "binary":
            op = node.value
            left = self.infer_type(node.children[0])
            right = self.infer_type(node.children[1])

            if op in {"+", "-", "*", "/"}:
                if op == "+" and left == right == "text":
                    return "text"

                if op == "/" or "decimal" in {left, right}:
                    return "decimal"

                return "whole"

            if op == "%":
                return "whole"

            if op in {
                "and", "or", "<", "<=", ">", ">=", "==", "!="
            }:
                return "flag"

        return "unknown"

    # Collect identifiers used inside a statement.
    def _collect_identifiers_in_node(self, node, out):
        if node is None:
            return

        if node.kind == "identifier":
            out.add(node.value)

        elif node.kind == "input":
            out.add(node.value)

        elif node.kind == "assignment":
            out.add(node.attributes["name"])

        for child in node.children:
            self._collect_identifiers_in_node(child, out)

        for key in ("then_body", "else_body", "body", "default_body"):
            for stmt in node.attributes.get(key, []):
                self._collect_identifiers_in_node(stmt, out)

    # Find global variables required by functions.
    def _find_hoisted_globals(self, root):
        top_level_decls = {
            stmt.attributes["name"]
            for stmt in root.children
            if stmt.kind == "declaration"
        }

        used_in_functions = set()

        for stmt in root.children:
            if stmt.kind == "function":
                param_names = {
                    p["name"]
                    for p in stmt.attributes["parameters"]
                }

                local_refs = set()

                for body_stmt in stmt.children:
                    self._collect_identifiers_in_node(
                        body_stmt, local_refs
                    )

                used_in_functions |= local_refs - param_names

        return top_level_decls & used_in_functions

    # Determine types of global variables.
    def _resolve_hoisted_types(self, main_statements):
        saved_scopes = [s.copy() for s in self.scopes]
        result = []

        for stmt in main_statements:
            if stmt.kind == "declaration":
                name = stmt.attributes["name"]
                declared = stmt.attributes["declared_type"]

                inferred = (
                    declared
                    if declared is not None
                    else self.infer_type(stmt.children[0])
                )

                self.declare_var(name, inferred)

                if name in self.hoisted_globals:
                    result.append((name, inferred))

        self.scopes = saved_scopes
        return result

    # Generate the complete C++ program.
    def generate(self, root):
        self.scopes = [{}]
        self.functions = {}
        self.temp_counter = 0
        self.used_names = set()

        self.collect_names(root)

        function_nodes = [
            s for s in root.children
            if s.kind == "function"
        ]

        main_statements = [
            s for s in root.children
            if s.kind != "function"
        ]

        for fn in function_nodes:
            self.functions[fn.attributes["name"]] = {
                "return_type": fn.attributes["return_type"],
                "parameters": fn.attributes["parameters"],
            }

        self.hoisted_globals = self._find_hoisted_globals(root)

        lines = [
            "#include <iostream>",
            "#include <string>",
            "",
        ]

        # Declare global variables before functions.
        if self.hoisted_globals:
            hoisted_types = self._resolve_hoisted_types(
                main_statements
            )

            for name, syn_type in hoisted_types:
                cpp_type = self.CPP_TYPES.get(syn_type)

                if cpp_type is None:
                    raise ValueError(
                        f"Unknown global type: {syn_type}"
                    )

                lines.append(f"{cpp_type} {name}{{}};")
                self.declare_var(name, syn_type)

            lines.append("")

        # Generate function prototypes.
        if function_nodes:
            for fn in function_nodes:
                lines.append(
                    f"{self._function_signature(fn)};"
                )
            lines.append("")

        # Generate function definitions.
        for fn in function_nodes:
            lines.extend(self._emit_function(fn))
            lines.append("")

        # Generate the main function.
        lines.append("int main() {")
        lines.append("    std::cout << std::boolalpha;")
        lines.append("    std::cin >> std::boolalpha;")

        for stmt in main_statements:
            lines.extend(self._emit_statement(stmt, 1))

        lines.append("    return 0;")
        lines.append("}")
        lines.append("")

        return "\n".join(lines)

    # Generate a C++ function signature.
    def _function_signature(self, fn):
        ret_type = self.CPP_TYPES[
            fn.attributes["return_type"]
        ]

        name = fn.attributes["name"]

        params = ", ".join(
            f"{self.CPP_TYPES[p['type']]} {p['name']}"
            for p in fn.attributes["parameters"]
        )

        return f"{ret_type} {name}({params})"

    # Generate a C++ function definition.
    def _emit_function(self, fn):
        lines = [f"{self._function_signature(fn)} {{"]

        self.enter_scope()

        for p in fn.attributes["parameters"]:
            self.declare_var(p["name"], p["type"])

        for stmt in fn.children:
            lines.extend(self._emit_statement(stmt, 1))

        self.exit_scope()

        lines.append("}")
        return lines

    # Convert SYNORA statements into C++ statements.
    def _emit_statement(self, node, indent=1):
        pad = "    " * indent
        kind = node.kind

        # Generate variable declarations.
        if kind == "declaration":
            name = node.attributes["name"]
            declared = node.attributes["declared_type"]

            syn_type = (
                declared
                if declared is not None
                else self.infer_type(node.children[0])
            )

            expr_code = self._emit_expr(node.children[0])
            self.declare_var(name, syn_type)

            if indent == 1 and name in self.hoisted_globals:
                return [f"{pad}{name} = {expr_code};"]

            cpp_type = self.CPP_TYPES.get(syn_type)

            if cpp_type is None:
                raise ValueError(
                    f"Unknown variable type: {syn_type}"
                )

            return [
                f"{pad}{cpp_type} {name} = {expr_code};"
            ]

        # Generate assignment statements.
        if kind == "assignment":
            name = node.attributes["name"]
            expr_code = self._emit_expr(node.children[0])

            return [f"{pad}{name} = {expr_code};"]

        # Generate output statements.
        if kind == "output":
            expr_code = self._emit_expr(node.children[0])

            return [
                f"{pad}std::cout << {expr_code} << std::endl;"
            ]

        # Generate input statements.
        if kind == "input":
            return [f"{pad}std::cin >> {node.value};"]

        # Generate standalone function calls.
        if kind == "call_statement":
            call_code = self._emit_expr(node.children[0])
            return [f"{pad}{call_code};"]

        # Generate return statements.
        if kind == "return":
            if node.children:
                expr_code = self._emit_expr(node.children[0])
                return [f"{pad}return {expr_code};"]

            return [f"{pad}return;"]

        # Generate if-else statements.
        if kind == "conditional":
            cond_code = self._emit_expr(node.children[0])
            lines = [f"{pad}if ({cond_code}) {{"]

            self.enter_scope()

            for stmt in node.attributes["then_body"]:
                lines.extend(
                    self._emit_statement(stmt, indent + 1)
                )

            self.exit_scope()

            else_body = node.attributes["else_body"]

            if else_body:
                lines.append(f"{pad}}} else {{")
                self.enter_scope()

                for stmt in else_body:
                    lines.extend(
                        self._emit_statement(stmt, indent + 1)
                    )

                self.exit_scope()

            lines.append(f"{pad}}}")
            return lines

        # Generate while loops.
        if kind == "while":
            cond_code = self._emit_expr(node.children[0])
            lines = [f"{pad}while ({cond_code}) {{"]

            self.enter_scope()

            for stmt in node.attributes["body"]:
                lines.extend(
                    self._emit_statement(stmt, indent + 1)
                )

            self.exit_scope()

            lines.append(f"{pad}}}")
            return lines

        # Generate repeat loops with a fixed iteration count.
        if kind == "repeat":
            count_code = self._emit_expr(node.children[0])

            loop_var = self.next_temp("rep")
            limit_var = self.next_temp("limit")

            lines = [
                f"{pad}int {limit_var} = {count_code};",
                f"{pad}for (int {loop_var} = 0; "
                f"{loop_var} < {limit_var}; ++{loop_var}) {{"
            ]

            self.enter_scope()

            for stmt in node.attributes["body"]:
                lines.extend(
                    self._emit_statement(stmt, indent + 1)
                )

            self.exit_scope()

            lines.append(f"{pad}}}")
            return lines

        # Generate switch statements.
        if kind == "switch":
            return self._emit_switch(node, indent)

        raise ValueError(
            f"Unsupported statement: {kind}"
        )

    # Convert switch statements into C++.
    def _emit_switch(self, node, indent):
        pad = "    " * indent

        switch_expr_node = node.children[0]
        switch_type = self.infer_type(switch_expr_node)
        switch_expr = self._emit_expr(switch_expr_node)

        cases = node.children[1:]
        default_body = node.attributes["default_body"]

        # Use native C++ switch for integral types.
        if switch_type in {"whole", "flag"}:
            lines = [f"{pad}switch ({switch_expr}) {{"]

            for case in cases:
                lit_code = self._emit_expr(case.children[0])

                lines.append(
                    f"{pad}    case {lit_code}: {{"
                )

                self.enter_scope()

                for stmt in case.attributes["body"]:
                    lines.extend(
                        self._emit_statement(stmt, indent + 2)
                    )

                self.exit_scope()

                lines.append(f"{pad}        break;")
                lines.append(f"{pad}    }}")

            if default_body:
                lines.append(f"{pad}    default: {{")
                self.enter_scope()

                for stmt in default_body:
                    lines.extend(
                        self._emit_statement(stmt, indent + 2)
                    )

                self.exit_scope()

                lines.append(f"{pad}        break;")
                lines.append(f"{pad}    }}")

            lines.append(f"{pad}}}")
            return lines

        # Use if-else for text and decimal switches.
        sw_var = self.next_temp("sw")
        cpp_type = self.CPP_TYPES.get(switch_type)

        if cpp_type is None:
            raise ValueError(
                f"Unsupported switch type: {switch_type}"
            )

        lines = [
            f"{pad}{{",
            f"{pad}    {cpp_type} {sw_var} = {switch_expr};"
        ]

        self.enter_scope()

        # Handle a switch containing only default.
        if not cases:
            for stmt in default_body:
                lines.extend(
                    self._emit_statement(stmt, indent + 1)
                )

            self.exit_scope()
            lines.append(f"{pad}}}")
            return lines

        for idx, case in enumerate(cases):
            lit_code = self._emit_expr(case.children[0])
            keyword = "if" if idx == 0 else "else if"

            lines.append(
                f"{pad}    {keyword} ({sw_var} == {lit_code}) {{"
            )

            self.enter_scope()

            for stmt in case.attributes["body"]:
                lines.extend(
                    self._emit_statement(stmt, indent + 2)
                )

            self.exit_scope()
            lines.append(f"{pad}    }}")

        if default_body:
            lines.append(f"{pad}    else {{")
            self.enter_scope()

            for stmt in default_body:
                lines.extend(
                    self._emit_statement(stmt, indent + 2)
                )

            self.exit_scope()
            lines.append(f"{pad}    }}")

        self.exit_scope()
        lines.append(f"{pad}}}")

        return lines

    # Convert SYNORA expressions into C++ expressions.
    def _emit_expr(self, node):
        kind = node.kind

        if kind == "literal":
            return self._emit_literal(node)

        if kind == "identifier":
            return node.value

        if kind == "function_call":
            args = ", ".join(
                self._emit_expr(arg)
                for arg in node.children
            )

            return f"{node.value}({args})"

        if kind == "cast":
            return self._emit_cast(node)

        if kind == "unary":
            op = "!" if node.value == "not" else "-"
            child_code = self._emit_expr(node.children[0])

            return f"({op}({child_code}))"

        if kind == "binary":
            op = node.value
            cpp_op = self.BINARY_OPS[op]

            left_node = node.children[0]
            right_node = node.children[1]

            left_type = self.infer_type(left_node)
            right_type = self.infer_type(right_node)

            left_code = self._emit_expr(left_node)
            right_code = self._emit_expr(right_node)

            # Preserve decimal division in SYNORA.
            if op == "/" and left_type == right_type == "whole":
                left_code = f"static_cast<double>({left_code})"

            # Preserve the original AST expression structure.
            return f"({left_code} {cpp_op} {right_code})"

        raise ValueError(
            f"Unsupported expression: {kind}"
        )

    # Convert SYNORA type casting into C++.
    def _emit_cast(self, node):
        target = node.value
        source_node = node.children[0]

        source_type = self.infer_type(source_node)
        expr_code = self._emit_expr(source_node)

        if target == "whole":
            return f"static_cast<int>({expr_code})"

        if target == "decimal":
            return f"static_cast<double>({expr_code})"

        if target == "flag":
            return f"static_cast<bool>({expr_code})"

        if target == "text":
            if source_type == "text":
                return expr_code

            if source_type == "flag":
                return (
                    f'({expr_code} ? std::string("true") '
                    f': std::string("false"))'
                )

            return f"std::to_string({expr_code})"

        raise ValueError(
            f"Unsupported cast: {target}"
        )

    # Convert SYNORA literal values into C++ literals.
    @staticmethod
    def _emit_literal(node):
        lit_type = node.attributes["literal_type"]
        val = node.value

        if lit_type == "whole":
            return str(val)

        if lit_type == "decimal":
            return str(val)

        if lit_type == "flag":
            return "true" if val else "false"

        if lit_type == "text":
            escaped = (
                str(val)
                .replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t")
            )

            return f'std::string("{escaped}")'

        raise ValueError(
            f"Unsupported literal type: {lit_type}"
        )


# Compile the generated C++ code using g++.
def compile_cpp(out_path):
    exe_path = out_path.with_suffix(".exe").resolve()

    try:
        result = subprocess.run(
            [
                "g++",
                "-std=c++17",
                str(out_path),
                "-o",
                str(exe_path)
            ],
            capture_output=True,
            text=True
        )

    except FileNotFoundError:
        print("Error: g++ is not installed or not in PATH.")
        return 1

    if result.returncode != 0:
        print("\nC++ compilation failed:")
        print(result.stderr)
        return 1

    print("\n========== C++ COMPILATION ==========")
    print("C++ compilation successful.")

    # Execute the compiled program.
    print("\n========== PROGRAM OUTPUT ==========")

    result = subprocess.run([str(exe_path)])

    return result.returncode


# Run the SYNORA compiler pipeline.
# Run the SYNORA compiler pipeline.
def main():
    if len(sys.argv) not in {2, 3}:
        print(
            "Usage: python synora_codegen.py "
            "program.syn [output.cpp]"
        )
        return 2

    path = Path(sys.argv[1])

    if path.suffix.lower() != ".syn":
        print("Error: Source file must use .syn extension.")
        return 2

    try:
        source = path.read_text(encoding="utf-8-sig")

    except (OSError, UnicodeError) as error:
        print(f"Error reading source file: {error}")
        return 2

    # Perform lexical analysis.
    print("========== LEXICAL ANALYSIS ==========")

    scanner = SynoraScanner(source)
    tokens, lexical_errors = scanner.scan()

    if lexical_errors:
        print("Lexical analysis failed.")
        for error in lexical_errors:
            print(
                f"Line {error.line}, Column {error.column}: "
                f"{error.message} | {error.text!r}"
            )
        return 1

    print("Lexical analysis successful.")

    # Perform syntax analysis and generate AST.
    print("\n========== SYNTAX ANALYSIS ==========")

    parser = SynoraParser(tokens)
    ast = parser.parse()

    if parser.errors:
        print("Syntax analysis failed.")
        print(parser.errors)
        return 1

    print("Syntax analysis successful.")
    print("AST generated successfully.")

    # Perform semantic analysis.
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

    print("Semantic analysis successful.")

    # Generate C++ code from the AST.
    print("\n========== CODE GENERATION ==========")

    generator = SynoraCodeGenerator()

    try:
        cpp_code = generator.generate(ast)

    except (ValueError, KeyError, IndexError) as error:
        print(f"Code generation failed: {error}")
        return 1

    out_path = (
        Path(sys.argv[2])
        if len(sys.argv) == 3
        else path.with_suffix(".cpp")
    )

    if out_path.suffix.lower() != ".cpp":
        print("Error: Output file must use .cpp extension.")
        return 2

    try:
        out_path.write_text(cpp_code, encoding="utf-8")

    except OSError as error:
        print(f"Error writing C++ file: {error}")
        return 1

    print(f"C++ code generated successfully: {out_path}")
    print("\n========== GENERATED C++ CODE ==========")
    print(cpp_code)

    # Compile and execute the generated C++ program.
    return compile_cpp(out_path)


if __name__ == "__main__":
    raise SystemExit(main())