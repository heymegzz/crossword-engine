# Crosspress v2 • Locked experimental protocol

Filed 2027-01-01T16:45:12Z before the revised five-round run. [Original protocol and v1 results](https://github.com/heymegzz/crossword-engine/tree/13644afa33e7132fad6016dbdcf361bf26bcd814) remain in the original history. v1 is also retained locally, including the unmodified artifacts and public deployment snapshot. Page status and subsequent results belong in the [catalog](data/index.json) and [paired evidence](data/evaluation.json).

## Roles, days and actions

An edition is an English Akashvani dispatch sample originally published on the target day in Asia/Kolkata. Publisher dispatches count as news. Validate the publisher's local and GMT clocks. Drop later-day edits and retain the exact response under a private first-write lock. This is retrospective analysis. A publication timestamp cannot prove first-revision phrasing. For the new release, require a second record lookup, matching normalized content digest, original time, modification time, topic and replayed transformation. No fallback day or replacement report after scores.

Development uses 12, 14 and 15 December 2026. Additional classifier checks use 21 and 27 December from the old archive. No puzzle scores from the five formal training days or the three paired rehearsal days were used for the v2 design comparison. Development in v1 touched historical rehearsal dates. Do not regard the demonstration as a blind evaluation.

* Train once chronologically on 16, 18, 22, 23 and 24 December 2026. Each creator update follows three actual plays of one board. Decode and reload state before continuing. The release uses all five updates.
* Rehearse on 7, 9 and 26 December. Use fixed seed 73 with a maximum of 100 candidate layouts. Bounded placement prefers distinct stories, crossings, multiple subjects and complete contextual prompts. Penalise repeats in a rolling two-board editorial list during training. The common evaluation list is fixed to the last two training boards and never changes in evaluation.
* Reserve 31 December 2026, 1 and 2 January 2027 exclusively for submission on 3 January IST. Require three separate unseen editions and include the day immediately before submission. The CLI checks actual time and rejects split changes. Do not call either update function on evaluation feedback. An unsuitable archive or exhausted search fails visibly.
* Compare the initial creator and checkpoint five on exactly the same board portfolio each day. Run once per arm. Record the portfolio, player and corpus hashes. Score with a fresh reader, identical rules and shared reader code. Restrict every reader to all headlines plus its own full reports. Each clue gets one guess unless the streak limit is reached. Only confirmed crossings supply letters. An empty guess is a miss. Three, four and six consecutive misses terminate the respective readers even at turn eight.

## Fixed prespecification

Only the access-conditioned Beta counts learn. Begin each persona, evidence depth and visibility group at two positive and one negative pseudo-observations. Prior mean 2/3 is close to the target 5.5/8. Mild shrinkage prevents certainty after a single miss. Fit only observed attempts. Store order, verified support and give-up separately. Ignore unattempted events. No source ID, generated answer, labels or creator features reach the standalone retrieval functions. The same manually specified trigger rules label the entire daily corpus before selection.

For a score s use d(s)=max(0,5−s,s−6). Carry probability mass across (score, consecutive misses) and absorb abandonment. Estimate order by decreasing solve probability. Actual ordering uses retrieved evidence and crossing feedback. The DP is exact under the independent, fixed-order assumption. The order approximation and clue dependence are limitations.

Minimise mean expected distance plus 0.4 times the worst expected distance. Include identical editorial terms in both arms. Keep the same topic, quality, style, depth, checked-letter and repetition weights. Use deterministic tie-breaking. See policy.py for each coefficient. This creator cannot query simulated plays to choose a grid. Each update is tested by reranking the very next candidate portfolio under its previous checkpoint and the actual new checkpoint. The initial-policy comparison is distinct from that incremental effect. The fifth update can change the subsequent paired evaluation. Never use evaluation observations in an update.

Primary comparison is mean distance over nine reader sessions per arm. Report successes per reader, joint successes out of three puzzles, worst miss, average and maximum within-board spread, abandonment, actual attempts and correct, abstentions and subgroup performance. Announce regressions, mixed and null outcomes. Three clustered dates cannot justify a broad improvement claim. Do not rerank after seeing outcomes. Publish every revision prompted by a concrete engineering defect. Keep completed superseded runs privately under immutable names.

## Development evidence and design choice

For the original freeze, all six orderings of the same three days trained on the first two and scored the third. This yields 18 plays, six evaluations but just three distinct news samples per condition. Each comparison used the same three corpora, portfolio, player and seed. Only the named factor changed. The topic ablation removes the ranking term, leaving search diversity intact. [Original comparison](https://github.com/heymegzz/crossword-engine/blob/571e1237ce08f5ed5643e93e1d57de23633380a0/docs/diagnostics/sensitivity.json) · [Corrected comparison](diagnostics/sensitivity.json) · [Revision record](revisions.md).

|Variant|Mean distance|In band /18|Shared /6|Mean topics|
|---|---:|---:|---:|---:|
|no_max|0.889|8|0|2.50|
|moderate|0.889|8|0|2.33|
|reference|0.889|8|0|2.33|
|higher|0.889|7|0|2.33|
|style_split|1.111|4|0|2.67|
|no_topic_term|0.889|8|0|2.33|

Keep the previous 0.4 reference. The lower weights did not reduce mean distance. A higher penalty lost a target hit. The extra style split diluted the cells and raised average error. The topic-term ablation tied on selection. Retain the soft preference for editorial reasons. No joint hits on these development boards. The fixed-reader model may find indexed news much easier than humans do. This small comparison cannot establish an optimum. The updated reader, editorial rules and corpus differ from v1, so the subsequent version comparison will be descriptive.

## Access diagnostic

The English post section list matched the expected archive IDs, including sports 11 and entertainment 384. A parallel section with an English-looking slug was in Urdu. National and regional are geographic tags. The old query already included entertainment. The v2 request keeps English sections and permits a second dated page (maximum 200 raw reports). A development probe found no dedicated entertainment dispatches between 12 and 15 December. A spot-check of a second broadcaster's date archives found no dependable entertainment improvement. Keep the single publisher and disclose gaps.

The 42 manually reviewed historical headlines were selected for coverage of weak categories. Agreement changed from 31/42 to 42/42 on this rule-development set. These checks informed rule refinement and cannot estimate unbiased accuracy. The review file stores URLs, expected access and predictions only. It never enters clue scores, topic classification or learning. [Subject diagnostic](diagnostics/classification.json)
