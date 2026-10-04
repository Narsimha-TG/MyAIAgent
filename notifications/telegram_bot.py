import uuid
import os
import time
import requests
from config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
import logging

logger = logging.getLogger(__name__)

BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
LAST_UPDATE_ID = 0


def _flush_old_updates():
    """గేట్ ఓపెన్ అయ్యే సమయానికి ముందున్న పాత అప్‌డేట్స్ అన్నింటినీ క్లియర్ చేస్తుంది."""
    global LAST_UPDATE_ID
    try:
        res = requests.get(f"{BASE_URL}/getUpdates?offset=-1", timeout=10).json()
        if res.get("ok") and res.get("result"):
            LAST_UPDATE_ID = res["result"][-1]["update_id"]
    except Exception:
        pass


def send_telegram_alert(message: str) -> bool:
    """సాధారణ అలర్ట్ లేదా స్టేటస్ నోటిఫికేషన్ పంపుతుంది (Markdown ఫెయిల్ అయితే Plain Text కి మారుతుంది)."""
    if not TELEGRAM_CHAT_ID or not BASE_URL:
        logger.warning("⚠️ Telegram credentials not configured. Skipping alert.")
        return False

    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }

    try:
        res = requests.post(url, json=payload, timeout=15)
        if res.status_code == 200:
            return True

        # ఒకవేళ మెసేజ్‌లోని క్యారెక్టర్ల వల్ల Markdown ఫెయిల్ అయితే, Plain text గా పంపుతుంది
        if res.status_code == 400:
            payload.pop("parse_mode", None)
            fallback_res = requests.post(url, json=payload, timeout=10)
            return fallback_res.status_code == 200

        logger.warning(f"⚠️ Telegram alert HTTP {res.status_code}: {res.text}")
        return False

    except Exception as e:
        logger.error(f"⚠️ Telegram alert connection error: {e}")
        return False


def _send_interactive_message(text: str, inline_keyboard: list) -> int:
    """పాత మెసేజ్‌లను ఫ్లష్ చేసి, ఇన్‌లైన్ బటన్లతో తాజా మెసేజ్ పంపుతుంది."""
    _flush_old_updates()  # పాత క్లిక్‌లు క్యూలో ఉండకుండా చేస్తుంది
    
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "reply_markup": {"inline_keyboard": inline_keyboard}
    }
    try:
        res = requests.post(url, json=payload, timeout=25).json()
        if res.get("ok"):
            return res["result"]["message_id"]
    except Exception as e:
        print(f"⚠️ Failed to send interactive Telegram message: {e}")
    return 0


def _get_incoming_decision() -> tuple[str, str]:
    """
    మెసేజ్ పంపిన తర్వాత యూజర్ ఇచ్చే సరికొత్త క్లిక్ లేదా టెక్స్ట్ కోసం వేచి చూస్తుంది.
    """
    global LAST_UPDATE_ID

    while True:
        try:
            url = f"{BASE_URL}/getUpdates"
            params = {
                "offset": LAST_UPDATE_ID + 1 if LAST_UPDATE_ID else 0,
                "timeout": 20
            }
            res = requests.get(url, params=params, timeout=25).json()

            if res.get("ok") and res.get("result"):
                for update in res["result"]:
                    LAST_UPDATE_ID = update["update_id"]

                    # 1. బటన్ క్లిక్
                    if "callback_query" in update:
                        cb = update["callback_query"]
                        data = cb.get("data", "")
                        cb_id = cb.get("id")

                        try:
                            requests.post(
                                f"{BASE_URL}/answerCallbackQuery", 
                                json={"callback_query_id": cb_id}, 
                                timeout=5
                            )
                        except Exception:
                            pass

                        return data.lower().strip(), data

                    # 2. టెక్స్ట్ మెసేజ్
                    if "message" in update and "text" in update["message"]:
                        text = update["message"]["text"].strip()
                        return text.lower(), text

        except Exception:
            time.sleep(1)

        time.sleep(0.5)


# =====================================================================
# --- GATE 1: BID APPROVAL ---
# =====================================================================

