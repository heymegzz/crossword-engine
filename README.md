# Crosspress

[Play a news crossword](https://heymegzz.github.io/crossword-engine/) · [Follow five updates](https://heymegzz.github.io/crossword-engine/#learning) · [Replay actual attempts](https://heymegzz.github.io/crossword-engine/#players) · [Read the experiment](docs/protocol.md)

One 9×9 grid serves three readers. Can all three solve five or six of the eight clues? A sports reader might recognise a striker by surname. Someone who only saw the headline may need crossings. The creator learns which evidence each reader can use and chooses the next grid accordingly.

**Historical rehearsal, December 2026.** The learned creator put 8/9 sessions in range compared with 5/9 initially. All three readers landed in range on 2/3 grids versus 1/3. Mean distance fell from 0.56 to 0.22. Accuracy also fell, one reader stopped and the largest miss stayed at two. The scheduled evaluation remains separate. [Raw comparison](docs/data/evaluation.json) · [Independent counts](docs/diagnostics/tally.json)

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m crossword demo
```

The demo runs five rounds and a paired comparison in a new private directory. It uses the historical dates, requires no keys and refuses an occupied output. Use Python 3.11+ with time-zone data. Tested locally with 3.14. Use `python -m crossword demo --offline` if all eight v2 snapshots already exist. A fresh checkout needs the publisher for the first generation. Serve the recorded product entirely offline with `python -m http.server 8764 --bind 127.0.0.1 --directory docs`, then open [the local site](http://127.0.0.1:8764/).

![Playable historical grid, clue strip and edition selector](images/play.png)

## How feedback reaches the next grid

```mermaid
flowchart LR
 A[Akashvani day] --> B[Answers and evidence] --> C[Grounded clues] --> D[Legal layouts]
 D --> E[Creator chooses one grid]
 E --> F[Restricted views] --> G[Three fresh readers]
 G --> H[Independent scorer]
 H --> I[Observed hits and misses]
 I --> J[Creator counts]
 J -->|Next date| E
 J -->|After update five| K[Freeze for paired scoring]
```

1. [News](crossword/news.py) samples up to two English pages of 100 reports from the [Akashvani post archive](https://newsonair.gov.in/). Validate local and UTC clocks, exclude later-day edits and save first-write receipts privately. The second lookup checks selected URLs, IDs, modification timestamps, content hashes and spans. This cannot prove the first version of a report.
2. [Beat classification](crossword/beats.py) uses publisher sections, subject terms and context. A regional label alone grants no access. [Editorial rules](crossword/content.py) extract a literal answer and evidence span. They reject sensitive text, fragments, misleading hints and leaks, then derive a typed relationship, location, person, event or contextual blank. Reconstruct each transformation before acceptance. [Compare examples and labels](docs/results.md).
3. [Grid search](crossword/grid.py) uses bounded backtracking, deterministic seed and crossing indexes. The final grid is rescanned independently to reject stray runs and disconnection. Short supply can return fewer than 100 boards. An empty portfolio stops the experiment.
4. [Readers](crossword/reader.py) get public clues and permitted documents. Lexical ranking, term rarity, contextual matching and verified letters supply guesses. Low confidence produces an empty miss. The [scorer](crossword/scoring.py) checks guesses against the key, clears a streak on a hit, stops at 3/4/6 consecutive misses and logs abandoned turns separately. Only the creator learns.
5. [Creator](crossword/policy.py) begins each reader × access × depth group at Beta(2,1). Two solved and one missed pseudo-attempts put the prior near the target and leave room for rapid correction. Add successes and misses on attempted clues only. A dynamic program carries probability over score and miss streak, retaining stopped outcomes. For score s, distance is max(0, 5−s, s−6). Rank by mean expected distance plus 0.4 times the highest expected distance, then account for editorial quality, variety, crossings and recent repeats in the same cost. The highest risk term discourages sacrificing one reader. With at most 120 training attempts, a learned neural policy would have very little signal.

## Rehearsal evidence

| December day | Initial scores | Learned scores | Initial distance | Learned distance |
|---|---|---|---:|---:|
|7|7 / 5 / 6|6 / 5 / 6|0.33|0.00|
|9|7 / 7 / 8|5 / 5 / 8|1.33|0.67|
|26|6 / 6 / 6|6 / 6 / 6|0.00|0.00|

Sports, entertainment, current affairs in that order. Both policies rank the identical portfolio for each date using the same recent-answer history. Only the learned policy receives training counts. The reader code, feed and candidate hashes match. The learned policy selected different grids twice. Checkpoint four and five ranked the same three rehearsal boards first. Training feedback changed four selections relative to the prior, with one direct change against the immediately preceding state. [Decisions](docs/data/learning.json) · [Checkpoint test](docs/diagnostics/fifth.json)

The evidence comes from three reused practice dates. V1 dates and the revised design have historical exposure. The reader solves all learned headline-depth clues here. Detail clues supply most difficulty. Current-affairs coverage outweighs entertainment, many clues still use blanks, and confirmed letters are always correct. Human enjoyment and broad generalisation need external measurement. [Predeclared split](docs/protocol.md) · [Defect history](docs/revisions.md) · [Paired sources](docs/data/paired-sources.json)

## Reproduce and inspect

```sh
python -m crossword train
python -m crossword rehearse
python -m unittest -q
ruff check crossword tests scripts
ruff format --check crossword tests scripts
mypy crossword scripts
```

These first two commands expect unused runs/training and runs/demo paths. For repeat experiments choose a new directory with `demo`. For a specific directory use `python -m crossword train --out runs/repeat/training`, then `python -m crossword rehearse --training runs/repeat/training --out runs/repeat/demo`. For an independent local count after an exact replay run `python -m scripts.independent --repeat runs/repeat` against the archived run in runs. Match edition and board hashes before comparing scores. The private feed cache avoids redistributing article bodies. Public [manifests](docs/data/provenance/training/manifest-1.json), [checkpoint configuration](docs/data/training.json) and [historical original-checker output](docs/data/training-check.txt) support inspection.

The starter checker stays private. Place the unmodified assignment file at `private/starter/check_puzzle.py` to run `python -m crossword check runs/training` and `python -m crossword check runs/demo`. Hash verification precedes execution. For a networked second check, run `python -m scripts.verify_sources docs/data/answers/*.json --out runs/review.json`. Publisher edits can break exact comparison. Use the local dated locks for repeatable results. [Independent measurement details](docs/results.md)

## Fresh-machine expectations

The server needs only Python for the archive. The experiment needs the dependencies in pyproject.toml. A local cache is required for exact replay with the recorded reports. Independent checks under CI use committed evidence and never acquire news. A public checkout omits the starter checker and the private packaging fixture. This leaves two local-only tests. The project has no application server or metered model endpoint. No daily job runs on Pages.

## Interface and hosting

GitHub Pages serves the committed docs directory at zero incremental cost. The browser supports local solving, recorded trace replay, round inspection and a local prior calculator. The browser holds personal grid progress. Links to answers and sources open after solving or revealing. The static archive includes downloadable evidence, so it provides spoiler controls and makes no secrecy guarantee. Python performs generation, training and evaluation locally.

Use Node 22+, Chrome and `npm ci`, `npm run build`, `npm run format` then `npm test` against the loopback server. Pass a site root ending in / after `npm test --` for a deployed check. Source is in frontend. TypeScript outputs go to docs. The catalog, playable masks, opt-in solutions, recorded plays, learning log and comparison are static JSON under docs/data. GitHub Actions runs offline tests and checks the generated files.

## Dated release

The owner’s local `python -m crossword evaluate --submit 2027-01-03` builds the paired evaluation. `python -m crossword finalize --submit 2027-01-03` also checks or creates it, verifies the publisher and original checker, generates a private sealed package and stages the new public data. Run the second command alone for release. The gate uses the actual Indian calendar. Training, development, rehearsal and reserved dates are disjoint in v2. Results on the reserved dates must be reported regardless of direction. The website switches from rehearsal to final when the verified output is published. The final email is a private draft for the applicant.



**Build environment** Public CI uses 3.14 and the exact Python and npm dependency lists. The original coursework checker and local practice-package test are private. A clean clone runs the recorded checks without credentials. The [published archive](https://heymegzz.github.io/crossword-engine/) and [technical background](docs/results.md) are available for reviewers without a development environment.
