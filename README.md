# 🎵 VibeFinder — An Agentic Music Recommender

A CLI music recommender that scores songs against a user's taste profile, then
uses an **AI agent to review its own recommendations for bias** before showing
them — catching the "filter bubble" problem that plagues real recommenders.

---

## The Original Project (Modules 1–3)

This began as the **Music Recommender Simulation**, a content-based recommender
built to learn how AI systems turn data into predictions. Its original goals
were to represent songs and a user "taste profile" as data, design a
transparent **point-additive scoring rule** (genre +2, mood +1, energy
similarity, acoustic bonus), rank the catalog, and evaluate what the system got
right and wrong across normal and adversarial user profiles. That version was
100% deterministic — a scoring function and a sort, with no AI in the loop.

**This project extends it with a real AI feature:** an agentic self-critique
workflow that sits on top of the original scorer and actively improves what it
recommends.

---

## Title and Summary

**VibeFinder** takes a user's stated taste (favorite genre, mood, target energy,
acoustic preference) and returns a ranked list of songs *with a human-readable
reason for each pick*. The original scorer is fast and explainable, but it has a
well-known weakness it can't see in itself: **genre lock-in / filter bubbles** —
because genre is weighted most heavily, results skew hard toward the user's
stated favorite and rarely expose them to anything new.

The AI feature fixes this. An **agent plans, acts, checks its own work, and
fixes it**: it runs the scorer, critiques the resulting slate for filter-bubble
bias, and re-ranks to add diversity when it detects a problem — the same
mitigation real platforms layer on top of their scoring stage. This matters
because it turns a static scoring function into a system that can *reason about
the quality of its own output*, which is the core idea behind modern agentic AI.

---

## Architecture Overview

The full diagram lives in [`diagrams/architecture.md`](diagrams/architecture.md)
(rendered) and [`diagrams/architecture.mmd`](diagrams/architecture.mmd)
(Mermaid source). It has five stages:

1. **Input** — the song catalog ([`data/songs.csv`](data/songs.csv)) and a user
   taste profile.
2. **Scoring engine** ([`src/recommender.py`](src/recommender.py)) — the
   deterministic rule-based scorer. In the new design it is no longer the final
   step; it becomes a **tool the agent calls**.
3. **Agentic workflow** ([`src/agent.py`](src/agent.py)) — the AI feature, a
   `plan → act → check → fix → finalize` loop:
   - **Act:** call the scorer for a candidate slate.
   - **Check:** critique it for genre lock-in or a wrong-genre song ranking on
     energy alone.
   - **Fix:** re-rank / inject a diverse off-genre pick, then re-check.
   - **Finalize:** submit an ordered slate **plus a plain-English rationale**.
4. **Output** — the agent's verified slate and rationale (this is what the user
   sees — the AI changes the result, it isn't printed alongside it).
5. **Human & testing checks** — `pytest`, a 7-profile evaluation harness, and
   human bias review in [`model_card.md`](model_card.md) all validate the AI's
   output, and their findings feed back into tuning.

**Guardrails wrap the whole loop:** every tool call and critique is logged, the
loop is iteration-capped, malformed tool inputs are ignored rather than fatal,
and any LLM/network error degrades gracefully to a deterministic critic.

### The scoring rule (the agent's tool)

Each song starts at 0 and earns points for matching the user:

| Signal | Rule | Points |
|---|---|---|
| **Genre** | `song.genre == user.favorite_genre` | **+2.0** |
| **Mood** | `song.mood == user.favorite_mood` | **+1.0** |
| **Energy** | `1.0 × (1 − \|song.energy − target\|)` | **0 → +1.0** |
| **Acoustic** | `likes_acoustic and acousticness ≥ 0.6` | **+0.5** |

Genre is weighted highest on purpose (a categorical taste match should outweigh
any single continuous tie-breaker) — which is *exactly* what creates the
filter-bubble risk the agent then mitigates.

---

## Setup Instructions

**Requirements:** Python 3.9+.

1. **(Optional) Create a virtual environment:**

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # macOS / Linux
   .venv\Scripts\activate         # Windows
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app:**

   ```bash
   python -m src.main
   ```

   This works out of the box in **fallback mode** — a deterministic critic that
   needs no API key, network, or credentials. It runs the same for anyone who
   clones the repo.

