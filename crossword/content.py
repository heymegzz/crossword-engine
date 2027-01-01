"""Grounded clue compiler: a controlled rewrite must replay from a complete proposition."""

import re
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

from .news import Article, clean

LEXICON = {
    "Country": "yemen tanzania india japan china nepal bhutan germany france brazil spain italy canada england mexico sweden ireland russia ukraine pakistan oman iran israel egypt qatar australia maldives vietnam taiwan thailand malaysia kenya namibia zambia ghana turkey turkiye nigeria argentina indonesia peru belgium morocco poland austria norway syria denmark bangladesh myanmar greece portugal finland kuwait lebanon",
    "City": "hyderabad kathmandu gandhinagar delhi mumbai pune patna ranchi bhopal chennai kolkata indore srinagar lucknow jaipur kohima raipur gangtok bengaluru dhaka nagpur london paris tokyo beijing seoul sydney berlin miami madrid moscow rome shanghai dubai rajkot jammu guwahati ahmedabad shillong imphal agartala chandigarh surat varanasi kochi shimla",
    "State": "assam punjab bihar odisha kerala gujarat keralam sikkim goa haryana tripura nagaland mizoram manipur telangana karnataka meghalaya rajasthan",
    "Sport": "squash golf hockey tennis football cricket boxing archery wrestling cycling shooting chess kabaddi athletics rugby skating",
    "Metal": "gold silver bronze copper steel iron",
    "Industry": "coal power energy aviation banking shipping textiles tourism defence telecom railways aviation mining exports trade",
    "On screen": "cinema film films movies drama comedy series thriller",
    "Weather": "fog cold rain heat snow storm cyclone winter showers rainfall",
    "Currency": "rupee rupees dollar dollars euro euros yen pound pounds",
    "Office": "minister president governor mayor chairman captain coach speaker judge chancellor",
    "Company": "amazon apple microsoft google samsung tesla indigo infosys netflix",
    "River": "ganga yamuna kaveri indus godavari teesta",
    "Event": "summit festival olympics games election elections polls talks meeting parade concert",
    "Space": "moon space lunar mars orbit nasa isro rocket satellite solar",
    "Transport": "rail metro train trains bus buses flight flights airport port road ships vessel highway bridge",
    "Environment": "water air forest forests wildlife tigers tiger elephant leopard climate ocean river pollution",
}
HINT = {w.upper(): k for k, words in LEXICON.items() for w in words.split()}
STOP = frozenset(
    """ABOUT ABOVE ACCIDENT ACCORDING ACROSS ADDED ADDRESS ADDRESSED ADDRESSES AFTER AGAINST AIR
AKASHVANI ALL ALONG ALSO AMONG AND ANNOUNCES ANOTHER ANY APRIL ARE AROUND ARREST ATTACK
ATTEND AUGUST BEEN BEFORE BEGINS BEING BETWEEN BLAST BLOOD BOMB BOTH BUT CALLS CAN CASE
CHAIR CHAIRS CHIEF CLICK COME COMES CONCLUDES COULD COURT CRORE DAY DAYS DEAD DEATH
DECEMBER DIED DOWN DUE DURING EIGHT END ENDS EVERY FEBRUARY FILE FIRST FIVE FLAGS FOR FOUR
FRIDAY FROM FULLY GET GIVES GOVERNMENT GOVT HAD HAS HAVE HELD HER HERE HIGH HIS HOLD HOLDS
HOME HOW INAUGURATES INCLUDING INDIA INDIAN INJURED INJURIES INTERNATIONAL INTO ITS
JANUARY JULY JUNE KILLED LAKH LAST LAUNCH LAUNCHES LIKE MADE MAKE MANY MARCH MAY MEET
MEETING MEETS MINISTER MONDAY MONTH MONTHS MORE MOST MR MRS MUCH NATIONAL NEW NEWS NEXT
NINE NOT NOVEMBER NOW OCTOBER OFF ONE ONLY OPENS OTHER OUR OUT OVER PAID PART PAYS PEOPLE
PER PHOTO PIC PRIME PUT RAPE READ SAID SATURDAY SAY SAYS SEPTEMBER SET SEVEN SEVERAL SHE
SHOULD SHRI SINCE SIX SMT SOME SOON SOURCE STATE STILL SUCH SUICIDE SUNDAY TAKE TAKES TEN
THAN THAT THE THEIR THEM THERE THESE THEY THIS THOSE THREE THROUGH THURSDAY TILL TIME
TIMES TODAY TOLD TOLL TOMORROW TUESDAY TWO UNDER UNION UP VICTIMS VIOLENCE VISIT VISITS
WAS WEDNESDAY WEEK WEEKS WERE WHAT WHEN WHERE WHICH WHILE WHILST WHO WILL WITH WORLD WOULD
YEAR YEARS YESTERDAY""".split()
)
# Retain India and Delhi as possible geographical entries, subject to the same
# source, context, uniqueness and recency constraints as any other place.
STOP = STOP.difference({"INDIA", "DELHI"})
HINT.update(
    {
        "FOG": "Weather",
        "AIRPORT": "Transport",
        "POLLUTION": "Environment",
        "ISRO": "Agency",
        "NASA": "Agency",
        "SQUASH": "Sport",
        "ALBUM": "Music",
        "CINEMA": "On screen",
        "SEBI": "Regulator",
        "RBI": "Bank",
        "SILVER": "Metal",
        "BRONZE": "Metal",
        "GOLD": "Metal",
        "INDIGO": "Airline",
    }
)
for token in """APPLE BRIDGE FILM GAMES GOLD IRON MOVIES OFFICE PRESIDENT SHOOTING SOLAR SPACE SPEAKER
THEATRE WATER""".split():
    HINT.pop(token, None)
TOKEN = re.compile(r"(?<![\w-])[A-Za-z]+(?![\w-])")
SENSITIVE = re.compile(
    r"\b(?:die[ds]?|dying|dead|deaths?|fatal(?:ly|ities|ity)?|perish(?:ed|es)?|kills?|killed|killings?|slain|casualt(?:ies|y)|wounded|injur(?:y|ies|ed)|sexual (?:abuse|assault|violence)|rap(?:e|es|ed|ist)|molest\w*|suicid\w*|murder\w*|abduct\w*|kidnap\w*|bombings?|shootout|hostages?|stampede|traged\w*|terror(?:ist|ism)|massacre|toxic fumes|crash(?:es|ed)?|accidents?|victims?|bereaved|mourn\w*|condol\w*|assault\w*|explosions?|airstrikes?|blast|funeral|lynch\w*|hospitalised|lost (?:his|her|their) lives|passed away|succumb\w*|human remains|sex trafficking|executed|stranded miners|corpses?|attacks?|shelling|violence|missiles?|arrested|prisoner|remand|drug abuse|torture|missing (?:persons?|children)|fires? broke out)\b",
    re.IGNORECASE,
)
ABBR = re.compile(
    r"\b(?:[A-Za-z]|Mr|Dr|Prof|Ms|Mrs|Shri|Smt|Lt|Gen|Col|St|No|Rs|vs|Capt|Maj|Jr|Sr|Inc|Ltd|Rev|Dec|Jan|Feb|Sept|Nov|Govt|etc)\.",
    re.IGNORECASE,
)
BAD_END = re.compile(
    r"\b(?:a|an|and|for|with|of|or|the|as|is|in|its|his|her|their|this|from|on|about|by|to|over|after|amid|at|during|who|that|these|under|before|between|through|among|where|while|including|an|will|said|says|more|has|into|s|new|holds|meets|against|which|up|than|within|worth|was|would|also|were|he|she|they|it|some|&|of its|one of|although|mr|dr|shri)$",
    re.IGNORECASE,
)
WEAK = re.compile(
    r"\b(?:he|she|him|it|they|them|his|her|their|its|we|I|you|our|this|these|those|here|there|yesterday|tomorrow|today|tonight|recently|currently|said|according|chairing|addressing|informing|speaking|sources|meanwhile|reporter|correspondent|added|said|reported that|told|says|stated|declared that|has been|highlighted|emphasised|claimed|claims|amid|remembering|condemns|warns|lashed|alleges|alleged|accused|IANS|PTI|more than|likely|expected|could|may|likely|might|reports that)\b",
    re.IGNORECASE,
)
ACTION = re.compile(
    r"^(?:won|wins?|won|signed?|signs?|takes?|took|beat[s]?|defeats?|defeated|leads?|led|hosted|hosts?|held|holds?|tops?|topped|opens?|opened|announces?|announced|visits?|visited|meets?|met|presents?|presented|qualif(?:y|ies|ied)|launch(?:es|ed)|receives?|received|bags?|bagged|secured|secures|concludes?|concluded|retains?|retained|approves?|approved|clinch(?:es|ed)|unveils?|unveiled|plans?|elected|passes|passed|reaches|reached|extends|extended|ratifies|ratified|inaugurates?|inaugurated|celebrates?|celebrated|raises?|raised|creates?|created|reviews?|reviewed|begins?|started|enters?|entered|returns?|wins|sets?|joins?|joined|names?|conducts?|chaired|chairs?|becomes?|became|faces?|records?|emerges?|leaves|arrives?|publishes|issues|issues|plays?|released?|releases?|moves?|gets?|honours?|honoured|organises?|attends?|attended|breaks?|beats?|reclaims?|clears?|completes?|completed|provides?|pays?|praises?|accepts?|seeks?|finalises?|confirms?|invites?|launches|welcomes?|will|is|has|was|are|had)\b",
    re.IGNORECASE,
)


def folded(text: str) -> str:
    return re.sub("[^A-Z]", "", text.upper())


def split_story(text: str) -> list[str]:
    protected = ABBR.sub(lambda m: m[0][:-1] + "∯", clean(text))
    return [
        s.replace("∯", ".")
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", protected)
        if s
    ]


def lines(a: Article) -> list[str]:
    return [a.title, *split_story(a.body)[:7]]


def leak(answer: str, clue: str) -> bool:
    answer = answer.upper()
    if answer in folded(clue):
        return True
    forms = {w for w in re.findall("[A-Z]+", clue.upper())}
    variants = {
        answer[:-1] if answer.endswith("S") else answer + "S",
        answer + "ES",
        answer.replace("OUR", "OR"),
        answer.replace("OR", "OUR"),
        answer.replace("ISE", "IZE"),
        answer.replace("IZE", "ISE"),
        answer.replace("PH", "F"),
    }
    if answer.endswith("IES"):
        variants.add(answer[:-3] + "Y")
    variants.update(
        [
            answer.replace("OUR", "OR"),
            answer.replace("PH", "F"),
            answer.replace("EE", "I"),
            answer.replace("CK", "K"),
            answer.replace("AI", "AY"),
        ]
    )
    if any(val in folded(clue) for val in variants if 4 <= len(val) < len(answer)):
        return True
    return any(v in forms for v in variants if len(v) >= 3)


def safe(text: str) -> bool:
    text = re.sub(
        r"\bsudden[- ]death (?:playoff|penalty|tie[- ]break|round)\b",
        "playoff",
        text,
        flags=re.IGNORECASE,
    )
    if re.search(
        r"\b(?:died?|dying|killing|mourns?|wounded|toxic (?:gas|fumes)|sexual (?:violence|abuse)|fatalities|slain|hostages?|hospitali[sz]ed|shootout|lost their lives|bombing|explosion|murdered|suicides?|abduction|abuse of (?:children|minors))\b",
        text,
        re.IGNORECASE,
    ):
        return False
    return not (
        SENSITIVE.search(text)
        or re.search(
            r"stampede|gunfire|firing on|strikes? on|crashed|(?:lost|loses?) (?:his|her|their) life|last rites|found hanging|\b\d+ missing\b|laid to rest|drown(?:ed|ing)|burnt alive|bodies recovered",
            text,
            re.IGNORECASE,
        )
    )


def hint(word: str, line: str) -> str:
    if word in {
        "AIR",
        "SPACE",
        "AIRPORT",
        "RIVER",
        "COMPANY",
        "RBI",
        "COACH",
        "HAIL",
        "STATE",
        "NORTH",
        "EAST",
        "SPORT",
        "YEAR",
        "FIELD",
        "SILK",
        "NAMES",
        "SPEAKER",
        "WEST",
        "POLLS",
    }:
        return ""
    if word in {"SOLAR", "SUN"} and not re.search(
        r"power|panels?|rooftop|installation|electricity|solar energy",
        line,
        re.IGNORECASE,
    ):
        return ""
    if (
        word == "MODI"
        and re.search(r"\b(?:PM|Prime Minister|Narendra)\b", line) is None
    ):
        return ""
    if word == "SOLAR":
        if re.search(
            "\\b(?:rooftop|power|energy|panel|electricity|installation|grid)\\w*\\b",
            line,
            re.IGNORECASE,
        ):
            return "Energy source"
        return ""
    if word == "SHOOTING" and re.search("medal|rifle|tournament", line, re.IGNORECASE):
        return "Sport"
    if word == "SPEAKER" and re.search(
        "parliament|assembly|Lok Sabha", line, re.IGNORECASE
    ):
        return "Office"
    if word in {"GOLD", "SILVER", "BRONZE"} and re.search(
        "medal|tally|championship", line, re.IGNORECASE
    ):
        return "Medal colour"
    if word == "MODI" and re.search("\\b(?:PM|Prime Minister|Narendra)\\b", line):
        return "Surname"
    if (
        word
        in """AGARTALA AGRA AHMEDABAD AIZAWL AMMAN ARUSHA BERLIN BRUSSELS CHENNAI CHICAGO COLOMBO
DEHRADUN DHAKA GENEVA GURUGRAM HAMBURG HANOI HOUSTON JAIPUR JAKARTA KANPUR KOLKATA LISBON
LONDON LUCKNOW LUDHIANA MARGAO MELBOURNE MIAMI NAGPUR NASHIK PANAJI PATNA PRAGUE RAJOURI
ROME SHARJAH SHIMLA THANE TORONTO VADODARA VARANASI VIENNA""".split()
    ):
        return "City"
    # Polysemous categories need affirmative context for this reading.
    label = HINT.get(word, "")
    if label == "On screen" and not re.search(
        r"\b(?:films?|screenings?|television|streaming|movies?|cinema|director|actors?|actress|episodes?|Netflix|series premiere)\b",
        line,
        re.IGNORECASE,
    ):
        return ""
    return label


