""








































from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Iterable, Mapping, Optional

PJF = "PIPE_JACK_FLASH"
SIZES = ("GENERIC", "PIPE_6", "PIPE_8")
SIZE_ENUM = ("UNSPECIFIED",) + SIZES

PIPE_KIND_SIZE = {"PIPE": "GENERIC", "PIPE_6": "PIPE_6", "PIPE_8": "PIPE_8"}
SIZED_KINDS = ("PIPE_6", "PIPE_8")




REQUIRED_ITEM_SIZE = {
    "pipe-jack flashing": "GENERIC",
    "pipe-jack flashing - 6 in pipe": "PIPE_6",
    "pipe-jack flashing - 8 in pipe": "PIPE_8",
}
SIZE_WORDS = {"GENERIC": "generic pipe jack", "PIPE_6": "6-inch pipe jack", "PIPE_8": "8-inch pipe jack",
              "UNIDENTIFIED": "pipe jack of an unidentified size"}
ROW_KEYS = ("pipe_jack_size", "pipe_jack_verified", "pipe_jack_all_units", "pipe_jack_binding")
BINDING_RE = re.compile(r"^pjv1:[0-9a-f]{32}$")

STATE_REVIEW = "PIPE_JACK_SIZE_REVIEW"
STATE_DIFFERENCE = "PIPE_JACK_SIZE_DIFFERENCE"
STATE_SURPLUS = "PIPE_JACK_CARRIER_SURPLUS"        
USER_VERIFIED = "USER_VERIFIED"


def _canon_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _norm(v) -> str:
    return str(v or "").strip().upper()



def scope_facts(xml_text: Optional[str], ui_selection: Optional[Mapping[str, Any]]) -> dict:
    ""





    sel = ui_selection if isinstance(ui_selection, Mapping) else {}
    jacks = []
    for r in sel.get("appurtenances") or ():
        if not isinstance(r, Mapping) or r.get("repair_event") is False or r.get("penetration_face_id") is None:
            continue
        kind = _norm(r.get("kind_label"))
        if kind in PIPE_KIND_SIZE or (kind == "OTHER" and _norm(r.get("other_category")) == PJF):
            jacks.append(["X", str(r.get("penetration_face_id")), kind, str(r.get("host_face_id") or ""),
                          str(r.get("other_label") or "").strip()])
    for r in sel.get("user_appurtenance_repairs") or ():
        if not isinstance(r, Mapping) or r.get("repair_event") is False or r.get("designator") is None:
            continue
        kind = _norm(r.get("kind_label"))
        if kind in PIPE_KIND_SIZE or (kind == "OTHER" and _norm(r.get("other_category")) == PJF):
            jacks.append(["U", str(r.get("designator")), kind, str(r.get("host_facet_id") or ""),
                          str(r.get("other_label") or "").strip()])
    digest = hashlib.sha256(str(xml_text or "").encode("utf-8")).hexdigest()[:32]
    return {"v": 1, "xml": digest, "jacks": sorted(jacks)}


def scope_summary(xml_text, ui_selection) -> dict:
    ""
    facts = scope_facts(xml_text, ui_selection)
    counts = {s: 0 for s in SIZES}
    for j in facts["jacks"]:
        if j[2] in PIPE_KIND_SIZE:
            counts[PIPE_KIND_SIZE[j[2]]] += 1
    return {"relevant": any(j[2] in SIZED_KINDS for j in facts["jacks"]), "sizes": counts}



def _canon_op(op) -> str:
    from manual_carrier_entry import _canon_op as _c      
    return _c(op)


def row_identity(row: Mapping[str, Any]) -> dict:
    ""
    try:
        qty = round(float(row.get("qty")), 4)
    except (TypeError, ValueError):
        qty = None
    return {"description": str(row.get("description") or ""), "category_id": str(row.get("category_id") or ""),
            "qty": qty, "unit": str(row.get("unit") or "").strip(), "op": _canon_op(row.get("op") or "R&R"),
            "structure_id": str(row.get("structure_id") or "roof"),
            "estimate_id": str(row.get("estimate_id") or "manual_1")}


def binding(row: Mapping[str, Any], facts: Mapping[str, Any]) -> str:
    ""

    body = _canon_json({"v": 1, "row": row_identity(row), "scope": dict(facts)})
    return "pjv1:" + hashlib.sha256(body.encode("utf-8")).hexdigest()[:32]


def row_evidence(row: Mapping[str, Any], facts: Optional[Mapping[str, Any]]):
    ""

    size = row.get("pipe_jack_size")
    if row.get("pipe_jack_verified") is not True:
        return None, "NOT_ASSERTED"
    if size not in SIZES:
        return None, "NO_SIZE"
    if str(row.get("unit") or "").strip() != "EA":
        return None, "NOT_EA"
    try:
        qty = float(row.get("qty"))
    except (TypeError, ValueError):
        return None, "MALFORMED"
    if not qty > 0:
        return None, "MALFORMED"
    if qty > 1 + 1e-9 and row.get("pipe_jack_all_units") is not True:
        return None, "UNITS_NOT_CONFIRMED"
    b = row.get("pipe_jack_binding")
    if not isinstance(b, str) or not BINDING_RE.match(b):
        return None, "MALFORMED"
    if facts is None:
        return None, "NO_SCOPE_FACTS"
    if b != binding(row, facts):
        return None, "STALE"
    return size, None



def _required_sizes(required_entry):
    ""

    out = {}
    for L in (required_entry or {}).get("labels") or ():
        if L.get("user_defined"):
            continue
        size = REQUIRED_ITEM_SIZE.get(str(L.get("label") or "").strip().casefold(), "UNIDENTIFIED")
        cur = out.setdefault(size, {"qty": 0.0, "label": L.get("label"), "citation": L.get("citation")})
        cur["qty"] = round(cur["qty"] + float(L.get("qty") or 0.0), 4)
    order = list(SIZES) + ["UNIDENTIFIED"]
    return {s: out[s] for s in order if s in out}


def is_relevant(required_entry) -> bool:
    sizes = _required_sizes(required_entry)
    return any(s in sizes for s in SIZED_KINDS)


def evidence_for_view(carrier_summary: Optional[Mapping[str, Any]], structure_id: Optional[str] = None):
    ""


    if not isinstance(carrier_summary, Mapping) or "pipe_jack_evidence" not in carrier_summary:
        return None
    ev = list(carrier_summary.get("pipe_jack_evidence") or ())
    if structure_id is not None:
        return [e for e in ev if str(e.get("structure_id")) == str(structure_id)]
    if carrier_summary.get("out_of_scope_structures"):
        keep = str(carrier_summary.get("in_scope_structure"))
        return [e for e in ev if str(e.get("structure_id")) == keep]
    return ev


def _entry_ops(entry):
    if entry.get("operations"):
        return {str(o["op"]): round(float(o["qty"]), 4) for o in entry["operations"]}
    return None


def _reconciled(entry, evidence):
    ""


    if not evidence:
        return False
    ops = _entry_ops(entry)
    by_op = {}
    for e in evidence:
        by_op[e["op"]] = round(by_op.get(e["op"], 0.0) + float(e["qty"]), 4)
    if ops is not None:
        return by_op == ops
    return len(by_op) == 1 and abs(sum(by_op.values()) - float(entry.get("qty") or 0.0)) < 1e-9









REPLACEMENT_OPS = frozenset({"R_AND_R", "REPLACE"})
NOT_REPLACEMENT_OPS = frozenset({"DETACH_RESET", "REMOVE", "TEAR_OFF", "INSTALL_ONLY", "MATERIAL_ONLY"})
_LABEL_ALIAS = {"LABOR": "INSTALL_ONLY"}          
_UNDECIDED = ("label", "combined_rr")            


