import requests
from typing import List, Dict

def fetch_latest_freelance_jobs(keyword: str = "python automation", max_results: int = 3) -> List[Dict]:
    """
    Fetches real-time live projects directly from Freelancer's public JSON API.
    """
    url = "https://www.freelancer.com/api/projects/0.1/projects/active"
    params = {
        "query": keyword,
        "limit": max_results,
        "sort_field": "time_updated",
        "reverse_sort": "true",
        "compact": "true"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }

    print(f"📡 Querying Freelancer API for '{keyword}'...")
    try:
        response = requests.get(url, params=params, headers=headers, timeout=15)
        if response.status_code != 200:
            print(f"⚠️ API status code: {response.status_code}")
            return []

        data = response.json()
        projects = data.get("result", {}).get("projects", [])
        
        jobs = []
        for p in projects:
            p_id = str(p.get("id", ""))
            title = p.get("title", "Python Automation Project")
            seo_url = p.get("seo_url", "")
            link = f"https://www.freelancer.com/projects/{seo_url}" if seo_url else "https://www.freelancer.com"
            description = p.get("preview_description", "") or p.get("description", "")
            
            budget_data = p.get("budget", {})
            min_b = float(budget_data.get("minimum", 0) or 0)
            max_b = float(budget_data.get("maximum", 0) or 0)
            
            # Numeric budget for pipeline calculation
            calc_budget = max_b if max_b > 0 else (min_b if min_b > 0 else 100.0)
            currency = p.get("currency", {}).get("code", "USD")
            budget_str = f"{min_b:.0f} - {max_b:.0f} {currency}"

            jobs.append({
                "id": f"fl_{p_id}" if p_id else title,
                "title": title,
                "link": link,
                "budget": calc_budget,
                "budget_display": budget_str,
                "summary": description.strip()
            })
        return jobs

    except Exception as e:
        print(f"❌ Error fetching live jobs: {e}")
        return []

if __name__ == "__main__":
    jobs = fetch_latest_freelance_jobs("python", max_results=3)
    print(f"\n🔍 Found {len(jobs)} live jobs:\n")
    for idx, job in enumerate(jobs, 1):
        print(f"[{idx}] {job['title']}")
        print(f"💰 Budget: ${job['budget']} ({job.get('budget_display', '')})")
        print(f"🔗 Link: {job['link']}")
        print(f"📝 Summary: {job['summary'][:150]}...")
        print("-" * 50)