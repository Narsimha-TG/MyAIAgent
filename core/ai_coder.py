import os
import json
import time
from click import prompt
from dotenv import load_dotenv
from google import genai
from google.genai import types
from uvicorn import config

load_dotenv(override=True)

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
client = genai.Client(api_key=api_key)

def get_best_available_models():
    """Dynamically queries active available models on the account."""
    detected = []
    try:
        for m in client.models.list():
            actions = getattr(m, 'supported_actions', None) or getattr(m, 'supported_generation_methods', []) or []
            name = m.name.replace("models/", "")
            if any("generateContent" in act for act in actions) or not actions:
                detected.append(name)
    except Exception as e:
        print(f"⚠️ Could not list live models: {e}")

    # Prioritize active flash models, exclude 2.5 and tts
    ordered = [m for m in detected if "flash" in m and "tts" not in m and "2.5" not in m]
    ordered += [m for m in detected if m not in ordered and "tts" not in m and "2.5" not in m]

    if not ordered:
        ordered = ["gemini-flash-lite-latest", "gemini-flash-latest"]

    return ordered

def _clean_json_response(raw_text: str) -> dict:
    text = raw_text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) > 1:
            text = parts[1]
            if text.startswith("json"):
                text = text[4:]
    text = text.strip()
    return json.loads(text)

def generate_dynamic_solution(job_title: str, job_summary: str) -> dict:
    prompt = f"""
    You are an expert Full-Stack AI Engineer. Build a clean, modular production solution for:
    Project Title: {job_title}
    Requirements: {job_summary}

    CRITICAL ARCHITECTURE RULES:
    1. ALWAYS use FastAPI (`from fastapi import FastAPI, status`). NEVER import or use Flask.
    2. ALWAYS include these exact endpoints in `backend/main.py`:
       - GET `/api/health` -> returns EXACTLY: {{"status": "healthy"}} (DO NOT return {{"status": "ok"}})
       - GET `/api/reviews` -> returns list of reviews
       - POST `/api/reviews` -> returns status 201 Created and accepts hotel_name, author, rating (int 1-5), comment, date.
       - GET `/api/analytics` -> returns dictionary containing key "total_reviews"
    3. Test suite in `test_api.py` uses `fastapi.testclient.TestClient`. Never break endpoint compatibility.

    Return ONLY a valid JSON object mapping relative file paths to complete file contents:
    {{
        "backend/main.py": "code",
        "backend/requirements.txt": "fastapi\\nuvicorn\\npydantic\\npytest\\nhttpx",
        "backend/test_api.py": "code",
        "frontend/index.html": "code"
    }}
    Do not add extra markdown formatting outside the JSON.
    """
    models_to_try = [
        "gemini-flash-lite-latest",
        "gemini-flash-latest"
    ]
    print(f"🧠 [AI Coder] Trying models in order: {models_to_try[:3]}...")

    config = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2)

    for model_name in models_to_try:
        print(f"⚡ [AI Coder] Generating with: {model_name}...")
        for attempt in range(1, 4):
            try:
                # 1. 429 బర్స్ట్ రేట్ లిమిట్ రాకుండా స్టాగరింగ్ విరామం
                time.sleep(1.5)

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                files_dict = _clean_json_response(response.text)
                print(f"✨ [AI Coder] Successfully generated solution using {model_name}!")
                return files_dict

            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_time = attempt * 5  # 5s, 10s, 15s వేచి చూసి రీట్రై చేస్తుంది
                    print(f"⏳ Rate limit/Busy ({err_str[:35]}). Retrying {model_name} in {wait_time}s (Attempt {attempt}/3)...")
                    time.sleep(wait_time)
                elif "404" in err_str or "400" in err_str:
                    print(f"⚠️ Model {model_name} unsupported or bad request: {err_str[:40]}. Switching...")
                    break
                else:
                    print(f"⚠️ Generation exception: {err_str[:50]}. Moving to fallback...")
                    break

    return None

