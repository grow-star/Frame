#!/usr/bin/env python3
"""Production Module 3 render engine.

Relocated read-map renderer contract machinery from the contract regression.
This module renders/projections only; it performs no scope math, comparison math,
or prose authoring.
"""

# §3.1 per-section read allow-list (path prefixes)
ALLOW = {
 0: {"P3.argument_prose"},                                # lead repair-logic narrative (editable, guarded)
 1: {"VCI"},                                              # §1 reads verified_claim_info ONLY (Change 1)
 2: {"CSS.acknowledged", "SC.estimate_id", "SC.estimate_name", "SC.lines",
     "CSS.reference_totals", "CSS.platform_identity.platform"},
 3: {"M2.work",                                              # FRAME IMPFIX26: the required work, derived once upstream
     "M2.required_lines", "M2.required_lines_by_structure", "M2.structure_blocks", "M2.per_shake_reasoning", "M2.citations", "SC.shake_dual",
     "M2.replacement_facets", "M2.repair_facets", "M2.eave_iws",
     "M2.building_labels",                                   # FRAME IMPFIX6: each building's words, so no id is printed
     "M2.system_boundary_disclosures",                       # v106.1: facets this claim did not scope
     "M2.wall_runs",                                         # FRAME MB-01b R5a r1: the engine's per-run wall facts
     "M2.layer_stacks",                                      # FRAME MB-01b Q5-LAYERS r1: the engine's confirmed layer facts
     "M2.low_slope_components"},                             # FRAME MB-01c / Q8-A r1: the engine's shared low-slope objects
 4: {"M1.affected_polygons", "M1.affected_SF", "M1.facet_valley_assignments", "M1.authoritative_pct", "M1.replacement_facets"},
 5: {"SC.lines", "SC.structure_alignments", "SC.structure_comparisons", "SC.comparison_precondition", "SC.shake_dual",
     "CSS.acknowledged",   # FRAME IMPFIX6 / IMPFIX7: only whether the estimate was reviewed, not compared, or not fully read or listed
     "SC.required_by_building",   # FRAME IMPFIX29: each selected building's own required scope (required scope only)
     "SC.required_scope", "M2.citations", "CSS.platform_identity.platform", "SC.stated_gaps",  # v72: platform + no-haul-off gaps; v84: per-structure §5
     "SC.mixed_rounding",    # FRAME MB-01b R3c r1b: the canonical mixed-transition reconciliation (required scope only)
     "SC.edge_rounding",     # FRAME MB-01b Q4-EDGE r1: the canonical edge-assembly reconciliation (required scope only)
     "SC.valley_rounding",   # FRAME MB-01b Q2-VALLEY r1: the canonical valley reconciliation (required scope only)
     "SC.board_rounding",    # FRAME MB-01b Q5-LAYERS r1: the canonical installed-board reconciliation (required scope only)
     "SC.low_slope_items",   # FRAME MB-01c / Q8-A r1: the shared low-slope receipts (required scope only)
     "SC.covered_buildings",       # FRAME IMPFIX6: and the words for the measured buildings it does cover
     "SC.buildings_not_selected",  # FRAME IMPFIX11: measured buildings with carrier lines that are not in the selected repair scope
     "SC.excluded_structures",     # FRAME IMPFIX11: unmeasured structures the user put outside this analysis
     "SC.repair_scope_state", "SC.carrier_lines_held",   # FRAME IMPFIX11: this scope gives nothing to compare with, and why
     "SC.comparison_basis", "SC.held_evidence", "SC.buildings_required_only",   # FRAME IMPFIX12: decided in comparison_caller
     "SC.all_lines_held", "SC.selected_lines_held",                             # FRAME IMPFIX13: the comparison is on hold
     "SC.outside_this_analysis"},  # FRAME IMPFIX2: the older single list (type of each name not recorded); read, no longer written
 6: {"P3.photos", "P3.captions", "SC.lines", "M2.citations"},
 7: {"P3.attachments", "P3.non_roof_ack"},
}
FORBIDDEN_EVERYWHERE = "CSS.platform_identity.inferred_platform"   # never authoritative

# =============================================================================
# Instrumented reader + reference renderer (data projection only)
# =============================================================================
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

# states partitioned across sections (the contract's implied routing — encoded here)
S2_STATES = {"MATCHED", "ACKNOWLEDGED_ONLY"}
# FRAME WS03j (Director v2.425 B6): section 2 lists AGREEMENT only where the comparison found it — a MATCHED row (whose
# operation the overlay found compatible). An ACKNOWLEDGED_ONLY line is a carrier item with no corresponding requirement in this
# scope: it is listed separately and neutrally, never as agreement, a quantity match, an absence or an acceptance.
S2_AGREED_STATES = {"MATCHED"}
# OPERATION_DIFFERENCE (Operation Dimension §3.3/§5) is a divergence -> rendered in §5.
# v76 DEFECT 4: every REQUIRED item in §3 must also appear in §5, even when it is in agreement.
# MATCHED required items previously reached §2 only, so a required item the carrier funded correctly
# (e.g. chimney flashing) was absent from the comparison table — invisible where the reader looks for
# the required-vs-approved picture. MATCHED now renders in §5 as an explicit "in agreement" row.
# AUDIT: MATCHED was the only required-item state routed away from §5; every required category is built
# into SC.lines, so nothing is dropped from the comparison. ACKNOWLEDGED_ONLY is a CARRIER-only line
# (no required side) and correctly stays out of the required-item table.
S5_STATES = {"QUANTITY_DIFFERENCE", "MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED",
             "OPERATION_DIFFERENCE", "UNMAPPED_REVIEW", "OPERATION_SPLIT", "MATCHED",
             # FRAME AP-04b r1b (C1): a required 6 in / 8 in jack whose carrier size is not user-verified, and one the
             # carrier paid at a user-verified DIFFERENT size (pipe_jack_size_verification). Both are required-item
             # rows, so both belong in the comparison table.
             "PIPE_JACK_SIZE_REVIEW", "PIPE_JACK_SIZE_DIFFERENCE",
             # FRAME AP-04b r1c (C2): carrier pipe-jack units beyond every required jack, shown once in the table.
             "PIPE_JACK_CARRIER_SURPLUS",
             # FRAME AP-04b r2: a vent-pipe rain cap / cap + collar row (comparison_caller._surface_rain_caps) — never an agreement (§2),
             # never an omission; stated in the table with its own facts.
             "RAIN_CAP_NOT_COMPARED",
             # FRAME AP-04c r1: a flue cap / chimney chase cover / chimney shroud row (comparison_caller._surface_chimney_tops)
             # — never an agreement (§2), never an omission; stated in the table with its own facts.
             "CHIMNEY_TOP_NOT_COMPARED",
             # FRAME MB-01b S1: an additional modified-bitumen base-sheet row (comparison_caller._surface_extra_base) —
             # never an agreement (§2), never an omission; stated in the table with its own facts.
             "MODBIT_EXTRA_BASE_NOT_COMPARED",
             # FRAME MB-01b R4b r1: a field-repair layer row (comparison_caller._surface_field_repair) — never an agreement
             # (§2), never an omission; stated in the table with its own physical facts.
             "MODBIT_FIELD_REPAIR_NOT_COMPARED",
             # FRAME MB-01b R5a r1: a wall-assembly row (comparison_caller._surface_wall_assembly) — termination bar, cant
             # strip, or counterflashing where a wall item is in the view: never an agreement (§2), never an omission.
             "WALL_ASSEMBLY_NOT_COMPARED",
             # FRAME MB-01c / Q8-A r1: a shared low-slope component row (comparison_caller._surface_low_slope) — never an
             # agreement (§2), never an omission, never priced; stated in the table with its own receipts.
             "LOW_SLOPE_COMPONENT_NOT_COMPARED"}
