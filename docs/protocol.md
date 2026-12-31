# Experimental contract

Use the four-page brief and supplied checker vocabulary. A day means original publication in IST. Treat official dispatches as news. Use a bounded independent daily edition for both agents. All three read every headline, and the entire available text only in their own beat. Follow the sample's single attempt per clue. Scorer confirms hits and supplies only confirmed crossing letters. A miss at the limit on the last clue still triggers abandonment.

## Requirements and evidence

|Requirement|Implementation|Test and evidence|Status on 31 Dec|
|---|---|---|---|
|Genuine dated news and original publication times|news.parse, news.edition, content.extract|test_news and [64 source records](data/source-audit.json)|Verified for training and rehearsal|
|9×9, eight distinct stories, connected runs, numbering and leakage|grid.place, grid.scan, grid.validate|test_grid, test_publication, original checker|Passed on all 11 historical files|
|Three fixed readers with separate access|reader.restrict, reader.recall, scoring.play|test_agents, per-puzzle plays and crossing traces|Verified|
|3, 4 and 6 misses, reset, guesses, single attempt, censoring|scoring.replay and policy.update|test_agents covers early stops and blanks|Verified in tests. No early exits in the paired rehearsal|
|Individual targets and five autonomous updates|experiment.train and policy.select|test_pipeline, [five before and after records](data/learning.json)|Verified|
|Feedback changes creator choices|policy.rank, policy.update|Controlled contrasting feedback and four different selections after round one|Verified|
|Frozen paired comparison|experiment.restore and evaluate|test_pipeline, checkpoint fingerprint and [recorded comparison](data/evaluation.json)|Rehearsal verified|
|Three new days including yesterday|experiment.dates, release.finalize|Date guard, hashed manifests and replay|Reserved|
|Code, puzzles, log, validation and report|release.pack and report.report|Archive round-trip and PDF inspection on historical data|Pending the final records|

Reserve 31 Dec 2026, 1 Jan and 2 Jan 2027 for submission on 3 Jan IST. If submission moves, use its three preceding days subject to disjointness. Compare initial and fifth checkpoint on identical candidate boards per day, deterministic order and identical reader. Primary outcome is mean distance to [5,6] across all nine plays. Report each pair, hits, worst distance and abandonment even on regression. No feedback from these dates enters fitting. Use disjoint historical dates for a rehearsal. No choosing among seeds or replacing a sparse day after seeing scores.

## Locked before training

Use the first API page (up to 100 posts from the specified categories in local date order), English filter, timestamp reconciliation and deduplication. Dispatch coverage is sampled. Categories are inferred from the headline and feed. Keep publication timestamps and content hashes. Use a single fixed seed of 73 and up to 100 boards. The neutral baseline ranks all feasible boards with Beta(2,1) per reader, depth and access cell. Penalize mean plus 0.4 times worst expected target distance, then account for readability, intersections, depth range, topical breadth and concentration using identical constants. Ignore unattempted clues. Evaluate both policies once per date in the same process.

Train 16, 18, 22, 23, 24 December 2026 for sport, screen and affairs coverage across weekdays. Historical rehearsal 7, 9, 26 December is secondary. It includes development days 7 and 9 and cannot establish generalization. Reserve the three official days in full. A final claim of lower mean distance requires a strictly lower value over all nine paired plays. Report both directions per day. Sampling is deterministic given the same dated responses and runtime.
