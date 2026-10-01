import os
import imaplib
import email
from email.header import decode_header
from dotenv import load_dotenv

load_dotenv(override=True)

GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

def _parse_subject(header_val: str) -> str:
    """Safely decodes multi-part encoded email subjects."""
    if not header_val:
        return ""
    decoded_fragments = decode_header(header_val)
    subject_parts = []
    for frag, enc in decoded_fragments:
        if isinstance(frag, bytes):
            subject_parts.append(frag.decode(enc if enc else "utf-8", errors="ignore"))
        else:
            subject_parts.append(str(frag))
    return "".join(subject_parts)

def _extract_body(msg) -> str:
    """Extracts plain text body from email message."""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode("utf-8", errors="ignore")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            return payload.decode("utf-8", errors="ignore")
    return ""

def check_upwork_hire_emails():
    """
    Checks for recent unread emails regarding Upwork offers or contracts.
    """
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return None

    mail = None
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        status, messages = mail.search(None, 'UNSEEN')
        if status != "OK" or not messages[0]:
            return None

        email_ids = messages[0].split()
        for e_id in reversed(email_ids[-5:]):
            status, msg_data = mail.fetch(e_id, "(RFC822)")
            if status != "OK":
                continue

            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    subject = _parse_subject(msg.get("Subject", ""))
                    sender = msg.get("From", "").lower()
                    subject_lower = subject.lower()

                    target_keywords = ["offer", "contract", "hired", "interview", "invitation to interview", "accepted"]
                    if any(kw in subject_lower for kw in target_keywords) or "upwork" in sender or "freelancer" in sender:
                        print(f"📧 Detected email: {subject}")
                        return subject
        return None

    except Exception as e:
        print(f"⚠️ Gmail listener error: {e}")
        return None
    finally:
        if mail:
            try:
                mail.close()
                mail.logout()
            except Exception:
                pass

def check_client_acceptance_email(job_title: str) -> bool:
    """
    STEP 3: Checks inbox for client project award / bid acceptance.
    """
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        print("ℹ️ GMAIL credentials not set in .env. Falling back to operator Telegram confirmation...")
        return False  # <--- ఇక్కడ False ఉండాలి! True ఉండకూడదు!

    mail = None
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        status, messages = mail.search(None, 'UNSEEN')
        if status != "OK" or not messages[0]:
            print("ℹ️ No unread acceptance emails found in inbox.")
            return False  # <--- మెయిల్ లేకపోతే False ఇవ్వాలి!

        email_ids = messages[0].split()
        for e_id in reversed(email_ids[-5:]):
            status, msg_data = mail.fetch(e_id, "(RFC822)")
            if status != "OK":
                continue

            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    subject = _parse_subject(msg.get("Subject", "")).lower()

                    award_words = ["award", "hired", "offer", "contract", "accepted", "proposal", job_title.lower()[:15]]
                    if any(w in subject for w in award_words):
                        print(f"📩 Client acceptance verified: {subject}")
                        return True
        return False  # <--- మ్యాచింగ్ మెయిల్ లేకపోతే False
    except Exception as e:
        print(f"⚠️ Gmail acceptance check notice: {e}")
        return False
    finally:
        if mail:
            try:
                mail.close()
                mail.logout()
            except Exception:
                pass

def check_client_review_feedback(job_title: str) -> tuple:
    """
    STEP 8 (Gate 2B): Scans for client feedback, revisions, or extra scope requests.
    Strictly ignores automated security alerts, no-reply, and platform system emails.
    """
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return "APPROVED", ""

    mail = None
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=15)
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        status, messages = mail.search(None, 'UNSEEN')
        if status != "OK" or not messages[0]:
            return "APPROVED", ""

        # ఇగ్నోర్ చేయాల్సిన ఆటోమేటెడ్ సెండర్స్ & సబ్జెక్ట్స్
        ignore_senders = [
            "no-reply", "noreply", "google.com", "google", "security", 
            "mailer-daemon", "notifications", "freelancer.com", "upwork.com"
        ]
        ignore_subjects = ["security alert", "access", "verification", "sign-in", "login", "password"]

        email_ids = messages[0].split()
        for e_id in reversed(email_ids[-5:]):
            status, msg_data = mail.fetch(e_id, "(RFC822)")
            if status != "OK":
                continue

            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    sender = msg.get("From", "").lower()
                    subject = _parse_subject(msg.get("Subject", "")).lower()

                    # గూగుల్ అలర్ట్స్ లేదా సిస్టమ్ మెయిల్స్ అయితే పూర్తిగా స్కిప్ చేయాలి
                    if any(ign in sender for ign in ignore_senders):
                        continue
                    if any(ign in subject for ign in ignore_subjects):
                        continue

                    # ప్రాజెక్ట్‌కు సంబంధించిన కీలక పదాలు
                    keywords = [job_title.lower()[:15], "feedback", "revision", "change", "dashboard", "review"]
                    if not any(k in subject for k in keywords):
                        continue

                    body = _extract_body(msg)
                    change_triggers = ["change", "add", "modify", "need", "revision", "extra", "update", "button", "color"]
                    if any(t in body.lower() for t in change_triggers):
                        return "CHANGES_REQUESTED", body.strip()

        return "APPROVED", ""
    except Exception as e:
        print(f"⚠️ Gmail feedback check notice: {e}")
        return "APPROVED", ""
    finally:
        if mail:
            try:
                mail.close()
                mail.logout()
            except Exception:
                pass