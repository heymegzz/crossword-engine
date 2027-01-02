# How much did the creator learn?

Historical practice only, version 2. Each grid has the same eight answers for all three readers. A shared success requires **all three** readers to finish at five or six. A reader can get credit for five solves and still abandon the grid after missing the final three clues.

## Five training days

Scores are in sports, entertainment and current affairs order. Index numbers refer to positions within the day's candidate list. A different grid from the initial choice measures the effect of all prior rounds. The marginal comparison uses only the most recent update.

| December 2026 | Scores | In target | Mean distance | Accepted grids | Initial → selected | Changed since previous update |
|---|---|---:|---:|---:|---|---|
|16|8, 7, 7|0/3|1.33|100|20 → 20|Starting estimate|
|18|6, 6, 7|2/3|0.33|100|77 → 58|Yes|
|22|7, 7, 7|0/3|1.00|54|5 → 40|No|
|23|7, 6, 7|1/3|0.67|100|80 → 78|No|
|24|6, 6, 6|3/3|0.00|86|35 → 6|No|

Training hit 6/15 and 1/5 jointly. Scores wandered. Four later boards differed from the original policy on their own identical pools. The feedback from round one changed the next grid, retaining two answers. Round two's chosen board contained WATER and INDIA. Its prior alternative contained BRONZE and BRUSSELS. Cost fell by about 0.599 in the updated model. The prior alternative received no training play. Its realised score is unknown.

Sports solved only two of eight detail clues with headlines alone over five rounds. Beta(2,1) became Beta(4,7), giving 36.4% estimated success. The fifth update changed this estimate from 37.5% after one success in three. Ranking the same portfolios with checkpoints four and five produced the same three winners. A state change need not move the winner. [All five logs](data/learning.json) · [Fourth/fifth choices](diagnostics/fifth.json) · [Training analysis](data/training.json)

## Paired reader outcomes

| Measure | Starting policy | After five rounds |
|---|---:|---:|
|Readers at five or six|5/9|8/9|
|All three together|1/3|2/3|
|Mean distance|0.556|0.222|
|Worst distance|2|2|
|Scores' mean within-board range|1.00|1.33|
|Stopped at threshold|0/9|1/9|
|Correct attempts|58/72|53/72|
|No guess|12/72|17/72|
|Full-story access|12/12|11/11|
|Headline access|46/60|42/61|

| Reader | Scores at start → learned, in date order | Target hits | Learned full | Learned headline |
|---|---|---:|---:|---:|
|Sports|7 → 6, 7 → 5, 6 → 6|1 → 3|2/2|15/22|
|Entertainment|5 → 5, 7 → 5, 6 → 6|2 → 3|1/1|15/23|
|Current affairs|6 → 6, 8 → 8, 6 → 6|2 → 2|8/8|12/16|

On 9 December the current affairs reader stayed at eight while the other scores fell to five. The spread rose to three. One reader reached the abandonment threshold on turn eight. Empty answers are recorded misses. A hypothetical ninth turn cannot affect training. The adaptive reader made two wrong non-empty guesses overall. Evidence of genuine context ranking remains limited by the very high solve rate on titles.

Both arms ranked 100, 100 and 19 valid layouts respectively using the same feedback-free readers, dated source pool, portfolio digest and recent training answers. 7 December moved into the target for everyone. 9 December improved without a shared success. 26 December was already in range. The primary metric averages session distances, and the joint rate captures convergence on a single grid. None of these independently estimate the response of human readers. [Recount](diagnostics/tally.json) · [Complete attempts, spread, access, topic, style and depth](data/evaluation.json)

## Editorial audit

The public eight-edition archive contains 40 training clues plus 24 learned rehearsal clues. The 24 prior-arm clues are counted separately. A blank has three underscores in the final puzzle. The revised archive contains 47 blanks and 17 typed prompts versus 64 blanks and 31 ellipsis fragments in the archived first version. The ending of one practice headline is two officials’ names joined by “and”. The blank asks for the second surname. It is grounded but needs unusually specific recall. Some clues still carry bureaucratic wording or presume familiarity with a place name.

| Same reporting day | Original clue and answer | Revised clue and answer |
|---|---|---|
|9 December|State · 15th edition of International Admiral’s Cup Sailing Championship underway in ___ **KERALAM**|State where 15th edition of International Admiral’s Cup Sailing Championship is underway **KERALAM**|
|16 December|The Prime Minister also met Mexican President Claudia Sheinbaum ___ **PARDO**|Surname of the prime minister who met Italian PM and Mexican President on sidelines of G20 Summit **MODI**|

