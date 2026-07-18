# 🎧 Model Card: Music Recommender Simulation

## 1. Model Name

**VibeFinder 1.0**

A small music recommender that picks songs to match your mood.

---

## 2. Intended Use

VibeFinder takes a user's taste and picks the 5 best songs for them.

It is built for classroom exploration, not real users.

It assumes the user can name a favorite genre, a mood, and an energy level.

It also assumes their taste stays the same each time they use it.

---

## 3. How the Model Works

Every song gives a score. The best scores win.

A song earns points when it matches what the user wants:

- Same genre: +2 points. This matters most.
- Same mood: +1 point.
- Close energy: up to +1 point. The closer, the more points.
- Acoustic feel (if the user likes that): +0.5 points.

The model adds up the points for every song. Then it sorts them from highest to lowest. It shows the top 5.

It also lists the reasons for each pick, so the user knows why.

I started from empty starter code. I chose the point values myself and wrote the scoring and sorting logic.

---

## 4. Data

The catalog has 18 songs in one CSV file.

Each song has a genre, a mood, and audio numbers like energy and acousticness.

There are 15 genres and 14 moods. Most appear only once. Only pop and lofi show up more than once.

I did not add or remove any songs.

A lot of taste is missing. There is no rap subgenre spread, no world music, and no way to know if a song is new or old. The catalog is also tiny, so it is not like a real music app.

---

## 5. Strengths

It works well for users with a clear, common taste. Pop and lofi fans get great picks.

The top song almost always feels right. It usually matches genre, mood, and energy all at once.

The reasons are easy to read. The user can see exactly why a song was picked.

It never crashes. Even weird or empty profiles still return 5 songs.

Each profile I tested got a different top pick. So it does not force one song on everyone.

---

## 6. Limitations and Bias

The clearest weakness I discovered is an **"energy gap" bias against middle-of-the-road users**. The 18-song catalog is bimodal on energy: songs cluster at the low end (0.24–0.58) and the high end (0.75–0.97), with a dead zone between 0.58 and 0.75 where no song exists. Because the energy score is `1 − |song_energy − target|`, a user who wants moderate energy (say 0.65) is *always* at least ~0.07 from any song and can never earn a near-perfect energy point, while high-energy users (0.9) and low-energy users (0.3) sit right on top of dense clusters and get strong matches for free. In effect, the scoring quietly serves people with "extreme" energy tastes better than people in the middle, even though nothing in the algorithm was designed to do that.

A second, related bias is a **genre long-tail / filter-bubble problem**: 13 of the 15 genres appear exactly once, and only `pop` (2) and `lofi` (3) repeat. So a lofi or pop fan gets several genre-matched options and real variety, but a metal, jazz, or folk fan gets exactly *one* genre-relevant song — after that, their entire "recommendation" list falls back to pure energy similarity and is genre-irrelevant. The system also uses strict string equality, so musically adjacent categories (`pop` vs `indie pop`; `chill`, `relaxed`, and `laid-back` moods) are treated as unrelated, and there is no way for a user to express *disliking* a trait (e.g. wanting non-acoustic music), which further skews results toward whatever is common in the catalog.

---

## 7. Evaluation

