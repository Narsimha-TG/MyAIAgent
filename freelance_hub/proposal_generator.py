import os
import re
import json
from time import time
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv(override=True)

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
client = genai.Client(api_key=api_key)

# ప్రాధాన్యత ప్రకారం మోడల్స్ లిస్ట్
MODELS_TO_TRY = [
    os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "gemini-1.5-flash"
]

def generate_custom_proposal(
    job_title: str, 
    job_description: str, 
    client_budget: float, 
    client_name: str = None,
    timeline: str = "3 to 5 Days",       # 👈 కొత్త ఫీల్డ్
    client_country: str = "Global"       # 👈 కొత్త ఫీల్డ్
) -> dict:
    if not client_name:
        match = re.search(r"(?:regards|thanks|cheers|best|hi,?\s*i'm|i am)\s*([A-Z][a-z]+)", job_description, re.IGNORECASE)
        client_name = match.group(1).capitalize() if match else "there"

    # సింటాక్స్ ఎర్రర్ ఫిక్స్ (* గుర్తు జోడించబడింది)
    calculated_bid = round(client_budget * 0.95, 2)

    prompt = f"""
You are a top-rated freelance software architect. Write a persuasive, concise, and technical proposal for this job:

Client Name: {client_name}
Client Location / Region: {client_country}
Job Title: {job_title}
Job Description: {job_description}
Client Stated Budget: ${client_budget}
Target Timeline / Deadline: {timeline}

Instructions:
1. Open the proposal addressing the client appropriately ('Hello {client_name},' or 'Hi {client_name},').
2. Address the client's direct pain points in 2-3 short, punchy paragraphs.
3. Explicitly assure them that their timeline ({timeline}) will be comfortably met.
4. Highlight our production stack (FastAPI, Docker, automated Pytest suite, Tailwind UI).
5. Mention that a working prototype and verified test suite will be deployed to a GitHub repo.
6. Suggest a competitive bid amount (close to client budget: ~${calculated_bid}).

Return ONLY a valid JSON object:
{{
  "proposed_bid": {calculated_bid},
  "estimated_delivery_days": "{timeline}",
  "cover_letter": "Hi {client_name},\\n\\n...",
  "quick_summary": "1-2 sentence executive summary of the pitch"
}}
Do NOT use markdown code fences. Return pure raw JSON.
"""

    print(f"✍️ [Proposal Engine] Generating winning bid for: {job_title} ({timeline})...")

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.3
    )

    for model_name in MODELS_TO_TRY:
        for attempt in range(1, 4):
            try:
                # 1. రిక్వెస్ట్ పంపే ముందు చిన్న పాజ్ (429 బర్స్ట్ రాకుండా)
                time.sleep(1.2)

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                text = response.text.strip()
                if text.startswith("```"):
                    text = text.split("```")[1]
                    if text.startswith("json"):
                        text = text[4:]
                    text = text.strip()
                result = json.loads(text)
                print(f"✨ [Proposal Engine] Generated customized pitch using {model_name}!")
                return result

            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str:
                    wait_time = attempt * 4
                    print(f"⏳ {model_name} quota/busy (429/503). Retrying in {wait_time}s (Attempt {attempt}/3)...")
                    time.sleep(wait_time)
                elif "404" in err_str:
                    print(f"⚠️ {model_name} unavailable (404). Switching model...")
                    break
                else:
                    print(f"⚠️ Notice for {model_name}: {err_str[:80]}...")
                    break

    # Offline Smart Fallback: మోడల్స్ అందుబాటులో లేనప్పుడు వాడే టెంప్లేట్
    print("ℹ️ Using intelligent template proposal...")
    return {
        "proposed_bid": calculated_bid,
        "estimated_delivery_days": timeline,
        "cover_letter": (
            f"Hi {client_name},\n\n"
            f"I analyzed your project requirements for '{job_title}' and I can comfortably deliver a clean, "
            f"production-grade system within your deadline of {timeline}.\n\n"
            f"Our delivery includes:\n"
            f"• FastAPI Backend with validated data contracts and REST endpoints\n"
            f"• Interactive Web Dashboard styled with Tailwind CSS\n"
            f"• Full test coverage using Pytest to guarantee zero regression\n"
            f"• Docker Compose containerization for 1-click execution\n\n"
            f"All source code and test reports will be deployed to a GitHub repository for your review.\n\n"
            f"Best regards,\nLead Software Architect"
        ),
        "quick_summary": f"High-performance FastAPI and Docker deliverable tailored for {job_title} within {timeline}."
    }