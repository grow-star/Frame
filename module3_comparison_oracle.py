#!/usr/bin/env python3
"""
MODULE 3 — COMPARISON BUILDER + FROZEN YAGER COMPARISON ORACLE  (item 4)
=======================================================================
First place the WHOLE comparison runs against a known-good expected result.
Builds `scope_comparison` from the required side (Module 2 seed, keyed/normalized
by Module 3 §2.4) and a frozen carrier `carrier_scope_summary`, then asserts the
6-state assignment, the hybrid tolerance, the signed difference, and the §2.7
precondition.

SCOPE / HONESTY (read this):
  The required side is the FROZEN Module 2 SEED (facet D), keyed by the same
  Module 3 normalization proven in item 3. The carrier side is a FROZEN fixture
  built on the YAGER / State Farm identity but with quantities deliberately
  SEED-ALIGNED to facet D's area — i.e. the §2.7 shared-physical-area precondition
  is satisfied by construction — and crafted to fire each of the 6 states + both
  tolerance bases. It is NOT the raw whole-roof Yager statement (1.55 SQ shakes,
  154.77 LF valley); a whole-roof Yager comparison needs the full 20-side Module 2,
  which is still gated on the Module 2 grow. This oracle proves the BUILDER; it
  grows into the real whole-roof Yager comparison when Module 2 grows.

  Proves the comparison LOGIC (deterministic). Does NOT run the LLM parser or
  Module 1/2 (imported/frozen). No F9, no Authority, no policy/coverage.

FRAME ARC-04a: THE ORACLE'S FIXTURES AND SELF-TESTS LEFT deploy/. The frozen seed facet D (`_D`, `_required()`),
YAGER_CARRIER, EXPECTED, the five self-tests and the `__main__` entry moved byte-for-byte to
verification/module3_comparison_oracle_seed.py (run by verification/module3_comparison_oracle_seed_regression.py).
This module now holds the comparison BUILDER only — the production code page 3 boots — unchanged. With the seed
gone it no longer imports the scope contract or the roof-system registry: it never scopes anything itself.
"""

from module3_keying import key_and_normalize
from shared_category_registry import REGISTRY_SET
from shared_category_registry import field_category_ids   # FRAME v104e: bridge 4 RETIRED here — membership, no package picked
from operation_dimension import (
    apply_operation_overlay,
    carrier_operation_for_category,
    required_operation_for_category,
    default_required_operation,
    operation_delta,
    operations_comparable,
    R_AND_R, REPLACE, UNKNOWN_OP,
)

# v72 DEFECT 2 — the required ACTIVITY CODE depends on REPAIR vs REPLACEMENT (Joseph, binding):
#   REPAIR       -> every component is R&R.
#   REPLACEMENT  -> the shakes are R&R; most other components are REPLACE (the carrier's position is
#                   they come off with the shakes anyway).
# EXCEPT the items below, which are ALWAYS R&R in BOTH contexts. This list is NOT exhaustive — Joseph:
# "the examples I provided are the common ones carriers typically agree on." It is a single named
# constant precisely so the next item is a ONE-LINE addition, never a scattered conditional.
ALWAYS_R_AND_R = frozenset({
    "CHIMNEY_FLASH",   # chimney flashings
    "VENT_CAP",        # rain caps / rain cap & collars
    "POWER_VENT",      # power vent covers
    # add the next carrier-agreed always-R&R category id here — one line.
})


# FRAME v104e: bridge 4 RETIRED in _required_op_ctx — "non-shake" is "not ANY registered system's field covering"
# (field_category_ids(), no package picked), the same membership operation_dimension.default_required_operation asks;
# on a mixed roof every covering stays R_AND_R on a full replacement. (Outside the function: its source is compared
# semantically to v97.1's by two_facet_operation_regression.)
def _required_op_ctx(category_id, required_operations, is_replacement):
    """Context-aware required operation. A Page-3 assertion still wins; then the ALWAYS_R_AND_R
    exception; then the §2.1 default, promoted to REPLACE for non-shake components on a full
    replacement. operation_dimension is untouched — the context is layered on here at comparison
    time, exactly like required_operations."""
    if required_operations and category_id in required_operations:
        return required_operations[category_id]
    if category_id in ALWAYS_R_AND_R:
        return R_AND_R
    base = default_required_operation(category_id)
    if is_replacement and base == R_AND_R and category_id not in field_category_ids():
        return REPLACE
    return base

# §2.5 tolerance floors (continuous units); EA is exact-only
FLOORS = {"SQ": 0.10, "LF": 0.50, "SF": 5.0, "HR": 0.25}

def classify(required, approved, unit):
    """§2.5 -> (state, tolerance_basis, signed_diff). signed_diff = required - approved."""
    signed = round(required - approved, 4)
    if unit == "EA":
        return ("MATCHED", "EXACT_EA", signed) if required == approved \
               else ("QUANTITY_DIFFERENCE", "EXACT_EA", signed)
    diff = abs(required - approved)
    rel = diff / required if required else float("inf")
    if rel <= 0.02:
        return "MATCHED", "RELATIVE_2PCT", signed          # measurement noise
    if diff <= FLOORS[unit]:
        return "MATCHED", "ABSOLUTE_FLOOR", signed         # tiny-quantity noise
    return "QUANTITY_DIFFERENCE", "OUTSIDE_TOLERANCE", signed  # real difference (waste NOT absorbed)

# RIDGE_CAPS + HIP_CAPS are folded into the combined key (§2.4.3); compared as RIDGE_HIP_CAP
_FOLD = {"RIDGE_CAPS", "HIP_CAPS"}
# v71 DEFECT 1: the required side folds ridge+hip into the combined RIDGE_HIP_CAP key, but a carrier
# writes them as RIDGE_CAPS and/or HIP_CAPS (overwhelmingly ONE "Hip / Ridge cap" line -> RIDGE_CAPS).
# The combined required must be reconciled against the SUM of whichever of those the carrier carries,
# so a single combined carrier line AND a split ridge/hip pair both meet the combined requirement
# instead of printing a false "not present" beside a stranded acknowledgement.
_CARRIER_FOLD = {"RIDGE_HIP_CAP": ("RIDGE_CAPS", "HIP_CAPS")}
# FRAME WS03j (Director v2.425 B5): a carrier can also enter the cap as ONE combined line (category RIDGE_HIP_CAP — Page 3's
# "Ridge/hip cap" row). That line IS the combined requirement's counterpart: it is compared with it once, never read as
# absent while the same line is also printed as an acknowledgement. When a carrier lists BOTH a combined line and separate
# ridge / hip lines, they may cover the same run twice; this candidate keeps every carrier row as read and flags the possible
# overlap for review — no summation, no double credit, no agreement (no overlap policy is inferred).
_CARRIER_COMBINED_ID = {"RIDGE_HIP_CAP": "RIDGE_HIP_CAP"}

# FRAME RB2: categories whose carrier lines in unlike units are all listed, so the entry order never picks the unit compared.
_UNLIKE_UNIT_LISTED = frozenset({"STARTER", "RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP"})


def _entry_operations(entry):
    """FRAME RB2: [(operation, quantity)] when the carrier entry holds MORE THAN ONE operation, else []."""
    ops = entry.get("operations") or []
    return [(o["op"], o["qty"]) for o in ops] if len(ops) > 1 else []


def _entry_rows(entry, carrier_op):
    """FRAME RB2: every (operation, quantity, unit) of a carrier entry, its lines in another unit included."""
    rows = ([(op, q, entry["unit"]) for op, q in (_entry_operations(entry) or [(carrier_op or UNKNOWN_OP, entry["qty"])])]
            + [(o["op"], o["qty"], o["unit"]) for o in entry.get("other_unit_operations") or []])
    return sorted(rows, key=lambda r: (str(r[2]), str(r[0]), float(r[1])))       # never the order of entry


def _listed(rows):
    return [{"operation": op, "quantity": q, "unit": u} for op, q, u in rows]


def _exclusion_facts(entry):
    """FRAME MB-01d INT2: the carrier's own reason / wording for an excluded line, exactly as provided. A manual entry need not
    carry them; absent (or blank) is None - the report then says none was recorded. Nothing is invented."""
    def _v(k):
        v = entry.get(k) if isinstance(entry, dict) else None
        return v if isinstance(v, str) and v.strip() else None
    return {"exclusion_reason": _v("reason"), "exclusion_source_text": _v("source_text"),
            "exclusions": _exclusion_list(entry)}                  # FRAME MB-01d INT3: every exclusion, each on its own


