
""























from __future__ import annotations

import re
from collections.abc import Sequence

from package_content import carrier_patterns   
from shared_category_registry import REGISTRY_28



PARSED = "PARSED"                      
PARSED_PARTIAL = "PARSED_PARTIAL"      
TEXT_LAYER_ABSENT = "TEXT_LAYER_ABSENT"  


_MIN_MEANINGFUL_CHARS = 40
_MIN_MEANINGFUL_WORDS = 8









_SAMPLE_MARKERS = (
    "based on a sample estimate",
    "building estimate summary guide",
    "provided for reference only",
    
    
    
    
    
    
    "guide to understanding your property estimate",
    "guide_example",
)
_PAGE_SPLIT = re.compile(r"Page:\s*\d+", re.I)
_PLACEHOLDER = re.compile(r"^[0\-\s]*$|^0{2}-0{4}-0{3}$|smith,\s*joe", re.I)


def _strip_sample_pages(text):
    ""
    chunks = _PAGE_SPLIT.split(text)
    kept = [c for c in chunks if not any(m in c.lower() for m in _SAMPLE_MARKERS)]
    return "\n".join(kept) if kept else text


def _is_placeholder(value):
    v = (value or "").strip()
    if not v:
        return True
    if _PLACEHOLDER.match(v):
        return True
    return v.replace("-", "").replace("0", "").strip() == ""      







_HEADER_LABELS = [
    ("claim_number", (r"claim\s*(?:number|no\.?|#)", )),
    ("policy_number", (r"policy\s*(?:number|no\.?|#)", )),
    ("price_list", (r"price\s*list", )),
    ("type_of_loss", (r"type\s*of\s*loss", )),
    ("date_of_loss", (r"date\s*of\s*loss", )),
    ("deductible", (r"deductible", )),
    ("insured", (r"insured", )),
    ("loss_address", (r"property", )),
]

_CARRIERS = [
    ("State Farm", r"state\s*farm"),
    ("Allstate", r"allstate"),
    ("Liberty Mutual", r"liberty\s*mutual"),
    ("Safeco", r"safeco"),
    ("Farmers", r"farmers\s+insurance"),
    ("USAA", r"\busaa\b"),
    ("Travelers", r"travelers"),
    ("Nationwide", r"nationwide"),
    ("American Family", r"american\s*family"),
    ("Chubb", r"\bchubb\b"),
    ("Shelter", r"shelter\s*insurance"),
    ("Auto-Owners", r"auto[-\s]?owners"),
    ("Farm Bureau", r"farm\s*bureau"),
]

_ADDRESS_TAIL = re.compile(r"^[A-Za-z .'-]+,\s*[A-Z]{2}\s*\d{5}(?:-\d{4})?\s*$")
_STOP_LABELS = re.compile(
    r"^\s*(home|cellular|phone|work|email|e-mail|estimate|claim|policy|price|type|date|deductible|insured)\b",
    re.I)


def _find_header(rows, sections):
    """rows: _field_rows. A field with its own row comes before one that stands beside another; one under a heading for somebody else's claim or cover
    (sections) counts only when the file gives it nowhere else."""
    header, beside, theirs = {}, {}, {}
    for idx, row in enumerate(rows):
        line = row["text"].strip()
        if not line:
            continue
        into = theirs if sections[idx] and sections[idx]["block"] else header if row["first"] else beside
        for field, patterns in _HEADER_LABELS:
            if field in into:
                continue
            for pat in patterns:
                m = re.match(rf"^\*?\s*{pat}\s*[:\-]\s*(.+)$", line, re.I)
                if not m:
                    continue
                value = m.group(1).strip()
                if not value or _is_placeholder(value):
                    continue                                   
                if field == "loss_address":
                    
                    parts = [value]
                    for nxt in [r["text"] for r in rows[idx + 1:idx + 40] if r["first"] and r["row"] - row["row"] in (1, 2)]:
                        nxt = nxt.strip()
                        if not nxt or _STOP_LABELS.match(nxt):
                            break
                        if _ADDRESS_TAIL.match(nxt):
                            parts.append(nxt)
                            break
                    into[field] = ", ".join(parts)
                else:
                    into[field] = value
                break
    return {**theirs, **beside, **header}


# FRAME ANDUI1 (P3-READ-01) / ANDINT1 (N4): the carrier is what the file says about itself: its "Carrier:" label and its letterhead. A label that
# only holds template words states nothing. A letterhead naming another insurer than the label is a question for the user, never a choice made
# here. FRAME ANDINT2 (F1): a letterhead is a line that holds a company name and nothing else. FRAME ANDINT3 (N1 to N3): it also has to stand
# where a letterhead stands. Under another party (an adjuster, cc, mortgagee, prior coverage), inside a sentence, a note, an address or the line
# items it is that text's word, not the carrier's. What cannot be told is left blank. A label's own text is kept whole.
# FRAME ANDINT4 (Q4-1): the place decides, not a list of titles. Between the last structural boundary (a filled claim field, a total, a page start)
# and a letterhead only neutral lines may stand: a document title, a date, a whole document field with its own number, another letterhead's address.
# Any other line, known title or not, blank or filled, is somebody else's, and the company under it is theirs.
# FRAME ANDINT5 (Q5-1, Q5-2): three kinds of evidence. The claim's own: its carrier label, and a letterhead. Somebody else's, proven: under a known
# party or a heading for other cover; it fills nothing and disputes nothing. Unresolved: an insurer alone under a line nobody can place; it fills
# nothing either, but it does dispute a letterhead that no label confirms.
# FRAME ANDINT6 (A6-1 to A6-7): the name is given as printed; the list below only compares names. A row is read field by field before anything else.
# A carrier label counts where it stands in the claim's own part of the file; under a heading FRAME cannot place it is left out, and the page says so.
_CARRIER_WORD = r"(?:(?:insurance\s+)?carrier|insurer|insurance\s+company)(?:\s+name)?"
_CARRIER_LABEL = re.compile(rf"^\s*\*?\s*{_CARRIER_WORD}\s*:\s*(\S.*)$", re.I)
_CARRIER_HEADING = re.compile(rf"^\s*\*?\s*{_CARRIER_WORD}\s*:?\s*$", re.I)
_FIELD_WORDS = "|".join(p for _f, pats in _HEADER_LABELS for p in pats)
_OTHER_LABEL = re.compile(rf"^\s*\*?\s*(?:{_FIELD_WORDS})\s*[:\-]", re.I)
_ADDRESS_LABEL = re.compile(r"^\s*\*?\s*(?:insured|property|(?:\w+\s+)?address|location)\s*[:\-]", re.I)      # their value may run on below
_NEXT_LABEL = re.compile(rf"\s+\*?\s*(?:{_FIELD_WORDS})\s*:.*$", re.I)
_PEOPLE = (r"adjust[eo]rs?|agents?|agency|claims?\s+(?:rep(?:resentative)?s?|contact|handler|examiner|specialist|manager)|(?:carrier\s+)?representative|estimator|"
           r"appraiser|inspector|examiner|contact|contractor|mortgagees?|mortgage\s+(?:company|holder|lender)|lien\s*-?\s*holders?|loss\s+payees?|"
           r"additional\s+insureds?|lender|attorney|attn|attention|cc|c/o|cop(?:y|ies)\s+to|(?:mail|send|sent|remit|submit(?:ted)?|payable|refer(?:red)?)\s+to|"
           r"(?:prepared|written|reviewed|approved|inspected|assigned|estimated)\s+(?:by|for|to)")
_FORMER = r"(?:prior|previous|former|other|secondary|additional|expired|cancell?ed)\s+(?:coverages?|carriers?|insurers?|insurance|polic(?:y|ies))|previously|formerly"
_PARTY = re.compile(rf"^\W*(?:(?:the|your|our|insurance|claims?|field|desk|staff|public|independent|company|outside|inside|assigned|listing|local|carrier|"
                    rf"first|second|primary)\s+){{0,3}}(?:{_PEOPLE}|{_FORMER})(?![\w'\u2019])", re.I)
_FORMER_SECTION = re.compile(rf"^\W*(?:{_FORMER})(?:\s+(?:information|details|history))?\s*$", re.I)      # a section title, no colon
_ANY_LABEL = re.compile(r"^\W*([A-Za-z][^:]{0,60}):(?!//)")
_DATE = (r"(?:\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})"
         r"(?:,?\s+\d{1,2}:\d\d(?:\s*[ap]\.?m\.?)?)?")
_DATE_LINE = re.compile(rf"^\W*{_DATE}\W*$", re.I)
_DOCUMENT_FIELD = re.compile(r"^\W*(?:(?:our|your)\s+)?(?:estimate|file|form|report|version|document|reference|ref|job|project|invoice)\.?(?:\s*(?:number|no\.?|#|id|code|name|version))?"
                             r"\s*:\s*(?=\S*[\d_])\S+\s*$", re.I)                    # the whole label, and its own number or code: anything else is somebody's
_DATE_FIELD = re.compile(rf"^\W*(?:(?:estimate|report|file)\s+)?(?:date|time)(?:\s+(?:entered|received|inspected|completed|printed|prepared|contacted))?\s*:\s*{_DATE}\s*$", re.I)
_CLAIM_FIELD = re.compile(r"^\s*\*?\s*(?:(?:claim|policy)\s*(?:number|no\.?|#)|date\s+of\s+loss)\s*#?\s*\S*\d\S*\s*$", re.I)      # printed without its colon
_TITLE_NOUN = frozenset("estimate estimates statement report summary worksheet claim claims".split())
_TITLE_START = re.compile(r"\b(?:" + "|".join(sorted(_TITLE_NOUN)) + r")\b", re.I)
_TITLE_WORD = _TITLE_NOUN | frozenset("loss losses draft final copy record of the your our building dwelling property roof roofing repair repairs insurance "
                                      "department dept office center centre central service services".split())
_JOINED = re.compile(r"(?:[,;/&(\-\u2013\u2014]|(?<!\w)(?:with|by|for|from|per|to|of|the|(?-i:a)|an|and|or|at|via|than|as|is|was|are|were|in|on|under|through|like|versus|vs|using|"
                     r"including|against|c/o|attn))\s*$", re.I)      # a line that ends so goes on in the next
_PAGE_LINE = re.compile(r"^\W*page\s*:?\s*\d+(?:\s+of\s+\d+)?(?:\s*\[FRAME\])?\W*$", re.I)
_PAGE_WORDS = re.compile(r"[\s|,\-\u2013]*\bpage\s*:?\s*\d+(?:\s+of\s+\d+)?\s*$", re.I)
_TABLE_HEAD = re.compile(r"^\s*(?:description\b.*\b(?:quantity|qty|unit)|quantity\s+unit)", re.I)
_TOTAL_LINE = re.compile(r"^\s*(?:grand\s+total|line\s+item\s+totals?|area\s+totals?|totals?)\b", re.I)
_GRAND_TOTAL = re.compile(r"^\s*grand\s+total\b.*\d", re.I)
_CONTACT_WORD = r"(?:(?:tele)?phone|tel|ph|fax|cell(?:ular)?|mobile|toll[\s\-]*free|e-?mail|web\s*site|web|url)\b\.?(?:\s*(?:number|no\.?|#))?"
_CONTACT_LINE = re.compile(rf"^\W*(?:(?:claims?|office|main|customer)\s+)*(?:{_CONTACT_WORD}\s*:?\s*)?(?:\(?\d{{3}}\)?[\s.\-]\d{{3,4}}\b.*|1[\s.\-]\(?\d{{3}}.*|www\.\S+|\S+@\S+)\s*$", re.I)
_STREET = re.compile(r"^\s*(?:\d+\s+[A-Za-z]|p\.?\s*o\.?\s*box\b)", re.I)
# what may go on below an Insured or Property value: an address, or a bare phone number, e-mail or web address. Whole lines only.
_PHONE = r"(?<![\w+])(?:\+?1[\s.\-]{0,3})?(?:\(\d{3}\)|\d{3})[\s.\-]{0,3}\d{3}[\s.\-]{0,3}\d{4}(?!\w)"
_VANITY = r"(?<!\w)1[\s.\-]\(?8\d\d\)?[\s.\-][A-Za-z0-9][A-Za-z0-9\-]{5,10}(?!\w)"            # 1-800-EXAMPLE
_EXTENSION = r"(?:ext(?:ension)?\b\.?|x)\s*[:#]?\s*\d{1,6}\b"
_MAIL = r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+"
_WEB = r"(?:https?://|www\.)[^\s<>()]+"
_TOWN = r"[A-Za-z][A-Za-z .'\-]{0,40},?\s+[A-Za-z]{2}\.?\s+\d{5}(?:-\d{4})?"
_UNIT = r"(?:(?:apt|apartment|unit|suite|ste|lot|bldg|building|floor|room|rm|space)\b\.?\s*#?|#)\s*(?:\d[\w\-]{0,5}|[A-Za-z]\d{0,4})"
_STREET_LINE = (r"\d+[A-Za-z]?(?:[\-/]\d+)?\s+(?:(?:[\w.'\-]+\s+){0,5}?(?:st|street|ave|avenue|rd|road|ln|lane|dr|drive|blvd|boulevard|ct|court|cir|circle|way|pl|place|pkwy|parkway|"
                r"hwy|highway|ter|terrace|trl|trail|loop|sq|square|plaza|row|run|path|pike|alley|cv|cove|xing|crossing|point|broadway)\b\.?"
                r"|(?:[\w.]+\s+){0,2}?(?:(?:county|state|farm)\s+(?:road|route|highway)|route|rte|highway|hwy|cr|sr|fm|us)\s+\d+[A-Za-z]?)(?:\s+(?:[ns][ew]?|[ew]|north|south|east|west)\b\.?)?")
