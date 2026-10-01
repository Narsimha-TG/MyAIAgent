import os

# 1. Directories Structure
directories = [
    "config",
    "core",
    "tools",
    "notifications",
    "workspace",
    "data"
]

# 2. Files & Boilerplate Code
files = {
    ".env": """GEMINI_API_KEY=your_gemini_api_key_here
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
""",

    "requirements.txt": """crewai
crewai-tools
langchain-google-genai
python-dotenv
requests
plyer
""",

    "config/settings.py": '''import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_DIR = os.path.join(BASE_DIR, "workspace")
DB_PATH = os.path.join(BASE_DIR, "data", "freelance_agent.db")

os.makedirs(WORKSPACE_DIR, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SAFE_COMMANDS = ["git status", "git diff", "pytest", "python -m unittest"]
BLOCKED_PATTERNS = ["rm -rf", "sudo", "format", "del /f"]
''',

    "core/state.py": '''import threading

state_lock = threading.Lock()
agent_state = {
    "status": "IDLE",
    "current_agent": None,
    "current_task": "No active tasks",
    "started_at": None,
}

def update_state(**kwargs):
    with state_lock:
        for k, v in kwargs.items():
            agent_state[k] = v

def get_state():
    with state_lock:
        return agent_state.copy()
''',

    "tools/file_tools.py": '''import os
from config.settings import WORKSPACE_DIR
from crewai.tools import tool

@tool("Write Code File")
def write_code_file(file_path: str, content: str) -> str:
    """Writes files strictly inside the safe workspace directory."""
    target = os.path.abspath(os.path.join(WORKSPACE_DIR, file_path))
    if not target.startswith(WORKSPACE_DIR):
        return "Permission Denied: Cannot write outside workspace."

    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(content)
    return f"File saved: {file_path}"
''',

    "tools/command_tools.py": '''import subprocess
from config.settings import WORKSPACE_DIR, SAFE_COMMANDS, BLOCKED_PATTERNS
from crewai.tools import tool

@tool("Execute Terminal Command")
def run_command(command: str) -> str:
    """Runs verified terminal commands safely inside workspace."""
    if any(b in command.lower() for b in BLOCKED_PATTERNS):
        return "Blocked: Dangerous command pattern detected."

    try:
        res = subprocess.run(
            command,
            shell=True,
            cwd=WORKSPACE_DIR,
            capture_output=True,
            text=True,
            timeout=60
        )
        return res.stdout if res.returncode == 0 else f"Error ({res.returncode}): {res.stderr}"
    except Exception as e:
        return f"Execution error: {str(e)}"
''',

    "notifications/telegram_bot.py": '''import requests
from config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

API_BASE = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

def send_telegram_alert(text: str):
    """Sends simple notification to Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        requests.post(
            f"{API_BASE}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "Markdown"},
            timeout=10
        )
    except Exception as e:
        print(f"Telegram notification error: {e}")
''',

    "main.py": '''import os
from datetime import datetime
from config.settings import GEMINI_API_KEY
from core.state import update_state
from tools.file_tools import write_code_file
from tools.command_tools import run_command
from notifications.telegram_bot import send_telegram_alert

from crewai import Agent, Task, Crew, Process
from langchain_google_genai import ChatGoogleGenerativeAI

if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
    print("⚠️ Please add your GEMINI_API_KEY in the .env file first!")
    exit(1)

# Initialize Gemini LLM
llm = ChatGoogleGenerativeAI(
    model="gemini-1.5-flash",
    google_api_key=GEMINI_API_KEY,
    temperature=0.2
)

# Developer Agent
developer = Agent(
    role="System Developer",
    goal="Safely build software projects and write clean code in the workspace",
    backstory="You are an autonomous senior developer who carefully creates files and executes commands.",
    tools=[write_code_file, run_command],
    llm=llm,
    verbose=True
)

# Default Test Task
test_task = Task(
    description="Create a python file named 'test_app.py' inside workspace that prints 'Hello from Autonomous AI Agent!' and then run it with 'python test_app.py'.",
    expected_output="Confirmation of file creation and output of the execution.",
    agent=developer
)

crew = Crew(
    agents=[developer],
    tasks=[test_task],
    process=Process.sequential
)

if __name__ == "__main__":
    print("🚀 Agent starting task execution...")
    update_state(status="RUNNING", current_agent="System Developer", started_at=datetime.now())
    send_telegram_alert("🚀 Agent has started the task!")

    try:
        result = crew.kickoff()
        print("\\n✅ Execution Completed Successfully!\\n")
        print(result)
        send_telegram_alert(f"✅ Agent Completed Task Successfully!\\n\\n{result}")
    except Exception as e:
        print(f"❌ Execution Failed: {e}")
        send_telegram_alert(f"❌ Agent Error: {e}")
'''
}

def setup():
    print("📦 Creating directories...")
    for d in directories:
        os.makedirs(d, exist_ok=True)
        print(f"  + {d}/")

    print("\n📄 Creating boilerplate files...")
    for path, content in files.items():
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"  + {path}")
        else:
            print(f"  ~ {path} (already exists, skipping)")

    print("\n🎉 Project structure setup completed successfully!")

if __name__ == "__main__":
    setup()