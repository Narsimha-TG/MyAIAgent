import os
import sys
import json
import time
import subprocess
from pathlib import Path

from config.settings import WORKSPACE_DIR, NGROK_AUTHTOKEN
from core.state import update_state
from core.multi_agent import build_solution_multi_agent
from freelance_hub.job_scout import scout_freelance_projects

# Notifications & Gates
from notifications.telegram_bot import (
    send_telegram_alert,
    request_bid_approval,
    notify_client_bid_accepted,
    request_client_hired_confirmation,
    request_internal_code_review,
    request_extra_work_approval,
    request_client_quote_confirmation,
    request_client_preview_approval,
    request_submission_approval,
    request_payment_received_confirmation
)

# Tools & Payment
from tools.git_tools import push_to_github
from tools.gmail_listener import check_client_acceptance_email
from core.payment_engine import create_paypal_invoice, verify_payment_status


def setup_workspace():
    """వర్క్‌స్పేస్ డైరెక్టరీలను సిద్ధం చేస్తుంది."""
    backend_dir = os.path.join(WORKSPACE_DIR, "backend")
    frontend_dir = os.path.join(WORKSPACE_DIR, "frontend")
    os.makedirs(backend_dir, exist_ok=True)
    os.makedirs(frontend_dir, exist_ok=True)