# --- ASYNC JOB QUEUE STORAGE ---
JOB_QUEUE = {}

import html

def queue_bid_for_approval(job_data: dict, budget: float, summary: str) -> str:
    job_id = str(uuid.uuid4())[:8]
    
    # 1. job_data నుండి timeline & country సేకరించడం
    timeline = job_data.get("timeline") or job_data.get("duration", "3 to 5 Days")
    country = job_data.get("client_country") or job_data.get("country", "Global")
    
    JOB_QUEUE[job_id] = {
        "job_data": job_data,
        "budget": budget,
        "summary": summary,
        "timeline": timeline,
        "country": country,
        "status": "PENDING"
    }
    
    job_title = html.unescape(job_data.get("title", "Unknown Job"))
    clean_summary = html.unescape(summary)

    # 2. కార్డ్‌లో Timeline & Country చేర్చడం
    text = (
        f"🎯 *New Opportunity Identified:*\n\n"
        f"💼 *Title:* `{job_title}`\n"
        f"💰 *Budget:* ${budget:.2f} USD\n"
        f"⏱ *Timeline / Deadline:* `{timeline}`\n"
        f"🌍 *Client Location:* `{country}`\n\n"
        f"📝 *Proposal:*\n{clean_summary}\n\n"
        f"Approve submitting this bid?"
    )

    keyboard = [
        [
            {"text": "✅ Approve Bid", "callback_data": f"bid_approve_{job_id}"},
            {"text": "❌ Reject Bid", "callback_data": f"bid_reject_{job_id}"}
        ]
    ]
    _send_interactive_message(text, keyboard)
    print(f"📌 [QUEUED] Job '{job_title}' added to pending queue (ID: {job_id}). Continuing search...")
    return job_id


def request_bid_approval(
    job_title: str,
    budget: float,
    summary: str,
    timeline: str = "3 to 5 Days",
    client_country: str = "Global",
    **_kwargs
) -> bool:
    """Gate 1: Operator Telegram approval for placing initial bid."""
    print("\n📲 [GATE 1] Awaiting operator approval to place bid on marketplace...")
    clean_title = html.unescape(job_title)
    clean_summary = html.unescape(summary)

    # 3. Gate 1 కార్డ్‌లో Timeline మరియు Country రెండూ చూపించడం
    text = (
        f"🎯 *New Freelance Lead Detected (Gate 1)*\n\n"
        f"💼 *Project:* `{clean_title}`\n"
        f"💰 *Budget:* ${budget:.2f} USD\n"
        f"⏱ *Timeline / Deadline:* `{timeline}`\n"
        f"🌍 *Client Location:* `{client_country}`\n\n"
        f"📝 *Proposal Summary:*\n{clean_summary}\n\n"
        f"Do you want to submit this bid to the marketplace?"
    )

    keyboard = [
        [
            {"text": "🚀 Approve Bid", "callback_data": "bid_approve"},
            {"text": "❌ Skip Lead", "callback_data": "bid_reject"}
        ]
    ]

    _send_interactive_message(text, keyboard)

    while True:
        action, _ = _get_incoming_decision()
        print(f"📥 [Gate 1 Action]: '{action}'")

        if any(k in action for k in ["bid_approve", "approve", "yes", "y"]):
            return True
        if any(k in action for k in ["bid_reject", "reject", "skip", "no", "n"]):
            return False

# =====================================================================
# --- GATE 1.5: CLIENT HIRED & ACCEPTANCE ---
# =====================================================================
def notify_client_bid_accepted(job_title: str, budget: float):
    send_telegram_alert(
        f"🎉 *Client Award Confirmed!*\n\n"
        f"Project: `{job_title}`\n"
        f"Locked Budget: ${budget:.2f} USD\n"
        f"Deploying Multi-Agent engineering team now..."
    )


