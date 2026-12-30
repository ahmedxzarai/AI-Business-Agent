"""Five deterministic workflow engines + auto-router.

Every engine returns the same structured envelope so the Command Center can
render, queue, prioritise and analyse any item uniformly:
  type, headline, summary, sections[{title, items[]}], draft, meta{...},
  evidence[], confidence, priority (0-100), pipeline[{stage, detail}]
"""
import hashlib, re
from .textutil import (sentences, tokens, keywords, sentiment, deadlines,
                       action_items, questions, extractive_summary, confidence)

# ---------------------------------------------------------------- router
ROUTE_SIGNALS = {
    "email": ["dear", "regards", "sincerely", "subject:", "hi team", "hello team", "please find attached", "kind regards", "best regards", "to whom"],
    "support": ["refund", "not working", "broken", "error", "charged", "invoice", "password", "login", "delivery", "order #", "subscription", "cancel my", "help me", "issue with", "problem with", "complaint"],
    "instagram": ["caption", "instagram", "reel", "post about", "hashtag", "followers", "photo of", "sunset", "behind the scenes"],
    "meeting": ["meeting", "attendees", "agenda", "decided", "agreed", "action items", "minutes", "discussed", "we agreed", "next steps"],
    "planner": ["plan", "launch", "goal", "strategy", "roadmap", "organize", "organise", "prepare for", "how do i", "steps to", "project"],
}
def route(text):
    low = text.lower(); scores = {}
    for kind, signals in ROUTE_SIGNALS.items():
        scores[kind] = sum(2 if " " in s else 1 for s in signals if s in low)
    best = max(scores, key=scores.get)
    ranked = sorted(scores.values(), reverse=True)
    margin = ranked[0] - (ranked[1] if len(ranked) > 1 else 0)
    if ranked[0] == 0:
        return "planner", 0.5, scores
    return best, confidence(margin, ranked[0]), scores

def _env(kind, headline, summary, sections, draft, meta, evidence, conf, priority, pipeline):
    return {"type": kind, "headline": headline, "summary": summary,
            "sections": sections, "draft": draft, "meta": meta,
            "evidence": evidence, "confidence": conf, "priority": priority,
            "pipeline": pipeline}

def _pipe(*stages):
    return [{"stage": s, "detail": d, "status": "done"} for s, d in stages]

# ---------------------------------------------------------------- email
def email_engine(text, tone="professional"):
    summ = extractive_summary(text, 3)
    actions = action_items(text); dls = deadlines(text); qs = questions(text)
    sent = sentiment(text); kw = keywords(text, 5)
    urgency = "high" if any(w in text.lower() for w in ("urgent", "asap", "deadline", "today", "immediately")) else "normal"
    subject = "Re: " + (" ".join(kw[:4]).title() if kw else "Your message")
    greet = {"professional": "Hello,", "friendly": "Hi there,", "concise": "Hello,"}[tone]
    ack = summ[0] if summ else "your message"
    body_actions = ""
    if actions:
        body_actions = "\n\nOn the actions raised:\n" + "\n".join(
            f"- {a['task']}" + (f" (by {a['deadline']})" if a["deadline"] else "") for a in actions[:4])
    closing = {"professional": "Thank you for bringing this to my attention. I will follow up shortly.\n\nKind regards",
               "friendly": "Thanks for sending this over — I'll get back to you very soon!\n\nWarmly",
               "concise": "Noted. I will confirm next steps today.\n\nRegards"}[tone]
    draft = f"{greet}\n\nThank you for your email regarding: {ack}{body_actions}\n\n{closing}"
    sections = [{"title": "Summary", "items": summ},
                {"title": "Action items", "items": [f"{a['task']} — owner: {a['owner']}" + (f", by {a['deadline']}" if a["deadline"] else "") for a in actions] or ["No explicit action items detected."]},
                {"title": "Deadlines", "items": dls or ["None stated."]},
                {"title": "Open questions", "items": qs or ["None."]}]
    priority = 80 if urgency == "high" else 55 if actions else 35
    return _env("email", f"Email brief — {subject[4:]}", " ".join(summ), sections, draft,
                {"subject_suggestion": subject, "urgency": urgency, "sentiment": sent["label"],
                 "tone": tone, "keywords": kw, "action_count": len(actions)},
                summ, confidence(3, len(actions) + len(dls)), priority,
                _pipe(("Intake", "Email received into inbox"), ("Summarize", f"{len(summ)} key sentences extracted"),
                      ("Extract", f"{len(actions)} actions · {len(dls)} deadlines · {len(qs)} questions"),
                      ("Draft", f"{tone} reply prepared"), ("Queue", f"Priority {priority}/100")))

