# System Architecture — Music Recommender Simulation

This diagram shows the main components, how data flows (input → process →
output), and where **humans and tests check the AI's results**. The AI feature
is the **agentic workflow** (LLM self-critique + re-rank loop) in
[`../src/agent.py`](../src/agent.py).

> The same diagram is available as raw Mermaid source in
> [`architecture.mmd`](architecture.mmd). GitHub renders the `mermaid` block
> below automatically.

```mermaid
flowchart TB
    subgraph INPUT["1 - INPUT"]
        CSV[("data/songs.csv<br/>song catalog")]
        PROFILE["UserProfile<br/>genre / mood / energy / likes_acoustic"]
    end

    subgraph CORE["2 - SCORING ENGINE (deterministic, rule-based)"]
        LOAD["load_songs()<br/>parse + type-cast CSV"]
        SCORE["score_song()<br/>point-additive rule:<br/>genre +2, mood +1, energy, acoustic +0.5"]
        RANK["recommend_songs()<br/>sort by score, take top-N"]
    end

    subgraph AGENT["3 - AGENTIC WORKFLOW (AI feature)"]
        PLAN["PLAN<br/>agent receives profile + goal"]
        ACT["ACT<br/>tool call: score_candidates()"]
        CHECK{"CHECK (LLM critic)<br/>filter bubble? genre lock-in?<br/>wrong-genre song on energy alone?"}
        FIX["FIX<br/>re-rank / inject diverse pick<br/>via tools, then re-check"]
        FINAL["submit_final_slate()<br/>final list + rationale"]
    end

    subgraph GUARD["GUARDRAILS & LOGGING"]
        LOG["run log:<br/>each tool call, critique, revision"]
        LIMIT["max-iterations cap<br/>+ graceful fallback critic<br/>(runs when no API key)"]
    end

    subgraph OUTPUT["4 - OUTPUT"]
        RECS["Ranked recommendations<br/>+ per-song 'Why' + agent rationale"]
    end

    subgraph VERIFY["5 - HUMAN & TESTING CHECKS ON AI RESULTS"]
        PYTEST["pytest<br/>tests/test_recommender.py<br/>scoring + agent-output contract"]
        EVAL["7-profile evaluation<br/>3 normal + 4 adversarial<br/>(stress-test the AI)"]
        HUMAN["Human review<br/>README findings + model_card.md<br/>bias / fairness reflection"]
    end

    CSV --> LOAD
    PROFILE --> PLAN
    LOAD --> SCORE
    SCORE --> RANK

    PLAN --> ACT
    ACT -->|calls| RANK
    RANK -->|candidate slate| CHECK
    CHECK -->|"needs revision"| FIX
    FIX --> ACT
    CHECK -->|"looks good"| FINAL
    FINAL --> RECS

    ACT -.-> LOG
    CHECK -.-> LOG
    FIX -.-> LOG
    CHECK -.-> LIMIT
    LIMIT -.->|"loop budget hit"| FINAL

    RECS --> PYTEST
    RECS --> EVAL
    RECS --> HUMAN
    EVAL -.->|"findings feed prompt/weight tuning"| AGENT
    HUMAN -.->|"documents limits & risks"| AGENT

    classDef ai fill:#e8d5ff,stroke:#7b2fbe,color:#1a1a1a;
    classDef check fill:#fff3cd,stroke:#c79100,color:#1a1a1a;
    classDef verify fill:#d4f4dd,stroke:#1a8f43,color:#1a1a1a;
    class PLAN,ACT,FIX,FINAL ai;
    class CHECK check;
    class PYTEST,EVAL,HUMAN verify;
```

## Legend

| Stage | Role |
|---|---|
| **1 · Input** | Song catalog (`songs.csv`) + a user taste profile. |
| **2 · Scoring engine** | Deterministic rule-based scorer. Becomes the agent's *tool*. |
| **3 · Agentic workflow** | The AI feature — plan → act → **check** → fix → finalize. Purple = agent actions, yellow = the self-critique decision. |
| **4 · Output** | The final ranked slate the user sees, plus the agent's rationale. |
| **5 · Human & testing checks** (green) | `pytest` verifies the AI's output contract; the 7-profile evaluation stress-tests it; humans document bias/fairness in the README and `model_card.md`. Findings feed back into prompt/weight tuning. |