def refactor_solution_with_feedback(job_title: str, feedback: str) -> dict:
    prompt = f"""
    You are an expert Full-Stack Engineer refactoring an existing project.
    Project: {job_title}
    Operator Feedback/Requested Changes: {feedback}

    CRITICAL ARCHITECTURE RULES:
    1. ALWAYS use FastAPI (`from fastapi import FastAPI, status`). NEVER import or use Flask.
    2. Ensure `/api/health` returns EXACTLY {{"status": "healthy"}}.
    3. Ensure `/api/reviews` (both GET and POST returning status 201), and `/api/analytics` (with "total_reviews" key) remain intact.
    4. Modify only the required files (e.g. `frontend/index.html` or `backend/main.py`) to satisfy the feedback.

    Return ONLY a valid JSON object mapping modified file paths to their complete updated code:
    {{
     "frontend/index.html": "updated html/css code",
     "backend/main.py": "updated fastapi code"
    }}
     Do not add markdown fences outside the JSON.
        """
    models_to_try = [
     "gemini-flash-lite-latest",
     "gemini-flash-latest"
    ]
    config = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2)

    for model_name in models_to_try:
        for attempt in range(1, 4):
            try:
                # 1. రిక్వెస్ట్ పంపే ముందు చిన్న పాజ్
                time.sleep(1.2)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                updated_files = _clean_json_response(response.text)
                print(f"✨ [AI Coder] Refactoring successful via {model_name}!")
                return updated_files
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_time = attempt * 4
                    print(f"⏳ Refactor busy ({err_str[:30]}). Retrying {model_name} in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                     break

def estimate_scope_change(job_title: str, extra_request: str) -> dict:
    prompt = f"""
You are a senior technical project manager.
The client for project '{job_title}' is requesting additional features/work outside the original scope:
"{extra_request}"

Analyze technical complexity and provide:
1. Additional hours required (integer).
2. Additional working days required (integer).
3. Additional cost in USD (assuming standard rate around $30-40/hr).
4. Brief technical summary of the scope.

Return ONLY a valid JSON object:
{{
  "hours": 5,
  "days": 1,
  "additional_cost": 150.0,
  "scope_summary": "Implementation of extra feature"
}}
Do NOT wrap in markdown backticks. Return pure raw JSON.
"""
    models_to_try = [
        "gemini-flash-lite-latest",
        "gemini-flash-latest"
    ]
    config = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2)

    for m in models_to_try:
        for attempt in range(1, 4):
            try:
                time.sleep(1.0)
                resp = client.models.generate_content(model=m, contents=prompt, config=config)
                return _clean_json_response(resp.text)
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_time = attempt * 3
                    time.sleep(wait_time)
                else:
                    break

def auto_fix_code_with_test_errors(job_title: str, test_output: str, current_files: dict) -> dict:
    """
    Self-Healing Engine: Takes pytest error traces and automatically 
    refactors backend/frontend files until tests pass.
    """
    prompt = f"""
    The automated test suite (pytest) FAILED for the project: '{job_title}'.
    
    Here is the exact test failure traceback:
    --------------------------------------------------
    {test_output}
    --------------------------------------------------
    
    CRITICAL ARCHITECTURE REQUIREMENTS TO PASS TESTS:
    1. FastAPI MUST be used (`from fastapi import FastAPI, status`). Never use Flask.
    2. GET `/api/health` MUST return EXACTLY: {{"status": "healthy"}}
    3. GET `/api/reviews` MUST be defined and return the list of reviews.
    4. POST `/api/reviews` MUST return status_code=status.HTTP_201_CREATED.
    5. GET `/api/analytics` MUST return a dictionary containing the key "total_reviews".
    
    Fix all errors in 'backend/main.py' or related files.
    Return ONLY a valid JSON object mapping file paths to their corrected complete file code:
    {{
        "backend/main.py": "corrected complete python code"
    }}
    Do not include markdown fences outside the JSON.
    """
    
    models_to_try = [
        "gemini-flash-lite-latest",
        "gemini-flash-latest"
    ]
    
    for model_name in models_to_try:
        for attempt in range(1, 4):
            try:
                time.sleep(1.2)
                print(f"🩺 [Self-Healing] Sending test errors to {model_name} (Attempt {attempt}/3)...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1)
                )
                data = _clean_json_response(response.text)
                print(f"✨ [Self-Healing] AI successfully repaired the code via {model_name}!")
                return data
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait_time = attempt * 4
                    print(f"⏳ Self-healing rate limit/busy ({err_str[:30]}). Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"⚠️ Repair attempt failed with {model_name}: {err_str[:40]}")
                    break
            
    return {}