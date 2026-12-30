"""Synthetic labelled benchmark: support triage + auto-router.

Labels are known by construction (template-generated). This measures the
mechanics of the deterministic engines — keyword triage and routing — not
real-world inbox accuracy. Hard mixed cases are included on purpose and
reported, not hidden. Usage: python scripts/run_benchmark.py [--check]
"""
import json, sys, time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agent.engines import route, support_engine

ROOT = Path(__file__).parent.parent

SUPPORT_TEMPLATES = {
    "billing": ["I was charged twice for my subscription, please refund the extra payment.",
                "The invoice total is wrong and my card was overcharged.",
                "Why did the price increase? My billing receipt shows a higher charge.",
                "I paid for the annual plan but the payment failed and I was still charged.",
                "Please send a copy of my invoice and explain this charge.",
                "My subscription renewed without warning and I want a refund.",
                "The payment went through but my receipt never arrived.",
                "Double charge on my card this month, billing needs to fix this."],
    "technical": ["The app crashes with an error every time I login.",
                  "Your website is not working, the page keeps loading forever.",
                  "I get a 404 error after the update failed to install.",
                  "The sync is broken and my data disappeared from the app.",
                  "Password reset link leads to an error page.",
                  "The app is broken since yesterday, nothing loads.",
                  "Login fails with a bug message on the website.",
                  "Every update failed and now the app will not open."],
    "account": ["I am locked out of my account and verification never arrives.",
                "Please delete my account and all my profile data.",
                "I cannot access my account after changing my email address.",
                "How do I register a second account for my team?",
                "My profile shows the wrong email address and I cannot change it.",
                "Account access was removed and I need it restored.",
                "Sign up keeps rejecting my email address.",
                "I need to transfer my account to a new owner."],
    "shipping": ["My order still has not arrived, where is the delivery?",
                 "The package tracking says delivered but nothing arrived.",
                 "Shipping is late and the courier cannot find my address.",
                 "The shipment was damaged when the package arrived.",
                 "Order #4821 delivery date passed a week ago.",
                 "Can you update the delivery address for my order?",
                 "Tracking has not moved in five days, where is my package?",
                 "The courier left the shipment at the wrong house."],
    "feedback": ["I love the new dashboard, great work, one suggestion though.",
                 "Feature request: it would improve my workflow a lot.",
                 "Feedback: the export idea is brilliant, wish it supported PDF.",
                 "Great product, my only suggestion is a dark mode.",
                 "I love how fast support replies, keep it up.",
                 "An idea to improve onboarding for new users.",
                 "Wonderful experience overall, a small feature request inside.",
                 "Your team is great, here is feedback on the pricing page."],
}
# deliberately hard: two categories compete
HARD = [("billing", "I was charged for an order that never arrived and the delivery tracking is empty."),
        ("technical", "The invoice page shows an error and my payment receipt will not load."),
        ("shipping", "The app says my package was delivered but the account page shows no order."),
        ("account", "I cannot login to check my invoice and the password page is broken.")]

URGENT = ["This is urgent, the system is down and I cannot work, fix it immediately!",
          "ASAP please, charged twice and this is the third time, unacceptable!!",
          "Emergency: fraud on my card, contact me right now.",
          "Still waiting after a week, this is urgent and I will call my lawyer."]
CALM = ["Whenever you have a moment, could you explain the invoice?",
        "No rush at all, just a question about my account profile.",
        "Hello, I would like to know more about delivery options.",
        "Thanks for the great app, one small suggestion for later."]

ROUTE_TEMPLATES = {
    "email": ["Dear team, please find attached the report. Kind regards, Ahmed",
              "Hello team, please confirm the budget by Friday. Best regards",
              "Subject: Proposal. Dear Sara, please review and reply. Sincerely"],
    "support": ["I was charged twice, refund me, the app shows an error at login.",
                "My order delivery is missing and tracking is broken, help me.",
                "Password login problem with my subscription invoice."],
    "instagram": ["Write a caption for this reel about a sunset photo, hashtags please.",
                  "Instagram caption for behind the scenes of my workshop, followers will love it.",
                  "Caption idea for a post about the old city at dawn."],
    "meeting": ["Meeting notes: we decided to hire, attendees agreed on next steps and action items.",
                "Agenda for tomorrow: discussed budget, minutes attached, we agreed on owners.",
                "In the meeting we decided the launch date and discussed risks."],
    "planner": ["Plan the launch of my product, give me a roadmap and steps to organize it.",
                "Goal: prepare for a marketing campaign, strategy and project plan please.",
                "How do I organize a workshop event? Plan the steps."],
}

