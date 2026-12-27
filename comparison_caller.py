#!/usr/bin/env python3
"""Production caller for Module 3 scope comparison.

Confluence only: required scope is normalized by the production keying function;
carrier scope is the deterministic Carrier Parser Part-B summary; the frozen
comparison oracle assigns the 6-state result. No comparison logic is reimplemented here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence

from module3_keying import dual_field_ids, key_and_normalize
from module3_keying import FIELD_BASIS_AFFECTED_AREA_DUAL, FIELD_BASIS_PHYSICAL_LINES   # FRAME MB01d-K9 r1e: the one basis
from module3_comparison_oracle import build_comparison, classify
# The ONE authority for narrowing a carrier keyed view to a single structure — the same function
# manual_carrier_entry itself uses when it restricts to one structure, so a per-structure carrier side
# built here is byte-identical in shape and semantics to the single-structure path.
from manual_carrier_entry import _restrict_to_structure
# FRAME IMPFIX1 / IMPFIX2: the ONE home of the building-assignment rules (Owner decisions 1-3).
from manual_carrier_entry import (building_assignment_problems, building_labels, buildings_outside_scope, carrier_lines_to_compare,
                                  carrier_summary_for_building, carrier_summary_on_one_building, comparison_holds, confirmed_evidence,
                                  held_evidence, outside_structure_names, field_work, shake_acknowledged_in_scope,
                                  exact_total, _settled_line, _CAP_FAMILY, ACTIVITY_CATEGORIES, _NO_COMPONENT, FIELD_REMOVAL_CATEGORY, REUSE_REVIEW, UNNAMED_BUILDING)
from shared_category_registry import field_category_ids, system_for_field_category   # FRAME v104e: bridge 4 RETIRED at _surface_mixed_scope — no package picked
# FRAME AP-04b r1b (C1): the size-aware re-expression of the ONE PIPE_JACK_FLASH row, after the unchanged oracle.
import pipe_jack_size_verification as _pjsv
from operation_dimension import UNKNOWN_OP       # FRAME IMPFIX15


def _surface_pipe_jack(comparison, required, carrier_view, evidence, is_replacement=False):
    """FRAME AP-04b r1b: a required 6 in / 8 in jack is never closed by a category count. Runs after build_comparison,
    exactly where _surface_unresolved / _surface_mixed_scope run; inert unless the required side holds a sized jack.
    FRAME AP-04b r1c: each carrier EA is counted once (C2), and a pipe-jack row agrees only when the carrier line
    states a replacement (C3; the owner's AP-04b record: a repaired jack is replaced). The operation is read from each
    carrier row (pipe_jack_size_verification.row_operation), so every view — single, per building, pooled — reads the
    same. A claim with no sized jack gets only the operation reading, on its one aggregate row, and only when that row
    would otherwise state agreement or a bare quantity difference without a replacement behind it."""
    required_op = "REPLACE" if is_replacement else "R_AND_R"       # the claim-level code _required_op_ctx promotes to
    entry = (required or {}).get(_pjsv.PJF)
    # FRAME MB-01d INT4 (X11 / W08): the oracle states the carrier's explicit pipe-jack exclusions on its ONE pipe-jack row. When the
    # size step re-expresses that row per size, the exclusions are not assigned to a size: they are kept once, at the category
    # level, on the size rows that replace it (stated on the first, referred to on the rest). No allocation changes.
    _pre = [l for l in ((comparison or {}).get("lines") or []) if isinstance(l, dict) and l.get("category_id") == _pjsv.PJF
            and "label" not in l] if isinstance(comparison, dict) else []
    _xl = []
    for l in _pre:
        _xl += list((l.get("exclusions") if l.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else l.get("carrier_exclusions")) or [])
    # FRAME IMPFIX23 (Owner decision, v2.530): a line whose activity nobody stated, chose or entered supports no work comparison. With no sized jack
    # the oracle's own row stands: its quantity is compared, its work is not.
    if isinstance(carrier_view, Mapping) and carrier_view.get("approved_lines"):
        carrier_view = dict(carrier_view, approved_lines=[_settled_line(l) for l in carrier_view["approved_lines"]])
    _recs = _pjsv._records_for_view(carrier_view, evidence) or ()
    _open = bool(_recs) and all(_pjsv._unit_of(r) == "EA" for r in _recs) and any(_pjsv.row_operation(r) == UNKNOWN_OP for r in _recs)
    if _open and not _pjsv.is_relevant(entry):
        out = comparison
    elif _pjsv.is_relevant(entry):
        out = _pjsv.surface_pipe_jack_sizes(comparison, entry, carrier_view, evidence, required_op=required_op)
    else:
        out = _pjsv.pipe_jack_operation_truth(comparison, carrier_view, evidence, required_op=required_op)
    if _xl and isinstance(out, dict):
        _now = [l for l in (out.get("lines") or []) if isinstance(l, dict) and l.get("category_id") == _pjsv.PJF]
        if _now and not any(l is p for p in _pre for l in _now):          # the one row was re-expressed per size
            for i, l in enumerate(_now):
                l["category_exclusions"] = [dict(x) for x in _xl]
                l["category_exclusion_first"] = (i == 0)
                l["category_exclusion_rows"] = len(_now)
    return _state_pipe_jack_work(out, carrier_view, evidence, required_op)


def _state_pipe_jack_work(comparison, carrier_view, evidence, required_op):
    """FRAME RB2: record the pipe-jack work comparison the step above already made. It leaves an aggregate row untouched when
    the carrier lines state a replacement (the AP-04b rule); that row now says so (operation_match True) instead of reading as
    not compared. A sized split whose operations are all established is a stated difference. No new rule, no quantity."""
    from operation_dimension import CANONICAL_OPS, R_AND_R
    if not isinstance(comparison, dict):
        return comparison
    rows = [l for l in (comparison.get("lines") or []) if isinstance(l, dict) and l.get("category_id") == _pjsv.PJF]
    for l in rows:
        if isinstance(l.get("pipe_jack_size"), dict) and l.get("state") == "OPERATION_SPLIT" and "operation_match" not in l:
            ops = {o.get("operation") for o in (l.get("approved_operations") or [])}
            l["operation_match"] = False if ops and ops <= CANONICAL_OPS else None
            if l["operation_match"] is False:            # FRAME MB-01d INT2: the one comparable basis (AP-04b C3: replacement ops)
                from module3_comparison_oracle import required_operation_basis
                _b = required_operation_basis(l.get("required_quantity"), l.get("required_unit") or "EA",
                                              l.get("required_operation"), l.get("approved_operations") or [],
                                              basis_ops=_pjsv.REPLACEMENT_OPS)
                if _b is not None:
                    l["required_operation_comparison"] = _b
    agg = [l for l in rows if "label" not in l and not isinstance(l.get("pipe_jack_size"), dict)
           and l.get("state") in ("MATCHED", "QUANTITY_DIFFERENCE") and l.get("operation_match") is None]
    recs = [r for r in (_pjsv._records_for_view(carrier_view, evidence) or ()) if _pjsv._unit_of(r) == "EA"]
    if len(agg) == 1 and recs:
        ops = {_pjsv.row_operation(r) for r in recs}
        if UNKNOWN_OP in ops:                             # FRAME IMPFIX23: one stated line does not confirm the others
            return comparison
        op = ops.pop() if len(ops) == 1 else R_AND_R      # a removal beside its replacement (the step above accepted it)
        if op in _pjsv.REPLACEMENT_OPS:
            _pjsv._set_operation(agg[0], required_op, op)
    return comparison


# ======================================================================================================================
# FRAME AP-04b r2 — THE RAIN-CAP COMPARISON BOUNDARY (the one focused helper; kept in this module so the bridge's module
# list is unchanged)
#
# Owner architecture authorization, 2026-11-20.
#
# THE RULE. The vent-pipe rain cap (RAIN_CAP) and the rain cap with its collar (RAIN_CAP_COLLAR) are physical, platform-
# neutral required items. Estimating programs write them differently: one lists the cap, or the cap and collar together,
# beside the pipe jack; another writes the collar inside the pipe-jack line and the cap on its own. Until a verified
# cross-platform translation exists (ARC-08), a category count can prove neither that the carrier paid for the cap nor
# that it did not. So, in every comparison view (one building, each building, the pooled view):
#   * a cap-family row is NEVER MATCHED and never listed as an agreement (a carrier-only cap line is not "we agree");
#   * it is NEVER MISSING_FROM_CARRIER because the carrier bundled it differently;
#   * RAIN_CAP and RAIN_CAP_COLLAR stay two rows (never pooled into one, never into VENT_CAP, FLUE_CAP or the jack);
#   * each becomes ONE explicit non-agreement state, RAIN_CAP_NOT_COMPARED, carrying the facts the report states in
#     finished words: the required items in their own words and units, the carrier quantity the comparison read for the
#     same category in its own unit (or that there is none), an explicit carrier exclusion if the estimate marks one,
#     and what the OTHER cap-family category holds, so a split bundle is described rather than called an omission.
#
# WHAT THIS STEP IS NOT. It is not a comparison engine: module3_comparison_oracle.build_comparison is unchanged and still
# builds every row; this post-oracle step (comparison_caller, beside pipe_jack_size_verification) only re-expresses the
# two cap-family rows. It infers no platform, reads no price-list field, maps no estimating code, matches no size, and
# touches no other category. A comparison with no cap-family row is returned untouched (byte-identical).

RAIN_CAP_STATE = "RAIN_CAP_NOT_COMPARED"
RAIN_CAP_FAMILY = ("RAIN_CAP", "RAIN_CAP_COLLAR")       # declared in two_tier_registry_regression's collections
_RC_OTHER = {RAIN_CAP_FAMILY[0]: RAIN_CAP_FAMILY[1], RAIN_CAP_FAMILY[1]: RAIN_CAP_FAMILY[0]}


def _rc_required_items(required_lines: Iterable[Any], category_id: str):
    """The required lines of one cap-family category, each in its own words and unit: [[item, qty, unit], ...]."""
    out = []
    for ln in required_lines or ():
        get = ln.get if isinstance(ln, Mapping) else (lambda k, _l=ln: getattr(_l, k, None))
        if get("category_id") != category_id:
            continue
        try:
            q = round(float(get("qty")), 4)
        except (TypeError, ValueError):
            q = None
        out.append([str(get("item") or category_id), q, str(get("unit") or "EA")])
    return out


def _rc_carrier_read(row: Mapping[str, Any]):
    """(quantity, unit) the comparison read on the carrier side for this row's category, or (None, None) when the
    carrier side holds no line for it. Several operations are summed only when they share one unit. FRAME IMPFIX17: a removal beside other
    work is never added to it; the row lists it on its own (_relate_field_work)."""
    if row.get("activity_totals"):       # FRAME OPFIX2: several or unestablished activities; no one figure stands for them. The row
        return None, None                # lists each one (activity_totals), so its note never says that no line exists.
    q, u = row.get("approved_quantity"), row.get("approved_unit")
    if q is not None:
        return q, (u or None)
    ops = [o for o in (row.get("approved_operations") or []) if isinstance(o, Mapping)]
    # FRAME IMPFIX23: a line only read as a removal is not in that figure either, although its activity is not established
    gone = [(float(x.get("qty") or 0), x.get("unit")) for x in row.get("entered_lines") or () if x.get("op") == UNKNOWN_OP and x.get("reading") in ("REMOVE", "TEAR_OFF")]
    kept = []
    for o in ops:
        amount = (float(o.get("quantity") or 0), o.get("unit"))
        if o.get("operation") == UNKNOWN_OP and amount in gone:
            gone.remove(amount)
        elif o.get("operation") not in ("REMOVE", "TEAR_OFF"):
            kept.append(o)
    ops = kept or ops
    units = {str(o.get("unit") or "") for o in ops}
    if ops and len(units) == 1:
        try:
            return round(sum(float(o.get("quantity") or 0.0) for o in ops), 4), next(iter(units)) or None
        except (TypeError, ValueError):
            return None, None
    return None, None


def _surface_rain_caps(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any]):
    """Re-express every RAIN_CAP / RAIN_CAP_COLLAR row of ONE comparison view as RAIN_CAP_NOT_COMPARED. Mutates and
    returns `comparison`; inert (the same object, untouched) when it holds no cap-family row."""
    if not isinstance(comparison, dict):
        return comparison
    lines = comparison.get("lines") or []
    family = [ln for ln in lines if isinstance(ln, dict) and ln.get("category_id") in RAIN_CAP_FAMILY]
    if not family:
        return comparison
    req = {c: _rc_required_items(required_lines, c) for c in RAIN_CAP_FAMILY}
    carrier = {}
    for ln in family:
        carrier[ln["category_id"]] = _rc_carrier_read(ln)
    for ln in family:
        cat = ln["category_id"]
        other = _RC_OTHER[cat]
        cq, cu = carrier.get(cat, (None, None))
        oq, ou = carrier.get(other, (None, None))
        info = {
            "category_id": cat,
            "required_items": req[cat],
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
            "other_category": other,
            "other_required_items": req[other],
            "other_carrier_quantity": oq, "other_carrier_unit": ou,
        }
        items = req[cat]
        ln["state"] = RAIN_CAP_STATE
        ln["rain_cap"] = info
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        if items and len({i[0] for i in items}) == 1:
            ln["label"] = items[0][0]                 # one size: the line's own words (e.g. "Rain cap – 5 in")
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["operation_match"] = None                  # no operation is compared for a cap-family row
    return comparison


# ======================================================================================================================
# FRAME AP-04c r1 — THE CHIMNEY-TOP COMPARISON BOUNDARY (Owner chimney-top rulings v3, rule 7; Director r1 contract §E)
#
# A flue cap, a chimney chase cover and a chimney shroud are physical, platform-neutral required items (Remove & Replace).
# No verified estimating-platform translation exists for them yet (ARC-08), and a carrier's "flue cap" line may describe a
# furnace / water-heater vent cap rather than a chimney flue cap. So, in every comparison view (one building, each
# building, the pooled view), exactly as the rain-cap boundary above:
#   * a FLUE_CAP / CHIMNEY_CHASE_COVER / CHIMNEY_SHROUD row is NEVER MATCHED, never an agreement (a carrier-only line is
#     not "we agree") and never MISSING_FROM_CARRIER;
#   * each becomes ONE explicit non-agreement state, CHIMNEY_TOP_NOT_COMPARED, carrying the facts the report states in
#     finished words: the required items in their own words, unit and operation (Remove & Replace), the carrier quantity
#     the comparison read for the same category in its own unit (or that there is none) and an explicit carrier exclusion;
#   * the three categories stay separate rows, and never pool with the rain-cap family (FLUE_CAP is not RAIN_CAP*). A rain
#     cap routed through a chimney is the AP-04b assembly and keeps the RAIN_CAP_NOT_COMPARED treatment above.
# Like the rain-cap step, this re-expresses rows build_comparison already built; it touches no other category, infers no
# platform, reads no price field and maps no code. A comparison with no such row is returned untouched (byte-identical).
CHIMNEY_TOP_STATE = "CHIMNEY_TOP_NOT_COMPARED"
CHIMNEY_TOP_FAMILY = ("FLUE_CAP", "CHIMNEY_CHASE_COVER", "CHIMNEY_SHROUD")
CHIMNEY_TOP_REQUIRED_OPERATION = "R_AND_R"     # operation_dimension.R_AND_R: every selected chimney-top part is R&R


def _surface_chimney_tops(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any]):
    """Re-express every FLUE_CAP / CHIMNEY_CHASE_COVER / CHIMNEY_SHROUD row of ONE comparison view as
    CHIMNEY_TOP_NOT_COMPARED. Mutates and returns `comparison`; inert (the same object, untouched) when it holds none."""
    if not isinstance(comparison, dict):
        return comparison
    lines = comparison.get("lines") or []
    family = [ln for ln in lines if isinstance(ln, dict) and ln.get("category_id") in CHIMNEY_TOP_FAMILY]
    if not family:
        return comparison
    required_lines = list(required_lines or ())
    for ln in family:
        cat = ln["category_id"]
        cq, cu = _rc_carrier_read(ln)
        items = _rc_required_items(required_lines, cat)
        ln["chimney_top"] = {
            "category_id": cat,
            "required_items": items,
            "required_operation": CHIMNEY_TOP_REQUIRED_OPERATION if items else None,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        ln["state"] = CHIMNEY_TOP_STATE
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        if items and len({i[0] for i in items}) == 1:
            ln["label"] = items[0][0]                 # the line's own words (e.g. "Flue cap")
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = CHIMNEY_TOP_REQUIRED_OPERATION if items else None
        ln["operation_match"] = None                  # no operation is compared for a chimney-top row
    return comparison


# ======================================================================================================================
# FRAME MB-01b S1 — THE ADDITIONAL-BASE-SHEET COMPARISON BOUNDARY (Owner category ruling 2026-11-25; Director S1 contract §D1)
#
# The MODBIT package's additional base sheet (one base-sheet ply over and above the base-and-cap covering; its first
# emitter is the S1 pitch-break reinforcement strip) is a physical, platform-neutral required item. Its estimating
# translation depends on the roof's INSTALLATION METHOD — the Owner's Xactimate evidence ties `RFG BISAABS +` to a
# confirmed self-adhering `RFG BISA` assembly only — and FRAME does not capture that method yet. No carrier rule maps a
# carrier line to it, and a carrier's generic "modified bitumen" line is the base-and-cap FIELD, not this ply. So, in
# every comparison view (one building, each building, the pooled view), exactly as the rain-cap / chimney-top boundaries:
#   * an additional-base-sheet row is NEVER MATCHED, never an agreement (a carrier-only line is not "we agree"), never
#     QUANTITY_DIFFERENCE and never MISSING_FROM_CARRIER;
#   * it becomes ONE explicit non-agreement state, MODBIT_EXTRA_BASE_NOT_COMPARED, carrying the facts the report states:
#     the required items in their own words and unit, that the required work INSTALLS a new additional ply (no removal,
#     no disposal — no operation code is assigned, so the frozen operation model never states R&R or Replace for it),
#     the carrier quantity the comparison read for this same category in its own unit (only a line a user mapped by hand
#     on page 3 can carry one) or that there is none, and an explicit carrier exclusion;
#   * it is a row of its own: it never pools with the field covering, the patch or any other category.
# Like the other boundaries, this re-expresses rows build_comparison already built; it reads no price field, maps no code
# and infers no method. A comparison with no such row is returned untouched (byte-identical). The category id is named
# here, once, because the vocabulary this module can reach declares no "not compared" property a package could set;
# the label is read from the package's own words (category_display_name), never written here.
EXTRA_BASE_STATE = "MODBIT_EXTRA_BASE_NOT_COMPARED"
EXTRA_BASE_CATEGORY = "MODBIT_ADDITIONAL_BASE_SHEET"
EXTRA_BASE_INSTALLATION = "NEW_ADDITIONAL_LAYER"   # the required work: a new ply installed; nothing removed or disposed


def _surface_extra_base(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any]):
    """Re-express every additional-base-sheet row of ONE comparison view as MODBIT_EXTRA_BASE_NOT_COMPARED. Mutates and
    returns `comparison`; inert (the same object, untouched) when it holds none."""
    if not isinstance(comparison, dict):
        return comparison
    lines = comparison.get("lines") or []
    family = [ln for ln in lines if isinstance(ln, dict) and ln.get("category_id") == EXTRA_BASE_CATEGORY]
    if not family:
        return comparison
    from category_display_names import category_display_name as _label   # the package's own words for the id
    required_lines = list(required_lines or ())
    for ln in family:
        cat = ln["category_id"]
        cq, cu = _rc_carrier_read(ln)
        items = _rc_required_items(required_lines, cat)
        ln["extra_base"] = {
            "category_id": cat,
            "category_label": str(_label(cat)),
            "required_items": items,
            "installation": EXTRA_BASE_INSTALLATION if items else None,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        ln["state"] = EXTRA_BASE_STATE
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        if items and len({i[0] for i in items}) == 1:
            ln["label"] = items[0][0]                 # the line's own words
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None               # no operation code: a new additional ply, stated in words
        ln["carrier_operation"] = None
        ln["operation_match"] = None                  # no operation is compared for this row
    return comparison


# ======================================================================================================================
# FRAME MB-01b R4b r1 — THE FIELD-REPAIR LAYER COMPARISON BOUNDARY (Owner build authorization 2026-11-26, Option 1; Director
# D-R4b-1 / D-R4b-3; DQA-01)
#
# The MODBIT package's two field-repair layer plies (MODBIT_REPAIR_BASE_SHEET, MODBIT_REPAIR_CAP_SHEET — Owner Q2) are
# physical, platform-neutral required items with NO verified estimating selector, price or carrier pattern. A carrier's
# generic "modified bitumen" line is the base-and-cap FIELD, never one of these plies. So, in every comparison view (one
# building, each building, the pooled view), exactly as the S1 additional base sheet above:
#   * a field-repair layer row is NEVER MATCHED, never an agreement, never QUANTITY_DIFFERENCE and never
#     MISSING_FROM_CARRIER;
#   * it becomes ONE explicit non-agreement state, MODBIT_FIELD_REPAIR_NOT_COMPARED, carrying the facts the report states:
#     the required items in their own words (each names its repair, its layer size and SF, and its removal fact), that
#     removal is a stated fact and is not priced, the carrier quantity the comparison read for this same category (only a
#     line a user mapped by hand on page 3 can carry one) or that there is none, and an explicit carrier exclusion;
#   * it is a row of its own: it never pools with the field covering, the patch, the additional base sheet or any other id.
# Like the other boundaries, this re-expresses rows build_comparison already built: it reads no price field, maps no code,
# changes no oracle, keying or Layer A behaviour, and a comparison with no such row is returned untouched (byte-identical).
# The ids are named here, once, because the vocabulary this module can reach declares no "not compared" property a package
# could set; the labels are read from the package's own words (category_display_name), never written here.
FIELD_REPAIR_STATE = "MODBIT_FIELD_REPAIR_NOT_COMPARED"
FIELD_REPAIR_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET")
FIELD_REPAIR_PRICING = "PHYSICAL_LAYER_UNPRICED"   # no estimating selector or price is assigned; removal is a stated fact


def _surface_field_repair(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any],
                          splice_items: frozenset = frozenset()):
    """Re-express every field-repair layer row of ONE comparison view as MODBIT_FIELD_REPAIR_NOT_COMPARED. Mutates and
    returns `comparison`; inert (the same object, untouched) when it holds none.
    FRAME MB-01b R3a-OS r1: `splice_items` — the engine's own one-sided pitch-break splice lines (_splice_items); a row holding
    any of them also carries `splice_items` (those items, in their own words) so the report states them as splice layers,
    never as a field repair. A row with none is byte-identical to R4b r1."""
    if not isinstance(comparison, dict):
        return comparison
    lines = comparison.get("lines") or []
    family = [ln for ln in lines if isinstance(ln, dict) and ln.get("category_id") in FIELD_REPAIR_CATEGORIES]
    if not family:
        return comparison
    from category_display_names import category_display_name as _label   # the package's own words for the id
    required_lines = list(required_lines or ())
    for ln in family:
        cat = ln["category_id"]
        cq, cu = _rc_carrier_read(ln)
        items = _rc_required_items(required_lines, cat)
        ln["field_repair"] = {
            "category_id": cat,
            "category_label": str(_label(cat)),
            "required_items": items,
            "pricing": FIELD_REPAIR_PRICING if items else None,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        _sp = [i for i in items if (cat, str(i[0]).strip().casefold()) in splice_items]
        if _sp:
            ln["field_repair"]["splice_items"] = _sp          # FRAME MB-01b R3a-OS r1
            ln["row_citation"] = _view_citations(required_lines, cat)   # every item's own authority, never one for all
        ln["state"] = FIELD_REPAIR_STATE
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        if items and len({i[0] for i in items}) == 1:
            ln["label"] = items[0][0]                 # the line's own words
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None               # no operation code: physical layers, stated in words
        ln["carrier_operation"] = None
        ln["operation_match"] = None                  # no operation is compared for this row
    return comparison



# ======================================================================================================================
# FRAME MB-01b OS-LOCAL r1 — THE LOCALIZED PITCH-BREAK REPAIR LAYERS (Owner Q2 / Q3, OD-R3-1L, OD-R3-1W A1; build authorization
# 2026-12-05). Its base, restored strip and cap use the field-repair layer ids, each line in its OWN words; which required items
# are localized pitch-break items is read from the engine's own echo (module2 result `localized_transition_repairs`, each billed
# event's `lines`), never from a text pattern held here. A field-repair layer row (already MODBIT_FIELD_REPAIR_NOT_COMPARED, never
# an agreement) holding any of them also carries `local_items` (those items, in their own words) and every item's own authority
# (never one item's citation beside the pooled quantity). Inert without such an item: a row with none is byte-identical.
LOCAL_TRANSITION_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET")


def _local_items(module2_result) -> frozenset:
    """{(category_id, item casefold)} billed as localized pitch-break repair lines — the engine's echo is the ONE source."""
    echo = (module2_result.get("localized_transition_repairs") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "localized_transition_repairs", ())) or ()
    out = set()
    for e in echo:
        for ln in ((e.get("lines") if isinstance(e, Mapping) else None) or ()):
            if str(ln[0]) in LOCAL_TRANSITION_CATEGORIES:
                out.add((str(ln[0]), str(ln[1]).strip().casefold()))
    return frozenset(out)


def _surface_local_transition(comparison, required_lines, local_items: frozenset):
    """Mark every field-repair layer row of ONE comparison view that holds a localized pitch-break item. Mutates and returns
    `comparison`; inert (untouched) without such an item."""
    if not isinstance(comparison, dict) or not local_items:
        return comparison
    required_lines = list(required_lines or ())
    for ln in (comparison.get("lines") or []):
        if (not isinstance(ln, dict) or ln.get("state") != FIELD_REPAIR_STATE or not isinstance(ln.get("field_repair"), dict)
                or ln.get("category_id") not in LOCAL_TRANSITION_CATEGORIES):
            continue
        cat = ln["category_id"]
        items = ln["field_repair"].get("required_items") or []
        lo = [i for i in items if (cat, str(i[0]).strip().casefold()) in local_items]
        if not lo:
            continue
        ln["field_repair"]["local_items"] = lo
        ln["row_citation"] = _view_citations(required_lines, cat)
    return comparison


# ======================================================================================================================
# FRAME MB-01b R3a-OS r1 — THE ONE-SIDED PITCH-BREAK SPLICE (Owner build authorization 2026-11-29, allowlist item 7)
#
# The splice's layers use the field-repair layer ids (MODBIT_REPAIR_BASE_SHEET / _CAP_SHEET) and its rake metal the shared
# DRIP_EDGE id, each line in its OWN words. Which required items are splice items is read from the engine's own echo
# (module2 result `pitch_break_transitions`, each billed run's `splice.lines`), never from a text pattern held here. So, in
# every comparison view:
#   * a field-repair layer row holding a splice item carries those items (`splice_items`) — the report names them as the
#     pitch-break splice, never as a field repair (the row is already never an agreement, R4b r1);
#   * the DRIP_EDGE row of any view whose required lines hold a splice drip-edge item is NEVER MATCHED, missing, a shortfall,
#     a delta or an operation agreement: the cut-and-replaced rake segments have no established estimating item, and a
#     pooled drip-edge total would agree with a carrier figure no location confirms. It becomes the same explicit
#     non-agreement state, carrying every required drip-edge item in its own words (the splice segments and the ordinary
#     drip edge listed separately), the carrier quantity as read and any stated exclusion. A view with no splice drip edge
#     keeps its DRIP_EDGE row exactly as before.
# No price field is read, no code mapped, no oracle / keying / Layer A behaviour changed; inert without a splice.
SPLICE_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET", "DRIP_EDGE")
SPLICE_METAL_CATEGORY = "DRIP_EDGE"
SPLICE_METAL_PRICING = "PHYSICAL_ITEM_UNPRICED"    # cut-and-replaced metal segments: no estimating selector or price


