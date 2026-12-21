# SYNORA IDE

A local, VS Code-style web interface for the SYNORA compiler, built with FastAPI, HTML, CSS, JavaScript and Monaco Editor.

## Features
- Edit SYNORA code with syntax highlighting (Monaco; plain editor fallback if CDN is unavailable).
- Run the compiler pipeline and view compiler messages and generated C++.
- Enter program input directly in the interactive terminal; stop or clear it.
- Switch dark/light themes, open and save `.syn` files, download generated `.cpp` files, and drag the terminal divider to resize it.
- Ctrl+S saves source; Ctrl+Enter runs code.

## Interface files

| File | Purpose |
| --- | --- |
| `app.py` | FastAPI server, static files, WebSocket terminal, process management and input/output. |
| `compiler_runner.py` | Runs lexical, syntax and semantic analysis, generates C++, and compiles it using g++. |
| `requirements.txt` | Python dependencies (FastAPI and Uvicorn with WebSocket support). |
| `templates/index.html` | Page layout: explorer, editor, toolbar and terminal. |
| `static/style.css` | IDE appearance, dark/light themes and terminal styling. |
| `static/editor.js` | Editor, file open/save, C++ download, theme, resizing and WebSocket interactions. |

## Compiler files (keep your existing versions)

| File | Purpose |
| --- | --- |
| `synora_lexical_analyzer.py` | Converts source code into tokens and reports lexical errors. |
| `synora_parser.py` | Checks syntax and builds the AST. |
| `synora_compiler.py` | Performs semantic checks and manages the symbol table. |
| `synora_codegen.py` | Converts the AST into C++ code. |

The interface ZIP contains the six interface files, not the original compiler modules. Place them in the same project folder as the compiler files. Keep any other compiler dependencies in place.

## How to run on Windows

1. Extract the interface ZIP into your existing SYNORA project folder, replacing the six interface files. Keep the compiler files.
2. Install Python and ensure `g++` is available in PATH. In PowerShell, check:

```powershell
python --version
g++ --version
```

3. Open PowerShell in the project folder and install dependencies:

```powershell
python -m pip install -r requirements.txt
```

4. Start the server:

```powershell
python -m uvicorn app:app --reload
```

5. Open http://127.0.0.1:8000 in your browser. Write or open a `.syn` file and click Run. Type requested input in the terminal and press Enter. Use Stop to end a running program. Press Ctrl+C in PowerShell to stop the server.

## Notes

- Monaco loads from a CDN, so internet access is needed for its full editor features. The fallback editor works without it.
- If `g++` is not found, add its bin folder (for example `D:\msys64\ucrt64\bin`) to PATH and restart PowerShell.
- Generated C++ becomes available after code generation; compilation errors appear in the terminal.
- Run this development server locally only. It executes compiled programs and is not a secure public hosting environment.
