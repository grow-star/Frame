#!/usr/bin/env python3
"""
MODULE 3 — REPORT PROTOTYPE RENDERER  (first template)
======================================================
Turns the §3.1 section projection into a professional, standardized HTML report.
This is PRESENTATION ONLY — it adds no logic, no calculation, no state assignment.
It consumes the already-projected section data from the proven, contract-obeying
reference renderer (`render()` in module3_render_engine), so it
cannot drift from the §3.1 read-map. Sample data is the existing seed oracle.

Scope guards honored: no fancy visual design, no new logic/calc, no F9, no
Authority Library / code automation, no policy interpretation. Module 1/2, the
parser, and the comparison builder are imported/frozen — not modified.

Outputs: module3_report_sample_comparison.html
         module3_report_sample_required_scope_only.html
"""

import html
from module3_render_engine import ACTIVITY_NOTES, OPEN_ACTIVITY, render
from scope_argument_builder import required_work, work_location   # FRAME IMPFIX26: the one derivation; called here only for input without it
from package_content import (LOCAL_REPAIR, SECTION_REPLACEMENT, acknowledgment_words, legacy_titles, package_text,   # FRAME IMPFIX26: every material's
                             package_work, work_text)                                                           # own words, by system
from module3_keying import dual_field_ids
from operation_dimension import OP_LABEL, delta_phrase
from shared_category_registry import package_categories, registered_packages, system_for_field_category

# v72 DEFECT 3: platform-specific activity vocabulary. Xactimate and Symbility name the same operation
# differently; the argument must cite the platform the carrier actually used. UNKNOWN/MANUAL -> not in
# this map, so _operation_note falls back to the neutral OP_LABEL (nothing platform-specific).
_PLATFORM_ACTIVITY = {
    "XACTIMATE": {
        "R_AND_R": "R&R", "REPLACE": "Replace (+)", "REMOVE": "Remove (-)",
        "DETACH_RESET": "Detach & Reset (R)", "MATERIAL_ONLY": "material only (M)",
        "INSTALL_ONLY": "Install (I)", "TEAR_OFF": "Tear-off",
    },
    "SYMBILITY": {
        "R_AND_R": "Replace (w/ removal)", "REPLACE": "Replace", "REMOVE": "Remove",
        "DETACH_RESET": "Detach & reset", "MATERIAL_ONLY": "Material only",
        "INSTALL_ONLY": "Install", "TEAR_OFF": "Tear off",
    },
}
from repair_logic_library import lookup_entry
from category_display_names import category_display_name as cname
# ITEM 4 — the legend swatches are derived from the SVG's OWN colour constants. They used to be
# hardcoded twice and had drifted: the SVG drew affected zones RED while the legend showed BLUE-GREY
# (the old stub's palette), and transitions were drawn but had no legend entry at all.
from report_diagram_svg import (AFFECTED_FILL, AFFECTED_STROKE, FACET_FILL, FACET_STROKE,
                                REPLACED_FILL, REPLACED_STROKE,
                                TRANSITION_STROKE, VALLEY_STROKE)

DIAGRAM_DISCLAIMER = "Shading is representative; the percentage / square-foot value is authoritative."

# FRAME IMPFIX5 (O2): what was compared, and no more. It no longer says the two scopes cover the same area.
PRECONDITION_NOTE = ("This comparison uses the carrier lines confirmed for this repair scope. It does not establish that the "
                     "carrier estimate and this scope cover the same area.")

STATE_LABEL = {
    "QUANTITY_DIFFERENCE": "Quantity difference",
    "OPERATION_SPLIT": "More than one operation is listed",      # FRAME IMPFIX23: a line in an estimate says nothing about payment
    "MISSING_FROM_CARRIER": "No confirmed carrier line",        # FRAME IMPFIX5 (O1)
    "MISSING_FROM_CARRIER_EXCLUDED": "Carrier estimate marks excluded",
    "OPERATION_DIFFERENCE": "Repair Operation Difference",
    "UNMAPPED_REVIEW": "Different units",          # FRAME AP-04b r1d (L1): a finished fact, not a reviewer instruction
    # FRAME AP-04b r1b/r1c — a required 6 in / 8 in pipe jack against a carrier pipe-jack line. The labels are
    # carrier-ready (owner, 2026-11-19: nothing "unfinished" goes to the carrier); the internal state names stay.
    "PIPE_JACK_SIZE_REVIEW": "Pipe-jack equivalence not established",
    "PIPE_JACK_SIZE_DIFFERENCE": "Pipe-jack size difference",
    "PIPE_JACK_CARRIER_SURPLUS": "Additional carrier pipe-jack quantity",
    # FRAME AP-04b r2: a vent-pipe rain cap / cap + collar row (comparison_caller._surface_rain_caps). Finished words; the state name stays.
    "RAIN_CAP_NOT_COMPARED": "Rain cap not compared line for line",
    # FRAME AP-04c r1: a flue cap / chimney chase cover / chimney shroud row (comparison_caller._surface_chimney_tops).
    "CHIMNEY_TOP_NOT_COMPARED": "Chimney-top item not compared line for line",
    # FRAME MB-01b S1: an additional base-sheet row (comparison_caller._surface_extra_base). Finished words; the state stays.
    "MODBIT_EXTRA_BASE_NOT_COMPARED": "Additional base sheet not compared line for line",
    # FRAME MB-01b R4b r1: a field-repair layer row (comparison_caller._surface_field_repair). Finished words; the state stays.
    "MODBIT_FIELD_REPAIR_NOT_COMPARED": "Field-repair layer not compared line for line",
    # FRAME MB-01b R3a-OS r1: the same state on a row holding one-sided pitch-break splice items (its layers on the field-repair
    # layer ids, its rake metal on DRIP_EDGE) — labelled by what it is, never as a field repair (see SPLICE_ROW_LABEL).
    # FRAME MB-01b R5a r1: a wall-assembly row (comparison_caller._surface_wall_assembly). Finished words; the state stays.
    "WALL_ASSEMBLY_NOT_COMPARED": "Wall-assembly item not compared line for line",
    # FRAME MB-01c / Q8-A r1: a shared low-slope component row (comparison_caller._surface_low_slope). Finished words; the state stays.
    "LOW_SLOPE_COMPONENT_NOT_COMPARED": "Shared low-slope component not compared line for line",
}

# FRAME AP-04b r1b (C1) / r1c (C2, C3, carrier-ready output). A carrier line counts toward a SIZED required jack only
# when the user verified, from the carrier's own estimate, which size it covers (page 3); each carrier EA is counted
# once; a line agrees only when its operation replaces the jack. These sentences state exactly those facts in finished,
# neutral words — no estimating code, no price, no platform item, no drafting instruction — and "not stated in the
# estimate" is never "not present".
PJ_SIZE_WORDS = {"GENERIC": "generic pipe jack", "PIPE_6": "6-inch pipe jack", "PIPE_8": "8-inch pipe jack",
                 "UNIDENTIFIED": "pipe jack of an unidentified size"}
PJ_STATES = ("PIPE_JACK_SIZE_REVIEW", "PIPE_JACK_SIZE_DIFFERENCE", "PIPE_JACK_CARRIER_SURPLUS")


class UnrecognisedComparisonState(ValueError):
    """A comparison row in a state this report cannot describe. Raised, never rendered: no report is produced, so
    nothing unfinished can be printed or saved (FRAME AP-04b r1c, E-04)."""


def _qu(q, unit="EA"):
    """A quantity in ITS OWN unit (FRAME AP-04b r1d, QA-AP04b-r1c-U1: a carrier line written in LF is never shown as
    EA). Plain text; escaped by the caller."""
    u = str(unit or "EA").strip() or "EA"
    try:
        return f"{float(q):,.2f} {u}"
    except (TypeError, ValueError):
        return f"{q} {u}"


def _ea(q):
    return _qu(q, "EA")


def _and(parts):
    parts = [p for p in parts if p]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1] if parts else ""


def _pj_carrier_lines(pj, with_size=True):
    """Each carrier line as the row counts it (plain text; escaped once, by the caller): its words, how much of it this
    row counts, its operation, and (with_size) its diameter as confirmed from the estimate — or that none is stated."""
    parts = []
    for c in (pj.get("carrier_lines") or []):
        desc = str(c.get("description") or "").strip() or "(no description)"
        q, whole = c.get("qty"), c.get("line_qty", c.get("qty"))
        try:
            part = abs(float(q) - float(whole)) > 1e-9
        except (TypeError, ValueError):
            part = False
        u = c.get("unit") or "EA"                 # r1d (U1): each line in its own unit
        qty = f"{_qu(q, u)} of the {_qu(whole, u)} line" if part else _qu(q, u)
        opl = OP_LABEL.get(c.get("op"), c.get("op")) if c.get("op") else None   # each line keeps its OWN operation
        if opl:                                   # FRAME IMPFIX22: named as the estimate's only where its wording states it
            how = c.get("basis")
            opl = opl if how == "STATED" else f"{opl}, {ACTIVITY_NOTES[how].strip(' ()')}" if how in ("CHOSEN", "ENTERED") else f"read as {opl}"
        size = c.get("verified_size")
        tail = (f"user-verified from the carrier estimate as a {PJ_SIZE_WORDS.get(size, size)}" if size
                else "no diameter stated")
        parts.append(f"{qty} \u201c{desc}\u201d" + (f" ({opl})" if opl else "") + (f", {tail}" if with_size else ""))
    return "; ".join(parts)


_COUNT_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
                10: "ten"}


def _pj_required_words(pj):
    """The required pipe jacks a row stands for, in words: "one 6-inch pipe jack and one 8-inch pipe jack (2.00 EA)"."""
    req = pj.get("required_sizes") or ({pj.get("required_size"): 1.0} if pj.get("required_size") else {})
    parts = []
    for s, q in req.items():
        word = PJ_SIZE_WORDS.get(s, "pipe jack")
        try:
            qf = float(q)
        except (TypeError, ValueError):
            qf = None
        n = _COUNT_WORDS.get(int(qf)) if qf is not None and abs(qf - round(qf)) < 1e-9 else None
        parts.append(f"{n} {word}{'s' if qf != 1 else ''}" if n else f"{_ea(q)} of {word}")
    try:
        total = sum(float(q) for q in req.values())
    except (TypeError, ValueError):
        total = None
    return _and(parts) + (f" ({_ea(total)})" if total is not None else "")


def _pj_net_sentence(net):
    try:
        n = float(net)
    except (TypeError, ValueError):
        return ""
    if n > 1e-9:
        return f" The carrier quantity counted here is {_ea(n)} less than the required quantity."
    if n < -1e-9:
        return f" The carrier quantity counted here is {_ea(-n)} more than the required quantity."
    return ""


def _pj_cell(r):
    """The comparison table's Difference cell for a pipe-jack size row: the net quantity once, then the fact."""
    pj = r.get("pipe_jack_size") or {}
    st, reason = r.get("state"), pj.get("reason")
    try:
        n = float(pj.get("net_difference"))
    except (TypeError, ValueError):
        n = 0.0
    if st == "PIPE_JACK_CARRIER_SURPLUS":
        return f"{n:+.2f}"
    fact = {"SIZE_NOT_STATED": "diameter not stated", "OPERATION_NOT_ESTABLISHED": "operation not stated",
            "NOT_RECONCILED": "lines not attributable", "BUILDINGS_DIFFER": "differs by building",
            # r1d (U1): a carrier line in another unit is neither counted nor compared
            "UNIT_NOT_COMPARABLE": "other carrier unit not counted",
            "UNIT_NOT_COMPARABLE_ONLY": "different unit; not compared"}.get(reason) \
        if st == "PIPE_JACK_SIZE_REVIEW" else "size differs"
    fact = fact or "equivalence not established"
    if st == "PIPE_JACK_SIZE_REVIEW":
        # FRAME MB-01d INT3 (F5): a review row's carrier lines are not attributed to its required jacks, so no net quantity is
        # stated across them; the allocation itself is unchanged.
        return fact
    return (f"{n:+.2f}; {fact}" if abs(n) > 1e-9 else fact)


def _pj_other_unit_sentence(pj):
    """r1d (QA-AP04b-r1c-U1): the carrier's pipe-jack line(s) written in a unit other than EA, stated in their own unit and
    never counted. Empty when there are none."""
    ou = _pj_carrier_lines({"carrier_lines": pj.get("other_unit_lines") or []}, with_size=False)
    if not ou:
        return ""
    return (f" The carrier lines reviewed also list {ou}; it is written in a unit other than each (EA), so it is not counted "
            f"as pipe jacks and is not compared with a required pipe jack.")


