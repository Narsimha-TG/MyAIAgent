import os
import sys
import time
import random
import logging
from datetime import datetime
import pytz
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("CloudWorker")

MAX_CONCURRENT_PROJECTS = 3
IST = pytz.timezone("Asia/Kolkata")

def get_dynamic_sleep_interval() -> int:
    """Current IST time batti check interval ni calculate chesthundi."""
    now_ist = datetime.now(IST)
    hour = now_ist.hour

    # Prime Hours: 7:00 PM (19:00) nundi Night 4:00 AM varaku (US peak hours)
    if hour >= 19 or hour < 4:
        base_seconds = 10 * 60  # 10 minutes
        jitter = random.randint(-30, 45) # 9.5 to 10.75 mins
        interval = base_seconds + jitter
        logger.info(f"🌙 [Prime Hours Mode - {now_ist.strftime('%I:%M %p IST')}] Interval: {interval // 60}m {interval % 60}s")
        return interval
    else:
        # Daytime: 4:00 AM nundi 7:00 PM varaku
        interval = random.randint(25 * 60, 30 * 60) # 25 to 30 mins
        logger.info(f"☀️ [Daytime Mode - {now_ist.strftime('%I:%M %p IST')}] Interval: {interval // 60}m {interval % 60}s")
        return interval

def get_active_project_count() -> int:
    """Active projects enni unnaayo check chesthundi."""
    try:
        from core.state import get_state
        state = get_state()
        status = state.get("status", "IDLE") if isinstance(state, dict) else "IDLE"
        return 1 if status == "RUNNING" else 0
    except Exception:
        return 0

def poll_and_process_jobs():
    """Leads scan chesi qualified jobs unte trigger chesthundi."""
    active_count = get_active_project_count()
    logger.info(f"Checking for new freelance leads... (Active Projects: {active_count}/{MAX_CONCURRENT_PROJECTS})")

    if active_count >= MAX_CONCURRENT_PROJECTS:
        logger.warning("Active project capacity full. Skipping scan this round.")
        return

    # Job marketplace scraper trigger logic ikkada untundi

def main():
    logger.info("🚀 24/7 Cloud Freelance Worker Started with Smart Timing Schedule.")
    while True:
        try:
            poll_and_process_jobs()
        except Exception as e:
            logger.error(f"Error during job polling cycle: {e}", exc_info=True)
        
        sleep_duration = get_dynamic_sleep_interval()
        time.sleep(sleep_duration)

if __name__ == "__main__":
    main()