def _splice_items(module2_result) -> frozenset:
    """{(category_id, item casefold)} billed as one-sided pitch-break splice lines — the engine's echo is the ONE source."""
    echo = (module2_result.get("pitch_break_transitions") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "pitch_break_transitions", ())) or ()
    out = set()
    for e in echo:
        sp = e.get("splice") if isinstance(e, Mapping) else None
        for ln in ((sp or {}).get("lines") or ()):
            if str(ln[0]) in SPLICE_CATEGORIES:
                out.add((str(ln[0]), str(ln[1]).strip().casefold()))
    return frozenset(out)


def _surface_splice_metal(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], splice_items: frozenset):
    """Re-express the DRIP_EDGE row of ONE comparison view whose required lines hold a splice drip-edge item as
    MODBIT_FIELD_REPAIR_NOT_COMPARED with its splice facts. Mutates and returns `comparison`; inert otherwise."""
    if not isinstance(comparison, dict) or not splice_items:
        return comparison
    required_lines = list(required_lines or ())
    items = _rc_required_items(required_lines, SPLICE_METAL_CATEGORY)
    sp = [i for i in items if (SPLICE_METAL_CATEGORY, str(i[0]).strip().casefold()) in splice_items]
    if not sp:
        return comparison
    family = [ln for ln in (comparison.get("lines") or [])
              if isinstance(ln, dict) and ln.get("category_id") == SPLICE_METAL_CATEGORY]
    from category_display_names import category_display_name as _label
    for ln in family:
        cq, cu = _rc_carrier_read(ln)
        ln["field_repair"] = {
            "category_id": SPLICE_METAL_CATEGORY,
            "category_label": str(_label(SPLICE_METAL_CATEGORY)),
            "required_items": items,
            "splice_items": sp,
            "pricing": SPLICE_METAL_PRICING,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        ln["state"] = FIELD_REPAIR_STATE
        ln["row_citation"] = _view_citations(required_lines, SPLICE_METAL_CATEGORY)
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None
        ln["carrier_operation"] = None
        ln["operation_match"] = None
    return comparison


# ======================================================================================================================
# FRAME MB-01b R3b r1 — THE CONVEX DIRECTIONAL OVERLAP (Owner OD-R3-2; Director build contract 2026-11-30, allowlist item 6)
#
# A released convex run's four layers ride on the existing physical layer ids (MODBIT_REPAIR_BASE_SHEET / _CAP_SHEET), each line in
# its OWN words; which required items are overlap items is read from the engine's own echo (module2 result
# `pitch_break_transitions`, each released run's `convex.lines`), never from a text pattern held here. _surface_field_repair has
# already made every such row the explicit non-agreement state (never MATCHED, missing, a shortfall, a delta or an operation
# agreement — a carrier line mapped there by hand is stated as read, never agreed). This step only adds, on a row holding an
# overlap item, `convex_items` (those items, in their own words) and every item's own citation, so the report names them as the
# convex overlap — never as a field repair or a splice. A view without an overlap item is returned untouched (byte-identical).
CONVEX_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET")


def _convex_items(module2_result) -> frozenset:
    """{(category_id, item casefold)} billed as convex overlap layers — the engine's echo is the ONE source."""
    echo = (module2_result.get("pitch_break_transitions") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "pitch_break_transitions", ())) or ()
    out = set()
    for e in echo:
        cv = e.get("convex") if isinstance(e, Mapping) else None
        for ln in ((cv or {}).get("lines") or ()):
            if str(ln[0]) in CONVEX_CATEGORIES:
                out.add((str(ln[0]), str(ln[1]).strip().casefold()))
    return frozenset(out)


# FRAME MB-01b R3b r1a (F-R3b-ROUND-01, Director correction contract CR03). Each overlap layer line keeps its own truthful
# rounding (its unrounded slope-plane SF / 100, to 4 decimals — the package's line convention). The CATEGORY subtotal a view
# states is canonical: the view's convex contribution is the unrounded layer areas summed and rounded ONCE to 4 decimals, and
# every other line of the category (an ordinary field repair, a splice layer) keeps exactly the quantity it already had.
# Applied to the keyed required map of each view (pooled, each structure, required-only) BEFORE the comparison reads it, so
# the not-compared row, the required-scope table and the totals agree. The unrounded SF of each overlap line is the engine's
# own (module2 echo: each released run's `convex.lines` zipped with its `convex.layers`, installation order). The keying, the
# oracle and every other category are untouched. `convex_rounding` on the row states the reconciliation: the lines' own
# roundings, their sum, the unrounded area and the canonical subtotal.
def _convex_layer_sf(module2_result) -> dict:
    """{(category_id, item casefold): unrounded SF} for every billed overlap line — the engine's echo is the ONE source."""
    echo = (module2_result.get("pitch_break_transitions") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "pitch_break_transitions", ())) or ()
    out = {}
    for e in echo:
        cv = e.get("convex") if isinstance(e, Mapping) else None
        lines = list((cv or {}).get("lines") or ())
        if not lines:
            continue
        layers = list((cv or {}).get("layers") or ())
        if len(layers) != len(lines):
            raise ValueError(f"FRAME: the convex run {cv.get('lead')!r} echoes {len(lines)} lines for {len(layers)} layers; "
                             f"no canonical subtotal is produced from it.")
        for ln, lay in zip(lines, layers):
            out[(str(ln[0]), str(ln[1]).strip().casefold())] = float(lay["SF"])
    return out


def _canonical_convex_required(required, required_totals, required_lines, convex_sf) -> dict:
    """Make each convex category's keyed quantity in ONE view canonical (see the banner). Mutates `required` /
    `required_totals`; returns {category_id: reconciliation} for the view ({} and untouched when it holds no overlap)."""
    if not convex_sf or not isinstance(required, dict):
        return {}
    recon = {}
    lines = list(required_lines or ())
    for cat in CONVEX_CATEGORIES:
        ent = required.get(cat)
        if not isinstance(ent, dict):
            continue
        mine = [(i, q) for i, q, _u in _rc_required_items(lines, cat) if (cat, str(i).strip().casefold()) in convex_sf]
        if not mine:
            continue
        shown = round(sum(q for _i, q in mine), 4)
        raw_sf = sum(convex_sf[(cat, str(i).strip().casefold())] for i, _q in mine)
        canonical = round(raw_sf / 100.0, 4)
        keyed = float(ent.get("comparison_quantity") or 0.0)
        new = round(keyed - shown + canonical, 4)
        ent["comparison_quantity"] = new
        if isinstance(required_totals, dict) and cat in required_totals:
            required_totals[cat] = new
        recon[cat] = {"lines_SQ": [q for _i, q in mine], "lines_sum_SQ": shown, "raw_SF": round(raw_sf, 6),
                      "convex_SQ": canonical, "other_SQ": round(keyed - shown, 4), "category_SQ": new,
                      "reconciled": round(canonical - shown, 4)}
    return recon


def _surface_convex_overlap(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], convex_items: frozenset,
                            recon: Optional[Mapping[str, Any]] = None):
    """Mark every not-compared physical-layer row of ONE comparison view that holds a convex overlap item with those items.
    Mutates and returns `comparison`; inert otherwise. A row holding an overlap item that is NOT in the not-compared state is
    impossible (the field-repair step runs first) and RAISES rather than being reported as an agreement."""
    if not isinstance(comparison, dict) or not convex_items:
        return comparison
    required_lines = list(required_lines or ())
    for ln in (comparison.get("lines") or []):
        if not isinstance(ln, dict) or ln.get("category_id") not in CONVEX_CATEGORIES:
            continue
        cat = ln["category_id"]
        items = _rc_required_items(required_lines, cat)
        cv = [i for i in items if (cat, str(i[0]).strip().casefold()) in convex_items]
        if not cv:
            continue
        if ln.get("state") != FIELD_REPAIR_STATE or not isinstance(ln.get("field_repair"), dict):
            raise ValueError(f"FRAME: a comparison row for {cat} holds a convex overlap item but is not stated as not "
                             f"compared ({ln.get('state')!r}); no comparison is produced from it.")
        ln["field_repair"]["convex_items"] = cv
        if recon and cat in recon:                                      # FRAME MB-01b R3b r1a: the canonical subtotal
            ln["field_repair"]["convex_rounding"] = dict(recon[cat])
        ln["row_citation"] = _view_citations(required_lines, cat)      # every item's own authority, never one for all
    return comparison


def _view_citations(required_lines, category_id):
    """Every DISTINCT authority the view's required lines of one category carry, in first-seen order, joined — so a row
    holding both a splice item and another item never prints one item's authority beside the other (QA-R5b-r1a-F1's
    category-level citation class is not extended to the splice)."""
    out = []
    for ln in required_lines or ():
        get = ln.get if isinstance(ln, Mapping) else (lambda k, _l=ln: getattr(_l, k, None))
        if get("category_id") != category_id:
            continue
        for c in str(get("citation") or "").split("; "):
            if c and c not in out:
                out.append(c)
    return "; ".join(out) or None



# ======================================================================================================================
# FRAME MB-01b R5a r1 — THE WALL-ASSEMBLY COMPARISON BOUNDARY (Owner build authorization 2026-11-27, revised D-R5a-3; Director
# DIR-R5a-CF01)
#
# The ordinary wall assembly of a replaced MODBIT facet bills, per run, a termination bar, counterflashing and / or a cant
# strip (Owner Q1, Q-R5-1 / Q-R5-2). None of them has a verified estimating selector, inclusion or carrier pattern yet, and
# the wall counterflashing shares the COUNTERFLASHING id with the chimney's own counterflashing — a pooled total would agree
# with a carrier figure no location confirms. So, in every comparison view (one building, each building, the pooled view):
#   * every TERMINATION_BAR and CANT_STRIP row, and the COUNTERFLASHING row of any view whose required lines hold WALL
#     counterflashing, is NEVER MATCHED, MISSING, a shortfall, a delta or an operation agreement;
#   * it becomes ONE explicit non-agreement state, WALL_ASSEMBLY_NOT_COMPARED, carrying the facts the report states: every
#     required item of the category in its own words (wall and chimney items listed separately), the carrier quantity the
#     comparison read for the category as read, and an explicit carrier exclusion if one was stated;
#   * a COUNTERFLASHING row of a view with NO wall counterflashing (chimney-only) is left exactly as before.
# Which required items are WALL items is read from the engine's own wall-run echo (module2 result `wall_runs`), never from a
# text pattern held here. Like the boundaries above, this reads no price field, maps no code and changes no oracle, keying or
# Layer A behaviour; a comparison with no such row is returned untouched (byte-identical).
WALL_ASSEMBLY_STATE = "WALL_ASSEMBLY_NOT_COMPARED"
# FRAME MB-01b R5b r1 (Owner build authorization 2026-11-27): the parapet membrane flashing (MODBIT-owned) and the coping / cap
# flashing (shared metal) join the always-not-compared wall-assembly family — in every view, required or carrier-only (a carrier
# line hand-mapped to either is never an agreement, a shortfall or a delta). No Layer A, oracle, keying or pricing change.
WALL_ASSEMBLY_CATEGORIES = ("TERMINATION_BAR", "CANT_STRIP", "MODBIT_PARAPET_FLASHING", "COPING")
WALL_ASSEMBLY_SHARED_CATEGORIES = ("COUNTERFLASHING",)     # quarantined only where a wall item of it is in the view
WALL_ASSEMBLY_PRICING = "PHYSICAL_ITEM_UNPRICED"


def _wall_items(module2_result) -> frozenset:
    """{(category_id, item)} billed by the engine's wall runs — the ONE source of which required items are wall items."""
    echo = (module2_result.get("wall_runs") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "wall_runs", ())) or ()
    out = set()
    for e in echo:
        for ln in ((e.get("lines") if isinstance(e, Mapping) else None) or ()):
            out.add((str(ln[0]), str(ln[1]).strip().casefold()))
    return frozenset(out)


def _surface_wall_assembly(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], wall_items: frozenset):
    """Re-express the wall-assembly rows of ONE comparison view as WALL_ASSEMBLY_NOT_COMPARED. Mutates and returns
    `comparison`; inert (the same object, untouched) when it holds none."""
    if not isinstance(comparison, dict):
        return comparison
    required_lines = list(required_lines or ())

    def _wall_in_view(cat):
        for ln in required_lines:
            get = ln.get if isinstance(ln, Mapping) else (lambda k, _l=ln: getattr(_l, k, None))
            if get("category_id") == cat and (cat, str(get("item") or "").strip().casefold()) in wall_items:
                return True
        return False

    lines = comparison.get("lines") or []
    family = [ln for ln in lines if isinstance(ln, dict) and (
        ln.get("category_id") in WALL_ASSEMBLY_CATEGORIES
        or (ln.get("category_id") in WALL_ASSEMBLY_SHARED_CATEGORIES and _wall_in_view(ln.get("category_id"))))]
    if not family:
        return comparison
    from category_display_names import category_display_name as _label   # the shared tier's own words for the id
    for ln in family:
        cat = ln["category_id"]
        cq, cu = _rc_carrier_read(ln)
        items = _rc_required_items(required_lines, cat)
        ln["wall_assembly"] = {
            "category_id": cat,
            "category_label": str(_label(cat)),
            "required_items": items,
            "wall_items": [i for i in items if (cat, str(i[0]).strip().casefold()) in wall_items],
            "pricing": WALL_ASSEMBLY_PRICING if items else None,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        ln["state"] = WALL_ASSEMBLY_STATE
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None               # no operation code: physical items, stated in words
        ln["carrier_operation"] = None
        ln["operation_match"] = None                  # no operation is compared for this row
    return comparison

# ======================================================================================================================
# FRAME MB-01b R3c r1 — THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION (Director R3c r1 contract, Owner-authorized
# 2026-11-30, allowlist item 10)
#
# A released mixed run bills, each in its OWN words, on existing physical ids: the shake-side starter (STARTER) and transition
# metal (TRANSITION_FLASH, 14 / 20 in an attribute), and — where the membrane is replaced — the membrane tie-in up the shake
# slope (the MODBIT field id, a row of its own) and the strip (the additional base-sheet id, never compared above). None
# of these detail-specific items has a verified estimating mapping or inclusion. Which required items are mixed items is read
# from the engine's own echo (module2 result `pitch_break_transitions`, each released run's `mixed.lines`), never from a text
# pattern held here. So, in every comparison view (one building, each building, the pooled view):
#   * the STARTER, TRANSITION_FLASH or MODBIT_FIELD_RR row of a view whose required lines hold a mixed item of that id is
#     NEVER MATCHED, missing, a shortfall, a delta or an operation agreement — not even with a hand-mapped equal carrier line;
#   * it becomes the existing physical-item non-agreement state (MODBIT_FIELD_REPAIR_NOT_COMPARED, as the splice's drip-edge row
#     already is — the report states it by what it is, never as a field repair), carrying `mixed_items` (the mixed items in their
#     own words), every required item of the id (any ordinary item of the same id listed with it, so no ordinary line is lost or
#     duplicated), the carrier quantity as read and any stated exclusion;
#   * a row of a view with no mixed item of its id is left exactly as before (byte-identical without a mixed run).
# No price field is read, no code mapped, no oracle / keying / Layer A behaviour changed.
MIXED_TRANSITION_STATE = FIELD_REPAIR_STATE   # the existing not-compared physical-item state (the render data carries its facts)
MIXED_TRANSITION_PRICING = "PHYSICAL_ITEM_UNPRICED"


def _mixed_transition_categories(mixed_items: frozenset) -> frozenset:
    """The category ids this module re-expresses: those of the engine's mixed lines (the shake side's starter / metal and the
    membrane side's field id, as the packages wrote them — no material id is named here, ARC-04a), except the strip's
    additional-base id, which keeps the existing EXTRA_BASE containment state."""
    return frozenset(c for c, _ in mixed_items) - {EXTRA_BASE_CATEGORY}


def _mixed_items(module2_result) -> frozenset:
    """{(category_id, item casefold)} billed as mixed-transition lines — the engine's echo is the ONE source."""
    echo = (module2_result.get("pitch_break_transitions") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "pitch_break_transitions", ())) or ()
    out = set()
    for e in echo:
        mx = e.get("mixed") if isinstance(e, Mapping) else None
        for ln in ((mx or {}).get("lines") or ()):
            out.add((str(ln[0]), str(ln[1]).strip().casefold()))
    return frozenset(out)


def _surface_mixed_transition(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], mixed_items: frozenset):
    """Re-express each starter / transition-metal / membrane-field row of ONE comparison view whose required lines hold a
    mixed-transition item of that id as not compared (MIXED_TRANSITION_STATE). Mutates and returns `comparison`; inert otherwise."""
    if not isinstance(comparison, dict) or not mixed_items:
        return comparison
    required_lines = list(required_lines or ())
    family = []
    mixed_cats = _mixed_transition_categories(mixed_items)
    for ln in (comparison.get("lines") or []):
        if not isinstance(ln, dict) or ln.get("category_id") not in mixed_cats:
            continue
        cat = ln["category_id"]
        items = _rc_required_items(required_lines, cat)
        if cat in field_category_ids():   # FRAME MB01d-K9 r1e C5: a field line is a mixed item by its typed tie-in receipt, not its words
            _cl = [l for l in required_lines
                   if (l.get("category_id") if isinstance(l, Mapping) else getattr(l, "category_id", None)) == cat]
            mx = [i for i, l in zip(items, _cl) if _view_tie_ins([l])]
        else:
            mx = [i for i in items if (cat, str(i[0]).strip().casefold()) in mixed_items]
        if mx:
            family.append((ln, items, mx))
    if not family:
        return comparison
    from category_display_names import category_display_name as _label   # the package's own words for the id
    for ln, items, mx in family:
        cat = ln["category_id"]
        cq, cu = _rc_carrier_read(ln)
        ln["field_repair"] = {
            "category_id": cat,
            "category_label": str(_label(cat)),
            "required_items": items,
            "mixed_items": mx,
            "pricing": MIXED_TRANSITION_PRICING,
            "carrier_quantity": cq, "carrier_unit": cu,
            "carrier_excluded_text": (ln.get("exclusion_source_text")
                                      if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
        }
        ln["state"] = MIXED_TRANSITION_STATE
        ln["row_citation"] = _view_citations(required_lines, cat)   # every item's own authority, never one for all
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None               # no operation code: physical items, stated in words
        ln["carrier_operation"] = None
        ln["operation_match"] = None                  # no operation is compared for this row
    return comparison


# ======================================================================================================================
# FRAME MB-01b R3c r1a — THE CANONICAL MIXED-TRANSITION REQUIRED QUANTITIES (Director R3c r1a correction contract §2:
# R3C-F1 B1 and F-R3c-ROUND-01 D2)
#
# Each mixed line keeps its own words, run, structure and its own rounding (the package convention: SF / 100 to 4 decimals,
# LF to 2). The CATEGORY figure a view states is canonical, from the engine's own UNROUNDED receipt of each released run
# (module2 echo `pitch_break_transitions`: `mixed.tie_in_SF`, `strip_SF_membrane` + `strip_SF_shake`, `starter_LF`,
# `metal_LF`, matched to the run's own lines by category + exact item words, the run's structure checked against the view):
#   * the membrane FIELD id keys by the covering's own area (module3_keying's §2.4.2 dual), which does not hold the tie-in run
#     up the shake slope OUTSIDE the membrane facet. Its figure becomes the view's own per-system field area PLUS the view's
#     raw tie-in area, rounded ONCE — the full required membrane. The supporting EA, the line list and the field id's
#     zero `required_totals` sentinel are untouched;
#   * every other mixed category (starter, transition metal, strip): the view's mixed share is its runs' unrounded quantity
#     rounded ONCE in place of the sum of its rounded lines; every other line of the category keeps exactly its stated
#     quantity (an ordinary starter, an S1 / R3a strip), as R3b r1a's convex reconciliation does for its layers.
# Applied to every view's keyed required map (each structure from its own lines and area; pooled and required-only from the
# whole claim's raw scope, never the sum of rounded per-structure figures) BEFORE the comparison reads it. A line of a held,
# pending or unknown run, a run whose receipt does not reproduce its own line, a duplicate, or a run of another structure
# RAISES: no figure is guessed. `mixed_rounding` on the row (and on the required-only projection) states the reconciliation.
_MIXED_LF_PARTS = {"STARTER": "starter_LF", "TRANSITION_FLASH": "metal_LF"}   # the shake side's two LF lines, by echo field


# FRAME MB01d-K9 r1e (F-MBD-CMP-QTY-01; Owner D-MBD-09, v2.215, v2.217; Director v2.216 B03 / B05) — A PHYSICAL-BASIS FIELD FIGURE
# IN A MIXED / VALLEY VIEW. module3_keying keys a physical-basis field covering (`comparison_basis` PHYSICAL_LINES) as the sum of
# its OWN generated SQ lines. Its canonical figure reconciles ONLY the receipt-backed measured subset, ONCE: each component's own
# area line (the engine's own record — the component's area less the released valley channels on it, matched to exactly ONE of
# its own field lines) plus the released mixed tie-in runs, less the channels, from the unrounded areas, rounded ONCE — the
# approved R3c / Q2 figure. Every other line of the field id (a wall leg, a cross-system tie-in, a chase or curb leg, whatever
# the package generated) is ADDITIONAL material with its own purpose: kept ONCE at its stated quantity, in its own words and
# with its own authority, never folded into the area, never called rounding, never re-added or re-deducted by a later stage.
# The locked dual (wood shake) keeps the approved area code path byte for byte. An unknown basis, an ambiguous or missing own
# line, a non-SQ line or a figure that does not decompose RAISES: no figure is guessed.
class _MixedReceipts(dict):
    """The mixed receipts mapping (unchanged) carrying the claim's field-covering receipts (`field`) for the field figure."""
    field = None


# FRAME MB01d-K9 r1e C5 (F-K9R1E-C4-LINEAGE-01, F-K9R1E-C4-HARN-01; Owner v2.222; Director v2.225) — THE ISSUED FIELD-MATERIAL
# INVENTORY, AND EVERY VIEW CHECKED AGAINST IT. The producer side is read from the engine's OWN records of what it released —
# never from the aggregated lines a view compares, a quantity, a line's words or an order:
#   * each component's own lines (as the assembly left them): its own area and whatever additional material it emitted;
#   * each released edge's own lines (edge_scope_lines: the deduped, released edge contributions), placed in the structure of the
#     components that contributed that edge;
#   * each released mixed run that bills a field line (the run echo), identified by the run itself (scope_contract.field_run_id /
#     field_run_anchor — the one definition the package names its receipt with).
# Every comparison view (the claim, each structure, pooled) consumes, for each physical-basis field covering, EXACTLY the receipts
# issued in its scope: each once, each with the producer's own facts (role, kind, quantity, unit, package, gross / channel area,
# run, anchor, occurrence). A receipt the producer did not issue, one with altered facts, one consumed twice, one of another
# structure, issued material missing from the view, or a field-material receipt on a line that is not a physical-basis field
# covering RAISES — before the view is keyed, so nothing unsupported bills through the ordinary keying either. Two genuine
# contributions of the same purpose and quantity are two receipts (two anchors) and both count. Nothing is reissued here: the
# consumer only compares the receipts it is handed with the producer's own.
_FIELD_FACT_KEYS = ("role", "kind", "qty", "unit", "system_id", "gross_SF", "channel_SF", "run_id", "anchor", "occurrence")


def _field_facts(r) -> tuple:
    """A receipt's own facts, in the contract's order (scope_contract.FieldMaterialReceipt)."""
    return tuple(getattr(r, k, None) for k in _FIELD_FACT_KEYS)


def _same_field_facts(a, b) -> bool:
    """Two receipts' facts are the same: every text / count fact exactly, every number to 1e-9 (the same computation)."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if isinstance(x, float) or isinstance(y, float):
            if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, (int, float)) \
                    or not isinstance(y, (int, float)) or abs(float(x) - float(y)) > 1e-9:
                return False
        elif type(x) is not type(y) or x != y:
            return False
    return True


def _finite(v) -> bool:
    """FRAME MB01d-K9 r1e C5 closeout (F-K9R1E-C5-RUNFACT-01): a real, finite number (never a bool, NaN or an infinity)."""
    import math
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _nonfinite_facts(r) -> list:
    """FRAME MB01d-K9 r1e C5 closeout (F-K9R1E-C5-RUNFACT-01): a receipt's numeric facts that are not finite numbers — its
    quantity always, its gross / channel area when stated. A NaN compares unequal to nothing under a difference test, so every
    numeric fact is proven finite BEFORE any comparison reads it."""
    return [k for k in ("qty", "gross_SF", "channel_SF")
            if not (k != "qty" and getattr(r, k, None) is None) and not _finite(getattr(r, k, None))]


def _physical_field_ids() -> frozenset:
    """The field-covering ids whose registered package compares by its physical lines (the one basis resolver)."""
    from module3_keying import field_comparison_basis
    return frozenset(c for c in field_category_ids()
                     if field_comparison_basis(system_for_field_category(c)) == FIELD_BASIS_PHYSICAL_LINES)


def _field_facet_receipts(module2_result) -> dict:
    """FRAME MB01d-K9 r1e C4 / C5: the PRODUCER side of the field-material contract (see the C5 banner above). Returns
      own        {receipt id: the OWN_AREA receipt's facts + its structure / facet} for every own-area receipt a component emitted,
      expected   [(structure, facet, category)] — every replaced component of a physical-basis covering with area, which by the
                 producer contract bills exactly ONE own-area receipt (a patch-only or appurtenance component expects none),
      problems   [{structure, facet, category, own}] — an expected component whose own-area receipts are not exactly one,
      issued     {receipt id: {facts, structure_id, category_id, source}} — every receipt on a released component or edge line,
      runs       {run id: {structure_id, category_id, qty, unit, system_id, anchor, raw, lead}} — every released mixed run that
                 bills a field line, from the engine's own run echo.
    RAISES when two released contributions carry one receipt identity (an alias), or a released edge's receipt cannot be placed."""
    from scope_contract import FIELD_ROLE_OWN_AREA, field_receipt_id, field_edge_anchor, field_run_id, field_run_anchor
    from scope_contract import FIELD_ROLE_MIXED_TIE_IN   # FRAME MB01d-K9 r1e C6: the shared role, never a package kind
    from shared_category_registry import field_category_id
    from module3_keying import field_comparison_basis
    get = (lambda o, k, d=None: o.get(k, d)) if isinstance(module2_result, Mapping) else \
        (lambda o, k, d=None: getattr(o, k, d))
    sid_of = {}
    for name in ("replacement_facets_by_structure", "repair_facets_by_structure"):
        for sid, faces in (get(module2_result, name, ()) or ()):
            for f in faces or ():
                sid_of[str(f)] = str(sid or "")
    _lg = lambda l, k: l.get(k) if isinstance(l, Mapping) else getattr(l, k, None)   # noqa: E731
    own, expected, problems, issued, edge_sids = {}, [], [], {}, {}

    def _issue(r, sid, cat, source):
        rid = field_receipt_id(r)
        if _nonfinite_facts(r):                     # FRAME MB01d-K9 r1e C5 closeout (RUNFACT-01): the producer's own facts
            raise ValueError(f"FRAME: the released field contribution {rid!r} carries non-finite {_nonfinite_facts(r)}; no required "
                             f"quantity is produced.")
        if rid in issued:
            raise ValueError(f"FRAME: two released field contributions carry one receipt identity {rid!r}; their material cannot "
                             f"be told apart, so no required quantity is produced.")
        issued[rid] = {"facts": _field_facts(r), "structure_id": sid, "category_id": cat, "source": source}

    for c in (get(module2_result, "components", ()) or ()):
        cg = (lambda k, _c=c: _c.get(k)) if isinstance(c, Mapping) else (lambda k, _c=c: getattr(_c, k, None))
        iface = cg("iface")
        _ig = (lambda k: iface.get(k)) if isinstance(iface, Mapping) else (lambda k: getattr(iface, k, None))
        face = str(cg("face_id") or "")
        sid = sid_of.get(face.split("+")[0], sid_of.get(face, ""))
        for ec in (cg("edge_contributions") or ()):
            edge_sids.setdefault(str(_lg(ec, "line_id")), set()).add(sid)
        lines = list(cg("scope_lines") or ())
        mine = {}
        for l in lines:
            r = _lg(l, "field_receipt")
            if r is None:
                continue
            cat = str(_lg(l, "category_id"))
            _issue(r, sid, cat, "COMPONENT")
            if r.role == FIELD_ROLE_OWN_AREA:
                mine.setdefault(cat, []).append(r)
                own[field_receipt_id(r)] = {"structure_id": sid, "face_id": face, "category_id": cat,
                                            "gross_SF": r.gross_SF, "channel_SF": r.channel_SF}
        if cg("component_type") == "replacement" and bool(_ig("is_replacement")) and float(_ig("affected_SF") or 0.0) > 0.0:
            for sysid in sorted({str(_lg(l, "material_profile_id")) for l in lines if _lg(l, "material_profile_id")}):
                cat = field_category_id(sysid)
                if cat is None or field_comparison_basis(sysid) != FIELD_BASIS_PHYSICAL_LINES:
                    continue
                expected.append((sid, face, cat))
                if len(mine.get(cat, ())) != 1:
                    problems.append({"structure_id": sid, "face_id": face, "category_id": cat, "own": len(mine.get(cat, ()))})
    # each released edge: its anchor is the assembly's own (scope_contract.field_edge_anchor), its structure the one structure of
    # the components that contributed it (physically separate structures share no edge)
    edge_at = {}
    for d in (get(module2_result, "deduped_edges", ()) or ()):
        sids = edge_sids.get(str(_lg(d, "line_id")), set())
        edge_at[field_edge_anchor(_lg(d, "line_id"), _lg(d, "component"))] = next(iter(sids)) if len(sids) == 1 else None
    for l in (get(module2_result, "edge_scope_lines", ()) or ()):
        r = _lg(l, "field_receipt")
        if r is None:
            continue
        if edge_at.get(r.anchor) is None:
            raise ValueError(f"FRAME: the field receipt {field_receipt_id(r)!r} on a released edge line names no released edge of one "
                             f"structure; its material cannot be placed, so no required quantity is produced.")
        _issue(r, edge_at[r.anchor], str(_lg(l, "category_id")), "EDGE")
    # each released mixed run that bills a field line: the run's own identity, structure and line, from the engine's run echo
    runs, fids = {}, frozenset(field_category_ids())
    for e in (get(module2_result, "pitch_break_transitions", ()) or ()):
        mx = e.get("mixed") if isinstance(e, Mapping) else None
        _echoed = list((mx or {}).get("field_receipts") or ())   # FRAME MB01d-K9 r1e C6: the run's own ISSUED receipt(s)
        _billed_field = False
        for ln in ((mx or {}).get("lines") or ()):
            cat, unit = str(ln[0]), str(ln[3])
            if cat not in fids or unit != "SQ":
                continue
            if e.get("status") != "BILLED" or mx.get("status") != "OK":
                raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} echoes a {cat} line but is not a released run; no "
                                 f"required quantity is produced from it.")
            rid = field_run_id(mx.get("run") or ())
            if not rid or rid in runs:
                raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} has no run identity of its own, or shares one; no "
                                 f"required quantity is produced from it.")
            if not (_finite(ln[2]) and _finite(mx.get("tie_in_SF"))):   # FRAME MB01d-K9 r1e C5 closeout (RUNFACT-01)
                raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} echoes a non-finite {cat} quantity; no required quantity "
                                 f"is produced from it.")
            # FRAME MB01d-K9 r1e C6 (Owner v2.227 / Director v2.228; RUNFACT-01(b)): the run's issued facts are the PRODUCER's own
            # receipt for this run, echoed by the engine from its billed lines — exactly one MIXED_TIE_IN record naming this run, every
            # contract fact present and finite, of this category's package, in SQ, anchored at this run and equal to the echoed line.
            # Missing, foreign, duplicated, altered or malformed producer facts RAISE: nothing is guessed, no package kind is named.
            _mine = [x for x in _echoed if isinstance(x, Mapping) and x.get("run_id") == rid]
            if (len(_mine) != 1 or len(_echoed) != 1 or sorted(_mine[0]) != sorted(_FIELD_FACT_KEYS)
                    or _mine[0].get("role") != FIELD_ROLE_MIXED_TIE_IN or type(_mine[0].get("kind")) is not str
                    or not _mine[0].get("kind") or not _finite(_mine[0].get("qty"))
                    or any(_mine[0].get(k) is not None and not _finite(_mine[0].get(k)) for k in ("gross_SF", "channel_SF"))
                    or _mine[0].get("system_id") != system_for_field_category(cat) or _mine[0].get("unit") != unit
                    or _mine[0].get("anchor") != field_run_anchor(rid) or abs(float(_mine[0]["qty"]) - float(ln[2])) > 1e-9):
                raise ValueError(f"FRAME: the released mixed run {mx.get('lead')!r} does not echo exactly its own issued tie-in "
                                 f"receipt; its material cannot be told, so no required quantity is produced from it.")
            _billed_field = True
            runs[rid] = {"structure_id": str(e.get("structure_id") or ""), "category_id": cat, "qty": float(ln[2]), "unit": unit,
                         "system_id": system_for_field_category(cat), "anchor": field_run_anchor(rid),
                         "raw": float(mx["tie_in_SF"]), "lead": str(mx.get("lead")),
                         "facts": tuple(_mine[0][k] for k in _FIELD_FACT_KEYS)}   # C6: the issued facts
        if _echoed and not _billed_field:
            raise ValueError(f"FRAME: the mixed run {(mx or {}).get('lead')!r} echoes an issued receipt without its billed "
                             f"field line; no required quantity is produced from it.")
    return {"own": own, "expected": expected, "problems": problems, "issued": issued, "runs": runs}


