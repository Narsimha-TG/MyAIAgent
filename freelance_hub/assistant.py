import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv

# Root path configuration
root_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(root_dir))

from config.settings import GEMINI_API_KEY
from google import genai
from google.genai import types

load_dotenv(override=True)

client = genai.Client(api_key=GEMINI_API_KEY)

MY_PROFILE = """
Candidate Name: Narsaiah
Core Expertise:
1. Azure Data Engineering: Azure Data Factory (ADF), Databricks PySpark, ADLS Gen2, Azure SQL, Synapse, Medallion Architecture (Bronze/Silver/Gold).
2. Backend & Data Pipelines: Python, Advanced SQL, large-scale ETL/ELT pipelines, API design, background workers/queues, Cloud (Azure & GCP).
3. Autonomous AI Agents: Multi-agent systems (CrewAI, LangGraph), RAG architecture, tool calling, human-in-the-loop workflows.
4. Web Automation: High-speed scraping with Playwright, BeautifulSoup, handling dynamic JavaScript and anti-bot systems.
5. Work Style: Product ownership mindset, proactive communication, available for 30-40 hrs/week long-term contracts.
"""

MODELS_PRIORITY = [
    os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "gemini-1.5-flash"
]

def generate_ai_proposal(job_text: str) -> str:
    """
    Analyzes job requirements against developer profile and drafts targeted Upwork proposals.
    """
    prompt = f"""
You are an expert Freelance Assistant AI for Upwork. 

Your goal is to deeply analyze the following freelance job post and generate a winning, hyper-targeted proposal.

MY PROFILE & SKILLS:
{MY_PROFILE}

JOB DESCRIPTION:
{job_text}

INSTRUCTIONS:
1. Understand the client's actual pain points, requirements, and required technologies.
2. Check if the client included any specific instruction (like 'start your proposal with a specific word'). If so, STRICTLY put that word first.
3. Align my specific skills directly to their technical bottlenecks. Do NOT write generic fluff.
4. If it's a long-term role (6+ months / 40 hrs), highlight architecture ownership, reliability, and proactive communication.
5. Write directly as 'Narsaiah' in a confident, professional, and crisp engineering tone.

Generate the output in two sections:
1. 🧠 AI Job Analysis (Core Pain Points, Contract Type, Match Rating)
2. 📋 Winning Proposal (Ready to copy-paste directly to Upwork)
"""

    last_error = None
    for model_name in MODELS_PRIORITY:
        print(f"⚡ [Proposal Assistant] Generating pitch with: {model_name}...")
        for attempt in range(1, 4):
            try:
                # 1. రిక్వెస్ట్ పంపే ముందు చిన్న విరామం
                time.sleep(1.2)

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.3)
                )
                if response and response.text:
                    return response.text

            except Exception as e:
                last_error = e
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_time = attempt * 4
                    print(f"   ⏳ High demand on {model_name}, retrying in {wait_time}s (Attempt {attempt}/3)...")
                    time.sleep(wait_time)
                else:
                    print(f"   ⚠️️ Model switch due to notice: {err_str[:70]}...")
                    break

    if last_error:
        raise last_error
    return "Failed to generate proposal after trying available models."

if __name__ == "__main__":
    print("==================================================")
    print("🤖 INTELLIGENT FREELANCE AI AGENT (GEMINI POWERED)")
    print("==================================================")
    
    job_file_path = Path(__file__).resolve().parent / "job.txt"
    
    if job_file_path.exists() and job_file_path.read_text(encoding="utf-8").strip():
        print(f"📄 Reading job description from: {job_file_path.name}")
        raw_job = job_file_path.read_text(encoding="utf-8").strip()
    else:
        print("Paste job text below. On a new line, type 'DONE' and press Enter:")
        lines = []
        try:
            while True:
                line = input()
                if line.strip() == "DONE":
                    break
                lines.append(line)
            raw_job = "\n".join(lines).strip()
        except KeyboardInterrupt:
            print("\nExiting...")
            sys.exit(0)

    if raw_job:
        print("\n⏳ AI Agent is reading and understanding the job requirements...\n")
        try:
            result = generate_ai_proposal(raw_job)
            print(result)
        except Exception as e:
            print(f"Error calling AI Agent: {e}")
    else:
        print("No job text provided. Please add content to job.txt or paste text.")