def complete(s: str) -> bool:
    if re.search(
        r"^(?:Next|Subsequently|Thereafter|Later|Meanwhile|Secondly|Finally|Then|Previously|There|Earlier|In response|In this regard|Speaking on the occasion)\b",
        s,
        re.IGNORECASE,
    ):
        return False
    if re.search(
        r"(?:^|\s)[A-Z]\.?$|^(?:The (?:couple|duo|pair|two|official|group)|They|He|She|It|Both|These|Those|This|His|Her|Their)\b|\b(?:Inaugural|Opening|Final) of .+ (?:are|were)\b|\bwhose (?:Assembly|Government|Governor|President|Minister|Parliament|Council|team) to\b|\b(?:Minister|PM|CM|President|VP) ___ (?:says|said|tells|asks)\b|\b(?:BJP|Congress|INC)- ___|\b(?:in|at) ___ and (?:Kashmir|Herzegovina|Tobago)\b",
        s,
    ):
        return False
    if re.search(
        r"\b(?:will|would|to) (?:take|set|be|lead|carry|host|go|launch|begin|hold|start|announce|finalise|provide|seek|face|discuss|mark|inaugurate|attend|give|join|receive)$|(?:^|\s)(?:___|Mr|Dr|PM|CM)? (?:says|said|saying) (?:he|she|they|there|it)|(?:^| )\d+\s+department$|(?:is|are|was|were) going to$|\b(?:likely to|to address|is set to)$",
        s,
        re.IGNORECASE,
    ):
        return False
    return (
        17 <= len(s) <= 100
        and (
            not re.search(
                '[,;:/&‘’“”(\\-–—]$|^\\W|\\.{2}|…|[|<>@{}()\\"“”‘]|(?:https?|www)\\b|[A-Z]\\.\\s*$|(?:^|\\s)[A-Z]$| -$|^and |^(?:also|in addition|as per|earlier|however|on the occasion)\\b',
                s,
            )
        )
        and (not BAD_END.search(s))
        and (not WEAK.search(s))
        and (
            not re.search(
                "(?:\\s|^)(?:[A-Z]\\.\\s*)+$|\\b(?:Mr|Dr|Shri|Prof)\\.?$|[0-9](?:st|nd|rd|th)$|[a-z]\\s*:$|[a-z]\\s+of the\\s*$",
                s,
            )
        )
        and (s.count("'") % 2 == 0)
        and (
            not re.search(
                "\\b(?:according to|on the occasion|speaking at|our correspondent)\\b",
                s,
                re.IGNORECASE,
            )
        )
    )


@dataclass(frozen=True)
class Pair:
    answer: str
    clue: str
    article: Article
    depth: str
    line: int
    offset: int
    quality: float
    style: str = "blank"
    relation: str = "mask"
    span: str = ""

    def evidence(self) -> dict:
        return {
            "url": self.article.url,
            "published": self.article.posted,
            "modified": self.article.modified,
            "source_id": self.article.identity or self.article.url,
            "depth": self.depth,
            "line": self.line,
            "offset": self.offset,
            "quality": self.quality,
            "strategy": self.relation,
            "style": self.style,
            "answer_token": self.answer,
            "span_hash": sha256(self.span.encode()).hexdigest(),
            "verified": True,
            "evidence_length": len(self.span),
            "topic": self.article.topic,
        }


VETO = frozenset(
    """ACADEMY ACT ACTION ACTIVE AGENCY AIR AIRPORT AMONG AMOUNT ANDHRA ANNOUNCES ANNUAL AREA
ARENA ARTICLES ASSEMBLY AUTHORITY AWARD AWARDS AWAY BANK BASE BEST BILL BOARD BODIES
BRIDGE BRIEF CABINET CALLS CAPITAL CARE CENTER CENTRAL CENTRE CHAIRMAN CHAMPION CHANGES
CHIEF CHILD CITIZENS CITY CIVIL CLAIMS CLIMATE CLUB CODE COLLEGE COMMAND COMMERCE
COMMISSION COMMON COMPANY CONCLAVE CONGRESS COST COUNCIL COUNTRY COURSES COURT CREATIVE
CULTURE CURRENCY DATE DAY DEFENCE DEVELOPMENT DIGITAL DISTRICT DOUBLES DRAMA DRIVER DURING
EARLY EAST EDUCATION ELECTED ELECTION ELECTORAL ENERGY EVENT EXPORTS FACTS FARMER FEDERAL
FESTIVAL FESTIVALS FIELD FILM FILMS FINAL FIRST FLAG FLIGHT FLIGHTS FOCUS FORCE FORCES
FOREIGN FOREST FORMER FUND GAMES GENERAL GLOBAL GOLDEN GOVERNOR GRAND GRANTS GREAT GROUP
GUEST HAILS HAPPINESS HEAD HEALTH HIGH HIGHER HISTORY HOLDING HOME HONOUR HOST HOSTS HOUSE
IMPORTANT INDIAN INDIAUS INDUSTRY INVESTMENT JAN JOIN JOURNAL JUDGE JUSTICE KHELO LADIES
LARGE LARGEST LATEST LAUNCH LEAD LEADER LEFT LEVEL LIFE LOCAL LOSS MADHYA MAIN MAJOR
MANDATE MARCH MAYOR MEDAL MEDALS MEDIA MEET MEETING MEETS MEMBERS MINISTER MINISTERS
MINISTRY MISSION MODEL MOVEMENT MUSEUM NADU NATION NATIONAL NATIONS NEAR NETWORK NEW NEWS
NORTH NOTABLE OFFICE OFFICER OFFICIAL OFFICIALS ORANGE PARK PARTY PLAN PMO POETS POLICY
POLLS POST POSTS POWER PRADESH PRESIDENT PRESS PRIMARY PRIME PRIZE PRODUCER PROGRAM
PROGRAMME PROJECT PUBLIC QUALITY RAIL RAILWAY RAILWAYS RATES RED REGIONAL REPORT RESCUE
RESEARCH RETURNS RIGHT RIGHTS ROAD ROLE RULES RURAL SABHA SAFETY SAYS SCHEME SCHOOL
SCIENCE SCORES SECOND SECRETARY SECTOR SECURITY SENIOR SERIES SERVICES SESSION SHOW SOCIAL
SOLARSPACE SOUTH SPACE SPEAKER SPECIAL SPORTS STADIUM STARTS STATE STATES STATUS STOCK
STOP STORM SUCCESS SUMMIT SUN SUPPORT SURVEY SYSTEM TALKS TAMIL TARGET TASK TAXES TEAM
TECHNOLOGY TERM TEST THIRD TITLE TOP TOPICS TOTAL TOUR TOURISM TOURNAMENT TRADE TRAIN
TREATY TRIP TROPHY UNION UNIVERSITY UPDATE UPPER UTTAR VISION VISIT WEATHER WELCOME WEST
WILDLIFE WIN WINNER WINNERS WINTER WOMAN WOMEN WORK WORLD YATRA YEAR YOUNG YOUTH ZONE""".split()
)
PAST = dict(
    s.split(":")
    for s in """host:hosted hosts:hosted hosted:hosted inaugurates:inaugurated reviews:reviewed opens:opened
opened:opened chairs:chaired wins:won won:won launches:launched launched:launched
concludes:concluded begins:began visits:visited visited:visited signs:signed
holds:held defeats:defeated defeated:defeated beats:beat issues:issued
announces:announced announced:announced receives:received presents:presented bags:won
arrives:arrived reaches:reached attends:attended welcomes:welcomed tops:topped
conducts:conducted returns:returned showcases:showcased sets:set unveils:unveiled
qualifies:qualified leads:led secures:secured retains:retained extends:extended
clinches:clinched faces:faced ratifies:ratified creates:created passes:passed
introduced:introduced organises:organised celebrates:celebrated approves:approved
releases:released claims:claimed marks:marked meets:met inducts:inducted
felicitates:felicitated""".split()
)


def rewrite(tag: str, front: str, back: str) -> list[tuple[str, str, str]]:
    options = []
    place = tag in {"City", "State", "Country"}
    verb, _, obj = back.strip().partition(" ")
    if place and (not back):
        match = re.fullmatch("(.+?) (?:in|at) ", front)
        if match and (
            not re.search(
                "\\b(?:New|South|East|North|West|and|or|in|of|from|to|at|the|across|Sri|off|near|under|for|by|into|towards|between|over|on)$",
                match[1],
                re.IGNORECASE,
            )
        ):
            text = match[1]
            if (m := re.fullmatch("(.{2,60}?) ([a-z]+) (.{3,55})", text)) and (
                m[2] in PAST
                and (
                    not re.search(
                        "^(?:and|to|from|in|or|as|will|against|has|for|was|at|through|over|after|under)\\b|,|:|\\b(?:opens|launches|inaugurates|starts|wins|chairs|meets|announces|sets|gives|breaks|passes|has|will|to visit)\\b",
                        m[3],
                    )
                )
            ):
                options.append(
                    (
                        "geography",
                        "location",
                        tag + " where " + m[1] + " " + PAST[m[2]] + " " + m[3],
                    )
                )
            if (
                m := re.fullmatch(
                    "(.{4,68}) (?:was held|took place|begins|opens|starts|concludes|ends|kicks off|held|underway|to be held|to begin|to open|to take place|to conclude)",
                    text,
                )
            ) and (
                not re.search(
                    "\\b(?:in|at|on|and|on|from|of|after|to)$", m[1], re.IGNORECASE
                )
            ):
                if text.endswith(
                    (
                        "to be held",
                        "to open",
                        "to take place",
                        "to begin",
                        "to conclude",
                    )
                ):
                    options.append(("venue", "location", tag + " slated for " + m[1]))
                elif text.endswith(("held", "took place")):
                    options.append(
                        ("venue", "location", "Host " + tag.lower() + " for " + m[1])
                    )
                else:
                    options.append(
                        (
                            "where",
                            "location",
                            tag
                            + " where "
                            + text.removesuffix("underway")
                            + ("is underway" if text.endswith("underway") else ""),
                        )
                    )
        if itinerary := re.fullmatch(
            "(.+?) (?:to visit|to tour|to leave for|to travel to) ", front
        ):
            options.append(
                ("travel", "travel", tag + " on the itinerary of " + itinerary[1])
            )
    if (
        not front
        and tag
        in {"Company", "State", "Country", "City", "Agency", "Bank", "Regulator"}
        and (verb in PAST)
        and obj
        and (not re.search("[,:;]|\\band\\b|\\b(?:its|his|her)\\b", obj))
    ):
        options.append(("reported", "event", tag + " that " + PAST[verb] + " " + obj))
    if (place and front.strip() == "" and back.startswith(("’s ", "'s "))) and (
        not re.search("[:,]|\\b(?:and|or|said|may|can)\\b", back)
    ):
        options.append(("possession", "relationship", tag + " whose " + back[3:]))
    if (
        tag == "Sport"
        and back.startswith(": ")
        and (not front)
        and (not re.match("[0-9]", back[2:]))
    ):
        options.append(("sport", "event", "Sport in which " + back[2:]))
    if (
        tag == "Medal colour"
        and re.search(" (?:won|wins|secures|bags|bagged|clinches|clinched) $", front)
        and re.fullmatch(" (?:medal )?(?:in|at) .{4,64}", back, re.IGNORECASE)
    ):
        options.append(
            (
                "medal",
                "prize",
                "Medal colour for "
                + front.rsplit(" ", 2)[0]
                + re.sub("^ medal", "", back, flags=re.IGNORECASE),
            )
        )
    if (
        tag == "Surname"
        and front.strip() in {"PM", "Prime Minister"}
        and (verb in PAST)
        and obj
    ):
        options.append(
            (
                "role",
                "person",
                "Surname of the prime minister who " + PAST[verb] + " " + obj,
            )
        )
    return options


# Typed transformations for noun phrases, names and embedded events.
def contextual(entity: str, before: str, after: str) -> list[tuple[str, str, str]]:
    forms = []
    geo = entity in {"City", "State", "Country"}
    if (
        not entity
        and (
            name := re.fullmatch(
                "((?:(?:Union|External Affairs|Home|Chief|Prime|Finance|Commerce|Sports|Law|Education|Railways|Health|Foreign|Defence|Agriculture|Indian|UK|US|French|Australian|Canadian|English|Chinese|Russian|Japanese|American|Ukrainian|Nepalese|Italian|British|German|Delhi|Assam|Goa|Gujarat|Karnataka|Kerala|Punjab|Bihar|West Bengal) ){0,3}(?:Minister|President|PM|CM|Governor|Captain|Coach|Chancellor|Ambassador|Justice|Grandmaster|cricketer|actor|actress|singer|player|shuttler)) ",
                before,
            )
        )
    ) and (
        (part := re.fullmatch(" ((?:[A-Z][a-z]{2,19} ){1,2})([a-z]+) (.{3,65})", after))
        and part[2] in PAST
        and (
            not re.search(
                "[,;:]|\\b(?:their|her|his|and|who|says|to visit|as|his|her)\\b",
                part[3],
            )
        )
    ):
        forms.append(
            (
                "given-name",
                "person",
                "First name of "
                + name[1]
                + " "
                + part[1]
                + "who "
                + PAST[part[2]]
                + " "
                + part[3],
            )
        )
    if (
        not after
        and geo
        and (
            m := re.fullmatch(
                "(.{3,56}?) (visits|visited|beats|defeats|defeated|hosts|hosted|faces|reaches) ",
                before,
            )
        )
        and (not re.search("[:,;]|\\b(?:and|or|will|to|from|over|in|at)\\b", m[1]))
    ):
        predicate = {
            "visits": "visited",
            "visited": "visited",
            "beats": "beaten",
            "defeats": "defeated",
            "defeated": "defeated",
            "hosts": "hosted",
            "hosted": "hosted",
            "faces": "faced",
            "reaches": "reached",
        }[m[2]]
        forms.append(
            ("object", "relationship", entity + " " + predicate + " by " + m[1])
        )
    if (
        geo
        and (not before)
        and re.match(
            " (?:CM|Chief Minister|Assembly|Legislative Assembly|High Court|Governor|Premier|President|PM|Chief Secretary|Parliament|Cabinet|Government|Govt|team|athletes|delegation|men|women|captain|players|unemployment rate|women’s team|men’s team)\\b",
            after,
        )
        and (not re.search("[,;:]|\\b(?:and|or|his|her|its)\\b", after))
    ):
        forms.append(("affiliation", "relationship", entity + " whose" + after))
    if (
        geo
        and (not after)
        and (
            m := re.fullmatch(
                "(.{4,52}?) (?:was )?(approved|launched|inaugurated|introduced|scheduled|proposed|announced|unveiled|planned|organised|opened|installed|flagged off) (?:at|in) ",
                before,
            )
        )
        and (
            not re.search(
                "\\b(?:will|to|says|inaugurates|for|and|with|announces|approves|launches|opens|has|visits|was|are|is|were|have|from|of the)$|,|:",
                m[1],
                re.IGNORECASE,
            )
        )
    ):
        forms.append(
            ("setting", "location", entity + " where " + m[1] + " was " + m[2])
        )
    if (
        geo
        and (m := re.fullmatch("(.+?) (?:in|at) ", before))
        and re.fullmatch(
            " (?:on (?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June|July|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?) \\d{1,2}|from [A-Z][a-z]+ \\d+ to \\d+)",
            after,
        )
        and re.search(
            "\\b(?:to be held|to take place|to be organised|to begin|to start|begins|scheduled|to open|to conclude|opens|starts)$",
            m[1],
        )
    ):
        forms.append(
            (
                "dated",
                "location",
                entity
                + " where "
                + re.sub(
                    " to (be held|open|begin|start|take place|conclude|be organised)$",
                    " is set to \\1",
                    m[1],
                )
                + after,
            )
        )
    if (
        geo
        and (not before)
        and (m := re.fullmatch(": (.{10,69})", after))
        and re.search(
            "\\b(?:takes place|scheduled|begins|concludes|underway|to be held|hosted|opens|inaugurated|starts|launched|introduced|held)\\b",
            m[1],
            re.IGNORECASE,
        )
    ):
        forms.append(
            ("dateline", "context", entity + " in the dateline for “" + m[1] + "”")
        )
    if (
        entity == "Sport"
        and before.endswith("World ")
        and re.fullmatch(
            " (?:Cup|Championships?|Federation|League|Team Championships?) .+", after
        )
    ):
        forms.append(
            ("sporting", "definition", "Discipline in " + before + "___" + after)
        )
    return forms


def proposals(
    phrase: str, entity: str, before: str, after: str
) -> list[tuple[str, str, str]]:
    candidates = rewrite(entity, before, after) + contextual(entity, before, after)
    if (
        entity == "Sport"
        and after.startswith(": ")
        and not before
        and re.search(
            r"^[A-Z][a-z]+(?: [A-Z][a-z]+)* (?:wins|beats|defeats|takes|retains|secures|qualifies|bags|claims|clinches|leads|faces|reaches|opens|bags|loses) ",
            after[2:],
        )
    ):
        candidates = [("discipline", "event", "Sport in which " + after[2:])]
    if entity in {"Country", "State", "City"} and not before and after.startswith(": "):
        candidates = []
    if (
        entity in ("City", "Country", "State")
        and not after
        and (
            event := re.fullmatch(
                r"(.{5,70}) (?:begins|starts|opens|concludes|kicks off|was held|to be held|ends) (?:at|in) ",
                before,
            )
        )
        and not re.search(
            r"[,;:]|\b(?:launches|meets|signs|wins|has|gets|sets|holds|and|reviews|at|to|is|in|with|or|for|before|inaugurates)\b",
            event[1],
            re.IGNORECASE,
        )
    ):
        candidates = [
            ("venue", "location", entity + " listed as the venue for " + event[1])
        ]
    if (
        entity in ("Country", "State", "City")
        and before
        and not after
        and (
            m := re.fullmatch(
                r"(.{5,58}) (?:to be held|was held|held|underway|scheduled) in ", before
            )
        )
        and re.search(
            r"(?:meeting|Games|Festival|tournament|summit|conference|Championships?|finals?|session|Cup)$",
            m[1],
            re.IGNORECASE,
        )
    ):
        candidates = [
            ("venue", "location", entity + " listed as the venue for " + m[1])
        ]
    if (
        entity
        and before == "The "
        and after
        and after.strip().split()[0] in PAST
        and len(after) > 16
        and not re.search(r"\band\b|,|:|;", after)
    ):
        verb, _, obj = after.strip().partition(" ")
        candidates = [("actor", "event", entity + " that " + PAST[verb] + " " + obj)]
    if (
        entity in {"Country", "State", "City"}
        and not before
        and (
            m := re.fullmatch(
                r" (?:CM|Chief Minister|Prime Minister|PM) (.{3,53}?) (opens|launches|visits|inaugurates|announces|presents|chairs|reviews|meets|attends) (.{3,52})",
                after,
            )
        )
        and m[2] in PAST
        and not re.search(r"[,;:]|\b(?:and|or|at|in|from|by|the)\b", m[1])
    ):
        role = after[1:].split(m[1])[0].strip()
        candidates = [
            (
                "administration",
                "relationship",
                entity + " whose " + role + " " + m[1] + " " + PAST[m[2]] + " " + m[3],
            )
        ]
    if (
        entity in {"City", "Country", "State"}
        and not after
        and (
            stop := re.fullmatch(
                r"(.{2,52}?) (?:to visit|to travel to|to arrive in|will visit|will travel to|leaves for|arrives in|arrived in|reaches|reached|is visiting) ",
                before,
            )
        )
        and not re.search(
            r"\b(?:and|or|from|meets|on|in|during|to|is|has|visiting)\b|[,:;]", stop[1]
        )
    ):
        candidates = [
            ("destination", "travel", entity + " on " + stop[1] + "’s itinerary")
        ]
    ideas = []
    for key, style, clue in candidates:
        if re.search(
            "\\b(?:was is|are was|were was|Games is|Championships is|who was will|was was)\\b",
            clue,
        ):
            clue = re.sub("\\b(Games|Championships) is\\b", "\\1 are", clue)
        if clue.startswith(("Country whose", "State whose", "City whose")) and (
            not re.search(
                "\\b(?:reviewed|is|are|has|have|was|were|had|will|won|rose|fell|begins?|ends?|wins?|sends?|hosts?|lands?|rises?|falls?|leads?|falls?|gets?|receives?|extends?|starts?|surpass\\w*|adds?|gains?|reaches|climb\\w*|cross\\w*|signs?|inaugurates?|visits?|attends?|conducts?|exports?|records?|captur\\w*|retains?|qualif\\w+|dominate\\w*|defeat\\w*|secure\\w*|launch\\w*|backs?|becomes?|opens?|faces?|meets?|dips?|goes|saw|drop\\w*|reduce\\w*|approves?|clears?|propose\\w*|observes?|hit|played|reclaim\\w*|boost\\w*|clinches|decides?|returns?|grew|grew|lifts?|reached|played|clinched|expands?)\\b",
                clue,
                re.IGNORECASE,
            )
        ):
            continue
        if re.search(
            " in the dateline for | · State · | that hosted hosted | whose .* that |where .* was was | where .* where | who .* who |Host city for .* set to",
            clue,
        ):
            continue
        if key in {"where", "venue", "host"} and re.search(
            "\\b(?:and|or|in|of|for|as|the|on|from|or|by|to|has|is|at|India and|are|were|between|opens|ends|wins|hosts|announces|inaugurates|signs|said|take|sets|holds|launches|concludes)\\b$",
            before.rsplit(" ", 2)[0],
            re.IGNORECASE,
        ):
            continue
        ideas.append((key, style, clue))
    if (
        not entity
        and (not after)
        and (
            person := re.fullmatch(
                "(.{2,50}) (honours|congratulates|welcomes|meets|felicitates|honoured|met|appoints|names|welcomed) ((?:[A-Z][a-z]+ ){1,2})",
                before,
            )
        )
    ) and (not re.search("[:;,]| and | visits | at | over | will | to ", person[1])):
        forms = {
            "honours": "honoured",
            "congratulates": "congratulated",
            "welcomes": "welcomed",
            "meets": "met",
            "felicitates": "felicitated",
            "honoured": "honoured",
            "met": "met",
            "appoints": "appointed",
            "names": "named",
            "welcomed": "welcomed",
        }
        ideas.append(
            (
                "name",
                "person",
                "Last name of "
                + person[3].strip()
                + ", "
                + forms[person[2]]
                + " by "
                + person[1],
            )
        )
    if (
        entity in {"City", "Country", "State"}
        and (where := re.fullmatch("(.{3,59}) (?:in|at) ", before))
        and (
            when := re.fullmatch(
                " ((?:on|from|during) (?:[A-Z][a-z]{2,12} [0-9]{1,2}(?: to [0-9]{1,2})?|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday))",
                after,
            )
        )
    ) and (
        re.search(
            "\\b(?:was held|took place|scheduled|kicks off|held|starts|opens|begins|to be held|concludes|ends)$",
            where[1],
        )
        and (
            not re.search(
                "[,;:]|\\b(?:and|was|is|are|opens|visits|meets)\\b",
                where[1].rsplit(" ", 2)[0],
            )
        )
    ):
        topic = re.sub(
            " (?:to be held|held|concludes|starts|ends|opens|begins|kicks off|was held|took place|scheduled)$",
            "",
            where[1],
        )
        re.sub("^(on|from) ", "", when[1])
        if re.fullmatch(
            ".{3,61}(?:Championships?|Games|Cup|Summit|Conference|Session|Festival|Exhibition|Conclave|Symposium|Awards|Convention|Forum|Ceremony|Tournament|Meet|Parade|Marathon)",
            topic,
        ):
            ideas = [("calendar", "location", entity + " listed for " + topic + after)]
    if (
        not before
        and entity
        and after.startswith(" to ")
        and re.match(
            "to (?:host|stage|welcome|launch|hold|organise|sign|chair|receive|showcase|send|visit|open|organize)\\b",
            after.strip(),
            re.IGNORECASE,
        )
    ):
        ideas.append(("planned", "event", entity + " set" + after))
    # Preserve headline modality for a planned action. Require a named
    # role as the grammatical subject, and retain the entire predicate.
    if (
        entity in {"Country", "State", "City"}
        and not before
        and (
            plan := re.fullmatch(
                r" (Assembly|Government|Governor|President|Parliament|Council|Cabinet) to (hold|host|attend|open|review|meet|visit|chair|launch|present|consider|introduce) (.{4,62})",
                after,
            )
        )
    ):
        ideas = [
            (
                "agenda",
                "relationship",
                f"{entity} whose {plan[1]} is due to {plan[2]} {plan[3]}",
            )
        ]
    if ideas:
        return ideas[:1]
    if not after and len(before.split()) < 3:
        return ideas
    return ideas + [
        ("mask", "blank", (entity + " · " if entity else "") + before + "___" + after)
    ]


GENERIC = frozenset(
    """ACTOR AIR AIRPORT ANNOUNCE ANNUAL AREA ASSEMBLY AWARDS BANK BILL BILLS BOARD BRONZE BROWN
BUDGET BUS BUSINESS CABINET CAPITAL CAPTAIN CHAIRS CHESS CITY COLD COMMAND COMMITTEE
COMMON CONGRESS CONSUMER COUNCIL COUNTRY COURT CRUISE CULTURE CURRENCY CYCLONE DATA DEPUTY
DEVELOP DIAMOND DISTRICT DOLLAR DOLLARS DRAFT DUTY EFFORTS EVENT FANS FESTIVAL FINAL FIRST
FLOOR FOG FOOT FORCE GAMES GOAL GOING GOLD GOVERNMENT GRANTS GROUND GROUP HALL HALT HEALTH
HEAT HELP HIGHER HIGHLIGHT HIGHWAY HOUSE INCOME INDIA INDIAN INDUSTRY ISLAND JOIN JOINT
JUPITER LAKE LAUNCH LAWS LEADER LEADERS LEAGUE LEGAL LIBRARY LOK LUNAR MARKET MAX MEDALS
MEET MEETING MEETINGS METAL MINES MINISTER MINISTRY MONSOON MOON MUSEUM NATIONAL NEW NEWS
OCEAN OFFICE OLD PLANET PLANT PLATFORM PLAYER POET PORT POWER PRESIDENT PRIZE PUBLIC RAIL
RAJYA RAMP RANK REGIONAL REVIEW RIVER ROAD SAFETY SAYS SCREEN SECTOR SHOOTING SHOW SILVER
SOCIAL SOLAR SOURCE SOUTH SPACE SPEAKER SPEECH SPENDING SPORT SPORTS SPRING STAFF STATE
STATES STATION STEEL SUMMIT SUN SYSTEM TALK TALKS TEAM TEAMS TEMPLE TEMPLES TIGER TRADE
TRAIN TRAINING TRAINS TRANSPORT TRAVELS TROPHY TRUST UNION UPDATES VILLAGE VISION WEATHER
WEEK WINNER WINTER WOMEN WORLD YEN YOUTH ZONE""".split()
)


def candidates(a: Article, counts: Counter) -> list[Pair]:
    if not safe(a.title + " " + a.body) or re.search(
        r"\b(?:tox(?:ic|icity)|gunshot|custody|detained|molested|wounded|mourning|ambush|lost lives|mishap|crackdown|shot dead|trafficked|fatal|coffins?|hostilit\w*|perish\w*|missile|blasts|explo[ds]\w*|remains missing|apprehends?|apprehended)\b",
        a.title + " " + a.body,
        re.IGNORECASE,
    ):
        counts["sensitive story"] += 1
        return []
    heads = {t.upper() for t in TOKEN.findall(a.title)}
    pairs = []
    for i, line in enumerate(lines(a)):
        if i and (not line.endswith((".", "!", "?"))):
            continue
        clause = re.sub("\\b(?:govt|Govt)\\b", "government", clean(line)).rstrip(".!")
        if (
            not complete(clause)
            or not safe(clause)
            or re.search(
                "[?;]|\\s[-–—]\\s|(?:^|\\s)[a-z]$|['‘]$|\\b(?:[0-9]+|[A-Z])[:]\\s*$",
                clause,
            )
        ):
            counts["incomplete or unsuitable clause"] += 1
            continue
        if (
            re.search(
                "\\b(?:the event|the meeting|the games|the occasion|the project|the development|the deal|the ministry|the summit|the ceremony|the tournament|the initiative|the match|the programme|the award|the visit|the campaign|the scheme|the state|the city|the minister|the festival|the country|the competition|the incident|in (?:a|the) statement|the pact|the official|the two sides|the same|the two teams|the report|the agreement|the championship)\\b",
                clause,
                re.IGNORECASE,
            )
            or re.search(
                "[a-z]\\d|[A-Za-z]: |(?:air force|air command|air pollution) command",
                clause,
            )
            or clause.startswith(("It ", "They ", "He ", "She "))
        ):
            counts["dependent reference"] += 1
            continue
        terms = list(TOKEN.finditer(clause))
        if len(terms) < 4 or len(terms) > 16:
            continue
        for j, m in enumerate(terms):
            name = m[0]
            word = name.upper()
            label = hint(word, clause)
            if word in {"APPLE", "INDIGO", "AMAZON", "GOOGLE"} and not re.search(
                r"\b(?:CEO|company|shares|airline|chief|devices?|software|tech|service|retail|cloud|products?|software|flight|flights|phone)\b",
                clause,
                re.IGNORECASE,
            ):
                continue
            if (
                word in {"DELHI", "INDIA", "MODI", "YOUTH"}
                and re.search(
                    r"Khelo India|Fit India|New India|Khelo Bharat|Make in India",
                    clause,
                    re.IGNORECASE,
                )
                and word == "INDIA"
            ):
                continue
            if not label and word in GENERIC:
                continue
            if label in {
                "Space",
                "Event",
                "On screen",
                "Office",
                "Industry",
                "River",
                "Environment",
                "Transport",
                "Weather",
                "Currency",
                "Metal",
            }:
                if label == "Metal" and re.search(
                    "medal|tally|championship", clause, re.IGNORECASE
                ):
                    label = "Medal colour"
                elif word == "SOLAR" and re.search(
                    "\\b(?:rooftop|energy|power|panels?|installation)\\b",
                    clause,
                    re.IGNORECASE,
                ):
                    label = "Energy source"
                elif label == "Currency" and word not in {"POUND", "POUNDS"}:
                    label = "Currency"
                elif label == "River" and re.search(
                    "river|basin|ghat", clause, re.IGNORECASE
                ):
                    label = "River"
                elif word == "ISRO" or word == "NASA":
                    label = "Agency"
                else:
                    continue
            if label in ("State", "Country", "City") and (
                re.search(
                    "\\b(?:Saudi|South|North|West|East|Sri|Himachal|Uttar|Tamil|Arunachal|Madhya|Andhra) $",
                    clause[: m.start()],
                )
                or clause[m.end() :].startswith(
                    (
                        " Pradesh",
                        " Nadu",
                        " Arabia",
                        " Bengal",
                        " Africa",
                        " Korea",
                        " Lanka",
                    )
                )
            ):
                continue
            if (
                len(set(word)) < 3
                or not 3 <= len(word) <= 9
                or word in VETO
                or (word in STOP and (not label))
            ):
                counts["unsuitable token"] += 1
                continue
            if word in {"INDIA", "INDIAN", "GAMES", "YOUTH"} and re.search(
                "\\b(?:Khelo|Fit|Digital|Youth|Make in|All|Hockey|New|Bank of|Railways|Air|Bank of|Reserve Bank of) India\\b",
                clause,
                re.IGNORECASE,
            ):
                continue
            if (
                word
                in frozenset(
                    """AMIT DELHI GAMES GANDHI GOYAL INDIA MARK NATH RAJ SHAH SINGH""".split()
                )
                and clause.count(name) > 1
            ):
                continue
            if not label and (
                not name.istitle()
                or len(word) < 4
                or (not j)
                or name.endswith(("ing", "ed", "tion", "ment"))
                or (word not in heads and (not i))
            ):
                continue
            if label in {"City", "State", "Country"} and (not name.istitle()):
                continue
            if label == "Company" and (
                not name.istitle()
                or not re.search(
                    "CEO|company|tech|phone|launch|shares|airline|software",
                    clause,
                    re.IGNORECASE,
                )
            ):
                continue
            if word == "JAMMU" and re.search(r"Jammu (?:and|&) Kashmir", clause):
                continue
            if word == "DELHI" and re.search(r"New Delhi", clause):
                label = ""
            if label == "Sport" and a.topic != "sports":
                continue
            if i and (
                not (heads - STOP - {word}).intersection(t[0].upper() for t in terms)
            ):
                continue
            if re.search(
                "\\b(?:New|South|North|West|East|Prime|Chief|Smt|Sri|Dr|Mr|Lt|Gen|Shri)\\s+$",
                clause[: m.start()],
            ) and (not label):
                continue
            if re.search(
                "\\b(?:New|South|North|West|East|union|prime|chief|international|minister|assembly|news|district|authority|board|supreme|day|foundation|centre|capital|development|national|games|india|indian|industry|india|police|security|bill|convention|command|economic|major|tribunal|session|number|leader|foreign|office|event|congress|seminar|country|house|minister|public|project|members|head|energy|awards?|mentoring|conclave|affairs|justice|mission|general|service|local|trophy|campaign|chief|honour|global|operation|power|launch|commission|scheme|office|district|annual|welfare|conference|report|minister|markets?|system|board|summit|group|education|school|union|force|justice|economic|project|embassy|farmers|area|party|minister|member|sector|works|staff|rural|rights|governments?|winter|young|cold|day)\\b",
                name,
                re.IGNORECASE,
            ) and (not label):
                continue
            prefix, suffix = clause[: m.start()], clause[m.end() :]
            if any(
                k in clause
                for k in ["…", "...", " : ", " :", " - ", ",,", " &#", "|", "//"]
            ) or clause.endswith(("’", "‘", "”", "–", ":", ">")):
                continue
            if re.search(
                r"\b(?:Delhi|Korea|Andhra|United|chief|India|Delhi|Khelo|chief|new|Pradesh|New|South|West|Sri|Tamil|East|Virat|Narendra) ___",
                prefix + "___",
                re.IGNORECASE,
            ) and word in {
                "INDIA",
                "DELHI",
                "END",
                "NADU",
                "INDIAN",
                "LANKA",
                "KOREA",
                "STATES",
                "AFRICA",
                "PRADESH",
                "BENGAL",
            }:
                continue
            if any(c in clause for c in ["“", "”", "‘", "% of ___"]) or re.search(
                r"\b(?:PM|CM|CEO|Governor|Shri|President|Dr|Prof|Justice|Minister) (?:[A-Z]\.? ){1,2}$",
                prefix,
            ):
                continue
            if (
                not label
                and name
                in "Articles Open Champions Primary Foreign Upper Teams Apex Farmers Energy Union Flag Retains Finance Cultural Defence Action Health Movement Prize National Order Rights Welfare President Jammu Market Action Supply First Chief House Entrepreneurship Champions Championship Indian Winter Kashmir Office Minister Assembly India Global".split()
            ):
                continue
            if (
                label == "Sport"
                and word in {"SHOOTING", "SHUTTLE", "MATCH"}
                and not re.search(
                    "rifle|pistol|medals|medal|championship", clause, re.IGNORECASE
                )
            ):
                continue
            if not label and (
                name
                in frozenset(
                    """Airport BJP Baat Bharat Bharatiya Bill Birthday Centre Chief Class District Final Gandhi
Host Leader Mann Nadu Nation Parliament Prime Sabha Sardar Scheme Secretary Sector Shah
Shri Singh Smt State Talks Trains Youth""".split()
                )
                or not re.search("[a-z]", name)
            ):
                continue
            if label in {"State", "City", "Country"} and re.search(
                "\\b(?:East|West|South|North|Sri|Saudi|Arunachal|Tamil|Uttar|Madhya|New) $",
                prefix,
            ):
                continue
            if len(re.findall("\\b[A-Z][a-z]+", clause)) > 10:
                continue
            if len(re.findall("\\b(?:and|or|,)\\b", clause)) > 3:
                continue
            if not label and (
                not any(
                    t[0].istitle()
                    and t[0].upper() not in STOP
                    and (t[0].upper() != word)
                    for t in terms
                )
            ):
                continue
            depth = "headline" if not i else "echo" if word in heads else "detail"
            if not label and (
                name.startswith(("Shri", "Smt"))
                or (
                    re.search(
                        "\\b(?:Minister|PM|Shri|Mr|Mrs|Dr|Justice|President|Honourable|Union|Ms|Prof)$",
                        prefix.rstrip(),
                        re.IGNORECASE,
                    )
                    and (not re.match(" [A-Z][a-z]+", suffix))
                )
            ):
                continue
            if re.search(
                "\\b(?:in [A-Z][a-z]+ and|(?:West|New|South|North|East|other|near|Tamil|Sri|Himachal|Madhya|Andhra|Jammu and|Uttar) )$",
                prefix,
            ) and name in frozenset(
                """Africa Arabia Bengal Carolina Delhi Kashmir Korea Lanka Mumbai Pradesh""".split()
            ):
                continue
            if (
                label in {"Country", "City", "State"}
                and re.match(
                    " (?:Bank|Airlines|Television|Railways|Air|Police|Inc|University|Post|Gate|Open|Times|Pradesh|Games|Airport|Youth|Nagar)\\b",
                    suffix,
                )
                and (
                    not re.search(
                        "\\b(?:Police|Assembly|team|government|govt)\\b", suffix
                    )
                )
            ):
                continue
            if (
                not label
                and re.search(
                    "\\b(?:air|of|through|from|in|for|at|by|and|or|to|the) $",
                    prefix,
                    re.IGNORECASE,
                )
                and (not re.search("\\b(?:in|at|to|from) $", prefix, re.IGNORECASE))
                and (not re.match(" [A-Z]", suffix))
            ):
                continue
            for relation, style, clue in proposals(clause, label, prefix, suffix):
                if style == "blank" and re.search(
                    "(?:\\b(?:Minister|Mr|Ms|Dr|Shri|Mrs|Smt|Prime|Prof|President|Captain|Justice|CM|PM) ___$|\\b(?:PM|Chief|Prime|Minister|Govt|MP|VP|CS|CM|Dr)\\.?\\W*$|[A-Za-z]\\d\\d(?:st|nd|rd|th)|^___ (?:has|will|is|are|was|from|says)\\b|…|\\b[A-Z]\\.$)",
                    clue,
                ):
                    continue
                if relation == "mask" and (
                    re.search(
                        "\\b(?:the|a) (?:main|next|next phase|Indian|National) ___ (?:under|in|from|to)\\b|___ (?:to|says?) (?:make|do|take|hold|review|lead|attend|speak at|address|inaugurate|present|join) (?:a|an|the|with|at|on)\\b|^___ | ___ (?:also|has|gave|will|would|can|will|may)\\b",
                        clue,
                    )
                    and (not label)
                ):
                    continue
                if re.search(
                    "\\b(?:elected|set for|set to|is set to) (?:that|is)\\b|(?:\\d)\\s+department$|\\b(?:with|in|of|to|the|and|at|on|by) (?:Mr|Dr|Shri|Prof)\\.?$|\\b(?:Mr|Dr|Shri|Prof)\\.? ___(?! [A-Z][a-z])|\\b(?:Khelo|Air|New) ___\\b|^[A-Z]+: [A-Z]|[0-9]th ___$|\\b(?:US|UK|Sri) ___\\b|(?:is|are) (?:launched|held|concluded) today\\b",
                    clue,
                ):
                    continue
                if word in folded(clue) or leak(word, clue):
                    counts["answer leak"] += 1
                    continue
                if (
                    not safe(clue)
                    or len(clue) > 100
                    or (not complete(clue))
                    or (clue.count("___") > 1)
                    or ("___’s" in clue and (not suffix[2:].strip()))
                ):
                    counts["unreadable"] += 1
                    continue
                if (
                    len(
                        {
                            v
                            for v in re.findall("[a-zA-Z]{4,}", clue)
                            if v.upper() not in STOP
                        }
                    )
                    < 2
                ):
                    counts["insufficient anchors"] += 1
                    continue
                quality = round(
                    1.2
                    + 0.45 * bool(label)
                    + 0.40 * (depth == "detail")
                    + 1.65 * (style != "blank")
                    + 0.24 * (4 <= len(word) <= 7)
                    + 0.2 * (len(clue) < 76)
                    - 0.2 * clue.count(",")
                    - 0.15 * bool(re.search("Smt|Shri|Minister", clue))
                    - 0.2 * (word == "INDIA"),
                    3,
                )
                pairs.append(
                    Pair(
                        word,
                        clue,
                        a,
                        depth,
                        i,
                        m.start(),
                        quality,
                        style,
                        relation,
                        clause,
                    )
                )
    return pairs


def prove(pair: Pair) -> bool:
    """Reconstruct each claim and its exact typed substitution independently of its saved offset."""
    if not re.fullmatch("[A-Z]{3,9}", pair.answer) or leak(pair.answer, pair.clue):
        return False
    if not (0 <= pair.line < len(lines(pair.article))):
        return False
    token = pair.span[pair.offset : pair.offset + len(pair.answer)]
    return token.upper() == pair.answer and pair in candidates(pair.article, Counter())


def extract(items: list[Article], stats: Counter | None = None) -> list[Pair]:
    counts = Counter() if stats is None else stats
    pool: dict[tuple[str, str, str], Pair] = {}
    for a in items:
        for pair in candidates(a, counts):
            key = a.url, pair.answer, pair.clue
            if key not in pool or pool[key].quality < pair.quality:
                pool[key] = pair
    # Reserve at least one substantive context beyond the hint. Ambiguous masks
    # are discarded when two same-length fills fit the identical clue.
    readings: dict[tuple[str, int], set[str]] = {}
    for item in pool.values():
        readings.setdefault((item.clue.lower(), len(item.answer)), set()).add(
            item.answer
        )
    accepted = [
        item
        for item in pool.values()
        if len(readings[item.clue.lower(), len(item.answer)]) == 1
    ]
    counts["ambiguous alternative"] += len(pool) - len(accepted)
    counts["eligible pairs"] = len(accepted)
    return sorted(accepted, key=lambda p: -p.quality)