def request_client_hired_confirmation(job_title: str, budget: float) -> bool:
    print("\n📲 [GATE 1.5] Client hire confirmation sent to Telegram! Awaiting your input...")
    text = (
        f"🤝 *Client Contract Check (Gate 1.5)*\n\n"
        f"Project: `{job_title}`\n"
        f"Agreed Budget: ${budget:.2f} USD\n\n"
        f"Did the client formally accept the offer/hire on the platform?"
    )
    keyboard = [
        [
            {"text": "✅ Yes, Hired!", "callback_data": "hire_yes"},
            {"text": "⏳ Waiting", "callback_data": "hire_no"}
        ]
    ]
    _send_interactive_message(text, keyboard)
    action, _ = _get_incoming_decision()
    print(f"📥 [Gate 1.5] Operator Action: '{action}'")
    return action in ["hire_yes", "yes", "hired", "y", "ok", "approve"]


import html

# =====================================================================
# --- GATE 2A: INTERNAL CODE & DEMO REVIEW ---
# =====================================================================
def request_internal_code_review(
    job_title: str, 
    file_list: list, 
    demo_url: str, 
    workspace_path: str = None, 
    vscode_url: str = None,
    timeline: str = "3 to 5 Days",
    **_kwargs
) -> tuple[bool, str]:
    print("\n📲 [GATE 2A] Code & Demo Review sent to Telegram! Check your phone...")
    clean_title = html.unescape(job_title)
    files_formatted = "\n".join([f"• `{f}`" for f in file_list])
    
    path_info = f"📁 *Workspace:* `{workspace_path}`\n" if workspace_path else ""
    code_info = f"💻 *VS Code:* [Open Locally]({vscode_url})\n" if vscode_url else ""
    
    text = (
        f"🔍 *Internal Operator Review (Gate 2A)*\n\n"
        f"💼 *Project:* `{clean_title}`\n"
        f"⏱ *Committed Deadline:* `{timeline}`\n"
        f"🌐 *Live Demo:* [Open Dashboard Preview]({demo_url})\n"
        f"{path_info}"
        f"{code_info}\n"
        f"📁 *Generated Deliverables:*\n{files_formatted}\n\n"
        f"Click *Approve* or reply with changes/notes:"
    )

    # 1. డెమో మరియు VS Code బటన్లను మొదటి వరుసలో అమర్చడం
    action_buttons = [{"text": "🌐 View Live Demo", "url": demo_url}]
    if vscode_url:
        action_buttons.append({"text": "💻 Open in VS Code", "url": vscode_url})

    keyboard = [
        action_buttons,
        [
            {"text": "✅ Approve Code & Demo", "callback_data": "code_approved"},
            {"text": "✏️ Request Changes", "callback_data": "code_changes"}
        ]
    ]

    _send_interactive_message(text, keyboard)
    action, raw_val = _get_incoming_decision()
    print(f"📥 [Gate 2A] Operator Action: '{action}'")

    if action in ["code_approved", "approve", "ok", "yes", "y"]:
        return True, ""

    if action in ["code_changes", "change", "edit"]:
        send_telegram_alert("✍ Please type the exact changes or styling tweaks you want:")
        _, feedback = _get_incoming_decision()
        return False, feedback

    return False, raw_val


