import { get, one, escapeText as esc } from "./api.js";
const indices = (w) => Array.from({ length: w.size }, (_, i) => (w.row - 1) * 9 + w.col - 1 + (w.direction === "down" ? 9 : 1) * i);
const num = (w) => parseInt(w.id);
const icon = (path) => '<svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" fill="none" aria-hidden="true"><path d="' +
    path +
    '"/></svg>';
const controls = {
    reset: icon("M3 11a9 9 0 1 1 2 7M3 4v7h7"),
    check: icon("m4 12 5 5L20 6"),
    reveal: icon("M2 12Q12 -3 22 12Q12 27 2 12ZM9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0"),
};
function confirmAction(label, description, go) {
    const modal = one("dialog");
    one("h2", modal).textContent = label + "?";
    one("p", modal).textContent = description;
    one("#cancel").onclick = () => modal.close();
    one("#proceed").textContent = label;
    one("#proceed").onclick = () => {
        modal.close();
        go();
    };
    modal.showModal();
}
export function game(root, b) {
    const words = ["across", "down"].flatMap((dir) => b.entries.filter((w) => w.direction === dir));
    const cells = b.mask.join("").split("");
    const refs = cells.map((_, i) => words.filter((w) => indices(w).includes(i)));
    let active = words[0], pos = indices(active)[0], values = cells.map(() => ""), solution, complete = false;
    let assisted = false;
    const id = "crosspress:v2:" +
        b.id +
        ":" +
        b.date +
        ":" +
        b.entries.map((w) => w.clue).join("|");
    try {
        const stored = JSON.parse(localStorage.getItem(id) ?? "null");
        const saved = stored?.letters;
        if (Array.isArray(saved) &&
            saved.length === 81 &&
            saved.every((x) => typeof x === "string" && /^[A-Z]?$/.test(x))) {
            values = saved;
            assisted = stored.assisted === true;
        }
    }
    catch {
        /* In-memory play also works with storage disabled. */
    }
    const clues = (direction) => '<div class="group"><h2>' +
        direction +
        "<span>" +
        (direction === "across" ? "→" : "↓") +
        "</span></h2>" +
        words
            .filter((w) => w.direction === direction)
            .map((w) => '<button class="clue" id="c' +
            w.id +
            '"><b>' +
            num(w) +
            "</b><span>" +
            esc(w.clue) +
            " <small>(" +
            w.size +
            ")</small></span></button>")
            .join("") +
        "</div>";
    root.innerHTML =
        '<div class="spread"><div class="left"><div class="toolbar"><span class="progress"></span><div>' +
            Object.entries(controls)
                .map(([key, s]) => '<button id="' +
                key +
                '">' +
                s +
                key[0].toUpperCase() +
                key.slice(1) +
                "</button>")
                .join("") +
            '</div></div><div class="board" role="group" aria-label="News crossword">' +
            cells
                .map((cell, i) => cell === "#"
                ? '<div class="block"></div>'
                : '<button class="cell" id="sq' +
                    i +
                    '" tabindex="-1"><small>' +
                    (refs[i].find((w) => indices(w)[0] === i)?.id.slice(0, -1) ?? "") +
                    "</small><strong></strong></button>")
                .join("") +
            '<input aria-label="Type letters for selected clue" autocomplete="off" autocorrect="off" autocapitalize="characters" spellcheck="false" tabindex="-1"></div><div class="strip"><button aria-label="Previous clue">‹</button><div></div><button aria-label="Next clue">›</button></div><p role="status" id="status"></p></div><div class="clues">' +
            clues("across") +
            clues("down") +
            '</div></div><div id="sources"></div>';
    const $ = (q) => one(q, root);
    const input = one(".board input", root);
    const blank = (w) => indices(w).find((i) => !values[i]);
    const say = (s) => {
        $("#status").textContent = s;
    };
    const buttons = refs.map((r, i) => (r.length ? $("#sq" + i) : null));
    function draw() {
        const path = indices(active);
        buttons.forEach((btn, i) => {
            if (!btn)
                return;
            btn.classList.toggle("chosen", pos === i);
            btn.classList.toggle("band", path.includes(i));
            btn.classList.toggle("shown", assisted && complete);
            btn.tabIndex = pos === i ? 0 : -1;
            btn.setAttribute("aria-label", "Row " +
                (1 + Math.floor(i / 9)) +
                ", column " +
                ((i % 9) + 1) +
                ", " +
                (values[i] || "blank") +
                ", " +
                refs[i].map((w) => w.id).join(" and ") +
                (assisted
                    ? ", revealed"
                    : btn.classList.contains("wrong")
                        ? ", incorrect"
                        : btn.classList.contains("right")
                            ? ", correct"
                            : ""));
            one("strong", btn).textContent = values[i];
        });
        for (const w of words) {
            const clue = $("#c" + w.id);
            const path = indices(w);
            const status = path.some((i) => buttons[i]?.classList.contains("wrong"))
                ? "incorrect"
                : path.every((i) => buttons[i]?.classList.contains("right"))
                    ? assisted
                        ? "revealed"
                        : "correct"
                    : blank(w) === undefined
                        ? "filled"
                        : "partial";
            clue.dataset.state = status;
            clue.setAttribute("aria-label", w.id + " " + w.clue + ", " + w.size + " letters, " + status);
            clue.setAttribute("aria-pressed", String(active === w));
        }
        $(".strip div").innerHTML =
            "<b>" + active.id + "</b> " + esc(active.clue) + " (" + active.size + ")";
        $(".progress").textContent =
            words.filter((w) => blank(w) === undefined).length + " / 8 filled";
        input.setAttribute("aria-label", active.id + " " + active.clue);
    }
    function focusGrid() {
        if (matchMedia("(pointer:coarse)").matches)
            input.focus({ preventScroll: true });
        else
            buttons[pos]?.focus({ preventScroll: true });
    }
    function select(w, i = blank(w) ?? indices(w)[0]) {
        active = w;
        pos = i;
        draw();
        focusGrid();
    }
    function cycle(step, skip = false) {
        for (let n = 1; n <= words.length; n++) {
            const w = words[(words.indexOf(active) + step * n + words.length) % words.length];
            if (!skip || blank(w) !== undefined) {
                select(w);
                break;
            }
        }
    }
    function pick(i) {
        const available = refs[i];
        const other = available.find((w) => w !== active);
        select(i === pos && other
            ? other
            : available.includes(active)
                ? active
                : available[0], i);
    }
    buttons.forEach((btn, i) => {
        if (btn)
            btn.onclick = () => pick(i);
    });
    for (const w of words)
        $("#c" + w.id).onclick = () => select(w);
    $(".strip button").onclick = () => cycle(-1);
    $(".strip button:last-child").onclick = () => cycle(1);
    function persist() {
        try {
            localStorage.setItem(id, JSON.stringify({ letters: values, assisted }));
        }
        catch {
            /* Private mode. */
        }
    }
    function save() {
        revision++;
        persist();
        for (const btn of buttons)
            btn?.classList.remove("wrong", "right", "shown");
        $("#sources").replaceChildren();
        say("");
        complete = false;
        draw();
    }
    function put(letter) {
        if (complete && assisted)
            return;
        values[pos] = letter;
        const path = indices(active);
        const next = complete
            ? path[path.indexOf(pos) + 1]
            : path.slice(path.indexOf(pos) + 1).find((k) => !values[k]);
        if (next !== undefined)
            pos = next;
        else if (blank(active) !== undefined)
            pos = blank(active);
        else
            cycle(1, !complete);
        save();
        focusGrid();
        if (buttons.every((btn, i) => !btn || values[i]))
            void verify(false);
    }
    function key(e) {
        if (e.altKey || e.ctrlKey || e.metaKey)
            return;
        const k = e.key;
        if (/^[a-z]$/i.test(k)) {
            e.preventDefault();
            put(k.toUpperCase());
            return;
        }
        if (k === "Backspace" || k === "Delete") {
            e.preventDefault();
            if (complete && assisted)
                return;
            const path = indices(active);
            if (!values[pos] && k === "Backspace")
                pos = path[Math.max(0, path.indexOf(pos) - 1)];
            values[pos] = "";
            save();
            focusGrid();
            return;
        }
        if (k === " " || k === "Enter") {
            e.preventDefault();
            pick(pos);
            return;
        }
        if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(k))
            return;
        e.preventDefault();
        const horizontal = ["ArrowLeft", "ArrowRight"].includes(k);
        const step = (horizontal ? 1 : 9) * (["ArrowLeft", "ArrowUp"].includes(k) ? -1 : 1);
        const dir = horizontal ? "across" : "down";
        const switchTo = refs[pos].find((w) => w.direction === dir);
        if (switchTo && switchTo !== active) {
            select(switchTo, pos);
            return;
        }
        for (let i = pos + step; i >= 0 &&
            i < 81 &&
            (!horizontal || Math.floor(i / 9) === Math.floor(pos / 9)); i += step) {
            if (refs[i].length) {
                select(refs[i].find((w) => w.direction === dir) ?? refs[i][0], i);
                break;
            }
        }
    }
    $(".board").onkeydown = key;
    input.onbeforeinput = (e) => {
        if (e.inputType === "deleteContentBackward" ||
            e.inputType === "deleteContentForward") {
            e.preventDefault();
            key(new KeyboardEvent("keydown", {
                key: e.inputType.endsWith("Backward") ? "Backspace" : "Delete",
            }));
        }
    };
    input.oninput = () => {
        const letters = input.value.toUpperCase().replace(/[^A-Z]/g, "");
        input.value = "";
        for (const l of letters.slice(0, 9))
            put(l);
    };
    let revision = 0;
    async function verify(reveal) {
        const attempt = ++revision;
        say("Checking…");
        try {
            solution ??= await get("answers/" + b.id);
            if (attempt !== revision || !root.contains(input))
                return;
            const answer = solution.grid.join("");
            if (answer.length !== 81 ||
                words.some((w) => indices(w).some((i) => !/[A-Z]/.test(answer[i])) ||
                    !solution?.words.some((a) => a.id === w.id &&
                        a.clue === w.clue &&
                        a.source.url.startsWith("https://"))))
                throw Error("Stale solution");
            let wrong = 0, empty = 0;
            buttons.forEach((btn, i) => {
                if (!btn)
                    return;
                if (reveal)
                    values[i] = answer[i];
                const ok = answer[i] === values[i];
                btn.classList.toggle("wrong", !!values[i] && !ok);
                btn.classList.toggle("right", ok);
                if (!values[i])
                    empty++;
                else if (!ok)
                    wrong++;
            });
            complete = !wrong && !empty;
            assisted ||= reveal;
            persist();
            draw();
            if (complete) {
                say(assisted
                    ? "Solution revealed. Read the stories below."
                    : "Solved! All eight words are correct.");
                $("#sources").innerHTML =
                    "<h2>From the news desk</h2>" +
                        solution.words
                            .map((w) => '<a target="_blank" rel="noopener noreferrer" href="' +
                            esc(w.source.url) +
                            '">' +
                            w.id +
                            " · " +
                            esc(w.source.title) +
                            " ↗</a>")
                            .join("");
            }
            else
                say(buttons.filter(Boolean).length -
                    empty -
                    wrong +
                    " correct · " +
                    wrong +
                    " incorrect · " +
                    empty +
                    " blank");
        }
        catch {
            if (attempt !== revision || !root.contains(input))
                return;
            say("Check unavailable. Try again.");
        }
    }
    $("#check").onclick = () => void verify(false);
    $("#reveal").onclick = () => confirmAction("Reveal answers", "Fill every square and show the original reports.", () => void verify(true));
    $("#reset").onclick = () => confirmAction("Reset puzzle", "Clear your entries for this date.", () => {
        revision++;
        assisted = false;
        values.fill("");
        select(words[0]);
        save();
    });
    draw();
    if (assisted)
        void verify(true);
    else if (buttons.every((btn, i) => !btn || values[i]))
        void verify(false);
}
