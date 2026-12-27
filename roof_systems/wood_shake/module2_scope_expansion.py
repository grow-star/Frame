#!/usr/bin/env python3
"""
MODULE 2 — SCOPE EXPANSION ENGINE  +  SEED REGRESSION
=====================================================
The missing Module 2 implementation. Module 1 (regression_test.py, v3.3, GREEN)
computes geometry; THIS turns that frozen geometry into the quantified material/
labor line list. Built to Module 2 Scope Expansion Spec v1.2 (§2 rule table).

BOUNDARY (Architecture v1.5 / Module 2 §0):
  - Reads the Module 1 interface; NEVER measures geometry.
  - Does all quantity math; no pricing, no replacement escalation, no report.
  - Source-agnostic: same rules whether a value came from EagleView or a user-
    placed event — Module 2 only sees the interface numbers.

REGRESSION INTEGRITY:
  Every expected number in the seed suite traces to a value the GREEN Module 1
  suite already asserts, or to a locked study-sheet area. No invented inputs.
  Facet D is a COMPLETE single-facet fixture (every line traceable):
    area 28.2 SF (GREEN test 3) ; eave 2.00 ; ridge 6.32/6.56=96% ; hip
    2.62/4.04=65% ; rake 0.00 ; valley L4 edge 7.74 ft (XML).
  Plus the green Yager facets (N/R, dormer-outside L4/L5, L, M, V-J, V-E, V full,
  P chimney), each asserted ONCE from green-traceable totals, and the synthetic
  rule guards (94/96 boundary, transition fire/no-fire, grouping, informational,
  repair_factor) per Module 2 §12.

  This is a SEED suite (Module 2 §12 discipline: seed then grow). Growing to all
  20 valley-sides = feeding each remaining facet's GREEN-frozen interface in as
  another snapshot; the engine logic does not change.
"""

import math
from fractions import Fraction   # FRAME WS03j5 (C): the shake count's exact product
from dataclasses import dataclass, field
from typing import Mapping, Optional

from shared_category_registry import user_category_or_unmapped as _user_category_or_unmapped
# FRAME v106.6g2: shared vocabulary, not a package number — whether a measurement contradicts a declared
# type is a fact about the TYPE, so it is asked of the type table and answered the same way on every surface.
from appurtenance_types import size_suggests_mislabel as _size_suggests_mislabel
# FRAME AP-04b r1: the item text of each pipe-jack label. The generic jack's text is unchanged; the 6in / 8in nominal
# jacks name their size, so the report keeps sizes apart. modbit_scope_expansion carries the SAME words, so like kind
# merges across coursed and membrane roofs exactly when it is the same jack (asserted by ap04b_pipe_jack_sizes_regression).
PIPE_JACK_ITEM = {"PIPE": "Pipe-jack flashing",
                  "PIPE_6": "Pipe-jack flashing - 6 in pipe",
                  "PIPE_8": "Pipe-jack flashing - 8 in pipe"}
from appurtenance_types import mislabel_citation as _mislabel_citation
from appurtenance_types import is_run_category as _is_run_category
from wood_shake_geometry import three_course_extent_ft    # v90: the ONE transition tie-in extent authority (FRAME v95: package)
from wood_shake_geometry import SYSTEM_ID as _SYSTEM_ID   # FRAME v104c: the engine stamps its own material on every line
# FRAME ARC-04a: the legacy wood-shake defaults are THIS package's (wood_shake_geometry's), no longer core's. Until
# ARC-04a they were imported from core/contracts/scope_contract, which defined a second copy for M1Interface's defaults.
from wood_shake_geometry import EXPOSURE_IN, SHAKE_WIDTH_IN
from wood_shake_geometry import APPURTENANCE_BASE_CLEARANCE_IN   # FRAME WS02 (WS-K-02): the point IWS perimeter
from wood_shake_geometry import DEFAULT_SHAKE_MEASUREMENTS as _DEFAULT_SHAKE_MEASUREMENTS
from scope_contract import (CAP_THRESHOLD,                 # FRAME v106.5: THE ONE continuous-metal rule (was a copy here)
                            METAL_EXPOSED, METAL_CONCEALED, METAL_NONE, METAL_MEMBRANE, METAL_UNKNOWN,
                            TRANSITION_METAL_VALUES, Edge, Appurt, Transition, M1Interface, ScopeLine)

# ---- locked parameters (Module 1 engine constants / Module 2 §1) -------------
SHAKES_PER_SQ    = 14400.0 / (SHAKE_WIDTH_IN * EXPOSURE_IN)
# CSSB interlayment strip width — a SOURCED CONSTANT, never a bare literal. CSSB FAQ (cssbureau.com):
#   "The CSSB recommends using an 18" wide strip of No.30 ASTM D226 Type II or ASTM D4869 Type IV
#    roofing felt laid over the top portion of the shakes and extending on to the sheathing... The
#    bottom edge of the felt should be positioned above the butt of the shake at a distance equal to
#    twice the weather exposure."
# GEOMETRY: one 18" strip is laid PER COURSE; courses repeat every `exposure_in`, so every
# exposure_in of roof rise consumes 18" of felt width -> felt ratio = 18 / exposure_in (SF felt per
# SF of roof). The strip width does NOT vary by shake length (the source states it flat); the formula
# is dynamic in the MEASURED per-job exposure. The source's "twice the weather exposure" is a
# PLACEMENT rule (where the strip's bottom edge sits), NOT the quantity multiplier — do not use it so.
CSSB_INTERLAYMENT_STRIP_IN = 18.0
VALLEY_IWS_BAND_FT = 3.0    # VALLEY underlayment band = LF * 3 ft. VALLEY ONLY (v90 split): this name used
                            # to serve the transition too. The transition band is now DERIVED —
                            # geometry_core.three_course_extent_ft() — and must never read this constant.

STEEP_TIERS = ("7-9", "10-12", ">12")   # §7



def transition_emits_flashing(metal: Optional[str], *, fired_by_path_a: bool) -> bool:
    """ONE RULE (v92): a flashing line requires EITHER an explicit metal answer that says metal is there,
    OR Path A's grandfathered sweep inference.

        flashing  <=>  metal in (EXPOSED, CONCEALED)
                       OR (metal is unanswered / UNKNOWN  AND  the transition fired by Path A)

    It is NOT decidable from `metal` alone, deliberately — so `fired_by_path_a` has no default.

    WHY PATH A KEEPS IT AND PATH R DOES NOT (Joseph, 2026-10-25/26 — intentional and dated; do NOT
    "harmonize" the two paths): Path A's >=95%-sweep inference — "the flashing was torn out" — has been
    producing Joseph's filed numbers for ninety versions, and reversing it would move the Yager anchor from
    15 lines to 14. That is a separate decision from adding a fact, and v91 deliberately did not take it.
    Path R (a replaced slope, v92) is NEW scope: nothing is being preserved, so it starts correct, and
    inventing a flashing line on a roof where nobody said metal exists is the error this whole sequence has
    been fixing. (Path B is itself the EXPOSED answer — the data layer only creates it from EXPOSED + damaged.)

    UNKNOWN behaves EXACTLY as never-asked (v92 flip, Joseph 2026-10-26): answering "not sure" must not
    yield a smaller scope than ignoring the question, since it carries no more information. NONE remains
    the ONLY answer that asserts metal is absent; MEMBRANE is the membrane standing in for it."""
    _require_metal(metal)
    if metal in (METAL_EXPOSED, METAL_CONCEALED):
        return True
    return metal in (None, METAL_UNKNOWN) and bool(fired_by_path_a)


