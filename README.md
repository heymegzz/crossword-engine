# Crosspress

An adaptive news crossword creator learns how to keep three fixed readers at five or six correct answers out of eight. [Play the archive](https://heymegzz.github.io/crossword-engine/) · [Inspect the log](https://heymegzz.github.io/crossword-engine/#learning) · [Recorded experiment](docs/data/evaluation.json)

Each edition has eight connected answers in a 9×9 grid. Each blank points to a different Akashvani dispatch. The player code and news access stay fixed while the creator updates its estimates after each puzzle.

## Run it

Python 3.11+ with a timezone database and Git work locally. The recorded runs used Python 3.14.5. The browser archive works offline over localhost with the committed files. Start from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m http.server 8764 --bind 127.0.0.1 --directory docs
```

Open [localhost](http://127.0.0.1:8764/). Click a clue or tap a square to type. Select a crossing twice to switch direction. Check marks incorrect letters. Solve or reveal for article links. Players contains spoilers.

In a second activated shell, these commands run a **fresh** five-round experiment, a historical paired evaluation and the offline tests.

```sh
python -m crossword train
python -m crossword rehearse
python -m unittest -q
```

No API keys or model downloads. A new run fetches up to one page of reports per day from the publisher’s [posts endpoint](https://newsonair.gov.in/wp-json/wp/v2/posts?per_page=1&_fields=date,link). The private `.cache` folder holds responses for offline replay. Inputs may change after publication. If a date fails, inspect coverage, then retry with a fresh output folder. To repeat without replacing an existing run use `python -m crossword train --out runs/replay`, then `python -m crossword rehearse --training runs/replay --out runs/paired`. For exact replay compare the dated corpus and portfolio digests. Timers and UUIDs vary. Public manifests store hashes, timestamps, links and titles. Full bodies stay on the machine.

The original checker is separately supplied. Copy the unmodified file to `private/starter/check_puzzle.py`. Check a five-day run with `python -m crossword check runs/training`, or all six comparison files with `python -m crossword check runs/demo`. You can also run the checker directly inside the folder holding the JSON files. The tests skip the private checker when it is unavailable. The independent validation always runs.

## Training

|December 2026|Sports|Entertainment|Current affairs|Mean distance|Board index, prior → updated policy at start|
|---|---:|---:|---:|---:|---:|
|16|6|5|7|0.33|71 → 71|
|18|6|5|7|0.33|77 → 45|
|22|6|7|6|0.33|92 → 64|
|23|6|5|6|0.00|87 → 56|
|24|6|5|6|0.00|29 → 95|

**12 of 15** scores fell in range. Three scored seven. No reader gave up. With unchanged candidate pools and tie-breaking, feedback changed the selected board on four of five dates. The first selection necessarily uses the prior. State after round five is saved and used for evaluation.

For example, the sports reader missed all nine attempted detail-only clues outside its beat. A Beta(2,1) prior became Beta(2,10). The creator now assigns about 17% success there. It can add these clues to cool an easy edition. [Changes and every attempted clue](docs/data/learning.json) · [Training validation](docs/data/training-check.txt)

## Paired historical rehearsal

Both policies rank the identical 100 candidate boards on each date. The initial creator retains its prior. The adaptive creator reads the fifth checkpoint without writing an update. Each arm uses the same reader with fresh memory. A cell below shows initial → learned.

|December 2026|Sports|Entertainment|Current affairs|
|---|---:|---:|---:|
|7|8 → 7|8 → 7|8 → 8|
|9|6 → 6|6 → 6|6 → 6|
|26|8 → 6|8 → 6|7 → 8|

|Policy|In range|Mean distance|Worst distance|Gave up|Correct attempts|
|---|---:|---:|---:|---:|---:|
|Initial|3/9|1.22|2|0/9|65/72|
|Learned|5/9|0.67|2|0/9|60/72|

On 26 December both specialist readers reached six while current affairs moved farther from target. Lower overall accuracy helped calibration. Two dates also served in development. These three historical dates cannot establish generalization. [Rehearsal validation](docs/data/demo-check.txt) · [Precommitted protocol](docs/protocol.md)

## Design and trade-offs

1. **News and evidence.** `news.py` queries a fixed, category-filtered English sample, capped at 100 dispatches, validates local and GMT publication times, normalises text and deduplicates. A bounded retry handles transient errors. The day follows publication in Asia/Kolkata. The publisher can revise text later. One of 64 archived entries had a next-day edit. [Publisher record audit](docs/data/source-audit.json) · [WordPress field definitions](https://developer.wordpress.org/rest-api/reference/posts/)
2. **Creation.** `content.py` chooses named tokens and dictionary terms with reproducible offsets, masks one token and filters for context and normalized answer leakage. The creator labels an entry as headline, echo (body clue with answer also in title), or detail (answer outside title). `grid.py` indexes possible crossings by letter and searches with bounded backtracking. It forbids parallel overlaps, accidental neighbours, extended ends and repeated stories. A fresh scan recovers every maximal run and number with one-based coordinates. This approach prioritises traceable evidence. Some excerpts are abrupt or depend on reading the dispatch.
3. **Reader.** `reader.py` receives only clue positions, lengths, text and permitted documents. No word-to-story link enters retrieval. The headline of each story is visible to every reader. Each beat unlocks full text for that reader. Categories use deterministic rules and can misclassify mixed stories. A local term index scores context overlap and contiguous words near the blank. Confirmed letters filter candidates and break ties. `scoring.py` checks guesses in order, confirms correct crossings and resets the miss streak after a hit. Wrong and blank entries cost one miss. Limits are 3, 4 and 6. Each reader gets one attempt per clue.
4. **Learning.** `policy.py` uses independent success and miss counts per persona, clue depth and full-text access. An attempt changes exactly one pair of counts. The posterior mean is (2 + hits) / (3 + attempts). Skipped clues contribute nothing. The state deliberately shares evidence across related clues. A model with many interactions would have only 120 attempts at most. Confirmed crossing count and guess order go into the trace for inspection.
5. **Choice.** For score s use d(s) = max(0, 5 − s, s − 6). A dynamic program moves probability mass between (score, consecutive misses) states, absorbing plays at the miss threshold. Ranking approximates the reader’s order by descending success probability. The objective adds 0.4 times the worst reader’s expected distance to the mean, then accounts for quality, topic balance, evidence variety and crossings. See `policy.rank` for all constants. The simulator can exploit repeated phrases. It lacks a person's outside knowledge and uncertainty about earlier guesses. Feature pooling, independent trials and a small number of news days limit the conclusions.
6. **Persistence.** `experiment.py` saves each board, manifest, before and after state, trace, seed, code hashes, reader fingerprint and run ID. `release.py` checks dates and evidence and packages verified files. `report.py` writes a one-page PDF and Markdown. The release compares the original and learned creators on the same days and never feeds those attempts back.

## Evaluation and release

The local command `python -m crossword evaluate --submit 2027-01-03` only runs on that actual submission day in India. It takes the preceding three complete days, rejects development or training overlap and requires an unchanged checkpoint and engine. The expected dates are 31 December, 1 January and 2 January. A frozen comparison is reported even if it gets worse. The date guard keeps this comparison distinct from the historical demonstration.

For the submission owner, `python -m crossword finalize --submit 2027-01-03` runs the comparison or uses the completed result, audits both arms, verifies the original checker, builds the log, report, archive, private email draft and site resources. It expects `private/candidate.json` with fields `name`, `recipient`, `subject` and `outputs` (an absolute private destination). The candidate file is ignored. Run `python -m crossword check runs/final` for both arms. To check the three files separately in the submission folder, invoke `python check_puzzle.py final-1.json final-2.json final-3.json` with the supplied checker or its absolute path.

## Frontend and recorded API

GitHub Pages serves `docs/` from main. There is no public write endpoint. Checking and revealing load the solution on demand. Public static files are inspectable, so a human can look up an answer. The simulated readers operate on their own Python views. Machine generation runs locally. The browser consumes these relative GET resources on one origin.

|Path under data/|Payload|
|---|---|
|health.json, index.json|Availability, run type and dated archive|
|{id}.json|Clues, mask and coordinates without answers|
|answers/{id}.json|Full scored puzzle for checking and sources|
|players/{id}.json|Actual guesses, misses, crossing counts and streaks|
|learning.json, evaluation.json|Training updates and paired scores|
|provenance/|Daily publication and content fingerprints|

The TypeScript source lives in `frontend/`. The compiled modules are committed, so serving needs only Python. To edit, use Node 22+ and an installed Google Chrome. Run `npm ci`, `npm run build`, `npm run format` and `npm test` with the local server running. For a deployed smoke test pass the URL after `npm test --`. The tests cover 320 to 1440 px, touch, typing, retry, replay and downloads. Python checks use `ruff check crossword tests scripts`, `ruff format --check crossword tests scripts` and `mypy crossword scripts`. An optional independent publication check runs with `python -m scripts.verify_sources docs/data/answers/*.json --out runs/audit.json`. This re-reads current publisher metadata, so subsequent edits can cause a discrepancy.

## Hosting and source scope

The public, static project uses [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) under the public-repository allowance. The published tree is under 1 MB in rehearsal. Pages has a 1 GB site ceiling, a soft 100 GB monthly bandwidth limit, a 10 minute deploy timeout and a soft limit of ten builds an hour. Serving static files requires no application runtime, writable database, persistent process or external inference account. All inputs for play are on the same origin. Only local generation and optional rechecking contact the publisher. [News archive](https://newsonair.gov.in/) · [WordPress REST posts](https://developer.wordpress.org/rest-api/reference/posts/)

This independent project credits Akashvani for the news headlines and short cloze excerpts. Article rights belong to the publisher. Raw daily feeds, authentication material and third-party starter files are excluded.