def required_operation_basis(rqty, runit, req_op, rows, basis_ops=None):
    """FRAME MB-01d INT2: the ONE comparable basis for a split. Only carrier quantity at the required operation (or, where an
    established rule names them, the operations it treats as that work: basis_ops) in the required unit is compared with the
    required quantity, with the established tolerance (classify). Quantities at other operations are listed, never netted
    against the requirement. None when the required operation is not established or no carrier quantity is at it."""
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
    """FRAME MB-01d INT3: every explicit exclusion of a carrier entry on its own (quantity, unit, operation, the carrier's own
    reason / wording when given, and whether a user note exists - never its text). A parser entry gives its one reason / text."""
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
    """FRAME MB-01d INT3: the carrier quantity on lines EXPLICITLY at the required operation and in the required unit, stated
    beside the required quantity and qualified - no state, no difference - because other work on the same item (an unconfirmed
    Remove / Install, or the same operation in another unit) could bear on it. None when there is no such line."""
    if req_op is None:
        return None
    q = [float(r["quantity"]) for r in rows if r.get("operation") == req_op and r.get("unit") == runit]
    if not q:
        return None
    return {"operation": req_op, "approved_quantity": round(sum(q), 4), "unit": runit, "required_quantity": rqty, "qualified": True}


def _compare_entry(line, entry, rqty, runit, req_op, carrier_op):
    """FRAME RB2: THE one reading of a carrier entry against a required quantity (single, generic-label and ridge / hip rows).
    Several operations are each listed with their own quantity: no first-row total, no sum of unlike operations. A split is
    called different (operation_match False) only when the required and every carrier operation are established; otherwise
    operation_match is None: the work is not compared.
    FRAME MB-01d INT3: every source line as entered travels with the row (entered_lines). Lines in another unit are listed for
    every category; a number is compared only for an independently attributable same-unit, same-operation quantity. A single
    carrier operation that differs from the required one is not given a quantity difference."""
    ops, unit = _entry_operations(entry), entry["unit"]
    el = [dict(x) for x in entry.get("entered_lines") or ()]
    if el:
        line["entered_lines"] = el
    at = entry.get("activity_totals") or {}
    if at:                                                 # FRAME OPFIX1: the source activities travel with the row
        line["activity_totals"] = dict(at)
    inferred = bool(entry.get("inferred_partition"))
    if entry.get("other_unit_operations"):
        # FRAME MB-01d INT3 (F3 / F4): every unit is listed (all categories, not only starter / caps); the unit entered first never
        # decides. The required-unit lines are compared only when every other line is an established, DIFFERENT operation, so
        # nothing in another unit can be the same work; otherwise the item is listed with an explicit, qualified basis.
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
            # FRAME MB-01d INT1: every unit is listed in approved_operations; no single quantity / unit stands for the entry
            line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None,
                        approved_unit=None, approved_operations=_listed(rows_all))
            apply_operation_overlay(line, req_op, None)
            _eb = _explicit_basis(rqty, runit, req_op, line["approved_operations"])
            if _eb is not None:
                line["explicit_basis"] = _eb
    elif unit != runit:                                    # §2.4.4 no hidden conversion
        line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None if ops else entry["qty"],
                    approved_unit=unit)
        if ops:
            line["approved_operations"] = _listed(_entry_rows(entry, carrier_op))
        apply_operation_overlay(line, req_op, None if ops else carrier_op)
    elif at and not at["comparable"] and not ops and not operations_comparable(req_op, carrier_op):
        # FRAME OPFIX2: one source activity with no established like comparison to this requirement (a removal, installation labor, an
        # activity the record does not establish). Listed, not compared: no match, difference or shortfall is taken from its quantity.
        line.update(state="OPERATION_SPLIT", required_operation=req_op, operation_match=None,
                    approved_operations=_listed([(carrier_op or UNKNOWN_OP, entry["qty"], runit)]))
    elif ops:
        # v75: the required quantity ONCE and EACH carrier operation with its own quantity, never a combined total.
        # FRAME MB-01d INT2: an unequal Remove / Install pair read as Detach & Reset plus a leftover is an inference, not what
        # the carrier wrote. Its operations are listed for audit, the sides as entered are kept, and the work is not compared:
        # no reuse, equivalence, difference or agreement follows from it.
        compared = (not inferred) and all(operations_comparable(req_op, op) for op, _q in ops)
        rows = _listed((op, q, runit) for op, q in ops)
        for row in rows:
            if compared and row["operation"] != req_op:
                row["operation_delta"] = operation_delta(req_op, row["operation"])
        line.update(state="OPERATION_SPLIT", required_operation=req_op, approved_operations=rows,
                    operation_match=(False if compared else None))
        if inferred:
            line.update(operation_inferred=True, entered_sides=[dict(x) for x in entry.get("entered_sides") or ()])
            # FRAME MB-01d INT3 (F1 / F8): an explicit line beside the unconfirmed pair is the carrier's own statement - shown as
            # entered, never called inferred, and stated beside the required quantity only as a qualified explicit basis.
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
        # The engine-authored R&R pair note (authored once in manual_carrier_entry via the shared consolidate_RR rule).
        if entry.get("rr_pair"):
            line["carrier_pair_note"] = entry.get("pair_note")
        apply_operation_overlay(line, req_op, carrier_op)
        if line.get("state") == "QUANTITY_DIFFERENCE" and line.get("operation_match") is False:
            # FRAME MB-01d INT3 (F4): one established carrier operation that differs from the required one (Detach & Reset
            # against Remove & Replace) is not the same work, so its quantity gives no difference. The quantity result is kept
            # for a caller that later finds the required operation unresolved (comparison_caller._surface_unresolved).
            line["quantity_state"] = {"state": st, "tolerance_basis": basis, "required_scope_difference": diff}
            line.update(state="OPERATION_DIFFERENCE", required_scope_difference=None)


