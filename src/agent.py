"""
Agentic self-critique layer for the music recommender.

This is the project's AI feature: an **agentic workflow** that wraps the
deterministic rule-based scorer (``recommend_songs``) in a plan -> act ->
check -> fix loop.

    PLAN   the agent is given the user profile and the goal
    ACT    it calls the scoring tool to get a candidate slate
    CHECK  it critiques the slate for the biases the README documents
           (genre lock-in / filter bubble, a wrong-genre song riding on
           energy alone)
    FIX    if needed, it re-ranks or injects a diverse pick, then re-checks
    FINAL  it submits an ordered slate plus a human-readable rationale

Two execution modes, so the app is reproducible for anyone who runs it:

* ``llm``      - a real agentic loop driven by Claude via tool use. Active
                 when the ``anthropic`` package is installed and an API key is
                 available.
* ``fallback`` - a deterministic critic that performs the same *kind* of
                 work (detect a filter bubble, then diversify). Runs when no
                 API key is present, so ``python -m src.main`` always works.

Guardrails: every tool call, critique, and revision is logged; the loop is
capped at ``AGENT_MAX_ITERATIONS``; malformed tool inputs are handled instead
of crashing; and any API error degrades gracefully to the fallback critic.
"""

from __future__ import annotations

import json
import logging
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.recommender import recommend_songs, score_song

logger = logging.getLogger("recommender.agent")

# --- Configuration (override via environment variables) --------------------
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5")
MAX_ITERATIONS = int(os.environ.get("AGENT_MAX_ITERATIONS", "4"))

# A slate is treated as a "filter bubble" when this fraction (or more) of it
# is a single genre while the catalog offers other genres.
BUBBLE_THRESHOLD = 0.8

Scored = Tuple[Dict, float, str]  # (song, score, explanation)


@dataclass
class AgentResult:
    """The agent's final, verified recommendation slate."""

    slate: List[Scored]
    rationale: str
    mode: str  # "llm" or "fallback"
    iterations: int = 1
    log: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Shared helpers (used by both the LLM loop and the fallback critic)
# ---------------------------------------------------------------------------
def _score_all(user_prefs: Dict, songs: List[Dict]) -> List[Scored]:
    """Score every song and return them sorted best-first."""
    scored = []
    for song in songs:
        score, reasons = score_song(user_prefs, song)
        explanation = "; ".join(reasons) if reasons else "no strong matches"
        scored.append((song, score, explanation))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored


def _slate_from_ids(
    ids: List[int], user_prefs: Dict, songs: List[Dict]
) -> List[Scored]:
    """Build a scored slate from an explicit, ordered list of song ids."""
    by_id = {song["id"]: song for song in songs}
    slate: List[Scored] = []
    for sid in ids:
        song = by_id.get(sid)
        if song is None:
            continue  # ignore unknown ids rather than crash
        score, reasons = score_song(user_prefs, song)
        explanation = "; ".join(reasons) if reasons else "no strong matches"
        slate.append((song, score, explanation))
    return slate


def _genre_counts(slate: List[Scored]) -> Dict[str, int]:
    return dict(Counter(song["genre"] for song, _, _ in slate))


def _dominant_genre(slate: List[Scored]) -> Tuple[Optional[str], float]:
    """Return the most common genre in the slate and its share (0-1)."""
    if not slate:
        return None, 0.0
    counts = Counter(song["genre"] for song, _, _ in slate)
    genre, count = counts.most_common(1)[0]
    return genre, count / len(slate)


