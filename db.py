import sqlite3
import os
from datetime import datetime
import pytz

IST = pytz.timezone("Asia/Kolkata")
DB_FILE = os.path.abspath("agent_state.db")


def init_db():
    """డేటాబేస్ టేబుల్స్ సిద్ధం చేస్తుంది."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        # చూసిన జాబ్ ఐడీల టేబుల్
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS seen_jobs (
                job_id TEXT PRIMARY KEY,
                seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # డైలీ బిడ్ కౌంట్ ట్రాక్ చేసే టేబుల్
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_metrics (
                date TEXT PRIMARY KEY,
                bid_count INTEGER DEFAULT 0
            )
        """)
        conn.commit()


def is_job_seen(job_id: str) -> bool:
    """జాబ్ ఐడీ ఇప్పటికే ప్రాసెస్ అయిందో లేదో తనిఖీ చేస్తుంది."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM seen_jobs WHERE job_id = ?", (job_id,))
        return cursor.fetchone() is not None


def mark_job_seen(job_id: str):
    """జాబ్ ఐడీని డేటాబేస్‌లో నమోదు చేస్తుంది."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO seen_jobs (job_id) VALUES (?)", (job_id,))
        conn.commit()


def get_daily_bid_count() -> int:
    """ఈ రోజు పెట్టిన బిడ్ల సంఖ్యను తిరిగి ఇస్తుంది."""
    today_str = datetime.now(IST).strftime("%Y-%m-%d")
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT bid_count FROM daily_metrics WHERE date = ?", (today_str,))
        row = cursor.fetchone()
        return row[0] if row else 0


def increment_daily_bid_count() -> int:
    """బిడ్ విజయవంతమైనప్పుడు కౌంటర్‌ను 1 పెంచుతుంది."""
    today_str = datetime.now(IST).strftime("%Y-%m-%d")
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO daily_metrics (date, bid_count)
            VALUES (?, 1)
            ON CONFLICT(date) DO UPDATE SET bid_count = bid_count + 1
        """, (today_str,))
        conn.commit()
        return get_daily_bid_count()


# యాప్ స్టార్ట్ అవ్వగానే టేబుల్స్ రెడీ అవుతాయి
init_db()