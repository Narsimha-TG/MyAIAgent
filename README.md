# MyAIAgent: Freelance Automation Agent

A Python and FastAPI project that automates the freelance workflow from finding a project to delivering the code. A Gemini-powered multi-agent team builds the project, and a human approves every important step on Telegram.

## What it does

1. **Finds projects:** polls the Freelancer.com public API for new projects (default keyword: `python automation`) every 10 minutes.
2. **Asks for approval:** sends each lead to Telegram with Approve and Reject buttons. Nothing is submitted without a click.
3. **Waits for the client:** checks the Gmail inbox over IMAP for a hire or acceptance email, with a Telegram confirmation as a fallback.
4. **Builds the project:** a multi-agent team on the Gemini API (a PM agent writes the architecture and API contract, a backend agent writes the FastAPI code) generates the backend, tests and a simple frontend.
5. **Operator review:** I review the live demo and code on Telegram and can request changes, which trigger a rebuild.
6. **Client review:** the preview and GitHub repository go to the client. Feedback loops back into a rebuild, and extra work can be charged or done free.
7. **Delivery:** creates a PayPal invoice, waits for payment confirmation, then delivers the code through a GitHub repository.

A dashboard (FastAPI + Tailwind) shows the agent status in real time.

## Human-in-the-loop gates

| Gate | Decision on Telegram |
| --- | --- |
| Bid | Approve or reject the proposal |
| Client hired | Confirm the client accepted |
| Code review | Approve the demo or request changes |
| Client preview | Client approves, or requests changes |
| Delivery | Approve final submission |
| Payment | Confirm payment received |

## Tech stack

- Python 3.11, FastAPI, Uvicorn
- Google Gemini API (`google-genai`) with retry and model fallback
- Telegram Bot API (inline buttons, long polling)
- Gmail over IMAP, PayPal Invoicing API, GitHub API
- Docker, Render (`render.yaml`)

## Project structure

```
main.py                  scouting loop and Telegram approval listener
core/pipeline.py         the full lifecycle with all gates
core/multi_agent.py      PM and backend agents on Gemini
core/payment_engine.py   PayPal invoice and payment check
core/scheduler.py        24/7 scan loop
tools/                   scraper, Gmail listener, git and command tools
notifications/           Telegram bot helpers
dashboard/               FastAPI status dashboard
config/settings.py       environment-based settings
```

## Setup

```bash
git clone https://github.com/Narsimha-TG/MyAIAgent.git
cd MyAIAgent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your values
python main.py
```

Environment variables (create `.env`, never commit it):

| Variable | Purpose |
| --- | --- |
| `GOOGLE_API_KEY` (or `GEMINI_API_KEY`) | Gemini API |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Approval bot |
| `GITHUB_USERNAME`, `GITHUB_TOKEN` | Pushing client projects |
| `GMAIL_USER`, `GMAIL_APP_PASSWORD` | Reading hire emails |
| `PAYPAL_MODE`, `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` | Invoices (`sandbox` by default) |
| `NGROK_AUTHTOKEN` | Optional public demo link |

Run the dashboard: `pip install -r dashboard_requirements.txt && uvicorn dashboard.app:app --port 8000`

Deploy on Render: use `render.yaml` (start command `uvicorn worker:app`).

## Safety notes

- Secrets come from environment variables only.
- Generated code runs inside a `workspace/` folder with a 60 second timeout and a blocklist of dangerous commands.
- PayPal runs in sandbox mode by default.

## Known limitations and roadmap

- Replace the command blocklist with a strict allowlist and avoid `shell=True`.
- Store processed jobs in a database instead of memory.
- Add automated tests and evals for agent output quality.
- Use Telegram webhooks instead of polling.