# ---------------------------------------------------------------------------
# Deterministic fallback critic (no API key required)
# ---------------------------------------------------------------------------
def _fallback_agent(
    user_prefs: Dict, songs: List[Dict], k: int
) -> AgentResult:
    """
    Mirror the agentic loop deterministically: score, critique for a filter
    bubble, and diversify if one is found.
    """
    run_log: List[str] = []

    def note(msg: str) -> None:
        run_log.append(msg)
        logger.info("[fallback] %s", msg)

    ranked = _score_all(user_prefs, songs)
    base = ranked[:k]
    note(f"ACT: scored {len(songs)} songs, took top {k}.")

    genre, share = _dominant_genre(base)
    catalog_genres = {song["genre"] for song in songs}
    note(
        f"CHECK: slate genres={_genre_counts(base)}; "
        f"dominant '{genre}' at {share:.0%}."
    )

    # No bubble to fix, or the catalog has nothing else to offer.
    if share < BUBBLE_THRESHOLD or len(catalog_genres) <= 1:
        rationale = (
            f"Kept the rule-based ranking: the top {k} span "
            f"{len(set(g for g in _genre_counts(base)))} genre(s) and show no "
            "genre lock-in, so no diversity nudge was needed."
        )
        note("FIX: none needed.")
        return AgentResult(base, rationale, "fallback", 1, run_log)

    # Filter bubble detected: find the best-scoring off-genre song not already
    # in the slate and swap it into the last slot.
    base_ids = {song["id"] for song, _, _ in base}
    diverse: Optional[Scored] = None
    for song, score, expl in ranked:
        if song["id"] not in base_ids and song["genre"] != genre and score > 0:
            diverse = (song, score, expl)
            break

    if diverse is None:
        rationale = (
            f"Detected a '{genre}' filter bubble ({share:.0%} of the slate) "
            "but found no scoring off-genre alternative, so the ranking was "
            "left unchanged."
        )
        note("FIX: bubble detected but no viable diverse pick.")
        return AgentResult(base, rationale, "fallback", 1, run_log)

    diversified = base[:-1] + [diverse]
    dsong = diverse[0]
    rationale = (
        f"Detected a '{genre}' filter bubble ({share:.0%} of the top {k}). "
        f"Replaced the weakest '{genre}' pick with '{dsong['title']}' "
        f"({dsong['genre']}) to broaden exposure beyond the stated favorite "
        "genre — the same 'genre lock-in' risk noted in the README."
    )
    note(f"FIX: injected diverse pick '{dsong['title']}' ({dsong['genre']}).")
    return AgentResult(diversified, rationale, "fallback", 2, run_log)


# ---------------------------------------------------------------------------
# LLM-driven agentic loop (Claude + tool use)
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT = """\
You are the re-ranking stage of a music recommender. A deterministic scorer \
has already judged each song against the user's taste profile; your job is to \
review its candidate slate and decide the final ordering the user sees.

Work in a loop: call get_candidate_slate to see the scored candidates and the \
genre distribution, critique the slate for bias, optionally call rerank to \
adjust it, then call submit_final_slate exactly once.

Watch specifically for the failure modes this system is prone to:
- Genre lock-in / filter bubble: the whole slate is the user's favorite genre \
and never exposes them to anything adjacent.
- A wrong-genre song ranking highly on energy similarity alone.

Prefer the scorer's ordering when it is already reasonable. Only diversify \
when there is a genuine filter bubble AND a viable off-genre alternative \
exists. Keep the slate the same size. Always finish by calling \
submit_final_slate with the ordered song ids and a one-paragraph rationale \
explaining what you kept or changed and why."""


def _tool_defs() -> List[Dict]:
    return [
        {
            "name": "get_candidate_slate",
            "description": (
                "Return the rule-based top-k candidate songs with scores and "
                "reasons, plus the genre distribution of the slate and of the "
                "full catalog."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "k": {
                        "type": "integer",
                        "description": "How many candidates to return.",
                    }
                },
                "required": ["k"],
            },
        },
        {
            "name": "rerank",
            "description": (
                "Preview an alternative slate built from an explicit, ordered "
                "list of song ids. Returns each song with its score."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "song_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Ordered song ids for the new slate.",
                    }
                },
                "required": ["song_ids"],
            },
        },
        {
            "name": "submit_final_slate",
            "description": (
                "Submit the final ordered slate. Call this exactly once when "
                "you are done reviewing."
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "song_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Final ordered song ids.",
                    },
                    "rationale": {
                        "type": "string",
                        "description": "One paragraph: what you kept/changed and why.",
                    },
                },
                "required": ["song_ids", "rationale"],
            },
        },
    ]


