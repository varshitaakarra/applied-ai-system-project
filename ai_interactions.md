# AI Interactions Log

> **Stretch features only.** Only fill in the sections that apply to stretch features you attempted. If you did not attempt a stretch feature, leave its section blank or delete it. This file is not required for the core project.

---

## Agentic Workflow (SF8)

> Document your experience using an AI agent (e.g., Cursor Agent, Claude, Copilot) to make multi-step changes autonomously.

**What task did you give the agent?**

Two things: (1) build an *agentic workflow* AI feature into the recommender —
an agent that plans, acts, checks its own work, and fixes it — and (2) produce
a Mermaid system-architecture diagram. The agentic feature had to be fully
integrated into the main app (change what gets recommended), include logging
and guardrails, and stay reproducible for a grader with no API key.

**Prompts used:**

- "What AI feature will be useful for this? Use the README to help decide."
- "Okay yes, use the agentic workflow. Also create a short Mermaid system
  diagram showing components, data flow (input → process → output), and where
  humans/testing check AI results."

**What did the agent generate or change?**

- `src/agent.py` — the agentic self-critique loop: a Claude tool-use loop
  (`get_candidate_slate` → `rerank` → `submit_final_slate`) that reviews the
  rule-based slate for genre lock-in / filter-bubble bias, plus a deterministic
  fallback critic for when no API key is set.
- `src/main.py` — now runs `agentic_recommend()` and prints the agent's slate
  and rationale instead of the raw scorer output.
- `src/recommender.py` — implemented the `Recommender.recommend` /
  `explain_recommendation` methods that were stubs.
- `tests/test_recommender.py` — added tests for the agent's output contract and
  for the filter-bubble mitigation.
- `diagrams/architecture.mmd` — the Mermaid architecture diagram.
- `requirements.txt` (+`anthropic`) and `README.md` (AI-feature docs + setup).

**What did you verify or fix manually?**

- Ran `pytest` (4 passing) and `python -m src.main` in fallback mode to confirm
  it works with no credentials.
- Confirmed the AI actually changes behavior: on a genre-lopsided catalog the
  critic injects an off-genre pick (covered by a test); on the real 18-song
  catalog the top-5 already spans multiple genres, so the agent correctly
  reports "no lock-in" — an honest, not forced, result.
- Chose graceful degradation (LLM errors fall back to the deterministic critic)
  so a bad network or API response never crashes the app.

---

## Design Pattern (SF10)

> Document how AI helped you choose or implement a design pattern.

**Which design pattern did you use?**

<!-- e.g., Strategy, Factory, Observer, etc. -->

**How did AI help you brainstorm or implement it?**

<!-- Describe the conversation or suggestions that led to your decision -->

**How does the pattern appear in your final code?**

<!-- Point to the relevant class or method -->
