
""







ALLOW = {
 0: {"P3.argument_prose"},                                
 1: {"VCI"},                                              
 2: {"CSS.acknowledged", "SC.estimate_id", "SC.estimate_name", "SC.lines",
     "CSS.reference_totals", "CSS.platform_identity.platform"},
 3: {"M2.work",                                              
     "M2.required_lines", "M2.required_lines_by_structure", "M2.structure_blocks", "M2.per_shake_reasoning", "M2.citations", "SC.shake_dual",
     "M2.replacement_facets", "M2.repair_facets", "M2.eave_iws",
     "M2.building_labels",                                   
     "M2.system_boundary_disclosures",                       
     "M2.wall_runs",                                         
     "M2.layer_stacks",                                      
     "M2.low_slope_components"},                             
 4: {"M1.affected_polygons", "M1.affected_SF", "M1.facet_valley_assignments", "M1.authoritative_pct", "M1.replacement_facets"},
 5: {"SC.lines", "SC.structure_alignments", "SC.structure_comparisons", "SC.comparison_precondition", "SC.shake_dual",
     "CSS.acknowledged",   
     "SC.required_by_building",   
     "SC.required_scope", "M2.citations", "CSS.platform_identity.platform", "SC.stated_gaps",  
     "SC.mixed_rounding",    
     "SC.edge_rounding",     
     "SC.valley_rounding",   
     "SC.board_rounding",    
     "SC.low_slope_items",   
     "SC.covered_buildings",       
     "SC.buildings_not_selected",  
     "SC.excluded_structures",     
     "SC.repair_scope_state", "SC.carrier_lines_held",   
     "SC.comparison_basis", "SC.held_evidence", "SC.buildings_required_only",   
     "SC.all_lines_held", "SC.selected_lines_held",                             
     "SC.outside_this_analysis"},  
 6: {"P3.photos", "P3.captions", "SC.lines", "M2.citations"},
 7: {"P3.attachments", "P3.non_roof_ack"},
}
FORBIDDEN_EVERYWHERE = "CSS.platform_identity.inferred_platform"   




class Reader:
    def __init__(self, inputs): self.inputs = inputs; self.log = []
    def __call__(self, section, path):
        self.log.append((section, path))
        cur = self.inputs
        for p in path.split("."):
            cur = (cur or {}).get(p) if isinstance(cur, dict) else None
        return cur

def _allowed(path, prefixes):
    return any(path == a or path.startswith(a + ".") for a in prefixes)


S2_STATES = {"MATCHED", "ACKNOWLEDGED_ONLY"}



S2_AGREED_STATES = {"MATCHED"}








S5_STATES = {"QUANTITY_DIFFERENCE", "MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED",
             "OPERATION_DIFFERENCE", "UNMAPPED_REVIEW", "OPERATION_SPLIT", "MATCHED",
             
             
             
             "PIPE_JACK_SIZE_REVIEW", "PIPE_JACK_SIZE_DIFFERENCE",
             
             "PIPE_JACK_CARRIER_SURPLUS",
             
             
             "RAIN_CAP_NOT_COMPARED",
             
             
             "CHIMNEY_TOP_NOT_COMPARED",
             
             
             "MODBIT_EXTRA_BASE_NOT_COMPARED",
             
             
             "MODBIT_FIELD_REPAIR_NOT_COMPARED",
             
             
             "WALL_ASSEMBLY_NOT_COMPARED",
             
             
             "LOW_SLOPE_COMPONENT_NOT_COMPARED"}


FIELD_REPAIR_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET")




def _citation_for(inputs, category_id):
    ""



    lines = (inputs.get("M2") or {}).get("required_lines") or []
    by_cat = {ln.get("category_id"): ln.get("citation") for ln in lines}
    if category_id == "RIDGE_HIP_CAP":
        seen = []
        for c in ("RIDGE_CAPS", "HIP_CAPS"):
            cit = by_cat.get(c)
            if cit and cit not in seen:
                seen.append(cit)
        return "; ".join(seen) or None
    return by_cat.get(category_id)


def own_citation(lines, category_id):
    ""

    cats = ("RIDGE_CAPS", "HIP_CAPS") if category_id == "RIDGE_HIP_CAP" else (category_id,)
    return "; ".join(dict.fromkeys(p for c in cats for l in lines if l.get("category_id") == c
                                   for p in str(l.get("citation") or "").split("; ") if p)) or None




