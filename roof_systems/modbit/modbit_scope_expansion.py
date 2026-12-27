#!/usr/bin/env python3
"""
roof_systems/modbit/modbit_scope_expansion.py — MODBIT's scope engine (FRAME v106.4)
====================================================================================
The package's `expand_scope`, as registered with core. Core ASKS the registry for it
(get(system_id).expand_scope) and never imports it by name — bridge 6, retired at v104b.

WHAT IT EMITS: exactly ONE line, the field covering, in SQ.

  Joseph, 2026-11-01: "Measured in SQ — all 3 systems." And: "The entire system (base and cap sheet for
  MODBIT) is included." So one SQ line carries base + cap, and there is no second field line to add.

WHY NO TEAR-OFF LINE, even though MODBIT's tear-off id (`BIRMV`) is captured. MEASURED on this tree: a Yager
full replacement of all 22 roof facets emits 13 lines and **not one of them is FIELD_TEAROFF** — no package
emits it and nothing in the assembly does. Tear-off lives on the CARRIER side only (`carrier_layer_a`'s
`tear\\s*-?\\s*off|remove\\s*roof` rule) and the comparison reads it there. A MODBIT tear-off line would be the
only one of its kind in the required scope, with no counterpart rule on the shake side to compare against.
The house pattern decides this, not the id's availability.

WHY NO EDGE LINES AT ALL, and why that is a decline rather than an oversight. MEASURED: on a Yager
replacement with F10/F11 declared MODBIT, core calls this engine 13 times — twice with facet area
(is_replacement=True) and **11 times with affected_SF == 0.0 and a single Edge** (the non-valley edges of its
two facets: 6 STEPFLASH, 1 RIDGE, 2 RAKE, 2 EAVE). Every one of those 11 returns nothing, for three separate
reasons, none of which is "not got to it yet":

  * EAVE / RAKE -> DRIP_EDGE is system-agnostic metal that MERGES like kind, and the rule that decides it is
    the 95% continuous-run rule. That threshold ALREADY EXISTS IN TWO COPIES — `transition_events.py:144` and
    wood_shake's `module2_scope_expansion.py:55`, the core one carrying a comment that it duplicates the
    other. A third copy here is the failure this codebase keeps collapsing (entry 87; v105.1's five copies of
    the fall basis). The edge rules move to CORE as one copy with two callers, in the build that needs them.
  * STEPFLASH / FLASHING -> the 12" membrane leg (wall LF x 1 ft, into field SQ — Joseph: "The flat roof
    membrane acts as the flashing", so it is field membrane, not a flashing item). AUTO, and it belongs with
    the metal that terminates it, which needs the `counter` and `parapet` Xactimate searches. Shipping the
    leg without its termination would put half a wall treatment in the report.
  * RIDGE -> a membrane has no ridge cap. Yager's L56 is a 33 LF ridge with MODBIT on BOTH sides (measured:
    F10 and F11 share L56, a RIDGE, not a valley), and what caps a continuous run spanning two coverings is
    Joseph's open per-run cap-material question (roadmap item 7). Emitting nothing is right; emitting a
    guess is not.

So on Yager this engine's whole output is F10's and F11's field area. Every quantity that STOPS being billed
because those facets are no longer shake is listed in v106.4's prompt with its number, and the three that are
GAPS rather than corrections are named there and in the ledger.

THE VALLEY DISTURBANCE lives in modbit_geometry.py, and refuses by name: see its docstring.
"""
from scope_contract import CAP_THRESHOLD, ScopeLine, SYSTEM_BOUNDARY
from scope_contract import (FieldMaterialReceipt as _FMR, FIELD_ROLE_OWN_AREA as _OWN,   # FRAME MB01d-K9 r1e C4: each field
                            FIELD_ROLE_MIXED_TIE_IN as _MIXED, FIELD_ROLE_ADDITIONAL as _ADD)  # line says what it is, at source
from scope_contract import field_run_id as _field_run_id, field_run_anchor as _field_run_anchor   # FRAME MB01d-K9 r1e C5: the one run identity
# FRAME v106.6d: the cut-back is DERIVED from this package's own declared setback, so the carve and the
# patch read ONE number. Asking the registry rather than importing modbit_geometry directly keeps the single
# source of truth at the declaration, and avoids this module importing its own package's geometry.
from roof_systems import appurtenance_clearance_in as _declared_clearance_in
from shared_category_registry import skylight_operation as _skylight_operation
from shared_category_registry import appurtenance_carves as _appurtenance_carves   # FRAME MB-01b R4a-C0: THE carve authority

from modbit_categories import FIELD_CATEGORY_ID, PATCH_CATEGORY_ID, SYSTEM_ID
from modbit_categories import ADDITIONAL_BASE_SHEET_CATEGORY_ID   # FRAME MB-01b S1
from modbit_categories import REPAIR_BASE_SHEET_CATEGORY_ID, REPAIR_CAP_SHEET_CATEGORY_ID   # FRAME MB-01b R4b r1
from modbit_categories import PARAPET_FLASHING_CATEGORY_ID                                  # FRAME MB-01b R5b r1
from modbit_categories import EDGE_STRIPPING_PLY_CATEGORY_ID                                # FRAME MB-01b Q4-EDGE r1
from modbit_categories import (VALLEY_BASE_SHEET_CATEGORY_ID, VALLEY_CAP_SHEET_CATEGORY_ID,  # FRAME MB-01b Q2-VALLEY r1
                               VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID)
from fractions import Fraction as _Fr                                                       # FRAME MB-01b R5b r1: exact area
# FRAME MB-01b S1: the strip width is read through the registry, from THIS package's own declaration (modbit_geometry),
# exactly as the cut-back reads the declared clearance above — one declaration, no second copy of 18.
from roof_systems import pitch_break_reinforcement_in as _declared_reinforcement_in

# ---- FRAME ARC-04a: the three membrane detail values, MOVED HERE from core/contracts/scope_contract.py ----------
# Unchanged in value, unit and meaning; this module is, and was, their only reader. They sat in core because the
# ruling below calls them the flat FAMILY's (MODBIT, TPO, EPDM) rather than one package's, and a package cannot
# import another. ARC-04a does NOT decide that family question: with MODBIT the only membrane package, the values
# live with the implementation that bills them. Whether a future TPO / EPDM package shares them, and through
# what seam, is an owner decision for the build that adds that package — not a shared constant kept in core.
# The comments below are carried over verbatim from scope_contract.
# ---- FRAME v106.6: THE FLAT-ROOF DETAIL CONSTANTS, here for the reason CAP_THRESHOLD is here ------
# Joseph, 2026-11-04, ruling the appurtenance detail: "your proposals are good for the MODBIT and really for
# TPO and EPDM as well." These numbers are therefore NOT any system's. They are the detail's and Xactimate's,
# identical across MODBIT, TPO and EPDM, and a package cannot import another package — so a copy in each
# flat package as it is written is the failure this file was opened to fix one version ago.
#
# They do NOT contradict Finding 1 of the line-items doc ("a shared flat-roof profile struct would be wrong
# four times out of four"). That rules on PROFILES — application method, ply count, attachment, thickness —
# which genuinely differ per system. A 6in cut-back and a 4in curb do not.

# The vertical membrane leg. The SAME 12in at a wall (v106.5) and up a chimney chase (Joseph, 2026-11-04: "you flash it with
# MODBIT like you do with walls"). FRAME MB-01b R5b r1 (PRE-R5Q1-F4): NOT at a parapet — Owner Q1 item 3 supersedes the earlier
# reading: an estimator-designated parapet run is flashed up its full inside height (wall_assembly_scope below), which REPLACES
# that run's ordinary 12in leg.
MEMBRANE_LEG_FT = 1.0

# A skylight curb is a MINIMUM of 4 inches, and the leg stops there — "the curb is usually 4", so the leg
# isn't as big, before the skylight goes over the curb". Minimum, so this under-states a taller curb and
# can only err toward the carrier, which is the same property the blank-sidewall default relies on.
MEMBRANE_SKYLIGHT_CURB_FT = 4.0 / 12.0

# THE CUT-BACK. Joseph's repair method: 12 inches added to BOTH dimensions, for a 6in cut-back on all sides.
# His worked example is this constant's test: a 2ft x 2ft skylight gives a 3ft x 3ft footprint = 9 SF.
# The quantity INCLUDES the appurtenance's own footprint — it is the cut-out rectangle, not a collar.
# FRAME v106.6d: MEMBRANE_CUTBACK_FT IS GONE, and that is a correction of a lie QA shipped.
# v106.6c's comment in modbit_geometry.py claimed "ONE number, declared once, read by the carve and by the
# patch" and its prompt said the two "now cannot disagree". Both were false: the carve read the package's
# declared appurtenance_clearance_in (6 in) while the patch read THIS constant (1.0 ft). They agreed in
# value — 2 x 6 in is 1 ft — and nothing derived either from the other, so a change to one moved only its
# own side. The builder found it, QA confirmed it by reading the shipped code, and ledger entry 129 records
# it as QA error 77. The cut-back is now DERIVED from the declared clearance in modbit_scope_expansion, so
# the sentence is true for the first time and there is one declaration instead of two.

# The patch bands, in SF PER PATCH, billed EACH (Joseph: "It's each. So it gives you 1 each for a 4SF
# patch"). Xactimate's, identical on `SPLYPT*` (single-ply) and `RUBPT*` (rubber), so they are the flat
# family's and not a package's. Ordered LARGEST FIRST because that is the order the multiple-patch rule
# fills in, and a band list that is sorted the other way would read as ascending and fill wrongly.
MEMBRANE_PATCH_BANDS = (15.0, 9.0, 4.0)

# The membrane turned up a wall: 12 inches, as one foot, because the field line is in SQ.
WALL_LEG_FT = 1.0
# The edge types that ARE a wall. STEPFLASH is a sidewall the roof runs into; FLASHING is an end wall.
# A PARAPET is not an edge type and is not in this set: the XML carries no parapet type, so a parapet is never inferred from
# geometry. FRAME MB-01b R5b r1: the ESTIMATOR designates a STEPFLASH / FLASHING wall run as a parapet (a designation, not an edge
# type), and wall_assembly_scope then bills its full-height assembly in place of the ordinary leg (PRE-R5Q1-F4 corrected).
WALL_EDGE_TYPES = ("STEPFLASH", "FLASHING")
# Where continuous metal runs at the roof's lower and raking edges.
DRIP_EDGE_TYPES = ("EAVE", "RAKE")

# The scope TEXT, which is FRAME's own and not a selector code (Joseph, binding: "Symbility (Cotality) have
# similar items but can be named different"). Deliberately UNQUALIFIED: Xactimate's `BI` "Modified bitumen
# roof" is itself the unqualified item, and the application method (cold adhesive `BIC`, hot mopped `BIM`,
# self-adhering `BISA`) is a profile axis this interface does not carry — M1Interface holds one claim-level
# profile (entry 109), and a per-system profile is its own build. Emitting the unqualified line asserts only
# what the user declared: that this facet is modified bitumen. It does not GUESS a method, which would change
# a priced line.
FIELD_ITEM = "Modified bitumen roof"

# Not CSSB — that authority is wood shake's. A membrane's field quantity rests on the manufacturer's own
# installation instructions for a base-and-cap system; FRAME states the basis without citing a document
# number it has not verified.
FIELD_CITATION = "Manufacturer installation instructions — base and cap sheet system"

# The leg's own description and authority. The text states the DERIVATION — wall LF x 12 inches — so the
# quantity is checkable from the diagram without reading this file, and says in its own words that the
# membrane is the flashing, which is why no separate wall-flashing item appears beside it.
WALL_LEG_ITEM = "Modified bitumen roof — 12″ membrane leg at wall (the membrane IS the flashing)"
WALL_LEG_CITATION = ("Manufacturer 12″ vertical termination — wall LF × 1 ft, billed as field "
                     "membrane, not as a flashing item")

# FRAME v106.3b — THE CROSS-SYSTEM TIE-IN. The membrane does not stop at the boundary: it runs UP the
# neighbouring steep slope and under its first three courses, so the area it covers there is membrane this
# package installs on a surface the flat facet does not contain. The text states the derivation — boundary LF
# × the extent core measured — so the quantity is checkable from the diagram without reading this file.
#
# BILLED AS FIELD SQ, IN ITS OWN ROW, exactly as the 12″ wall leg is (v106.5), and for the same two reasons:
# it is the same material and the same billed item, so it takes the same category id, unit and gate; and it
# is area BEYOND the facet's own, so summing it into the facet row would make the field quantity exceed
# EagleView's facet area with nothing on the page saying why. The aggregation key includes the item text, so
# a distinct description keeps it a traceable row that shares the id. Joseph's open question of 2026-11-01
# was whether this is additional field SQ or a separate transition line; the wall leg settled the same
# question the same way one build earlier, and answering it differently here would put two shapes of the one
# answer in one package.
TIE_IN_ITEM = "Modified bitumen roof — membrane run up the steep slope under the first 3 courses at the system boundary"
TIE_IN_CITATION = ("Mule-Hide MH-MB-WFT06 note 2 / Carlisle U-13E note 1 — membrane extended under the first "
                   "3 courses; boundary LF × the top of the 3rd course of the abutting covering")


# ---- FRAME MB-01b S1: THE PITCH-BREAK REINFORCEMENT — ONE ADDITIONAL BASE-SHEET PLY ---------------------------------
# Owner field ruling MB-01 Q3 (2026-11-25) and Owner category ruling (2026-11-25: "Yes. Create an additional base sheet
# category"). At a non-valley pitch break between two MODBIT facets that are BOTH replaced, one strip of base sheet,
# centred on the break, 9 in each side, installed on the base sheet and under the cap sheet (OD-R3-1L, 2026-11-29: sandwiched
# between the two, like a metal flange). It is a BASE-ONLY ply, so it is billed
# under ADDITIONAL_BASE_SHEET_CATEGORY_ID and never under FIELD_CATEGORY_ID, whose line is the whole base-and-cap system:
# billing it there would price one ply at the two-ply rate and fold it into the field comparison.
#
# THE OPERATION IS AN INSTALLATION OF A NEW, ADDITIONAL LAYER. There is no extra existing ply being torn off, hauled or
# disposed of for this strip, and the text says so; nothing here carries a removal. No estimating code is attached
# (xact_code None): the Owner's Xactimate evidence ties `RFG BISAABS +` (additional self-adhering base sheet, material
# and installation labor, no removal) to a CONFIRMED self-adhering `RFG BISA` assembly, and this package does not yet
# capture the installation method (the field line is deliberately unqualified, see FIELD_ITEM). `RFG BISAABS &` adds
# removal and disposal components and is never the item for a new strip. Prices are price-list data and never code.
REINFORCEMENT_ITEM_FMT = ("Modified bitumen roof \u2014 additional base sheet: {w:g}\u2033 pitch-break reinforcement strip, "
                          "new ply installed (no removal)")
# FRAME MB-01b R3a-OS r1 (Owner OD-R3-1L, 2026-11-29): the strip is SANDWICHED — installed on the base sheet and under the cap
# sheet, like a metal flange. The R3a r1 words "normal base and cap courses continue over it" read as the base sheet running over
# the strip and are corrected here (and in the width-neutral variant below). The quantity is unchanged.
REINFORCEMENT_CITATION_FMT = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 one additional base-sheet ply centred on "
                              "the pitch break, {h:g} in each side; pitch-break LF \u00d7 {w:g} in, once per break; "
                              "installed on the base sheet and under the cap sheet (OD-R3-1L)")


# FRAME MB-01b R3a r1 (Owner build authorization 2026-11-28; Owner MB-01 Q3 and OD-R3-1C): the strip's width is editable
# 12–18 in inclusive, default the declared 18 in. Core validates and confirms the estimator's answer (transition_events §1g,
# REINFORCEMENT_WIDTH_MIN_IN / _MAX_IN — the R3a regression compares this copy with core's) and hands it on the Transition
# (reinforcement_width_in, None = the default). The strip supports the membrane at the change of plane so it does not
# bridge; it is not the one-sided seam cut-back (a separate requirement — FRAME MB-01b R3a-OS r1, _splice_lines) and is never a convex break's
# treatment (core holds every convex break it does not release; a released convex run is split off before the strip and billed
# as its four directional overlap layers — FRAME MB-01b R3b r1, _convex_lines).
REINFORCEMENT_WIDTH_RANGE_IN = (12.0, 18.0)
# When ONE call carries strips of MORE THAN ONE width, every line it emits cites this width-neutral derivation instead of its own
# width's: the comparison states one row per category and shows ONE line's citation beside the pooled quantity (the inherited
# category-level citation, QA-R5b-r1a-F1's class), and "pitch-break LF × 18 in" beside a quantity that includes a 12 in strip
# would be a false supporting calculation. With one width (every S1 claim, every default claim) the citation is exactly S1's.
REINFORCEMENT_CITATION_MIXED = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 one additional base-sheet ply centred on each "
                                "pitch break, half its width each side; pitch-break LF \u00d7 that strip's own width (stated in "
                                "its item, 12\u201318 in, a changed width confirmed by the estimator), once per break; "
                                "installed on the base sheet and under the cap sheet (OD-R3-1L)")


def _reinforcement_lines(iface):
    """The additional-base-sheet lines for the released pitch-break transitions core handed this package — ONE line per
    distinct strip width, in order of first appearance; [] when there are none. With every width the default (no answer)
    this is exactly S1's one line. Each line: that width's breaks' summed `edge_total_LF` × width / 12 SF -> SQ, 4 dp.

    A width outside REINFORCEMENT_WIDTH_RANGE_IN, or one that is not a finite number, is impossible input (core holds every
    unconfirmed / invalid answer by name) and RAISES — it is never clamped or replaced by the default."""
    trs = list(getattr(iface, "transitions", None) or ())
    groups = {}                                # width (None = the declared default) -> its breaks, first appearance order
    for t in trs:
        w = getattr(t, "reinforcement_width_in", None)
        if w is not None and (isinstance(w, bool) or not isinstance(w, (int, float)) or w != w
                              or not (REINFORCEMENT_WIDTH_RANGE_IN[0] <= float(w) <= REINFORCEMENT_WIDTH_RANGE_IN[1])):
            raise ValueError(f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package with reinforcement width {w!r}, "
                             f"outside the {REINFORCEMENT_WIDTH_RANGE_IN[0]:g}\u2013{REINFORCEMENT_WIDTH_RANGE_IN[1]:g} in the "
                             f"Owner rule allows; core must hold such an answer (transition_events \u00a71g).")
        # FRAME MB-01b R3a-OS r1 (QA-R3a-r1-F2 / DIR-R3a-r1-W1, authorized correction): a validated width EQUAL to the declared
        # default is the default — one canonical group — so an explicit 18 in and an absent (default) strip are pooled into
        # ONE line (0.1016 SQ, never 0.1017 from two separately rounded lines). Core has already refused every invalid,
        # unconfirmed, conflicting and stale answer; nothing else is normalized.
        _dflt = _declared_reinforcement_in(SYSTEM_ID)
        key = None if (w is None or (_dflt is not None and float(w) == float(_dflt))) else float(w)
        groups.setdefault(key, []).append(t)
    mixed = len(groups) > 1
    out = []
    for width, part in groups.items():
        ln = _reinforcement_line(iface, width_override=width, only=part,
                                 citation=REINFORCEMENT_CITATION_MIXED if mixed else None)
        if ln is not None:
            out.append(ln)
    return out


def _reinforcement_line(iface, width_override=None, only=None, citation=None):
    """The one additional-base-sheet line for the pitch-break transitions core handed this package, or None.
    FRAME MB-01b R3a r1: `width_override` — a validated width group's width (inches); None = the declared default (S1);
    `only` — that group's transitions (None = every transition on the interface, S1's call); `citation` — the width-neutral
    citation when the call carries more than one width (None = this width's own, S1's text).

    Core hands a MODBIT transition here ONLY after transition_events.transition_hold released it: both facets MODBIT and
    BOTH replaced, no metal recorded beyond None / Membrane (MB-01b S1). Anything else is impossible input and RAISES,
    named, rather than being billed: a transition that is not on a replaced pair (`replaced` False) or that is a Path-B
    damage event (`selected` True) has no Owner rule on a membrane. The run is `edge_total_LF`, the whole break, once —
    core builds one Transition per physical edge (structural de-dupe) and both sides are torn off."""
    trs = list(getattr(iface, "transitions", None) or ()) if only is None else list(only)
    if not trs:
        return None
    for t in trs:
        _sm = getattr(t, "splice_mode", None)
        if _sm not in SPLICE_RELEASED_MODES:          # FRAME MB-01b R3a-OS r1: only a both-replaced or released one-sided mode
            raise ValueError(f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package with splice mode {_sm!r}; only "
                             f"{list(SPLICE_RELEASED_MODES)} are released by core (transition_events \u00a71h).")
        if not bool(getattr(t, "replaced", False)) or bool(getattr(t, "selected", False)):
            raise ValueError(
                f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package that the S1 release does not cover "
                f"(replaced={getattr(t, 'replaced', None)!r}, selected={getattr(t, 'selected', None)!r}, "
                f"edge_total_LF={getattr(t, 'edge_total_LF', None)!r}). Only a break whose two facets are both "
                f"replaced is computed; every other one is held by transition_events.transition_hold.")
    width_in = _declared_reinforcement_in(SYSTEM_ID)
    if width_in is None:
        raise ValueError(f"FRAME: the '{SYSTEM_ID}' package received a pitch transition but declares no reinforcement "
                         f"width; core must hold such a break (transition_events.transition_hold).")
    if width_override is not None:
        width_in = float(width_override)       # FRAME MB-01b R3a r1: validated by _reinforcement_lines and by core
    lf = sum(float(t.edge_total_LF) for t in trs if float(t.edge_total_LF) > 0)
    if lf <= 0:
        return None
    sf = lf * float(width_in) / 12.0
    return ScopeLine(REINFORCEMENT_ITEM_FMT.format(w=float(width_in)), ADDITIONAL_BASE_SHEET_CATEGORY_ID,
                     round(sf / 100.0, 4), "SQ", "AUTO",
                     (citation if citation is not None
                      else REINFORCEMENT_CITATION_FMT.format(w=float(width_in), h=float(width_in) / 2.0)),
                     xact_code=None, material_profile_id=SYSTEM_ID)


# ---- FRAME MB-01b R3a-OS r1: THE ONE-SIDED CONCAVE SPLICE (Owner build authorization 2026-11-29) ---------------------------
# Owner Q-OS-1..8, OD-R3-1C / OD-R3-1L and the ratified dimensional interpretation. Core (transition_events §1h + the assembly's
# safeguards) has released the break, measured the retained facet's clipped bands on its own slope plane and confirmed the
# estimator's bound answer (retained membrane sound / dry / compatible; existing rake drip edge cut at the cutback and the
# segment replaced). This package owns the WORDS and the LINES: on the run's lead Transition only —
#   * MODBIT_REPAIR_BASE_SHEET: the new base sheet on the retained facet, from the break to the 12 in cut line (the old base
#     sheet removed to the same line is stated as a fact, never priced);
#   * MODBIT_REPAIR_CAP_SHEET: the new cap sheet to 18 in, 6 in past the cut onto the retained cap (the old cap removed to the
#     12 in line, a fact);
#   * DRIP_EDGE: the rake drip-edge segments cut at the 12 in cutback and replaced — a line of its OWN text, so it never merges
#     with (or relabels) the ordinary drip edge.
# The strip is billed for every released break by _reinforcement_lines (same width rules). Each splice line names its run and
# retained facet, so two runs never merge and a field repair's line (same category, its own words) is never confused with it.
# No price, estimating code, selector, waste or extra lap. Impossible input RAISES (core validated it).
SPLICE_RELEASED_MODES = (None, "LOWER_ONLY", "UPPER_ONLY")
SPLICE_BASE_ITEM_FMT = ("Modified bitumen roof \u2014 pitch-break splice {run} ({where}): new base sheet on retained {ret}, "
                        "from the pitch break to the 12\u2033 cut line, {sf} SF \u2014 the existing base sheet removed to "
                        "the same cut line, {rsf} SF (a fact, not priced)")
SPLICE_CAP_ITEM_FMT = ("Modified bitumen roof \u2014 pitch-break splice {run} ({where}): new cap sheet on retained {ret}, "
                       "from the pitch break to 18\u2033 (6\u2033 past the 12\u2033 cut line onto the retained cap), {sf} "
                       "SF \u2014 the existing cap sheet removed to the 12\u2033 cut line, {rsf} SF (a fact, not priced)")
SPLICE_METAL_ITEM_FMT = ("Drip edge \u2014 pitch-break splice {run}: existing rake drip edge on retained {ret} cut at the "
                         "12\u2033 cutback and the removed segment replaced ({segs})")
SPLICE_LAYER_CITATION = ("Owner field rulings Q-OS-1\u20136 and OD-R3-1L (2026-11-29) \u2014 one-sided concave splice: both "
                         "existing plies cut 12 in from the break on the retained slope plane; new base to the cut line; new "
                         "cap 6 in further onto the retained cap; the separate reinforcement strip installed between the base "
                         "and cap sheets")
SPLICE_METAL_CITATION = ("Owner field ruling Q-OS-5 (2026-11-29) \u2014 the rake drip edge is cut and removed at the 12 in "
                         "cutback and the disturbed segment replaced")
_SPLICE_WHERE = {"LOWER_ONLY": "lower facet replaced; cutback up the retained slope, end seam on the upper slope",
                 "UPPER_ONLY": "upper facet replaced; cutback down onto the retained lower facet, end seam shedding "
                               "down-slope"}


def _splice_fmt(v):
    return f"{float(v):.2f}"


def _splice_lines(iface):
    """The retained-side lines of every released one-sided run on this interface (lead Transitions only); [] otherwise."""
    out = []
    for t in list(getattr(iface, "transitions", None) or ()):
        mode = getattr(t, "splice_mode", None)
        if mode is None:
            if getattr(t, "splice_lead", False):
                raise ValueError("FRAME: a both-replaced pitch transition cannot carry one-sided splice layers")
            continue
        if not getattr(t, "splice_lead", False):
            continue                                   # a split segment of a run: its lead carries the layers
        facts = [getattr(t, k, None) for k in ("splice_removal_base_SF", "splice_removal_cap_SF", "splice_new_base_SF",
                                                 "splice_new_cap_SF")]
        run = tuple(str(e) for e in (getattr(t, "splice_edge_ids", None) or ()))
        ret = getattr(t, "splice_retained_face_id", None)
        metal = tuple(getattr(t, "splice_rake_metal", None) or ())
        if (any(not isinstance(v, (int, float)) or isinstance(v, bool) or not v > 0 for v in facts) or not run or not ret
                or len(metal) != 2 or any(len(m) != 2 or not float(m[1]) > 0 for m in metal)
                or float(facts[0]) != float(facts[2]) or float(facts[1]) != float(facts[0])
                or float(facts[3]) < float(facts[2])):
            raise ValueError(f"FRAME: a one-sided pitch-break splice reached the '{SYSTEM_ID}' package without complete, "
                             f"consistent facts (run {run!r}, retained {ret!r}, layers {facts!r}, metal {metal!r}); core "
                             f"must hold such a break (transition_events \u00a71h).")
        rb, rc, nb, nc = (float(v) for v in facts)
        words = dict(run="+".join(run), where=_SPLICE_WHERE[mode], ret=ret)
        out.append(ScopeLine(SPLICE_BASE_ITEM_FMT.format(sf=_splice_fmt(nb), rsf=_splice_fmt(rb), **words),
                             REPAIR_BASE_SHEET_CATEGORY_ID, round(nb / 100.0, 4), "SQ", "AUTO", SPLICE_LAYER_CITATION,
                             xact_code=None, material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(SPLICE_CAP_ITEM_FMT.format(sf=_splice_fmt(nc), rsf=_splice_fmt(rc), **words),
                             REPAIR_CAP_SHEET_CATEGORY_ID, round(nc / 100.0, 4), "SQ", "AUTO", SPLICE_LAYER_CITATION,
                             xact_code=None, material_profile_id=SYSTEM_ID))
        lf = sum(float(m[1]) for m in metal)
        segs = ", ".join(f"{m[0]} {_splice_fmt(m[1])} LF" for m in metal)
        out.append(ScopeLine(SPLICE_METAL_ITEM_FMT.format(run="+".join(run), ret=ret, segs=segs), "DRIP_EDGE",
                             round(lf, 2), "LF", "AUTO", SPLICE_METAL_CITATION, material_profile_id=SYSTEM_ID))
    return out


# ---- FRAME MB-01b R3b r1: THE CONVEX DIRECTIONAL OVERLAP (Owner OD-R3-2, 28 Nov 2026; Director build contract 2026-11-30) -------
# At a convex MODBIT break with BOTH facets replaced, each facet's new base sheet laps 12 in and its new cap sheet 18 in over the
# apex onto the other facet; the overlaps ARE the reinforcement (no separate centred strip). Core (transition_events §1i +
# module2_assembly) has released the run and measured every lap on its RECEIVING facet's own slope plane; it hands this package
# ONE Transition per run carrying `convex_mode`. This package owns the WORDS and the LINES — four physical layers in installation
# order (the lower / steep-side base, the upper base, the lower cap, the upper cap), on the existing physical layer ids
# (REPAIR_BASE_SHEET / REPAIR_CAP_SHEET) with words of their own that name the run, the facets, the lap and the area: never a
# field repair and never a splice. No metal, removal, waste, fastening, code or price; no strip. Impossible input RAISES.
CONVEX_BASE_LAP_IN = 12.0                  # copy of transition_events.CONVEX_BASE_LAP_IN (compared by the R3b regression)
CONVEX_CAP_LAP_IN = 18.0                   # copy of transition_events.CONVEX_CAP_LAP_IN
CONVEX_MODES = ("FLAT_TO_FALLING_STEEP", "PITCHED_CONVEX")
CONVEX_ITEM_MARK = "convex pitch-break overlap"
CONVEX_ITEM_FMT = ("Modified bitumen roof — convex pitch-break overlap {run}, layer {n} of 4: the {side} facet {frm}'s new "
                   "{ply} sheet lapped {lap}″ over the break onto {onto}, {sf} SF on {onto}'s slope plane (installation "
                   "order: lower base, upper base, lower cap, upper cap; the overlap is the reinforcement — no separate "
                   "strip)")
CONVEX_CITATION = ("Owner field ruling OD-R3-2 (2026-11-28) — convex modified-bitumen pitch break, both facets replaced: "
                   "each facet's base sheet lapped 12 in and cap sheet lapped 18 in over the apex onto the other facet, "
                   "measured on the receiving facet's slope plane; the overlaps are the reinforcement (no separate centred "
                   "strip); installed lower base, upper base, lower cap, upper cap")


def _split_convex(iface):
    """(iface without its convex runs, [convex run Transitions]) — the interface unchanged (the same object) when it carries
    none, so every other path below sees exactly what it saw before R3b."""
    trs = list(getattr(iface, "transitions", None) or ())
    cvx = [t for t in trs if getattr(t, "convex_mode", None) is not None]
    if not cvx:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "convex_mode", None) is None]), cvx


def _convex_lines(trs):
    """The four overlap layer lines of every convex run core released, run by run; [] when there is none."""
    out = []
    for t in trs:
        mode = getattr(t, "convex_mode", None)
        run = tuple(str(e) for e in (getattr(t, "convex_edge_ids", None) or ()))
        up, lo = getattr(t, "convex_upper_face_id", None), getattr(t, "convex_lower_face_id", None)
        sfs = [getattr(t, k, None) for k in ("convex_lower_base_SF", "convex_upper_base_SF", "convex_lower_cap_SF",
                                              "convex_upper_cap_SF")]
        if (mode not in CONVEX_MODES or not run or not up or not lo or up == lo
                or not bool(getattr(t, "replaced", False)) or bool(getattr(t, "selected", False))
                or getattr(t, "splice_mode", None) is not None or getattr(t, "reinforcement_width_in", None) is not None
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in sfs)
                or float(sfs[0]) > float(sfs[2]) or float(sfs[1]) > float(sfs[3])):
            raise ValueError(f"FRAME: a convex pitch-break overlap reached the '{SYSTEM_ID}' package without complete, "
                             f"consistent facts (mode {mode!r}, run {run!r}, upper {up!r}, lower {lo!r}, layers {sfs!r}); "
                             f"core must hold such a break (transition_events §1i).")
        steps = (("lower", lo, up, "base", CONVEX_BASE_LAP_IN, REPAIR_BASE_SHEET_CATEGORY_ID, sfs[0]),
                 ("upper", up, lo, "base", CONVEX_BASE_LAP_IN, REPAIR_BASE_SHEET_CATEGORY_ID, sfs[1]),
                 ("lower", lo, up, "cap", CONVEX_CAP_LAP_IN, REPAIR_CAP_SHEET_CATEGORY_ID, sfs[2]),
                 ("upper", up, lo, "cap", CONVEX_CAP_LAP_IN, REPAIR_CAP_SHEET_CATEGORY_ID, sfs[3]))
        for n, (side, frm, onto, ply, lap, cat, sf) in enumerate(steps, 1):
            out.append(ScopeLine(CONVEX_ITEM_FMT.format(run="+".join(run), n=n, side=side, frm=frm, ply=ply,
                                                        lap=f"{lap:g}", onto=onto, sf=_splice_fmt(sf)),
                                 cat, round(float(sf) / 100.0, 4), "SQ", "AUTO", CONVEX_CITATION,
                                 xact_code=None, material_profile_id=SYSTEM_ID))
    return out


# ---- FRAME MB-01b R3c r1: THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION — THE MEMBRANE SIDE ----------------------------
# Owner field ruling MB-01 Q3 (2026-11-25), OD-R3-3(a, b) (2026-11-28) and OD-R3-1L (2026-11-29). Where the membrane is replaced
# at a released mixed break (core: transition_events §1j + module2_assembly), this package owns two components of the one
# physical boundary, each in a line of its OWN words (never merged with the valley tie-in, the S1 strip or the field):
#   * the field id (FIELD_CATEGORY_ID): the new membrane run up the shake slope under the first 3 courses to the top of the 3rd course — the
#     extent core measured (the membrane's course count composed with the shake facet's own profile; 44 in at 24 / 10), its
#     area on the shake facet's slope plane; added coverage OUTSIDE the membrane facet, in a row of its own;
#   * the additional base-sheet id (ADDITIONAL_BASE_SHEET_CATEGORY_ID): the ONE reinforcement strip centred on the break (18 in default, a confirmed 12–18 in
#     override), its real footprint on both slope planes, installed on the base sheet and under the cap sheet.
# A shake-only replacement hands this package nothing (the untouched membrane is the flashing). No metal, starter, IWS, removal,
# price or estimating code. Impossible input RAISES.
MIXED_MEMBRANE_MODES = ("BOTH_REPLACED", "MODBIT_ONLY_RR")
MIXED_TIE_IN_ITEM_FMT = ("Modified bitumen roof \u2014 mixed pitch transition {run}: new membrane run up {shake} under the first 3 "
                         "shake courses to the top of the 3rd course ({ext}\u2033), {sf} SF on {shake}'s slope plane")
MIXED_TIE_IN_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 the previously approved three-course tie-in at the "
                         "MODBIT-to-wood-shake boundary: the membrane extended under the first 3 courses to the top of the 3rd "
                         "course of the abutting shake (Mule-Hide MH-MB-WFT06 note 2 / Carlisle U-13E note 1)")
MIXED_STRIP_ITEM_FMT = ("Modified bitumen roof \u2014 additional base sheet: {w}\u2033 mixed-transition reinforcement strip {run} "
                        "({h} in each side: {sfm} SF on {mem}, {sfs} SF on {shake}), installed on the base sheet and under the "
                        "cap sheet, new ply (no removal)")
MIXED_STRIP_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 the base-sheet reinforcement strip at the "
                        "MODBIT-to-wood-shake transition, centred on the break, 18 in default (12\u201318 in confirmed); installed "
                        "on the base sheet and under the cap sheet (OD-R3-1L); its footprint on each slope plane, once per break")


def _split_mixed(iface):
    """(iface without its mixed runs, [mixed run Transitions]) — the interface unchanged (the same object) when it carries
    none, so every other path below sees exactly what it saw before R3c."""
    trs = list(getattr(iface, "transitions", None) or ())
    mixed = [t for t in trs if getattr(t, "mixed_mode", None) is not None]
    if not mixed:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "mixed_mode", None) is None]), mixed


# ---- FRAME MB-01b Q4-EDGE r1: THE PERIMETER EDGE ASSEMBLY (Owner field ruling MB-01 Q4 / Q5) ----------------------------
# Joseph's two details for an eave / rake of a whole-facet MODBIT replacement. Method 1 (sandwich): base sheet -> ONE metal
# (drip edge OR gutter apron) -> cap sheet over the flange -> roofing mastic along the run; the base and cap are the field
# covering already billed, so no extra full ply. Method 2 (stripping ply): the same, plus an additional cap-sheet stripping ply
# over the flange (6 in or 8 in, confirmed). No automatic IWS. Core hands ONE released run per call (Edge.edge_detail) with its
# measured length and the strip's measured, facet-clipped footprint; this engine words and bills it. The metal line takes the
# drip edge's own words when the existing metal is replaced (it IS the drip edge the field replacement always billed), and
# says "install only" when the estimator confirmed none exists; the mastic and strip are physical, unpriced, uncoded
# (Owner reference `RFG SEAL` stays unverified; no carrier pattern) — the report states them NOT COMPARED.
EDGE_ASSEMBLY_DETAIL_KEYS = frozenset({"run_id", "edge_type", "run_LF", "method", "metal", "metal_operation",
                                       "strip_width_in", "strip_SF"})
EDGE_METAL_ITEM = {"DRIP_EDGE": "Drip edge", "GUTTER_APRON": "Gutter apron"}
EDGE_METAL_INSTALL_ONLY_SUFFIX = " \u2014 install only (no existing metal)"
EDGE_METAL_CITATION = {"DRIP_EDGE": "IRC drip edge",
                       "GUTTER_APRON": "Owner ruling MB-01 Q4 \u2014 modified-bitumen edge metal (gutter apron)"}
EDGE_MASTIC_ITEM = "Roofing mastic along the edge metal (modified-bitumen edge assembly)"
EDGE_MASTIC_CITATION = "Owner ruling MB-01 Q4 \u2014 roofing mastic along the run (reference RFG SEAL, unverified)"
EDGE_STRIP_ITEM_FMT = "Modified-bitumen edge stripping ply (cap sheet), {w} in over the metal flange"
EDGE_STRIP_CITATION = "Owner ruling MB-01 Q4 \u2014 Method 2 cap-sheet stripping ply"


def _edge_assembly_lines(e):
    """The lines of ONE confirmed edge-assembly run: the metal, the mastic, and (Method 2) the stripping ply."""
    d = getattr(e, "edge_detail", None)
    ok = (isinstance(d, dict) and set(d) == EDGE_ASSEMBLY_DETAIL_KEYS and d.get("edge_type") == e.edge_type
          and e.edge_type in DRIP_EDGE_TYPES and float(e.edge_total_LF) > 0
          and float(e.contact_LF) >= CAP_THRESHOLD * float(e.edge_total_LF)
          and isinstance(d.get("run_LF"), float) and abs(float(d["run_LF"]) - float(e.edge_total_LF)) < 1e-9
          and d.get("metal") in EDGE_METAL_ITEM and d.get("metal_operation") in ("R_AND_R", "INSTALL_ONLY")
          and ((d.get("method") == "METHOD_1" and d.get("strip_width_in") is None and d.get("strip_SF") is None)
               or (d.get("method") == "METHOD_2" and d.get("strip_width_in") in (6.0, 8.0)
                   and isinstance(d.get("strip_SF"), float) and d["strip_SF"] > 0)))
    if not ok:
        raise ValueError(f"FRAME: an edge-assembly run reached the '{SYSTEM_ID}' package without complete, consistent facts "
                         f"({d!r} on a {e.edge_type} edge of {e.edge_total_LF!r} LF); core must hold such a run.")
    lf = float(d["run_LF"])
    item = EDGE_METAL_ITEM[d["metal"]] + ("" if d["metal_operation"] == "R_AND_R" else EDGE_METAL_INSTALL_ONLY_SUFFIX)
    out = [ScopeLine(item, d["metal"], round(lf, 2), "LF", "CONFIRM", EDGE_METAL_CITATION[d["metal"]],
                     material_profile_id=SYSTEM_ID),
           ScopeLine(EDGE_MASTIC_ITEM, "ROOFING_MASTIC", round(lf, 2), "LF", "AUTO", EDGE_MASTIC_CITATION,
                     material_profile_id=SYSTEM_ID)]
    if d["method"] == "METHOD_2":
        out.append(ScopeLine(EDGE_STRIP_ITEM_FMT.format(w=f"{d['strip_width_in']:g}"), EDGE_STRIPPING_PLY_CATEGORY_ID,
                             round(float(d["strip_SF"]) / 100.0, 4), "SQ", "AUTO", EDGE_STRIP_CITATION,
                             material_profile_id=SYSTEM_ID))
    return out


