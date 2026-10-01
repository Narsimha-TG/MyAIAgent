import os
import sys
import time
import json
import logging
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Logger సెటప్
LOG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logs"))
os.makedirs(LOG_DIR, exist_ok=True)
log_file = os.path.join(LOG_DIR, "scheduler.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

# ప్రాసెస్ చేసిన జాబ్స్ ట్రాకర్ ఫైల్
PROCESSED_JOBS_FILE = os.path.join(LOG_DIR, "processed_jobs.json")

def load_processed_jobs() -> set:
    if os.path.exists(PROCESSED_JOBS_FILE):
        try:
            with open(PROCESSED_JOBS_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_processed_job(job_id: str):
    jobs = load_processed_jobs()
    jobs.add(job_id)
    with open(PROCESSED_JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump(list(jobs), f, indent=2)

def run_scheduler(interval_minutes: int = 15):
    """
    24/7 లైవ్ మార్కెట్ స్కాన్ చేసి పైప్‌లైన్ రన్ చేస్తుంది.
    """
    logging.info("============================================================")
    logging.info(f"🚀 [24/7 Scheduler] Started active daemon loop (Interval: {interval_minutes}m)")
    logging.info("============================================================")

    import core.pipeline as pipeline_mod
    from freelance_hub.job_scout import scout_freelance_projects

    while True:
        cycle_start = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        logging.info(f"📡 [Scan Cycle] Checking live freelance market at {cycle_start}...")

        try:
            processed = load_processed_jobs()
            
            # లైవ్ మార్కెట్ నుండి ప్రాజెక్ట్స్ ఫెచ్ చేయడం
            jobs = scout_freelance_projects() or []
            
            new_jobs = [j for j in jobs if j.get("id", j.get("title", j.get("link"))) not in processed]

            if not new_jobs and jobs:
                logging.info("💤 No new matching opportunities found. Standing by...")
            elif not jobs:
                logging.info("⚠️ No jobs fetched from live feed currently. Retrying next cycle...")
            else:
                logging.info(f"🎯 Found {len(new_jobs)} fresh qualified live opportunity(ies)!")
                
                for target_job in new_jobs:
                    job_identifier = target_job.get("id", target_job.get("title", target_job.get("link")))
                    title = target_job.get("title", "Freelance Automation Task")
                    budget_val = float(target_job.get("budget", target_job.get("estimated_budget", 250.0)))
                    summary = target_job.get("summary", target_job.get("description", title))
                    client_email = target_job.get("client_email", "client.live@freelance-market.com")

                    logging.info(f"⚡ Processing Live Target: '{title}' | Budget: ${budget_val}")
                    save_processed_job(job_identifier)

                    pipeline_mod.run_freelance_lifecycle(
                        job_title=title,
                        job_summary=summary,
                        agreed_budget=budget_val
                    )
                    logging.info(f"✅ Workflow cycle completed for: '{title}'")
                    time.sleep(5)

        except KeyboardInterrupt:
            logging.info("🛑 [24/7 Scheduler] Stopped by operator.")
            break
        except Exception as e:
            logging.error(f"⚠ Error during scan cycle: {e}", exc_info=True)
            logging.info("⏳ Recovering... Will retry next cycle.")

        logging.info(f"⏳ Sleeping for {interval_minutes} minutes until next market scan...")
        time.sleep(interval_minutes * 60)

if __name__ == "__main__":
    run_scheduler(interval_minutes=15)