def _field_view_receipts(cat, required_lines, inv, structure_id=None) -> dict:
    """ONE view's lines of ONE physical-basis field covering, each receipt checked against the producer's issued inventory (the C5
    banner) and classified ONCE: OWN_AREA, MIXED_TIE_IN (by its released run's own identity) or ADDITIONAL (stated in its line's own
    words with its own authority). Never by quantity, words or order. RAISES on a non-SQ line, a line without receipts, receipts that
    do not give the line, a receipt of another unit / package, a receipt the producer did not issue in this view's scope or whose
    facts differ from the issued ones, a repeated receipt or run, a replaced facet that did not issue exactly one own area, or any
    issued material of this view missing from it — no figure is guessed."""
    from scope_contract import FIELD_ROLES, FIELD_ROLE_OWN_AREA, FIELD_ROLE_MIXED_TIE_IN, field_receipt_id
    if not isinstance(inv, Mapping) or "issued" not in inv or "runs" not in inv:
        raise ValueError(f"FRAME: the {cat} figure is keyed from its physical lines but the view carries no issued field-material "
                         f"inventory; no required quantity is produced.")
    inview = lambda s: structure_id is None or str(s) == str(structure_id)   # noqa: E731
    bad = [p["face_id"] for p in inv.get("problems") or () if p["category_id"] == cat and inview(p["structure_id"])]
    if bad:
        raise ValueError(f"FRAME: replaced facet(s) {bad} did not issue exactly one own-area {cat} receipt; no required quantity "
                         f"is produced.")
    owner, issued, runs = system_for_field_category(cat), inv["issued"], inv["runs"]
    own, tie, add, total, seen, run_seen = [], [], [], [], set(), set()
    for ln in required_lines or ():
        get = ln.get if isinstance(ln, Mapping) else (lambda k, _l=ln: getattr(_l, k, None))
        if get("category_id") != cat:
            continue
        item, unit = str(get("item") or cat), str(get("unit") or "")
        q = round(float(get("qty")), 4)
        if not _finite(q):                          # FRAME MB01d-K9 r1e C5 closeout (RUNFACT-01)
            raise ValueError(f"FRAME: the {cat} line {item!r} has a non-finite quantity; no required quantity is produced.")
        if unit != "SQ":
            raise ValueError(f"FRAME: the {cat} line {item!r} is in {unit}, not SQ; no required quantity is produced.")
        total.append(q)
        rc = list(get("field_receipts") or ()) or ([get("field_receipt")] if get("field_receipt") is not None else [])
        if not rc:
            raise ValueError(f"FRAME: the {cat} line {item!r} carries no field-material receipt; its material cannot be told, so "
                             f"no required quantity is produced.")
        if abs(round(sum(float(r.qty) for r in rc), 4) - q) > 1e-6:
            raise ValueError(f"FRAME: the {cat} line {item!r} ({q}) is not its own receipts "
                             f"({round(sum(float(r.qty) for r in rc), 4)}); no required quantity is produced.")
        extra = 0.0
        for r in rc:
            rid = field_receipt_id(r)
            if _nonfinite_facts(r):                 # FRAME MB01d-K9 r1e C5 closeout (RUNFACT-01): before any comparison reads them
                raise ValueError(f"FRAME: the {cat} receipt {rid!r} carries non-finite {_nonfinite_facts(r)}; a receipt's quantities are "
                                 f"finite numbers, so no required quantity is produced.")
            if r.role not in FIELD_ROLES or r.unit != "SQ" or r.system_id != owner:
                raise ValueError(f"FRAME: the {cat} line {item!r} carries a receipt of role {r.role!r}, unit {r.unit!r} and "
                                 f"package {r.system_id!r}; only {owner!r} SQ receipts of a known role are read, so no required "
                                 f"quantity is produced.")
            if rid in seen:
                raise ValueError(f"FRAME: the {cat} receipt {rid!r} is consumed twice in this view; no required quantity is "
                                 f"produced.")
            seen.add(rid)
            if r.role == FIELD_ROLE_MIXED_TIE_IN:
                run = runs.get(r.run_id)
                if (run is None or run["category_id"] != cat or not inview(run["structure_id"]) or r.anchor != run["anchor"]
                        or r.system_id != run["system_id"] or r.unit != run["unit"] or abs(float(r.qty) - run["qty"]) > 1e-9
                        or r.occurrence != 0 or r.gross_SF is not None or r.channel_SF is not None
                        or not _same_field_facts(run["facts"], _field_facts(r))):   # C6: the FULL issued facts (kind incl.)
                    raise ValueError(f"FRAME: the {cat} tie-in receipt {rid!r} is not the own receipt of a released mixed-transition "
                                     f"run of this view; no required quantity is produced.")
                if r.run_id in run_seen:
                    raise ValueError(f"FRAME: the released mixed-transition run {r.run_id!r} is consumed twice in this view; no "
                                     f"required quantity is produced.")
                run_seen.add(r.run_id)
                tie.append(r)
                continue
            p = issued.get(rid)
            if p is None or p["category_id"] != cat or not inview(p["structure_id"]) or not _same_field_facts(p["facts"],
                                                                                                             _field_facts(r)):
                raise ValueError(f"FRAME: the {cat} receipt {rid!r} is not one this view's producers issued with these facts; no "
                                 f"required quantity is produced.")
            if r.role == FIELD_ROLE_OWN_AREA:
                own.append(r)
            else:
                extra += float(r.qty)
        if extra > 0.0:
            add.append({"item": item, "qty": round(extra, 4), "unit": "SQ", "citation": get("citation")})
    missing = sorted(rid for rid, p in issued.items() if p["category_id"] == cat and inview(p["structure_id"]) and rid not in seen)
    missing += sorted(f"RUN {k}" for k, run in runs.items() if run["category_id"] == cat and inview(run["structure_id"])
                      and k not in run_seen)
    if missing:
        raise ValueError(f"FRAME: issued {cat} material {missing} is missing from this view; no other line is taken in its place, "
                         f"so no required quantity is produced.")
    return {"own": own, "tie": tie, "additional": add, "total": total}


def _check_field_view(required_lines, inv, structure_id=None) -> None:
    """FRAME MB01d-K9 r1e C5: EVERY comparison view (the claim, each structure, pooled; ordinary, mixed and valley alike) is checked
    against the issued inventory BEFORE it is keyed — so an unissued, altered, repeated or misplaced receipt, or missing issued
    material, never reaches the ordinary physical-line keying (module3_keying sums a physical covering's lines as they stand). A
    field-material receipt on a line that is not a physical-basis field covering RAISES. Inert (no raise, nothing changed) for a
    view and claim with no field-material receipt at all."""
    lines = list(required_lines or ())
    phys = _physical_field_ids()
    _lg = lambda l, k: l.get(k) if isinstance(l, Mapping) else getattr(l, k, None)   # noqa: E731
    stray = sorted({str(_lg(l, "category_id")) for l in lines
                    if str(_lg(l, "category_id")) not in phys and (_lg(l, "field_receipts") or _lg(l, "field_receipt") is not None)})
    if stray:
        raise ValueError(f"FRAME: field-material receipts ride on {stray}, which is not a physical-basis field covering; such a "
                         f"receipt is never read, so no required quantity is produced.")
    inview = lambda s: structure_id is None or str(s) == str(structure_id)   # noqa: E731
    cats = {str(_lg(l, "category_id")) for l in lines if str(_lg(l, "category_id")) in phys}
    cats |= {p["category_id"] for p in (inv or {}).get("issued", {}).values() if p["category_id"] in phys and inview(p["structure_id"])}
    cats |= {r["category_id"] for r in (inv or {}).get("runs", {}).values() if r["category_id"] in phys and inview(r["structure_id"])}
    for cat in sorted(cats):
        _field_view_receipts(cat, lines, inv, structure_id)


def _physical_field_view(cat, required_lines, field_receipts, structure_id=None) -> dict:
    """ONE view's physical-basis field lines, decomposed ONCE by their typed field-material receipts (scope_contract; FRAME
    MB01d-K9 r1e C4 / C5) through the ONE issued-inventory check (_field_view_receipts): OWN_AREA receipts (the producer's own
    unrounded area), MIXED_TIE_IN receipts (each its released run's own), and every ADDITIONAL receipt, stated in its line's own
    words with its own authority. Never by quantity, words or order. RAISES as _field_view_receipts does — no figure is guessed."""
    if not isinstance(field_receipts, Mapping) or "own" not in field_receipts:
        raise ValueError(f"FRAME: the {cat} figure is keyed from its physical lines but the view carries no field-material "
                         f"receipts; no required quantity is produced.")
    v = _field_view_receipts(cat, required_lines, field_receipts, structure_id)
    own, tie, add = v["own"], v["tie"], v["additional"]
    return {"gross_SF": sum(float(r.gross_SF) for r in own), "channel_SF": sum(float(r.channel_SF or 0.0) for r in own),
            "own_stated": round(sum(float(r.qty) for r in own), 4), "tie_stated": round(sum(float(r.qty) for r in tie), 4),
            "additional": add, "additional_SQ": round(sum(a["qty"] for a in add), 4), "stated_total": round(sum(v["total"]), 4)}


def _field_basis(ent, cat) -> str:
    """The keyed entry's basis, CHECKED against its REGISTERED owner's basis from the one resolver (FRAME MB01d-K9 r1e c3,
    F-K9R1E-C2-BASIS-01). An absent basis is the legacy locked-dual entry and is accepted ONLY when the registered owner IS the
    locked dual (byte-exact approved output); a physical-basis owner must state PHYSICAL_LINES. A missing or mismatched basis, an
    unknown basis value or a field id no package registers RAISES — never a silent dual, never a silent physical figure."""
    from module3_keying import field_comparison_basis
    sys_id = system_for_field_category(cat)
    if sys_id is None:
        raise ValueError(f"FRAME: {cat} is not a registered field covering; no comparison basis is assumed and no required "
                         f"quantity is produced.")
    want, basis = field_comparison_basis(sys_id), ent.get("comparison_basis")
    if basis is None:
        if want != FIELD_BASIS_AFFECTED_AREA_DUAL:
            raise ValueError(f"FRAME: the {cat} entry of roof system {sys_id!r} states no comparison basis; its registered basis is "
                             f"{want}, so no dual is assumed and no required quantity is produced.")
        return FIELD_BASIS_AFFECTED_AREA_DUAL
    if basis not in (FIELD_BASIS_AFFECTED_AREA_DUAL, FIELD_BASIS_PHYSICAL_LINES):
        raise ValueError(f"FRAME: the {cat} entry states an unknown comparison basis {basis!r}; no required quantity is produced.")
    if basis != want:
        raise ValueError(f"FRAME: the {cat} entry states {basis} but its registered roof system {sys_id!r} compares by {want}; no "
                         f"required quantity is produced.")
    return basis


def _own_area(pv, affected_sf, cat) -> float:
    """The measured subset's unrounded area: the view's own field area as the engine totals it when it IS the components' own
    receipted area (the approved figure, to the last bit); otherwise the receipted area alone (an affected area holding area that
    bills no own field line — a patch cut-back — is never folded into the field)."""
    sys_area = affected_sf.get(system_for_field_category(cat)) if isinstance(affected_sf, Mapping) else affected_sf
    if sys_area is not None and abs(float(sys_area) - pv["gross_SF"]) <= 1e-6:
        return float(sys_area)
    return pv["gross_SF"]


def _with_additional(recon, pv, measured) -> None:
    """Add the view's ADDITIONAL field lines to a field reconciliation (only when there are any: otherwise byte-identical)."""
    if pv and pv["additional"]:
        recon.update(basis=FIELD_BASIS_PHYSICAL_LINES, measured_category=round(measured, 4),
                     additional_lines=[dict(a) for a in pv["additional"]], additional_SQ=pv["additional_SQ"],
                     category=round(measured + pv["additional_SQ"], 4))


def _mixed_receipts(module2_result) -> dict:
    """{(category_id, item casefold): {...}} for every NON-field line of every RELEASED mixed run (the shake side's starter / metal and
    the strip, which carry no field-material receipt: the existing echo identity of a run's own line), with its unrounded quantity in
    the line's own base (SF for an SQ line, LF for an LF line) — the engine's echo is the ONE source. FRAME MB01d-K9 r1e C5: a run's
    FIELD line (the membrane tie-in) is keyed by the RUN itself, never by its words — `.runs` {run id: {...}} (scope_contract.
    field_run_id) — and `.field` carries the issued field-material inventory. RAISES on any doubt."""
    from scope_contract import field_run_id
    echo = (module2_result.get("pitch_break_transitions") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "pitch_break_transitions", ())) or ()
    fids = frozenset(field_category_ids())
    out, runs = {}, {}
    for e in echo:
        mx = e.get("mixed") if isinstance(e, Mapping) else None
        lines = list((mx or {}).get("lines") or ())
        if not lines:
            continue
        if e.get("status") != "BILLED" or mx.get("status") != "OK":
            raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} echoes lines but is not a released run "
                             f"({e.get('status')!r} / {mx.get('status')!r}); no required quantity is produced from it.")
        for ln in lines:
            cat, item, qty, unit = str(ln[0]), str(ln[1]), float(ln[2]), str(ln[3])
            if cat in fids and unit == "SQ":
                raw, base = float(mx["tie_in_SF"]), "SF"
            elif cat == EXTRA_BASE_CATEGORY and unit == "SQ":
                raw, base = float(mx["strip_SF_membrane"]) + float(mx["strip_SF_shake"]), "SF"
            elif cat in _MIXED_LF_PARTS and unit == "LF":
                raw, base = float(mx[_MIXED_LF_PARTS[cat]]), "LF"
            else:
                raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} echoes a {cat} line in {unit} that has no "
                                 f"receipt here; no required quantity is produced from it.")
            line_q = round(raw / 100.0, 4) if base == "SF" else round(raw, 2)
            if abs(line_q - qty) > 1e-9:
                raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r}'s {cat} line ({qty} {unit}) is not its own "
                                 f"unrounded receipt ({raw} {base}) rounded; no required quantity is produced from it.")
            rec = {"raw": raw, "base": base, "qty": qty, "unit": unit, "lead": str(mx.get("lead")),
                   "structure_id": str(e.get("structure_id") or "")}
            if cat in fids:                               # FRAME MB01d-K9 r1e C5: the run's own identity, never its words
                rid = field_run_id(mx.get("run") or ())
                if not rid or rid in runs:
                    raise ValueError(f"FRAME: the mixed run {mx.get('lead')!r} has no run identity of its own, or shares one; no "
                                     f"required quantity is produced from it.")
                runs[rid] = dict(rec, category_id=cat)
                continue
            key = (cat, item.strip().casefold())
            if key in out:
                raise ValueError(f"FRAME: two mixed-transition lines share the words of {item!r}; their runs cannot be told "
                                 f"apart, so no required quantity is produced from them.")
            out[key] = rec
    out = _MixedReceipts(out)                         # FRAME MB01d-K9 r1e: the same mapping, plus the field receipts
    out.runs = runs                                   # FRAME MB01d-K9 r1e C5: the field runs, by run identity
    if out or runs:
        out.field = _field_facet_receipts(module2_result)
    return out


def _view_tie_ins(required_lines) -> list:
    """FRAME MB01d-K9 r1e C5: every MIXED_TIE_IN field-material receipt of ONE view's lines, in line order: [(category, line item,
    receipt)]. Read from the lines' own typed receipts — never from their words."""
    from scope_contract import FIELD_ROLE_MIXED_TIE_IN
    out = []
    for ln in required_lines or ():
        get = ln.get if isinstance(ln, Mapping) else (lambda k, _l=ln: getattr(_l, k, None))
        rc = list(get("field_receipts") or ()) or ([get("field_receipt")] if get("field_receipt") is not None else [])
        out += [(str(get("category_id")), str(get("item") or get("category_id")), r) for r in rc
                if getattr(r, "role", None) == FIELD_ROLE_MIXED_TIE_IN]
    return out


def _canonical_mixed_required(required, required_totals, required_lines, receipts, affected_sf, structure_id=None) -> dict:
    """Make each mixed category's keyed quantity in ONE view canonical (see the banner). Mutates `required` /
    `required_totals`; returns {category_id: reconciliation} for the view ({} and untouched when it holds no mixed line)."""
    runs = dict(getattr(receipts, "runs", None) or {})
    if (not receipts and not runs) or not isinstance(required, dict):
        return {}
    fids = frozenset(field_category_ids())
    lines = list(required_lines or ())
    recon = {}
    # FRAME MB01d-K9 r1e c3 (F-K9R1E-C2-RECEIPT-01): each released receipt of this view is consumed EXACTLY ONCE, by identity. A
    # receipt matched by two lines, or a released receipt of this view with no line in it, RAISES. Distinct runs (distinct receipts,
    # whatever their quantities) each count once; nothing is merged by text or quantity here. A NON-field line (starter, metal, strip:
    # no typed receipt) is identified by its category and its own line words, which name the run; FRAME MB01d-K9 r1e C5: a FIELD
    # line's tie-in is identified by its typed receipt's RUN (scope_contract.field_run_id), never by its words.
    _view_rcpt = {k for k, r in receipts.items() if structure_id is None or r["structure_id"] == str(structure_id)}
    _used = []
    for _c in sorted({k[0] for k in receipts}):
        _used += [(_c, str(i).strip().casefold()) for i, _q, _u in _rc_required_items(lines, _c)
                  if (_c, str(i).strip().casefold()) in receipts]
    _ties = [(c, i, r) for c, i, r in _view_tie_ins(lines) if c in fids]
    _used_runs = [r.run_id for _c, _i, r in _ties]
    _twice = sorted({k[1] for k in _used if _used.count(k) > 1} | {f"RUN {k}" for k in _used_runs if _used_runs.count(k) > 1})
    if _twice:
        raise ValueError(f"FRAME: one released mixed-transition receipt is matched by more than one line of this view ({_twice}); a "
                         f"receipt is consumed once, so no required quantity is produced.")
    _view_runs = {k for k, r in runs.items() if structure_id is None or r["structure_id"] == str(structure_id)}
    _unused = sorted(k[1] for k in _view_rcpt - set(_used)) + sorted(f"RUN {k}" for k in _view_runs - set(_used_runs))
    if _unused:
        raise ValueError(f"FRAME: released mixed-transition receipt(s) {_unused} have no line in this view; no required quantity is "
                         f"produced.")
    _stray = sorted(f"RUN {k}" for k in set(_used_runs) - set(runs))
    if _stray:
        raise ValueError(f"FRAME: tie-in receipt(s) {_stray} name no released mixed-transition run; no required quantity is "
                         f"produced.")
    for cat in sorted({k[0] for k in receipts} | {r["category_id"] for r in runs.values()}):
        if cat in fids:
            mine = [(i, float(r.qty), "SQ") for c, i, r in _ties if c == cat]
            rec = [runs[r.run_id] for c, _i, r in _ties if c == cat]
            _rq = [float(r.qty) for c, _i, r in _ties if c == cat]
        else:
            mine = [(i, q, u) for i, q, u in _rc_required_items(lines, cat) if (cat, str(i).strip().casefold()) in receipts]
            rec = [receipts[(cat, str(i).strip().casefold())] for i, _q, _u in mine]
            _rq = [q for _i, q, _u in mine]
        if not mine:
            continue
        ent = required.get(cat)
        if not isinstance(ent, dict):
            raise ValueError(f"FRAME: the view holds mixed-transition {cat} lines but no keyed {cat} entry; no required "
                             f"quantity is produced.")
        for (i, _q, _u), q, r in zip(mine, _rq, rec):
            if structure_id is not None and r["structure_id"] != str(structure_id):
                raise ValueError(f"FRAME: the mixed-transition line {i!r} belongs to {r['structure_id']!r}, not to the "
                                 f"view of {structure_id!r}; no required quantity is produced.")
            if q is None or abs(float(q) - r["qty"]) > 1e-9:
                raise ValueError(f"FRAME: the mixed-transition line {i!r} in this view ({q}) is not the run's own line "
                                 f"({r['qty']}); no required quantity is produced.")
        raw = sum(r["raw"] for r in rec)
        shown = round(sum(float(q) for _i, q, _u in mine), 4)
        keyed = float(ent.get("comparison_quantity") or 0.0)
        runs_led = sorted({r["lead"] for r in rec})
        if cat in fids:
            pv = None
            if _field_basis(ent, cat) == FIELD_BASIS_PHYSICAL_LINES:       # FRAME MB01d-K9 r1e: decomposed once (banner)
                pv = _physical_field_view(cat, lines, getattr(receipts, "field", None), structure_id)
                if abs(pv["stated_total"] - keyed) > 1e-6 or abs(pv["tie_stated"] - shown) > 1e-6:
                    raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is not this view's own physical lines "
                                     f"({pv['stated_total']}); no required quantity is produced.")
                area = _own_area(pv, affected_sf, cat)                    # the receipt-backed measured subset only
                keyed = round(float(area) / 100.0, 4)
            else:
                sys_id = system_for_field_category(cat)
                area = affected_sf.get(sys_id) if isinstance(affected_sf, Mapping) else affected_sf
            if area is None or abs(round(float(area) / 100.0, 4) - keyed) > 1e-9:
                raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is not this view's own field area ({area} SF); "
                                 f"no required quantity is produced.")
            new = round((float(area) + raw) / 100.0, 4)
            recon[cat] = {"kind": "FIELD_PLUS_TIE_IN", "unit": "SQ", "runs": runs_led,
                          "field_SF": round(float(area), 6), "field_SQ": round(keyed, 4),
                          "mixed_lines": [float(q) for _i, q, _u in mine], "mixed_lines_sum": shown,
                          "mixed_raw": round(raw, 6), "mixed_raw_base": "SF", "mixed_canonical": round(raw / 100.0, 4),
                          "other": round(keyed, 4), "category": new,
                          "reconciled": round(new - round(keyed + shown, 4), 4)}
            _with_additional(recon[cat], pv, new)                   # FRAME MB01d-K9 r1e: each additional line once
            new = recon[cat]["category"]
            if pv is not None:
                ent["field_reconciled"] = "ADDITIONAL" if pv["additional"] else "MEASURED_ONLY"                     # its words are the reconciliation's (module3_caller)
        else:
            base = rec[0]["base"]
            if any(r["base"] != base for r in rec):
                raise ValueError(f"FRAME: the mixed-transition {cat} lines mix units; no required quantity is produced.")
            canonical = round(raw / 100.0, 4) if base == "SF" else round(raw, 2)
            new = round((keyed - shown) + canonical, 4)      # (left to right, as written; a distinct anchor)
            recon[cat] = {"kind": "LINES", "unit": rec[0]["unit"], "runs": runs_led,
                          "mixed_lines": [float(q) for _i, q, _u in mine], "mixed_lines_sum": shown,
                          "mixed_raw": round(raw, 6), "mixed_raw_base": base, "mixed_canonical": canonical,
                          "other": round(keyed - shown, 4), "category": new, "reconciled": round(canonical - shown, 4)}
            if isinstance(required_totals, dict) and cat in required_totals:
                required_totals[cat] = new
        ent["comparison_quantity"] = new
    return recon


