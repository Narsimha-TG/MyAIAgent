import os
import subprocess

WORKSPACE_DIR = os.path.join(os.getcwd(), "client_projects")

def init_project_workspace(project_slug: str, files: dict) -> str:
    os.makedirs(WORKSPACE_DIR, exist_ok=True)
    proj_path = os.path.join(WORKSPACE_DIR, project_slug)
    os.makedirs(proj_path, exist_ok=True)
    for filename, content in files.items():
        file_path = os.path.join(proj_path, filename)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
    if not os.path.exists(os.path.join(proj_path, ".git")):
        try:
            subprocess.run(["git", "init"], cwd=proj_path, check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "add", "."], cwd=proj_path, check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "commit", "-m", "Initial commit by AI Agent Team"], cwd=proj_path, check=True, stdout=subprocess.DEVNULL)
        except Exception as e:
            print(f"Git init note: {e}")
    return proj_path

def commit_and_push_changes(project_slug: str, message: str):
    proj_path = os.path.join(WORKSPACE_DIR, project_slug)
    if os.path.exists(os.path.join(proj_path, ".git")):
        try:
            subprocess.run(["git", "add", "."], cwd=proj_path, check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "commit", "-m", message], cwd=proj_path, check=True, stdout=subprocess.DEVNULL)
        except Exception as e:
            print(f"Git commit note: {e}")
