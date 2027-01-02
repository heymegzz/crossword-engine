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
        + ("Three unseen news days" if formal else "Practice dates only"),
        SANS,
        11,
        MUTE,
    )
    y = para(
        145,
        "One shared 9 x 9 grid has eight answers. Each of three readers should get five or six. I measure how many words each score lies outside that interval. Eight costs two points, just like three.",
    )
    y = section(y + 14, "Evidence before difficulty")
    y = para(
        y,
        "I checked Akashvani reports against the Indian publication day. Rules turn names, events and locations into clues or mask an exact span. I chose traceable edits over free-form generation. Backtracking connects eight stories, then a second pass checks every run.",
    )
    y = para(
        y + 5,
        "Readers rank terms by context, length and confirmed crossings. Everyone sees all headlines and full stories on one beat. Three consecutive misses stop sports, four stop entertainment and six stop current affairs. The readers reset every day.",
    )
    y = section(y + 14, "What five shared grids taught the creator")
    changed = sum(e["initial_choice"] != e["selected"] for e in log)
    pos, neg = log[-1]["after"]["sports_fan/detail/title"]
    y = para(
        y,
        f"I started each reader, evidence depth and access group with two successes and one miss. Sports solved {pos - 2} of {pos + neg - 3} detail clues with only headline access. The new estimate was {pos / (pos + neg):.0%} against a 67% prior. Skipped clues add no evidence.",
    )
    y = para(
        y + 5,
        f"A dynamic program tracked scores and streaks to price early exits. Across five rounds, feedback changed {changed} choices against the starting prior. With at most 120 attempts, I preferred these counts to a neural policy.",
    )
    y = para(
        y + 5,
        f"The three readers hit the range together on {sum(e['metrics']['joint'] for e in log)} of five training dates. I kept the fifth update for this comparison and disabled learning on all later scores.",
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
                f"{m['hits']}/{m['sessions']}",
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
        f"Distance fell on {sum(x < 0 for x in changes)} dates, rose on {sum(x > 0 for x in changes)} and held on {changes.count(0)}. All three readers hit the band on {run['summary']['baseline']['joint']}/3 initial and {run['summary']['adaptive']['joint']}/3 learned grids. "
        + (
            "Three dates limit generalisation."
            if formal
            else "Historical practice only. Final results are pending."
        ),
    )
    y = para(
        y + 6,
        "While accuracy rewards every solve, the difficulty target penalises solving too many. The three dates offer little evidence about how real readers would respond.",
    )
    y = section(y + 15, "Where the simulation falls short")
    y = para(
        y,
        "Text retrieval favours familiar wording. People bring outside knowledge and carry wrong letters forward. My forecast approximates turn order. I would compare real solve times and exits before using it for daily recommendations.",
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