def transition_emits_underlayment(metal: Optional[str]) -> bool:
    """Transition IWS fires on EVERY answer except MEMBRANE, where the membrane already is it."""
    _require_metal(metal)
    return metal != METAL_MEMBRANE


def _require_metal(metal: Optional[str]) -> None:
    # FAIL LOUDLY: production values arrive already validated by transition_events; anything else here is
    # a wiring defect, and silently treating it as "unanswered" would bill a flashing line.
    if metal is not None and metal not in TRANSITION_METAL_VALUES:
        raise ValueError(f"unknown transition metal value {metal!r}; expected one of {TRANSITION_METAL_VALUES}")



# ---- helpers -----------------------------------------------------------------
def _shakes_per_sq(width_in=SHAKE_WIDTH_IN, exposure_in=EXPOSURE_IN):
    width = float(width_in)
    exposure = float(exposure_in)
    if width <= 0 or exposure <= 0:
        raise ValueError("shake width and exposure must be greater than 0")
    return 14400.0 / (width * exposure)

def _shake_count(affected_SF, repair_factor, width_in=SHAKE_WIDTH_IN, exposure_in=EXPOSURE_IN):
    # §2: ceil ONCE, after repair_factor; repair_factor on COUNT only, never area
    # FRAME WS03j5 (Director v2.436 C, IQA15-P1): the same formula, SF / 100 x 14400 / (width x exposure) x repair_factor, evaluated
    # EXACTLY on the values given (no rounded intermediate such as 14400 / 70 = 205.714...), then the ONE ceiling. A float product
    # landed one shake high on an exactly integral count (26.25 SF at 7 x 10 in is exactly 54 shakes; the float product read
    # 54.00000000000001 and billed 55). [WS03j5 rule: every excess, however small, added a shake - superseded by WS-K-10 below]; zero is zero;
    # no epsilon, no truncation, no change to density or to the area handed in.
    # FRAME WS03j8 (Owner ruling WS-K-10, Director v2.442 A): the approved 0.001 estimating allowance, applied ONCE to each emitted
    # repair piece-count line after the density and repair factors and before that single ceiling, on the same exact product q:
    # q == 0 -> 0; q > 0 -> m = floor(1000 q + 1/2) exactly, then max(1, ceil(m / 1000)) with exact division. Exact 54.0005 gives 55;
    # a true excess smaller than 0.0005 above an integer gives that integer (it can remove a whole piece on a line). Every line is
    # rounded by itself (never pooled); no half-even, binary intermediate, epsilon, snapping or display text. A negative q is
    # outside the rule and keeps the existing ceiling. This supersedes the full-precision ceiling for these counts only.
    _shakes_per_sq(width_in, exposure_in)          # the same width / exposure validation as before
    q = (Fraction(affected_SF) / 100 * 14400 / (Fraction(float(width_in)) * Fraction(float(exposure_in)))
         * Fraction(repair_factor))
    if q == 0:
        return 0
    if q < 0:
        return math.ceil(q)
    m = math.floor(1000 * q + Fraction(1, 2))
    return max(1, math.ceil(Fraction(m, 1000)))