# --- GATE 2B: CLIENT PREVIEW & REVISION GATE ---
def request_client_preview_approval(
    job_title: str,
    repo_url: str,
    current_budget: float,
    demo_url: str,
    timeline: str = "3 to 5 Days",  # 👈 ఈ పారామీటర్ తప్పనిసరిగా ఉండాలి
    **_kwargs                       # 👈 భవిష్యత్తులో ఏ ఇతర పారామీటర్ వచ్చినా క్రాష్ అవ్వకుండా
) -> tuple[bool, str]:
    """Gate 2B: Client live demo preview and scope modification review card."""
    print("\n📲 [GATE 2B] Sending Client Preview Card to Telegram...")
    clean_title = html.unescape(job_title)

    text = (
        f"👥 *Client Project Preview (Gate 2B)*\n\n"
        f"💼 *Project:* `{clean_title}`\n"
        f"💰 *Approved Budget:* ${current_budget:.2f} USD\n"
        f"⏱ *Committed Deadline:* `{timeline}`\n\n"
        f"🌐 *Interactive Live Demo:* [Open Client Preview]({demo_url})\n"
        f"📦 *Source Deliverables:* [GitHub Repository]({repo_url})\n\n"
        f"Please verify if the deliverables meet your expectations:"
    )

    keyboard = []
    btn_row = []
    if demo_url and str(demo_url).startswith("http") and "localhost" not in str(demo_url):
        btn_row.append({"text": "🌐 View Live Demo", "url": demo_url})
    if repo_url and str(repo_url).startswith("http"):
        btn_row.append({"text": "📦 GitHub Repo", "url": repo_url})
    if btn_row:
        keyboard.append(btn_row)

    keyboard.append([
        {"text": "✅ Client Approved", "callback_data": "client_approved"},
        {"text": "⚠️ Scope Modification", "callback_data": "client_changes"}
    ])

    _send_interactive_message(text, keyboard)
    
    while True:
        action, _ = _get_incoming_decision()
        print(f"📥 [Gate 2B Action]: '{action}'")

        if any(k in action for k in ["client_approved", "approved", "ok", "yes", "y"]):
            return True, ""

        if any(k in action for k in ["client_changes", "changes", "mod", "client_scope_mod"]):
            _flush_old_updates()
            # 1. క్లయింట్ అడిగిన రిక్వైర్‌మెంట్స్ టైప్ చేయమని ఆపరేటర్‌‌కు ప్రాంప్ట్ పంపడం
            send_telegram_alert("✍ *Please type the exact scope changes/requirements requested by the client:*")
            
            # 2. ఆపరేటర్ టైప్ చేసిన అసలైన రిక్వైర్‌మెంట్స్ టెక్స్ట్‌ను తీసుకోవడం
            _, client_req = _get_incoming_decision()
            
            # ఒకవేళ ఏమీ టైప్ చేయకుండా వదిలేస్తేనే సేఫ్ ఫాల్‌బ్యాక్
            final_req = client_req.strip() if client_req and client_req.strip() else "Client requested UI & feature scope enhancements"
            print(f"📝 [Client Requirements Captured]: '{final_req}'")
            
            return False, final_req


# --- SCOPE DECISION GATE (NEXT STEP BUTTONS) ---
def request_extra_work_approval(job_title: str, client_feedback: str, estimate: dict) -> str:
    print("\n📲 [SCOPE CHANGE] Dispatching scope handling buttons to Telegram...")
    clean_title = html.unescape(job_title)
    additional_cost = estimate.get("additional_cost", 80.0)
    hours = estimate.get("hours", 4)

    text = (
        f"⚠️ *Client Requested Scope Modifications:*\n\n"
        f"💼 *Project:* `{clean_title}`\n"
        f"📝 *Feedback Summary:* {client_feedback}\n\n"
        f"⏱ *Estimate:* {hours}h | +${additional_cost:.2f} USD\n\n"
        f"Choose how to handle this extra request:"
    )
    keyboard = [
        [
            {"text": f"💰 Charge Extra (+${additional_cost:.0f})", "callback_data": "scope_charge"},
            {"text": "🆓 Free Revision ($0)", "callback_data": "scope_free"}
        ],
        [
            {"text": "❌ Reject Scope", "callback_data": "scope_reject"}
        ]
    ]
    
    # Buttons ventane pop-up avvadaniki direct interactive dispatch
    _send_interactive_message(text, keyboard)
    
    while True:
        action, _ = _get_incoming_decision()
        print(f"📥 [Scope Decision Action]: '{action}'")

        if any(k in action for k in ["scope_charge", "charge", "paid", "extra"]):
            return "charge"
        elif any(k in action for k in ["scope_free", "free", "revision", "0"]):
            return "free"
        elif any(k in action for k in ["scope_reject", "reject", "no"]):
            return "reject"