def _line_qty(c):
    try:
        return float(c.get("line_qty", c.get("qty")) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _pj_comparison_figures(r):
    """FRAME MB-01d INT5 (E08 / V09): (comparison quantity, lines-as-entered total) when the carrier quantity this row compares
    differs from what its lines total as entered; else None. The cell and the note both use these two figures."""
    pj = r.get("pipe_jack_size") if isinstance(r.get("pipe_jack_size"), dict) else {}
    cl = pj.get("carrier_lines") or []
    try:
        total = float(r.get("carrier_quantity"))
    except (TypeError, ValueError):
        return None
    by_line = sum(_line_qty(c) for c in cl)
    if not cl or abs(by_line - total) < 1e-9:
        return None
    return total, by_line


def _pj_comparison_label(r):
    """FRAME MB-01d INT4: when the carrier quantity this row compares differs from what its lines total as entered, the cell says
    which figure it is - the same two figures the r1d sentence states; no calculation changes."""
    f = _pj_comparison_figures(r)
    return f" (comparison quantity; the lines as entered total {_ea(f[1])})" if f else ""


def _pj_comparison_sentence(r):
    """FRAME MB-01d INT5 (E08 / V09): the note's statement of the cell's two figures, in the cell's own terms. Empty when the
    cell shows no comparison-quantity label."""
    f = _pj_comparison_figures(r)
    return (f" In this row the comparison quantity is {_ea(f[0])}; the carrier lines as entered total {_ea(f[1])}. Neither "
            f"figure is added to or netted against the other.") if f else ""


def _pj_unreconciled_sentence(pj):
    """r1d (L1): why the carrier's EA pipe-jack lines do not add up to its quantity for the item — ONLY a cause the
    lines themselves demonstrate. A removal line beside replacement/installation lines is named only when the
    non-removal lines alone make exactly the carrier quantity; removal-only lines are named only when every line is a
    removal. Anything else states the two figures and no cause."""
    cl = pj.get("carrier_lines") or []
    total = pj.get("carrier_total_quantity")
    by_line = sum(_line_qty(c) for c in cl)
    # FRAME MB-01d INT5 (E08 / V09): in the cell's terms - the carrier quantity this comparison uses is its comparison quantity
    head = (f" Line by line they total {_ea(by_line)}, while the comparison quantity for this item (the carrier quantity this "
            f"comparison uses) is {_ea(total)}.")
    cause = pj.get("unreconciled_cause")
    rem = [c for c in cl if c.get("op") == "REMOVE"]
    rest = [c for c in cl if c.get("op") != "REMOVE"]
    try:
        tot = float(total)
    except (TypeError, ValueError):
        tot = None
    if cause in ("REMOVE_WITH_REPLACEMENT", "REMOVE_WITH_INSTALL") and rem and rest and tot is not None \
            and abs(sum(_line_qty(c) for c in rest) - tot) < 1e-9:
        kind = "replacement" if cause == "REMOVE_WITH_REPLACEMENT" else "installation"
        return head + (f" The carrier quantity is the {kind} line{'s' if len(rest) > 1 else ''} alone; the removal "
                       f"line{'s' if len(rem) > 1 else ''} ({_ea(sum(_line_qty(c) for c in rem))}) "
                       f"{'are' if len(rem) > 1 else 'is'} not added to it.")
    if cause == "REMOVE_ONLY" and cl and not rest:
        return head + " Every one of these lines is a removal; no replacement or installation line is among them."
    return head + " The estimate does not show how the lines relate to that quantity."


def _pj_note(r):
    """The provenance sentence for a pipe-jack row (FRAME AP-04b r1b / r1c / r1d). Plain text; escaped by the caller."""
    pj = r.get("pipe_jack_size") or {}
    if r.get("activity_basis"):                  # FRAME IMPFIX22
        pj = dict(pj, carrier_lines=[dict(c, basis=_basis(r, c.get("op"))) for c in pj.get("carrier_lines") or ()])
    req = PJ_SIZE_WORDS.get(pj.get("required_size"), "pipe jack")
    lines = _pj_carrier_lines(pj)
    st, reason = r.get("state"), pj.get("reason")
    need = _pj_required_words(pj)
    net = _pj_net_sentence(pj.get("net_difference"))
    if st == "PIPE_JACK_SIZE_REVIEW":            # FRAME MB-01d INT3 (F5): no net across lines not attributed to a required jack
        net = ""
    ous = _pj_other_unit_sentence(pj)
    if st == "UNMAPPED_REVIEW":                     # r1d (U1-02/03): the carrier's quantity for the item is not in EA
        cl = pj.get("carrier_lines") or []
        if not cl:
            return ""
        units = sorted({str(c.get("unit") or "EA") for c in cl})
        listed = _pj_carrier_lines(pj, with_size=False)
        return (f"The carrier pipe-jack line{'s are' if len(cl) > 1 else ' is'}: {listed}. Pipe jacks are "
                f"counted by the each (EA)"
                + (f"; the lines are written in more than one unit ({_and(units)})" if len(units) > 1 else "")
                + f". No carrier line is counted as a required pipe jack, and no equivalence with the required "
                  f"{need} is stated.")
    if st == "PIPE_JACK_SIZE_REVIEW" and reason == "UNIT_NOT_COMPARABLE_ONLY":
        ou = _pj_carrier_lines({"carrier_lines": pj.get("other_unit_lines") or []}, with_size=False)
        return (f"Pipe-jack flashing is listed in a unit other than each (EA): {ou}. Pipe jacks are "
                f"counted by the each, so this quantity is not counted against, or compared with, a required pipe "
                f"jack, and no equivalence is stated.")
    if st == "PIPE_JACK_SIZE_REVIEW" and reason == "UNIT_NOT_COMPARABLE":
        lead = (f"The carrier pipe-jack lines counted here are: {lines}." if lines
                else "No carrier pipe-jack line in each (EA) is left to count against this item.")
        return (lead + ous.replace(" also list", " list", 1) + f" The required scope includes {need}. Item "
                f"equivalence cannot be established from the available estimate detail." + net)
    if st == "PIPE_JACK_SIZE_REVIEW":
        bare_ = _pj_carrier_lines(pj, with_size=False)
        if reason == "OPERATION_NOT_ESTABLISHED":
            if r.get("size_verification") == "USER_VERIFIED":
                return (f"The carrier line {bare_} was confirmed by the user, from the carrier estimate, as the {req}, "
                        f"but the estimate does not state "
                        f"its operation as a replacement of the jack. Equivalence of the work cannot be established from "
                        f"the available estimate detail." + ous + net)
            return (f"The carrier pipe-jack line(s) — {lines} — do not state an operation that replaces the "
                    f"jack. The required scope includes {need}. Equivalence of the work cannot be established from the "
                    f"available estimate detail." + ous + net)
        if reason == "NOT_RECONCILED":
            # r1d (L1): the cause is stated only when the lines demonstrate it (no blanket "removal pair" sentence)
            return (f"The carrier pipe-jack lines are: {lines}." + _pj_unreconciled_sentence(pj)
                    + f" Because the lines do not add up to the carrier quantity, no line is attributed to a particular "
                      f"required pipe jack. The required scope includes {need}. Item equivalence cannot be established "
                      f"from the available estimate detail." + ous + net)
        if reason == "BUILDINGS_DIFFER":
            return "The buildings' comparisons for this item differ; each building's comparison states its own result."
        unstated = all(not c.get("verified_size") for c in (pj.get("carrier_lines") or []))
        lead = (f"Pipe-jack flashing is listed without a stated diameter: "
                f"{_pj_carrier_lines(pj, with_size=False)}." if unstated
                else f"The carrier pipe-jack lines counted here are: {lines}. No diameter is stated for at "
                     f"least one of them.") if lines else \
            "Pipe-jack flashing is listed without a stated diameter."
        return (lead + f" The required scope includes {need}. Item equivalence cannot be established from the "
                       f"available estimate detail." + ous + net)
    if st == "PIPE_JACK_SIZE_DIFFERENCE":
        several = len(pj.get("required_sizes") or {}) > 1
        notrep = sorted({OP_LABEL.get(c.get("op"), c.get("op")) for c in (pj.get("carrier_lines") or [])
                         if c.get("op") and c.get("op") not in ("R_AND_R", "REPLACE")})
        return (f"The carrier pipe-jack lines counted here are: {lines}. The required scope includes {need}. A pipe jack "
                f"of a different diameter is not counted as the required item."
                + (" The estimate does not state which required pipe jack its line was written for." if several else "")
                + net
                + (f" The operation listed on the counted line(s) ({_and(notrep)}) is not a replacement of the jack."
                   if notrep else ""))
    if st == "PIPE_JACK_CARRIER_SURPLUS":
        return (f"The carrier lines reviewed list {_ea(abs(float(pj.get('net_difference') or 0)))} of pipe-jack flashing "
                f"beyond the required pipe jacks: {lines}. It is not counted against a required item.")
    bare = _pj_carrier_lines(pj, with_size=False)
    if st == "OPERATION_DIFFERENCE" and r.get("size_verification") == "USER_VERIFIED":
        return (f"Size user-verified \u2014 the carrier line(s) {bare} were confirmed by the user, from the carrier "
                f"estimate, as the {req}. The size is the same; the operation listed is not a replacement of the jack.")
    if r.get("size_verification") == "USER_VERIFIED":
        return (f"Size user-verified \u2014 the carrier line(s) {bare} were confirmed by the user, from the carrier "
                f"estimate, to cover the {req}. No estimating code or price was compared.")
    if st == "MISSING_FROM_CARRIER" and pj.get("reason") == "NO_UNIT_LEFT":
        others = _pj_carrier_lines({"carrier_lines": pj.get("other_lines") or []})
        return (f"Every pipe-jack line reviewed was user-verified as another size and is counted "
                f"against that size: {others}.")   # FRAME MB-01d INT5 (N03): an exclusion line is not an approval
    return ""


# FRAME AP-04b r2 — the vent-pipe rain cap and the rain cap with its collar. Estimating programs write the cap, the collar
# and the pipe-jack flashing in different combinations, and no verified translation between them exists yet (ARC-08),
# so a cap-family row states the facts on each side, in their own words and units, and concludes neither agreement nor
# omission. No estimating code, price, platform name or size match is stated.
RC_WORDS = {"RAIN_CAP": "rain cap", "RAIN_CAP_COLLAR": "rain cap and collar"}


def _rc_items(items):
    """The required cap-family lines in their own words: “Rain cap – 5 in” (1.00 EA) and …. Plain text."""
    return _and([f"\u201c{it[0]}\u201d ({_qu(it[1], it[2])})" for it in (items or []) if it])


def _rc_note(r):
    """The sentence for a RAIN_CAP_NOT_COMPARED row. Plain text; escaped by the caller. RAISES (no report) when the row
    does not carry its facts — a cap-family row is never described from a guess."""
    rc = r.get("rain_cap")
    cat = r.get("category_id")
    if not isinstance(rc, dict) or cat not in RC_WORDS or rc.get("category_id") != cat:
        raise UnrecognisedComparisonState(
            f"A rain-cap comparison row for {r.get('label') or cat} does not carry the facts this report states; no "
            f"report is produced.")
    words, other = RC_WORDS[cat], RC_WORDS.get(rc.get("other_category"), "")
    parts = []
    if rc.get("required_items"):
        parts.append(f"The required scope includes {_rc_items(rc['required_items'])}.")
    else:
        parts.append(f"This repair scope has no separate {words} item.")
    if rc.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(rc['carrier_quantity'], rc.get('carrier_unit'))} of {words}.")
    elif rc.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{rc['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    if rc.get("other_required_items") and not rc.get("required_items"):
        parts.append("The required rain cap is part of the rain cap and collar item, which is stated on its own row."
                     if cat == "RAIN_CAP" else
                     "The required scope includes a rain cap without a collar, which is stated on its own row.")
    if rc.get("other_carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed also list {_qu(rc['other_carrier_quantity'], rc.get('other_carrier_unit'))} "
                     f"of {other}, stated on its own row.")
    parts.append("Estimating programs write the rain cap, its collar and the pipe-jack flashing in different "
                 "combinations, so this item is not compared line for line: no agreement and no shortfall is stated "
                 "for it.")
    return " ".join(parts)


CT_WORDS = {"FLUE_CAP": "flue cap", "CHIMNEY_CHASE_COVER": "chimney chase cover", "CHIMNEY_SHROUD": "chimney shroud"}
CT_OPERATION_WORDS = {"R_AND_R": "remove and replace"}


def _ct_note(r):
    """The sentence for a CHIMNEY_TOP_NOT_COMPARED row. Plain text; escaped by the caller. RAISES (no report) when the row
    does not carry its facts, or states an operation other than Remove & Replace for a required item — a chimney-top row
    is never described from a guess."""
    ct = r.get("chimney_top")
    cat = r.get("category_id")
    if not isinstance(ct, dict) or cat not in CT_WORDS or ct.get("category_id") != cat:
        raise UnrecognisedComparisonState(
            f"A chimney-top comparison row for {r.get('label') or cat} does not carry the facts this report states; no "
            f"report is produced.")
    words = CT_WORDS[cat]
    parts = []
    if ct.get("required_items"):
        op = CT_OPERATION_WORDS.get(ct.get("required_operation"))
        if op is None:
            raise UnrecognisedComparisonState(
                f"A chimney-top comparison row for {r.get('label') or cat} does not state its Remove & Replace operation; "
                f"no report is produced.")
        parts.append(f"The required scope includes {_rc_items(ct['required_items'])}, to {op}.")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if ct.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(ct['carrier_quantity'], ct.get('carrier_unit'))} of {words}.")
    elif ct.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{ct['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("Estimating programs describe chimney-top items in different ways, so this item is not compared line for "
                 "line: no agreement and no shortfall is stated for it.")
    return " ".join(parts)


LS_WORDS = {"ROOF_DRAIN": "roof drain", "ROOF_PITCH_POCKET": "pitch pocket", "CUSTOM_PAN_FLASHING": "custom pan flashing"}


def _ls_note(r):
    """FRAME MB-01c / Q8-A r1: the sentence for a LOW_SLOPE_COMPONENT_NOT_COMPARED row. Plain text; escaped by the caller. RAISES
    (no report) when the row does not carry its facts — a shared low-slope row is never described from a guess."""
    ls = r.get("low_slope")
    cat = r.get("category_id")
    _b = isinstance(ls, dict) and isinstance(ls.get("required_by_unit"), dict)      # FRAME MB-01c / Q8-B r1: a scupper / curb row
    if not isinstance(ls, dict) or (cat not in LS_WORDS and not (_b and str(ls.get("category_label") or "").strip())) \
            or ls.get("category_id") != cat or not isinstance(ls.get("items"), list):
        raise UnrecognisedComparisonState(
            f"A shared low-slope comparison row for {r.get('label') or cat} does not carry the facts this report states; no "
            f"report is produced.")
    if _b:
        return _ls_b_note(r, ls)
    words = LS_WORDS[cat]
    parts = []
    if ls["items"]:
        objs = sorted({str(i.get("object_id")) for i in ls["items"]})
        parts.append(f"The required scope includes {_rc_items(ls.get('required_items'))}, for {_and(objs)}.")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if ls.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(ls['carrier_quantity'], ls.get('carrier_unit'))} of {words}.")
    elif ls.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{ls['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A shared low-slope component is described per piece and operation, so it is not compared line for line: no "
                 "agreement, no shortfall and no price is stated for it.")
    return " ".join(parts)


def _qx(q, unit="EA"):
    """FRAME MB-01c / Q8-B r1: a scupper / curb quantity at its released precision (up to 4 decimals, e.g. 0.125 SQ, 21.33 BF), in its
    own unit — never the 2-decimal display that would print a 0.125 SQ ply as 0.12."""
    u = str(unit or "EA").strip() or "EA"
    try:
        t = f"{float(q):,.4f}".rstrip("0").rstrip(".")
        return f"{t} {u}"
    except (TypeError, ValueError):
        return f"{q} {u}"


def _ls_b_items(items):
    return _and([f"\u201c{it[0]}\u201d ({_qx(it[1], it[2])})" for it in (items or []) if it])


def _ls_b_physical(i):
    """The raw physical context of one scupper / curb receipt, in words (calculation context only, never a second quantity)."""
    role = i.get("role")
    if role in ("FRAME", "FINISH", "REMOVE"):      # FRAME MB-01c / Q8-B D6: a site-built rebuild's measured lumber, per receipt
        prof = str(i.get("profile") or "").replace("X", "×")
        what = {"FRAME": f"{prof} on-edge curb frame", "FINISH": f"{prof} flat finishing course",
                "REMOVE": f"existing {prof} curb lumber"}[role]
        act = {"R_AND_R": "like-for-like remove and replace (the old and the new length measured once, never added twice)",
               "INSTALL": "installed (new)", "REMOVE": "removed (measured old stock)"}.get(str(i.get("action")), str(i.get("action")))
        raw = (f" = {_qx(i['raw_qty'], i.get('unit'))} raw" if i.get("unit") == "BF" and i.get("raw_qty") is not None else "")
        return (f"{what} at {i.get('object_id')}: {_qx(i.get('raw_lf'), 'LF')} {act}{raw}, released as "
                f"{_qx(i['quantity'], i.get('unit'))}; actual exposed curb height {i.get('post_in')} in "
                f"({i.get('total_height_in')} in constructed from the support)")
    if i.get("installed_lf") is not None:
        bf = (f" = {_qx(i['raw_bf'], 'BF')} raw, {_qx(i['quantity'], 'BF')} released" if i.get("raw_bf") is not None
              else f", released as {_qx(i['quantity'], i.get('unit'))}")
        return (f"{str(i.get('profile') or '').replace('X', '×')} wood nailer"
                + (f" (mixed {str(i['family']).replace('MIXED_', '')}-inch family, thick courses first)" if i.get("family") else "")
                + f" at {i.get('object_id')}: measured "
                f"{_qx(i.get('raw_lf'), 'LF')} × {i.get('courses')} course(s) of {i.get('gain_in')} in = "
                f"{_qx(i['installed_lf'], 'LF')} installed{bf}; resulting curb height {i.get('post_in')} in")
    if i.get("raw_SF") is not None:
        return (f"{str(i.get('part') or '').replace('_', ' ').lower()} at {i.get('object_id')}: {_qx(i.get('affected_lf'), 'LF')} × "
                f"({i.get('post_in')} in curb height + {i.get('roof_lap_in')} in roof lap) / 12 = {_qx(i['raw_SF'], 'SF')}, "
                f"released as {_qx(i['quantity'], i.get('unit'))}")
    return ""


def _ls_b_note(r, ls):
    """FRAME MB-01c / Q8-B r1 (DIR-Q8B-A02; D2-PROFILES): the sentence for a scupper / curb row (its own category, a shared skylight
    row, or the curb-cant subset of a wall-assembly cant row). Each profile and unit stays apart; unlike units are never added."""
    cat = r.get("category_id")
    words = str(ls["category_label"]).strip().lower()
    items = [i for i in ls["items"] if isinstance(i, dict)]
    parts = []
    if items:
        objs = sorted({str(i.get("object_id")) for i in items})
        if cat == "SKYLIGHT_UNIT":
            parts.append(f"The required scope includes {_ls_b_items(ls.get('required_items'))}. Of these, "
                         f"{_and(sorted({str(i.get('item')) for i in items}))} belong to the curb object(s) {_and(objs)} — a "
                         f"skylight on a roof curb, whose estimating treatment is not verified.")
        else:
            parts.append(f"The required scope includes {_ls_b_items(ls.get('required_items'))}, for {_and(objs)}.")
        byu = ls.get("required_by_unit") or {}
        if len(byu) > 1:
            parts.append(f"Unlike units are stated separately and never added: "
                         f"{_and([_qx(q, u) for u, q in sorted(byu.items())])}.")
        phys = [p for p in (_ls_b_physical(i) for i in items) if p]
        if phys:
            parts.append("Physical context (not a second quantity): " + "; ".join(phys) + ".")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if ls.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qx(ls['carrier_quantity'], ls.get('carrier_unit'))} of {words}.")
    elif ls.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{ls['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    if cat == "SKYLIGHT_UNIT":
        parts.append("While a curb's skylight shares this row it is not compared line for line: no agreement, no shortfall and no "
                     "price is stated for it.")
    else:
        parts.append("A scupper or curb item is described per piece, profile, unit and physical quantity, so it is not compared line "
                     "for line: no agreement, no shortfall and no price is stated for it.")
    return " ".join(parts)


EB_INSTALLATION = "NEW_ADDITIONAL_LAYER"   # comparison_caller.EXTRA_BASE_INSTALLATION: the only installation stated


def _eb_note(r):
    """FRAME MB-01b S1: the sentence for a MODBIT_EXTRA_BASE_NOT_COMPARED row. Plain text; escaped by the caller. RAISES
    (no report) when the row does not carry its facts, or states required work other than a new additional ply — the
    row is never described from a guess, and never as a removal, a tear-off or a second full covering."""
    eb = r.get("extra_base")
    cat = r.get("category_id")
    if (not isinstance(eb, dict) or eb.get("category_id") != cat or not str(eb.get("category_label") or "").strip()
            or r.get("state") not in (None, "MODBIT_EXTRA_BASE_NOT_COMPARED")):
        raise UnrecognisedComparisonState(
            f"An additional base-sheet comparison row for {r.get('label') or cat} does not carry the facts this report "
            f"states; no report is produced.")
    words = str(eb["category_label"]).strip().lower()
    parts = []
    if eb.get("required_items"):
        if eb.get("installation") != EB_INSTALLATION:
            raise UnrecognisedComparisonState(
                f"An additional base-sheet comparison row for {r.get('label') or cat} does not state that a new "
                f"additional ply is installed; no report is produced.")
        # FRAME MB-01b R3a-OS r1 (Owner OD-R3-1L): the ply is SANDWICHED — installed on the base sheet and under the cap
        # sheet. "Over and above the base and cap sheets" could be read as a ply on top of the cap; it now states the order.
        parts.append(f"The required scope includes {_rc_items(eb['required_items'])}: a new additional base-sheet ply "
                     f"installed on the base sheet and under the cap sheet (OD-R3-1L), in addition to the base and cap "
                     f"sheets of the field covering, with no removal or disposal of an existing ply.")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if isinstance(eb.get("mixed_rounding"), dict):                      # FRAME MB-01b R3c r1a (F-R3c-ROUND-01)
        parts.append(_mixed_rounding_words(eb["mixed_rounding"]))
    if eb.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(eb['carrier_quantity'], eb.get('carrier_unit'))} of {words}.")
    elif eb.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{eb['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("How an estimating program writes an additional base sheet depends on the roof's installation method, "
                 "which this comparison does not establish, so this item is not compared line for line: no agreement "
                 "and no shortfall is stated for it.")
    return " ".join(parts)


FR_PRICING = "PHYSICAL_LAYER_UNPRICED"   # comparison_caller.FIELD_REPAIR_PRICING: the only pricing basis stated


# FRAME MB-01b R3a-OS r1 — THE ONE-SIDED PITCH-BREAK SPLICE IN THE REPORT (Owner build authorization 2026-11-29, allowlist item 8).
# A comparison row holding splice items (comparison_caller._surface_field_repair / _surface_splice_metal, read from the engine's
# own echo) is labelled and worded as the pitch-break splice — never as a field repair. §3 lists the splice layers in a callout
# of their own (the render data carries them among the field-repair layer ids; a splice line is recognised by the package's
# own item words, SPLICE_ITEM_MARK — the R3a-OS regression compares this copy with modbit_scope_expansion's item formats).
# Layer order is stated as the Owner ruled it (OD-R3-1L): base sheet, then the separate reinforcement strip, then the cap sheet.
SPLICE_ROW_LABEL = "Pitch-break splice item not compared line for line"
SPLICE_ITEM_MARK = "pitch-break splice"
SPLICE_METAL_PRICING = "PHYSICAL_ITEM_UNPRICED"   # comparison_caller.SPLICE_METAL_PRICING


def _is_splice_item(item) -> bool:
    return SPLICE_ITEM_MARK in str(item or "")


# FRAME MB-01b R3b r1 — THE CONVEX DIRECTIONAL OVERLAP IN THE REPORT (Owner OD-R3-2; Director build contract 2026-11-30, item 7).
# A comparison row holding convex overlap items (comparison_caller._surface_convex_overlap, read from the engine's own echo) is
# labelled and worded as the convex overlap — never as a field repair or a splice. §3 lists the overlap layers in a callout of
# their own (the render data carries them among the physical layer ids; a convex line is recognised by the package's own item
# words, CONVEX_ITEM_MARK — the R3b regression compares this copy with modbit_scope_expansion.CONVEX_ITEM_MARK). Installation
# order is stated as the Owner ruled it (OD-R3-2): the lower facet's base, the upper base, the lower cap, the upper cap.
CONVEX_ROW_LABEL = "Convex pitch-break overlap layer not compared line for line"
MIXED_LAYER_ROW_LABEL = "Physical layer items not compared line for line"
CONVEX_ITEM_MARK = "convex pitch-break overlap"


def _is_convex_item(item) -> bool:
    return CONVEX_ITEM_MARK in str(item or "")


# FRAME MB-01b OS-LOCAL r1 — THE LOCALIZED PITCH-BREAK REPAIR IN THE REPORT (Owner Q2 / Q3, OD-R3-1L, OD-R3-1W A1; build
# authorization 2026-12-05). A field-repair layer row holding localized pitch-break items (comparison_caller._surface_local_transition,
# read from the engine's own echo) states them in their own words with the settled rule; §3 lists them in a callout of their own
# (a line is recognised by the package's own item words, LOCAL_ITEM_MARK — the OS-LOCAL regression compares this copy with
# modbit_scope_expansion.LOCAL_TRANSITION_ITEM_MARK), with the layer order the Owner ruled (OD-R3-1L): the new base sheet, then
# the restored reinforcement strip, then the new cap sheet. Every other report is byte-identical.
LOCAL_ITEM_MARK = "localized pitch-break repair"


def _is_local_item(item) -> bool:
    return LOCAL_ITEM_MARK in str(item or "")


def _lt_items(items):
    """The localized lines in their own words, each with its canonical quantity (raw area / 100, four decimals) — never the
    two-decimal display, which would restate 0.0975 SQ as 0.10."""
    def q(v, u):
        try:
            return f"{float(v):.4f} {str(u or '').strip()}"
        except (TypeError, ValueError):
            return f"{v} {u}"
    return _and([f"\u201c{it[0]}\u201d ({q(it[1], it[2])})" for it in (items or []) if it])


def _local_fr_note(r, fr, words):
    """The sentence for a MODBIT_FIELD_REPAIR_NOT_COMPARED row that holds localized pitch-break repair items."""
    lo = fr.get("local_items") or []
    other = [i for i in (fr.get("required_items") or []) if i not in lo]
    cat = r.get("category_id")
    if fr.get("pricing") != FR_PRICING:
        raise UnrecognisedComparisonState(
            f"A localized pitch-break repair comparison row for {r.get('label') or cat} does not state that it is an unpriced "
            f"physical layer; no report is produced.")
    parts = [f"The required scope includes the localized pitch-break repair {_lt_items(lo)}: the Owner-ruled full-depth field "
             f"repair whose damage reaches a concave pitch break between two retained facets (the new base sheet 6 inches past "
             f"the damage, its upper edge at least 12 inches up the steeper slope from the break; the new cap sheet 6 inches past "
             f"the base; the actually disturbed reinforcement strip restored between them over its confirmed extent). Each line "
             f"states its repair, the break, its area on the two slope planes and that layer's own confirmed removal as a fact; "
             f"no removal is priced as a separate line."]
    if other:
        parts.append(f"The same row also includes {_rc_items(other)}, reported with it in its own words.")
    if fr.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(fr['carrier_quantity'], fr.get('carrier_unit'))} of {words}.")
    elif fr.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{fr['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A field-repair layer has no established estimating item in this comparison, and a field covering line is a "
                 "different item, so this layer is not compared line for line: no agreement and no shortfall is stated for it.")
    return " ".join(parts)


def _layer_rows(rows):
    """FRAME IMPFIX30: the layer lines of one kind of repair, each under its own building when the measurement holds several. Every line keeps its own
    quantity and nothing is added. One building has no words, so its rows are as they were."""
    out, last = [], ""
    for x in rows:
        building = str(x.get("structure_id") or "")
        if building != last:
            out.append(f"<tr class='structure-head'><td colspan='3'><strong>{e(building)}</strong></td></tr>")
            last = building
        out.append(f"<tr><td>{e(x['item'])}</td><td class='num'>{e(x['qty'])}</td><td>{e(x['unit'])}</td></tr>")
    return "".join(out)


def _note_heading(title, rows, qualifier=""):
    """FRAME IMPFIX31: a repair note's heading: the operation, then the material as the package that owns the listed lines names it, then what sets the
    repair apart. No material is written here. Where an owner or its name is not known for every line, the operation stands alone; each line still
    states its own material."""
    owners = [next((s for s in registered_packages() if x.get("category_id") in package_categories(s)), None) for x in rows]
    names = [(package_work(s) if s else {}).get("name") for s in dict.fromkeys(owners)]
    aside = ", ".join(([" and ".join(dict.fromkeys(names))] if names and all(names) else []) + ([qualifier] if qualifier else []))
    return f"<strong>{e(title)}{f' ({e(aside)})' if aside else ''}:</strong>"


def _name_buildings(s, rows):
    """FRAME IMPFIX30: whether section 3 names the building of these records: the measurement holds several, even if the records are all in one."""
    return any((s.get("building_labels") or {}).values()) or len({str(r.get("structure_id") or "") for r in rows}) > 1


def _local_callout(rows):
    """FRAME MB-01b OS-LOCAL r1: the localized pitch-break repair layers, in a callout of their own, with the Owner-ruled layer
    order. Empty when there is none, so every other report is byte-identical."""
    if not rows:
        return ""
    body = _layer_rows(rows)
    return (f"<div class='callout'><p>{_note_heading('Field repairs at a pitch break', rows, 'localized')} where a "
            "full-depth field repair reaches a concave pitch break between two retained facets and actually disturbs the "
            "reinforcement strip, the new base sheet runs 6 inches past the damage with its upper edge at least 12 inches up the "
            "steeper slope from the break, the new cap sheet 6 inches past the base, and the disturbed strip is restored over "
            "its confirmed extent. Layer order at the break: the new base sheet, then the restored reinforcement strip, then the "
            "new cap sheet. Each line states its repair, the break, its area on the two slope planes and the confirmed removal "
            "of that existing layer (base sheet, strip, cap sheet each on its own) as a fact, not priced. These layers are drawn on the diagram as outlines and are not included in the affected-area "
            "figures of this report.</p>"
            "<table class='data'><thead><tr><th>Localized pitch-break repair layer</th><th>Qty</th><th>Unit</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def _convex_fr_note(r, fr, words):
    """The sentence for a MODBIT_FIELD_REPAIR_NOT_COMPARED row that holds convex overlap items (and possibly other items of the
    same physical-layer id, each stated in its own words)."""
    cv = fr.get("convex_items") or []
    other = [i for i in (fr.get("required_items") or []) if i not in cv]
    cat = r.get("category_id")
    if fr.get("pricing") != FR_PRICING:
        raise UnrecognisedComparisonState(
            f"A convex overlap comparison row for {r.get('label') or cat} does not state that it is an unpriced physical "
            f"layer; no report is produced.")
    parts = [f"The required scope includes the convex pitch-break overlap {_rc_items(cv)}: the Owner-ruled detail where both "
             f"facets at a convex pitch break are replaced (each facet's base sheet lapped 12 inches and cap sheet lapped 18 "
             f"inches over the break onto the other facet; installed lower base, upper base, lower cap, upper cap; the "
             f"overlaps are the reinforcement, with no separate strip). Each line states its run, the facets, the lap and "
             f"its area on the receiving facet's slope plane; nothing is removed or priced. It is not a field repair and "
             f"not a splice."]
    if other:
        parts.append(f"The same row also includes {_rc_items(other)}, reported with it in its own words.")
    _rr = fr.get("convex_rounding")                                     # FRAME MB-01b R3b r1a (F-R3b-ROUND-01)
    if isinstance(_rr, dict) and _rr.get("convex_SQ") is not None:
        _lines = [float(q) for q in (_rr.get("lines_SQ") or []) if q is not None]
        parts.append(f"Its required quantity counts the overlap layers once, from their unrounded areas: "
                     f"{float(_rr['raw_SF']):.4f} SF on the receiving slope planes, rounded once, is "
                     f"{float(_rr['convex_SQ']):.4f} SQ"
                     + (f"; each overlap line above shows its own area rounded to four decimals "
                        f"({' + '.join(f'{q:.4f}' for q in _lines)} = {float(_rr['lines_sum_SQ']):.4f} SQ), so the two "
                        f"differ by {abs(float(_rr['reconciled'])):.4f} SQ of rounding only — the same layers, no other "
                        f"material" if abs(float(_rr.get("reconciled") or 0.0)) > 0 else "")
                     + (f". The row's other lines add {float(_rr['other_SQ']):.4f} SQ as they are stated"
                        if abs(float(_rr.get("other_SQ") or 0.0)) > 0 else "") + ".")
    if fr.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(fr['carrier_quantity'], fr.get('carrier_unit'))} under this "
                     f"physical-layer category.")
    elif fr.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks this physical-layer category as excluded: "
                     f"\u201c{fr['carrier_excluded_text']}\u201d.")
    else:
        parts.append("No carrier line in this comparison is identified as this physical layer.")
    parts.append("A convex overlap layer has no established estimating item in this comparison, and a field covering or "
                 "repair line is a different item, so this row is not compared line for line: no agreement and no "
                 "shortfall is stated for it.")
    return " ".join(parts)


def _splice_fr_note(r, fr, words):
    """The sentence for a MODBIT_FIELD_REPAIR_NOT_COMPARED row that holds one-sided pitch-break splice items."""
    sp = fr.get("splice_items") or []
    other = [i for i in (fr.get("required_items") or []) if i not in sp]
    cat = r.get("category_id")
    if fr.get("pricing") not in (FR_PRICING, SPLICE_METAL_PRICING):
        raise UnrecognisedComparisonState(
            f"A pitch-break splice comparison row for {r.get('label') or cat} does not state that it is an unpriced physical "
            f"item; no report is produced.")
    parts = [f"The required scope includes the one-sided pitch-break splice {_rc_items(sp)}: the Owner-ruled tie-in where "
             f"only one facet at a concave pitch break is replaced (both existing plies cut back 12 inches from the break on "
             f"the retained facet, the new base sheet to the cut line, the new cap sheet 6 inches past it, and the rake drip "
             f"edge cut at the cutback with the removed segment replaced). Each line states its run, retained facet, extent and "
             f"the removal as a fact; the removal is not priced as a separate line. It is not a field repair."]
    if other:
        parts.append(f"The same row also includes {_rc_items(other)}, reported with it.")
    if fr.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(fr['carrier_quantity'], fr.get('carrier_unit'))} of {words}.")
    elif fr.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{fr['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    if r.get("activity_totals"):                        # FRAME OPFIX2: no one figure stands for several activities
        parts[-1] = f"The carrier activities recorded for {words} are listed with this row."
    parts.append("A pitch-break splice item has no established estimating item in this comparison, and a field covering or "
                 "ordinary drip-edge line is a different item, so this row is not compared line for line: no agreement and "
                 "no shortfall is stated for it.")
    return " ".join(parts)


def _fr_note(r):
    """FRAME MB-01b R4b r1: the sentence for a MODBIT_FIELD_REPAIR_NOT_COMPARED row. Plain text; escaped by the caller.
    RAISES (no report) when the row does not carry its facts or states a pricing basis other than an unpriced physical
    layer — the row is never described from a guess, never as priced removal, and never as a field-covering agreement."""
    fr = r.get("field_repair")
    cat = r.get("category_id")
    if (not isinstance(fr, dict) or fr.get("category_id") != cat or not str(fr.get("category_label") or "").strip()
            or r.get("state") not in (None, "MODBIT_FIELD_REPAIR_NOT_COMPARED")):
        raise UnrecognisedComparisonState(
            f"A field-repair layer comparison row for {r.get('label') or cat} does not carry the facts this report "
            f"states; no report is produced.")
    words = str(fr["category_label"]).strip().lower()
    if "board_items" in fr:                             # FRAME MB-01b Q5-LAYERS r1: a board row is only ever a board row
        return _board_fr_note(r, fr, words)
    if (fr.get("valley_items") or fr.get("mixed_items")) and not fr.get("_q2_inner"):   # FRAME MB-01b Q2-VALLEY r1b: one
        _field_recon_agreement(cat, fr.get("mixed_rounding"), fr.get("valley_rounding"),   # field figure, checked once on
                               r.get("required_quantity"))                                 # the whole row
    if fr.get("valley_items"):                          # FRAME MB-01b Q2-VALLEY r1
        if not any(fr.get(k) for k in ("edge_items", "mixed_items", "convex_items", "splice_items")):
            return _valley_fr_note(r, fr, words)
        _base = _fr_note(dict(r, field_repair=dict({k: v for k, v in fr.items() if k not in ("valley_items", "valley_rounding")},
                                                   _q2_inner=True), required_quantity=None))
        return _base + " " + " ".join(_valley_fr_sentences(r, fr, words))
    if fr.get("edge_items"):                            # FRAME MB-01b Q4-EDGE r1
        if not any(fr.get(k) for k in ("mixed_items", "convex_items", "splice_items")):
            return _edge_fr_note(r, fr, words)
        _base = _fr_note(dict(r, field_repair={k: v for k, v in fr.items() if k not in ("edge_items", "edge_rounding")},
                              required_quantity=None))
        return _base + " " + " ".join(_edge_fr_sentences(r, fr, words))
    if fr.get("mixed_items"):
        return _mixed_fr_note(r, fr, words)             # FRAME MB-01b R3c r1
    if fr.get("convex_items"):
        return _convex_fr_note(r, fr, words)            # FRAME MB-01b R3b r1
    if fr.get("splice_items"):
        return _splice_fr_note(r, fr, words)            # FRAME MB-01b R3a-OS r1
    if fr.get("local_items"):
        return _local_fr_note(r, fr, words)             # FRAME MB-01b OS-LOCAL r1
    parts = []
    if fr.get("required_items"):
        if fr.get("pricing") != FR_PRICING:
            raise UnrecognisedComparisonState(
                f"A field-repair layer comparison row for {r.get('label') or cat} does not state that it is an unpriced "
                f"physical layer; no report is produced.")
        parts.append(f"The required scope includes {_rc_items(fr['required_items'])}. Each line states its repair, the "
                     f"layer size and area, and the removal as a fact; the removal is not priced as a separate line.")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if fr.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(fr['carrier_quantity'], fr.get('carrier_unit'))} of {words}.")
    elif fr.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{fr['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A field-repair layer has no established estimating item in this comparison, and a field covering line "
                 "is a different item, so this layer is not compared line for line: no agreement and no shortfall is "
                 "stated for it.")
    return " ".join(parts)


def _field_repair_callout(s):
    """FRAME MB-01b R4b r1 (Director D-R4b-3, DQA-02): the confirmed field repairs in a section of their own — each layer
    line in its own words (repair, layer size and area, removal fact) and its quantity — with the statement that their
    layers are reported here and are not part of the affected-area figures. Empty for every claim without one, so those
    reports render byte-identically."""
    allrows = s.get("field_repairs") or []
    rows = [x for x in allrows if not _is_splice_item(x.get("item"))          # FRAME MB-01b R3a-OS r1: splices apart
            and not _is_convex_item(x.get("item"))                             # FRAME MB-01b R3b r1: convex overlaps apart
            and not _is_local_item(x.get("item"))]                             # FRAME MB-01b OS-LOCAL r1: localized apart
    splice = _splice_callout([x for x in allrows if _is_splice_item(x.get("item"))])
    splice += _convex_callout([x for x in allrows if _is_convex_item(x.get("item"))])   # FRAME MB-01b R3b r1 ("" without)
    splice += _local_callout([x for x in allrows if _is_local_item(x.get("item"))])     # FRAME MB-01b OS-LOCAL r1 ("" without)
    if not rows:
        return splice
    body = _layer_rows(rows)
    return splice + (f"<div class='callout'><p>{_note_heading('Field repairs', rows)} each confirmed field repair is "
            "listed by layer. Every line states the damage removed (or that nothing is removed), the new layer size and "
            "its area in square feet. These layers are physical quantities with no estimating item or price assigned, "
            "and they are reported here separately: they are not included in the affected-area figures of this "
            "report.</p>"
            "<table class='data'><thead><tr><th>Field-repair layer</th><th>Qty</th><th>Unit</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def _splice_callout(rows):
    """FRAME MB-01b R3a-OS r1: the one-sided pitch-break splice layers, in a callout of their own (never under "field
    repairs"), with the Owner-ruled layer order. Empty when there is none, so every other report is byte-identical."""
    if not rows:
        return ""
    body = _layer_rows(rows)
    return (f"<div class='callout'><p>{_note_heading('Pitch-break splices', rows, 'one facet replaced')} where only "
            "one facet at a concave pitch break is replaced, both existing plies on the retained facet are cut back 12 inches "
            "from the break; the new base sheet runs to that cut line and the new cap sheet 6 inches past it onto the "
            "retained cap sheet. Each line states its run, retained facet and area, and the removal as a fact, not priced. "
            "The separate reinforcement strip at the break and the rake drip-edge segments cut at the cutback and replaced "
            "are listed in the material list. Layer order at the break: the base sheet, then the reinforcement strip, then "
            "the cap sheet. These layers are not included in the affected-area figures of this report and are not pictured "
            "on the diagram.</p>"
            "<table class='data'><thead><tr><th>Pitch-break splice layer</th><th>Qty</th><th>Unit</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def _convex_row_label(fr):
    """The row label of a not-compared physical-layer row holding convex overlap items: the convex label when every required
    item on it is an overlap item; a neutral label when the same id also carries a field-repair or splice item."""
    return CONVEX_ROW_LABEL if all(i in (fr.get("convex_items") or []) for i in (fr.get("required_items") or [])) \
        else MIXED_LAYER_ROW_LABEL


def _convex_callout(rows):
    """FRAME MB-01b R3b r1: the convex pitch-break overlap layers, in a callout of their own (never under "field repairs" or
    the splice), with the Owner-ruled installation order. Empty when there is none, so every other report is byte-identical."""
    if not rows:
        return ""
    body = _layer_rows(rows)
    return (f"<div class='callout'><p>{_note_heading('Convex pitch-break overlaps', rows, 'both facets replaced')} "
            "where a flat or shallower facet breaks over onto a steeper facet below it and both facets are replaced, each "
            "facet's new base sheet laps 12 inches over the break onto the other facet and each facet's new cap sheet laps 18 "
            "inches over it. Installation order at the break: the lower (steeper) facet's base sheet, then the upper facet's "
            "base sheet, then the lower facet's cap sheet, then the upper facet's cap sheet. The overlaps are the "
            "reinforcement: no separate reinforcement strip is added. Each line states its run, the facet it laps from and "
            "onto, the lap and its area on the receiving facet's slope plane; nothing is removed, and no metal or price is "
            "added. These layers are in addition to each facet's own replacement, are not included in the affected-area "
            "figures of this report and are not pictured on the diagram. They are not field repairs and not a one-sided "
            "splice. Each line shows its own area rounded to four decimals; wherever the overlap lines of one sheet are "
            "totalled (the required scope, the comparison), the total is their unrounded areas added and rounded once, so "
            "it can differ from the sum of the rounded lines by rounding only — the same layers, no other material.</p>"
            "<table class='data'><thead><tr><th>Convex overlap layer</th><th>Qty</th><th>Unit</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def _sec4_with_splice(sec4, sec3):
    """FRAME MB-01b R3a-OS r1: the §4 data with whether its excluded layers are field repairs, pitch-break splices or both
    (read from §3's layer lines). Unchanged (the same object) when §3 holds no splice line."""
    rows = (sec3 or {}).get("field_repairs") or []
    if any(_is_convex_item(x.get("item")) for x in rows):                      # FRAME MB-01b R3b r1
        return {**(sec4 or {}), "convex_layers_excluded_from_area": True,
                "splice_layers_present": any(_is_splice_item(x.get("item")) for x in rows),
                "field_repair_layers_present": any(not _is_splice_item(x.get("item")) and not _is_convex_item(x.get("item"))
                                                   for x in rows)}
    if not any(_is_splice_item(x.get("item")) for x in rows):
        return sec4
    return {**(sec4 or {}), "splice_layers_excluded_from_area": True,
            "field_repair_layers_present": any(not _is_splice_item(x.get("item")) for x in rows)}


WA_PRICING = "PHYSICAL_ITEM_UNPRICED"   # comparison_caller.WALL_ASSEMBLY_PRICING: the only pricing basis stated


def _wa_note(r):
    """FRAME MB-01b R5a r1: the sentence for a WALL_ASSEMBLY_NOT_COMPARED row. Plain text; escaped by the caller. RAISES (no
    report) when the row does not carry its facts or states a pricing basis other than an unpriced physical item — the row is
    never described from a guess and never as an agreement, a shortfall or an operation match."""
    wa = r.get("wall_assembly")
    cat = r.get("category_id")
    if (not isinstance(wa, dict) or wa.get("category_id") != cat or not str(wa.get("category_label") or "").strip()
            or r.get("state") not in (None, "WALL_ASSEMBLY_NOT_COMPARED")):
        raise UnrecognisedComparisonState(
            f"A wall-assembly comparison row for {r.get('label') or cat} does not carry the facts this report states; no "
            f"report is produced.")
    words = str(wa["category_label"]).strip().lower()
    parts = []
    if wa.get("required_items"):
        if wa.get("pricing") != WA_PRICING:
            raise UnrecognisedComparisonState(
                f"A wall-assembly comparison row for {r.get('label') or cat} does not state that it is an unpriced physical "
                f"item; no report is produced.")
        parts.append(f"The required scope includes {_rc_items(wa['required_items'])}, each in its own words and length.")
    else:
        parts.append(f"This repair scope has no {words} item.")
    if wa.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(wa['carrier_quantity'], wa.get('carrier_unit'))} of {words}.")   # FRAME WS03d (N1): no "as read" — the entry method is not claimed
    elif wa.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{wa['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("Wall-assembly items have no established estimating item or location match in this comparison, so this "
                 "category is not compared line for line: no agreement and no shortfall is stated for it.")
    _ls = r.get("low_slope")                                    # FRAME MB-01c / Q8-B r1: the curb cant subset of this row
    if isinstance(_ls, dict) and isinstance(_ls.get("items"), list) and _ls["items"]:
        parts.append(f"Of the {words}, {_and(sorted({str(i.get('item')) for i in _ls['items']}))} "
                     f"({_and([_qx(q, u) for u, q in sorted((_ls.get('required_by_unit') or {}).items())])}) is cant at the curb "
                     f"object(s) {_and(sorted({str(i.get('object_id')) for i in _ls['items']}))}, not at a wall run.")
    return " ".join(parts)


# FRAME MB-01b R3c r1 — THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION IN THE REPORT (Director R3c r1 contract, item 11). A
# comparison row holding mixed-transition items (comparison_caller._surface_mixed_transition, read from the engine's own echo) is
# worded as the mixed transition: each item in its own words, any ordinary item of the same id listed with it, never an
# agreement, shortfall or operation match. The items themselves appear in the material list in their own words.
MX_PRICING = "PHYSICAL_ITEM_UNPRICED"   # comparison_caller.MIXED_TRANSITION_PRICING: the only pricing basis stated
MIXED_ROW_LABEL = "Mixed-transition item not compared line for line"


def _mx_q(q, unit):
    """FRAME MB-01b R3c r1a: a mixed-transition quantity at its own line precision (SQ 4 decimals, LF / SF 2)."""
    return f"{float(q):,.4f} {unit}" if str(unit) == "SQ" else f"{float(q):,.2f} {unit}"


def _additional_field_words(x):
    """FRAME MB01d-K9 r1e (Owner v2.217; Director v2.216 B05): a field figure's ADDITIONAL membrane lines (comparison_caller:
    every line of the field id beyond the receipt-backed measured subset — a wall leg, a cross-system tie-in, a chase leg),
    each stated ONCE in its own words, quantity and authority, added as stated after the measured figure. "" without any.
    RAISES (no report) when the lines do not give their stated sum, or the sum and the measured figure do not give the figure."""
    if not isinstance(x, dict) or "additional_lines" not in x:
        return ""
    try:
        add = [(str(a["item"]), float(a["qty"]), str(a["unit"]), a.get("citation")) for a in x["additional_lines"]]
        add_sq, measured, cat_q = float(x["additional_SQ"]), float(x["measured_category"]), float(x["category"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A field figure's additional material does not carry its facts ({exc}); no report "
                                          f"is produced.")
    if not add or any(u != "SQ" for _i, _q, u, _c in add) or abs(round(sum(q for _i, q, _u, _c in add), 4) - add_sq) > 1e-9 \
            or abs(round(measured + add_sq, 4) - cat_q) > 1e-9:
        raise UnrecognisedComparisonState(f"A field figure's additional material does not reconcile ({measured} + {add_sq} vs "
                                          f"{cat_q} SQ); no report is produced.")
    parts = "; ".join(f"{i}, {_mx_q(q, 'SQ')}" + (f" ({c})" if c else "") for i, q, _u, c in add)
    return (f" The figure also includes the covering's other required material, each line counted once in its package's own words "
            f"and with its own authority: {parts} — {_mx_q(add_sq, 'SQ')} added as stated to the measured {_mx_q(measured, 'SQ')}, "
            f"for {_mx_q(cat_q, 'SQ')} in all. This is material the assembly requires, not rounding.")   # c3: no material assumed


def _mixed_rounding_words(mr, label=None):
    """FRAME MB-01b R3c r1a (Director correction contract §2): the reconciliation sentence for ONE category's canonical
    mixed-transition figure (comparison_caller._canonical_mixed_required). Plain text; escaped by the caller. RAISES (no
    report) when the reconciliation does not carry its facts — a figure is never explained from a guess."""
    try:
        kind, unit, cat_q = mr["kind"], str(mr["unit"]), float(mr["category"])
        full_q = cat_q                                               # FRAME MB01d-K9 r1e: the figure the row states
        cat_q = float(mr.get("measured_category", cat_q))            # the measured subset the sentence derives
        runs = ", ".join(str(x) for x in (mr.get("runs") or [])) or "the run"
        lines = [float(q) for q in (mr.get("mixed_lines") or [])]
        lsum, raw, base = float(mr["mixed_lines_sum"]), float(mr["mixed_raw"]), str(mr["mixed_raw_base"])
        canon, rec, other = float(mr["mixed_canonical"]), float(mr["reconciled"]), float(mr["other"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A mixed-transition required figure does not carry its reconciliation ({exc}); "
                                          f"no report is produced.")
    head = f"{label}: " if label else ""
    if kind == "FIELD_PLUS_TIE_IN_LESS_VALLEY_CHANNEL":        # FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F3)
        return _mixed_valley_field_words(mr, head, unit, cat_q, runs, lines, raw, canon, rec)
    if kind == "FIELD_PLUS_TIE_IN":
        lead = (f"{head}The required figure, {_mx_q(full_q, unit)}, counts each line once. Its measured part, "   # MB01d-K9 r1e
                f"{_mx_q(cat_q, unit)}, is" if "additional_lines" in mr else f"{head}The required figure, {_mx_q(cat_q, unit)}, is")
        txt = (f"{lead} the full required membrane: the covering's own area, "
               f"{_mx_q(mr['field_SQ'], unit)} ({float(mr['field_SF']):,.2f} SF), plus the "
               f"mixed-transition tie-in up the shake slope of {runs}, {_mx_q(canon, unit)} ({raw:,.2f} SF on the shake "
               f"facet's slope plane), added once from the unrounded areas")
        if abs(rec) > 0:
            txt += (f"; adding the area and the tie-in line{'s' if len(lines) > 1 else ''} as each is shown "
                    f"({' + '.join(_mx_q(q, unit) for q in [float(mr['field_SQ'])] + lines)}) differs from it by "
                    f"{_mx_q(abs(rec), unit)} of rounding only — the same membrane, no other material")
        return txt + "." + _additional_field_words(mr)              # FRAME MB01d-K9 r1e: "" without additional material
    if kind != "LINES":
        raise UnrecognisedComparisonState(f"A mixed-transition required figure states an unknown reconciliation ({kind!r}); "
                                          f"no report is produced.")
    what = "lengths" if base == "LF" else "areas"
    txt = (f"{head}The required figure counts the mixed-transition run{'s' if len(lines) > 1 else ''} ({runs}) once, from "
           f"{'their' if len(lines) > 1 else 'its'} unrounded {what}: {raw:,.4f} {base} is {_mx_q(canon, unit)}")
    if abs(float(canon) - lsum) > 0:
        txt += (f"; each line shows its own quantity rounded ({' + '.join(_mx_q(q, unit) for q in lines)} = "
                f"{_mx_q(lsum, unit)}), so the two differ by {_mx_q(abs(canon - lsum), unit)} of rounding only — the same "
                f"runs, no other material")
    if abs(other) > 0:
        txt += f". The row's other lines add {_mx_q(other, unit)} as they are stated, for {_mx_q(cat_q, unit)} in all"
    return txt + "."


def _mixed_valley_field_words(mr, head, unit, cat_q, runs, lines, raw, canon, rec):
    """FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F3): the sentence for ONE field figure that carries BOTH a mixed tie-in and
    valley channels (comparison_caller._one_field_figure): field + tie-in - channel, each once from the unrounded areas, with
    the field + tie-in figure named only as the pre-channel subtotal. RAISES (no report) when its facts are missing or its
    arithmetic does not give the stated figure."""
    try:
        field_sf, field_sq = float(mr["field_SF"]), float(mr["field_SQ"])
        ch_sf, ch_sq = float(mr["valley_channel_SF"]), float(mr["valley_channel_SQ"])
        pre = float(mr["pre_channel_category"])
        vruns = [str(x) for x in mr["valley_runs"]]
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A mixed-transition required figure with valley channels does not carry its "
                                          f"reconciliation ({exc}); no report is produced.")
    if not vruns or abs(round((field_sf + raw) / 100.0, 4) - pre) > 1e-9 \
            or abs((field_sf + raw - ch_sf) / 100.0 - cat_q) > 0.00005 + 1e-9 or abs(round(ch_sf / 100.0, 4) - ch_sq) > 1e-9:
        raise UnrecognisedComparisonState(
            f"A mixed-transition required figure with valley channels does not reconcile (field {field_sf} + tie-in {raw} - "
            f"channel {ch_sf} SF vs {cat_q} SQ); no report is produced.")
    vr = f"valley run{'s' if len(vruns) > 1 else ''} {', '.join(vruns)}"
    lead = (f"{head}The required figure, {_mx_q(float(mr['category']), unit)}, counts each line once. Its paired membrane "
            f"field, {_mx_q(cat_q, unit)}, is" if "additional_lines" in mr                # FRAME MB01d-K9 r1e
            else f"{head}The required figure, {_mx_q(cat_q, unit)}, is the paired membrane field:")
    txt = (f"{lead} the covering's own area, "
           f"{_mx_q(field_sq, unit)} ({field_sf:,.2f} SF), plus the mixed-transition tie-in up the shake slope of {runs}, "
           f"{_mx_q(canon, unit)} ({raw:,.2f} SF on the shake facet's slope plane), less the exposed channel of {vr}, "
           f"{_mx_q(ch_sq, unit)} ({ch_sf:,.2f} SF), where the field cap stops at the valley cap so that area keeps the "
           f"field base only (stated in its own row) — each taken once from the unrounded areas: {field_sf:,.2f} SF + "
           f"{raw:,.2f} SF − {ch_sf:,.2f} SF = {field_sf + raw - ch_sf:,.2f} SF, rounded once")
    if abs(rec) > 0:
        txt += (f"; combining the figures as each is shown ({_mx_q(field_sq, unit)} + "
                f"{' + '.join(_mx_q(q, unit) for q in lines)} − {_mx_q(ch_sq, unit)}) differs from it by "
                f"{_mx_q(abs(rec), unit)} of rounding only — the same membrane, no other material")
    return txt + (f". The area and the tie-in alone are a pre-channel subtotal of {_mx_q(pre, unit)}; that subtotal is not "
                  f"the required figure.") + _additional_field_words(mr)   # FRAME MB01d-K9 r1e: "" without additional material


def _field_recon_agreement(cat, mr, vr, row_quantity=None):
    """FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F3, RB02): where ONE category carries a valley field reconciliation and/or a
    mixed reconciliation, they and the row must state ONE figure. RAISES (no report) when the valley field took a tie-in that
    the mixed reconciliation does not take its channels from (the r1a defect), when a mixed reconciliation claims channels
    the view's valley field does not hold, or when the figures, the channel or the row disagree. Inert for a category
    without both (or without either)."""
    mr = mr if isinstance(mr, dict) else None
    vr = vr if isinstance(vr, dict) and vr.get("kind") == "VALLEY_FIELD" else None
    if mr is None and vr is None:
        return
    with_ch = mr is not None and mr.get("kind") == "FIELD_PLUS_TIE_IN_LESS_VALLEY_CHANNEL"
    bad = None
    if vr is not None and vr.get("mixed") and not with_ch:
        bad = "the valley field carries a mixed tie-in whose reconciliation does not take the valley channels"
    elif with_ch and vr is None:
        bad = "the mixed reconciliation takes valley channels that this view's valley field does not hold"
    elif with_ch and vr is not None:
        try:
            if abs(float(mr["category"]) - float(vr["category"])) > 1e-9:
                bad = f"the mixed figure {mr['category']} is not the valley field figure {vr['category']}"
            elif abs(float(mr["valley_channel_SF"]) - float(vr["channel_SF"])) > 1e-6:
                bad = f"the mixed reconciliation's channel {mr['valley_channel_SF']} SF is not the valley's {vr['channel_SF']} SF"
            elif abs(float(mr["field_SF"]) + float(mr["mixed_raw"]) - float(vr["field_SF"])) > 1e-5:
                bad = "the field and tie-in areas of the two reconciliations differ"
            elif sorted(str(x) for x in mr["valley_runs"]) != sorted(str(x) for x in vr["runs"]):
                bad = "the two reconciliations name different valley runs"
            elif not vr.get("mixed"):
                bad = "the valley field does not state that it carries the mixed tie-in"
        except (KeyError, TypeError, ValueError) as exc:
            bad = f"a reconciliation lacks its facts ({exc})"
    if bad is None:                                     # FRAME MB01d-K9 r1e: one statement of the additional material
        adds = [x.get("additional_lines") for x in (mr, vr) if x is not None]
        if len(adds) == 2 and adds[0] != adds[1]:
            bad = "the two reconciliations state different additional material"
    if bad is None and row_quantity is not None:
        figs = [float(x["category"]) for x in (mr, vr) if x is not None]
        try:
            if any(abs(float(row_quantity) - f) > 1e-9 for f in figs):
                bad = f"the row states {row_quantity}, not the reconciled figure {figs[0]}"
        except (TypeError, ValueError):
            bad = f"the row's figure {row_quantity!r} is unreadable"
    if bad:
        raise UnrecognisedComparisonState(f"The required field figure for {cat} is not stated once: {bad}; no report is "
                                          f"produced.")


def _mixed_required_scope_check(recon, rows):
    """FRAME MB-01b R3c r1b (F-R3c-REPORT-01): the required-scope-only table states each canonical mixed figure in exactly
    ONE row, and that row's quantity IS the reconciled figure. RAISES (no report) otherwise — a reconciliation sentence is
    never printed under a table that states a different figure, or none."""
    for cat, mr in recon.items():
        mine = [r for r in rows if r.get("category_id") == cat]
        try:
            ok = len(mine) == 1 and abs(float(mine[0].get("quantity")) - float(mr["category"])) <= 1e-9
        except (KeyError, TypeError, ValueError):
            ok = False
        if not ok:
            raise UnrecognisedComparisonState(
                f"The required scope does not state the reconciled mixed-transition figure for {cat} "
                f"({[r.get('quantity') for r in mine]} vs {mr.get('category') if isinstance(mr, dict) else mr!r}); no "
                f"report is produced.")


# FRAME MB-01b Q4-EDGE r1 — THE PERIMETER EDGE ASSEMBLY IN THE REPORT (Owner field ruling MB-01 Q4 / Q5). A comparison row holding
# edge-assembly items (comparison_caller._surface_edge_assembly, read from the engine's own receipts) is worded as the edge
# assembly: each run's provenance (structure, run, method, metal and its operation, the strip width), its quantity, the
# canonical category figure with its reconciliation — never an agreement, shortfall or operation match. A required-scope-only
# report states each canonical figure once, with the same reconciliation. RAISES (no report) on a row or figure without its facts.
EDGE_ROW_LABEL = "Edge-assembly item not compared line for line"
EDGE_PRICING = "PHYSICAL_ITEM_UNPRICED"   # comparison_caller.EDGE_ASSEMBLY_PRICING: the only pricing basis stated
_EDGE_METHOD_WORDS = {"METHOD_1": "Method 1 (metal sandwiched in the plies, mastic along the run)",
                      "METHOD_2": "Method 2 (adds a cap-sheet stripping ply over the metal flange)"}
_EDGE_OP_WORDS = {"R_AND_R": "existing metal removed and replaced", "INSTALL_ONLY": "installed where none exists"}


def _edge_rounding_words(er, label=None):
    """The reconciliation sentence for ONE category's canonical edge-assembly figure. Plain text; escaped by the caller."""
    try:
        if er["kind"] != "EDGE_LINES":
            raise ValueError(er["kind"])
        unit, cat_q, other = str(er["unit"]), float(er["category"]), float(er["other"])
        groups = list(er["groups"])
        parts_g = []
        for g in groups:
            runs = ", ".join(str(x) for x in g["runs"])
            opw = f" ({_EDGE_OP_WORDS[g['operation']]})" if g.get("operation") else ""
            seg = (f"run{'s' if len(g['runs']) > 1 else ''} {runs}{opw}: {float(g['raw']):,.4f} {g['raw_base']} unrounded is "
                   f"{_mx_q(g['canonical'], unit)}")
            if abs(float(g["canonical"]) - float(g["lines_sum"])) > 0:
                seg += (f" (each line rounded on its own: {' + '.join(_mx_q(q, unit) for q in g['lines'])} = "
                        f"{_mx_q(g['lines_sum'], unit)}, {_mx_q(abs(float(g['canonical']) - float(g['lines_sum'])), unit)} "
                        f"of rounding only)")
            parts_g.append(seg)
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"An edge-assembly required figure does not carry its reconciliation ({exc}); no "
                                          f"report is produced.")
    head = f"{label}: " if label else ""
    txt = f"{head}The required figure counts each edge-assembly run once, from its unrounded measured quantity — " + \
          "; ".join(parts_g)
    if abs(other) > 0:
        txt += f". The row's other lines add {_mx_q(other, unit)} as they are stated, for {_mx_q(cat_q, unit)} in all"
    else:
        txt += f", for {_mx_q(cat_q, unit)} in all"
    return txt + "."


def _edge_required_scope_check(recon, rows):
    """The required-scope-only table states each canonical edge-assembly figure in exactly ONE row, and that row's quantity IS
    the reconciled figure. RAISES (no report) otherwise."""
    for cat, er in recon.items():
        mine = [r for r in rows if r.get("category_id") == cat]
        try:
            ok = len(mine) == 1 and abs(float(mine[0].get("quantity")) - float(er["category"])) <= 1e-9
        except (KeyError, TypeError, ValueError):
            ok = False
        if not ok:
            raise UnrecognisedComparisonState(
                f"The required scope does not state the reconciled edge-assembly figure for {cat} "
                f"({[r.get('quantity') for r in mine]} vs {er.get('category') if isinstance(er, dict) else er!r}); no report "
                f"is produced.")


def _edge_item_words(it):
    try:
        bits = [f"{str(it['edge_type']).lower()} run {it['run_id']}"
                + (f" ({it['structure_id']})" if it.get("structure_id") else ""),
                _EDGE_METHOD_WORDS[it["method"]]]
        if it.get("operation"):
            bits.append(_EDGE_OP_WORDS[it["operation"]])
        if it.get("strip_width_in") is not None and it["unit"] == "SQ":
            bits.append(f"{float(it['strip_width_in']):g} in ply, {float(it['raw']):,.2f} SF")
        return f"{it['item']} — " + ", ".join(bits) + f": {_mx_q(it['qty'], it['unit'])}"
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"An edge-assembly item does not carry its provenance ({exc}); no report is "
                                          f"produced.")


def _edge_fr_sentences(r, ed, words):
    cat = r.get("category_id")
    if ed.get("pricing") not in (EDGE_PRICING, MX_PRICING, FR_PRICING) or not ed.get("edge_items"):
        raise UnrecognisedComparisonState(f"An edge-assembly comparison row for {r.get('label') or cat} does not state its "
                                          f"items as unpriced physical items; no report is produced.")
    er = ed.get("edge_rounding")
    if not isinstance(er, dict):
        raise UnrecognisedComparisonState(f"An edge-assembly comparison row for {r.get('label') or cat} does not carry its "
                                          f"required-figure reconciliation; no report is produced.")
    try:
        _rq = r.get("required_quantity")
        if _rq is not None and abs(float(_rq) - float(er.get("category"))) > 1e-9:
            raise UnrecognisedComparisonState(
                f"An edge-assembly comparison row for {r.get('label') or cat} states a required figure ({_rq}) other than its "
                f"reconciled figure ({er.get('category')}); no report is produced.")
    except (TypeError, ValueError):
        raise UnrecognisedComparisonState(f"An edge-assembly comparison row for {r.get('label') or cat} carries an "
                                          f"unreadable required figure; no report is produced.")
    return [f"The required scope includes the Owner-ruled modified-bitumen perimeter edge assembly on a replaced facet: "
            + "; ".join(_edge_item_words(i) for i in ed["edge_items"]) + ". Nothing is priced, and no estimating code is "
            f"assigned (the mastic reference stays unverified).", _edge_rounding_words(er)]


def _edge_line_detail(r):
    """FRAME MB-01d INT6: the carrier side of an edge-assembly row (the edge-only note's row) as the lines were entered, when it is
    more than one line - one quantity cannot carry several activities or units, so each line keeps its own. None otherwise (a
    single line, or no line, reads as before). Removals first; nothing is added, paired or netted."""
    fr = r.get("field_repair") if isinstance(r.get("field_repair"), dict) else {}
    if not fr.get("edge_items") or any(fr.get(k) for k in ("valley_items", "mixed_items", "convex_items", "splice_items",
                                                              "board_items")):
        return None
    el = [x for x in (r.get("entered_lines") or ()) if isinstance(x, dict)]
    if len(el) < 2:
        return None
    return sorted(el, key=lambda x: 0 if x.get("op") == "REMOVE" else 1)


def _edge_single_entry(r):
    """FRAME MB-01d INT7 (A): the ONE entered line of an edge-only row (the row _edge_line_detail serves), when the carrier side is
    exactly one approved line - so its own activity, and any source sides it was imported with, can be stated. None otherwise:
    several lines keep INT6's rendering, and an exclusion or a genuine absence keeps its own sentence."""
    fr = r.get("field_repair") if isinstance(r.get("field_repair"), dict) else {}
    if not fr.get("edge_items") or any(fr.get(k) for k in ("valley_items", "mixed_items", "convex_items", "splice_items",
                                                              "board_items")):
        return None
    el = [x for x in (r.get("entered_lines") or ()) if isinstance(x, dict)]
    if len(el) != 1 or fr.get("carrier_quantity") is None:
        return None
    return el[0]


def _op_word(op):
    """FRAME IMPFIX23: an operation's name, or that no activity is confirmed. Plain text."""
    return f"({OPEN_ACTIVITY})" if op in (None, "", "UNKNOWN_OP") else OP_LABEL.get(op) or str(op).replace("_", " ").capitalize()


def _edge_entry_words(x):
    """FRAME MB-01d INT7 (A): an entered line's own effective entry - its quantity in its own unit and its own activity. Plain text."""
    op = x.get("op")
    word = (_ENTERED_SIDE_WORD.get(op) if x.get("pair_side") else None) or _op_word(op)
    return f"{_qu(x.get('qty'), x.get('unit'))} {word}{_entry_basis(x)}"


def _edge_side_words(x):
    """FRAME MB-01d INT7 (A): each supplied source side of an entered line with its actual quantity and unit, as supplied. Plain text."""
    return [f"{_SOURCE_SIDE_WORD.get(str(sd.get('side')), str(sd.get('side')).capitalize())} {_qu(sd.get('qty'), x.get('unit'))}"
            for sd in (x.get("source_sides") or ()) if isinstance(sd, dict)]


def _edge_sides_reconcile(x):
    """FRAME MB-01d INT7 (A): whether an entry's supplied sides can be its own breakdown - a Detach & Reset only of Remove / Install
    sides each at the entry's quantity; any other entry with a side at the entry's quantity. A check of the evidence, not a reading
    of it: nothing is paired, netted or derived."""
    try:
        q = float(x.get("qty"))
        sides = [(str(sd.get("side")), float(sd.get("qty"))) for sd in (x.get("source_sides") or ())]
    except (TypeError, ValueError):
        return False
    if not sides:
        return True
    if x.get("op") == "DETACH_RESET":
        return all(sd in ("REMOVE", "INSTALL") and abs(sq - q) < 1e-9 for sd, sq in sides)
    return any(abs(sq - q) < 1e-9 for _sd, sq in sides)


def _entered_plain(x, row_cat):
    """FRAME MB-01d INT6: _entered_word in plain text (escaped by the caller): the quantity in its own unit, its own activity (a
    Remove / Install side by that word) and its category when it is not the row's own."""
    op = x.get("op")
    word = _ENTERED_SIDE_WORD.get(op) if x.get("pair_side") else None
    word = word or _op_word(op)
    pre = f"{cname(x['category_id'])} " if x.get("category_id") and x.get("category_id") != row_cat else ""
    out = pre + f"{_qu(x.get('qty'), x.get('unit'))} {word}{_entry_basis(x)}"
    if x.get("source_sides"):
        out += (" (source sides as entered: "
                + ", ".join(f"{_SOURCE_SIDE_WORD.get(str(sd.get('side')), str(sd.get('side')).capitalize())} "
                            f"{_qu(sd.get('qty'), x.get('unit'))}" for sd in x["source_sides"]) + ")")
    return out


def _edge_record_words(x, row_cat):
    """OPJOIN1: one carrier record of an edge-only row, in the same words for its cell and its note: quantity, unit and activity, and
    each recorded source side with its own amount. RR is named as the mapped code it is. Plain text; escaped by the caller."""
    pre = f"{cname(x['category_id'])} " if x.get("category_id") and x.get("category_id") != row_cat else ""
    sides = [f"{_side_code_word(sd.get('side'))} {_qu(sd.get('qty'), x.get('unit'))}"
             for sd in (x.get("source_sides") or ()) if isinstance(sd, dict)]
    return pre + _edge_entry_words(x) + (f" (this comparison's reading; recorded source sides: {', '.join(sides)})" if sides else "")


def _side_code_word(code):
    """OPJOIN1: a recorded side's name. RR is page 3's default code, so it never reads as an explicit carrier Remove & Replace."""
    code = str(code or "").strip().upper()
    return "RR (mapped replacement activity)" if code == "RR" else _SOURCE_SIDE_WORD.get(code, code.capitalize() or "Side not named")


def _edge_record_note(xs, words, row_cat):
    """OPJOIN1 (from INT7 (A), RB9P): the carrier records of an edge-only row, attributed to this comparison. The records keep no
    estimate wording, line count or pairing, so none is claimed. Plain text; escaped by the caller."""
    said = "; ".join(_edge_record_words(x, row_cat) for x in xs)
    if len(xs) == 1:
        out = [f"The carrier entry recorded in this comparison for {words} is {said}."]
        if _edge_side_words(xs[0]) and not _edge_sides_reconcile(xs[0]):
            out.append("The source sides do not reconcile with the entry's own quantity and activity; the comparison does not "
                       "choose between them.")
    else:
        out = [f"The carrier amounts recorded in this comparison for {words}: {said}. Each keeps its own activity and unit."]
    if {"REMOVE", "INSTALL_ONLY"} <= {x.get("op") for x in xs if x.get("pair_side")}:
        out.append("Whether the Remove and Install amounts are the same work is not established.")
    if any(x.get("op") not in (None, "", "UNKNOWN_OP") for x in xs):
        out.append("An activity shown here is the one recorded in this comparison; it is not quoted from the estimate.")
    sided = [x for x in xs if _edge_side_words(x)]
    if sided:
        out.append("Source sides are their entry's breakdown. Side names are mapped activity codes; they do not show the estimate's "
                   "wording or how many lines it uses.")
        if any(str(sd.get("side")).upper() == "RR" for x in sided for sd in x["source_sides"] if isinstance(sd, dict)):
            out.append("The RR code can stand for a Replace or a Remove & Replace; the record does not show which the estimate states.")
        if any(x.get("op") == "DETACH_RESET" for x in sided):
            out.append("The record does not show whether the estimate states Detach & Reset, pairs those sides or reuses the removed "
                       "material.")
    return " ".join(out)


def _edge_fr_note(r, ed, words):
    parts = _edge_fr_sentences(r, ed, words)
    other = [i for i in (ed.get("required_items") or [])
             if str(i[0]).strip().casefold() not in {str(x["item"]).strip().casefold() for x in ed["edge_items"]}]
    if other:
        parts.append(f"The same row also includes {_rc_items(other)}, reported with it in its own words.")
    _ld = _edge_line_detail(r)
    _one = _edge_single_entry(r)
    if r.get("activity_totals"):                        # FRAME OPFIX1: the row states its recorded activities once, after this note
        pass
    elif (_one is not None or _ld) and not ed.get("_q2_inner"):   # OPJOIN1: edge-only; a valley-related row keeps INT7's words below
        parts.append(_edge_record_note([_one] if _one is not None else _ld, words, r.get("category_id")))
    elif _one is not None:                              # FRAME MB-01d INT7 (A): one entry - its own activity and its sides
        _sw = _edge_side_words(_one)
        _t = f"One {words} line is listed, as entered: {_edge_entry_words(_one)}."
        if _sw:
            _t += (f" That entry's source sides, as supplied: {'; '.join(_sw)}. The sides are the entry's own breakdown, not "
                   f"additional lines; they are not added to it or to each other.")
            if not _edge_sides_reconcile(_one):
                _t += (" The source sides do not reconcile with the entry's own quantity and activity; the comparison does not "
                       "choose between them.")
        parts.append(_t)
    elif _ld:                                           # FRAME MB-01d INT6: several lines - each as entered, never one figure
        parts.append(f"The {words} lines listed, as entered: "
                     + "; ".join(_entered_plain(x, r.get("category_id")) for x in _ld)
                     + ". Each line keeps its own activity and unit; the lines are not added together, paired or netted.")
    elif ed.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(ed['carrier_quantity'], ed.get('carrier_unit'))} of {words}.")   # FRAME WS03d (N1): no "as read" — the entry method is not claimed
    elif ed.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: “{ed['carrier_excluded_text']}”.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("An edge-assembly item has no verified estimating item or inclusion in this comparison, so this row is not "
                 "compared line for line: no agreement and no shortfall is stated for it.")
    return " ".join(parts)


# FRAME MB-01b Q2-VALLEY r1 — THE MODIFIED-BITUMEN VALLEY ASSEMBLY IN THE REPORT (Owner field ruling MB-01 Q2; cap-lap ruling
# 2026-12-01). A comparison row holding valley items (comparison_caller._surface_valley_assembly, read from the engine's own
# receipts) is worded as the valley assembly: each run's provenance (structure, run, facet, the confirmed cap width and lap, the
# exposed channel), each ply's area and line, the canonical category figure with its reconciliation, and for the field covering
# the paired field (the facet less its channel) — never an agreement, shortfall or operation match. A required-scope-only
# report states each canonical figure once, with the same reconciliation and the base / cap ply totals. RAISES (no report) on a
# row or figure without its facts.
VALLEY_ROW_LABEL = "Valley-assembly item not compared line for line"
VALLEY_PRICING = "PHYSICAL_ITEM_UNPRICED"   # comparison_caller.VALLEY_ASSEMBLY_PRICING: the only pricing basis stated


def _sf(q):
    return f"{float(q):,.2f} SF"


def _valley_rounding_words(vr, label=None):
    """The reconciliation sentence for ONE category's canonical valley figure. Plain text; escaped by the caller."""
    head = f"{label}: " if label else ""
    try:
        runs = ", ".join(str(x) for x in vr["runs"])
        rr = f"run{'s' if len(vr['runs']) > 1 else ''} {runs}"
        if vr["kind"] == "VALLEY_LINES":
            txt = (f"{head}The required figure counts each valley run once, from its unrounded measured area — {rr}: "
                   f"{float(vr['raw']):,.4f} SF unrounded is {_mx_q(vr['canonical'], 'SQ')}")
            if abs(float(vr["canonical"]) - float(vr["lines_sum"])) > 0:
                txt += (f" (each facet's line rounded on its own: {' + '.join(_mx_q(q, 'SQ') for q in vr['lines'])} = "
                        f"{_mx_q(vr['lines_sum'], 'SQ')}, {_mx_q(abs(float(vr['canonical']) - float(vr['lines_sum'])), 'SQ')} "
                        f"of rounding only)")
            return txt + "."
        if vr["kind"] == "VALLEY_FIELD":
            t = vr["totals"]
            return (f"{head}The field covering is keyed by this view's affected area"
                    + (" plus the mixed-transition tie-in" if vr.get("mixed") else "") + f", {_sf(vr['field_SF'])}"
                    + f". Under the exposed channel of valley {rr} ({_sf(vr['channel_SF'])} unrounded) the field cap "
                    f"stops at the valley cap, so that area carries the field BASE only, stated in its own row; the paired "
                    f"field (base and cap) is therefore {_sf(float(vr['field_SF']) - float(vr['channel_SF']))}, "
                    f"{_mx_q(vr.get('measured_category', vr['category']), 'SQ')}. On the valley facets every ply is counted once: base sheet "
                    f"{_sf(t['paired_SF'])} paired field + {_sf(t['channel_base_SF'])} under the channel + "
                    f"{_sf(t['valley_base_SF'])} valley base = {_sf(t['base_total_SF'])}; cap sheet {_sf(t['paired_SF'])} "
                    f"paired field + {_sf(t['valley_cap_SF'])} valley cap = {_sf(t['cap_total_SF'])}."
                    + ("" if vr.get("mixed") else _additional_field_words(vr)))   # MB01d-K9 r1e c3: stated ONCE (the mixed
                                                                                        # sentence states it when it is present)
        raise ValueError(vr["kind"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A valley-assembly required figure does not carry its reconciliation ({exc}); no "
                                          f"report is produced.")


def _valley_item_words(it):
    try:
        where = f"valley run {it['run_id']}" + (f" ({it['structure_id']})" if it.get("structure_id") else "")
        if it["kind"] == "FIELD":
            chs = it.get("channels") or []
            if len(chs) > 1:                             # FRAME MB-01b Q2-VALLEY r1a: one facet hosting several runs
                runs = ", ".join(str(c["run_id"]) for c in chs)
                where = f"valley runs {runs}" + (f" ({it['structure_id']})" if it.get("structure_id") else "")
                less = " and ".join(f"the {float(c['channel_in']):g} in channel of run {c['run_id']} {_sf(c['channel_SF'])}"
                                    for c in chs)
                return (f"facet {it['designator']} ({it['host_face_id']}), {where}: facet {_sf(it['facet_SF'])}, counted "
                        f"once, less {less} = paired field {_sf(it['paired_SF'])}, {_mx_q(it['paired_qty'], 'SQ')}")
            return (f"facet {it['designator']} ({it['host_face_id']}), {where}: facet {_sf(it['facet_SF'])} less the "
                    f"{float(it['channel_in']):g} in channel {_sf(it['channel_SF'])} = paired field {_sf(it['paired_SF'])}, "
                    f"{_mx_q(it['paired_qty'], 'SQ')}")
        return (f"{it['item']} — {where}, facet {it['host_face_id']}, cap {float(it['cap_width_in']):g} in, lap "
                f"{float(it['lap_in']):g} in each side, channel {float(it['channel_in']):g} in, {_sf(it['raw'])}: "
                f"{_mx_q(it['qty'], it['unit'])}")
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A valley-assembly item does not carry its provenance ({exc}); no report is "
                                          f"produced.")


def _valley_recon_items(vr):
    """The provenance items of ONE category's valley reconciliation (plies, or the field covering's hosts)."""
    if vr.get("kind") == "VALLEY_FIELD":
        return [dict(h, kind="FIELD") for h in (vr.get("hosts") or [])]
    return [dict(i, kind="PLY") for i in (vr.get("items") or [])]


def _valley_required_scope_check(recon, rows):
    """The required-scope-only table states each canonical valley figure in exactly ONE row, and that row's quantity IS the
    reconciled figure. RAISES (no report) otherwise."""
    for cat, vr in recon.items():
        mine = [r for r in rows if r.get("category_id") == cat]
        try:
            ok = len(mine) == 1 and abs(float(mine[0].get("quantity")) - float(vr["category"])) <= 1e-9
        except (KeyError, TypeError, ValueError):
            ok = False
        if not ok:
            raise UnrecognisedComparisonState(
                f"The required scope does not state the reconciled valley figure for {cat} "
                f"({[r.get('quantity') for r in mine]} vs {vr.get('category') if isinstance(vr, dict) else vr!r}); no report "
                f"is produced.")


def _sq_canon(q):
    """FRAME MB-01d INT7 (B): a SQ figure at the canonical 4 decimals, or at the supported input's own finer precision when 4
    decimals would lose it (the shortest decimal that round-trips the value, at least 4 places, at most 6). Plain text."""
    from decimal import Decimal
    v = float(q)
    s = format(Decimal(repr(round(v, 6))), "f")          # binary noise beyond 6 places is not input precision
    whole, _, frac = s.partition(".")
    frac = frac.rstrip("0")
    if len(frac) <= 4:
        return f"{v:,.4f} SQ"
    return f"{v:,.{len(frac)}f} SQ"


def _fr_q(q, unit):
    """FRAME MB-01d INT7 (B): a carrier or item figure on the valley-only and mixed paths: SQ canonical, every other unit as before."""
    return _sq_canon(q) if str(unit or "") == "SQ" else _qu(q, unit)


def _fr_sq_branch(fr):
    """FRAME MB-01d INT7 (B): whether a field-repair row's carrier sentence is the valley-only note's or the mixed note's (the two
    paths whose SQ figures are canonical) - the same dispatch _fr_note follows."""
    fr = fr if isinstance(fr, dict) else {}
    if "board_items" in fr:
        return False
    if fr.get("mixed_items"):
        return True
    return bool(fr.get("valley_items")) and not any(fr.get(k) for k in ("edge_items", "convex_items", "splice_items"))


def _mx_rc_items(items):
    """FRAME MB-01d INT7 (B): _rc_items with each quantity at its canonical precision (SQ 4 dp, other units as before). Plain text."""
    return _and([f"\u201c{it[0]}\u201d ({_fr_q(it[1], it[2])})" for it in (items or []) if it])


def _valley_fr_sentences(r, vd, words):
    cat = r.get("category_id")
    if vd.get("pricing") not in (VALLEY_PRICING, MX_PRICING, FR_PRICING) or not vd.get("valley_items"):
        raise UnrecognisedComparisonState(f"A valley-assembly comparison row for {r.get('label') or cat} does not state its "
                                          f"items as unpriced physical items; no report is produced.")
    vr = vd.get("valley_rounding")
    if not isinstance(vr, dict):
        raise UnrecognisedComparisonState(f"A valley-assembly comparison row for {r.get('label') or cat} does not carry its "
                                          f"required-figure reconciliation; no report is produced.")
    try:
        _rq = r.get("required_quantity")
        if _rq is not None and abs(float(_rq) - float(vr.get("category"))) > 1e-9:
            raise UnrecognisedComparisonState(
                f"A valley-assembly comparison row for {r.get('label') or cat} states a required figure ({_rq}) other than its "
                f"reconciled figure ({vr.get('category')}); no report is produced.")
    except (TypeError, ValueError):
        raise UnrecognisedComparisonState(f"A valley-assembly comparison row for {r.get('label') or cat} carries an "
                                          f"unreadable required figure; no report is produced.")
    return [f"The required scope includes the Owner-ruled modified-bitumen valley assembly where both facets are replaced "
            f"(a 36 in valley base centred on the valley, eave toward ridge; the field base ending at the centreline; a centred "
            f"valley cap of the confirmed width with each field cap lapped over it by the confirmed lap): "
            + "; ".join(_valley_item_words(i) for i in vd["valley_items"]) + ". Nothing is priced, and no estimating code "
            f"is assigned.", _valley_rounding_words(vr)]


def _valley_fr_note(r, vd, words):
    parts = _valley_fr_sentences(r, vd, words)
    if vd.get("carrier_quantity") is not None:             # FRAME MB-01d INT7 (B): canonical SQ
        parts.append(f"The carrier lines reviewed list {_fr_q(vd['carrier_quantity'], vd.get('carrier_unit'))} of {words}.")   # FRAME WS03d (N1): no "as read" — the entry method is not claimed
    elif vd.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: “{vd['carrier_excluded_text']}”.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A valley-assembly item (and a field covering reduced by a valley channel) has no verified estimating item or "
                 "inclusion in this comparison, so this row is not compared line for line: no agreement and no shortfall is "
                 "stated for it.")
    return " ".join(parts)


def _canonical_sq_row(cat, unit, *recons):
    """FRAME MB-01b Q2-VALLEY r1 (QA-Q4-r1a-U2): True when the row's figure is a canonical receipt-backed SQ figure (stated at
    4 dp, as its reconciliation note states it)."""
    return str(unit or "") == "SQ" and any(isinstance(rc, dict) and cat in rc for rc in recons)


def _qty4(value, unit):
    """FRAME MB-01b Q2-VALLEY r1 (QA-Q4-r1a-U2): a canonical SQ figure at 4 dp (the note's own precision)."""
    if value is None or value == "":
        return "&mdash;"
    try:
        return f"{float(value):,.4f} {e(unit or '')}".strip()
    except (TypeError, ValueError):
        return f"{e(value)} {e(unit or '')}".strip()


def _fr_canonical(fr):
    """The canonical reconciliations a not-compared row's holder carries ({category: ...} each), for the 4-dp rule."""
    fr = fr if isinstance(fr, dict) else {}
    cat = fr.get("category_id")
    return [{cat: fr[k]} for k in ("edge_rounding", "valley_rounding", "mixed_rounding", "convex_rounding")
            if isinstance(fr.get(k), dict)]


def _mixed_fr_note(r, mx, words):
    """FRAME MB-01b R3c r1: the sentence for a not-compared physical-item row (MODBIT_FIELD_REPAIR_NOT_COMPARED) that holds
    mixed-transition items. Plain text; escaped by the caller. RAISES (no report) on a pricing basis other than an unpriced
    physical item."""
    cat = r.get("category_id")
    if mx.get("pricing") != MX_PRICING:
        raise UnrecognisedComparisonState(
            f"A mixed-transition comparison row for {r.get('label') or cat} does not state that it is an unpriced physical "
            f"item; no report is produced.")
    items = mx["mixed_items"]
    other = [i for i in (mx.get("required_items") or []) if i not in items]
    parts = [f"The required scope includes the mixed modified-bitumen / wood-shake pitch transition {_mx_rc_items(items)}: the "
             f"Owner-ruled detail where membrane below meets wood shake above at a pitch break (where the membrane is "
             f"replaced, new membrane runs up under the first three shake courses with a base-sheet reinforcement strip "
             f"installed on the base sheet and under the cap sheet; on the shake side, a starter course a few inches above "
             f"the seam and metal along the full run that raises the shake butts so the shakes can breathe, which is not a "
             f"ventilation item). Each line states its run and its own quantity; nothing is priced."]
    if other:
        parts.append(f"The same row also includes {_mx_rc_items(other)}, reported with it in its own words.")   # INT7 (B)
    # FRAME MB-01b R3c r1a (R3C-F1 / F-R3c-ROUND-01): the row's required figure is canonical and stated with its breakdown
    _mr = mx.get("mixed_rounding")
    if not isinstance(_mr, dict):
        raise UnrecognisedComparisonState(
            f"A mixed-transition comparison row for {r.get('label') or cat} does not carry its required-figure "
            f"reconciliation; no report is produced.")
    try:
        _rq = r.get("required_quantity")
        if _rq is not None and abs(float(_rq) - float(_mr.get("category"))) > 1e-9:
            raise UnrecognisedComparisonState(
                f"A mixed-transition comparison row for {r.get('label') or cat} states a required figure ({_rq}) other "
                f"than its reconciled figure ({_mr.get('category')}); no report is produced.")
    except (TypeError, ValueError):
        raise UnrecognisedComparisonState(
            f"A mixed-transition comparison row for {r.get('label') or cat} carries an unreadable required figure; no "
            f"report is produced.")
    parts.append(_mixed_rounding_words(_mr))
    if mx.get("carrier_quantity") is not None:             # FRAME MB-01d INT7 (B): canonical SQ
        parts.append(f"The carrier lines reviewed list {_fr_q(mx['carrier_quantity'], mx.get('carrier_unit'))} of {words}.")   # FRAME WS03d (N1): no "as read" — the entry method is not claimed
    elif mx.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: \u201c{mx['carrier_excluded_text']}\u201d.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A mixed-transition item has no verified estimating item or inclusion in this comparison, so this row is not "
                 "compared line for line: no agreement and no shortfall is stated for it.")
    return " ".join(parts)


# FRAME MB-01b Q5-LAYERS r1 — CONFIRMED LAYER STACKS AND BOARDS IN THE REPORT (Owner field ruling MB-01 Q5). Every number here is
# the engine's own raw figure, summed once per structure (and pooled) and rounded once at display; nothing is computed from text.
_LS_KIND_WORDS = {"ASSEMBLY": "complete roof system", "PLY": "additional ply", "COVERING": "covering", "BOARD": "board"}
_LS_OP_WORDS = {"REMOVE": "removed", "REMOVE_ONLY": "removed only (no new board)", "R_AND_R": "removed and replaced like kind"}


def _ls_sf(x):
    return f"{float(x):,.2f} SF"


def _ls_thickness(t):
    """FRAME MB-01b Q5-LAYERS r1 (DIR-Q5-B-01): a confirmed thickness in inches, LOSSLESS — the shortest decimal that round-trips
    the confirmed value exactly, at least two decimals (1.0 -> '1.00', 0.625 -> '0.625', 0.62 -> '0.62'); the same rule as the
    package's item words, so a report never shows two different thicknesses as one."""
    from decimal import Decimal
    s = format(Decimal(repr(float(t))), "f")
    whole, _, frac = s.partition(".")
    return f"{whole}.{frac.ljust(2, '0')}"


def _ls_fact_words(f):
    """One physical fact in the engine's own words: 'existing modified-bitumen roof system (base ply + cap ply)', '1.00 in …'."""
    try:
        w = str(f["words"])
        if f.get("thickness_in") is not None:
            w = f"{w}, {_ls_thickness(f['thickness_in'])} in"
        return w
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"A layer-stack fact does not carry its words ({exc}); no report is produced.")