def build_dataset():
    items = []
    for cat, texts in SUPPORT_TEMPLATES.items():
        for t in texts:
            items.append({"task": "support_category", "text": t, "label": cat})
    for cat, t in HARD:
        items.append({"task": "support_category", "text": t, "label": cat, "hard": True})
    for t in URGENT:
        items.append({"task": "urgency", "text": t, "label": "high_or_critical"})
    for t in CALM:
        items.append({"task": "urgency", "text": t, "label": "low_or_normal"})
    for kind, texts in ROUTE_TEMPLATES.items():
        for t in texts:
            items.append({"task": "router", "text": t, "label": kind})
    return items

def evaluate(items):
    per_task = defaultdict(lambda: [0, 0])
    per_category = defaultdict(lambda: [0, 0])
    confusion = Counter(); latencies = []; rows = []
    for it in items:
        t0 = time.perf_counter()
        if it["task"] == "support_category":
            pred = support_engine(it["text"])["meta"]["category"]
            per_category[it["label"]][1] += 1
            if pred == it["label"]: per_category[it["label"]][0] += 1
            else: confusion[(it["label"], pred)] += 1
        elif it["task"] == "urgency":
            u = support_engine(it["text"])["meta"]["urgency"]
            pred = "high_or_critical" if u in ("high", "critical") else "low_or_normal"
        else:
            pred, _, _ = route(it["text"])
        latencies.append((time.perf_counter() - t0) * 1000)
        ok = pred == it["label"]
        per_task[it["task"]][1] += 1
        if ok: per_task[it["task"]][0] += 1
        rows.append({**it, "predicted": pred, "correct": ok})
    latencies.sort()
    summary = {
        "examples": len(items),
        "accuracy_by_task": {k: round(v[0] / v[1], 3) for k, v in sorted(per_task.items())},
        "support_accuracy_by_category": {k: round(v[0] / v[1], 3) for k, v in sorted(per_category.items())},
        "confusions": {f"{a}->{b}": n for (a, b), n in sorted(confusion.items())},
        "median_latency_ms": round(latencies[len(latencies) // 2], 3),
        "note": "Synthetic template-labelled data; measures engine mechanics, not real-world inbox accuracy. Hard mixed-category cases included.",
    }
    return summary, rows

def figure_svg(title, data, path):
    """Editorial bar chart, ink/ivory/orange, no external assets."""
    w, row_h, pad = 1120, 64, 40
    h = pad * 2 + 60 + row_h * len(data)
    bars = []
    for i, (label, value) in enumerate(data.items()):
        y = pad + 60 + i * row_h
        bw = int((w - pad * 2 - 260) * value)
        color = "#147d74" if value >= 0.9 else "#e4572e" if value < 0.7 else "#c98a2d"
        bars.append(f'<text x="{pad}" y="{y+24}" font-family="Helvetica" font-size="24" fill="#15120f">{label}</text>'
                    f'<rect x="{pad+240}" y="{y}" width="{w-pad*2-260}" height="30" rx="15" fill="#eadfca"/>'
                    f'<rect x="{pad+240}" y="{y}" width="{bw}" height="30" rx="15" fill="{color}"/>'
                    f'<text x="{pad+250+bw}" y="{y+24}" font-family="Helvetica" font-size="24" font-weight="bold" fill="#15120f">{value:.0%}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           f'<rect width="{w}" height="{h}" fill="#f3eee4"/>'
           f'<text x="{pad}" y="{pad+24}" font-family="Georgia" font-size="34" fill="#15120f">{title}</text>'
           + "".join(bars) + "</svg>")
    Path(path).write_text(svg)

def main():
    items = build_dataset()
    summary, rows = evaluate(items)
    bench = ROOT / "benchmark"; bench.mkdir(exist_ok=True)
    (bench / "dataset.json").write_text(json.dumps(items, indent=1))
    (bench / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    fig = ROOT / "assets" / "figures"; fig.mkdir(parents=True, exist_ok=True)
    figure_svg("Accuracy by task (synthetic benchmark)", summary["accuracy_by_task"], fig / "accuracy-by-task.svg")
    figure_svg("Support triage accuracy by category", summary["support_accuracy_by_category"], fig / "triage-by-category.svg")
    print(json.dumps(summary, indent=1))
    if "--check" in sys.argv:
        assert summary["accuracy_by_task"]["router"] >= 0.8, "router regressed"
        assert summary["accuracy_by_task"]["support_category"] >= 0.8, "triage regressed"
        print("benchmark check: OK")

if __name__ == "__main__":
    main()
