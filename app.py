"""Local SYNORA IDE: WebSocket terminal and compiler service."""
import asyncio
import codecs
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent
app = FastAPI(title="SYNORA IDE")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.get("/")
def home():
    return FileResponse(BASE / "templates" / "index.html")


def compile_source(code, directory):
    """Compile in a separate process; keep compiler messages out of the terminal stream."""
    result = subprocess.run([sys.executable, str(BASE / "compiler_runner.py")],
                            input=json.dumps({"code": code, "directory": directory}),
                            capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=30, cwd=BASE)
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:] or "Compiler process failed.")
    return json.loads(result.stdout)


def read_output(process, loop, queue):
    """Read available bytes without waiting for a newline (supports input prompts)."""
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        while True:
            chunk = process.stdout.read1(4096)
            if not chunk:
                break
            value = decoder.decode(chunk)
            if value:
                loop.call_soon_threadsafe(queue.put_nowait, value)
        tail = decoder.decode(b"", final=True)
        if tail:
            loop.call_soon_threadsafe(queue.put_nowait, tail)
    except (OSError, ValueError):
        pass
    finally:
        loop.call_soon_threadsafe(queue.put_nowait, None)


@app.websocket("/terminal")
async def terminal(ws: WebSocket):
    await ws.accept()
    process = None
    tasks = []
    try:
        request = await ws.receive_json()
        code = request.get("code", "")
        if not isinstance(code, str) or not code.strip() or len(code) > 50000:
            await ws.send_json({"type": "error", "text": "Enter valid SYNORA code (maximum 50,000 characters)."})
            return
        await ws.send_json({"type": "status", "text": "Compiling..."})
        with tempfile.TemporaryDirectory(prefix="synora_") as directory:
            try:
                result = await asyncio.to_thread(compile_source, code, directory)
                await ws.send_json({"type": "compiled", "log": result["log"], "cpp": result["cpp"], "success": result["success"]})
                if not result["success"]:
                    await ws.send_json({"type": "done", "text": "Compilation failed"})
                    return
                process = subprocess.Popen([str(Path(directory) / "program.exe")], stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=directory)
                await ws.send_json({"type": "running", "text": "Program running"})
                queue = asyncio.Queue()
                loop = asyncio.get_running_loop()
                threading.Thread(target=read_output, args=(process, loop, queue), daemon=True).start()

                async def send_output():
                    while True:
                        value = await queue.get()
                        if value is None:
                            return
                        await ws.send_json({"type": "output", "text": value})

                async def receive_input():
                    while True:
                        message = await ws.receive_json()
                        if message.get("type") == "stop":
                            if process.poll() is None:
                                process.kill()
                            return
                        if message.get("type") == "input":
                            value = message.get("text", "")
                            if isinstance(value, str) and len(value) <= 4096:
                                try:
                                    process.stdin.write((value + "\n").encode("utf-8"))
                                    process.stdin.flush()
                                except (BrokenPipeError, OSError, ValueError):
                                    return

                tasks = [asyncio.create_task(send_output()), asyncio.create_task(receive_input())]
                done, _ = await asyncio.wait(tasks, timeout=300, return_when=asyncio.FIRST_COMPLETED)
                if not done:
                    if process.poll() is None:
                        process.kill()
                    await ws.send_json({"type": "error", "text": "Execution timed out (5 minutes)."})
                elif tasks[0] in done:
                    await tasks[0]
                    await asyncio.to_thread(process.wait)
                    await ws.send_json({"type": "done", "text": "Finished" if process.returncode == 0 else f"Exit code {process.returncode}"})
                else:
                    await tasks[1]
                    await ws.send_json({"type": "done", "text": "Stopped"})
            finally:
                for task in tasks:
                    task.cancel()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                if process is not None:
                    if process.poll() is None:
                        process.kill()
                    await asyncio.to_thread(process.wait)
                    if process.stdin:
                        process.stdin.close()
                    if process.stdout:
                        process.stdout.close()
    except WebSocketDisconnect:
        pass
    except (Exception, asyncio.TimeoutError) as exc:
        try:
            await ws.send_json({"type": "error", "text": f"Error: {exc}"})
        except Exception:
            pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass
