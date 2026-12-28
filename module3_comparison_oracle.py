
""





























from module3_keying import key_and_normalize
from shared_category_registry import REGISTRY_SET
from shared_category_registry import field_category_ids   
from operation_dimension import (
    apply_operation_overlay,
    carrier_operation_for_category,
    required_operation_for_category,
    default_required_operation,
    operation_delta,
    operations_comparable,
    R_AND_R, REPLACE, UNKNOWN_OP,
)








ALWAYS_R_AND_R = frozenset({
    "CHIMNEY_FLASH",   
    "VENT_CAP",        
    "POWER_VENT",      
    
})






def _required_op_ctx(category_id, required_operations, is_replacement):
    ""



    if required_operations and category_id in required_operations:
        return required_operations[category_id]
    if category_id in ALWAYS_R_AND_R:
        return R_AND_R
    base = default_required_operation(category_id)
    if is_replacement and base == R_AND_R and category_id not in field_category_ids():
        return REPLACE
    return base


FLOORS = {"SQ": 0.10, "LF": 0.50, "SF": 5.0, "HR": 0.25}

def classify(required, approved, unit):
    ""
    signed = round(required - approved, 4)
    if unit == "EA":
        return ("MATCHED", "EXACT_EA", signed) if required == approved \
               else ("QUANTITY_DIFFERENCE", "EXACT_EA", signed)
    diff = abs(required - approved)
    rel = diff / required if required else float("inf")
    if rel <= 0.02:
        return "MATCHED", "RELATIVE_2PCT", signed          
    if diff <= FLOORS[unit]:
        return "MATCHED", "ABSOLUTE_FLOOR", signed         
    return "QUANTITY_DIFFERENCE", "OUTSIDE_TOLERANCE", signed  


_FOLD = {"RIDGE_CAPS", "HIP_CAPS"}





_CARRIER_FOLD = {"RIDGE_HIP_CAP": ("RIDGE_CAPS", "HIP_CAPS")}





_CARRIER_COMBINED_ID = {"RIDGE_HIP_CAP": "RIDGE_HIP_CAP"}


_UNLIKE_UNIT_LISTED = frozenset({"STARTER", "RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP"})


def _entry_operations(entry):
    ""
    ops = entry.get("operations") or []
    return [(o["op"], o["qty"]) for o in ops] if len(ops) > 1 else []


def _entry_rows(entry, carrier_op):
    ""
    rows = ([(op, q, entry["unit"]) for op, q in (_entry_operations(entry) or [(carrier_op or UNKNOWN_OP, entry["qty"])])]
            + [(o["op"], o["qty"], o["unit"]) for o in entry.get("other_unit_operations") or []])
    return sorted(rows, key=lambda r: (str(r[2]), str(r[0]), float(r[1])))       


def _listed(rows):
    return [{"operation": op, "quantity": q, "unit": u} for op, q, u in rows]


def _exclusion_facts(entry):
    ""

    def _v(k):
        v = entry.get(k) if isinstance(entry, dict) else None
        return v if isinstance(v, str) and v.strip() else None
    return {"exclusion_reason": _v("reason"), "exclusion_source_text": _v("source_text"),
            "exclusions": _exclusion_list(entry)}                  


def required_operation_basis(rqty, runit, req_op, rows, basis_ops=None):
    ""



    ops = frozenset(basis_ops) if basis_ops else frozenset({req_op})
    if req_op is None or rqty is None:
        return None
    same = [float(r["quantity"]) for r in rows if r.get("operation") in ops and r.get("unit", runit) == runit]
    if not same:
        return None
    q = round(sum(same), 4)
    st, basis, diff = classify(rqty, q, runit)
    return {"operations": sorted(o for o in ops if any(r.get("operation") == o for r in rows)), "approved_quantity": q,
            "unit": runit, "state": st, "tolerance_basis": basis, "difference": diff}


def _exclusion_list(entry):
    ""

    if not isinstance(entry, dict):
        return []
    xl = entry.get("exclusion_lines")
    if xl:
        return [{k: x[k] for k in ("qty", "unit", "op", "reason", "source_text", "user_note") if x.get(k) not in (None, "")}
                for x in xl]
    f = {"exclusion_reason": entry.get("reason") if isinstance(entry.get("reason"), str) and entry["reason"].strip() else None,
         "exclusion_source_text": entry.get("source_text") if isinstance(entry.get("source_text"), str) and entry["source_text"].strip() else None}
    one = {"qty": entry.get("qty"), "unit": entry.get("unit")}
    if f["exclusion_reason"]:
        one["reason"] = f["exclusion_reason"]
    if f["exclusion_source_text"]:
        one["source_text"] = f["exclusion_source_text"]
    return [{k: v for k, v in one.items() if v not in (None, "")}]


