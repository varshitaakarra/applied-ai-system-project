from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

@dataclass
class Song:
    """
    Represents a song and its attributes.
    Required by tests/test_recommender.py
    """
    id: int
    title: str
    artist: str
    genre: str
    mood: str
    energy: float
    tempo_bpm: float
    valence: float
    danceability: float
    acousticness: float

@dataclass
class UserProfile:
    """
    Represents a user's taste preferences.
    Required by tests/test_recommender.py
    """
    favorite_genre: str
    favorite_mood: str
    target_energy: float
    likes_acoustic: bool

class Recommender:
    """
    OOP implementation of the recommendation logic.
    Required by tests/test_recommender.py
    """
    def __init__(self, songs: List[Song]):
        self.songs = songs

    @staticmethod
    def _prefs_from_profile(user: UserProfile) -> Dict:
        """Adapt a UserProfile dataclass to the dict score_song expects."""
        return {
            "genre": user.favorite_genre,
            "mood": user.favorite_mood,
            "energy": user.target_energy,
            "likes_acoustic": user.likes_acoustic,
        }

    def recommend(self, user: UserProfile, k: int = 5) -> List[Song]:
        """Return the top ``k`` songs ranked for the given user."""
        prefs = self._prefs_from_profile(user)
        scored = sorted(
            self.songs,
            key=lambda song: score_song(prefs, song.__dict__)[0],
            reverse=True,
        )
        return scored[:k]

    def explain_recommendation(self, user: UserProfile, song: Song) -> str:
        """Return a short human-readable reason why ``song`` was recommended."""
        prefs = self._prefs_from_profile(user)
        _, reasons = score_song(prefs, song.__dict__)
        return "; ".join(reasons) if reasons else "no strong matches"

def load_songs(csv_path: str) -> List[Dict]:
    """
    Loads songs from a CSV file into a list of dictionaries.

    Numeric columns are converted from strings to numbers so they can be
    used in math later: `id` and `tempo_bpm` become ints, and the 0-1 audio
    features become floats. Text columns are left as strings.
    Required by src/main.py
    """
    import csv

    int_fields = {"id", "tempo_bpm"}
    float_fields = {"energy", "valence", "danceability", "acousticness"}

    songs: List[Dict] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            song: Dict = {}
            for key, value in row.items():
                if key in int_fields:
                    song[key] = int(value)
                elif key in float_fields:
                    song[key] = float(value)
                else:
                    song[key] = value
            songs.append(song)

    print(f"Loaded {len(songs)} songs from {csv_path}")
    return songs

def score_song(user_prefs: Dict, song: Dict) -> Tuple[float, List[str]]:
    """
    Scores a single song against user preferences using the Algorithm Recipe.

    Point-additive scoring (see README "Algorithm Recipe"):
      - Genre match:  +2.0  (categorical, strongest taste signal)
      - Mood match:   +1.0  (categorical, forgiving)
      - Energy:       up to +1.0 based on closeness -> 1.0 * (1 - |diff|)
      - Acoustic:     +0.5  (optional; only if the user likes acoustic
                            and the song is acoustic-leaning, acousticness >= 0.6)

    Returns (score, reasons) where reasons is a list of human-readable strings
    like "genre match (+2.0)" so the recommendation can be explained.
    Required by recommend_songs() and src/main.py
    """
    score = 0.0
    reasons: List[str] = []

    # +2.0 for a genre match
    if user_prefs.get("genre") is not None and song.get("genre") == user_prefs.get("genre"):
        score += 2.0
        reasons.append(f"genre match ({song['genre']}) (+2.0)")

    # +1.0 for a mood match
    if user_prefs.get("mood") is not None and song.get("mood") == user_prefs.get("mood"):
        score += 1.0
        reasons.append(f"mood match ({song['mood']}) (+1.0)")

    # Energy similarity: closer to the target energy earns more points (0 -> +1.0)
    if user_prefs.get("energy") is not None and song.get("energy") is not None:
        energy_points = 1.0 * (1 - abs(song["energy"] - user_prefs["energy"]))
        score += energy_points
        reasons.append(f"energy close to target ({song['energy']:.2f}) (+{energy_points:.2f})")

    # +0.5 if the user likes acoustic songs and this song is acoustic-leaning
    if user_prefs.get("likes_acoustic") and song.get("acousticness", 0) >= 0.6:
        score += 0.5
        reasons.append(f"acoustic feel ({song['acousticness']:.2f}) (+0.5)")

    return score, reasons

def recommend_songs(user_prefs: Dict, songs: List[Dict], k: int = 5) -> List[Tuple[Dict, float, str]]:
    """
    Ranks the whole catalog for a user and returns the top ``k`` songs.

    Uses ``score_song`` as the "judge" for every song, then sorts the scored
    list from highest to lowest score and keeps the best ``k``.
    Returns a list of (song_dict, score, explanation) tuples, where
    ``explanation`` joins the per-song reasons into one readable string.
    Required by src/main.py
    """
    # Judge every song: build (song, score, explanation) for the whole catalog.
    scored = []
    for song in songs:
        score, reasons = score_song(user_prefs, song)
        explanation = "; ".join(reasons) if reasons else "no strong matches"
        scored.append((song, score, explanation))

    # Rank: sort a NEW list by score, highest first, and keep the top k.
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]