def build_comparison(required, carrier, required_operations=None, is_replacement=False):
    """required: keyed M2 entries (item 3). carrier: frozen carrier_scope_summary or None.

    required_operations (ADDITIVE, Operation Dimension §2/§3): optional per-category mapping
    {category_id -> canonical operation} supplied by Page 3. When omitted, §2.1 defaults apply
    (e.g. the field covering -> R_AND_R). Module 2 is NOT modified — the required operation is
    layered on here, at comparison time. Backward compatible: existing 2-arg callers get the
    defaults, and no line moves to OPERATION_DIFFERENCE unless BOTH operations are known and
    differ, so every pre-existing MATCHED case is preserved.
    """
    # FRAME v104e: bridge 4 RETIRED here. The site only asks "is this category a field covering?" — answered for
    # every registered system at once, no package picked. The dual's figures are already per system in `required`
    # (key_and_normalize, v104d); the map is NOT re-keyed by system (_aggregate_lines owns that rule).
    _fids = field_category_ids()
    if carrier is None:                                    # §2.7 optional-statement path
        return {"mode": "REQUIRED_SCOPE_ONLY", "comparison_precondition": None,
                "lines": [], "required_only": [k for k in required if k not in _FOLD]}

    approved, excluded, unmapped = carrier["approved"], carrier["excluded"], carrier["unmapped"]
    lines, matched = [], set()
    excl_used = set()                                      # FRAME MB-01d INT3: every explicit exclusion is stated somewhere

    for rkey, rent in required.items():
        if rkey in _FOLD:                                  # folded into combined; not a standalone line
            continue
        cat = "RIDGE_HIP_CAP" if rkey == "RIDGE_HIP_CAP__combined" else rkey
        runit, rqty = rent["comparison_unit"], rent["comparison_quantity"]
        line = {"category_id": cat, "required_quantity": rqty, "required_unit": runit}
        if cat in _fids:                       # dual value (§2.4.2)
            line["supporting_quantity"] = rent.get("supporting_quantity")
            line["supporting_unit"] = "EA"

        # v77 DEFECT 5 (Joseph, binding): a category the user gave DISTINCT LABELS to on page 2 (a
        # user-placed, user-labelled appurtenance, e.g. "6\" pipe jack") splits into per-label rows.
        #   - The GENERIC portion compares against the carrier's generic line (rule 4) — on the real
        #     estimate the carrier wrote one "R&R Flashing - pipe jack" line, which matches the generic
        #     "Pipe-jack flashing" required row exactly.
        #   - Each USER-LABELLED row is its OWN required row with NO carrier counterpart, because the
        #     carrier did not scope it. That is the argument the row exists to make.
        # The carrier's 4 EA is NOT spread across both rows; the generic row matches and the labelled
        # row carries its own quantity. A carrier line that itself carries a distinguishing label (a
        # "lead pipe jack") would match a required row of the same label where one exists (via `approved`
        # keyed by that label); with no such carrier label today, it falls to the generic row.
        # Categories with no user labels take the existing single-line path, so every prior report is
        # byte-identical.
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
                    if cat in excluded:                    # FRAME MB-01d INT3: an exclusion beside the approval, on its own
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
                # A carrier line whose OWN label matches this user label would compare here; none does
                # on the generic estimate, so the row shows no carrier counterpart (rule 4).
                uline = {"category_id": cat, "label": L["label"],
                         "required_quantity": L["qty"], "required_unit": L["unit"],
                         "state": "MISSING_FROM_CARRIER", "row_citation": L.get("citation")}
                apply_operation_overlay(uline, _required_op_ctx(cat, required_operations, is_replacement), None)
                lines.append(uline)
            continue

        # v71 DEFECT 1: a COMBINED required key (RIDGE_HIP_CAP) is reconciled against the SUM of the
        # carrier ids it folds (RIDGE_CAPS + HIP_CAPS), whichever the carrier actually carries — one
        # combined line or a split pair. Both carrier ids are marked matched so neither strands as an
        # ACKNOWLEDGED_ONLY line, and the combined requirement gets a single real comparison row.
        combine_ids = _CARRIER_FOLD.get(cat)
        if combine_ids is not None:
            present = [cid for cid in combine_ids if cid in approved]
            _comb = _CARRIER_COMBINED_ID.get(cat)
            # FRAME MB-01d INT3 (F6): explicit exclusions of the combined item or of the ridge / hip lines it folds
            _xids = [cid for cid in dict.fromkeys(([_comb] if _comb else []) + list(combine_ids)) if cid in excluded]
            excl_used.update(_xids)
            _xl = [dict(x, category_id=cid) for cid in _xids for x in _exclusion_list(excluded[cid])]
            if _comb is not None and _comb in approved and present:
                # FRAME WS03j (B5): a combined carrier line AND separate ridge / hip lines — a possible overlap, kept for review
                for cid in [_comb] + present:
                    matched.add(cid)
                line.update(state="UNMAPPED_REVIEW", note="possible_cap_overlap", approved_quantity=None, approved_unit=None,
                            carrier_cap_rows=[{"category_id": cid, "quantity": q, "unit": u}
                                              for cid in sorted([_comb] + present)          # FRAME RB2: every row, every operation
                                              for _op, q, u in _entry_rows(approved[cid], None)])
                apply_operation_overlay(line, _required_op_ctx(cat, required_operations, is_replacement), None)
                if _xl:
                    line["carrier_exclusions"] = _xl
                lines.append(line)
                continue
            if _comb is not None and _comb in approved:
                present = [_comb]                                 # FRAME WS03j (B5): the combined line is the counterpart
            if present:
                for cid in present:
                    matched.add(cid)
                # FRAME RB2: every ridge / hip line keeps its own operation. Quantities add only within ONE operation and ONE
                # unit; the grouping is sorted, so the entry order never changes the row.
                req_op = _required_op_ctx(cat, required_operations, is_replacement)
                groups = {}
                for cid in present:
                    for op, q, u in _entry_rows(approved[cid], carrier_operation_for_category(carrier, cid)):
                        groups[(op, u)] = round(groups.get((op, u), 0.0) + float(q), 4)
                aunits = sorted({u for _op, u in groups})
                if len(aunits) > 1:                        # §2.4.4: unlike units are listed, never added
                    line.update(state="UNMAPPED_REVIEW", note="unit_mismatch", approved_quantity=None, approved_unit=None,
                                approved_operations=_listed((op, groups[(op, u)], u) for op, u in sorted(groups)))
                    apply_operation_overlay(line, req_op, None)
                    _el = [dict(x, category_id=cid) for cid in present for x in approved[cid].get("entered_lines") or ()]
                    if _el:                                # FRAME MB-01d INT4: each line keeps its category, unit and activity
                        line["entered_lines"] = _el
                else:
                    ops = [{"op": op, "qty": groups[(op, u)]} for op, u in sorted(groups)]
                    pair = next((approved[cid] for cid in present if approved[cid].get("rr_pair")), {})
                    _inf = [approved[cid] for cid in present if approved[cid].get("inferred_partition")]   # FRAME MB-01d INT2
                    _compare_entry(line, {"unit": aunits[0], "qty": ops[0]["qty"], "operations": ops,
                                          "rr_pair": pair.get("rr_pair"), "pair_note": pair.get("pair_note"),
                                          "inferred_partition": bool(_inf),
                                          "entered_lines": [dict(x, category_id=cid) for cid in present
                                                            for x in approved[cid].get("entered_lines") or ()],   # FRAME MB-01d INT3
                                          "entered_sides": [dict(x, category_id=cid) for cid in present
                                                            if approved[cid].get("inferred_partition")
                                                            for x in approved[cid].get("entered_sides") or ()]},
                                   rqty, runit, req_op, ops[0]["op"])
                    if len(present) > 1 and aunits[0] == runit:
                        line["combined_carrier_from"] = present   # carrier split ridge/hip into two
                if _xl:
                    line["carrier_exclusions"] = _xl
            elif _xids:                                    # FRAME MB-01d INT3: the cap is excluded, not absent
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
            _compare_entry(line, approved[cat], rqty, runit,   # FRAME RB2: the one reading every row uses (operations included)
                           _required_op_ctx(cat, required_operations, is_replacement),
                           carrier_operation_for_category(carrier, cat))
            if cat in excluded:                            # FRAME MB-01d INT3 (F6b): an exclusion beside the approval
                excl_used.add(cat)
                line["carrier_exclusions"] = _exclusion_list(excluded[cat])
            lines.append(line)
            continue
        elif cat in excluded:                              # §2.2 neutral factual surfacing
            excl_used.add(cat)
            line.update(state="MISSING_FROM_CARRIER_EXCLUDED",
                        **_exclusion_facts(excluded[cat]))
        else:
            line.update(state="MISSING_FROM_CARRIER")
        # ADDITIVE operation overlay (§3.2–§3.5): attach op attributes; rescue a would-be
        # MATCHED line to OPERATION_DIFFERENCE only when both ops are known and differ.
        apply_operation_overlay(
            line,
            _required_op_ctx(cat, required_operations, is_replacement),
            carrier_operation_for_category(carrier, cat),
        )
        lines.append(line)

    # FRAME MB-01d INT3 (F6c): an explicit exclusion with no requirement here is listed as such - never absent, approved or a
    # deficit, and never folded into another item. Sorted, so its place never depends on the order of entry.
    for cat in sorted(c for c in excluded if c not in excl_used):
        _f = _exclusion_facts(excluded[cat])
        lines.append({"category_id": cat, "state": "CARRIER_EXCLUDED_UNREQUIRED", "exclusion_reason": _f["exclusion_reason"],
                      "exclusion_source_text": _f["exclusion_source_text"], "exclusions": _f["exclusions"]})

    for cat, a in approved.items():                        # carrier-only -> acknowledgement
        if cat not in matched:
            ack = {"category_id": cat, "state": "ACKNOWLEDGED_ONLY",
                   "approved_quantity": a["qty"], "approved_unit": a["unit"]}
            if _entry_operations(a) or (a.get("other_unit_operations") and cat in _UNLIKE_UNIT_LISTED):   # FRAME RB2: each operation's quantity, no first-row total
                ack.update(approved_quantity=None, approved_operations=_listed(
                    _entry_rows(a, carrier_operation_for_category(carrier, cat))))
            # carrier-only line: no required operation to compare (§3.4 unchanged); attach the
            # carrier operation as supporting detail. Never rescues (state stays ACKNOWLEDGED_ONLY).
            apply_operation_overlay(ack, None, carrier_operation_for_category(carrier, cat))
            lines.append(ack)

    unresolved = [{"description": d, "state": "UNMAPPED_REVIEW"} for d in unmapped]
    return {"mode": "COMPARISON", "comparison_precondition": "SHARED_AREA_ASSERTED_BY_UPLOAD",
            "lines": lines, "unresolved": unresolved}


if __name__ == "__main__":
    # FRAME ARC-04a: the oracle's self-tests and their `__main__` entry MOVED, byte-for-byte, to
    # verification/module3_comparison_oracle_seed.py (they held 28 shipped material-term sites); the suite runs them through
    # verification/module3_comparison_oracle_seed_regression.py. Running this module no longer runs them; it says where
    # they went and exits non-zero rather than passing silently.
    print("deploy/module3_comparison_oracle.py: the Yager oracle self-tests moved to "
          "verification/module3_comparison_oracle_seed.py (FRAME ARC-04a); the suite runs them via "
          "module3_comparison_oracle_seed_regression.py.")
    raise SystemExit(2)
