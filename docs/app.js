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
function players(data) {
    return ('<p class="intro">Each fan reads every headline and full stories on their beat. Five or six correct answers puts a reader in range. Expand a score to see guesses in order, including spoilers.</p>' +
        data
            .map(({ record: r, events }, i) => {
            const cap = [3, 4, 6][i];
            return ("<details><summary>" +
                persona(r.persona) +
                "<small>" +
                cap +
                " consecutive misses to stop</small><strong>" +
                r.words_solved +
                "/8</strong></summary><p>" +
                (r.gave_up ? "Gave up" : "Finished") +
                " after " +
                events.length +
                ' attempts. Support counts confirmed crossing letters.</p><div class="attempts"><b>Turn</b><b>Clue</b><b>Guess</b><b>Misses in a row</b><b>Support</b>' +
                r.attempts
                    .map(({ word, guess }, j) => "<span>" +
                    (j + 1) +
                    "</span><span>" +
                    esc(word) +
                    '</span><strong class="' +
                    (events[j].correct ? "hit" : "miss") +
                    '">' +
                    esc(guess || "Empty") +
                    " " +
                    (events[j].correct ? "✓" : "×") +
                    "</strong><span>" +
                    events[j].streak +
                    "</span><span>" +
                    events[j].support +
                    "</span>")
                    .join("") +
                "</div></details>");
        })
            .join(""));
}
function learn(log, run) {
    const { baseline: base, adaptive: fit } = run.summary;
    const keys = Object.keys(log[0].scores);
    const scores = (v) => v
        .map((n) => '<td><b class="' +
        (n === 5 || n === 6 ? "inrange" : "score") +
        '">' +
        n +
        "</b></td>")
        .join("");
    const title = run.kind === "final" ? "Final evaluation" : "Historical rehearsal";
    const stats = (v) => "<td>" +
        v.distance.toFixed(2) +
        "</td><td>" +
        pct(v.hit_rate) +
        "</td><td>" +
        v.worst +
        "</td><td>" +
        pct(v.give_up_rate) +
        "</td><td>" +
        pct(v.accuracy) +
        "</td>";
    return ('<p class="intro">Every reader aims for five or six. Each miss below five or extra word above six costs one point. A lower mean distance is better.</p><div class="table"><table><caption>Training · five days</caption><thead><tr><th>Round</th>' +
        keys.map((k) => "<th>" + persona(k) + "</th>").join("") +
        "<th>Distance</th></tr></thead><tbody>" +
        log
            .map((e) => "<tr><th>" +
            e.round +
            " · " +
            day(e.news_date).slice(0, -5) +
            "</th>" +
            scores(Object.values(e.scores)) +
            "<td>" +
            e.metrics.distance.toFixed(2) +
            "</td></tr>")
            .join("") +
        "</tbody></table></div><h2>What changed</h2><p>Compare the board chosen by the original creator with the one selected using the feedback available at the start of that round. Board indices start at zero.</p>" +
        log
            .map((e) => "<details><summary>Round " +
            e.round +
            "<small>Initial board " +
            e.initial_choice +
            " → chosen board " +
            e.selected +
            "</small></summary><p>Estimated chance of solving an attempted clue, before and after this round.</p>" +
            e.changes
                .map((c) => '<div class="update"><span>' +
                persona(c.feature) +
                " · " +
                esc(c.feature.split("/").slice(1).join(" / ")) +
                "</span><span>" +
                c.hits +
                "/" +
                (c.hits + c.misses) +
                " correct</span><b>" +
                pct(c.before) +
                " → " +
                pct(c.after) +
                "</b></div>")
                .join("") +
            "</details>")
            .join("") +
        "<h2>" +
        title +
        "</h2><p>Both creators ranked the same boards on each date. The learned creator " +
        (fit.distance < base.distance
            ? "reduced"
            : fit.distance > base.distance
                ? "increased"
                : "matched") +
        " mean distance across nine plays. " +
        (run.kind === "final"
            ? "Three days offer limited evidence."
            : "Two dates also served in development. The official three-day comparison is pending.") +
        '</p><div class="table"><table><thead><tr><th>Policy</th><th>Distance</th><th>In range</th><th>Worst</th><th>Gave up</th><th>Accuracy</th></tr></thead><tbody><tr><th>Initial</th>' +
        stats(base) +
        "</tr><tr><th>Learned</th>" +
        stats(fit) +
        '</tr></tbody></table></div><div class="table"><table><caption>Scores by day · initial → learned</caption><thead><tr><th>Date</th>' +
        keys.map((k) => "<th>" + persona(k) + "</th>").join("") +
        "</tr></thead><tbody>" +
        run.results
            .map((row) => "<tr><th>" +
            day(row.news_date) +
            "</th>" +
            row.baseline.plays
                .map((p, i) => "<td>" +
                p.words_solved +
                " → " +
                row.adaptive.plays[i].words_solved +
                "</td>")
                .join("") +
            "</tr>")
            .join("") +
        '</tbody></table></div><div class="links"><a download href="data/learning.json">Improvement log ↓</a><a download href="data/evaluation.json">Comparison data ↓</a></div>');
}
function method(c) {
    return ('<article><h2>From dispatch to grid</h2><p>Crosspress samples English Akashvani reports published on one day in India. It masks a name or term in a short excerpt. A dictionary supplies some category hints. Each puzzle connects eight different reports by matching letters. Backtracking rejects side contacts and conflicting crossings.</p><h2>What the readers can see</h2><p>The sports, entertainment and current affairs fans get different collections of full text. They rank visible words by context, length and confirmed crossings. Three, four and six consecutive misses respectively end their games. No reader carries memory into another day.</p><h2>How the creator adapts</h2><p>Each attempted clue updates a success estimate for its reader, evidence depth and reading access. The creator estimates the chances of each score, including early stops. It ranks boards by expected distance from five to six, with extra weight on the reader at greatest risk.</p><h2>Where the simulation falls short</h2><p>Matching a phrase can be easier for a computer than recalling a name. These readers lack outside knowledge. The model approximates attempt order, and a day’s coverage may favour one beat. Reports use their original publication dates. Publishers can edit the text later. The archive replays recorded runs. Your entries stay in this browser.</p><h2>Reproduce locally</h2><p>Run <code>python -m crossword train</code> in the installed project to generate five new rounds. The public site serves saved data. See the repository for the paired evaluation protocol.</p><div class="links"><a href="' +
        esc(c.repo) +
        '">Source code ↗</a><a href="data/training-check.txt">Training checks ↗</a><a href="data/source-audit.json">Archive source audit ↗</a><a href="data/learning.json" download>Training log ↓</a>' +
        (c.kind === "final"
            ? '<a href="data/final-sources.json">Final source audit ↗</a><a href="submission.zip" download>Submission files ↓</a>'
            : '<a href="data/demo-check.txt">Rehearsal checks ↗</a>') +
        "</div></article>");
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
            const tab = location.hash.slice(1);
            const page = Object.hasOwn(pages, tab) ? tab : "play";
            const entry = c.puzzles.find((p) => p.id === dropdown.value);
            for (const a of document.querySelectorAll("nav a"))
                a.setAttribute("aria-current", a.hash === "#" + page ? "page" : "false");
            one(".archive").hidden = !["play", "players"].includes(page);
            one(".kicker").textContent = pages[page][0];
            one("h1").textContent = pages[page][1];
            document.title = pages[page][1] + " · Crosspress";
            root.textContent = "Loading…";
            try {
                if (page === "play") {
                    const b = await get(entry.id);
                    if (v === sequence)
                        game(root, b);
                }
                else if (page === "players") {
                    const records = await get("players/" + entry.id);
                    if (v === sequence)
                        root.innerHTML = players(records);
                }
                else if (page === "learning") {
                    const [log, run] = await Promise.all([
                        get("learning"),
                        get("evaluation"),
                    ]);
                    if (v === sequence)
                        root.innerHTML = learn(log, run);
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
        dropdown.onchange = route;
        await route();
    }
    catch {
        failure(root, init);
    }
}
void init();