def _explicit_basis(rqty, runit, req_op, rows):
    ""


    if req_op is None:
        return None
    q = [float(r["quantity"]) for r in rows if r.get("operation") == req_op and r.get("unit") == runit]
    if not q:
        return None
    return {"operation": req_op, "approved_quantity": round(sum(q), 4), "unit": runit, "required_quantity": rqty, "qualified": True}


def _compare_entry(line, entry, rqty, runit, req_op, carrier_op):
    ""






    ops, unit = _entry_operations(entry), entry["unit"]
    el = [dict(x) for x in entry.get("entered_lines") or ()]
    if el:
        line["entered_lines"] = el
    at = entry.get("activity_totals") or {}
    if at:                                                 
        line["activity_totals"] = dict(at)
    inferred = bool(entry.get("inferred_partition"))
    if entry.get("other_unit_operations"):
        
        
        
        rows_all = _entry_rows(entry, carrier_op)
        same = [r for r in rows_all if r[2] == runit]
        other = [r for r in rows_all if r[2] != runit]
        resolved = (not inferred and req_op is not None and bool(same)
                    and all(operations_comparable(req_op, op) for op, _q, _u in rows_all)
                    and all(op != req_op for op, _q, _u in other))
        if resolved:
            rows = _listed(rows_all)
            for row in rows:
                if row["operation"] != req_op:
                    row["operation_delta"] = operation_delta(req_op, row["operation"])
            line.update(state="OPERATION_SPLIT", required_operation=req_op, approved_operations=rows, operation_match=False)
            _b = required_operation_basis(rqty, runit, req_op, rows)
            if _b is not None:
                line["required_operation_comparison"] = _b
        else:
            
            line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None,
                        approved_unit=None, approved_operations=_listed(rows_all))
            apply_operation_overlay(line, req_op, None)
            _eb = _explicit_basis(rqty, runit, req_op, line["approved_operations"])
            if _eb is not None:
                line["explicit_basis"] = _eb
    elif unit != runit:                                    
        line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None if ops else entry["qty"],
                    approved_unit=unit)
        if ops:
            line["approved_operations"] = _listed(_entry_rows(entry, carrier_op))
        apply_operation_overlay(line, req_op, None if ops else carrier_op)
    elif at and not at["comparable"] and not ops and not operations_comparable(req_op, carrier_op):
        
        
        line.update(state="OPERATION_SPLIT", required_operation=req_op, operation_match=None,
                    approved_operations=_listed([(carrier_op or UNKNOWN_OP, entry["qty"], runit)]))
    elif ops:
        
        
        
        
        compared = (not inferred) and all(operations_comparable(req_op, op) for op, _q in ops)
        rows = _listed((op, q, runit) for op, q in ops)
        for row in rows:
            if compared and row["operation"] != req_op:
                row["operation_delta"] = operation_delta(req_op, row["operation"])
        line.update(state="OPERATION_SPLIT", required_operation=req_op, approved_operations=rows,
                    operation_match=(False if compared else None))
        if inferred:
            line.update(operation_inferred=True, entered_sides=[dict(x) for x in entry.get("entered_sides") or ()])
            
            
            _eb = _explicit_basis(rqty, runit, req_op, [{"operation": x["op"], "quantity": x["qty"], "unit": x["unit"]}
                                                        for x in el if not x.get("pair_side")])
            if _eb is not None:
                line["explicit_basis"] = _eb
        elif compared:
            _b = required_operation_basis(rqty, runit, req_op, rows)
            if _b is not None:
                line["required_operation_comparison"] = _b
    else:
        st, basis, diff = classify(rqty, entry["qty"], runit)
        line.update(state=st, approved_quantity=entry["qty"], approved_unit=unit, tolerance_basis=basis,
                    required_scope_difference=(diff if st == "QUANTITY_DIFFERENCE" else None))
        
        if entry.get("rr_pair"):
            line["carrier_pair_note"] = entry.get("pair_note")
        apply_operation_overlay(line, req_op, carrier_op)
        if line.get("state") == "QUANTITY_DIFFERENCE" and line.get("operation_match") is False:
            
            
            
            line["quantity_state"] = {"state": st, "tolerance_basis": basis, "required_scope_difference": diff}
            line.update(state="OPERATION_DIFFERENCE", required_scope_difference=None)