WITHHELD_REASONS = {
    "CARRIER_NEEDS_STRUCTURE_MAPPING": (
        "One or more carrier lines are not confirmed to a measured building, so the carrier comparison is withheld. No agreement, "
        "difference or missing item is stated. The required scope below comes from the roof measurements and is unaffected.",
        "Confirm the building for each in-scope carrier line on the carrier estimate page, or mark lines for a structure that was "
        "not measured as outside this analysis, then build the report again."),
    "CARRIER_NEEDS_ESTIMATE_SELECTION": (
        "This estimate document contains more than one named estimate, so the carrier comparison is withheld until one is "
        "selected. No agreement, difference or missing item is stated. The required scope below comes from the roof measurements "
        "and is unaffected.",
        "Keep the lines of one estimate on the carrier estimate page, then build the report again."),
}


def _heading_of(headings, sid, n):
    ""
    return headings.get(sid) or f"Building without a reference ({n})"


def _reportable_names(names):
    ""

    from module3_language_guard import scan_text
    out = []
    for n in names:
        n = " ".join(str(n).split())[:80]
        if n and n not in out and not scan_text(n)["hard"]:
            out.append(n)
    return out


def _agreed(line):
    ""
    return line["state"] in S2_AGREED_STATES and line.get("operation_match") is True




ACTIVITY_NOTES = {"CHOSEN": " (chosen on review)", "ENTERED": " (entered during review)", "OPEN": " (not confirmed)"}
OPEN_ACTIVITY = "activity not confirmed"          
_OPEN_BASES = frozenset({"READ", "OPEN"})


def _activity_basis(line, op):
    ""

    lines = [x for x in line.get("entered_lines") or () if isinstance(x, dict) and x.get("basis")]
    own = {x["basis"] for x in lines if x.get("op") == op}
    found = own or {x["basis"] for x in lines}
    if found & _OPEN_BASES:
        return "OPEN"
    return next(iter(own)) if len(own) == 1 else "LISTED"


def _activity_bases(line):
    ""
    from operation_dimension import UNKNOWN_OP
    if not any(isinstance(x, dict) and x.get("basis") for x in line.get("entered_lines") or ()):
        return {}
    ops = {x.get("op") for x in line["entered_lines"]} | {o.get("operation") for o in line.get("approved_operations") or ()} | {line.get("carrier_operation")}
    return {op: _activity_basis(line, op) for op in sorted(ops - {None, UNKNOWN_OP})}


def _work_not_compared(line):
    ""


    from operation_dimension import OP_LABEL, UNKNOWN_OP
    if line.get("operation_match") is not None or isinstance(line.get("pipe_jack_size"), dict):
        return None

    def name(op):
        if op in (None, UNKNOWN_OP):
            return OPEN_ACTIVITY
        return OP_LABEL.get(op) or str(op).replace("_", " ").capitalize()

    st = line["state"]
    _fw = line.get("field_work") or {}
    if _fw.get("conclusion") == "ACTIVITY_OPEN":                   
        return "carrier activity not confirmed; work not compared"
    if _fw.get("conclusion") == "REMOVAL_OPEN":
        return ("a removal line is held for a decision; removal not compared" if any(x.get("held") for x in _fw["lines"])
                else "a separate removal line is not settled; removal not compared")
    if _fw.get("conclusion") == "REMOVAL_QUALIFIED":               
        return "replacement compared; how a separate removal line relates to it is not settled"
    if _fw.get("conclusion") == "REMOVAL_LISTED":                  
        return "replacement quantity only; removal listed separately; work not compared"
    if _fw.get("conclusion") == "REMOVAL_ALONE":                   
        return "removal listed; no replacement line confirmed; work not compared"
    if _fw.get("conclusion") == "WORK_LISTED":
        return "carrier lines listed; work not compared"
    if st in ("MATCHED", "QUANTITY_DIFFERENCE"):
        op = line.get("carrier_operation")
        how = _activity_basis(line, op)                                
        said = ("carrier operation not established" if op in (None, UNKNOWN_OP) or how in _OPEN_BASES
                else f"carrier operation: {name(op)}" if how == "STATED" else f"listed operation: {name(op)}{ACTIVITY_NOTES.get(how, '')}")
        return f"quantity only; {said}; work not compared"
    if st == "OPERATION_SPLIT" and line.get("operation_inferred"):   
        
        return (f"required {float(line['required_quantity']):,.2f} {line.get('required_unit') or ''}; carrier Remove / Install "
                f"not confirmed as one operation")
    if st == "OPERATION_SPLIT":
        return f"required {float(line['required_quantity']):,.2f} {line.get('required_unit') or ''}; work not compared"
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations") and line.get("activity_totals"):
        return "carrier activities as listed; units differ; work not compared"                     
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations") and line.get("entered_lines"):
        
        
        
        from category_display_names import category_display_name
        side = {"REMOVE": "Remove", "INSTALL_ONLY": "Install"}

        def entered(x):
            op = x.get("op")
            w = (side.get(op) if x.get("pair_side") else None) or (
                name(op) if op not in (None, UNKNOWN_OP) else "(" + OPEN_ACTIVITY + ")")
            w += ACTIVITY_NOTES.get(x.get("basis"), "") if op not in (None, UNKNOWN_OP) else ""          
            pre = (f"{category_display_name(x['category_id'])} "
                   if x.get("category_id") and x.get("category_id") != line.get("category_id") else "")
            return f"{pre}{float(x.get('qty')):,.2f} {x.get('unit') or ''} {w}"
        return ("carrier lines as entered: " + ", ".join(entered(x) for x in line["entered_lines"])
                + "; units differ; work not compared")
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations"):
        known = _activity_bases(line)                                  
        listed = ", ".join(f"{name(o.get('operation'))}{ACTIVITY_NOTES.get(known.get(o.get('operation')), '')} {float(o.get('quantity')):,.2f} "
                           f"{o.get('unit') or ''}" for o in line["approved_operations"])
        stated = all(known.get(o.get("operation")) == "STATED" for o in line["approved_operations"]) and not any(
            x.get("corrected") for x in line.get("entered_lines") or ())
        return f"{'carrier lists' if stated else 'listed:'} {listed}; work not compared"
    return None


