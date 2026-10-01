import os
import sys
import time
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("CloudWorker")

CHECK_INTERVAL_SECONDS = int(os.getenv("JOB_CHECK_INTERVAL", "300"))  # Default: 5 minutes
MAX_CONCURRENT_PROJECTS = 3

def get_active_project_count() -> int:
    """యాక్టివ్ ప్రాజెక్ట్‌‌ల సంఖ్యను లెక్కిస్తుంది."""
    try:
        from core.state import get_state
        state = get_state()
        status = state.get("status", "IDLE") if isinstance(state, dict) else "IDLE"
        return 1 if status == "RUNNING" else 0
    except Exception:
        return 0

def poll_and_process_jobs():
    """జాబ్ మార్కెట్‌ప్లేస్‌లను స్కాన్ చేసి కొత్త ప్రాజెక్ట్‌ల కోసం చెక్ చేస్తుంది."""
    active_count = get_active_project_count()
    logger.info(f"Checking for new freelance leads... (Active Projects: {active_count}/{MAX_CONCURRENT_PROJECTS})")

    if active_count >= MAX_CONCURRENT_PROJECTS:
        logger.warning("Active project capacity full. Skipping scan this round.")
        return

    # భవిష్యత్తులో లైవ్ స్క్రాపర్/RSS ఫీడ్ ఇక్కడ కనెక్ట్ అవుతుంది.
    # ఉదాహరణకు కొత్త లీడ్ దొరికినప్పుడు:
    # from core.pipeline import run_freelance_lifecycle
    # run_freelance_lifecycle(...)

def main():
    logger.info("🚀 24/7 Cloud Autonomous Freelance Worker Started.")
    while True:
        try:
            poll_and_process_jobs()
        except Exception as e:
            logger.error(f"Error during job polling cycle: {e}", exc_info=True)
        
        logger.info(f"Sleeping for {CHECK_INTERVAL_SECONDS} seconds...")
        time.sleep(CHECK_INTERVAL_SECONDS)

if __name__ == "__main__":
    main()