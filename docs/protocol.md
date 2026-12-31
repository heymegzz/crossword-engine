# Experimental contract

Use the four-page brief and supplied checker vocabulary. A day means original publication in IST. Treat official dispatches as news. Use a bounded independent daily edition for both agents. All three read every headline, and the entire available text only in their own beat. Follow the sample's single attempt per clue. Scorer confirms hits and supplies only confirmed crossing letters. A miss at the limit on the last clue still triggers abandonment.

|Requirement|Implementation|Test or evidence|Initial status|
|---|---|---|---|
|Daily dated news, factual clues|news, candidates|source audit|pending|
|9×9, eight connected entries|grid|reconstruction, original checker|pending|
|Three fixed restricted personas|reader, scorer|isolation and streak tests|pending|
|Five autonomous updates|experiment, policy|checkpoint chain and log|pending|
|Three unseen days including yesterday|evaluate|date guard and paired runs|reserved|
|Code, files, log and one page|release|official output and page inspection|pending|

Reserve 31 Dec 2026, 1 Jan and 2 Jan 2027 for submission on 3 Jan IST. If submission moves, use its three preceding days subject to disjointness. Compare initial and fifth checkpoint on identical candidate boards per day, deterministic order and identical reader. Primary outcome is mean distance to [5,6] across all nine plays. Report each pair, hits, worst distance and abandonment even on regression. No feedback from these dates enters fitting. Use disjoint historical dates for a rehearsal. No choosing among seeds or replacing a sparse day after seeing scores.

## Locked before training

Use the first API page (up to 100 posts from the specified categories in local date order), English filter, timestamp reconciliation and deduplication. Dispatch coverage is sampled. Categories are inferred from the headline and feed. Keep publication timestamps and content hashes. Use a single fixed seed of 73 and up to 100 boards. The neutral baseline ranks all feasible boards with Beta(2,1) per reader, depth and access cell. Penalize mean plus 0.4 times worst expected target distance, then account for readability, intersections, depth range, topical breadth and concentration using identical constants. Ignore unattempted clues. Evaluate both policies once per date in the same process.

Train 16, 18, 22, 23, 24 December 2026 for sport, screen and affairs coverage across weekdays. Historical rehearsal 7, 9, 26 December is secondary. It includes development days 7 and 9 and cannot establish generalization. Reserve the three official days in full. A final claim of lower mean distance requires a strictly lower value over all nine paired plays. Report both directions per day. Sampling is deterministic given the same dated responses and runtime.
