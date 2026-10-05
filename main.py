import threading
import os
import re
import time
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime
from dotenv import load_dotenv
import traceback
import logging

logger = logging.getLogger(__name__)

load_dotenv(override=True)

# --- RENDER HEALTH CHECK SERVER ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'AI Freelance Agent Engine Live')

    def log_message(self, format, *args):
        return


def run_health_server():
    server = HTTPServer(('0.0.0.0', 10000), HealthCheckHandler)
    server.serve_forever()

threading.Thread(target=run_health_server, daemon=True).start()
print("Started HTTP Health-Check Port on 10000 for Render Web Service")


from core.state import update_state
from notifications.telegram_bot import (
    send_telegram_alert,
    queue_bid_for_approval,
    JOB_QUEUE,
    BASE_URL
)
from core.pipeline import run_freelance_lifecycle
from tools.scraper_tools import fetch_latest_freelance_jobs

SEEN_JOB_TITLES = set()


def calculate_project_metrics(job: dict) -> dict:
    budget_val = job.get("budget", 250.0)
    if isinstance(budget_val, (int, float)):
        bid = float(budget_val)
    else:
        digits = [c for c in str(budget_val) if c.isdigit() or c == "."]
        bid = float("".join(digits)) if digits else 250.0

    hours = max(8, round(bid / 30.0))
    days = max(1, round(hours / 8.0))
    return {"hearstime": hours, "hours": hours, "days": days, "bid": bid}


def create_proposal_for_job(name: dict, metrics: dict) -> str:
    title = name.get("title", "Project")
    return f"Autonomous delivery for {title} with custom FastAPI endpoints, tests, and interactive demo."


def send_telegram_error_alert(error_title: str, exc: Exception, context_info: str = ""):
    """బ్యాక్‌గ్రౌండ్ త్రెడ్ క్రాష్ అయినప్పుడు టెలిగ్రామ్‌కు ఎర్రర్ అలర్ట్ పంపుతుంది."""
    tb_snippet = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-250:]
    alert_msg = (
        f"🚨 *{error_title}*\n\n"
        f"*Context:* {context_info}\n"
        f"*Error:* `{str(exc)[:120]}`\n\n"
        f"*Trace:*\n`{tb_snippet}`"
    )
    send_telegram_alert(alert_msg)

def start_telegram_approval_listener():
    last_id = 0
    while True:
        try:
            url = f"{BASE_URL}/getUpdates"
            params = {"offset": last_id + 1 if last_id else 0, "timeout": 20}
            res = requests.get(url, params=params, timeout=25).json()

            if res.get("ok") and res.get("result"):
                for upd in res["result"]:
                    last_id = upd["update_id"]
                    if "callback_query" in upd:
                        cb = upd["callback_query"]
                        data = cb.get("data", "")
                        cb_id = cb.get("id")

                        # బటన్ క్లిక్ లోడింగ్ ఆగడానికి
                        try:
                            requests.post(
                                f"{BASE_URL}/answerCallbackQuery",
                                json={"callback_query_id": cb_id, "text": "Action Recorded!"},
                                timeout=5
                            )
                        except Exception:
                            pass

                        # 1. అప్రూవ్ చేసినప్పుడు
                        if data.startswith("bid_approve"):
                            job_id = data.replace("bid_approve_", "") if "_" in data else "default"
                            if job_id in JOB_QUEUE and JOB_QUEUE[job_id]["status"] == "PENDING":
                                item = JOB_QUEUE[job_id]
                                item["status"] = "APPROVED"
                                target_job = item["job_data"]
                                budget = item["budget"]

                                print(f"\n⚡ [QUEUE DISPATCH] Approved: {target_job.get('title')}")
                                send_telegram_alert(f"🚀 *Bid Approved!*\nInitiating lifecycle for: {target_job.get('title')}")

                                def execute_job(j, b):
                                    try:
                                        run_freelance_lifecycle(
                                            job_title=j.get("title", "Project"),
                                            job_summary=j.get("summary", j.get("title", "")),
                                            agreed_budget=b,
                                            client_email="client.demo@example.com",
                                            job_url=j.get("url", j.get("link", "https://www.upwork.com"))
                                        )
                                    except Exception as lifecycle_err:
                                        logger.error(f"❌ Background lifecycle failed: {lifecycle_err}")
                                        send_telegram_error_alert(
                                            error_title="Lifecycle Thread Crash",
                                            exc=lifecycle_err,
                                            context_info=f"Project: {j.get('title')}"
                                        )

                                threading.Thread(target=execute_job, args=(target_job, budget), daemon=True).start()

                        # 2. రిజెక్ట్ / స్కిప్ చేసినప్పుడు (ఇక్కడ అలర్ట్ జోడించబడింది)
                        elif data.startswith("bid_reject"):
                            job_id = data.replace("bid_reject_", "") if "_" in data else "default"
                            title = "Project"
                            if job_id in JOB_QUEUE:
                                JOB_QUEUE[job_id]["status"] = "REJECTED"
                                title = JOB_QUEUE[job_id].get("job_data", {}).get("title", "Project")
                            
                            print(f"\n⛔ JOB {job_id} rejected by operator.")
                            # 👈 టెలిగ్రామ్‌కు రెస్పాన్స్ పంపడం
                            send_telegram_alert(f"⛔ *Bid Skipped / Rejected*\nIgnored lead: {title}")

        except Exception as e:
            logger.error(f"Telegram listener polling error: {e}")
            time.sleep(5)

threading.Thread(target=start_telegram_approval_listener, daemon=True).start()
print("🛰️️ Asynchronous Telegram Approval Listener Started!")

if __name__ == "__main__":
    print("\uf822 AI Freelance Scout Engine Running 24/7...")
    while True:
        try:
            print("\n" + "="*50)
            print("\uf51d Scouting live freelance markets...")
            jobs = fetch_latest_freelance_jobs(keyword="python automation", max_results=5) or []
            if not jobs:
                jobs = fetch_latest_freelance_jobs(keyword="python", max_results=5) or []

            new_count = 0
            for job in jobs:
                title = job.get("title", "")
                if title in SEEN_JOB_TITLES:
                    continue

                SEEN_JOB_TITLES.add(title)
                new_count += 1
                metrics = calculate_project_metrics(job)
                proposal_text = create_proposal_for_job(job, metrics)

                queue_bid_for_approval(job_data=job, budget=metrics["bid"], summary=proposal_text)
                time.sleep(2)

            if new_count == 0:
                print("\u02bc No new freelance opportunities at this cycle.")

            print("\u0876 Waiting 10 minutes before next market scan...")
            time.sleep(600)
        except Exception as e:
            print(f"\u26a0 Error in scout cycle: {e}")
            time.sleep(120)