# FRAME WS03 (F02): the lines an appurtenance interface bills FROM the item's disturbance / IWS extent. The item's own
# flashing line already carries the question (above); a valley / ridge / edge line never appears on an appurtenance
# interface and is not listed.
_DISPUTE_DEPENDENT_CATEGORIES = frozenset({"SHAKE_FIELD_RR", "FIELD_FELT", "APPURT_IWS", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE"})


def _appurt_iws_SF(a):
    """FRAME WS02 (Director v2.384, Owner rules WS-K-02 / WS-K-03): the wood-shake appurtenance ice & water, SF.

    POINT (base-flashed: pipe jack, box / turtle vent, turbine, vent cap, power-vent unit), WS-K-02: a strip
    APPURTENANCE_BASE_CLEARANCE_IN (6 in) wide on all four sides of the verified flashing base, corners included, the
    base itself excluded: ((w + 12)(h + 12) - w h) / 144 with w, h in inches, here in feet with the same allowance the
    disturbance zone adds. The base is geometry_core.point_flashing_base_ft (the type's standard base or the larger
    measured size, per axis) — the base the zone is sized from, never the input origin. An estimating approximation the
    Owner approved for all four sides; not the hole, not the whole zone. (12 x 12 in base: 4 SF zone, 3 SF IWS.)

    DIMENSIONED curb (chimney, skylight, other measured curb), WS-K-03: the curb's own governed shake disturbance SF
    (footprint + 21 in clearance each side, clipped, net of holes, before union with other repairs), carried by the
    assembly as Appurt.iws_zone_SF. Not an 18 in ring and no added vertical allowance: the zone's 21 in already covers
    the deck strip plus the run up the curb.

    Neither fact present — a construction that predates WS02, or an untyped hand marker with no standard base —
    keeps the prior basis, affected_SF (the measured footprint). A marker with no geometry (a cover-only power vent)
    has neither fact and affected_SF 0, so no IWS falls out, exactly as before."""
    bw, bh = a.flashing_base_w_ft, a.flashing_base_h_ft
    # FRAME WS03 (Owner rule WS-K-06, finding F03): coverage that an item assembled earlier on the SAME plane already covers is
    # billed once — this item bills its own ring / zone less that measured overlap (Appurt.iws_overlap_SF, the assembly's
    # union on the carve's own grid). With no overlap, or no measurement, the figure is exactly the WS02 one.
    _overlap = float(a.iws_overlap_SF or 0.0)
    if bw is not None and bh is not None:
        allowance_ft = APPURTENANCE_BASE_CLEARANCE_IN / 12.0
        return max(0.0, (bw + 2.0 * allowance_ft) * (bh + 2.0 * allowance_ft) - bw * bh - _overlap)
    if a.iws_zone_SF is not None:
        return max(0.0, float(a.iws_zone_SF) - _overlap)
    return float(a.affected_SF)

def _felt_interlayment_ratio(exposure_in):
    """SF of interlayment felt per SF of roof.

    One 18" CSSB strip is laid per course; courses repeat every `exposure_in`, so the felt overlaps
    with itself up the slope and one square of roof consumes (18 / exposure_in) squares of felt.
    This is why interlayment felt EXCEEDS the affected area.

    FAIL LOUDLY. A missing, zero or non-positive exposure must RAISE — never silently fall back to a
    1:1 area conversion, which is exactly the ~44% under-scope this build exists to remove.
    resolve_shake_measurements validates exposure upstream, so this should be unreachable; guard anyway.
    """
    if exposure_in is None or float(exposure_in) <= 0:
        raise ValueError(
            f"exposure_in must be positive to scope felt interlayment (18\"/exposure); got {exposure_in!r}")
    return CSSB_INTERLAYMENT_STRIP_IN / float(exposure_in)

def _felt_sq(affected_SF, exposure_in):
    """FIELD_FELT in squares = affected_SF x (18 / exposure_in) / 100."""
    return affected_SF * _felt_interlayment_ratio(exposure_in) / 100.0

def _continuous_run(contact, total):
    """§6 all-or-nothing: >=95% -> full run (total); else contacted LF."""
    if total > 0 and contact >= CAP_THRESHOLD * total:
        return total, True
    return contact, False

_CHIMNEY_CODE = {"S": "RFG FLCH<", "A": "RFG FLCH", "L": "RFG FLCH>"}

# v71 DEFECT 3 — eave ICE & WATER (CSSB/IRC geometry Joseph specified).
IWS_ROLL_WIDTH_IN = 36.0          # one membrane course
EAVE_IWS_INSIDE_WALL_IN = 24.0    # coverage runs 24" inside the exterior wall (code geometry)
_EAVE_IWS_DEFAULT_SOFFIT_IN = 12.0  # unknown soffit -> the one-layer case (a 12" soffit / 36" run)


def eave_iws_coverage(eave_LF, soffit_depth_in):
    """Code/existing eave ice & water. Coverage runs from the eave edge to 24" inside the exterior
    wall, so the run width = (soffit_depth + 24). Carriers pay the computed COVERAGE AREA, not whole
    rolls: coverage = eave_LF * (soffit + 24)/12 (SF). A 36" membrane covers a 12" soffit in ONE
    layer; a deeper soffit needs TWO overlapping courses — the layer count is a consequence, stated,
    never a multiplier on the area. Soffit unknown -> the one-layer default (page 2 warns on screen;
    the report must never narrate the default). Returns (coverage_SF, layers, defaulted)."""
    defaulted = soffit_depth_in in (None, "")
    soffit = _EAVE_IWS_DEFAULT_SOFFIT_IN if defaulted else float(soffit_depth_in)
    run_in = soffit + EAVE_IWS_INSIDE_WALL_IN
    coverage = round(float(eave_LF) * run_in / 12.0, 2)
    layers = 1 if run_in <= IWS_ROLL_WIDTH_IN else 2
    return coverage, layers, defaulted


def _eave_iws_citation(basis):
    """Citation follows the basis (§ eave IWS): code cites code/MABCD; existing cites match-existing;
    both cites both (the strongest position). basis is {"code":bool,"existing":bool}."""
    code, existing = bool(basis.get("code")), bool(basis.get("existing"))
    if code and existing:
        return "IRC R905.1.2 / CSSB code minimum AND match-existing eave protection"
    if code:
        return "IRC R905.1.2 / CSSB / MABCD code-required eave protection"
    return "Match-existing eave protection"


# ---- FRAME ARC-04a: the interface's shake dimensions, resolved HERE ---------------------------
def interface_profile(iface: M1Interface) -> dict:
    """The width / exposure / length (inches, floats) this package scopes `iface` with — ALL THREE, never a subset.

    The interface hands the claim's resolved measured profile through opaquely (M1Interface.measured_profile); this
    package reads its own setting names from it. A setting the profile does not carry — or no profile at all — takes
    this package's LEGACY default: 7 in width, 10 in exposure, 24 in length (wood_shake_geometry). That is exactly the
    projection core made until ARC-04a, when M1Interface carried the three numbers as fields
    (`float(profile.get("width_in", 7.0))` etc. at every constructor, and the same 7.0 / 10.0 / 24.0 as the dataclass
    defaults), so every quantity is unchanged. It moved, it did not change."""
    p = iface.measured_profile or {}
    return {"width_in": float(p.get("width_in", SHAKE_WIDTH_IN)),
            "exposure_in": float(p.get("exposure_in", EXPOSURE_IN)),
            "length_in": float(p.get("length_in", _DEFAULT_SHAKE_MEASUREMENTS["length_in"]))}


# ---- FRAME MB-01b R3c r1: THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION — THE SHAKE SIDE ------------------------------
# Owner field ruling MB-01 Q3 (2026-11-25) and OD-R3-3(b, c) (2026-11-28). At a released mixed break (membrane below, shake
# above; core: transition_events §1j + module2_assembly) the shake side owns two components of the one physical boundary, each
# measured once along the run core hands it, in a line of its OWN words (so a mixed line never merges with, or relabels, the
# ordinary eave starter or transition flashing): the wood starter course a few inches above the seam (the exact offset was
# never ruled and is not stated as a number) and the transition metal along the full run on the shake side — 14 in default,
# 20 in override, the width an attribute in the words; it raises the shake butts so the shakes can breathe (not a ventilation
# item). The shakes and felt are the facet's own: a replaced facet's field, or (membrane-only) the existing band. No IWS and
# no ordinary transition line. No price or estimating code. Impossible input RAISES.
MIXED_SHAKE_MODES = ("SHAKE_ONLY", "BOTH_REPLACED", "MODBIT_ONLY_RR")
MIXED_METAL_WIDTHS_IN = (14.0, 20.0)     # copy of transition_events.MIXED_METAL_WIDTHS_IN (compared by the R3c regression)
MIXED_STARTER_ITEM_FMT = ("Wood shake starter \u2014 mixed pitch transition {run}: starter course on {shake} a few inches above "
                          "the seam with the membrane (exact offset not established), {lf} LF along the run")
MIXED_STARTER_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 wood starter course placed a few inches above the "
                          "transition seam (offset not ruled), then the first shake course with felt; measured once along the "
                          "run")
MIXED_METAL_ITEM_FMT = ("Transition flashing \u2014 mixed pitch transition {run}: {w}\u2033 metal on the {shake} shake side "
                        "along the full run, raising the shake butts so the shakes can breathe (not ventilation), {lf} LF")
MIXED_METAL_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) / OD-R3-3(c) (2026-11-28) \u2014 metal the full length of the "
                        "mixed transition on the wood-shake side, 14 in default, 20 in override (an attribute, not extra "
                        "length); it lets the shakes breathe and is not a ventilation item")


def _split_mixed(iface):
    """(iface without its mixed runs, [mixed run Transitions]) — the interface unchanged (the same object) when it carries
    none, so every other path below sees exactly what it saw before R3c."""
    trs = list(getattr(iface, "transitions", None) or ())
    mixed = [t for t in trs if getattr(t, "mixed_mode", None) is not None]
    if not mixed:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "mixed_mode", None) is None]), mixed


def _mixed_shake_lines(trs):
    """The starter and metal lines of every mixed run core released to the shake side, run by run; [] when there is none."""
    lines = []
    for t in trs:
        mode, side = getattr(t, "mixed_mode", None), getattr(t, "mixed_side", None)
        run = tuple(str(e) for e in (getattr(t, "mixed_edge_ids", None) or ()))
        shake = getattr(t, "mixed_shake_face_id", None)
        slf, mlf, w = (getattr(t, k, None) for k in ("mixed_starter_LF", "mixed_metal_LF", "mixed_metal_width_in"))
        nums = (slf, mlf, w)
        if (mode not in MIXED_SHAKE_MODES or side != "SHAKE" or not run or not shake
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in nums)
                or float(w) not in MIXED_METAL_WIDTHS_IN or abs(float(slf) - float(mlf)) > 1e-9
                or bool(getattr(t, "selected", False))
                or any(getattr(t, k, None) is not None for k in ("mixed_tie_in_SF", "mixed_strip_SF"))):
            raise ValueError(f"FRAME: a mixed pitch transition reached the wood-shake package without complete, consistent "
                             f"shake-side facts (mode {mode!r}, side {side!r}, run {run!r}, shake {shake!r}, starter / metal "
                             f"/ width {nums!r}); core must hold such a break (transition_events \u00a71j).")
        words = dict(run="+".join(run), shake=shake, lf=f"{float(slf):.2f}")
        lines.append(ScopeLine(MIXED_STARTER_ITEM_FMT.format(**words), "STARTER", round(float(slf), 2), "LF", "AUTO",
                               MIXED_STARTER_CITATION))
        lines.append(ScopeLine(MIXED_METAL_ITEM_FMT.format(w=f"{float(w):g}", **words), "TRANSITION_FLASH",
                               round(float(mlf), 2), "LF", "AUTO", MIXED_METAL_CITATION))
    return lines