def row_operation(record: Mapping[str, Any]) -> str:
    ""






    from operation_dimension import CANONICAL_OPS, R_AND_R, UNKNOWN_OP, infer_effective_operation
    line = record.get("line") or {}
    lab = _LABEL_ALIAS.get(str(record.get("op") or ""), str(record.get("op") or ""))
    comp, basis = infer_effective_operation(lab if lab in CANONICAL_OPS else None, line.get("source_lines") or [])
    if lab == R_AND_R:
        return comp if basis not in _UNDECIDED else R_AND_R
    if lab in CANONICAL_OPS:
        return lab
    return comp if (basis not in _UNDECIDED and comp in CANONICAL_OPS) else UNKNOWN_OP


def operation_class(op) -> str:
    return ("REPLACEMENT" if op in REPLACEMENT_OPS else "NOT_REPLACEMENT" if op in NOT_REPLACEMENT_OPS
            else "UNKNOWN")


def _records_for_view(carrier_view, evidence):
    ""

    if evidence is not None:
        return list(evidence)
    raw = (carrier_view or {}).get("approved_lines") if isinstance(carrier_view, Mapping) else None
    if not raw:
        return None
    return [{"qty": l.get("qty"), "unit": l.get("unit") or "EA", "op": _canon_op(l.get("op")),
             "description": str(l.get("description") or ""), "verified_size": None,
             "line": {"category_id": PJF, "op": l.get("op"), "source_lines": list(l.get("source_lines") or [])}}
            for l in raw if isinstance(l, Mapping) and l.get("category_id") == PJF]


def _set_operation(line, required_op, carrier_op):
    ""



    from operation_dimension import operation_delta
    if carrier_op in REPLACEMENT_OPS:
        line.update(required_operation=required_op, carrier_operation=carrier_op, operation_match=True,
                    operation_delta=[])
    else:
        line.update(required_operation=required_op, carrier_operation=carrier_op, operation_match=False,
                    operation_delta=operation_delta(required_op, carrier_op))
        if line.get("state") == "MATCHED":
            line["state"] = "OPERATION_DIFFERENCE"
            line["required_scope_difference"] = None
    return line


def pipe_jack_operation_truth(comparison, carrier_view, evidence, *, required_op="R_AND_R"):
    ""





    from operation_dimension import DETACH_RESET, R_AND_R, UNKNOWN_OP
    if not isinstance(comparison, dict) or comparison.get("mode") != "COMPARISON":
        return comparison
    lines = comparison.get("lines")
    if not isinstance(lines, list):
        return comparison
    recs_all = _records_for_view(carrier_view, evidence)
    if not recs_all:
        return comparison
    
    
    recs, other = _split_units(recs_all)
    agg = [i for i, l in enumerate(lines) if l.get("category_id") == PJF and "label" not in l
           and not isinstance(l.get("pipe_jack_size"), dict)]
    if len(agg) == 1 and lines[agg[0]].get("state") == "UNMAPPED_REVIEW":
        line = lines[agg[0]]                     
        line["pipe_jack_size"] = _unit_conflict_info({"GENERIC": float(line.get("required_quantity") or 0.0)},
                                                     recs_all)
        return comparison
    if other and len(agg) == 1:
        lines.insert(agg[0] + 1, _other_unit_row(other))
    idx = [i for i in agg if lines[i].get("state") in ("MATCHED", "QUANTITY_DIFFERENCE")]
    if len(idx) != 1 or not recs:
        return comparison
    ops = [row_operation(r) for r in recs]
    distinct = set(ops)
    if len(distinct) == 1:
        op = ops[0]
    elif distinct <= {"REMOVE", "INSTALL_ONLY"}:
        op = DETACH_RESET                         
    elif "REMOVE" in distinct and (distinct - {"REMOVE"}) <= REPLACEMENT_OPS:
        op = R_AND_R                              
    else:
        op = UNKNOWN_OP
    if operation_class(op) == "REPLACEMENT":
        return comparison
    line = lines[idx[0]]
    if operation_class(op) == "NOT_REPLACEMENT":
        _set_operation(line, required_op, op)
        return comparison
    total = sum(float(r.get("qty") or 0) for r in recs)
    line.update(state=STATE_REVIEW, approved_unit="EA", required_scope_difference=None,
                required_operation=required_op, carrier_operation=UNKNOWN_OP, operation_match=None, operation_delta=[],
                pipe_jack_size={"required_size": "GENERIC",
                                "required_sizes": {"GENERIC": float(line.get("required_quantity") or 0.0)},
                                "carrier_lines": [_alloc_line(r, float(r.get("qty") or 0), o) for r, o in zip(recs, ops)],
                                "carrier_total_quantity": round(total, 4), "allocation": "BY_ROW",
                                "reason": "OPERATION_NOT_ESTABLISHED",
                                "net_difference": round(float(line.get("required_quantity") or 0) - total, 4)})
    return comparison