def request_client_quote_confirmation(job_title: str, client_feedback: str, estimate: dict) -> bool:
    print("\n📲 [SCOPE GATE] Waiting for client quote acceptance confirmation...")
    text = (
        f"📄 *Quotation Dispatched to Client:*\n\n"
        f"Scope: \"{client_feedback}\"\n"
        f"Added Amount: +${estimate.get('additional_cost', 80):.2f} USD\n\n"
        f"Did the client accept the extra cost?"
    )
    keyboard = [
        [
            {"text": "✅ Quote Accepted", "callback_data": "quote_yes"},
            {"text": "❌ Quote Declined", "callback_data": "quote_no"}
        ]
    ]
    _send_interactive_message(text, keyboard)
    action, _ = _get_incoming_decision()
    print(f"📥 [Quote Acceptance] Operator Action: '{action}'")
    return action in ["quote_yes", "yes", "accepted", "y", "ok"]


# =====================================================================
# --- GATE 3 & PAYMENT ENGINE ---
# =====================================================================
def request_submission_approval(job_title: str, repo_url: str, final_budget: float) -> bool:
    print("\n📲 [GATE 3] Final Amount & Delivery confirmation sent to Telegram! Check your phone...")
    text = (
        f"🏁 *Final Submission & Delivery (Gate 3)*\n\n"
        f"💼 *Project:* `{job_title}`\n"
        f"📦 *Codebase:* [GitHub Deliverable]({repo_url})\n"
        f"💰 *Settlement Amount:* ${final_budget:.2f} USD\n\n"
        f"Approve final handoff and invoice dispatch?"
    )
    keyboard = [
        [
            {"text": "🚀 Authorize Delivery", "callback_data": "delivery_yes"},
            {"text": "🛑 Hold", "callback_data": "delivery_no"}
        ]
    ]
    _send_interactive_message(text, keyboard)
    action, _ = _get_incoming_decision()
    print(f"📥 [Gate 3] Operator Action: '{action}'")
    return action in ["delivery_yes", "yes", "authorize", "submit", "ok"]


def request_payment_received_confirmation(invoice_id: str, amount: float) -> bool:
    print("\n📲 [PAYMENT GATE] Payment verification sent to Telegram! Awaiting your input...")
    text = (
        f"💳 *Payment Settlement Verification*\n\n"
        f"🧾 *Invoice:* `{invoice_id}`\n"
        f"💵 *Amount:* ${amount:.2f} USD\n\n"
        f"Has client payment been confirmed in PayPal account?"
    )
    keyboard = [
        [
            {"text": "✅ Payment Confirmed", "callback_data": "pay_confirmed"},
            {"text": "⏳ Still Pending", "callback_data": "pay_pending"}
        ]
    ]
    _send_interactive_message(text, keyboard)
    action, _ = _get_incoming_decision()
    print(f"📥 [Payment Gate] Operator Action: '{action}'")
    return action in ["pay_confirmed", "yes", "paid", "received", "ok"]

def send_milestone_review(
    project_title: str, 
    repo_path: str, 
    files_summary: str, 
    demo_url: str = None, 
    vscode_url: str = None
) -> dict:
    demo_line = f"🌐 *Live Demo:* [Open Dashboard Preview]({demo_url})\n" if demo_url else ""
    vscode_line = f"💻 *VS Code:* [Open / Clone Workspace]({vscode_url})\n" if vscode_url else ""

    msg = (
        "🛠 *Agent Completed Daily Milestone*\n\n"
        f"*Project:* {project_title}\n"
        f"*Workspace:* `{repo_path}`\n"
        f"{demo_line}"
        f"{vscode_line}"
        f"*Summary:*\n{files_summary}\n\n"
        "Review code in VS Code. Choose action:"
    )

    keyboard = []

    if demo_url:
        keyboard.append([{"text": "🌐 View Live Demo Dashboard", "url": demo_url}])

    if vscode_url:
        keyboard.append([{"text": "💻 Open in VS Code", "url": vscode_url}])

    keyboard.append([
        {"text": "✅ Approve & Deliver", "callback_data": "milestone_approve"},
        {"text": "✏️ Request Changes", "callback_data": "milestone_changes"}
    ])

    return _send_interactive_message(msg, keyboard)