def _ls_sum(rows, key):
    """{words: raw SF} over the given facets' facts of `key`, in first-seen order; raw sums, never rounded here."""
    out = {}
    for row in rows:
        for f in row.get(key) or []:
            k = (_ls_fact_words(f), str(f.get("operation") or ""))
            out[k] = out.get(k, 0.0) + float(f["SF"])
    return out


def _layer_stack_callout(s):
    """FRAME MB-01b Q5-LAYERS r1: the confirmed existing layers of every released replaced facet — removed assemblies / plies /
    coverings / boards as UNPRICED physical facts (assembly area, never roof area or new covering), retained layers, and installed
    boards (installed-layer area) — per structure, raw sums rounded once, never added across structures. Empty for every claim without a released layer
    stack, so those reports render byte-identically."""
    rows = [r for r in (s.get("layer_stacks") or []) if isinstance(r, dict)]
    if not rows:
        return ""
    sids = []
    for r in rows:
        if str(r.get("structure_id") or "") not in sids:
            sids.append(str(r.get("structure_id") or ""))
    multi = _name_buildings(s, rows)
    per_facet = "".join(
        f"<tr><td>{e(r.get('designator') or r.get('face_id'))}"
        f"{(' (' + e(r.get('structure_id')) + ')') if multi and r.get('structure_id') else ''}</td>"
        f"<td class='num'>{e(_ls_sf(r.get('area_SF')))}</td>"
        f"<td>{e('; '.join(_ls_fact_words(f) + ' — ' + _LS_OP_WORDS.get(f.get('operation'), 'removed') for f in r.get('removal_facts') or []) or 'none')}</td>"
        f"<td>{e('; '.join(_ls_fact_words(f) for f in r.get('retained') or []) or 'none')}</td>"
        f"<td>{e('; '.join(_ls_fact_words(f) for f in r.get('installed') or []) or 'none')}</td></tr>"
        for r in rows)

    def _totals(rs, label):
        rem, ins = _ls_sum(rs, "removal_facts"), _ls_sum(rs, "installed")
        bits = [f"{w} ({_LS_OP_WORDS.get(op, 'removed')}): {_ls_sf(v)}" for (w, op), v in rem.items()]
        ibits = [f"{w}: {_ls_sf(v)}" for (w, _op), v in ins.items()]
        return (f"<p><strong>{e(label)}</strong> — removed (physical facts, not priced; layer area, not roof area): "
                f"{e('; '.join(bits) if bits else 'none')}. Installed boards (installed-layer area, not roof area): "
                f"{e('; '.join(ibits) if ibits else 'none')}.</p>")
    tot = "".join(_totals([r for r in rows if str(r.get("structure_id") or "") == sid], sid or "Other replaced facets") for sid in sids) \
        if multi else _totals(rows, "Replaced facets")               # FRAME IMPFIX30 (Owner v2.538): no total of several buildings
    return ("<div class='callout'><p><strong>Existing roof layers and boards (estimator-confirmed physical facts):</strong> each "
            "replaced facet's existing layers were confirmed (nothing concealed is assumed). A removed complete system is one "
            "assembly-area fact with its plies described, not separate removal lines; two systems are two facts. Removed layers "
            "are stated as physical facts and are not priced; no tear-off, disposal, attachment or waste is added. The new roof is "
            "the one ordinary base + cap system in the material list above. Board areas are the whole facet's physical area; "
            "each installed board layer is counted once (installed-layer area, not roof area).</p>"
            f"{tot}<table class='data'><thead><tr><th>Facet</th><th>Area</th><th>Removed</th><th>Retained</th>"
            f"<th>Installed board</th></tr></thead><tbody>{per_facet}</tbody></table></div>")