def _unit_of(record) -> str:
    return str(record.get("unit") or "EA").strip() or "EA"


def _split_units(records):
    ""
    ea = [r for r in records if _unit_of(r) == "EA"]
    return ea, [r for r in records if _unit_of(r) != "EA"]


def _unit_conflict_info(required_sizes, records):
    ""

    keys = list(required_sizes)
    return {"required_size": keys[0] if keys else None, "required_sizes": dict(required_sizes),
            "carrier_lines": [_alloc_line(r, float(r.get("qty") or 0.0), row_operation(r)) for r in records],
            "allocation": "UNIT_CONFLICT", "reason": "UNIT_NOT_COMPARABLE"}


def _other_unit_row(other):
    ""

    units = sorted({_unit_of(r) for r in other})
    qty = round(sum(float(r.get("qty") or 0.0) for r in other), 4) if len(units) == 1 else None
    return {"category_id": PJF, "label": "Pipe-jack flashing - carrier line in another unit",
            "required_quantity": None, "required_unit": "EA", "row_citation": None,
            "state": STATE_REVIEW, "approved_quantity": qty, "approved_unit": units[0] if len(units) == 1 else None,
            "required_operation": None, "carrier_operation": None, "operation_match": None, "operation_delta": [],
            "pipe_jack_size": {"required_size": None, "required_sizes": {}, "carrier_lines": [],
                               "other_unit_lines": [_alloc_line(r, float(r.get("qty") or 0.0), row_operation(r))
                                                    for r in other],
                               "allocation": "OTHER_UNIT", "reason": "UNIT_NOT_COMPARABLE_ONLY"}}


def _unreconciled_cause(records):
    ""



    ops = [row_operation(r) for r in records]
    removes = [o for o in ops if o == "REMOVE"]
    rest = [o for o in ops if o != "REMOVE"]
    if not removes:
        return "UNDETERMINED"
    if not rest:
        return "REMOVE_ONLY"
    if all(o in REPLACEMENT_OPS for o in rest):
        return "REMOVE_WITH_REPLACEMENT"
    if all(o == "INSTALL_ONLY" for o in rest):
        return "REMOVE_WITH_INSTALL"
    return "UNDETERMINED"



def _alloc_line(record, qty, op):
    ""

    return {"description": str(record.get("description") or ""), "qty": round(float(qty), 4),
            "line_qty": round(float(record.get("qty") or 0.0), 4), "unit": record.get("unit") or "EA",
            "op": op, "verified_size": record.get("verified_size"), "reason": record.get("reason")}


