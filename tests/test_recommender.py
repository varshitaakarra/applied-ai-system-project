from src.recommender import Song, UserProfile, Recommender
from src.agent import agentic_recommend, _fallback_agent

def make_small_recommender() -> Recommender:
    songs = [
        Song(
            id=1,
            title="Test Pop Track",
            artist="Test Artist",
            genre="pop",
            mood="happy",
            energy=0.8,
            tempo_bpm=120,
            valence=0.9,
            danceability=0.8,
            acousticness=0.2,
        ),
        Song(
            id=2,
            title="Chill Lofi Loop",
            artist="Test Artist",
            genre="lofi",
            mood="chill",
            energy=0.4,
            tempo_bpm=80,
            valence=0.6,
            danceability=0.5,
            acousticness=0.9,
        ),
    ]
    return Recommender(songs)


def test_recommend_returns_songs_sorted_by_score():
    user = UserProfile(
        favorite_genre="pop",
        favorite_mood="happy",
        target_energy=0.8,
        likes_acoustic=False,
    )
    rec = make_small_recommender()
    results = rec.recommend(user, k=2)

    assert len(results) == 2
    # Starter expectation: the pop, happy, high energy song should score higher
    assert results[0].genre == "pop"
    assert results[0].mood == "happy"


def test_explain_recommendation_returns_non_empty_string():
    user = UserProfile(
        favorite_genre="pop",
        favorite_mood="happy",
        target_energy=0.8,
        likes_acoustic=False,
    )
    rec = make_small_recommender()
    song = rec.songs[0]

    explanation = rec.explain_recommendation(user, song)
    assert isinstance(explanation, str)
    assert explanation.strip() != ""


# --- Agentic workflow tests -------------------------------------------------
# A small catalog that is deliberately genre-lopsided: 4 pop songs and 1 lofi.
# A pop-loving user gets an all-pop rule-based slate, which is exactly the
# "filter bubble" the agent is supposed to catch.
AGENT_CATALOG = [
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


def test_agentic_result_contract():
    """The agent always returns a well-formed, correctly sized slate."""
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8}
    result = agentic_recommend(prefs, AGENT_CATALOG, k=3)

    assert result.mode in ("llm", "fallback")
    assert len(result.slate) == 3
    assert isinstance(result.rationale, str) and result.rationale.strip() != ""
    # Every slate entry is a (song, score, explanation) triple.
    for song, score, explanation in result.slate:
        assert "title" in song
        assert isinstance(score, float)
        assert isinstance(explanation, str)


def test_fallback_critic_breaks_the_filter_bubble():
    """
    Given an all-pop rule-based slate, the deterministic critic should detect
    the genre lock-in and inject the off-genre (lofi) song — changing the
    output the user sees.
    """
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8}
    result = _fallback_agent(prefs, AGENT_CATALOG, k=4)

    genres = {song["genre"] for song, _, _ in result.slate}
    assert "lofi" in genres, "agent should diversify beyond the favorite genre"
    assert result.iterations == 2  # scored, then fixed


def test_reliability_report_all_checks_pass():
    """
    Run the full reliability harness (per-profile invariants, determinism, and
    bias mitigation) and fail if any check regresses.
    """
    from src.evaluate import run_reliability_report

    passed, total, results = run_reliability_report()
    failures = [c.name for c in results if not c.passed]
    assert passed == total, f"reliability regressed: {failures}"
