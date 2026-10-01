import urllib.parse
import urllib.request
import re
from typing import Optional

def clean_html(raw_html: str) -> str:
    """HTML ట్యాగ్స్ తొలగించి శుభ్రమైన టెక్స్ట్‌గా మారుస్తుంది."""
    clean = re.compile(r"<.*?>")
    text = re.sub(clean, " ", raw_html)
    return " ".join(text.split())

def search_freelance_jobs(keywords: str) -> str:
    """
    Upwork RSS ఫీడ్ ద్వారా నిర్దిష్ట కీవర్డ్స్ (e.g., 'python automation', 'fastapi') 
    తో సరిపోయే లేటెస్ట్ జాబ్స్ వెతుకుతుంది.
    """
    encoded_query = urllib.parse.quote(keywords)
    feed_url = f"https://www.upwork.com/ab/feed/jobs/rss?q={encoded_query}&sort=recency"

    try:
        import feedparser
        feed = feedparser.parse(feed_url)
        entries = getattr(feed, "entries", [])
    except ImportError:
        entries = []

    if not entries:
        # డెమో/టెస్టింగ్ కోసం శాంపిల్ జాబ్స్ ఇస్తుంది (నెట్‌వర్క్ బ్లాక్ లేదా feedparser లేకపోతే)
        return (
            f"కీవర్డ్ '{keywords}' కోసం లైవ్ ఫీడ్స్ రాలేదు. "
            f"శాంపిల్ జాబ్: 'Build a Python Automation Bot for PDF Processing. Budget: $150'."
        )

    results = []
    # మొదటి 3 లేటెస్ట్ జాబ్స్ మాత్రమే తీసుకుంటాం
    for entry in entries[:3]:
        title = getattr(entry, "title", "No Title")
        link = getattr(entry, "link", "")
        raw_summary = getattr(entry, "summary", "")
        summary = clean_html(raw_summary)[:400]
        published = getattr(entry, "published", "Just now")

        job_info = (
            f"📌 Title: {title}\n"
            f"🔗 Link: {link}\n"
            f"🕒 Posted: {published}\n"
            f"📝 Summary: {summary}...\n"
            f"----------------------------------------"
        )
        results.append(job_info)

    return "\n\n".join(results)