4. **(Optional) Enable the full Claude-driven agent:**

   ```bash
   export ANTHROPIC_API_KEY=sk-ant-...      # enables "llm" mode
   export ANTHROPIC_MODEL=claude-opus-5     # optional; this is the default
   python -m src.main
   ```

5. **Run the tests:**

   ```bash
   pytest
   ```

6. **Run the reliability harness** (measures the AI's output, not just runs it):

   ```bash
   python -m src.main --report      # or: python -m src.evaluate
   ```

---

## Sample Interactions

The app runs a suite of user profiles. Below are three representative
input → output examples (deterministic fallback mode, so you can reproduce them
exactly).

### Example 1 — Agent keeps a healthy ranking

**Input:** `{'genre': 'pop', 'mood': 'happy', 'energy': 0.9}`

```
1. Sunrise City  —  Neon Echo        Score: 3.92   genre+mood+energy match
2. Gym Hero  —  Max Pulse            Score: 2.97   genre + energy
3. Rooftop Lights  —  Indigo Parade  Score: 1.86   mood + energy
4. Storm Runner  —  Voltline         Score: 0.99   energy only
5. Neon Overdrive  —  Pulsewave      Score: 0.95   energy only

Agent rationale: Kept the rule-based ranking: the top 5 span multiple genres
and show no genre lock-in, so no diversity nudge was needed.
```

Note the **honest outcome** — on the real catalog, high-energy songs from *other*
genres naturally crowd into the list, so there's no filter bubble to fix and the
agent says so instead of forcing a change.

### Example 2 — Agent detects a filter bubble and diversifies

**Input:** `{'genre': 'pop', 'mood': 'happy', 'energy': 0.8}` against a
genre-lopsided catalog (4 pop songs + 1 lofi).

```
CHECK: slate genres={'pop': 4}; dominant 'pop' at 100%.
FIX:   injected diverse pick 'Library Rain' (lofi).

1. Sunrise City (pop)      score=3.98
2. Rooftop Lights (pop)    score=3.96
3. Bubblegum Drive (pop)   score=3.90
4. Library Rain (lofi)     score=1.00   ← swapped in for diversity

Agent rationale: Detected a 'pop' filter bubble (100% of the top 4). Replaced
the weakest 'pop' pick with 'Library Rain' (lofi) to broaden exposure beyond
the stated favorite genre — the same 'genre lock-in' risk noted in the README.
```

This is the AI feature earning its place: it **changed the recommendation** to
counter a bias the raw scorer would have reproduced.

### Example 3 — Adversarial input degrades gracefully

**Input:** `{'genre': 'polka', 'mood': 'ecstatic', 'energy': 0.5}` — a genre and
mood that exist in *no* song.

```
1. Island Time  —  Sunny Harbor      Score: 1.00   energy only
2. Dust and Diesel  —  Cole Ridgeway Score: 0.95   energy only
...
Agent: fallback mode, 1 iteration(s)
```

No categorical match is possible, so ranking falls back to energy similarity
alone — the system still returns 5 songs and never crashes.

---

## Execution Evidence (reproducible)

Real, captured output so this project can be graded without running anything.
Full logs are in [`logs/`](logs/); representative excerpts are below. All were
produced in deterministic fallback mode, so re-running the commands reproduces
them exactly.

### Command: `python -m src.main`  →  [`logs/run_main.txt`](logs/run_main.txt)

**Input** — profile `{'genre': 'pop', 'mood': 'happy', 'energy': 0.9}`
**Output:**

```
================================================================
  Profile: High-Energy Pop
  Prefs:   {'genre': 'pop', 'mood': 'happy', 'energy': 0.9}
  Agent:   fallback mode, 1 iteration(s)
================================================================

  1. Sunrise City  —  Neon Echo
     Score: 3.92
     Why:   genre match (pop) (+2.0); mood match (happy) (+1.0); energy close to target (0.82) (+0.92)
  2. Gym Hero  —  Max Pulse
     Score: 2.97
     Why:   genre match (pop) (+2.0); energy close to target (0.93) (+0.97)
  ...
  Agent rationale: Kept the rule-based ranking: the top 5 span 4 genre(s) and
  show no genre lock-in, so no diversity nudge was needed.
```

### Command: `python -m src.evaluate`  →  [`logs/reliability_report.txt`](logs/reliability_report.txt)

Reliability/guardrail results — the harness checks output invariants across all
7 profiles plus determinism and bias mitigation:

```
============================================================
  RELIABILITY REPORT
============================================================
  [PASS] [High-Energy Pop] returns exactly 5 songs
  [PASS] [High-Energy Pop] no duplicate songs
  [PASS] [High-Energy Pop] all songs are from the catalog
  [PASS] [High-Energy Pop] every pick has a non-empty explanation
  [PASS] [High-Energy Pop] all scores are finite numbers
  [PASS] [High-Energy Pop] top pick has the highest score in the slate
  [PASS] [High-Energy Pop] agent produced a non-empty rationale
  ... (7 checks × 7 profiles) ...
  [PASS] [global] fallback output is deterministic
  [PASS] [global] breaks a filter bubble (adds an off-genre pick)
------------------------------------------------------------
  51/51 reliability checks passed
============================================================
```

### Command: `pytest -v`  →  [`logs/pytest.txt`](logs/pytest.txt)

```
tests/test_recommender.py::test_recommend_returns_songs_sorted_by_score PASSED [ 20%]
tests/test_recommender.py::test_explain_recommendation_returns_non_empty_string PASSED [ 40%]
tests/test_recommender.py::test_agentic_result_contract PASSED           [ 60%]
tests/test_recommender.py::test_fallback_critic_breaks_the_filter_bubble PASSED [ 80%]
tests/test_recommender.py::test_reliability_report_all_checks_pass PASSED [100%]

============================== 5 passed in 0.01s ===============================
```

### Guardrails & logging  →  [`logs/guardrails.txt`](logs/guardrails.txt)

**Bias guardrail + logging** — on a genre-locked slate (4 pop + 1 lofi) the
agent logs its `ACT → CHECK → FIX` reasoning and injects a diverse pick:

```
INFO recommender.agent: [fallback] ACT: scored 5 songs, took top 4.
INFO recommender.agent: [fallback] CHECK: slate genres={'pop': 4}; dominant 'pop' at 100%.
INFO recommender.agent: [fallback] FIX: injected diverse pick 'Lofi One' (lofi).

  1. Pop A (pop)      score=4.00
  2. Pop B (pop)      score=3.98
  3. Pop C (pop)      score=2.95
  4. Lofi One (lofi)  score=0.99   ← swapped in for diversity
```

**Graceful-degradation guardrail** — when the Claude LLM path is unavailable
(package missing, or no/invalid `ANTHROPIC_API_KEY`) the agent falls back to the
deterministic critic instead of crashing:

```
$ LOG_LEVEL=INFO python -m src.main
WARNING recommender.agent: anthropic package not installed; using fallback critic.
  Profile: High-Energy Pop
  Agent:   fallback mode, 1 iteration(s)
  1. Sunrise City  —  Neon Echo   Score: 3.92  ...
```

---

## Design Decisions & Trade-offs

- **Agentic workflow over RAG or fine-tuning.** The README already documented
  the scorer's exact weaknesses (filter bubble, cold-start). An agent that
  *checks its own work against those weaknesses* was the feature that most
  meaningfully changed system behavior — versus RAG (no external corpus exists
  to retrieve from) or fine-tuning (no training data, and hard to reproduce).

- **Keep the scorer; make it the agent's tool.** Rather than replacing the
  transparent rule-based logic with an opaque model, I kept it and let the agent
  *call* it. This mirrors real recommenders (a scoring stage + a re-ranking
  stage on top) and preserves the explainability that made the original project
  worthwhile.

- **Dual-mode design (LLM + deterministic fallback).** The biggest trade-off.
  A pure-LLM feature wouldn't run for a grader without an API key, failing the
  "reproducible" requirement. So the agent runs a real Claude tool-use loop when
  a key is present, and a deterministic critic that does the *same kind of work*
  otherwise. Cost: two code paths to maintain. Benefit: the project always runs,
  and the two paths share the same logging, guardrails, and output contract.

- **Graceful degradation everywhere.** Unknown/malformed tool inputs are ignored
  instead of raising, and any exception in the LLM path falls back to the
  deterministic critic. The trade-off is that a subtly wrong LLM response could
  be silently "rescued" rather than surfaced — acceptable for a demo, but I log
  it so it's visible.

- **Conservative diversification.** The critic only intervenes on a genuine
  filter bubble (≥80% one genre) *and* when a viable off-genre alternative
  exists. I'd rather under-diversify than shove an irrelevant song into a list
  that was already fine — which is why Example 1 correctly does nothing.

---

## Testing Summary

Reliability is **measured**, not assumed, through three layers:

1. **Unit tests** (`pytest`, [`tests/test_recommender.py`](tests/test_recommender.py)) —
   scoring/explanation logic, the agent's output contract, and filter-bubble
   mitigation.
2. **A reliability harness** ([`src/evaluate.py`](src/evaluate.py), run with
   `python -m src.main --report`) — runs the agent across all 7 profiles and
   asserts concrete invariants a trustworthy recommender must hold: exactly *k*
   songs, no duplicates, all songs in-catalog, every pick explained, all scores
   finite, the top pick has the highest score, a rationale is always produced —
   plus global checks for **determinism** and **bias mitigation**.
3. **Logging & error handling** — every tool call and critique is logged, and
   any LLM/network failure degrades gracefully to the deterministic critic
   instead of crashing.

**Results (latest run):**

```
5/5 pytest tests passed
51/51 reliability checks passed
```

**What worked:** Every profile — including the 4 adversarial ones (conflicting
signals, nonexistent genre/mood, energy-only, out-of-range energy) — returns a
well-formed 5-song slate and never crashes; unmatched preferences simply
contribute 0 points. Fallback mode is fully deterministic, and the bias-
mitigation check confirms the agent injects an off-genre pick when a slate is
genre-locked.

**What didn't / what I learned:**
- The 18-song catalog is genre-diverse enough that the *real* top-5 rarely
  triggers a filter bubble, so the diversification path mainly fires on skewed
  catalogs. I kept this **honest** — the agent reports "no lock-in" rather than
  manufacturing a fix — and built a dedicated test catalog to prove the
  mitigation works when it's actually needed.
- Adversarial testing surfaced a real latent bug in the original scorer: the
  energy term `1 − |diff|` isn't clamped, so an out-of-range target (e.g. 1.5)
  silently depresses every score and could invert the ranking. "It runs" is not
  "it's correct" — which is exactly why the harness checks *properties* of the
  output, not just that it produced one.

---

## Reflection

Building this taught me that the leap from a scoring function to an *agentic
system* isn't about a smarter algorithm — it's about giving the system a way to
**evaluate and act on the quality of its own output**. The hardest and most
interesting design problem wasn't the AI call; it was making the feature
*meaningfully change behavior* while staying reproducible and honest about when
it should do nothing at all.

> 📌 My full graded responsible-AI reflection — how I collaborated with AI, a
> helpful vs. a flawed AI suggestion, and the system's limitations and biases —
> is in **[model_card.md](model_card.md)**.

---

## Project Structure

```
├── data/songs.csv          # 18-song catalog
├── src/
│   ├── recommender.py      # rule-based scorer (the agent's tool)
│   ├── agent.py            # AI feature: agentic self-critique loop
│   ├── evaluate.py         # reliability harness (measures AI output)
│   └── main.py             # CLI runner + evaluation harness
├── tests/test_recommender.py
├── diagrams/
│   ├── architecture.mmd    # system diagram (Mermaid source)
│   └── architecture.md     # system diagram (rendered + legend)
├── logs/                   # captured execution evidence (.txt)
│   ├── run_main.txt        # full app run
│   ├── reliability_report.txt
│   ├── pytest.txt
│   └── guardrails.txt      # logging + graceful-fallback evidence
├── model_card.md           # responsible-AI reflection (graded)
├── ai_interactions.md      # AI collaboration log
└── requirements.txt
```
