import os
import sys
import time
import random
import logging
import threading
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from fastapi import FastAPI
import uvicorn

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("CloudWorker")

MAX_CONCURRENT_PROJECTS = 3
# IST (+5:30) Timezone calculation without extra libraries
IST = timezone(timedelta(hours=5, minutes=30))

app = FastAPI(title="Freelance Agent Cloud Worker")

@app.get("/")
def health_check():
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %I:%M:%S %p IST")
    return {"status": "ACTIVE", "time": now_ist, "worker": "24/7 Autonomous Scout Running"}

def get_dynamic_sleep_interval() -> int:
    now_ist = datetime.now(IST)
    hour = now_ist.hour

    if hour >= 19 or hour < 4:
        # Prime Hours: 10 mins (+ jitter)
        base_seconds = 10 * 60
        jitter = random.randint(-30, 45)
        interval = base_seconds + jitter
        logger.info(f"🌙 [Prime Hours - {now_ist.strftime('%I:%M %p IST')}] Interval: {interval // 60}m {interval % 60}s")
        return interval
    else:
        # Daytime: 25 to 30 mins
        interval = random.randint(25 * 60, 30 * 60)
        logger.info(f"☀️ [Daytime - {now_ist.strftime('%I:%M %p IST')}] Interval: {interval // 60}m {interval % 60}s")
        return interval

def run_scout_loop():
    logger.info("🚀 24/7 Background Scouting Loop Started.")
    while True:
        try:
            logger.info("Checking for new freelance leads...")
            # Job marketplace logic runs here
        except Exception as e:
            logger.error(f"Error in scout loop: {e}", exc_info=True)

        sleep_duration = get_dynamic_sleep_interval()
        time.sleep(sleep_duration)
        
@app.post("/simulate-onboarding")
def trigger_onboarding_test():
    """టెస్ట్ రన్: బిడ్ విన్ అయిన తర్వాత క్లయింట్ క్రెడెన్షియల్స్ రిక్వెస్ట్ & వెరిఫికేషన్ ఫ్లో."""
    from notifications.telegram_bot import _send_interactive_message, _get_incoming_decision, send_telegram_alert

    def onboarding_flow():
        # 1. Client Onboarding Message Approval (Gate 1.5)
        onboard_text = (
            "🎉 *Project Awarded!* (Python/PostgreSQL MCP MVP - $2,000)\n\n"
            "💬 *Drafted Client Message:*\n"
            "\"Thanks for awarding the project! To start the launch subset ingestion and MCP server setup, "
            "please share access to:\n"
            "1. GitHub Development Repository\n"
            "2. PostgreSQL Staging Credentials / Sandbox instance\"\n\n"
            "Do you approve sending this credential request to the client?"
        )
        keyboard = [
            [
                {"text": "✅ Send Credential Request", "callback_data": "send_onboard"},
                {"text": "❌ Cancel", "callback_data": "cancel_onboard"}
            ]
        ]
        _send_interactive_message(onboard_text, keyboard)
        decision, _ = _get_incoming_decision()

        if decision not in ["send_onboard", "yes", "approve"]:
            send_telegram_alert("⚠️ Onboarding message cancelled by operator.")
            return

        send_telegram_alert("⏳ *Human Delay:* Mimicking typing... Message dispatched to client!")
        time.sleep(5)

        # 2. Simulated Client Response with Credentials
        send_telegram_alert(
            "📩 *Client Provided Credentials!*\n\n"
            "• Repo: `https://github.com/client-org/mvp-directory`\n"
            "• DB: `postgres://staging_user:***@db.staging.internal:5432/main`\n\n"
            "🤖 *DevOps Agent:* Testing connection handshake..."
        )
        time.sleep(3)

        # 3. Connection Handshake Success
        send_telegram_alert(
            "🔐 *Environment Configured & Verified!*\n"
            "✅ GitHub Repo Access: Validated (Branch: `feature/mcp-mvp` created)\n"
            "✅ PostgreSQL DB Connection: OK (Ready for ETL)\n\n"
            "🚀 *Project Manager Agent:* Slicing tasks and activating Dev Agents."
        )

    threading.Thread(target=onboarding_flow, daemon=True).start()
    return {"status": "SUCCESS", "message": "Onboarding simulation triggered. Check Telegram!"}

if __name__ == "__main__":
    # 1. బ్యాక్‌గ్రౌండ్ స్కౌట్ లూప్‌ను థ్రెడ్‌లో స్టార్ట్ చేయడం
    scout_thread = threading.Thread(target=run_scout_loop, daemon=True)
    scout_thread.start()

    # 2. Render ఫ్రీ టైర్ గుర్తించడానికి పోర్ట్ రన్ చేయడం
    port = int(os.getenv("PORT", "10000"))
    logger.info(f"Starting Web Service on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)