# FRAME MB-01b R4b r1: the two field-repair layer ids (comparison_caller.FIELD_REPAIR_CATEGORIES), named once here so §3 can
# show the physical field repairs in a section of their own — their layers are not part of the inherited affected area.
FIELD_REPAIR_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET")
# FRAME AP-04b r1b: a state in NEITHER set used to be dropped from §5 without a trace. No producer emits one today;
# if one ever appears it is routed to §5 as-is, where the renderer refuses to write it (r1c, E-04: no report is
# produced — never the generic "not present" wording, never silence, never a placeholder in a carrier document).

def _citation_for(inputs, category_id):
    """The standard Module 2 bound to this category. None when it has none — never invented.
    v73 DEFECT 4: the synthesised RIDGE_HIP_CAP key has no Module-2 line of its own — the fold drops
    the citations the engine DID produce for RIDGE_CAPS and HIP_CAPS. Recombine those (never invent
    one), so the ridge/hip row is no longer the only blank 'why' cell in the table."""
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
    """FRAME IMPFIX29: every distinct authority of ONE building's own lines of a category, in their order. A building's row never cites the standard of
    another building's line, and one that holds two kinds of work of a category cites both."""
    cats = ("RIDGE_CAPS", "HIP_CAPS") if category_id == "RIDGE_HIP_CAP" else (category_id,)
    return "; ".join(dict.fromkeys(p for c in cats for l in lines if l.get("category_id") == c
                                   for p in str(l.get("citation") or "").split("; ") if p)) or None


# FRAME IMPFIX1: why a comparison was WITHHELD (an estimate exists, but it could not be compared). Plain words, no totals and no
# text from the estimate. Never used for a report that had no estimate or that the user asked to be required scope only.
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
    """FRAME IMPFIX6: a building's heading, never its id. Every block has one (module3_caller); this is the bounded fallback."""
    return headings.get(sid) or f"Building without a reference ({n})"


def _reportable_names(names):
    """FRAME IMPFIX2: structure names are user-worded, and the export gate's surface list is fixed upstream. A name THE language
    guard would refuse is therefore not printed; the statement stays, without it. Each name once, in the order given."""
    from module3_language_guard import scan_text
    out = []
    for n in names:
        n = " ".join(str(n).split())[:80]
        if n and n not in out and not scan_text(n)["hard"]:
            out.append(n)
    return out


def _agreed(line):
    """FRAME RB2: agreement needs BOTH the quantity (MATCHED) and the work (operation_match True)."""
    return line["state"] in S2_AGREED_STATES and line.get("operation_match") is True


# FRAME IMPFIX22 - WHOSE ACTIVITY AN ORDINARY ROW NAMES. The operation fields say what was compared. The words also say how that activity is
# known (manual_carrier_entry._entry_record): only STATED is the estimate's own statement.
ACTIVITY_NOTES = {"CHOSEN": " (chosen on review)", "ENTERED": " (entered during review)", "OPEN": " (not confirmed)"}
OPEN_ACTIVITY = "activity not confirmed"          # FRAME IMPFIX23: what is said in place of an operation nobody stated, chose or entered
_OPEN_BASES = frozenset({"READ", "OPEN"})


def _activity_basis(line, op):
    """How `op` is known on this row, from its lines as entered. Unlike records of one activity give LISTED, or OPEN when one of them is open. An
    activity the grouping made of several lines is never STATED. A row without the record says LISTED: no source is claimed."""
    lines = [x for x in line.get("entered_lines") or () if isinstance(x, dict) and x.get("basis")]
    own = {x["basis"] for x in lines if x.get("op") == op}
    found = own or {x["basis"] for x in lines}
    if found & _OPEN_BASES:
        return "OPEN"
    return next(iter(own)) if len(own) == 1 else "LISTED"


def _activity_bases(line):
    """{operation: basis} for every operation the row names; {} when its lines carry no record."""
    from operation_dimension import UNKNOWN_OP
    if not any(isinstance(x, dict) and x.get("basis") for x in line.get("entered_lines") or ()):
        return {}
    ops = {x.get("op") for x in line["entered_lines"]} | {o.get("operation") for o in line.get("approved_operations") or ()} | {line.get("carrier_operation")}
    return {op: _activity_basis(line, op) for op in sorted(ops - {None, UNKNOWN_OP})}