_RUNS_ON = re.compile(rf"^\W*(?:(?:{_STREET_LINE}|p\.?\s*o\.?\s*box\s*\d+)(?:[,\s]+{_UNIT})?(?:[,\s]+{_TOWN})?|{_UNIT}(?:[,\s]+{_TOWN})?|{_TOWN}|\d{{5}}(?:-\d{{4}})?|u\.?s\.?a\.?|united\s+states(?:\s+of\s+america)?"
                      rf"|{_PHONE}(?:[\s,]*{_EXTENSION})?|{_MAIL}|{_WEB})\W*$", re.I)
_PERSON = re.compile(r"^\s*(?:(?:mr|mrs|ms|dr)\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][A-Za-z'\u2019\-]+\s*$")
_UNSTATED = re.compile(r"^(?:unknown|n\s*/?\s*a|none|tbd|to\s+be\s+determined|pending|"
                       r"not\s+(?:stated|provided|known|available|listed)|\?+)\.?$", re.I)
_TEMPLATE_WORDS = frozenset("your the my our a an of enter insert type select choose add fill in name insurance insurer carrier company "
                            "provider here".split())
_FIRST_ITEM = re.compile(r"^\s*\*?\s*\d{1,3}\.\s+\S")
_COMPANY_WORDS = re.compile(r"\bs\.\s?i\.|\b(?:insurance|assurance|company|companies|co|inc|corp|corporation|llc|ltd|fire|and|casualty|mutual|group|general|property|"
                            r"claims?|department|the|of|automobile|lloyds|indemnity|vehicle|personal|home|marine|exchange|america|surety|guaranty|reciprocal|underwriters|county)\b|[^a-z]", re.I)
_COMPANY_END = re.compile(r"\b(?:insurance|assurance|company|companies|co|inc|corp|corporation|llc|casualty|mutual|group|indemnity|exchange|lloyds)\b", re.I)
_AFTER_NAME = re.compile(r"(?:[\s|,\-\u2013\u2022\u00b7]*(?:p\.?\s*o\.?\s*box\s*\d.*|www\.\S.*|\(?\d{3}\)?[\s.\-]\d{3}[.\-]\d{4}.*|1[\s.\-]\d{3}[\s.\-].*))$", re.I)      # its own address
_GROUP_OF = re.compile(r"[\s,(\-\u2013]+an?\s+(.{3,40}?)\s+(?:company|affiliate|subsidiary)\W*$", re.I)      # "Safeco Insurance, a Liberty Mutual company"


def _known_carriers(text):
    low = text.lower()
    return [name for name, pat in _CARRIERS if re.search(pat, low)]


_SAME_WORD = {"co": "company", "ins": "insurance", "corp": "corporation", "inc": "incorporated"}


def _name_words(name):
    """A name's words, only to compare two names: never shown."""
    return [_SAME_WORD.get(w, w) for w in re.findall(r"\w+", name.lower().replace("&", " and ")) if w != "the"]


def _one_insurer(a, b):
    """The same name, or two names of one listed group."""
    return _name_words(a) == _name_words(b) or bool(_known_carriers(a)) and _known_carriers(a) == _known_carriers(b)


def _shorthand(name):
    """Only the group's name, perhaps with "Insurance": no company of its own."""
    rest = name.lower()
    for _name, pat in _CARRIERS:
        rest = re.sub(pat, " ", rest)
    return bool(_known_carriers(name)) and not set(re.findall(r"[a-z]+", rest)) - {"insurance", "companies", "group", "the"}


def _add(names, more):
    """Adds each insurer that is not there yet. Of one group's names the fuller printed one is kept; two different companies of it both stay."""
    for n in more:
        k = next((i for i, m in enumerate(names) if _name_words(m) == _name_words(n) or _one_insurer(m, n) and (_shorthand(m) or _shorthand(n))), None)
        if k is None:
            names.append(n)
        elif _shorthand(names[k]) and not _shorthand(n):
            names[k] = n


def _is_template_text(value):
    """[Carrier Name], <carrier>, "Your insurance company", ____ : a form nobody filled in."""
    v = value.strip()
    if re.fullmatch(r"\[.*\]|<.*>|\{.*\}|[_.\s]+", v):
        return True
    words = re.findall(r"[a-z]+", v.lower())
    return bool(words) and not re.search(r"\d", v) and all(w in _TEMPLATE_WORDS for w in words)


def _without_group(value):
    """The insurer, without the group it says it belongs to."""
    m = _GROUP_OF.search(value)
    return value[:m.start()] if m and _known_carriers(m.group(1)) and _known_carriers(value[:m.start()]) else value


def _only_company(line):
    """The known insurers on a line that holds a company name and nothing else, else []."""
    line = re.sub(r"\s+", " ", line).strip()                # its place on the page is not its length
    if len(line) > 300:
        return []
    line = _without_group(_AFTER_NAME.sub("", _PAGE_WORDS.sub("", line)))
    names = _known_carriers(line)
    rest = line.lower()
    for _name, pat in _CARRIERS:
        rest = re.sub(pat, " ", rest)
    return names if names and not _COMPANY_WORDS.sub("", rest) else []


_CLAIMS_OFFICE = re.compile(r"[\s,|\-\u2013]+(?:property\s+)?claims?(?:\s+(?:department|dept|office|cent(?:er|re)|service|services))?\W*$", re.I)


def _printed_company(line):
    """A company line's name as printed, without its address, page number, claims office or group."""
    v = re.sub(r"\s+", " ", line).strip()
    v = _without_group(_AFTER_NAME.sub("", _PAGE_WORDS.sub("", v)))
    v = _CLAIMS_OFFICE.sub("", v) if _known_carriers(_CLAIMS_OFFICE.sub("", v)) else v
    return re.sub(r"[\u00ae\u2122]", "", v).strip(" *|,;:-\u2013\u2014\u2022\u00b7")


# FRAME ANDINT6 (A6-6): a listed name may also be a slogan, a product or a first line of somebody else's. It is a letterhead alone, or with what a letterhead
# has: an address, a contact line, an office, a date, a person with a title, a sentence. Another business beside it is a question.
_LEGAL_FORM = re.compile(r"\b(?:l\.?l\.?c|inc|incorporated|corp|corporation|co|company|ltd|limited|l\.?l?\.?p|p\.?l\.?l\.?c)\b\W*$", re.I)
_OFFICE_LINE = re.compile(r"\bclaims?\b|\b(?:office|department|dept|division|cent(?:er|re)|unit|team|headquarters)\W*$", re.I)
_SENTENCE_WORD = re.compile(r"\b(?:your|you|we|our|is|are|on|in|with|since|that|like|always|when|what|who|it|to|from|by)\b", re.I)


def _business_beside(line, rows):
    """The other business under a name at the head of the file, else "". rows: the next few lines."""
    for k, row in enumerate(rows):                          # another "... Insurance" further down the same block
        if row["blank"] or row["page"]:
            break
        v = re.sub(r"\s+", " ", row["text"][:300]).strip(" *|,;-")
        if k and re.search(r"[A-Za-z] (?:insurance|assurance)$", v, re.I) and len(v.split()) <= 5 and v[0].isupper() and not _known_carriers(v) and not _ANY_LABEL.match(v) \
                and not _is_other_cover(v) == 2 and not _is_neutral(v) and not _PARTY.match(v) and not all(w in _OWN_COVER for w in re.findall(r"[a-z]+", v.lower())):
            return v
    below = rows[0] if rows else None
    if not below or below["page"]:
        return ""
    v = re.sub(r"\s+", " ", _AFTER_NAME.sub("", below["text"][:300])).strip(" *|,;-")
    if not v or _only_company(v) or _ANY_LABEL.match(v) or _is_neutral(v) or _OFFICE_LINE.search(v) or _PARTY.match(v) or _FIRST_ITEM.match(v) or re.match(r"\W*\d", v) or _TABLE_HEAD.match(v):
        return ""
    bare, words = _shorthand(line), re.findall(r"[A-Za-z][\w'\u2019.&\-]*", v)
    if len(words) > 8 or _is_other_cover(v) == 2 or re.search(r"[!?]\W*$", v):
        return ""
    if _LEGAL_FORM.search(v):
        return v if bare else ""
    if below["blank"]:
        return ""
    if re.search(r"\b(?:insurance|assurance|agency)\W*$", v, re.I):
        return v
    named = 2 <= len(words) <= 6 and all(w[0].isupper() or w in ("and", "of", "for", "the") for w in words) and not re.search(r"\d|,", v) and not _SENTENCE_WORD.search(v)
    return v if bare and named else ""


# a heading for cover: whose? The claim's own when every word before "insurance", "coverage" or "policy" says no more than that. Flood, auto, prior,
# a neighbour's, or a word nobody foresaw: other cover, and the carrier under it is that cover's.
_COVER_HEAD = re.compile(r"^\W*([A-Za-z][^:]{0,60}?)\s+(?:insurance|cover(?:age)?s?|polic(?:y|ies))(?:\s+(?:information|details|history|section|summary))?(\s*:)?\W*$", re.I)
_COVER_NUMBER = re.compile(r"^\W*([A-Za-z][^:]{0,60}?)\s+policy\s*(?:number|no\.?|#)\s*[:#]?\s*\S*\d", re.I)
_OTHER_LINE = re.compile(r"^\W*(?:flood|umbrella|auto(?:mobile)?|earthquake|excess|liability|renters?)\W*$", re.I)      # the bare name of other cover
_OWN_COVER = frozenset("the this your our my a an of and for insurance policy coverage cover claim loss primary main current applicable property home homeowner homeowners "
                       "homeowner's owner owners house dwelling building residential commercial structure roof hazard fire insured insured's carrier company ho statement summary estimate details information".split())


def _is_other_cover(line):
    """A heading, or a policy number field, of cover that is not the claim's own: 2 when it says so, 1 when "Somename Insurance" may also be a firm, 0."""
    if len(line) > 120:
        return 0
    m = _COVER_HEAD.match(line) or _COVER_NUMBER.match(line)
    if not m:
        return 2 if _OTHER_LINE.match(line) else 0
    if _known_carriers(line) or (m.re is _COVER_HEAD and m.group(2) and _PARTY.match(line)):
        return 0                                            # an insurer's own name; "Prior Coverage:" is an empty field
    if all(w in _OWN_COVER for w in re.findall(r"[^\W\d_]+(?:['\u2019][a-z]+)?", m.group(1).lower().replace("\u2019", "'"))):
        return 0
    return 2 if _FORMER_SECTION.match(line) or any(_OTHER_LINE.match(w) for w in m.group(1).split()) or not re.search(r"insurance\W*$", line, re.I) else 1


