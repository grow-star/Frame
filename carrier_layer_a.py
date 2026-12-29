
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


def _find_header(lines):
    ""
    header = {}
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        for field, patterns in _HEADER_LABELS:
            if field in header:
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
                    for nxt in lines[idx + 1: idx + 3]:
                        nxt = nxt.strip()
                        if not nxt or _STOP_LABELS.match(nxt):
                            break
                        if _ADDRESS_TAIL.match(nxt):
                            parts.append(nxt)
                            break
                    header[field] = ", ".join(parts)
                else:
                    header[field] = value
                break
    return header


def _find_carrier(text):
    low = text.lower()
    for name, pat in _CARRIERS:
        if re.search(pat, low):
            return name
    return ""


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
_QTY_UNIT_TAIL = re.compile(rf"([\d,]+(?:\.\d+)?)\s*({_UNITS})\b", re.I)
_MONEY = re.compile(r"([\d,]+\.\d{2})")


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


def parse_carrier_estimate_text(text):
    ""









    notes = []
    raw = text if isinstance(text, str) else ""

    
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

    header = _find_header(lines)
    
    
    
    carrier = _find_carrier(raw)
    # A single explicit header can identify an insurer outside the known-name list.
    if not carrier:
        names = {}
        for line in lines:
            if any(marker in line.lower() for marker in _SAMPLE_MARKERS):
                names.clear()
                break
            match = re.fullmatch(r"\s*Carrier\s*:\s*(.{1,100})", line, re.I)
            if match:
                value = match.group(1).strip()
                if (_is_placeholder(value) or value.casefold() in {"n/a","na","none","unknown","not available","not provided","tbd"}
                        or not any(c.isalpha() for c in value) or re.search(r"[:<>|@]|\s{3,}", value)):
                    names.clear()
                    break
                names.setdefault(value.casefold(), value)
        if len(names) == 1:
            carrier = next(iter(names.values()))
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