def _work_not_compared(line):
    """FRAME RB2: the words an item cell adds when the comparison established no work comparison (operation_match None): what
    the carrier states, and that the work was not compared. None when the work was compared or the row's own state already
    explains itself. Projection only: every quantity is the comparison's own, none is computed."""
    from operation_dimension import OP_LABEL, UNKNOWN_OP
    if line.get("operation_match") is not None or isinstance(line.get("pipe_jack_size"), dict):
        return None

    def name(op):
        if op in (None, UNKNOWN_OP):
            return OPEN_ACTIVITY
        return OP_LABEL.get(op) or str(op).replace("_", " ").capitalize()

    st = line["state"]
    _fw = line.get("field_work") or {}
    if _fw.get("conclusion") == "ACTIVITY_OPEN":                   # FRAME IMPFIX15
        return "carrier activity not confirmed; work not compared"
    if _fw.get("conclusion") == "REMOVAL_OPEN":
        return ("a removal line is held for a decision; removal not compared" if any(x.get("held") for x in _fw["lines"])
                else "a separate removal line is not settled; removal not compared")
    if _fw.get("conclusion") == "REMOVAL_QUALIFIED":               # FRAME IMPFIX16
        return "replacement compared; how a separate removal line relates to it is not settled"
    if _fw.get("conclusion") == "REMOVAL_LISTED":                  # FRAME IMPFIX17
        return "replacement quantity only; removal listed separately; work not compared"
    if _fw.get("conclusion") == "REMOVAL_ALONE":                   # FRAME IMPFIX18
        return "removal listed; no replacement line confirmed; work not compared"
    if _fw.get("conclusion") == "WORK_LISTED":
        return "carrier lines listed; work not compared"
    if st in ("MATCHED", "QUANTITY_DIFFERENCE"):
        op = line.get("carrier_operation")
        how = _activity_basis(line, op)                                # FRAME IMPFIX22: a reading or an unconfirmed activity is not the carrier's
        said = ("carrier operation not established" if op in (None, UNKNOWN_OP) or how in _OPEN_BASES
                else f"carrier operation: {name(op)}" if how == "STATED" else f"listed operation: {name(op)}{ACTIVITY_NOTES.get(how, '')}")
        return f"quantity only; {said}; work not compared"
    if st == "OPERATION_SPLIT" and line.get("operation_inferred"):   # FRAME MB-01d INT2: an unequal pair, as entered
        # FRAME MB-01d INT4: the uncertainty is the unequal Remove / Install sides only, never an explicit line beside them
        return (f"required {float(line['required_quantity']):,.2f} {line.get('required_unit') or ''}; carrier Remove / Install "
                f"not confirmed as one operation")
    if st == "OPERATION_SPLIT":
        return f"required {float(line['required_quantity']):,.2f} {line.get('required_unit') or ''}; work not compared"
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations") and line.get("activity_totals"):
        return "carrier activities as listed; units differ; work not compared"                     # FRAME OPFIX1
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations") and line.get("entered_lines"):
        # FRAME MB-01d INT5 (M08): the listed operations can be the comparison's own reading of an unequal Remove / Install
        # pair, not what the carrier wrote; the label names the lines exactly as entered instead (a Remove / Install side by
        # that word, its category when it is not the row's own), never a derived split, a sum or a conversion
        from category_display_names import category_display_name
        side = {"REMOVE": "Remove", "INSTALL_ONLY": "Install"}

        def entered(x):
            op = x.get("op")
            w = (side.get(op) if x.get("pair_side") else None) or (
                name(op) if op not in (None, UNKNOWN_OP) else "(" + OPEN_ACTIVITY + ")")
            w += ACTIVITY_NOTES.get(x.get("basis"), "") if op not in (None, UNKNOWN_OP) else ""          # FRAME IMPFIX22
            pre = (f"{category_display_name(x['category_id'])} "
                   if x.get("category_id") and x.get("category_id") != line.get("category_id") else "")
            return f"{pre}{float(x.get('qty')):,.2f} {x.get('unit') or ''} {w}"
        return ("carrier lines as entered: " + ", ".join(entered(x) for x in line["entered_lines"])
                + "; units differ; work not compared")
    if st == "UNMAPPED_REVIEW" and line.get("approved_operations"):
        known = _activity_bases(line)                                  # FRAME IMPFIX22
        listed = ", ".join(f"{name(o.get('operation'))}{ACTIVITY_NOTES.get(known.get(o.get('operation')), '')} {float(o.get('quantity')):,.2f} "
                           f"{o.get('unit') or ''}" for o in line["approved_operations"])
        stated = all(known.get(o.get("operation")) == "STATED" for o in line["approved_operations"]) and not any(
            x.get("corrected") for x in line.get("entered_lines") or ())
        return f"{'carrier lists' if stated else 'listed:'} {listed}; work not compared"
    return None


def _same_quantity(a, b):
    """FRAME MB-01d INT3: True only when the two quantities are actually equal; a MATCHED pair that differs within the established
    tolerance reads "within tolerance", never as equal. A comparison of the given figures, no arithmetic."""
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return False


def _equal_work(line):
    """FRAME IMPFIX15: are the quantities of a matched row actually equal? Of its removal and its replacement, where it states both."""
    gone = (line.get("field_work") or {}).get("removal") if (line.get("field_work") or {}).get("conclusion") == "BOTH_COMPARED" else None
    return _same_quantity(line.get("required_quantity"), line.get("approved_quantity")) and (
        not gone or _same_quantity(line.get("required_quantity"), gone.get("quantity")))


def _quantity_only(line):
    """FRAME IMPFIX16: a quantity match whose work was not compared. A row whose replacement was compared and whose separate removal is not
    settled is neither that nor an agreement; section 5 states it."""
    return line["state"] in S2_AGREED_STATES and not _agreed(line) and not line.get("removal_qualified")


def _not_determined(line):
    """FRAME IMPFIX10: does this row leave open whether the estimate and the scope agree? A held or unmapped line, a row that states no
    comparison, a size to review, or a carrier quantity whose work was not compared (operation_match is not established). A row with no
    carrier line, an exclusion, or a stated difference in work or size does not. Projection only; nothing is compared here."""
    st = line["state"]
    if line.get("hold_reasons") or line.get("category_id") == "UNMAPPED":
        return True
    if st in ("UNMAPPED_REVIEW", "PIPE_JACK_SIZE_REVIEW") or st.endswith("_NOT_COMPARED"):
        return True
    return st in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_SPLIT") and line.get("operation_match") not in (True, False)