def _size_label(sizes, keys):
    ""

    if len(keys) == 1:
        return sizes[keys[0]]["label"]
    words = {"GENERIC": "generic", "PIPE_6": "6 in pipe", "PIPE_8": "8 in pipe"}
    parts = [words.get(k) or str(sizes[k]["label"]) for k in keys]
    return "Pipe-jack flashing - " + (", ".join(parts[:-1]) + " and " + parts[-1])


def surface_pipe_jack_sizes(comparison, required_entry, carrier_view, evidence, *, op_data: bool = True,
                            required_op: str = "R_AND_R"):
    ""





















    from module3_comparison_oracle import classify
    from operation_dimension import operation_delta

    if not isinstance(comparison, dict) or comparison.get("mode") != "COMPARISON":
        return comparison
    sizes = _required_sizes(required_entry)
    if not any(s in sizes for s in SIZED_KINDS):
        return comparison
    lines = comparison.get("lines")
    if not isinstance(lines, list):
        return comparison
    idx = [i for i, l in enumerate(lines) if l.get("category_id") == PJF and "label" not in l]
    if len(idx) != 1:
        return comparison
    approved = ((carrier_view or {}).get("approved") or {}).get(PJF)
    excluded = ((carrier_view or {}).get("excluded") or {}).get(PJF)
    keys = list(sizes)
    out = []

    def base(ks, req_qty=None):
        return {"category_id": PJF, "label": _size_label(sizes, ks),
                "required_quantity": round(sum(sizes[k]["qty"] for k in ks) if req_qty is None else req_qty, 4),
                "required_unit": "EA", "row_citation": sizes[ks[0]]["citation"]}

    def info(ks, allocs, **kw):
        d = {"required_size": ks[0], "required_sizes": {k: sizes[k]["qty"] for k in ks}, "carrier_lines": allocs,
             "carrier_total_quantity": entry_total, "allocation": "BY_ROW"}
        d.update(kw)
        return d

    if approved is None or approved.get("unit") != "EA":
        if approved is not None:                     
            if evidence:                             
                lines[idx[0]]["pipe_jack_size"] = _unit_conflict_info({k: sizes[k]["qty"] for k in keys},
                                                                      list(evidence))
            return comparison
        entry_total = 0.0
        for s in keys:
            line = base([s])
            if excluded is not None:
                line.update(state="MISSING_FROM_CARRIER_EXCLUDED", exclusion_reason=excluded.get("reason"),
                            exclusion_source_text=excluded.get("source_text"))
            else:
                line.update(state="MISSING_FROM_CARRIER")
            line["pipe_jack_size"] = info([s], [], allocation="NO_CARRIER_LINE")
            line.update(required_operation=required_op, carrier_operation=None, operation_match=True, operation_delta=[])
            out.append(line)
        lines[idx[0]:idx[0] + 1] = out
        return comparison

    
    
    ev, other = _split_units(list(evidence or []))
    ou = [_alloc_line(e, float(e.get("qty") or 0.0), row_operation(e)) for e in other]
    ops_entry = _entry_ops(approved)
    entry_total = round(sum(ops_entry.values()), 4) if ops_entry is not None else round(float(approved.get("qty") or 0.0), 4)

    if not _reconciled(approved, ev):
        
        line = base(keys)
        line.update(state=STATE_REVIEW, approved_quantity=entry_total, approved_unit="EA",
                    required_operation=required_op, carrier_operation=None, operation_match=None, operation_delta=[])
        line["pipe_jack_size"] = info(keys, [_alloc_line(e, e["qty"], row_operation(e)) for e in ev],
                                      allocation="NOT_RECONCILED", reason="NOT_RECONCILED",
                                      unreconciled_cause=_unreconciled_cause(ev), other_unit_lines=ou,
                                      net_difference=round(line["required_quantity"] - entry_total, 4))
        lines[idx[0]:idx[0] + 1] = [line]
        return comparison

    recs = [{"e": e, "op": row_operation(e), "left": round(float(e["qty"]), 4)} for e in ev]
    for r in recs:
        r["cls"] = operation_class(r["op"])
    rem = {s: float(sizes[s]["qty"]) for s in keys}
    own = {s: [] for s in keys}                  
    for cls in ("REPLACEMENT", "NOT_REPLACEMENT", "UNKNOWN"):
        for s in keys:
            for r in recs:
                if rem[s] <= 1e-9:
                    break
                if r["left"] > 1e-9 and r["e"].get("verified_size") == s and r["cls"] == cls:
                    take = round(min(r["left"], rem[s]), 4)
                    r["left"] = round(r["left"] - take, 4)
                    rem[s] = round(rem[s] - take, 4)
                    own[s].append((r, take))
    
    
    for s in keys:
        same = [r for r in recs if r["e"].get("verified_size") == s]
        if own[s] and len({r["op"] for r in same}) > 1:
            for r in same:
                if r["left"] > 1e-9:
                    own[s].append((r, r["left"]))
                    r["left"] = 0.0
    leftover = [(r, r["left"]) for r in recs if r["left"] > 1e-9]
    left_qty = round(sum(q for _, q in leftover), 4)
    short = [s for s in keys if rem[s] > 1e-9]
    group = short if (short and (left_qty > 1e-9 or other)) else []

    def allocs(pairs):
        return [_alloc_line(r["e"], q, r["op"]) for r, q in pairs]

    for s in keys:
        if s in group:
            if s == group[0]:
                pairs = [p for k in group for p in own[k]] + leftover
                carrier = round(sum(q for _, q in pairs), 4)
                line = base(group)
                unknown = any(r["e"].get("verified_size") is None or r["cls"] == "UNKNOWN" for r, _ in pairs) \
                    or bool(other)
                notrep = sorted({r["op"] for r, _ in pairs if r["cls"] == "NOT_REPLACEMENT"})
                line.update(state=STATE_REVIEW if unknown else STATE_DIFFERENCE, approved_quantity=carrier,
                            approved_unit="EA", required_operation=required_op, carrier_operation=None,
                            operation_match=None if unknown else not notrep,
                            operation_delta=[c for op in notrep for c in operation_delta(required_op, op)])
                line["pipe_jack_size"] = info(
                    group, allocs(pairs),
                    reason=("SIZE_NOT_STATED" if any(r["e"].get("verified_size") is None for r, _ in pairs)
                            else "OPERATION_NOT_ESTABLISHED" if any(r["cls"] == "UNKNOWN" for r, _ in pairs)
                            else "UNIT_NOT_COMPARABLE" if other else "SIZE_DIFFERS"),
                    other_unit_lines=ou, net_difference=round(line["required_quantity"] - carrier, 4))
                out.append(line)
            continue
        R = float(sizes[s]["qty"])
        pairs = own[s]
        got = round(sum(q for _, q in pairs), 4)
        line = base([s])
        clss = {r["cls"] for r, _ in pairs}
        ops = sorted({r["op"] for r, _ in pairs})
        if not pairs:
            line.update(state="MISSING_FROM_CARRIER", required_operation=required_op, carrier_operation=None,
                        operation_match=True, operation_delta=[])
            line["pipe_jack_size"] = info([s], [], reason="NO_UNIT_LEFT",
                                          other_lines=allocs([(r, float(r["e"]["qty"])) for r in recs]))
        elif "UNKNOWN" in clss:
            line.update(state=STATE_REVIEW, approved_quantity=got, approved_unit="EA", required_operation=required_op,
                        carrier_operation=None, operation_match=None, operation_delta=[],
                        size_verification=USER_VERIFIED)
            line["pipe_jack_size"] = info([s], allocs(pairs), reason="OPERATION_NOT_ESTABLISHED",
                                          net_difference=round(R - got, 4))
        elif len(ops) > 1 and ("NOT_REPLACEMENT" in clss or got > R + 1e-9):
            rows = []
            for op in ops:
                q = round(sum(qq for r, qq in pairs if r["op"] == op), 4)
                row = {"operation": op, "quantity": q, "unit": "EA"}
                if op not in REPLACEMENT_OPS:
                    row["operation_delta"] = operation_delta(required_op, op)
                rows.append(row)
            line.update(state="OPERATION_SPLIT", required_operation=required_op, approved_operations=rows,
                        size_verification=USER_VERIFIED)
            line["pipe_jack_size"] = info([s], allocs(pairs), net_difference=round(R - got, 4))
        else:
            st, basis, diff = classify(R, got, "EA")
            line.update(state=st, approved_quantity=got, approved_unit="EA", tolerance_basis=basis,
                        required_scope_difference=(diff if st == "QUANTITY_DIFFERENCE" else None),
                        size_verification=USER_VERIFIED)
            _set_operation(line, required_op, ops[0])
            line["pipe_jack_size"] = info([s], allocs(pairs), net_difference=round(R - got, 4))
        out.append(line)

    if leftover and not group:
        line = {"category_id": PJF, "label": "Pipe-jack flashing - additional carrier quantity",
                "required_quantity": None, "required_unit": "EA", "row_citation": None,
                "state": STATE_SURPLUS, "approved_quantity": left_qty, "approved_unit": "EA",
                "required_operation": None, "carrier_operation": None, "operation_match": None, "operation_delta": []}
        line["pipe_jack_size"] = info(keys, allocs(leftover), required_sizes={}, required_size=None,
                                      reason="CARRIER_SURPLUS", net_difference=round(-left_qty, 4))
        out.append(line)
    if other and not group:
        out.append(_other_unit_row(other))      
    lines[idx[0]:idx[0] + 1] = out
    return comparison