def _slate_payload(slate: List[Scored], songs: List[Dict]) -> str:
    """Serialize a slate (plus context) as JSON for a tool result."""
    return json.dumps(
        {
            "slate": [
                {
                    "id": song["id"],
                    "title": song["title"],
                    "artist": song["artist"],
                    "genre": song["genre"],
                    "score": round(score, 2),
                    "why": expl,
                }
                for song, score, expl in slate
            ],
            "slate_genre_distribution": _genre_counts(slate),
            "catalog_genre_distribution": dict(
                Counter(s["genre"] for s in songs)
            ),
        }
    )


def _llm_agent(
    user_prefs: Dict, songs: List[Dict], k: int, client
) -> AgentResult:
    """Drive Claude through a manual tool-use loop."""
    run_log: List[str] = []

    def note(msg: str) -> None:
        run_log.append(msg)
        logger.info("[llm] %s", msg)

    tools = _tool_defs()
    messages = [
        {
            "role": "user",
            "content": (
                f"User taste profile: {json.dumps(user_prefs)}\n"
                f"Produce the final top-{k} slate. Start by calling "
                "get_candidate_slate."
            ),
        }
    ]

    final: Optional[AgentResult] = None
    for iteration in range(1, MAX_ITERATIONS + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=_SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        tool_uses = [b for b in response.content if b.type == "tool_use"]
        if not tool_uses:
            note(f"iteration {iteration}: model stopped without a tool call.")
            break

        results = []
        for tu in tool_uses:
            name, args = tu.name, tu.input or {}
            note(f"iteration {iteration}: tool '{name}' args={args}")

            if name == "get_candidate_slate":
                kk = int(args.get("k", k))
                slate = _score_all(user_prefs, songs)[:kk]
                content = _slate_payload(slate, songs)
            elif name == "rerank":
                slate = _slate_from_ids(
                    args.get("song_ids", []), user_prefs, songs
                )
                content = _slate_payload(slate, songs)
            elif name == "submit_final_slate":
                slate = _slate_from_ids(
                    args.get("song_ids", []), user_prefs, songs
                )
                if not slate:  # model submitted nothing usable
                    slate = _score_all(user_prefs, songs)[:k]
                rationale = args.get("rationale", "").strip() or (
                    "Final slate submitted by the agent."
                )
                final = AgentResult(slate, rationale, "llm", iteration, run_log)
                content = json.dumps({"status": "accepted"})
            else:
                content = json.dumps({"error": f"unknown tool {name}"})

            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tu.id,
                    "content": content,
                }
            )

        messages.append({"role": "user", "content": results})
        if final is not None:
            return final

    # Loop budget exhausted without a final submission — guardrail fallback.
    note("Loop ended without submit_final_slate; using rule-based top-k.")
    base = _score_all(user_prefs, songs)[:k]
    return AgentResult(
        base,
        "Agent did not converge within the iteration budget; fell back to the "
        "rule-based ranking.",
        "llm",
        MAX_ITERATIONS,
        run_log,
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def _make_client():
    """Return an Anthropic client, or None if unavailable."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        logger.warning("anthropic package not installed; using fallback critic.")
        return None
    try:
        return anthropic.Anthropic()
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Could not init Anthropic client (%s); using fallback.", exc)
        return None


def agentic_recommend(
    user_prefs: Dict, songs: List[Dict], k: int = 5
) -> AgentResult:
    """
    Produce a verified top-``k`` slate using the agentic self-critique loop.

    Uses the Claude-driven loop when an API key is configured; otherwise runs
    the deterministic fallback critic. Any runtime error in the LLM path
    degrades gracefully to the fallback so the app never crashes on a bad
    network or API response.
    """
    client = _make_client()
    if client is None:
        return _fallback_agent(user_prefs, songs, k)
    try:
        return _llm_agent(user_prefs, songs, k, client)
    except Exception as exc:
        logger.warning("LLM agent failed (%s); using fallback critic.", exc)
        result = _fallback_agent(user_prefs, songs, k)
        result.log.insert(0, f"LLM path failed: {exc}")
        return result