_INSURER_FORM = re.compile(r"\b(?:(?:insurance|assurance|casualty|indemnity|fire|mutual|reciprocal|surety)\s+(?:company|co|corporation|corp|exchange|group|association|inc|ltd)|"
                           r"mutual|assurance|indemnity|casualty|lloyds)\b\.?(?:,?\s+(?:inc|ltd|s\.\s?i)\b\.?)?\s*$", re.I)


def _unlisted_insurer(line):
    """A company alone on a line that calls itself an insurer and is not on FRAME's list: its name, else "". It is never read as the carrier; it can dispute one."""
    v = re.sub(r"\s+", " ", _AFTER_NAME.sub("", _PAGE_WORDS.sub("", line[:300]))).strip(" *|,-")
    if len(line) > 120 or not _INSURER_FORM.search(v) or not _COMPANY_WORDS.sub("", v) or len(v.split()) > 9:
        return ""
    if re.search(r"[:!?\u201c\u201d]", v) or _PARTY.match(v) or any(w[0].islower() and w not in ("of", "and", "the", "for") for w in re.findall(r"[A-Za-z]+", v)):
        return ""                                           # a label or a sentence
    return v


def _insurer_among_words(line):
    """The insurer a line starts with, a slogan or an address after it ("Travelers Insurance - Since 1853"), or an unlisted one. Only ever a doubt."""
    if len(line) > 300 or _ANY_LABEL.match(line):
        return []
    m = re.match(r"^\W*(.+?)(?:\s+[\-\u2013\u2014]\s|\s*[|\u2022\u00b7;,(]|\s*\.{3}|\s*\u2026)", line)
    return (_only_company(m.group(1)) if m else []) or [n for n in [_unlisted_insurer(line)] if n]


def _is_title(line):
    """A document's own title or a claims office, every word of it: "Building Estimate", "Loss Statement | 7". Not "Claim Representative", not "Claim Report by"."""
    if not _TITLE_START.search(line):
        return False
    parts, titled = [x for x in re.split(r"\s*[|\u2022]\s*|\s+[\-\u2013\u2014]\s+", line.strip()) if x], False
    for part in parts:
        words = [w for w in (t.strip(".,;:()[]*#").lower() for t in re.sub(_DATE, " ", part, flags=re.I).split()) if w and not re.search(r"\d", w)]
        if words and all(w in _TITLE_WORD for w in words) and any(w in _TITLE_NOUN for w in words):
            titled = True
        elif _PARTY.match(part) or _PERSON.match(part) or _known_carriers(part) or _ANY_LABEL.match(part):
            return False
    return titled and not _JOINED.search(line)


def _is_neutral(line):
    """A line that says nothing about whose lines these are."""
    return not re.search(r"[^\W_]", line) or bool(_DATE_LINE.match(line) or _DOCUMENT_FIELD.match(line) or _DATE_FIELD.match(line)) \
        or (not _PARTY.match(line) and _is_title(line))


def _starts_party(line):
    """(is it another party's line, does it already say who). Unknown labels count: what is under them is theirs."""
    named = re.match(r"^(.*?)\b(?:adjust[eo]r|agent|agency)\b", line, re.I)
    if _PARTY.match(line) or (named and _known_carriers(named.group(1)) and not _only_company(line)):
        rest = _PARTY.sub("", line)
        return True, bool(re.search(r"[A-Za-z]", re.sub(r"\b(?:information|details|name|contact|history)\b", "", rest, flags=re.I)))
    m = _ANY_LABEL.match(line)
    if m and not _is_neutral(line):
        return True, bool(line[m.end():].strip())
    return False, False


# whose lines these are, as the letterhead reader goes down the file
_NOBODY = "nobody's yet: a letterhead may stand here"
_THEIRS = "somebody else's, and it says whose: ends with its page"
_OWED = "somebody else's, still without its name: goes on over a page end"
_HEADED = "under a line FRAME cannot place: over a page end only a name with its page number is a letterhead"
_FIELD = "a claim field's value: ends with a blank line or its page, and goes on only as an address or a contact line"


def _letterhead_carriers(raw):
    """(names, stray, unresolved, beside), each name as printed: known insurers named by the file's own letterhead, a company name alone on a line where a letterhead stands; those that
    only stand alone as the last thing after the grand total, which is no proof against a carrier field; and insurers alone on a line under something
    FRAME cannot place (listed or not), leaving out what is proven somebody else's and what stands among the line items. beside: (name, business) where a
    name at the head of the file has another business next to it, so that it may be a slogan or a second name (ANDINT6, A6-6)."""
    # (text, blank lines above, page ends above); a page end is a form feed, a printed "Page: 2" or the page 1 marker
    rows, blank, pages = [], False, False
    for line in raw.replace("\f", "\n\x00\n").splitlines():
        if line == "\x00" or _PAGE_LINE.match(line):
            pages = True
            if rows and line != "\x00" and "[FRAME]" not in line:
                rows[-1]["page_below"] = True
        elif not line.strip():
            blank = True
        else:
            if len(line) > 2000:                            # no letterhead and no title: its two ends say whose it is
                line = line[:1000] + line[-1000:]
            rows.append({"text": line, "blank": blank, "page": pages, "page_below": False}); blank = pages = False
    found, stray, unresolved, at, value_due, own, items, beside = [], [], [], _NOBODY, False, False, False, []
    former = fresh = proven = in_item = False
    for i, row in enumerate(rows):
        line, prev, below = row["text"], rows[i - 1]["text"] if i else "", rows[i + 1]["text"] if i + 1 < len(rows) else ""
        names = [] if _ANY_LABEL.match(_PAGE_WORDS.sub("", line)) else _only_company(line)
        numbered = row["page_below"] or bool(_PAGE_WORDS.search(line))
        former = former and (fresh or not row["blank"]); fresh = False      # a blank line right under a heading does not end its section
        in_item = in_item and not row["page"]
        proven = proven and not (row["blank"] and at == _THEIRS)
        if (row["page"] and (at in (_THEIRS, _FIELD) or at == _HEADED and (numbered or not names))) or (row["blank"] and at == _FIELD):
            at, proven = _NOBODY, False
        if not names:
            if not (in_item or proven):
                _add(unresolved, _insurer_among_words(line))
            mine, own = own and not row["page"] and bool(_STREET.match(line) or _ADDRESS_TAIL.match(line) or _CONTACT_LINE.match(line)), False
            goes_on = bool(_JOINED.search(line)) and bool(re.search(r"[^\W_]", line))
            field = _OTHER_LABEL.match(line) or _ADDRESS_LABEL.match(line)
            if _FIRST_ITEM.match(line) or _TABLE_HEAD.match(line):
                items, at, in_item = True, _NOBODY, True
            elif _TOTAL_LINE.match(line) or _CLAIM_FIELD.match(line):
                at, in_item = _NOBODY, in_item and not _TOTAL_LINE.match(line)
            elif _CARRIER_LABEL.match(line) or _CARRIER_HEADING.match(line):
                at = _OWED if goes_on else _THEIRS if former else _NOBODY
            elif field:
                filled = bool(line[field.end():].strip())
                at, value_due = _OWED if goes_on or not filled else _FIELD if _ADDRESS_LABEL.match(line) else _NOBODY, not filled
            elif mine:
                own = True                                  # the letterhead's own address
            elif (at == _FIELD or (at == _OWED and value_due)) and _RUNS_ON.match(line):
                at, value_due = _FIELD, False               # the address runs on, or stands under its label
            elif _is_neutral(line) and not goes_on:
                pass
            else:
                starts, says = _starts_party(line)
                other = _is_other_cover(line)
                if other or _FORMER_SECTION.match(line):
                    former = fresh = True
                if starts or other:
                    at, value_due = _THEIRS if says and not goes_on and not other else _OWED, False
                    proven = other == 2 or not other and (not _ANY_LABEL.match(line) or bool(_PARTY.match(line)))
                elif goes_on:
                    at = _OWED
                elif items and (_QTY_UNIT_LEAD.match(line) or _MONEY.search(line)):
                    at = _NOBODY                            # an item's own figures
                elif at == _OWED and value_due and re.fullmatch(r"\W*(?=\S*\d)\S+\s*", line):
                    at, value_due = _FIELD, False           # a number or date under its label
                elif at == _OWED and not value_due and not re.search(r"[A-Za-z]{2}", line):
                    pass                                    # a phone number alone names nobody
                elif re.search(r"[a-z]{2}[.!?]\W*$", line) and len(line.split()) > 3 and at != _OWED:
                    at = _THEIRS                            # a whole sentence: nothing of it is still open over the page
                elif at != _THEIRS or row["blank"]:
                    at, value_due = _HEADED, False          # whoever it is, a blank line does not make the next company the file's own
            continue
        head_below = numbered or bool(_OTHER_LABEL.match(below) or _CARRIER_LABEL.match(below))
        words = re.findall(r"[A-Za-z]+", prev)
        sentence = (not row["blank"] and len(words) >= 4 and 2 * sum(w[0].islower() for w in words) >= len(words)
                    and not re.search(r"[.!?]\s*$", prev) and not _ANY_LABEL.match(prev) and not _is_neutral(prev))
        run_on = not row["blank"] and bool(re.match(r"\s*[a-z]+(?![\w@.:])", below)) and not (i + 1 < len(rows) and (rows[i + 1]["blank"] or rows[i + 1]["page"]))
        ok, last = at == _NOBODY and not run_on and not (sentence and not head_below), False
        if ok and items:
            done = bool(_TOTAL_LINE.match(prev) or _MONEY.search(prev))      # nothing of an item is still open above
            last = bool(_GRAND_TOTAL.match(prev)) and not head_below and (i + 1 == len(rows) or rows[i + 1]["page"])
            ok = last or (row["page"] and (done or head_below) and not _QTY_UNIT_LEAD.match(below)) or (bool(_TOTAL_LINE.match(prev)) and head_below)
        other = _business_beside(line, rows[i + 1:i + 6]) if ok and not items else ""
        if other:
            beside.append((_printed_company(line), other)); _add(unresolved, [_printed_company(line)])
            at, own, proven = _HEADED, False, False
        elif ok:
            _add(stray if last else found, [_printed_company(line)]); own = True
        else:
            if not (proven or in_item):
                _add(unresolved, [_printed_company(line)])
            at, own, proven = _THEIRS if at != _FIELD else at, False, False      # the party now has its name
    away = lambda ns, *lists: [n for n in ns if not any(_one_insurer(n, m) for x in lists for m in x)]
    return found, away(stray, found), away(unresolved, found, stray), beside


# FRAME ANDINT6 (A6-5, A6-1): the fields FRAME knows by their label and colon. One of them ends the field before it on the same row.
_CONTACT_NAME = rf"(?:(?:claims?|office|main|business|home|work|direct|customer|service)\s+){{0,3}}{_CONTACT_WORD}"
_PLAIN_FIELD = (r"claim\s*(?:number|no\.?|#)|policy\s*(?:number|no\.?|#)|(?:file|loss|ref(?:erence)?|estimate)\s*(?:number|no\.?|#|id)|price\s*list|type\s+of\s+loss|date\s+of\s+loss|"
                r"(?:date|time)\s+(?:entered|received|inspected|completed|printed|prepared|contacted)|naic(?:\s+(?:company\s+)?(?:code|number|no\.?|id))?(?:\s*\#)?|policy(?:\s+(?:form|type))?|"
                r"(?:property|loss|mailing|risk)\s+address|(?:named\s+)?insured|deductible|(?:prior|previous|former|current)\s+(?:carrier|insurer)|(?:insurance\s+)?carrier|insurer|"
                r"(?:(?<=\s\s)insurance\s+)?(?:(?:claims?|field|desk|staff|independent|public)\s+){0,2}(?:adjust[eo]r|agent|agency|estimator|inspector|examiner|representative|rep)|claim|file")
