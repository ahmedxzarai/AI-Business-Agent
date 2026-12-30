<div align="center">

# ◉ AI Business Agent v2

### Business Command Center · Auto-Routing · Triage · Drafts · Priority Queue

<img src="assets/badges/python.svg" alt="Python"> <img src="assets/badges/fastapi.svg" alt="FastAPI"> <img src="assets/badges/tests.svg" alt="Tests"> <img src="assets/badges/benchmark.svg" alt="Benchmark"> <img src="assets/badges/licence.svg" alt="Licence">

## One inbox. Every workflow.

Paste any business text — an email, a complaint, meeting notes, a caption brief, a goal.
It is routed, triaged, summarised, drafted and queued by priority.

**[Workflows](#the-five-workflows)** · **[Benchmark](#benchmark--measured-with-the-hard-cases-showing)** · **[Architecture](#architecture)** · **[Security](#security-posture)** · **[Run it](#run-it)** · **[Scope](#scope)**

<br>

| Router accuracy (synthetic) | Triage accuracy (synthetic) | Examples | Median latency |
| --- | --- | --- | --- |
| **100%** | **93.2%** | **67** | **0.02 ms / item** |

Benchmark figures are measured on synthetic, template-labelled data whose labels are known by construction.
They test the engines' mechanics — with deliberately hard mixed cases reported in plain sight below.

</div>

<br>

## The idea

A small business does not have five separate problems. It has one inbox where everything arrives mixed together: the angry customer, the client email with a Friday deadline, the meeting that produced three actions and no owner, the caption that still is not written.

AI Business Agent v2 treats that inbox as one system. Every item enters the same pipeline —

**Intake → Route → Analyse → Draft → Follow-up → Priority queue**

— and leaves as structured, inspectable output: a headline, a summary, the evidence behind the judgement, a ready-to-copy draft, a confidence score, and a priority that decides what you touch first. The dashboard shows the workload, the urgency mix and the queue, so the day starts with a decision instead of a scroll.

The engines are deterministic and run entirely on your own machine; no external service is required. The same text always produces the same result, and every classification shows the signals that produced it.

<br>

## The five workflows

**Email brief** — extractive summary, action items with owners, deadlines, open questions, sentiment, and a reply draft in professional, friendly or concise tone, with a subject suggestion.

**Support triage** — category (billing, technical, account, shipping, feedback), urgency from explicit cues plus sentiment, an SLA target, an escalation flag, and an empathetic reply draft with a concrete next step per category.

**Caption studio** — five editorial variants with hooks and calls to action, curated hashtags, and short / medium / long length options. Deterministic: the same brief always yields the same set.

**Meeting brief** — decisions, action items with owners and deadlines, risks and blockers, open questions, and a follow-up email ready to send to the team.

**Task planner** — domain playbooks (launch, marketing, event, hiring, general) turned into a checklist, with the first step for today named and the usual watch-outs flagged.

Around them sit the Command Center pieces: a **priority queue** (highest priority first, oldest first within a band), **workload analytics** (items by workflow, urgency and support category, average confidence, high-priority count), and a **templates library** of eight ready business texts.

<br>

## How a customer message flows

> *"This is unacceptable!! I was charged twice for my subscription and the app still shows an error when I login. This is the third time I write. Refund me immediately or I will contact my lawyer."*

| Stage | What happens |
| --- | --- |
| Route | Auto-routed to **support** — billing and login signals dominate |
| Triage | Category **billing** · urgency **critical** · sentiment negative · escalate: yes |
| Draft | Apology first, then the concrete next step: charge flagged for review, refund timeline confirmed by email |
| Follow-up | SLA: respond within 1 hour |
| Queue | Priority **98/100** — top of the queue, ahead of everything calm |

That is the whole point of the design: the loudest problem is also, measurably, the first one you see.

<br>

## Benchmark — measured, with the hard cases showing

The benchmark is **synthetic by design**: 67 template-labelled examples across three tasks — support category, urgency band, and auto-router — whose labels are known by construction. It also includes deliberately hard messages where two categories compete (*"charged for an order that never arrived"*), because that is where keyword triage earns or loses trust.

### Figure 1 — Accuracy by task

Each bar is accuracy on one task. Read it as a map of the mechanics, not a single headline score.

<div align="center"><img src="assets/figures/accuracy-by-task.svg" width="560" alt="Accuracy by task: router 100%, urgency 100%, support category 93.2%"></div>

<div align="center"><sub><b>What to see:</b> routing and urgency are exact on this set; category triage is where the hard cases live.</sub></div>

### Figure 2 — Triage accuracy by category

Each bar is accuracy within one support category, hard mixed cases included.

<div align="center"><img src="assets/figures/triage-by-category.svg" width="560" alt="Support triage accuracy by category: feedback and shipping 100%, account, billing and technical 88.9%"></div>

<div align="center"><sub><b>What to see:</b> the three misses are exactly the planted two-category messages — billing read as shipping, and similar.</sub></div>

Every confusion is listed in `benchmark/results.json`. Reproduce everything — dataset, results and figures — with one command:

```bash
python scripts/run_benchmark.py
```

<br>

## Architecture

```
                ┌────────────────────────────────────────────┐
  any text ───► │  Command inbox (same-origin dashboard)     │
                └──────────────────┬─────────────────────────┘
                                   ▼
                     Auto-router (signal scoring)
                                   ▼
        ┌────────┬────────┬────────┬────────┬────────┐
        │ Email  │Support │Caption │Meeting │Planner │
        └────────┴────────┴────────┴────────┴────────┘
                                   ▼
        Structured result: summary · evidence · draft
        confidence · priority · pipeline · follow-up
                                   ▼
        Bounded SQLite history ──► Priority queue
                               └─► Workload analytics
```

```
ai-business-agent/
├── main.py               # FastAPI app: hardened API + dashboard
├── agent/
│   ├── engines.py        # router + five workflow engines
│   ├── textutil.py       # sentences, sentiment, deadlines, actions
│   ├── storage.py        # bounded SQLite history, queue, analytics
│   └── templates.py      # templates library
├── static/index.html     # Command Center dashboard (no build step)
├── benchmark/            # dataset + per-example results
├── scripts/run_benchmark.py
├── tests/                # 29 tests: engines, API, security guards
└── assets/               # badges + figures generated from results
```

<br>

## Security posture

The app accepts text from whoever is looking at it and stores a bounded history. The guards match that threat model:

| Surface | Guard |
| --- | --- |
| Input size | 10,000-character ceiling per item, 64 KB request-body cap |
| Rate limiting | 60 requests/minute per IP, in-memory |
| CORS | Same-origin only — no wildcard, no credentials mode |
| Headers | CSP `default-src 'self'`, `nosniff`, frame denial, no-referrer |
| History | SQLite capped at 500 rows, paginated reads, delete one or clear all |
| Code | No `eval`/`exec`/pickle/network calls in the engines — a test enforces this |
| Dependencies | Pinned: FastAPI, Uvicorn, Pydantic. Nothing else at runtime |

History lives in a local `history.db` file that is git-ignored and docker-ignored. Delete it and the slate is clean.

<br>

## Run it

```bash
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` for the Command Center, `/api/docs` for the API, `/health` for the health check. A `Dockerfile` and a free-tier `render.yaml` are included for deployment.

Tests and benchmark:

```bash
pip install -r requirements-dev.txt
python -m pytest -q
python scripts/run_benchmark.py --check
```

<br>

## What changed in v2

v1 was a simulated template behind a wildcard-CORS API: the interface offered email, Instagram and support, but every choice fell through to the same general reply, history grew unbounded in memory, and the frontend only worked from a local file.

v2 is a different object: five real deterministic engines behind an auto-router, a visible pipeline per item, a priority queue, workload analytics, a templates library, bounded persistent history, a same-origin premium dashboard, and a benchmark that reports its own misses. The trade is stated plainly: a lexicon-and-rules engine will not write like a large language model — but every judgement it makes can be inspected, reproduced and trusted to behave the same tomorrow.

<br>

## Scope

English business text is the home ground — customer messages, client email, meeting notes, social briefs, goals. Within that ground, the system is at its best exactly where a busy inbox hurts: deciding what something is, how urgent it is, what it asks of you, and what to say back first.

<div align="center"><sub>○ WITSMITH — the art of looking twice.</sub></div>
