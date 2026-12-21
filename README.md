# SYNORA IDE

A web-based IDE for the SYNORA compiler, built with FastAPI, HTML, CSS and JavaScript.

## Files

| File | Purpose |
|---|---|
| `app.py` | FastAPI server and interactive terminal connection. |
| `compiler_runner.py` | Runs compiler stages and executes generated C++. |
| `requirements.txt` | Python dependencies. |
| `templates/index.html` | IDE page layout. |
| `static/style.css` | Interface styling and themes. |
| `static/editor.js` | Editor, file controls and terminal interactions. |
| `synora_lexical_analyzer.py` | scanner code. |
| `synora_parser.py` | Checks syntax and builds the AST. |
| `synora_compiler.py` | Performs semantic analysis. |
| `synora_codegen.py` | Generates C++ code. |

Keep the existing compiler files alongside `app.py`.

## Run

Requirements: Python and g++ (in PATH).

Open PowerShell in the project folder:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000 and click **Run**. Enter program input in the terminal. Press Ctrl+C in PowerShell to stop the server.