_ROW_FIELD = re.compile(rf"(?<![^\s|;,/\u2022\u00b7\-\u2013\u2014])(?:(?P<plain>{_CONTACT_NAME}|{_PLAIN_FIELD})|(?P<wide>insurance\s+company)|(?P<street>property)(?=\s*:\s*\d)|"
                        rf"(?P<number>(?:claims?(?:\s+(?:department|dept|office|line))?|office|home|business|work|main)(?=\s*:\s*\(?\+?\d)))\s*:(?!//)", re.I)
_ROW_START = re.compile(rf"^\W{{0,3}}(?:{_CONTACT_NAME}|{_PLAIN_FIELD}|insurance\s+company|property|home|business|office)\s*[:#\-]", re.I)
_TOWN_START = re.compile(r"^\s*[A-Za-z][A-Za-z .'\-]{0,40},\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?\s")
_ROW_MARKS = " \t\u00a0|;,/\u2022\u00b7-\u2013\u2014"
_SPARE_WORD = re.compile(r"^(?:claims?|office|main|business|home|work|direct|customer|service)\b", re.I)
_ROW_LIMIT = 2000          # characters; no row of claim fields is longer


def _fields_of(line):
    """One printed row -> its fields, each with its own label: [(text, is where it ended certain)]. A row FRAME cannot part comes back whole."""
    if ":" not in line or len(line) > _ROW_LIMIT or _FIRST_ITEM.match(line):
        return [(line, True)]
    starts, cuts = bool(_ROW_START.match(line) or _TOWN_START.match(line)), []
    for m in _ROW_FIELD.finditer(line):
        before = line[:m.start()]
        if not re.search(r"\w", before):
            continue
        wide = bool(re.search(r"(?:\s\s|\t|[|;\u2022\u00b7]\s*)\W*$", before[-12:]))
        if not wide and (not starts or m.group("wide")):
            continue
        name = before[cuts[-1][0] if cuts else 0:]
        name = name.split(":", 1)[-1].strip(_ROW_MARKS)
        sure = wide or not _SPARE_WORD.match(m.group(0)) or not name or bool(_COMPANY_END.search(name)) or before.rstrip()[-1:] in "|;,/-\u2022\u2013"
        cuts.append((m.start(), sure))
    if not cuts:
        return [(line, True)]
    at, out = 0, []
    for pos, sure in cuts + [(len(line), True)]:
        out.append((line[at:pos].rstrip(_ROW_MARKS) if pos < len(line) else line[at:], sure)); at = pos
    return out


def _field_rows(lines):
    """The file row by row, a row of several fields as several entries. blank: nothing printed above. row: the printed line. first: the row's first field."""
    out, blank = [], True
    for i, line in enumerate(lines):
        if not line.strip():
            out.append({"text": "", "row": i, "first": True, "last": True, "blank": True, "sure": True}); blank = True
            continue
        parts = _fields_of(line)
        for k, (text, sure) in enumerate(parts):
            out.append({"text": text, "row": i, "first": k == 0, "last": k + 1 == len(parts), "blank": blank and k == 0, "sure": sure})
        blank = False
    return out


# FRAME ANDINT6 (A6-2): whose part of the file is this? The claim's own from the top; a heading FRAME cannot place opens somebody else's, and only the
# claim's own fields, a title or a heading for the claim close it. Positive evidence closes it; no list says which headings are strangers.
_OWN_PERSON = re.compile(r"^\W*(?:(?:named\s+)?insured(?:'s)?|policy\s*holder|property\s+owner|home\s*owner|claimant|client|customer|owner)(?:\s+name)?\s*[:\-]", re.I)
_OWN_PLACE = re.compile(r"^\W*(?:(?:property|loss|risk)(?:\s+(?:address|location))?|location)\s*:", re.I)
_OWN_HEADING = _OWN_COVER | frozenset("claims customer client contact general policyholder named insurer data overview file job project number date type "
                                        "notice proposal invoice contract quote bid scope work order agreement record intake form sheet repair repairs replacement damage inspection".split())
_SERVING = re.compile(rf"^\W*(?:(?:the|your|our|insurance|claims?|field|desk|staff|public|independent|company|property|loss|assigned|senior)\s+){{0,3}}"
                      rf"(?:adjust[eo]rs?|agents?|agency|rep(?:resentative)?s?|handler|examiner|estimator|appraiser|inspector|specialist)\b", re.I)
_EARLIER_FIELD = re.compile(r"^\W*(?:prior|previous|former|old|other|another)\s+(?![^:]*(?:carrier|insur|cover))", re.I)
_QUIET_LABEL = re.compile(rf"^\W*(?:{_CONTACT_NAME}|{_PLAIN_FIELD}|(?:(?:\w+\s+)?(?:date|time|address|status|branch|region|office|cause|peril|catastrophe|event|location|license|number|code|version|"
                          rf"estimate|report|statement|form|reference|ref|invoice|labor\s+efficiency))|cat|home|business|work|state|county|[\w\s]{{0,30}}\b(?:carrier|insurer))\s*#?\s*:", re.I)


def _is_own_heading(line):
    words = re.findall(r"[^\W\d_]+(?:['\u2019][a-z]+)?", line.lower().replace("\u2019", "'"))
    return 0 < len(words) <= 6 and all(w in _OWN_HEADING for w in words)


def _is_caption(line):
    """A document's title with more behind it: "LOSS STATEMENT - 7 / TRAINING: CLAIM"."""
    first = re.match(r"\W*([A-Za-z]+)(?:\s+(?:of\s+)?([A-Za-z]+))?", line)
    return bool(first) and first.group(1).lower() in _TITLE_WORD and any((w or "").lower() in _TITLE_NOUN - {"claim", "claims"} for w in first.groups()) and not _is_own_heading(line.split(":")[0]) or _is_title(line)


def _sections(rows):
    """For each entry None (the claim's own part) or {"head", "kind", ...}: under a heading for something else. kind 2: it says so. 1: FRAME cannot place it."""
    out, sec, items, owed, top = [], None, False, False, True
    for k, row in enumerate(rows):
        line = row["text"]
        if not line.strip():
            out.append(sec); continue
        owed = owed if owed != "met" or not row["blank"] else False
        if row["blank"] and sec and (sec["soft"] or sec["named"]):
            sec = None
        if len(line) > _ROW_LIMIT:
            out.append(sec); continue
        if _CARRIER_LABEL.match(line) or _CARRIER_HEADING.match(line):
            out.append(sec)
            if sec:
                sec = {**sec, "named": True}
            owed = False
            continue
        label, was_top = _ANY_LABEL.match(line), top
        value = line[label.end():].strip() if label else ""
        if re.search(r"[A-Za-z]", line):
            top = False
        if _FIRST_ITEM.match(line) or _TABLE_HEAD.match(line):
            sec, items, owed = None, True, False
        elif _TOTAL_LINE.match(line):
            sec, items = None, items and not _GRAND_TOTAL.match(line)
        elif items or _PAGE_LINE.match(line) or not re.search(r"[A-Za-z]{2}", line):
            pass
        elif _OWN_PERSON.match(line):
            sec, owed = None, "due" if not value else False
        elif _OWN_PLACE.match(line):
            sec, owed = (None if row["blank"] else sec), "due" if not value else False
        elif _is_caption(line):
            sec = None
        elif _is_neutral(line) or _RUNS_ON.match(line) or _ADDRESS_TAIL.match(line) or _STREET.match(line) or _CONTACT_LINE.match(line):
            pass
        elif _is_other_cover(line) and not (label and value):
            sec = {"head": line.strip(), "kind": _is_other_cover(line), "colon": bool(label), "block": row["blank"], "soft": False, "named": False} if row["blank"] or not sec or _is_other_cover(line) == 2 else sec
        elif _COVER_NUMBER.match(line) and _is_other_cover(line):
            sec = {"head": line.strip(), "kind": 2, "colon": False, "block": row["blank"], "soft": False, "named": False}
        elif label and value and _EARLIER_FIELD.match(line):
            sec = sec or {"head": line.strip(), "kind": 2, "colon": False, "block": row["blank"], "soft": True, "named": False}
        elif _QUIET_LABEL.match(line):
            owed = "due" if not value and _SERVING.match(line) else owed
        elif _SERVING.match(line):
            owed = "due" if not value and not _PERSON.search(_SERVING.sub("", line)) else False
        elif label and value:                               # one filled field that names somebody: a Carrier line right under it may be theirs
            names, near = re.findall(r"[^\W\d_][\w'\u2019.&\-]*", value), next((r["text"] for r in rows[k + 1:k + 2]), "")
            serves = _PARTY.match(line) and not re.match(r"\W*(?:\w+\s+)?(?:contractor|attorney|additional)", line, re.I)
            at_head = row["blank"] or was_top or k and _is_caption(rows[k - 1]["text"])
            if not sec and not serves and (at_head or _CARRIER_LABEL.match(near)) and len(names) > 1 and not re.search(r"\d", value):
                sec = {"head": line.strip(), "kind": 1, "colon": True, "block": row["blank"], "soft": True, "named": False}
        elif _only_company(line) or _unlisted_insurer(line):
            sec = None                                      # the heading above has its company now; a letterhead is no heading
        elif _is_own_heading(line):
            sec = None if row["blank"] else sec
        elif len(line.split()) > 3 and (re.search(r"[a-z]{2}[.!?]\W*$", line) or 2 * sum(w[0].islower() for w in re.findall(r"[A-Za-z]+", line)) >= len(line.split())):
            if (row["blank"] or was_top) and not sec and k + 1 < len(rows) and _CARRIER_LABEL.match(rows[k + 1]["text"]):
                sec = {"head": line.strip(), "kind": 1, "colon": False, "block": row["blank"], "soft": False, "named": False}      # a sentence that leads to the label
        elif owed:
            owed = "met"                                    # the value of the label above
        elif row["blank"] or not sec:
            sec = {"head": line.strip(), "kind": 2 if _FORMER_SECTION.match(line) else 1, "colon": bool(label), "block": row["blank"], "soft": False, "named": False}
        out.append(sec)
    return out


_REFERRAL = re.compile(r"^\W*(?:please\s+)?(?:(?:see|refer)\b.*|(?:same|as)\b.*\b(?:above|below|before|attached|noted|listed)|attached|enclosed|above|below|same|"
                       r"(?:not\s+)?(?:on|in)\s+(?:the\s+)?(?:file|declarations?|policy|attachment)(?:\s+page)?|to\s+follow|to\s+be\s+\w+|various|declarations?(?:\s+page)?)\W*$", re.I)
_NO_LONGER = r"prior|previous|former|expired|cancell?ed|terminated|lapsed|non-?\s?renewed|inactive|superseded"
_OTHER_KIND = r"other|secondary|flood|umbrella|auto(?:mobile)?|earthquake|excess|liability|renters?|workers'?\s+comp(?:ensation)?|health|life"
_NOT_NOW = re.compile(rf"^\W*(?:(?:formerly|previously|not|no\s+longer|was)\s+\S|(?:{_NO_LONGER})(?:\s+(?:carrier|insurer))?\s*(?::|\s[-\u2013\u2014])\s*\S)"
                      rf"|(?:\s*[(\[,;/|]\s*|\s[-\u2013\u2014]\s+)(?:{_NO_LONGER}|{_OTHER_KIND}|no\s+longer\s+\w+)(?:\s+(?:carrier|insurer|policy|cover(?:age)?|claim|only|in|on|as\s+of|since|\d[\d/.\-]*))*[\s)\].]*$|\b(?:is|was)\s+(?:the\s+|an?\s+)?(?:{_NO_LONGER})\b", re.I)
_NOT_NOW_LISTED = re.compile(rf"^\W*(?:{_NO_LONGER})\s+(.*)$", re.I)
_LOSS_WORDS = frozenset("wind hail fire water lightning theft storm tornado hurricane vandalism smoke freeze".split())


def _is_not_now(value):
    """The words beside a name say that it is not this claim's carrier."""
    m, last = _NOT_NOW_LISTED.match(value), re.search(rf"\s+(?:{_NO_LONGER})\W*$", value, re.I)
    return bool(_NOT_NOW.search(value)) or bool(m and _only_company(m.group(1))) or bool(last and (_only_company(value[:last.start()]) or _COMPANY_END.search(value[:last.start()])))


