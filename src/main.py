"""
Command line runner for the Music Recommender Simulation.

This file helps you quickly run and test your recommender.

You will implement the functions in recommender.py:
- load_songs
- score_song
- recommend_songs
"""

from src.recommender import load_songs, recommend_songs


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


def print_recommendations(name: str, user_prefs: dict, recommendations: list) -> None:
    """Print a formatted block of recommendations for one named profile."""
    print()
    print("=" * 64)
    print(f"  Profile: {name}")
    print(f"  Prefs:   {user_prefs}")
    print("=" * 64)

    for rank, (song, score, explanation) in enumerate(recommendations, start=1):
        print()
        print(f"  {rank}. {song['title']}  —  {song['artist']}")
        print(f"     Score: {score:.2f}")
        print(f"     Why:   {explanation}")

    print()


def main() -> None:
    songs = load_songs("data/songs.csv")

    for name, user_prefs in PROFILES.items():
        recommendations = recommend_songs(user_prefs, songs, k=5)
        print_recommendations(name, user_prefs, recommendations)


if __name__ == "__main__":
    main()
