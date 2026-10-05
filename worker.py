import os
import sys
import time
import random
import logging
import threading
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn
from contextlib import asynccontextmanager
from db import is_job_seen, mark_job_seen, get_daily_bid_count, increment_daily_bid_count

# రూట్ పాత్ లోడింగ్
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.pipeline import run_freelance_lifecycle

# లాగింగ్ సెటప్
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("AutonomousWorker")

IST = timezone(timedelta(hours=5, minutes=30))
app = FastAPI(title="Freelance AI Agent Service")

# కాంకరెంట్ జాబ్స్ క్లాష్ కాకుండా జాబ్ లాక్
JOB_LOCK = threading.Lock()

# --- Static Demo Hosting Setup ---
# ప్రాజెక్ట్స్ క్లయింట్ లేదా వర్క్‌స్పేస్ లో ఉన్నా ప్రొవైడ్ చేయడం
base_dir = os.path.dirname(os.path.abspath(__file__))
client_projects_dir = os.path.join(base_dir, "client_projects")
workspace_dir = os.path.join(base_dir, "workspace")

target_demo_dir = client_projects_dir if os.path.exists(client_projects_dir) else workspace_dir
os.makedirs(target_demo_dir, exist_ok=True)

# 🌐 డెమో ఫైల్స్ 404 రాకుండా రౌట్ మౌంటింగ్
from fastapi.responses import HTMLResponse, FileResponse

@app.get("/demos/{project_slug}")
@app.get("/demos/{project_slug}/")
@app.get("/demos/{project_slug}/{filename:path}")
def serve_project_demo(project_slug: str, filename: str = "index.html"):
    if not filename:
        filename = "index.html"

    possible_roots = [
        os.path.join(base_dir, "client_projects", project_slug),
        os.path.join(base_dir, "workspace", project_slug),
        os.path.join(base_dir, project_slug)
    ]

    for root in possible_roots:
        file_path = os.path.join(root, filename)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
            
        index_path = os.path.join(root, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)

    return HTMLResponse(
        content=f"""
        <!DOCTYPE html>
        <html>
        <head><title>{project_slug} - Live Preview</title></head>
        <body style="font-family:sans-serif; text-align:center; padding:50px; background:#0f172a; color:#f8fafc;">
            <h2>⚡ Project Demo Initializing</h2>
            <p>Project: <b>{project_slug}</b></p>
            <p>AI Dev Agents are compiling dependencies and generating frontend assets.</p>
            <p>Please refresh this page in a few moments.</p>
            <script>setTimeout(function(){{ location.reload(); }}, 4000);</script>
        </body>
        </html>
        """,
        status_code=200
    )


# =====================================================================
# # 1. LIVE JOB SCRAPING LOGIC
# =====================================================================
SEEN_JOB_IDS = set()

def fetch_qualified_jobs():
    """Upwork మరియు Freelancer RSS ఫీడ్స్ నుండి లైవ్ జాబ్స్ స్కాన్ చేస్తుంది."""
    qualified = []
    try:
        import feedparser
        import re

        rss_feeds = [
            "https://www.upwork.com/ab/feed/jobs/rss?q=python+fastapi&sort=recency",
            "https://www.freelancer.com/rss.xml"
        ]

        for feed_url in rss_feeds:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries:
                job_id = entry.get("id", entry.get("link", ""))
                if not job_id or job_id in SEEN_JOB_IDS:
                    continue

                title = entry.get("title", "")
                summary = entry.get("summary", "")
                link = entry.get("link", "")

                # బడ్జెట్ ఎక్స్‌ట్రాక్షన్ ($ గుర్తు ఆధారంగా)
                budget = 0.0
                match = re.search(r"\$(\d+(?:,\d+)*(?:\.\d+)?)", summary)
                if match:
                    budget = float(match.group(1).replace(",", ""))

                # 1. Country ఎక్స్‌ట్రాక్షన్
                country_match = re.search(r'Country</b>:\s*([^<\n]+)', summary, re.IGNORECASE)
                country = country_match.group(1).strip() if country_match else "Global"

                # 2. Duration / Timeline ఎక్స్‌ట్రాక్షన్
                duration_match = re.search(r'Duration</b>:\s*([^<\n]+)', summary, re.IGNORECASE)
                timeline = duration_match.group(1).strip() if duration_match else "3 to 5 Days"

                # క్వాలిఫికేషన్ ఫిల్టర్ (కేవలం సంబంధిత టెక్ ప్రాజెక్ట్‌లను మాత్రమే అనుమతిస్తుంది)
                is_target_keyword = any(k in title.lower() for k in ["python", "fastapi", "api", "automation", "agent", "scraper", "backend"])
                if is_target_keyword:
                    SEEN_JOB_IDS.add(job_id)
                    qualified.append({
                        "id": job_id,
                        "title": title,
                        "description": summary,
                        "budget": budget if budget > 0 else 250.0,
                        "timeline": timeline,
                        "client_country": country,
                        "link": link,
                        "url": link
                    })
    except Exception as e:
        logger.error(f"Scraper error: {e}")

    return qualified