def _is_no_name(value):
    """A number, a date, an address, a referral or a kind of cover where a company's name should stand."""
    v = value.strip(_ROW_MARKS + ".")
    if not re.search(r"[A-Za-z]", v):
        return True
    if _COMPANY_END.search(v) and len(v.split()) > 1:
        return bool(re.match(r"(?:see|refer)\s", v, re.I) and _REFERRAL.match(v) and v[1:] == v[1:].lower())
    letters, digits = len(re.findall(r"[A-Za-z]", v)), len(re.findall(r"\d", v))
    if " " not in v and digits and (letters <= 3 or digits >= letters):
        return True
    words = re.findall(r"[a-z]+", v.lower())
    return bool(_PAGE_LINE.match(v) or _DATE_LINE.match(v) or _RUNS_ON.match(v) or _STREET.match(v) and re.search(r"\d{5}\W*$", v) or _REFERRAL.match(v)) \
        or not digits and not _known_carriers(v) and all(w in _OWN_COVER or w in _LOSS_WORDS for w in words)


def _stated_carriers(rows, sections):
    """(own, other, refused, unsure, aside). own: what each carrier label of the claim says. other: (heading, text, kind) of those under a heading for something
    else. refused: (text, why) where the label holds no name of a current carrier. unsure: (name, what was left out). aside: the same as refused, under such a heading. A label with nothing after it takes a
    company name printed below it."""
    out, elsewhere, refused, unsure, aside = [], [], [], [], []
    lines = [(k, r) for k, r in enumerate(rows) if r["text"].strip()]
    for at, (k, row) in enumerate(lines):
        line = row["text"]
        m = _CARRIER_LABEL.match(line)
        if not m and not _CARRIER_HEADING.match(line):
            continue
        after = lines[at + 1][1] if at + 1 < len(lines) else None
        below = after["text"].strip() if after else ""
        next_line = below if after and row["first"] and row["last"] and after["last"] and after["row"] == row["row"] + 1 else ""       # directly below, no blank line
        said, left = _own_text(m.group(1)) if m else ("", "")
        sec, value = sections[k], said
        if sec:
            follows = after and after["row"] <= row["row"] + 1 and (_OWN_PERSON.match(below) or _OWN_PLACE.match(below)
                                                                               or sec["soft"] and sec["kind"] == 1 and re.match(r"\W*claim\s*(?:number|no\.?|#)\s*:", below, re.I))
            word = re.compile(r"\W*(?:the\s+)?(\w+)", re.I).match
            a, b = word(sec["head"]), word(said)
            if follows and (row["blank"] or sec["colon"] or sec["soft"]):
                sec = None                                  # the claim's own fields go on right under it
            elif sec["kind"] == 1 and a and b and a.group(1).lower() == b.group(1).lower():
                sec = None                                  # a letterhead above its own label
        if sec:
            if said and (_is_not_now(said) or _is_no_name(said)):
                aside.append((said, "not now" if _is_not_now(said) else "no name"))
            elif said:
                elsewhere.append((sec["head"], said, sec["kind"]))      # "Prior Coverage", then its own "Carrier: ..."
            continue
        if said:
            whole = _gaps(m.group(1)).strip()
            wrapped = next_line and said == whole.rstrip(" -\u2013\u2014|;,/").rstrip() and not _ANY_LABEL.match(next_line) and not _PAGE_LINE.match(next_line) and not _FIRST_ITEM.match(next_line)
            if wrapped and (_JOINED.search(whole) or (_COMPANY_END.search(next_line) and not _COMPANY_WORDS.sub("", next_line) and not _COMPANY_END.search(value))):
                value = whole + " " + next_line      # the name goes on in the next line
            if _UNSTATED.match(value) or _is_template_text(value):
                out.append(value)
            elif _is_not_now(value):
                refused.append((value, "not now"))
            elif _is_no_name(value):
                refused.append((value, "no name"))
            else:
                out.append(value)
                if left or not row["sure"]:
                    unsure.append((value, left or (after["text"].strip() if after else "")))
        elif (_only_company(below) or (_COMPANY_END.search(below) and _COMPANY_WORDS.sub("", below) and not re.search(r"\d", below))) \
                and not _ANY_LABEL.match(below) and not _starts_party(below)[0]:
            out.append(below)
        elif m and not re.search(r"\w", m.group(1)) and not _is_template_text(m.group(1)):
            refused.append((m.group(1), "no name"))
    return out, elsewhere, refused, unsure, aside


_CC = re.compile(r"(?:[,;(\[|]\s*|\s[-\u2013\u2014]\s*)(?:cc|c/o|attn|attention)\b.*$|\s+(?:cc\s*:|c/o\s|attn\s*[:.]).*$", re.I)
_OTHER_ROLE = re.compile(rf"\s+(?:(?:claims?|field|desk|insurance|prior|previous|former)\s+)?(?:{_PEOPLE}|carrier|insurer)\s*\.?\s*:.*$", re.I)      # another label on the line
_ROLE_PART = re.compile(rf"(?:[,;(\[|]\s*|\s[-\u2013\u2014]\s+)(?:{_PEOPLE})\b(.*)$", re.I)
_PERSON_PART = re.compile(r"\s+(?:adjust[eo]r|agent|claim\s+rep(?:resentative)?)\.?\s+[A-Z][a-z]+\s+(?:[A-Z]\.?\s+)?[A-Z][a-z'\u2019\-]+\s*$", re.I)      # "... Mutual Adjuster Pat Example"
_FORMER_PART = re.compile(r"(?:[,;(\[|]\s*|\s[-\u2013\u2014]\s+)(?:f/?k/?a|formerly|previously|prior|previous|former)\b(.*)$", re.I)
# FRAME ANDINT4 (Q4-4), ANDINT5 (Q5-3, Q5-4): another field printed beside the value. Only a complete detail at the end comes off: a word such as Phone or
# Mobile, a few digits or a "#" may be part of a name. What cannot be told stays as printed.
_BETWEEN = r"(?:^|[\s,;|/(\[<\-\u2013\u2014]+)"
_END = r"[\s)\]>.,;]*$"
_CONTACT_FIELD = re.compile(rf"{_BETWEEN}{_CONTACT_NAME}\s*:(.*)$", re.I)                                                  # its colon makes it a field
_CONTACT_NUMBER = re.compile(rf"{_BETWEEN}{_CONTACT_NAME}\s*#?\s*((?:{_PHONE}|{_VANITY}|\d{{3}}[\s.\-]\d{{4}})(?:[\s,]*{_EXTENSION})?){_END}", re.I)
_DETAILS = tuple(re.compile(_BETWEEN + p + _END, re.I) for p in (
    rf"(?:{_PHONE}|{_VANITY}|\+\d[\d\s().\-]{{7,16}}\d)(?:[\s,]*{_EXTENSION})?", _MAIL, _WEB, r"naic(?:\s+(?:company\s+)?(?:code|number|no\.?|id))?\s*[:#]?\s*#?\s*\d{3,6}",
    r"(?:policy|claim|file|loss|ref(?:erence)?)\s*(?:(?:number|no\b\.?|id\b|#)\s*[:#]?|:)\s*#?\s*\S*\d\S*"))
_DETAILS_AFTER_NAME = tuple(re.compile(_BETWEEN + p + _END) for p in (                                                    # only where the name before them is complete
    r"[2-9]\d\d[.\-]\d{4}", rf"(?i:{_EXTENSION})", r"[a-z0-9][a-z0-9\-]*(?:\.[a-z0-9\-]+)*\.[a-z]{2,}(?:/\S*)?"))
_CLAIM_DETAIL = re.compile(rf"{_BETWEEN}(?:policy|claim|file)(?:\s+(?:form|type|number|no\.?))?\s*:(.*)$", re.I)
_SPLIT_FIELD = re.compile(r"\s*[,;|(\[]\s*([A-Za-z][\w .#/'\-]{0,40}):(?!//)(.*)$")
_WIDE_FIELD = re.compile(r"(?:[ \u00a0]{2,}|\t)\W{0,2}([A-Za-z](?:[^:\s]|\s(?!\s)){0,40}):(?!//).*$")
# ANDINT6 (A6-1): a label FRAME does not know takes only its own last word: "... Mutual Hotline: 555-555-0100". Tried after every field FRAME knows.
_LINE_AFTER_NAME = re.compile(r"^(.*\S)\s+((?!(?:of|and|for|the)\b)[A-Za-z][\w./'\-]{0,30})\s*:\s*(?:\(?\d[\d\s().\-]{6,}.*|\S*\d\S*\s*)$", re.I)
_TRADE = r"(?:property|casualty|fire|marine|surety|indemnity|guaranty|liability|life|accident|health|home|vehicle|inland|auto(?:mobile)?|general)"
_ONE_TRADE = re.compile(rf"(?<=\b)(?<=[a-z])\s*(?:\band\b|&)\s*(?={_TRADE}\b)", re.I)
_REINSURED = re.compile(r"[\s,;(\-\u2013]+(?:re-?insured|underwritten\s+for|administered)\s+(?:by|with|through)\b.*$", re.I)
_EITHER = re.compile(r"\s*(?:[/;|,+&]|\band/or\b|\bor\b|\band\b)\s*", re.I)


_NAME_LIMIT = 300          # characters; ANDINT5 (Q5-5): the patterns for names are not run over anything longer


def _gaps(value):
    """Any wider gap as two spaces: enough to tell a column from a word space, and nothing for a pattern to walk through."""
    return re.sub(r"\s{2,}", "  ", value)


def _own_text(value):
    """(a label's text without the other fields printed beside it on the same line, what was left out where the name's end is not certain)."""
    v, left = _NEXT_LABEL.sub("", " " + _gaps(value)).strip(), ""
    if len(v) > _NAME_LIMIT:
        return v, ""                                        # no name is that long: nothing in it can be told apart, so nothing is taken off
    insurer = lambda t: bool(_known_carriers(t) or _COMPANY_END.search(t))
    m = _WIDE_FIELD.search(v)
    if m and not insurer(m.group(1)):
        v = v[:m.start()]
    while True:                                             # one detail after another, from the end
        t, sure = _less_one_detail(v, insurer)
        if t == v:
            return v.rstrip(" -\u2013\u2014|;,/").rstrip(), left
        if not sure:
            left = v[len(t):].strip(" ,;|-") if v.startswith(t) else ""
        v = t


def _less_one_detail(v, insurer):
    m = _CONTACT_NUMBER.search(v)
    if m:                                                   # "Bell Telephone 555-555-0100": the word may be the name's own, the number is not
        before = v[:m.start()].strip()
        if insurer(before) or not before or re.match(r"\s*[,;|/(\[\-\u2013\u2014]|\s\s", v[m.start():]):
            return before, True
        return v[:m.start(1)].strip(), False
    for p in (_CONTACT_FIELD, _CLAIM_DETAIL, _SPLIT_FIELD):
        m = p.search(v)
        if m and not any(insurer(g) for g in m.groups()):
            return v[:m.start()].strip(), True
    m = _LINE_AFTER_NAME.match(v)
    if m and not insurer(m.group(2)) and (insurer(m.group(1)) or re.search(_PHONE, v[m.end(2):])):
        return m.group(1).strip(), False
    for p in _DETAILS:
        m = p.search(v)
        if m:
            return v[:m.start()].strip(), True
    for p in _DETAILS_AFTER_NAME:
        m = p.search(v)
        if m and insurer(v[:m.start()]):
            return v[:m.start()].strip(), True
    return v, True


