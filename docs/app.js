import { one, get, pct, persona, day, escapeText as esc, failure, } from "./api.js";
import { game } from "./play.js";
const root = one("#screen");
const dropdown = one("select");
const pages = {
    play: ["The daily grid", "News crossword"],
    players: ["Recorded gameplay", "Three readers, one grid"],
    learning: ["Experiment log", "Learning to set the difficulty"],
    method: ["Field notes", "How it works"],
};
let sequence = 0;
function players(data, board) {
    root.innerHTML =
        '<p class="intro">Recorded turns from ' +
            day(board.date) +
            ". Every reader sees every headline. Only stories on a reader’s beat open in full. Choose a score to see the guesses. Spoilers ahead.</p>" +
            data
                .map(({ record: r, limit, events }) => {
                const score = r.words_solved;
                return `<details><summary>${persona(r.persona)}<small>${score < 5 ? "Below target" : score > 6 ? "Above target" : "In range"} · ${r.gave_up ? "Stopped early" : "Finished"}</small><strong>${score}/8</strong></summary>
<p>Full reports on ${r.persona.startsWith("current") ? "politics, business and technology" : persona(r.persona).toLowerCase()}. Headlines only elsewhere. Stops at ${limit} consecutive misses. ${r.gave_up ? "Gave up" : "Completed play"} after ${events.length} turns.</p>
<div class="turns" aria-live="polite"></div><div class="transport"><button class="prev">Previous</button><span></span><button class="next">Next turn</button></div>
<details><summary>All attempts</summary><ol>${r.attempts.map((a, j) => `<li>${esc(a.word)} · ${esc(a.guess || "No guess")} · ${events[j].correct ? "Correct" : "Miss"} · ${events[j].full ? "Full story" : "Headline only"} · ${events[j].support} crossing letters</li>`).join("")}</ol></details></details>`;
            })
                .join("");
    root.querySelectorAll(":scope > details").forEach((el, i) => {
        let cursor = 0;
        const { record: r, events } = data[i];
        const prev = one(".prev", el), next = one(".next", el);
        function render() {
            const at = r.attempts[cursor], t = events[cursor];
            const entry = board.entries.find((w) => w.id === at.word);
            one(".turns", el).innerHTML =
                `<div class="kicker">${esc(at.word)} · ${t.full ? "Full story" : "Headline only"} · ${esc(entry.topic.replaceAll("_", " "))}</div><h3>${esc(entry.clue)}</h3><strong class="${t.correct ? "hit" : "miss"}">${esc(at.guess || "Empty guess")} · ${t.correct ? "Correct" : "Miss"}</strong><div>${t.support} confirmed crossing ${t.support === 1 ? "letter" : "letters"} · ${t.streak} consecutive misses</div>`;
            one(".transport span", el).textContent =
                cursor + 1 + " / " + events.length;
            prev.disabled = cursor === 0;
            next.disabled = cursor === events.length - 1;
        }
        prev.onclick = () => {
            cursor--;
            render();
        };
        next.onclick = () => {
            cursor++;
            render();
        };
        render();
    });
}
function learn(log, run) {
    const { baseline: first, adaptive: last } = run.summary;
    const keys = Object.keys(log[0].scores);
    const colors = ["#ad3a0b", "#155864", "#693a79"];
    const shapes = ["●", "■", "▲"];
    const names = keys.map(persona);
    const following = (e) => {
        const n = e.following;
        if (!n) {
            const total = run.results.filter((x) => x.baseline.selected !== x.adaptive.selected).length;
            return ("After five updates, the saved policy changed " +
                total +
                " of " +
                run.results.length +
                " choices against the prior. This compares all five updates together.");
        }
        const retained = Object.values(n.after_words).filter((x) => Object.values(n.before_words).includes(x)).length;
        return ((n.changed
            ? "The feedback changed the next grid. " +
                (8 - retained) +
                " answers were replaced."
            : "The estimates changed, but the next grid stayed the same.") +
            " The selected grid scored " +
            n.measured_scores.join(" / ") +
            " for sports, entertainment and current affairs.");
    };
    const comparison = (a, b) => a === b ? "held steady" : a > b ? "fell" : "rose";
    const rows = [
        ["Mean distance", first.distance.toFixed(2), last.distance.toFixed(2)],
        [
            "Readers in range",
            first.hits + "/" + first.sessions,
            last.hits + "/" + last.sessions,
        ],
        [
            "All three in range",
            first.joint + "/" + first.puzzles,
            last.joint + "/" + last.puzzles,
        ],
        ["Largest miss", String(first.worst), String(last.worst)],
        [
            "Mean score spread",
            first.mean_spread.toFixed(2),
            last.mean_spread.toFixed(2),
        ],
        [
            "Gave up",
            first.abandoned + "/" + first.sessions,
            last.abandoned + "/" + last.sessions,
        ],
        [
            "Words correct",
            first.correct + "/" + first.attempts,
            last.correct + "/" + last.attempts,
        ],
        ["Empty guesses", String(first.abstentions), String(last.abstentions)],
    ];
    root.innerHTML = `<div class="study"><div><p class="intro">Aim for five or six solves per reader. A score of eight overshoots by two. Choose a round to trace the feedback.</p>
<div class="legend">${names.map((name, j) => `<span style="color:${colors[j]}">${shapes[j]} ${name}</span>`).join("")}</div>
<div class="plot" aria-label="Scores out of eight, shaded target from five to six">
${Array.from({ length: 9 }, (_, j) => `<span class="tick" style="bottom:${j * 12.5}%">${j}</span>`).join("")}
${log.map((e, i) => `<button aria-label="Round ${e.round}, ${keys.map((k) => persona(k) + " " + e.scores[k]).join(", ")}" data-i="${i}">${keys.map((k, j) => `<span class="dot" style="bottom:${e.scores[k] * 12.5}%;left:${50 + 24 * (j - 1)}%;color:${colors[j]}">${shapes[j]}</span>`).join("")}<span class="roundnum">R${e.round}</span></button>`).join("")}</div>
<div class="figcaption">Round · target shaded · 0–8 words</div>
<details><summary>Exact training scores</summary><div class="table"><table><thead><tr><th>Round</th>${names.map((n) => "<th>" + n + "</th>").join("")}</tr></thead><tbody>${log.map((e) => `<tr><th>${e.round}</th>${keys.map((k) => "<td>" + e.scores[k] + "</td>").join("")}</tr>`).join("")}</tbody></table></div></details></div>
<div id="insight" aria-live="polite"></div></div>
<h2>${run.kind === "final" ? "Final evaluation" : "Historical rehearsal"}</h2>
<div class="study"><div><p>Both policies choose from the same grids on each date. Mean distance ${comparison(first.distance, last.distance)}. Lower is closer to the five-to-six target. Joint hits ${comparison(first.joint, last.joint)}. A better target score can coincide with a wider gap between readers. Three dates give a limited comparison.</p>
<table><thead><tr><th>Measure</th><th>Initial</th><th>Learned</th></tr></thead><tbody>${rows.map(([k, a, b]) => `<tr><th>${k}</th><td>${a}</td><td>${b}</td></tr>`).join("")}</tbody></table></div>
<div><p>${run.kind === "final" ? "Held-out scores" : "Practice dates · official evaluation pending"}. Each pair shows initial → learned.</p><table><thead><tr><th>Day</th>${names.map((n) => "<th>" + n + "</th>").join("")}</tr></thead><tbody>
${run.results.map((r) => `<tr><th>${day(r.news_date).slice(0, -5)}</th>${r.baseline.plays.map((a, i) => `<td>${a.words_solved} → ${r.adaptive.plays[i].words_solved}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>
<div class="links"><a href="data/learning.json" download>Five updates ↓</a><a href="data/evaluation.json" download>Both policies ↓</a></div>`;
    const tabs = root.querySelectorAll(".plot button");
    function inspect(i) {
        const e = log[i], n = e.following;
        tabs.forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
        const ex = e.explanation.reduce((lead, obs) => {
            const shift = (key) => {
                const c = e.changes.find((x) => x.feature === key);
                return Math.abs(c.before - c.after);
            };
            return shift(obs.feature) > shift(lead.feature) ? obs : lead;
        });
        const change = e.changes.find((c) => c.feature === ex.feature);
        one("#insight").innerHTML =
            `<div class="kicker">Round ${e.round} · ${day(e.news_date)}</div><h2>${keys.map((k) => e.scores[k]).join(" / ")} solved</h2>
<p><b>${persona(ex.persona)}</b> · ${esc(ex.observation)} </p><p>Estimated success for ${esc(ex.feature.split("/").slice(1).join(" / "))} clues <strong>${esc(ex.estimate)}</strong>. ${esc(ex.interpretation)}</p>
<p><b>Next selection</b> · ${following(e)} ${n ? "These scores reflect the whole grid and all prior feedback." : ""}</p>
<details class="try"><summary>Try another guess</summary><p>What if this reader tried another clue in the same group? This calculation runs in your browser. The recorded results stay fixed.</p><div class="transport"><button>Hit</button><button>Miss</button><button>Clear</button></div><output aria-live="polite"></output></details><details><summary>Estimates &amp; board IDs</summary><p>Initial policy #${e.initial_choice} · actual #${e.selected}. ${n ? "Next round with the previous and updated estimates: #" + n.previous_index + " → #" + n.chosen + ". Cost saved: " + n.cost_difference.toFixed(6) + "." : "Evaluation uses the saved fifth update."}</p>
${e.changes.map((c) => `<div class="change">${persona(c.feature.split("/")[0])} · ${esc(c.feature.split("/").slice(1).join(" / "))}<br>${c.hits}/${c.hits + c.misses} correct · ${pct(c.before)} → ${pct(c.after)}</div>`).join("")}</details>`;
        const [positive, negative] = e.after[change.feature];
        let hits = 0, misses = 0;
        const refresh = () => {
            one(".try output").textContent =
                "Extra hits " +
                    hits +
                    " · misses " +
                    misses +
                    " · estimate " +
                    pct((positive + hits) / (positive + negative + hits + misses));
        };
        const [hit, miss, reset] = document.querySelectorAll(".try button");
        hit.onclick = () => {
            hits++;
            refresh();
        };
        miss.onclick = () => {
            misses++;
            refresh();
        };
        reset.onclick = () => {
            hits = misses = 0;
            refresh();
        };
        refresh();
    }
    tabs.forEach((b, i) => (b.onclick = () => inspect(i)));
    inspect(0);
}
function method(c) {
    const repo = esc(c.repo);
    return `<article><p class="intro">The grid comes from one day of English Akashvani reports. A local Python run sets and scores the puzzle. This static archive serves the recorded results. Your entries stay in this browser.</p>
<ol class="loop">${["Daily news", "Candidate extraction", "Grounded clues", "Connected grid", "Restricted views", "Reader attempts", "Independent scoring", "Creator update", "Next round ↺"].map((s) => "<li>" + s + "</li>").join("")}</ol>
<p>Scores feed the creator. Readers start fresh. After round five, the creator stops learning too.</p>
<h2>From dispatch to clue</h2><p>The publisher’s clock determines the edition in India. Each answer needs a traceable span. Grammar rules turn some spans into relationships, events or locations. Others retain a blank. Eight different stories supply eight entries. Backtracking connects them and rejects stray words.</p>
<h2>Who knows the answer?</h2><p>Readers see clue text, lengths, every headline and their own beat’s reports. They rank words using context and confirmed crossings. A separate scorer checks guesses. A hit clears the streak. An empty guess counts as a miss. Sports stops after three consecutive misses, entertainment after four, current affairs after six.</p>
<h2>How the grid changes</h2><p>Start each reader, clue depth and access combination with two successes and one miss. Add one count per attempt. A clue left unseen after giving up contributes nothing. That’s a Beta–Bernoulli estimate, with mean (2 + hits) / (3 + attempts).</p>
<p>Each projected solve moves the score up one and clears the miss streak. A miss advances the streak. Dynamic programming sums probabilities of paths with the same score and streak. Stopped paths keep their final score. The creator prefers small expected distance from five or six, adding 40% of the worst reader’s expected distance plus editorial adjustments.</p>
<h2>What the comparison tests</h2><p>On each date, both policies rank the same grids. The initial creator has only the prior. The second has five rounds of feedback. Both use the same reader code and recent-answer list. ${c.kind === "final" ? "The final results use reserved dates." : "The current comparison is a historical rehearsal."}</p>
<p>Readers can match text better than humans yet miss obvious synonyms. The forecast approximates turn order and treats clues as independent. Entertainment coverage varies. Three editions and one publisher limit generalisation. A date check cannot reconstruct an earlier edit.</p>
<h2>Inspect the evidence</h2><p>Run <code>python -m crossword demo</code> locally for a separate historical experiment. Use the archived records for the exact measured run.</p>
<div class="links"><a href="${repo}">Repository ↗</a><a href="${repo}/tree/main/crossword">Engine ↗</a><a href="${repo}/blob/main/docs/results.md">Rehearsal notes ↗</a><a href="diagnostics/tally.json">Historical counts ↗</a><a href="diagnostics/sensitivity.json">Ablations ↗</a><a href="${repo}/blob/main/docs/protocol.md">Experiment protocol ↓</a><a href="data/training-check.txt">Training checks ↗</a><a href="data/source-audit.json">Rehearsal source audit ↗</a><a href="data/learning.json" download>Training log ↓</a><a href="data/evaluation.json" download>Paired results ↓</a><a href="data/${c.kind === "final" ? "final" : "demo"}-check.txt">Comparison checks ↗</a>${c.kind === "final" ? '<a href="data/final-sources.json">Final source audit ↗</a><a href="submission.zip" download>Puzzle archive ↓</a>' : '<a href="data/paired-sources.json">Both arms ↗</a><a href="data/baseline.json" download>Initial grids ↓</a>'}</div></article>`;
}
async function init() {
    try {
        const c = await get("index");
        if (!c.puzzles?.length || !c.repo.startsWith("https://github.com/"))
            throw Error("Missing archive");
        const repo = one(".repo");
        repo.hidden = false;
        repo.href = c.repo;
        dropdown.innerHTML = c.puzzles
            .map((p) => '<option value="' +
            p.id +
            '">' +
            day(p.date) +
            " · " +
            p.kind +
            "</option>")
            .join("");
        async function route() {
            const v = ++sequence;
            one("dialog").close();
            const tab = location.hash.slice(1);
            const page = Object.hasOwn(pages, tab) ? tab : "play";
            const entry = c.puzzles.find((p) => p.id === dropdown.value);
            for (const a of document.querySelectorAll("nav a"))
                a.setAttribute("aria-current", a.hash === "#" + page ? "page" : "false");
            one(".archive").hidden = !["play", "players"].includes(page);
            one(".kicker").textContent = pages[page][0];
            one(".pitch").hidden = page !== "play";
            one("h1").textContent = pages[page][1];
            document.title = pages[page][1] + " · Crosspress";
            root.textContent = "Loading…";
            try {
                if (page === "play") {
                    const b = await get(entry.id);
                    if (b.id !== entry.id ||
                        b.date !== entry.date ||
                        b.mask.length !== 9 ||
                        b.entries.length !== 8)
                        throw Error("Edition mismatch");
                    if (v === sequence)
                        game(root, b);
                }
                else if (page === "players") {
                    const [records, board] = await Promise.all([
                        get("players/" + entry.id),
                        get(entry.id),
                    ]);
                    if (board.id !== entry.id || records.length !== 3)
                        throw Error("Inconsistent play record");
                    if (v === sequence)
                        players(records, board);
                }
                else if (page === "learning") {
                    const [log, run] = await Promise.all([
                        get("learning"),
                        get("evaluation"),
                    ]);
                    if (log.length !== 5 ||
                        run.kind !== c.kind ||
                        run.id !== c.test ||
                        log.some((r) => r.run_id !== c.training))
                        throw Error("Archive changed");
                    if (v === sequence)
                        learn(log, run);
                }
                else
                    root.innerHTML = method(c);
            }
            catch {
                if (v === sequence)
                    failure(root, route);
            }
        }
        window.onhashchange = route;
        dropdown.onchange = () => {
            sessionStorageSafe(dropdown.value);
            void route();
        };
        function sessionStorageSafe(value) {
            try {
                sessionStorage.setItem("edition:" + c.puzzles[0].id, value);
            }
            catch {
                return;
            }
        }
        try {
            const last = sessionStorage.getItem("edition:" + c.puzzles[0].id);
            if (c.puzzles.some((e) => e.id === last))
                dropdown.value = last;
        }
        catch {
            /* Storage optional */
        }
        await route();
    }
    catch {
        failure(root, init);
    }
}
void init();