Each row uses the same source URL across versions. The second asks about a different participant. No editorial scores have been inferred from these examples. A separate URL lookup for each distinct story recovered 71 unique records across 88 uses, including repeats in the two arms. All uses matched publisher ID, title, clocks, content checksum and reconstructed relation. No later-calendar-day edit appeared. Public records contain digests, timestamps, titles, canonical source links, answer span coordinates, style and operation. Body text remains in the local snapshot. [Every publisher check](data/paired-sources.json) · [Starter checker output](data/demo-check.txt)

| Across the eight public grids | Current affairs | Sports | Entertainment | Other |
|---|---:|---:|---:|---:|
|v1|34|11|6|13|
|v2|23|8|3|30|

Classification and edition supply are different questions. On 42 manually labelled development examples, including ambiguous categories, agreement went from 31 to 42. Selection used those examples to refine rules. There is no blind estimate of precision. Many publisher reports cover government announcements. A minister visiting a festival is insufficient to make that story political. A film showing during a military ceremony is insufficient to make the ceremony entertainment. The English feed contains few entertainment reports, and the eight-slot layout and recent repetition constraint narrow availability again. In the learned rehearsal 13 answers came from other stories. No reader got the full text of these stories. One beat can therefore receive little privileged information. [Diagnostic labels](diagnostics/classification.json) · [Method and coverage](protocol.md)

## What can be compared

The original reader used direct phrase lookup. Its training achieved 12/15 with 2/5 shared. Its historical learned arm reached 5/9 with 1/3 shared. The revised reader still gets every full-access clue right here. Headline-only performance is 77/97 in training. Non-blank prompts can be especially easy. Among the learned practice clues 42/42 headline-depth and 6/6 repeated-title-evidence attempts succeeded, compared with 5/24 detail attempts. Text retrieval is a strong advantage. New clues, access groups, boards and reader logic prevent a causal cross-version comparison.

The paired comparison changes only the creator checkpoint. Development-only ablations on all six permutations of three dates produced identical mean distance 0.556, 12/18 target scores and no shared success for each of six settings. Candidate rankings can move without changing realised scores. The original weights were retained. The ablations provide no reason to claim that any weight is optimal. [Raw sensitivity study](diagnostics/sensitivity.json) · [Earlier runs](revisions.md)

## Evidence boundaries

The archived edition is a dated dispatch sample that may contain later same-day edits. The article itself and publisher lookup come from the same organisation. The second lookup tests provenance, not independent journalistic corroboration. The five creator updates are autonomous. The protocol, rule design and post-run editorial review involved human judgement. All dates described here are historical. The paired demonstration has only three clustered observations, all used in development of the product over its lifetime. No score here belongs to the final evaluation.


The old title-only count was 57/88 in training and 41/53 on learned rehearsal. Full-text attempts were 32/32 and 19/19. The new split is 77/97 and 42/61 on titles, 23/23 and 11/11 with full access. The corresponding eight public grids use 54 distinct answer strings against 53 previously. Fields and counts are available in the [v1 snapshot](https://github.com/heymegzz/crossword-engine/tree/13644afa33e7132fad6016dbdcf361bf26bcd814/docs/data) and [v2 index](data/index.json). The reader revision reduced the number of guesses with body permission. Article access remains a substantial advantage.

For a reproducibility check with the original inputs use the folder printed by the offline demo as the repeat path to the independent counter. Each date must match all corpus, portfolio and candidate hashes. All eleven puzzle files, traces and independent metrics matched in the local replay.


## Archive limits

Training dispatch counts were 80, 75, 55, 49 and 48. Rehearsal supplied 77, 82 and 58. The individual editions offered 1, 1, 1, 1, 1, 2, 1 and 0 classified entertainment stories, respectively. A 100-layout ceiling produced 100, 100, 54, 100, 86 and then 100, 100, 19 valid choices. Corpus and layout counts differ because more than one candidate can come from a report. Only one clue per source enters a selected puzzle. Five training preparation times total about 33 seconds on the recorded laptop with local evidence. Timing depends on the hardware and cache.

The comparison retained every exit, blank and miss. There were 33 reader traces, 264 attempted turns and 11 complete puzzle artifacts including both policies. The three-reader comparison on 9 December includes one sports abandonment at the eighth turn. Giving up and reaching target are separate flags. The learned sports player still scored five. The current affairs reader’s eight on that date exposes the weak point in the shared objective. No human labels altered reader scores.