def _carrier_value(value):
    """One label's text -> the names in it: one, or several when it names more than one insurer. The text itself is kept as printed; only what names
    somebody else is taken off its end."""
    if len(value) > _NAME_LIMIT:
        known = _known_carriers(value)
        return known if len(known) > 1 else [re.sub(r"\s+", " ", value).strip().rstrip(",;|/").strip()]
    v = _REINSURED.sub("", _OTHER_ROLE.sub("", _CC.sub("", _NEXT_LABEL.sub("", value))))
    m = _ROLE_PART.search(v)
    if m and (_known_carriers(m.group(1)) or not _COMPANY_END.search(m.group(1))):
        v = v[:m.start()]
    m = _PERSON_PART.search(v)
    if m and _COMPANY_END.search(v[:m.start()]) and _COMPANY_WORDS.sub("", v[:m.start()]) and not _COMPANY_END.search(m.group(0)):
        v = v[:m.start()]
    m = _FORMER_PART.search(v)
    if m and _known_carriers(m.group(1)) and (v[m.start()] not in "([" or re.search(r"[)\]]\W*$", v)):
        v = v[:m.start()]                                   # "(formerly <a listed insurer>)" at the end: an earlier name, not a second carrier
    v = re.sub(r"\s+", " ", v).strip().rstrip(",;|/").strip()
    if not v:
        return []
    v = _without_group(v)
    known = _known_carriers(re.sub(r"\(\s*(?:formerly|previously|f/?k/?a)\b[^)]*\)", " ", v, flags=re.I))
    if len(known) > 1:
        return known
    # two companies with their own names, at least one of them listed, or both parted by / ; | or "or"
    parts = [p.strip(" ()[]").replace("\0", " and ") for p in _EITHER.split(_ONE_TRADE.sub("\0", v))]      # "Casualty and Surety Company" is one company
    firm = [p for p in parts if _only_company(p) or (_COMPANY_END.search(p) and _COMPANY_WORDS.sub("", p))]
    if len(firm) > 1 and (any(_only_company(p) for p in firm) or re.search(r"[/;|]|\bor\b", v, re.I)):
        return [_printed_company(p) if _only_company(p) else p for p in firm]
    if known and re.match(r"\W*(?:the\s+)?(?:" + dict(_CARRIERS)[known[0]] + ")", v, re.I):
        rest = re.sub(dict(_CARRIERS)[known[0]], " ", v, flags=re.I)
        tail = re.search(r"[,;(|]|\s[-\u2013\u2014]\s", v)
        if not _COMPANY_WORDS.sub("", rest) or _only_company(_AFTER_NAME.sub("", v)):
            return [_printed_company(v)]                    # ANDINT6 (A6-3): that insurer's own name, as printed
        if tail and _only_company(v[:tail.start()]):
            return [_printed_company(v[:tail.start()] if _OFFICE_LINE.search(v[tail.start():]) else v)]     # and without its office
    return [v]


def _find_carrier(rows, sections, text):
    """(carrier, names, notes): one carrier and no names, or no carrier, the names that could not be told apart, and what the page has to say about it."""
    said, elsewhere, refused, unsure, aside = _stated_carriers(rows, sections)
    head, stray, unresolved, beside = _letterhead_carriers(text)
    short = lambda s, n=80: "\u201c" + re.sub(r"\s+", " ", s).strip()[:n] + "\u201d"
    names = []
    for value in said:
        if not (_UNSTATED.match(value) or _is_placeholder(value) or _is_template_text(value)):
            _add(names, _carrier_value(value))
    told = lambda found: [f"The carrier line says {short(v)}, which " + ("reads as an earlier carrier or other cover" if why == "not now" else "is not a company's name")
                          + ". The carrier is left blank: enter the right one." for v, why in found[:1]]
    if (said or refused) and not names:                     # the label itself says it is not stated, or holds something else
        return "", [], told(refused)
    apart = lambda more: [n for n in more if not any(_one_insurer(n, m) for m in names)]
    names += apart(head + ([] if said else stray))          # ANDINT4 (Q4-4): a name left alone after the total says nothing against a carrier field
    unresolved += [n for _h, v, kind in elsewhere if kind == 1 for n in _carrier_value(v)]
    if not said:                                            # ANDINT5 (Q5-2): no label to settle it, so every insurer that may be the carrier's counts
        doubts = []
        _add(doubts, unresolved)
        if names or len(doubts) > 1:
            names += apart(doubts)
    if not names and not said:
        named = []
        _add(named, [n for _h, v, _kind in elsewhere for n in _carrier_value(v)])
        if len(named) > 1:
            return "", named, []
        if named:
            h, v, kind = elsewhere[0]
            return "", [], [f"The file gives {short(v)} as a carrier only under {short(h, 60)}, " + ("which reads as other cover" if kind == 2 else "and FRAME cannot tell whether that is this claim's")
                            + ". The carrier is left blank: enter the right one."]
        if beside:
            return "", [], [f"{short(beside[0][0])} stands beside {short(beside[0][1], 60)} at the head of the file, so FRAME cannot tell whether it is the carrier. The carrier is left blank: enter the right one."]
        if aside:
            return "", [], told(aside)
        doubt = next((n for n in unresolved if _known_carriers(n) or _INSURER_FORM.search(n)), "")
        if doubt:
            return "", [], [f"{short(doubt)} stands in the file where FRAME cannot tell whose insurer it is. Enter the right carrier by hand."]
    if len(names) != 1:
        return "", names, []
    return names[0], [], [f"The carrier was read as {short(names[0])}, without {short(left, 60)} beside it. Check it against the estimate."
                          for value, left in unsure[:1] if left and _carrier_value(value) == names]


def parse_deductible(value):
    ""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    cleaned = str(value).replace("$", "").replace(",", "").strip()
    try:
        return float(cleaned)
    except (TypeError, ValueError):
        return None








_ITEM_HEAD = re.compile(r"^\s*\*?\s*(\d{1,3})\.\s+(\S.*?)\s*$")



_UNITS = r"SQ|LF|SF|EA|HR|DA|WK|MO|CY|GL|RL|BF|BX|PR"



UNIT_LIST = tuple(_UNITS.split("|"))
_QTY_UNIT_LEAD = re.compile(rf"^\s*([\d,]+(?:\.\d+)?)\s*({_UNITS})\b(.*)$", re.I)
# FRAME ANDINT5 (Q5-5): a match starts where its run of digits and commas starts (or right after the last amount), so a long run is walked once, not once
# for every digit. What matches is the same: from inside a run nothing matches that does not match from its start.
_QTY_UNIT_TAIL = re.compile(rf"(?<![\d,])([\d,]+(?:\.\d+)?)\s*({_UNITS})\b", re.I)
_MONEY = re.compile(r"(?:(?<![\d,])|(?<=\.\d\d))([\d,]+\.\d{2})")


_NOT_AN_ITEM = re.compile(
    r"^\s*(totals?:|line item totals?:|grand total|area totals?:|recap of|quantity\s+unit|"
    r"continued\b|page:|date:)", re.I)


def _to_float(s):
    try:
        return float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return None



















_AREA_HEADER = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 _\-/&']{1,48})\s*$")

_NOT_A_STRUCTURE = re.compile(
    r"^\s*(description|quantity|unit|price|tax|rcv|acv|depreciation|total|totals|subtotal|"
    r"grand total|recap|summary|continued|page|date|notes?|remarks?|coverage|deductible|"
    r"line item totals?|area totals?|material|labor|overhead|profit|estimate|claim|insured|"
    r"policy|adjuster|contact|phone|email|address)\b", re.I)
DEFAULT_STRUCTURE_ID = "roof"








_TRADE_WORDS = re.compile(
    r"\b(valley|ridge|hip|cap|flash|flashing|appurtenance|shingles?|shakes?|felt|underlay|starter|"
    r"drip|edge|vent|ventilat|pipe|jack|chimney|skylight|gutter|downspout|siding|paint|fascia|"
    r"soffit|decking|sheath|ice|water|barrier|tear[- ]?off|removal|replacement|repair|labor|"
    r"material|dumpster|permit|steep|charge|slope|roofing|restoration|service|remodel|"
    r"contents|cleaning|general|conditions|demolition|framing|drywall|insulation)\b", re.I)







_NON_ROOF_AREA = re.compile(
    r"^(ext[_ ]?surfaces?|exterior(\s+surfaces?)?|elevations?|interior)$", re.I)







_ROOM_OR_ELEVATION = re.compile(
    r"\b(elevation|bath(room)?|bedroom|kitchen|living(\s*room)?|dining(\s*room)?|family\s*room|"
    r"great\s*room|bonus\s*room|rec\s*room|hall(way)?|closet|laundry|utility|mud\s*room|office|den|"
    r"study|foyer|entry(way)?|stair(s|way|well)?|pantry|nook|loft|basement|attic|crawl\s*space|"
    r"master|main\s*level|upper\s*level|lower\s*level|(first|second|third|ground|top)\s*floor)\b", re.I)


def _looks_like_area_header(raw):
    ""





    if _ITEM_HEAD.match(raw) or _NOT_AN_ITEM.match(raw) or _NOT_A_STRUCTURE.match(raw):
        return None
    if _MONEY.search(raw) or _QTY_UNIT_TAIL.search(raw):
        return None                                  
    m = _AREA_HEADER.match(raw)
    if not m:
        return None
    name = m.group(1).strip()
    if not re.search(r"[A-Za-z]", name) or len(name.split()) > 5:
        return None
    if _TRADE_WORDS.search(name):
        return None                                  
    if _NON_ROOF_AREA.match(name):
        return None                                  
    if _ROOM_OR_ELEVATION.search(name):
        return None                                  
    if propose_category(name)[0] is not None:
        return None                                  
    return name




UNREAD_NO_QUANTITY = "NO_QUANTITY"        
UNREAD_NO_UNIT = "NO_UNIT"                
_UNREAD_WORDS = {UNREAD_NO_QUANTITY: "no quantity could be read", UNREAD_NO_UNIT: "no quantity with a known unit could be read"}


HOLD_REPEATED = "REPEATED"                
HOLD_CONTINUED = "CONTINUED"              
HOLD_SAMPLE_PAGE = "SAMPLE_PAGE"          
_HOLD_WORDS = {HOLD_REPEATED: "the same number and wording appear more than once",
               HOLD_CONTINUED: "marked as continued, with different wording",
               HOLD_SAMPLE_PAGE: "on a page that also has sample wording"}
_CONTINUED = re.compile(r"\(?\s*\bcontinued\b\s*\)?[\s:\-\u2013]*", re.I)
_LEADS_WITH_NUMBER = re.compile(r"^\s*[\d,]*\d(?:\.\d+)?")


_PAGE_MARK = re.compile(r"^Page: (\d+) of (\d+) \[FRAME\]$")
_WEAK_SAMPLE_MARKER = "provided for reference only"          


def _segments(text):
    ""

    raw = text.splitlines()
    marks = [m for m in (_PAGE_MARK.match(x) for x in raw) if m]
    known = bool(marks) and [(int(m.group(1)), int(m.group(2))) for m in marks] == [(k + 1, len(marks)) for k in range(len(marks))]
    out, part = [], 0
    for line in raw:
        if _PAGE_MARK.match(line):
            pieces = ["", ""]
        else:
            pieces = _PAGE_SPLIT.split(line)
        ends = _PAGE_MARK.match(line) is not None or not known
        for k, piece in enumerate(pieces):
            out.append({"text": piece, "page": part + 1 if known else None, "part": part})
            if k < len(pieces) - 1 and ends:
                part += 1
    if known:
        for x in out:
            x["page"] = min(x["page"], len(marks))
    return out


def _sample_blocks(segs):
    ""

    texts = {}
    for x in segs:
        texts.setdefault(x["part"], []).append(x["text"])
    texts = {p: "\n".join(t).lower() for p, t in texts.items() if "".join(t).strip()}
    signs = {p: {m for m in _SAMPLE_MARKERS if m in t} for p, t in texts.items()}
    if texts and all(m == {_WEAK_SAMPLE_MARKER} for m in signs.values()):
        return {}                               
    out, number, before = {}, 0, False
    for p in sorted(texts):
        if signs[p]:
            number += 0 if before else 1
            out[p] = number
        before = bool(signs[p])
    return out


