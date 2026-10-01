from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from dashboard.state_manager import load_state, update_agent_status
from notifications.telegram_bot import send_telegram_alert

app = FastAPI(title="Freelance AI Agent Command Center")

@app.get("/api/state")
def get_state():
    return load_state()

@app.get("/", response_class=HTMLResponse)
def index():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Freelance Agent Control Deck</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen p-6 font-sans">
    <div class="max-w-6xl mx-auto">
        <!-- Header -->
        <header class="flex justify-between items-center border-b border-slate-800 pb-5 mb-8">
            <div>
                <h1 class="text-3xl font-extrabold text-indigo-400 tracking-tight flex items-center gap-3">
                    <span>⚡</span> Autonomous Freelance HQ
                </h1>
                <p class="text-slate-400 text-sm mt-1">Multi-Gate AI Agent Monitoring & Real-time Telemetry</p>
            </div>
            <div class="flex items-center gap-3 bg-slate-900 border border-slate-800 px-4 py-2 rounded-xl">
                <span class="relative flex h-3 w-3">
                  <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                  <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
                </span>
                <span id="agent-status" class="text-sm font-semibold text-emerald-400 uppercase tracking-wider">Syncing...</span>
            </div>
        </header>

        <!-- Metric Cards -->
        <div class="grid grid-cols-1 md:grid-cols-4 gap-5 mb-8">
            <div class="bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-lg">
                <div class="text-slate-400 text-xs font-semibold uppercase">Current Job</div>
                <div id="current-job" class="text-base font-bold text-slate-100 mt-2 truncate">--</div>
            </div>
            <div class="bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-lg">
                <div class="text-slate-400 text-xs font-semibold uppercase">Demand Score</div>
                <div id="demand-score" class="text-2xl font-bold text-amber-400 mt-1">0</div>
            </div>
            <div class="bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-lg">
                <div class="text-slate-400 text-xs font-semibold uppercase">Active Bid ($)</div>
                <div id="current-bid" class="text-2xl font-bold text-indigo-400 mt-1">$0.0</div>
            </div>
            <div class="bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-lg">
                <div class="text-slate-400 text-xs font-semibold uppercase">Total Potential Pipeline</div>
                <div id="total-earnings" class="text-2xl font-bold text-emerald-400 mt-1">$0.0</div>
            </div>
        </div>

        <!-- Two Column Layout: Repos & Logs -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <!-- Repositories -->
            <div class="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
                <h2 class="text-lg font-bold text-indigo-300 mb-4 flex items-center gap-2">
                    <span>📦</span> Deployed GitHub Repositories
                </h2>
                <ul id="repo-list" class="space-y-3">
                    <li class="text-slate-500 text-sm">No deployments logged yet.</li>
                </ul>
            </div>

            <!-- Real-time Activity Logs -->
            <div class="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
                <h2 class="text-lg font-bold text-emerald-300 mb-4 flex items-center gap-2">
                    <span>📜</span> Autonomous Pipeline Feed
                </h2>
                <div class="bg-slate-950 border border-slate-800 p-4 rounded-lg h-64 overflow-y-auto font-mono text-xs text-slate-300 space-y-2" id="log-box">
                    <p class="text-slate-500">Connecting to telemetry stream...</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        async function fetchTelemetry() {
            try {
                const res = await fetch('/api/state?t=' + Date.now(), { cache: 'no-store' });
                if (!res.ok) return;
                const data = await res.json();

                const statusEl = document.getElementById('agent-status');
                statusEl.innerText = data.agent_status || "Idle";

                document.getElementById('current-job').innerText = data.current_job || "--";
                document.getElementById('demand-score').innerText = data.demand_score || 0;
                document.getElementById('current-bid').innerText = '$' + (data.current_bid || 0);
                document.getElementById('total-earnings').innerText = '$' + (data.total_earnings_potential || 0);

                const repoList = document.getElementById('repo-list');
                if (data.deployed_repos && data.deployed_repos.length > 0) {
                    repoList.innerHTML = '';
                    data.deployed_repos.forEach(url => {
                        const li = document.createElement('li');
                        li.className = 'p-3 bg-slate-800/80 rounded-lg border border-slate-700/60 flex justify-between items-center transition hover:border-indigo-500';
                        li.innerHTML = `
                            <span class="text-xs truncate font-mono text-indigo-300 max-w-xs">${url}</span>
                            <a href="${url}" target="_blank" class="text-xs bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 rounded-md font-medium transition shadow flex items-center gap-1">
                                Open Repo ↗
                            </a>
                        `;
                        repoList.appendChild(li);
                    });
                }

                const logBox = document.getElementById('log-box');
                if (data.logs && data.logs.length > 0) {
                    logBox.innerHTML = '';
                    data.logs.forEach(l => {
                        const p = document.createElement('p');
                        p.className = 'border-l-2 border-indigo-500/40 pl-2 py-0.5 leading-relaxed';
                        p.innerText = l;
                        logBox.appendChild(p);
                    });
                }
            } catch (err) {
                console.error("Auto-sync error:", err);
            }
        }

        fetchTelemetry();
        setInterval(fetchTelemetry, 1000);
    </script>
</body>
</html>
    """

@app.post("/api/paypal/webhook")
async def paypal_webhook_listener(request: Request):
    """PayPal payment settlement notifications ni capture chestundi."""
    try:
        data = await request.json()
        event_type = data.get("event_type", "")
        
        if event_type in ["PAYMENT.CAPTURE.COMPLETED", "CHECKOUT.ORDER.APPROVED"]:
            resource = data.get("resource", {})
            amount_val = resource.get("amount", {}).get("value", "N/A")
            currency = resource.get("amount", {}).get("currency_code", "USD")
            
            update_agent_status(
                status="Paid & Closed",
                log_msg=f"Payment received successfully! Client settled {amount_val} {currency}."
            )
            
            send_telegram_alert(
                f"💰 *PAYMENT RECEIVED!*\n\n"
                f"Client settled the contract successfully.\n"
                f"💵 *Amount:* {amount_val} {currency}\n"
                f"Status: Contract successfully marked as Completed & Paid!"
            )
            return {"status": "success", "message": "Payment recorded"}
            
    except Exception as e:
        print(f"⚠️ Webhook processing error: {e}")
        
    return {"status": "ignored"}