def _same_quantity(a, b):
    ""

    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def _equal_work(line):
    ""
    gone = (line.get("field_work") or {}).get("removal") if (line.get("field_work") or {}).get("conclusion") == "BOTH_COMPARED" else None
    return _same_quantity(line.get("required_quantity"), line.get("approved_quantity")) and (
        not gone or _same_quantity(line.get("required_quantity"), gone.get("quantity")))


def _quantity_only(line):
    ""

    return line["state"] in S2_AGREED_STATES and not _agreed(line) and not line.get("removal_qualified")


def _not_determined(line):
    ""


    st = line["state"]
    if line.get("hold_reasons") or line.get("category_id") == "UNMAPPED":
        return True
    if st in ("UNMAPPED_REVIEW", "PIPE_JACK_SIZE_REVIEW") or st.endswith("_NOT_COMPARED"):
        return True
    return st in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_SPLIT") and line.get("operation_match") not in (True, False)


def _s2_agreement(lines, building=None):
    ""

    agreed = [{"category_id": l["category_id"],
               "label": (l.get("label") if l.get("size_verification") == "USER_VERIFIED" else None),
               "building": building, "equal": _equal_work(l)}
              for l in lines if _agreed(l)]
    qonly = [{"category_id": l["category_id"], "building": building,
              "equal": _same_quantity(l.get("required_quantity"), l.get("approved_quantity"))}
             for l in lines if _quantity_only(l)]
    conly = [{"category_id": l["category_id"], "building": building, **({"other_covering": True} if l.get("other_covering") else {})}
             for l in lines if l["state"] == "ACKNOWLEDGED_ONLY" and l.get("category_id") != "UNMAPPED" and not l.get("related_to")]
    return agreed, qonly, conly


