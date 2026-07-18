# 🎵 Music Recommender Simulation

## Project Summary

In this project you will build and explain a small music recommender system.

Your goal is to:

- Represent songs and a user "taste profile" as data
- Design a scoring rule that turns that data into recommendations
- Evaluate what your system gets right and wrong
- Reflect on how this mirrors real world AI recommenders

Replace this paragraph with your own summary of what your version does.

---

## How The System Works

Real-world recommenders on platforms like Spotify and YouTube are **hybrid systems** that blend two main strategies. **Collaborative filtering** predicts what you'll like from other users' behavior ("people who listened to what you listen to also enjoyed X"), while **content-based filtering** recommends songs whose own attributes — genre, mood, tempo, audio features — resemble what you already like. Production systems combine both and layer deep-learning rankers and context (time of day, device, listening session) on top, then split the work into two stages: *scoring* how relevant each item is, and *ranking* the full set to decide the final slate to show. My version deliberately focuses on the **content-based** half of this picture, because my dataset ([`data/songs.csv`](data/songs.csv)) describes song attributes but contains no user-interaction history (no plays, likes, or skips) — so collaborative filtering isn't possible from this data alone. The system prioritizes **proximity-based scoring**: rather than rewarding songs for having "high" values, it rewards songs whose features are *closest* to the user's stated preferences, and it keeps scoring (judging one song) cleanly separate from ranking (ordering and trimming the whole list) — mirroring the two-stage design of real systems.

### Features used

**`Song`** — the item's content attributes:

- `genre` (categorical) — e.g. pop, lofi, rock
- `mood` (categorical) — e.g. happy, chill, intense
- `energy` (numeric, 0–1)
- `tempo_bpm` (numeric, ~60–152 — min-max normalized to 0–1 before scoring so it doesn't dominate)
- `valence` (numeric, 0–1 — musical positivity/mood)
- `danceability` (numeric, 0–1)
- `acousticness` (numeric, 0–1)

*(Non-features: `id` is just a key, and `title`/`artist` are excluded from the content similarity — `title` is unique per song and `artist` is really a collaborative-style signal.)*

**`UserProfile`** — the user's taste, expressed on the same axes as the songs so they can be compared directly:

- `favorite_genre` (categorical target) — the genre the user most wants to hear
- `favorite_mood` (categorical target) — the mood the user is in
- `target_energy` (numeric, 0–1) — the energy level the user is aiming for
- `likes_acoustic` (boolean) — whether the user prefers acoustic-leaning songs

*(This version scores four signals — genre, mood, energy, and acousticness. The remaining numeric attributes — `tempo_bpm`, `valence`, `danceability` — are present in the data and available for future experiments, but are **not** part of the current scoring rule.)*

### Algorithm Recipe (finalized)

The scorer is **point-additive**: each song starts at `0` and earns points for each way it matches the user. The design principle is that **categorical taste matches should outweigh any single continuous tie-breaker** — so a genre match (the strongest, all-or-nothing taste signal) is worth more than a perfect energy match. This keeps a well-matched song in the right genre from being beaten by a wrong-genre song that merely has ideal energy.

| Signal | Rule | Points | Rationale |
|---|---|---|---|
| **Genre** | `song.genre == user.favorite_genre` | **+2.0** | Categorical, all-or-nothing — the strongest taste anchor |
| **Mood** | `song.mood == user.favorite_mood` | **+1.0** | Real but forgiving; adjacent moods still please |
| **Energy** | `1.0 × (1 − \|song.energy − user.target_energy\|)` | **0 → +1.0** | Continuous fit; refines ranking without dominating |
| **Acoustic** | `user.likes_acoustic and song.acousticness ≥ 0.6` | **+0.5** | Optional preference — only rewards, never punishes |

**Scoring rule (one song):**

```
score = 0
if song.genre == user.favorite_genre:      score += 2.0
if song.mood  == user.favorite_mood:        score += 1.0
score += 1.0 * (1 - abs(song.energy - user.target_energy))   # energy similarity, 0–1
if user.likes_acoustic and song.acousticness >= 0.6:  score += 0.5
```

Score range is **0.0 to ~4.5**: a genre + mood + perfect-energy + acoustic song tops out near 4.5, while a total mismatch floors near 0. Each point awarded also appends a human-readable reason (e.g. *"matches your favorite genre (pop)"*) that feeds `explain_recommendation`.

**Ranking rule (the list):** score every song, **sort by score descending**, break ties, and return the **top N** as the final recommendations — keeping scoring (judging one song) cleanly separate from ranking (ordering the whole list).

### Potential biases

Because the recipe is content-based and genre-weighted, a few biases are expected:

- **Genre lock-in / filter bubble.** Genre is worth the most points, so results skew heavily toward the user's stated favorite. The user rarely gets exposed to adjacent or new genres, reinforcing what they already like — the same "filter bubble" effect real recommenders are criticized for.
- **Popularity of common attributes.** Songs whose genre/mood values appear most often in the catalog have more chances to match, so an over-represented genre in [`data/songs.csv`](data/songs.csv) will surface disproportionately regardless of quality.
- **Cold-start rigidity.** With no interaction history, the system can't learn or adapt — it only reflects the user's *stated* profile, which may not match their actual behavior.
- **Acoustic threshold cliff.** The acoustic bonus uses a hard cutoff (`≥ 0.6`), so a song at 0.59 gets nothing while 0.60 gets the full +0.5 — an arbitrary boundary that can feel unfair between near-identical songs.
- **Tie-break arbitrariness.** Songs with equal scores are ordered by whatever tie-break rule is applied (e.g. original CSV order), which can quietly favor songs listed earlier.

---

## Getting Started

### Setup

1. Create a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac or Linux
   .venv\Scripts\activate         # Windows

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
python -m src.main
```

### Running Tests

Run the starter tests with:

```bash
pytest
```

You can add more tests in `tests/test_recommender.py`.

---

## Sample Recommendation Output

Running `python -m src.main` with the default profile (`genre=pop, mood=happy, energy=0.8`) produces:

```
Loaded 18 songs from data/songs.csv

============================================================
  Top recommendations
  Profile: genre=pop, mood=happy, energy=0.8
============================================================

  1. Sunrise City  —  Neon Echo
     Score: 3.98
     Why:   genre match (pop) (+2.0); mood match (happy) (+1.0); energy close to target (0.82) (+0.98)

  2. Gym Hero  —  Max Pulse
     Score: 2.87
     Why:   genre match (pop) (+2.0); energy close to target (0.93) (+0.87)

  3. Rooftop Lights  —  Indigo Parade
     Score: 1.96
     Why:   mood match (happy) (+1.0); energy close to target (0.76) (+0.96)

  4. Concrete Rhymes  —  Blocktape
     Score: 0.98
     Why:   energy close to target (0.78) (+0.98)

  5. Night Drive Loop  —  Neon Echo
     Score: 0.95
     Why:   energy close to target (0.75) (+0.95)
```

The ranking reflects the Algorithm Recipe: the only song matching genre **and** mood **and** energy tops the list, followed by a genre-only match, a mood-only match, then songs that only match on energy.

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or demo video link here -->

---

## Experiments You Tried

Use this section to document the experiments you ran. For example:

- What happened when you changed the weight on genre from 2.0 to 0.5
- What happened when you added tempo or valence to the score
- How did your system behave for different types of users

---

## Limitations and Risks

Summarize some limitations of your recommender.

Examples:

- It only works on a tiny catalog
- It does not understand lyrics or language
- It might over favor one genre or mood

You will go deeper on this in your model card.

---

## Reflection

Read and complete `model_card.md`:

[**Model Card**](model_card.md)

Write 1 to 2 paragraphs here about what you learned:

- about how recommenders turn data into predictions
- about where bias or unfairness could show up in systems like this



