"""Cross-process pacing for local live calls. Contains no prompts or secrets."""
import sqlite3
import time
from backend.app.config.settings import ROOT


def reserve_call(provider, model, interval):
    path = ROOT/'data/llm_rate_limit.sqlite3'
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path, timeout=30) as connection:
        connection.execute('CREATE TABLE IF NOT EXISTS pacing (key TEXT PRIMARY KEY, available REAL NOT NULL)')
        connection.execute('BEGIN IMMEDIATE')
        key = provider+':'+model
        row = connection.execute('SELECT available FROM pacing WHERE key=?',(key,)).fetchone()
        now = time.time()
        scheduled = max(now, row[0] if row else now)
        connection.execute('INSERT OR REPLACE INTO pacing VALUES (?,?)',(key,scheduled+interval))
    delay = max(0,scheduled-time.time())
    if delay: time.sleep(delay)
    return delay
