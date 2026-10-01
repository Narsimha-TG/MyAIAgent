import os
import subprocess
from config.settings import WORKSPACE_DIR, SAFE_COMMANDS, BLOCKED_PATTERNS

def run_command(command: str) -> str:
    """Runs verified terminal commands safely inside workspace."""
    cmd_clean = command.strip()

    # Block dangerous commands
    if any(b in cmd_clean.lower() for b in BLOCKED_PATTERNS):
        return "Blocked: Dangerous command pattern detected."

    if not os.path.exists(WORKSPACE_DIR):
        os.makedirs(WORKSPACE_DIR, exist_ok=True)

    try:
        res = subprocess.run(
            cmd_clean,
            shell=True,
            cwd=WORKSPACE_DIR,
            capture_output=True,
            text=True,
            timeout=60
        )
        if res.returncode == 0:
            return res.stdout.strip() or "Command completed successfully with no output."
        return f"Error ({res.returncode}): {res.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return "Execution timed out (exceeded 60s limit)."
    except Exception as e:
        return f"Execution error: {str(e)}"