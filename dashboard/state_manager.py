import os
import json
import time
import tempfile
import threading

STATE_FILE = os.path.abspath("dashboard/agent_state.json")
_file_lock = threading.Lock()

DEFAULT_STATE = {
    "agent_status": "Idle",
    "current_job": "Waiting for scout cycle...",
    "demand_score": 0,
    "current_bid": 0.0,
    "total_earnings_potential": 0.0,
    "deployed_repos": [],
    "logs": ["[INIT] Dashboard initialized."]
}

def load_state() -> dict:
    with _file_lock:
        if not os.path.exists(STATE_FILE):
            save_state_atomic(DEFAULT_STATE)
            return DEFAULT_STATE.copy()
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return DEFAULT_STATE.copy()

def save_state_atomic(state: dict):
    """Atomic write to prevent file corruption during concurrent operations."""
    dir_name = os.path.dirname(STATE_FILE)
    os.makedirs(dir_name, exist_ok=True)
    
    with tempfile.NamedTemporaryFile("w", dir=dir_name, delete=False, encoding="utf-8") as tf:
        json.dump(state, tf, indent=2)
        temp_path = tf.name

    os.replace(temp_path, STATE_FILE)

def update_agent_status(status: str, log_msg: str = None, **kwargs):
    with _file_lock:
        # Load current state
        if not os.path.exists(STATE_FILE):
            state = DEFAULT_STATE.copy()
        else:
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    state = json.load(f)
            except Exception:
                state = DEFAULT_STATE.copy()

        state["agent_status"] = status
        
        if log_msg:
            timestamp = time.strftime("%H:%M:%S")
            state["logs"].insert(0, f"[{timestamp}] {log_msg}")
            state["logs"] = state["logs"][:25]  # Keep latest 25 logs

        for key, val in kwargs.items():
            if key == "add_repo":
                if "deployed_repos" not in state:
                    state["deployed_repos"] = []
                if val and val not in state["deployed_repos"]:
                    state["deployed_repos"].insert(0, val)
            else:
                state[key] = val

        save_state_atomic(state)