# ---------------------------------------------------------------- support
CATEGORIES = {
    "billing": ["invoice", "charged", "charge", "refund", "payment", "billing", "price", "subscription", "receipt", "card", "paid", "overcharged"],
    "technical": ["error", "bug", "crash", "broken", "not working", "login", "password", "app", "website", "loading", "404", "sync", "update failed"],
    "account": ["account", "sign up", "register", "profile", "email address", "delete my", "access", "locked", "verification"],
    "shipping": ["delivery", "shipping", "package", "order", "tracking", "arrived", "courier", "shipment", "delivered"],
    "feedback": ["love", "great", "suggestion", "feature request", "feedback", "improve", "idea", "wish"],
}
URGENCY_CUES = ["urgent", "asap", "immediately", "right now", "emergency", "down", "cannot work", "can't work", "legal", "lawyer", "fraud", "scam", "charged twice", "still waiting", "third time", "unacceptable"]
NEXT_STEPS = {
    "billing": "I have flagged the charge for review and will confirm the outcome and any refund timeline by email.",
    "technical": "I have logged the fault with our technical team and will update you as soon as we have a fix or a workaround.",
    "account": "I have started the account check and will confirm once access is restored.",
    "shipping": "I am checking the shipment status with the carrier and will send you the updated tracking details.",
    "feedback": "I have passed your suggestion to the product team — ideas like this genuinely shape what we build next.",
    "general": "I have passed this to the right team and will follow up with a clear next step.",
}
SLA = {"critical": "Respond within 1 hour", "high": "Respond within 4 hours",
       "normal": "Respond within 1 business day", "low": "Respond within 2 business days"}

