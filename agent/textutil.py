"""Deterministic text utilities shared by every engine. No network, no randomness."""
import re
from collections import Counter

STOP = set("""a an the and or but if then else when at by for with about into through after over between out against during without before under around among i you he she it we they me him her us them my your his its our their mine yours ours theirs am is are was were be been being have has had do does did will would shall should can could may might must this that these those as of to in on from not no yes so very just also than too""".split())

POS = {"great":2,"excellent":3,"amazing":3,"love":2,"happy":2,"pleased":2,"thank":1,"thanks":1,"good":1,"perfect":3,"awesome":3,"satisfied":2,"helpful":2,"fast":1,"smooth":1,"impressed":2,"delighted":3,"wonderful":3,"brilliant":3,"resolved":2,"fixed":1}
NEG = {"bad":-2,"terrible":-3,"awful":-3,"hate":-3,"angry":-3,"frustrated":-2,"disappointed":-2,"broken":-2,"fail":-2,"failed":-2,"failure":-2,"error":-1,"problem":-1,"issue":-1,"slow":-1,"worst":-3,"unacceptable":-3,"refund":-2,"cancel":-1,"wrong":-2,"missing":-1,"lost":-2,"damaged":-2,"delay":-1,"delayed":-2,"never":-1,"still":-1,"waiting":-1,"ignored":-2,"useless":-3,"scam":-3,"furious":-3,"annoyed":-2}

def sentences(text):
    parts = re.split(r'(?<=[.!?])\s+|\n+', text.strip())
    return [p.strip(" \t-•*") for p in parts if len(p.strip()) > 2]

def tokens(text):
    return re.findall(r"[a-z][a-z'-]+", text.lower())

def keywords(text, n=8):
    c = Counter(t for t in tokens(text) if t not in STOP and len(t) > 2)
    return [w for w, _ in c.most_common(n)]

def sentiment(text):
    toks = tokens(text)
    score, hits = 0, []
    for i, t in enumerate(toks):
        v = POS.get(t, NEG.get(t, 0))
        if v:
            if i and toks[i-1] in ("not", "never", "no"):
                v = -v * 0.7
            score += v; hits.append((t, round(v, 2)))
    norm = max(-1.0, min(1.0, score / 6.0))
    label = "positive" if norm > 0.12 else "negative" if norm < -0.12 else "neutral"
    return {"label": label, "score": round(norm, 3), "evidence": hits[:8]}

DATE_PATTERNS = [
    r"\b(?:by|before|due|deadline:?|until)\s+((?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|today|tonight|eod|end of (?:day|week|month)|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?)",
    r"\b((?:mon|tues|wednes|thurs|fri|satur|sun)day\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
    r"\b(tomorrow|today|tonight|next week|this week|eod)\b",
]
def deadlines(text):
    out = []
    for pat in DATE_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            v = m.group(1).strip()
            if v.lower() not in [x.lower() for x in out]:
                out.append(v)
    return out[:6]

ACTION_CUES = ("please", "need to", "needs to", "must", "should", "action:", "todo", "to-do", "follow up", "send", "review", "prepare", "confirm", "schedule", "call", "check", "update", "deliver", "finish", "complete", "arrange", "book", "pay", "approve", "sign", "reply", "respond", "fix", "investigate")
def action_items(text):
    items = []
    for s in sentences(text):
        low = s.lower()
        owner = None
        m = re.match(r"([A-Z][a-z]+)\s+(?:to|will|should|must)\b", s)
        if m: owner = m.group(1)
        m2 = re.search(r"@(\w+)", s)
        if m2: owner = m2.group(1)
        if any(c in low for c in ACTION_CUES) or owner:
            dl = deadlines(s)
            items.append({"task": s[:220], "owner": owner or "unassigned",
                          "deadline": dl[0] if dl else None})
    # de-duplicate, cap
    seen, out = set(), []
    for it in items:
        if it["task"].lower() not in seen:
            seen.add(it["task"].lower()); out.append(it)
    return out[:10]

def questions(text):
    return [s for s in sentences(text) if s.rstrip().endswith("?")][:6]

def extractive_summary(text, n=3):
    sents = sentences(text)
    if len(sents) <= n:
        return sents
    kw = Counter(t for t in tokens(text) if t not in STOP)
    scored = []
    for i, s in enumerate(sents):
        score = sum(kw[t] for t in set(tokens(s)) if t in kw)
        score += 3 if i == 0 else 0
        score += 2 if any(c in s.lower() for c in ("deadline", "decided", "urgent", "please", "need")) else 0
        scored.append((score, i, s))
    top = sorted(scored, reverse=True)[:n]
    return [s for _, _, s in sorted(top, key=lambda x: x[1])]

def confidence(margin, evidence_count):
    base = 0.5 + min(0.35, margin * 0.06) + min(0.12, evidence_count * 0.02)
    return round(min(0.97, base), 2)
