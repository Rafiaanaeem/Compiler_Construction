"""Compile SYNORA to an executable in the directory supplied by app.py."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import subprocess
import sys

from synora_lexical_analyzer import SynoraScanner
from synora_parser import SynoraParser
from synora_compiler import SynoraSemanticAnalyzer
from synora_codegen import SynoraCodeGenerator


def compile_program(source, directory):
    log = StringIO()
    cpp = ""
    success = False
    with redirect_stdout(log):
        try:
            print("========== LEXICAL ANALYSIS ==========")
            tokens, errors = SynoraScanner(source).scan()
            if errors:
                print("Lexical analysis failed.")
                for error in errors:
                    print(error)
                return {"success": False, "log": log.getvalue(), "cpp": cpp}
            print("Lexical analysis successful.")
            print("\n========== SYNTAX ANALYSIS ==========")
            parser = SynoraParser(tokens)
            ast = parser.parse()
            if parser.errors:
                print("Syntax analysis failed.")
                for error in parser.errors:
                    print(error)
                return {"success": False, "log": log.getvalue(), "cpp": cpp}
            print("Syntax analysis successful.")
            print("\n========== SEMANTIC ANALYSIS ==========")
            analyzer = SynoraSemanticAnalyzer()
            errors = analyzer.analyze(ast)
            analyzer.symbol_table.display()
            if errors:
                print("Semantic analysis failed.")
                for error in errors:
                    print(error)
                return {"success": False, "log": log.getvalue(), "cpp": cpp}
            print("Semantic analysis successful.")
            print("\n========== CODE GENERATION ==========")
            cpp = SynoraCodeGenerator().generate(ast)
            print("C++ code generated successfully.")
            directory = Path(directory)
            source_path = directory / "program.cpp"
            source_path.write_text(cpp, encoding="utf-8")
            exe = directory / "program.exe"
            print("\n========== C++ COMPILATION ==========")
            compiled = subprocess.run(["g++", "-std=c++17", str(source_path), "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            if compiled.returncode:
                print("C++ compilation failed.\n" + compiled.stderr)
            else:
                print("C++ compilation successful.")
                success = True
        except FileNotFoundError:
            print("Error: g++ not found. Check your PATH.")
        except subprocess.TimeoutExpired:
            print("Error: Compilation timed out.")
        except Exception as exc:
            print("Compiler error:", str(exc))
    return {"success": success, "log": log.getvalue(), "cpp": cpp}


if __name__ == "__main__":
    data = json.load(sys.stdin)
    print(json.dumps(compile_program(data["code"], data["directory"])))
