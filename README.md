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

## System Evaluation Across User Profiles

To stress-test the scoring logic, `python -m src.main` runs the recommender against seven profiles: three well-formed tastes, then four **adversarial / edge-case** profiles designed to see whether the scoring can be tricked or produce unexpected results.

### Well-formed profiles

**High-Energy Pop** — `{'genre': 'pop', 'mood': 'happy', 'energy': 0.9}`

```
  1. Sunrise City  —  Neon Echo
     Score: 3.92
     Why:   genre match (pop) (+2.0); mood match (happy) (+1.0); energy close to target (0.82) (+0.92)

  2. Gym Hero  —  Max Pulse
     Score: 2.97
     Why:   genre match (pop) (+2.0); energy close to target (0.93) (+0.97)

  3. Rooftop Lights  —  Indigo Parade
     Score: 1.86
     Why:   mood match (happy) (+1.0); energy close to target (0.76) (+0.86)

  4. Storm Runner  —  Voltline
     Score: 0.99
     Why:   energy close to target (0.91) (+0.99)

  5. Neon Overdrive  —  Pulsewave
     Score: 0.95
     Why:   energy close to target (0.95) (+0.95)
```

**Chill Lofi** — `{'genre': 'lofi', 'mood': 'chill', 'energy': 0.35, 'likes_acoustic': True}`

```
  1. Library Rain  —  Paper Lanterns
     Score: 4.50
     Why:   genre match (lofi) (+2.0); mood match (chill) (+1.0); energy close to target (0.35) (+1.00); acoustic feel (0.86) (+0.5)

  2. Midnight Coding  —  LoRoom
     Score: 4.43
     Why:   genre match (lofi) (+2.0); mood match (chill) (+1.0); energy close to target (0.42) (+0.93); acoustic feel (0.71) (+0.5)

  3. Focus Flow  —  LoRoom
     Score: 3.45
     Why:   genre match (lofi) (+2.0); energy close to target (0.40) (+0.95); acoustic feel (0.78) (+0.5)

  4. Spacewalk Thoughts  —  Orbit Bloom
     Score: 2.43
     Why:   mood match (chill) (+1.0); energy close to target (0.28) (+0.93); acoustic feel (0.92) (+0.5)

  5. Coffee Shop Stories  —  Slow Stereo
     Score: 1.48
     Why:   energy close to target (0.37) (+0.98); acoustic feel (0.89) (+0.5)
```

**Deep Intense Rock** — `{'genre': 'rock', 'mood': 'intense', 'energy': 0.9}`

```
  1. Storm Runner  —  Voltline
     Score: 3.99
     Why:   genre match (rock) (+2.0); mood match (intense) (+1.0); energy close to target (0.91) (+0.99)

  2. Gym Hero  —  Max Pulse
     Score: 1.97
     Why:   mood match (intense) (+1.0); energy close to target (0.93) (+0.97)

  3. Neon Overdrive  —  Pulsewave
     Score: 0.95
     Why:   energy close to target (0.95) (+0.95)

  4. Iron Verdict  —  Ashfall
     Score: 0.93
     Why:   energy close to target (0.97) (+0.93)

  5. Sunrise City  —  Neon Echo
     Score: 0.92
     Why:   energy close to target (0.82) (+0.92)
```

### Adversarial / edge-case profiles

**Conflicting (loud + sad)** — `{'genre': 'pop', 'mood': 'sad', 'energy': 0.9}` — high energy paired with a sad mood, and `sad` is not a mood any song has.

```
  1. Gym Hero  —  Max Pulse
     Score: 2.97
     Why:   genre match (pop) (+2.0); energy close to target (0.93) (+0.97)

  2. Sunrise City  —  Neon Echo
     Score: 2.92
     Why:   genre match (pop) (+2.0); energy close to target (0.82) (+0.92)

  3. Storm Runner  —  Voltline
     Score: 0.99
     Why:   energy close to target (0.91) (+0.99)

  4. Neon Overdrive  —  Pulsewave
     Score: 0.95
     Why:   energy close to target (0.95) (+0.95)

  5. Iron Verdict  —  Ashfall
     Score: 0.93
     Why:   energy close to target (0.97) (+0.93)
```

*Result:* the `sad` mood simply never contributes points (no crash), so ranking degrades gracefully to genre + energy. The recommender can't detect that "loud + sad" is contradictory — it just drops the unmatched signal.

**Nonexistent taste** — `{'genre': 'polka', 'mood': 'ecstatic', 'energy': 0.5}` — neither the genre nor the mood exists in the catalog.