def build_comparison(required, carrier, required_operations=None, is_replacement=False):
    ""








    
    
    
    _fids = field_category_ids()
    if carrier is None:                                    
        return {"mode": "REQUIRED_SCOPE_ONLY", "comparison_precondition": None,
                "lines": [], "required_only": [k for k in required if k not in _FOLD]}

    approved, excluded, unmapped = carrier["approved"], carrier["excluded"], carrier["unmapped"]
    lines, matched = [], set()
    excl_used = set()                                      

    for rkey, rent in required.items():
        if rkey in _FOLD:                                  
            continue
        cat = "RIDGE_HIP_CAP" if rkey == "RIDGE_HIP_CAP__combined" else rkey
        runit, rqty = rent["comparison_unit"], rent["comparison_quantity"]
        line = {"category_id": cat, "required_quantity": rqty, "required_unit": runit}
        if cat in _fids:                       
            line["supporting_quantity"] = rent.get("supporting_quantity")
            line["supporting_unit"] = "EA"

        
        
        
        
        
        
        
        
        
        
        
        
        
        _labels = rent.get("labels") or []
        _user_labels = [L for L in _labels if L.get("user_defined")]
        if _user_labels and cat not in _fids and _CARRIER_FOLD.get(cat) is None:
            _generic_qty = round(sum(L["qty"] for L in _labels if not L.get("user_defined")), 4)
            _gen_cite = next((L.get("citation") for L in _labels if not L.get("user_defined")), None)
            if _generic_qty > 1e-9:
                gline = {"category_id": cat, "required_quantity": _generic_qty, "required_unit": runit,
                         "row_citation": _gen_cite}
                if cat in approved:
                    matched.add(cat)
                    _compare_entry(gline, approved[cat], _generic_qty, runit,
                                   _required_op_ctx(cat, required_operations, is_replacement),
                                   carrier_operation_for_category(carrier, cat))
                    if cat in excluded:                    
                        excl_used.add(cat)
                        gline["carrier_exclusions"] = _exclusion_list(excluded[cat])
                elif cat in excluded:
                    excl_used.add(cat)
                    gline.update(state="MISSING_FROM_CARRIER_EXCLUDED",
                                 **_exclusion_facts(excluded[cat]))
                else:
                    gline.update(state="MISSING_FROM_CARRIER")
                if cat not in approved:
                    apply_operation_overlay(gline, _required_op_ctx(cat, required_operations, is_replacement),
                                            carrier_operation_for_category(carrier, cat))
                lines.append(gline)
            for L in _labels:
                if not L.get("user_defined"):
                    continue
                
                
                uline = {"category_id": cat, "label": L["label"],
                         "required_quantity": L["qty"], "required_unit": L["unit"],
                         "state": "MISSING_FROM_CARRIER", "row_citation": L.get("citation")}
                apply_operation_overlay(uline, _required_op_ctx(cat, required_operations, is_replacement), None)
                lines.append(uline)
            continue

        
        
        
        
        combine_ids = _CARRIER_FOLD.get(cat)
        if combine_ids is not None:
            present = [cid for cid in combine_ids if cid in approved]
            _comb = _CARRIER_COMBINED_ID.get(cat)
            
            _xids = [cid for cid in dict.fromkeys(([_comb] if _comb else []) + list(combine_ids)) if cid in excluded]
            excl_used.update(_xids)
            _xl = [dict(x, category_id=cid) for cid in _xids for x in _exclusion_list(excluded[cid])]
            if _comb is not None and _comb in approved and present:
                
                for cid in [_comb] + present:
                    matched.add(cid)
                line.update(state="UNMAPPED_REVIEW", note="possible_cap_overlap", approved_quantity=None, approved_unit=None,
                            carrier_cap_rows=[{"category_id": cid, "quantity": q, "unit": u}
                                              for cid in sorted([_comb] + present)          
                                              for _op, q, u in _entry_rows(approved[cid], None)])
                apply_operation_overlay(line, _required_op_ctx(cat, required_operations, is_replacement), None)
                if _xl:
                    line["carrier_exclusions"] = _xl
                lines.append(line)
                continue
            if _comb is not None and _comb in approved:
                present = [_comb]                                 
            if present:
                for cid in present:
                    matched.add(cid)
                
                
                req_op = _required_op_ctx(cat, required_operations, is_replacement)
                groups = {}
                for cid in present:
                    for op, q, u in _entry_rows(approved[cid], carrier_operation_for_category(carrier, cid)):
                        groups[(op, u)] = round(groups.get((op, u), 0.0) + float(q), 4)
                aunits = sorted({u for _op, u in groups})
                if len(aunits) > 1:                        
                    line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None, approved_unit=None,
                                approved_operations=_listed((op, groups[(op, u)], u) for op, u in sorted(groups)))
                    apply_operation_overlay(line, req_op, None)
                    _el = [dict(x, category_id=cid) for cid in present for x in approved[cid].get("entered_lines") or ()]
                    if _el:                                
                        line["entered_lines"] = _el
                else:
                    ops = [{"op": op, "qty": groups[(op, u)]} for op, u in sorted(groups)]
                    pair = next((approved[cid] for cid in present if approved[cid].get("rr_pair")), {})
                    _inf = [approved[cid] for cid in present if approved[cid].get("inferred_partition")]   
                    _compare_entry(line, {"unit": aunits[0], "qty": ops[0]["qty"], "operations": ops,
                                          "rr_pair": pair.get("rr_pair"), "pair_note": pair.get("pair_note"),
                                          "inferred_partition": bool(_inf),
                                          "entered_lines": [dict(x, category_id=cid) for cid in present
                                                            for x in approved[cid].get("entered_lines") or ()],   
                                          "entered_sides": [dict(x, category_id=cid) for cid in present
                                                            if approved[cid].get("inferred_partition")
                                                            for x in approved[cid].get("entered_sides") or ()]},
                                   rqty, runit, req_op, ops[0]["op"])
                    if len(present) > 1 and aunits[0] == runit:
                        line["combined_carrier_from"] = present   
                if _xl:
                    line["carrier_exclusions"] = _xl
            elif _xids:                                    
                _f = _exclusion_facts(excluded[_xids[0]])
                line.update(state="MISSING_FROM_CARRIER_EXCLUDED", exclusion_reason=_f["exclusion_reason"],
                            exclusion_source_text=_f["exclusion_source_text"], exclusions=_xl)
                apply_operation_overlay(line, _required_op_ctx(cat, required_operations, is_replacement), None)
            else:
                line.update(state="MISSING_FROM_CARRIER")
                apply_operation_overlay(line, _required_op_ctx(cat, required_operations, is_replacement), None)
            lines.append(line)
            continue

        if cat in approved:
            matched.add(cat)
            _compare_entry(line, approved[cat], rqty, runit,   
                           _required_op_ctx(cat, required_operations, is_replacement),
                           carrier_operation_for_category(carrier, cat))
            if cat in excluded:                            
                excl_used.add(cat)
                line["carrier_exclusions"] = _exclusion_list(excluded[cat])
            lines.append(line)
            continue
        elif cat in excluded:                              
            excl_used.add(cat)
            line.update(state="MISSING_FROM_CARRIER_EXCLUDED",
                        **_exclusion_facts(excluded[cat]))
        else:
            line.update(state="MISSING_FROM_CARRIER")
        
        
        apply_operation_overlay(
            line,
            _required_op_ctx(cat, required_operations, is_replacement),
            carrier_operation_for_category(carrier, cat),
        )
        lines.append(line)

    
    
    for cat in sorted(c for c in excluded if c not in excl_used):
        _f = _exclusion_facts(excluded[cat])
        lines.append({"category_id": cat, "state": "CARRIER_EXCLUDED_UNREQUIRED", "exclusion_reason": _f["exclusion_reason"],
                      "exclusion_source_text": _f["exclusion_source_text"], "exclusions": _f["exclusions"]})

    for cat, a in approved.items():                        
        if cat not in matched:
            ack = {"category_id": cat, "state": "ACKNOWLEDGED_ONLY",
                   "approved_quantity": a["qty"], "approved_unit": a["unit"]}
            if _entry_operations(a) or (a.get("other_unit_operations") and cat in _UNLIKE_UNIT_LISTED):   
                ack.update(approved_quantity=None, approved_operations=_listed(
                    _entry_rows(a, carrier_operation_for_category(carrier, cat))))
            
            
            apply_operation_overlay(ack, None, carrier_operation_for_category(carrier, cat))
            lines.append(ack)

    unresolved = [{"description": d, "state": "UNMAPPED_REVIEW"} for d in unmapped]
    return {"mode": "COMPARISON", "comparison_precondition": "SHARED_AREA_ASSERTED_BY_UPLOAD",
            "lines": lines, "unresolved": unresolved}











