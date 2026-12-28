""










































































from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

from appurtenance_types import other_category_not_single_item                      
from appurtenance_types import (MISLABEL_FACTOR, is_run_category, mislabel_citation, resolve_type,
                                size_suggests_mislabel, standard_base_in)



REASON_SIZE_EXCEEDS_BASE = "SIZE_EXCEEDS_STANDARD_BASE"




















REASON_OTHER_VENT_CAP_STANDARD_TYPE = "OTHER_VENT_CAP_STANDARD_TYPE_AVAILABLE"
REASON_RUN_CATEGORY_ON_ITEM = "RUN_CATEGORY_ON_SINGLE_ITEM"





REASON_CATEGORY_NOT_SINGLE_ITEM = "CATEGORY_NOT_SINGLE_ITEM"
_NOT_CONFIRMABLE = frozenset({REASON_RUN_CATEGORY_ON_ITEM, REASON_CATEGORY_NOT_SINGLE_ITEM})

SOURCE_XML = "XML"
SOURCE_USER = "USER"

DECISION_CONFIRMED = "CONFIRMED"


@dataclass
class ReviewItem:
    ""
    source: str                     
    item_id: str                    
    host_id: str                    
    declared_type: str              
    declared_category: str          
    width_in: float
    height_in: float
    standard_base_in: float
    factor: float
    reason_code: str
    group: str                      
    blocking: bool                  
    decision_key: str = ""          
    
    
    confirmable: bool = True

    def label(self) -> str:
        host = f" / host {self.host_id}" if self.host_id else ""
        return f"{self.item_id}{host}"

    def reason_text(self) -> str:
        ""





        if self.reason_code == REASON_RUN_CATEGORY_ON_ITEM:
            run = _RUN_WORDS.get(self.declared_category.upper(), self.declared_category)
            return (f"{self.label()} is entered as Other with the category {run}. {run.capitalize()} is "
                    f"billed by the run (LF) along {_RUN_WHERE.get(self.declared_category.upper(), 'its edge')}, "
                    f"never as a single item, so this cannot be scoped as it stands. Choose the item's actual "
                    f"type (for a roof exhaust cap, Exhaust cap) or a different category.")
        if self.reason_code == REASON_CATEGORY_NOT_SINGLE_ITEM:          
            return (f"{self.label()} is entered as Other with the category {self.declared_category}, which "
                    f"is not a category a single item can carry, so this cannot be scoped as it stands. Choose one "
                    f"of the listed categories, leave the category blank, or choose the item's actual type.")
        if self.reason_code == REASON_OTHER_VENT_CAP_STANDARD_TYPE:
            size = ""
            if self.factor:
                size = (f" Its longest measured dimension is {max(self.width_in, self.height_in):g} in, "
                        f"against an exhaust cap's {self.standard_base_in:g} in flashing base "
                        f"({self.factor:g}x).")
            if not self.confirmable:                                   
                return (f"{self.label()} is entered as Other with the category Vent cap.{size} On this roof covering a "
                        f"confirmation cannot answer this: the measured opening is not a verified flange of an exhaust "
                        f"cap. Choose the item's actual type to continue.")
            return (f"{self.label()} is entered as Other with the category Vent cap. A roof exhaust cap is now "
                    f"a standard type: choose Exhaust cap so it is compared with the carrier's exhaust-cap "
                    f"line, or confirm it as a custom item, which is listed as its own row and is not matched "
                    f"to a carrier line.{size}")
        t = resolve_type(self.declared_type, self.declared_category)
        name = (t.note.split(",")[0] if t is not None and t.note else self.declared_type)
        return (f"{self.label()} is marked {self.declared_type.title()}"
                + (f" ({self.declared_category})" if self.declared_category else "")
                + f"; its longest measured dimension is {max(self.width_in, self.height_in):g} in, "
                f"while {name} normally has a {self.standard_base_in:g} in flashing base "
                f"({self.factor:g}x). Please verify the type."
                + ("" if self.confirmable else
                   " On this roof covering a confirmation cannot answer this: the measured opening is not a verified "
                   "flange of that type. Choose the item's actual type to continue."))   

    def as_dict(self) -> dict:
        d = asdict(self)
        d["label"] = self.label()
        d["reason_text"] = self.reason_text()
        return d