I evaluated the recommender by running it (`python -m src.main`) against **seven user profiles** and reading the top-5 results for each. Three were well-formed tastes — **High-Energy Pop** (`pop / happy / 0.9`), **Chill Lofi** (`lofi / chill / 0.35 / likes_acoustic`), and **Deep Intense Rock** (`rock / intense / 0.9`) — and four were adversarial edge cases: **Conflicting** (`pop / sad / 0.9`, where "sad" isn't a mood any song has), **Nonexistent taste** (`polka / ecstatic / 0.5`), **Minimal** (`energy` only, no genre/mood keys), and **Out-of-range energy** (`edm / euphoric / 1.5`). For each I checked whether the top pick matched intuition, whether the reasons string explained the ranking, and whether malformed input crashed or degraded gracefully.

**What surprised me:** I expected the strong genre weight to make one or two "popular" songs dominate every list, but the #1 pick was *different for all seven profiles* — the catalog is diverse enough that genre didn't create an obvious filter bubble at the very top. The bigger surprise was the **Out-of-range energy** case: because the energy term isn't clamped, an energy of 1.5 silently depressed every song's energy points by 0.5, and I realized a large enough out-of-range value would flip the term negative and *invert* the ranking — a real bug I would not have found without an adversarial profile. I was also surprised how gracefully the "nonsense" profiles behaved: unmatched genres/moods simply contribute 0 rather than erroring, so the system always returns 5 songs even when the "recommendation" is meaningless.

### Profile-pair comparisons

- **High-Energy Pop vs. Deep Intense Rock** — both target energy 0.9, so both lists are topped by a full genre+mood+energy match (Sunrise City 3.98; Storm Runner 3.99) and both then pull in the *same* high-energy songs lower down (Gym Hero, Neon Overdrive). The difference is only which categorical bonuses fire; this makes sense because energy is a shared axis and the two clusters of high-energy songs overlap heavily.
- **High-Energy Pop vs. Chill Lofi** — nearly opposite energy targets (0.9 vs 0.35) produce almost non-overlapping lists, and Chill Lofi's scores run higher (top of 4.50 vs 3.98) because `likes_acoustic` adds a +0.5 bonus that the Pop profile can't earn. This is the expected behavior: energy separates the catalog into two halves, and the acoustic flag rewards the lofi user for a trait their preferred songs happen to have.
- **Deep Intense Rock vs. Conflicting (loud + sad)** — these differ only in genre/mood, and the comparison exposes how a broken signal is handled: "sad" matches nothing, so Conflicting loses the mood point entirely and its list collapses to genre + energy, letting a pop song (Gym Hero) rise to #1. It makes sense because the scorer can't tell that "loud + sad" is contradictory; it just drops the unmatched term instead of penalizing it.
- **Nonexistent taste vs. Minimal (energy only)** — both effectively rank on energy alone (one because polka/ecstatic match nothing, the other because no genre/mood was supplied), and both return low, tightly-clustered scores near 1.0. The comparison confirms that a profile with *garbage* categorical values behaves identically to one with *missing* categorical values — useful, but it also shows the system can't distinguish "I have no preference" from "I have an impossible preference."
- **Chill Lofi vs. Minimal (energy only)** — same low-energy region, but Chill Lofi's genre/mood/acoustic bonuses lift its matches to ~4.5 while Minimal tops out at ~1.0, so the two lists share songs but in a different order and at very different score magnitudes. This makes sense: adding categorical preferences doesn't change *which* low-energy songs are eligible, it changes how strongly the truly-matching ones are boosted above the rest.
- **Out-of-range energy vs. High-Energy Pop** — both aim high on energy, but the invalid 1.5 target depresses every energy contribution (e.g. an energy point of 0.99 becomes 0.45), compressing the whole list downward even though the ordering happens to survive here. The comparison is what revealed the missing input-validation bug: a well-formed high-energy profile and a malformed one should not produce silently different score scales.

No numeric metrics were computed; evaluation was qualitative (intuition checks + adversarial probing).

---

## 8. Future Work

Clamp the energy value so bad input (like 1.5) can't break the math.

Treat similar genres as close, not equal. For example, pop and indie pop should share some points.

Let users say what they dislike, not just what they like.

Add more songs so niche tastes get more than one match.

Use the other audio numbers, like tempo and valence, in the score.

Add a way to mix in some variety, so the list is not all one genre.

---

## 9. Personal Reflection

I learned that a recommender is really just math on preferences. Points in, ranking out.

**My biggest learning moment** was the edge-case testing. I thought my code was done and working. Then I ran a profile with an out-of-range energy of 1.5. The math quietly broke, and I saw it could even flip the ranking. That taught me that "it runs" is not the same as "it is correct." The weird inputs taught me more than the normal ones.

**How AI tools helped, and when I checked them.** The AI helped me move fast. It wrote clean loops, explained `.sort()` versus `sorted()`, and suggested adversarial profiles I would not have thought of. But I did not trust it blindly. I double-checked the point math by hand for a few songs. I checked that my weights matched my own plan, not just what sounded good. And I had to catch real setup issues myself, like the import path that stopped `python -m src.main` from running. The AI was a fast helper, but I stayed the one making the calls.

**What surprised me** was how a few `if` statements can feel like a real recommendation. There is no machine learning here. It is just adding points and sorting. Yet the top picks felt right, and the reasons made it feel smart. It showed me that a lot of "AI" products may be simpler than they look.

**What I would try next.** First I would fix the energy bug by clamping the input. Then I would treat similar genres as close instead of equal, so pop and indie pop share points. I would also add more songs and let users say what they dislike. And I would add a little variety to the list so it is not all one genre.

Now I see that music apps make lots of small choices for me. Those choices are not neutral. They shape what I hear.
