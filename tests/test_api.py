import os, sys, tempfile
from pathlib import Path
os.environ["AGENT_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")
sys.path.insert(0, str(Path(__file__).parent.parent))
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"

def test_frontend_served_same_origin():
    r = client.get("/")
    assert r.status_code == 200 and "Command inbox" in r.text

def test_security_headers():
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]

def test_no_wildcard_cors():
    r = client.get("/health", headers={"Origin": "https://evil.example"})
    assert r.headers.get("access-control-allow-origin") != "*"

def test_run_auto_and_history_queue_analytics():
    client.delete("/api/history")
    r = client.post("/api/run", json={"text": "This is urgent!! Charged twice, refund immediately, third time writing!", "task_type": "auto"})
    assert r.status_code == 200
    body = r.json(); assert body["result"]["type"] == "support" and body["id"]
    client.post("/api/run", json={"text": "caption for sunset sea travel photo", "task_type": "instagram"})
    hist = client.get("/api/history?limit=10").json()
    assert hist["total"] == 2 and len(hist["items"]) == 2
    queue = client.get("/api/queue").json()["items"]
    assert queue[0]["priority"] >= queue[-1]["priority"]
    analytics = client.get("/api/analytics").json()
    assert analytics["total_items"] == 2 and analytics["by_type"]["support"] == 1
    assert analytics["high_priority_open"] >= 1

def test_history_pagination_and_delete():
    page = client.get("/api/history?limit=1&offset=0").json()
    assert len(page["items"]) == 1
    item_id = page["items"][0]["id"]
    assert client.get(f"/api/history/{item_id}").status_code == 200
    assert client.delete(f"/api/history/{item_id}").status_code == 200
    assert client.get(f"/api/history/{item_id}").status_code == 404
    assert client.delete("/api/history/999999").status_code == 404

def test_input_limits():
    assert client.post("/api/run", json={"text": "x" * 10001}).status_code == 422
    assert client.post("/api/run", json={"text": "hi"}).status_code == 422
    assert client.post("/api/run", json={"text": "hello world test", "task_type": "code"}).status_code == 422
    assert client.post("/api/run", json={"text": "hello world test", "tone": "rude"}).status_code == 422

def test_templates():
    t = client.get("/api/templates").json()["templates"]
    assert len(t) >= 8 and all("text" in x and "name" in x for x in t)

def test_history_bounded():
    from agent import storage
    assert storage.MAX_ROWS == 500
    assert client.get("/api/history?limit=9999").json()["items"].__len__() <= 50
