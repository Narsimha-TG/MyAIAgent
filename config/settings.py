import os
from dotenv import load_dotenv

load_dotenv(override=True)

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=ROOT_DIR / ".env", override=True)

WORKSPACE_DIR = os.path.join(ROOT_DIR, "workspace")
STATE_FILE = os.path.join(ROOT_DIR, "core", "agent_state.json")

# Base Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_DIR = os.path.join(BASE_DIR, "workspace")
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "freelance_agent.db")

os.makedirs(WORKSPACE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

# Core API Keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# GitHub Credentials
GITHUB_USERNAME = os.getenv("GITHUB_USERNAME", "Narsimha-TG")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

# Gmail Listener Credentials
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

# PayPal Config
PAYPAL_MODE = os.getenv("PAYPAL_MODE", "sandbox")
PAYPAL_CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID", "")
PAYPAL_CLIENT_SECRET = os.getenv("PAYPAL_CLIENT_SECRET", "")

# Execution Security Rules
SAFE_COMMANDS = [
    "git status",
    "git diff",
    "pytest",
    "pytest backend/test_api.py",
    "python -m pytest",
    "python -m pytest backend/test_api.py",
    "python -m unittest"
]
BLOCKED_PATTERNS = ["rm -rf", "sudo", "format", "del /f", ":(){ :|:& };:"]
STATE_FILE = os.path.join(ROOT_DIR, "core", "agent_state.json")

NGROK_AUTHTOKEN = os.getenv("NGROK_AUTHTOKEN", "")