def _s2_agreement(lines, building=None):
    """FRAME MB-01d INT3: section 2's lists from ONE view's lines (the whole roof, or one building), so the summary states exactly
    what the tables state. Each entry: category, size label, building, and whether the quantities are actually equal."""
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
    """Build the §5 gap rows for ONE comparison — the whole roof, or a single scoped structure. The
    identical projection drives the single-structure table and each per-structure block, so a lone
    structure and one block of a multi-structure roof render the same way. Pure; no reads logged.
    FRAME IMPFIX29: `own` = that building's own required lines, for its citations."""
    gap = []
    for l in lines:
        if l["state"] not in S5_STATES and l["state"] in S2_STATES:
            continue
        row = {"category_id": l["category_id"], "state": l["state"],
               # FRAME AP-04b r1c: a carrier-only surplus row is in no proper-repair scope, so it cites no standard
               "citation": (None if l["state"] == "PIPE_JACK_CARRIER_SURPLUS"
                            or (l["state"] == "RAIN_CAP_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "CHIMNEY_TOP_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "MODBIT_EXTRA_BASE_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "MODBIT_FIELD_REPAIR_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "WALL_ASSEMBLY_NOT_COMPARED" and l.get("required_quantity") is None)
                            or (l["state"] == "LOW_SLOPE_COMPONENT_NOT_COMPARED" and l.get("required_quantity") is None)
                            or l["state"] == "CARRIER_EXCLUDED_UNREQUIRED"      # FRAME MB-01d INT3: no requirement here
                            else l.get("row_citation") or (
                                _citation_for(inputs, l["category_id"]) if own is None else own_citation(own, l["category_id"]))),
               "required_quantity": l.get("required_quantity"),
               "required_unit": l.get("required_unit"),
               "label": l.get("label")}
        if l.get("removal_only"):                           # FRAME IMPFIX17
            row["removal_only"] = True
        if l.get("absence_not_concluded"):                  # FRAME IMPFIX12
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
            if isinstance(l.get("required_operation_comparison"), dict):   # FRAME MB-01d INT2: the comparison's own basis
                row["required_operation_comparison"] = dict(l["required_operation_comparison"])
            if l.get("operation_inferred"):
                row["operation_inferred"] = True
                row["entered_sides"] = [dict(x) for x in l.get("entered_sides") or ()]
        if l["state"] == "MATCHED":
            row.update(required=l.get("required_quantity"), approved=l.get("approved_quantity"))
            row["equal_quantity"] = _equal_work(l)                       # FRAME MB-01d INT3
        if l["state"] in ("MISSING_FROM_CARRIER_EXCLUDED", "CARRIER_EXCLUDED_UNREQUIRED"):
            row.update(exclusion_reason=l.get("exclusion_reason"),            # FRAME MB-01d INT2: None = none recorded
                       exclusion_source_text=l.get("exclusion_source_text"),
                       exclusions=[dict(x) for x in (l.get("exclusions") or ())])   # FRAME MB-01d INT3: each one on its own
        if l.get("carrier_exclusions"):                                    # FRAME MB-01d INT3: beside an approval
            row["carrier_exclusions"] = [dict(x) for x in l["carrier_exclusions"]]
        if l.get("category_exclusions"):                                   # FRAME MB-01d INT4: pipe-jack level, not per size
            row.update(category_exclusions=[dict(x) for x in l["category_exclusions"]],
                       category_exclusion_first=bool(l.get("category_exclusion_first")),
                       category_exclusion_rows=l.get("category_exclusion_rows"))
        if l.get("entered_lines"):                                         # FRAME MB-01d INT3: every line as entered
            row["entered_lines"] = [dict(x) for x in l["entered_lines"]]
        if _activity_bases(l):                                             # FRAME IMPFIX22: how each activity named here is known
            row["activity_basis"] = _activity_bases(l)
        if l.get("activity_totals"):                                       # FRAME OPFIX1: computed upstream, printed as given
            row["activity_totals"] = dict(l["activity_totals"])
        if isinstance(l.get("explicit_basis"), dict):                      # FRAME MB-01d INT3: qualified, no verdict
            row["explicit_basis"] = dict(l["explicit_basis"])
        if l["state"] == "UNMAPPED_REVIEW":
            row.update(carrier_quantity=l.get("approved_quantity"),
                       carrier_unit=l.get("approved_unit"), note=l.get("note"))
            if l.get("approved_operations"):                               # FRAME MB-01d INT3: every unit, as listed
                row["approved_operations"] = [dict(o) for o in l["approved_operations"]]
            if l.get("carrier_cap_rows"):                 # FRAME WS03j (B5): the carrier's cap rows, each as read
                row["carrier_cap_rows"] = [dict(r) for r in l["carrier_cap_rows"]]
        if l.get("hold_reasons"):                          # FRAME IMPFIX9: why the carrier side of this item is held, and its lines as read
            row.update(hold_reasons=list(l["hold_reasons"]), hold_lines=[dict(x) for x in (l.get("hold_lines") or ())])
        if l.get("reuse_review"):                          # FRAME IMPFIX16
            row["reuse_review"] = [dict(x) for x in l["reuse_review"]]
        if l.get("field_work"):                            # FRAME IMPFIX14 / IMPFIX15: lines as entered; the internal references stay out
            _fw = l["field_work"]
            row["field_work"] = dict(_fw, **{k: [{a: b for a, b in x.items() if a not in ("source_ids", "ref")} for x in _fw.get(k) or ()]
                                             for k in ("lines", "other_covering")})
        _unc = _work_not_compared(l)                       # FRAME RB2
        if _unc:
            from category_display_names import category_display_name
            row["label"] = f"{l.get('label') or category_display_name(l['category_id'])} ({_unc})"
            row["work_compared"] = False
            if l["state"] == "UNMAPPED_REVIEW":
                row["carrier_quantity"] = None             # several quantities: all are in the item words, none stands for them
            if l["state"] == "OPERATION_SPLIT" and (row.get("field_work") or {}).get("conclusion") not in (
                    "ACTIVITY_OPEN", "REMOVAL_OPEN", "WORK_LISTED", "REMOVAL_ALONE"):              # FRAME IMPFIX14: there the requirement is established
                # The report would otherwise state every listed operation as "a different operation" from one that is not
                # established. With no `required` figure in the split it lists the operations only; the required quantity
                # stays in required_quantity and in the item words.
                row["required"] = None
                row["required_operation"] = None
        if l["state"] in ("PIPE_JACK_SIZE_REVIEW", "PIPE_JACK_SIZE_DIFFERENCE",
                          "PIPE_JACK_CARRIER_SURPLUS"):                      # FRAME AP-04b r1b / r1c
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
        if l["state"] == "RAIN_CAP_NOT_COMPARED":            # FRAME AP-04b r2: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("rain_cap"), dict):
                row["rain_cap"] = dict(l["rain_cap"])
        if l["state"] == "CHIMNEY_TOP_NOT_COMPARED":         # FRAME AP-04c r1: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("chimney_top"), dict):
                row["chimney_top"] = dict(l["chimney_top"])
        if l["state"] == "MODBIT_EXTRA_BASE_NOT_COMPARED":   # FRAME MB-01b S1: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("extra_base"), dict):
                row["extra_base"] = dict(l["extra_base"])
        if l["state"] == "MODBIT_FIELD_REPAIR_NOT_COMPARED":   # FRAME MB-01b R4b r1: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("field_repair"), dict):
                row["field_repair"] = dict(l["field_repair"])
        if l["state"] == "WALL_ASSEMBLY_NOT_COMPARED":   # FRAME MB-01b R5a r1: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("wall_assembly"), dict):
                row["wall_assembly"] = dict(l["wall_assembly"])
        if l["state"] == "LOW_SLOPE_COMPONENT_NOT_COMPARED":   # FRAME MB-01c / Q8-A r1: the facts the sentence states
            row.update(carrier_quantity=l.get("approved_quantity"), carrier_unit=l.get("approved_unit"))
            if isinstance(l.get("low_slope"), dict):
                row["low_slope"] = dict(l["low_slope"])
        # FRAME MB-01c / Q8-B r1 (DIR-Q8B-A02): a row of another state that SHARES its category with scupper / curb work (a cant row,
        # WALL_ASSEMBLY_NOT_COMPARED) carries the exact B subset; project it, so the attribution is never lost. Absent on every other row.
        elif isinstance(l.get("low_slope"), dict):
            row["low_slope"] = dict(l["low_slope"])
        if isinstance(l.get("pipe_jack_size"), dict):   # FRAME AP-04b r1b: the size provenance, for every state
            row["pipe_jack_size"] = dict(l["pipe_jack_size"])
            row["size_verification"] = l.get("size_verification")
        if l.get("carrier_pair_note"):
            row["carrier_pair_note"] = l.get("carrier_pair_note")
        if l.get("two_facet_unresolved"):           # v93: a two-facet operation that was NOT resolved
            row["two_facet_unresolved"] = dict(l["two_facet_unresolved"])
        if l.get("mixed_scope"):                    # v99: the comparison basis on a mixed claim (§5 note)
            row["mixed_scope"] = dict(l["mixed_scope"])
        gap.append(row)
    _req_order = {ln.get("category_id"): i
                  for i, ln in enumerate((inputs.get("M2") or {}).get("required_lines") or [])}
    _END = len(_req_order) + 1
    def _s5_rank(cat):
        if cat in _req_order:
            return _req_order[cat]
        if cat == "RIDGE_HIP_CAP":                       # combined key -> its components' position
            return min(_req_order.get("RIDGE_CAPS", _END), _req_order.get("HIP_CAPS", _END))
        return _END
    return sorted(gap, key=lambda r: (_s5_rank(r["category_id"]), str(r["category_id"])))