def support_engine(text, tone="professional"):
    low = text.lower()
    scores = {c: sum(1 for w in ws if w in low) for c, ws in CATEGORIES.items()}
    best = max(scores, key=scores.get)
    category = best if scores[best] > 0 else "general"
    ranked = sorted(scores.values(), reverse=True)
    margin = ranked[0] - (ranked[1] if len(ranked) > 1 else 0)
    sent = sentiment(text)
    cue_hits = [c for c in URGENCY_CUES if c in low]
    caps = sum(1 for w in text.split() if len(w) > 3 and w.isupper())
    excl = text.count("!")
    urgency_score = len(cue_hits) * 2 + (2 if sent["score"] < -0.5 else 1 if sent["score"] < -0.2 else 0) + min(2, caps) + min(2, excl // 2)
    urgency = "critical" if urgency_score >= 6 else "high" if urgency_score >= 4 else "normal" if urgency_score >= 2 else "low"
    escalate = urgency in ("critical",) or any(w in low for w in ("legal", "lawyer", "fraud", "scam"))
    summ = extractive_summary(text, 2)
    empathy = ("I'm very sorry for the frustration this has caused — you deserve a clear answer, and I'm on it now."
               if sent["label"] == "negative" else "Thank you for getting in touch — happy to help with this.")
    draft = (f"Hello,\n\n{empathy}\n\n{NEXT_STEPS[category]}\n\n"
             f"Our target: {SLA[urgency].lower()}. If anything changes in the meantime, just reply to this message.\n\nKind regards,\nSupport")
    sections = [{"title": "Triage", "items": [f"Category: {category}", f"Urgency: {urgency}", f"Sentiment: {sent['label']} ({sent['score']})", f"SLA: {SLA[urgency]}", f"Escalate: {'yes' if escalate else 'no'}"]},
                {"title": "What the customer said", "items": summ},
                {"title": "Urgency signals", "items": cue_hits or ["No strong urgency cues."]}]
    priority = {"critical": 98, "high": 85, "normal": 55, "low": 30}[urgency]
    return _env("support", f"Support triage — {category} · {urgency}", " ".join(summ), sections, draft,
                {"category": category, "urgency": urgency, "sentiment": sent["label"],
                 "sla": SLA[urgency], "escalate": escalate, "category_scores": scores},
                [w for w, _ in sent["evidence"]] + cue_hits, confidence(margin, scores[best] + len(cue_hits)), priority,
                _pipe(("Intake", "Customer message received"), ("Triage", f"{category} · {urgency} · {sent['label']}"),
                      ("Draft", "Empathetic reply with next step prepared"), ("Follow-up", SLA[urgency]),
                      ("Queue", f"Priority {priority}/100" + (" · escalate" if escalate else ""))))

# ---------------------------------------------------------------- instagram
HOOKS = ["Some moments ask to be looked at twice.", "The detail everyone walks past.",
         "Not the loudest frame. The truest one.", "A small detour, well taken.",
         "Proof that patience has a shutter speed.", "Where the light decided to stay."]
CTAS = ["Save this for the day you need it.", "Tell me what you see first.",
        "Share it with someone who looks twice.", "Follow for the next detour."]
TAG_POOL = {"travel": ["#travelphotography", "#wanderlust", "#hiddenplaces"], "city": ["#citylife", "#streetphotography", "#urbanstories"],
            "sea": ["#seaside", "#coastallight", "#mediterranean"], "food": ["#foodstory", "#tastemade", "#onthetable"],
            "work": ["#buildinpublic", "#smallbusiness", "#behindthescenes"], "nature": ["#naturephotography", "#goldenhour", "#quietplaces"]}
def caption_engine(text, tone="editorial", length="medium"):
    kw = keywords(text, 6)
    seed = int(hashlib.sha256(text.encode()).hexdigest(), 16)
    topic = " ".join(kw[:3]) if kw else "this moment"
    tags = []
    low = text.lower()
    for theme, pool in TAG_POOL.items():
        if theme in low or any(w in low for w in theme.split()):
            tags += pool
    tags += ["#" + w.replace("-", "") for w in kw[:4]]
    tags += ["#theartoflookingtwice", "#witsmith"]
    tags = list(dict.fromkeys(tags))[:12]
    variants = []
    for i in range(5):
        hook = HOOKS[(seed + i) % len(HOOKS)]
        cta = CTAS[(seed + i) % len(CTAS)]
        if length == "short":
            cap = f"{hook}\n{cta}"
        elif length == "long":
            cap = (f"{hook}\n\n{topic.capitalize()} — shot slowly, on purpose. "
                   f"Some scenes explain themselves; this one asked for a second look, and the second look was the whole story.\n\n{cta}")
        else:
            cap = f"{hook}\n{topic.capitalize()}, exactly as it was.\n{cta}"
        variants.append(cap + "\n\n" + " ".join(tags))
    sections = [{"title": f"Caption variant {i+1}", "items": [v]} for i, v in enumerate(variants)]
    sections.append({"title": "Hashtags", "items": [" ".join(tags)]})
    return _env("instagram", f"Caption studio — {topic}", variants[0].split("\n")[0], sections, variants[0],
                {"tone": tone, "length": length, "keywords": kw, "hashtags": tags, "variant_count": 5},
                kw, 0.8, 30,
                _pipe(("Intake", "Caption brief received"), ("Hooks", "5 editorial openings generated"),
                      ("Variants", f"5 {length} captions with CTAs"), ("Tags", f"{len(tags)} hashtags curated"),
                      ("Queue", "Priority 30/100")))

# ---------------------------------------------------------------- meeting
def meeting_engine(text, tone="professional"):
    sents = sentences(text)
    decisions = [s for s in sents if any(w in s.lower() for w in ("decided", "agreed", "decision", "approved", "we will go with", "confirmed that"))]
    risks = [s for s in sents if any(w in s.lower() for w in ("risk", "blocked", "blocker", "concern", "delay", "problem", "issue"))]
    actions = action_items(text); qs = questions(text); summ = extractive_summary(text, 3)
    follow = "Hello team,\n\nThank you for today's meeting. Summary:\n" + "\n".join(f"- {s}" for s in summ)
    if decisions: follow += "\n\nDecisions:\n" + "\n".join(f"- {d}" for d in decisions)
    if actions: follow += "\n\nActions:\n" + "\n".join(f"- {a['task']} ({a['owner']}" + (f", by {a['deadline']}" if a["deadline"] else "") + ")" for a in actions)
    follow += "\n\nPlease reply if anything above does not match your understanding.\n\nKind regards"
    sections = [{"title": "Summary", "items": summ},
                {"title": "Decisions", "items": decisions or ["No explicit decisions recorded."]},
                {"title": "Action items", "items": [f"{a['task']} — {a['owner']}" + (f", by {a['deadline']}" if a["deadline"] else "") for a in actions] or ["None detected."]},
                {"title": "Risks & blockers", "items": risks or ["None raised."]},
                {"title": "Open questions", "items": qs or ["None."]}]
    priority = 75 if risks else 60 if actions else 40
    return _env("meeting", "Meeting brief — decisions & actions", " ".join(summ), sections, follow,
                {"decision_count": len(decisions), "action_count": len(actions), "risk_count": len(risks)},
                decisions[:3], confidence(3, len(decisions) + len(actions)), priority,
                _pipe(("Intake", "Meeting notes received"), ("Distill", f"{len(decisions)} decisions found"),
                      ("Extract", f"{len(actions)} actions · {len(risks)} risks"), ("Draft", "Follow-up email prepared"),
                      ("Queue", f"Priority {priority}/100")))

# ---------------------------------------------------------------- planner
DOMAINS = {
    "launch": (["launch", "release", "product", "app", "website"],
               ["Define the one-sentence promise and who it is for", "Freeze scope: must-have vs later list", "Build the smallest complete version", "Test with 5 real users and fix blockers", "Prepare launch assets (page, screenshots, announcement)", "Soft-launch to a small audience", "Collect feedback for 7 days, then announce publicly"]),
    "marketing": (["marketing", "campaign", "social", "audience", "content", "brand"],
                  ["Define audience and the one message", "Audit current channels and what already works", "Draft 2 weeks of content around one theme", "Schedule posts and prepare visuals", "Engage daily: reply, comment, learn", "Measure reach vs saves/shares, double down on the winner"]),
    "event": (["event", "workshop", "conference", "meetup", "wedding"],
              ["Fix date, venue and budget ceiling", "List guests/speakers and confirm availability", "Book venue and essential suppliers", "Prepare programme and materials", "Send invitations with a clear RSVP deadline", "Rehearse the run-of-show", "Day-of checklist and one named problem-solver"]),
    "hiring": (["hire", "hiring", "recruit", "job", "candidate"],
               ["Write the role in outcomes, not tasks", "Define must-have skills and a work-sample test", "Publish where your candidates actually are", "Screen with the work sample first", "Structured interviews, same questions for all", "Reference checks and a clear written offer"]),
}
GENERIC = ["Clarify the outcome in one sentence and how success is measured",
           "List constraints: time, budget, people", "Break the goal into 3-5 milestones",
           "Do the smallest first step today", "Schedule focused work blocks for each milestone",
           "Review progress weekly and cut what is not working", "Ship, measure, then improve"]
def planner_engine(text, tone="professional"):
    low = text.lower(); domain, steps = "general", GENERIC
    for name, (cues, plan) in DOMAINS.items():
        if any(c in low for c in cues):
            domain, steps = name, plan; break
    kw = keywords(text, 5); dls = deadlines(text)
    checklist = [f"☐ {s}" for s in steps]
    sections = [{"title": f"Plan — {domain}", "items": checklist},
                {"title": "First step today", "items": [steps[0]]},
                {"title": "Watch-outs", "items": ["Scope creep: write the 'later' list before starting.",
                                                  "No deadline stated — set one, or the plan drifts." if not dls else f"Deadline noted: {dls[0]}. Work backwards from it.",
                                                  "One owner per milestone, named, not 'the team'."]}]
    draft = "Goal: " + text.strip()[:200] + "\n\n" + "\n".join(checklist)
    return _env("planner", f"Task plan — {domain}", steps[0], sections, draft,
                {"domain": domain, "keywords": kw, "step_count": len(steps), "deadlines": dls},
                kw, 0.78, 45,
                _pipe(("Intake", "Goal received"), ("Classify", f"{domain} playbook selected"),
                      ("Breakdown", f"{len(steps)} checklist steps"), ("Prioritise", "First step for today named"),
                      ("Queue", "Priority 45/100")))

ENGINES = {"email": email_engine, "support": support_engine, "instagram": caption_engine,
           "meeting": meeting_engine, "planner": planner_engine}

def run(task_type, text, tone="professional", length="medium"):
    routed, route_conf, scores = (None, None, None)
    if task_type == "auto":
        routed, route_conf, scores = route(text)
        task_type = routed
    fn = ENGINES[task_type]
    result = fn(text, tone=tone, length=length) if task_type == "instagram" else fn(text, tone=tone)
    if routed:
        result["meta"]["routed_from"] = "auto"
        result["meta"]["route_confidence"] = route_conf
        result["meta"]["route_scores"] = scores
        result["pipeline"] = [{"stage": "Route", "detail": f"Auto-routed to {routed} (confidence {route_conf})", "status": "done"}] + result["pipeline"]
    # follow-up task, the pipeline's last mile
    result["follow_up"] = {"title": f"Follow up: {result['headline']}",
                           "priority": result["priority"],
                           "due": (result["meta"].get("deadlines") or [None])[0] if isinstance(result["meta"].get("deadlines"), list) else None,
                           "sla": result["meta"].get("sla")}
    return result