def pool_from_structures(pooled, structure_comparisons):
    ""



    if not isinstance(pooled, dict):
        return pooled
    by_size = {}
    for b in structure_comparisons or ():
        for l in ((b.get("scope_comparison") or {}).get("lines") or ()):
            pj = l.get("pipe_jack_size")
            if l.get("category_id") == PJF and isinstance(pj, dict):
                for s in (pj.get("required_sizes") or {}):
                    by_size.setdefault(s, []).append(l.get("state"))
    for l in pooled.get("lines") or ():
        pj = l.get("pipe_jack_size")
        if l.get("category_id") != PJF or not isinstance(pj, dict) or l.get("state") != "MATCHED":
            continue
        req = list((pj.get("required_sizes") or {}).keys()) or ["?"]
        if any(st != "MATCHED" for s in req for st in by_size.get(s, ["?"])):
            l["state"] = STATE_REVIEW
            l["required_scope_difference"] = None
            l["size_verification"] = None
            l["pipe_jack_size"] = dict(pj, allocation="BUILDINGS_DIFFER", reason="BUILDINGS_DIFFER")
    return pooled


def evidence_records(rows: Iterable[Mapping[str, Any]], lines: Iterable[Mapping[str, Any]], facts):
    ""

    out = []
    for i, (row, line) in enumerate(zip(rows, lines)):
        if row.get("status") != "Approved" or line.get("category_id") != PJF:
            continue
        size, reason = row_evidence(row, facts)
        out.append({"row_index": i, "structure_id": str(line.get("structure_id") or "roof"),
                    "estimate_id": str(line.get("estimate_id") or "manual_1"),
                    "qty": round(float(line["qty"]), 4), "unit": line.get("unit"), "op": _canon_op(line.get("op")),
                    "description": str(row.get("description") or ""),
                    "claimed_size": row.get("pipe_jack_size") if row.get("pipe_jack_size") in SIZE_ENUM else None,
                    "verified_size": size, "reason": reason,
                    "line": {"category_id": PJF, "op": line.get("op"),
                             "source_lines": [dict(s) for s in (line.get("source_lines") or [])]}})
    return out