def _s5_build_gap(lines, inputs, own=None):
    ""



    gap = []
    for l in lines:
        if l["state"] not in S5_STATES and l["state"] in S2_STATES:
            continue
        row = {"category_id": l["category_id"], "state": l["state"],
               
               "citation": (None if l["state"] == "PIPE_JACK_CARRIER_SURPLUS"
                            or (l["state"] == "RAIN_CAP_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "CHIMNEY_TOP_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "MODBIT_EXTRA_BASE_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "MODBIT_FIELD_REPAIR_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "WALL_ASSEMBLY_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "LOW_SLOPE_COMPONENT_NOT_COMPARED" and l.get("required_quantity") is None)
                            or l["state"] == "CARRIER_EXCLUDED_UNREQUIRED"      
                            else l.get("row_citation") or (
                                _citation_for(inputs, l["category_id"]) if own is None else own_citation(own, l["category_id"]))),
               "required_quantity": l.get("required_quantity"),
               "required_unit": l.get("required_unit"),
               "label": l.get("label")}
        if l.get("removal_only"):                           
            row["removal_only"] = True
        if l.get("absence_not_concluded"):                  
            row["absence_not_concluded"] = True
        if l["state"] == "QUANTITY_DIFFERENCE":
            row.update(required=l["required_quantity"], approved=l["approved_quantity"],
                       required_scope_difference=l["required_scope_difference"],
                       tolerance_basis=l["tolerance_basis"])
            if l.get("operation_match") is False:
                row["operation_context"] = {
                    "required_operation": l.get("required_operation"),
                    "carrier_operation": l.get("carrier_operation"),
                    "operation_delta": list(l.get("operation_delta") or []),
                }
        if l["state"] == "OPERATION_DIFFERENCE":
            row.update(required=l.get("required_quantity"), approved=l.get("approved_quantity"),
                       required_operation=l.get("required_operation"),
                       carrier_operation=l.get("carrier_operation"),
                       operation_delta=list(l.get("operation_delta") or []))
        if l["state"] == "OPERATION_SPLIT":
            row.update(required=l.get("required_quantity"),
                       required_operation=l.get("required_operation"),
                       approved_operations=[dict(o) for o in (l.get("approved_operations") or [])])
            if isinstance(l.get("required_operation_comparison"), dict):   
                row["required_operation_comparison"] = dict(l["required_operation_comparison"])
            if l.get("operation_inferred"):
                row["operation_inferred"] = True
                row["entered_sides"] = [dict(x) for x in l.get("entered_sides") or ()]
        if l["state"] == "MATCHED":
            row.update(required=l.get("required_quantity"), approved=l.get("approved_quantity"))
            row["equal_quantity"] = _equal_work(l)                       
        if l["state"] in ("MISSING_FROM_CARRIER_EXCLUDED", "CARRIER_EXCLUDED_UNREQUIRED"):
            row.update(exclusion_reason=l.get("exclusion_reason"),            
                       exclusion_source_text=l.get("exclusion_source_text"),
                       exclusions=[dict(x) for x in (l.get("exclusions") or ())])   
        if l.get("carrier_exclusions"):                                    
            row["carrier_exclusions"] = [dict(x) for x in l["carrier_exclusions"]]
        if l.get("category_exclusions"):                                   
            row.update(category_exclusions=[dict(x) for x in l["category_exclusions"]],
                       category_exclusion_first=bool(l.get("category_exclusion_first")),
                       category_exclusion_rows=l.get("category_exclusion_rows"))
        if l.get("entered_lines"):                                         
            row["entered_lines"] = [dict(x) for x in l["entered_lines"]]
        if _activity_bases(l):                                             
            row["activity_basis"] = _activity_bases(l)
        if l.get("activity_totals"):                                       
            row["activity_totals"] = dict(l["activity_totals"])
        if isinstance(l.get("explicit_basis"), dict):                      
            row["explicit_basis"] = dict(l["explicit_basis"])
        if l["state"] == "UNMAPPED_REVIEW":
            row.update(carrier_quantity=l.get("approved_quantity"),
                       carrier_unit=l.get("approved_unit"), note=l.get("note"))
            if l.get("approved_operations"):                               
                row["approved_operations"] = [dict(o) for o in l["approved_operations"]]
            if l.get("carrier_cap_rows"):                 
                row["carrier_cap_rows"] = [dict(r) for r in l["carrier_cap_rows"]]
        if l.get("hold_reasons"):                          
            row.update(hold_reasons=list(l["hold_reasons"]), hold_lines=[dict(x) for x in (l.get("hold_lines") or ())])
        if l.get("reuse_review"):                          
            row["reuse_review"] = [dict(x) for x in l["reuse_review"]]
        if l.get("field_work"):                            
            _fw = l["field_work"]
            row["field_work"] = dict(_fw, **{k: [{a: b for a, b in x.items() if a not in ("source_ids", "ref")} for x in _fw.get(k) or ()]
                                             for k in ("lines", "other_covering")})
        _unc = _work_not_compared(l)                       
        if _unc:
            from category_display_names import category_display_name
            row["label"] = f"{l.get('label') or category_display_name(l['category_id'])} ({_unc})"
            row["work_compared"] = False
            if l["state"] == "UNMAPPED_REVIEW":
                row["carrier_quantity"] = None             
            if l["state"] == "OPERATION_SPLIT" and (row.get("field_work") or {}).get("conclusion") not in (
                    "ACTIVITY_OPEN", "REMOVAL_OPEN", "WORK_LISTED", "REMOVAL_ALONE"):              
                
                
                
                row["required"] = None
                row["required_operation"] = None
        if l["state"] in ("PIPE_JACK_SIZE_REVIEW", "PIPE_JACK_SIZE_DIFFERENCE",
                          "PIPE_JACK_CARRIER_SURPLUS"):                      
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
        if l["state"] == "RAIN_CAP_NOT_COMPARED":            
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("rain_cap"), dict):
                row["rain_cap"] = dict(l["rain_cap"])
        if l["state"] == "CHIMNEY_TOP_NOT_COMPARED":         
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("chimney_top"), dict):
                row["chimney_top"] = dict(l["chimney_top"])
        if l["state"] == "MODBIT_EXTRA_BASE_NOT_COMPARED":   
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("extra_base"), dict):
                row["extra_base"] = dict(l["extra_base"])
        if l["state"] == "MODBIT_FIELD_REPAIR_NOT_COMPARED":   
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("field_repair"), dict):
                row["field_repair"] = dict(l["field_repair"])
        if l["state"] == "WALL_ASSEMBLY_NOT_COMPARED":   
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("wall_assembly"), dict):
                row["wall_assembly"] = dict(l["wall_assembly"])
        if l["state"] == "LOW_SLOPE_COMPONENT_NOT_COMPARED":   
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("low_slope"), dict):
                row["low_slope"] = dict(l["low_slope"])
        
        
        elif isinstance(l.get("low_slope"), dict):
            row["low_slope"] = dict(l["low_slope"])
        if isinstance(l.get("pipe_jack_size"), dict):   
            row["pipe_jack_size"] = dict(l["pipe_jack_size"])
            row["size_verification"] = l.get("size_verification")
        if l.get("carrier_pair_note"):
            row["carrier_pair_note"] = l.get("carrier_pair_note")
        if l.get("two_facet_unresolved"):           
            row["two_facet_unresolved"] = dict(l["two_facet_unresolved"])
        if l.get("mixed_scope"):                    
            row["mixed_scope"] = dict(l["mixed_scope"])
        gap.append(row)
    _req_order = {ln.get("category_id"): i
                  for i, ln in enumerate((inputs.get("M2") or {}).get("required_lines") or [])}
    _END = len(_req_order) + 1
    def _s5_rank(cat):
        if cat in _req_order:
            return _req_order[cat]
        if cat == "RIDGE_HIP_CAP":                       
            return min(_req_order.get("RIDGE_CAPS", _END), _req_order.get("HIP_CAPS", _END))
        return _END
    return sorted(gap, key=lambda r: (_s5_rank(r["category_id"]), str(r["category_id"])))


