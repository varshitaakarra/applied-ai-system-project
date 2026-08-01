"""
Reliability harness for the agentic recommender.

This is the project's *measured* proof that the AI works, not just that it
looks like it does. It runs the agent across every evaluation profile and
checks concrete invariants a trustworthy recommender must satisfy, then prints
a pass/fail summary (e.g. "23/24 reliability checks passed").

Run it directly:

    python -m src.evaluate

The same checks are asserted in tests/test_recommender.py so `pytest` fails if
reliability regresses.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

from src.recommender import load_songs
from src.agent import agentic_recommend, _fallback_agent, AgentResult

# The same profiles main.py evaluates: 3 well-formed + 4 adversarial.
PROFILES: Dict[str, Dict] = {
    "High-Energy Pop": {"genre": "pop", "mood": "happy", "energy": 0.9},
    "Chill Lofi": {"genre": "lofi", "mood": "chill", "energy": 0.35, "likes_acoustic": True},
    "Deep Intense Rock": {"genre": "rock", "mood": "intense", "energy": 0.9},
    "Conflicting (loud + sad)": {"genre": "pop", "mood": "sad", "energy": 0.9},
    "Nonexistent taste": {"genre": "polka", "mood": "ecstatic", "energy": 0.5},
    "Minimal (energy only)": {"energy": 0.4},
    "Out-of-range energy": {"genre": "edm", "mood": "euphoric", "energy": 1.5},
}

# A deliberately genre-lopsided catalog used to prove the diversity fix fires.
BUBBLE_CATALOG = [
    {"id": 1, "title": "Pop A", "artist": "X", "genre": "pop", "mood": "happy",
     "energy": 0.80, "tempo_bpm": 120, "valence": 0.8, "danceability": 0.8, "acousticness": 0.1},
    {"id": 2, "title": "Pop B", "artist": "X", "genre": "pop", "mood": "happy",
     "energy": 0.78, "tempo_bpm": 118, "valence": 0.8, "danceability": 0.8, "acousticness": 0.1},
    {"id": 3, "title": "Pop C", "artist": "X", "genre": "pop", "mood": "chill",
     "energy": 0.75, "tempo_bpm": 115, "valence": 0.7, "danceability": 0.7, "acousticness": 0.1},
    {"id": 4, "title": "Pop D", "artist": "X", "genre": "pop", "mood": "chill",
     "energy": 0.72, "tempo_bpm": 112, "valence": 0.7, "danceability": 0.7, "acousticness": 0.1},
    {"id": 5, "title": "Lofi One", "artist": "Y", "genre": "lofi", "mood": "chill",
     "energy": 0.79, "tempo_bpm": 80, "valence": 0.5, "danceability": 0.5, "acousticness": 0.8},
]


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


def _slate_invariants(
    label: str, result: AgentResult, catalog: List[Dict], k: int
) -> List[CheckResult]:
    """Invariants every agent slate must satisfy, for one profile."""
    catalog_ids = {s["id"] for s in catalog}
    songs = [s for s, _, _ in result.slate]
    scores = [sc for _, sc, _ in result.slate]

    checks = [
        CheckResult(
            f"[{label}] returns exactly {k} songs",
            len(result.slate) == k,
            f"got {len(result.slate)}",
        ),
        CheckResult(
            f"[{label}] no duplicate songs",
            len({s["id"] for s in songs}) == len(songs),
        ),
        CheckResult(
            f"[{label}] all songs are from the catalog",
            all(s["id"] in catalog_ids for s in songs),
        ),
        CheckResult(
            f"[{label}] every pick has a non-empty explanation",
            all(isinstance(e, str) and e.strip() for _, _, e in result.slate),
        ),
        CheckResult(
            f"[{label}] all scores are finite numbers",
            all(isinstance(sc, float) and math.isfinite(sc) for sc in scores),
        ),
        CheckResult(
            f"[{label}] top pick has the highest score in the slate",
            (not scores) or scores[0] == max(scores),
        ),
        CheckResult(
            f"[{label}] agent produced a non-empty rationale",
            isinstance(result.rationale, str) and bool(result.rationale.strip()),
        ),
    ]
    return checks


def run_reliability_report(k: int = 5) -> Tuple[int, int, List[CheckResult]]:
    """Run all reliability checks and return (passed, total, results)."""
    songs = load_songs("data/songs.csv")
    results: List[CheckResult] = []

    # 1) Per-profile invariants — no crashes, well-formed output every time.
    for label, prefs in PROFILES.items():
        try:
            res = agentic_recommend(prefs, songs, k=k)
            results.extend(_slate_invariants(label, res, songs, k))
        except Exception as exc:  # a crash is itself a failed check
            results.append(CheckResult(f"[{label}] runs without crashing", False, str(exc)))

    # 2) Determinism — fallback mode must be reproducible run-to-run.
    a = _fallback_agent(PROFILES["High-Energy Pop"], songs, k)
    b = _fallback_agent(PROFILES["High-Energy Pop"], songs, k)
    same = [s["id"] for s, _, _ in a.slate] == [s["id"] for s, _, _ in b.slate]
    results.append(CheckResult("[global] fallback output is deterministic", same))

    # 3) Bias mitigation — on a genre-locked slate the agent must diversify.
    bubble = _fallback_agent({"genre": "pop", "mood": "happy", "energy": 0.8}, BUBBLE_CATALOG, 4)
    genres = {s["genre"] for s, _, _ in bubble.slate}
    results.append(
        CheckResult(
            "[global] breaks a filter bubble (adds an off-genre pick)",
            "lofi" in genres,
            f"slate genres={genres}",
        )
    )

    passed = sum(1 for c in results if c.passed)
    return passed, len(results), results


def main() -> None:
    passed, total, results = run_reliability_report()
    print("=" * 60)
    print("  RELIABILITY REPORT")
    print("=" * 60)
    for c in results:
        mark = "PASS" if c.passed else "FAIL"
        line = f"  [{mark}] {c.name}"
        if not c.passed and c.detail:
            line += f"  ({c.detail})"
        print(line)
    print("-" * 60)
    print(f"  {passed}/{total} reliability checks passed")
    print("=" * 60)


if __name__ == "__main__":
    main()