# ======================================================================================================================
# FRAME MB-01b Q2-VALLEY r1 — THE MODBIT / MODBIT VALLEY ASSEMBLY (Owner field ruling MB-01 Q2, corrected sequence 2026-11-25;
# full-run supersession 2026-11-28; cap-lap ruling 2026-12-01; Q2-VALLEY r1 build authorization 2026-12-01)
#
# Both adjoining facets replaced, MODBIT on both: a 36 in valley BASE sheet centred on the valley (18 in each side), eave toward
# ridge; each facet's field base sheet ends AT the centreline; the valley CAP sheet (its actual width W confirmed per run, no
# default) runs eave toward ridge; each facet's field cap sheet laps over the valley cap by the confirmed lap L (6 in suggested,
# editable, confirmed), cut parallel to the centreline, leaving the exposed channel C = W - 2L. So on each host:
#   * the paired field (base + cap) covers the facet less its half of the channel (C / 2 wide);
#   * under that half channel only the field BASE lies (no field cap) — its own identity, never extra reinforcement or removal;
#   * the valley base and valley cap are separate plies, each its actual facet-clipped footprint (both laps installed, no union).
# Core measures the run, both footprints and the channel on each host's own slope plane and validates the estimator's answers; this
# engine words and bills them. Nothing here is an Xactimate code, price, waste or labour item; no IWS, no metal valley.
VALLEY_ASSEMBLY_KIND = "MODBIT_VALLEY_ASSEMBLY"
VALLEY_BASE_WIDTH_IN = 36.0                 # Owner Q2: the valley base sheet, 18 in each side of the centreline
VALLEY_DEFAULT_LAP_IN = 6.0                 # Owner 2026-12-01: the SUGGESTED field-cap lap per side (editable, confirmed per run)
VALLEY_MIN_LAP_IN = 6.0                     # Director containment for this slice (dispatch-authorized): a smaller lap is HELD
VALLEY_ASSEMBLIES = ("SEPARATE_VALLEY_CAP",)                        # the one supported assembly
VALLEY_DEFERRED_ASSEMBLIES = {"OVERLAPPING_FIELD_CAP": "Q2-ALT-CAP-01"}   # deferred: field caps overlapping, no valley cap
VALLEY_DETAIL_KEYS = frozenset({"kind", "run_id", "host_face_id", "host_label", "run_LF", "base_width_in", "cap_width_in",
                                "lap_in", "channel_in", "base_SF", "cap_SF", "channel_SF"})
VALLEY_BASE_ITEM_FMT = ("Modified-bitumen valley base sheet \u2014 valley {run}: {w:g}\u2033 centred on the valley, eave toward "
                        "ridge")
VALLEY_CAP_ITEM_FMT = ("Modified-bitumen valley cap sheet \u2014 valley {run}: {w:g}\u2033 centred, field cap lapped {l:g}\u2033 "
                       "each side, {c:g}\u2033 exposed channel")
VALLEY_CHANNEL_ITEM_FMT = ("Modified-bitumen field base sheet under the exposed {c:g}\u2033 channel of valley {run} (field cap "
                           "stops at the channel edge)")
VALLEY_CITATION = ("Owner field ruling MB-01 Q2 (2026-11-25, corrected valley sequence; 2026-11-28 full-run supersession) and "
                   "cap-lap ruling (2026-12-01): 36\u2033 valley base, confirmed valley cap width, confirmed field-cap lap each "
                   "side, exposed channel = cap width \u2212 2 \u00d7 lap")


def valley_assembly_spec():
    """The package's valley-assembly declarations core reads (never copied into core)."""
    return {"kind": VALLEY_ASSEMBLY_KIND, "base_width_in": VALLEY_BASE_WIDTH_IN, "default_lap_in": VALLEY_DEFAULT_LAP_IN,
            "min_lap_in": VALLEY_MIN_LAP_IN, "assemblies": VALLEY_ASSEMBLIES,
            "deferred_assemblies": dict(VALLEY_DEFERRED_ASSEMBLIES)}


def _valley_details(iface):
    """The released valley-assembly runs core threaded onto this replaced facet (one Edge per run, kind
    MODBIT_VALLEY_ASSEMBLY); [] on every other interface."""
    out = []
    for e in iface.edges:
        d = getattr(e, "edge_detail", None)
        if isinstance(d, dict) and d.get("kind") == VALLEY_ASSEMBLY_KIND:
            ok = (set(d) == VALLEY_DETAIL_KEYS and e.edge_type == "VALLEY" and float(e.contact_LF) == 0.0
                  and float(e.edge_total_LF) == 0.0 and d["base_width_in"] == VALLEY_BASE_WIDTH_IN
                  and all(isinstance(d[k], float) and d[k] > 0 for k in ("run_LF", "cap_width_in", "lap_in", "channel_in",
                                                                        "base_SF", "cap_SF", "channel_SF"))
                  and d["lap_in"] >= VALLEY_MIN_LAP_IN
                  and abs(d["channel_in"] - (d["cap_width_in"] - 2.0 * d["lap_in"])) < 1e-9)
            if not ok:
                raise ValueError(f"FRAME: a valley-assembly run reached the '{SYSTEM_ID}' package without complete, consistent "
                                 f"facts ({d!r}); core must hold such a run.")
            out.append(d)
    return out