def _board_item_words(it):
    try:
        return (f"{it['item']} — facet {it['designator']} ({it['face_id']}), layer {it['layer_id']}, "
                f"{_ls_thickness(it['thickness_in'])} in: {_ls_sf(it['SF'])}")
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"An installed-board item does not carry its provenance ({exc}); no report is "
                                          f"produced.")


def _board_rounding_words(br, label=None):
    try:
        return (f"{label or 'Board'}: {_ls_sf(br['category'])} — the released facets' installed board layers "
                f"({', '.join(br['facets'])}), each layer's raw area summed once and rounded once.")
    except (KeyError, TypeError, ValueError) as exc:
        raise UnrecognisedComparisonState(f"An installed-board reconciliation does not carry its figures ({exc}); no report "
                                          f"is produced.")


def _board_required_scope_check(br, required_scope):
    """Each canonical board figure must be the required-scope table's own row for its category; otherwise no report."""
    for cat, rec in (br or {}).items():
        rows = [r for r in required_scope or [] if r.get("category_id") == cat]
        try:
            ok = len(rows) == 1 and abs(float(rows[0].get("quantity")) - float(rec.get("category"))) <= 1e-6
        except (TypeError, ValueError):
            ok = False
        if not ok:
            raise UnrecognisedComparisonState(f"The required-scope {cat} figure does not equal its installed-board "
                                              f"reconciliation; no report is produced.")


def _board_fr_note(r, fr, words):
    """The sentence for a board row (always not compared): the installed layers with their provenance, the reconciled figure, the
    carrier quantity as read. RAISES on any missing fact."""
    cat = r.get("category_id")
    if fr.get("pricing") != "PHYSICAL_ITEM_UNPRICED":
        raise UnrecognisedComparisonState(f"A board comparison row for {r.get('label') or cat} does not state its items as "
                                          f"unpriced physical items; no report is produced.")
    parts = []
    items = fr.get("board_items") or []
    if items:
        br = fr.get("board_rounding")
        if not isinstance(br, dict) or r.get("required_quantity") is None \
                or abs(float(r.get("required_quantity")) - float(br.get("category"))) > 1e-9:
            raise UnrecognisedComparisonState(f"A board comparison row for {r.get('label') or cat} does not carry its "
                                              f"reconciled required figure; no report is produced.")
        parts.append("The required scope includes estimator-confirmed like-kind Remove & Replace boards on replaced facets: "
                     + "; ".join(_board_item_words(i) for i in items) + ". " + _board_rounding_words(br, None))
    else:
        parts.append(f"This required scope has no {words} item.")
    if fr.get("carrier_quantity") is not None:
        parts.append(f"The carrier lines reviewed list {_qu(fr['carrier_quantity'], fr.get('carrier_unit'))} of {words}.")
    elif fr.get("carrier_excluded_text"):
        parts.append(f"The carrier estimate marks {words} as excluded: “{fr['carrier_excluded_text']}”.")
    else:
        parts.append(f"No carrier line in this comparison is identified as {words}.")
    parts.append("A board has no verified estimating item, rate or inclusion in this comparison, so this row is not compared "
                 "line for line: no agreement, no missing item and no shortfall is stated for it, and no price or code is "
                 "assigned.")
    return " ".join(parts)


def _wall_run_callout(s):
    """FRAME MB-01b R5a r1 (DEP-02): each billed wall run's assembly facts, from the engine's own words — the termination and
    the cant treatment, including the answers that bill no line (no separate termination, retained cant, no cant required).
    Empty for every claim without a billed wall run, so those reports render byte-identically."""
    rows = [w for w in (s.get("wall_runs") or []) if w.get("designation") != "PARAPET"]   # FRAME MB-01b R5b r1: parapets apart
    if not rows:
        return ""
    multi = _name_buildings(s, rows)
    body = "".join(
        f"<tr><td>{e(w.get('line_id'))} (facet {e(w.get('designators'))}"
        f"{(', ' + e(w.get('structure_id'))) if multi and w.get('structure_id') else ''})</td>"
        f"<td class='num'>{e(w.get('run_LF'))}</td>"
        f"<td>{e(w.get('termination_fact') or '')}</td><td>{e(w.get('cant_fact') or '')}</td></tr>"
        for w in rows)
    return ("<div class='callout'><p><strong>Wall assemblies (modified bitumen):</strong> each replaced wall run keeps its "
            "12\u2033 membrane leg, and its top termination and cant strip are stated as the estimator recorded the actual "
            "construction. An answer that needs no separate item is stated here and adds no line.</p>"
            "<table class='data'><thead><tr><th>Wall run</th><th>LF</th><th>Termination</th><th>Cant strip</th></tr>"
            f"</thead><tbody>{body}</tbody></table></div>")


def _parapet_callout(s):
    """FRAME MB-01b R5b r1: each billed PARAPET run's assembly facts, from the engine's own words and numbers — how the run was
    identified (EagleView PARAPET line type, or the estimator's designation of a wall line; neither is field verification), the
    height sections, the inside / top / outside-drop areas and the exact total, the top finish (coping operation and coverage, or
    the wrap's confirmed width and drop), the cant at the base (including the answers that bill no line), that the run's membrane
    replaces the ordinary 12-in leg, and the over-6-ft selector fact. No price, code, selector, waste or lap. Empty for every claim
    without a billed parapet run, so those reports render byte-identically."""
    rows = [w for w in (s.get("wall_runs") or []) if w.get("designation") == "PARAPET" and isinstance(w.get("parapet"), dict)]
    if not rows:
        return ""
    multi = _name_buildings(s, s.get("wall_runs") or [])
    body, notes = [], []
    for w in rows:
        f = w["parapet"]
        src = ("EagleView PARAPET line" if f.get("source") == "NATIVE" else "estimator-designated wall line")
        secs = "; ".join(f"{a:.2f}–{b:.2f} ft at {h0:.2f}→{h1:.2f} ft" for a, b, h0, h1 in (f.get("sections") or []))
        areas = [f"inside {e(f.get('inside_SF'))} SF"]
        if f.get("top_SF") is not None:
            areas.append(f"top {e(f.get('top_SF'))} SF")
        if f.get("drop_SF") is not None:
            areas.append(f"outside drop {e(f.get('drop_SF'))} SF")
        words = f.get("words") or {}
        body.append(
            f"<tr><td>{e(w.get('line_id'))} (facet {e(w.get('designators'))}"
            f"{(', ' + e(w.get('structure_id'))) if multi and w.get('structure_id') else ''}) &mdash; {e(src)}</td>"
            f"<td class='num'>{e(w.get('run_LF'))}</td><td>{e(secs)}</td>"
            f"<td>{' + '.join(areas)} = <strong>{e(f.get('total_SF'))} SF</strong> ({e(f.get('total_SQ'))} SQ)</td>"
            f"<td>{e(words.get('termination') or '')}</td><td>{e(words.get('cant') or '')}</td></tr>")
        notes.append(f"{e(w.get('line_id'))}: {e(f.get('derivation'))}. {e(f.get('basis'))}."
                     + (f" {e(f.get('selector_note'))}." if f.get("selector_note") else ""))
    return ("<div class='callout'><p><strong>Parapet assemblies (modified bitumen):</strong> each parapet run is flashed up its "
            "full inside height, and that membrane replaces the run's ordinary 12″ leg (it is not added to it). The top "
            "finish and the cant at the base are stated as the estimator recorded the actual construction; an answer that needs "
            "no separate item is stated here and adds no line. Areas are physical: no waste, lap or estimating selector.</p>"
            "<table class='data'><thead><tr><th>Parapet run (identified by)</th><th>LF</th><th>Height sections</th>"
            "<th>Membrane area</th><th>Top finish</th><th>Cant strip</th></tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>"
            f"<p class='note'>{' '.join(notes)}</p></div>")


def _operation_note(required_op, carrier_op, delta, platform=None, basis=None):
    """Neutral scope sentence for an operation divergence (guard-clean; no coverage terms).
    v72 DEFECT 3: when the platform the carrier used is KNOWN, the activities are named in THAT
    platform's own vocabulary (Xactimate vs Symbility) so the argument cannot be dismissed for citing
    the wrong code. An UNKNOWN/absent platform falls back to the neutral labels — nothing
    platform-specific is asserted.
    FRAME IMPFIX22: `basis` = how the activity on the carrier side is known. Only a stated one is called the carrier's operation."""
    vocab = _PLATFORM_ACTIVITY.get(platform, {})
    whose = "carrier" if basis == "STATED" else "listed"
    req = vocab.get(required_op) or OP_LABEL.get(required_op, required_op)
    car = vocab.get(carrier_op) or OP_LABEL.get(carrier_op, carrier_op)
    phrase = delta_phrase(delta)
    base = f"required operation {req} vs {whose} operation {car}{ACTIVITY_NOTES.get(basis, '')}"
    if phrase:
        return base + f"; the {whose} operation does not account for {phrase}"
    return base


def _two_facet_unresolved_note(info, platform=None):
    """v93: a TRANSITION_FLASH / VALLEY_METAL row whose components disagree on their own two facets — one run
    with both slopes replaced (Replace), another with a slope that stays (R&R). The required side carries ONE
    operation per category, so it was not resolved: the row shows the claim-level code and SAYS SO, naming each
    run and the code its own facets give it. Neutral and guard-clean; it asserts no conclusion."""
    vocab = _PLATFORM_ACTIVITY.get(platform, {})
    name = lambda op: vocab.get(op) or OP_LABEL.get(op, op or "undetermined")
    why = {"REPLACE": "both slopes replaced", "R_AND_R": "one slope stays"}
    runs = ", ".join(f"{c.get('component_id')} {name(c.get('operation'))}"
                     + (f" ({why[c.get('operation')]})" if c.get("operation") in why else "")
                     for c in (info.get("components") or []))
    used = name(info.get("operation_used")) if info.get("operation_used") else "the default code"
    return (f"Activity code not resolved for this item: its runs differ by their own slopes \u2014 {runs}. "
            f"This row shows {used}; confirm the code for each run.")


def _operation_explanation(category_id, required_op, carrier_op):
    """Additive lookup into the Repair Logic Library. When an authored entry matches the
    (category, required op, carrier op) triple, return its explanation as a neutral sub-note
    beneath the operation fact. CONDITION-class entries are already phrased conditionally and
    are rendered verbatim — the condition is never asserted as established. Returns "" when no
    entry matches (unchanged behavior — only the neutral operation fact renders)."""
    # FRAME IMPFIX15: the authored text for Replace also speaks of disposal. The stored difference for a Replace line is removal alone
    # (operation_dimension.operation_delta), so that text is not printed; the row states its own, narrower finding.
    entry = None if carrier_op == "REPLACE" else lookup_entry(category_id, required_op, carrier_op)
    if not entry:
        return ""
    return f"<div class='opnote'>{e(entry['explanation'])}</div>"

def e(x):
    return html.escape(str(x)) if x is not None else ""

def _as_float(x):
    """Coerce a quantity to float for arithmetic; non-numeric/None -> 0.0 (never raises)."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0

# ---------------------------------------------------------------------------
def _kv_table(rows):
    body = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in rows if v not in (None, ""))
    return f"<table class='kv'>{body}</table>"

def _header_text(v):
    """Claim-header values arrive from the UI and may be str / int / float / None. A report
    renderer must NEVER die on claim metadata, so every header value is coerced to a display
    string and nothing here can raise. Empty/None -> None (row omitted, as before)."""
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return str(v)


def _money_text(v):
    """Deductible: accept 14362.0, "14362.00", "$14,362.00", "", None — never raise.
    Parses as a number -> currency format; not numeric -> render the raw string as given;
    empty/None -> None (row omitted). The deductible IS a required header field and IS shown;
    it is claim metadata, not scope pricing."""
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        try:
            return f"${float(v):,.2f}"
        except (ValueError, OverflowError):
            return str(v)
    text = str(v).strip()
    if not text:
        return None
    cleaned = text.replace("$", "").replace(",", "").replace("\u00a0", " ").strip()
    try:
        return f"${float(cleaned):,.2f}"
    except (TypeError, ValueError):
        return text            # not a number (e.g. "TBD") -> show exactly what was given


def sec1_claim(s, mode):
    rows = [("Insured", _header_text(s.get("insured"))),
            ("Loss location", _header_text(s.get("loss_address"))),
            ("Claim number", _header_text(s.get("claim_number"))),
            ("Policy number", _header_text(s.get("policy_number"))),
            ("Type of loss", _header_text(s.get("type_of_loss"))),
            ("Date of loss", _header_text(s.get("date_of_loss"))),
            ("Deductible", _money_text(s.get("deductible"))),
            ("Carrier", _header_text(s.get("carrier"))),
            ("Jurisdiction / code", _header_text(s.get("jurisdiction_code")))]
    return ("Claim information", _kv_table(rows))

def sec2_carrier_summary(s):
    """What the carrier's own estimate already accepts, in plain words.

    NO DOLLAR FIGURES. This tool is dollar-free by design: pricing lives ONLY in the external
    attachments (§7). The carrier's reference totals may still be present in the data — they are
    simply NOT RENDERED. Printing them here broke the quarantine and told the reader nothing they
    could not read on the estimate itself.

    Also plain English, not engine jargon: raw category ids and words like "acknowledges" and
    "matched / acknowledged" were never readable by the person this report is for. It states SCOPE
    facts only — never a coverage conclusion — and still passes the §10.5 language guard.
    """
    if not s:
        return None                                  # required-scope-only: omit entirely (no stub)

    ack = s.get("acknowledged", {}) or {}
    yes = [k for k, v in ack.items() if v]
    # FRAME IMPFIX25: whether the carrier lines hold a covering's line is no matter for a scope without work on that covering
    no = [k for k, v in ack.items() if not v and k not in (s.get("acknowledgments_not_in_scope") or ())]

    def phrase(keys):                                 # FRAME IMPFIX23: that a line is there, never that work was accepted
        words = acknowledgment_words()
        return ", ".join(e(words[k][1] if k in words else str(k).replace("_", " ").strip().lower()) for k in keys)

    bits = []
    if yes:
        bits.append(f"<p>The carrier lines confirmed for this review include {phrase(yes)}.</p>")
    if no:
        bits.append(f"<p>The carrier lines confirmed for this review do not include {phrase(no)}.</p>")   # FRAME IMPFIX5 (O1)
    if not bits and not s.get("acknowledgment_held"):                            # FRAME IMPFIX2
        bits.append("<p>No roof condition is stated from the carrier lines confirmed for this review.</p>")   # FRAME IMPFIX5 (O1)

    _labs = list(s.get("agreed_labels") or [])          # FRAME AP-04b r1b: a size-verified row names its size
    # FRAME AP-04b r1d (QA-AP04b-r1c-L1, L1-02): a carrier line the user filed as UNMAPPED matches nothing in this scope,
    # so it is not an agreement; §5's closing note states that it exists (never "Unmapped item (held for review)").
    # FRAME MB-01d INT3 (F2 / F7): on a multi-building roof the lists come from the same per-building results as the tables,
    # each item named with its building; an agreement whose quantities differ within tolerance says so, never "match".
    _bb = s.get("by_building") if isinstance(s.get("by_building"), dict) else None
    if _bb is not None:
        def _nm(x):
            n = (f"{x['label']} (size user-verified)" if x.get("label") else cname(x["category_id"]))
            return n + (f" \u2014 {x['building']}" if x.get("building") else "")
        _all = [x for x in (_bb.get("agreed") or []) if x.get("category_id") != "UNMAPPED"]
        agreed_eq = [_nm(x) for x in _all if x.get("equal")]
        agreed_tol = [_nm(x) for x in _all if not x.get("equal")]
        _qonly = [_nm(x) for x in (_bb.get("quantity_only") or []) if x.get("category_id") != "UNMAPPED" and x.get("equal", True)]
        _qtol = [_nm(x) for x in (_bb.get("quantity_only") or []) if x.get("category_id") != "UNMAPPED" and not x.get("equal", True)]
        _conly = [_nm(x) + (" (names another roof covering)" if x.get("other_covering") else "") for x in (_bb.get("carrier_only") or [])]   # IMPFIX15
    else:
        _wt = list(s.get("agreed_within_tolerance") or [])
        _pairs = [((f"{_labs[i]} (size user-verified)" if i < len(_labs) and _labs[i] else cname(c)),
                   bool(i < len(_wt) and _wt[i])) for i, c in enumerate(s.get("agreed_lines") or []) if c != "UNMAPPED"]
        agreed_eq = [n for n, w in _pairs if not w]
        agreed_tol = [n for n, w in _pairs if w]
        _qw = list(s.get("quantity_only_within_tolerance") or [])
        _qq = [(cname(c), bool(i < len(_qw) and _qw[i])) for i, c in enumerate(s.get("quantity_only_lines") or []) if c != "UNMAPPED"]
        _qonly = [n for n, w in _qq if not w]
        _qtol = [n for n, w in _qq if w]
        _conly = [cname(c) + (" (names another roof covering)" if c == "FIELD_TEAROFF" and s.get("other_covering_tearoff") else "")      # IMPFIX15
                  for c in (s.get("carrier_only_lines") or [])]
    # FRAME WS03j (Director v2.425 B6): agreement is stated only for the rows the comparison found MATCHED (agreed_lines), in
    # plain words and without a categorical claim about dispute; the carrier's items with no corresponding requirement in this
    # scope are listed apart, neutrally — never as agreement, a quantity match, an absence or an acceptance.
    agreed_html = ""
    if agreed_eq:
        items = "".join(f"<li>{e(a)}</li>" for a in agreed_eq)
        agreed_html += (f"<p>The carrier lines reviewed and this repair scope match on the following items:</p>"
                        f"<ul>{items}</ul>")
    if agreed_tol:
        agreed_html += ("<p>The carrier lines reviewed and this repair scope agree within the established comparison tolerance on the "
                        "following items; their quantities are not equal:</p>"
                        + "<ul>" + "".join(f"<li>{e(a)}</li>" for a in agreed_tol) + "</ul>")
    if not agreed_html and (s.get("agreement_limited") or _qonly or _qtol):   # FRAME IMPFIX9 / IMPFIX10: said only of what was compared
        agreed_html = ("<p>No agreement is determined here. Part of the carrier side was not fully compared, so this is not a finding that the "
                       "carrier lines and this scope disagree. Section 5 states what was and was not compared.</p>")
    elif not agreed_html:
        agreed_html = ("<p>There are no line items yet where the carrier lines reviewed and this scope already "
                       "agree.</p>")
    if _qonly:                                        # FRAME MB-01d INT1 (RB2): a quantity match whose work was not compared
        agreed_html += ("<p>The carrier lines reviewed and this repair scope give the same quantity for the following items, but the "
                        "work was not compared (an operation is not established on one side), so no agreement is stated "
                        "for them:</p>" + "<ul>" + "".join(f"<li>{e(c)}</li>" for c in _qonly) + "</ul>")
    if _qtol:                                         # FRAME MB-01d INT3 (F7): quantities within tolerance, not equal
        agreed_html += ("<p>For the following items the quantities differ within the established comparison tolerance, but "
                        "the work was not compared (an operation is not established on one side), so no agreement is stated "
                        "for them:</p>" + "<ul>" + "".join(f"<li>{e(c)}</li>" for c in _qtol) + "</ul>")
    if s.get("removal_only"):                         # FRAME IMPFIX17
        _off = [cname(x["category_id"]) + (f" \u2014 {x['building']}" if x.get("building") else "") for x in s["removal_only"]]
        agreed_html += ("<p>For the following items a removal line is listed, and no replacement line is confirmed. Section 5 shows the removal "   # IMPFIX21
                        "line:</p><ul>" + "".join(f"<li>{e(x)}</li>" for x in _off) + "</ul>")
    if _conly:
        agreed_html += ("<p>The carrier lines reviewed also list the following items, which have no corresponding item in this repair "
                        "scope. They are listed for reference only and are not compared:</p>"
                        + "<ul>" + "".join(f"<li>{e(c)}</li>" for c in _conly) + "</ul>")

    source = e(s.get("estimate_name") or "the carrier estimate")
    return ("What the carrier's estimate already says",
            # FRAME WS03d (Director v2.406 N1, Owner 2026-12-20): one neutral name for the carrier figures whatever the entry
            # method (entered by hand, extracted, or both). The report no longer says the figures were "read from" anything.
            f"<p class='note'>Carrier Estimate Quantities: {source}. This section reports what those quantities "
            f"contain; it draws no conclusions and states no amounts.</p>"
            + "".join(bits) + agreed_html)

def _work_of(s):
    """FRAME IMPFIX26: section 3's required work (scope_argument_builder.required_work), as carried, or derived here from its own lines."""
    return s.get("work") or required_work(s.get("required_lines") or (), [
        (g.get("structure_id"), "", g.get("lines") or ()) for g in s.get("required_lines_by_structure") or ()])