@dataclass
class ReviewReport:
    ""
    ok: bool
    items: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)
    error: str = ""
    roof_fingerprint: str = ""

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "error": self.error,
            "roof_fingerprint": self.roof_fingerprint,
            "items": [i.as_dict() for i in self.items],
            "unresolved": [i.as_dict() for i in self.unresolved],
            "unresolved_ids": sorted({i.item_id for i in self.unresolved}),
            "blocked": bool(self.unresolved) or not self.ok,
        }




_RUN_WORDS = {"RIDGE_VENT": "ridge vent", "STEP_FLASH": "step flashing", "ENDWALL_FLASH": "endwall flashing",
              "TRANSITION_FLASH": "transition flashing"}
_RUN_WHERE = {"RIDGE_VENT": "the ridge", "STEP_FLASH": "the wall", "ENDWALL_FLASH": "the wall",
              "TRANSITION_FLASH": "the pitch or system boundary"}


def _classification_reason(declared_type, declared_category):
    ""


    if str(declared_type or "").strip().upper() != "OTHER":
        return None
    if is_run_category(declared_category):
        return REASON_RUN_CATEGORY_ON_ITEM
    if str(declared_category or "").strip().upper() == "VENT_CAP":
        return REASON_OTHER_VENT_CAP_STANDARD_TYPE
    if other_category_not_single_item(declared_type, declared_category):     
        return REASON_CATEGORY_NOT_SINGLE_ITEM
    return None



def roof_fingerprint(xml_text: str) -> str:
    ""






    return hashlib.sha256((xml_text or "").encode("utf-8")).hexdigest()[:16]


def _num(v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if f == f and abs(f) != float("inf") else 0.0


def _norm(v) -> str:
    return str(v if v is not None else "").strip()


def _member_identity(item, dims) -> tuple:
    ""





    w, h = dims
    return (_norm(item.item_id), _norm(item.host_id), _num(w), _num(h))


def _nominal_member(item_id, host_id, w_in, h_in, declared_type, declared_category) -> tuple:
    ""






    return (_norm(item_id), _norm(host_id), _num(w_in), _num(h_in), _norm(declared_type),
            _norm(declared_category))


def decision_key(*, roof: str, source: str, group: str, declared_type: str, declared_category: str,
                 width_in: float = 0.0, height_in: float = 0.0, dims: Sequence = (),
                 members: Sequence = (), nominal: Sequence = (), reason: str = "") -> str:
    ""






































































    pairs = ([(round(_num(w), 2), round(_num(h), 2)) for w, h in dims] if dims
             else [(round(_num(width_in), 2), round(_num(height_in), 2))])
    
    
    who = sorted((_norm(i).upper(), _norm(h).upper(),
                  round(_num(w), 2), round(_num(ht), 2)) for i, h, w, ht in members)
    body = {
        "roof": _norm(roof),
        "source": _norm(source).upper(),
        "group": _norm(group),
        "type": _norm(declared_type).upper(),
        "category": _norm(declared_category).upper(),
        "dims": sorted(pairs),
        "members": who,
    }
    if reason and reason != REASON_SIZE_EXCEEDS_BASE:
        body["reason"] = _norm(reason).upper()
    if nominal:
        body["nominal"] = sorted((_norm(i).upper(), _norm(h).upper(), round(_num(w), 2),
                                  round(_num(ht), 2), _norm(t).upper(), _norm(c).upper())
                                 for i, h, w, ht, t, c in nominal)
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]



def _xml_measurements(geom) -> dict:
    ""







    from candidate_emitters import emit_penetration_candidates
    out = {}
    for cand in emit_penetration_candidates(geom):
        params = cand.params or {}
        g = params.get("appurtenance_geometry") or {}
        pid = _norm(params.get("penetration_face_id"))
        if not pid:
            continue
        out[pid] = (_norm(params.get("host_facet_id")), g.get("w"), g.get("h"))
    return out


def _facts(mis, declared_type, declared_category):
    ""


    if mis is not None:
        return mis
    return (standard_base_in(declared_type, declared_category or None) or 0.0, 0.0, 0.0)


def _xml_size_question_confirmable(host_id, sel) -> bool:
    ""








    try:
        from roof_systems import system_for_facet
        from geometry_core import declares_nominal_point_base
        return not declares_nominal_point_base(system_for_facet(str(host_id), sel or {}))
    except Exception:                                              
        return True


