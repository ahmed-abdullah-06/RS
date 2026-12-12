# ============================================================
#  R.S. - Red Shirt AI Agent
#  code_runner.py — code execution for the code-assistant agent
#
#  OpenJarvis ships a CodeAct agent that writes and RUNS code.
#  RS gets the same idea, with rails:
#    · everything executes inside workspace/ (never the project root)
#    · hard timeout, output capped, process tree killed on hang
#    · obviously destructive commands are blocked and reported back
#      to the model so it can propose a safer alternative
# ============================================================

import os
import re
import sys
import signal
import subprocess

import config


WORKSPACE      = config.WORKSPACE_DIR
DEFAULT_TIMEOUT = 60        # seconds
MAX_OUTPUT      = 6000      # characters returned to the model

# Commands nobody should let an AI run unattended.
DANGEROUS = [
    r"\brm\s+-rf?\b",              r"\brmdir\s+/s\b",
    r"\bRemove-Item\b.*-Recurse",  r"\bdel\s+/[a-z]*[qs]",
    r"\bformat\s+[a-z]:",          r"\bdiskpart\b",
    r"\bmkfs",                     r"\bshutdown\b",
    r"\bRestart-Computer\b",       r"\bStop-Computer\b",
    r"\bdel\s+\*",                 r"Remove-Item\s+\*",
    r"\bgit\s+push\b.*--force",    r"\bdrop\s+(table|database)\b",
    r":\(\)\s*\{.*\|.*&.*\}",      # fork bomb
]


def _guard(code):
    """Returns (allowed, reason)."""
    for pattern in DANGEROUS:
        if re.search(pattern, code, re.IGNORECASE):
            return False, (f"Blocked: matches destructive pattern '{pattern}'. "
                           f"I don't run that without you doing it yourself, sir.")
    return True, ""


def _clean(output):
    """Trims and bounds captured output."""
    output = (output or "").strip()
    if len(output) > MAX_OUTPUT:
        output = output[:MAX_OUTPUT] + "\n… [output truncated]"
    return output


def _run(cmd, timeout=DEFAULT_TIMEOUT):
    """
    Runs a command in the workspace with a hard timeout.
    Never raises — always returns a string.
    """
    if not os.path.isdir(WORKSPACE):
        os.makedirs(WORKSPACE, exist_ok=True)

    try:
        proc = subprocess.Popen(
            cmd, cwd=WORKSPACE,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace",
            creationflags=(getattr(subprocess, "CREATE_NO_WINDOW", 0)
                           | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)),
        )
    except Exception as e:
        return f"Could not start process: {e}"

    try:
        out, _ = proc.communicate(timeout=timeout)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        return (f"Timed out after {timeout}s and was killed. "
                f"Long-running work should be split into smaller steps.")
    except Exception as e:
        _kill_tree(proc)
        return f"Execution error: {e}"

    out = _clean(out)
    head = f"Exit code {code}"
    if out:
        return f"{head}:\n{out}"
    return f"{head} (no output)"


def _kill_tree(proc):
    """Kills the process and its children (Windows job-safe as possible)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


# ============================================================
#  PUBLIC API (also exposed as agent tools)
# ============================================================

def run_python(code, timeout=DEFAULT_TIMEOUT):
    """Executes a Python snippet inside the workspace."""
    ok, reason = _guard(code)
    if not ok:
        return reason
    timeout = max(5, min(int(timeout or DEFAULT_TIMEOUT), 300))
    return _run([sys.executable, "-c", code], timeout)


def run_python_file(filename, timeout=DEFAULT_TIMEOUT):
    """Executes a .py file that lives in the workspace."""
    path = os.path.join(WORKSPACE, os.path.basename(str(filename)))
    if not os.path.exists(path):
        return f"Not found in workspace: {filename}"
    timeout = max(5, min(int(timeout or DEFAULT_TIMEOUT), 300))
    return _run([sys.executable, os.path.basename(path)], timeout)


def run_shell(command, timeout=DEFAULT_TIMEOUT):
    """Executes a shell command (PowerShell on Windows) in the workspace."""
    ok, reason = _guard(str(command))
    if not ok:
        return reason
    timeout = max(5, min(int(timeout or DEFAULT_TIMEOUT), 300))

    if os.name == "nt":
        return _run(["powershell", "-NoProfile", "-NonInteractive",
                     "-ExecutionPolicy", "Bypass", "-Command", str(command)],
                    timeout)
    return _run(["bash", "-lc", str(command)], timeout)


def write_file(filename, content=""):
    """Writes a file into the workspace (never escapes it)."""
    name = os.path.basename(str(filename).replace("\\", "/").split("/")[-1])
    if not name:
        return "Invalid filename."
    path = os.path.join(WORKSPACE, name)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(content or ""))
        return f"Saved {name} ({len(str(content or ''))} chars) in the workspace."
    except Exception as e:
        return f"Could not write {name}: {e}"


def read_file(filename):
    """Reads a workspace file."""
    name = os.path.basename(str(filename).replace("\\", "/").split("/")[-1])
    path = os.path.join(WORKSPACE, name)
    if not os.path.exists(path):
        return f"Not found in workspace: {name}"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return _clean(f.read())
    except Exception as e:
        return f"Could not read {name}: {e}"


def list_workspace():
    """Lists what's in the workspace with sizes."""
    try:
        entries = sorted(os.listdir(WORKSPACE))
    except Exception as e:
        return f"Could not list workspace: {e}"
    if not entries:
        return f"Workspace is empty ({WORKSPACE})."

    lines = [f"Workspace: {WORKSPACE}"]
    for name in entries:
        full = os.path.join(WORKSPACE, name)
        if os.path.isdir(full):
            lines.append(f"  📁 {name}/")
        else:
            lines.append(f"  📄 {name}  ({os.path.getsize(full)} bytes)")
    return "\n".join(lines)