def _felt_interlayment_callout(s):
    """Show WHY interlayment felt exceeds the affected area — the first thing an adjuster challenges.

    Everything is derived from data already in this section: the package's own interlayment line (SQ) and
    shake_comparison_SQ (the affected area in squares, present in BOTH report modes). FRAME v101:
    the roof-system package computes the callout's numbers (its strip width, the exposure recovered from
    the interlayment ratio — the section projection does not carry exposure) and supplies its text and
    quotation; this function selects the inputs, guards them, and renders. Renders in §3, so both the
    comparison and the required-scope-only report carry it. FRAME IMPFIX26: only for a package whose work is in the scope.
    FRAME IMPFIX29 (Owner v2.538): one for each building, from its own felt line and its own area of that covering; no figure adds buildings.
    """
    out = []
    for heading, lines, work, areas in _by_building(s):
        for system in dict.fromkeys(x["system"] for x in work):
            make, cid = package_text(system, "felt_interlayment_callout"), package_work(system).get("interlayment_category")
            felt = next((x for x in lines if x.get("category_id") == cid and x.get("unit") == "SQ"), None)
            area = s.get("shake_comparison_SQ") if areas is None else areas.get(system)
            if not make or not felt or area in (None, ""):
                continue
            try:
                felt_sq = float(felt["qty"])
                asq = float(area)
                if asq <= 0 or felt_sq <= 0:
                    continue
                c = make(felt_sq, asq)
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            out.append(f"<div class='callout'>{_building_line(heading)}"
                       f"<p><strong>{c['heading']}</strong> {c['body']}</p>"
                       f"<p class='note'>{e(c['source'])}: &ldquo;{e(c['quote'])}&rdquo;</p>"
                       "</div>")
    return "".join(out)


def _by_building(s):
    """FRAME IMPFIX29 (Owner v2.538): [(heading, its required lines, its work entries, {system: its area in SQ})] - one for each building with work, so
    a figure in a note is always one building's own. One building: the section's own lines, no heading, and None for the area (the section states it)."""
    work, groups = _work_of(s)["buildings"], s.get("required_lines_by_structure") or []
    if len(work) < 2 or len(groups) < 2:
        return [(None, s.get("required_lines") or [], b["work"], None) for b in work[:1]]
    lines = {g.get("structure_id"): g for g in groups}
    areas = {b.get("structure_id"): b.get("system_SQ") or {} for b in s.get("structure_blocks") or []}
    return [(lines[b["structure_id"]].get("heading"), lines[b["structure_id"]].get("lines") or [], b["work"], areas.get(b["structure_id"], {}))
            for b in work if b["structure_id"] in lines]


def _building_line(heading):
    return f"<p><strong>{e(heading)}</strong></p>" if heading else ""


def _entry_figures(entries):
    """FRAME IMPFIX26: the figures of these entries, each line's own and none summed; None where a line's figure is not wholly this operation's. One
    line prints its figure alone, as before; several each name their item, so no covering is spoken for by another's quantity."""
    lines = [q for x in entries for q in x["quantities"]]
    if not lines or not all(q["verified"] and q["qty"] is not None for q in lines):
        return None
    return (f"{e(lines[0]['qty'])} {e(lines[0]['unit'])}" if len(lines) == 1 else
            " &nbsp;+&nbsp; ".join(f"{e(q['qty'])} {e(q['unit'])} {e(q['item'])}" for q in lines))


def _replacement_callout(s):
    """v61 full slope replacement / v69 DEFECT 3. States, for the roof or for each building in structure_blocks' order, which facets are
    replaced and which repaired, with the figures of the coverings concerned, then each covering's own note. Renders only where at least one
    facet is a replacement; a repair-only roof is unchanged.

    Wording is mode-safe: it says the slopes ARE SCOPED for full replacement (true whether or not a
    carrier estimate exists). It does not claim the carrier scoped a slope — that attribution belongs
    to §5, where the carrier's own lines are shown, and is never asserted from the scope side.
    The facets are listed ONCE, not per covering: a line carries no facet list, so none is attributed to one."""
    blocks = s.get("structure_blocks") or [dict(s, heading=None, work=next(iter(_work_of(s)["buildings"]), None))]
    fac = lambda names: ", ".join(e(str(n)) for n in names)
    out = []
    for b in blocks:
        repl, rep = list(b.get("replacement_facets") or []), list(b.get("repair_facets") or [])
        if not repl:
            continue
        entries = (b.get("work") or {}).get("work") or []
        parts, notes = [], []
        for op, facets, plain in ((SECTION_REPLACEMENT, repl, "Full replacement"), (LOCAL_REPAIR, rep, "Repair")):
            mine = [x for x in entries if x["operation"] == op]
            if not facets or not (mine or op == SECTION_REPLACEMENT):
                continue
            labels = dict.fromkeys(work_text(x["system"], op, "callout_label") or plain for x in mine) or [plain]
            figures = _entry_figures(mine) or "quantities are in the table below"
            parts.append(f"<strong>{e(' / '.join(labels))}</strong> (facets {fac(facets)}): {figures}")
            notes += [n for n in (work_text(x["system"], op, "replacement_note") for x in mine) if n]
        out.append("<div class='callout'>" + (f"<p><strong>{e(b['heading'])}</strong></p>" if b.get("heading") else "")
                   + f"<p>{' &nbsp;|&nbsp; '.join(parts)}</p>" + "".join(f"<p class='note'>{n}</p>" for n in dict.fromkeys(notes)) + "</div>")
    return "".join(out)


def _piece_count_callout(s, measurements):
    """FRAME IMPFIX26: a package that bills local repair by the piece shows how its count is reached, in its own words. The total is READ from its own
    lines in the required-items table, so it reconciles with the table. FRAME IMPFIX29: with each building's own list, one note for each building."""
    out = []
    for heading, _lines, work, _areas in _by_building(s):
        for x in work:
            make = work_text(x["system"], x["operation"], "count_callout")
            if not make:
                continue
            try:
                total = sum(int(round(float(q["qty"]))) for q in x["quantities"])
            except (TypeError, ValueError):
                continue
            text = make(measurements, total)
            out.append(text and _building_line(heading) + text)
    return "".join(out)


def _area_callout(s):
    """FRAME IMPFIX26 (v69 DEFECT 2): the affected area beside the piece quantity of a covering that has one, for the roof or for each building. The
    area is called the repair area only where that repair is all the work it covers."""
    work = _work_of(s)
    blocks = s.get("structure_blocks") or []
    rows, notes = [], []
    for b, w in ([(b, b.get("work")) for b in blocks] if blocks else [(None, x) for x in work["buildings"][:1]]):
        entries = (w or {}).get("work") or []
        for x in entries:
            label = work_text(x["system"], x["operation"], "quantity_label")
            figures = _entry_figures([x])
            if not label or not figures or (b is None and s.get("shake_comparison_SQ") is None):
                continue
            alone = len(entries) == 1 and not w["outside"] if b else sum(y["system"] == x["system"] for y in entries) == 1
            area = "Affected repair area" if alone else ("Affected area, all work listed for this building" if b else
                                                         f"Affected area, all {x['name']} work listed")
            rows.append("<p>" + (f"<strong>{e(b['heading'])}</strong> &mdash; " if b else "")
                        + f"<strong>{e(area)}:</strong> {e(b['affected_SQ'] if b else s['shake_comparison_SQ'])} SQ &nbsp;|&nbsp; "
                        f"<strong>{e(label)}:</strong> {figures}</p>")
            notes.append((work_text(x["system"], x["operation"], "quantity_note") or "")
                         + ("" if alone else f" Where other work is also listed, this quantity is for the {x['phrase']} only."))
    return (f"<div class='callout'>{''.join(rows)}" + "".join(f"<p class='note'>{e(n.strip())}</p>" for n in dict.fromkeys(notes) if n.strip())
            + "</div>") if rows else ""


def sec3_shake_analysis(s, shake_measurements=None):
    def _row(x):
        # v48 splits chimney flashings by size (Small / Average / Large are three different
        # Xactimate items). Show the code beside the item so the reader can see WHICH is billed.
        code = x.get("xact_code")
        suffix = f" <span class='code'>{e(code)}</span>" if code else ""
        return (f"<tr><td>{e(x['item'])}{suffix}</td><td class='num'>{e(x['qty'])}</td>"
                f"<td>{e(x['unit'])}</td></tr>")
    by_struct = s.get("required_lines_by_structure", []) or []
    if by_struct:
        # v65 structure separation: two or more <ROOF> structures each get their OWN material list with
        # a heading and its own quantities — never a merged total. A single-structure roof never reaches
        # this branch (the projection leaves required_lines_by_structure empty), so its table is unchanged.
        _parts = []
        for _grp in by_struct:
            _parts.append(f"<tr class='structure-head'><td colspan='3'><strong>{e(_grp['heading'])}</strong></td></tr>")
            _parts.append("".join(_row(x) for x in _grp.get("lines", [])))
        lines = "".join(_parts)
    else:
        lines = "".join(_row(x) for x in s.get("required_lines", []))
    # v62 DEFECT 4: the §3 framing follows the SCOPE. A package's labor argument, area and piece count are the case FOR its local repair; printing
    # them on a full replacement is the exact credibility problem the split exists to avoid, so each shows only where that repair is in scope.
    _w = _work_of(s)
    reasoning_html = f"<p>{e(s.get('reasoning'))}</p>" if s.get("reasoning") and any(x["operation"] == LOCAL_REPAIR for x in _w["work"]) else ""
    # FRAME IMPFIX27: stated here, beside the work, so it stands when the opening paragraph is withheld
    where = work_location(_w)
    where_html = f"<p><strong>{e(where)}</strong></p>" if where else ""
    return (_w["identity"]["section_title"],
            f"{where_html}{reasoning_html}{_area_callout(s)}{_piece_count_callout(s, shake_measurements)}"
            f"{_replacement_callout(s)}{_felt_interlayment_callout(s)}{_eave_iws_callout(s)}"
            + ("<p class='note'>No repair work is selected, so no required item is listed.</p>"      # FRAME IMPFIX11
               if s.get("no_selected_work") and not lines else
               "<p class='note'>No required item is listed in this scope.</p>" if not lines else
               "<table class='data'><thead><tr><th>Required item</th><th>Qty</th><th>Unit</th></tr></thead>"
               f"<tbody>{lines}</tbody></table>") +
            f"{_excluded_facet_callout(s)}{_field_repair_callout(s)}{_wall_run_callout(s)}{_parapet_callout(s)}"
            f"{_layer_stack_callout(s)}"                                                # FRAME MB-01b Q5-LAYERS r1
            f"{_low_slope_callout(s)}"                                                  # FRAME MB-01c / Q8-A r1
            + (f"<p class='note'>Authorities: {', '.join(e(c) for c in s.get('citations', []))}</p>"
               if s.get("citations") and (any(g.get("lines") for g in by_struct) if by_struct else lines) else ""))    # FRAME IMPFIX12 / 13: they support listed items; with none there is nothing to support


_LSC_STATUS_WORDS = {"BILLED": "billed", "RETAINED": "retained (no line)", "IDENTITY_ONLY": "recorded as identity only (no work)",
                     "PENDING": "awaiting confirmation", "HELD": "held", "UNSUPPORTED": "not supported", "STALE": "changed since "
                     "confirmation"}
_LSC_OP_WORDS = {"RETAIN": "retain", "D_AND_R": "detach and reset", "R_AND_R": "remove and replace", "INSTALL": "install"}


def _low_slope_callout(s):
    """FRAME MB-01c / Q8-A r1: the shared low-slope components block — per structure, in object order, in the engine's own words
    (kind, markers and facets, part operations and inclusions, lines, the identity lines they replaced, facts, holds). Internal
    factual output only; no price, code or carrier readiness. Empty for every claim without a shared low-slope object."""
    rows = [r for r in (s.get("low_slope_components") or []) if isinstance(r, dict)]
    if not rows:
        return ""
    out = []
    sids = []
    for r in rows:
        if str(r.get("structure_id") or "") not in sids:
            sids.append(str(r.get("structure_id") or ""))
    for sid in sids:
        items = []
        for r in (x for x in rows if str(x.get("structure_id") or "") == sid):
            try:
                hosts = ", ".join(f"{h['marker_id']}" + (" (no longer exists)" if h.get("missing") else f" on {h['host_face_id']}")
                                  for h in r["hosts"]) or "none"
                ops = "; ".join(f"{k.lower()}: {_LSC_OP_WORDS.get(v, v)}" for k, v in (r.get("operations") or {}).items()
                                if v is not None) or "none"
                incs = "; ".join(f"{k.lower()}: {v.lower()}" for k, v in (r.get("inclusions") or {}).items() if v is not None)
                lines = "; ".join(f"{ln['item']} — {ln['qty']:g} {ln['unit']}" for ln in r.get("lines") or []) or "no line"
                sup = "; ".join(f"{x['item']} ({x['marker_id']})" for x in r.get("superseded") or [])
                holds = "; ".join(f"{h['code']}" for h in r.get("holds") or [])
                facts = " ".join(str(w) for w in r.get("facts_words") or [])
                words = (f"<li><strong>{e(r['kind'].replace('_', ' ').lower())} {e(r['object_id'])}</strong> — "
                         f"{e(_LSC_STATUS_WORDS[r['status']])}. Markers: {e(hosts)}; facets: {e(', '.join(r.get('facets') or []))}. "
                         f"Operations: {e(ops)}{('; inclusions: ' + e(incs)) if incs else ''}. Lines: {e(lines)}."
                         f"{(' Replaces the marker line(s): ' + e(sup) + '.') if sup else ''}"
                         f"{(' ' + e(facts)) if facts else ''}{(' Holds: ' + e(holds) + '.') if holds else ''}</li>")
            except (KeyError, TypeError, ValueError) as exc:
                raise UnrecognisedComparisonState(f"A shared low-slope object does not carry the facts this report states ({exc}); "
                                                  f"no report is produced.")
            items.append(words)
        head = f"<p><strong>{e(sid)}</strong></p>" if sid and _name_buildings(s, rows) else ""
        out.append(f"{head}<ul>{''.join(items)}</ul>")
    if any(r.get("kind") in ("SCUPPER", "CURB") for r in rows):       # FRAME MB-01c / Q8-B r1: the header states each kind's words
        return ("<div class='callout'><p><strong>Shared low-slope components (estimator-confirmed objects; internal factual output):"
                "</strong> each drain, pitch pocket, custom pan, scupper or curb is billed from the estimator's confirmed answers. A "
                "drain, pitch pocket or scupper adds no membrane: the membrane at it is already-scoped work (the marker's repair "
                "patch, the facet replacement, or for a scupper the released patch, wall run or edge run verified against its "
                "flange). A curb lists its own physical items in their own units: its disturbed base and cap flashing plies at the "
                "full resulting curb height plus each confirmed roof lap, any wood nailers raising it to its required minimum (4 in "
                "for a skylight curb, 8 in for any other curb, or a higher minimum the estimator set; a FRAME estimating requirement, "
                "not a code-compliance statement; a mixed family uses 2× courses first and at most one 1× course, each size its own "
                "item), its cant and any skylight on it. A deteriorated existing site-built wooden curb is rebuilt from its measured "
                "lumber — the old stock removed by size, a new on-edge frame and any flat finishing courses, like-for-like lumber of "
                "one size paired as remove and replace — never as a generic curb item. Each curb states its own required minimum, "
                "its actual resulting height and any shortfall below the minimum. No price, estimating code or carrier readiness is "
                "stated.</p>" + "".join(out) + "</div>")
    return ("<div class='callout'><p><strong>Shared low-slope components (estimator-confirmed objects; internal factual output):"
            "</strong> each drain, pitch pocket or custom pan is billed per piece and operation from the estimator's confirmed "
            "answers; the membrane at the object is the marker's own repair patch or the facet replacement. No price, estimating "
            "code or carrier readiness is stated.</p>" + "".join(out) + "</div>")


def _excluded_facet_callout(s):
    """FRAME v106.1 — SAY WHAT THIS SCOPE DOES NOT COVER, AND HOW MUCH.

    A facet carrying another roof system is excluded from the material list, which SUBTRACTS area the
    reader would otherwise expect. This file's neighbour in module2_assembly states the rule: an
    over-scope is visible and correctable; an under-scope is not. So the subtraction is printed, with the
    facet, the edge that reached it and the area withheld (Killarney F36: 5.6112 SF across L24 and L34).

    Carrier-facing wording: it states a fact about the ROOF, not about the tool's uncertainty. Empty for
    every claim that excludes nothing, so those reports render byte-identically.
    """
    rows = s.get("system_boundary_disclosures") or []
    if not rows:
        return ""
    items = "".join(
        f"<li>{e(_facet_label(d))} &mdash; <strong>{e(d.get('dropped_SF'))} SF</strong> of tie-in area at "
        f"{e(d.get('edge_id'))}, not included.</li>"
        for d in rows)
    total = sum(float(d.get("dropped_SF") or 0.0) for d in rows)
    return (f"<div class='callout'><p><strong>Not included in this scope:</strong> the following "
            f"{'facet carries' if len(rows) == 1 else 'facets carry'} a different roof system and "
            f"{'is' if len(rows) == 1 else 'are'} scoped separately.</p>"
            f"<ul>{items}</ul>"
            f"<p class='note'>Total area excluded: {total:.4f} SF. The transition flashing along the shared "
            f"edge IS included above &mdash; it is installed by the trade replacing the scoped slope.</p></div>")


def _facet_label(d):
    """'Facet AP (F36)' when the designator is known, else 'Facet F36'."""
    des, fid = (d.get("designator") or "").strip(), str(d.get("face_id") or "")
    return f"Facet {des} ({fid})" if des else f"Facet {fid}"


def _eave_iws_callout(s):
    """v71 DEFECT 3: state the eave ice & water coverage, cite the basis, and state the layer count as
    a CONSEQUENCE of the run geometry. This report is carrier-facing: it never narrates the tool's own
    uncertainty (a defaulted soffit reads like any other derived figure; the warning is on page 2)."""
    records = s.get("eave_iws") or []
    out = []
    for m in [records] if isinstance(records, dict) else records:               # FRAME IMPFIX29: each building's own; no figure adds buildings
        layers = m.get("layers") or 1
        layer_txt = f"{layers} layer" + ("s" if layers != 1 else "")
        of = f" &mdash; {e(m['building'])}" if m.get("building") else ""
        out.append(f"<div class='callout'><p><strong>Eave ice &amp; water barrier{of}:</strong> "
                   f"{e(m.get('coverage_SF'))} SF &mdash; {e(m.get('citation'))}.</p>"
                   f"<p class='note'>Coverage runs from the eave edge to 24&quot; inside the exterior wall; "
                   f"that run takes {e(layer_txt)} of 36&quot; membrane.</p></div>")
    return "".join(out)

def sec4_diagram(s):
    """The roof picture. When a diagram SVG is supplied it is embedded as-is; otherwise the original
    stub renders, so every existing caller and test still works.

    The SVG is generated (report_diagram_svg) from the SAME diagram data the totals come from — the
    picture is never re-derived or re-scaled independently of the math it illustrates. The caption
    (affected SF, authoritative percentage, disclaimer) is unchanged.
    """
    pct_map = s.get("authoritative_pct") or {}
    pct = ", ".join(f"{e(k)}: {e(v)}" for k, v in pct_map.items())
    sf = ", ".join(f"{e(k)}: {e(v)} SF" for k, v in (s.get("affected_SF") or {}).items())
    legend = ("<div class='legend'>"
              + ("<span><i class='sw sw-replaced'></i> Full slope replacement</span>" if s.get("has_replacement") else "")
              + "<span><i class='sw sw-affected'></i> Affected repair area</span>"
              "<span><i class='sw sw-valley'></i> Valley / repair feature</span>"
              "<span><i class='sw sw-transition'></i> Pitch transition</span>"
              "<span><i class='sw sw-field'></i> Unaffected field</span></div>")
    # FRAME IMPFIX30 (Owner v2.540): with several measured buildings the figures say what they are. Same figures, same drawing.
    whole = bool(s.get("whole_claim_geometry"))
    area_label, pct_label = (("Whole-claim affected area (roof geometry)", "Whole-claim percentage (roof geometry)") if whole
                             else ("Affected area", "Authoritative percentage"))
    svg = s.get("diagram_svg")
    body = (f"<div class='diagram-full has-svg'>{svg}</div>" if svg
            else "<div class='diagram-full'>[ Full-page roof diagram &mdash; static view ]</div>")
    return ("Affected area diagram",
            f"{body}{legend}"
            # No placeholder token may reach a live report: when the percentage is unavailable the
            # phrase is OMITTED entirely rather than printing something like DIAGRAM_PENDING_PAGE2.
            + (f"<p><strong>{area_label}:</strong> {sf} &nbsp;|&nbsp; "
               f"<strong>{pct_label}:</strong> {pct}</p>" if pct
               else f"<p><strong>{area_label}:</strong> {sf}</p>")
            + (("<p class='note'>The affected area is a geometry total over the selected work on every measured building."
                + (" The percentage is that area over the roof area of all measured buildings, net of penetrations." if pct else "")
                + " This is not one building's quantity and does not say that a building is replaced. Work quantities are stated for their own "
                "building.</p>") if whole else "")
            + (("<p class='note'>The affected area and percentage above exclude the field-repair layers, which are "
                "listed by layer in the field-repairs section with their own square-foot figures and drawn here as "
                "outlines.</p>") if s.get("field_repairs_excluded_from_area")
               and not s.get("splice_layers_excluded_from_area")
               and not s.get("convex_layers_excluded_from_area") else "")   # FRAME MB-01b R4b r1 (DQA-02); R3b r1
            + _convex_area_note(s)                                           # FRAME MB-01b R3b r1 ("" without)
            + ((("<p class='note'>The affected area and percentage above exclude the field-repair layers, listed by layer "
                 "in the field-repairs section and drawn here as outlines, and the pitch-break splice layers, listed in the "
                 "pitch-break splice section with their own square-foot figures and not pictured on this diagram.</p>")
                if s.get("field_repair_layers_present") else
                ("<p class='note'>The affected area and percentage above exclude the pitch-break splice layers, which are "
                 "listed in the pitch-break splice section with their own square-foot figures and are not pictured on this "
                 "diagram.</p>")) if s.get("splice_layers_excluded_from_area") else "")   # FRAME MB-01b R3a-OS r1
            + f"<p class='note'>{e(DIAGRAM_DISCLAIMER)}</p>")

def _convex_area_note(s):
    """FRAME MB-01b R3b r1: the §4 note when the scope carries convex overlap layers (with any field-repair or splice layers it
    also carries). Empty otherwise, so every other report's §4 is byte-identical."""
    if not s.get("convex_layers_excluded_from_area"):
        return ""
    kinds = []
    if s.get("field_repair_layers_present"):
        kinds.append("the field-repair layers, listed by layer in the field-repairs section and drawn here as outlines")
    if s.get("splice_layers_present"):
        kinds.append("the pitch-break splice layers, listed in the pitch-break splice section and not pictured on this "
                     "diagram")
    kinds.append("the convex pitch-break overlap layers, listed in the convex overlap section with their own square-foot "
                 "figures and not pictured on this diagram")
    return ("<p class='note'>The affected area and percentage above exclude " + ", and ".join(kinds) + ".</p>")


def _mixed_scope_note(ms):
    """FRAME v99, Joseph's wording (approved 2026-10-30). On a mixed claim the field covering's row states the
    TOTAL disturbed area in squares (Formula Spec §2.4.2), which no single scope line carries; say what it is
    and that it restates the line items rather than adding to them. Facts only — no conclusion. Every
    quantity comes from the row (comparison_caller._surface_mixed_scope); none is written here."""
    items = " and ".join(f"{e(repr(float(q)))} {e(u)}" for q, u in ms.get("line_items") or [])
    # DISPLAYED REPAIR = shown total - shown replacement (QA v99 Q4, option b). Deliberate — do not "fix" it back
    # to _qty(repair_quantity): this sentence presents the repair as a REMAINDER within a decomposition, so the
    # three printed figures must add up (2.82 = 2.58 + 0.24, never + 0.23). The total and the replacement are
    # each still rounded ONCE from their own source, exactly as _qty prints every §5 quantity; only this addend
    # is derived, and it sits at most 0.01 from its own 2-dp rounding. The row's repair_quantity is unchanged.
    shown_total = float(f"{float(ms.get('comparison_quantity')):.2f}")
    shown_repl = float(f"{float(ms.get('replacement_quantity')):.2f}")
    shown_repair = round(shown_total - shown_repl, 2)
    return (f"Mixed scope &mdash; the required {_qty(shown_total, 'SQ')} is the total disturbed "
            f"area ({_qty(shown_repl, 'SQ')} slope replacement + "
            f"{_qty(shown_repair, 'SQ')} slope repair), stated in squares to compare against a "
            f"carrier estimate written in squares. The scope's own line items for this material are {items}; "
            f"the area figure restates those, it does not add to them.")


# FRAME AP-03 r1 (M4, Owner decision D-AP03-1) — the "Why it is in a proper repair" cell of an item the estimator named
# (an OTHER item). The engine's citation for such a line stays exactly "user-defined": module3_keying reads that string to
# keep a user's own label its own row (rule 4), so it is never changed upstream. Only the words PRINTED in this cell are
# the Owner's. Any other citation is printed exactly as before.
USER_DEFINED_CITATION = "user-defined"
USER_DEFINED_REASON_TEXT = "Existing component identified by estimator"


def _cite(r):
    """The authority cell — what puts this item in a proper repair."""
    c = r.get("citation")
    if c == USER_DEFINED_CITATION:                                   # FRAME AP-03 r1 (M4): display only
        return e(USER_DEFINED_REASON_TEXT)
    return e(c) if c else "&mdash;"


def _qty(value, unit):
    """A quantity, never the word 'required'. The number IS the argument."""
    if value is None or value == "":
        return "&mdash;"
    try:
        return f"{float(value):,.2f} {e(unit or '')}".strip()
    except (TypeError, ValueError):
        return f"{e(value)} {e(unit or '')}".strip()


def _pair_note(r):
    """r1d (QA-AP04b-r1c-L1; U1-07/08): the carrier wrote a separate removal line for this item. Says only what the lines
    show — never that a Remove and an Install were read as Detach & Reset (the engine reads every Remove pairing that
    way, Remove + Replace included; a removal alone is no pair since FRAME IMPFIX19). Plain text; escaped by the caller."""
    cl = (r.get("pipe_jack_size") or {}).get("carrier_lines") or []
    if cl and all(c.get("op") == "REMOVE" for c in cl):
        return ("Only a removal line is listed for this item; no replacement or installation line is listed.")     # FRAME IMPFIX21
    return ("A separate removal line is listed for this item. The carrier quantity shown is not "
            "the sum of the removal line and any other line for this item.")


def _sec5_closing_note(s):
    """r1d (QA-AP04b-r1c-L1; L1-01/02/05): the §5 closing note, ONE wording for the single- and multi-building report.
    The carrier items that were not matched to any scope item are mentioned only when there are some — no
    unconditional reviewer instruction is printed."""
    try:
        n = int(s.get("unmapped_count") or 0)
    except (TypeError, ValueError):
        n = 0
    more = ""
    if n > 0:
        more = (f" The carrier lines reviewed also include {n} item{'s' if n != 1 else ''} that {'are' if n != 1 else 'is'} "
                f"not matched to an item in this repair scope; {'they are' if n != 1 else 'it is'} not compared in this "
                f"table.")
    # FRAME IMPFIX10: the pointer to section 2 only when section 2 lists an item in agreement (the same rows, by the same rule)
    agreed = any(r.get("state") == "MATCHED" and r.get("work_compared") is not False
                 for g in [s.get("gap") or [], *((b.get("gap") or []) for b in (s.get("structure_gaps") or []))] for r in g)
    text = ("Items in agreement appear in the carrier estimate summary." if agreed else "") + more
    return f"<p class='note'>{text.strip()}</p>" if text else ""


_ENTERED_SIDE_WORD = {"REMOVE": "Remove", "INSTALL_ONLY": "Install"}


def _entry_basis(x):
    """FRAME IMPFIX22: after an entered line's activity, how it is known when the estimate does not state it. "" for a stated one, for a line without the
    record, and where no activity is named. Plain text."""
    return ACTIVITY_NOTES.get(x.get("basis"), "") if x.get("op") not in (None, "", "UNKNOWN_OP") else ""


def _basis(r, op):
    return (r.get("activity_basis") or {}).get(op)


def _covering_basis(fw):
    """FRAME IMPFIX22: the same, for a row read from its own lines (field_work)."""
    known = {"STATED" if x.get("stated") else {"USER": "CHOSEN", "ENTERED": "ENTERED"}.get(x.get("evidence"), "LISTED")
             for x in fw.get("lines") or () if not x.get("separate")}
    return known.pop() if len(known) == 1 else "LISTED"


def _record_note(r):
    """FRAME IMPFIX22: a corrected quantity of an ordinary row beside the estimate's, said only where the row would otherwise mislead. Escaped."""
    fixed = [x for x in r.get("entered_lines") or () if x.get("corrected")] if not r.get("activity_totals") else []
    return ("Of the carrier quantity, " + "; ".join(f"{_qty(x.get('qty'), x.get('unit'))} was {_corrected_words(x)}" for x in fixed) + ".") if fixed else ""


def _entered_word(x, row_cat):
    """FRAME MB-01d INT3: one source line as entered - quantity in its own unit, its own operation (a Remove / Install side by
    that word), and its category when it is not the row's own (a ridge or hip line on the combined cap row). Escaped."""
    op = x.get("op")
    word = _ENTERED_SIDE_WORD.get(op) if x.get("pair_side") else None
    word = word or _op_word(op)
    pre = (f"{e(cname(x['category_id']))} " if x.get("category_id") and x.get("category_id") != row_cat else "")
    out = pre + f"{_qty(x.get('qty'), x.get('unit'))} {e(word)}{_entry_basis(x)}"
    if x.get("source_sides"):                     # FRAME MB-01d INT4: a line's own source sides, as entered (evidence only)
        out += (" (source sides as entered: "
                + ", ".join(f"{e(_SOURCE_SIDE_WORD.get(str(s.get('side')), str(s.get('side')).capitalize()))} "
                            f"{_qty(s.get('qty'), x.get('unit'))}" for s in x["source_sides"]) + ")")
    return out


_SOURCE_SIDE_WORD = {"REMOVE": "Remove", "INSTALL": "Install", "RR": "Remove & Replace", "REPLACE": "Replace",
                     "MATERIAL": "Material", "MANUAL": "manual entry", "DISPOSE": "Disposal"}


def _entered_groups(el, row_cat, inferred):
    """FRAME MB-01d INT4: the carrier cell's lines as entered, each with its category, unit and activity: unconfirmed Remove /
    Install sides, Remove / Install sides read as one Detach & Reset under the established pairing rule (counted once), and
    explicit lines. Lines of different activities are never added together."""
    unc = [x for x in el if x.get("pair_side") and (x.get("unconfirmed") or (inferred and not any(y.get("unconfirmed") for y in el)))]
    est = [x for x in el if x.get("pair_side") and x not in unc]
    expl = [x for x in el if not x.get("pair_side")]
    unc.sort(key=lambda x: (str(x.get("category_id")), 0 if x.get("op") == "REMOVE" else 1))
    est.sort(key=lambda x: (str(x.get("category_id")), 0 if x.get("op") == "REMOVE" else 1))
    parts = []
    if unc:
        parts.append(" &middot; ".join(_entered_word(x, row_cat) for x in unc)
                     + " (Remove / Install as entered; combined operation not confirmed)")
    if est:
        parts.append(" &middot; ".join(_entered_word(x, row_cat) for x in est)
                     + " (Remove / Install read as one Detach & Reset under the established pairing rule)")
    if expl:
        parts.append(" &middot; ".join(_entered_word(x, row_cat) for x in expl) + (" (explicit)" if (unc or est) and all(x.get("basis") in (None, "STATED") for x in expl) else ""))
    return " &middot; ".join(parts), unc, est, expl