def render(inputs, sc):
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    gate_reason = None
    if inputs.get("CSS") and inputs["CSS"].get("parser_status") == "NEEDS_CONFIRMATION":
        gate_reason = ("This estimate document contains more than one named estimate, so the "
                       "carrier comparison is withheld until one is selected. The required scope, "
                       "material list, scope analysis and diagram below are computed from the roof "
                       "measurements and are unaffected.")
        sc = dict(sc or {})
        sc["mode"] = "REQUIRED_SCOPE_ONLY"
        sc["comparison_precondition"] = "CARRIER_NEEDS_ESTIMATE_SELECTION"
        sc["lines"] = []
    elif (sc or {}).get("comparison_precondition") == "CARRIER_NEEDS_STRUCTURE_MAPPING":   
        gate_reason = WITHHELD_REASONS["CARRIER_NEEDS_STRUCTURE_MAPPING"][0]
    R = Reader(inputs)
    sec = {}

    
    sec[0] = {"argument": R(0, "P3.argument_prose")}
    
    
    
    _ack_held = (sc or {}).get("mode") == "COMPARISON" and (sc or {}).get("acknowledgment_in_scope") is False
    
    _scope_state = (sc or {}).get("repair_scope_state") if (sc or {}).get("mode") == "COMPARISON" else None
    if _ack_held or _scope_state in ("EMPTY", "NOT_ESTABLISHED"):
        sec[0]["argument"] = None
    
    v = R(1, "VCI") or {}
    sec[1] = {"insured": v.get("insured"), "loss_address": v.get("loss_address"),
              "claim_number": v.get("claim_number"), "policy_number": v.get("policy_number"),
              "type_of_loss": v.get("type_of_loss"), "date_of_loss": v.get("date_of_loss"),
              "deductible": v.get("deductible"), "carrier": v.get("carrier"),
              "jurisdiction_code": v.get("jurisdiction_code")}

    
    if inputs.get("CSS"):
        ack = R(2, "CSS.acknowledged") or {}
        lines = R(2, "SC.lines") or []
        rt = R(2, "CSS.reference_totals") or {}
        sec[2] = {"acknowledged": ack, "estimate_name": R(2, "SC.estimate_name"),
                  "agreed_lines": [l["category_id"] for l in lines if _agreed(l)],   
                  
                  
                  "agreed_labels": [(l.get("label") if l.get("size_verification") == "USER_VERIFIED" else None)
                                    for l in lines if _agreed(l)],
                  
                  
                  "carrier_only_lines": [l["category_id"] for l in lines
                                         if l["state"] == "ACKNOWLEDGED_ONLY" and l.get("category_id") != "UNMAPPED"
                                         and not l.get("related_to")],      
                  "reference_totals": rt, "platform": R(2, "CSS.platform_identity.platform")}
        if any(l.get("other_covering") for l in lines):    
            sec[2]["other_covering_tearoff"] = True
        
        _own = [(None, lines)]
        if len(R(2, "SC.structure_comparisons") or []) >= 2:
            _heads = {b.get("structure_id"): b.get("heading") for b in ((inputs.get("M2") or {}).get("structure_blocks") or [])}
            _own = [(_heading_of(_heads, b.get("structure_id"), n), b.get("lines") or []) for n, b in enumerate(R(2, "SC.structure_comparisons"), start=1)]
        _alone = [{"category_id": l["category_id"], "building": h} for h, ls in _own for l in ls if l.get("removal_only") and l.get("required_quantity") is not None]
        if _alone:
            sec[2]["removal_only"] = _alone
        if ack.get("estimate_read_limit"):                 
            sec[2]["acknowledged"] = {k: v for k, v in ack.items() if v and k != "estimate_read_limit"}
            if not sec[2]["acknowledged"]:
                sec[2]["acknowledgment_held"] = True
        
        
        _views = [b.get("lines") or [] for b in (R(2, "SC.structure_comparisons") or [])]
        if ack.get("estimate_read_limit") or any(_not_determined(l) for v in (_views if len(_views) >= 2 else [lines]) for l in v) \
                or (sc or {}).get("comparison_basis") == "PARTIAL":       
            sec[2]["agreement_limited"] = True
        if _ack_held:                                      
            sec[2]["acknowledged"], sec[2]["acknowledgment_held"] = {}, True
        _qo = [l["category_id"] for l in lines if _quantity_only(l)]
        if _qo:                                            
            sec[2]["quantity_only_lines"] = _qo
        
        
        
        _sc2 = R(2, "SC.structure_comparisons") or []
        if len(_sc2) >= 2:
            _hb = {b.get("structure_id"): b.get("heading") for b in ((inputs.get("M2") or {}).get("structure_blocks") or [])}
            _ag, _qq, _cc = [], [], []
            for _n, b in enumerate(_sc2, start=1):
                a_, q_, c_ = _s2_agreement(b.get("lines") or [], _heading_of(_hb, b.get("structure_id"), _n))
                _ag += a_; _qq += q_; _cc += c_
            sec[2]["by_building"] = {"agreed": _ag, "quantity_only": _qq, "carrier_only": _cc}
        else:
            _ag, _qq = _s2_agreement(lines)[:2]
            if any(not a["equal"] for a in _ag):
                sec[2]["agreed_within_tolerance"] = [not a["equal"] for a in _ag]
            if any(not q["equal"] for q in _qq):
                sec[2]["quantity_only_within_tolerance"] = [not q["equal"] for q in _qq]

    
    
    from scope_argument_builder import no_work_selected, required_work
    _work = R(3, "M2.work") or required_work(R(3, "M2.required_lines") or [], [
        (g.get("structure_id"), (R(3, "M2.building_labels") or {}).get(str(g.get("structure_id") or ""), ""), g.get("lines") or ())
        for g in (R(3, "M2.required_lines_by_structure") or [])])
    if _scope_state == "EMPTY":
        _work = no_work_selected(_work)
    if sec.get(2):                                           
        from package_content import acknowledgment_words
        _systems = {x["system"] for x in _work["work"]}
        _apart = [k for k, (_sid, _words) in acknowledgment_words().items() if _sid not in _systems]
        if _apart:
            sec[2]["acknowledgments_not_in_scope"] = _apart
    dual = R(3, "SC.shake_dual")
    _eaves = R(3, "M2.eave_iws") or {}
    sec[3] = {"required_lines": [{"item": x["item"], "qty": x["qty"], "unit": x["unit"],
                                  "category_id": x.get("category_id"),
                                  
                                  
                                  "xact_code": x.get("xact_code")}
                                 for x in (R(3, "M2.required_lines") or [])],
              "reasoning": R(3, "M2.per_shake_reasoning"), "citations": R(3, "M2.citations"),
              "shake_comparison_SQ": (dual or {}).get("comparison_quantity"),
              "shake_supporting_EA": (dual or {}).get("supporting_quantity"),
              
              
              "replacement_facets": R(3, "M2.replacement_facets") or [],
              "repair_facets": R(3, "M2.repair_facets") or [],
              
              
              "required_lines_by_structure": [
                  {"structure_id": g.get("structure_id"), "facet_count": g.get("facet_count"),
                   "heading": g.get("heading"),
                   "lines": [{"item": x["item"], "qty": x["qty"], "unit": x["unit"],
                              "category_id": x.get("category_id"), "xact_code": x.get("xact_code")}
                             for x in (g.get("lines") or [])]}
                  for g in (R(3, "M2.required_lines_by_structure") or [])],
              
              "structure_blocks": [dict(b, work=next((x for x in _work["buildings"] if x["structure_id"] == b.get("structure_id")), None))
                                   for b in (R(3, "M2.structure_blocks") or [])],
              "work": _work,
              
              
              "eave_iws": [dict({k: v for k, v in x.items() if k != "structure_id"}, building=(R(3, "M2.building_labels") or {}).get(
                  str(x.get("structure_id") or ""), "")) for x in (_eaves.get("entries") or ([_eaves] if _eaves else []))],
              
              
              "system_boundary_disclosures": [dict(d) for d in (R(3, "M2.system_boundary_disclosures") or [])]}
    if _work["state"] == "NO_WORK_SELECTED":
        sec[3]["no_selected_work"] = True                    
    
    
    
    
    
    _layer_line = lambda x, of: {"item": x["item"], "qty": x["qty"], "unit": x["unit"], "category_id": x.get("category_id"), **of}
    _several = any((R(3, "M2.building_labels") or {}).values())
    _own = ([(g.get("structure_id"), g.get("lines") or []) for g in (R(3, "M2.required_lines_by_structure") or [])] if _several else []) \
        or [(_work["buildings"][0]["structure_id"] if _several and len(_work["buildings"]) == 1 else None,
             (inputs.get("M2") or {}).get("required_lines") or [])]
    _frl = [_layer_line(x, {} if sid is None else {"structure_id": sid})
            for sid, ls in _own for x in ls if x.get("category_id") in FIELD_REPAIR_CATEGORIES]
    if _frl:
        sec[3]["field_repairs"] = _frl
    
    
    _wr = R(3, "M2.wall_runs")
    if _wr:
        sec[3]["wall_runs"] = [dict(w) for w in _wr]
    
    
    _ls = R(3, "M2.layer_stacks")
    if _ls:
        sec[3]["layer_stacks"] = [dict(x) for x in _ls]
    
    _lsc = R(3, "M2.low_slope_components")
    if _lsc:
        sec[3]["low_slope_components"] = [dict(x) for x in _lsc]

    _bl = R(3, "M2.building_labels")
    if _bl:
        sec[3]["building_labels"] = dict(_bl)                

    
    sec[4] = {"polygons": R(4, "M1.affected_polygons"), "affected_SF": R(4, "M1.affected_SF"),
              "valley_assignments": R(4, "M1.facet_valley_assignments"),
              "authoritative_pct": R(4, "M1.authoritative_pct"),
              
              
              "diagram_svg": (inputs.get("P3") or {}).get("diagram_svg"),
              "has_replacement": bool(R(4, "M1.replacement_facets"))}   
    if _several:
        sec[4]["whole_claim_geometry"] = True               
    if _frl:
        sec[4]["field_repairs_excluded_from_area"] = True   

    
    review_queue = []
    if sc["mode"] == "COMPARISON":
        lines = R(5, "SC.lines") or []
        
        
        gap = _s5_build_gap(lines, inputs)
        sec[5] = {"mode": "COMPARISON", "precondition": R(5, "SC.comparison_precondition"),
                  "structure_alignments": R(5, "SC.structure_alignments"), "gap": gap,
                  
                  
                  
                  "scope_line_count": len((inputs.get("M2") or {}).get("required_lines") or []),
                  "shake_dual": R(5, "SC.shake_dual"),
                  
                  
                  "platform": R(5, "CSS.platform_identity.platform"),
                  "stated_gaps": R(5, "SC.stated_gaps") or []}
        
        
        
        
        struct_cmps = R(5, "SC.structure_comparisons") or []
        if len(struct_cmps) >= 2:
            heading_by_sid = {b.get("structure_id"): b.get("heading")
                              for b in ((inputs.get("M2") or {}).get("structure_blocks") or [])}
            structure_gaps = []
            _only = {x.get("structure_id"): {k: x[k] for k in ("required_view", "held_lines", "unassigned_held_lines") if x.get(k)}
                     for x in (R(5, "SC.buildings_required_only") or [])}                                                 
            _own = {str(x.get("structure_id")): x.get("lines") or []
                    for x in ((inputs.get("M2") or {}).get("required_lines_by_structure") or [])}                             
            for _n, b in enumerate(struct_cmps, start=1):
                sid = b.get("structure_id")
                g = _s5_build_gap(b.get("lines") or [], inputs, own=_own.get(str(sid)))
                structure_gaps.append({"structure_id": sid,
                                       "heading": _heading_of(heading_by_sid, sid, _n),
                                       "gap": g, "scope_line_count": len(g),
                                       **(_only.get(sid) or {})})
            sec[5]["structure_gaps"] = structure_gaps
        review_queue = [u["description"] for u in sc.get("unresolved", [])]   
        
        
        
        
        
        _ulines = ([l for b in struct_cmps for l in (b.get("lines") or [])] if len(struct_cmps) >= 2 else lines)
        _unm = len(review_queue) + sum(1 for l in _ulines if l.get("category_id") == "UNMAPPED"
                                       and l.get("state") == "ACKNOWLEDGED_ONLY")
        if _unm:
            sec[5]["unmapped_count"] = _unm
        
        
        _unselected, _excluded = R(5, "SC.buildings_not_selected"), R(5, "SC.excluded_structures")
        _older = None if (_unselected or _excluded) else R(5, "SC.outside_this_analysis")
        _out = _unselected or _excluded or _older
        if _out:
            
            _ids = {str(i).casefold() for i in (_bl or {}) if i}
            _not_id = lambda names: _reportable_names([n for n in names if " ".join(str(n).split()).casefold() not in _ids])
            if _unselected:                                  
                _words = {str(w) for w in (_bl or {}).values() if w}
                sec[5]["buildings_not_selected"] = _reportable_names([n for n in _unselected if n in _words]
                                                                     + _not_id([n for n in _unselected if n not in _words]))
            if _excluded:
                sec[5]["excluded_structures"] = _not_id(_excluded)
            if _older:
                sec[5]["outside_this_analysis"] = _not_id(_older)
            _cov = R(5, "SC.covered_buildings")
            if _cov:
                sec[5]["covered_buildings"] = list(_cov)
        
        
        
        _ack = R(5, "CSS.acknowledged") or {}
        if _ack.get("estimate_read_limit"):
            sec[5]["read_limit"] = _ack["estimate_read_limit"]          
        _state = R(5, "SC.repair_scope_state")               
        if _state:
            sec[5]["repair_scope_state"] = _state
            if R(5, "SC.carrier_lines_held"):
                sec[5]["carrier_lines_held"] = True
        _basis, _he = R(5, "SC.comparison_basis"), R(5, "SC.held_evidence")   
        if _basis:
            sec[5]["comparison_basis"] = _basis
        if _he:                                              
            sec[5]["held_evidence"] = [{k: v for k, v in x.items() if k not in ("source_ids", "ref", "structure_id")} for x in _he]
        for _k in ("all_lines_held", "selected_lines_held"):                 
            if R(5, "SC." + _k) is True:
                sec[5][_k] = True
        if _out or _state or _basis == "NONE" or _ack.get("reviewed_outside_scope") is True or _ack.get("estimate_not_compared"):
            _view = {"mode": "REQUIRED_SCOPE_ONLY", "required_scope": R(5, "SC.required_scope") or [], "shake_dual": R(5, "SC.shake_dual")}
            for _k in ("mixed_rounding", "edge_rounding", "valley_rounding", "board_rounding"):
                _rc = R(5, "SC." + _k)
                if _rc:
                    _view[_k] = _rc
            if R(5, "SC.required_by_building"):              
                _view["required_by_building"] = R(5, "SC.required_by_building")
            sec[5]["required_view"] = _view
    else:   
        sec[5] = {"mode": "REQUIRED_SCOPE_ONLY",
                  "required_scope": R(5, "SC.required_scope") or [],
                  "shake_dual": R(5, "SC.shake_dual")}
        if R(5, "SC.required_by_building"):                  
            sec[5]["required_by_building"] = R(5, "SC.required_by_building")
        
        _held = WITHHELD_REASONS.get(sc.get("comparison_precondition"))
        if _held:
            sec[5]["comparison_withheld"] = {"code": sc["comparison_precondition"], "reason": _held[0], "action": _held[1]}
        
        
        
        _mr = R(5, "SC.mixed_rounding")
        if _mr:
            sec[5]["mixed_rounding"] = _mr
        
        
        _er = R(5, "SC.edge_rounding")
        if _er:
            sec[5]["edge_rounding"] = _er
        
        
        _vr = R(5, "SC.valley_rounding")
        if _vr:
            sec[5]["valley_rounding"] = _vr
        
        
        _br = R(5, "SC.board_rounding")
        if _br:
            sec[5]["board_rounding"] = _br
        
        
        _lsi = R(5, "SC.low_slope_items")
        if _lsi:
            sec[5]["low_slope_items"] = [dict(x) for x in _lsi]

    
    lines = R(6, "SC.lines") or []
    sec[6] = {"photos": R(6, "P3.photos"), "captions": R(6, "P3.captions"),
              "carrier_source_lines": [l.get("carrier_source_lines") for l in lines],
              "citations": R(6, "M2.citations")}
    
    if isinstance((inputs.get("M2") or {}).get("required_lines"), (list, tuple)) and not sec[3]["required_lines"] \
            and not any(g.get("lines") for g in (sec[3].get("required_lines_by_structure") or ())):
        sec[6]["no_required_items"] = True

    
    atts = R(7, "P3.attachments") or []
    sec[7] = {"included": [a["label"] for a in atts if a.get("included")],
              "non_roof_ack": R(7, "P3.non_roof_ack")}

    return {"gated": gate_reason is not None, "gate_reason": gate_reason,
            "sections": sec, "reads": R.log, "review_queue": review_queue}


DOLLAR_KEYS = {"reference_totals", "roof_section_total_RCV", "estimate_total", "rcv", "acv",
               "price", "total", "deductible", "$"}

def section_violations(reads, section):
    return [p for (s, p) in reads if s == section and not _allowed(p, ALLOW[section])]