def _classify(numbered, blocks):
    ""




    def key(x):
        return x["n"], x["wording"]

    for x in numbered:
        x["wording"] = re.sub(r"\s+", " ", _CONTINUED.sub("", x["description"]).lower()).strip()
        x["continued"] = bool(_CONTINUED.search(x["description"]))
        x["sample"] = x["part"] in blocks
    rest = numbered
    real = [x for x in rest if not x["sample"]]

    
    
    
    
    section, run, prev, beside = 0, 0, None, set()
    uncertain = set()
    for x in rest:
        if x["sample"]:
            beside.add(x["n"] + 1)
            continue
        open_place = (x["heading_ref"] == (prev["heading_ref"] if prev else None)
                      and (bool(x["after_heading"]) or x["n"] in beside))
        if prev is None:
            section = run = 1
        elif x["n"] < prev["n"]:
            run += 1
            section += 1
            if x["heading"] == prev["heading"]:
                uncertain |= {prev["section"], section}
        elif x["heading"] != prev["heading"] or open_place:
            section += 1
        if open_place:
            uncertain.add(section)
        x["section"], x["run"], prev, beside = section, run, x, set()
    for x in rest:
        if x["sample"]:
            x["section"], x["run"], x["section_uncertain"] = section + blocks[x["part"]], None, True
            x["hold"] = HOLD_SAMPLE_PAGE
    starts = {}
    for x in real:
        starts.setdefault(x["run"], x["n"])
        x["section_uncertain"] = x["section"] in uncertain

    
    joined = set()
    for a, b in zip(real, real[1:]):
        if a["n"] != b["n"] or a["heading"] != b["heading"]:
            continue
        for x, y in ((a, b), (b, a)):
            if not x["wording"]:
                x["wording"] = y["wording"]     
        broken = a["part"] != b["part"] or a["continued"] or b["continued"]
        if a["wording"] == b["wording"]:
            blank = [x for x in (a, b) if x["item"] is None]
            if broken and len(blank) == 1 and id(a) not in joined:
                joined.add(id(blank[0]))
        elif (a["continued"] or b["continued"]) and a["item"] is not None and b["item"] is not None:
            a["hold"] = b["hold"] = HOLD_CONTINUED
            a["with"], b["with"] = [b["ref"]], [a["ref"]]

    
    groups = {}
    for x in real:
        if x["item"] is not None:
            groups.setdefault(key(x), []).append(x)
    for same in groups.values():
        if len(same) < 2:
            continue
        own = (len({x["run"] for x in same}) == len(same) and all(starts[x["run"]] == 1 for x in same)
               and all(x["heading"] for x in same) and len({x["heading"] for x in same}) == len(same))
        if own:
            continue                            
        for x in same:
            x["hold"], x["with"] = HOLD_REPEATED, [y["ref"] for y in same if y is not x]

    unread = [x for x in rest if x["item"] is None and id(x) not in joined]
    
    seq, at, fills = [], 0, {}
    for i, x in enumerate(rest):
        if id(x) in joined:
            continue
        if x["sample"]:
            block = blocks[x["part"]]
            if block not in fills:
                after = next((y["n"] for y in rest[i:] if not y["sample"]), None)
                fills[block] = after not in (None, 1, at, at + 1)
            if not fills[block] or x["n"] != at + 1:
                continue
        seq.append(x["n"])
        at = x["n"]
    gaps = ([] if sorted(seq) == list(range(1, len(seq) + 1)) else
            [{"after": a, "before": b} for a, b in zip([0] + seq, seq) if b not in (a, a + 1, 1)])
    return {"unread": unread, "gaps": gaps, "uncertain": bool(uncertain), "listed": [x for x in rest if x["item"] is not None]}


def _extract_lines(segs, evidence=None):
    ""


    lines = [x["text"] for x in segs]
    blocks = _sample_blocks(segs)
    items = []
    numbered = []                     
    i = 0
    n = len(lines)
    current_structure = None          
    heading_ref = None                
    outer = None                      
    own_headings, sample_headings = [], []      
    while i < n:
        raw = lines[i]
        inside = segs[i]["part"] in blocks
        if inside and outer is None:
            outer, current_structure, heading_ref = (current_structure, heading_ref), None, None
        elif not inside and outer is not None:
            (current_structure, heading_ref), outer = outer, None
        if _NOT_AN_ITEM.match(raw):
            i += 1
            continue
        head = _ITEM_HEAD.match(raw)
        if not head:
            
            area = _looks_like_area_header(raw)
            if area:
                current_structure, heading_ref = area, f"o{i + 1}"
                if inside and not any(m in area.lower() for m in _SAMPLE_MARKERS):      
                    own_headings.append(area)
                    sample_headings.append(area)
            i += 1
            continue
        number = int(head.group(1))
        desc = head.group(2).strip()
        met = {"ref": f"o{i + 1}", "n": number, "description": re.sub(r"\s{2,}", " ", desc), "heading": current_structure,
               "item": None, "reason": UNREAD_NO_QUANTITY,          
               "heading_ref": heading_ref, "page": segs[i]["page"], "part": segs[i]["part"], "after_heading": [] if inside else own_headings, "raw": raw.strip()}

        qty = unit = None
        rcv = None

        
        tail = _QTY_UNIT_TAIL.search(desc)
        if tail and not re.match(r"^\d", desc):
            
            if desc.rstrip().endswith(tail.group(0).strip()) or tail.end() > len(desc) - 12:
                qty = _to_float(tail.group(1))
                unit = tail.group(2).upper()
                desc = desc[:tail.start()].strip(" -\u2013\t")

        
        j = i + 1
        if qty is None:
            while j < n and not lines[j].strip():
                j += 1
            if j < n and (segs[j]["part"] in blocks) == inside:      
                lead = _QTY_UNIT_LEAD.match(lines[j])
                if lead:
                    qty = _to_float(lead.group(1))
                    unit = lead.group(2).upper()
                    monies = _MONEY.findall(lead.group(3) or "")
                    if len(monies) >= 3:
                        rcv = _to_float(monies[2])          
                    met["raw"] += "\n" + lines[j].strip()
                    i = j                                    
                elif _LEADS_WITH_NUMBER.match(lines[j]) and not _ITEM_HEAD.match(lines[j]):
                    met["reason"] = UNREAD_NO_UNIT           

        if qty is None or not unit:
            if not _NOT_AN_ITEM.match(desc) or _CONTINUED.match(desc):      
                numbered.append(met)
                own_headings = own_headings if inside else []           
            i += 1
            continue                                         

        desc = re.sub(r"\s{2,}", " ", desc).strip()
        cat, in_scope, confidence, needs_mapping, reason = propose_category(desc)
        disposition, _dcat = propose_disposition(desc)
        items.append({
            "n": number,
            "description": desc,
            "qty": qty,
            "unit": unit,
            "rcv": rcv,                                      
            "suggested_category": cat,
            "suggested_in_scope": in_scope,
            "suggested_disposition": disposition,           
            "suggested_operation": propose_operation(desc), 
            "suggested_operation_basis": propose_activity(desc)["basis"],   
            "confidence": confidence,
            "needs_mapping": needs_mapping,
            "reason": reason,
            
            
            "suggested_structure_id": current_structure,
            "structure_confidence": "medium" if current_structure else "default",
        })
        numbered.append(dict(met, item=items[-1], description=desc))         
        own_headings = own_headings if inside else []                        
        i += 1
    
    
    found = _classify(numbered, blocks)
    out = []
    for x in found["listed"]:
        x["item"]["occurrence"] = {"id": x["ref"], "page": x["page"], "raw": x["raw"], "section": x["section"],
                                   "heading_id": x["heading_ref"], "section_uncertain": bool(x.get("section_uncertain"))}
        x["item"]["hold"] = {"reason": x["hold"], "with": list(x.get("with") or [])} if x.get("hold") else None
        out.append(x["item"])
    if evidence is not None:                                                 
        def told(x):
            return {"ref": x["ref"], "n": x["n"], "description": x["description"], "heading": x["heading"], "page": x["page"]}
        evidence["unread_lines"] = [dict(told(x), reason=x["reason"]) for x in found["unread"]]
        evidence["number_gaps"] = found["gaps"]
        evidence["sample_headings"] = sample_headings
        evidence["sections_uncertain"] = found["uncertain"]
    return out










_CORE_RULES = [
    (r"valley\s*metal|valley\s*flashing",              "VALLEY_METAL",     True,  "high"),
    (r"pipe\s*jack|jack\s*flash|vent\s*pipe\s*flash",  "PIPE_JACK_FLASH",  True,  "high"),
    (r"chimney\s*flash|counter\s*flash",               "CHIMNEY_FLASH",    True,  "high"),
    (r"step\s*flash",                                  "STEP_FLASH",       True,  "high"),
    (r"endwall|headwall",                              "ENDWALL_FLASH",    True,  "high"),
    (r"transition\s*flash",                            "TRANSITION_FLASH", True,  "high"),
    (r"skylight\s*flash|skylight",                     "SKYLIGHT_FLASH",   True,  "medium"),
    (r"ridge\s*cap|hip\s*(?:and|&|/)\s*ridge",         "RIDGE_CAPS",       True,  "high"),
    (r"hip\s*cap",                                     "HIP_CAPS",         True,  "high"),
    (r"ridge\s*vent",                                  "RIDGE_VENT",       True,  "high"),
    (r"drip\s*edge",                                   "DRIP_EDGE",        True,  "high"),
    (r"starter",                                       "STARTER",          True,  "high"),
    (r"ice\s*(?:and|&)?\s*water|ice\s*&\s*water|\biws\b", "IWS",           True,  "high"),
    (r"felt|underlayment",                             "FIELD_FELT",       True,  "high"),
    (r"tear\s*-?\s*off|remove\s*roof",                 "FIELD_TEAROFF",    True,  "medium"),
    (r"box\s*vent|turtle\s*vent",                      "BOX_VENT",         True,  "high"),
    (r"turbine",                                       "TURBINE_VENT",     True,  "high"),
    
    
    
    
    
    
    (r"power\s*attic\s*vent|power\s*vent|roof\s*mount\s*power", "POWER_VENT", True, "high"),
    
    
    
    
    
    (r"exhaust\s*cap|vent\s*cap|\bcap\b\s*-?\s*through\s*roof", "VENT_CAP", True, "high"),
    
    
    
    (r"flue\s*cap",                                    "FLUE_CAP",         True,  "high"),
    (r"steep\s*charge|steep\s*roof",                   "STEEP_CHARGE",     True,  "medium"),
    (r"high\s*slope",                                  "HIGH_SLOPE_CHARGE", True, "medium"),
    (r"chimney\s*chase",                               "CHIMNEY_CHASE_COVER", True, "medium"),
    (r"gable|cornice",                                 "GABLE_CORNICE",    True,  "medium"),
    
    
    
    
    (r"roofer\s*-?\s*per\s*hour|\broofer\b|roofing\s*labor", "ROOFER_LABOR", True, "medium"),
    (r"general\s*labor|labor\s*-?\s*general",          "GENERAL_LABOR",    True,  "medium"),
    
    
    
    
    (r"haul\s*debris|debris\s*removal|dump\s*fee|dumpster|haul\s*-?\s*off|haul\s*away", "DEBRIS_DISPOSAL", True, "high"),
    
    (r"ladder.{0,20}(?:jack|plank)|jacks?\s*(?:and|&)\s*plank|\bstaging\b|scaffold|\blift\b\s*-?\s*(?:rent|per)|equipment\s*(?:rent|-)", "EQUIPMENT", True, "medium"),
]