def _surface_mixed_rounding(comparison: Optional[Mapping[str, Any]], recon: Optional[Mapping[str, Any]]):
    """Carry ONE view's mixed reconciliation onto its rows (the mixed row's `field_repair`, the strip row's `extra_base`) and,
    for a view without comparison rows (required scope only), onto the view itself. Mutates and returns `comparison`; inert
    without a reconciliation."""
    if not isinstance(comparison, dict) or not recon:
        return comparison
    for ln in (comparison.get("lines") or []):
        if not isinstance(ln, dict) or ln.get("category_id") not in recon:
            continue
        holder = ln.get("field_repair") if isinstance(ln.get("field_repair"), dict) else ln.get("extra_base")
        if not isinstance(holder, dict):
            raise ValueError(f"FRAME: the {ln.get('category_id')} row holds mixed-transition quantities but is not stated "
                             f"as not compared ({ln.get('state')!r}); no comparison is produced from it.")
        holder["mixed_rounding"] = dict(recon[ln["category_id"]])
    comparison["mixed_rounding"] = {k: dict(v) for k, v in recon.items()}
    return comparison



# ======================================================================================================================
# FRAME MB-01b Q4-EDGE r1 — THE PERIMETER EDGE ASSEMBLY IN THE COMPARISON (Owner field ruling MB-01 Q4 / Q5; Q4-EDGE r1 build
# authorization 2026-12-01)
#
# A released edge run bills, in its covering's own words, its ONE metal (drip edge or gutter apron, by its confirmed operation),
# the roofing mastic along it and — Method 2 — the stripping ply. Which required items are edge-assembly items, and their
# UNROUNDED quantities, are read from the engine's own receipts (module2 echo `edge_assemblies`, each BILLED run's `receipts`),
# never from a text pattern held here. So, in every view (one building, each building, pooled, required scope only):
#   * the category figure is canonical: the view's edge-assembly share of a category is its runs' unrounded quantities summed
#     ONCE per (category, operation, unit) and rounded once, in place of the sum of the rounded per-run shares; every other line
#     of the category (an ordinary drip edge on another facet) keeps exactly its stated quantity. A receipt that does not
#     reproduce its run's own line, a run of another structure, a view whose lines do not hold the receipted share, or a line
#     of a pending / held / unknown run RAISES: no figure is guessed (`edge_rounding` states the reconciliation);
#   * every row of a view holding an edge-assembly item is NEVER MATCHED, missing, a shortfall, a delta or an operation
#     agreement — not even with a hand-mapped equal carrier line: it is the existing physical-item non-agreement state
#     (MODBIT_FIELD_REPAIR_NOT_COMPARED), carrying `edge_items` (each run's provenance: structure, run, method, metal,
#     operation, width, raw quantity), every required item of the id, the carrier quantity as read and any stated exclusion.
#     A row already stated not compared for another detail (a splice's drip edge) keeps that statement and gains the edge items.
# A view with no edge-assembly item is left exactly as before. No price field is read, no code mapped (the mastic's reference
# `RFG SEAL` stays unverified), no oracle / keying / Layer A behaviour changed.
EDGE_ASSEMBLY_STATE = FIELD_REPAIR_STATE
EDGE_ASSEMBLY_PRICING = "PHYSICAL_ITEM_UNPRICED"


def _edge_receipts_all(module2_result) -> list:
    """Every RAW receipt of every BILLED edge run (the engine's echo is the ONE source). RAISES on any doubt."""
    echo = (module2_result.get("edge_assemblies") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "edge_assemblies", ())) or ()
    out = []
    for e in echo:
        if not isinstance(e, Mapping):
            raise ValueError("FRAME: an edge-assembly echo entry is not a record; no required quantity is produced.")
        rc, lines = list(e.get("receipts") or ()), list(e.get("lines") or ())
        if not rc and not lines:
            continue
        if e.get("status") != "BILLED" or len(rc) != len(lines):
            raise ValueError(f"FRAME: the edge run {e.get('run_id')!r} echoes lines but is not a released run with one receipt "
                             f"per line ({e.get('status')!r}); no required quantity is produced from it.")
        for r, ln in zip(rc, lines):
            cat, item, qty, unit = str(ln[0]), str(ln[1]), float(ln[2]), str(ln[3])
            raw = float(r.get("raw"))
            want = round(raw / 100.0, 4) if (unit == "SQ" and r.get("raw_unit") == "SF") else \
                (round(raw, 2) if (unit == "LF" and r.get("raw_unit") == "LF") else None)
            if (want is None or r.get("category_id") != cat or r.get("item") != item or r.get("unit") != unit
                    or abs(want - qty) > 1e-9 or abs(float(r.get("qty")) - qty) > 1e-9
                    or r.get("run_id") != e.get("run_id") or str(r.get("structure_id") or "") != str(e.get("structure_id") or "")):
                raise ValueError(f"FRAME: the edge run {e.get('run_id')!r}'s {cat} line ({qty} {unit}) is not its own "
                                 f"unrounded receipt rounded; no required quantity is produced from it.")
            out.append({**dict(r), "edge_type": e.get("edge_type"), "host_face_id": e.get("host_face_id"),
                        "designator": e.get("designator")})
    keys = [(r["run_id"], r["category_id"]) for r in out]
    if len(keys) != len(set(keys)):
        raise ValueError("FRAME: an edge run carries two receipts of one category; no required quantity is produced.")
    return out


def _canonical_edge_required(required, required_totals, required_lines, receipts, structure_id=None) -> dict:
    """Make each edge-assembly category's keyed quantity in ONE view canonical (see the banner). Mutates `required` /
    `required_totals`; returns {category_id: reconciliation} ({} and untouched when the view holds no edge-assembly line)."""
    if not receipts or not isinstance(required, dict):
        return {}
    mine_r = [r for r in receipts if structure_id is None or str(r["structure_id"] or "") == str(structure_id)]
    lines = list(required_lines or ())
    recon = {}
    for cat in sorted({r["category_id"] for r in mine_r}):
        rec = [r for r in mine_r if r["category_id"] == cat]
        items = _rc_required_items(lines, cat)
        by_item = {}
        for r in rec:
            by_item.setdefault(str(r["item"]).strip().casefold(), []).append(r)
        for key, rs in by_item.items():
            have = [q for i, q, _u in items if str(i).strip().casefold() == key]
            share = round(sum(float(r["qty"]) for r in rs), 4)
            if len(have) != 1 or have[0] is None or float(have[0]) + 1e-6 < share:
                raise ValueError(f"FRAME: the view's {cat} line {rs[0]['item']!r} ({have}) does not hold its edge runs' own "
                                 f"lines ({share}); no required quantity is produced.")
        ent = required.get(cat)
        if not isinstance(ent, dict):
            raise ValueError(f"FRAME: the view holds edge-assembly {cat} lines but no keyed {cat} entry; no required quantity "
                             f"is produced.")
        units = {r["unit"] for r in rec}
        if len(units) != 1:
            raise ValueError(f"FRAME: the edge-assembly {cat} lines mix units; no required quantity is produced.")
        unit = units.pop()
        groups = {}
        for r in rec:
            groups.setdefault(r.get("operation"), []).append(r)
        gout, canon_total, shown = [], 0.0, 0.0
        for op in sorted(groups, key=lambda o: (o is None, str(o))):
            rs = groups[op]
            raw = sum(float(r["raw"]) for r in rs)
            base = rs[0]["raw_unit"]
            canon = round(raw / 100.0, 4) if base == "SF" else round(raw, 2)
            lsum = round(sum(float(r["qty"]) for r in rs), 4)
            gout.append({"operation": op, "runs": sorted({r["run_id"] for r in rs}), "lines": [float(r["qty"]) for r in rs],
                         "lines_sum": lsum, "raw": round(raw, 6), "raw_base": base, "canonical": canon})
            canon_total += canon
            shown += lsum
        keyed = float(ent.get("comparison_quantity") or 0.0)
        other = round(keyed - shown, 4)
        if other < -1e-6:
            raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is smaller than its edge runs' own lines ({shown}); no "
                             f"required quantity is produced.")
        new = round(other + canon_total, 4)
        recon[cat] = {"kind": "EDGE_LINES", "unit": unit, "runs": sorted({r["run_id"] for r in rec}), "groups": gout,
                      "items": [{"structure_id": r["structure_id"], "run_id": r["run_id"], "edge_type": r["edge_type"],
                                 "item": r["item"], "method": r["method"], "operation": r["operation"],
                                 "strip_width_in": r["strip_width_in"], "raw": float(r["raw"]), "raw_unit": r["raw_unit"],
                                 "qty": float(r["qty"]), "unit": r["unit"]} for r in rec],
                      "edge_lines_sum": round(shown, 4), "edge_canonical": round(canon_total, 4), "other": other,
                      "category": new, "reconciled": round(canon_total - shown, 4)}
        if isinstance(required_totals, dict) and cat in required_totals:
            required_totals[cat] = new
        ent["comparison_quantity"] = new
    return recon


def _surface_edge_assembly(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], receipts, recon,
                           structure_id=None):
    """Re-express every row of ONE view holding an edge-assembly item as not compared (EDGE_ASSEMBLY_STATE) and carry the
    view's reconciliation (`edge_rounding`) onto it and onto the view. Mutates and returns `comparison`; inert otherwise."""
    if not isinstance(comparison, dict) or not receipts:
        return comparison
    mine_r = [r for r in receipts if structure_id is None or str(r["structure_id"] or "") == str(structure_id)]
    if not mine_r:
        return comparison
    required_lines = list(required_lines or ())
    cats = {r["category_id"] for r in mine_r}
    from category_display_names import category_display_name as _label   # the package's own words for the id
    for ln in (comparison.get("lines") or []):
        if not isinstance(ln, dict) or ln.get("category_id") not in cats:
            continue
        cat = ln["category_id"]
        if cat not in (recon or {}):
            raise ValueError(f"FRAME: the {cat} row holds edge-assembly items but carries no reconciliation; no comparison is "
                             f"produced from it.")
        edge_items = [{"structure_id": r["structure_id"], "run_id": r["run_id"], "edge_type": r["edge_type"],
                       "host_face_id": r["host_face_id"], "designator": r["designator"], "item": r["item"],
                       "method": r["method"], "operation": r["operation"], "strip_width_in": r["strip_width_in"],
                       "raw": float(r["raw"]), "raw_unit": r["raw_unit"], "qty": float(r["qty"]), "unit": r["unit"]}
                      for r in mine_r if r["category_id"] == cat]
        holder = ln.get("field_repair") if (ln.get("state") == EDGE_ASSEMBLY_STATE
                                             and isinstance(ln.get("field_repair"), dict)) else None
        if holder is None:
            cq, cu = _rc_carrier_read(ln)
            holder = ln["field_repair"] = {
                "category_id": cat, "category_label": str(_label(cat)),
                "required_items": _rc_required_items(required_lines, cat),
                "pricing": EDGE_ASSEMBLY_PRICING, "carrier_quantity": cq, "carrier_unit": cu,
                "carrier_excluded_text": (ln.get("exclusion_source_text")
                                          if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None)}
            ln["state"] = EDGE_ASSEMBLY_STATE
            ln["row_citation"] = _view_citations(required_lines, cat)
            ln["approved_quantity"], ln["approved_unit"] = cq, cu
            for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                      "exclusion_reason", "exclusion_source_text"):
                ln.pop(k, None)
            ln["required_operation"] = None
            ln["carrier_operation"] = None
            ln["operation_match"] = None
        holder["edge_items"] = edge_items
        holder["edge_rounding"] = dict(recon[cat])
        ln["required_quantity"] = recon[cat]["category"]
    comparison["edge_rounding"] = {k: dict(v) for k, v in (recon or {}).items()}
    return comparison


# FRAME MB-01b Q2-VALLEY r1 — THE MODIFIED-BITUMEN VALLEY ASSEMBLY IN THE COMPARISON (Owner field ruling MB-01 Q2; cap-lap ruling
# 2026-12-01; Q2-VALLEY r1 build authorization)
#
# A released valley run (both facets MODBIT, both replaced) bills on each host facet, in the covering's own words, its share of
# the 36 in valley BASE ply, of the valley CAP ply and of the field BASE sheet under the exposed channel; the host's field line
# is the PAIRED field (base + cap) — the facet less its channel. Which required items are valley items, and their UNROUNDED
# areas, are read from the engine's own receipts (module2 echo `valley_assemblies`, each BILLED run's `receipts` and per-host
# facts), never from a text pattern held here. So, in every view (one building, each building, pooled, required scope only):
#   * each valley ply category's figure is canonical: its runs' unrounded SF summed ONCE and rounded once (4 dp SQ), in place
#     of the sum of the rounded per-facet lines; a receipt that does not reproduce its line, a run of another structure or a
#     view whose lines do not hold the receipted share RAISES — no figure is guessed (`valley_rounding` states it);
#   * the field covering row (keyed by the view's own affected area, an area sentinel left untouched everywhere else) is
#     reconciled to the paired field: the view's area (with any mixed tie-in already reconciled into it) LESS the valley
#     channels' unrounded SF, rounded once. The channel's field base is its own row; nothing is counted twice;
#   * every such row is NEVER MATCHED, missing, a shortfall, a delta or an operation agreement — not even with a hand-mapped
#     equal carrier line: the existing physical-item non-agreement state (MODBIT_FIELD_REPAIR_NOT_COMPARED), carrying
#     `valley_items` (each run's provenance: structure, run, facet, cap width, lap, channel, raw SF, line) and the carrier
#     quantity as read. A row already stated not compared for another detail keeps that statement and gains the valley items.
# A view with no valley item is left exactly as before. No price field is read, no code mapped, no oracle / keying / Layer A
# behaviour changed.
VALLEY_ASSEMBLY_STATE = FIELD_REPAIR_STATE
VALLEY_ASSEMBLY_PRICING = "PHYSICAL_ITEM_UNPRICED"
VALLEY_PLY_CATEGORIES = ("MODBIT_VALLEY_BASE_SHEET", "MODBIT_VALLEY_CAP_SHEET", "MODBIT_VALLEY_CHANNEL_FIELD_BASE")


def _valley_receipts_all(module2_result):
    """(ply receipts, field-host records) of every BILLED valley run (the engine's echo is the ONE source). RAISES on doubt."""
    echo = (module2_result.get("valley_assemblies") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "valley_assemblies", ())) or ()
    plies, hosts = [], []
    for e in echo:
        if not isinstance(e, Mapping):
            raise ValueError("FRAME: a valley-assembly echo entry is not a record; no required quantity is produced.")
        rc, lines = list(e.get("receipts") or ()), list(e.get("lines") or ())
        if not rc and not lines:
            if e.get("status") == "BILLED":
                raise ValueError(f"FRAME: the valley run {e.get('run_id')!r} is released but carries no lines; no required "
                                 f"quantity is produced from it.")
            continue
        if e.get("status") != "BILLED" or len(rc) != len(lines) or not isinstance(e.get("facts"), Mapping) \
                or not isinstance(e.get("hosts"), (list, tuple)):
            raise ValueError(f"FRAME: the valley run {e.get('run_id')!r} echoes lines but is not a released run with one "
                             f"receipt per line ({e.get('status')!r}); no required quantity is produced from it.")
        f = e["facts"]
        for r, ln in zip(rc, lines):
            cat, item, qty, unit = str(ln[0]), str(ln[1]), float(ln[2]), str(ln[3])
            raw = float(r.get("raw"))
            if (cat not in VALLEY_PLY_CATEGORIES or unit != "SQ" or r.get("raw_unit") != "SF" or r.get("category_id") != cat
                    or r.get("item") != item or r.get("unit") != unit or abs(round(raw / 100.0, 4) - qty) > 1e-9
                    or abs(float(r.get("qty")) - qty) > 1e-9 or r.get("run_id") != e.get("run_id")
                    or str(r.get("structure_id") or "") != str(e.get("structure_id") or "")
                    or str(r.get("host_face_id")) != str(ln[4]) or str(ln[4]) not in [str(h) for h in e["host_face_ids"]]
                    or float(r.get("cap_width_in")) != float(f["cap_width_in"]) or float(r.get("lap_in")) != float(f["lap_in"])
                    or float(r.get("channel_in")) != float(f["channel_in"])):
                raise ValueError(f"FRAME: the valley run {e.get('run_id')!r}'s {cat} line ({qty} {unit}) is not its own "
                                 f"unrounded receipt rounded; no required quantity is produced from it.")
            plies.append(dict(r))
        seen = set()
        for ph in e["hosts"]:
            fid = str(ph["face_id"])
            if fid in seen or fid not in [str(h) for h in e["host_face_ids"]]:
                raise ValueError(f"FRAME: the valley run {e.get('run_id')!r} names facet {fid!r} twice or off its run; no "
                                 f"required quantity is produced.")
            seen.add(fid)
            fsf, csf = float(ph["facet_SF"]), float(ph["channel_SF"])
            if not 0.0 < csf < fsf:
                raise ValueError(f"FRAME: the valley run {e.get('run_id')!r}'s channel on facet {fid} ({csf} SF) is not "
                                 f"inside the facet ({fsf} SF); no required quantity is produced.")
            # FRAME MB-01b Q2-VALLEY r1a: each released run-facet carries exactly one receipt of each ply, and its channel
            # receipt IS the channel the facet's paired field omits (missing, duplicate or altered -> RAISES)
            mine = {r["category_id"]: r for r in plies if r["run_id"] == e.get("run_id") and str(r["host_face_id"]) == fid}
            got = sorted(r["category_id"] for r in plies if r["run_id"] == e.get("run_id") and str(r["host_face_id"]) == fid)
            if got != sorted(VALLEY_PLY_CATEGORIES) or \
                    abs(float(mine["MODBIT_VALLEY_CHANNEL_FIELD_BASE"]["raw"]) - csf) > 1e-6:
                raise ValueError(f"FRAME: the valley run {e.get('run_id')!r}'s receipts on facet {fid} ({got}) are not one "
                                 f"base, one cap and one channel base matching its measured channel; no required quantity is "
                                 f"produced.")
            hosts.append({"run_id": str(e["run_id"]), "structure_id": str(e.get("structure_id") or ""),
                          "system_id": e.get("system_id"), "host_face_id": fid,
                          "designator": str(ph.get("designator") or fid), "facet_SF": fsf, "channel_SF": csf,
                          "paired_SF": fsf - csf, "paired_qty": round((fsf - csf) / 100.0, 4),
                          "cap_width_in": float(f["cap_width_in"]), "lap_in": float(f["lap_in"]),
                          "channel_in": float(f["channel_in"])})
    keys = [(r["run_id"], r["host_face_id"], r["category_id"]) for r in plies]
    if len(keys) != len(set(keys)):
        raise ValueError("FRAME: a valley run carries two receipts of one category on one facet; no required quantity is "
                         "produced.")
    out = {"plies": plies, "hosts": hosts, "facets": _valley_facets(hosts)}
    if plies or hosts:                                # FRAME MB01d-K9 r1e: the field receipts for a physical-basis field figure
        out["field"] = _field_facet_receipts(module2_result)
    return out


def _valley_facets(hosts):
    """FRAME MB-01b Q2-VALLEY r1a (F-Q2-SHARED-HOST-01): the valley hosts grouped by PHYSICAL facet — one record per (structure,
    covering, facet), whatever number of runs it hosts: its area ONCE, the channels of all its runs (each run's own, kept as
    provenance), and the paired field = facet less every channel on it. The run-level records stay `hosts` (provenance only;
    never summed for area). RAISES when one facet is stated twice with different facts or its channels leave no paired field."""
    out: dict = {}
    for h in hosts:
        k = (h["structure_id"], str(h["system_id"]), h["host_face_id"])
        rec = out.get(k)
        if rec is None:
            rec = out[k] = {"structure_id": h["structure_id"], "system_id": h["system_id"], "host_face_id": h["host_face_id"],
                            "designator": h["designator"], "facet_SF": h["facet_SF"], "channels": []}
        elif abs(rec["facet_SF"] - h["facet_SF"]) > 1e-6 or rec["designator"] != h["designator"]:
            raise ValueError(f"FRAME: facet {h['host_face_id']} is stated with different facts by two valley runs "
                             f"({rec['facet_SF']} / {h['facet_SF']} SF); no required quantity is produced.")
        if any(c["run_id"] == h["run_id"] for c in rec["channels"]):
            raise ValueError(f"FRAME: valley run {h['run_id']} is stated twice on facet {h['host_face_id']}; no required "
                             f"quantity is produced.")
        rec["channels"].append({k2: h[k2] for k2 in ("run_id", "cap_width_in", "lap_in", "channel_in", "channel_SF")})
    facets = []
    for rec in out.values():
        rec["channels"].sort(key=lambda c: str(c["run_id"]))
        ch = sum(c["channel_SF"] for c in rec["channels"])
        if not 0.0 < ch < rec["facet_SF"]:
            raise ValueError(f"FRAME: the valley channels on facet {rec['host_face_id']} ({ch} SF) leave no paired field on "
                             f"it ({rec['facet_SF']} SF); no required quantity is produced.")
        runs = [c["run_id"] for c in rec["channels"]]
        one = lambda key: (rec["channels"][0][key] if len({c[key] for c in rec["channels"]}) == 1 else None)  # noqa: E731
        rec.update(run_id=", ".join(runs), runs=runs, channel_SF=ch, paired_SF=rec["facet_SF"] - ch,
                   paired_qty=round((rec["facet_SF"] - ch) / 100.0, 4), cap_width_in=one("cap_width_in"),
                   lap_in=one("lap_in"), channel_in=one("channel_in"))
        facets.append(rec)
    return facets


def _one_field_figure(mr, channel_sf, new, hosts):
    """FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F3, Director r1b contract RB02): ONE view whose field covering row carries BOTH a
    released mixed tie-in (R3c) and released valley channels (Q2) has ONE required field figure: the view's raw field area
    + the tie-in - every released channel (once per physical facet), rounded ONCE — the figure the valley reconciliation
    keys. The mixed reconciliation (built first) is COMPLETED in place so the row, its mixed sentence and its valley sentence
    all state that figure: the channel terms are added and the field + tie-in figure is kept only as the labelled
    pre-channel subtotal. Mutates `mr`; RAISES on a reconciliation that is not the plain field + tie-in kind (never
    reconciled twice) or whose arithmetic does not give `new`."""
    if mr.get("kind") != "FIELD_PLUS_TIE_IN":
        raise ValueError(f"FRAME: the field covering's mixed reconciliation is {mr.get('kind')!r}, not the field plus tie-in "
                         f"the valley channels are taken from; no required quantity is produced.")
    pre = float(mr.get("measured_category", mr["category"]))   # FRAME MB01d-K9 r1e: the measured subset (additional lines apart)
    field_sf, tie_sf = float(mr["field_SF"]), float(mr["mixed_raw"])
    if abs(round((field_sf + tie_sf) / 100.0, 4) - pre) > 1e-9 or \
            abs((field_sf + tie_sf - float(channel_sf)) / 100.0 - new) > 0.00005 + 1e-9:
        raise ValueError(f"FRAME: the field covering's figures do not reconcile (field {field_sf} + tie-in {tie_sf} - "
                         f"channel {channel_sf} SF vs {new} SQ); no required quantity is produced.")
    ch_sq = round(float(channel_sf) / 100.0, 4)
    mr.update(kind="FIELD_PLUS_TIE_IN_LESS_VALLEY_CHANNEL", pre_channel_category=round(pre, 4),
              valley_runs=sorted({r for h in hosts for r in h["runs"]}, key=str),
              valley_channel_SF=round(float(channel_sf), 6), valley_channel_SQ=ch_sq, category=new,
              reconciled=round(new - round(float(mr["field_SQ"]) + float(mr["mixed_lines_sum"]) - ch_sq, 4), 4))
    if "additional_lines" in mr:                                # FRAME MB01d-K9 r1e: each additional line once, after
        mr.update(measured_category=new, category=round(new + float(mr["additional_SQ"]), 4))


def _canonical_valley_required(required, required_totals, required_lines, receipts, affected_sf, mixed_recon=None,
                               structure_id=None) -> dict:
    """Make each valley category's keyed quantity in ONE view canonical, and reconcile the view's field covering row to the
    paired field (see the banner). Mutates `required` / `required_totals` (never the field row's area sentinel total);
    returns {category_id: reconciliation} ({} and untouched when the view holds no valley line)."""
    if not receipts or not isinstance(required, dict):
        return {}
    mine = lambda r: structure_id is None or str(r["structure_id"] or "") == str(structure_id)   # noqa: E731
    plies = [r for r in receipts["plies"] if mine(r)]
    run_hosts = [h for h in receipts["hosts"] if mine(h)]
    # FRAME MB-01b Q2-VALLEY r1a: the area arithmetic is by PHYSICAL facet (one record per facet, every run's channel on it)
    hosts = [h for h in (receipts.get("facets") if "facets" in receipts else _valley_facets(receipts["hosts"])) if mine(h)]
    if not plies and not hosts:
        return {}
    lines = list(required_lines or ())
    recon = {}
    for cat in VALLEY_PLY_CATEGORIES:
        rec = [r for r in plies if r["category_id"] == cat]
        if not rec:
            continue
        items = _rc_required_items(lines, cat)
        by_item = {}
        for r in rec:
            by_item.setdefault(str(r["item"]).strip().casefold(), []).append(r)
        for key, rs in by_item.items():
            have = [q for i, q, _u in items if str(i).strip().casefold() == key]
            share = round(sum(float(r["qty"]) for r in rs), 4)
            if len(have) != 1 or have[0] is None or abs(float(have[0]) - share) > 1e-6:
                raise ValueError(f"FRAME: the view's {cat} line {rs[0]['item']!r} ({have}) is not its valley runs' own lines "
                                 f"({share}); no required quantity is produced.")
        ent = required.get(cat)
        if not isinstance(ent, dict):
            raise ValueError(f"FRAME: the view holds valley {cat} lines but no keyed {cat} entry; no required quantity is "
                             f"produced.")
        raw = sum(float(r["raw"]) for r in rec)
        shown = round(sum(float(r["qty"]) for r in rec), 4)
        canon = round(raw / 100.0, 4)
        keyed = float(ent.get("comparison_quantity") or 0.0)
        other = round(keyed - shown, 4)
        if abs(other) > 1e-6:
            raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is not exactly its valley runs' own lines ({shown}); "
                             f"no required quantity is produced.")
        recon[cat] = {"kind": "VALLEY_LINES", "unit": "SQ", "runs": sorted({r["run_id"] for r in rec}, key=str),
                      "lines": [float(r["qty"]) for r in rec], "lines_sum": shown, "raw": round(raw, 6), "raw_base": "SF",
                      "canonical": canon, "category": canon, "reconciled": round(canon - shown, 4),
                      "items": [{k: r[k] for k in ("structure_id", "run_id", "host_face_id", "item", "raw", "raw_unit", "qty",
                                                   "unit", "cap_width_in", "lap_in", "channel_in")} for r in rec]}
        if isinstance(required_totals, dict) and cat in required_totals:
            required_totals[cat] = canon
        ent["comparison_quantity"] = canon
    if hosts:
        fids = frozenset(field_category_ids())
        cats = {c for c in fids if system_for_field_category(c) in {h["system_id"] for h in hosts}}
        if len(cats) != 1:
            raise ValueError(f"FRAME: the valley hosts' field covering is not one keyed field id ({sorted(cats)}); no required "
                             f"quantity is produced.")
        cat = cats.pop()
        ent = required.get(cat)
        if not isinstance(ent, dict):
            raise ValueError(f"FRAME: the view holds valley hosts but no keyed {cat} entry; no required quantity is produced.")
        sys_id = system_for_field_category(cat)
        area = affected_sf.get(sys_id) if isinstance(affected_sf, Mapping) else affected_sf
        keyed = float(ent.get("comparison_quantity") or 0.0)
        mr = (mixed_recon or {}).get(cat)
        pv = None
        if _field_basis(ent, cat) == FIELD_BASIS_PHYSICAL_LINES:            # FRAME MB01d-K9 r1e: decomposed once (banner)
            pv = _physical_field_view(cat, lines, receipts.get("field"), structure_id)
            if abs(keyed - (float(mr["category"]) if isinstance(mr, Mapping) else pv["stated_total"])) > 1e-6 \
                    or (isinstance(mr, Mapping) and (abs(pv["tie_stated"] - float(mr["mixed_lines_sum"])) > 1e-6
                                                     or abs(pv["additional_SQ"] - float(mr.get("additional_SQ", 0.0))) > 1e-9)) \
                    or (not isinstance(mr, Mapping) and pv["tie_stated"] > 0):
                raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is not this view's own physical lines, once each "
                                 f"({pv['stated_total']}); no required quantity is produced.")
            area = _own_area(pv, affected_sf, cat)                          # the receipt-backed measured subset only
            keyed = round((float(area) + (float(mr["mixed_raw"]) if isinstance(mr, Mapping) else 0.0)) / 100.0, 4)
        if area is None:
            raise ValueError(f"FRAME: the view gives no field area for {sys_id}; no required quantity is produced.")
        base_sf = float(area) + (float(mr["mixed_raw"]) if isinstance(mr, Mapping) else 0.0)
        if abs(round(base_sf / 100.0, 4) - keyed) > 1e-9:
            raise ValueError(f"FRAME: the {cat} keyed figure ({keyed}) is not this view's own field area ({base_sf} SF); no "
                             f"required quantity is produced.")
        ch = sum(h["channel_SF"] for h in hosts)
        paired_lines = [h["paired_qty"] for h in hosts]
        have = sum(float(q or 0.0) for _i, q, _u in _rc_required_items(lines, cat))
        if have + 1e-6 < round(sum(paired_lines), 4):
            raise ValueError(f"FRAME: the view's {cat} lines ({have}) do not hold the valley hosts' paired field lines "
                             f"({paired_lines}); no required quantity is produced.")
        new = round((base_sf - ch) / 100.0, 4)
        if isinstance(mr, Mapping):
            _one_field_figure(mr, ch, new, hosts)          # FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F3)
        _ply = {c: sum(float(r["raw"]) for r in plies if r["category_id"] == c) for c in VALLEY_PLY_CATEGORIES}
        _fac, _pair = sum(h["facet_SF"] for h in hosts), sum(h["paired_SF"] for h in hosts)
        if abs(_ply["MODBIT_VALLEY_CHANNEL_FIELD_BASE"] - ch) > 1e-6:
            raise ValueError(f"FRAME: the valley channels' field base ({_ply['MODBIT_VALLEY_CHANNEL_FIELD_BASE']} SF) is not "
                             f"the channel taken from the field ({ch} SF); no required quantity is produced.")
        recon[cat] = {"kind": "VALLEY_FIELD", "unit": "SQ", "runs": sorted({r for h in hosts for r in h["runs"]}, key=str),
                      "field_SF": round(base_sf, 6), "field_SQ": round(keyed, 4), "mixed": isinstance(mr, Mapping),
                      "channel_SF": round(ch, 6), "channel_SQ": round(ch / 100.0, 4), "category": new,
                      "hosts": [dict(h, channels=[dict(c) for c in h["channels"]], runs=list(h["runs"])) for h in hosts],
                      "run_hosts": [dict(h) for h in run_hosts],          # run-level provenance (never summed for area)
                      # the hosts' plies in all (unrounded SF): every base ply and every cap ply, each counted once
                      "totals": {"scope": "VALLEY_FACETS", "facets": len(hosts),
                                 "facet_SF": round(_fac, 6), "paired_SF": round(_pair, 6),
                                 "channel_base_SF": round(_ply["MODBIT_VALLEY_CHANNEL_FIELD_BASE"], 6),
                                 "valley_base_SF": round(_ply["MODBIT_VALLEY_BASE_SHEET"], 6),
                                 "valley_cap_SF": round(_ply["MODBIT_VALLEY_CAP_SHEET"], 6),
                                 "base_total_SF": round(_pair + _ply["MODBIT_VALLEY_CHANNEL_FIELD_BASE"]
                                                        + _ply["MODBIT_VALLEY_BASE_SHEET"], 6),
                                 "cap_total_SF": round(_pair + _ply["MODBIT_VALLEY_CAP_SHEET"], 6)}}
        _with_additional(recon[cat], pv, new)       # FRAME MB01d-K9 r1e: each additional line once, after the channels
        new = recon[cat]["category"]
        if pv is not None:
            ent["field_reconciled"] = "ADDITIONAL" if pv["additional"] else "MEASURED_ONLY"              # its words are the reconciliation's (module3_caller)
        ent["comparison_quantity"] = new           # the area sentinel in required_totals is left exactly as it was
    return recon


def _surface_valley_assembly(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], receipts, recon,
                             structure_id=None):
    """Re-express every row of ONE view holding a valley item (a valley ply, or the field covering of a valley host) as not
    compared (VALLEY_ASSEMBLY_STATE) and carry the view's reconciliation (`valley_rounding`) onto it and onto the view.
    Mutates and returns `comparison`; inert otherwise."""
    if not isinstance(comparison, dict) or not recon:
        return comparison
    required_lines = list(required_lines or ())
    from category_display_names import category_display_name as _label   # the package's own words for the id
    for ln in (comparison.get("lines") or []):
        if not isinstance(ln, dict) or ln.get("category_id") not in recon:
            continue
        cat = ln["category_id"]
        rc = recon[cat]
        if rc["kind"] == "VALLEY_FIELD":
            items = [{"kind": "FIELD", **{k: h[k] for k in ("structure_id", "run_id", "host_face_id", "designator",
                                                             "facet_SF", "channel_SF", "paired_SF", "paired_qty",
                                                             "cap_width_in", "lap_in", "channel_in")},
                      "runs": list(h["runs"]), "channels": [dict(c) for c in h["channels"]]} for h in rc["hosts"]]
        else:
            items = [{"kind": "PLY", **dict(i)} for i in rc["items"]]
        holder = ln.get("field_repair") if (ln.get("state") == VALLEY_ASSEMBLY_STATE
                                             and isinstance(ln.get("field_repair"), dict)) else None
        if holder is None:
            cq, cu = _rc_carrier_read(ln)
            holder = ln["field_repair"] = {
                "category_id": cat, "category_label": str(_label(cat)),
                "required_items": _rc_required_items(required_lines, cat),
                "pricing": VALLEY_ASSEMBLY_PRICING, "carrier_quantity": cq, "carrier_unit": cu,
                "carrier_excluded_text": (ln.get("exclusion_source_text")
                                          if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None)}
            ln["state"] = VALLEY_ASSEMBLY_STATE
            ln["row_citation"] = _view_citations(required_lines, cat)
            ln["approved_quantity"], ln["approved_unit"] = cq, cu
            for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                      "exclusion_reason", "exclusion_source_text"):
                ln.pop(k, None)
            ln["required_operation"] = None
            ln["carrier_operation"] = None
            ln["operation_match"] = None
        holder["valley_items"] = items
        holder["valley_rounding"] = dict(rc)
        ln["required_quantity"] = rc["category"]
    comparison["valley_rounding"] = {k: dict(v) for k, v in recon.items()}
    return comparison


@dataclass(frozen=True)
class RequiredLineForComparison:
    item: str
    category_id: str
    qty: float
    unit: str
    # v77 DEFECT 5: the label authority ("user-defined" for a user-placed, user-labelled appurtenance).
    # key_and_normalize reads this to tell a user's own label apart from the generic category item so it
    # can group by label. Additive with a default, so every existing caller is unchanged.
    citation: Optional[str] = None
    # FRAME v104d: the line's roof system, carried through. v104c's adapter dropped it, so key_and_normalize's per-line
    # read fell back to the sole package — harmless with one, a RegistryWiringError on every mixed-roof comparison.
    # Additive with a default, so every existing caller is unchanged.
    material_profile_id: Optional[str] = None
    # FRAME MB01d-K9 r1e C4: the aggregate line's field-material receipts, carried to the keying (additive; default none).
    field_receipts: tuple = ()


def _required_lines_with_item(lines: Iterable[Any]) -> Sequence[RequiredLineForComparison]:
    """Adapt Module 2 aggregate lines to the keying contract by surfacing .item."""
    out = []
    for line in lines:
        category_id = getattr(line, "category_id")
        out.append(RequiredLineForComparison(
            item=getattr(line, "item", None) or category_id,
            category_id=category_id,
            qty=float(getattr(line, "qty")),
            unit=getattr(line, "unit"),
            citation=getattr(line, "citation", None),
            material_profile_id=getattr(line, "material_profile_id", None),   # FRAME v104d
            field_receipts=tuple(getattr(line, "field_receipts", None) or ()),   # FRAME MB01d-K9 r1e C4
        ))
    return tuple(out)


def _affected_sf(module2_result: Any) -> float:
    for name in ("affected_SF_raw_total", "affected_sf_raw_total", "affected_SF", "affected_sf"):
        if hasattr(module2_result, name):
            return float(getattr(module2_result, name))
    raise ValueError("module2_result missing affected SF total")


def _aggregated_scope(module2_result: Any) -> Iterable[Any]:
    if hasattr(module2_result, "aggregated_scope"):
        return getattr(module2_result, "aggregated_scope")
    if isinstance(module2_result, Mapping) and "aggregated_scope" in module2_result:
        return module2_result["aggregated_scope"]
    raise ValueError("module2_result missing aggregated_scope")


def _aggregated_scope_by_structure(module2_result: Any) -> Sequence[Any]:
    """The per-structure required scope Module 2 already produces: ((structure_id, lines), ...), one
    entry per structure the USER SCOPED (built only from the user's confirmed events, grouped by each
    component's facet). Empty or single-entry for a single-structure roof, so the single-structure path
    below is unchanged."""
    if isinstance(module2_result, Mapping):
        return tuple(module2_result.get("aggregated_scope_by_structure", ()) or ())
    return tuple(getattr(module2_result, "aggregated_scope_by_structure", ()) or ())


def _structure_affected_sf(module2_result: Any) -> Mapping[str, float]:
    raw = (module2_result.get("structure_affected_SF", ()) if isinstance(module2_result, Mapping)
           else getattr(module2_result, "structure_affected_SF", ())) or ()
    return {str(sid): float(sf) for sid, sf in raw}


def _per_system(raw: Any, fallback: Any) -> Any:
    """{system_id: SF} from a ((system_id, SF), ...) tuple — or `fallback` (the claim-level figure) when there is none
    or any area is unattributed (""). With one system the mapping's one value IS the fallback figure (the same
    components, summed in the same order), so key_and_normalize gets today's dual; on a mixed roof the fallback
    reaches key_and_normalize's gate and raises."""
    pairs = [(str(k), float(v)) for k, v in (raw or ())]
    if not pairs or any(k == "" for k, _ in pairs):
        return fallback
    return dict(pairs)


def _system_affected_sf(module2_result: Any) -> Any:
    """FRAME v104d (QA Q1 (a)): the claim's affected SF per roof system, for key_and_normalize's dual."""
    raw = (module2_result.get("system_affected_SF", ()) if isinstance(module2_result, Mapping)
           else getattr(module2_result, "system_affected_SF", ()))
    return _per_system(raw, _affected_sf(module2_result))


def _structure_system_affected_sf(module2_result: Any) -> Mapping[str, Any]:
    """FRAME v104d (QA Q1 (a)): {structure_id: ((system_id, SF), ...)} — each structure's affected SF per roof system."""
    raw = (module2_result.get("structure_system_affected_SF", ()) if isinstance(module2_result, Mapping)
           else getattr(module2_result, "structure_system_affected_SF", ())) or ()
    return {str(sid): v for sid, v in raw}


def _structure_facet_counts(module2_result: Any) -> Mapping[str, int]:
    raw = (module2_result.get("structure_facet_counts", ()) if isinstance(module2_result, Mapping)
           else getattr(module2_result, "structure_facet_counts", ())) or ()
    return {str(sid): int(n) for sid, n in raw}


# ---- v93: TWO-FACET COMPONENTS — the operation comes from the component's OWN two facets ------------------
# Joseph, 2026-10-26: TRANSITION_FLASH (and VALLEY_METAL, "the same") is REPLACE only when BOTH of its facets are
# replaced; one facet replaced and the other repaired OR NOT AFFECTED -> R&R. module2_assembly decides each
# component's operation where its facets are known (RoofAssemblyResult.two_facet_operations); here those votes
# FILL build_comparison's existing `required_operations` hook, which _required_op_ctx already honours FIRST.
# No branch is added to the oracle. Every other category keeps the claim-level is_replacement promotion.
TWO_FACET_CATEGORIES = ("TRANSITION_FLASH", "VALLEY_METAL")


def _two_facet_votes(module2_result: Any) -> Sequence[tuple]:
    raw = (module2_result.get("two_facet_operations", ()) if isinstance(module2_result, Mapping)
           else getattr(module2_result, "two_facet_operations", ())) or ()
    return tuple(tuple(v) for v in raw)


def _two_facet_required_operations(module2_result: Any, structure_id: Optional[str] = None):
    """(required_operations, unresolved) for ONE build_comparison call — the whole roof (structure_id None)
    or one scoped structure. A category resolves only when EVERY one of its components in that scope agrees.
    When they disagree (or a component's facets could not be read) the category is NOT resolved — it is left
    out of required_operations, so it falls back to today's claim-level behaviour (no worse than v92) — and
    it is returned in `unresolved` so the disagreement is SURFACED, never silently picked."""
    by_cat: dict = {}
    for sid, cat, cid, op in _two_facet_votes(module2_result):
        if cat not in TWO_FACET_CATEGORIES:
            continue
        if structure_id is not None and str(sid) != str(structure_id):
            continue
        by_cat.setdefault(cat, []).append((str(cid), op))
    required_operations: dict = {}
    unresolved: dict = {}
    for cat, votes in by_cat.items():
        ops = {op for _cid, op in votes}
        if len(ops) == 1 and None not in ops:
            required_operations[cat] = next(iter(ops))
        else:
            unresolved[cat] = tuple(votes)
    return required_operations, unresolved


def _surface_unresolved(comparison: Mapping[str, Any], unresolved: Mapping[str, Sequence[tuple]]):
    """Mark each comparison line whose two-facet operation was NOT resolved: the components and the operation
    each one would take, and the (claim-level) operation actually used. §5 renders it as an explanation."""
    if not unresolved or not comparison:
        return comparison
    for line in comparison.get("lines", ()) or ():
        cat = line.get("category_id")
        if cat in unresolved:
            line["two_facet_unresolved"] = {
                "components": [{"component_id": cid, "operation": op} for cid, op in unresolved[cat]],
                "operation_used": line.get("required_operation"),
            }
            # FRAME RB2: the required operation is not resolved, so the claim-level default is not a basis for agreement or
            # difference. A difference from EVERY operation the components take stays stated.
            votes = {op for _cid, op in unresolved[cat]}
            ops = {o.get("operation") for o in (line.get("approved_operations") or [])} or {line.get("carrier_operation")}
            if line.get("operation_match") is not None and (None in votes or ops & votes):
                line["operation_match"] = None
                if line.get("state") == "OPERATION_DIFFERENCE":
                    _qs = line.pop("quantity_state", None)  # FRAME MB-01d INT3: the oracle's own quantity result, when it kept one
                    if isinstance(_qs, dict):
                        line.update(state=_qs["state"], tolerance_basis=_qs.get("tolerance_basis"),
                                    required_scope_difference=_qs.get("required_scope_difference"))
                    else:
                        line["state"] = "MATCHED"          # the quantity result the overlay had re-routed
                if "operation_delta" in line:
                    line["operation_delta"] = []
                for o in line.get("approved_operations") or []:
                    o.pop("operation_delta", None)
    return comparison


def _surface_mixed_scope(comparison: Mapping[str, Any], scope_lines: Iterable[Any]):
    """FRAME v99 (Joseph 2026-10-30): on a MIXED claim — the field covering has BOTH an SQ line (slope
    replacement) and an EA line (slope repair) — the comparison row states one SQ figure, the total disturbed
    area (Formula Spec §2.4.2), which no single scope line carries. Mark that row with the facts §5's note
    states, so the renderer appends the sentence (the v93 pattern: the row carries the data). Called only on
    COMPARISON_READY paths. No literal quantity: the comparison figure is the row's own required_quantity; the
    line items are module2_assembly.field_quantities_by_system (the ONE authority, per system — v104e); the repair share is DERIVED from those
    two — the comparison figure less the replacement line (the dual's definition: whole area = replacement +
    repair; field_quantity_agreement_regression holds it to the repair components within 0.0001). Nothing on
    the row is changed; one key is added."""
    if not comparison:
        return comparison
    import types
    from module2_assembly import field_quantities_by_system   # function-local: page 3's import must not register the package (bridge 3)
    # FRAME v104e: PER SYSTEM — bridge 4 retired here. Each system's field covering gets ITS OWN mixed_scope from ITS
    # OWN SQ and EA figures (v104d's field_quantities raises on two systems, by design). With one system this is the
    # v104d computation exactly.
    by_system = field_quantities_by_system(types.SimpleNamespace(aggregated_scope=list(scope_lines or ())))
    if not any("SQ" in {u for _, u in v} and "EA" in {u for _, u in v} for v in by_system.values()):
        return comparison
    fids = field_category_ids()                          # "is this a field covering?" — every system's, none picked
    for line in comparison.get("lines", ()) or ():
        cat = line.get("category_id")
        if cat in fids and line.get("required_unit") == "SQ" and line.get("required_quantity") is not None:
            by_unit = {u: q for q, u in by_system.get(system_for_field_category(cat), ())}   # "whose?" — its own figures
            if "SQ" not in by_unit or "EA" not in by_unit:
                continue
            total = float(line["required_quantity"])
            line["mixed_scope"] = {
                "comparison_quantity": total,
                "replacement_quantity": float(by_unit["SQ"]),
                "repair_quantity": round(total - float(by_unit["SQ"]), 4),
                "line_items": [[float(by_unit["EA"]), "EA"], [float(by_unit["SQ"]), "SQ"]],
            }
    return comparison


# FRAME MB-01b Q5-LAYERS r1 — CONFIRMED BOARDS IN THE COMPARISON (Owner field ruling MB-01 Q5; Q5-LAYERS r1 build contract)
#
# A released layer stack bills ONE installed-board line per like-kind Remove & Replace board layer (physical installed area, SF,
# shared lazy categories ROOF_ISO_INSULATION_BOARD / ROOF_COVER_BOARD); every removed layer is an UNPRICED fact that never reaches
# the comparison. Which required items are board items, and their raw areas, are read from the engine's own receipts (module2 echo
# `layer_stacks`, each RELEASED facet's `receipts`), never from a text pattern held here. So, in every view (one building, each
# building, pooled, required scope only):
#   * each board category's figure is canonical: its receipts' raw SF summed ONCE and rounded once (2 dp SF); a receipt that does
#     not reproduce its line, a facet of another structure, a board line no receipt explains, or a view whose lines do not hold the
#     receipted share RAISES — no figure is guessed (`board_rounding` states the reconciliation);
#   * every row of a board category is NEVER MATCHED, missing, a shortfall, a delta or an operation agreement — not even with a
#     hand-mapped equal carrier line, and not a carrier-only row either: the existing physical-item non-agreement state
#     (MODBIT_FIELD_REPAIR_NOT_COMPARED), carrying `board_items` (each layer's provenance: structure, facet, answer, layer,
#     material, thickness, raw SF), every required item of the id and the carrier quantity as read.
# A view with no board row is left exactly as before. No price field is read, no code or rate mapped, no oracle / keying / Layer A
# behaviour changed.
BOARD_CATEGORIES = ("ROOF_COVER_BOARD", "ROOF_ISO_INSULATION_BOARD")
BOARD_STATE = FIELD_REPAIR_STATE
BOARD_PRICING = "PHYSICAL_ITEM_UNPRICED"


def _board_receipts_all(module2_result) -> list:
    """Every receipt of every RELEASED layer-stack facet (the engine's echo is the ONE source). RAISES on any doubt."""
    echo = (module2_result.get("layer_stacks") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "layer_stacks", ())) or ()
    out = []
    for e in echo:
        if not isinstance(e, Mapping):
            raise ValueError("FRAME: a layer-stack echo entry is not a record; no required quantity is produced.")
        rc, inst = list(e.get("receipts") or ()), list(e.get("installed") or ())
        if not rc and not inst:
            continue
        if e.get("status") != "RELEASED" or len(rc) != len(inst):
            raise ValueError(f"FRAME: the layer-stack facet {e.get('face_id')!r} echoes installed boards but is not a released "
                             f"facet with one receipt per board ({e.get('status')!r}); no required quantity is produced from it.")
        for r, f in zip(rc, inst):
            if (r.get("category_id") not in BOARD_CATEGORIES or r.get("category_id") != f.get("category_id")
                    or r.get("layer_id") != f.get("layer_id") or r.get("face_id") != e.get("face_id")
                    or str(r.get("structure_id") or "") != str(e.get("structure_id") or "")
                    or abs(float(r.get("SF")) - float(f.get("SF"))) > 1e-9
                    or abs(float(r.get("thickness_in")) - float(f.get("thickness_in"))) > 1e-9):
                raise ValueError(f"FRAME: the layer-stack facet {e.get('face_id')!r}'s board receipt {r.get('layer_id')!r} is "
                                 f"not its own installed fact; no required quantity is produced from it.")
            out.append(dict(r))
    keys = [(r["face_id"], r["layer_id"]) for r in out]
    if len(keys) != len(set(keys)):
        raise ValueError("FRAME: a layer-stack facet carries two receipts for one board layer; no required quantity is produced.")
    return out


def _canonical_board_required(required, required_totals, required_lines, receipts, structure_id=None) -> dict:
    """Make each board category's keyed quantity in ONE view canonical (see the banner). Mutates `required` / `required_totals`;
    returns {category_id: reconciliation} ({} and untouched when the view holds no board line)."""
    if not isinstance(required, dict):
        return {}
    mine_r = [r for r in receipts or () if structure_id is None or str(r["structure_id"] or "") == str(structure_id)]
    lines = list(required_lines or ())
    recon = {}
    for cat in BOARD_CATEGORIES:
        items = _rc_required_items(lines, cat)
        rec = [r for r in mine_r if r["category_id"] == cat]
        if not items and not rec:
            continue
        by_item = {}
        for r in rec:
            by_item.setdefault(str(r["item"]).strip().casefold(), []).append(r)
        line_items = {}
        for i, q, u in items:
            k = str(i).strip().casefold()
            if k in line_items or u != "SF":
                raise ValueError(f"FRAME: the view's {cat} lines are not one SF line per installed board kind; no required "
                                 f"quantity is produced.")
            line_items[k] = float(q)
        if set(line_items) != set(by_item):
            raise ValueError(f"FRAME: the view's {cat} lines ({sorted(line_items)}) are not exactly its released board "
                             f"receipts ({sorted(by_item)}); no required quantity is produced.")
        for k, rs in by_item.items():
            # FRAME MB-01b Q5-LAYERS r1 (DIR-Q5-B-01): one item is ONE physical identity — its receipts must agree exactly on board
            # type, material and confirmed thickness; otherwise two different boards were merged under one line: no quantity.
            if len({(r.get("board_type"), r.get("material"), float(r.get("thickness_in"))) for r in rs}) != 1:
                raise ValueError(f"FRAME: the view's {cat} line {rs[0]['item']!r} holds receipts of different boards (type, "
                                 f"material or exact thickness differ); no required quantity is produced.")
            raw = sum(float(r["SF"]) for r in rs)
            if abs(round(line_items[k], 2) - round(raw, 2)) > 1e-6:
                raise ValueError(f"FRAME: the view's {cat} line {rs[0]['item']!r} ({line_items[k]}) does not hold its board "
                                 f"receipts ({raw}); no required quantity is produced.")
        ent = required.get(cat)
        if not isinstance(ent, dict):
            raise ValueError(f"FRAME: the view holds {cat} lines but no keyed {cat} entry; no required quantity is produced.")
        raw_total = sum(float(r["SF"]) for r in rec)
        canon = round(raw_total, 2)
        recon[cat] = {"kind": "LAYER_BOARDS", "unit": "SF", "raw": round(raw_total, 6), "category": canon,
                      "facets": sorted({r["face_id"] for r in rec}),
                      "items": [{"structure_id": r["structure_id"], "face_id": r["face_id"], "designator": r["designator"],
                                 "assignment_id": r["assignment_id"], "layer_id": r["layer_id"], "item": r["item"],
                                 "board_type": r["board_type"], "material": r["material"],
                                 "thickness_in": float(r["thickness_in"]), "SF": float(r["SF"])} for r in rec]}
        if isinstance(required_totals, dict) and cat in required_totals:
            required_totals[cat] = canon
        ent["comparison_quantity"] = canon
    return recon


