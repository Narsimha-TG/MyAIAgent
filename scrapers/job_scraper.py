import feedparser
import re
import logging
from typing import List, Dict

logger = logging.getLogger("JobScraper")

# Upwork / Freelancer RSS ఫీడ్ లింక్స్ (Python, FastAPI, Automation, PostgreSQL)
RSS_FEEDS = [
    "https://www.upwork.com/ab/feed/jobs/rss?q=python+fastapi&sort=recency",
    "https://www.freelancer.com/rss.xml"
]

# ఇప్పటికే ప్రాసెస్ చేసిన జాబ్స్ మళ్లీ రాకుండా మెమరీ సెట్
SEEN_JOB_IDS = set()

def parse_budget(description: str) -> float:
    """టెక్స్ట్ నుండి బడ్జెట్‌ను ఎక్స్‌ట్రాక్ట్ చేస్తుంది."""
    match = re.search(r"\$(\d+(?:,\d+)*(?:\.\d+)?)", description)
    if match:
        val = match.group(1).replace(",", "")
        return float(val)
    return 0.0

def parse_country(summary_text: str) -> str:
    """RSS summary నుండి Client Country ని ఎక్స్‌ట్రాక్ట్ చేస్తుంది."""
    match = re.search(r'Country</b>:\s*([^<\n]+)', summary_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return "Global"

def parse_timeline(summary_text: str) -> str:
    """RSS summary నుండి Duration / Timeline ని ఎక్స్‌ట్రాక్ట్ చేస్తుంది."""
    match = re.search(r'Duration</b>:\s*([^<\n]+)', summary_text, re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return "3 to 5 Days"

def fetch_qualified_jobs() -> List[Dict]:
    """లైవ్ ఫీడ్ నుండి క్వాలిఫై అయిన ప్రాజెక్ట్‌లను మాత్రమే ఫిల్టర్ చేస్తుంది."""
    qualified = []
    
    for feed_url in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries:
                job_id = entry.get("id", entry.get("link", ""))
                if job_id in SEEN_JOB_IDS:
                    continue

                title = entry.get("title", "")
                summary = entry.get("summary", "")
                link = entry.get("link", "")
                budget = parse_budget(summary)

                # కొత్త ఫీల్డ్‌లను పార్స్ చేయడం
                country = parse_country(summary)
                timeline = parse_timeline(summary)

                # స్మార్ట్ ఫిల్టర్: $100 కంటే తక్కువ లేదా బడ్జెట్ లేనివి పక్కన పెట్టడం
                if budget >= 100.0 or any(k in title.lower() for k in ["api", "bot", "fastapi", "automation"]):
                    SEEN_JOB_IDS.add(job_id)
                    qualified.append({
                        "id": job_id,
                        "title": title,
                        "description": summary,
                        "budget": budget if budget > 0 else 250.0,
                        "timeline": timeline,          # 👈 ప్రాజెక్ట్ డ్యూరేషన్ / డెడ్‌లైన్
                        "client_country": country,     # 👈 క్లయింట్ లొకేషన్
                        "link": link
                    })
        except Exception as e:
            logger.error(f"Error fetching feed {feed_url}: {e}")

    return qualified