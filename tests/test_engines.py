import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from agent.engines import run, route, support_engine, ENGINES
from agent.textutil import sentiment, deadlines, action_items

def test_router_email():
    kind, conf, _ = route("Dear team, please find attached the report. Kind regards")
    assert kind == "email" and conf > 0.5

def test_router_support():
    assert route("I was charged twice, refund me, login error")[0] == "support"

def test_router_instagram():
    assert route("caption for this reel, hashtags for followers")[0] == "instagram"

def test_router_meeting():
    assert route("Meeting notes, we decided, attendees agreed, action items")[0] == "meeting"

def test_router_planner_fallback():
    kind, conf, _ = route("Something entirely unrelated to anything")
    assert kind == "planner"

def test_email_extracts_actions_deadlines_questions():
    r = run("email", "Dear team, please approve the budget by Friday. Can you confirm the venue? Sara will send the contract tomorrow. Kind regards")
    assert r["type"] == "email"
    assert r["meta"]["action_count"] >= 2
    assert any("friday" in d.lower() for d in [i for s in r["sections"] if s["title"] == "Deadlines" for i in s["items"]])
    assert r["draft"] and "Hello" in r["draft"]

def test_email_tones_differ():
    text = "Dear team, please review the proposal by Monday. Regards"
    assert run("email", text, tone="friendly")["draft"] != run("email", text, tone="concise")["draft"]

def test_support_billing_critical_escalates():
    r = support_engine("This is unacceptable!! Charged twice, third time, refund immediately or I call my lawyer!")
    assert r["meta"]["category"] == "billing"
    assert r["meta"]["urgency"] in ("high", "critical")
    assert r["priority"] >= 85
    assert "sorry" in r["draft"].lower()

def test_support_feedback_low_urgency():
    r = support_engine("I love the app, great work, one suggestion for later.")
    assert r["meta"]["category"] == "feedback"
    assert r["meta"]["urgency"] in ("low", "normal")

def test_support_categories():
    cases = {"technical": "The app crashes with an error at login",
             "account": "I am locked out of my account, verification missing",
             "shipping": "My package delivery tracking says delivered but nothing arrived"}
    for cat, text in cases.items():
        assert support_engine(text)["meta"]["category"] == cat

def test_caption_variants_and_tags():
    r = run("instagram", "caption for sunset sea travel photo in Tunis", length="medium")
    assert r["meta"]["variant_count"] == 5
    assert len(r["meta"]["hashtags"]) >= 5
    assert "#" in r["draft"]

def test_caption_length_options():
    text = "caption for city street photography at dawn"
    assert len(run("instagram", text, length="long")["draft"]) > len(run("instagram", text, length="short")["draft"])

def test_caption_deterministic():
    text = "caption for a quiet cafe morning"
    assert run("instagram", text)["draft"] == run("instagram", text)["draft"]

def test_meeting_decisions_actions_risks():
    r = run("meeting", "Meeting notes. We decided to launch in March. Sara will prepare the page by Friday. Risk: supplier delay may block us. What about pricing?")
    assert r["meta"]["decision_count"] >= 1
    assert r["meta"]["action_count"] >= 1
    assert r["meta"]["risk_count"] >= 1
    assert "Decisions" in r["draft"]

def test_planner_domains():
    assert run("planner", "Plan the launch of my app product")["meta"]["domain"] == "launch"
    assert run("planner", "Organize a workshop event for 50 people")["meta"]["domain"] == "event"
    r = run("planner", "Plan my marketing campaign for social audience")
    assert r["meta"]["step_count"] >= 5 and "☐" in r["draft"]

def test_auto_route_envelope():
    r = run("auto", "Dear team, please confirm by Friday. Kind regards")
    assert r["type"] == "email"
    assert r["meta"]["routed_from"] == "auto"
    assert r["pipeline"][0]["stage"] == "Route"
    assert r["follow_up"]["title"]

def test_every_engine_envelope():
    samples = {"email": "Dear team, please reply by Monday. Regards",
               "support": "My invoice charge is wrong, refund please",
               "instagram": "caption for sea sunset travel",
               "meeting": "Meeting: we decided X. Sara will do Y by Friday.",
               "planner": "Plan the launch of my website product"}
    for kind, text in samples.items():
        r = run(kind, text)
        for key in ("type", "headline", "summary", "sections", "draft", "meta", "evidence", "confidence", "priority", "pipeline", "follow_up"):
            assert key in r, (kind, key)
        assert 0 <= r["priority"] <= 100 and 0.5 <= r["confidence"] <= 0.97

def test_sentiment_negation():
    assert sentiment("not good at all")["score"] < sentiment("good")["score"]
    assert sentiment("excellent, amazing, I love it")["label"] == "positive"
    assert sentiment("terrible, awful, worst")["label"] == "negative"

def test_deadlines_and_actions():
    assert deadlines("Please send it by Friday")
    items = action_items("Sara will prepare the report by Friday.")
    assert items and items[0]["owner"] == "Sara"

def test_no_network_or_eval_in_source():
    root = Path(__file__).parent.parent
    banned = ("import requests", "urllib.request", "eval(", "exec(", "pickle", "openai", "socket")
    for path in list((root / "agent").glob("*.py")) + [root / "main.py"]:
        src = path.read_text().lower()
        for b in banned:
            assert b not in src, (path, b)