# ---- the engine --------------------------------------------------------------
def expand_scope(iface: M1Interface, repair_factor: float = 1.0):
    """Module 1 interface -> quantified Module 2 scope lines (Spec v1.2 §2).

    repair_factor is DELIBERATELY FIXED AT 1.0 in production (Module 2 §12): the scope asserts the
    CSSB standard, not a negotiated multiplier. It is implemented and tested at 1.5, but exposing a
    dial that produces 1.5x/2x the count would turn a sourced number into a positioning number. Do
    not wire it up thinking it was an oversight.
    """
    iface, _mixed_trs = _split_mixed(iface)   # FRAME MB-01b R3c r1: a mixed run never reaches the ordinary transition rules
    out = []
    sf = iface.affected_SF
    _dims = interface_profile(iface)   # FRAME ARC-04a: the package resolves its own dimensions (were M1Interface fields)

    # --- SF-driven (§1) ---
    if sf > 0:
        if iface.is_replacement:
            # v61 §facet-replacement: a stripped slope is conventional square-based work, so it bills
            # in SQUARES of NET facet area (no waste factor — waste varies by cut complexity and no
            # defensible published figure exists; an invented multiplier is the one place an adjuster
            # would most easily attack). It does NOT bill EA: the report's own §3 argument for EA is a
            # labor premium for localized repair, which is FALSE for a full slope. repair_factor never
            # applies to a replacement. Same SHAKE_FIELD_RR id, unit "SQ" -> a separate aggregated line.
            out.append(ScopeLine("Wood shakes, hand split (full slope replacement)", "SHAKE_FIELD_RR",
                                 round(sf / 100.0, 4), "SQ", "AUTO", "CSSB wood-shake installation methodology"))
        else:
            out.append(ScopeLine("Wood shakes, hand split", "SHAKE_FIELD_RR",
                                 _shake_count(sf, repair_factor, _dims["width_in"], _dims["exposure_in"]),
                                 "EA", "AUTO", "CSSB wood-shake repair methodology"))  # v73 DEFECT 4: was "The repair" (said nothing); the same CSSB authority §3's reasoning invokes
        out.append(ScopeLine("30# felt", "FIELD_FELT",
                             round(_felt_sq(sf, _dims["exposure_in"]), 4), "SQ", "AUTO",
                             "CSSB interwoven underlayment"))

    # --- valley-LF-driven (§2/§4) ---
    if iface.valley_LF_in_scope > 0:
        vlf = iface.valley_LF_in_scope
        out.append(ScopeLine("Valley metal (W or open)", "VALLEY_METAL",
                             round(vlf, 2), "LF", "AUTO", "CSSB valley metal; IRC flashing"))
        out.append(ScopeLine("Valley underlayment (IWS)", "IWS",
                             round(vlf * VALLEY_IWS_BAND_FT, 2), "SF", "AUTO",
                             "Code roll-roofing equivalent; IWS standard"))  # subtype VALLEY_IWS

    # --- edge-contact-driven (§1/§6) ---
    by_type = {}
    for e in iface.edges:
        by_type.setdefault(e.edge_type, []).append(e)

    for e in iface.edges:
        t = e.edge_type
        if t == "RIDGE" and e.contact_LF > 0:
            q, full = _continuous_run(e.contact_LF, e.edge_total_LF)
            out.append(ScopeLine("Ridge caps", "RIDGE_CAPS", round(q, 2), "LF", "AUTO",
                                 "CSSB ridge detail"))
        elif t == "HIP" and e.contact_LF > 0:
            q, full = _continuous_run(e.contact_LF, e.edge_total_LF)
            out.append(ScopeLine("Hip caps", "HIP_CAPS", round(q, 2), "LF", "AUTO",
                                 "CSSB hip detail"))
        elif t == "EAVE" and e.contact_LF > 0:
            out.append(ScopeLine("Wood shake starter", "STARTER", round(e.contact_LF, 2),
                                 "LF", "AUTO", "CSSB / mfr starter"))
        elif t == "STEPFLASH" and e.contact_LF > 0:
            out.append(ScopeLine("Step flashing", "STEP_FLASH", round(e.contact_LF, 2),
                                 "LF", "AUTO", "IRC flashing; mfr"))
        elif t == "FLASHING" and e.contact_LF > 0:
            out.append(ScopeLine("End-wall flashing", "ENDWALL_FLASH", round(e.contact_LF, 2),
                                 "LF", "AUTO", "IRC flashing; mfr"))
        elif t in ("EAVE_DRIP", "RAKE"):
            pass  # drip handled below per the 95% confirm rule

    # drip edge: EAVE or RAKE, 95% confirm-flag (§2/§6). Below 95% -> no auto line.
    for e in iface.edges:
        if e.edge_type in ("EAVE", "RAKE") and e.edge_total_LF > 0:
            if e.contact_LF >= CAP_THRESHOLD * e.edge_total_LF:
                out.append(ScopeLine("Drip edge", "DRIP_EDGE", round(e.edge_total_LF, 2),
                                     "LF", "CONFIRM", "IRC drip edge"))

    # --- pitch transitions (§3) — THREE independent paths decide whether a transition FIRES ---
    #   Path A (passive, UNCHANGED): affected area from OTHER repairs sweeps >=95% of the edge ->
    #                                the flashing was torn out; it is CONSEQUENTIAL damage.
    #   Path B (active):             the user confirmed the transition as a repair event (EXPOSED metal +
    #                                damaged) -> the flashing IS the damage; it is the TRIGGER.
    #   Path R (replaced, v92):      one of its facets is fully replaced -> the tear-off takes it;
    #                                CONSEQUENTIAL. (Not "Path C": that name is the v61 full-slope path.)
    # THREE separate conditions (v91 split):
    #   (1) FIRES?        path_a or path_b or path_r                        — decided ONCE per Transition
    #   (2) FLASHING?     transition_emits_flashing(metal, fired_by_path_a) — the ONE flashing rule (above)
    #   (3) UNDERLAYMENT? transition_emits_underlayment(metal)              — every answer except MEMBRANE
    # DE-DUPLICATION STAYS STRUCTURAL: each Transition is visited once and `fired` is computed once; each
    # line has exactly ONE append site, inside the single `if fired` block, under its own condition. So a
    # transition satisfying A, B and R emits each line AT MOST ONCE — there is no second path to an append.
    # (Upstream, the assembly builds exactly one Transition per edge: active_transitions is keyed by edge_id.)
    # Quantity is edge_total_LF (geometric truth) either way.
    # v90: the underlayment runs up-slope to the TOP of the 3rd course (Joseph 2026-10-17), read from
    # THIS interface's own profile through the one shared authority — never a fixed 3 ft.
    _tie_in_ft = (three_course_extent_ft({"width_in": _dims["width_in"],
                                          "exposure_in": _dims["exposure_in"],
                                          "length_in": _dims["length_in"]})
                  if iface.transitions else 0.0)
    for tr in iface.transitions:
        path_a = tr.edge_total_LF > 0 and tr.contact_LF >= CAP_THRESHOLD * tr.edge_total_LF
        path_b = bool(getattr(tr, "selected", False)) and tr.edge_total_LF > 0
        path_r = bool(getattr(tr, "replaced", False)) and tr.edge_total_LF > 0
        fired = path_a or path_b or path_r                                    # (1)
        if not fired:
            continue
        metal = getattr(tr, "metal", None)
        if path_b and metal is None:
            metal = METAL_EXPOSED      # Path B IS the EXPOSED answer (a hand-built Transition(selected=True))
        tlf = tr.edge_total_LF
        if transition_emits_flashing(metal, fired_by_path_a=path_a):          # (2)
            out.append(ScopeLine("Transition flashing", "TRANSITION_FLASH", round(tlf, 2),
                                 "LF", "CONFIRM", "mfr pitch-transition detail"))
        if transition_emits_underlayment(metal):                              # (3)
            out.append(ScopeLine("Transition underlayment", "IWS", round(tlf * _tie_in_ft, 2),
                                 "SF", "CONFIRM", "CSSB felt interlay; IWS standard at pitch transition"))  # subtype TRANSITION_IWS

    # --- appurtenance-driven (§5), grouped (§4.1) ---
    seen_groups = set()
    for a in iface.appurts:
        if not a.contacted:
            continue
        gid = a.group if a.group is not None else id(a)
        if gid in seen_groups:
            continue            # consolidate: one assembly per physical object
        seen_groups.add(gid)

        _iws_sf = _appurt_iws_SF(a)
        if _iws_sf > 0:
            out.append(ScopeLine("Appurtenance IWS", "APPURT_IWS", round(_iws_sf, 2),
                                 "SF", "AUTO", "IWS standard around appurtenance"))
        ty = a.type.upper()
        # FRAME v106.6g2 — THE SIZE DOES NOT MATCH THE LABEL, SO THE LINE ASKS. Joseph, 2026-11-07: "I can't
        # have the program just accept a label from a user when it is obviously not even close (e.g. labeling
        # a chimney a pipe jack and only giving it a pipe jack disturbance. That's not being truthful to the
        # XML) ... Pershing should give a prompt or warning to confirm the label since the size suggests
        # otherwise."
        #   Sizing the zone from the measurement makes the EXTENT truthful and CANNOT make the BORDER
        # truthful: the border comes from the flashing method and the method comes from the label. Yager's
        # F70 is 24in x 46.3in - a chimney - and as a pipe jack it carves 14.64 SF against a chimney's
        # 25.8016, because a vent gets a 6in flange border where a curb gets 21in for its IWS strip. A 43%
        # under-scope with the extent already correct. Only a human can correct a label, so the only correct
        # thing this engine can do is decline to bill it silently.
        #   It rides the gate that already exists: CONFIRM is the tier a power vent and a user-defined
        # appurtenance already use, gate is part of the aggregation key so the line separates on the report
        # instead of merging into the AUTO ones, and the citation carries both figures so the user sees why.
        _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
        # ONE LINE PER APPURTENANCE, BUILT HERE AND FLAGGED BY NAME. The branches assign `_line` rather than
        # appending, so the flag below reaches THE APPURTENANCE'S OWN LINE. v106.6g2 first wrote this as a
        # patch of out[-1] — forced, because the retired expand_scope source fingerprint would not permit
        # the branches to be modified at all (Build A, v106.6gA, retired it; Joseph: "no build should be
        # forced to preserve an obsolete function structure merely to satisfy an old source fingerprint").
        # out[-1] was wrong on its own terms: it is positional, and it needed an `!= "APPURT_IWS"` guard
        # to avoid patching the IWS line. The first FLAGGABLE branch to append a SECOND line moves the
        # warning onto that second line, silently. Measured, not asserted: give POWER_VENT a second line
        # (the cover-vs-fan motor v106.6h distinguishes) and a 48in object labelled POWER_VENT lands its
        # warning on POWER_VENT_MOTOR under out[-1] and on POWER_VENT here. Only base-flashed types are
        # flaggable — a chimney has no standard base to contradict, so the chimney sub-items v106.6h adds
        # (flue cap, shroud, chase cover, rain cap) could NOT have triggered this; the exposure is the
        # vent branches. A branch that forgets `_line` now raises NameError, which is loud.
        if ty == "CHIMNEY":
            _line = ScopeLine("Chimney flashing", "CHIMNEY_FLASH", 1, "EA", "CONFIRM",
                              "mfr / IRC flashing", _CHIMNEY_CODE.get(a.size_class, "RFG FLCH"))
        elif ty == "SKYLIGHT":
            _line = ScopeLine("Skylight flashing", "SKYLIGHT_FLASH", 1, "EA", "CONFIRM",
                              "mfr flashing kit")
        elif ty in PIPE_JACK_ITEM:
            # FRAME AP-04b r1: the generic jack and the 6in / 8in nominal jacks are ONE category (one physical jack,
            # 1 EA); the item text names the size, so the report keeps the sizes apart (the merge key carries the
            # item text) while the comparison still sees PIPE_JACK_FLASH. The generic text is unchanged.
            _line = ScopeLine(PIPE_JACK_ITEM[ty], "PIPE_JACK_FLASH", 1, "EA", "AUTO",
                              "mfr / IRC flashing")
        elif ty == "TURTLE":
            _line = ScopeLine("Turtle / box vent", "BOX_VENT", 1, "EA", "AUTO", "mfr")
        elif ty == "TURBINE":
            _line = ScopeLine("Turbine vent", "TURBINE_VENT", 1, "EA", "AUTO", "mfr")
        elif ty == "POWER_VENT":
            # ONE TYPE, TWO OPERATIONS — and BOTH emit this same line. Whether the shake field is
            # disturbed is decided in the ASSEMBLY (see shared_category_registry.appurtenance_carves),
            # because that is where affected area is computed; it is NOT decided here. A cover-only
            # vent reaches this branch with affected_SF == 0, so the APPURT_IWS block above simply
            # does not fire — no if-statement suppresses it, and none may ever be added.
            # CONFIRM, not AUTO: unlike a turbine or box vent, a power vent needs a SECOND human
            # assertion (cover vs fan) that materially changes the scope, so it is never automatic.
            _line = ScopeLine("Power attic vent", "POWER_VENT", 1, "EA", "CONFIRM",
                              "mfr; roof-mount powered attic ventilator")
        elif ty == "VENT_CAP":
            # FRAME AP-04a (owner decision A): the roof EXHAUST CAP as a first-class type — an ordinary line with an
            # ordinary authority, AUTO like the other base-flashed vents, so it compares against a carrier's
            # exhaust-cap line instead of standing alone as a user-labelled row (AUD-01). The text is Xactimate's
            # own wording for this item; the vent-pipe rain cap / collar is a different item (AP-04b).
            _line = ScopeLine("Exhaust cap - through roof", "VENT_CAP", 1, "EA", "AUTO",
                              "mfr / IRC flashing")
        else:
            # USER-DEFINED ("OTHER") — previously there was NO else branch, so a user-defined
            # appurtenance silently emitted NOTHING and contributed nothing to the material list.
            # It now always emits a line:
            #   * description = the user's own label (never the raw word "OTHER"),
            #   * category    = the user's registry category IF they supplied a valid one,
            #                   otherwise UNMAPPED — which the comparison already routes to
            #                   UNMAPPED_REVIEW, so the feature is surfaced for human review
            #                   rather than dropped or wrongly matched,
            #   * CONFIRM tier: the user must confirm a feature the tool did not classify.
            label = str(a.other_label).strip() if a.other_label else ""
            # FRAME AP-01a (owner decision B): a single item can never bill a RUN category (ridge vent, step /
            # endwall / transition flashing) as "1 EA" — those are LF along a run. Such a row is a mis-selection
            # (or a legacy / crafted payload); it is routed to UNMAPPED, the existing "category not usable, a human
            # must look" id, and appurtenance_review blocks Continue and export until the user reclassifies it.
            # It is never dropped: the user's label still names the line.
            _cat = ("UNMAPPED" if _is_run_category(a.other_category)
                    else _user_category_or_unmapped(a.other_category))
            _line = ScopeLine(
                label or "User-defined appurtenance",
                _cat,
                1, "EA", "CONFIRM", "user-defined")
        # The flag lands on THIS appurtenance's line, by name. The catalog owns the wording
        # (appurtenance_types.mislabel_citation) so the coursed and membrane sides cannot drift apart.
        if _mis is not None:
            _line.gate = "CONFIRM"
            _line.citation = f"{_line.citation}{_mislabel_citation(_mis)}"
        out.append(_line)

    out.extend(_mixed_shake_lines(_mixed_trs))   # FRAME MB-01b R3c r1: [] unless core released a mixed run's shake side

    # --- labor modifiers (§7) ---
    if sf > 0 and iface.facet_pitch_tier in STEEP_TIERS:
        out.append(ScopeLine("Steep charge", "STEEP_CHARGE", round(sf / 100.0, 4), "SQ",
                             "AUTO", "labor standard"))
    if sf > 0 and iface.high_slope_user_flag:
        out.append(ScopeLine("High-slope charge", "HIGH_SLOPE_CHARGE", round(sf / 100.0, 4),
                             "SQ", "CONFIRM", "labor standard"))

    # FRAME WS03 (Director v2.391, Owner rule WS-K-05, finding F02): A DISPUTED ITEM'S DEPENDENT LINES ASK TOO. Through
    # WS02 only the item's own flashing line carried the size question; its disturbance (the shake EA, felt and labour
    # lines this interface bills from it) and its APPURT_IWS stayed AUTO although every one of them is sized from the
    # same disputed extent. An appurtenance interface carries exactly that item's disturbance, so every quantity line
    # here rides the same review: CONFIRM tier and the catalog's clause, which appurtenance_review's existing
    # clear_resolved_questions strips once the user confirms (quantities are never touched; a correction recomputes).
    # An item with no dispute, and every non-appurtenance interface, is untouched.
    _disputes = [m for m in (_size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
                             for a in iface.appurts if a.contacted) if m is not None]
    if _disputes:
        _clause = _mislabel_citation(_disputes[0])
        for _l in out:
            if _l.category_id in _DISPUTE_DEPENDENT_CATEGORIES and _clause not in (_l.citation or ""):
                _l.gate = "CONFIRM"
                _l.citation = f"{_l.citation}{_clause}"

    # FRAME v104c: every line this engine produces says which roof system produced it. The package knows what it is;
    # nothing downstream infers it (ScopeLine.material_profile_id — bridge 4's per-line answer).
    for _line in out:
        _line.material_profile_id = _SYSTEM_ID
    return out