def _entered_suffix(r):
    """FRAME MB-01d INT3: on a row the comparison read as ONE carrier operation, the lines exactly as entered (both sides of an
    established Remove + Install pair, a removal read with its replacement), so the reading never hides an input."""
    el = list(r.get("entered_lines") or [])
    if not el:
        return ""
    kinds = {(x.get("op"), x.get("unit"), bool(x.get("pair_side")), x.get("category_id")) for x in el}
    other_cat = any(x.get("category_id") and x.get("category_id") != r["category_id"] for x in el)
    if len(kinds) < 2 and not other_cat and not any(x.get("source_sides") for x in el):
        return ""                                   # FRAME MB-01d INT4: one plain line, nothing more to show
    return " (as entered: " + " &middot; ".join(_entered_word(x, r["category_id"]) for x in el) + ")"


_ACTIVITY_WORD = {"REMOVAL": "removal", "REPLACEMENT": "replacement", "INSTALLATION": "installation labor",
                  "MATERIAL_ONLY": "material only", "DETACH_RESET": "Detach & Reset", "TEAR_OFF": "tear-off"}


def _activity_cell(r):
    """FRAME OPFIX1: every recorded source activity with its own quantity and unit; one that is not established says so. Escaped."""
    return " &middot; ".join(
        f"{_qty(x.get('qty'), x.get('unit'))} "
        + (e(OP_LABEL.get(x.get("op"), str(x.get("op")))) if x.get("counted") else "(activity not established)")
        for x in r["activity_totals"].get("sources") or ())


def _activity_words(x):
    """OPJOIN1: one record's quantity, unit and activity. Plain text; escaped by the caller."""
    op = x.get("op")
    return f"{_qu(x.get('qty'), x.get('unit'))} " + (
        "(activity not established)" if op in (None, "", "UNKNOWN_OP") else OP_LABEL.get(op, str(op)))


def _activity_note(r):
    """FRAME OPFIX1: the activity totals manual_carrier_entry computed, printed as given with the quantities each came from. This
    adds, nets and decides nothing. Plain text; escaped by the caller."""
    at = r["activity_totals"]
    src, tot = list(at.get("sources") or ()), list(at.get("totals") or ())
    counted = [x for x in src if x.get("counted")]
    unk = [x for x in src if not x.get("counted")]
    side = any(x.get("basis") == "SIDE" for x in counted)   # OPJOIN1: a recorded side is a contribution, never a confirmed total
    out = []
    if tot:
        out.append(("Known carrier activity for this item (incomplete, not a final total): " if unk or side
                    else "Carrier activity recorded for this item: ") + "; ".join(
            f"{_qu(t['qty'], t['unit'])} {_ACTIVITY_WORD[t['activity']]}"
            + (f" ({' + '.join(_qu(q, t['unit']) for q in t['from'])})" if len(t["from"]) > 1 else "") for t in tot) + ".")
    if any(x.get("op") == "R_AND_R" for x in counted):
        out.append("A Remove & Replace quantity counts once as removal and once as replacement.")
    if any(x.get("op") == "INSTALL_ONLY" for x in counted):
        out.append("Installation labor adds no removal and no new material.")
        if any(x.get("op") == "REMOVE" for x in counted):
            out.append("Whether the removal and the installation are the same work is not established.")
    if tot and len(src) > 1:
        out.append("Only recorded quantities in the same unit are added; a combined reading of them is not counted again.")
    if unk:
        why = [("the wording does not state one clearly", [x for x in unk if x.get("basis") in ("BARE", "UNCLEAR")]),
               ("the record does not show its source", [x for x in unk if x.get("basis") not in ("BARE", "UNCLEAR")])]
        out.append("The activity is not established for " + "; or for ".join(
            f"{', '.join(_qu(x['qty'], x['unit']) for x in xs)} ({w})" for w, xs in why if xs) + ". It is in no total.")
    folded = [x for x in src if isinstance(x.get("side"), dict)]
    if folded:
        out.append("Recorded sides of an earlier saved entry: " + "; ".join(
            f"{_side_code_word(x['side'].get('code'))} {_qu(x['side'].get('qty'), x['unit'])}" for x in folded)
            + ". Side names are mapped activity codes; they do not show the estimate's wording.")
    for x in src:
        if isinstance(x.get("read"), dict):              # OPJOIN1: both amounts of a changed entry stay visible
            out.append(f"An entry was changed on review: earlier recorded as {_activity_words(x['read'])}, now {_activity_words(x)}.")
    usr = [x for x in counted if x.get("basis") in ("USER", "TYPED")]
    if usr:
        out.append(f"The activity or quantity for {', '.join(_qu(x['qty'], x['unit']) for x in usr)} was entered or changed on "
                   f"review; it is not quoted from the estimate.")
    return " ".join(out)


def _exclusion_words(xl, row_cat):
    """FRAME MB-01d INT3: each explicit exclusion on its own: what it lists, the carrier's own wording and reason when entered,
    and - never its text - that a user note exists. Nothing is invented; with nothing entered, that is said plainly."""
    parts = []
    for x in xl or ():
        pre = (f"{e(cname(x['category_id']))} " if x.get("category_id") and x.get("category_id") != row_cat else "")
        what = pre + _qty(x.get("qty"), x.get("unit"))
        if x.get("op") and x.get("op") != "UNKNOWN_OP":
            what += f" {e(OP_LABEL.get(x.get('op'), str(x.get('op')).replace('_', ' ').capitalize()))}"
        bits = []
        if x.get("source_text"):
            bits.append("carrier language: &ldquo;" + e(x["source_text"]) + "&rdquo;")
        if x.get("reason"):
            bits.append(f"reason recorded: {e(x['reason'])}")
        if not bits:
            bits.append("carrier wording and reason not recorded")
        if x.get("user_note"):
            bits.append("a user note was entered with this row; it is not carrier wording and is not reproduced here")
        parts.append(what + " (" + "; ".join(bits) + ")")
    return "; ".join(parts)


_CX_MISSING = ("MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED")
_CX_LIMIT = ("This comparison does not keep a size for excluded pipe-jack lines, so the exclusion is not assigned to a size "
             "row or to a particular required pipe jack")


def _category_exclusion_plan(gap):
    """FRAME MB-01d INT5 (N03): for one table, the row a pipe-jack exclusion shared by its size rows is stated on, and the
    requirement rows it bears on - the rows with no confirmed carrier line. Taken from the table itself, so neither the order of
    entry nor which size is approved changes the wording; an approved comparison row never carries it unless no requirement
    row is affected (then it is stated once, beside the comparison, and counted toward no row)."""
    cx = [r for r in gap if r.get("category_exclusions")]
    aff = [r for r in cx if r["state"] in _CX_MISSING]
    return {"anchor": (aff or cx or [None])[0], "affected": aff}


def _category_exclusion_note(r, plan):
    """FRAME MB-01d INT5 (N03; INT4 X11 / W08): the exclusion's words once, at the pipe-jack level; the count is the table's
    requirement rows with no confirmed carrier line - the heading's count; the comparison's limit on size stated, never that
    the user gave no size; never counted as absent, approved or short."""
    anchor, aff = plan["anchor"], plan["affected"]
    missing = r["state"] in _CX_MISSING
    if r is not anchor:
        if not missing:
            return ""                               # an approved comparison: the exclusion is not applied to its size
        return (f"The carrier's pipe-jack exclusion line, stated once on the {e(anchor.get('label') or cname(anchor['category_id']))} "
                f"row, also bears on this requirement row, which has no confirmed carrier line; it is not counted as absent "
                f"or short.")
    xl = r.get("category_exclusions") or []
    words = _exclusion_words(xl, r["category_id"])
    lw = f"line{'s' if len(xl) != 1 else ''}"
    if missing:
        n = len(aff)
        return (f"Carrier estimate marks excluded &mdash; the carrier lists a pipe-jack exclusion {lw}: " + words + ". "
                + _CX_LIMIT + f". It is stated once here and bears on the {n} pipe-jack requirement row"
                + ("s" if n != 1 else "") + " with no confirmed carrier line; it is not counted as absent or short.")
    return (f"The carrier estimate also lists a pipe-jack exclusion {lw}: " + words + ". " + _CX_LIMIT
            + "; it is not counted toward this or any other pipe-jack row, as listed work or as absent.")


# FRAME IMPFIX9: why an item is held. Fixed text about how the lines were read, never about what the carrier decided.
_HOLD_WORDS = {
    "REPEATED": "a carrier line with the same number and wording appears more than once, and it is not settled whether that is one line",
    "CONTINUED": "a carrier line continues over a break, and it is not settled whether its quantities are one or two",
    "SAMPLE_PAGE": "a carrier line is on a page that also has sample wording, and it is not settled whether it belongs to the estimate",
    "NOT_IN_SAVED_LIST": "a carrier line was not in the earlier saved list and is not yet confirmed",
    "NOT_IN_READING": "a saved carrier line could not be matched to the estimate as read",
    "PAIR_ACROSS_SECTIONS": "a removal and a replacement were read together although they come from different sections",
    "CHOICE_TO_CHECK": "an earlier choice about a carrier line has to be checked, because the estimate now reads differently there",
    "REMOVAL_BESIDE_RR": "a separate removal line stands beside a line that already includes removal, and one figure would not show both",
    "REMOVAL_UNPAIRED": "the removal and replacement lines do not form one clear pair",
    "UNLIKE_METALS": "the carrier lines name different metals",
    "METAL_NOT_ESTABLISHED": "some of the carrier lines name a metal and others do not",
    "SPECIAL_METAL": "the carrier line names a metal that this requirement does not name",
    "JOINED_CORRECTED": "an earlier saved row joins a removal and another line, and its one corrected quantity cannot be given to either line",  # IMPFIX17
    "REUSE_REVIEW": "removal and installation are on separate lines, and it is not settled whether the existing component is reused",   # IMPFIX16
}


def _held_words(r):
    return "; ".join(_HOLD_WORDS.get(x, "a carrier line for this item is not settled") for x in (r.get("hold_reasons") or ()))


def _held_evidence_note(s, alone=False):
    """FRAME IMPFIX12: the held carrier lines of this scope, each once, required or not. They support no count and no finding. "" without one.
    FRAME IMPFIX13: a confirmed building is stated apart from what is undecided. alone = no building is compared below this note."""
    def where(x):
        if x.get("building_confirmed") is False:
            return " Building: not confirmed."
        return (f" Building: {e(x['building'])}, confirmed. Only whether and how this line counts is undecided."
                if x.get("building_confirmed") and x.get("building") else "")
    held = [x for x in (s.get("held_evidence") or []) if isinstance(x, dict)]
    if not held:
        return ""
    n = len(held)
    items = "".join(f"<li>{e('Line not matched to an item' if x.get('category_id') == 'UNMAPPED' else cname(x.get('category_id')))}: "
                    f"{_held_lines({'hold_lines': [x]})}. Held because {e(_held_words({'hold_reasons': [x.get('reason')]}))}.{where(x)}</li>" for x in held)
    same = "" if not any(x.get("building_confirmed") is False for x in held) else (
        " No building is assumed for a line whose building is not confirmed." if alone else
        " A line whose building is not confirmed may be named under more than one building. It is the same line each time, not a separate "
        "quantity for each.")
    # FRAME IMPFIX23: these lines are held themselves. An item can also be held because of how its settled lines combine; that is another count.
    rows = [r for g in [s.get("gap") or [], *((b.get("gap") or []) for b in (s.get("structure_gaps") or []))] for r in g]
    if not alone and any(set(r.get("hold_reasons") or ()) - {x.get("reason") for x in held} for r in rows):
        same += (" Other carrier lines can also be left uncompared because their item needs review. They are listed with that item and are not counted "
                 "here.")
    if not alone and any(x.get("held") for r in rows for x in r.get("hold_lines") or ()):
        same += " A line named here and again with its item below is one line, counted once."
    return (f"<div data-held-evidence='{n}'><p class='note'>{n} carrier line{'s are' if n != 1 else ' is'} held for a decision. "
            f"{'They are' if n != 1 else 'It is'} not compared, and nothing is concluded from {'them' if n != 1 else 'it'}.{same}</p>"
            f"<ul>{items}</ul></div>")


_EVIDENCE_WORDS = {                                  # FRAME IMPFIX14 / IMPFIX15: how the activity shown is known; stated wording needs none
    "SUGGESTED": "the wording names only the material",
    "UNCLEAR": "the wording does not state one activity clearly",
    "USER": "activity chosen on review",
    "DIFFERS": "the activity recorded differs from the wording, and who set it is not recorded",
    "NOT_RECORDED": "how its activity is known is not recorded",
    "COMBINED": "several estimate lines were read as one row",
}
_REMOVAL_OPEN_WORDS = {
    "LINE_HELD": "a removal line is still held for a decision",
    "ACTIVITY": "the activity of a removal line is not settled",
    "COVERING": "the wording of a removal line does not name this roof covering alone",
    "UNIT": "a removal line is in a different unit",
}
_FIELD_WORK_ROWS = ("BOTH_COMPARED", "REMOVAL_LISTED", "REMOVAL_ALONE", "WORK_LISTED", "REMOVAL_QUALIFIED", "NO_REMOVAL", "REMOVAL_OPEN", "ACTIVITY_OPEN")


def _corrected_words(x):
    """FRAME IMPFIX21: a quantity or unit changed on review is never given as the estimate's; what the estimate gives stands beside it. Escaped."""
    was = " and ".join(_qty(y.get("qty"), y.get("unit")) for y in x.get("corrected") or ())
    return f"corrected on review from {was} in the estimate" if was else ""


def _removal_said(xs):
    """FRAME IMPFIX21: "the estimate lists removal" only where the estimate's own wording states it on every one of these lines; an entry or a
    choice made on review is a listed line, not the estimate's statement."""
    return "The estimate lists removal" if xs and all(x.get("stated") for x in xs) else "Removal is listed"


def _work_lines(xs):
    """FRAME IMPFIX14 / IMPFIX15: carrier lines as entered, each once with its own quantity. An activity that is not established is not named.
    Escaped."""
    def one(x):
        known = x.get("evidence") in ("EXPLICIT", "USER", "ENTERED")
        out = f"{_qty(x.get('qty'), x.get('unit'))} " + (e(str(OP_LABEL.get(x.get("op"), x.get("op")))) if known else "with its activity not confirmed")
        bits = ([f"line {e(x['line'])}"] if x.get("line") else []) + ([_EVIDENCE_WORDS[x["evidence"]]] if x.get("evidence") in _EVIDENCE_WORDS else [])
        if x.get("entered"):                                   # FRAME IMPFIX20: the user's line, never the estimate's wording
            bits.append("entered during review")
        if x.get("corrected"):
            bits.append(_corrected_words(x))
        if x.get("sides"):
            bits.append("recorded sides: " + ", ".join(
                f"{ {'REMOVE': 'Remove', 'INSTALL': 'Install'}.get(str(s.get('side')).upper(), 'other line') } {_qty(s.get('qty'), x.get('unit'))}" for s in x["sides"]))
        if x.get("held"):
            bits.append("held for a decision" + ("; its building is not confirmed" if x.get("building_confirmed") is False else ""))
        return out + (f" ({'; '.join(bits)})" if bits else "")
    return "; ".join(one(x) for x in xs or ())


def _open_words(fw):
    codes = {k for x in fw.get("lines") or () if x.get("separate") for k in x.get("open") or ()}
    return "; ".join(_REMOVAL_OPEN_WORDS[k] for k in _REMOVAL_OPEN_WORDS if k in codes)


def _side_result(t, need, unit):
    """One activity's total beside the required quantity, in words. The figures are the comparison's own."""
    d = t.get("difference")
    if t.get("state") == "QUANTITY_DIFFERENCE" and d is not None:
        return f"{_qty(abs(_as_float(d)), unit)} {'less' if _as_float(d) > 0 else 'more'} than required"
    if t.get("state") == "MATCHED":
        return "same as required" if _as_float(t.get("quantity")) == _as_float(need) else "within the comparison tolerance"
    return "not compared"


def _beside_words(fw):
    """What is said of the removal lines beside any row: another covering's tear-off, and one held line met under two buildings."""
    out = ""
    if fw.get("other_covering"):
        out += ((" The estimate also lists removal of another roof covering" if all(x.get("stated") for x in fw["other_covering"]) else        # FRAME IMPFIX21
                 " Removal of another roof covering is also listed") + f": {_work_lines(fw['other_covering'])}. It is not counted as removal of "
                f"this roof covering.")
    if any(x.get("held") and x.get("building_confirmed") is False for x in [*(fw.get("lines") or ()), *(fw.get("other_covering") or ())]):
        out += " A held line here has no confirmed building. If it is named under another building, it is the same line."
    return out


def _field_work_row(r, platform):
    """FRAME IMPFIX15 (Owner decision 6A): (carrier cell, difference cell, note) of an item whose removal and replacement are read from
    the building's own lines. Removal and replacement stay two figures, never one roof area. It says what the lines give and what
    is not settled; it reads nothing about haul-off or disposal. Escaped."""
    fw, need, unit = r["field_work"], r.get("required_quantity"), r.get("required_unit")
    new, gone, why = fw.get("replacement") or {}, fw.get("removal") or {}, _open_words(fw)
    lines = f"The carrier lines for this item: {_work_lines(fw.get('lines'))}."
    apart = " Removal and replacement are two activities of the same work; their quantities are not added together."
    parts = lambda t: f"{_qty(t.get('quantity'), unit)}" + (
        " (" + " + ".join(f"{_as_float(q):,.2f}" for q in t["from"]) + ")" if len(t.get("from") or ()) > 1 else "")
    said = lambda name, t: f"{name}: {parts(t)} listed, {_qty(need, unit)} required &mdash; {_side_result(t, need, unit)}."
    if fw["conclusion"] == "ACTIVITY_OPEN":
        ok = [f"{name} {parts(t)}" for name, t in (("removal", gone), ("replacement", new)) if t]
        return ("activity not confirmed; see below", "not compared",
                f"No conclusion for this item &mdash; the activity of at least one carrier line is not confirmed. {lines} So no agreement, "
                f"quantity difference or absence of removal is stated." + (f" Confirmed on the other lines: {', '.join(ok)}." if ok else "") + _beside_words(fw))
    if fw["conclusion"] == "REMOVAL_OPEN":
        return (f"Replacement {_qty(new.get('quantity'), unit)} &middot; removal not settled",
                f"Replacement: {_side_result(new, need, unit)}<br>Removal: not compared",
                f"Removal is not concluded, because {why}. {lines} {said('Replacement', new)}"
                + (f" Removal on settled lines: {parts(gone)}." if gone else "")
                + " Removal is stated neither as missing nor as complete, and nothing is concluded about haul-off or disposal." + _beside_words(fw))
    if fw["conclusion"] == "NO_REMOVAL":
        return (f"Replacement {_qty(new.get('quantity'), unit)}", f"Replacement: {_side_result(new, need, unit)}<br>Removal: no line",
                e(STATE_LABEL["OPERATION_DIFFERENCE"]) + " &mdash; "
                + e(_operation_note(r.get("required_operation"), r.get("carrier_operation"), r.get("operation_delta"), platform, _covering_basis(fw)))
                + f". {lines} Among the carrier lines reviewed, none is recorded as removal of this roof covering. This difference is about removal only; "
                  f"nothing is concluded about haul-off or disposal. {said('Replacement', new)}" + _beside_words(fw))
    if fw["conclusion"] == "REMOVAL_ALONE":                    # FRAME IMPFIX18
        return ("removal only; no replacement line confirmed", "not compared",
                f"{_removal_said(fw.get('lines'))} for this item, and no replacement line is confirmed. {lines} The removal quantity is not compared with "
                f"the required quantity, and no agreement, difference or required removal is stated.")
    if fw["conclusion"] == "WORK_LISTED":                      # FRAME IMPFIX17
        return ("listed; see below", "not compared",
                f"Not compared &mdash; removal is listed beside work of another kind or unit, or the required work is not removal and replacement. {lines} "
                f"No quantity is added across activities, and no agreement, difference or absence is stated.")
    if fw["conclusion"] == "REMOVAL_LISTED":
        return (f"Replacement {_qty(new.get('quantity'), unit)} &middot; removal listed {_qty(gone.get('quantity'), unit)}",
                f"Replacement: {_side_result(new, need, unit)}<br>Removal: not compared",
                f"{said('Replacement', new)} {lines} "
                + ("The required work for this item is replacement, so the removal is listed and not compared."
                   if fw.get("required_operation") == "REPLACE" and not fw.get("rr") else
                   "The required activity is not established against these lines, so only the replacement quantity is compared, no agreement on the "
                   "work is stated, and the removal is listed.") + apart)
    if fw["conclusion"] == "REMOVAL_QUALIFIED":                # FRAME IMPFIX16 / IMPFIX17
        rr, bare = fw["rr"], fw.get("replace_only")
        short = gone.get("state") == "QUANTITY_DIFFERENCE"
        return (f"Replacement {_qty(new.get('quantity'), unit)} &middot; removal activity listed {_qty(gone.get('quantity'), unit)}",
                f"Replacement: {_side_result(new, need, unit)}<br>" + (f"Removal: at least {_side_result(gone, need, unit)}" if short else "Separate removal: not settled"),
                f"{said('Replacement', new)} {lines} The Remove &amp; Replace work gives {parts(rr)} removed and {parts(rr)} replaced"
                + (f"; lines for replacement only give {parts(bare)} more replaced" if bare else "") + f". Removal is also listed separately: {parts(fw['separate'])}. "
                f"Counted once each, the lines list {parts(gone)} of removal activity. That sum counts activities, not the size of the repair, and does not show "
                f"further work. Whether the separate removal is further work or the same removal is not settled"
                + (f". Even with all of it counted, the listed removal is {_side_result(gone, need, unit)}. No agreement on removal is stated." if short else
                   ", so no agreement, excess or sufficiency of removal is stated.") + (f" One more removal line is not counted here, because {why}." if why else "") + _beside_words(fw))
    return (f"Removal {_qty(gone.get('quantity'), unit)} &middot; Replacement {_qty(new.get('quantity'), unit)}",
            ("in agreement" if r["state"] == "MATCHED" and r.get("equal_quantity") is not False else "within tolerance" if r["state"] == "MATCHED"
             else f"Removal: {_side_result(gone, need, unit)}<br>Replacement: {_side_result(new, need, unit)}"),
            f"Compared for the whole building. {lines} {said('Removal', gone)} {said('Replacement', new)}" + apart
            + (f" One more removal line is not counted here, because {why}." if why else "") + _beside_words(fw))


def _removal_apart(r):
    return (r.get("field_work") or {}).get("conclusion") == "OTHER_DIFFERENCE"


def _field_work_note(r):
    """FRAME IMPFIX14 / IMPFIX15: the removal lines beside a row that keeps its own statement. "" without any. Escaped."""
    fw = r.get("field_work")
    if not isinstance(fw, dict) or fw.get("conclusion") in _FIELD_WORK_ROWS:
        return ""
    if fw.get("conclusion") == "LINES":                        # FRAME IMPFIX17
        return (f"The carrier lines for this item, each as entered: {_work_lines(fw.get('lines'))}. Removal is not added to the other work.")
    mine, why = [x for x in fw.get("lines") or () if x.get("separate")], _open_words(fw)
    if not mine:
        return _beside_words(fw).strip()
    out = f"{_removal_said(mine)} on its own line: {_work_lines(mine)}."
    if fw.get("conclusion") == "OTHER_DIFFERENCE":
        out += " So removal is not part of the difference stated here, and nothing is concluded about haul-off or disposal."
    elif r["state"] == "MISSING_FROM_CARRIER":
        out += " It is not a replacement line and is not counted as one."
    elif fw.get("rr") and not fw.get("covering_open"):
        out += " Another line for this item already includes removal, and this one is not added to it."
    else:
        out += " It is not added to this item."
    return out + (f" It is not settled that it is removal of this roof covering, because {why}." if why else "") + _beside_words(fw)


def _reuse_note(r):
    """FRAME IMPFIX16 (Owner decisions 6B, 6C): what separate Remove and Install lines do and do not show, and the new material beside them. It names
    no intent, policy term or repair method. "" without such lines. Escaped."""
    out = ""
    for g in r.get("reuse_review") or ():
        u, new, unsure, d = g.get("unit"), g.get("material"), g.get("material_open") or (), g.get("material_difference")
        out += (f" Lines recorded as removal and as installation are kept apart: {_qty(g.get('removed'), u)} and {_qty(g.get('installed'), u)}. The activity "
                f"of at least one of them is not confirmed. These lines do not " if g.get("sides_open") else                  # FRAME IMPFIX20
                f" Removal and installation are kept apart: {_qty(g.get('removed'), u)} removed, {_qty(g.get('installed'), u)} installed. These lines do not ")
        out += (f"state a Detach &amp; Reset, and their quantities do not show that the existing component is reused.")
        if new is not None:
            out += (f" New material listed for this item, with an activity or quantity entered, chosen or corrected during review: {_qty(new, u)}" if g.get("material_entered")
                    else f" New material stated on the settled lines for this item: {_qty(new, u)}")                          # FRAME IMPFIX20
            if g.get("material_state") == "QUANTITY_DIFFERENCE" and d is not None:
                out += (f"; {_qty(g.get('required_quantity'), u)} is required, so it is {_qty(abs(_as_float(d)), u)} {'less' if _as_float(d) > 0 else 'more'}. "
                        f"Reuse is not assumed for any difference.")
            elif g.get("material_state") == "MATCHED":
                out += (f"; {_qty(g.get('required_quantity'), u)} is required"
                        + (", the same quantity." if _as_float(new) == _as_float(g.get("required_quantity")) else ", within the comparison tolerance."))
            else:
                out += "."
        elif not unsure:
            out += " No new material is stated on the settled lines for this item. If the existing component cannot be reused, new material may be needed."
        if unsure:
            out += f" Lines that may include new material, with their activity not confirmed: {', '.join(_qty(q, u) for q in unsure)}."
    return out


def _held_lines(r):
    def one(x):
        if x.get("joined_total"):                              # FRAME IMPFIX17: one number for two lines, never shown as either line's
            return f"{_qty(x.get('qty'), x.get('unit'))} entered as one corrected total for the joined lines" + (f" (line {e(x['line'])})" if x.get("line") else "")
        # FRAME IMPFIX23: the side an earlier version recorded for a joined line is a code, not the estimate's wording and not a confirmed activity
        side = OP_LABEL.get(x.get("op") if x.get("joined_side") else x.get("recorded_side"))
        op = OP_LABEL.get(x.get("op")) if x.get("op") != "UNKNOWN_OP" and not x.get("joined_side") else "activity not established"
        return (f"{_qty(x.get('qty'), x.get('unit'))} {e(op or str(x.get('op')))}" + (f", recorded earlier as {e(side)}" if side and side != "Unspecified" else "")
                + (", itself held for a decision" if x.get("held") else "") + (f" (line {e(x['line'])})" if x.get("line") else "")
                + (", entered during review" if x.get("origin") == "HAND" else "") + (", activity chosen on review" if x.get("chosen") else "")   # IMPFIX20
                + (", " + _corrected_words(x) if x.get("corrected") else ""))                                               # FRAME IMPFIX21
    return "; ".join(one(x) for x in (r.get("hold_lines") or ()))