def review_items(xml_text: str, ui_selection: Mapping[str, Any] | None, *, geom=None):
    ""




    sel = ui_selection if isinstance(ui_selection, Mapping) else {}
    roof = roof_fingerprint(xml_text)
    items: list = []

    if geom is None:
        from eagleview_geometry_parser import parse_eagleview_geometry
        geom = parse_eagleview_geometry(xml_text)
    measured = _xml_measurements(geom)

    
    rows = [r for r in (sel.get("appurtenances") or ()) if isinstance(r, Mapping)]
    in_scope_pens = {_norm(r.get("penetration_face_id")): r for r in rows}

    
    
    
    
    
    
    unknown = sorted(pid for pid in in_scope_pens if pid and pid not in measured)
    if unknown:
        raise LookupError(
            f"selection names penetration(s) {unknown} that this roof's geometry does not contain; "
            f"the review facts cannot be established, so nothing may be treated as resolved")

    
    collected: list = []        
    
    
    
    
    nominal: dict = {}
    for pid, (host, w_ft, h_ft) in sorted(measured.items()):
        row = in_scope_pens.get(pid)
        declared_type = _norm((row or {}).get("kind_label") or (row or {}).get("type"))
        declared_cat = _norm((row or {}).get("other_category"))
        if not declared_type:
            
            
            
            continue
        group = _norm((row or {}).get("group")) or pid
        mis = size_suggests_mislabel(declared_type, declared_cat or None, w_ft, h_ft)
        why = _classification_reason(declared_type, declared_cat)          
        if mis is None and why is None:
            nominal.setdefault((SOURCE_XML, group), []).append(_nominal_member(
                pid, host, _num(w_ft) * 12.0, _num(h_ft) * 12.0, declared_type, declared_cat))
            continue
        base, measured_in, factor = _facts(mis, declared_type, declared_cat)
        collected.append((ReviewItem(
            source=SOURCE_XML, item_id=pid, host_id=host,
            declared_type=declared_type, declared_category=declared_cat,
            width_in=round(_num(w_ft) * 12.0, 2), height_in=round(_num(h_ft) * 12.0, 2),
            standard_base_in=float(base), factor=float(factor),
            reason_code=why or REASON_SIZE_EXCEEDS_BASE, group=group,
            blocking=row is not None,
            
            
            
            confirmable=(why not in _NOT_CONFIRMABLE
                         and (mis is None or _xml_size_question_confirmable(host, sel)))),
            (_num(w_ft) * 12.0, _num(h_ft) * 12.0)))

    for r in (sel.get("user_appurtenance_repairs") or ()):
        if not isinstance(r, Mapping):
            continue
        designator = _norm(r.get("designator") or r.get("label"))
        declared_type = _norm(r.get("kind_label") or r.get("type"))
        declared_cat = _norm(r.get("other_category"))
        if not designator or not declared_type:
            continue
        
        
        
        w_ft, h_ft = r.get("width"), r.get("height")
        group = _norm(r.get("group")) or designator
        mis = size_suggests_mislabel(declared_type, declared_cat or None, w_ft, h_ft)
        why = _classification_reason(declared_type, declared_cat)          
        if mis is None and why is None:
            nominal.setdefault((SOURCE_USER, group), []).append(_nominal_member(
                designator, r.get("host_facet_id"), _num(w_ft) * 12.0, _num(h_ft) * 12.0,
                declared_type, declared_cat))
            continue
        base, measured_in, factor = _facts(mis, declared_type, declared_cat)
        collected.append((ReviewItem(
            source=SOURCE_USER, item_id=designator, host_id=_norm(r.get("host_facet_id")),
            declared_type=declared_type, declared_category=declared_cat,
            width_in=round(_num(w_ft) * 12.0, 2), height_in=round(_num(h_ft) * 12.0, 2),
            standard_base_in=float(base), factor=float(factor),
            reason_code=why or REASON_SIZE_EXCEEDS_BASE, group=group,
            blocking=bool(r.get("repair_event", True)), confirmable=why not in _NOT_CONFIRMABLE),
            (_num(w_ft) * 12.0, _num(h_ft) * 12.0)))

    
    
    
    
    buckets: dict = {}
    for item, dims in collected:
        buckets.setdefault((item.source, item.group), []).append((item, dims))
    items = []
    for (source, group), members in buckets.items():
        
        
        
        rest = nominal.get((source, group), [])
        types = {(m.declared_type.upper(), m.declared_category.upper()) for m, _ in members}
        if len(types) > 1:
            
            
            
            
            for item, dims in members:
                item.decision_key = decision_key(
                    roof=roof, source=source, group=f"{group}#{item.item_id}",
                    declared_type=item.declared_type, declared_category=item.declared_category,
                    dims=[dims], members=[_member_identity(item, dims)], nominal=rest,
                    reason=item.reason_code)
                items.append(item)
            continue
        dtype, dcat = next(iter(types))
        
        
        
        
        
        key = decision_key(roof=roof, source=source, group=group, declared_type=dtype,
                           declared_category=dcat, dims=[d for _, d in members],
                           members=[_member_identity(m, d) for m, d in members], nominal=rest,
                           reason=members[0][0].reason_code)
        for item, _ in members:
            item.decision_key = key
            items.append(item)
    items.sort(key=lambda i: (i.source, i.item_id))
    return items, roof