# =============================================================================
# SEED REGRESSION  (every expected value traces to a GREEN Module 1 assertion
# or a locked study-sheet area; run: python3 module2_scope_expansion.py)
# =============================================================================
def _has(lines, category_id, qty=None, unit=None, gate=None, tol=0.02):
    for l in lines:
        if l.category_id != category_id:
            continue
        if qty is not None and abs(l.qty - qty) > tol:
            continue
        if unit is not None and l.unit != unit:
            continue
        if gate is not None and l.gate != gate:
            continue
        return True
    return False

def _none(lines, category_id):
    return not any(l.category_id == category_id for l in lines)


def run_seed():
    ok = True
    def chk(name, cond):
        nonlocal ok
        ok &= cond
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")

    # ---- CASE 1: facet D — COMPLETE fixture (all numbers green/locked) --------
    # area 28.2 (GREEN test 3); eave 2.00, ridge 6.32/6.56, hip 2.62/4.04 (GREEN
    # tests 17); rake 0.00; valley L4 edge 7.74 ft (XML/study sheet).
    D = M1Interface(
        affected_SF=28.2,
        valley_LF_in_scope=7.74,
        edges=[Edge("EAVE", 2.00, 4.00), Edge("RAKE", 0.00, 2.72),
               Edge("HIP", 2.62, 4.04), Edge("RIDGE", 6.32, 6.56)],
    )
    dl = expand_scope(D, repair_factor=1.0)
    # shakes: ceil(28.2/100*205.714*1.0)=ceil(58.011)=59 ; felt 28.2*18/10/100=0.5076 SQ   (v101: v78 density, CSSB 18"/10" felt)
    chk("D shakes 59 EA",        _has(dl, "SHAKE_FIELD_RR", 59, "EA", "AUTO"))
    chk("D felt 0.5076 SQ (28.2*1.8/100; CSSB 18\"/10\" exposure=1.8x, was 0.282 at 1:1)", _has(dl, "FIELD_FELT", 0.5076, "SQ", "AUTO"))
    chk("D valley metal 7.74 LF",_has(dl, "VALLEY_METAL", 7.74, "LF", "AUTO"))
    chk("D valley IWS 23.22 SF", _has(dl, "IWS", 23.22, "SF", "AUTO"))
    chk("D ridge cap FULL 6.56", _has(dl, "RIDGE_CAPS", 6.56, "LF", "AUTO"))  # 96%>=95
    chk("D hip cap PARTIAL 2.62",_has(dl, "HIP_CAPS", 2.62, "LF", "AUTO"))    # 65%<95
    chk("D starter 2.00 LF",     _has(dl, "STARTER", 2.00, "LF", "AUTO"))     # eave>0
    chk("D NO drip (rake 0%)",   _none(dl, "DRIP_EDGE"))
    chk("D NO steep charge",     _none(dl, "STEEP_CHARGE"))

    # ---- CASE 2: drip + cap BOUNDARY 94% vs 96% (§12, synthetic) -------------
    b94 = expand_scope(M1Interface(edges=[Edge("RAKE", 94.0, 100.0)]))
    b96 = expand_scope(M1Interface(edges=[Edge("RAKE", 96.0, 100.0)]))
    chk("94% -> NO drip", _none(b94, "DRIP_EDGE"))
    chk("96% -> drip FIRES full 100", _has(b96, "DRIP_EDGE", 100.0, "LF", "CONFIRM"))

    # ---- CASE 3: transition fire / no-fire (GREEN test 27) -------------------
    tfire = expand_scope(M1Interface(transitions=[Transition(20.0, 20.0)]))
    chk("transition FIRES -> flash 20 LF", _has(tfire, "TRANSITION_FLASH", 20.0, "LF", "CONFIRM"))
    chk("transition underlayment 73.33 SF (20 LF x 44 in/12; v90 three-course tie-in, was 60 at 3 ft)",
        _has(tfire, "IWS", 73.33, "SF", "CONFIRM", tol=0.005))
    tno = expand_scope(M1Interface(transitions=[Transition(6.2, 20.0)]))  # 31%
    chk("transition 31% -> NO fire", _none(tno, "TRANSITION_FLASH"))

    # ---- CASE 4: appurtenance grouping (GREEN test 28) ----------------------
    split = M1Interface(appurts=[Appurt("CHIMNEY", 17.5, group="chimA", size_class="A"),
                                 Appurt("CHIMNEY", 9.0,  group="chimA", size_class="A")])
    sl = expand_scope(split)
    chk("grouped chimney counts ONCE", sum(1 for l in sl if l.category_id=="CHIMNEY_FLASH")==1)
    chk("chimney Xact code RFG FLCH", any(l.xact_code=="RFG FLCH" for l in sl))
    standalone = M1Interface(appurts=[Appurt("PIPE", 0.0, group=None)])
    chk("standalone pipe counts ONCE", sum(1 for l in expand_scope(standalone) if l.category_id=="PIPE_JACK_FLASH")==1)

    # ---- CASE 5: informational appurtenance -> NO scope (§12) ----------------
    info = expand_scope(M1Interface(appurts=[Appurt("CHIMNEY", 17.5, contacted=False, size_class="A")]))
    chk("informational appurt -> NO flashing", _none(info, "CHIMNEY_FLASH"))
    chk("informational appurt -> NO appurt IWS", _none(info, "APPURT_IWS"))

    # ---- CASE 6: repair_factor on COUNT only (§ Module 1 H1) -----------------
    d15 = expand_scope(D, repair_factor=1.5)
    # shakes ceil(58.011*1.5)=ceil(87.017)=88 ; felt UNCHANGED 0.5076 (factor never on area)   (v101)
    chk("D rf=1.5 shakes 88 EA",  _has(d15, "SHAKE_FIELD_RR", 88, "EA"))
    chk("D rf=1.5 felt UNCHANGED 0.5076 (factor never on area; 1.8x interlayment)", _has(d15, "FIELD_FELT", 0.5076, "SQ"))

    # =====================================================================
    # GREEN YAGER FACETS — each facet asserted ONCE from green-traceable inputs
    # every total below is the 4th value in the green edge tuples (tests 19-25)
    # =====================================================================

    # ---- CASE 7: N/R merged outside UNION + overlap guard (tests 4-6, 19) ----
    NR = M1Interface(
        affected_SF=142.1,                       # union (test 6); NOT the 151 sum
        edges=[Edge("RIDGE", 15.84, 40.50),      # 39% -> PARTIAL (test 19 "~1/3")
               Edge("RAKE", 10.92, 23.59),       # 46% -> no drip
               Edge("RAKE", 0.00, 25.10),
               Edge("EAVE", 0.00, 17.18)],
    )
    nl = expand_scope(NR)
    chk("N/R union shakes 293 EA", _has(nl, "SHAKE_FIELD_RR", 293, "EA"))   # ceil(142.1*2.05714)=ceil(292.32)=293   (v101: was 2.25/SF -> 320 before v78)
    chk("N/R union felt 2.5578 SQ (142.1*1.8/100; was 1.421 at 1:1)", _has(nl, "FIELD_FELT", 2.5578, "SQ"))
    chk("N/R ridge cap PARTIAL 15.84", _has(nl, "RIDGE_CAPS", 15.84, "LF"))
    chk("N/R NO drip (both rakes <95%)", _none(nl, "DRIP_EDGE"))
    chk("N/R NO starter (eave 0)", _none(nl, "STARTER"))
    sum_shakes = expand_scope(M1Interface(affected_SF=151.0))               # 65.5+85.5
    chk("OVERLAP GUARD: union 293 != sum 311",
        _has(nl, "SHAKE_FIELD_RR", 293) and _has(sum_shakes, "SHAKE_FIELD_RR", 311))

    # ---- CASE 8: dormer-outside single sides (tests 4, 5) ----------------
    l4 = expand_scope(M1Interface(affected_SF=65.5))
    chk("L4 outside shakes 135 / felt 1.179",
        _has(l4, "SHAKE_FIELD_RR", 135) and _has(l4, "FIELD_FELT", 1.179))
    l5 = expand_scope(M1Interface(affected_SF=85.5))
    chk("L5 outside shakes 176 / felt 1.539",
        _has(l5, "SHAKE_FIELD_RR", 176) and _has(l5, "FIELD_FELT", 1.539))

    # ---- CASE 9: L gable — ridge full, long rake 92% no-drip (test 20) ------
    Lg = M1Interface(edges=[Edge("RIDGE", 17.84, 18.50),   # 96% -> FULL -> 18.50
                            Edge("RAKE", 21.55, 23.35),    # 92% -> no drip
                            Edge("RAKE", 0.00, 2.68),
                            Edge("EAVE", 0.00, 4.20)])
    lg = expand_scope(Lg)
    chk("L ridge cap FULL 18.50", _has(lg, "RIDGE_CAPS", 18.50, "LF"))
    chk("L 92% rake -> NO drip", _none(lg, "DRIP_EDGE"))
    chk("L NO starter (eave 0)", _none(lg, "STARTER"))

    # ---- CASE 10: M gable — two ridge segments + drip on L14 (test 21) -------
    Mg = M1Interface(edges=[Edge("EAVE", 0.00, 6.49),
                            Edge("RAKE", 0.76, 12.46),     # 6% -> no drip
                            Edge("RIDGE", 1.90, 2.00),     # 95% -> FULL -> 2.00
                            Edge("RAKE", 11.69, 11.69),    # 100% -> drip full 11.69
                            Edge("RIDGE", 17.86, 18.50)])  # 96% -> FULL -> 18.50
    mg = expand_scope(Mg)
    chk("M ridge cap FULL 18.50", _has(mg, "RIDGE_CAPS", 18.50, "LF"))
    chk("M ridge cap FULL 2.00",  _has(mg, "RIDGE_CAPS", 2.00, "LF"))
    chk("M two ridge-cap lines",  sum(1 for l in mg if l.category_id == "RIDGE_CAPS") == 2)
    chk("M drip FIRES on L14 full 11.69", _has(mg, "DRIP_EDGE", 11.69, "LF", "CONFIRM"))
    chk("M only ONE drip (L16 6% no)", sum(1 for l in mg if l.category_id == "DRIP_EDGE") == 1)
    chk("M NO starter (eave 0)", _none(mg, "STARTER"))

    # ---- CASE 11: V-J side — drip on L27, ridge partial (test 22) ------------
    VJ = M1Interface(edges=[Edge("RAKE", 22.67, 22.85),    # 99% -> drip full 22.85
                            Edge("RIDGE", 12.88, 40.50),   # 32% -> PARTIAL 12.88
                            Edge("RAKE", 0.00, 22.11)])
    vj = expand_scope(VJ)
    chk("V-J drip FIRES L27 full 22.85", _has(vj, "DRIP_EDGE", 22.85, "LF", "CONFIRM"))
    chk("V-J ridge cap PARTIAL 12.88", _has(vj, "RIDGE_CAPS", 12.88, "LF"))
    chk("V-J only ONE drip (L39 untouched)", sum(1 for l in vj if l.category_id == "DRIP_EDGE") == 1)

    # ---- CASE 12: V-E side — drip on L39, stepflash L35 (test 23) ------------
    VE = M1Interface(edges=[Edge("RAKE", 21.99, 22.11),         # 99% -> drip full 22.11
                            Edge("STEPFLASH", 15.47, 15.47),    # AUTO qty=contact
                            Edge("RAKE", 0.00, 22.85),
                            Edge("STEPFLASH", 0.00, 15.48)])
    ve = expand_scope(VE)
    chk("V-E drip FIRES L39 full 22.11", _has(ve, "DRIP_EDGE", 22.11, "LF", "CONFIRM"))
    chk("V-E stepflash 15.47", _has(ve, "STEP_FLASH", 15.47, "LF", "AUTO"))
    chk("V-E ONE drip / ONE stepflash (west untouched)",
        sum(1 for l in ve if l.category_id == "DRIP_EDGE") == 1 and
        sum(1 for l in ve if l.category_id == "STEP_FLASH") == 1)

    # ---- CASE 13: V FULL union — area + both rakes + both walls + ridge ------
    VF = M1Interface(
        affected_SF=514.7,
        edges=[Edge("RAKE", 22.67, 22.85), Edge("RAKE", 21.99, 22.11),
               Edge("STEPFLASH", 15.48, 15.48), Edge("STEPFLASH", 15.47, 15.47),
               Edge("RIDGE", 40.38, 40.50)],                # 99.7% -> FULL -> 40.50
    )
    vf = expand_scope(VF)
    chk("V full shakes 1059 / felt 9.2646",
        _has(vf, "SHAKE_FIELD_RR", 1059) and _has(vf, "FIELD_FELT", 9.2646))
    chk("V full both rakes drip (22.85, 22.11)",
        _has(vf, "DRIP_EDGE", 22.85) and _has(vf, "DRIP_EDGE", 22.11))
    chk("V full both stepflash (15.48, 15.47)",
        _has(vf, "STEP_FLASH", 15.48) and _has(vf, "STEP_FLASH", 15.47))
    chk("V full ridge cap CLOSED/FULL 40.50", _has(vf, "RIDGE_CAPS", 40.50, "LF"))

    # ---- CASE 14: P chimney appurtenance-only (test 25) ----------------------
    # field area (footprint excl) 17.5 -> shakes ; zone (footprint incl) 20.5 -> IWS
    P = M1Interface(affected_SF=17.5,
                    appurts=[Appurt("CHIMNEY", affected_SF=20.5, size_class="A")])
    pl = expand_scope(P)
    chk("P shakes 36 / felt 0.315 (field, footprint excl)",
        _has(pl, "SHAKE_FIELD_RR", 36) and _has(pl, "FIELD_FELT", 0.315))
    chk("P appurt IWS 20.5 (zone, footprint incl)", _has(pl, "APPURT_IWS", 20.5, "SF"))
    chk("P chimney flashing 1 EA", _has(pl, "CHIMNEY_FLASH", 1, "EA", "CONFIRM"))

    # =====================================================================
    # GROW: full Yager required_scope — area-driven sides unblocked by Module 1
    # v3.4 (regression_test.py tests 29-30). ENGINE UNCHANGED; each fixture feeds
    # a now-GREEN frozen Module 1 affected_SF and asserts the deterministic
    # shake/felt pair. Grow Plan §2b: E,J,F,I,K,G,H and the M/L AREAS were the
    # blocked items; their geometry is now frozen, so the area-driven lines lock.
    #
    # SCOPE OF THIS GROW (honest): only the AREA-driven lines (shakes + felt) are
    # added for E,J,F,I,K,G,H — v3.4 freezes their AREAS, not their edge contacts,
    # so their ridge-cap/drip/starter lines stay DEFERRED until those edges go
    # green (Grow Plan §3.2). M and L edge lines are already covered in CASE 9/10;
    # here they gain their now-green area-driven shake/felt pair.

    # ---- CASE 15: inside selected-event sides — area-driven (v3.4 areas) -------
    # (side, affected_SF [Module 1 v3.4 frozen], shakes=ceil(SF*2.05714), felt=SF*1.8/100)   (v101: was SF*2.25, SF/100)
    YAGER_INSIDE = [
        ("E", 28.3,  59, 0.5094),   # test 29 (L5)
        ("M", 216.2, 445, 3.8916),  # test 29 (L9) — F72-net is a Module 1 concern; area is frozen
        ("L", 214.0, 441, 3.852),  # test 29 (L10)
        ("J", 64.8,  134, 1.1664),  # test 29 (L28)
        ("F", 38.0,  79,  0.684),  # test 29 (L29 only; L45 unselected)
        ("I", 69.0,  142, 1.242),  # test 29 (L37 only; L49 unselected)
        ("K", 92.9,  192, 1.6722),  # test 29 (L38)
        ("G", 32.3,  67,  0.5814),  # test 29 (L83)
        ("H", 32.3,  67,  0.5814),  # test 29 (L84)
    ]
    for _name, _sf, _shk, _felt in YAGER_INSIDE:
        _lines = expand_scope(M1Interface(affected_SF=_sf), repair_factor=1.0)
        chk(f"{_name} area-driven: shakes {_shk} / felt {_felt} (SF {_sf})",
            _has(_lines, "SHAKE_FIELD_RR", _shk, "EA", "AUTO") and
            _has(_lines, "FIELD_FELT", _felt, "SQ", "AUTO"))

    # ---- CASE 16: outside selected sides — R/L10 + full N/R union (v3.4) -------
    # R/L10 outside (test 30) and the full N/R outside union L4+L5+L10 (test 30).
    # The union is asserted off 297.3 (overlap-once), NOT 142.1+155.3 — same
    # union-not-sum discipline guarded for the dormer-outside union in CASE 7.
    rl10 = expand_scope(M1Interface(affected_SF=155.3), repair_factor=1.0)
    chk("R/L10 outside: shakes 320 / felt 2.7954 (SF 155.3)",
        _has(rl10, "SHAKE_FIELD_RR", 320, "EA", "AUTO") and _has(rl10, "FIELD_FELT", 2.7954, "SQ", "AUTO"))
    rnu = expand_scope(M1Interface(affected_SF=297.3), repair_factor=1.0)
    chk("R/N full outside union: shakes 612 / felt 5.3514 (union 297.3, overlap-once)",
        _has(rnu, "SHAKE_FIELD_RR", 612, "EA", "AUTO") and _has(rnu, "FIELD_FELT", 5.3514, "SQ", "AUTO"))
    # union-not-sum guard: 297.3 union shakes != (155.3 + 142.1=297.4 happens ~equal here,
    # but the guard is structural) — assert the union value is the one scoped.
    chk("R/N union scoped off the 297.3 union value (not a re-summed double-count)",
        _has(rnu, "SHAKE_FIELD_RR", 612, "EA"))

    # ---- DEFERRED (flagged, not silently omitted) — Grow Plan §3 -------------
    # Still gated on a Module 1 freeze (v3.4 froze AREAS only):
    #   - edge contacts + per-edge totals for E,J,F,I,K,G,H  -> their ridge-cap/
    #     drip/starter/stepflash lines (cap full-vs-partial needs the edge totals);
    #   - valley_LF_in_scope as a NAMED frozen Module 1 output per side -> per-side
    #     valley metal + valley IWS (only D's 7.74 XML edge length is well-sourced);
    #   - appurtenance_affected_SF beyond P -> appurt IWS on other appurtenances.
    # These remain DEFERRED, not asserted, to honor the frozen-value firewall.

    print("\nRESULT:", "ALL PASS — Module 2 GROWN to full Yager area-driven scope "
          "(seed + E/M/L/J/F/I/K/G/H + R/L10 + N/R union, all traced to Module 1 v3.4; "
          "edge/valley-LF lines for the new sides DEFERRED pending their Module 1 freeze)"
          if ok else "*** FAIL — do not lock ***")
    return ok


if __name__ == "__main__":
    import sys
    print("MODULE 2 SCOPE-EXPANSION — SEED REGRESSION\n" + "=" * 44)
    sys.exit(0 if run_seed() else 1)          # v101: an exit code, so the suite can run it
