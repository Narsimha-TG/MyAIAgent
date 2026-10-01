
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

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
print('Started HTTP Health-Check Port on 10000 for Render Web Service')

import os
import re
from datetime import datetime
from dotenv import load_dotenv

load_dotenv(override=True)

from core.state import update_state
from notifications.telegram_bot import request_bid_approval, send_telegram_alert
from core.pipeline import run_freelance_lifecycle
from tools.scraper_tools import fetch_latest_freelance_jobs

def calculate_project_metrics(job: dict) -> dict:
    budget_val = job.get("budget", 250.0)
    
    if isinstance(budget_val, (int, float)):
        recommended_bid = round(float(budget_val), 2)
    else:
        numbers = [float(n) for n in re.findall(r'(\d+(?:\.\d+)?)', str(budget_val))]
        min_b = numbers[0] if len(numbers) > 0 else 100.0
        max_b = numbers[1] if len(numbers) > 1 else min_b * 1.5
        recommended_bid = round((min_b + max_b) / 2, 2)

    estimated_hours = 18
    estimated_days = max(2, round(estimated_hours / 6))

    return {
        "bid": recommended_bid,
        "hours": estimated_hours,
        "days": estimated_days,
        "rate": round(recommended_bid / estimated_hours, 2)
    }

def create_proposal_for_job(job: dict, metrics: dict) -> str:
    title = job.get("title", "Automation Project")
    budget_str = job.get("budget_display", f"${metrics['bid']} USD")
    link = job.get("link", "")

    return (
        f"📋 Project: {title}\n"
        f"🔗 URL: {link}\n"
        f"💰 Client Budget: {budget_str}\n\n"
        f"⏱️ Project Estimation Breakdown:\n"
        f"• Estimated Effort: {metrics['hours']} Hours\n"
        f"• Delivery Timeline: {metrics['days']} Working Days\n"
        f"• Hourly Value: ${metrics['rate']}/hr\n"
        f"• Recommended Fixed Bid: ${metrics['bid']} USD\n\n"
        f"🛠️ Technical Deliverables:\n"
        f"1. Ingestion & Preprocessing Modules\n"
        f"2. Core Analytics Engine & Visual Metrics\n"
        f"3. CLI Interface with JSON/CSV Export\n"
        f"4. Unit Test Verification & Documentation"
    )

if __name__ == "__main__":
    print("🕵️ Scout Agent querying live freelance markets...")
    update_state(status="SCOUTING", current_agent="Freelance Scout", started_at=str(datetime.now()))

    try:
        jobs = fetch_latest_freelance_jobs(keyword="python automation", max_results=3)
        if not jobs:
            jobs = fetch_latest_freelance_jobs(keyword="python", max_results=3)

        if not jobs:
            print("⚠️ No freelance jobs found at this moment.")
            exit(0)

        target_job = jobs[0]
        metrics = calculate_project_metrics(target_job)

        print(f"\n🎯 Selected Project: {target_job['title']}")
        print(f"⏳ Estimated: {metrics['hours']} Hours | {metrics['days']} Days | Bid: ${metrics['bid']}")

        proposal_text = create_proposal_for_job(target_job, metrics)

        print("\n📲 Sending proposal card to Telegram for Gate 1 approval...")
        # GATE 1: Bid Approval
        is_approved = request_bid_approval(
            job_title=target_job["title"],
            budget=metrics["bid"],
            summary=proposal_text
        )

        if is_approved:
            print("\n🎉 BID APPROVED! Starting complete autonomous lifecycle...")
            send_telegram_alert(f"🚀 *Bid Approved!*\nInitiating end-to-end delivery pipeline for: {target_job['title']}")
            
            # ఇక్కడ పూర్తి లైఫ్‌సైకిల్ రన్ అవుతుంది: 
            # Build -> Gate 2A (Demo Review) -> Deploy -> Gate 2 (Client Delivery) -> PayPal Invoicing
            run_freelance_lifecycle(
                job_title=target_job["title"],
                job_summary=target_job.get("summary", target_job["title"]),
                agreed_budget=metrics["bid"],
                client_email="client.demo@example.com"
            )
            
            print("\n🏁 Autonomous lifecycle fully executed!")
        else:
            print("\n🛑 BID REJECTED on Telegram.")

    except Exception as e:
        print(f"❌ Error: {e}")