import os
from config.settings import WORKSPACE_DIR

def write_code_file(file_path: str, content: str) -> str:
    """Writes files strictly inside the safe workspace directory."""
    target = os.path.abspath(os.path.join(WORKSPACE_DIR, file_path))
    if not target.startswith(WORKSPACE_DIR):
        return "Permission Denied: Cannot write outside workspace."

    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(content)
    return f"File saved: {file_path}"

def read_code_file(file_path: str) -> str:
    """Safely reads files strictly from the workspace directory."""
    target = os.path.abspath(os.path.join(WORKSPACE_DIR, file_path))
    if not target.startswith(WORKSPACE_DIR):
        return "Permission Denied: Cannot read outside workspace."

    if not os.path.exists(target):
        return f"File not found: {file_path}"

    with open(target, "r", encoding="utf-8") as f:
        return f.read()