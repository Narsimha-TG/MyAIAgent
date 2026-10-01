import os
import re
import subprocess
import requests
from config.settings import GITHUB_TOKEN, GITHUB_USERNAME

def sanitize_repo_name(title: str) -> str:
    """స్పేస్‌లు, స్పెషల్ క్యారెక్టర్లను క్లీన్ చేసి GitHub repo పేరుగా మారుస్తుంది."""
    clean = re.sub(r'[^a-zA-Z0-9_\-\s]', '', title)
    slug = re.sub(r'[\s_]+', '-', clean).strip('-').lower()
    return slug or "ai-automated-project"

def push_to_github(job_title: str, workspace_dir: str) -> str:
    """Workspace కోడ్‌ను GitHub రిపోజిటరీకి పుష్ చేస్తుంది."""
    repo_name = sanitize_repo_name(job_title)
    repo_url = f"https://github.com/{GITHUB_USERNAME}/{repo_name}.git"
    auth_repo_url = f"https://{GITHUB_USERNAME}:{GITHUB_TOKEN}@github.com/{GITHUB_USERNAME}/{repo_name}.git"

    # 1. GitHub API ద్వారా రిపోజిటరీ క్రియేట్ చేయడం
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    create_url = "https://api.github.com/user/repos"
    payload = {
        "name": repo_name,
        "description": f"Automated solution for: {job_title}",
        "private": False
    }

    try:
        res = requests.post(create_url, json=payload, headers=headers, timeout=10)
        if res.status_code == 201:
            print(f"📦 Created new GitHub repository: {repo_name}")
        elif res.status_code == 422:
            print(f"ℹ️ Repository {repo_name} already exists.")
    except Exception as e:
        print(f"⚠️ Repo creation error: {e}")

    # 2. Git Init, Commit & Push
    try:
        commands = [
            ["git", "init"],
            ["git", "config", "user.name", "AI-Developer-Bot"],
            ["git", "config", "user.email", "bot@freelance-market.com"],
            ["git", "add", "."],
            ["git", "commit", "-m", f"feat: Automated build for {job_title}"],
            ["git", "branch", "-M", "main"],
            ["git", "remote", "remove", "origin"],
            ["git", "remote", "add", "origin", auth_repo_url],
            ["git", "push", "-u", "origin", "main", "--force"]
        ]

        for cmd in commands:
            subprocess.run(
                cmd,
                cwd=workspace_dir,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

        return f"https://github.com/{GITHUB_USERNAME}/{repo_name}"
    except Exception as e:
        print(f"⚠️ Git push warning: {e}")
        return repo_url