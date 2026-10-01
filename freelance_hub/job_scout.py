import os
import re
import requests
import xml.etree.ElementTree as ET
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv(override=True)

# మార్కెట్‌లో అత్యధిక డిమాండ్ ఉన్న హై-పేయింగ్ టెక్ స్కిల్స్ కేటగిరీలు
HIGH_DEMAND_SKILL_CATEGORIES = {
    "AI_AND_AGENTS": [
        "ai agent", "langchain", "llm", "rag", "gemini", "openai", 
        "gpt", "autonomous agent", "prompt engineering", "anthropic"
    ],
    "WORKFLOW_AUTOMATION": [
        "n8n", "automation", "zapier", "make.com", "webhook", "workflow", "bot"
    ],
    "FULLSTACK_FASTAPI": [
        "fastapi", "python backend", "rest api", "microservice", "docker", 
        "tailwind", "react", "dashboard", "analytics backend"
    ],
    "DATA_SCRAPING_PIPELINE": [
        "scraping", "playwright", "selenium", "data pipeline", "etl", "crawler"
    ]
}

def calculate_job_demand_score(job: Dict) -> int:
    """జాబ్ టైటిల్ & సారాంశాన్ని బట్టి డిమాండ్ స్కోరును లెక్కిస్తుంది."""
    text = (job.get("title", "") + " " + job.get("summary", "")).lower()
    score = 0

    for skill in HIGH_DEMAND_SKILL_CATEGORIES["AI_AND_AGENTS"]:
        if skill in text:
            score += 25

    for skill in HIGH_DEMAND_SKILL_CATEGORIES["WORKFLOW_AUTOMATION"]:
        if skill in text:
            score += 20

    for skill in HIGH_DEMAND_SKILL_CATEGORIES["FULLSTACK_FASTAPI"]:
        if skill in text:
            score += 15

    for skill in HIGH_DEMAND_SKILL_CATEGORIES["DATA_SCRAPING_PIPELINE"]:
        if skill in text:
            score += 15

    if job.get("budget", 0) >= 300:
        score += 20

    return score

def _extract_budget(text: str) -> float:
    """టెక్స్ట్ నుండి బడ్జెట్ ($) మొత్తాన్ని సంగ్రహిస్తుంది."""
    match = re.search(r'\$(\d+(?:,\d+)*(?:\.\d+)?)', text)
    if match:
        return float(match.group(1).replace(',', ''))
    return 350.0  # డిఫాల్ట్ బేస్ బడ్జెట్

def fetch_live_freelance_feed(query: str = "python") -> List[Dict]:
    """Freelancer/Upwork పబ్లిక్ RSS ఫీడ్ నుండి లైవ్ జాబ్స్ తీసుకుంటుంది (లాగిన్ అవసరం లేదు)."""
    # Freelancer.com పబ్లిక్ RSS ఎండ్‌పాయింట్
    rss_url = f"https://www.freelancer.com/rss.xml?keyword={query}"
    headers = {"User-Agent": "Mozilla/5.0"}
    
    live_jobs = []
    try:
        response = requests.get(rss_url, headers=headers, timeout=12)
        if response.status_code == 200:
            root = ET.fromstring(response.content)
            for item in root.findall(".//item")[:10]:
                title = item.find("title").text if item.find("title") is not None else ""
                desc = item.find("description").text if item.find("description") is not None else ""
                link = item.find("link").text if item.find("link") is not None else ""
                guid = item.find("guid").text if item.find("guid") is not None else link

                # బడ్జెట్ గణన
                budget = _extract_budget(desc)

                live_jobs.append({
                    "id": guid,
                    "title": title.strip(),
                    "summary": re.sub(r'<[^>]+>', '', desc).strip()[:400],
                    "budget": budget,
                    "url": link.strip(),
                    "client_email": "client.live@freelance-market.com"
                })
    except Exception as e:
        print(f"⚠️ RSS Feed fetch error: {e}")

    return live_jobs

DEFAULT_SEARCH_QUERIES = [
    "python automation",
    "ai agent",
    "fastapi",
    "web scraping",
    "n8n"
]


def fetch_remoteok_feed(tag: str = "python") -> List[Dict]:
    clean_tag = tag.split()[0].lower()
    url = f"https://remoteok.com/api?tag={clean_tag}"
    headers = {"User-Agent": "Mozilla/5.0"}
    jobs = []
    try:
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code == 200:
            data = res.json()
            for item in data[1:8]:
                title = f"{item.get('company', 'Client')} - {item.get('position', 'Dev')}"
                desc = item.get('description', '')
                jobs.append({
                    'id': f"remoteok_{item.get('id', title)}",
                    'title': title,
                    'summary': re.sub(r'<[^>]+>', '', desc).strip()[:400],
                    'budget': 500.0,
                    'url': item.get('url', 'https://remoteok.com'),
                    'client_email': 'client.live@freelance-market.com'
                })
    except Exception:
        pass
    return jobs

def scout_freelance_projects(queries: List[str] = None, min_score: int = 20) -> List[Dict]:
    if queries is None:
        queries = DEFAULT_SEARCH_QUERIES

    seen_ids = set()
    all_raw_jobs = []

    for q in queries:
        print(f"📡 Querying Live Market RSS for: '{q}'...")
        jobs = fetch_live_freelance_feed(q) + fetch_remoteok_feed(q)
        for j in jobs:
            jid = j.get('id') or j.get('url')
            if jid not in seen_ids:
                seen_ids.add(jid)
                all_raw_jobs.append(j)

    qualified = []
    for job in all_raw_jobs:
        score = calculate_job_demand_score(job)
        if score >= min_score:
            job_data = job.copy()
            job_data['demand_score'] = score
            qualified.append(job_data)

    qualified.sort(key=lambda x: x['demand_score'], reverse=True)
    return qualified