def _surface_layer_boards(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], receipts, recon,
                          structure_id=None):
    """Re-express EVERY board-category row of ONE view (required, carrier-only or both) as not compared (BOARD_STATE) and carry
    the view's reconciliation (`board_rounding`). Mutates and returns `comparison`; inert when the view has no board row."""
    if not isinstance(comparison, dict):
        return comparison
    rows = [ln for ln in (comparison.get("lines") or []) if isinstance(ln, dict) and ln.get("category_id") in BOARD_CATEGORIES]
    if not rows:
        if recon:                                          # the required-scope view (no lines): its reconciliation, stated
            comparison["board_rounding"] = {k: dict(v) for k, v in recon.items()}
        return comparison
    mine_r = [r for r in receipts or () if structure_id is None or str(r["structure_id"] or "") == str(structure_id)]
    required_lines = list(required_lines or ())
    from category_display_names import category_display_name as _label   # the registry's own words for the id
    for ln in rows:
        cat = ln["category_id"]
        board_items = [{"structure_id": r["structure_id"], "face_id": r["face_id"], "designator": r["designator"],
                        "assignment_id": r["assignment_id"], "layer_id": r["layer_id"], "item": r["item"],
                        "board_type": r["board_type"], "material": r["material"], "thickness_in": float(r["thickness_in"]),
                        "SF": float(r["SF"])} for r in mine_r if r["category_id"] == cat]
        if board_items and cat not in (recon or {}):
            raise ValueError(f"FRAME: the {cat} row holds board items but carries no reconciliation; no comparison is produced.")
        cq, cu = _rc_carrier_read(ln)
        ln["field_repair"] = {"category_id": cat, "category_label": str(_label(cat)),
                              "required_items": _rc_required_items(required_lines, cat), "pricing": BOARD_PRICING,
                              "carrier_quantity": cq, "carrier_unit": cu,
                              "carrier_excluded_text": (ln.get("exclusion_source_text")
                                                        if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
                              "board_items": board_items,
                              "board_rounding": dict((recon or {}).get(cat) or {}) if board_items else None}
        ln["state"] = BOARD_STATE
        ln["row_citation"] = _view_citations(required_lines, cat)
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None
        ln["carrier_operation"] = None
        ln["operation_match"] = None
        ln["required_quantity"] = (recon or {}).get(cat, {}).get("category") if board_items else None
    comparison["board_rounding"] = {k: dict(v) for k, v in (recon or {}).items()}
    return comparison


# FRAME MB-01c / Q8-A r1 (r1a §6.4 / CONTRACT §7; r1b §3.5; Director C3) — SHARED LOW-SLOPE COMPONENT ROWS ARE NEVER COMPARED LINE
# FOR LINE. Every row of ROOF_DRAIN / ROOF_PITCH_POCKET / CUSTOM_PAN_FLASHING in a carrier view (required, carrier-only or both) is
# re-expressed as LOW_SLOPE_COMPONENT_NOT_COMPARED with its engine receipts (filtered to the view's structure), never MATCHED, a
# shortfall, an operation match, a residual or a price. The required-only view carries the same receipts with no state. A view with
# no such row and no receipt is untouched (byte-identical).
LOW_SLOPE_CATEGORIES = ("ROOF_DRAIN", "ROOF_PITCH_POCKET", "CUSTOM_PAN_FLASHING")
LOW_SLOPE_STATE = "LOW_SLOPE_COMPONENT_NOT_COMPARED"


def _ls_u16(s):
    return str(s).encode("utf-16-be", "surrogatepass")


def _struct_sort_key(sid):
    """The engine's structure order (module2_assembly._struct_sort_key, read at call time): ROOF1, ROOF2, ... then names."""
    from module2_assembly import _struct_sort_key as _k
    return _k(sid)


def _low_slope_receipts_all(module2_result) -> list:
    """Every receipt of every BILLED shared low-slope object (the engine's echo is the ONE source). RAISES on any doubt."""
    echo = (module2_result.get("low_slope_components") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "low_slope_components", ())) or ()
    out = []
    for e in echo:
        if not isinstance(e, Mapping):
            raise ValueError("FRAME: a shared low-slope echo entry is not a record; no comparison is produced.")
        for r in (e.get("receipts") or ()):
            if not isinstance(r, Mapping) or (r.get("category_id") not in LOW_SLOPE_CATEGORIES
                                              and not _ls_b_valid_receipt(r)):   # FRAME MB-01c / Q8-B r1: + typed B receipts
                raise ValueError("FRAME: a shared low-slope receipt is malformed; no comparison is produced.")
            out.append(dict(r))
    return out


def _ls_items(receipts, structure_id=None):
    mine = [r for r in receipts or () if structure_id is None or str(r.get("structure_id") or "") == str(structure_id)]
    return sorted(mine, key=lambda r: (_struct_sort_key(str(r.get("structure_id") or "")), _ls_u16(r["object_id"]),
                                       _ls_u16(r["part"]), _ls_u16(r["operation"])))