def _valley_lines(details):
    """One host's share of each released valley run: its valley base ply, its valley cap ply and the field base under its half of
    the exposed channel — each its own measured footprint (raw SF / 100, 4 dp; the report re-states the category raw-once)."""
    out = []
    for d in details:
        run = d["run_id"]
        out.append(ScopeLine(VALLEY_BASE_ITEM_FMT.format(run=run, w=d["base_width_in"]), VALLEY_BASE_SHEET_CATEGORY_ID,
                             round(d["base_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION, material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(VALLEY_CAP_ITEM_FMT.format(run=run, w=d["cap_width_in"], l=d["lap_in"], c=d["channel_in"]),
                             VALLEY_CAP_SHEET_CATEGORY_ID, round(d["cap_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION,
                             material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(VALLEY_CHANNEL_ITEM_FMT.format(run=run, c=d["channel_in"]), VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID,
                             round(d["channel_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION, material_profile_id=SYSTEM_ID))
    return out


def _mixed_membrane_lines(trs):
    """The tie-in and strip lines of every mixed run core released to the membrane side, run by run; [] when there is none."""
    lines = []
    for t in trs:
        mode, side = getattr(t, "mixed_mode", None), getattr(t, "mixed_side", None)
        run = tuple(str(e) for e in (getattr(t, "mixed_edge_ids", None) or ()))
        shake, mem = getattr(t, "mixed_shake_face_id", None), getattr(t, "mixed_membrane_face_id", None)
        nums = tuple(getattr(t, k, None) for k in ("mixed_tie_in_SF", "mixed_tie_in_in", "mixed_strip_SF",
                                                   "mixed_strip_width_in"))
        split = getattr(t, "mixed_strip_split_SF", None)
        if (mode not in MIXED_MEMBRANE_MODES or side != "MEMBRANE" or not run or not shake or not mem or shake == mem
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in nums)
                or not (REINFORCEMENT_WIDTH_RANGE_IN[0] <= float(nums[3]) <= REINFORCEMENT_WIDTH_RANGE_IN[1])
                or not isinstance(split, tuple) or len(split) != 2 or abs(sum(float(x) for x in split) - float(nums[2])) > 1e-6
                or bool(getattr(t, "selected", False)) or getattr(t, "reinforcement_width_in", None) is not None
                or getattr(t, "splice_mode", None) is not None or getattr(t, "convex_mode", None) is not None
                or any(getattr(t, k, None) is not None for k in ("mixed_starter_LF", "mixed_metal_LF"))):
            raise ValueError(f"FRAME: a mixed pitch transition reached the '{SYSTEM_ID}' package without complete, consistent "
                             f"membrane-side facts (mode {mode!r}, side {side!r}, run {run!r}, facets {shake!r} / {mem!r}, "
                             f"tie-in / strip {nums!r}); core must hold such a break (transition_events \u00a71j).")
        tsf, tin, ssf, w = (float(v) for v in nums)
        lines.append(ScopeLine(MIXED_TIE_IN_ITEM_FMT.format(run="+".join(run), shake=shake, ext=f"{tin:g}",
                                                           sf=_splice_fmt(tsf)),
                               FIELD_CATEGORY_ID, round(tsf / 100.0, 4), "SQ", "AUTO", MIXED_TIE_IN_CITATION,
                               material_profile_id=SYSTEM_ID,
                               field_receipt=_FMR(_MIXED, "MIXED_TIE_IN", round(tsf / 100.0, 4), "SQ", SYSTEM_ID,   # C4
                                                  run_id=_field_run_id(run), anchor=_field_run_anchor(_field_run_id(run)))))   # C5: one run identity
        lines.append(ScopeLine(MIXED_STRIP_ITEM_FMT.format(w=f"{w:g}", h=f"{w / 2.0:g}", run="+".join(run), mem=mem,
                                                          shake=shake, sfm=_splice_fmt(split[0]), sfs=_splice_fmt(split[1])),
                               ADDITIONAL_BASE_SHEET_CATEGORY_ID, round(ssf / 100.0, 4), "SQ", "AUTO",
                               MIXED_STRIP_CITATION, xact_code=None, material_profile_id=SYSTEM_ID))
    return lines


# ---- FRAME v106.6: APPURTENANCES ON A MEMBRANE ---------------------------------------------------
# Joseph, 2026-11-04. The whole section rests on one sentence of his, which this codebase already encodes
# twice: "You don't put the IWS around the appurtenances on flat roof surfaces because the flat roof surface
# is a waterproof barrier." The other two instances are `transition_emits_underlayment`, which is literally
# `metal != METAL_MEMBRANE`, and the wall at v106.5, where the membrane IS the flashing and so there is no
# STEP_FLASH. A membrane needs no separate underlayment and no separate flashing ANYWHERE, because it is
# both — so this engine emits NO APPURT_IWS, and the absence is the rule rather than an omission.

CHIMNEY_LEG_ITEM = "Modified bitumen roof — 12″ membrane leg up the chimney chase"
CHIMNEY_LEG_CITATION = ("Manufacturer vertical termination — chase perimeter × 12 in, billed as field "
                        "membrane; the membrane IS the flashing, as at a wall")
SKYLIGHT_LEG_ITEM = "Modified bitumen roof — 4″ membrane leg up the skylight curb"
SKYLIGHT_LEG_CITATION = ("Manufacturer vertical termination — curb perimeter × 4 in (the minimum curb "
                         "height), billed as field membrane")
COUNTERFLASH_ITEM = "Counterflashing"
COUNTERFLASH_CITATION = "mfr — metal lapping the membrane's vertical termination"
PATCH_ITEM_FMT = "Modified bitumen roof patch — {band}"
PATCH_CITATION = ("Repair cut-back: appurtenance footprint + 6 in on all sides, billed per patch by the "
                  "SF band it falls in")
_BAND_TEXT = {15.0: "10–15 SF", 9.0: "5–9 SF", 4.0: "up to 4 SF"}

# The appliance lines. These are the APPLIANCE, not the covering — a turbine vent is a turbine vent whatever
# is under it — so they take CORE's ids and MERGE like kind with the coursed side's, exactly as DRIP_EDGE
# does. MODBIT owns no pipe-jack id on purpose: Joseph, 2026-11-01, "MODBIT has NO special pipe jack
# flashing in Xactimate — it takes the generic one", and declining to own an id is the same mechanism as a
# non-coursed package declining course_top_ft (v105.4).
_APPLIANCE = {
    "PIPE":       ("Pipe-jack flashing", "PIPE_JACK_FLASH", "AUTO"),
    # FRAME AP-04b r1: the 6in / 8in nominal jacks — the generic id (MODBIT has no special jack), size in the text.
    "PIPE_6":     ("Pipe-jack flashing - 6 in pipe", "PIPE_JACK_FLASH", "AUTO"),
    "PIPE_8":     ("Pipe-jack flashing - 8 in pipe", "PIPE_JACK_FLASH", "AUTO"),
    "TURTLE":     ("Turtle / box vent", "BOX_VENT", "AUTO"),
    "TURBINE":    ("Turbine vent", "TURBINE_VENT", "AUTO"),
    "POWER_VENT": ("Power attic vent", "POWER_VENT", "CONFIRM"),
    # FRAME AP-04a: the roof exhaust cap, first-class on every covering — the same line text as the coursed side's,
    # so like kind merges across packages.
    "VENT_CAP":   ("Exhaust cap - through roof", "VENT_CAP", "AUTO"),
}


# FRAME v106.6g2: shared vocabulary, not a package number. Whether a measurement contradicts a declared
# type is a fact about the TYPE, so both packages ask the type table and answer the same way. Joseph,
# 2026-11-07: "Pershing should give a prompt or warning to confirm the label since the size suggests
# otherwise." A membrane's border is 6in for BOTH flashing methods, so a mislabel costs less here than on a
# coursed roof (where a curb gets 21in) - but a mislabelled item still bills the wrong ITEM, so it still asks.
from appurtenance_types import size_suggests_mislabel as _size_suggests_mislabel
from appurtenance_types import mislabel_citation as _mislabel_citation
from shared_category_registry import user_category_or_unmapped as _user_category_or_unmapped
from appurtenance_types import is_run_category as _is_run_category
# FRAME AP-04b r1b (P1): the point cut-back reads the type's standard base from the ONE shared size authority.
from appurtenance_types import resolve_type as _resolve_type, BASE_FLASHED as _BASE_FLASHED


def _perimeter_ft(a) -> float:
    """The appurtenance's perimeter, or 0.0 when it was never measured. 2(w + h) — a rectangle, because that
    is what the payload carries and what the diagram draws; a round chase would need its own shape and the
    payload has no way to say so yet."""
    w, h = getattr(a, "width_ft", None), getattr(a, "height_ft", None)
    if w is None or h is None:
        return 0.0
    w, h = float(w), float(h)
    if not (w > 0 and h > 0):
        return 0.0
    # FRAME v106.6d — SUBTRACT THE CUT LINE, WHICH IS NOT A WALL.
    # Joseph, 2026-11-05, on the split chimney: "I do want the chimney counterflashing over-bill when
    # splitting a ridge looked at. That's important."
    #
    # EagleView splits one physical chimney that crosses a ridge into one marker per facet. Each marker is a
    # closed rectangle on its own plane, so each hands this function a fourth side lying ON the ridge — and
    # there is no chase wall there. The chase is continuous over the ridge; that side is the cut EagleView
    # made. Measured on Yager: F68 and F67 sum to 23.0036 LF of perimeter for a chase whose real perimeter
    # along the roof is 18.0030, over by 5.0006 = 2 x the 2.50 ft the chimney spans along the ridge.
    #
    # THE CORRECTION LANDS HERE, ON THE PERIMETER, which is exactly the set of lines that bill a wall: the
    # 12in chase leg and the counterflashing. It must NOT reach the cut-back, and does not — `_cutback_SF`
    # grows the footprint and never calls this. The ridge strip IS membrane that gets cut on both planes,
    # once per plane, so three patches for this chimney is right and stays right.
    #
    # Only a LINKED group is corrected. `shared_edge_ft` is 0.0 unless the assembly found this marker a
    # group-mate on an adjacent facet, and the group comes from the user's "Same physical item as…" link on
    # page 2 — the same authority that already decides the flashing dedupe. Two separate chimneys either side
    # of a ridge are corrected by nothing, which is correct: they have four walls each.
    shared = float(getattr(a, "shared_edge_ft", 0.0) or 0.0)
    return max(2.0 * (w + h) - max(shared, 0.0), 0.0)


def _cutback_ft() -> float:
    """The cut-back added to EACH dimension: twice this package's declared setback, because the membrane is
    cut back on BOTH sides of every axis. 2 x 6 in = 1 ft, which is Joseph's formula (w + 1 ft)(h + 1 ft).

    FRAME v106.6d, and it is a correction. v106.6c claimed in a code comment and in its prompt that one
    number fed the carve and the patch; it did not — the carve read the declared 6 in and the patch read a
    separate MEMBRANE_CUTBACK_FT = 1.0. They agreed in value and nothing tied them, so moving one moved only
    its own side, and the check whose text asserted otherwise passed under exactly that mutant. ONE
    declaration now, read here and by core's appurt_rect through the same registry accessor."""
    return 2.0 * _declared_clearance_in(SYSTEM_ID) / 12.0


def _point_base_ft(a):
    """FRAME AP-04b r1b (P1): the standard flashing base, in feet, of a BASE-FLASHED type — or None.

    Read from the ONE shared size authority (appurtenance_types), by the same resolver the zone geometry uses
    (label first, then the billing category of an OTHER row), so this package holds no copy of any base size.
    Curb-flashed, dimensioned and unknown types return None and keep the measured path below unchanged."""
    t = _resolve_type(getattr(a, "type", None), getattr(a, "other_category", None))
    if t is None or t.flashing_method != _BASE_FLASHED or t.standard_base_in is None:
        return None
    return float(t.standard_base_in) / 12.0


def _cutback_SF(a) -> float:
    """Joseph's repair cut-back: 12 in onto BOTH dimensions, for 6 in of membrane removed on all sides.
    His worked example is the test — a 2ft x 2ft skylight gives 3ft x 3ft = 9 SF. The quantity INCLUDES the
    appurtenance's own footprint: it is the rectangle that comes out, not a collar with a hole in it.

    FRAME AP-04b r1b (P1, owner ruling 2026-11-18: "I agree. That is how it works in reality."). A BASE-FLASHED
    point's cut-back starts from its TYPE's standard square flashing base, never from zero: a hand-placed point
    has no measured w/h and an XML point's measured hole (F73: 0.5 ft) is smaller than the flange that comes
    off. Each side is max(standard base, measured) — exactly the side geometry_core.appurt_rect gives the same
    item's disturbance zone — plus this package's declared allowance on both sides (_cutback_ft). So a 6 in jack
    (16 in base) cuts back 28 x 28 in = 5.4444 SF and bills the 5–9 SF patch, as do a turbine (14 in, 4.6944)
    and a power vent / 8 in jack (18 in, 6.25); a generic jack, an exhaust cap (10 in, 3.3611) and a box vent
    (12 in, 4.0) stay up to 4 SF. A confirmed oversized measurement still wins (max). Curb-flashed and unknown
    types are unchanged, and an untyped point keeps the 0.0 -> one smallest patch ruling in _patch_bands."""
    w, h = getattr(a, "width_ft", None), getattr(a, "height_ft", None)
    base = _point_base_ft(a)
    if base is not None:
        mw = float(w) if w is not None and float(w) > 0 else 0.0
        mh = float(h) if h is not None and float(h) > 0 else 0.0
        cut = _cutback_ft()
        return (max(base, mw) + cut) * (max(base, mh) + cut)
    if w is None or h is None or float(w) <= 0 or float(h) <= 0:
        return 0.0
    cut = _cutback_ft()
    return (float(w) + cut) * (float(h) + cut)


def _patch_bands(sf: float):
    """Which patch bands cover `sf`, largest first — Joseph's "multiple patches", approved 2026-11-04.

    A POINT appurtenance with no footprint to grow measures 0.0 SF, and his rule for that case is
    explicit: "the appurtenance flashing plus 1 patch". So zero yields ONE smallest band rather than
    nothing — the only case in this engine where 0.0 is not "emit nothing", and it is a ruling, not a
    fallback. FRAME AP-04b r1b: since then a BASE-FLASHED point measures its type's standard base plus the
    allowance (_cutback_SF), so the zero case is now only an untyped point."""
    if sf <= 0:
        return [MEMBRANE_PATCH_BANDS[-1]]
    out, rem = [], float(sf)
    biggest = MEMBRANE_PATCH_BANDS[0]
    while rem > biggest:
        out.append(biggest)
        rem -= biggest
    for b in reversed(MEMBRANE_PATCH_BANDS):      # smallest band that still covers the remainder
        if rem <= b:
            out.append(b)
            break
    return out


def _appurtenance_lines(iface):
    """Every line this package emits for the appurtenances on one facet."""
    out, seen = [], set()
    for a in iface.appurts:
        if not a.contacted:
            continue
        gid = a.group if a.group is not None else id(a)
        if gid in seen:
            continue                      # one assembly per physical object, as the coursed side dedupes
        seen.add(gid)
        ty = str(a.type).upper()
        per = _perimeter_ft(a)

        # A DIMENSIONED APPURTENANCE WITH NO DIMENSIONS IS AN ERROR, NEVER A QUIET PARTIAL SCOPE.
        # Without this, a CHIMNEY or SKYLIGHT carrying no measured w/h falls past its own branch (which
        # requires `per > 0`) AND is excluded by name from the user-defined branch below, so it emits the
        # repair patch and NOTHING ELSE: a cut-back with no flashing, which reads on the estimate as a
        # priced answer. That is the exact fault v106.6a was built to delete, and reintroducing it one
        # version later for the undimensioned case would be the same defect wearing a different hat.
        #
        # It cannot fire today, and the guard is here anyway. Page 2 filters user rows through
        # `isUserAppComplete`, which requires positive width AND height for a dimensioned type, and the
        # XML path cannot produce one either because `geometry_core.appurt_rect` raises for a dimensioned
        # type with missing or zero dims. Both doors are shut — but v106.6a exists precisely because a
        # silence that looked unreachable became reachable the moment a second roof system arrived, so the
        # latent case gets a named stop rather than a comment saying it cannot happen.
        #
        # ValueError, not NotImplementedError, and the distinction is load-bearing: NotImplementedError is
        # this codebase's "the package does not answer that yet" (modbit_geometry.valley_disturbance,
        # v106.6a's refusal). This is not an unanswered question, it is impossible input — the same
        # judgment `appurt_rect` makes, so it raises the same type with the same shape of message.
        if ty in ("CHIMNEY", "SKYLIGHT") and per <= 0:
            raise ValueError(
                f"FRAME: a {ty} on a '{SYSTEM_ID}' facet needs a measured footprint to scope its membrane "
                f"leg; got width_ft={getattr(a, 'width_ft', None)!r}, height_ft={getattr(a, 'height_ft', None)!r}. "
                f"The type is authoritative and must not silently become a point: billing the repair patch "
                f"without the leg and counterflashing would be a partial scope. Fix: give the marker its "
                f"width and height on page 2."
            )

        if ty == "CHIMNEY" and per > 0:
            out.append(ScopeLine(CHIMNEY_LEG_ITEM, FIELD_CATEGORY_ID,
                                 round(per * MEMBRANE_LEG_FT / 100.0, 4), "SQ", "AUTO",
                                 CHIMNEY_LEG_CITATION, material_profile_id=SYSTEM_ID,
                                 field_receipt=_FMR(_ADD, "CHIMNEY_CHASE_LEG", round(per * MEMBRANE_LEG_FT / 100.0, 4),
                                                    "SQ", SYSTEM_ID)))                                          # C4
            # The metal that laps the leg. CONFIRM — it is one of the sidewall control's checkboxes
            # (Joseph, 2026-11-01), and it carries NO system in its text because it is metal and must merge
            # with the coursed side's (Finding 4).
            out.append(ScopeLine(COUNTERFLASH_ITEM, "COUNTERFLASHING", round(per, 2), "LF", "CONFIRM",
                                 COUNTERFLASH_CITATION, material_profile_id=SYSTEM_ID))
        elif ty == "SKYLIGHT" and per > 0:
            out.append(ScopeLine(SKYLIGHT_LEG_ITEM, FIELD_CATEGORY_ID,
                                 round(per * MEMBRANE_SKYLIGHT_CURB_FT / 100.0, 4), "SQ", "AUTO",
                                 SKYLIGHT_LEG_CITATION, material_profile_id=SYSTEM_ID,
                                 field_receipt=_FMR(_ADD, "SKYLIGHT_CURB_LEG",
                                                    round(per * MEMBRANE_SKYLIGHT_CURB_FT / 100.0, 4), "SQ", SYSTEM_ID)))  # C4
            # NO COUNTERFLASHING, and that is Joseph correcting QA on 2026-11-04: "Skylight doesn't get
            # counterflashing… there's not typically room. A skylight curb is minimum 4", so either skylight
            # needs detached & Reset or replaced depending on if there's damage to the skylight." The unit
            # comes off instead — which is a DAMAGE judgement this engine cannot make, so the operation is
            # read from the row and an unstated one is named rather than guessed.
            op = _skylight_operation({"kind_label": "SKYLIGHT",
                                      "operation": getattr(a, "operation", None) or ""})
            out.append(ScopeLine(
                {"RESET": "Skylight — detach and reset",
                 "REPLACE": "Skylight — replace (damaged)"}.get(op, "Skylight — detach and reset, or replace if damaged"),
                "SKYLIGHT_UNIT", 1, "EA", "CONFIRM",
                "no counterflashing fits a 4 in curb; the unit is removed to re-membrane",
                material_profile_id=SYSTEM_ID))
        elif ty in _APPLIANCE:
            item, cat, gate = _APPLIANCE[ty]
            _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
            out.append(ScopeLine(item, cat, 1, "EA", "CONFIRM" if _mis else gate,
                                 f"mfr / IRC flashing{_mislabel_citation(_mis)}",
                                 material_profile_id=SYSTEM_ID))
        elif ty not in ("CHIMNEY", "SKYLIGHT"):
            # USER-DEFINED. The coursed side's own branch exists because a user-defined appurtenance that
            # emits nothing is silently dropped (entry 100's defect); the same is true here, so the same
            # answer: the user's own words, their category if they gave a valid one, UNMAPPED otherwise so
            # the comparison routes it to human review.
            label = str(a.other_label).strip() if a.other_label else ""
            _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
            # FRAME v106.6g2: VALIDATED, as page2.html says the engine does. This branch used to emit
            # `cat if cat else "UNMAPPED"` - any non-empty string became a category id, so a payload
            # carrying "totally bogus !!" billed a line under that id while the coursed side routed the
            # same payload to UNMAPPED. One copy of the rule now, in the registry that owns the ids.
            # FRAME AP-01a: a run category is never a single item's 1 EA line — UNMAPPED, and the review blocks it.
            out.append(ScopeLine(label or "User-defined appurtenance",
                                 "UNMAPPED" if _is_run_category(a.other_category)
                                 else _user_category_or_unmapped(a.other_category), 1, "EA", "CONFIRM",
                                 f"user-defined{_mislabel_citation(_mis)}",
                                 material_profile_id=SYSTEM_ID))

        # THE PATCH — REPAIR ONLY. Joseph, 2026-11-04: "this is only for repairs, not for facet replacement.
        # Replacement facet just gets the SQ." A replaced facet already bills its whole area in SQ, so a
        # patch inside it would be the same membrane twice. This is the same replacement-vs-repair gate the
        # cross-system tie-in and the coursed band use (v106.3b), not a new kind of condition.
        #
        # FRAME MB-01b R4a-C0 (Owner-authorized correction, 2026-11-25): A PATCH ONLY WHERE THE MEMBRANE IS CUT. The shared
        # operation authority (shared_category_registry.appurtenance_carves — "THE FAN CARVES. THE COVER DOES NOT.") already
        # gives a cover-only power vent ZERO roof disturbance, so the assembly carves nothing for it; this branch billed a
        # 5–9 SF membrane patch on it anyway, a repair to membrane nobody opens. The question is asked of the SAME authority
        # with the SAME assertion the assembly read (the row's operation, carried on Appurt.operation), never re-derived
        # here: a cover-only power vent bills its vent and no patch; a fan / full unit — and an UNSTATED operation, which
        # that authority treats as carving (its fail-safe) — keeps the cut-back and its patch exactly as before.
        if not bool(getattr(a, "host_replaced", False)) and _appurtenance_carves(
                {"kind_label": a.type, "operation": getattr(a, "operation", None)}):
            for b in _patch_bands(_cutback_SF(a)):
                out.append(ScopeLine(PATCH_ITEM_FMT.format(band=_BAND_TEXT[b]), PATCH_CATEGORY_ID,
                                     1, "EA", "AUTO", PATCH_CITATION, material_profile_id=SYSTEM_ID))
    return out


def _boundary_run_LF(e) -> float:
    """How much of a SYSTEM_BOUNDARY edge this work bills, in LF — core's 95% continuous-run rule
    (scope_contract.CAP_THRESHOLD, the ONE copy since v106.5), identical to the drip edge's treatment a few
    lines below, because both are about continuous material along a run."""
    total = float(e.edge_total_LF)
    contact = float(e.contact_LF)
    if total <= 0:
        return 0.0
    return total if contact >= CAP_THRESHOLD * total else contact


# FRAME MB-01b R4a r1 — ONE CONTINUOUS REPAIR PATCH FOR OVERLAPPING CUT-BACKS (Owner field ruling MB-01 Q6, 2026-11-25:
# "recommend a single continuous MODBIT membrane repair footprint and let the estimator confirm/adjust its boundary. Every
# physical penetration flashing remains its own component and operation.") Core finds the overlap, holds the claim until
# the estimator confirms ONE rectangle covering every member's cut-back, and then asks THIS package — through the declared
# operation `combined_repair_patch` — for the lines of that one patch. The bands and the item text are this package's own,
# unchanged: the patch is priced exactly as a single appurtenance's cut-back of the same area would be (including Joseph's
# approved multiple-patch rule above 15 SF, 2026-11-04 — Director ruling D-3), and only the citation says it is one
# combined, estimator-confirmed repair. No flashing, leg, counterflashing or vent line is produced or touched here.
COMBINED_PATCH_CITATION_FMT = ("Combined repair cut-back confirmed by the estimator: {w:.2f} × {h:.2f} ft = {sf:.2f} SF, "
                               "one continuous membrane patch for {members} (their cut-backs overlap; each flashing is "
                               "billed separately)")


# FRAME MB-01d K9 r1 (QA-A-F-01 / TD-07; Owner ruling D-MBD-05 "Deduct the unrepaired opening from the membrane repair
# area."; Owner authorization D-MBD-06, 2026-12-13). The confirmed rectangle stays the GROSS physical patch footprint; the
# membrane billed is that rectangle LESS the actual covered area of unrepaired opening(s) on the same host, which CORE
# measures (module2_assembly.repair_patch_opening_basis) and passes here explicitly. The bands are unchanged and are applied
# to the full-precision net. No opening, no deduction argument: the lines and the citation are byte-identical to r1i.
COMBINED_PATCH_NET_CITATION_FMT = ("Combined repair cut-back confirmed by the estimator: {w:.2f} × {h:.2f} ft = {sf:.2f} SF, "
                                   "less {d:.2f} SF of unrepaired opening ({openings}) inside it = {net:.2f} SF of membrane, "
                                   "one continuous membrane patch for {members} (their cut-backs overlap; each flashing is "
                                   "billed separately)")


def combined_repair_patch(area_SF, members, width_ft, height_ft, deduction_SF=None, openings=None):
    """The package operation `combined_repair_patch`: the MODBIT_PATCH lines of ONE continuous repair patch.

    `area_SF` is the estimator-confirmed rectangle's area (width_ft x height_ft, validated by core); `members` the display
    ids it covers, in core's order. Impossible input RAISES — a non-finite or non-positive size, or fewer than two members
    — because core validated all of it and a silent default would price a patch nobody confirmed.

    FRAME MB-01d K9 r1: `deduction_SF` (optional) is the actual covered area of the unrepaired opening(s) `openings` (their
    display ids) inside the rectangle, measured by core in the host facet's own frame. When given it must be finite, positive
    and leave a positive net; the bands are those of the net (area_SF - deduction_SF, full precision) and the citation states
    gross, deduction and net. Given without openings, or openings without a deduction, it RAISES (never a silent gross)."""
    import math
    vals = [area_SF, width_ft, height_ft]
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in vals):
        raise ValueError(f"FRAME: a combined repair patch needs a finite, positive confirmed size; got area={area_SF!r}, "
                         f"width={width_ft!r}, height={height_ft!r}")
    if abs(float(width_ft) * float(height_ft) - float(area_SF)) > 1e-6:
        raise ValueError(f"FRAME: a combined repair patch's area {area_SF!r} is not its confirmed width x height "
                         f"({width_ft!r} x {height_ft!r})")
    names = [str(m) for m in (members or ())]
    if len(names) < 2 or len(set(names)) != len(names):
        raise ValueError(f"FRAME: a combined repair patch covers two or more distinct members; got {names!r}")
    if deduction_SF is None and openings is None:
        cite = COMBINED_PATCH_CITATION_FMT.format(w=float(width_ft), h=float(height_ft), sf=float(area_SF),
                                                  members=" + ".join(names))
        billed_SF = float(area_SF)
    else:
        d = deduction_SF
        if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d) or d <= 0:
            raise ValueError(f"FRAME: a combined repair patch's unrepaired-opening deduction must be a finite, positive SF; "
                             f"got {deduction_SF!r}")
        ops = [str(o) for o in (openings or ())]
        if not ops or len(set(ops)) != len(ops) or any(not o.strip() for o in ops):
            raise ValueError(f"FRAME: a combined repair patch's deduction must name each unrepaired opening once; got {ops!r}")
        billed_SF = float(area_SF) - float(d)
        if not math.isfinite(billed_SF) or billed_SF <= 0:
            raise ValueError(f"FRAME: a combined repair patch's deduction {d!r} leaves no membrane of its {area_SF!r} SF")
        cite = COMBINED_PATCH_NET_CITATION_FMT.format(w=float(width_ft), h=float(height_ft), sf=float(area_SF),
                                                      d=float(d), openings=", ".join(ops), net=billed_SF,
                                                      members=" + ".join(names))
    return [ScopeLine(PATCH_ITEM_FMT.format(band=_BAND_TEXT[b]), PATCH_CATEGORY_ID, 1, "EA", "AUTO", cite,
                      material_profile_id=SYSTEM_ID)
            for b in _patch_bands(billed_SF)]


# =====================================================================================================================
# FRAME MB-01b R4b r1 — FIELD REPAIRS (Owner field ruling MB-01 Q2, 2026-11-25; Owner build authorization 2026-11-26).
#
# THE PHYSICAL RULE, and the only copy of its numbers (core holds none):
#   FULL_DEPTH       the damaged membrane is removed to the deck (removal = the damage rectangle); a new BASE sheet extends
#                    6 in past the damage on every side; a new CAP sheet extends ANOTHER 6 in past the base on every side.
#                    1 x 1 ft damage: 1 SF removed, 2 x 2 = 4 SF base, 3 x 3 = 9 SF cap.
#   CAP_REPLACEMENT  the damaged CAP sheet is removed (removal = the damage rectangle, cap only); the base is retained ONLY
#                    because the estimator confirmed it sound (core holds the claim otherwise); a new cap extends 6 in past
#                    the damage on every side. No new base.
#   CAP_OVERLAY      NO membrane is removed; only because the estimator confirmed the existing membrane otherwise sound and
#                    the overlay suitable for the actual assembly (core holds otherwise); a cap extends 6 in past the damage.
# Plan area on the facet plane (the facet frame is true on-slope feet), before waste or laps — none is added, and no
# installation, lap or manufacturer detail is assumed. Billed in SQ under this package's two repair-layer categories with
# the SF in the line's own words. REMOVAL IS A STATED FACT, NEVER A LINE: no removal, tear-off or disposal line is emitted
# and no price or estimating selector is assigned to anything here (Director D-R4b-5; DQA-03).
# =====================================================================================================================
FIELD_REPAIR_TYPES = ("FULL_DEPTH", "CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT = 0.5     # Q2: base 6 in past the damage, every side (full depth)
FIELD_REPAIR_CAP_BEYOND_BASE_FT = 0.5        # Q2: cap ANOTHER 6 in past the base, every side (full depth)
FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT = 0.5      # Q2: cap 6 in past the damage, every side (cap replacement / overlay)
REMOVAL_TO_DECK = "TO_DECK"
REMOVAL_CAP_ONLY = "CAP_ONLY"
_FR_TYPE_WORDS = {"FULL_DEPTH": "full-depth repair", "CAP_REPLACEMENT": "cap-sheet replacement",
                  "CAP_OVERLAY": "cap-sheet overlay"}
FIELD_REPAIR_BASE_ITEM_FMT = "Modified-bitumen field-repair base sheet \u2014 {label}: new base {w} \u00d7 {h} ft = {sf} SF"
FIELD_REPAIR_CAP_ITEM_FMT = ("Modified-bitumen field-repair cap sheet \u2014 {label} ({kind}): new cap {w} \u00d7 {h} ft = "
                             "{sf} SF; {removal}")
FIELD_REPAIR_BASE_CITATION = ("Owner field ruling MB-01 Q2 (2026-11-25) \u2014 full-depth field repair: new base sheet 6 in past "
                              "the damage on every side; plan area, no waste or lap added")
FIELD_REPAIR_CAP_CITATION = ("Owner field ruling MB-01 Q2 (2026-11-25) \u2014 field repair cap sheet: 6 in past the base "
                             "(full depth) or past the damage (cap replacement / overlay) on every side; plan area, no waste or "
                             "lap added")
FIELD_REPAIR_UNPRICED_REMOVAL = "removal stated as a fact, not priced as a separate line (no estimating selector assigned)"
# FRAME MB-01b R4b r1a (F-R4b-MIXCAP-01): Owner Q2 offers Combine Cap Sheets for adjacent cap-only replacements OR overlays
# whose caps overlap. A combined cap over one of each is ONE cap sheet, but its members keep their own operations: each
# cap-sheet replacement removes its own damaged cap (base confirmed sound and retained), each overlay removes nothing
# (membrane confirmed sound, overlay suitable). Core hands such a group over as this unit type with `member_types`.
FIELD_REPAIR_MIXED_CAP = "MIXED_CAP_ONLY"
FIELD_REPAIR_CAP_ONLY_TYPES = ("CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_MIXED_CAP_KIND_WORDS = "combined cap sheet over a cap-sheet replacement and a cap-sheet overlay"


def _fr_fmt(v):
    """A physical figure in the line's own words: exact to 4 decimals, never fewer than 2 (4.00, 10.625, 8.9375)."""
    s = f"{float(v):.4f}".rstrip("0")
    return s + "0" * max(0, 2 - len(s.split(".")[1]))


def _fr_num(v, what):
    import math
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"FRAME: a field repair's {what} must be a finite number; got {v!r}")
    return float(v)


def _fr_box(box, what="damage rectangle"):
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        raise ValueError(f"FRAME: a field repair's {what} must be (x0, y0, x1, y1); got {box!r}")
    b = tuple(_fr_num(v, what) for v in box)
    if not (b[2] > b[0] and b[3] > b[1]):
        raise ValueError(f"FRAME: a field repair's {what} must have a positive width and height; got {box!r}")
    return b


def _fr_grow(b, e):
    return (b[0] - e, b[1] - e, b[2] + e, b[3] + e)


def field_repair_layers(repair_type, damage_box):
    """The package operation `field_repair_layers`: the PHYSICAL footprints of one field repair (see the banner).
    {"removal": (REMOVAL_TO_DECK | REMOVAL_CAP_ONLY, box) | None, "base": box | None, "cap": box}, every box in the damage
    rectangle's own frame. An unknown type or an impossible rectangle RAISES by name — nothing is defaulted."""
    if repair_type not in FIELD_REPAIR_TYPES:
        raise ValueError(f"FRAME: {repair_type!r} is not a '{SYSTEM_ID}' field-repair type; known: {list(FIELD_REPAIR_TYPES)}")
    d = _fr_box(damage_box)
    if repair_type == "FULL_DEPTH":
        base = _fr_grow(d, FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT)
        return {"removal": (REMOVAL_TO_DECK, d), "base": base, "cap": _fr_grow(base, FIELD_REPAIR_CAP_BEYOND_BASE_FT)}
    if repair_type == "CAP_REPLACEMENT":
        return {"removal": (REMOVAL_CAP_ONLY, d), "base": None, "cap": _fr_grow(d, FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT)}
    return {"removal": None, "base": None, "cap": _fr_grow(d, FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT)}


def _fr_dims(v, what):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ValueError(f"FRAME: a field-repair unit's {what} must be (width, height); got {v!r}")
    w, h = _fr_num(v[0], what), _fr_num(v[1], what)
    if not (w > 0 and h > 0):
        raise ValueError(f"FRAME: a field-repair unit's {what} must be positive; got {v!r}")
    return w, h


def _fr_removal_words(repair_type, removals, kind):
    if repair_type == "CAP_OVERLAY":
        if removals:
            raise ValueError("FRAME: a cap-sheet overlay removes no membrane; a removal was handed to it")
        return ("no membrane removed (overlay); the estimator confirmed the existing membrane otherwise sound and the "
                "overlay suitable for this assembly")
    if not removals:
        raise ValueError(f"FRAME: a {_FR_TYPE_WORDS[repair_type]} states its removal; none was handed to it")
    want = REMOVAL_TO_DECK if repair_type == "FULL_DEPTH" else REMOVAL_CAP_ONLY
    parts = []
    for r in removals:
        if not isinstance(r, (list, tuple)) or len(r) != 4 or r[1] != want:
            raise ValueError(f"FRAME: a {_FR_TYPE_WORDS[repair_type]} removal must be {want}; got {r!r}")
        w, h = _fr_dims(r[2:], "removal")
        parts.append(f"{r[0]} {_fr_fmt(w)} \u00d7 {_fr_fmt(h)} ft = {_fr_fmt(w * h)} SF")
    if repair_type == "FULL_DEPTH":
        lead = ("estimator-confirmed continuous removal to the deck " if kind == "CONTINUOUS"
                else "damaged membrane removed to the deck: ")
        return f"{lead}{'; '.join(parts)} \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}"
    return (f"damaged cap sheet removed: {'; '.join(parts)}, existing base sheet confirmed sound by the estimator and "
            f"retained \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}")


def _fr_mixed_cap_removal_words(member_types, removals):
    """FRAME MB-01b R4b r1a: the member-by-member facts of a combined cap over a cap-sheet replacement and a cap-sheet
    overlay. Every replacement member must hand over exactly its own CAP_ONLY removal; no overlay member may have one.
    Anything else RAISES — the combined line is never worded from one member's operation."""
    if not isinstance(member_types, (list, tuple)) or len(member_types) < 2:
        raise ValueError(f"FRAME: a mixed combined cap names its members and their types; got {member_types!r}")
    ids, types = [], {}
    for mt in member_types:
        if not isinstance(mt, (list, tuple)) or len(mt) != 2 or not str(mt[0]).strip() or mt[1] not in FIELD_REPAIR_CAP_ONLY_TYPES:
            raise ValueError(f"FRAME: a mixed combined cap member must be (id, CAP_REPLACEMENT | CAP_OVERLAY); got {mt!r}")
        mid = str(mt[0])
        if mid in types:
            raise ValueError(f"FRAME: a mixed combined cap names {mid} twice")
        ids.append(mid)
        types[mid] = mt[1]
    if set(types.values()) != set(FIELD_REPAIR_CAP_ONLY_TYPES):
        raise ValueError("FRAME: a mixed combined cap joins at least one cap-sheet replacement and one cap-sheet overlay")
    by_id = {}
    for r in removals:
        if not isinstance(r, (list, tuple)) or len(r) != 4 or r[1] != REMOVAL_CAP_ONLY:
            raise ValueError(f"FRAME: a mixed combined cap removal must be {REMOVAL_CAP_ONLY}; got {r!r}")
        rid = str(r[0])
        if types.get(rid) != "CAP_REPLACEMENT" or rid in by_id:
            raise ValueError(f"FRAME: a mixed combined cap removal must belong to one of its cap-sheet replacements, once; "
                             f"got {r!r}")
        by_id[rid] = _fr_dims(r[2:], "removal")
    if set(by_id) != {m for m in ids if types[m] == "CAP_REPLACEMENT"}:
        raise ValueError("FRAME: every cap-sheet replacement of a mixed combined cap states its own removal")
    parts = []
    for mid in ids:
        if types[mid] == "CAP_REPLACEMENT":
            w, h = by_id[mid]
            parts.append(f"{mid} cap-sheet replacement: damaged cap sheet removed {_fr_fmt(w)} \u00d7 {_fr_fmt(h)} ft = "
                         f"{_fr_fmt(w * h)} SF, existing base sheet confirmed sound by the estimator and retained")
        else:
            parts.append(f"{mid} cap-sheet overlay: no membrane removed, the estimator confirmed the existing membrane "
                         f"otherwise sound and the overlay suitable for this assembly")
    return f"{'; '.join(parts)} \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}"


def field_repair_scope(units):
    """The package operation `field_repair_scope`: the lines of the confirmed, unheld field-repair units core hands over.
    Each unit: {"label", "repair_type", "kind": SINGLE | CONTINUOUS | COMBINE_CAP, "removals": [(id, role, w, h), ...],
    "base": (w, h) | None, "cap": (w, h), "keep_separate_with": [ids]}. A FULL_DEPTH unit bills one base line and one cap
    line; a cap replacement or overlay bills one cap line. Impossible input RAISES — core validated every unit, so a silent
    default would price a repair nobody confirmed."""
    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a field-repair unit must be a record; got {u!r}")
        rt, kind, label = u.get("repair_type"), u.get("kind"), str(u.get("label") or "").strip()
        mixed = rt == FIELD_REPAIR_MIXED_CAP          # FRAME MB-01b R4b r1a: a combined cap over a replacement and an overlay
        if (rt not in FIELD_REPAIR_TYPES and not mixed) or kind not in ("SINGLE", "CONTINUOUS", "COMBINE_CAP") or not label:
            raise ValueError(f"FRAME: an impossible field-repair unit {u!r}")
        if (kind == "CONTINUOUS" and rt != "FULL_DEPTH") or (kind == "COMBINE_CAP" and rt == "FULL_DEPTH"):
            raise ValueError(f"FRAME: a {kind} unit cannot be a {rt}")
        if mixed != (kind == "COMBINE_CAP" and "member_types" in u):
            raise ValueError(f"FRAME: only a combined cap over a cap-sheet replacement and a cap-sheet overlay is a mixed "
                             f"unit, and it carries member_types; unit {label} disagrees")
        if (rt == "FULL_DEPTH") != (u.get("base") is not None):
            raise ValueError(f"FRAME: only a full-depth repair has a new base sheet; unit {label} ({rt}) disagrees")
        removal = (_fr_mixed_cap_removal_words(u.get("member_types"), list(u.get("removals") or ())) if mixed
                   else _fr_removal_words(rt, list(u.get("removals") or ()), kind))
        cw, ch = _fr_dims(u.get("cap"), "cap")
        ks = [str(x) for x in (u.get("keep_separate_with") or ())]
        cap_cite = FIELD_REPAIR_CAP_CITATION + (
            f"; the estimator confirmed this cap is kept separate from {', '.join(ks)} (the caps overlap; nothing is "
            f"subtracted and no lap is assumed)" if ks else "")
        if rt == "FULL_DEPTH":
            bw, bh = _fr_dims(u.get("base"), "base")
            out.append(ScopeLine(FIELD_REPAIR_BASE_ITEM_FMT.format(label=label, w=_fr_fmt(bw), h=_fr_fmt(bh),
                                                                   sf=_fr_fmt(bw * bh)),
                                 REPAIR_BASE_SHEET_CATEGORY_ID, round(bw * bh / 100.0, 4), "SQ", "AUTO",
                                 FIELD_REPAIR_BASE_CITATION, xact_code=None, material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(FIELD_REPAIR_CAP_ITEM_FMT.format(label=label,
                                                              kind=FIELD_REPAIR_MIXED_CAP_KIND_WORDS if mixed
                                                              else _FR_TYPE_WORDS[rt], w=_fr_fmt(cw),
                                                              h=_fr_fmt(ch), sf=_fr_fmt(cw * ch), removal=removal),
                             REPAIR_CAP_SHEET_CATEGORY_ID, round(cw * ch / 100.0, 4), "SQ", "AUTO", cap_cite,
                             xact_code=None, material_profile_id=SYSTEM_ID))
    return out


# =====================================================================================================================
# FRAME MB-01b OS-LOCAL r1 — ONE LOCALIZED FULL-DEPTH REPAIR ACROSS A GENUINE CONCAVE PITCH BREAK (package operation
# `localized_transition_repair_scope`; Owner field rulings MB-01 Q2 / Q3, OD-R3-1L and OD-R3-1W A1, 2026-11-29; OS-LOCAL r1
# build authorization 2026-12-05)
#
# Core (transition_events §1k + module2_assembly) has found the run, both retained facets, the developed-surface frame and every
# geometric / interference refusal; it hands this package ONE unit per estimator-confirmed event, every box in the run's own
# developed-surface frame (s along the break from its first point, d perpendicular to it on each facet's own slope plane:
# negative onto the lower facet, positive up the steeper upper facet), true feet. This package owns the PHYSICAL rule:
#   * the actual removal is the estimator's confirmed field fact, PER EXISTING LAYER (Director continuation DIR-OL-B-01,
#     2026-12-05, implementing the original OL05 contract): the existing base sheet, the existing cap sheet and the existing
#     reinforcement strip each have their own confirmed removal box. The installed base / cap below are ALWAYS derived from the
#     DAMAGE rectangle (OD-R3-1W A1) — a larger removal adds no material and is never enlarged, clipped or re-derived. A
#     removal is accepted only where it is physically consistent: the base removal covers the damage (full depth); the cap is
#     removed over at least the base removal (it lies on it); the strip removal lies within the existing strip, is under the cap
#     removal and covers every part of the existing strip over the removed base; each new layer covers its own removed layer and
#     overlaps retained material of that layer on every side (the base and cap; the strip's lengthwise ends are the strip's own
#     extent — no splice length is invented here). Whether that overlap is SUFFICIENT is the estimator's confirmed fact (core
#     holds the event when it is not confirmed). Anything else is held by name, never resized;
#   * new base: s = [s0 − 6 in, s1 + 6 in], lower d = d0 − 6 in, upper d = max(d1 + 6 in, 12 in) — the GREATER of the ordinary
#     upper boundary and the 12 in upslope minimum from the break (never 12 in added to the 6 in, never a longer repair cut);
#   * new cap: 6 in past the new base on every side (a 12 in base minimum therefore puts the cap at 18 in);
#   * the actually disturbed reinforcement strip is restored between the new base and the new cap (OD-R3-1L). Its installed
#     extent is the estimator's confirmed field fact (stations along the break and a 12–18 in width, centred on the break) —
#     never the run, the damage length, the base length or a guessed lap; it must lie on the new base and cover the part of the
#     existing strip (its confirmed actual width) actually removed, or the unit is held by name.
# Lines (raw slope-plane areas, SQ = raw / 100 to 4 decimals, once per layer, each split by facet in its words): the new base and
# the restored strip on the package's repair base-sheet id, the new cap on its repair cap-sheet id. Each layer's own removal is a
# stated fact in that layer's line (never one shared "removed" figure), never a line of its own. No metal, cant, ice & water, board, deck, labour, waste, lap, selector, code or price. Impossible
# input RAISES (core validated it); a physical fit the rule does not settle is returned as a named hold with no lines kept.
# =====================================================================================================================
LOCAL_TRANSITION_BASE_UPSLOPE_MIN_FT = 1.0      # OD-R3-1W A1: the upper base boundary at least 12 in up the steeper slope
LOCAL_TRANSITION_ITEM_MARK = "localized pitch-break repair"
LOCAL_TRANSITION_NOT_AT_BREAK = "LOCAL_TRANSITION_NOT_AT_BREAK"
LOCAL_TRANSITION_CUTOUT = "LOCAL_TRANSITION_CUTOUT"
LOCAL_TRANSITION_STRIP = "LOCAL_TRANSITION_STRIP"
_LT_TOL = 1e-9
LOCAL_TRANSITION_BASE_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run} ({lower} lower / {upper} "
                                  "upper): new base sheet {w} × {h} ft = {sf} SF on the two slope planes ({lower} {a} SF + "
                                  "{upper} {b} SF), its upper edge {up} ft up the steeper slope from the break; existing base "
                                  "sheet removed to the deck (confirmed) {rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} "
                                  "{rb} SF) — " + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_STRIP_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run}: restored reinforcement "
                                   "strip {w} ft × {win} in = {sf} SF, centred on the break, installed on the new base sheet "
                                   "and under the new cap sheet (estimator-confirmed extent); existing {we} in strip removed "
                                   "(confirmed) {rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} {rb} SF) — "
                                   + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_CAP_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run}: new cap sheet {w} × "
                                 "{h} ft = {sf} SF ({lower} {a} SF + {upper} {b} SF); existing cap sheet removed (confirmed) "
                                 "{rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} {rb} SF) — "
                                 + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_BASE_CITATION = ("Owner field rulings MB-01 Q2 (2026-11-25) and OD-R3-1W A1 (2026-11-29) — localized full-"
                                  "depth repair reaching a concave pitch break: new base sheet 6 in past the damage, its upper "
                                  "edge at least 12 in up the steeper slope from the break (the greater of the two); slope-plane "
                                  "area, no waste or lap added")
LOCAL_TRANSITION_STRIP_CITATION = ("Owner field rulings MB-01 Q3 (2026-11-25) and OD-R3-1L (2026-11-29) — the actually "
                                   "disturbed reinforcement strip restored between the new base and cap sheets; its installed "
                                   "extent is the estimator's confirmed field fact")
LOCAL_TRANSITION_CAP_CITATION = ("Owner field rulings MB-01 Q2 (2026-11-25) and OD-R3-1W A1 (2026-11-29) — new cap sheet 6 in "
                                 "past the new base on every side; slope-plane area, no waste or lap added")


def _lt_box(b, what):
    if not isinstance(b, (list, tuple)) or len(b) != 4:
        raise ValueError(f"FRAME: a localized pitch-break repair's {what} must be (s0, d0, s1, d1); got {b!r}")
    v = tuple(_fr_num(x, what) for x in b)
    if not (v[2] > v[0] and v[3] > v[1]):
        raise ValueError(f"FRAME: a localized pitch-break repair's {what} must have a positive length and depth; got {b!r}")
    return v


def _lt_area(b):
    return (b[2] - b[0]) * (b[3] - b[1]) if b is not None else 0.0


def _lt_split(b):
    """(lower SF, upper SF) — the parts of a developed-surface box below (d < 0) and above (d > 0) the break."""
    lo = (b[2] - b[0]) * max(0.0, min(b[3], 0.0) - b[1])
    up = (b[2] - b[0]) * max(0.0, b[3] - max(b[1], 0.0))
    return lo, up


def _lt_within(inner, outer):
    return (inner[0] >= outer[0] - _LT_TOL and inner[1] >= outer[1] - _LT_TOL and inner[2] <= outer[2] + _LT_TOL
            and inner[3] <= outer[3] + _LT_TOL)


def localized_transition_layers(damage):
    """The derived physical footprints of one unit (developed-surface boxes): {"base", "cap"} from the damage rectangle."""
    d = _lt_box(damage, "damage rectangle")
    base = (d[0] - FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT, d[1] - FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT,
            d[2] + FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT,
            max(d[3] + FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT, LOCAL_TRANSITION_BASE_UPSLOPE_MIN_FT))
    return {"base": base, "cap": _fr_grow(base, FIELD_REPAIR_CAP_BEYOND_BASE_FT),}   # OS-LOCAL r1: own text (R4b anchor stays unique)


LOCAL_TRANSITION_REMOVAL_ROLES = ("base", "cap", "strip")   # the existing layers each with their own confirmed removal


def _lt_inside(inner, outer):
    """inner strictly inside outer on every side (a positive overlap of the new layer onto retained material all round)."""
    return (inner[0] > outer[0] + _LT_TOL and inner[1] > outer[1] + _LT_TOL and inner[2] < outer[2] - _LT_TOL
            and inner[3] < outer[3] - _LT_TOL)


def _lt_cap_box(a, b):
    """The intersection box of a and b, or None."""
    if a is None or b is None:
        return None
    x = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return x if x[2] - x[0] > _LT_TOL and x[3] - x[1] > _LT_TOL else None


def localized_transition_repair_scope(units):
    """The package operation `localized_transition_repair_scope` (see the banner). Each unit: {"label", "run", "lower_face_id",
    "upper_face_id", "damage": box, "removal": {"base": box, "cap": box, "strip": box}, "strip": {"s0", "s1", "width_in",
    "existing_width_in"}}. Returns one record per unit: {"holds": [(code, words)], "layers": {"damage", "removal_base",
    "removal_cap", "strip_removed", "base", "cap", "strip"}, "facts": {...}, "lines": [ScopeLine, ...]} — `lines` is [] whenever
    `holds` is not."""
    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a localized pitch-break repair unit must be a record; got {u!r}")
        label, run = str(u.get("label") or "").strip(), str(u.get("run") or "").strip()
        lower, upper = str(u.get("lower_face_id") or "").strip(), str(u.get("upper_face_id") or "").strip()
        if not (label and run and lower and upper) or lower == upper:
            raise ValueError(f"FRAME: an impossible localized pitch-break repair unit {u!r}")
        dmg = _lt_box(u.get("damage"), "damage rectangle")
        rm = u.get("removal")
        if not isinstance(rm, dict) or set(rm) != set(LOCAL_TRANSITION_REMOVAL_ROLES):
            raise ValueError(f"FRAME: a localized pitch-break repair's confirmed removal must be one box for each existing layer "
                             f"{list(LOCAL_TRANSITION_REMOVAL_ROLES)}; got {rm!r}")
        rb_, rc_, rs_ = (_lt_box(rm["base"], "confirmed base-sheet removal"), _lt_box(rm["cap"], "confirmed cap-sheet removal"),
                         _lt_box(rm["strip"], "confirmed strip removal"))
        st = u.get("strip")
        if not isinstance(st, dict) or set(st) != {"s0", "s1", "width_in", "existing_width_in"}:
            raise ValueError(f"FRAME: a localized pitch-break repair's strip facts must be s0, s1, width_in, existing_width_in; "
                             f"got {st!r}")
        s0, s1 = _fr_num(st["s0"], "strip station"), _fr_num(st["s1"], "strip station")
        win, wex = _fr_num(st["width_in"], "strip width"), _fr_num(st["existing_width_in"], "existing strip width")
        lo_w, hi_w = REINFORCEMENT_WIDTH_RANGE_IN
        if not s1 > s0 or not (lo_w <= win <= hi_w) or not (lo_w <= wex <= hi_w):
            raise ValueError(f"FRAME: a localized pitch-break repair's strip must have a positive length and widths of "
                             f"{lo_w:g}–{hi_w:g} in; got {st!r}")
        lay = localized_transition_layers(dmg)
        base, cap = lay["base"], lay["cap"]
        strip = (s0, -win / 24.0, s1, win / 24.0)
        band = (float("-inf"), -wex / 24.0, float("inf"), wex / 24.0)       # the existing strip, across the break
        under_base = _lt_cap_box(rb_, band)                                   # existing strip lying on the removed base
        holds = []
        if not (dmg[1] <= _LT_TOL and dmg[3] >= -_LT_TOL):
            holds.append((LOCAL_TRANSITION_NOT_AT_BREAK, "the damage rectangle does not reach the pitch break (it must cross or "
                                                         "touch it for the localized pitch-break rule to apply)"))
        # the confirmed per-layer removal (a full-depth repair): physically consistent, inside its own new layer
        if not _lt_within(dmg, rb_):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed base-sheet removal does not cover the damage (a full-depth "
                                                   "repair removes the base sheet over all of it)"))
        if not _lt_within(rb_, rc_):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed cap-sheet removal does not cover the confirmed base-sheet "
                                                   "removal (the cap sheet lies on the base sheet, so it must be removed over it)"))
        if not _lt_inside(rb_, base):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed base-sheet removal reaches or passes the edge of the new base "
                                                   "sheet derived from the damage (the new base must cover it and overlap the "
                                                   "retained base sheet all round; it is never enlarged to suit a larger cut)"))
        if not _lt_inside(rc_, cap):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed cap-sheet removal reaches or passes the edge of the new cap "
                                                   "sheet derived from the damage (the new cap must cover it and overlap the "
                                                   "retained cap sheet all round; it is never enlarged to suit a larger cut)"))
        if not _lt_within(strip, base):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed restored strip does not lie on the new base sheet (it is "
                                                  "installed between the new base and the new cap)"))
        if not _lt_within(rs_, band):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal reaches beyond the existing strip's confirmed "
                                                  "width"))
        if not _lt_within(rs_, rc_):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal is not under the confirmed cap-sheet removal (the "
                                                  "strip lies under the cap sheet)"))
        if under_base is None or not _lt_within(under_base, rs_):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal does not cover the existing strip lying on the "
                                                  "removed base sheet (it cannot stay in place over a removed base)"))
        if not _lt_within(rs_, strip):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed restored strip does not cover the strip actually removed"))
        facts = {"damage_SF": _lt_area(dmg),
                 "removal_base_SF": _lt_area(rb_), "removal_base_split_SF": _lt_split(rb_),
                 "removal_cap_SF": _lt_area(rc_), "removal_cap_split_SF": _lt_split(rc_),
                 "strip_removed_SF": _lt_area(rs_), "strip_removed_split_SF": _lt_split(rs_),
                 "base_SF": _lt_area(base), "base_split_SF": _lt_split(base), "cap_SF": _lt_area(cap),
                 "cap_split_SF": _lt_split(cap), "strip_SF": _lt_area(strip), "strip_split_SF": _lt_split(strip),
                 "strip_width_in": win, "existing_strip_width_in": wex, "base_upper_ft": base[3]}
        layers = {"damage": dmg, "removal_base": rb_, "removal_cap": rc_, "strip_removed": rs_, "base": base, "cap": cap,
                  "strip": strip}
        lines = []
        if not holds:
            f = _fr_fmt
            w = dict(label=label, run=run, lower=lower, upper=upper)

            def rem(b, key):
                a_, b2 = facts[key + "_split_SF"]
                return dict(rw=f(b[2] - b[0]), rh=f(b[3] - b[1]), rsf=f(facts[key + "_SF"]), ra=f(a_), rb=f(b2))
            ba, bb = facts["base_split_SF"]
            ca, cb = facts["cap_split_SF"]
            lines = [
                ScopeLine(LOCAL_TRANSITION_BASE_ITEM_FMT.format(w=f(base[2] - base[0]), h=f(base[3] - base[1]),
                                                                sf=f(facts["base_SF"]), a=f(ba), b=f(bb), up=f(base[3]),
                                                                **rem(rb_, "removal_base"), **w),
                          REPAIR_BASE_SHEET_CATEGORY_ID, round(facts["base_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_BASE_CITATION, xact_code=None, material_profile_id=SYSTEM_ID),
                ScopeLine(LOCAL_TRANSITION_STRIP_ITEM_FMT.format(w=f(s1 - s0), win=f"{win:g}", sf=f(facts["strip_SF"]),
                                                                 we=f"{wex:g}", **rem(rs_, "strip_removed"), **w),
                          REPAIR_BASE_SHEET_CATEGORY_ID, round(facts["strip_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_STRIP_CITATION, xact_code=None, material_profile_id=SYSTEM_ID),
                ScopeLine(LOCAL_TRANSITION_CAP_ITEM_FMT.format(w=f(cap[2] - cap[0]), h=f(cap[3] - cap[1]),
                                                               sf=f(facts["cap_SF"]), a=f(ca), b=f(cb),
                                                               **rem(rc_, "removal_cap"), **w),
                          REPAIR_CAP_SHEET_CATEGORY_ID, round(facts["cap_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_CAP_CITATION, xact_code=None, material_profile_id=SYSTEM_ID),
            ]
        out.append({"holds": holds, "layers": layers, "facts": facts, "lines": lines})
    return out



# =====================================================================================================================
# FRAME MB-01b R5a r1 — THE ORDINARY WALL ASSEMBLY ON A REPLACED MODBIT FACET (package operation `wall_assembly_scope`)
#
# Owner field ruling MB-01 Q1 (2026-11-25) with the R5a rulings Q-R5-1 / Q-R5-2 (2026-11-27), BUILD authorized 2026-11-27:
#   * the 12 in membrane leg is UNCHANGED (WALL_LEG_FT, WALL_EDGE_TYPES and expand_scope's leg row above are not touched);
#   * the TOP TERMINATION matches actual construction: termination bar only, counterflashing only, BOTH when both exist on
#     the run, or an affirmative NO SEPARATE TERMINATION (the membrane terminates behind existing siding). Never chosen
#     automatically; a blank answer is never "none";
#   * the CANT STRIP: an existing bonded cant is removed and replaced (the default Page 2 shows for that existing
#     condition) or retained on the estimator's affirmative dry / sound / undamaged / suitable confirmation; with NO
#     existing cant, a new cant is installed or the estimator confirms none is required. The four are mutually exclusive;
#     R&R and INSTALL are different operations even at the same LF.
# Each selected item bills the run's physical contact LF ONCE (a BOTH run bills each termination item once); an affirmative
# non-billable answer bills nothing and is returned as a FACT, never as a zero-quantity row. No price, estimating code,
# selector, inclusion, waste or lap. Core owns the run inventory, ownership, staleness and the gate; this package owns which
# edge types are walls, the answer vocabulary, what each answer bills and the words.
# =====================================================================================================================
WALL_TERMINATIONS = ("BAR", "COUNTERFLASHING", "BOTH", "NONE")
WALL_CANT_TREATMENTS = ("R_AND_R", "RETAIN", "INSTALL", "NOT_REQUIRED")
WALL_CANT_WHEN_EXISTING = ("R_AND_R", "RETAIN")
WALL_CANT_WHEN_ABSENT = ("INSTALL", "NOT_REQUIRED")
WALL_DESIGNATIONS = ("ORDINARY", "PARAPET", "UNSUPPORTED")
TERMINATION_BAR_CATEGORY_ID = "TERMINATION_BAR"      # shared metal (shared_category_registry), declared in USES
CANT_STRIP_CATEGORY_ID = "CANT_STRIP"                # shared physical strip (shared_category_registry), declared in USES
WALL_COUNTERFLASH_ITEM = "Counterflashing at wall — over the 12″ membrane leg"
WALL_TERMINATION_BAR_ITEM = "Termination bar at wall — top of the 12″ membrane leg"
WALL_CANT_RR_ITEM = "Cant strip — remove and replace the existing bonded cant (roof-to-wall corner)"
WALL_CANT_INSTALL_ITEM = "Cant strip — install new (no existing cant; nothing removed)"
WALL_ASSEMBLY_CITATION = ("Owner field ruling MB-01 Q1 (2026-11-25) and R5a rulings (2026-11-27) — wall assembly matched to "
                          "the actual construction the estimator recorded; physical contact length, no waste or lap added")
WALL_ASSEMBLY_HOLDS = ("WALL_TERMINATION_PENDING", "WALL_CANT_PENDING", "WALL_CANT_RETAIN_UNCONFIRMED",
                       "WALL_CANT_RETAIN_NOT_SUITABLE", "WALL_CANT_NOT_REQUIRED_UNCONFIRMED",
                       "WALL_RUN_UNSUPPORTED_DESIGNATION",
                       # FRAME MB-01b R5b r1: the parapet run's own pending answers (all WALL_ so page 2's wall panel and its
                       # Continue refusal route them; none is a physical hold — the four Owner choices are settled)
                       "WALL_PARAPET_DETAILS_PENDING", "WALL_PARAPET_SECTIONS_INVALID", "WALL_PARAPET_TERMINATION_PENDING",
                       "WALL_PARAPET_COPING_OPERATION_PENDING", "WALL_PARAPET_COPING_COVERAGE_PENDING",
                       "WALL_PARAPET_COPING_WIDTH_UNCONFIRMED", "WALL_PARAPET_WRAP_WIDTH_UNCONFIRMED",
                       "WALL_PARAPET_WRAP_DROP_MISSING",
                       # FRAME MB-01b R5b r1 native amendment (D-N2 Option A): an explicit ORDINARY answer on a native
                       # EagleView PARAPET line — never downgraded, never billed as an ordinary wall
                       "WALL_PARAPET_NATIVE_TYPE_REVIEW")
# FRAME MB-01b R5b r1 native amendment (D-N1): EagleView's documented PARAPET line type. A SOURCE classification, not inferred
# geometry, and NOT an ordinary wall edge: it is deliberately kept OUT of WALL_EDGE_TYPES, so expand_scope never gives it the
# ordinary 12in leg (nor a drip edge), answered or not. wall_assembly_scope answers it with the parapet assessment. Compared
# case-insensitively at this seam, exactly as core compares VALLEY.
NATIVE_PARAPET_EDGE_TYPES = ("PARAPET",)


def _is_native_parapet(edge_type) -> bool:
    return str(edge_type or "").strip().upper() in NATIVE_PARAPET_EDGE_TYPES


def _wall_lf(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"FRAME: a wall run's length must be a number; got {v!r}")
    if not (x == x and x not in (float("inf"), float("-inf")) and x > 0):
        raise ValueError(f"FRAME: a wall run's length must be positive and finite; got {v!r}")
    return round(x, 2)


def _wall_termination_words(t, lf):
    return {"BAR": f"termination bar at the top of the 12″ leg — {lf:.2f} LF",
            "COUNTERFLASHING": f"counterflashing over the 12″ leg — {lf:.2f} LF",
            "BOTH": f"termination bar and counterflashing, both present on this run — {lf:.2f} LF each",
            "NONE": ("no separate termination item: the membrane terminates behind the existing siding "
                     "(estimator-confirmed actual construction)")}[t]


def _wall_cant_words(c, lf):
    return {"R_AND_R": f"existing bonded cant strip removed and replaced — {lf:.2f} LF",
            "RETAIN": ("existing cant strip retained: the estimator confirmed it dry, sound, undamaged and suitable for "
                       "reuse — no cant line"),
            "INSTALL": f"no existing cant strip; a new cant strip is installed — {lf:.2f} LF (nothing removed)",
            "NOT_REQUIRED": "no existing cant strip; the estimator confirmed none is required — no cant line"}[c]


# ---- FRAME MB-01b R5b r1: THE ONE CANT RULE, read by the ordinary wall and by the parapet base --------------------------------
# Owner Q1 item 2, Q-R5-2 (ordinary wall) and Q-R5-4(a) (parapet base: "Same options as the wall"). One authority for the four
# mutually exclusive treatments, their validation and their holds; the ordinary wall's words, hold texts and items are passed in
# unchanged, so an ordinary run is byte-identical to R5a r1. A parapet base passes its own words and items.
def _cant_validate(rid, c, ce, cc, what=""):
    """RAISE by name for an unknown or contradictory cant answer. `what` names a parapet's own fields ('' for the wall)."""
    if c is not None and c not in WALL_CANT_TREATMENTS:
        raise ValueError(f"FRAME: wall run {rid}: unknown {what}cant treatment {c!r}; one of {WALL_CANT_TREATMENTS} or unanswered")
    if ce not in (None, True, False) or cc not in (None, True, False):
        raise ValueError(f"FRAME: wall run {rid}: the {what}existing-cant and confirmation answers are yes / no / unanswered")
    if c is not None and (ce is None or (c in WALL_CANT_WHEN_EXISTING) != (ce is True)):
        raise ValueError(f"FRAME: wall run {rid}: {what}cant treatment {c} contradicts the existing-cant answer {ce!r} "
                         f"(R_AND_R / RETAIN need an existing cant; INSTALL / NOT_REQUIRED need none)")
    if cc is not None and c not in ("RETAIN", "NOT_REQUIRED"):
        raise ValueError(f"FRAME: wall run {rid}: a {what}confirmation is recorded only for RETAIN or NOT_REQUIRED; got "
                         f"{cc!r} with {c!r}")


def _cant_assess(label, lf, c, ce, cc, texts):
    """(holds, lines, fact) for an already-validated cant answer. `texts` carries the place's own words: hold texts
    ('pending', 'retain_unconfirmed', 'retain_not_suitable', 'not_required_unconfirmed'), item texts ('rr', 'install') and the
    fact function ('words'). Each billed treatment bills the run's contact LF once; RETAIN / NOT_REQUIRED bill nothing."""
    holds, lines, fact = [], [], None
    if ce is None or c is None:
        holds.append(("WALL_CANT_PENDING", texts["pending"]))
    elif c == "RETAIN" and cc is not True:
        holds.append(("WALL_CANT_RETAIN_UNCONFIRMED", texts["retain_unconfirmed"]) if cc is None else
                     ("WALL_CANT_RETAIN_NOT_SUITABLE", texts["retain_not_suitable"]))
    elif c == "NOT_REQUIRED" and cc is not True:
        holds.append(("WALL_CANT_NOT_REQUIRED_UNCONFIRMED", texts["not_required_unconfirmed"]))
    else:
        fact = texts["words"](c, lf)
        if c in ("R_AND_R", "INSTALL"):
            lines.append(ScopeLine(texts["rr"] if c == "R_AND_R" else texts["install"],
                                   CANT_STRIP_CATEGORY_ID, lf, "LF", "AUTO",
                                   f"{texts['citation']}; {label} {lf:.2f} LF", xact_code=None,
                                   material_profile_id=SYSTEM_ID))
    return holds, lines, fact


def _wall_cant_texts(label):
    """The ordinary wall's cant words — verbatim R5a r1."""
    return {"pending": (f"{label}: record whether a cant strip exists at this wall and its treatment (existing: remove "
                        f"and replace, or retain if sound; none: install new, or confirm none is required)"),
            "retain_unconfirmed": (f"{label}: retaining the existing cant needs the estimator's confirmation that it is dry, "
                                   f"sound, undamaged and suitable for reuse"),
            "retain_not_suitable": (f"{label}: the existing cant was NOT confirmed suitable for reuse, so it cannot be retained; "
                                    f"choose remove and replace"),
            "not_required_unconfirmed": f"{label}: “no cant strip required” needs the estimator's confirmation",
            "rr": WALL_CANT_RR_ITEM, "install": WALL_CANT_INSTALL_ITEM, "words": _wall_cant_words,
            "citation": WALL_ASSEMBLY_CITATION}


# =====================================================================================================================
# FRAME MB-01b R5b r1 — THE PARAPET ASSEMBLY ON A REPLACED MODBIT FACET (same package operation `wall_assembly_scope`)
#
# Owner field ruling MB-01 Q1 items 3-5 (full inside height; coping a selectable termination; or a wrap across the top with an
# outside termination bar, never a default; per-run sections with start / end heights; physical takeoff separate from any
# estimating selector) and the R5b rulings of 2026-11-27: Q-R5-3 coping / cap flashing D&R or R&R, the estimator's explicit
# choice, no default; Q-R5-4(a) the parapet base takes the same four cant treatments as an ordinary wall, on the parapet's OWN
# answers; Q-R5b-5 coverage under coping varies — inside only, or inside and top at an entered, confirmed width (no prefill);
# Q-R5-4(b) actual height, even below 12 in. Build authorization 2026-11-27 ("Yes"): ten paths, MODBIT_PARAPET_FLASHING (owned)
# and COPING (shared).
#   * the run's ordinary 12in leg is REPLACED, never added to: `supersedes_edge_scope` is True exactly when the parapet membrane
#     line is emitted, and core then withholds that run's own leg row (module2_assembly). Otherwise the leg stays.
#   * area is exact (rational on the 0.01 grid), rounded ONCE per run to 4 dp SQ, ROUND_HALF_UP; the line states its SF and the
#     facts carry the derivation. No waste, lap, corner allowance, floor, cap, minimum, selector, code or price.
#   * a height above 6 ft is a stated fact (the estimating selector above 6 ft is unverified), never a hold or a cap.
#   * the row-level ordinary termination / cant of a PARAPET row are R5a's carried answers: validated above, never billed here.
# =====================================================================================================================
PARAPET_TERMINATIONS = ("COPING", "WRAP")
PARAPET_COPING_OPERATIONS = ("D_AND_R", "R_AND_R")
PARAPET_COPING_COVERAGES = ("INSIDE_ONLY", "INSIDE_AND_TOP")
PARAPET_KEYS = ("sections", "termination", "coping_operation", "coping_coverage", "coping_top_width_in",
                "coping_top_width_confirmed", "wrap_top_width_in", "wrap_top_width_confirmed", "wrap_exterior_drop_in",
                "cant_existing", "cant", "cant_confirmed")
PARAPET_SECTION_KEYS = ("start_ft", "end_ft", "start_height_ft", "end_height_ft")
PARAPET_SELECTOR_UNVERIFIED_ABOVE_FT = 6      # a FACT threshold (estimating selector unverified above it), never a cap or hold
COPING_CATEGORY_ID = "COPING"                 # shared metal (shared_category_registry), declared in USES
PARAPET_FLASHING_ITEM_FMT = "Modified-bitumen parapet flashing — {label}: {parts} = {total} SF"
PARAPET_COPING_DR_ITEM = ("Coping / cap flashing at parapet — detach and reset the existing coping (existing metal reused; "
                          "no new coping material)")
PARAPET_COPING_RR_ITEM = "Coping / cap flashing at parapet — remove and replace"
PARAPET_WRAP_BAR_ITEM = "Termination bar at parapet — outside face (wrap)"
PARAPET_CANT_RR_ITEM = "Cant strip at parapet base — remove and replace the existing bonded cant"
PARAPET_CANT_INSTALL_ITEM = "Cant strip at parapet base — install new (no existing cant; nothing removed)"
PARAPET_CITATION = ("Owner field ruling MB-01 Q1 (2026-11-25) and R5b rulings (2026-11-27) — parapet assembly matched to the "
                    "actual construction the estimator recorded; physical area / length, no waste, lap or estimating selector")


def _parapet_cant_words(c, lf):
    return {"R_AND_R": f"existing bonded cant strip at the parapet base removed and replaced — {lf:.2f} LF",
            "RETAIN": ("existing cant strip at the parapet base retained: the estimator confirmed it dry, sound, undamaged "
                       "and suitable for reuse — no cant line"),
            "INSTALL": f"no existing cant strip at the parapet base; a new cant strip is installed — {lf:.2f} LF (nothing removed)",
            "NOT_REQUIRED": "no existing cant strip at the parapet base; the estimator confirmed none is required — no cant line"}[c]


def _parapet_cant_texts(label):
    return {"pending": (f"{label}: record whether a cant strip exists at the parapet base and its treatment (existing: remove "
                        f"and replace, or retain if sound; none: install new, or confirm none is required)"),
            "retain_unconfirmed": (f"{label}: retaining the existing cant at the parapet base needs the estimator's "
                                   f"confirmation that it is dry, sound, undamaged and suitable for reuse"),
            "retain_not_suitable": (f"{label}: the existing cant at the parapet base was NOT confirmed suitable for reuse, so it "
                                    f"cannot be retained; choose remove and replace"),
            "not_required_unconfirmed": f"{label}: “no cant strip required at the parapet base” needs the estimator's confirmation",
            "rr": PARAPET_CANT_RR_ITEM, "install": PARAPET_CANT_INSTALL_ITEM, "words": _parapet_cant_words,
            "citation": PARAPET_CITATION}


def _num(v, what, rid):
    """A strictly typed finite JSON number (bool refused) — RAISES by name otherwise."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be a number; got {v!r}")
    x = float(v)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be finite; got {v!r}")
    return x


def _hundredths(x):
    """Integer hundredths of x when x is on the 0.01 grid (binary-representation tolerance only), else None."""
    h = round(x * 100)
    return int(h) if abs(x * 100 - h) <= 1e-6 else None


def _dim_in(v, what, rid):
    """A positive dimension in inches on the 0.01 grid, or None (unanswered). A non-positive or off-grid value is refused."""
    if v is None:
        return None
    h = _hundredths(_num(v, what, rid))
    if h is None or h <= 0:
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be a positive number of inches on the 0.01 grid; got {v!r}")
    return h


def _f2(h):
    return f"{h / 100:.2f}"


def _sf2(fr):
    return f"{float(fr):.2f}"


def _sf4(fr):
    return f"{float(fr):.4f}"


def _sq_half_up(sf):
    """SQ = SF / 100 rounded ONCE to 4 dp, ROUND_HALF_UP, from the exact rational SF (positive)."""
    n = (sf * 100 + _Fr(1, 2)).__floor__()
    return n / 10000


def _parapet_sections(rid, sections, lf_h):
    """(problem | None, [(s, e, h0, h1) in hundredths]) — RAISES for a malformed record; a well-formed record that does not cover
    the run exactly is the named pending problem (the first one found, in the estimator's order)."""
    if not isinstance(sections, list):
        raise ValueError(f"FRAME: wall run {rid}: parapet sections must be a list; got {sections!r}")
    if not sections:
        return "no height sections are entered for this run yet", []
    out, prev_s, prev_e = [], None, None
    for i, s in enumerate(sections, 1):
        if not isinstance(s, dict) or set(s.keys()) != set(PARAPET_SECTION_KEYS):
            raise ValueError(f"FRAME: wall run {rid}: parapet section {i} must carry exactly {list(PARAPET_SECTION_KEYS)}; "
                             f"got {s!r}")
        vals = [_num(s[k], f"section {i} {k}", rid) for k in PARAPET_SECTION_KEYS]
        hs = [_hundredths(v) for v in vals]
        for k, v, h in zip(PARAPET_SECTION_KEYS, vals, hs):
            if h is None:
                return f"section {i}: {k} {v!r} is not on the 0.01 ft grid", []
        a, b, h0, h1 = hs
        if b <= a:
            return f"section {i}: its length must be positive (it runs {_f2(a)}–{_f2(b)} ft)", []
        if h0 <= 0 or h1 <= 0:
            return f"section {i}: heights must be positive (start {_f2(h0)} ft, end {_f2(h1)} ft)", []
        if prev_e is None:
            if a != 0:
                return f"the first section must start at 0.00 ft (end A); it starts at {_f2(a)} ft", []
        elif a < prev_s:
            return f"section {i} ({_f2(a)}–{_f2(b)} ft) is out of order; list the sections from end A", []
        elif a > prev_e:
            return f"gap {_f2(prev_e)}–{_f2(a)} ft between sections {i - 1} and {i}", []
        elif a < prev_e:
            return f"overlap {_f2(a)}–{_f2(prev_e)} ft between sections {i - 1} and {i}", []
        if b > lf_h:
            return f"section {i} ends at {_f2(b)} ft, past the run's {_f2(lf_h)} ft", []
        out.append((a, b, h0, h1))
        prev_s, prev_e = a, b
    if prev_e < lf_h:
        return f"the sections cover 0.00–{_f2(prev_e)} ft of the run's {_f2(lf_h)} ft", []
    return None, out


def _parapet_assess(rid, label, lf, raw_lf, p, source="DESIGNATED"):
    """{"holds", "lines", "facts", "run_LF", "supersedes_edge_scope"} for a PARAPET run whose `parapet` object core validated in
    shape (exact keys, JSON types). This package owns the vocabulary, the branch rules, the grid and the arithmetic. The same
    assessment answers an estimator-designated STEPFLASH / FLASHING run and a native EagleView PARAPET run, so equal answers give
    equal physical scope; `source` only records how the run was identified."""
    lf_h = int(round(lf * 100))
    if not isinstance(p, dict) or set(p.keys()) != set(PARAPET_KEYS):
        raise ValueError(f"FRAME: wall run {rid}: a parapet record must carry exactly {list(PARAPET_KEYS)}; got {p!r}")
    t, op, cov = p["termination"], p["coping_operation"], p["coping_coverage"]
    if t is not None and t not in PARAPET_TERMINATIONS:
        raise ValueError(f"FRAME: wall run {rid}: unknown parapet termination {t!r}; one of {PARAPET_TERMINATIONS} or unanswered")
    if op is not None and op not in PARAPET_COPING_OPERATIONS:
        raise ValueError(f"FRAME: wall run {rid}: unknown coping operation {op!r}; one of {PARAPET_COPING_OPERATIONS} or unanswered")
    if cov is not None and cov not in PARAPET_COPING_COVERAGES:
        raise ValueError(f"FRAME: wall run {rid}: unknown coping coverage {cov!r}; one of {PARAPET_COPING_COVERAGES} or unanswered")
    for k in ("coping_top_width_confirmed", "wrap_top_width_confirmed"):
        if p[k] not in (None, True, False):
            raise ValueError(f"FRAME: wall run {rid}: parapet {k} must be yes / no / unanswered; got {p[k]!r}")
    cw, ww, wd = (_dim_in(p["coping_top_width_in"], "coping top width", rid), _dim_in(p["wrap_top_width_in"], "wrap top width", rid),
                  _dim_in(p["wrap_exterior_drop_in"], "wrap exterior drop", rid))
    coping_fields = (op, cov, p["coping_top_width_in"], p["coping_top_width_confirmed"])
    wrap_fields = (p["wrap_top_width_in"], p["wrap_top_width_confirmed"], p["wrap_exterior_drop_in"])
    if t != "COPING" and any(v is not None for v in coping_fields):
        raise ValueError(f"FRAME: wall run {rid}: coping answers are recorded only for a COPING parapet (termination {t!r})")
    if t != "WRAP" and any(v is not None for v in wrap_fields):
        raise ValueError(f"FRAME: wall run {rid}: wrap answers are recorded only for a WRAP parapet (termination {t!r})")
    if cov != "INSIDE_AND_TOP" and (p["coping_top_width_in"] is not None or p["coping_top_width_confirmed"] is not None):
        raise ValueError(f"FRAME: wall run {rid}: a coping top width is recorded only for INSIDE_AND_TOP coverage "
                         f"(coverage {cov!r})")
    if p["coping_top_width_confirmed"] is True and cw is None:
        raise ValueError(f"FRAME: wall run {rid}: a coping top width cannot be confirmed without a width")
    if p["wrap_top_width_confirmed"] is True and ww is None:
        raise ValueError(f"FRAME: wall run {rid}: a wrap top width cannot be confirmed without a width")
    _cant_validate(rid, p["cant"], p["cant_existing"], p["cant_confirmed"], what="parapet ")

    holds, lines = [], []
    words = {"termination": None, "cant": None}
    problem, secs = _parapet_sections(rid, p["sections"], lf_h)
    facts = {"designation": "PARAPET", "source": source, "run_LF": lf, "raw_LF": round(float(raw_lf), 4), "sections": [], "inside_SF": None,
             "top_SF": None, "drop_SF": None, "total_SF": None, "total_SQ": None, "termination": t, "coping_operation": op,
             "coping_coverage": cov, "top_width_in": None, "exterior_drop_in": None, "derivation": None, "over_6ft": False,
             "selector_note": None, "basis": (f"run length {lf:.2f} LF as displayed (the measured line is "
                                              f"{float(raw_lf):.4f} LF); positions from end A")}
    if problem is not None:
        holds.append(("WALL_PARAPET_SECTIONS_INVALID", f"{label}: the parapet height sections are not valid — {problem}."))
    inside = top = drop = None
    deriv = []
    if not problem:
        inside = _Fr(0)
        for a, b, h0, h1 in secs:
            part = _Fr(b - a, 100) * _Fr(h0 + h1, 200)
            inside += part
            deriv.append(f"{_f2(a)}–{_f2(b)} ft: {_f2(b - a)} ft × ({_f2(h0)} + {_f2(h1)}) / 2 = {_sf4(part)} SF")
        facts["sections"] = [[a / 100, b / 100, h0 / 100, h1 / 100] for a, b, h0, h1 in secs]
        facts["inside_SF"] = _sf4(inside)
        if any(max(h0, h1) > PARAPET_SELECTOR_UNVERIFIED_ABOVE_FT * 100 for _a, _b, h0, h1 in secs):
            facts["over_6ft"] = True
            facts["selector_note"] = ("a section is taller than 6 ft: the physical area is stated in full; an estimating "
                                      "selector for parapet flashing above 6 ft is not verified and none is assigned")
    lf_fr = _Fr(lf_h, 100)
    if t is None:
        holds.append(("WALL_PARAPET_TERMINATION_PENDING",
                      f"{label}: choose how the parapet top is finished as actually built — coping / cap flashing, or the "
                      f"membrane wrapped across the top to an outside termination bar (no default)"))
    elif t == "COPING":
        if op is None:
            holds.append(("WALL_PARAPET_COPING_OPERATION_PENDING",
                          f"{label}: choose the coping / cap flashing operation — detach and reset the existing coping, or "
                          f"remove and replace it (no default)"))
        else:
            lines.append(ScopeLine(PARAPET_COPING_DR_ITEM if op == "D_AND_R" else PARAPET_COPING_RR_ITEM, COPING_CATEGORY_ID,
                                   lf, "LF", "AUTO", f"{PARAPET_CITATION}; {label} {lf:.2f} LF", xact_code=None,
                                   material_profile_id=SYSTEM_ID))
        if cov is None:
            holds.append(("WALL_PARAPET_COPING_COVERAGE_PENDING",
                          f"{label}: record whether the membrane stops at the top of the inside face or continues across the "
                          f"parapet top under the coping (no default)"))
        elif cov == "INSIDE_AND_TOP":
            if cw is None or p["coping_top_width_confirmed"] is not True:
                holds.append(("WALL_PARAPET_COPING_WIDTH_UNCONFIRMED",
                              f"{label}: enter and confirm the actual parapet top width the membrane covers under the coping "
                              f"(no width is assumed)"))
            else:
                top = lf_fr * _Fr(cw, 1200)
                facts["top_width_in"] = cw / 100
        op_words = ({"D_AND_R": "coping / cap flashing detached and reset (existing metal reused, no new coping material)",
                     "R_AND_R": "coping / cap flashing removed and replaced"}[op] if op else None)
        cov_words = ({"INSIDE_ONLY": "membrane up the full inside face only; nothing across the top (estimator-confirmed)",
                      "INSIDE_AND_TOP": "membrane up the full inside face and across the top under the coping"}[cov]
                     if cov else None)
        words["termination"] = "; ".join(w for w in (op_words, cov_words) if w) or None
    else:  # WRAP
        if ww is None or p["wrap_top_width_confirmed"] is not True:
            holds.append(("WALL_PARAPET_WRAP_WIDTH_UNCONFIRMED",
                          f"{label}: confirm the parapet top width the wrap covers (10 in is offered, never assumed)"))
        if wd is None:
            holds.append(("WALL_PARAPET_WRAP_DROP_MISSING",
                          f"{label}: enter the actual exterior drop of the wrap down the outside face (no default)"))
        if ww is not None and p["wrap_top_width_confirmed"] is True and wd is not None:
            top, drop = lf_fr * _Fr(ww, 1200), lf_fr * _Fr(wd, 1200)
            facts["top_width_in"], facts["exterior_drop_in"] = ww / 100, wd / 100
            lines.append(ScopeLine(PARAPET_WRAP_BAR_ITEM, TERMINATION_BAR_CATEGORY_ID, lf, "LF", "AUTO",
                                   f"{PARAPET_CITATION}; {label} {lf:.2f} LF", xact_code=None, material_profile_id=SYSTEM_ID))
            words["termination"] = (f"membrane wrapped across the top ({ww / 100:.2f} in confirmed) and down the outside "
                                    f"({wd / 100:.2f} in) to an outside termination bar — {lf:.2f} LF")
        else:
            words["termination"] = "membrane wrapped across the top to an outside termination bar (dimensions pending)"
    supersedes = False
    if inside is not None:
        total = inside + (top or 0) + (drop or 0)
        parts = [f"full inside face {_sf2(inside)} SF"]
        if top is not None and drop is None:
            parts.append(f"top under coping {_sf2(top)} SF")
            deriv.append(f"top under coping: {lf:.2f} ft × {cw / 100:.2f} in / 12 = {_sf4(top)} SF")
        if drop is not None:
            parts.append(f"wrap top {_sf2(top)} SF + outside drop {_sf2(drop)} SF")
            deriv.append(f"wrap top: {lf:.2f} ft × {ww / 100:.2f} in / 12 = {_sf4(top)} SF; outside drop: {lf:.2f} ft × "
                         f"{wd / 100:.2f} in / 12 = {_sf4(drop)} SF")
        sq = _sq_half_up(total)
        deriv.append(f"total {_sf4(total)} SF = {sq:.4f} SQ (rounded once, half up)")
        facts.update(top_SF=(_sf4(top) if top is not None else None), drop_SF=(_sf4(drop) if drop is not None else None),
                     total_SF=_sf4(total), total_SQ=f"{sq:.4f}", derivation="; ".join(deriv))
        lines.insert(0, ScopeLine(PARAPET_FLASHING_ITEM_FMT.format(label=label, parts=" + ".join(parts), total=_sf2(total)),
                                  PARAPET_FLASHING_CATEGORY_ID, sq, "SQ", "AUTO",
                                  f"{PARAPET_CITATION}; {facts['derivation']}", xact_code=None,
                                  material_profile_id=SYSTEM_ID))
        supersedes = True
    c_holds, c_lines, c_fact = _cant_assess(label, lf, p["cant"], p["cant_existing"], p["cant_confirmed"],
                                            _parapet_cant_texts(label))
    holds.extend(c_holds)
    lines.extend(c_lines)
    words["cant"] = c_fact
    facts["words"] = dict(words)
    return {"run_LF": lf, "lines": lines, "facts": {"termination": words["termination"], "cant": words["cant"],
                                                    "parapet": facts},
            "holds": holds, "supersedes_edge_scope": supersedes}


def wall_assembly_scope(units):
    """The package operation `wall_assembly_scope`. `units` is one record per physical wall-run CANDIDATE core found on a
    replaced facet of this covering: {"run_id", "label", "edge_type", "run_LF", "designation", "termination", "cant",
    "cant_existing", "cant_confirmed", "parapet"} (answers None when unanswered; FRAME MB-01b R5b r1: `designation` is always
    explicit — core passes ORDINARY for an unanswered run — and `parapet` is the PARAPET row's parapet record, or None when the
    row carries none). Returns a list aligned with `units`:
      None                       the edge type is not a wall of this covering (core offers no question for it);
      {"holds": [(kind, words)], "lines": [ScopeLine, ...], "facts": {"termination": str | None, "cant": str | None, ...},
       "run_LF": float, "supersedes_edge_scope": bool}
                                 a wall run: its billed lines (each selected item once, at the run's contact LF; a parapet's
                                 membrane in SQ from its exact area), the affirmative facts, every named reason it cannot export
                                 yet, and (R5b) whether this run's ordinary edge leg is replaced by its parapet membrane line.
    A malformed or contradictory answer RAISES by name — core and the claim file validated it, so a silent default would
    bill (or omit) work nobody confirmed."""
    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a wall-run unit must be a record; got {u!r}")
        native = _is_native_parapet(u.get("edge_type"))          # FRAME MB-01b R5b r1 native amendment
        if u.get("edge_type") not in WALL_EDGE_TYPES and not native:
            out.append(None)
            continue
        rid, label = str(u.get("run_id") or "").strip(), str(u.get("label") or "").strip()
        if not rid or not label:
            raise ValueError(f"FRAME: a wall-run unit names its run and label; got {u!r}")
        lf = _wall_lf(u.get("run_LF"))
        des = u.get("designation")
        t, c, ce, cc = u.get("termination"), u.get("cant"), u.get("cant_existing"), u.get("cant_confirmed")
        if des is None:      # FRAME MB-01b R5b r1 (QA-R5a-r1-F2): never a silent ORDINARY default
            raise ValueError(f"FRAME: wall run {rid}: the designation is null; a wall run is ORDINARY, PARAPET or UNSUPPORTED "
                             f"(an unanswered run is passed as ORDINARY by core), never a blank")
        if des not in WALL_DESIGNATIONS:
            raise ValueError(f"FRAME: wall run {rid}: unknown designation {des!r}; one of {WALL_DESIGNATIONS}")
        if t is not None and t not in WALL_TERMINATIONS:
            raise ValueError(f"FRAME: wall run {rid}: unknown termination {t!r}; one of {WALL_TERMINATIONS} or unanswered")
        _cant_validate(rid, c, ce, cc)
        par = u.get("parapet")
        if par is not None and des != "PARAPET":
            raise ValueError(f"FRAME: wall run {rid}: a parapet record is carried only by a PARAPET run (designation {des!r})")
        if native and des == "ORDINARY":
            if u.get("answered") is True:      # D-N2 Option A: an explicit ORDINARY answer is reviewed, never billed / downgraded
                out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                            "holds": [("WALL_PARAPET_NATIVE_TYPE_REVIEW",
                                       f"{label}: EagleView identifies this line as a PARAPET, but the saved answer treats it as "
                                       f"an ordinary wall. Choose Parapet (and enter its assembly) or Other unsupported wall; it "
                                       f"is never billed as an ordinary wall, and no ordinary answer is used.")],
                            "supersedes_edge_scope": False})
                continue
            des = "PARAPET"                      # unanswered native run: the parapet question, never an ordinary wall
        if des == "PARAPET":
            if par is None:
                out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                            "holds": [("WALL_PARAPET_DETAILS_PENDING",
                                       (f"{label}: EagleView identifies this line as a parapet; enter its height sections, its "
                                        f"top (coping or wrap) and its cant answers. Until then nothing is billed for it (a "
                                        f"parapet line never takes the ordinary 12″ leg).") if native else
                                       (f"{label}: the estimator identified this run as a parapet; enter its height sections, "
                                        f"its top (coping or wrap) and its cant answers. Until then the ordinary 12″ leg stays "
                                        f"and nothing else is billed for it; no earlier ordinary answer is used for the "
                                        f"parapet."))],
                            "supersedes_edge_scope": False})
            else:
                out.append(_parapet_assess(rid, label, lf, u.get("run_LF"), par,
                                           source=("NATIVE" if native else "DESIGNATED")))
            continue
        if des != "ORDINARY":
            out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                        "holds": [("WALL_RUN_UNSUPPORTED_DESIGNATION",
                                   f"{label}: the estimator identified this run as an unsupported wall. Its assembly (full "
                                   f"height, coping or wrap) is not supported yet, so no termination or cant is billed for it and "
                                   f"no report can be exported; the ordinary 12″ leg alone is never presented as its complete "
                                   f"scope.")],
                        "supersedes_edge_scope": False})
            continue
        holds, lines, facts = [], [], {"termination": None, "cant": None}
        if t is None:
            holds.append(("WALL_TERMINATION_PENDING",
                          f"{label}: choose the top termination that matches the actual construction (termination bar, "
                          f"counterflashing, both, or no separate termination)"))
        else:
            facts["termination"] = _wall_termination_words(t, lf)
            if t in ("BAR", "BOTH"):
                lines.append(ScopeLine(WALL_TERMINATION_BAR_ITEM, TERMINATION_BAR_CATEGORY_ID, lf, "LF", "AUTO",
                                       f"{WALL_ASSEMBLY_CITATION}; {label} {lf:.2f} LF", xact_code=None,
                                       material_profile_id=SYSTEM_ID))
            if t in ("COUNTERFLASHING", "BOTH"):
                lines.append(ScopeLine(WALL_COUNTERFLASH_ITEM, "COUNTERFLASHING", lf, "LF", "AUTO",
                                       f"{WALL_ASSEMBLY_CITATION}; {label} {lf:.2f} LF", xact_code=None,
                                       material_profile_id=SYSTEM_ID))
        c_holds, c_lines, c_fact = _cant_assess(label, lf, c, ce, cc, _wall_cant_texts(label))
        holds.extend(c_holds)
        lines.extend(c_lines)
        facts["cant"] = c_fact
        out.append({"run_LF": lf, "lines": lines, "facts": facts, "holds": holds, "supersedes_edge_scope": False})
    return out


def expand_scope(iface, repair_factor: float = 1.0, **_kwargs):
    """Module 1 interface -> MODBIT scope lines.

    `repair_factor` is accepted for interface compatibility and NEVER APPLIED. It is wood shake's
    repair-count multiplier, fixed at 1.0 in production; a membrane bills area, and an area does not take a
    repair multiplier. Silently ignoring it would be wrong, so it is named here as deliberately unused.

    A membrane is monolithic, so there is no repair/replacement split in the UNIT the way shake splits EA
    (localized repair) from SQ (full slope): any membrane area in scope is re-membraned, and that bills in
    SQ either way. `is_replacement` is therefore not read.

    HOW CORE CALLS THIS, measured, because both edge rules below depend on it: on a mixed Yager replacement
    core calls this engine with facet AREA twice, and with a SINGLE EDGE eleven times. The area calls also
    carry their facet's edges — but every one of them has `contact_LF == 0.0`, so the `contact_LF > 0` guards
    below mean an area call contributes no edge line and nothing is counted twice. (The per-edge dispatch
    itself runs twice, once for the roof-level aggregate and once per structure; those land in different
    outputs, which is how every package avoids doubling.)
    """
    iface, _convex_trs = _split_convex(iface)          # FRAME MB-01b R3b r1: convex runs never reach the strip / splice
    iface, _mixed_trs = _split_mixed(iface)            # FRAME MB-01b R3c r1: a mixed run never reaches the strip / splice
    out = []
    sf = float(iface.affected_SF)

    # THE 12" WALL LEG (Joseph, 2026-11-02) — "the flat roof membrane acts as the flashing", so this is NOT
    # a flashing line item: it is FIELD MEMBRANE turned up the wall, wall LF x 1 ft, into the field SQ.
    # AUTO, because geometry knows the wall is there and a proper install turns the membrane up it — there
    # is nothing to ask. Blank is not nothing: Joseph's ruling is that an untouched wall still gets the leg,
    # "12 inch vertical flashing per manufacturer guidelines", because the leg is the manufacturer's FLOOR
    # rather than a guess. What sits ON TOP of it — termination bar, counterflashing — is CONFIRM and is a
    # later build; it needs the `counter` and `parapet` searches.
    leg_sf = sum(float(e.contact_LF) * WALL_LEG_FT for e in iface.edges
                 if e.edge_type in WALL_EDGE_TYPES and float(e.contact_LF) > 0)

    # ---- THE PATCH IS THE LINE FOR ITS OWN AREA (FRAME v106.6c) -------------------------------------
    # Joseph, 2026-11-05, ruling on the double count the v106.6b builder found: "Correct. The cutback is the
    # disturbance." The two halves of that ruling land in two places, and BOTH are needed:
    #
    #   1. the CARVE became the cut-back — modbit declares appurtenance_clearance_in = 6.0, so core's
    #      appurt_rect grows the footprint by 6 in per side instead of wood shake's 21 in;
    #   2. and the AREA so carved bills as the PATCH, not as field SQ — this guard.
    #
    # Shipping only (1) would have left the same defect with matching numbers: the ring of membrane around
    # the appurtenance billed once by the SQ and again inside the patch EA, which carries its own membrane in
    # Xactimate. Joseph, 2026-11-04, on what a repair bills: "the appurtenance flashing plus 1 patch would be
    # fine." Flashing plus one patch. Not flashing, one patch, AND the field.
    #
    # WHY THE GUARD IS "A PATCH WAS BILLED" AND NOT "THIS IS AN APPURTENANCE COMPONENT". The interface does
    # not carry a component type, and inferring one from `appurts` being non-empty would be wrong twice over:
    # an UNCONTACTED marker rides along on an ordinary facet component (informational, bills nothing), and a
    # facet component can carry both a carved area of its own and a marker. The patch lines are the honest
    # signal, because they are emitted by exactly the branch whose area this is: `_patch_lines` runs only for
    # a CONTACTED appurtenance on a NON-replaced host, which is the one case where the carve is the cut-back.
    # Measured on Yager F68 before this guard: MODBIT_FIELD_RR 0.0476 SQ and MODBIT_PATCH 1 EA on the same
    # repair — 4.76 SF of membrane billed twice.
    #
    # ON A REPLACEMENT NOTHING CHANGES. `host_replaced` suppresses the patch, so no patch is billed, so this
    # guard does not fire and the facet's field SQ stands — which is Joseph's other half: "Replacement facet
    # just gets the SQ."
    _appurt_lines = _appurtenance_lines(iface)
    _patch_billed = any(l.category_id == PATCH_CATEGORY_ID for l in _appurt_lines)
    # FRAME MB-01b Q2-VALLEY r1: on a replaced facet with a released valley run, the PAIRED field (base + cap) covers the facet
    # less its half of each exposed channel; the field base under that half channel is billed as its own row below. [] -> unchanged.
    _valleys = _valley_details(iface)
    _channel_sf = sum(d["channel_SF"] for d in _valleys)
    if _valleys and not _channel_sf < sf:
        raise ValueError(f"FRAME: the valley channel(s) {_channel_sf!r} SF reach the whole facet area {sf!r} SF; core must hold.")

    if sf > 0 and not _patch_billed:
        out.append(ScopeLine(FIELD_ITEM, FIELD_CATEGORY_ID, round((sf - _channel_sf) / 100.0, 4), "SQ", "AUTO",
                             FIELD_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_OWN, "FIELD_AREA", round((sf - _channel_sf) / 100.0, 4), "SQ", SYSTEM_ID,
                                                gross_SF=float(sf), channel_SF=float(_channel_sf))))            # C4
    out.extend(_valley_lines(_valleys))                 # FRAME MB-01b Q2-VALLEY r1: [] unless core released a valley run here

    # THE LEG IS ITS OWN ROW, not summed into the one above — and that is a deliberate choice, not a
    # mechanical one. It is the SAME category id, the SAME unit and the SAME gate, so it is the same billed
    # item (Joseph: "into field SQ"); the aggregation key includes the ITEM TEXT, so a different description
    # keeps it a separate, traceable row that happens to share the id.
    #
    # WHY NOT SUM IT. The field quantity would then exceed the facet's own area with nothing on the page
    # saying why — 6.8673 SQ against EagleView's 6.6659 — and the first person to notice would be the
    # adjuster. That is the exact shape the CSSB felt-interlayment callout exists to pre-empt on the shake
    # side ("larger than the affected area for this reason, not by error"). Itemising it needs no callout,
    # no new text key, and no explanation anywhere else: the row states its own quantity and authority.
    if leg_sf > 0:
        out.append(ScopeLine(WALL_LEG_ITEM, FIELD_CATEGORY_ID, round(leg_sf / 100.0, 4), "SQ", "AUTO",
                             WALL_LEG_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_ADD, "WALL_LEG", round(leg_sf / 100.0, 4), "SQ", SYSTEM_ID)))   # C4

    out.extend(_appurt_lines)   # FRAME v106.6c: built above, because the patch decides the field row

    # THE CROSS-SYSTEM TIE-IN (Joseph, 2026-11-01): "MODBIT or whatever flat surface system being installed
    # gets installed with enough material up the steep slope to reach the top portion of the third course of
    # shingle material being installed on the steep slope. Then the roofing system being installed on the
    # steep slope gets installed." Each side does its OWN thing, so this package never asks what is on the
    # other side of the boundary beyond its identity: it declared `tie_in_courses = 3` at registration, core
    # composed that with the OTHER package's own course geometry, and `tie_in_extent_ft` is the answer in feet.
    #
    # A ZERO EXTENT IS A REAL ANSWER AND EMITS NOTHING. It means the covering on the other side declares no
    # course geometry — a membrane-to-membrane boundary, a standing-seam panel — so there is no "top of the
    # 3rd course" to run under. roof_systems.system_boundary_tie_in_ft returns 0.0 rather than raising,
    # precisely so this engine needs no branch for it and no knowledge of which systems exist.
    #
    # AUTO, not CONFIRM: the boundary is not a judgement about existing condition. The claim DECLARED two
    # coverings, both manufacturer details require the membrane under the courses, and geometry gives the run.
    # THE LENGTH BILLED IS THE SAME CONTINUOUS-RUN RULE THE DRIP EDGE USES, from core's one copy: the full
    # run when the work sweeps essentially all of it, otherwise only what it touches. Core hands a boundary
    # edge contact == total today, because every path that builds one claims a whole valley, so this changes
    # no quantity — and that is the point. A membrane tie-in is continuous material along a run, and writing
    # the rule rather than relying on the equality means a future partial-valley selection bills the part
    # instead of silently billing the whole boundary. Entry 124's lesson, applied before it costs anything.
    tie_in_sf = sum(_boundary_run_LF(e) * float(e.tie_in_extent_ft) for e in iface.edges
                    if e.edge_type == SYSTEM_BOUNDARY and float(e.tie_in_extent_ft) > 0
                    and _boundary_run_LF(e) > 0)
    if tie_in_sf > 0:
        out.append(ScopeLine(TIE_IN_ITEM, FIELD_CATEGORY_ID, round(tie_in_sf / 100.0, 4), "SQ", "AUTO",
                             TIE_IN_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_ADD, "SYSTEM_BOUNDARY_TIE_IN", round(tie_in_sf / 100.0, 4), "SQ",
                                                SYSTEM_ID)))                                                    # C4

    # THE DRIP EDGE — system-agnostic METAL (Joseph: "Any system can use drip edge, termination bars, cap
    # flashing"), so it uses CORE's id and MERGES like kind with the steep side's. The 95% continuous-run
    # rule is core's ONE copy since v106.5 (scope_contract.CAP_THRESHOLD); a copy here would have been the
    # third. Quantity is the FULL run and the gate is CONFIRM, identical to the coursed side's treatment,
    # because the rule is about continuous metal and not about what is under it.
    for e in iface.edges:
        _ed = getattr(e, "edge_detail", None)
        if isinstance(_ed, dict) and _ed.get("kind") == VALLEY_ASSEMBLY_KIND:   # FRAME MB-01b Q2-VALLEY r1: billed above
            continue
        if _ed is not None:                                  # FRAME MB-01b Q4-EDGE r1: a confirmed edge assembly run
            out.extend(_edge_assembly_lines(e))
            continue
        if e.edge_type in DRIP_EDGE_TYPES and float(e.edge_total_LF) > 0 \
                and float(e.contact_LF) >= CAP_THRESHOLD * float(e.edge_total_LF):
            out.append(ScopeLine("Drip edge", "DRIP_EDGE", round(float(e.edge_total_LF), 2), "LF",
                                 "CONFIRM", "IRC drip edge", material_profile_id=SYSTEM_ID))

    # FRAME MB-01b S1: the released pitch-break reinforcement (see _reinforcement_line). Core calls this engine with
    # transitions only at the ROOF level (and once per structure), never with a facet area, so this line is emitted
    # once per break and never beside a field row in the same call.
    # FRAME MB-01b R3a r1: one line per distinct confirmed width — exactly S1's one line (`_reinf`, the same statement S1's
    # mutation controls target) when the call carries one width; every width's line when it carries several.
    _reinf_lines = _reinforcement_lines(iface)
    _reinf = _reinf_lines[0] if len(_reinf_lines) == 1 else None
    if _reinf is not None:
        out.append(_reinf)
    elif len(_reinf_lines) > 1:                         # two or more widths: one line per width (never the single path)
        out.extend(_reinf_lines)
    out.extend(_splice_lines(iface))                    # FRAME MB-01b R3a-OS r1: [] unless core released a one-sided run
    out.extend(_convex_lines(_convex_trs))              # FRAME MB-01b R3b r1: [] unless core released a convex run
    out.extend(_mixed_membrane_lines(_mixed_trs))       # FRAME MB-01b R3c r1: [] unless core released a mixed run's membrane side
    return out


# =====================================================================================================================
# FRAME MB-01b Q5-LAYERS r1 — THE PACKAGE OPERATION `layer_stack_scope` (Owner field ruling MB-01 Q5, the Q5 shared layer-stack
# note and the Q5-LAYERS r1 build contract, Owner dispatch 2026-12-03; Director Stage B clearance 2026-12-03).
#
# SHARED (core, module2_assembly._layer_stack_step): the assignment records (one group answer for many facets, per-facet overrides),
# their validation, which facets need one, the ordered-removal (accessibility) rule, Unknown / verification-required states, board
# suitability and like-kind confirmations, the facet's physical area, staleness, the holds, the gate and the receipts.
# PACKAGE (here): what THIS covering's layer words mean — its own existing-layer vocabulary (a complete base + cap system vs one
# additional ply vs another confirmed covering), the board materials it records, which proposed sequence it supports (one ordinary
# new base + cap system; a recover over a retained covering is NOT ruled and is held by name), and the physical facts / installed
# board lines of a released facet. Never a price, an estimating code, a carrier pattern, a tear-off line or an inferred layer.
#
# One existing base + cap system removed is ONE assembly-area fact with its two plies described — not three removal lines. Two
# complete systems are two assembly facts; one additional cap ply is one ply fact. A removed board is a fact (unpriced); a Remove &
# Replace board is that fact PLUS one installed-board line (physical installed area, SF) in the shared lazy category of its type.
# =====================================================================================================================
ISO_BOARD_CATEGORY_ID = "ROOF_ISO_INSULATION_BOARD"       # shared lazy tier (shared_category_registry.SHARED_REGISTRY)
COVER_BOARD_CATEGORY_ID = "ROOF_COVER_BOARD"              # shared lazy tier
BOARD_CATEGORY = {"ISO": ISO_BOARD_CATEGORY_ID, "COVER": COVER_BOARD_CATEGORY_ID}
# This covering's existing-layer vocabulary: {kind: {material: (words, plies described)}}. A material outside it is refused by name.
LAYER_MATERIALS = {
    "ASSEMBLY": {"MODBIT_BASE_CAP": ("existing modified-bitumen roof system (base ply + cap ply)", ("base ply", "cap ply"))},
    "PLY": {"MODBIT_CAP_PLY": ("additional existing modified-bitumen cap ply", ("cap ply",)),
            "MODBIT_BASE_PLY": ("additional existing modified-bitumen base ply", ("base ply",))},
    "COVERING": {"BUILT_UP": ("existing built-up roofing", ()),
                 "ASPHALT_SHINGLE": ("existing asphalt shingles", ()),
                 "WOOD_SHAKE": ("existing wood shakes", ())},
}
BOARD_MATERIALS = {"ISO": {"POLYISO": "polyisocyanurate (ISO) insulation board"},
                   "COVER": {"GYPSUM": "gypsum cover board", "HD_POLYISO": "high-density polyiso cover board",
                             "WOOD_FIBER": "wood-fiber cover board", "PERLITE": "perlite cover board"}}
LAYER_BOARD_ITEM_FMT = "{words}, {t} in — installed board (physical installed-layer area; Remove & Replace, like kind)"
LAYER_BOARD_CITATION = ("Owner field ruling MB-01 Q5 (ISO and cover boards are never automatic): the estimator confirmed this board's "
                        "material, thickness, whole-facet area and a like-kind Remove & Replace. Physical installed area of the "
                        "facet (no waste, no laps); one line per installed layer. NOT COMPARED — no price, code or carrier pattern.")
LAYER_RECOVER_UNRULED = "LAYER_STACK_RECOVER_UNRULED"
LAYER_MATERIAL_UNKNOWN = "LAYER_STACK_MATERIAL_UNKNOWN"


def _layer_thickness_words(t):
    """The confirmed thickness, LOSSLESS (FRAME MB-01b Q5-LAYERS r1, Director finding DIR-Q5-B-01): the shortest decimal that
    round-trips the confirmed float exactly (Python repr, never exponent form), padded to at least two decimals for display —
    1.0 -> '1.00', 0.5 -> '0.50', 0.625 -> '0.625', 0.62 -> '0.62'. It is part of the installed item's IDENTITY (the material
    line is keyed by its item words), so two different confirmed thicknesses are never one line, however close; the same
    material, type and exact thickness still aggregate. Never rounded, clamped or coerced."""
    from decimal import Decimal
    s = format(Decimal(repr(float(t))), "f")
    whole, _, frac = s.partition(".")
    return f"{whole}.{frac.ljust(2, '0')}"


def layer_stack_scope(units):
    """The package operation `layer_stack_scope`. `units` is one record per facet core released for layer facts: {"face_id",
    "structure_id", "label", "area_SF" (the facet's whole physical area, raw), "layers": [validated layer records, top to
    bottom], "deck"}. Core has already validated the shapes, the shared vocabulary (kinds, operations, board types, statuses),
    accessibility and every confirmation. Returns a list aligned with `units`, each
      {"holds": [(kind, words)], "removal_facts": [...], "retained": [...], "installed": [...], "lines": [ScopeLine, ...]}
    `removal_facts` / `installed` / `retained` are physical facts (raw SF; the report rounds once at display). A held unit bills
    nothing. A material outside this package's vocabulary RAISES by name (core and the claim file validated the record)."""
    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a layer-stack unit must be a record; got {u!r}")
        fid, label = str(u.get("face_id") or ""), str(u.get("label") or "")
        area = u.get("area_SF")
        if not fid or not label or isinstance(area, bool) or not isinstance(area, (int, float)) or not (area == area) \
                or not float(area) > 0:
            raise ValueError(f"FRAME: a layer-stack unit names its facet, label and positive physical area; got {u!r}")
        area = float(area)
        layers = list(u.get("layers") or ())
        holds, removal, retained, installed, lines = [], [], [], [], []
        for lay in layers:
            kind, mat = lay.get("kind"), lay.get("material")
            if kind == "BOARD":
                words = BOARD_MATERIALS.get(lay.get("board_type"), {}).get(mat)
                if words is None:
                    raise ValueError(f"FRAME: facet {fid}: layer {lay.get('layer_id')}: {mat!r} is not a "
                                     f"{lay.get('board_type')} board material this covering records "
                                     f"({sorted(BOARD_MATERIALS.get(lay.get('board_type'), {}))})")
                fact = {"layer_id": lay["layer_id"], "kind": "BOARD", "board_type": lay["board_type"], "material": mat,
                        "words": words, "thickness_in": float(lay["thickness_in"]), "plies": [], "SF": area}
                if lay["operation"] == "RETAIN":
                    retained.append(fact)
                    continue
                removal.append({**fact, "operation": lay["operation"]})
                if lay["operation"] == "R_AND_R":
                    cat = BOARD_CATEGORY[lay["board_type"]]
                    installed.append({**fact, "category_id": cat})
                    lines.append(ScopeLine(LAYER_BOARD_ITEM_FMT.format(words=words[:1].upper() + words[1:],
                                                                       t=_layer_thickness_words(lay["thickness_in"])),
                                           cat, area, "SF", "CONFIRM", LAYER_BOARD_CITATION, material_profile_id=SYSTEM_ID))
                continue
            spec = LAYER_MATERIALS.get(kind, {}).get(mat)
            if spec is None:
                raise ValueError(f"FRAME: facet {fid}: layer {lay.get('layer_id')}: {mat!r} is not a {kind} this covering "
                                 f"records ({sorted(LAYER_MATERIALS.get(kind, {}))})")
            words, plies = spec
            fact = {"layer_id": lay["layer_id"], "kind": kind, "board_type": None, "material": mat, "words": words,
                    "thickness_in": None, "plies": list(plies), "SF": area}
            if lay["operation"] == "RETAIN":
                retained.append(fact)
                holds.append((LAYER_RECOVER_UNRULED,
                              f"{label}: the stack keeps the {words} ({lay['layer_id']}) in place under the new roof. Installing "
                              f"the new modified-bitumen system over a retained covering (a recover) is not ruled for this "
                              f"covering, so this facet is held — nothing is removed, installed or billed for its layers."))
                continue
            removal.append({**fact, "operation": "REMOVE"})
        if holds:
            out.append({"holds": holds, "removal_facts": [], "retained": [], "installed": [], "lines": []})
            continue
        out.append({"holds": [], "removal_facts": removal, "retained": retained, "installed": installed, "lines": lines})
    return out


def layer_stack_vocabulary():
    """This covering's layer words, for page 2 and the claim file: {"layers": {kind: {material: words}}, "boards": {type:
    {material: words}}} — the same tables layer_stack_scope reads (one authority)."""
    return {"layers": {k: {m: w for m, (w, _p) in v.items()} for k, v in LAYER_MATERIALS.items()},
            "boards": {k: dict(v) for k, v in BOARD_MATERIALS.items()}}


# ======================================================================================================================
# FRAME MB-01c / Q8-A r1 — THE SHARED LOW-SLOPE COMPONENT ADAPTER (Owner field ruling MB-01 Q8; Stage B authorization 2026-12-06;
# Director C1–C4). Core owns the shared physical object (drain, pitch pocket, custom pan, expansion-joint identity), its marker
# inventory, binding, decision tables, hardware lines, receipts, holds and the gate. This package answers ONE question per object:
# what its own covering does at the object. For MODBIT in Q8-A that is exactly:
#   * the identity line its OTHER branch above emitted for a bound blank-category host (`supersede`), so core can replace exactly
#     that line and nothing else (no patch, no other marker's line);
#   * its membrane facts in words — the membrane at the object is the marker's own repair patch or the facet replacement, never a
#     separate Q8 membrane line (no new membrane calculation);
#   * no refusal: every Q8-A kind is recordable on a MODBIT facet. SCUPPER / CURB are identity-only in Q8-A (core holds them).
LOW_SLOPE_KINDS = ("DRAIN", "PITCH_POCKET", "CUSTOM_PAN", "EXPANSION_JOINT", "SCUPPER", "CURB")
_LOW_SLOPE_MEMBRANE_WORDS = {
    "DRAIN": "the modified-bitumen membrane at the drain is the marker's own repair patch, or the facet replacement; Q8 adds no "
             "membrane line",
    "PITCH_POCKET": "the modified-bitumen membrane at the pitch pocket is the marker's own repair patch, or the facet replacement; Q8 "
                    "adds no membrane line",
    "CUSTOM_PAN": "the membrane adjoining the pan is not computed by Q8; any adjacent membrane work is held",
    "EXPANSION_JOINT": "an expansion joint is recorded as identity only; no membrane or joint work is computed",
    # FRAME MB-01c / Q8-B r1 (Director D1 / A01): the scupper adds no membrane (its flange is covered by already-scoped work core
    # verified against the actual released lines); the curb's two disturbed flashing plies are this covering's own declared ply id.
    "SCUPPER": "the modified-bitumen membrane at the scupper flange is the already-scoped work core verified (the marker's repair "
               "patch, the wall run or the edge run); Q8 adds no scupper membrane line",
    "CURB": "the curb's disturbed base and cap flashing plies are modified-bitumen plies (Modified-bitumen curb flashing ply), each "
            "the full resulting curb height plus its confirmed roof lap; the patched or replaced field sheet is unchanged",
}
_LOW_SLOPE_B_KINDS = ("SCUPPER", "CURB")   # FRAME MB-01c / Q8-B r1: the typed (quantity-carrying) line contract


def low_slope_component_scope(request):
    """FRAME MB-01c / Q8-A r1 (Director D2, Option A): this covering's answer for ONE shared low-slope object, asked by core only
    AFTER core has decided the object (confirmation, decision table, gate). `request` = {"kind": str, "object_id": str,
    "hosts": [{"source", "marker_id", "other_label", "repair_event", "host_replaced"}], "lines": [{"part", "operation"}, ...]}.
    Returns {"supersede": {...} | None, "facts": [str, ...], "refuse": str | None, "lines": [ScopeLine, ...]}:
      * `supersede` — the exact predicate of the ONE identity line the OTHER branch above emits for a blank-category host;
      * `lines` — the requested hardware lines MATERIALIZED from the shared, package-neutral (kind, part, operation) table in
        shared_category_registry (never a MODBIT copy of it), one per request entry, in request order, under this covering's
        material. Core validates every returned line against the same table; it decides nothing here and adds no membrane.
    Never a price, code or membrane quantity. An unknown kind or an entry outside the table is REFUSED by name."""
    from shared_category_registry import low_slope_line_spec as _ls_spec, LOW_SLOPE_LINE_CITATION as _ls_cite
    kind = str((request or {}).get("kind") or "")
    if kind not in LOW_SLOPE_KINDS:
        return {"supersede": None, "facts": [], "refuse": f"{kind!r} is not a shared low-slope component kind", "lines": []}
    out = []
    for ent in ((request or {}).get("lines") or ()):
        part, op = str(ent.get("part")), str(ent.get("operation"))
        if kind in _LOW_SLOPE_B_KINDS:     # FRAME MB-01c / Q8-B r1: the typed table, with core's requested quantity
            from shared_category_registry import low_slope_b_line_spec as _b_spec, LOW_SLOPE_B_LINE_CITATION as _b_cite
            try:
                cat, unit, item = _b_spec(kind, part, op, SYSTEM_ID)
            except KeyError as exc:
                return {"supersede": None, "facts": [], "refuse": str(exc), "lines": []}
            q = ent.get("quantity")
            if isinstance(q, bool) or not isinstance(q, (int, float)) or not (q == q) or q <= 0:
                return {"supersede": None, "facts": [], "refuse": f"{part} {op}: no positive requested quantity", "lines": []}
            out.append(ScopeLine(item, cat, q, unit, "CONFIRM", _b_cite, material_profile_id=SYSTEM_ID))
            continue
        try:
            cat, item = _ls_spec(kind, part, op)
        except KeyError as exc:
            return {"supersede": None, "facts": [], "refuse": str(exc), "lines": []}
        out.append(ScopeLine(item, cat, 1, "EA", "CONFIRM", _ls_cite, material_profile_id=SYSTEM_ID))
    return {"supersede": {"category_id": "UNMAPPED", "unit": "EA", "qty": 1, "gate": "CONFIRM",
                          "item_default": "User-defined appurtenance", "citation_prefix": "user-defined",
                          "material_profile_id": SYSTEM_ID},
            "facts": [_LOW_SLOPE_MEMBRANE_WORDS[kind]],
            "refuse": None,
            "lines": out}
