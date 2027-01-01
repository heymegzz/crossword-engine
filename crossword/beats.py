"""Conservative reading permissions inferred from the event, not the speaker."""

import re

SPORT = "sports"
ART = "entertainment"
NEWS = "current_affairs"
OTHER = "other"
TOPICS = (SPORT, ART, NEWS, OTHER)
# Akashvani WP category IDs, verified by slug. Geography never unlocks text.
SECTIONS = {
    11: "sports",
    384: "entertainment",
    9: "drama",
    10: "documentaries",
    39: "business",
    12: "science-and-technologies",
    388: "elections",
    43: "health",
    382: "miscellaneous",
    33: "international",
    37: "regional-news",
    41706: "national",
}
PRIORITY = {11: SPORT, 384: ART, 9: ART, 10: ART, 39: NEWS, 388: NEWS, 43: OTHER}
PATTERNS = {
    SPORT: r"cricket|t20i?|wickets?|odi|ipl|bcci|football|hockey|badminton|tennis|chess|kabaddi|khelo|archery|athletics|rugby|golf|wrestling|squash|weightlifting|olympic\w*|paralympic\w*|boxing|tournaments?|championships?|athletes?|sports?|goalscorer|medals?|world cup|grand prix|ballon d.or|grandmaster|asian games",
    ART: r"films?|cinema\w*|actors?|singers?|filmmakers?|concerts?|actress\w*|celebrity|celebrities|bollywood|hollywood|music(?:al|ians?)?|theatre|orchestra|tunes|raga|album|drama|musicals?|oscars?|grammys?|songs?|iffi|comedians?|dancers?|dance|documentar(?:ies|y)|screenings?|movies?|box office|pop star|superstar|rapper|performing arts",
    NEWS: r"politic\w*|polls?|election\w*|electoral|constituenc\w*|parliament\w*|mp[s]?|cabinet|bills?|legislat\w*|amendments?|democracy|budget\w*|ministr\w*|minister|president|governor|pm|cm|diploma(?:ts?|tic)|bilateral|treaty|sanctions?|agreement|regulation\w*|policy|policies|cabinet|assembly|lok sabha|rajya sabha|lawmakers?|ceasefires?|trade|market\w*|econom\w*|fiscal|finance|bank\w*|loans?|stocks?|shares|tariffs?|business\w*|commerce|enterprise\w*|prices?|inflation|industry|airline|demand|profit\w*|invest\w*|exports?|imports?|rupee\w*|funding|tax\w*|merger\w*|acqui(?:res?|red|sition\w*)|companies|company|ceos?|sebi|sensex|gdp|rbi|opec|msmes?|startup\w*|technology|tech|software|digital|robot\w*|prototype|cyber\w*|data centre|artificial intelligence|ai|processors?|chips?|semiconductor\w*|mobile app|satellites?|isro|rocket\w*|telecom|[56]g|quantum comput\w*|electric vehicle\w*|drone\w*|bjp|congress|ratif\w*|summit|prime minister",
    OTHER: r"flu|cancer|disease\w*|health\w*|medical|covid\w*|virus\w*|outbreak\w*|vaccin\w*|hospitals?|clinic\w*|doctors?|patients?|dengue|ayush|cyclon\w*|weather|snow\w*|rain\w*|fog|cold|heatwave|humidity|earthquake\w*|imd|flood\w*|wildlife|forest\w*|elephants?|tigers?|animals?|conservation|climate|traffic|touris\w*|trains?|passengers?|pilgrims?|pilgrimage|temple\w*|yatra|heritage|literary|literature|poe(?:t|ts|try|m|ms)|novels?|writers?|books?|crafts?|yoga|wild|culture|museum|art exhibition|festivals?|wildfire\w*|food|university|students?|exams?|police|accident\w*|explosion|deaths?|murder|injuries",
}
RULES = {
    k: re.compile(r"\b(?:" + v + r")\b", re.IGNORECASE) for k, v in PATTERNS.items()
}
DECISION = re.compile(
    r"\b(?:approves?|approv(?:ed|al)|clears?|adopts?|passes|ratifies|debates?|enacts?|amends?|repeals?|amendment|vote|legislation|elections?|tariffs?|acquisition|acquires?|merger|inflation|taxes|fiscal|subsid(?:y|ies)|allocates?|funding|budget|trade (?:pact|deal)|policy|regulations?)\b",
    re.IGNORECASE,
)