def _surface_low_slope(comparison: Optional[Mapping[str, Any]], required_lines: Iterable[Any], receipts, structure_id=None):
    """Re-express EVERY shared low-slope row of ONE view as not compared, carrying its own receipts (C3: per-structure filter; a
    row's receipts are those of its category AND, where the view keeps several items of one category apart, its item). The count
    of receipts must equal the row's required quantity (1 EA each), otherwise it RAISES and no comparison is produced. A
    carrier-only row gets no receipts and required_quantity None. Mutates and returns `comparison`; inert with no such row."""
    if not isinstance(comparison, dict):
        return comparison
    mine = _ls_items(receipts, structure_id)
    rows = [ln for ln in (comparison.get("lines") or []) if isinstance(ln, dict) and ln.get("category_id") in LOW_SLOPE_CATEGORIES]
    if not rows:
        if mine:                                            # the required-scope view (no lines): its receipts, stated, no state
            comparison["low_slope_items"] = [dict(r) for r in mine]
        return _surface_low_slope_b(comparison, required_lines, receipts, structure_id)   # FRAME MB-01c / Q8-B r1
    required_lines = list(required_lines or ())
    from category_display_names import category_display_name as _label   # the registry's own words for the id
    for ln in rows:
        cat = ln["category_id"]
        cat_items = [r for r in mine if r["category_id"] == cat]
        row_item = ln.get("item") if isinstance(ln.get("item"), str) else None
        req_items = _rc_required_items(required_lines, cat)
        if row_item and len({it[0] for it in req_items}) > 1:
            from shared_category_registry import low_slope_line_spec as _spec
            cat_items = [r for r in cat_items if _spec(r["kind"], r["part"], r["operation"])[1] == row_item]
        cq, cu = _rc_carrier_read(ln)
        rq = ln.get("required_quantity")
        if cat_items:
            if rq is None or abs(float(rq) - float(len(cat_items))) > 1e-9:
                raise ValueError(f"FRAME: the view's {cat} row ({rq}) does not hold its {len(cat_items)} shared low-slope "
                                 f"receipt(s); no comparison is produced.")
        elif rq not in (None, 0, 0.0):
            raise ValueError(f"FRAME: the view's {cat} row requires {rq} but holds no shared low-slope receipt; no comparison is "
                             f"produced.")
        ln["low_slope"] = {"category_id": cat, "category_label": str(_label(cat)), "required_items": req_items,
                           "carrier_quantity": cq, "carrier_unit": cu,
                           "carrier_excluded_text": (ln.get("exclusion_source_text")
                                                     if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
                           "items": [dict(r) for r in cat_items]}
        ln["low_slope_items"] = [dict(r) for r in cat_items]
        ln["state"] = LOW_SLOPE_STATE
        ln["row_citation"] = _view_citations(required_lines, cat)
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text"):
            ln.pop(k, None)
        ln["required_operation"] = None
        ln["carrier_operation"] = None
        ln["operation_match"] = None
        ln["required_quantity"] = float(len(cat_items)) if cat_items else None
    return _surface_low_slope_b(comparison, required_lines, receipts, structure_id)   # FRAME MB-01c / Q8-B r1


# FRAME MB-01c / Q8-B r1 (Director A02; D2-PROFILES; Stage A §8.5) — SCUPPER / CURB RECEIPTS. The scupper, curb and wood-nailer rows,
# and the declaring package's curb-flashing ply row (read from the registry declaration, never named here), are re-expressed exactly
# as Q8-A rows: LOW_SLOPE_COMPONENT_NOT_COMPARED with their own receipts, never MATCHED, a shortfall, a price or a carrier selector.
# Their row quantity must equal the sum of their receipts' quantities in the row's unit (several units only when unlike nailer
# profiles share a view — then the row is withheld from keying and states no single quantity). A row the B kinds SHARE with other
# work keeps its own treatment and carries the exact B subset: a cant row stays WALL_ASSEMBLY_NOT_COMPARED with the curb cant items
# attached; a skylight row holding a curb's skylight occupant is not compared (the curb occupant portion is unverified, and comparing
# the typed portion alone against the carrier's one skylight figure could agree falsely), with both portions stated. In each case the
# B subset must equal the required lines carrying the B items exactly. A carrier-only row of a B id gets no receipt and no quantity.
LOW_SLOPE_B_KINDS = ("SCUPPER", "CURB")
LOW_SLOPE_B_CATEGORIES = ("ROOF_SCUPPER", "ROOF_CURB", "ROOF_CURB_WOOD_NAILER")
LOW_SLOPE_B_SHARED_ROWS = ("CANT_STRIP", "SKYLIGHT_UNIT")
_LOW_SLOPE_NAILER = "ROOF_CURB_WOOD_NAILER"


def _low_slope_b_ply_categories():
    from shared_category_registry import low_slope_ply_category, registered_packages
    return tuple(sorted({c for c in (low_slope_ply_category(s) for s in registered_packages()) if c}))


_LOW_SLOPE_MIXED_UNIT_CATS = (_LOW_SLOPE_NAILER, "ROOF_CURB")    # FRAME MB-01c / Q8-B D6: + the curb's own lumber (LF and BF)


def _q8b_key_and_normalize(lines, affected_sf):
    """module3_keying.key_and_normalize (frozen) — except that wood-nailer lines of UNLIKE units (an LF profile and a BF profile in one
    view, F-B-01) are withheld from it and stated as one row with no single quantity (the frozen keying would raise on the conflict;
    unlike units are never added). Identical to the frozen call whenever the nailer lines share one unit or there are none.
    FRAME MB-01c / Q8-B D6: the same unit-safe treatment for the ROOF_CURB lumber of a site-built rebuild (a 1x2 / 2x2 removal in LF
    beside framing in BF); there is no longer any generic ROOF_CURB EA item. Same-unit lines of different sizes / actions stay
    distinct items (their category total is a summary only)."""
    lines = tuple(lines)
    split = [cat for cat in _LOW_SLOPE_MIXED_UNIT_CATS if len({str(l.unit) for l in lines if l.category_id == cat}) > 1]
    units = sorted({(l.category_id, str(l.unit)) for l in lines if l.category_id in split})   # the unlike (category, unit) pairs withheld
    if len(units) <= 1:
        return key_and_normalize(lines, affected_sf)
    entries, totals = key_and_normalize(tuple(l for l in lines if l.category_id not in split), affected_sf)
    for cat in split:
        nl = [l for l in lines if l.category_id == cat]
        units = sorted({str(l.unit) for l in nl})
        entries[cat] = {
            "comparison_quantity": None, "comparison_unit": None,
            "source_detail": [(l.item, l.qty, l.unit) for l in nl],
            "labels": [{"label": str(l.item), "qty": float(l.qty), "unit": str(l.unit), "user_defined": False,
                        "citation": l.citation} for l in nl],
            "mixed_units": {u: round(sum(float(l.qty) for l in nl if str(l.unit) == u), 4) for u in units}}
    return entries, totals


# FRAME MB-01c / Q8-B R10-C1 (QA-R1F-F-01) — THE WOOD CATEGORIES NEVER REACH THE NUMERIC COMPARATOR. A ROOF_CURB / ROOF_CURB_WOOD_NAILER
# row is a shared low-slope row that is never compared line for line (_surface_low_slope_b restates it as not compared with its own
# receipts), but the frozen build_comparison still CLASSIFIED a same-unit carrier line against it first — for BF outside 2 % that is a
# tolerance-floor lookup the frozen table has no entry for (KeyError 'BF'), and inside 2 % a transient MATCHED. The carrier's approved
# record of these categories is therefore withheld from the frozen comparator's input (never classified, never matched, never counted
# as carrier-only) and the exact carrier facts the frozen comparator records for such a line WITHOUT classifying it are reattached to
# the same required row in its own position: the approved quantity and unit (a unit that differs from the required one keeps its
# unit-mismatch note), each carrier operation with its own quantity when the carrier funded more than one, and the carrier's R&R pair
# note. No tolerance, no unit substitution, no difference, no price. The required map, its order, the carrier record and every other
# category are untouched; the frozen comparator and keying are unchanged.
# FRAME MB-01c / Q8-B R11-C1 (QA-R1G-F-01): when the carrier funded MORE THAN ONE operation in a held category, every operation is kept
# with its own quantity in the CARRIER's unit (one carrier entry holds one unit; a line in another unit is not in the entry and stays a
# flagged unit conflict) BEFORE the unit-mismatch fallback — that fallback used to attach only the first operation's quantity when the
# required unit differed or was None (a mixed LF / BF required category), so "10 BF R&R + 6 BF D&R" was stated as 10 BF. The note is
# kept, nothing is converted or summed across units, and _rc_carrier_read states the same-unit category total as information only
# (no agreement, no allocation, no billing). FRAME IMPFIX17: a removal line is one of those operations and is not in that total.
_Q8B_NON_COMPARED_WOOD = (_LOW_SLOPE_NAILER, "ROOF_CURB")


def _q8b_build_comparison(required, carrier, required_operations=None, is_replacement=False):
    if carrier is None:
        return build_comparison(required, carrier, required_operations=required_operations, is_replacement=is_replacement)
    approved = carrier.get("approved") or {}
    held = [cat for cat in required if cat in _Q8B_NON_COMPARED_WOOD and cat in approved]
    if not held:                                            # inert: the frozen call, byte for byte
        return build_comparison(required, carrier, required_operations=required_operations, is_replacement=is_replacement)
    view = dict(carrier)
    view["approved"] = {k: v for k, v in approved.items() if k not in held}
    view["excluded"] = {k: v for k, v in (carrier.get("excluded") or {}).items() if k not in held}   # approved takes precedence
    out = build_comparison(required, view, required_operations=required_operations, is_replacement=is_replacement)
    for cat in held:
        rows = [ln for ln in out.get("lines") or () if isinstance(ln, dict) and ln.get("category_id") == cat]
        if len(rows) != 1 or rows[0].get("state") != "MISSING_FROM_CARRIER" or "label" in rows[0]:
            raise ValueError(f"FRAME: the {cat} row could not be held out of the numeric comparison; no comparison is produced.")
        ln, a = rows[0], approved[cat]
        runit = ln.get("required_unit")
        aops = a.get("operations")
        if aops and len(aops) > 1:                          # R11-C1: every carrier operation, in the carrier's own unit
            ln["approved_operations"] = [{"operation": o["op"], "quantity": o["qty"], "unit": a["unit"]} for o in aops]
            if a["unit"] != runit:
                ln["note"] = "unit_mismatch"
        elif a["unit"] != runit:
            ln.update(note="unit_mismatch", approved_quantity=a["qty"], approved_unit=a["unit"])
        else:
            ln.update(approved_quantity=a["qty"], approved_unit=a["unit"])
            if a.get("rr_pair"):
                ln["carrier_pair_note"] = a.get("pair_note")
            elif a.get("entered_lines") and all(x.get("op") in ("REMOVE", "TEAR_OFF") for x in a["entered_lines"]):
                ln["entered_lines"] = [dict(x) for x in a["entered_lines"]]      # FRAME IMPFIX19: removal only; the row says so
        ln["state"] = LOW_SLOPE_STATE                       # never MISSING, MATCHED or a difference; restated with receipts below
    return out


def _ls_b_valid_receipt(r):
    from shared_category_registry import low_slope_ply_category
    if r.get("kind") not in LOW_SLOPE_B_KINDS:
        return False
    cat = r.get("category_id")
    ok_cat = cat in LOW_SLOPE_B_CATEGORIES + LOW_SLOPE_B_SHARED_ROWS or (
        cat is not None and cat == low_slope_ply_category(str(r.get("system_id") or "")))
    q = r.get("quantity")
    return bool(ok_cat and isinstance(r.get("unit"), str) and isinstance(r.get("item"), str)
                and not isinstance(q, bool) and isinstance(q, (int, float)) and q > 0)


def _surface_low_slope_b(comparison, required_lines, receipts, structure_id=None):
    """Mutates and returns `comparison`; inert (untouched) when the view holds no B row and no B receipt row."""
    if not isinstance(comparison, dict):
        return comparison
    mine = [r for r in _ls_items(receipts, structure_id) if r.get("kind") in LOW_SLOPE_B_KINDS]
    own = set(LOW_SLOPE_B_CATEGORIES) | set(_low_slope_b_ply_categories())
    have = {r["category_id"] for r in mine}
    rows = [ln for ln in (comparison.get("lines") or []) if isinstance(ln, dict) and (
        ln.get("category_id") in own or (ln.get("category_id") in LOW_SLOPE_B_SHARED_ROWS and ln.get("category_id") in have))]
    if not rows:
        return comparison
    required_lines = list(required_lines or ())
    from category_display_names import category_display_name as _label
    for ln in rows:
        cat = ln["category_id"]
        cat_items = [r for r in mine if r["category_id"] == cat]
        req_items = _rc_required_items(required_lines, cat)
        b_texts = {r["item"] for r in cat_items}
        by_unit, req_b = {}, {}
        for r in cat_items:
            by_unit[r["unit"]] = round(by_unit.get(r["unit"], 0.0) + float(r["quantity"]), 4)
        for it in req_items:
            if it[0] in b_texts:
                req_b[it[2]] = round(req_b.get(it[2], 0.0) + float(it[1] or 0.0), 4)
        if set(by_unit) != set(req_b) or any(abs(by_unit[u] - req_b[u]) > 1e-6 for u in by_unit):
            raise ValueError(f"FRAME: the view's {cat} row holds required scupper / curb lines {req_b} that do not equal its "
                             f"{len(cat_items)} receipt(s) {by_unit}; no comparison is produced.")
        # FRAME MB-01c / Q8-B D5 / D6: item by item as well — each item (its size, role, action and unit in its own words) must hold
        # exactly its receipts; a same-unit total that agrees while the items differ is refused, never reconciled by its sum
        by_item, req_item = {}, {}
        for r in cat_items:
            k = (r["item"], r["unit"])
            by_item[k] = round(by_item.get(k, 0.0) + float(r["quantity"]), 4)
        for it in req_items:
            if it[0] in b_texts:
                k = (it[0], it[2])
                req_item[k] = round(req_item.get(k, 0.0) + float(it[1] or 0.0), 4)
        if set(by_item) != set(req_item) or any(abs(by_item[k] - req_item[k]) > 1e-6 for k in by_item):
            raise ValueError(f"FRAME: the view's {cat} row holds required scupper / curb items {sorted(req_item.items())} that do "
                             f"not equal its receipts item by item {sorted(by_item.items())}; no comparison is produced.")
        cq, cu = _rc_carrier_read(ln)
        rq = ln.get("required_quantity")
        b_view = {"category_id": cat, "category_label": str(_label(cat)), "required_items": req_items,
                  "carrier_quantity": cq, "carrier_unit": cu, "required_by_unit": dict(by_unit),
                  "carrier_excluded_text": (ln.get("exclusion_source_text")
                                            if ln.get("state") == "MISSING_FROM_CARRIER_EXCLUDED" else None),
                  "items": [dict(r) for r in cat_items]}
        ln["low_slope_items"] = [dict(r) for r in cat_items]
        if cat == "CANT_STRIP":
            ln["low_slope"] = dict(b_view, shared_with="WALL_ASSEMBLY")     # the row keeps its own (never-compared) treatment
            continue
        if cat in own:
            if len(by_unit) > 1:
                if rq is not None:
                    raise ValueError(f"FRAME: the view's {cat} row states one quantity for unlike units {by_unit}; no comparison "
                                     f"is produced.")
            elif cat_items:
                u, q = next(iter(by_unit.items()))
                if rq is None or abs(float(rq) - q) > 1e-6 or ln.get("required_unit") not in (None, u):
                    raise ValueError(f"FRAME: the view's {cat} row ({rq} {ln.get('required_unit')}) does not hold its scupper / "
                                     f"curb receipts ({q} {u}); no comparison is produced.")
            elif rq not in (None, 0, 0.0):
                raise ValueError(f"FRAME: the view's {cat} row requires {rq} but holds no scupper / curb receipt; no comparison "
                                 f"is produced.")
        ln["low_slope"] = b_view
        ln["state"] = LOW_SLOPE_STATE
        ln["row_citation"] = _view_citations(required_lines, cat)
        ln["approved_quantity"], ln["approved_unit"] = cq, cu
        for k in ("required_scope_difference", "tolerance_basis", "approved_operations", "operation_delta",
                  "exclusion_reason", "exclusion_source_text", "note"):
            ln.pop(k, None)
        ln["required_operation"] = None
        ln["carrier_operation"] = None
        ln["operation_match"] = None
        if cat in own:
            ln["required_quantity"] = next(iter(by_unit.values())) if len(by_unit) == 1 else None
            ln["required_unit"] = next(iter(by_unit)) if len(by_unit) == 1 else None
    return comparison


def _carrier_view_for_structure(carrier_summary: Mapping[str, Any], structure_id: str) -> Mapping[str, Any]:
    """The carrier approved/excluded/unmapped views narrowed to ONE structure, via the same authority
    the single-structure restrict uses. A structure the carrier never wrote a line for comes back
    empty — every required item then renders MISSING_FROM_CARRIER, which is the argument, not an error."""
    ps = carrier_summary.get("per_structure") or {}
    return {
        "approved": _restrict_to_structure(ps.get("approved") or {}, structure_id, with_audit=False),
        "excluded": _restrict_to_structure(ps.get("excluded") or {}, structure_id, with_audit=True),
        "unmapped": _restrict_to_structure(ps.get("unmapped") or {}, structure_id, with_audit=True),
    }


def _measured_inventory(module2_result: Any) -> Optional[dict]:
    """FRAME IMPFIX2: {building id: roof facet count} of the MEASUREMENT, from Module 2's structure_facet_counts, whether or not a
    building is scoped. The ONE authority on which buildings exist. None when the result does not carry a readable one."""
    raw = (module2_result.get("structure_facet_counts") if isinstance(module2_result, Mapping)
           else getattr(module2_result, "structure_facet_counts", None))
    if not raw:
        return None
    try:
        out = {str(sid or ""): int(n) for sid, n in raw}
    except (TypeError, ValueError):
        return None
    return out if out and len(out) == len(list(raw)) and all(n > 0 for n in out.values()) else None


# States that say something about the carrier side of a required row. The other states are the required side's own facts.
_CARRIER_SIDE_STATES = frozenset({"MATCHED", "QUANTITY_DIFFERENCE", "MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED",
                                  "OPERATION_DIFFERENCE", "OPERATION_SPLIT", "UNMAPPED_REVIEW", "PIPE_JACK_SIZE_REVIEW",
                                  "PIPE_JACK_SIZE_DIFFERENCE"})


def _pool_from_buildings(pooled, structure_comparisons, compared_only=False):
    """FRAME IMPFIX1: the roof-level rows restated from the buildings' OWN results, so no combined figure can agree by using
    another building's lines. A row one building needs is that building's row. A row several need is absent only when absent in
    each, and agrees only when each building agrees; anything else is held ("buildings_differ") with no carrier quantity. Every
    row lists its buildings' results (building_results), which is what a count must use. Required figures are untouched.
    FRAME IMPFIX12: compared_only = structure_comparisons holds only the buildings that are compared. An item none of them needs has no row,
    and a carrier-side row states the required figure of those buildings alone, never that of a building left uncompared."""
    def of_compared(l, mine):
        out = {k: l[k] for k in keep if k in l}
        for q, u in (("required_quantity", "required_unit"), ("supporting_quantity", "supporting_unit")):
            if q in out:
                vals, units = [x.get(q) for _s, x in mine], {x.get(u) for _s, x in mine}
                out[q] = round(sum(float(v) for v in vals), 4) if len(units) == 1 and all(v is not None for v in vals) else None
        return dict(out, state=l.get("state"))
    if not isinstance(pooled, Mapping):
        return pooled
    rows: dict = {}
    for b in structure_comparisons:
        for l in ((b.get("scope_comparison") or {}).get("lines") or ()):
            rows.setdefault((l.get("category_id"), l.get("label")), []).append((b["structure_id"], l))
    keep = ("category_id", "label", "required_quantity", "required_unit", "supporting_quantity", "supporting_unit")
    out = []
    for l in pooled.get("lines") or ():
        mine = rows.get((l.get("category_id"), l.get("label")), [])
        results = [{"structure_id": sid, "state": x.get("state"), "operation_match": x.get("operation_match"),
                    **({"held": True} if x.get("hold_reasons") else {}),
                    **({"field_work": True} if x.get("field_work") else {}),
                    **({"removal_qualified": True} if x.get("removal_qualified") else {})} for sid, x in mine]
        if compared_only and not mine:
            continue
        if compared_only and len(mine) > 1 and l.get("state") in _CARRIER_SIDE_STATES:
            l = of_compared(l, mine)
        if l.get("state") not in _CARRIER_SIDE_STATES and not (compared_only and len(mine) == 1):
            new = dict(l)
        elif len(mine) == 1:
            new = dict(mine[0][1])
        elif mine and all(x.get("state") == "MISSING_FROM_CARRIER" for _s, x in mine) and l.get("state") == "MISSING_FROM_CARRIER":
            new = dict(l)
        else:
            new = {k: l[k] for k in keep if k in l}
            xs = [x for _s, x in mine]
            agree = (xs and l.get("category_id") != _pjsv.PJF
                     and all(x.get("state") == "MATCHED" and x.get("operation_match") is True for x in xs)
                     and len({x.get("approved_unit") for x in xs}) == 1)
            if agree:
                new.update(state="MATCHED", operation_match=True, required_scope_difference=None, approved_unit=xs[0]["approved_unit"],
                           approved_quantity=round(sum(float(x["approved_quantity"]) for x in xs), 4),
                           tolerance_basis=xs[0].get("tolerance_basis"))
            else:
                new.update(state="UNMAPPED_REVIEW", note="buildings_differ", operation_match=None, required_scope_difference=None,
                           approved_quantity=None, approved_unit=None)
        if new.get("state") == "MISSING_FROM_CARRIER" and any(x.get("absence_not_concluded") for _s, x in mine):       # FRAME IMPFIX12
            new["absence_not_concluded"] = True
        new["building_results"] = results
        out.append(new)
    return dict(pooled, lines=out)


def _settle_caps(comparison):
    """FRAME IMPFIX23 (Owner decision, v2.530): the ridge / hip row when at least one of its lines has no established activity. The oracle adds such
    lines of the two categories by their operation name. Here lines all read alike give ONE quantity, compared as quantity only; lines read
    differently are each listed and nothing is compared. A row whose lines are all established is the same object."""
    if not isinstance(comparison, Mapping):
        return comparison

    def settle(l):
        el = [x for x in l.get("entered_lines") or () if isinstance(x, Mapping)]
        if (l.get("category_id") not in _CAP_FAMILY or l.get("state") not in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_SPLIT")
                or l.get("operation_match") is not None or not any(x.get("op") == UNKNOWN_OP for x in el) or len(el) < 2
                or {x.get("unit") for x in el} != {l.get("required_unit")} or l.get("required_quantity") is None):
            return l
        base = {k: v for k, v in l.items() if k not in ("approved_operations", "tolerance_basis", "approved_quantity", "approved_unit")}
        base.update(carrier_operation=UNKNOWN_OP, operation_match=None, operation_delta=[], required_scope_difference=None)
        readings = {x.get("reading") or x.get("op") for x in el}
        if len(readings) == 1 and UNKNOWN_OP not in readings:
            q = round(exact_total(x["qty"] for x in el), 4)
            st, basis, diff = classify(float(l["required_quantity"]), q, l["required_unit"])
            return dict(base, state=st, approved_quantity=q, approved_unit=l["required_unit"], tolerance_basis=basis,
                        required_scope_difference=diff if st == "QUANTITY_DIFFERENCE" else None)
        known: dict = {}
        for x in el:
            if x.get("op") != UNKNOWN_OP:
                known.setdefault(x["op"], []).append(x["qty"])
        rows = [{"operation": op, "quantity": round(exact_total(q), 4), "unit": l["required_unit"]} for op, q in sorted(known.items())]
        rows += [{"operation": UNKNOWN_OP, "quantity": x["qty"], "unit": l["required_unit"]} for x in el if x.get("op") == UNKNOWN_OP]
        return dict(base, state="OPERATION_SPLIT", approved_operations=rows)
    return dict(comparison, lines=[settle(l) for l in comparison.get("lines") or ()])


def _hold_items(comparison, holds):
    """FRAME IMPFIX9: one view's rows with every held item restated as held: its required side as it was, no carrier figure, and why.
    A row that already states no comparison keeps its own facts and also says why its carrier side is not settled. Other rows are the
    same objects; with nothing held, so is the comparison."""
    if not holds or not isinstance(comparison, Mapping):
        return comparison
    keep = ("category_id", "label", "required_quantity", "required_unit", "supporting_quantity", "supporting_unit", "row_citation",
            "mixed_scope")
    out = []
    for l in comparison.get("lines") or ():
        held = holds.get(l.get("category_id"))
        if not held or (held["reasons"] == [REUSE_REVIEW] and l.get("required_quantity") is None):       # FRAME IMPFIX16: no requirement, no question
            out.append(l)
            continue
        # lines of unlike or unknown metals, or still to be decided, give no like quantity of new material
        like = set(held["reasons"]) <= {REUSE_REVIEW, "REMOVAL_BESIDE_RR", "REMOVAL_UNPAIRED"}
        reuse = [_reuse_material(l, g) if like else dict(g) for g in held.get("reuse") or ()]
        if l.get("state") in _CARRIER_SIDE_STATES:
            l = {**{k: l[k] for k in keep if k in l}, "state": "UNMAPPED_REVIEW", "note": "contribution_held", "operation_match": None,
                 "required_scope_difference": None, "approved_quantity": None, "approved_unit": None}
        out.append(dict(l, hold_reasons=list(held["reasons"]), hold_lines=[dict(x) for x in held["lines"]], **({"reuse_review": reuse} if reuse else {})))
    return dict(comparison, lines=out)


def _reuse_material(l, group):
    """FRAME IMPFIX16 (Owner decision 6B): the new material of a Remove + Install item beside the requirement, on the same basis only: the same
    unit, one requirement for the whole item (not a row by size), a required operation that includes new material, and no material line left
    open. It says nothing about the rest."""
    if (l.get("label") or l.get("pipe_jack_size") or group["material"] is None or group["material_open"] or l.get("required_quantity") is None or l.get("required_unit") != group["unit"]
            or l.get("required_operation") not in ("R_AND_R", "REPLACE")):
        return dict(group)
    state, _basis, diff = classify(float(l["required_quantity"]), group["material"], group["unit"])
    return dict(group, material_state=state, material_difference=diff, required_quantity=l["required_quantity"])


_REMOVAL_PARTS = frozenset({"remove_existing", "dispose"})       # what a separate removal line could bear on (operation_dimension)
_ONE_READING_KEYS = ("carrier_pair_note", "entered_lines", "explicit_basis", "quantity_state", "tolerance_basis", "operation_inferred",
                     "entered_sides", "required_operation_comparison", "approved_operations")      # facts of the grouped reading only


def _removal_apart(l, work):
    """FRAME IMPFIX14: a line that also lacks something other than removal (Detach & Reset, installation or material only) beside a separate
    removal line. Removal and disposal leave the stated difference; the rest of it stands."""
    rest = lambda delta: [c for c in (delta or ()) if c not in _REMOVAL_PARTS]
    if l.get("operation_match") is not False:
        return None
    if l.get("state") != "OPERATION_SPLIT":
        left = rest(l.get("operation_delta"))
        reset = l.get("carrier_operation") == "DETACH_RESET"               # FRAME IMPFIX18: its record names no removal part to take out
        return dict(l, operation_delta=left) if left and (reset or len(left) < len(l.get("operation_delta") or ())) else None
    ops = [dict({k: v for k, v in o.items() if k != "operation_delta"}, **({"operation_delta": rest(o["operation_delta"])} if rest(o.get("operation_delta")) else {}))
           for o in l.get("approved_operations") or ()]
    return dict(l, approved_operations=ops) if any("operation_delta" in o for o in ops) and (
        ops != l.get("approved_operations") or any(o.get("operation") == "DETACH_RESET" and o.get("operation_delta") for o in ops)) else None


def _removal_alone(l, work):
    """FRAME IMPFIX18: do the item's own lines list only removal, with no activity established for the requirement to compare it with? Drip edge
    states its recorded activities itself (activity_totals)."""
    return bool(work["taken_off"] and l.get("operation_match") is None and not l.get("activity_totals"))


def _with_field_work(l, work):
    """FRAME IMPFIX15 (Owner decision 6A): ONE required row with the building's removal and replacement totals beside it. A roof covering always;
    FRAME IMPFIX17: any other component when its own lines list a removal beside another line.
    `field_work.conclusion` says what follows, and the row's state agrees with it:
      BOTH_COMPARED     both totals are settled: each is compared with the required quantity by the one tolerance rule (classify). Agreement needs
                        both
      REMOVAL_QUALIFIED a separate removal stands beside an R&R line. No quantity shows whether it is further work or the same removal (Director
                        ruling, v2.515). The replacement is compared; the removal arithmetic is shown and is no agreement, excess or
                        sufficiency (operation_match None, `removal_qualified`). A removal short even when all of it counts is stated
      REMOVAL_LISTED    the required work includes no removal, or no activity is established for it: the replacement is compared, the removal
                        is only listed. The work agrees only where replacement is what is required
      REMOVAL_ALONE     only removal is listed and no activity is established for the requirement (FRAME IMPFIX18): the removal is stated, its
                        quantity is no replacement quantity, and no replacement line is confirmed (`removal_only`)
      WORK_LISTED       removal beside work of another kind or unit: every line is listed and none is compared
      LINES             the row states no comparison of its own kind; its lines are shown as entered
      NO_REMOVAL        every line is an established replacement and no removal line is recorded: the operation difference stands, removal only
      REMOVAL_OPEN      a removal line cannot be added yet and could change the answer. The replacement total is still compared
      ACTIVITY_OPEN     the activity of a line of the covering itself is not established: no difference, agreement or absence is stated
      OTHER_DIFFERENCE  removal is on its own line and leaves the difference; the rest of it stands
      LISTED            the row keeps its own state; the lines are only shown beside it
    FRAME IMPFIX23: Remove & Replace and Replace lines of one item (`mixed`) add their replacement quantities; the removal stays its own total. A row
    whose lines carry no established activity and are all read alike keeps its own comparison of quantity only.
    `line_reading` keeps what the grouped lines alone read as."""
    st, unit, apart_own, mixed = l.get("state"), l.get("required_unit"), work["apart"], work["mixed"]
    req = None if l.get("two_facet_unresolved") else l.get("required_operation")
    beside = any(x.get("separate") for x in work["lines"])
    lone = _removal_alone(l, work)                         # FRAME IMPFIX18
    listed = dict(l, field_work=dict(work, conclusion="LISTED")) if beside or work["other_covering"] else l
    if l.get("label") or l.get("pipe_jack_size") or l.get("note") == "possible_cap_overlap":      # by size, or rows that may overlap: their own statement
        return l
    if apart_own and str(st).endswith("_NOT_COMPARED") and not l.get("hold_reasons"):
        return dict(l, field_work=dict(work, conclusion="LINES"))
    if st in ("MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED") and any(x.get("separate") and not x.get("held") for x in work["lines"]):
        return dict(listed, removal_only=True)            # FRAME IMPFIX17: no replacement line, but not "no carrier line" either
    if st not in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_DIFFERENCE", "OPERATION_SPLIT", "UNMAPPED_REVIEW") or l.get("hold_reasons") \
            or not any(not x.get("separate") for x in work["lines"]) or not (work["by_activity"] or beside or apart_own or mixed or lone):
        return listed
    reading = {k: l[k] for k in ("state", "carrier_operation", "operation_match", "operation_delta", "approved_quantity", "approved_unit",
                                 "note", *_ONE_READING_KEYS) if k in l}

    def told(conclusion, **now):
        kept = {k: v for k, v in l.items() if k not in _ONE_READING_KEYS and k not in ("note", "activity_totals")}
        return dict(kept, field_work=dict(work, conclusion=conclusion, required_operation=req, **now.pop("more", {})), line_reading=reading,
                    **{"operation_delta": [], "carrier_operation": None, "required_scope_difference": None, "approved_quantity": None,
                       "approved_unit": None, **now})

    def listing():
        by, unknown = {}, []
        for x in work["lines"]:
            if x.get("separate"):
                continue
            if "ACTIVITY" in x.get("open", ()):
                unknown.append({"operation": UNKNOWN_OP, "quantity": x["qty"], "unit": x["unit"]})      # FRAME IMPFIX23: never added together
            else:
                by.setdefault((x["op"], x["unit"]), []).append(x["qty"])
        return [{"operation": op, "quantity": exact_total(q), "unit": u} for (op, u), q in sorted(by.items())] + unknown
    if work["covering_open"] and not apart_own and not work["taken_off"] and not work["unit_open"] and st in ("MATCHED", "QUANTITY_DIFFERENCE") \
            and l.get("operation_match") is None:
        return listed                                     # FRAME IMPFIX23: quantity only; the row's own words say the work is not compared
    if work["covering_open"]:
        return told("ACTIVITY_OPEN", state="OPERATION_SPLIT", operation_match=None, approved_operations=listing())
    if lone:                                              # FRAME IMPFIX18
        return told("REMOVAL_ALONE", state="OPERATION_SPLIT", operation_match=None, approved_operations=listing(), removal_only=True)
    if apart_own and (work["other_operation"] or (work["unit_open"] and st == "OPERATION_SPLIT")
                      or req not in ("R_AND_R", "REPLACE", None)):       # FRAME IMPFIX17
        return told("WORK_LISTED", state="OPERATION_SPLIT", operation_match=None, approved_operations=listing())
    if work["unit_open"] and apart_own:
        return dict(l, operation_match=None, operation_delta=[], field_work=dict(work, conclusion="LINES"))
    if work["unit_open"]:
        return dict(listed, operation_match=None, operation_delta=[]) if beside and l.get("operation_match") is False and st == "UNMAPPED_REVIEW" else listed
    if work["other_operation"]:
        apart = _removal_apart(l, work) if beside else None
        return dict(apart, field_work=dict(work, conclusion="OTHER_DIFFERENCE"), line_reading=reading) if apart else listed
    gone, new = work["removal"], work["replacement"]
    rr, own, bare = work["rr"], work["separate"], work["replace_only"]
    if not new or l.get("required_quantity") is None or (rr and not own and not bare) or (req != "R_AND_R" and not (apart_own or mixed)):
        return listed                                     # one ordinary R&R reading, or no replacement line: the row already says it
    need = float(l["required_quantity"])

    def against(total):
        state, basis, diff = classify(need, total["quantity"], unit)
        return dict(total, state=state, difference=diff, tolerance_basis=basis)
    new, gone = against(new), against(gone) if gone else None
    short = bool(gone) and gone["state"] == "QUANTITY_DIFFERENCE" and gone["difference"] > 0
    # FRAME IMPFIX17 (Director ruling, v2.515): beside an R&R line no amount, equal, near, below or above, says which work it is
    overlap = bool(rr and own)
    differs = new["state"] == "QUANTITY_DIFFERENCE"
    figures = {"approved_quantity": new["quantity"], "approved_unit": unit, "tolerance_basis": new["tolerance_basis"],
               "required_scope_difference": new["difference"] if differs else None}
    if req != "R_AND_R":                                  # FRAME IMPFIX17: the requirement gives no removal to compare with
        return told("REMOVAL_QUALIFIED" if overlap else "REMOVAL_LISTED",
                    more={"replacement": new, "removal": dict(gone, state=None, difference=None), "rr": against(rr) if rr else None},
                    state=new["state"], operation_match=True if req == "REPLACE" and not rr else None,
                    **({"removal_qualified": True} if overlap else {}), **figures)
    if work["removal_open"] and (gone is None or short):
        more = {"replacement": new, "removal": dict(gone, state=None, difference=None) if gone else None}
        if differs:
            return told("REMOVAL_OPEN", more=more, state="QUANTITY_DIFFERENCE", operation_match=None, **figures)
        return told("REMOVAL_OPEN", more=more, state="OPERATION_SPLIT", operation_match=None, approved_operations=listing())
    if gone is None:
        return told("NO_REMOVAL", more={"replacement": new}, state="OPERATION_DIFFERENCE", operation_match=False, carrier_operation="REPLACE",
                    operation_delta=["remove_existing"], approved_quantity=new["quantity"], approved_unit=unit)
    if overlap:                              # short even with every separate removal counted in full: that much is supported and stated
        return told("REMOVAL_QUALIFIED", more={"replacement": new, "removal": gone if short else dict(gone, state=None, difference=None), "rr": against(rr)},
                    state="QUANTITY_DIFFERENCE" if short else new["state"], operation_match=None, removal_qualified=True, **figures)
    both = new["state"] == "MATCHED" and gone["state"] == "MATCHED"
    return told("BOTH_COMPARED", more={"replacement": new, "removal": gone}, state="MATCHED" if both else "QUANTITY_DIFFERENCE",
                operation_match=True, **figures)


def _relate_field_work(comparison, summary, building=None):
    """FRAME IMPFIX14 / IMPFIX15: ONE view's rows, after its holds: every required field covering read with this building's own lines (field_work).
    FRAME IMPFIX17: and every other required component whose own lines list a removal beside another line. FRAME IMPFIX18: or only a removal,
    where the row would otherwise compare its quantity alone.
    The tear-off item's carrier-only row stays as it was. It gains `related_to` when all its lines belong to a covering here, or
    `other_covering` when one names another covering. A comparison without such lines is returned as it is."""
    if not isinstance(comparison, Mapping):
        return comparison
    lines = list(comparison.get("lines") or ())
    asked = any(l.get("category_id") == FIELD_REMOVAL_CATEGORY and l.get("required_quantity") is not None for l in lines)
    found, others = {}, {}
    for l in lines:
        cat, covering = l.get("category_id"), l.get("category_id") in field_category_ids()
        drip = cat in ACTIVITY_CATEGORIES
        if l.get("required_quantity") is None or (cat in _NO_COMPONENT and not drip) or (covering and asked):
            continue
        work = field_work(summary, cat, l.get("required_unit"), building)
        if work and covering:
            found[cat] = work
        elif drip:
            # FRAME IMPFIX23: drip edge keeps its own list of recorded activities, except where every line is an established removal, Remove &
            # Replace or Replace in the required unit. Then the replacement is compared and the removal is its own total, as for other items.
            if work and (work["apart"] or work["mixed"]) and work["replacement"] and not (work["covering_open"] or work["unit_open"] or work["other_operation"]) \
                    and l.get("state") in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_DIFFERENCE", "OPERATION_SPLIT"):
                others[cat] = work
        elif work and (work["apart"] or work["mixed"] or _removal_alone(l, work)):
            others[cat] = work
    if others:
        lines = [_with_field_work(l, others[l["category_id"]]) if l.get("category_id") in others and l.get("required_quantity") is not None else l
                 for l in lines]
    if not found:
        return dict(comparison, lines=lines) if others else comparison
    apart = min(len(w["other_covering"]) for w in found.values())
    linked = sorted(c for c, w in found.items() if any(x.get("separate") for x in w["lines"]))

    lines = [_with_field_work(l, found[l["category_id"]]) if l.get("category_id") in found and l.get("required_quantity") is not None else l
             for l in lines]
    alone = any(l.get("removal_only") for l in lines if l.get("category_id") in found)       # FRAME IMPFIX17

    def row(l):
        if l.get("category_id") == FIELD_REMOVAL_CATEGORY and l.get("state") == "ACKNOWLEDGED_ONLY" and (apart or linked):
            return dict(l, **({"other_covering": True} if apart else {"related_to": linked, **({"removal_only": True} if alone else {})}))
        return l
    return dict(comparison, lines=[row(l) for l in lines])


def _open_absences(comparison):
    """FRAME IMPFIX12: the same rows; one with no carrier line also says that its absence is not a finding (the estimate was not fully read or
    listed, or its settled lines are not filed under any item). The state and every figure stay."""
    if not isinstance(comparison, Mapping):
        return comparison
    return dict(comparison, lines=[dict(l, absence_not_concluded=True) if l.get("state") == "MISSING_FROM_CARRIER" else l
                                   for l in comparison.get("lines") or ()])


def _shake_dual(required):
    """FRAME IMPFIX12: the field covering's own two figures, from the required list alone (module3_caller reads the same entry)."""
    fid = next((f for f in sorted(dual_field_ids()) if f in (required or {})), None)
    return None if fid is None else {k: required[fid].get(k) for k in ("comparison_quantity", "comparison_unit", "supporting_quantity",
                                                                      "supporting_unit")}


def _required_view(required, required_lines, comparison):
    """FRAME IMPFIX12: one building's required scope with no carrier side, in the shape of a report without an estimate: its own keyed
    figures (each combined item once), its lines' authorities, and the reconciliations its comparison already carries. No math."""
    folded = {c for v in required.values() for c in (v.get("combined_from") or ())}
    rows = []
    for key, v in required.items():
        if key in folded:
            continue
        combined = key == "RIDGE_HIP_CAP__combined"
        cites = [_view_citations(required_lines, c) for c in (("RIDGE_CAPS", "HIP_CAPS") if combined else (key,))]
        rows.append({"category_id": "RIDGE_HIP_CAP" if combined else key, "quantity": v.get("comparison_quantity"),
                     "unit": v.get("comparison_unit"), "citation": "; ".join(dict.fromkeys(c for c in cites if c)) or None})
    return {"mode": "REQUIRED_SCOPE_ONLY", "required_scope": rows, "shake_dual": _shake_dual(required),
            **{k: comparison[k] for k in ("mixed_rounding", "edge_rounding", "valley_rounding", "board_rounding") if comparison.get(k)}}


def _required_by_building(module2_result):
    """FRAME IMPFIX29 (Owner v2.538): {"required_by_building": [{structure_id, required_view}]} - each selected building's own required scope, keyed and
    reconciled from its own lines and areas exactly as its comparison is, for a report that states the required scope and no comparison. {} with
    fewer than two. It reads the result; no comparison, state or count uses it."""
    by_structure = [(str(sid), lines) for sid, lines in _aggregated_scope_by_structure(module2_result) if lines]
    if len(by_structure) < 2:
        return {}
    issued, convex, mixed = _field_facet_receipts(module2_result), _convex_layer_sf(module2_result), _mixed_receipts(module2_result)
    edges, valleys, boards = (_edge_receipts_all(module2_result), _valley_receipts_all(module2_result), _board_receipts_all(module2_result))
    areas, by_system, whole = (_structure_affected_sf(module2_result), _structure_system_affected_sf(module2_result), _affected_sf(module2_result))
    out = []
    for sid, lines in by_structure:
        area = _per_system(by_system.get(sid), areas.get(sid, whole))
        _check_field_view(lines, issued, sid)
        required, totals = _q8b_key_and_normalize(_required_lines_with_item(lines), area)
        _canonical_convex_required(required, totals, lines, convex)
        mx = _canonical_mixed_required(required, totals, lines, mixed, area, sid)
        ed = _canonical_edge_required(required, totals, lines, edges, sid)
        va = _canonical_valley_required(required, totals, lines, valleys, area, mx, sid)
        bd = _canonical_board_required(required, totals, lines, boards, sid)
        view = _surface_mixed_rounding(build_comparison(required, None), mx)                  # inert: no lines
        view = _surface_edge_assembly(view, lines, edges, ed, sid)
        view = _surface_valley_assembly(view, lines, valleys, va, sid)
        view = _surface_layer_boards(view, lines, boards, bd, sid)
        out.append({"structure_id": sid, "required_view": _required_view(required, lines, view)})
    return {"required_by_building": out}


def _basis_reason(facts, selected, compared, lines_given, limited, unmatched):
    """FRAME IMPFIX12: in plain words, what a ready comparison does NOT say; None when there is nothing to add. The status alone means only
    that this step ran: `comparison_basis` says whether anything was compared.
    FRAME IMPFIX13: a scope that gives nothing to compare with is named first, as the scope's own reason, never as a lack of carrier evidence.
    Lines that are all undecided put the comparison on hold; that is not the same as no line."""
    said, held = [], facts.get("held_evidence") or []
    no_items = "no item is reported as matching, different or missing"
    if facts["comparison_basis"] == "NONE" and (facts.get("all_lines_held") or facts.get("selected_lines_held")):
        which = "recorded for comparison" if facts.get("all_lines_held") else "confirmed to a selected building"
        said.append(f"the comparison is on hold, because every carrier line {which} is still undecided; {no_items}")
    elif facts["comparison_basis"] == "NONE":
        why = ("no carrier line was given for comparison" if not lines_given else
               {"EMPTY": "no repair work is selected", "NOT_ESTABLISHED": "the repair scope lists no required item and does not record why",
                "BUILDING_NOT_RECORDED": "it is not recorded which measured building the repair scope is for"}.get(
                    facts.get("repair_scope_state"), "no confirmed carrier line is for a building in the selected repair scope"))
        said.append(f"no comparison is stated, because {why}; {no_items}")
    elif facts["comparison_basis"] == "PARTIAL":
        said.append(f"{len(selected) - len(compared)} of {len(selected)} selected buildings have no settled carrier line; those are not "
                    "compared, and none of their items is reported as missing")
        on_hold = sum(1 for b in facts.get("scope_buildings") or () if b["use"] == "REQUIRED_SCOPE_ONLY" and b.get("held_lines"))
        if on_hold:
            said.append(f"selected buildings on hold, because every carrier line confirmed to them is still undecided: {on_hold}")
    if held:
        known = sum(1 for x in held if x.get("building_confirmed"))
        said.append(f"carrier lines held for a decision, not compared: {len(held)}"
                    + (f" (building confirmed: {known}; building not confirmed: {len(held) - known})" if "building_confirmed" in held[0] else ""))
    if limited:
        said.append("the estimate was also not fully read or listed" if facts["comparison_basis"] == "NONE" else
                    "the estimate was not fully read or listed, so an item without a carrier line is not a finding")
    if unmatched:
        said.append(f"buildings whose confirmed lines are not matched to any item: {unmatched}; there an item without a line is not a finding")
    return ("The comparison step ran. " + "; ".join(said)[:1].upper() + "; ".join(said)[1:] + ".") if said else None


def carrier_record_problems(module2_result: Any, carrier_summary: Mapping[str, Any]) -> list:
    """FRAME IMPFIX6 (D1): the assignment problems of a carrier side that has no line to compare (a completed review and the lines set
    outside this analysis), by the same rules and the same measured inventory as a comparison. Compares nothing."""
    inventory = _measured_inventory(module2_result)
    return building_assignment_problems(carrier_summary, list(inventory) if inventory is not None else [""], inventory)


# FRAME IMPFIX11: what a true empty selection must show. The first group has to be recorded, and empty; the second may be missing.
_EMPTY_IF_RECORDED = ("aggregated_scope", "aggregated_scope_by_structure", "components", "unsupported_operations", "held_operations",
                      "pending_confirmations", "low_slope_holds")
_EMPTY_IF_PRESENT = ("replacement_facets", "repair_facets", "system_boundary_disclosures", "repair_patch_clusters", "field_repairs",
                     "field_repair_groups", "wall_runs", "pitch_break_transitions", "application_methods", "edge_assemblies",
                     "valley_assemblies", "layer_stacks", "localized_transition_repairs", "low_slope_components")


def _repair_scope_state(module2_result, scoped_sids, buildings):
    """FRAME IMPFIX11: why this repair scope gives the carrier lines nothing to be compared with, or None when it does.
    EMPTY: the result records that no repair work is selected. NOT_ESTABLISHED: it lists no required item, but does not record that nothing
    was selected (an older or partial result, or a selected object without a line). BUILDING_NOT_RECORDED: there is required work and there
    are several measured buildings, but the result does not say which one the work is on. Reads the result; decides no quantity."""
    get = (module2_result.get if isinstance(module2_result, Mapping) else lambda k: getattr(module2_result, k, None))
    if list(_aggregated_scope(module2_result)):
        return "BUILDING_NOT_RECORDED" if len(buildings) > 1 and not scoped_sids else None
    recorded = [get(k) for k in _EMPTY_IF_RECORDED]
    area = get("affected_SF_raw_total")
    if (all(isinstance(v, (list, tuple)) and not v for v in recorded) and not any(get(k) for k in _EMPTY_IF_PRESENT)
            and isinstance(area, (int, float)) and not isinstance(area, bool) and area == 0):
        return "EMPTY"
    return "NOT_ESTABLISHED"


def _with_scope_facts(comparison, facts):
    """FRAME IMPFIX2: what the comparison does not cover travels beside it (names only, no line, quantity or reason). Absent when
    there is nothing to say, so every other comparison is unchanged."""
    return dict(comparison, **facts) if facts and isinstance(comparison, Mapping) else comparison


def build_scope_comparison(module2_result: Any, carrier_summary: Optional[Mapping[str, Any]]) -> Mapping[str, Any]:
    """Build scope comparison from resolved Module 2 and Carrier Parser outputs."""
    if carrier_summary is None:
        _check_field_view(_aggregated_scope(module2_result), _field_facet_receipts(module2_result))   # FRAME MB01d-K9 r1e C5
        required, required_totals = _q8b_key_and_normalize(                            # FRAME MB-01c / Q8-B r1 (F-B-01)
            _required_lines_with_item(_aggregated_scope(module2_result)),
            _system_affected_sf(module2_result),        # FRAME v104d: per system (QA Q1 (a))
        )
        _canonical_convex_required(required, required_totals, _aggregated_scope(module2_result),
                                   _convex_layer_sf(module2_result))                 # FRAME MB-01b R3b r1a
        _mx_recon = _canonical_mixed_required(required, required_totals, _aggregated_scope(module2_result),
                                              _mixed_receipts(module2_result),
                                              _system_affected_sf(module2_result))   # FRAME MB-01b R3c r1a
        _ops_all, _unres_all = _two_facet_required_operations(module2_result)
        _ed_rcpt = _edge_receipts_all(module2_result)                                # FRAME MB-01b Q4-EDGE r1
        _ed_recon = _canonical_edge_required(required, required_totals, _aggregated_scope(module2_result), _ed_rcpt)
        _va_rcpt = _valley_receipts_all(module2_result)                              # FRAME MB-01b Q2-VALLEY r1
        _va_recon = _canonical_valley_required(required, required_totals, _aggregated_scope(module2_result), _va_rcpt,
                                               _system_affected_sf(module2_result), _mx_recon)
        comparison = build_comparison(required, None, required_operations=_ops_all or None)   # inert: no lines
        comparison = _surface_mixed_rounding(comparison, _mx_recon)                  # FRAME MB-01b R3c r1a
        comparison = _surface_edge_assembly(comparison, _aggregated_scope(module2_result), _ed_rcpt,
                                            _ed_recon)                               # FRAME MB-01b Q4-EDGE r1
        comparison = _surface_valley_assembly(comparison, _aggregated_scope(module2_result), _va_rcpt,
                                              _va_recon)                             # FRAME MB-01b Q2-VALLEY r1
        _bd_rcpt = _board_receipts_all(module2_result)                               # FRAME MB-01b Q5-LAYERS r1
        _bd_recon = _canonical_board_required(required, required_totals, _aggregated_scope(module2_result), _bd_rcpt)
        comparison = _surface_layer_boards(comparison, _aggregated_scope(module2_result), _bd_rcpt, _bd_recon)
        comparison = _surface_low_slope(comparison, _aggregated_scope(module2_result),
                                        _low_slope_receipts_all(module2_result))     # FRAME MB-01c / Q8-A r1
        return {"status": "REQUIRED_SCOPE_ONLY", "required": required,
                "required_totals": required_totals, "scope_comparison": comparison, **_required_by_building(module2_result)}

    if carrier_summary.get("parser_status") == "NEEDS_CONFIRMATION":
        return {"status": "CARRIER_NEEDS_ESTIMATE_SELECTION",
                "reason": "carrier parser status requires resolved single estimate before comparison",
                "carrier_flags": tuple(carrier_summary.get("flags", ())),
                "duplicate_comparison_categories": tuple(carrier_summary.get("duplicate_comparison_categories", ())),
                "scope_comparison": None}

    _finv = _field_facet_receipts(module2_result)       # FRAME MB01d-K9 r1e C5: the producer's issued field material
    _check_field_view(_aggregated_scope(module2_result), _finv)   # FRAME MB01d-K9 r1e C5: every view, before it is keyed
    required, required_totals = _q8b_key_and_normalize(                                # FRAME MB-01c / Q8-B r1 (F-B-01)
        _required_lines_with_item(_aggregated_scope(module2_result)),
        _system_affected_sf(module2_result),            # FRAME v104d: per system (QA Q1 (a))
    )
    _cvx_sf = _convex_layer_sf(module2_result)          # FRAME MB-01b R3b r1a: the canonical convex subtotal
    _cvx_recon = _canonical_convex_required(required, required_totals, _aggregated_scope(module2_result), _cvx_sf)
    _mx_rcpt = _mixed_receipts(module2_result)          # FRAME MB-01b R3c r1a: the canonical mixed-transition quantities
    _mx_recon = _canonical_mixed_required(required, required_totals, _aggregated_scope(module2_result), _mx_rcpt,
                                          _system_affected_sf(module2_result))
    _ed_rcpt = _edge_receipts_all(module2_result)       # FRAME MB-01b Q4-EDGE r1: the canonical edge-assembly quantities
    _ed_recon = _canonical_edge_required(required, required_totals, _aggregated_scope(module2_result), _ed_rcpt)
    _va_rcpt = _valley_receipts_all(module2_result)     # FRAME MB-01b Q2-VALLEY r1: the canonical valley quantities
    _va_recon = _canonical_valley_required(required, required_totals, _aggregated_scope(module2_result), _va_rcpt,
                                           _system_affected_sf(module2_result), _mx_recon)
    _bd_rcpt = _board_receipts_all(module2_result)      # FRAME MB-01b Q5-LAYERS r1: the canonical installed-board quantities
    _bd_recon = _canonical_board_required(required, required_totals, _aggregated_scope(module2_result), _bd_rcpt)
    _ls_rcpt = _low_slope_receipts_all(module2_result)  # FRAME MB-01c / Q8-A r1: the shared low-slope receipts (echo)
    # v72 DEFECT 2: a FULL replacement (every scoped facet replaced, none repaired) flips the required
    # activity code for the non-shake components to REPLACE — they come off with the shakes anyway. A
    # repair or a mixed roof stays R&R for everything (conservative: only a clean full replacement
    # promotes to REPLACE). The always-R&R exceptions are enforced inside build_comparison.
    _repl = list(getattr(module2_result, "replacement_facets", ()) or ()) if not isinstance(module2_result, Mapping) else list(module2_result.get("replacement_facets", ()) or ())
    _rep = list(getattr(module2_result, "repair_facets", ()) or ()) if not isinstance(module2_result, Mapping) else list(module2_result.get("repair_facets", ()) or ())
    is_replacement = bool(_repl) and not _rep

    # PER-STRUCTURE COMPARISON (§5 covers what the USER scoped, not what the carrier scoped).
    # The scoped set is EXACTLY the structures Module 2 built components on (aggregated_scope_by_structure
    # is grouped by each component's facet, and components come only from the user's confirmed events).
    # Fires only with 2+ scoped structures; a single-structure roof (one entry, or an anonymous "")
    # falls straight through to the unchanged single path below and renders byte-identically.
    by_structure = [(str(sid), lines) for sid, lines in _aggregated_scope_by_structure(module2_result) if lines]
    # FRAME IMPFIX1 — ASK, DO NOT GUESS, ON EVERY PATH. Each carrier line must be attributable to one building of the
    # MEASUREMENT, even when only one building is scoped. One line that is not withholds the whole comparison: comparing the rest
    # would either lose it silently or set one building's lines against another's required side. The required scope is unaffected.
    scoped_sids = [sid for sid, _ in by_structure]
    # FRAME IMPFIX2: the measurement's inventory decides which buildings exist. Without one the scoped ids are all that is known, and
    # building_assignment_problems then accepts only lines confirmed to one of them. A scoped building the inventory does not hold
    # is a contradiction, never a second reading.
    inventory = _measured_inventory(module2_result)
    buildings = list(inventory) if inventory is not None else (list(dict.fromkeys(scoped_sids)) or [""])
    problems = building_assignment_problems(carrier_summary, buildings, inventory)
    _has_lines = any(carrier_summary.get(k) for k in ("approved_lines", "excluded_lines", "unmapped_lines"))
    if _has_lines and any(sid not in buildings for sid in scoped_sids):
        problems.append({"reason": "SCOPE_NOT_IN_MEASUREMENT", "label": None, "structure_id": None, "category_id": None, "line": None})
    if _has_lines and len(buildings) > 1 and "" in scoped_sids:
        problems.append({"reason": "SCOPED_WORK_HAS_NO_BUILDING", "label": None, "structure_id": "", "category_id": None, "line": None})
    if problems:
        on = {str(l.get("structure_id") or "") for k in ("approved_lines", "excluded_lines", "unmapped_lines")
              for l in (carrier_summary.get(k) or ())}
        return {"status": "CARRIER_NEEDS_STRUCTURE_MAPPING",
                "reason": "one or more carrier lines are not confirmed to a measured building; "
                          "the building of each line must be set before a comparison can be built",
                "unmapped_carrier_structures": sorted({str(p["label"] or "(no building named)") for p in problems}),
                "scoped_structures_without_carrier": [sid for sid in scoped_sids if sid not in on],
                "assignment_problems": problems,
                "required": required, "required_totals": required_totals,
                "scope_comparison": None}
    # FRAME IMPFIX2 (Owner decision 3): the names of what this comparison leaves out, and whether the estimate-level wood-shake
    # acknowledgment belongs to a building in this scope.
    # FRAME IMPFIX11: two different facts, never one list. buildings_not_selected: MEASURED buildings with carrier lines that are not in the
    # selected repair scope. excluded_structures: unmeasured structures the user put outside this analysis, by the names the user gave.
    # repair_scope_state: this scope gives nothing to compare with; no measured building is then said to be left out of it.
    _scope_facts: dict = {}
    _not_scoped = buildings_outside_scope(carrier_summary, scoped_sids) if len(buildings) > 1 else []
    _outside_names = outside_structure_names(carrier_summary)
    _scope_state = _repair_scope_state(module2_result, scoped_sids, buildings) if carrier_lines_to_compare(carrier_summary) else None
    # FRAME IMPFIX12 (IMPMAP2 A): decided HERE, once, from settled lines on a selected building; every consumer reads comparison_basis.
    #   CONFIRMED_LINES  each selected building has one   PARTIAL  some do; only those are compared   NONE  none does, or nothing is selected
    # With NONE no carrier-side row is made at all, so no consumer can read an item as missing. Owner ruling 1 of
    # December 25, 2026: a building whose only lines are HELD is not compared (confirmed_evidence); they stay visible in held_evidence.
    _several = len(buildings) > 1 or len(by_structure) >= 2
    _selected = list(dict.fromkeys(scoped_sids)) if _several else [scoped_sids[0] if scoped_sids else buildings[0]]
    _evidence_on = {} if _scope_state else {s: confirmed_evidence(carrier_summary, s if _several else None) for s in _selected}
    _compared = [s for s in _selected if _evidence_on.get(s)]
    _scope_facts["comparison_basis"] = "NONE" if not _compared else "PARTIAL" if len(_compared) < len(_selected) else "CONFIRMED_LINES"
    _limited = bool((carrier_summary.get("acknowledged") or {}).get("estimate_read_limit"))
    if _limited:
        _scope_facts["estimate_read_limit"] = carrier_summary["acknowledged"]["estimate_read_limit"]
    # FRAME IMPFIX13: which building a held line is confirmed to (if any) is a fact of its own, kept also when this scope selects nothing. What
    # is undecided about such a line is whether and how it counts. No building is worked out here for a line that has none confirmed.
    _words = building_labels([*buildings, *scoped_sids])
    _held_rows = {f"H{n}": str(l.get("structure_id") or UNNAMED_BUILDING)
                  for n, l in enumerate(carrier_summary.get("held_lines") or (), start=1)}
    _held_here = held_evidence(carrier_summary, [*buildings, *_held_rows.values()] if _scope_state and (_several or inventory is None)
                               else _selected if _several else None)
    for x in _held_here:
        if x.get("building_confirmed"):
            x["structure_id"] = _held_rows[x["ref"]]
            if _words.get(x["structure_id"]):
                x["building"] = _words[x["structure_id"]]
    _held_on = {s: sum(1 for x in _held_here if x.get("structure_id") == s) for s in _selected}
    if _held_here:
        _scope_facts["held_evidence"] = _held_here
        if not _compared and not _scope_state:
            if not any(carrier_summary.get(k) for k in ("approved_lines", "excluded_lines", "unmapped_lines")):
                _scope_facts["all_lines_held"] = True
            elif any(_held_on.values()):
                _scope_facts["selected_lines_held"] = True
    if _several:                                                    # the ids beside the report's words, for a consumer that reads the rows
        _scope_facts["scope_buildings"] = [
            {"structure_id": s, "label": _words.get(s) or "Another measured building", "use": use,
             **({"held_lines": _held_on[s]} if _held_on.get(s) else {})} for use, ids in (
                ("COMPARED", _compared), ("REQUIRED_SCOPE_ONLY", [s for s in _selected if s not in _compared]),
                ("NOT_SELECTED", [] if _scope_state else _not_scoped)) for s in ids]
    if _scope_facts["comparison_basis"] != "CONFIRMED_LINES":
        _scope_facts["shake_dual"] = _shake_dual(required)          # the whole required list's, whatever rows are left
    if _scope_state:                                                # FRAME IMPFIX13: before the reason is written, which reads it
        _scope_facts["repair_scope_state"] = _scope_state
        if carrier_summary.get("held_lines"):
            _scope_facts["carrier_lines_held"] = True
    _reason = _basis_reason(_scope_facts, _selected, _compared, carrier_lines_to_compare(carrier_summary), _limited,
                            list(_evidence_on.values()).count("UNMATCHED"))
    _why = {"reason": _reason} if _reason else {}
    if _outside_names:
        _scope_facts["excluded_structures"] = list(_outside_names)
    if _not_scoped or _outside_names:
        # FRAME IMPFIX6: the report's own words, from the whole measurement, for the buildings left out and (several buildings) covered
        _labels = building_labels([*buildings, *scoped_sids])
        if _not_scoped and not _scope_state:
            _scope_facts["buildings_not_selected"] = sorted(_labels.get(s) or "Another measured building" for s in _not_scoped)
        if len(buildings) > 1:
            _scope_facts["covered_buildings"] = sorted(_labels[s] for s in dict.fromkeys(_compared or scoped_sids) if _labels.get(s))
    if _not_scoped and (carrier_summary.get("acknowledged") or {}).get("wood_shake_repair") \
            and not shake_acknowledged_in_scope(carrier_summary, scoped_sids):
        _scope_facts["acknowledgment_in_scope"] = False

    if len(by_structure) >= 2:
        aff = _structure_affected_sf(module2_result)
        aff_sys = _structure_system_affected_sf(module2_result)   # FRAME v104d: per structure, per system
        _fallback_sf = _affected_sf(module2_result)
        structure_comparisons = []
        for sid, lines in by_structure:
            _aff_sid = _per_system(aff_sys.get(sid), aff.get(sid, _fallback_sf))
            _check_field_view(lines, _finv, sid)                 # FRAME MB01d-K9 r1e C5: this structure's issued material
            req_sid, tot_sid = _q8b_key_and_normalize(_required_lines_with_item(lines), _aff_sid)   # Q8-B r1 (F-B-01)
            _recon_sid = _canonical_convex_required(req_sid, tot_sid, lines, _cvx_sf)   # FRAME MB-01b R3b r1a
            _mx_recon_sid = _canonical_mixed_required(req_sid, tot_sid, lines, _mx_rcpt, _aff_sid, sid)   # R3c r1a
            _ed_recon_sid = _canonical_edge_required(req_sid, tot_sid, lines, _ed_rcpt, sid)            # Q4-EDGE r1
            _va_recon_sid = _canonical_valley_required(req_sid, tot_sid, lines, _va_rcpt, _aff_sid, _mx_recon_sid,
                                                       sid)                                        # Q2-VALLEY r1
            _bd_recon_sid = _canonical_board_required(req_sid, tot_sid, lines, _bd_rcpt, sid)        # Q5-LAYERS r1
            carrier_sid = _carrier_view_for_structure(carrier_summary, sid)
            ops_sid, unres_sid = _two_facet_required_operations(module2_result, sid)
            comp_sid = _surface_chimney_tops(_surface_rain_caps(_surface_mixed_scope(_surface_unresolved(_surface_pipe_jack(
                _q8b_build_comparison(req_sid, carrier_sid, required_operations=ops_sid or None,
                                      is_replacement=is_replacement), req_sid, carrier_sid,   # FRAME MB-01c / Q8-B R10-C1
                _pjsv.evidence_for_view(carrier_summary, sid), is_replacement), unres_sid), lines), lines),
                lines)   # AP-04b r1b; v99; AP-04b r2; FRAME AP-04c r1
            comp_sid = _surface_extra_base(comp_sid, lines)   # FRAME MB-01b S1: never an agreement or an omission
            comp_sid = _surface_field_repair(comp_sid, lines, _splice_items(module2_result))   # R4b r1; R3a-OS r1 words
            comp_sid = _surface_local_transition(comp_sid, lines, _local_items(module2_result))   # FRAME MB-01b OS-LOCAL r1
            comp_sid = _surface_splice_metal(comp_sid, lines, _splice_items(module2_result))   # FRAME MB-01b R3a-OS r1
            comp_sid = _surface_convex_overlap(comp_sid, lines, _convex_items(module2_result),
                                               _recon_sid)                                # FRAME MB-01b R3b r1 / r1a
            comp_sid = _surface_wall_assembly(comp_sid, lines, _wall_items(module2_result))   # FRAME MB-01b R5a r1
            comp_sid = _surface_mixed_transition(comp_sid, lines, _mixed_items(module2_result))   # FRAME MB-01b R3c r1
            comp_sid = _surface_mixed_rounding(comp_sid, _mx_recon_sid)                         # FRAME MB-01b R3c r1a
            comp_sid = _surface_edge_assembly(comp_sid, lines, _ed_rcpt, _ed_recon_sid, sid)    # FRAME MB-01b Q4-EDGE r1
            comp_sid = _surface_valley_assembly(comp_sid, lines, _va_rcpt, _va_recon_sid, sid)  # FRAME MB-01b Q2-VALLEY r1
            comp_sid = _surface_layer_boards(comp_sid, lines, _bd_rcpt, _bd_recon_sid, sid)     # FRAME MB-01b Q5-LAYERS r1
            comp_sid = _surface_low_slope(comp_sid, lines, _ls_rcpt, sid)                      # FRAME MB-01c / Q8-A r1
            structure_comparisons.append({"structure_id": sid, "scope_comparison": comp_sid,
                                          "required": req_sid, "required_totals": tot_sid})
        # The top-level scope_comparison stays the POOLED comparison so any single-block consumer
        # (shake_dual, required_scope fallbacks) is unchanged; the renderer prefers structure_comparisons.
        # Pooled view: resolved across ALL structures. Two structures that legitimately differ leave the
        # category unresolved HERE only — each structure block above carries its own resolved operation.
        ops_all, _unres_pooled = _two_facet_required_operations(module2_result)
        # FRAME IMPFIX1: the roof-level rows are built with NO carrier lines and then restated from the buildings' own results
        # (_pool_from_buildings, last step below). No building's lines ever stand for the whole roof.
        _no_carrier = dict(carrier_summary_for_building(carrier_summary, None), approved_lines=[], excluded_lines=[],
                           unmapped_lines=[])
        if "pipe_jack_evidence" in _no_carrier:
            _no_carrier["pipe_jack_evidence"] = []
        pooled = _q8b_build_comparison(required, _no_carrier, required_operations=ops_all or None,
                                       is_replacement=is_replacement)                       # FRAME MB-01c / Q8-B R10-C1
        # FRAME AP-04b r1b: the pooled view states a sized pipe-jack agreement only if every building block does.
        pooled = _pjsv.pool_from_structures(
            _surface_pipe_jack(pooled, required, _no_carrier, _pjsv.evidence_for_view(_no_carrier),
                               is_replacement),
            structure_comparisons)
        pooled = _surface_rain_caps(pooled, _aggregated_scope(module2_result))   # FRAME AP-04b r2: never pooled agreement
        pooled = _surface_chimney_tops(pooled, _aggregated_scope(module2_result))   # FRAME AP-04c r1: likewise
        pooled = _surface_extra_base(pooled, _aggregated_scope(module2_result))     # FRAME MB-01b S1: likewise
        pooled = _surface_field_repair(pooled, _aggregated_scope(module2_result),
                                       _splice_items(module2_result))                # FRAME MB-01b R4b r1; R3a-OS r1
        pooled = _surface_local_transition(pooled, _aggregated_scope(module2_result),
                                           _local_items(module2_result))             # FRAME MB-01b OS-LOCAL r1
        pooled = _surface_splice_metal(pooled, _aggregated_scope(module2_result),
                                       _splice_items(module2_result))                # FRAME MB-01b R3a-OS r1
        pooled = _surface_convex_overlap(pooled, _aggregated_scope(module2_result),
                                         _convex_items(module2_result), _cvx_recon)  # FRAME MB-01b R3b r1 / r1a
        pooled = _surface_wall_assembly(pooled, _aggregated_scope(module2_result), _wall_items(module2_result))   # R5a r1
        pooled = _surface_mixed_transition(pooled, _aggregated_scope(module2_result),
                                           _mixed_items(module2_result))                 # FRAME MB-01b R3c r1
        pooled = _surface_mixed_rounding(pooled, _mx_recon)                              # FRAME MB-01b R3c r1a
        pooled = _surface_edge_assembly(pooled, _aggregated_scope(module2_result), _ed_rcpt,
                                        _ed_recon)                                       # FRAME MB-01b Q4-EDGE r1
        pooled = _surface_valley_assembly(pooled, _aggregated_scope(module2_result), _va_rcpt,
                                          _va_recon)                                     # FRAME MB-01b Q2-VALLEY r1
        pooled = _surface_layer_boards(pooled, _aggregated_scope(module2_result), _bd_rcpt,
                                       _bd_recon)                                        # FRAME MB-01b Q5-LAYERS r1
        pooled = _surface_low_slope(pooled, _aggregated_scope(module2_result), _ls_rcpt)   # FRAME MB-01c / Q8-A r1
        # FRAME AP-04b r1d (QA-AP04b-r1c-L1, L1-05): the pooled view reads no per-building unmatched carrier item (each
        # building block holds its own), so the report could not say they exist. Carry the blocks' own list up, in
        # building order, ONLY when the pooled view has none; the comparison lines are untouched.
        _unres_blocks = [u for b in structure_comparisons
                         for u in ((b.get("scope_comparison") or {}).get("unresolved") or [])]
        if _unres_blocks and isinstance(pooled, dict) and not pooled.get("unresolved"):
            pooled = dict(pooled, unresolved=_unres_blocks)
        # FRAME IMPFIX9: per building, and before the roof-level rows are restated from the buildings' own results
        for b in structure_comparisons:
            b["scope_comparison"] = _hold_items(_settle_caps(b["scope_comparison"]), comparison_holds(carrier_summary, b["structure_id"]))
            b["scope_comparison"] = _relate_field_work(b["scope_comparison"], carrier_summary, b["structure_id"])   # FRAME IMPFIX14
            if _limited or _evidence_on.get(b["structure_id"]) == "UNMATCHED":                          # FRAME IMPFIX12
                b["scope_comparison"] = _open_absences(b["scope_comparison"])
        # FRAME IMPFIX12, Owner ruling 2 of December 25, 2026: a selected building without a settled line is shown with its required scope
        # beside the compared ones, in either order. It has no carrier-side row, so nothing of it is counted as missing.
        if _scope_facts["comparison_basis"] != "CONFIRMED_LINES":
            _alone = [b for b in structure_comparisons if b["structure_id"] not in _compared]
            if _compared:
                _scope_facts["buildings_required_only"] = [
                    {"structure_id": b["structure_id"],
                     "held_lines": _held_on.get(b["structure_id"], 0),               # FRAME IMPFIX13: confirmed to this building, undecided
                     "unassigned_held_lines": sum(1 for x in _held_here if x.get("building_confirmed") is False),
                     "required_view": _required_view(b["required"], dict(by_structure)[b["structure_id"]], b["scope_comparison"])}
                    for b in _alone]
            for b in _alone:
                b["scope_comparison"] = dict(b["scope_comparison"], lines=[], comparison_basis="NONE")
        pooled = _pool_from_buildings(pooled, [b for b in structure_comparisons if b["structure_id"] in _compared],
                                      compared_only=_scope_facts["comparison_basis"] != "CONFIRMED_LINES")
        pooled = _with_scope_facts(pooled, _scope_facts)                                                # FRAME IMPFIX1 / IMPFIX2
        return {"status": "COMPARISON_READY", **_why, "required": required, "required_totals": required_totals,
                "scope_comparison": pooled, "structure_comparisons": structure_comparisons,
                "scoped_structures": scoped_sids, "multi_structure": True, **_required_by_building(module2_result)}

    ops_all, unres_all = _two_facet_required_operations(module2_result)
    # FRAME IMPFIX1: one measured building -> all its confirmed or unheaded lines; several -> the ONE scoped building's own lines.
    if len(buildings) > 1:
        _own = scoped_sids[0] if scoped_sids else None
        _view = carrier_summary_for_building(carrier_summary, _own)
        _evidence = _pjsv.evidence_for_view(carrier_summary, _own if _own is not None else "")
    else:
        _view = carrier_summary_on_one_building(carrier_summary, buildings[0])
        _evidence = _pjsv.evidence_for_view(_view)
    comparison = _surface_chimney_tops(_surface_rain_caps(_surface_mixed_scope(_surface_unresolved(_surface_pipe_jack(
        _q8b_build_comparison(required, _view, required_operations=ops_all or None,
                              is_replacement=is_replacement), required, _view,             # FRAME MB-01c / Q8-B R10-C1
        _evidence, is_replacement), unres_all), _aggregated_scope(module2_result)),
        _aggregated_scope(module2_result)), _aggregated_scope(module2_result))   # AP-04b r1b; v99; r2; FRAME AP-04c r1
    comparison = _surface_extra_base(comparison, _aggregated_scope(module2_result))   # FRAME MB-01b S1
    comparison = _surface_field_repair(comparison, _aggregated_scope(module2_result),
                                       _splice_items(module2_result))                 # FRAME MB-01b R4b r1; R3a-OS r1
    comparison = _surface_local_transition(comparison, _aggregated_scope(module2_result),
                                           _local_items(module2_result))              # FRAME MB-01b OS-LOCAL r1
    comparison = _surface_splice_metal(comparison, _aggregated_scope(module2_result),
                                       _splice_items(module2_result))                 # FRAME MB-01b R3a-OS r1
    comparison = _surface_convex_overlap(comparison, _aggregated_scope(module2_result),
                                         _convex_items(module2_result), _cvx_recon)   # FRAME MB-01b R3b r1 / r1a
    comparison = _surface_wall_assembly(comparison, _aggregated_scope(module2_result),
                                        _wall_items(module2_result))                  # FRAME MB-01b R5a r1
    comparison = _surface_mixed_transition(comparison, _aggregated_scope(module2_result),
                                           _mixed_items(module2_result))              # FRAME MB-01b R3c r1
    comparison = _surface_mixed_rounding(comparison, _mx_recon)                       # FRAME MB-01b R3c r1a
    comparison = _surface_edge_assembly(comparison, _aggregated_scope(module2_result), _ed_rcpt,
                                        _ed_recon)                                    # FRAME MB-01b Q4-EDGE r1
    comparison = _surface_valley_assembly(comparison, _aggregated_scope(module2_result), _va_rcpt,
                                          _va_recon)                                  # FRAME MB-01b Q2-VALLEY r1
    comparison = _surface_layer_boards(comparison, _aggregated_scope(module2_result), _bd_rcpt,
                                       _bd_recon)                                     # FRAME MB-01b Q5-LAYERS r1
    comparison = _surface_low_slope(comparison, _aggregated_scope(module2_result), _ls_rcpt)   # FRAME MB-01c / Q8-A r1
    if len(buildings) == 1:                                                          # FRAME IMPFIX9
        comparison = _hold_items(_settle_caps(comparison), comparison_holds(carrier_summary))
        comparison = _relate_field_work(comparison, carrier_summary)              # FRAME IMPFIX14
    elif _own is not None:
        comparison = _hold_items(_settle_caps(comparison), comparison_holds(carrier_summary, _own))
        comparison = _relate_field_work(comparison, carrier_summary, _own)        # FRAME IMPFIX14
    if _limited or "UNMATCHED" in _evidence_on.values():                             # FRAME IMPFIX12
        comparison = _open_absences(comparison)
    if not _compared:
        comparison = dict(comparison, lines=[])                                      # FRAME IMPFIX12: comparison_basis NONE
    comparison = _with_scope_facts(comparison, _scope_facts)                         # FRAME IMPFIX2
    return {"status": "COMPARISON_READY", **_why, "required": required,
            "required_totals": required_totals, "scope_comparison": comparison}