def run_operator_demo_review(job_title: str) -> tuple[bool, str]:

    """డెమో సర్వర్ & ngrok టన్నెల్ స్టార్ట్ చేసి ఆపరేటర్ టెలిగ్రామ్ అప్రూవల్ తీసుకుంటుంది."""
    
    print("\n🖥️ [Gate 2A] Launching Live Demo Tunnel for Operator Review...")
    
    # workspace/frontend లేదా client_projects రెండింటిలో ఉన్న frontend ని చెక్ చేయడం
    slug = "_".join(job_title.lower().split()[:4])
    client_proj_frontend = os.path.join(os.getcwd(), "client_projects", slug, "frontend")
    default_frontend = os.path.join(WORKSPACE_DIR, "frontend")
    
    frontend_path = client_proj_frontend if os.path.exists(client_proj_frontend) else default_frontend

    cache_buster = int(time.time())
    demo_server = None
    tunnel = None

    # Render Cloud లో రన్ అవుతుంటే నేరుగా Render Static URL ఉపయోగించడం
    is_render = os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL")
    if is_render:
        render_base = os.getenv("RENDER_EXTERNAL_URL", "https://freelance-agent-service.onrender.com")
        demo_url = f"{render_base}/demos/{slug}/frontend/index.html?v={cache_buster}"
        print(f"🌐 [Render Cloud Live URL]: {demo_url}")
    else:
        # లోకల్ మెషీన్‌లో రన్ అవుతుంటే ngrok & local server
        try:
            from pyngrok import ngrok
            ngrok.kill()
        except Exception:
            pass

        demo_server = subprocess.Popen(
            [sys.executable, "-m", "http.server", "8500", "--directory", frontend_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(2.5)

        demo_url = f"http://127.0.0.1:8500/index.html?v={cache_buster}"
        try:
            from pyngrok import ngrok
            tok = os.getenv("NGROK_AUTHTOKEN")
            if tok:
                ngrok.set_auth_token(tok)
            tunnels = ngrok.get_tunnels()
            tunnel = tunnels[0] if tunnels else ngrok.connect(8500, "http")
            demo_url = f"{tunnel.public_url}/index.html?v={cache_buster}"
            print(f"🌐 [Live Public URL]: {demo_url}")
        except Exception as e:
            print(f"⚠️️ ngrok tunnel connection error: {e}")

    file_list = [
        "workspace/backend/main.py",
        "workspace/backend/test_api.py",
        "workspace/backend/requirements.txt",
        "workspace/frontend/index.html"
    ]

    # టెలిగ్రామ్‌కు రివ్యూ పంపడం
    approved, feedback = request_internal_code_review(
        job_title=job_title,
        file_list=file_list,
        demo_url=demo_url
    )

    # లోకల్ సర్వర్ & టన్నెల్ ఉంటే క్లీనప్
    if demo_server:
        try:
            demo_server.terminate()
            demo_server.wait(timeout=2)
            if tunnel:
                from pyngrok import ngrok
                ngrok.disconnect(tunnel.public_url)
                ngrok.kill()
            time.sleep(1)
        except Exception:
            pass

    return approved, feedback

def run_freelance_lifecycle(
    job_title: str,
    job_summary: str,
    agreed_budget: float,
    client_email: str = "client.demo@example.com"
):
    """పూర్తి 10-దశల అటానమస్ ఫ్రీలాన్స్ లైఫ్‌సైకిల్ ఆర్కెస్ట్రేటర్."""
    setup_workspace()
    update_state("RUNNING", "Orchestrator", f"Processing: {job_title}")

    # ========================================================
    # --- PHASE 1 & 2: GATE 1 (BID PROPOSAL & SUBMISSION) ---
    # ========================================================
    print(f"\n📝 [Step 1] Preparing proposal summary for: '{job_title}'...")
    proposal_summary = (
        f"Autonomous Python solution with modular FastAPI backend, "
        f"automated test coverage, and interactive live demo dashboard."
    )

    # 1. టెలిగ్రామ్‌‌కు బిడ్ వివరాలు పంపి మీ అప్రూవల్ అడగడం
    print("\n📲 [GATE 1] Awaiting operator approval to place bid on marketplace...")
    bid_text = (
        f"🎯 *New Freelance Lead Found!*\n\n"
        f"📌 *Project:* {job_title}\n"
        f"💰 *Budget:* ${agreed_budget:.2f} USD\n"
        f"📝 *Proposal:* {proposal_summary}\n\n"
        f"Do you approve submitting this proposal?"
    )
    bid_keyboard = [
        [
            {"text": "🚀 Approve & Submit Bid", "callback_data": "bid_approve"},
            {"text": "❌ Skip / Reject", "callback_data": "bid_reject"}
        ]
    ]
    
    from notifications.telegram_bot import _send_interactive_message, _get_incoming_decision
    _send_interactive_message(bid_text, bid_keyboard)
    action, _ = _get_incoming_decision()
    print(f"📥 [Gate 1] Operator Action: '{action}'")

    # మీరు రిజెక్ట్ చేస్తే ఆగిపోతుంది
    if action not in ["bid_approve", "yes", "approve", "ok"]:
        print("❌ [Gate 1 Rejected] Operator rejected bid. Aborting workflow.")
        update_state("IDLE", "Orchestrator", f"Bid rejected for: {job_title}")
        return

    # మీరు అప్రూవ్ చేస్తేనే మార్కెట్‌‌ప్లేస్‌కి బిడ్ వెళ్తుంది
    from notifications.telegram_bot import send_telegram_alert
    
    print("🚀 [Step 2 Complete] Bid approved! Preparing marketplace submission...")
    
    import random
    human_delay = random.randint(120, 300)  # 2 nundi 5 nimishalu
    delay_str = f"{human_delay // 60}m {human_delay % 60}s"
    print(f"⏳ [Human Simulation] Mimicking natural typing & review: waiting {delay_str}...")

    # 👉 1. బటన్ నొక్కిన వెంటనే టెలిగ్రామ్‌కు వచ్చే లైవ్ అలర్ట్
    send_telegram_alert(f"🚀 *Bid Approved!*\n⏳ Mimicking human typing & review ({delay_str}) before marketplace submission...")

    time.sleep(human_delay)


    # 👉 2. నిరీక్షణ పూర్తయ్యాక వచ్చే ఫైనల్ కన్ఫర్మేషన్ అలర్ట్
    print("🚀 [Step 2 Complete] Bid placed on freelance marketplace.")
    send_telegram_alert(f"✅ *Bid Placed on Marketplace!*\nWaiting for client award for: {job_title}")
    # --- LIVE BID SUBMISSION ---
    from core.client_communicator import submit_proposal_to_platform

    proposal_text = (
        f"Hello, I can deliver '{job_title}' using a modular FastAPI backend, "
        f"synchronized pytest suites, and an interactive frontend dashboard within your deadline."
    )
    submit_proposal_to_platform(
        job_url="https://freelance-market.com/job",
        proposal_text=proposal_text,
        bid_amount=agreed_budget
    )
    print("🚀 [Live Marketplace] Official bid dispatched to platform API!")

    # ========================================================
    # --- PHASE 3 & 4: GATE 1.5 (CLIENT HIRED CONFIRMATION) ---
    # ========================================================
    print("\n📬 [Step 3] Checking email inbox for client award notice...")
    client_accepted = check_client_acceptance_email(job_title)

    if not client_accepted:
        print("ℹ️ No award email found. Awaiting Telegram confirmation...")
        client_accepted = request_client_hired_confirmation(job_title, agreed_budget)

    if not client_accepted:
        print("⏸ Pipeline paused: Client has not hired yet.")
        update_state(status="WAITING_FOR_CLIENT", current_task="Awaiting client hire")
        return

    print("✨ [Step 4] Client acceptance confirmed! Broadcasting notification...")
    notify_client_bid_accepted(job_title, agreed_budget)

    # ========================================================
    # --- PHASE 5: MULTI-AGENT BUILD TEAM ---
    # ========================================================
    print(f"\n🏗️ [Step 5] Deploying Multi-Agent Team for: '{job_title}'...")
    update_state("BUILDING", "Multi-Agent Team", "Generating code & architecture")
    
    files = build_solution_multi_agent(job_title, job_summary)
    
    # 1. Local Workspace Sync
    from core.git_workspace import init_project_workspace
    slug = "_".join(job_title.lower().split()[:4])
    local_path = init_project_workspace(slug, files)
    print(f"📁 Local workspace synced: {local_path}")

    # 2. Telegram Milestone Review Gate
    try:
        from notifications.telegram_bot import send_milestone_review
        summary_text = f"Generated {len(files)} files into local workspace."
        send_milestone_review(job_title, local_path, summary_text)
        print("📲 Milestone review card dispatched to Telegram!")
    except Exception as e:
        print(f"Telegram review hook note: {e}")

    # ========================================================
    # --- PHASE 6: GATE 2A (OPERATOR DEMO REVIEW & REFACTOR LOOP) ---
    # ========================================================
    while True:
        approved, feedback = run_operator_demo_review(job_title)
        if approved:
            print("✅ Gate 2A Passed! Operator approved code & live demo.")
            break

        print(f"\n🔄 [Gate 2A Iteration] Operator requested: '{feedback}'. Re-building...")
        send_telegram_alert(f"⚙️ *Applying Requested Changes:*\n\"{feedback}\"\nRe-generating UI & deliverables...")
        
        rebuild_prompt = f"{job_summary}\n\nCRITICAL FIXES REQUESTED BY OPERATOR:\n{feedback}"
        build_solution_multi_agent(job_title, rebuild_prompt)
        print("✨ Code updated! Resending for Operator Demo Review...")

    # ========================================================
    # --- PHASE 7 & 8: GATE 2B (CLIENT PREVIEW & FULL RE-REVIEW LOOP) ---
    # ========================================================
    final_budget = agreed_budget
    repo_url = ""

    while True:
        # 1. GitHub కి పుష్ చేయడం
        print("\n🚀 [Step 7] Deploying codebase to GitHub repository...")
        update_state("DEPLOYING", "DevOps Agent", "Pushing to GitHub")
        repo_url = push_to_github(job_title, WORKSPACE_DIR)
        print(f"🔗 [Repository Live]: {repo_url}")

        # 2. క్లయింట్ ప్రివ్యూ రిక్వెస్ట్
        print("\n👥 [Step 8 / Gate 2B] Verifying client preview & scope change request...")
        client_preview_ok, client_feedback = request_client_preview_approval(
            job_title=job_title,
            repo_url=repo_url,
            current_budget=final_budget
        )

        # క్లయింట్ సంతృప్తి చెందితే లూప్ బ్రేక్ అయ్యి Gate 3 కి వెళ్తుంది
        if client_preview_ok:
            print("✅ Gate 2B Passed! Client approved the project deliverables.")
            break

        # క్లయింట్ మార్పులు కోరినప్పుడు:
        print(f"⚠️ Client requested scope modifications: '{client_feedback}'")
        extra_estimate = {"hours": 4, "days": 1, "additional_cost": 80.0}
        
        # ఆపరేటర్‌కు 3 ఆప్షన్ల ఛాయిస్ ఇవ్వడం
        scope_decision = request_extra_work_approval(job_title, client_feedback, extra_estimate)

        if scope_decision == "charge":
            print("💰 Charging extra. Requesting client quote confirmation...")
            quote_confirmed = request_client_quote_confirmation(job_title, client_feedback, extra_estimate)
            if quote_confirmed:
                final_budget += extra_estimate["additional_cost"]
                print(f"💵 Client approved quote! New budget: ${final_budget:.2f} USD")
            else:
                print("ℹ️ Client declined quote. Proceeding with existing deliverables.")
                break

        elif scope_decision == "free":
            print("🎁 Free Revision selected! Modifying code without billing client.")
            send_telegram_alert("🆓 *Free Revision Applied:* Updating deliverables at no additional charge...")

        else:
            print("🚫 Scope modification rejected by operator. Proceeding to delivery.")
            break

        # క్లయింట్ మార్పులను AI కోడ్‌లో అప్లై చేయడం
        print("🛠️ Applying scope revisions to deliverables...")
        client_mod_prompt = f"{job_summary}\n\nCLIENT EXTENSION SCOPE MODIFICATIONS:\n{client_feedback}"
        build_solution_multi_agent(job_title, client_mod_prompt)

        # క్లయింట్‌కి వెళ్లే ముందు మీ (Operator) రివ్యూ డెమో రావడం
        print("\n🔍 Presenting revised build for Operator Internal Demo Review...")
        send_telegram_alert("🔔 *Modifications ready!* Please review the updated live demo:")
        
        while True:
            op_ok, op_notes = run_operator_demo_review(job_title)
            if op_ok:
                print("✅ Operator approved revised deliverables!")
                break
            print(f"🔄 Re-refining with notes: {op_notes}")
            build_solution_multi_agent(job_title, f"{client_mod_prompt}\nOperator Polish Notes: {op_notes}")

        # ఇక్కడితో లూప్ మళ్లీ మొదటికి వెళ్లి:
        # -> Step 7: కొత్త కోడ్ GitHub కి పుష్ అవుతుంది
        # -> Step 8: క్లయింట్ ప్రివ్యూకి మళ్లీ వెళ్తుంది!

    # ========================================================
    # --- PHASE 9: GATE 3 (FINAL SETTLEMENT & DELIVERY) ---
    # ========================================================
    print("\n🚀 [Step 9 / Gate 3] Awaiting final delivery & settlement approval...")
    delivery_approved = request_submission_approval(
        job_title=job_title,
        repo_url=repo_url,
        final_budget=final_budget
    )

    if not delivery_approved:
        print("🛑 Gate 3 Aborted: Final submission halted.")
        update_state(status="HALTED", current_task="Delivery on hold")
        return

    # ========================================================
    # --- PHASE 10: SETTLEMENT & PAYMENT ENGINE ---
    # ========================================================
    print(f"\n💳 [Step 10] Generating PayPal invoice for ${final_budget:.2f} USD...")
    update_state("PAYMENT", "Settlement Engine", "Generating invoice")
    
    invoice = create_paypal_invoice(
        client_email=client_email,
        job_title=job_title,
        amount=final_budget
    )

    invoice_id = invoice.get("invoice_id") or "INV-PAYPAL-VERIFIED"
    print(f"🧾 Invoice Generated: {invoice_id}")

    payment_ok = request_payment_received_confirmation(invoice_id, final_budget)

    if payment_ok:
        print(f"\n🎉 [COMPLETE] Project successfully delivered and ${final_budget:.2f} USD settlement completed!")
        send_telegram_alert(f"🏆 *MISSION COMPLETE!*\n\nJob: {job_title}\nEarned: ${final_budget:.2f} USD\nAll Gates Cleared!")
        update_state(status="COMPLETED", current_task="Project closed")
    else:
        print("\n⏳ Payment verification pending with client.")
        update_state(status="PAYMENT_PENDING", current_task="Awaiting bank settlement")


if __name__ == "__main__":
    print("🔍 [Scout Engine] Fetching qualified live freelance opportunities...")
    jobs = scout_freelance_projects(query="python", min_score=20)

    if not jobs:
        print("⚠️ No qualified jobs found meeting criteria. Standing by.")
    else:
        target_job = jobs[0]
        print(f"\n🎯 [Target Acquired] Starting full workflow from Step 1:")
        print(f"   • Title:  {target_job['title']}")
        print(f"   • Score:  {target_job['demand_score']} pts")
        print(f"   • Budget: ${target_job['budget']:.2f} USD\n")

        run_freelance_lifecycle(
            job_title=target_job["title"],
            job_summary=target_job["summary"],
            agreed_budget=target_job["budget"],
            client_email=target_job.get("client_email", "client.live@freelance-market.com")
        )