def poll_and_process_jobs():
    """లైవ్ ఫీడ్ పరిశీలించి మొదటి హై-ప్రాధాన్యత జాబ్‌ను గేట్ 1 కి పంపే లూప్."""
    current_bids = get_daily_bid_count()
    if current_bids >= DAILY_BID_LIMIT:
        logger.info(f"🛑 [Daily Quota] Limit reached ({current_bids}/{DAILY_BID_LIMIT}). Skipping feed scan.")
        return

    logger.info("🔍 Scanning Upwork/Freelancer live feeds for new leads...")
    leads = fetch_qualified_jobs()

    if not leads:
        logger.info("No new matching high-ticket leads found in this check.")
        return

    fresh_leads = [j for j in leads if not is_job_seen(j.get("id", j["title"]))]
    if not fresh_leads:
        logger.info("ℹ️ All available leads were already processed. Waiting for new posts.")
        return

    job = fresh_leads[0]
    job_id = job.get("id", job["title"])
    job_url = job.get("url", job.get("link", "https://www.upwork.com"))
    
    logger.info(f"🎯 High match lead detected: {job['title']} (${job['budget']}) | Timeline: {job['timeline']} | Region: {job['client_country']}")

    if not JOB_LOCK.acquire(blocking=False):
        logger.warning("⏳ Another lifecycle is already executing. Skipping lead for next round.")
        return

    try:
        mark_job_seen(job_id)

        result = run_freelance_lifecycle(
            job_title=job["title"],
            job_summary=job["description"],
            agreed_budget=job["budget"],
            client_email="marketplace_client@auto.com",
            project_timeline=job.get("timeline", "3 to 5 Days"),
            client_country=job.get("client_country", "Global"),
            job_url=job_url
        )

        if result:
            total_today = increment_daily_bid_count()
            logger.info(f"✅ Daily Bids Progress: {total_today}/{DAILY_BID_LIMIT}")

    except Exception as e:
        logger.error(f"Pipeline execution error: {e}")
    finally:
        JOB_LOCK.release()


# =====================================================================
# # 2. 24/7 DYNAMIC INTERVAL SCHEDULER
# =====================================================================
DAILY_BID_LIMIT = 5
daily_bid_count = 0
last_reset_day = None
is_job_active = False


def run_autonomous_loop():
    global is_job_active, daily_bid_count, last_reset_day
    logger.info("🚀 24/7 Background Scouting Loop Started.")
    
    while True:
        try:
            now_ist = datetime.now(IST)
            if last_reset_day != now_ist.date():
                daily_bid_count = 0
                last_reset_day = now_ist.date()
                logger.info("🌅 [Daily Quota] New day started. Daily count reset to 0.")

            if daily_bid_count >= DAILY_BID_LIMIT:
                logger.info(f"🛑 [Quota Reached] Daily limit reached ({daily_bid_count}/{DAILY_BID_LIMIT}). Resting for 30m...")
                time.sleep(1800)
                continue

            if is_job_active:
                logger.info("⏳ [Queue Locked] Project currently in progress. Holding new scans...")
                time.sleep(30)
                continue

            poll_and_process_jobs()

        except Exception as e:
            logger.error(f"Error in scouting loop: {e}")

        now_ist = datetime.now(IST)
        hour = now_ist.hour

        if 1 <= hour < 6:
            sleep_duration = random.randint(2700, 3600)
            tag = "Night Mode"
        else:
            sleep_duration = random.randint(300, 600)
            tag = "Daytime Mode"

        mins, secs = divmod(sleep_duration, 60)
        logger.info(f"⏳ [{tag} - {now_ist.strftime('%I:%M %p IST')}] Next scan in: {mins}m {secs}s")
        time.sleep(sleep_duration)


