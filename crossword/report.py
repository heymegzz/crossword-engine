"""Regenerate a one-page PDF and the corresponding editable Markdown."""

from datetime import date
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from .publish import REPO

SITE = REPO.replace("github.com/", "").replace(
    "/crossword-engine", ".github.io/crossword-engine/"
)
INK = "#19212A"
RUST = "#A3370C"
MUTE = "#445362"
MONO = "Courier-Bold"
SANS = "Helvetica"
BOLD = "Helvetica-Bold"
SERIF = "Times-Bold"


def finding(run: dict) -> str:
    a, b = run["summary"]["baseline"], run["summary"]["adaptive"]
    verb = (
        "fell"
        if b["distance"] < a["distance"]
        else "rose"
        if b["distance"] > a["distance"]
        else "held steady"
    )
    return f"Mean distance {verb} from {a['distance']:.2f} to {b['distance']:.2f}. Target hits went from {round(9 * a['hit_rate'])}/9 to {round(9 * b['hit_rate'])}/9."


def report(out: Path, name: str, log: list[dict], run: dict) -> Path:
    formal = run["kind"] == "final"
    label = "Final evaluation" if formal else "Historical rehearsal"
    out.mkdir(exist_ok=True, parents=True)
    pdf = out / (
        "-".join(name.split()) + "-Crossword-Report.pdf"
        if formal
        else "Crosspress-Rehearsal.pdf"
    )
    c = Canvas(str(pdf), pagesize=A4)
    c.setTitle("Crosspress | " + label)
    c.setAuthor(name)
    width, height = A4
    margin = 38
    end = width - margin
    source = ["# Crosspress", name + " · " + label, REPO, SITE]

    def put(
        x: float, y: float, s: str, font: str = SANS, size: float = 10, color: str = INK
    ) -> None:
        if x + c.stringWidth(s, font, size) > end + 1 or y > height - 32:
            raise ValueError("Text exceeds page: " + s)
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, height - y, s)

    def rule(y: float) -> None:
        c.setStrokeColor(HexColor("#C6C9C8"))
        c.line(margin, height - y, end, height - y)

    def para(y: float, s: str) -> float:
        source.append(s)
        for line in simpleSplit(s, SANS, 10.7, end - margin - 2):
            put(margin, y, line, SANS, 10.7)
            y += 14.1
        return y

    def section(y: float, s: str) -> float:
        source.append("## " + s)
        put(margin, y, s, SERIF, 17)
        return y + 19

    def link(x: float, s: str, url: str) -> None:
        put(x, 806, s, BOLD, 10, RUST)
        c.linkURL(
            url,
            (x, height - 810, x + c.stringWidth(s, BOLD, 10), height - 794),
            relative=0,
        )

    c.setFillColor(HexColor("#FA6B2B"))
    c.rect(margin, height - 42, 12, 12, fill=1, stroke=0)
    put(margin + 19, 41, "CROSSPRESS     /     NEWS CROSSWORDS", MONO, 10)
    put(402, 41, label.upper(), MONO, 9.7, RUST)
    rule(55)
    put(margin, 94, "Why eight solves can be too easy", SERIF, 31)
    put(
        margin,
        116,
        name
        + "    /    AI Engineering    /    "
        + ("Three unseen news days" if formal else "Development results only"),
        SANS,
        11,
        MUTE,
    )
    y = para(
        145,
        "I wanted each reader to solve five or six of eight clues. I scored a play by its distance to that interval. An eight costs two points, just like a three. This makes excessive ease measurable even if everyone finishes.",
    )
    y = section(y + 16, "One edition, three restricted readers")
    y = para(
        y,
        "I verified publication times against Indian local dates in Akashvani News. I masked a term in a short source passage and searched for eight distinct stories that could cross in a 9 × 9 grid. A second scan rebuilt every run. I chose extractive clues over a generative model so I could trace each blank to an exact passage.",
    )
    y = para(
        y + 5,
        "Each fan reads all headlines and full reports on one beat. The reader matches nearby words and filters by length and confirmed letters. Three consecutive misses stop sports, four stop entertainment and six stop current affairs. Each new puzzle starts with an empty memory.",
    )
    y = section(y + 15, "What five rounds changed")
    changed = sum(e["initial_choice"] != e["selected"] for e in log)
    pos, neg = log[-1]["after"]["sports_fan/detail/title"]
    y = para(
        y,
        f"I started each reader and clue category with two successes and one miss as prior counts. The sports reader missed {neg - 1} of {pos + neg - 3} attempted body-only answers outside sports. Its estimated success there fell from 67% to {pos / (pos + neg):.0%}. I excluded skipped clues because stopping gives no evidence about the next answer.",
    )
    y = para(
        y + 5,
        f"I propagated score and miss streak probabilities for each board, penalising both average and worst-reader risk. Feedback changed the selected board in {changed} of five rounds. A larger model would have had at most 120 observed attempts to fit. All three readers reached the band in rounds four and five."
        if all(e["metrics"]["distance"] == 0 for e in log[-2:])
        else f"Feedback changed the selected board in {changed} rounds. I used a small model because there were at most 120 attempts.",
    )
    y = section(y + 15, "Paired comparison on three dates")
    y += 14
    rows = [
        ["Creator", "In range", "Mean distance", "Worst miss*", "Gave up", "Accuracy"]
    ]
    for key, title in (("baseline", "Initial"), ("adaptive", "Learned")):
        m = run["summary"][key]
        rows.append(
            [
                title,
                f"{round(9 * m['hit_rate'])}/9",
                f"{m['distance']:.2f}",
                str(m["worst"]),
                f"{m['give_up_rate']:.0%}",
                f"{m['accuracy']:.1%}",
            ]
        )
    for i, row in enumerate(rows):
        c.setFillColor(HexColor([INK, "#F2F1EB", "#FFE3CD"][i]))
        c.rect(margin, height - y - 7, end - margin, 25, fill=1, stroke=0)
        for x, part in zip([47, 144, 220, 324, 411, 487], row, strict=True):
            put(
                x,
                y,
                part,
                BOLD if not i or i == 2 else SANS,
                10,
                "#FFFFFF" if not i else INK,
            )
        source.append("| " + " | ".join(row) + " |")
        if not i:
            source.append("|" + "---|" * 6)
        y += 25
    put(
        margin,
        y - 4,
        "* Largest distance from the target. Accuracy counts attempted words. Lower distance is better.",
        SANS,
        9.2,
        MUTE,
    )
    y += 21
    dates = ", ".join(date.fromisoformat(d).strftime("%d %b") for d in run["dates"])
    y = para(
        y,
        f"Both policies used identical candidate boards and readers on {dates}. "
        + finding(run),
    )
    rows2 = run["results"]
    changes = [
        r["adaptive"]["metrics"]["distance"] - r["baseline"]["metrics"]["distance"]
        for r in rows2
    ]
    y = para(
        y + 5,
        f"Mean distance fell on {sum(x < 0 for x in changes)} dates, rose on {sum(x > 0 for x in changes)} and stayed flat on {changes.count(0)}. "
        + (
            "Three days give limited evidence about future dates."
            if formal
            else "Two dates also informed development. The official comparison is pending."
        ),
    )
    if not formal:
        y = para(
            y + 5,
            "On 26 December, the sports and entertainment readers went from eight to six. The current affairs reader went from seven to eight. That regression explains why the worst miss stayed at two.",
        )
    y = section(y + 15, "Where the simulation falls short")
    y = para(
        y,
        "These readers match phrases exactly but lack human background knowledge. Their confirmed letters are reliable. People can carry wrong guesses forward. I would test the same difficulty target with human solve times and voluntary exits before applying it to a daily feed.",
    )
    if y > 788:
        raise ValueError(f"Page too long: {y}")
    rule(785)
    put(margin, 806, "Crosspress     /     " + name, BOLD, 10)
    link(369, "Play the grid", SITE)
    link(467, "Code and logs", REPO)
    c.showPage()
    c.save()
    pdf.with_suffix(".md").write_text(
        "\n\n".join(source).replace("|\n\n|", "|\n|") + "\n", encoding="utf8"
    )
    return pdf