def render(inputs, sc):
    # A CARRIER-SIDE CONDITION MAY NEVER PRODUCE AN EMPTY REPORT.
    # =========================================================================================
    # This used to be:
    #     if inputs["CSS"].get("parser_status") == "NEEDS_CONFIRMATION":
    #         return {"gated": True, "sections": {}, "review_queue": []}
    #
    # Two things were wrong with it, and together they cost Joseph a real claim — "Nothing showed up
    # in the report. Not even the material list."
    #
    #   1. IT SUPPRESSED SECTIONS THAT HAVE NOTHING TO DO WITH THE CARRIER. The material list (§3),
    #      the shake analysis and the diagram (§4) are computed from the PAGE 2 ROOF SELECTION. No
    #      carrier estimate is involved in producing them. If a carrier-side condition can suppress
    #      them, the design is wrong. Verified on v58: bypassing this line rendered ALL EIGHT
    #      sections with 15 material lines already sitting in M2.required_lines, unused.
    #   2. IT FIRED FOR THE WRONG CONDITION. manual_carrier_entry reused NEEDS_CONFIRMATION for
    #      "the same category appears twice in one estimate" — a normal Xactimate Remove/Additional
    #      pair. Fixed at source; that status is now raised ONLY for the true multi-ESTIMATE case.
    #
    # WHAT REPLACES IT. The multi-estimate gate is CORRECT and STAYS: you genuinely cannot compare
    # when you do not know which of several estimates to compare against. But "cannot COMPARE" is not
    # "cannot REPORT". So the comparison is withheld and everything else renders, in the mode the
    # projection ALREADY produces for exactly this case — module3_caller._project_scope_comparison
    # returns mode REQUIRED_SCOPE_ONLY with comparison_precondition CARRIER_NEEDS_ESTIMATE_SELECTION.
    # Nothing new was invented here; the renderer simply stopped discarding it.
    #
    # `gated` is still reported so callers that branch on it keep working, and the reason is stated
    # in plain words the reader can act on rather than as a status token.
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
    elif (sc or {}).get("comparison_precondition") == "CARRIER_NEEDS_STRUCTURE_MAPPING":   # FRAME IMPFIX1: withheld, and why
        gate_reason = WITHHELD_REASONS["CARRIER_NEEDS_STRUCTURE_MAPPING"][0]
    R = Reader(inputs)
    sec = {}

    # 0 — Repair argument (lead narrative; editable prepared prose, guarded before export — renderer is dumb)
    sec[0] = {"argument": R(0, "P3.argument_prose")}
    # FRAME IMPFIX2: the prepared paragraph opens with the estimate's wood-shake acknowledgment. When only a building outside this
    # scope carries it, the paragraph is held back rather than read as being about the building compared (the prose is built
    # upstream from the estimate-level flag; see the IMPFIX2 disposition for the interface that would let it be reworded).
    _ack_held = (sc or {}).get("mode") == "COMPARISON" and (sc or {}).get("acknowledgment_in_scope") is False
    # FRAME IMPFIX11: that paragraph is about completing a repair. With no required item in the scope there is none to describe.
    _scope_state = (sc or {}).get("repair_scope_state") if (sc or {}).get("mode") == "COMPARISON" else None
    if _ack_held or _scope_state in ("EMPTY", "NOT_ESTABLISHED"):
        sec[0]["argument"] = None
    # 1 — Claim information (reads verified_claim_info ONLY — Change 1; identical in both modes)
    v = R(1, "VCI") or {}
    sec[1] = {"insured": v.get("insured"), "loss_address": v.get("loss_address"),
              "claim_number": v.get("claim_number"), "policy_number": v.get("policy_number"),
              "type_of_loss": v.get("type_of_loss"), "date_of_loss": v.get("date_of_loss"),
              "deductible": v.get("deductible"), "carrier": v.get("carrier"),
              "jurisdiction_code": v.get("jurisdiction_code")}

    # 2 — Carrier estimate summary (only if a statement is present)
    if inputs.get("CSS"):
        ack = R(2, "CSS.acknowledged") or {}
        lines = R(2, "SC.lines") or []
        rt = R(2, "CSS.reference_totals") or {}
        sec[2] = {"acknowledged": ack, "estimate_name": R(2, "SC.estimate_name"),
                  "agreed_lines": [l["category_id"] for l in lines if _agreed(l)],   # FRAME RB2: quantity AND work
                  # FRAME AP-04b r1b: parallel to agreed_lines — the line's own label where it has one (a pipe-jack
                  # row agreed BY SIZE, user-verified), else None so the category name is shown exactly as before.
                  "agreed_labels": [(l.get("label") if l.get("size_verification") == "USER_VERIFIED" else None)
                                    for l in lines if _agreed(l)],
                  # FRAME WS03j (B6): the carrier's own items with no corresponding requirement here (ACKNOWLEDGED_ONLY),
                  # listed apart and neutrally; a line filed as UNMAPPED is §5's closing note, as before.
                  "carrier_only_lines": [l["category_id"] for l in lines
                                         if l["state"] == "ACKNOWLEDGED_ONLY" and l.get("category_id") != "UNMAPPED"
                                         and not l.get("related_to")],      # FRAME IMPFIX14: stated with its item in section 5
                  "reference_totals": rt, "platform": R(2, "CSS.platform_identity.platform")}
        if any(l.get("other_covering") for l in lines):    # FRAME IMPFIX15: that tear-off names another roof covering
            sec[2]["other_covering_tearoff"] = True
        # FRAME IMPFIX17: removal of a covering that has no replacement line, in the view (or each building's view) it belongs to
        _own = [(None, lines)]
        if len(R(2, "SC.structure_comparisons") or []) >= 2:
            _heads = {b.get("structure_id"): b.get("heading") for b in ((inputs.get("M2") or {}).get("structure_blocks") or [])}
            _own = [(_heading_of(_heads, b.get("structure_id"), n), b.get("lines") or []) for n, b in enumerate(R(2, "SC.structure_comparisons"), start=1)]
        _alone = [{"category_id": l["category_id"], "building": h} for h, ls in _own for l in ls if l.get("removal_only") and l.get("required_quantity") is not None]
        if _alone:
            sec[2]["removal_only"] = _alone
        if ack.get("estimate_read_limit"):                 # FRAME IMPFIX7 (M3): section 5 states the limit; here only what the lines do record
            sec[2]["acknowledged"] = {k: v for k, v in ack.items() if v and k != "estimate_read_limit"}
            if not sec[2]["acknowledged"]:
                sec[2]["acknowledgment_held"] = True
        # FRAME IMPFIX9 / IMPFIX10: with an unread, unlisted or held line, or any row whose work was not compared, an empty agreement list is
        # not a finding that nothing agrees. Several buildings: read from their own rows, never from the combined one.
        _views = [b.get("lines") or [] for b in (R(2, "SC.structure_comparisons") or [])]
        if ack.get("estimate_read_limit") or any(_not_determined(l) for v in (_views if len(_views) >= 2 else [lines]) for l in v) \
                or (sc or {}).get("comparison_basis") == "PARTIAL":       # FRAME IMPFIX12: a selected building was not compared
            sec[2]["agreement_limited"] = True
        if _ack_held:                                      # FRAME IMPFIX2: neither "records" nor "does not record" is stated
            sec[2]["acknowledged"], sec[2]["acknowledgment_held"] = {}, True
        _qo = [l["category_id"] for l in lines if _quantity_only(l)]
        if _qo:                                            # FRAME RB2: quantity matches only; stated in section 5
            sec[2]["quantity_only_lines"] = _qo
        # FRAME MB-01d INT3 (F2 / F7): the summary is built from the SAME per-building results as the section-5 tables (each item
        # named with its building), and an agreement whose quantities differ within tolerance is marked so. A single-building
        # roof whose agreed quantities are all equal produces no new key, so its section data is unchanged.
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

    # 3 — Required work (program required scope; no carrier qty)
    # FRAME IMPFIX26: what that scope supports saying, as derived upstream (an input without it: from the same lines). Words only.
    from scope_argument_builder import no_work_selected, required_work
    _work = R(3, "M2.work") or required_work(R(3, "M2.required_lines") or [], [
        (g.get("structure_id"), (R(3, "M2.building_labels") or {}).get(str(g.get("structure_id") or ""), ""), g.get("lines") or ())
        for g in (R(3, "M2.required_lines_by_structure") or [])])
    if _scope_state == "EMPTY":
        _work = no_work_selected(_work)
    if sec.get(2):                                           # a carrier fact about covering work this scope does not hold is not stated as absent
        from package_content import acknowledgment_words
        _systems = {x["system"] for x in _work["work"]}
        _apart = [k for k, (_sid, _words) in acknowledgment_words().items() if _sid not in _systems]
        if _apart:
            sec[2]["acknowledgments_not_in_scope"] = _apart
    dual = R(3, "SC.shake_dual")
    _eaves = R(3, "M2.eave_iws") or {}
    sec[3] = {"required_lines": [{"item": x["item"], "qty": x["qty"], "unit": x["unit"],
                                  "category_id": x.get("category_id"),
                                  # v48 split chimney flashings by size; carry the Xactimate code
                                  # so the reader can see WHICH item is being billed.
                                  "xact_code": x.get("xact_code")}
                                 for x in (R(3, "M2.required_lines") or [])],
              "reasoning": R(3, "M2.per_shake_reasoning"), "citations": R(3, "M2.citations"),
              "shake_comparison_SQ": (dual or {}).get("comparison_quantity"),
              "shake_supporting_EA": (dual or {}).get("supporting_quantity"),
              # v61 full slope replacement: designators so §3 labels the two shake lines by facet and
              # states the replacement area is NET (no waste) with no repair factor applied.
              "replacement_facets": R(3, "M2.replacement_facets") or [],
              "repair_facets": R(3, "M2.repair_facets") or [],
              # v65 structure separation: per-structure material lists (empty for single-structure roofs,
              # so the flat required_lines above renders unchanged). Each entry: heading + its own lines.
              "required_lines_by_structure": [
                  {"structure_id": g.get("structure_id"), "facet_count": g.get("facet_count"),
                   "heading": g.get("heading"),
                   "lines": [{"item": x["item"], "qty": x["qty"], "unit": x["unit"],
                              "category_id": x.get("category_id"), "xact_code": x.get("xact_code")}
                             for x in (g.get("lines") or [])]}
                  for g in (R(3, "M2.required_lines_by_structure") or [])],
              # v69: ordered per-structure blocks for §2's dual and §3's slope callouts.
              "structure_blocks": [dict(b, work=next((x for x in _work["buildings"] if x["structure_id"] == b.get("structure_id")), None))
                                   for b in (R(3, "M2.structure_blocks") or [])],
              "work": _work,
              # v71 DEFECT 3: eave ice & water metadata (basis, coverage, layer count) or None.
              # FRAME IMPFIX29: each building's own record, under its words; its id is not carried on
              "eave_iws": [dict({k: v for k, v in x.items() if k != "structure_id"}, building=(R(3, "M2.building_labels") or {}).get(
                  str(x.get("structure_id") or ""), "")) for x in (_eaves.get("entries") or ([_eaves] if _eaves else []))],
              # FRAME v106.1: one row per facet excluded from this scope, with the area it withheld. Empty
              # for every claim that excludes nothing, so those reports render byte-identically.
              "system_boundary_disclosures": [dict(d) for d in (R(3, "M2.system_boundary_disclosures") or [])]}
    if _work["state"] == "NO_WORK_SELECTED":
        sec[3]["no_selected_work"] = True                    # FRAME IMPFIX11: said in place of an empty table
    # FRAME MB-01b R4b r1 (Director D-R4b-3, DQA-02): the confirmed field repairs, each layer line in its own words (repair,
    # layer size and SF, removal fact), in a section of their own. Present ONLY when the scope carries one, so every other
    # report's section data is unchanged.
    # FRAME IMPFIX30: on a measurement of several buildings each layer line comes from its own building's list and keeps that building. The claim's
    # list has the same lines without it. One building with work is the one the work record names; with none recorded, none is named.
    _layer_line = lambda x, of: {"item": x["item"], "qty": x["qty"], "unit": x["unit"], "category_id": x.get("category_id"), **of}
    _several = any((R(3, "M2.building_labels") or {}).values())
    _own = ([(g.get("structure_id"), g.get("lines") or []) for g in (R(3, "M2.required_lines_by_structure") or [])] if _several else []) \
        or [(_work["buildings"][0]["structure_id"] if _several and len(_work["buildings"]) == 1 else None,
             (inputs.get("M2") or {}).get("required_lines") or [])]
    _frl = [_layer_line(x, {} if sid is None else {"structure_id": sid})
            for sid, ls in _own for x in ls if x.get("category_id") in FIELD_REPAIR_CATEGORIES]
    if _frl:
        sec[3]["field_repairs"] = _frl
    # FRAME MB-01b R5a r1 (DEP-02): every billed wall run's facts in the engine's own words — including the answers that bill
    # no line (no separate termination, retained cant, no cant required). Present ONLY when the scope carries one.
    _wr = R(3, "M2.wall_runs")
    if _wr:
        sec[3]["wall_runs"] = [dict(w) for w in _wr]
    # FRAME MB-01b Q5-LAYERS r1: every released facet's confirmed layer facts in the engine's own words and raw numbers — removed
    # layers (unpriced facts), retained layers and installed boards. Present ONLY when the scope carries one.
    _ls = R(3, "M2.layer_stacks")
    if _ls:
        sec[3]["layer_stacks"] = [dict(x) for x in _ls]
    # FRAME MB-01c / Q8-A r1: every shared low-slope object in the engine's own words. Present ONLY when the scope carries one.
    _lsc = R(3, "M2.low_slope_components")
    if _lsc:
        sec[3]["low_slope_components"] = [dict(x) for x in _lsc]

    _bl = R(3, "M2.building_labels")
    if _bl:
        sec[3]["building_labels"] = dict(_bl)                # FRAME IMPFIX6: read by the renderer for sections 3 and 5

    # 4 — Affected area diagram
    sec[4] = {"polygons": R(4, "M1.affected_polygons"), "affected_SF": R(4, "M1.affected_SF"),
              "valley_assignments": R(4, "M1.facet_valley_assignments"),
              "authoritative_pct": R(4, "M1.authoritative_pct"),
              # The roof picture, generated from the SAME diagram data as the totals. Optional:
              # absent -> the renderer falls back to its stub, so every existing caller still works.
              "diagram_svg": (inputs.get("P3") or {}).get("diagram_svg"),
              "has_replacement": bool(R(4, "M1.replacement_facets"))}   # v63: legend shows a replaced swatch
    if _several:
        sec[4]["whole_claim_geometry"] = True               # FRAME IMPFIX30 (Owner v2.540): area and percentage are over every measured building
    if _frl:
        sec[4]["field_repairs_excluded_from_area"] = True   # FRAME MB-01b R4b r1: the area figures exclude field-repair layers

    # 5 — Required vs approved comparison (gap; mode-aware)
    review_queue = []
    if sc["mode"] == "COMPARISON":
        lines = R(5, "SC.lines") or []
        # §5 gap for the whole roof (single-structure) — one authority, one builder (see _s5_build_gap).
        # §5 ORDERING: the same category order the material list (§3) uses (that helper sorts on it).
        gap = _s5_build_gap(lines, inputs)
        sec[5] = {"mode": "COMPARISON", "precondition": R(5, "SC.comparison_precondition"),
                  "structure_alignments": R(5, "SC.structure_alignments"), "gap": gap,
                  # How many items are in this repair scope at all — the denominator for the headline
                  # count ("11 of the 13 items ... are not present in the carrier estimate").
                  # Computed, never hardcoded.
                  "scope_line_count": len((inputs.get("M2") or {}).get("required_lines") or []),
                  "shake_dual": R(5, "SC.shake_dual"),
                  # v72 DEFECT 3: the platform the carrier actually used, so the operation argument
                  # cites the right activity vocabulary (UNKNOWN -> nothing platform-specific).
                  "platform": R(5, "CSS.platform_identity.platform"),
                  "stated_gaps": R(5, "SC.stated_gaps") or []}
        # PER-STRUCTURE §5: one gap block per scoped structure, each built by the SAME helper as the
        # single table above. The heading comes from M2.structure_blocks — the ONE heading authority
        # §3 already uses, so §3 and §5 name the buildings identically. Present only for 2+ scoped
        # structures; absent for a single-structure roof, which renders byte-identically.
        struct_cmps = R(5, "SC.structure_comparisons") or []
        if len(struct_cmps) >= 2:
            heading_by_sid = {b.get("structure_id"): b.get("heading")
                              for b in ((inputs.get("M2") or {}).get("structure_blocks") or [])}
            structure_gaps = []
            _only = {x.get("structure_id"): {k: x[k] for k in ("required_view", "held_lines", "unassigned_held_lines") if x.get(k)}
                     for x in (R(5, "SC.buildings_required_only") or [])}                                                 # FRAME IMPFIX12 / 13
            _own = {str(x.get("structure_id")): x.get("lines") or []
                    for x in ((inputs.get("M2") or {}).get("required_lines_by_structure") or [])}                             # FRAME IMPFIX29
            for _n, b in enumerate(struct_cmps, start=1):
                sid = b.get("structure_id")
                g = _s5_build_gap(b.get("lines") or [], inputs, own=_own.get(str(sid)))
                structure_gaps.append({"structure_id": sid,
                                       "heading": _heading_of(heading_by_sid, sid, _n),
                                       "gap": g, "scope_line_count": len(g),
                                       **(_only.get(sid) or {})})
            sec[5]["structure_gaps"] = structure_gaps
        review_queue = [u["description"] for u in sc.get("unresolved", [])]   # held, NOT in gap
        # FRAME AP-04b r1d (QA-AP04b-r1c-L1): how many carrier items were not matched to a scope item, so §5's closing
        # note mentions them only when they exist (the renderer cannot see the review queue): the engine's unresolved
        # carrier descriptions plus the carrier lines filed under UNMAPPED on page 3 (carrier-only, never an agreement).
        # Absent when there are none, so every such report's section data is unchanged.
        # On a multi-building roof each building block holds its own carrier lines (the pooled view does not).
        _ulines = ([l for b in struct_cmps for l in (b.get("lines") or [])] if len(struct_cmps) >= 2 else lines)
        _unm = len(review_queue) + sum(1 for l in _ulines if l.get("category_id") == "UNMAPPED"
                                       and l.get("state") == "ACKNOWLEDGED_ONLY")
        if _unm:
            sec[5]["unmapped_count"] = _unm
        # FRAME IMPFIX2 (Owner decision 3): present ONLY when a structure is left out, so every other report is unchanged.
        # FRAME IMPFIX11: each kind under its own key. A caller that still sends the older single list keeps it: its names have no type.
        _unselected, _excluded = R(5, "SC.buildings_not_selected"), R(5, "SC.excluded_structures")
        _older = None if (_unselected or _excluded) else R(5, "SC.outside_this_analysis")
        _out = _unselected or _excluded or _older
        if _out:
            # FRAME IMPFIX7 (Q-02): a typed name that is only a measured building's id (an older save can hold one) is never printed
            _ids = {str(i).casefold() for i in (_bl or {}) if i}
            _not_id = lambda names: _reportable_names([n for n in names if " ".join(str(n).split()).casefold() not in _ids])
            if _unselected:                                  # the measurement's own words (building_labels), kept unless one is a bare id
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
        # FRAME IMPFIX6 (D3): the required-scope view of the SAME comparison result: its own required list and its own canonical
        # reconciliations, exactly the keys the no-estimate report reads below. Carried as given, no math; present only when the report
        # may state no comparison (a reviewed estimate, one that was not compared, or structures left out), so others are unchanged.
        _ack = R(5, "CSS.acknowledged") or {}
        if _ack.get("estimate_read_limit"):
            sec[5]["read_limit"] = _ack["estimate_read_limit"]          # FRAME IMPFIX7 (M3): why the estimate may hold more than is compared
        _state = R(5, "SC.repair_scope_state")               # FRAME IMPFIX11
        if _state:
            sec[5]["repair_scope_state"] = _state
            if R(5, "SC.carrier_lines_held"):
                sec[5]["carrier_lines_held"] = True
        _basis, _he = R(5, "SC.comparison_basis"), R(5, "SC.held_evidence")   # FRAME IMPFIX12
        if _basis:
            sec[5]["comparison_basis"] = _basis
        if _he:                                              # shown in words; the estimate's internal line references stay out
            sec[5]["held_evidence"] = [{k: v for k, v in x.items() if k not in ("source_ids", "ref", "structure_id")} for x in _he]
        for _k in ("all_lines_held", "selected_lines_held"):                 # FRAME IMPFIX13
            if R(5, "SC." + _k) is True:
                sec[5][_k] = True
        if _out or _state or _basis == "NONE" or _ack.get("reviewed_outside_scope") is True or _ack.get("estimate_not_compared"):
            _view = {"mode": "REQUIRED_SCOPE_ONLY", "required_scope": R(5, "SC.required_scope") or [], "shake_dual": R(5, "SC.shake_dual")}
            for _k in ("mixed_rounding", "edge_rounding", "valley_rounding", "board_rounding"):
                _rc = R(5, "SC." + _k)
                if _rc:
                    _view[_k] = _rc
            if R(5, "SC.required_by_building"):              # FRAME IMPFIX29: shown in place of the one table
                _view["required_by_building"] = R(5, "SC.required_by_building")
            sec[5]["required_view"] = _view
    else:   # REQUIRED_SCOPE_ONLY — a valid mode: present the required material scope (one-sided), no comparison
        sec[5] = {"mode": "REQUIRED_SCOPE_ONLY",
                  "required_scope": R(5, "SC.required_scope") or [],
                  "shake_dual": R(5, "SC.shake_dual")}
        if R(5, "SC.required_by_building"):                  # FRAME IMPFIX29: shown in place of the one table
            sec[5]["required_by_building"] = R(5, "SC.required_by_building")
        # FRAME IMPFIX1: a withheld comparison says so; a report with no estimate, or required scope by choice, carries no such key.
        _held = WITHHELD_REASONS.get(sc.get("comparison_precondition"))
        if _held:
            sec[5]["comparison_withheld"] = {"code": sc["comparison_precondition"], "reason": _held[0], "action": _held[1]}
        # FRAME MB-01b R3c r1b (F-R3c-REPORT-01): the comparison caller's own reconciliation of the canonical mixed
        # figures (field + tie-in; raw run totals rounded once), carried as-is — no math here. Present ONLY when the
        # view carries one, so every other required-scope report's section data is unchanged.
        _mr = R(5, "SC.mixed_rounding")
        if _mr:
            sec[5]["mixed_rounding"] = _mr
        # FRAME MB-01b Q4-EDGE r1: the comparison caller's own canonical edge-assembly reconciliation, carried as-is; present
        # ONLY when the view carries one, so every other required-scope report's section data is unchanged.
        _er = R(5, "SC.edge_rounding")
        if _er:
            sec[5]["edge_rounding"] = _er
        # FRAME MB-01b Q2-VALLEY r1: the comparison caller's own canonical valley reconciliation (plies and the paired field),
        # carried as-is; present ONLY when the view carries one, so every other required-scope report's section data is unchanged.
        _vr = R(5, "SC.valley_rounding")
        if _vr:
            sec[5]["valley_rounding"] = _vr
        # FRAME MB-01b Q5-LAYERS r1: the comparison caller's own canonical installed-board reconciliation, carried as-is; present
        # ONLY when the view carries one, so every other required-scope report's section data is unchanged.
        _br = R(5, "SC.board_rounding")
        if _br:
            sec[5]["board_rounding"] = _br
        # FRAME MB-01c / Q8-A r1: the shared low-slope receipts of the required-only view, carried as-is; present ONLY when the
        # view carries one, so every other required-scope report's section data is unchanged.
        _lsi = R(5, "SC.low_slope_items")
        if _lsi:
            sec[5]["low_slope_items"] = [dict(x) for x in _lsi]

    # 6 — Evidence
    lines = R(6, "SC.lines") or []
    sec[6] = {"photos": R(6, "P3.photos"), "captions": R(6, "P3.captions"),
              "carrier_source_lines": [l.get("carrier_source_lines") for l in lines],
              "citations": R(6, "M2.citations")}
    # FRAME IMPFIX13: section 3 lists the required items; where a list was given and it is empty, no authority can be bound to one
    if isinstance((inputs.get("M2") or {}).get("required_lines"), (list, tuple)) and not sec[3]["required_lines"] \
            and not any(g.get("lines") for g in (sec[3].get("required_lines_by_structure") or ())):
        sec[6]["no_required_items"] = True

    # 7 — Attachments (renders the confirmed Page 3 manifest; fixed labels only, NO pricing, no material list)
    atts = R(7, "P3.attachments") or []
    sec[7] = {"included": [a["label"] for a in atts if a.get("included")],
              "non_roof_ack": R(7, "P3.non_roof_ack")}

    return {"gated": gate_reason is not None, "gate_reason": gate_reason,
            "sections": sec, "reads": R.log, "review_queue": review_queue}

# dollar keys that must never leak outside §2
DOLLAR_KEYS = {"reference_totals", "roof_section_total_RCV", "estimate_total", "rcv", "acv",
               "price", "total", "deductible", "$"}

def section_violations(reads, section):
    return [p for (s, p) in reads if s == section and not _allowed(p, ALLOW[section])]

