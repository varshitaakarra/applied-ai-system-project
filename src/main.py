"""
Command line runner for the Music Recommender Simulation.

Pipeline:  load_songs -> agentic_recommend -> print

The recommender's AI feature is an **agentic self-critique loop** (see
``src/agent.py``): the deterministic rule-based scorer proposes a slate, then
an agent reviews it for genre lock-in / filter-bubble bias and re-ranks if
needed. The loop is Claude-driven when an API key is set, and falls back to a
deterministic critic otherwise, so this file runs the same way for everyone.
"""

import logging
import os
import sys

from src.recommender import load_songs
from src.agent import agentic_recommend


# Named user preference profiles to evaluate the recommender against.
# The first three are "normal" tastes; the rest are adversarial / edge
# cases used to probe whether the scoring logic can be tricked.
PROFILES = {
    # --- Distinct, well-formed profiles ---
    "High-Energy Pop": {"genre": "pop", "mood": "happy", "energy": 0.9},
    "Chill Lofi": {"genre": "lofi", "mood": "chill", "energy": 0.35, "likes_acoustic": True},
    "Deep Intense Rock": {"genre": "rock", "mood": "intense", "energy": 0.9},

    # --- Adversarial / edge-case profiles ---
    # Conflicting signals: wants high energy but a sad mood (and "sad"
    # is not even a mood in the catalog, so mood can never match).
    "Conflicting (loud + sad)": {"genre": "pop", "mood": "sad", "energy": 0.9},
    # Nonexistent genre and mood: nothing can match categorically, so
    # only energy similarity should drive the ranking.
    "Nonexistent taste": {"genre": "polka", "mood": "ecstatic", "energy": 0.5},
    # Minimal profile: only energy is provided (no genre/mood keys),
    # exercising the .get() guards in score_song.
    "Minimal (energy only)": {"energy": 0.4},
    # Out-of-range input: energy above the valid 0-1 range. The
    # 1 - |diff| formula can go negative, which may invert the ranking.
    "Out-of-range energy": {"genre": "edm", "mood": "euphoric", "energy": 1.5},
}


def print_recommendations(name: str, user_prefs: dict, result) -> None:
    """Print a formatted block of recommendations for one named profile."""
    print()
    print("=" * 64)
    print(f"  Profile: {name}")
    print(f"  Prefs:   {user_prefs}")
    print(f"  Agent:   {result.mode} mode, {result.iterations} iteration(s)")
    print("=" * 64)

    for rank, (song, score, explanation) in enumerate(result.slate, start=1):
        print()
        print(f"  {rank}. {song['title']}  —  {song['artist']}")
        print(f"     Score: {score:.2f}")
        print(f"     Why:   {explanation}")

    print()
    print(f"  Agent rationale: {result.rationale}")
    print()


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # `python -m src.main --report` runs the reliability harness instead.
    if "--report" in sys.argv:
        from src.evaluate import main as report_main

        report_main()
        return

    songs = load_songs("data/songs.csv")

    for name, user_prefs in PROFILES.items():
        result = agentic_recommend(user_prefs, songs, k=5)
        print_recommendations(name, user_prefs, result)


if __name__ == "__main__":
    main()