def _sec5_gap_body(s, gap, total_required, include_footer=True):
    """Render ONE comparison table (the whole roof, or a single scoped structure) from its gap rows.
    The identical builder drives the single-structure §5 and each per-structure block, so a lone
    structure and one block of a multi-structure roof are rendered the same way. include_footer carries
    the roof-level stated-gaps + closing note; on a multi-structure report those render once, after all
    blocks, so per-block calls pass include_footer=False."""
    # FRAME MB-01d INT3 (F6): an item the carrier lists as excluded is not "not present" - it is counted apart.
    missing = [r for r in gap if r["state"] == "MISSING_FROM_CARRIER" and not r.get("category_exclusions") and not r.get("removal_only")]
    _taken_off = [r for r in gap if r["state"] != "MISSING_FROM_CARRIER_EXCLUDED" and r.get("removal_only")]        # FRAME IMPFIX17 / IMPFIX18
    _cxp = _category_exclusion_plan(gap)        # FRAME MB-01d INT5 (N03): one plan for the table's pipe-jack exclusion
    # FRAME MB-01d INT4: requirement rows an explicit exclusion bears on, and the carrier exclusion lines behind them, are
    # counted apart; a pipe-jack exclusion shared by several size rows is one set of lines.
    _xrows = [r for r in gap if r["state"] == "MISSING_FROM_CARRIER_EXCLUDED"
              or (r["state"] == "MISSING_FROM_CARRIER" and r.get("category_exclusions"))]
    excluded_n = len(_xrows)
    excl_lines = (sum(len(r.get("exclusions") or []) or 1 for r in _xrows if not r.get("category_exclusions"))
                  + (max((len(r.get("category_exclusions") or []) for r in _xrows if r.get("category_exclusions")), default=0)))
    headline = ""
    # FRAME IMPFIX2: when the estimate also has lines for another building or structure, "not in the estimate" would be a claim about
    # lines this table does not cover. It then says only what was compared.
    _part = bool(s.get("structure_gaps")) or _leaves_out(s)
    # FRAME IMPFIX5 (O1): on every report the statement is about the lines reviewed and confirmed, never about the whole document.
    _absent = "no carrier line confirmed for this building" if _part else "no carrier line confirmed for this item"
    _have_none = "have no carrier line confirmed for this building" if _part else "have no confirmed carrier line"
    # FRAME IMPFIX7 (M3) / IMPFIX12: or the settled lines are not matched to any item, so one of them could be the line for this item
    _limit = bool(s.get("read_limit")) or any(r.get("absence_not_concluded") for r in gap)
    if _limit:
        # a line that was not read or listed could be for this item: no count is given and nothing is said to be absent
        _absent = "not among the lines compared; no conclusion drawn"
    elif total_required and missing:
        headline = (f"<p class='headline'>{len(missing)} of the {total_required} items in this "
                    f"repair scope {_have_none}.</p>")
    elif missing:
        headline = (f"<p class='headline'>{len(missing)} item(s) in this repair scope "
                    f"{_have_none}.</p>")
    if _taken_off and not _limit:
        headline += (f"<p class='headline'>{len(_taken_off)} item{'s' if len(_taken_off) != 1 else ''} in this repair scope "
                     f"{'have' if len(_taken_off) != 1 else 'has'} a removal line and no confirmed replacement line.</p>")
    if excluded_n:
        headline += (f"<p class='headline'>{excluded_n} requirement row{'s' if excluded_n != 1 else ''} in this repair scope "
                     f"{'are' if excluded_n != 1 else 'is'} named in {excl_lines} carrier exclusion "
                     f"line{'s' if excl_lines != 1 else ''}; {'they are' if excluded_n != 1 else 'it is'} not counted as absent "
                     f"or as listed work.</p>")

    rows = ""
    for r in gap:
        st = r["state"]
        item = e(r.get("label") or cname(r["category_id"]))
        cite = _cite(r)
        note = ""
        _ac = _activity_cell(r) if r.get("activity_totals") else ""   # FRAME OPFIX1
        _acs = f" (carrier activities: {_ac})" if _ac and len(r["activity_totals"].get("sources") or ()) > 1 else ""

        if (r.get("field_work") or {}).get("conclusion") in _FIELD_WORK_ROWS:          # FRAME IMPFIX15
            carrier_cell, diff_cell, note = _field_work_row(r, s.get("platform"))
            _rop = r["field_work"].get("required_operation")
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{_qty(r.get('required_quantity'), r.get('required_unit'))}"
                     f"{' (' + e(str(OP_LABEL.get(_rop, _rop))) + ')' if _rop else ''}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier_cell}</td>"
                     f"<td class='num'>{diff_cell}</td></tr>")

        elif st == "QUANTITY_DIFFERENCE":
            diff = r.get("required_scope_difference")
            required = _qty(r.get("required"), r.get("required_unit"))
            approved = _qty(r.get("approved"), r.get("required_unit"))
            detail = e(STATE_LABEL[st])
            oc = r.get("operation_context")
            if oc:
                detail += (" &mdash; also: "
                           + e(_operation_note(oc.get("required_operation"),
                                               oc.get("carrier_operation"),
                                               oc.get("operation_delta"), s.get("platform"), _basis(r, oc.get("carrier_operation")))))
                detail += _operation_explanation(r["category_id"],
                                                 oc.get("required_operation"),
                                                 oc.get("carrier_operation"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{approved}{_acs}</td>"
                     f"<td class='num'>{diff:+.2f}</td></tr>")
            note = detail

        elif st == "OPERATION_DIFFERENCE":
            required = _qty(r.get("required"), r.get("required_unit"))
            approved = _qty(r.get("approved"), r.get("required_unit"))
            detail = (e(STATE_LABEL[st]) + " &mdash; "
                      + e(_operation_note(r.get("required_operation"), r.get("carrier_operation"),
                                          r.get("operation_delta"), s.get("platform"), _basis(r, r.get("carrier_operation"))))
                      + ("" if _removal_apart(r) and r.get("carrier_operation") != "DETACH_RESET" else          # FRAME IMPFIX14: those texts
                         _operation_explanation(r["category_id"], r.get("required_operation"),                  # speak of removal too
                                                r.get("carrier_operation"))))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{approved}{_acs}</td>"
                     f"<td class='num'>&mdash;</td></tr>")
            note = detail

        elif st == "OPERATION_SPLIT":
            req_op = r.get("required_operation")
            req_val = r.get("required")
            unit = r.get("required_unit")
            required = _qty(req_val, unit)
            if req_op:
                required += f" ({e(OP_LABEL.get(req_op, req_op))})"
            ops = list(r.get("approved_operations") or [])
            ops.sort(key=lambda o: (0 if o.get("operation") == req_op else 1, -_as_float(o.get("quantity"))))
            parts, delta_notes, explanations = [], [], []
            for o in ops:
                opq = _qty(o.get("quantity"), o.get("unit"))
                oplabel = _op_word(o.get("operation"))
                parts.append(f"{opq} {e(oplabel)}{ACTIVITY_NOTES.get(_basis(r, o.get('operation')), '')}")          # FRAME IMPFIX22
                if o.get("operation_delta"):
                    delta_notes.append(f"The {e(str(oplabel).lower())} quantity does not account for "
                                       f"{e(delta_phrase(o['operation_delta']))}.")
                expl = (_operation_explanation(r["category_id"], req_op, o.get("operation"))
                        if r.get("work_compared") is not False                # FRAME MB-01d INT1: nothing to explain
                        and not (_removal_apart(r) and o.get("operation") != "DETACH_RESET") else None)     # FRAME IMPFIX14
                if expl:
                    explanations.append(expl)
            # FRAME MB-01d INT2: the renderer computes no difference. A figure is printed only from the comparison's own basis
            # (required_operation_comparison: carrier quantity at the required operation, under the established tolerance);
            # quantities at other operations are listed and never netted against the requirement.
            basis = r.get("required_operation_comparison") if isinstance(r.get("required_operation_comparison"), dict) else None
            inferred = bool(r.get("operation_inferred"))
            entered = list(r.get("entered_sides") or []) if inferred else []
            _side = {"REMOVE": "Remove", "INSTALL": "Install"}
            _el = list(r.get("entered_lines") or []) if inferred else []
            # FRAME MB-01d INT3 (F1 / F8) / INT4: every line as entered, each with its category - the unconfirmed Remove /
            # Install sides, any established pair (counted once), then the explicit line(s), which are never called inferred.
            _cell, _pair, _est, _expl = _entered_groups(_el, r["category_id"], True)
            if _pair:
                carrier_cell = _cell
            elif entered:
                carrier_cell = (" &middot; ".join(
                    (f"{e(cname(x['category_id']))} " if x.get("category_id") and x.get("category_id") != r["category_id"] else "")
                    + f"{_qty(x.get('qty'), unit)} {e(_side.get(str(x.get('side')), str(x.get('side')).capitalize()))}"
                    for x in entered) + " (as entered; combined operation not confirmed)")
            else:
                carrier_cell = ' &middot; '.join(parts)
                _el2 = list(r.get("entered_lines") or [])
                if any(x.get("category_id") and x.get("category_id") != r["category_id"] for x in _el2):
                    # FRAME MB-01d INT4: a grouping across categories (the cap fold) lists each line with its category and
                    # activity, so no line of one category is read into another's activity
                    carrier_cell = _entered_groups(_el2, r["category_id"], False)[0]
            if _ac and not inferred:                    # FRAME OPFIX1: the source activities, not the operations read from them
                carrier_cell = _ac
            diff_cell, basis_text = "&mdash;", ""
            if basis is not None and not inferred:
                b_ops = " / ".join(e(str(OP_LABEL.get(o, o))) for o in (basis.get("operations") or [req_op]))
                b_q, b_d = _qty(basis.get("approved_quantity"), unit), basis.get("difference")
                if basis.get("state") == "QUANTITY_DIFFERENCE" and b_d is not None and b_d > 0:
                    diff_cell = f"{b_d:.2f} {e(unit)} not addressed at {b_ops}"
                    basis_text = (f" At the required operation ({b_ops}) {b_q} is listed against the required "
                                  f"{_qty(req_val, unit)}: {b_d:.2f} {e(unit)} is not addressed at that operation.")
                elif basis.get("state") == "QUANTITY_DIFFERENCE" and b_d is not None and b_d < 0:
                    diff_cell = f"{-b_d:.2f} {e(unit)} more than required at {b_ops}"
                    basis_text = (f" At the required operation ({b_ops}) {b_q} is listed, {-b_d:.2f} {e(unit)} more "
                                  f"than the required {_qty(req_val, unit)}.")
                else:
                    diff_cell = f"within tolerance at {b_ops}"
                    basis_text = (f" At the required operation ({b_ops}) {b_q} is listed, within the comparison "
                                  f"tolerance of the required {_qty(req_val, unit)}.")
                others = [p for p, o in zip(parts, ops) if o.get("operation") not in (basis.get("operations") or [req_op])]
                if others:
                    basis_text += (" The other operations listed (" + "; ".join(others) + ") are kept separate and "
                                   "are not counted toward the required operation.")
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td>{carrier_cell}</td>"
                     f"<td class='num'>{diff_cell}</td></tr>")
            qnote = (e(STATE_LABEL[st] if any(o.get("operation") != "UNKNOWN_OP" for o in ops) else "More than one line is listed") + " &mdash; each operation is listed with its own quantity; the "
                     "carrier total is not combined.")
            if inferred and _pair:
                # FRAME MB-01d INT3: no audit reading is printed as if the carrier wrote it; the explicit line is stated as
                # entered, and beside the required quantity only as a qualified basis.
                qnote = ("Carrier operation not confirmed &mdash; the lines list "
                         + " and ".join(_entered_word(x, r["category_id"]) for x in _pair)
                         + " as separate quantities. Because they differ, they are not read as one operation, so no reuse, "
                           "equivalent work, quantity difference or gap follows from them.")
                if _est:
                    qnote += (" The lines for " + " and ".join(_entered_word(x, r["category_id"]) for x in _est)
                              + " are read as one Detach & Reset under the established pairing rule and counted once.")
                if _expl:
                    qnote += (" The other line" + ("s are " if len(_expl) > 1 else " is ")
                              + "stated as entered: " + "; ".join(_entered_word(x, r["category_id"]) for x in _expl) + ".")
                _eb = r.get("explicit_basis") if isinstance(r.get("explicit_basis"), dict) else None
                if _eb:
                    qnote += (f" At the required operation ({e(str(OP_LABEL.get(_eb.get('operation'), _eb.get('operation'))))}) "
                              f"a separate line lists {_qty(_eb.get('approved_quantity'), _eb.get('unit'))} against the "
                              f"required {_qty(_eb.get('required_quantity'), _eb.get('unit'))}. Because the unconfirmed Remove / "
                              f"Install entries could bear on the same work, no overall gap or surplus is stated, and the item is "
                              f"not stated as agreed.")
            elif inferred:
                qnote = ("Carrier operation not confirmed &mdash; the lines list " + " and ".join(
                    f"{_side.get(str(x.get('side')), str(x.get('side')).capitalize())} {_qty(x.get('qty'), unit)}" for x in entered)
                    + " as separate quantities. Because they differ, they are not read as one operation, so no reuse, "
                      "equivalent work, quantity difference or gap follows from them.")
            elif basis_text:
                qnote += basis_text
            elif any(x.get("category_id") and x.get("category_id") != r["category_id"] for x in (r.get("entered_lines") or [])) \
                    and not inferred:
                _cell, _u, _est2, _x2 = _entered_groups(list(r["entered_lines"]), r["category_id"], False)
                qnote += (" Each carrier line keeps its own category and activity: " + _cell + ". Lines of different "
                          "activities are not added together, and no line's work is counted toward another line's.")
            elif req_val is not None and req_op:
                qnote += (f" No carrier quantity is listed at the required operation "
                          f"({e(str(OP_LABEL.get(req_op, req_op)))}), so no quantity difference is stated; quantities at "
                          "other operations are not counted toward it.")
            if delta_notes:
                qnote += " " + " ".join(delta_notes)
            if r.get("work_compared") is False and not inferred:   # FRAME MB-01d INT1 (RB2): the split is listed, not judged
                qnote += (" The required operation is not established against these operations, so the work was not "
                          "compared: no agreement, difference or shortfall is stated for this item.")
            if _ac and r.get("work_compared") is False:   # FRAME OPFIX2: a deferral, not a finding about the carrier
                qnote = (f"Not compared &mdash; the required quantity is {_qty(r.get('required_quantity'), unit)}. The recorded "
                         "carrier activities are listed separately. This comparison has no established like activity for them, so "
                         "no agreement, difference or shortfall is stated.")
            note = qnote + "".join(explanations)

        elif st == "UNMAPPED_REVIEW" and r.get("note") == "contribution_held":       # FRAME IMPFIX9
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            rows += (f"<tr class='fact' data-held='1'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td>held; see below</td>"
                     f"<td class='num'>not compared</td></tr>")
            # FRAME IMPFIX20 / IMPFIX21: "as read" only where every line, its quantity, its unit and its activity are the estimate's
            read = all(x.get("origin") == "ESTIMATE" and x.get("as_read") and not x.get("chosen") for x in (r.get("hold_lines") or ()))
            note = (f"Not compared &mdash; {e(_held_words(r))}. {'Carrier lines as read' if read else 'Lines as listed'}: {_held_lines(r) or 'none listed'}. They are not added "
                    + ("together here, and no agreement or absence is stated for this item." + _reuse_note(r) if r.get("reuse_review") else        # FRAME IMPFIX16
                       "together here, and no agreement, difference or absence is stated for this item.")
                    + (" A held line here has no confirmed building. If it is named under another building, it is the same line."   # FRAME IMPFIX12
                       if any(x.get("held") and x.get("building_confirmed") is False for x in (r.get("hold_lines") or ())) else
                       " Each held line here is confirmed to this building; only whether and how it counts is undecided."               # FRAME IMPFIX13
                       if any(x.get("held") and x.get("building_confirmed") for x in (r.get("hold_lines") or ())) else ""))

        elif st == "UNMAPPED_REVIEW" and r.get("note") == "possible_cap_overlap":
            # FRAME WS03j (Director v2.425 B5): a combined ridge / hip cap line and separate cap lines on the carrier side —
            # each stated as read; no sum, no agreement, no shortfall.
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            _cr = r.get("carrier_cap_rows") or []
            carrier = "; ".join(f"{e(cname(c.get('category_id')))} {_qty(c.get('quantity'), c.get('unit'))}" for c in _cr) or "&mdash;"
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>&mdash;</td></tr>")
            note = (f"Possible overlap &mdash; the required quantity is {required}. A combined ridge and hip cap line and "
                    f"separate cap lines are listed ({carrier}); they may describe the same run, so they "
                    f"are not added together, and no agreement or shortfall is stated for this item.")

        elif st == "UNMAPPED_REVIEW" and r.get("work_compared") is False and r.get("carrier_quantity") is None:
            # FRAME MB-01d INT1 (RB2): the carrier lists this item in more than one unit or operation; each is named with the
            # item, as the comparison listed it. None stands for the others, none is added to another, nothing is concluded.
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{_ac or 'listed with the item'}</td>"
                     f"<td class='num'>&mdash;</td></tr>")
            if _ac:                                    # OPJOIN1: same-unit amounts are totalled below; unlike units never are
                note = (e(STATE_LABEL[st]) + f" &mdash; the required quantity is {required}. The recorded carrier activities are "
                        f"not all in the required unit. Amounts in different units are not added together or converted, and the "
                        f"work was not compared, so no equivalence, agreement or shortfall is stated.")
            elif r.get("entered_lines"):               # FRAME MB-01d INT5 (M08): the lines as entered, not a derived split
                note = (e(STATE_LABEL[st]) + f" &mdash; the required quantity is {required}. The carrier lines for this "
                        f"item, each shown as entered, are not all in the required unit; they are not added together or "
                        f"converted, and the work was not compared, so no equivalence, agreement or shortfall is stated.")
            else:
                note = (e(STATE_LABEL[st]) + f" &mdash; the required quantity is {required}. This item is listed in "
                        f"more than one unit or operation, each shown with the item; they are not added together and the work "
                        f"was not compared, so no equivalence, agreement or shortfall is stated.")
            _eb = r.get("explicit_basis") if isinstance(r.get("explicit_basis"), dict) else None
            if _eb:                                    # FRAME MB-01d INT3 (F4): the same-unit, same-operation line, qualified
                note += (f" In the required unit, the {e(str(OP_LABEL.get(_eb.get('operation'), _eb.get('operation'))))} "
                         f"line lists {_qty(_eb.get('approved_quantity'), _eb.get('unit'))} against the required "
                         f"{_qty(_eb.get('required_quantity'), _eb.get('unit'))}; a line for the same work in another unit "
                         f"cannot be compared, so no overall gap or surplus is stated.")

        elif st == "UNMAPPED_REVIEW":
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>&mdash;</td></tr>")
            # r1d (L1-02): a finished fact in the actual units — no "review" instruction
            note = (e(STATE_LABEL[st]) + f" &mdash; the required quantity is {required}; the carrier quantity read "
                    f"for this item is {carrier}. The two are in different units and are not directly comparable, so "
                    f"no equivalence is stated.")

        elif st == "MATCHED":
            required = _qty(r.get("required"), r.get("required_unit"))
            approved = _qty(r.get("approved"), r.get("required_unit"))
            if r.get("work_compared") is False:
                # FRAME MB-01d INT1 (RB2 D1): the quantities match but the work was not compared (an operation is not
                # established on one side), so this row states the quantity match and nothing more — never "in agreement".
                agree = "quantity matches; work not compared"
                note = ("Quantity match only &mdash; the required and carrier quantities are the same, but the carrier's "
                        "operation is not established against the required one, so the work was not compared and no "
                        "agreement is stated for this item.")
                if r.get("equal_quantity") is False:   # FRAME MB-01d INT3 (F7): equality words only for equal values
                    agree = "quantity within tolerance; work not compared"
                    note = (f"Quantity within tolerance only &mdash; the carrier quantity ({approved}) differs from the "
                            f"required {required} within the established comparison tolerance; the two are not equal. The "
                            f"carrier's operation is not established against the required one, so the work was not compared "
                            f"and no agreement is stated for this item.")
            else:
                agree = ("in agreement (size user-verified)" if r.get("size_verification") == "USER_VERIFIED"
                         else "in agreement")
                if r.get("equal_quantity") is False:   # FRAME MB-01d INT3 (F7): differing values within the established limits
                    agree = agree.replace("in agreement", "within tolerance")
                    note = (f"Within tolerance &mdash; the carrier quantity ({approved}) differs from the required "
                            f"{required} within the established comparison tolerance; the two are not equal.")
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{approved}{_acs}</td>"
                     f"<td class='num'>{agree}</td></tr>")

        elif st in PJ_STATES:                       # FRAME AP-04b r1b (C1) / r1c (C2, carrier-ready words)
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit")) + _pj_comparison_label(r)
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>{e(_pj_cell(r))}</td></tr>")

        elif st == "RAIN_CAP_NOT_COMPARED":         # FRAME AP-04b r2: facts on each side; no agreement, no omission
            rcn = e(_rc_note(r))                     # raises (no report) on a row without its facts
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = e(STATE_LABEL[st]) + " &mdash; " + rcn

        elif st == "CHIMNEY_TOP_NOT_COMPARED":      # FRAME AP-04c r1: facts on each side; no agreement, no omission
            ctn = e(_ct_note(r))                     # raises (no report) on a row without its facts
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = e(STATE_LABEL[st]) + " &mdash; " + ctn

        elif st == "LOW_SLOPE_COMPONENT_NOT_COMPARED":   # FRAME MB-01c / Q8-A r1: facts on each side; no agreement, no omission
            lsn = e(_ls_note(r))                          # raises (no report) on a row without its facts
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = e(STATE_LABEL[st]) + " &mdash; " + lsn

        elif st == "MODBIT_EXTRA_BASE_NOT_COMPARED":  # FRAME MB-01b S1: facts on each side; no agreement, no omission
            ebn = e(_eb_note(r))                      # raises (no report) on a row without its facts
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = e(STATE_LABEL[st]) + " &mdash; " + ebn

        elif st == "MODBIT_FIELD_REPAIR_NOT_COMPARED":  # FRAME MB-01b R4b r1: facts on each side; no agreement, no omission
            frn = e(_fr_note(r))                        # raises (no report) on a row without its facts
            required = (_qty4 if _canonical_sq_row(r.get("category_id"), r.get("required_unit"),   # Q2-VALLEY r1 (U2)
                                                   *_fr_canonical(r.get("field_repair")))
                        else _qty)(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            _ld = _edge_line_detail(r)                  # FRAME MB-01d INT6: the same lines the note states, never one figure
            _one = _edge_single_entry(r)                # FRAME MB-01d INT7 (A): one entry - its activity and its sides
            if _ac:                                     # FRAME OPFIX1: each source activity, on every field-repair row of the item
                carrier = _ac
            elif _one is not None:
                carrier = e(_edge_record_words(_one, r.get("category_id")))   # OPJOIN1: the note's own words
            elif _ld:
                carrier = " &middot; ".join(e(_edge_record_words(x, r.get("category_id"))) for x in _ld)
            elif _fr_sq_branch(r.get("field_repair")) and str(r.get("carrier_unit") or "") == "SQ" \
                    and r.get("carrier_quantity") is not None:
                carrier = e(_fr_q(r.get("carrier_quantity"), "SQ"))   # FRAME MB-01d INT7 (B): canonical SQ, as the note
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            _frr = r.get("field_repair") or {}
            _lab = (VALLEY_ROW_LABEL if _frr.get("valley_items") and not any(              # FRAME MB-01b Q2-VALLEY r1
                        _frr.get(k) for k in ("edge_items", "mixed_items", "convex_items", "splice_items"))
                    else EDGE_ROW_LABEL if _frr.get("edge_items") and not any(             # FRAME MB-01b Q4-EDGE r1
                        _frr.get(k) for k in ("mixed_items", "convex_items", "splice_items"))
                    else MIXED_ROW_LABEL if _frr.get("mixed_items")                        # FRAME MB-01b R3c r1
                    else _convex_row_label(_frr) if _frr.get("convex_items")               # FRAME MB-01b R3b r1
                    else SPLICE_ROW_LABEL if _frr.get("splice_items")                      # FRAME MB-01b R3a-OS r1
                    else STATE_LABEL[st])
            note = e(_lab) + " &mdash; " + frn

        elif st == "WALL_ASSEMBLY_NOT_COMPARED":  # FRAME MB-01b R5a r1: facts on each side; no agreement, no omission
            wan = e(_wa_note(r))                    # raises (no report) on a row without its facts
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            carrier = _qty(r.get("carrier_quantity"), r.get("carrier_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='num'>{carrier}</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = e(STATE_LABEL[st]) + " &mdash; " + wan

        elif st == "CARRIER_EXCLUDED_UNREQUIRED":       # FRAME MB-01d INT3 (F6c): listed, never absent, approved or a deficit
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>&mdash;</td>"
                     f"<td>{cite}</td>"
                     f"<td>listed by the carrier as excluded</td>"
                     f"<td class='num'>not compared</td></tr>")
            note = ("Carrier estimate marks excluded &mdash; this repair scope has no requirement for this item; the carrier "
                    "lists it as excluded: " + (_exclusion_words(r.get("exclusions"), r["category_id"])
                                                or "carrier wording and reason not recorded")
                    + ". It is not counted as absent, approved or short.")

        elif st in ("MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED") and r.get("category_exclusions"):
            # FRAME MB-01d INT4 (X11 / W08): the carrier's pipe-jack exclusion is not assigned to a size; it is stated once
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td colspan='2'>no confirmed carrier line; the carrier lists a pipe-jack exclusion, which this comparison "
                     f"does not assign to a size</td></tr>")
            note = _category_exclusion_note(r, _cxp)

        elif st == "MISSING_FROM_CARRIER_EXCLUDED" and r.get("exclusions"):
            # FRAME MB-01d INT3 (F6): an explicit exclusion is not "not present"; each one is stated on its own
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td colspan='2'>listed by the carrier as excluded</td></tr>")
            note = (e(STATE_LABEL[st]) + " &mdash; " + _exclusion_words(r.get("exclusions"), r["category_id"])
                    + ". The item is listed as excluded, not as approved, and is not counted as absent.")

        elif st in ("MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED"):
            required = _qty(r.get("required_quantity"), r.get("required_unit"))
            rows += (f"<tr class='fact'><td>{item}</td><td class='num'>{required}</td>"
                     f"<td>{cite}</td>"
                     f"<td class='absent' colspan='2'>"
                     + (("removal listed; " + ("no conclusion drawn on replacement" if _limit else "no replacement line confirmed"))
                        if r.get("removal_only") and st == "MISSING_FROM_CARRIER" else _absent) + "</td></tr>")
            if st == "MISSING_FROM_CARRIER_EXCLUDED":
                # FRAME MB-01d INT2: the carrier's own words when recorded; otherwise say plainly that none were recorded.
                _xt, _xr = r.get("exclusion_source_text"), r.get("exclusion_reason")
                if _xt:
                    note = (e(STATE_LABEL[st]) + " &mdash; carrier language: &ldquo;" + e(_xt) + "&rdquo;"
                            + (f" (reason recorded: {e(_xr)})" if _xr else ""))
                elif _xr:
                    note = e(STATE_LABEL[st]) + f" &mdash; reason recorded: {e(_xr)}; carrier wording not recorded."
                else:
                    note = (e(STATE_LABEL[st]) + " &mdash; carrier wording and reason not recorded for the exclusion; "
                            "the item is listed as excluded, not as approved.")

        else:
            # FRAME AP-04b r1b: an UNRECOGNISED state is never read as "not present in the carrier estimate" — that
            # wording is a finding, and an unknown state is not one. r1c (owner, 2026-11-19; E-04): nor is it written
            # into a document the carrier reads. No report is produced; page 4 shows nothing to print or save.
            raise UnrecognisedComparisonState(
                f"A comparison row for {r.get('label') or r.get('category_id')} is in a state this report cannot "
                f"describe ({st}); no report is produced.")

        if r.get("carrier_exclusions") and st not in ("MISSING_FROM_CARRIER_EXCLUDED", "CARRIER_EXCLUDED_UNREQUIRED"):
            # FRAME MB-01d INT3 (F6b): an explicit exclusion beside the approval, stated on its own and never added to it
            xn = ("The carrier estimate also lists this item as excluded: "
                  + _exclusion_words(r.get("carrier_exclusions"), r["category_id"])
                  + ". The excluded line is not counted as approved or as absent.")
            note = (note + " &mdash; " + xn) if note else xn
        if r.get("category_exclusions") and st not in ("MISSING_FROM_CARRIER", "MISSING_FROM_CARRIER_EXCLUDED"):
            xn = _category_exclusion_note(r, _cxp)   # FRAME MB-01d INT5: only where no requirement row is affected
            if xn:
                note = (note + " &mdash; " + xn) if note else xn
        if _ac:                                         # FRAME OPFIX1: in place of the lines-as-entered and removal-line notes
            an = e(_activity_note(r))
            note = (note + " &mdash; " + an) if note else an
        elif r.get("entered_lines") and st in ("MATCHED", "QUANTITY_DIFFERENCE", "OPERATION_DIFFERENCE", "UNMAPPED_REVIEW"):
            sx = _entered_suffix(r)                     # FRAME MB-01d INT3: both inputs of a one-operation reading
            if st == "UNMAPPED_REVIEW" and any(x.get("op") in _ENTERED_SIDE_WORD for x in r["entered_lines"]):      # FRAME IMPFIX19: or one side alone
                # FRAME MB-01d INT5 (M08): Remove / Install sides as entered, unconfirmed or read under the established rule
                sx = " (as entered: " + _entered_groups(r["entered_lines"], r["category_id"], False)[0] + ")"
            if sx:
                ev = "The carrier lines as entered" + sx.replace(" (as entered:", ":", 1)[:-1] + "."
                note = (note + " &mdash; " + ev) if note else ev

        if r.get("pipe_jack_size"):                 # FRAME AP-04b r1b/r1c: the size and operation provenance, every state
            pjn = e(_pj_note(r))
            if st in PJ_STATES and "comparison quantity" not in pjn:
                pjn = (pjn + e(_pj_comparison_sentence(r))).strip()   # FRAME MB-01d INT5: the note agrees with the cell
            if pjn:
                note = (note + " &mdash; " + pjn) if note else pjn

        _own = st == "MODBIT_FIELD_REPAIR_NOT_COMPARED" and bool(_edge_single_entry(r) or _edge_line_detail(r))
        if r.get("carrier_pair_note") and not _ac and not _own:
            # r1d (L1, U1-07/08): never the engine's fixed "Detach & Reset" text. OPJOIN1: an edge-only row states its own records
            # (a lone removal included), so this generic removal-line note is not added to them
            pn = e(_pair_note(r))
            note = (note + " &mdash; " + pn) if note else pn
        elif st.endswith("_NOT_COMPARED") and r.get("entered_lines") and not _ac and not _own \
                and all(x.get("op") in ("REMOVE", "TEAR_OFF") for x in r["entered_lines"]):       # FRAME IMPFIX19: else the row gives only its quantity
            on = ("The carrier side of this item is recorded as removal only: "
                  + "; ".join(_entered_word(x, r["category_id"]) for x in r["entered_lines"]) + ". It is not counted as replacement.")
            note = (note + " &mdash; " + on) if note else on

        _own_note = _record_note(r)                 # FRAME IMPFIX22
        if _own_note:
            note = (note + " &mdash; " + _own_note) if note else _own_note

        _srn = _field_work_note(r)                  # FRAME IMPFIX14 / IMPFIX15
        if _srn:
            note = (note + " &mdash; " + _srn) if note else _srn

        if r.get("two_facet_unresolved"):           # v93: surfaced, never silently picked
            un = e(_two_facet_unresolved_note(r["two_facet_unresolved"], s.get("platform")))
            note = (note + " &mdash; " + un) if note else un

        _sd = r.get("required_scope_difference") if st == "QUANTITY_DIFFERENCE" and (r.get("field_work") or {}).get(
            "conclusion") not in _FIELD_WORK_ROWS else None
        if _sd is not None and _as_float(_sd) < 0:  # v99: the carrier wrote MORE — say which way (Joseph 2026-10-30)
            ov = (f"The carrier quantity listed exceeds the required scope for this material by "
                  f"{_qty(abs(_as_float(_sd)), r.get('required_unit'))}.")
            note = (note + " &mdash; " + ov) if note else ov

        if r.get("mixed_scope") and s.get("mode") == "COMPARISON":   # v99: the comparison basis on a mixed claim
            ms = _mixed_scope_note(r["mixed_scope"])
            note = (note + " &mdash; " + ms) if note else ms

        if r.get("hold_reasons") and r.get("note") != "contribution_held":      # FRAME IMPFIX9: a row that states no comparison anyway
            hn = f"The carrier side of this item is not settled: {e(_held_words(r))}." + _reuse_note(r)
            note = (note + " &mdash; " + hn) if note else hn
        if note:
            rows += f"<tr class='detail'><td colspan='5'>{note}</td></tr>"

    body = (f"{headline}<p class='note'>{e(PRECONDITION_NOTE)}</p>"
            "<table class='data cmp'><thead><tr><th>Item</th><th>Required</th>"
            "<th>Why it is in a proper repair</th><th>Carrier Estimate Quantities</th>"   # FRAME WS03d (N1)
            "<th>Difference</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>")
    if include_footer:
        gaps_html = ""
        for g in (s.get("stated_gaps") or []):
            gaps_html += f"<p class='note gap'>{e(g)}</p>"
        body += gaps_html + _sec5_closing_note(s)
    return body


# =============================================================================================
# FRAME IMPFIX5 (F05) — A REQUIRED SCOPE WITH NO COMPARISON, BESIDE AN ESTIMATE THAT WAS REVIEWED
# =============================================================================================
# Three cases, and only these. REVIEWED: page 3 recorded that every line of a supplied estimate was reviewed and none applies to this
# roof repair (manual_carrier_entry.REVIEWED_NO_APPLICABLE_ROOFING, carried in `acknowledged`). NOT COMPARED (FRAME IMPFIX6, R07): an
# estimate was supplied but could not be read, or none of its lines was reviewed, and the user chose this report after being told.
# ELSEWHERE: carrier lines were compared, each confirmed to a building, and none of them is on a building in this scope. The comparison
# built from no carrier line would call every item missing; nobody found that. So its table, counts, agreement, section 2 and stated
# gaps are all left out, and the required scope is stated by the same code, from the same records, as a report with no estimate
# (`required_view`, FRAME IMPFIX6 D3). No upload and a withheld comparison never reach this code.
# FRAME IMPFIX11: three more, about the REPAIR SCOPE and not the estimate (comparison_caller._repair_scope_state): no repair work is selected;
# no required item is listed and it is not recorded why; the building of the required work is not recorded.
_NEUTRAL_STATES = ("MISSING_FROM_CARRIER",)
_CARRIER_FACTS = ("carrier_quantity", "approved", "exclusions", "carrier_exclusions", "category_exclusions", "exclusion_source_text",
                  "entered_lines", "activity_totals", "approved_operations", "carrier_excluded_text", "other_carrier_quantity")


def _gap_blocks(s5):
    blocks = s5.get("structure_gaps") or []
    return blocks if len(blocks) >= 2 else [{"heading": None, "gap": s5.get("gap") or []}]


_ITEM_HOLDS = frozenset({"REMOVAL_BESIDE_RR", "REMOVAL_UNPAIRED", "UNLIKE_METALS", "METAL_NOT_ESTABLISHED", "SPECIAL_METAL",
                         "REUSE_REVIEW", "JOINED_CORRECTED"})


def _any_carrier_line(sec):
    """Does anything in this report rest on a carrier line of a building in this scope? In doubt, yes: the comparison then stands.
    FRAME IMPFIX12: asked only of a comparison from before comparison_basis was recorded. A row held only because its lines are undecided is
    no answer; a row held for how settled lines combine (_ITEM_HOLDS) is."""
    s2, s5 = sec.get(2) or {}, sec.get(5) or {}
    if any(s2.get(k) for k in ("agreed_lines", "carrier_only_lines", "quantity_only_lines", "removal_only")) or s5.get("unmapped_count"):
        return True
    if any((s2.get("by_building") or {}).values()):
        return True
    for r in (r for b in _gap_blocks(s5) for r in (b.get("gap") or [])):
        if r.get("note") == "contribution_held" and not _ITEM_HOLDS & set(r.get("hold_reasons") or ()):
            continue
        if r["state"] not in _NEUTRAL_STATES and not r["state"].endswith("_NOT_COMPARED"):
            return True
        if any(x.get(k) not in (None, "", [], {}) for x in [r, *(v for v in r.values() if isinstance(v, dict))] for k in _CARRIER_FACTS):
            return True
    return False


_SCOPE_STATE_KINDS = {"EMPTY": "empty-scope", "NOT_ESTABLISHED": "scope-unknown", "BUILDING_NOT_RECORDED": "scope-building-unknown"}


def _leaves_out(s):
    """FRAME IMPFIX11: does the estimate also have lines for a building or structure this comparison does not cover?"""
    return any(s.get(k) is not None for k in ("buildings_not_selected", "excluded_structures", "outside_this_analysis"))


def _left_out_words(s):
    """FRAME IMPFIX11 (Owner decision 3): each name once, under what is known about it. A measured building that is not selected is never
    called outside the analysis, and a name from the older single list is given no type. No line, quantity or reason. Escaped."""
    return "".join(f" {lead}: {_names_words(s[k])}." for k, lead in (
        ("buildings_not_selected", "Measured, but not in the selected repair scope"),
        ("excluded_structures", "Outside this analysis"),
        ("outside_this_analysis", "Not covered by this report")) if s.get(k))


def _no_comparison_kind(sec, mode):
    s5 = sec.get(5) or {}
    if mode != "COMPARISON" or s5.get("mode") != "COMPARISON":
        return None
    ack = (sec.get(2) or {}).get("acknowledged") or {}
    if ack.get("reviewed_outside_scope") is True:
        return "reviewed"
    if ack.get("estimate_not_compared"):
        return "not-compared"
    if s5.get("repair_scope_state") in _SCOPE_STATE_KINDS:                       # FRAME IMPFIX11
        return _SCOPE_STATE_KINDS[s5["repair_scope_state"]]
    if s5.get("comparison_basis"):                                               # FRAME IMPFIX12: decided once, in comparison_caller
        return "elsewhere" if s5["comparison_basis"] == "NONE" else None
    return "elsewhere" if _leaves_out(s5) and not _any_carrier_line(sec) else None


_READ_LIMIT_WORDS = {
    "NOT_READ": "The carrier estimate could not be read automatically.",
    "LINES_NOT_LISTED": "Not every line read from the carrier estimate is included in this report.",
    "PARTLY_READ": "The carrier estimate was only partly read automatically.",                 # FRAME IMPFIX8: a limit of the tool
    "NOT_RECORDED": "It is not recorded whether every line of the carrier estimate is included in this report.",
}


def _read_limit_words(s):
    """FRAME IMPFIX7 (M3): why the estimate may hold more than this report compares. "" when nothing says so. Fixed text."""
    why = s.get("read_limit")
    return _READ_LIMIT_WORDS.get(why, _READ_LIMIT_WORDS["NOT_RECORDED"]) if why else ""


def _read_limit_note(s):
    why = _read_limit_words(s)
    return (f"<p class='note' data-read-limit='1'>{why} This comparison, with every quantity and difference in it, covers only the carrier "
            f"lines confirmed for this report. Nothing is concluded about any other part of the estimate.</p>" if why else "")


def _names_words(names):
    return e(names[0]) if len(names) == 1 else ", ".join(e(n) for n in names[:-1]) + " and " + e(names[-1])


_NOT_COMPARED_WORDS = {
    "NO_TEXT": "A carrier estimate was supplied, but its text could not be read automatically.",
    "NO_LINES": "A carrier estimate was supplied, but no line items could be read from it automatically.",
    "LINES_REMOVED": "A carrier estimate was supplied, but none of its lines was reviewed for this report.",
}


def _required_only_words(b):
    """FRAME IMPFIX13 (Owner rulings of December 25, 2026): why this ONE selected building is not compared. On hold only when lines are
    confirmed to it and all are undecided; a held line without a confirmed building is never said to be this building's."""
    n = b.get("held_lines") or 0
    if n:
        why = (("The only carrier line confirmed to it is" if n == 1 else f"All {n} carrier lines confirmed to it are")
               + " still held for a decision, so it is not compared and none of its items is counted as missing.")
        return f"The comparison for this building is on hold. {why} Its required scope is listed here."
    return ("No carrier line is confirmed for this building, so it is not compared and none of its items is counted as missing."
            + (" A held line listed above has no confirmed building, so it is not taken as a line for this one." if b.get("unassigned_held_lines") else "")
            + " Its required scope is listed here.")


def _required_scope_alone(s, kind, reason=None):
    """The required scope exactly as a report with no estimate states it, under one neutral note about the estimate."""
    limit = f" {_read_limit_words(s)}" if s.get("read_limit") else ""
    held = (" At least one carrier line is still held for a decision."                                           # FRAME IMPFIX11
            if s.get("carrier_lines_held") and not s.get("held_evidence") else "")                               # IMPFIX12: listed below instead
    apart = f"{limit}{held} Nothing is concluded about the carrier estimate."
    said = {"reviewed": "The supplied carrier estimate was reviewed. Its lines are for work outside this roof repair scope, so they are "
                        "not compared here.",
            # FRAME IMPFIX7 (Q-02): what was confirmed, and no word that the estimate was reviewed
            # FRAME IMPFIX11: true of a measured building that is not selected and of an excluded structure alike; the names follow by kind
            # FRAME IMPFIX13: lines that are all undecided are not the same as no line; the comparison is then on hold
            "elsewhere": ("Every carrier line " + ("recorded for this comparison" if s.get("all_lines_held") else
                                                   "confirmed to a building in this repair scope")
                          + " is still held for a decision, so the comparison is on hold. The required repair scope is shown, and none of its "
                            "items is counted as missing."
                          if s.get("all_lines_held") or s.get("selected_lines_held") else
                          "No confirmed carrier line is for a building in this repair scope, so no comparison is made here.")
                         + (f"{limit} Nothing is concluded about any other part of the estimate." if limit else ""),
            "empty-scope": "No repair work is selected in this repair scope, so there is no selected repair work to compare with the carrier "
                           "lines." + apart,
            "scope-unknown": "This repair scope lists no required item, and it is not recorded whether any repair work was selected. No "
                             "comparison is made." + apart,
            "scope-building-unknown": "It is not recorded which measured building this repair scope is for, so no comparison is made." + apart,
            "not-compared": _NOT_COMPARED_WORDS.get(reason, "A carrier estimate was supplied, but it was not compared.")
                            + " No comparison is made, and nothing is concluded about what it contains."}[kind]
    note = f"<p class='note' data-no-comparison='{kind}'>{said}{_left_out_words(s)}</p>" + _held_evidence_note(s, alone=True)
    title, inner = sec5_comparison(s["required_view"])
    return title, note + ("" if kind in ("empty-scope", "scope-unknown") else inner)       # FRAME IMPFIX11: no table without a row


def _with_building_words(v, labels):
    """FRAME IMPFIX6: a copy in which every building id shown or grouped by (`structure_id`) is that building's words. "" for one
    building, so nothing is printed for it. The renderer uses structure_id for nothing else."""
    if isinstance(v, dict):
        return {k: (labels.get(str(x or ""), "") if k == "structure_id" else _with_building_words(x, labels)) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_with_building_words(x, labels) for x in v]
    return v


def _dual_words(d):
    """FRAME IMPFIX26: the area and piece figures of the covering that compares by area, in its package's words. With more than one such covering
    registered the figures do not say whose they are, so none is named."""
    systems = [system_for_field_category(f) for f in dual_field_ids()]
    make = package_work(systems[0]).get("dual_note") if len(systems) == 1 else None
    area, pieces = d["comparison_quantity"], d["supporting_quantity"]
    return make(area, pieces) if make else (f"The covering is expressed as affected area {area} SQ. Pieces counted individually in this required scope: "
                                            f"{pieces} EA. Both figures are from this required scope.")


def sec5_comparison(s):
    """The comparison must DEMONSTRATE the divergence and let the reader conclude.

    It used to print the bare word "required" for every item the carrier omitted — 11 of 13 lines on
    a real claim. That is the TOOL drawing the conclusion, which is exactly what an adjuster pushes
    back on. It now states three facts and stops: HOW MUCH, the STANDARD that puts it in a proper
    repair, and that the carrier's estimate does not contain it. No "owed", no "should pay", no
    coverage language. THE ADJUSTER DRAWS THE CONCLUSION.
    """
    if s.get("mode") != "COMPARISON" and s.get("required_by_building"):
        # FRAME IMPFIX29 (Owner v2.538): one table for each building, each made by the same code from that building's own view; no row adds buildings
        return ("Required material scope", _withheld_note(s) + "".join(
            f"<h3 class='struct-heading'>{e(b.get('heading') or '')}</h3>" + sec5_comparison(b["view"])[1] for b in s["required_by_building"]))
    if s.get("mode") != "COMPARISON":
        # FRAME MB-01b Q2-VALLEY r1 (QA-Q4-r1a-U2): a canonical receipt-backed SQ figure (mixed / edge / valley reconciliation)
        # is stated at 4 dp, as its note states it; every other row keeps the pre-existing 2-dp formatting.
        _canon = [s.get(k) for k in ("mixed_rounding", "edge_rounding", "valley_rounding")]
        rows = "".join(f"<tr><td>{e(cname(r['category_id']))}</td>"
                       f"<td class='num'>{(_qty4 if _canonical_sq_row(r['category_id'], r.get('unit'), *_canon) else _qty)(r.get('quantity'), r.get('unit'))}</td>"
                       f"<td>{_cite(r)}</td></tr>" for r in s.get("required_scope", []))
        dual = ""
        if (s.get("shake_dual") or {}).get("comparison_quantity") is not None:
            d = s["shake_dual"]
            dual = f"<p class='note'>{e(_dual_words(d))}</p>"
        _mxr = s.get("mixed_rounding") if isinstance(s.get("mixed_rounding"), dict) else {}   # FRAME MB-01b Q2-VALLEY r1b:
        _var = s.get("valley_rounding") if isinstance(s.get("valley_rounding"), dict) else {}  # one field figure, checked
        for _c in sorted(set(_mxr) | {c for c, v in _var.items() if isinstance(v, dict) and v.get("kind") == "VALLEY_FIELD"}):
            _rows = [r for r in (s.get("required_scope") or []) if r.get("category_id") == _c]
            _field_recon_agreement(_c, _mxr.get(_c), _var.get(_c), _rows[0].get("quantity") if len(_rows) == 1 else None)
        if isinstance(s.get("mixed_rounding"), dict) and s["mixed_rounding"]:   # FRAME MB-01b R3c r1a: the canonical
            _mixed_required_scope_check(s["mixed_rounding"], s.get("required_scope") or [])   # FRAME MB-01b R3c r1b
            dual += "".join(f"<p class='note'>{e(_mixed_rounding_words(mr, cname(cat)))}</p>"   # mixed figures, explained
                            for cat, mr in sorted(s["mixed_rounding"].items()))
        if isinstance(s.get("edge_rounding"), dict) and s["edge_rounding"]:     # FRAME MB-01b Q4-EDGE r1: the canonical
            _edge_required_scope_check(s["edge_rounding"], s.get("required_scope") or [])   # edge figures, explained
            dual += "".join(f"<p class='note'>{e(_edge_rounding_words(er, cname(cat)))} "
                            f"{e('; '.join(_edge_item_words(i) for i in (er.get('items') or [])))}. Not priced; no "
                            f"estimating code is assigned.</p>"
                            for cat, er in sorted(s["edge_rounding"].items()))
        if isinstance(s.get("valley_rounding"), dict) and s["valley_rounding"]:   # FRAME MB-01b Q2-VALLEY r1: the canonical
            _valley_required_scope_check(s["valley_rounding"], s.get("required_scope") or [])   # valley figures, explained
            dual += "".join(f"<p class='note'>{e(_valley_rounding_words(vr, cname(cat)))} "
                            f"{e('; '.join(_valley_item_words(i) for i in _valley_recon_items(vr)))}. Not priced; no "
                            f"estimating code is assigned.</p>"
                            for cat, vr in sorted(s["valley_rounding"].items()))
        if isinstance(s.get("board_rounding"), dict) and s["board_rounding"]:     # FRAME MB-01b Q5-LAYERS r1: the canonical
            _board_required_scope_check(s["board_rounding"], s.get("required_scope") or [])   # board figures, explained
            dual += "".join(f"<p class='note'>{e(_board_rounding_words(br, cname(cat)))} "
                            f"{e('; '.join(_board_item_words(i) for i in (br.get('items') or [])))}. Not priced; not "
                            f"compared; no estimating code is assigned.</p>"
                            for cat, br in sorted(s["board_rounding"].items()))
        if any(str(r.get("category_id") or "").startswith("MODBIT_VALLEY_") for r in (s.get("required_scope") or [])) \
                and not (isinstance(s.get("valley_rounding"), dict) and s["valley_rounding"]):
            # a view that names valley plies without their reconciliation (a withheld comparison's fallback): said, not guessed
            dual += ("<p class='note'>The valley-assembly figures in this table are each facet's own line summed; their "
                     "canonical reconciliation (each run counted once from its unrounded area, and the field covering less "
                     "the valley channels) is not stated in this view, so no canonical valley figure is given here.</p>")
        return ("Required material scope",
                _withheld_note(s) +                                              # FRAME IMPFIX1
                "<table class='data cmp'><thead><tr><th>Item</th><th>Quantity</th>"
                "<th>Why it is in a proper repair</th></tr></thead>"
                f"<tbody>{rows}</tbody></table>{dual}")

    gap = s.get("gap", []) or []
    # ITEM 6 — the scale of the divergence, computed (never hardcoded).
    total_required = s.get("scope_line_count") or (len(s.get("required_scope") or []) or None)

    # PER-STRUCTURE §5: one comparison block per scoped structure, each rendered by the SAME builder as
    # the single-structure table (see _sec5_gap_body). The heading is the one §3 already uses, so the two
    # sections name the buildings identically. Present only for 2+ scoped structures; a single-structure
    # roof takes the else-branch and renders byte-identically.
    structure_gaps = s.get("structure_gaps") or []
    if len(structure_gaps) >= 2:
        parts = [_scope_note(s) + _read_limit_note(s) + _held_evidence_note(s)]  # FRAME IMPFIX2 / IMPFIX7 / IMPFIX12
        for b in structure_gaps:
            parts.append(f"<h3 class='struct-heading'>{e(b.get('heading') or '')}</h3>")
            if b.get("required_view"):                                           # FRAME IMPFIX12 / IMPFIX13: nothing settled to compare it with
                parts.append(f"<p class='note' data-required-only='1'>{_required_only_words(b)}</p>" + sec5_comparison(b["required_view"])[1])
                continue
            parts.append(_sec5_gap_body(s, b.get("gap") or [], b.get("scope_line_count"), include_footer=False))
        # The roof-level stated gaps + closing note render ONCE, after all blocks.
        gaps_html = ""
        for g in (s.get("stated_gaps") or []):
            gaps_html += f"<p class='note gap'>{e(g)}</p>"
        parts.append(gaps_html + _sec5_closing_note(s))
        return ("Required scope and carrier lines", "".join(parts))

    return ("Required scope and carrier lines",
            _scope_note(s) + _read_limit_note(s) + _held_evidence_note(s) + _sec5_gap_body(s, gap, total_required, include_footer=True))   # FRAME IMPFIX2 / IMPFIX7


def _withheld_note(s):
    """FRAME IMPFIX1: an estimate exists but was not compared: the reason and what to do. "" for every other report. Escaped."""
    w = s.get("comparison_withheld")
    if not isinstance(w, dict):
        return ""
    return (f"<p class='note'><strong>Carrier comparison withheld.</strong> {e(w.get('reason') or '')} "
            f"<strong>To complete it:</strong> {e(w.get('action') or '')}</p>")


def _scope_note(s):
    """FRAME IMPFIX2 (Owner decision 3): one short neutral sentence naming the structures this comparison does not cover. No line, no
    quantity, no reason, nothing about coverage. "" when every structure is covered. Escaped."""
    if not _leaves_out(s):
        return ""
    covers = _names_words(s["covered_buildings"]) if s.get("covered_buildings") else "the buildings in this repair scope"   # IMPFIX6
    return f"<p class='note'>This comparison covers {covers} only.{_left_out_words(s)}</p>"        # FRAME IMPFIX11: by kind


def sec6_evidence(s):
    """Photos are what make the field-measured shake dimensions defensible — not decoration.

    A photo may be supplied as a data URL / URL string, or as {"src": ..., "caption": ...}. Anything
    that is not an image source still renders as the old placeholder box, so existing callers and
    tests are unaffected.
    """
    captions = s.get("captions") or {}
    cards = []
    for p in (s.get("photos") or []):
        if isinstance(p, dict):
            src = str(p.get("src") or "")
            caption = str(p.get("caption") or captions.get(src, "") or "")
        else:
            src = str(p)
            caption = str(captions.get(p, "") or "")
        is_image = src.startswith("data:image") or src.startswith("http") or src.startswith("./")
        box = (f"<img class='photo-img' src='{e(src)}' alt='{e(caption or "Supporting photo")}' />"
               if is_image else f"<div class='photo-box'>[ photo: {e(src)} ]</div>")
        cards.append(f"<div class='photo'>{box}"
                     f"<div class='caption'>{e(caption) if caption else '&nbsp;'}</div></div>")
    photos = "".join(cards)
    # FRAME IMPFIX13: said only of scope lines that exist; the photos and their captions stand on their own
    bound = [] if s.get("no_required_items") else (s.get("citations") or [])
    return ("Supporting photos / evidence",
            f"<div class='photo-row'>{photos}</div>"
            + (f"<p class='note'>Authorities bound to scope lines: {', '.join(e(c) for c in bound)}</p>" if bound else ""))

def sec7_attachments(s):
    lis = "".join(f"<li>{e(label)}</li>" for label in s.get("included", []))
    # v66: honest acknowledgment that the WHOLE estimate was read. One line naming the non-roof trades
    # and the count; renders nothing when there are none. No pricing, no conclusions about them.
    ack = ""
    nr = s.get("non_roof_ack")
    if nr and (nr.get("exterior") or nr.get("interior")):
        # v67: the COUNTS the user actually asserted on page 3, split by side. No pricing, no
        # conclusions — a plain statement that the whole estimate was read.
        ext, inte = int(nr.get("exterior", 0)), int(nr.get("interior", 0))
        parts = []
        if ext:
            parts.append(f"{ext} exterior")
        if inte:
            parts.append(f"{inte} interior")
        joined = " and ".join(parts)
        total = ext + inte
        ack = (f"<p class='note'>The estimate also contains {joined} line item{'' if total == 1 else 's'}; "
               f"they are outside the roof scope and are not analyzed here.</p>")
    # FRAME WS03d (Director v2.406 N3, Owner approved): nothing here verifies that a document is actually attached, so the
    # section is a CHECKLIST of the submission package the user assembles outside this report, and it says so; it never
    # states that an estimate or document "is attached". The listed items are the user's own Page 3 selections, unchanged.
    return ("Submission package checklist",
            f"<ul>{lis}</ul>"
            "<p class='note'>These are the items listed for the submission package, which is assembled outside this "
            "report. This report does not attach them or verify that they are attached, and it does not contain or "
            "interpret their pricing.</p>"
            f"{ack}")

# ITEM 4 — the legend swatches are DERIVED from the SVG's own colour constants, so the picture and
# its key can never drift apart again. (They had: the SVG drew affected zones red while the legend
# showed the old stub's blue-grey, and transitions were drawn with no legend entry at all.)
SWATCH_CSS = (
    f".sw-affected{{background:{AFFECTED_FILL};border:1px solid {AFFECTED_STROKE}}}"
    f".sw-replaced{{background:{REPLACED_FILL};border:1px solid {REPLACED_STROKE}}}"
    f".sw-valley{{background:{VALLEY_STROKE}}}"
    f".sw-transition{{background:repeating-linear-gradient(90deg,{TRANSITION_STROKE},"
    f"{TRANSITION_STROKE} 3px,transparent 3px,transparent 6px)}}"
    f".sw-field{{background:{FACET_FILL};border:1px solid {FACET_STROKE}}}"
)


# ITEM 8 — §6 photo grid. TWO ACROSS, legible but compact: this document gets printed and PDF'd for
# an adjuster, and length works against it. No fixed pixel widths (they assume a screen and break on
# paper) — percentages and max-width only, so it scales to the page.
PHOTO_CSS = (
    # §6 evidence grid (v74.3). TWO PHOTOS PER ROW, each box filling HALF the usable page width, so an
    # adjuster / appraiser / attorney can read a caption and confirm it against a large, clear photo.
    # This is the sole authority for the photo grid — it overrides the base-CSS photo rules that
    # pinned each image to a tiny fixed width inside its half-page column.
    ".photo-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;"
    "margin:10px 0 6px;align-items:start}"
    # each photo + its caption is ONE unbreakable block: an image must never split across a page
    ".photo{width:auto;page-break-inside:avoid;break-inside:avoid;margin:0}"
    # THE BOX fills its half-page column (width:100%). THE IMAGE sits inside at its TRUE proportions and
    # is NEVER stretched: object-fit:contain fits the whole photo (no crop) without distortion, so a
    # portrait and a landscape shot both render honestly in equal side-by-side boxes. max-height caps a
    # tall portrait so it stays large-but-page-friendly; a wide landscape simply fills the column width.
    # Source photos are CompanyCam 1440x1920, so this size stays crisp — nothing is upscaled past source.
    ".photo-img{width:100%;height:auto;max-height:3.7in;object-fit:contain;display:block;"
    "background:var(--soft);border:1px solid var(--line);border-radius:4px}"
    ".photo .caption{font-size:12px;color:var(--ink);margin-top:7px;line-height:1.4;text-align:center}"
    # collapse to one column on a narrow SCREEN, without touching print
    "@media screen and (max-width:560px){.photo-row{grid-template-columns:minmax(0,1fr)}}"
    # PRINT/PDF is the real deliverable: keep the two-up grid and the unbreakable photo+caption blocks.
    "@media print{.photo-img{max-height:3.7in}.photo{break-inside:avoid;page-break-inside:avoid}}"
)

CSS = """
:root{--ink:#1f2733;--muted:#5b6573;--line:#d9dee5;--bg:#fff;--accent:#33485e;--soft:#f4f6f8;}
*{box-sizing:border-box}
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:var(--ink);
     line-height:1.5;margin:0;background:#eef1f4}
.page{max-width:820px;margin:24px auto;background:var(--bg);padding:40px 48px;
      box-shadow:0 1px 3px rgba(0,0,0,.08)}
.banner{background:#fff7e6;border:1px solid #f0d48a;color:#7a5b12;padding:8px 12px;
        border-radius:4px;font-size:13px;margin-bottom:24px}
h1{font-size:22px;margin:0 0 2px}
.sub{color:var(--muted);font-size:13px;margin:0 0 28px}
/* Layout A — the sender's logo sits upper-left, inline with the header; title + subtitle to its
   right. Rendered only when a logo was uploaded (page 1, stored in localStorage); with no logo the
   header degrades to the plain h1 + subtitle it has always been. The logo is a transparent PNG shown
   at a 72px height (a floor: the "ROOFING LLC" band stops being legible below ~56px) with the width
   following the aspect ratio, and sits on the page background — never in a white box. */
.rpt-header{display:flex;align-items:center;gap:18px;margin:0 0 28px;min-height:72px}
.rpt-logo{height:72px;width:auto;max-width:360px;display:block;flex:0 0 auto;background:transparent}
.rpt-headings{min-width:0}
.rpt-headings h1{margin:0 0 2px}
.rpt-headings .sub{margin:0}
h2{font-size:15px;letter-spacing:.02em;text-transform:uppercase;color:var(--accent);
   border-bottom:2px solid var(--accent);padding-bottom:6px;margin:32px 0 14px}
table{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0}
table.kv th{text-align:left;width:38%;color:var(--muted);font-weight:600;vertical-align:top;
            padding:5px 10px 5px 0}
table.kv td{padding:5px 0}
table.data th{background:var(--soft);text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);font-size:13px}
table.data td{padding:8px 10px;border-bottom:1px solid var(--line)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.note{color:var(--muted);font-size:13px}
.opnote{color:var(--muted);font-size:13px;margin-top:6px;line-height:1.45}
.callout{background:var(--soft);border-left:3px solid var(--accent);padding:10px 14px;margin:12px 0}
.diagram-full.has-svg{background:#fff;border:1px solid var(--line);padding:8px;min-height:0}
.roof-svg{width:100%;height:auto;display:block;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.photo-img{width:100%;height:auto;display:block;border:1px solid var(--line);border-radius:4px}
.code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11px;color:var(--muted);
      background:var(--soft);border:1px solid var(--line);border-radius:3px;padding:1px 5px;margin-left:6px}
.diagram-full{background:repeating-linear-gradient(45deg,#f4f6f8,#f4f6f8 10px,#eef1f4 10px,#eef1f4 20px);
   border:1px solid #c2cad4;border-radius:6px;height:420px;display:flex;align-items:center;
   justify-content:center;color:#8a94a3;font-size:14px;margin:8px 0}
.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin:6px 0 10px}
.legend i.sw{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:5px;vertical-align:middle;-webkit-print-color-adjust:exact;print-color-adjust:exact}

/* the photo grid lives entirely in PHOTO_CSS (loaded last) — v74.3. Only the non-image fallback box
   and a generic caption remain here; .photo-row / .photo sizing must NOT be redefined here or it will
   fight the grid (a hard fixed pixel width on the photo card is what shrank every evidence photo). */
.photo-box{background:var(--soft);border:1px dashed #c2cad4;border-radius:4px;height:110px;
   display:flex;align-items:center;justify-content:center;color:#8a94a3;font-size:12px}
.caption{font-size:12px;color:var(--muted);margin-top:4px}
ul{margin:8px 0;padding-left:20px}
.foot{margin-top:36px;border-top:1px solid var(--line);padding-top:12px;color:var(--muted);font-size:12px}
.lead{background:var(--soft);border:1px solid var(--line);border-radius:6px;padding:14px 18px;margin:0 0 12px}
.lead h2{margin-top:0;border:none}
/* PRINT/PDF is the real deliverable. Browsers drop background colours when printing to save ink,
   which silently ate the pure-background legend swatches (valley, transition) and lightened the §4
   affected-area SVG fills. print-color-adjust:exact forces every coloured surface to print as drawn. */
@media print{
  .legend i.sw,.sw-affected,.sw-replaced,.sw-valley,.sw-transition,.sw-field,
  .roof-svg,.roof-svg *,.diagram-full,.diagram-full.has-svg{
    -webkit-print-color-adjust:exact;print-color-adjust:exact}
}
"""

# Report identity is DATA, not a hardcoded assumption. The banner is driven by
# report_context["kind"]; nothing in the renderer presumes a specific fixture.
#   SEED_VALIDATION  — the all-six-state seed oracle (facet D) coverage report
#   YAGER_VALIDATION — the full Yager integration fixture
#   PRODUCTION       — a real claim (no validation/prototype banner)
#   None / unknown   — neutral validation/sample banner (no fixture assumption)
def _report_banner(report_context):
    rc = report_context or {}
    kind = rc.get("kind", "VALIDATION_GENERIC")
    detail = rc.get("detail", "")
    if kind == "PRODUCTION":
        return ""  # real claim: no validation banner at all
    if kind == "SEED_VALIDATION":
        text = ("VALIDATION — Module&nbsp;2/3 seed oracle (facet&nbsp;D). Not a real claim; "
                "this fixture deliberately exercises all six comparison states for "
                "renderer/state coverage.")
    elif kind == "YAGER_VALIDATION":
        ref = f" ({e(detail)})" if detail else ""
        text = (f"VALIDATION — full Yager integration fixture{ref}. Not a real claim; "
                "quantities are engine-derived validation values from the selected "
                "repair events.")
    else:  # VALIDATION_GENERIC — safe default, makes NO fixture/facet assumption
        text = ("VALIDATION / sample output — not a real claim. Layout is a standardized "
                "template; quantities are validation data.")
    return f'<div class="banner">{text}</div>'


def _report_header(mode, logo_data_uri=None, prepared_by=None, withheld=False, no_comparison=None, heading=""):
    """Layout A header. The subtitle is the mode label plus the typed attribution — the developer
    string 'standardized report template (Module 3 v0.1)' is gone. With no 'Prepared by' entered the
    mode label prints alone (never a placeholder). A logo renders only when a real image data URI was
    provided; with none, the header is the plain h1 + subtitle it has always been (clean degradation,
    no empty box). Any too-small warning lives on screen (page 1) — never in the report."""
    mode_label = "Comparison report" if mode == "COMPARISON" else "Required-scope-only report"
    if withheld and mode != "COMPARISON":                                        # FRAME IMPFIX1
        mode_label = "Required scope only: carrier comparison withheld"
    if no_comparison and mode != "COMPARISON":                                   # FRAME IMPFIX5 (F05) / IMPFIX6 (R07)
        # FRAME IMPFIX8: the review is stated once, in the section 5 note (_required_scope_alone), so the header stays neutral
        mode_label = ("Carrier estimate not compared" if no_comparison in ("empty-scope", "scope-unknown")      # FRAME IMPFIX11
                      else "Required scope only: carrier estimate not compared" if no_comparison in ("not-compared", "scope-building-unknown")
                      else "Required scope only")
    prep = (prepared_by or "").strip()
    sub = f"{e(mode_label)} &middot; Prepared by {e(prep)}" if prep else e(mode_label)
    title_line = f"<h1>{e(heading)}</h1>"                                        # FRAME IMPFIX26: with and without a logo, the generated identity
    sub_line = f'<p class="sub">{sub}</p>'
    has_logo = isinstance(logo_data_uri, str) and logo_data_uri.startswith("data:image/")
    if has_logo:
        alt = f"{prep} logo" if prep else "Report logo"
        return (f'<header class="rpt-header">'
                f'<img class="rpt-logo" src="{e(logo_data_uri)}" alt="{e(alt)}">'
                f'<div class="rpt-headings">{title_line}{sub_line}</div></header>')
    return f'{title_line}{sub_line}'


def to_html(rendered, mode, title, report_context=None,
            logo_data_uri=None, prepared_by=None, shake_measurements=None):
    sec = rendered["sections"]
    _alone = _no_comparison_kind(sec, mode)                                      # FRAME IMPFIX5 (F05)
    if _alone:
        mode = "REQUIRED_SCOPE_ONLY"
    _why = ((sec.get(2) or {}).get("acknowledged") or {}).get("estimate_not_compared")
    _labels = (sec.get(3) or {}).get("building_labels")                          # FRAME IMPFIX6: no building id is printed
    if _labels:
        sec = {k: (_with_building_words(v, _labels) if k in (3, 5) else v) for k, v in sec.items()}
    argument = (sec.get(0) or {}).get("argument")
    # FRAME IMPFIX26: one generated identity for the heading, the document (and so the print) title and the saved file's name. A title the caller supplies
    # is added after it, never dropped; only a fixed name a package lists as an old default is not a supplied title.
    identity = _work_of(sec.get(3) or {})["identity"]
    supplied = str(title or "").strip()
    title = identity["heading"] + (f" \u2014 {supplied}" if supplied and supplied not in legacy_titles() else "")
    lead = (f"<div class='lead'><h2>Summary of required work</h2><p>{e(argument)}</p></div>"
            if argument else "")
    ordered = [sec1_claim(sec.get(1, {}), mode),
               None if _alone else sec2_carrier_summary(sec.get(2)),          # None in required-scope-only -> dropped
               sec3_shake_analysis(sec.get(3, {}), shake_measurements),
               sec4_diagram(_sec4_with_splice(sec.get(4, {}), sec.get(3, {}))),   # FRAME MB-01b R3a-OS r1
               _required_scope_alone(sec.get(5, {}), _alone, _why) if _alone else sec5_comparison(sec.get(5, {})),   # FRAME IMPFIX5
               sec6_evidence(sec.get(6, {})),
               sec7_attachments(sec.get(7, {}))]
    body = lead + "\n".join(f"<h2>{i} &middot; {e(t)}</h2>{inner}"
                            for i, (t, inner) in enumerate((p for p in ordered if p), start=1))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>
<meta name="report-file-name" content="{e(identity["file_name"])}">
<style>{CSS}{SWATCH_CSS}{PHOTO_CSS}</style></head><body><div class="page">
{_report_banner(report_context)}
{_report_header(mode, logo_data_uri, prepared_by, bool((sec.get(5) or {}).get("comparison_withheld")), _alone, identity['heading'])}
{body}
<div class="foot">This report presents repair scope, quantities, existing materials, and repair
impacts. It does not interpret coverage, state what is owed, or decide approval or denial.</div>
</div></body></html>"""

def build_samples():
    """Sample generation moved out of production renderer.

Production callers pass already-projected inputs to render()/to_html(); validation
fixtures live in the regression suite, not in this production renderer.
"""
    raise RuntimeError("build_samples requires a validation fixture harness; production rendering uses module3_caller.build_module3_inputs")


if __name__ == "__main__":
    print("MODULE 3 REPORT PROTOTYPE RENDERER\n" + "="*40)
    build_samples()