def classify(title: str, sections: list[int], body: str = "") -> str:
    # A decision about a beat differs from a result on that beat.
    lead = re.sub(
        r"\b(?:sports?|health|education|culture|film|railway|tourism) minister\b",
        "minister",
        title,
        flags=re.IGNORECASE,
    )
    if re.search(
        r"\b(?:stampede|fatal|explosion|casualties|deaths?|trafficking|crash|assault)\b",
        lead,
        re.IGNORECASE,
    ) and not DECISION.search(lead):
        return OTHER
    if DECISION.search(lead) and not re.search(
        r"\b(?:film|actor|cricket|chess|football|music|athlete)\b.{0,38}\b(?:wins?|loses?|champions?|releases?)\b",
        lead,
        re.IGNORECASE,
    ):
        return NEWS
    if re.search(
        r"\b(?:appointed|nominated|sworn in)\b.{0,50}\b(?:tribunal|parliament|election commission)\b",
        lead,
        re.IGNORECASE,
    ):
        return NEWS
    if re.search(
        r"\b(?:study|survey|report)\b.{0,90}\b(?:drugs?|outbreak|flu|health|disease)\b",
        lead,
        re.IGNORECASE,
    ):
        return OTHER
    if re.search(
        r"\b(?:album|concert|film|music|danc\w*|cinema|performances?|drama|artist\w*)\b",
        body[:400],
        re.IGNORECASE,
    ) and re.search(r"\b(?:festival|tunes|raga|showcase)\b", lead, re.IGNORECASE):
        return ART
    scores = {k: 0 for k in TOPICS}
    for cat in set(sections):
        if cat in PRIORITY:
            scores[PRIORITY[cat]] += 2
    for beat, pattern in RULES.items():
        count = len(set(pattern.findall(lead.lower())))
        context = len(set(pattern.findall(body[:500].lower())))
        # A secondary activity in the body cannot by itself grant full access.
        # A title or publisher beat must first establish the story's main subject.
        if count or scores[beat]:
            scores[beat] += (5 + min(2, count - 1) if count else 0) + min(2, context)
    if (
        scores[OTHER] >= 5
        and scores[NEWS] >= 5
        and not re.search(
            r"\b(?:ai|technology|software|digital|electric air taxi|launches? app|chip|tech|trade|bilateral|investment|politics|summit)\b",
            lead,
            re.IGNORECASE,
        )
    ):
        scores[NEWS] -= 4
    if re.search(
        r"\b(?:technology|AI|semiconductor|software|robot|chip|electric air taxi)\b",
        lead,
        re.IGNORECASE,
    ) and not re.search(r"\b(?:actor|musician|sports?|cricket)\b", lead, re.IGNORECASE):
        scores[NEWS] += 4
    # A portrait of a minister is weak evidence on its own. Require policy,
    # office business or a political event in the title or lead.
    if re.search(
        r"\b(?:minister|president|pm|chief minister|governor|cm)\b", lead, re.IGNORECASE
    ) and not re.search(
        r"\b(?:summit|bilateral|talks|state visit|business|budget|trade|government|policy|parliament|election|law|cabinet|diplom\w*|industry|negotiations|visit|growth|oath|office|meeting|legislature|technology|econom\w*|bjp|opposition|affairs|constitution\w*|infrastructure|statehood|delegation|appointed|projects?|investment)\b",
        lead + " " + body[:240],
        re.IGNORECASE,
    ):
        scores[NEWS] -= 6
    if re.search(
        r"\b(?:film festival|music festival|cinema|film awards?|concert|movies?)\b",
        lead,
        re.IGNORECASE,
    ) and not re.search(
        r"\b(?:traffic|parking|advisory|detours?|diversions?|security arrangements)\b",
        lead,
        re.IGNORECASE,
    ):
        scores[ART] += 4
    if re.search(
        r"\b(?:traffic|parking|advisory|detours?|diversions?)\b", lead, re.IGNORECASE
    ):
        scores[OTHER] += 6
    if re.search(
        r"\b(?:olympic\w*|championships?|cricket|tournament|football|tennis|khelo|chess)\b",
        lead,
        re.IGNORECASE,
    ):
        scores[SPORT] += 3
    best = max(scores.values())
    winners = [beat for beat, v in scores.items() if v == best]
    return winners[0] if best >= 2 and len(winners) == 1 else OTHER
