"""AI Business Agent v2 — Business Command Center API.

Hardened by default: same-origin frontend, locked CORS, input caps,
in-memory rate limiting, security headers, bounded history.
Run:  uvicorn main:app --host 127.0.0.1 --port 8000
"""
import os, time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from agent import __version__, storage
from agent.engines import run
from agent.templates import TEMPLATES

ROOT = Path(__file__).parent
app = FastAPI(title="AI Business Agent", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")

MAX_TEXT = 10_000
RATE_LIMIT, RATE_WINDOW = 60, 60  # requests per minute per IP
_hits = defaultdict(deque)

@app.middleware("http")
async def guard(request: Request, call_next):
    # body-size ceiling before parsing
    length = request.headers.get("content-length")
    if length and int(length) > 64_000:
        return JSONResponse({"detail": "Request too large."}, status_code=413)
    # rate limit (API only)
    if request.url.path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        now = time.time(); q = _hits[ip]
        while q and q[0] < now - RATE_WINDOW:
            q.popleft()
        if len(q) >= RATE_LIMIT:
            return JSONResponse({"detail": "Rate limit reached. Try again in a minute."}, status_code=429)
        q.append(now)
    response = await call_next(request)
    response.headers.update({
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:",
    })
    return response

class RunRequest(BaseModel):
    text: str = Field(min_length=3, max_length=MAX_TEXT)
    task_type: str = Field(default="auto", pattern="^(auto|email|support|instagram|meeting|planner)$")
    tone: str = Field(default="professional", pattern="^(professional|friendly|concise|editorial)$")
    length: str = Field(default="medium", pattern="^(short|medium|long)$")

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "static" / "index.html")

@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "engine": "deterministic-local"}

@app.post("/api/run")
def run_task(req: RunRequest):
    text = req.text.strip()
    if len(text) < 3:
        raise HTTPException(422, "Text is too short to analyse.")
    result = run(req.task_type, text, tone=req.tone, length=req.length)
    item_id = storage.save(result["type"], text, result)
    return {"id": item_id, "result": result}

@app.get("/api/history")
def history(limit: int = 20, offset: int = 0):
    return storage.list_items(limit, offset)

@app.get("/api/history/{item_id}")
def history_item(item_id: int):
    item = storage.get(item_id)
    if not item:
        raise HTTPException(404, "Item not found.")
    return item

@app.delete("/api/history/{item_id}")
def delete_item(item_id: int):
    if not storage.delete(item_id):
        raise HTTPException(404, "Item not found.")
    return {"deleted": item_id}

@app.delete("/api/history")
def clear_history():
    return {"deleted": storage.clear()}

@app.get("/api/queue")
def priority_queue(limit: int = 10):
    return {"items": storage.queue(limit)}

@app.get("/api/analytics")
def analytics():
    return storage.analytics()

@app.get("/api/templates")
def templates():
    return {"templates": TEMPLATES}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"),
                port=int(os.environ.get("PORT", "8000")))