def confirmed_keys(ui_selection: Mapping[str, Any] | None):
    ""






    sel = ui_selection if isinstance(ui_selection, Mapping) else {}
    out = set()
    for row in (sel.get("appurtenance_reviews") or ()):
        if not isinstance(row, Mapping):
            continue
        key = _norm(row.get("key"))
        if len(key) != 32 or any(c not in "0123456789abcdef" for c in key.lower()):
            continue
        if _norm(row.get("decision")).upper() != DECISION_CONFIRMED:
            continue
        out.add(key.lower())
    return out


def review_report(xml_text: str, ui_selection: Mapping[str, Any] | None, *, geom=None) -> ReviewReport:
    ""







    try:
        items, roof = review_items(xml_text, ui_selection, geom=geom)
    except Exception as exc:                                       
        return ReviewReport(ok=False, error=f"{type(exc).__name__}: {exc}",
                            roof_fingerprint=roof_fingerprint(xml_text))
    have = confirmed_keys(ui_selection)
    
    
    unresolved = [i for i in items if i.blocking and (not i.confirmable or i.decision_key not in have)]
    return ReviewReport(ok=True, items=items, unresolved=unresolved, roof_fingerprint=roof)


def strip_internal_question(citation: str) -> str:
    ""









    text = str(citation or "")
    marker = "; SIZE DOES NOT MATCH THE LABEL"
    if marker not in text:
        return text
    while marker in text:
        at = text.find(marker)
        end = text.find(MISLABEL_CLAUSE_END, at)
        text = text[:at].rstrip() + (text[end + len(MISLABEL_CLAUSE_END):] if end >= 0 else "")
    return "; ".join(dict.fromkeys(part for part in text.split("; ") if part))




MISLABEL_CLAUSE_PREFIX = "; SIZE DOES NOT MATCH THE LABEL"
MISLABEL_CLAUSE_END = mislabel_citation((10.0, 78.0, 7.8)).rpartition(")")[2]      
assert MISLABEL_CLAUSE_END.strip(), "appurtenance_types.mislabel_citation no longer ends with words after its figures"
assert mislabel_citation((10.0, 78.0, 7.8)).startswith(MISLABEL_CLAUSE_PREFIX), (
    "appurtenance_types.mislabel_citation no longer starts with the clause this module strips; "
    "strip_internal_question would silently stop working")



def clear_resolved_questions(result) -> int:
    ""
















    import dataclasses

    
    
    
    
    
    
    
    def cleared(lines):
        ""
        rebuilt, changed = [], 0
        for line in lines:
            cite = getattr(line, "citation", None)
            if isinstance(cite, str) and MISLABEL_CLAUSE_PREFIX in cite:
                rebuilt.append(dataclasses.replace(line, citation=strip_internal_question(cite)))
                changed += 1
            else:
                rebuilt.append(line)
        return (tuple(rebuilt) if isinstance(lines, tuple) else rebuilt), changed

    n = 0
    for bucket in ("aggregated_scope", "scope_lines", "lines"):
        lines = getattr(result, bucket, None)
        if not lines:
            continue
        rebuilt, changed = cleared(lines)
        if changed:
            object.__setattr__(result, bucket, rebuilt)
            n += changed
    by_building = getattr(result, "aggregated_scope_by_structure", None)
    if by_building:
        done = [(sid, *cleared(lines)) for sid, lines in by_building]
        if any(changed for _sid, _lines, changed in done):
            object.__setattr__(result, "aggregated_scope_by_structure", tuple((sid, lines) for sid, lines, _changed in done))
    return n


def export_review_gate(xml_text: str, ui_selection: Mapping[str, Any] | None, *, geom=None) -> dict:
    ""









    return review_report(xml_text, ui_selection, geom=geom).as_dict()
