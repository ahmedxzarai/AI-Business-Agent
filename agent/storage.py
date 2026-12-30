"""Bounded SQLite history: capped rows, pagination, delete, analytics aggregates."""
import json, os, sqlite3, threading, time

MAX_ROWS = 500
_lock = threading.Lock()

def _path():
    return os.environ.get("AGENT_DB", os.path.join(os.path.dirname(__file__), "..", "history.db"))

def _conn():
    c = sqlite3.connect(_path())
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS history(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL, type TEXT,
        input TEXT, headline TEXT, priority INTEGER, confidence REAL, result TEXT)""")
    return c

def save(task_type, text, result):
    with _lock, _conn() as c:
        cur = c.execute("INSERT INTO history(created,type,input,headline,priority,confidence,result) VALUES(?,?,?,?,?,?,?)",
                        (time.time(), task_type, text[:10000], result["headline"],
                         result["priority"], result["confidence"], json.dumps(result)))
        c.execute("DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT ?)", (MAX_ROWS,))
        return cur.lastrowid

def list_items(limit=20, offset=0):
    limit = max(1, min(50, limit)); offset = max(0, offset)
    with _conn() as c:
        rows = c.execute("SELECT id,created,type,headline,priority,confidence FROM history ORDER BY id DESC LIMIT ? OFFSET ?",
                         (limit, offset)).fetchall()
        total = c.execute("SELECT COUNT(*) n FROM history").fetchone()["n"]
    return {"total": total, "items": [dict(r) for r in rows]}

def queue(limit=10):
    """Priority queue: highest priority first, oldest first within a band."""
    with _conn() as c:
        rows = c.execute("""SELECT id,created,type,headline,priority,confidence FROM history
                            ORDER BY priority DESC, created ASC LIMIT ?""", (max(1, min(50, limit)),)).fetchall()
    return [dict(r) for r in rows]

def get(item_id):
    with _conn() as c:
        r = c.execute("SELECT * FROM history WHERE id=?", (item_id,)).fetchone()
    if not r: return None
    d = dict(r); d["result"] = json.loads(d["result"]); return d

def delete(item_id):
    with _lock, _conn() as c:
        return c.execute("DELETE FROM history WHERE id=?", (item_id,)).rowcount > 0

def clear():
    with _lock, _conn() as c:
        return c.execute("DELETE FROM history").rowcount

def analytics():
    with _conn() as c:
        rows = c.execute("SELECT type,priority,confidence,result FROM history").fetchall()
    by_type, by_urgency, by_category = {}, {}, {}
    priorities, confidences = [], []
    for r in rows:
        by_type[r["type"]] = by_type.get(r["type"], 0) + 1
        priorities.append(r["priority"]); confidences.append(r["confidence"])
        try: meta = json.loads(r["result"]).get("meta", {})
        except Exception: meta = {}
        if meta.get("urgency"): by_urgency[meta["urgency"]] = by_urgency.get(meta["urgency"], 0) + 1
        if meta.get("category"): by_category[meta["category"]] = by_category.get(meta["category"], 0) + 1
    n = len(rows)
    return {"total_items": n, "by_type": by_type, "by_urgency": by_urgency,
            "by_category": by_category,
            "avg_priority": round(sum(priorities) / n, 1) if n else 0,
            "avg_confidence": round(sum(confidences) / n, 2) if n else 0,
            "high_priority_open": sum(1 for p in priorities if p >= 80),
            "drafts_ready": n}