_NOT_ROOF = [
    (r"gutter",            "gutters are not part of the roof covering scope"),
    (r"downspout",         "downspouts are not part of the roof covering scope"),
    
    
    
    (r"fireplace",         "fireplace line is not roof scope"),
    (r"labor\s*minimum",   "labor minimum is not a roof scope line"),
    (r"siding|window|fence|screen", "not a roof scope line"),
    
    
    
    
    (r"(?<!roof )\bdeck\b(?!ing)(?!\s*sheath)", "a deck is exterior carpentry, not roof covering scope"),
    
    
    
    
    
    (r"\bsoffit\b(?!\s*vent)(?!\s*return)",   "soffit is exterior carpentry, not roof covering scope"),
    (r"\bfascia\b(?!\s*flash)",  "fascia is exterior carpentry, not roof covering scope"),
    (r"house\s*wrap|housewrap|building\s*wrap", "house wrap is a wall weather barrier, not roof scope"),
    (r"\bstucco\b",              "stucco is an exterior wall finish, not roof scope"),
    (r"drywall|sheetrock|gypsum\s*board", "drywall is interior finish, not roof scope"),
    (r"\bcarpet\b|\bflooring\b|hardwood\s*floor|vinyl\s*plank|laminate\s*floor", "flooring is not roof scope"),
    (r"content\s*manipulation|\bcontents\b", "contents handling is not roof scope"),
    
    
    (r"(?:prime|paint|repaint|seal|stain)\w*\s+.{0,30}?(?:soffit|fascia|siding|brick|masonry|stucco|exterior|interior|trim|drywall|deck|fence|door|window)",
                           "painting of a non-roof surface is not roof scope"),
]






def _all_rules():
    ""

    return ([(pat, cat, ins, conf, False) for pat, cat, ins, conf in _CORE_RULES]
            + [(p.pattern, p.category_id, p.in_scope, p.confidence, bool(p.field)) for p in carrier_patterns()])


class _RulesView(Sequence):
    ""

    def __getitem__(self, i):
        return [r[:4] for r in _all_rules()][i]

    def __len__(self):
        return len(_all_rules())


_RULES = _RulesView()











_OPERATION_PHRASES = (
    (r"detach\s*(?:&|and|/)\s*reset|\bd\s*&\s*r\b", "DETACH_RESET"),
    (r"material[\s-]*only|\bmat\.?\s*only", "MATERIAL_ONLY"),
    (r"labor[\s-]*only", "INSTALL_ONLY"),                       
    (r"\br\s*&\s*r\b|remove\s*(?:&|and)\s*replace|replace\s*\(?\s*w/?\s*removal\)?", "R_AND_R"),
    (r"\btear[\s-]*off\b", "TEAR_OFF"),
    (r"\bremov(?:e|al)\b", "REMOVE"),
    (r"\binstall\b", "INSTALL_ONLY"),
    (r"\breplace\b", "REPLACE"),
)




_ACTIVITY_WORD = (r"(?:(?:re-?)?install|remov|replac|tear[\s-]*off|detach|reset|labor|material|"
                  r"\br\s*&\s*r\b|\bd\s*&\s*r\b)")
_ACTIVITY_NEGATED = re.compile(
    r"(?:\bno\b|\bnot\b|\bwithout\b|\bw/?o\b|\bexcl\w*|\bexcept\w*|\bless\b|\bomit\w*)[^.;]{0,40}?" + _ACTIVITY_WORD
    + r"|" + _ACTIVITY_WORD + r"[^.;]{0,40}?(?:\bnot\b|\bexcl\w*|\bby\s+others?\b|\bomit\w*)")
_ACTIVITY_FAMILIES = {
    "REMOVE": r"remov", "TEAR_OFF": r"tear[\s-]*off", "REPLACE": r"replac", "INSTALL_ONLY": r"install|labor[\s-]*only",
    "DETACH_RESET": r"detach|reset|\bd\s*&\s*r\b", "MATERIAL_ONLY": r"material[\s-]*only|\bmat\.?\s*only",
    "R_AND_R": r"\br\s*&\s*r\b"}
_ACTIVITY_WITHIN = {"R_AND_R": ("R_AND_R", "REMOVE", "REPLACE")}          


def propose_activity(description):
    ""





    low = str(description or "").lower()
    for pat, op in _OPERATION_PHRASES:
        if re.search(pat, low):
            own = _ACTIVITY_WITHIN.get(op, (op,))
            other = any(re.search(rx, low) for fam, rx in _ACTIVITY_FAMILIES.items() if fam not in own)
            return {"op": op, "basis": "UNCLEAR" if other or _ACTIVITY_NEGATED.search(low) else "STATED"}
    if propose_category(description)[0] is not None:
        return {"op": "REPLACE", "basis": "BARE"}
    return {"op": None, "basis": None}


def propose_operation(description):
    ""



    
    
    
    
    
    return propose_activity(description)["op"]


def propose_category(description):
    ""













    d = (description or "").lower()
    if not d.strip():
        return None, False, "low", True, "empty description"

    for pat, reason in _NOT_ROOF:
        if re.search(pat, d):
            return None, False, "high", False, reason

    matches = [(cat, in_scope, conf, field) for pat, cat, in_scope, conf, field in _all_rules()
               if re.search(pat, d) and cat in REGISTRY_28]        
    if not matches:
        return None, False, "low", True, "could not map this description to a category"
    specific = [m for m in matches if not m[3]]
    cat, in_scope, conf = (specific[0] if specific else matches[0])[:3]
    return cat, in_scope, conf, False, ""





_INTERIOR = (r"drywall|sheetrock|gypsum|\bcarpet\b|\bflooring\b|hardwood|vinyl\s*plank|laminate|"
             r"\bcontents?\b|content\s*manipulation|ceiling|\binsulation\b|(?:prime|paint|repaint|seal|stain)"
             r"\w*\s+.{0,30}?(?:interior|drywall|ceiling)")


def propose_disposition(description):
    ""








    cat, in_scope, _conf, needs_mapping, _reason = propose_category(description)
    if needs_mapping:
        return "undecided", None
    if cat is not None:
        return "in_scope", cat
    d = (description or "").lower()
    return ("interior" if re.search(_INTERIOR, d) else "exterior"), None








_NON_ROOF_TRADE = [
    (r"gutter\s*guard|gutter|downspout",            "gutters"),
    (r"house\s*wrap|housewrap|building\s*wrap",      "house wrap"),
    (r"\bsoffit\b|\bfascia\b",                        "soffit & fascia"),
    (r"siding",                                       "siding"),
    (r"\bstucco\b",                                   "stucco"),
    (r"drywall|sheetrock|gypsum",                     "drywall"),
    (r"\bcarpet\b|\bflooring\b|hardwood\s*floor|vinyl\s*plank|laminate", "flooring"),
    (r"prime|paint|repaint|\bseal\b|stain",           "paint"),
    (r"\bfence\b",                                     "fencing"),
    (r"\bdeck\b",                                      "decking"),
    (r"\bscreen\b|\bwindow\b",                         "windows"),
    (r"fireplace",                                     "fireplace"),
    (r"content",                                       "contents"),
    (r"debris|dumpster|haul|dump\s*fee",              "debris removal"),
]


def _non_roof_trade(description):
    d = (description or "").lower()
    for pat, trade in _NON_ROOF_TRADE:
        if re.search(pat, d):
            return trade
    return "other non-roof work"


def summarize_non_roof(lines):
    ""



    exterior = interior = 0
    for l in (lines or []):
        disp = l.get("disposition")
        if disp == "exterior":
            exterior += 1
        elif disp == "interior":
            interior += 1
    return {"exterior": exterior, "interior": interior, "count": exterior + interior}


# FRAME ANDINT4 (Q4-3): the reader's patterns look at a run of spaces from each of its places. A run longer than any page is wide is read as 200 of the
# same characters. Line ends are never touched, a shorter run is not touched, and the estimate itself is stored elsewhere as it came.
_LONG_GAP = re.compile("([^\\S\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]{200})[^\\S\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]+")


def parse_carrier_estimate_text(text):
    ""









    notes = []
    raw = _LONG_GAP.sub(r"\1", text) if isinstance(text, str) else ""

    
    stripped = raw.strip()
    words = re.findall(r"[A-Za-z]{2,}", stripped)
    if (len(stripped) < _MIN_MEANINGFUL_CHARS) or (len(words) < _MIN_MEANINGFUL_WORDS):
        return {
            "status": TEXT_LAYER_ABSENT,
            "claim_header": _blank_header(),
            "lines": [],
            "notes": ["No readable text layer was found in this file (it looks like a scan or "
                      "photo). Enter the line items manually."],
            "reading": {"unread_lines": [], "number_gaps": [], "header_missing": [],      
                        "sample_headings": [], "sections_uncertain": False},
        }

    
    
    lines = _strip_sample_pages(re.sub(r"(?m)^(Page: \d+) of \d+ \[FRAME\]$", r"\1", raw)).splitlines()

    rows = _field_rows(lines)
    sections = _sections(rows)
    header = _find_header(rows, sections)
    
    
    
    carrier, carriers_named, carrier_notes = _find_carrier(rows, sections, raw)
    if carrier:
        header["carrier"] = carrier

    reading = {}
    items = _extract_lines(_segments(raw), reading)

    claim_header = _blank_header()
    claim_header.update({k: v for k, v in header.items() if v})
    ded = parse_deductible(claim_header.get("deductible"))
    if ded is not None:
        claim_header["deductible"] = ded                      

    missing = [k for k, v in claim_header.items() if v in (None, "")]
    if missing:
        notes.append("Not found in the file (left blank for you to fill): " + ", ".join(missing) + ".")
    if carriers_named:
        notes.append("The file names more than one carrier (" + "; ".join(f"\u201c{c}\u201d" for c in carriers_named[:5])
                     + "). The carrier is left blank: enter the right one.")
    notes.extend(carrier_notes)
    flagged = [i["n"] for i in items if i["needs_mapping"]]
    if flagged:
        notes.append("Could not map line(s) " + ", ".join(str(n) for n in flagged)
                     + " to a category — please choose one or mark them out of scope.")
    if not items:
        notes.append("No line items could be read from this file. Add them manually below.")

    
    unread, gaps = reading["unread_lines"], reading["number_gaps"]
    if unread:
        notes.append("Not listed: " + "; ".join(f"line {u['n']}, \u201c{u['description'][:80]}\u201d ({_UNREAD_WORDS[u['reason']]})"
                                               for u in unread[:10])
                     + (f"; and {len(unread) - 10} more" if len(unread) > 10 else "")
                     + ". Check the estimate and add by hand any that apply.")
    if gaps:
        notes.append("The line numbers do not run on " + "; ".join(
            (f"from {g['after']} to {g['before']}" if g["after"] else f"from the start (the first is {g['before']})") for g in gaps[:10])
                     + (f"; and at {len(gaps) - 10} more places" if len(gaps) > 10 else "")
                     + ". A line may be missing there. Check the estimate.")
    
    def place(x):
        return f"line {x['n']}" + (f" (p. {x['page']})" if x["page"] else "")

    def several(words):
        return "; ".join(words[:10]) + (f"; and {len(words) - 10} more" if len(words) > 10 else "")
    held = [i for i in items if i["hold"]]
    for why in (HOLD_REPEATED, HOLD_CONTINUED, HOLD_SAMPLE_PAGE):
        mine = [i for i in held if i["hold"]["reason"] == why]
        if mine:
            notes.append(f"Held, {_HOLD_WORDS[why]}: " + several([place(dict(i, page=i["occurrence"]["page"])) for i in mine])
                         + ". Each is listed below with its own quantity and is not compared until you decide on it."
                         + (" It may be an example or real work. Section, ticked-line and batch choices do not decide it."
                            if why == HOLD_SAMPLE_PAGE else ""))
    if reading["sections_uncertain"]:
        notes.append("For some lines the estimate does not make the building clear: the numbers start again under the same heading or none, or "
                     "the lines follow a page with sample wording. Confirm the building of each section.")
    if reading["sample_headings"] and reading["sections_uncertain"]:           
        notes.append("Headings on a page with sample wording: " + several([f"\u201c{h}\u201d" for h in dict.fromkeys(reading["sample_headings"])])
                     + ". The lines after that page may stand under one of them.")
    reading["header_missing"] = missing

    status = (PARSED if (items and not missing and not unread and not gaps and not held and not reading["sections_uncertain"])
              else PARSED_PARTIAL)
    return {"status": status, "claim_header": claim_header, "lines": items, "notes": notes, "reading": reading}


def _blank_header():
    return {"insured": "", "loss_address": "", "claim_number": "", "policy_number": "",
            "carrier": "", "price_list": "", "type_of_loss": "", "date_of_loss": "",
            "deductible": ""}