# =====================================================================
# # 3. FASTAPI LIFESPAN & CLOUD ENDPOINTS
# =====================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting Autonomous Background Scouting Thread...")
    scout_thread = threading.Thread(target=run_autonomous_loop, daemon=True)
    scout_thread.start()
    
    yield
    
    logger.info("🛑 Background tasks shutting down...")

app = FastAPI(lifespan=lifespan)

PROJECTS_DIR = os.path.abspath("client_projects")
os.makedirs(PROJECTS_DIR, exist_ok=True)

app.mount("/demos", StaticFiles(directory=PROJECTS_DIR, html=True), name="demos")

@app.api_route("/", methods=["GET", "HEAD"])
@app.api_route("/api/v1/system/health", methods=["GET", "HEAD"])
def health_check():
    """Render 24/7 Keep-Alive & Cron Health Check ఎండ్‌పాయింట్."""
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %I:%M:%S %p IST")
    return {
        "status": "ACTIVE",
        "time": now_ist,
        "worker": "24/7 Autonomous Scout Running",
        "seen_jobs_count": len(SEEN_JOB_IDS)
    }


class SimulateJobPayload(BaseModel):
    title: str = "Cloud Verification CMS & API Engine"
    budget: float = 350.0
    client_email: str = "cloud_client@render-test.com"
    timeline: str = "3 to 5 Days"
    client_country: str = "United States"
    job_url: str = "https://www.upwork.com"


@app.post("/simulate-job")
def trigger_cloud_simulation(payload: SimulateJobPayload = SimulateJobPayload()):
    """క్విక్ బిడ్ & గేట్ 1 వెరిఫికేషన్ ఎండ్‌పాయింట్."""
    def run_in_background():
        if not JOB_LOCK.acquire(blocking=False):
            logger.warning("⚠️ Simulation skipped: Another job is currently running.")
            return
        try:
            run_freelance_lifecycle(
                job_title=payload.title,
                job_summary="Automated full-stack system built and verified via Render Cloud Worker.",
                agreed_budget=payload.budget,
                client_email=payload.client_email,
                project_timeline=payload.timeline,
                client_country=payload.client_country,
                job_url=payload.job_url  # 👈 పైప్‌లైన్‌కి అందుతుంది
            )
        except Exception as e:
            logger.error(f"Simulation pipeline error: {e}")
        finally:
            JOB_LOCK.release()

    threading.Thread(target=run_in_background, daemon=True).start()
    return {"status": "QUEUED", "message": f"Simulation initiated for '{payload.title}'. Check Telegram."}


@app.post("/simulate-onboarding")
def trigger_onboarding_test():
    """క్లయింట్ ఆన్‌బోర్డింగ్ & క్రెడెన్షియల్ హ్యాండ్‌‌‌షేక్ ఎండ్‌పాయింట్."""
    from notifications.telegram_bot import _send_interactive_message, _get_incoming_decision, send_telegram_alert

    def onboarding_flow():
        onboard_text = (
            "🎉 *Contract Officially Awarded & Escrow Active!* (Python/PostgreSQL MCP MVP - $2,000)\n\n"
            "📩 *Drafted Post-Hire Message:*\n"
            "\"Thanks for initiating the contract! Now that we are officially hired and underway, "
            "please share access to kickstart the dev pipeline:\n"
            "1. GitHub Development Repository (read/write access)\n"
            "2. PostgreSQL Staging Credentials / Sandbox Instance\"\n\n"
            "Do you approve sending this post-hire credential request to the client?"
        )
        keyboard = [
            [
                {"text": "📤 Send Credential Request", "callback_data": "send_onboard"},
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

        send_telegram_alert(
            "📥 *Client Provided Credentials!*\n\n"
            "• Repo: `https://github.com/client-org/mvp-directory`\n"
            "• DB: `postgres://staging_user:***@db.staging.internal:5432/main`\n\n"
            "⚙️ *DevOps Agent:* Testing connection handshake..."
        )
        time.sleep(3)

        send_telegram_alert(
            "✅ *Environment Configured & Verified!*\n\n"
            "• GitHub Repo Access: Validated (Branch: `feature/mcp-mvp` created)\n"
            "• PostgreSQL DB Connection: OK (Ready for ETL)\n\n"
            "🚀 *Project Manager Agent:* Slicing tasks and activating Dev Agents."
        )

    threading.Thread(target=onboarding_flow, daemon=True).start()
    return {"status": "INITIATED", "message": "Onboarding simulation initiated. Check Telegram."}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    logger.info(f"Starting Web Service on port {port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)