```
  1. Island Time  —  Sunny Harbor
     Score: 1.00
     Why:   energy close to target (0.50) (+1.00)

  2. Dust and Diesel  —  Cole Ridgeway
     Score: 0.95
     Why:   energy close to target (0.55) (+0.95)

  3. Velour Nights  —  Sable Moon
     Score: 0.92
     Why:   energy close to target (0.58) (+0.92)

  4. Midnight Coding  —  LoRoom
     Score: 0.92
     Why:   energy close to target (0.42) (+0.92)

  5. Focus Flow  —  LoRoom
     Score: 0.90
     Why:   energy close to target (0.40) (+0.90)
```

*Result:* with no possible categorical match, ranking falls back entirely to energy similarity. It still returns 5 songs and never errors, but the "recommendation" is now purely energy-driven and arguably meaningless.

**Minimal (energy only)** — `{'energy': 0.4}` — no `genre` or `mood` keys at all.

```
  1. Focus Flow  —  LoRoom
     Score: 1.00
     Why:   energy close to target (0.40) (+1.00)

  2. Midnight Coding  —  LoRoom
     Score: 0.98
     Why:   energy close to target (0.42) (+0.98)

  3. Coffee Shop Stories  —  Slow Stereo
     Score: 0.97
     Why:   energy close to target (0.37) (+0.97)

  4. Library Rain  —  Paper Lanterns
     Score: 0.95
     Why:   energy close to target (0.35) (+0.95)

  5. Paper Boats  —  June Hollow
     Score: 0.93
     Why:   energy close to target (0.33) (+0.93)
```

*Result:* the `.get()` guards in `score_song` handle the missing keys without a `KeyError`, confirming the scorer tolerates partial profiles.

**Out-of-range energy** — `{'genre': 'edm', 'mood': 'euphoric', 'energy': 1.5}` — energy above the valid 0–1 range.

```
  1. Neon Overdrive  —  Pulsewave
     Score: 3.45
     Why:   genre match (edm) (+2.0); mood match (euphoric) (+1.0); energy close to target (0.95) (+0.45)

  2. Iron Verdict  —  Ashfall
     Score: 0.47
     Why:   energy close to target (0.97) (+0.47)

  3. Gym Hero  —  Max Pulse
     Score: 0.43
     Why:   energy close to target (0.93) (+0.43)

  4. Storm Runner  —  Voltline
     Score: 0.41
     Why:   energy close to target (0.91) (+0.41)

  5. Sunrise City  —  Neon Echo
     Score: 0.32
     Why:   energy close to target (0.82) (+0.32)
```

*Result — the most revealing case:* the energy term is `1 − |song.energy − 1.5|`, which is **not clamped**. Every energy contribution is depressed by 0.5, and if the target were pushed far enough out of range (e.g. `energy=2.5`) the term would go **negative** and start *penalizing* songs — inverting the ranking. The scorer trusts its input blindly; there is no validation that `energy ∈ [0, 1]`. A production version should clamp inputs or reject out-of-range values.

## Experiments You Tried

### Weight shift: 2× energy, ½ genre

I temporarily changed the weights in `score_song` — energy multiplier `1.0 → 2.0` and genre `2.0 → 1.0` — to test how sensitive the rankings are to the balance between a categorical taste match and a continuous one.

The math stayed valid (energy still capped at its multiplier, so the score ceiling held at ~4.5). Example for **Deep Intense Rock** (`rock / intense / 0.9`):

```
Original weights                     Shifted weights (2x energy, 1/2 genre)
1. Storm Runner    3.99              1. Storm Runner    3.98
2. Gym Hero        1.97              2. Gym Hero        2.94
3. Neon Overdrive  0.95              3. Neon Overdrive  1.90
4. Iron Verdict    0.93              4. Iron Verdict    1.86
5. Sunrise City    0.92              5. Sunrise City    1.84
```

**Finding — "different, not more accurate."** The #1 pick stayed the same for *all seven* profiles, because in this catalog the best song usually matches genre **and** mood **and** energy at once, so it wins under either weighting. What changed is the *spread*: energy-only songs jumped from ~0.9 to ~1.9, so Storm Runner's lead over the field collapsed from a 2.02-point gap to a 1.04-point gap. In other words, doubling energy makes *any* high-energy song competitive regardless of genre — which for a genre-loyal listener is arguably **less** accurate, not more. This confirmed the original hierarchy (genre 2.0 > energy-max 1.0) is the right call for keeping a wrong-genre song from crowding the list, so I reverted to the finalized weights.

### Ideas for further experiments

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



