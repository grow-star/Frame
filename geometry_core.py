#!/usr/bin/env python3
# Extracted production geometry primitives from regression_test.py.
# CHANGELOG 2026-07-01: stair_edges inner-edge first-row guard included
# (prev_i is None -> ie[n]=vx(ye)), matching the v3.4 regression source.
# CHANGELOG 2026-07-03: unified centerline-extent stair seed for flat valleys; anchor unchanged 3691.

import re
import hashlib as _hashlib                     # FRAME ARC-06a: the profile fingerprint (F-1/F-2)
import json as _json
import numbers as _numbers
from collections.abc import Mapping as _Mapping
from math import degrees, atan2, hypot        # FRAME v106.6d: hypot, for shared_edge_overlap_ft
import sys as _sys   # FRAME WS03d (D3): a valley package's exact-band declaration
import math as _math   # FRAME WS03e (D7b): fsum for the bias-free exact integrals
import numpy as np
from matplotlib.path import Path
from appurtenance_types import BASE_FLASHED as _BASE_FLASHED           # FRAME v106.6g
from appurtenance_types import is_base_flashed as _is_base_flashed      # FRAME v106.6g: the
from appurtenance_types import standard_base_in as _standard_base_in   # TYPE decides, not the size
from appurtenance_types import resolve_type as _resolve_type           # by LABEL or by CATEGORY
from appurtenance_types import declared_categories as _declared_categories
from facet_basis import facet_frame_axes   # FRAME v105.1: THE ONE fall-line basis

# FRAME v95 / step 3b: the shake profile (constants, EXP/STEP, resolve_shake_measurements, _profile_units,
# the tie-in extent, stair_edges) lives in roof_systems/wood_shake/wood_shake_geometry.py. Core never imports
# a package: affected_area() looks the package up in core's registry by the profile's system_id.
from roof_systems import (system_for_profile, FacetGrid, PROPAGATE_TO_RIDGE, BOUNDED, SHADOW_RULES,
                          get as _rs_get, appurtenance_clearance_in as _appurtenance_clearance_in)

CLEAR_BAND_FT  = 2.0
BAND=CLEAR_BAND_FT

# FRAME v106.6c: `APPURT_CLEAR_IN = 21.0` AND ITS DERIVED `CLR` ARE GONE FROM CORE.
# The 21 in was wood shake's: it is how far the interlocking courses must be lifted to reach the flashing. It
# sat here, applied to every roof system alike, so a membrane could not decline it — and a membrane has no
# courses to lift, it is cut where it is cut (Joseph, 2026-11-05: "The cutback is the disturbance"). The number
# is now DECLARED by each package through `register(appurtenance_clearance_in=...)` and reaches this module the
# same way a VALLEY strategy does: looked up, never assumed.
#
# WHY IT HID FOR TWO ROOF SYSTEMS. The shared-core purity gate scans core for material WORDS — "shake",
# "exposure", "course". A bare `21.0` carries none, so the gate was structurally unable to see the single most
# load-bearing coursed assumption in core geometry. The gate catches NAMED coursed assumptions, not numeric
# ones, and nothing in this build changes that: the lesson belongs in the ledger, not in a scan.

from appurtenance_types import base_size_suggests_mislabel as _base_size_suggests_mislabel   # FRAME WS03 (WS-K-05)


def point_flashing_base_ft(app, nominal_first=False):
    """FRAME WS02 (Director v2.384 WS-K-02): the ONE rule for a base-flashed (point) zone's flashing base, per axis, in feet.
    None when the zone carries no standard base (an untyped hand marker). Extracted verbatim from appurt_rect, which calls it,
    so the disturbance zone, a membrane's cut-back and the package's point IWS read one copy.

    FRAME WS03a (Director v2.393, WS03a A — PACKAGE ISOLATION). The rule is the OWNING PACKAGE's, chosen by `nominal_first`,
    which only appurtenance_cutback_rect / the assembly set, from the owning package's own declaration
    (declares_nominal_point_base):
      * nominal_first=False (the default; every package that declares nothing — MODBIT): EXACTLY the WS02 rule, the LARGER
        of the type's standard base and what the item measures, per axis (Joseph, 2026-11-07) — so a membrane's carved
        cut-back stays the rectangle modbit_scope_expansion._cutback_SF prices;
      * nominal_first=True (Wood Shake, Owner rule WS-K-05): a measured opening is the SOURCE extent, not a verified flange,
        so the type's common nominal base is used; only an item the SHARED review calls clearly incompatible
        (appurtenance_types.base_size_suggests_mislabel — the 2.0x test, unchanged) keeps its measured extent, and only as
        a PROVISIONAL basis: every line that depends on it asks for review (module2_scope_expansion), and a generic
        confirmation of that review does NOT make the opening a verified flange — the lines stay CONFIRM. No ordinary path
        records a separately verified actual flange for a same-type item (WS03a HOLD); a different, larger TYPE the user
        selects (e.g. the 6 in jack) is a classification, not a verified flange of the original type."""
    if not hasattr(app, "get"):
        return None
    _base_ft = app.get('standard_base_in')
    if _base_ft is None:
        return None
    _std = float(_base_ft) / 12.0
    _w, _h = float(app.get('w') or 0.0), float(app.get('h') or 0.0)
    if nominal_first and _base_size_suggests_mislabel(float(_base_ft), _w, _h) is None:
        return (_std, _std)
    return (max(_std, _w), max(_std, _h))


def declares_nominal_point_base(system_id):
    """FRAME WS03a (A): does the package registered as `system_id` DECLARE the WS-K-05 nominal-first point base? Read from the
    package module that registered the system's own expand_scope (the registry entry, unchanged — the same convention as the
    D7 share): no registry field, no package name in core. Anything undeclared, unregistered or unresolved -> False, i.e. the
    WS02 rule."""
    import sys as _sys
    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "POINT_FLASHING_BASE_RULE", None) == "NOMINAL_UNLESS_INCOMPATIBLE"

def appurt_rect(app, clearance_in, nominal_first=False):
    """v3.2: appurtenance disturbance footprint, by TYPE (never size threshold).
    app REQUIRES 'kind': 'point' or 'dimensioned'.
      POINT (every BASE_FLASHED type: pipe jack, box vent, turbine, power vent, vent cap): the type's
        STANDARD FLASHING BASE plus clearance_in each side, taken from app['standard_base_in'] where the
        router put it (v106.6g). A point zone with no standard base falls back to a bare clearance_in
        square, which is now only the untyped hand-placed case; no dims either way.
      DIMENSIONED (chimney, skylight, other/custom): footprint + clearance_in EACH side;
        requires positive w AND h.
    A dimensioned type with missing/zero dims is an ERROR, never a silent
    fallback to a point — the dropdown type is authoritative (Formula Spec §9).
    Returns rectangle polygon in facet frame (feet)."""
    # FRAME v106.6c: clearance_in is REQUIRED and comes from the package that owns the facet. Core keeps the
    # rectangle's SHAPE (geometry) and holds none of its SIZE (material). No default: a wrong clearance is a
    # silently wrong scope, which is the defect this signature exists to prevent.
    if not (isinstance(clearance_in, (int, float)) and not isinstance(clearance_in, bool) and clearance_in > 0):
        raise ValueError(f"appurt_rect needs the owning package's appurtenance clearance, in inches; got "
                         f"{clearance_in!r}. Core holds no clearance of its own (FRAME v106.6c).")
    CLR = float(clearance_in) / 12.0
    cx,cy=app['cx'],app['cy']; kind=app.get('kind')
    if kind=='point':
        # FRAME v106.6g: base-flashed - the type's standard flashing base plus the package's allowance on
        # EACH side. Joseph, 2026-11-06: "For a typical box vent or pipe jack, you would need roughly a
        # 21in x 21in square that gives enough room to place the 12in x 12in vent and place a strip of IWS
        # around the flashing." A 12in base at 6in per side is a 24in square - ROOMIER than the 21in he
        # described, not equal to it, and that is the authorized figure: asked for the rule rather than the
        # example, he set the allowance itself ("A 5in to 6in area for IWS to be placed around the flashing on
        # its common flashing base size would be fine"). Do not cut the allowance to 4.5in to make the
        # arithmetic land on 21in; the allowance is the ruling and 21in was the illustration.
        #
        # The pre-v106.6g form, a bare clearance square with no base in it, is kept for a zone that carries
        # no standard base. That is not a fallback for a base-flashed type - the router always stamps one -
        # it is what a hand-placed marker with no type still gets, and it is what every construction written
        # before this build gets, which is why no frozen figure in the suite moves on it.
        #
        # TRUTHFUL TO THE XML (Joseph, 2026-11-07). The base is the LARGER of the type's standard base and
        # what the item actually measures, PER AXIS. His two requirements come apart exactly at a mislabel:
        #   "My meaning for an XML pipe jack being the same disturbance as a user defined pipe jack is so I
        #    don't have 1 at 34 each and 1 at 7. That looks odd and wrong. But, I can't have the program just
        #    accept a label from a user when it is obviously not even close (e.g. labeling a chimney a pipe
        #    jack and only giving it a pipe jack disturbance. That's not being truthful to the XML)."
        # Taking the larger satisfies both. Two genuine pipe jacks both measure about their standard base, so
        # they bill alike - the consistency he asked for. A 33in hole labelled a pipe jack bills for a 33in
        # hole - the truthfulness he asked for. An earlier draft read his first requirement as "never consult
        # the polygon" and so billed that hole as a 10in jack, which is the under-scope he rejected.
        #
        # THIS IS NOT v103's SIZE TEST RETURNING. v103 inferred the FLASHING METHOD from size: over 21in a
        # vent became a curb and took the 21in curb allowance, a 7x jump in disturbance across a threshold.
        # Formula Spec v3.4 section 9 forbids exactly that, and it is what made Yager's F73 - a nominal 6in
        # vent measuring 6.0022 x 5.9975in - route as a curb for want of two thousandths of an inch. Here the
        # METHOD still comes from the type and only the EXTENT follows the measurement, which is what a
        # measurement is for. max() is continuous, so there is no threshold and no cliff: F73 takes
        # max(10, 6.0022) = its 10in standard base and nothing happens at any boundary.
        #
        # A zone sized from the measurement rather than the declaration is a probable MISLABEL, and the user
        # has to be told. The number is already truthful without the telling, which is why the two ship
        # separately: v106.6h carries the CONFIRM gate and the citation naming both figures. See the prompt's
        # section 8 - and note the figure is right whether or not anyone reads that warning.
        _base = point_flashing_base_ft(app, nominal_first)   # FRAME WS03a (A): the owning package's rule
        if _base is None:
            hx = hy = CLR / 2.0
        else:
            hx = _base[0] / 2.0 + CLR
            hy = _base[1] / 2.0 + CLR
    elif kind=='dimensioned':
        w=app.get('w',0.0); h=app.get('h',0.0)
        if not (w>0 and h>0):
            raise ValueError(f"dimensioned appurtenance requires positive w and h; "
                             f"got w={w}, h={h} (type must not silently become a point)")
        hx=w/2.0+CLR; hy=h/2.0+CLR
    else:
        raise ValueError(f"appurtenance 'kind' must be 'point' or 'dimensioned'; got {kind!r}")
    return [(cx-hx,cy-hy),(cx+hx,cy-hy),(cx+hx,cy+hy),(cx-hx,cy+hy)]

def appurtenance_cutback_clearance_in(app, system_id):
    """FRAME MB-01b R4a r1 — the allowance, in inches, that `system_id` declares for THIS zone: the base-flashed
    allowance for a zone that carries its type's standard flashing base (the router stamps one on every base-flashed
    type), the curb allowance for everything else. Extracted VERBATIM from affected_area (FRAME v106.6g, "the allowance
    is picked per zone by its flashing method"), which now calls it, so there is one copy of the rule."""
    if hasattr(app, "get") and app.get("standard_base_in") is not None:
        return _appurtenance_clearance_in(system_id, _BASE_FLASHED)
    return _appurtenance_clearance_in(system_id)


def appurtenance_cutback_allowance_ft(system_id):
    """FRAME MB-01b R4a r1 — `system_id`'s declared curb allowance, in FEET: the distance a cut-back extends past an item
    on each side. Used only to bound an estimator-confirmed combined repair patch (Director ruling D-5: within the facet
    plus one cut-back allowance), so the bound and the rectangle come from the same declaration and the same module."""
    return float(_appurtenance_clearance_in(system_id)) / 12.0


def appurtenance_cutback_rect(app, system_id):
    """FRAME MB-01b R4a r1 — THE cut-back rectangle of one routed appurtenance zone on a facet of `system_id`, in that
    facet's own frame: appurt_rect with the allowance appurtenance_cutback_clearance_in picks. It is the rectangle the
    carve rasterises (affected_area) and, on a membrane, the rectangle the package's repair patch is priced from
    (modbit_scope_expansion._cutback_SF documents the identity), so an overlap found between two of these is an overlap of
    the two repair patches. Pure: it reads only the registry's declared allowances."""
    return appurt_rect(app, appurtenance_cutback_clearance_in(app, system_id),
                       declares_nominal_point_base(system_id))   # FRAME WS03a (A): the owning package's base rule


# FRAME v102: APPURTENANCE ROUTING — the TYPE decides the disturbance zone, never the measurement.
# appurt_rect (above) has always said so; nothing upstream ever asked the type. An XML penetration arrives from
# the parser as kind "dimensioned" (its polygon is a measurement), so a pipe jack / box vent / turbine scoped at
# footprint + 21" per side: 5-7x the point zone of the day. These two tables are the routing rule, and the one
# place it lives in Python.
#   * label -> category mirrors module2_scope_expansion's type switch exactly (the category each label's
#     material line bills); any other label (OTHER, or anything unknown) takes its other_category, as there.
#     appurtenance_routing_regression asserts the mirror against expand_scope itself.
#   * v106.6g: which labels are POINT labels is no longer stated here. It is the TYPE table's BASE_FLASHED
#     set, read below through _is_base_flashed. The LABELS must still equal page 2's
#     POINT_APPURTENANCE_TYPES (page2.html) — asserted by the same regression, until page 2 reads this table.
# The flashing method only ever forces POINT. Everything else keeps the geometry as declared or measured (OTHER keeps
# the dimensions the user typed; a dimensioned type with no dims still raises in appurt_rect).
APPURT_LABEL_CATEGORY = {
    "CHIMNEY": "CHIMNEY_FLASH", "SKYLIGHT": "SKYLIGHT_FLASH", "PIPE": "PIPE_JACK_FLASH",
    "TURTLE": "BOX_VENT", "TURBINE": "TURBINE_VENT", "POWER_VENT": "POWER_VENT",
    # FRAME AP-04a: the roof exhaust cap is a first-class LABEL now (appurtenance_types.APPURTENANCE_TYPES), so it
    # is mirrored here like every other label; POINT_APPURTENANCE_TYPES below picks it up from the type table.
    "VENT_CAP": "VENT_CAP",
    # FRAME AP-04b r1: the 6in / 8in nominal pipe jacks (16in / 18in standard bases) bill the generic jack's category.
    "PIPE_6": "PIPE_JACK_FLASH", "PIPE_8": "PIPE_JACK_FLASH",
}
# FRAME v106.6g: derived from the TYPE table, which is the one place that knows how an item is flashed.
# POINT_APPURTENANCE_TYPES used to be derived from POINT_APPURTENANCE_CATEGORIES, so "which types are point
# types" had two sources that happened to agree - and they agree in VALUE to this day, which is why no value
# check can tell the two derivations apart. QA's G9 mutant reverted this line to the category set and the
# ENTIRE suite stayed green. So the dependency is INVERTED instead: the categories are now derived FROM the
# labels, below, and reverting this line to read the category set is a NameError at import rather than a
# silent regression. The duplicate authority is not asserted away, it is unexpressible.
POINT_APPURTENANCE_TYPES = tuple(lab for lab in APPURT_LABEL_CATEGORY if _is_base_flashed(lab))
# Derived from the TYPE TABLE across BOTH its keys, which matters: a category can be a point without having
# a dropdown label of its own. VENT_CAP is exactly that, and it is why this set is not derived from the four
# labels above.
#   The hand-written set this replaces held those same FIVE members, and it was RIGHT. v106.6g's first draft
# called the fifth one dead - "no label resolves to VENT_CAP, so it routes nothing" - and dropped it. The
# label part was true and the conclusion was false: page 2 offers VENT_CAP as a CATEGORY under "other" on all
# three surfaces, so it routed, as a point, and the draft sent it curb-flashed at about 19 SF instead of
# about 3 on shake. Deriving the set properly reproduces the original five member for member, which is the
# cleanest evidence that the old hand-written value was correct and the draft's reasoning was not.
POINT_APPURTENANCE_CATEGORIES = frozenset(
    c for c in _declared_categories() if _is_base_flashed(category=c))

def appurtenance_category(kind_label, other_category=None):
    """The category an appurtenance resolves to: its label's, else (OTHER / unknown) its other_category."""
    lab = str(kind_label or "").strip().upper()
    if lab in APPURT_LABEL_CATEGORY:
        return APPURT_LABEL_CATEGORY[lab]
    return str(other_category).strip() if other_category not in (None, "") else None

def face_plan_points(geom, face_id):
    """Every distinct plan point of a face, in the roof's shared frame (FRAME v106.6d)."""
    ids = []
    for lid in geom.faces[face_id].line_ids:
        ids += list(geom.lines[lid].path)
    return [geom.points[p] for p in dict.fromkeys(ids)]


def shared_edge_overlap_ft(geom, host_a, host_b, pen_a, pen_b) -> float:
    """How much of two markers' footprints face each other ACROSS the edge their host facets share.

    FRAME v106.6d. EagleView splits one physical chimney that crosses a ridge into one ROOFPENETRATION
    marker per facet. Each marker is a closed rectangle on its own plane, so each contributes a FOURTH SIDE
    LYING ON THE RIDGE — and that side is not a chase wall. It is the cut line where EagleView divided one
    object. Two markers, two phantom walls.

    Measured on Yager, F68 (2.50 x 2.00) and F67 (2.50 x 4.50) across ridge L56: the two perimeters sum to
    23.0036 LF, the chase's real perimeter along the roof is 18.0030, and the difference is 5.0006 = 2 x the
    chimney's 2.50 ft width along the ridge. That difference is the OVER-BILL, and it is what the caller has
    to remove.

    This function does NOT return that width. It returns the OVERLAP of the two footprints projected onto the
    shared edge's direction — on Yager 2.4554, against either marker's 2.5003 — so the correction it funds
    is 4.9108 and the billed perimeter lands at 18.0929, about 1.16 in above the chase's real perimeter.
    FRAME v106.6e: an earlier version of this docstring said in one paragraph that the width is returned and
    in the next that it is not. The width was never returned; the first claim was wrong (QA error 77's family
    again — a comment asserting what the code beside it disproves). The two numbers are a width and an
    overlap, they differ, and which one is returned decides whether the correction lands on the true
    perimeter or an inch above it.

    The overlap is the right one of the two, for two reasons. A chimney may cross the ridge at an angle or only clip it, and then
    the shared cut is shorter than either side. And where the two markers disagree slightly — on Yager they
    differ by 0.045 ft of survey noise — the overlap is the SMALLER figure, so the correction UNDER-corrects
    by about an inch rather than over-correcting. That direction is deliberate and is this project's standing
    one: an over-bill is visible on the estimate and correctable, an under-bill is not.

    0.0 — never an error — when there is nothing to correct: the same facet twice, the same marker twice, no
    shared edge, or footprints that do not face each other across the edge they could have shared. Each of
    those is a guard QA's first draft lacked, and the same-facet case returned 3.16 ft before they existed —
    a correction invented out of nothing."""
    if host_a == host_b or pen_a == pen_b:
        return 0.0
    try:
        pts_a, pts_b = face_plan_points(geom, pen_a), face_plan_points(geom, pen_b)
    except (KeyError, AttributeError):
        return 0.0
    return shared_edge_overlap_points_ft(geom, host_a, host_b, pts_a, pts_b)


def shared_edge_overlap_points_ft(geom, host_a, host_b, pts_a, pts_b) -> float:
    """The ONE measurement behind shared_edge_overlap_ft, taking each marker's footprint as plan points.

    FRAME AP-01b r2 (G1b): a hand-placed marker has no ROOFPENETRATION face to read points from — its footprint is
    the user's dimensioned rectangle, lifted to the roof's shared frame by the caller. So the overlap is measured
    HERE, from points, and shared_edge_overlap_ft reads an XML marker's points and calls this. An XML pair goes
    through exactly the arithmetic it always did (same shared-line set, same order, same projection); a pair with
    a hand-placed member goes through the same arithmetic instead of a second copy that could drift.

    0.0 for the same facet twice, no shared facet edge, or no footprint on either side."""
    if host_a == host_b:
        return 0.0
    try:
        shared = set(geom.faces[host_a].line_ids) & set(geom.faces[host_b].line_ids)
    except (KeyError, AttributeError):
        return 0.0
    if not shared:
        return 0.0
    if not pts_a or not pts_b:
        return 0.0
    best = 0.0
    for lid in sorted(shared):
        try:
            a, b = (geom.points[p] for p in geom.lines[lid].path)
        except (KeyError, ValueError, AttributeError):
            continue
        ux, uy = b[0] - a[0], b[1] - a[1]
        n = hypot(ux, uy)
        if n == 0:
            continue
        ux, uy = ux / n, uy / n
        ra = [p[0] * ux + p[1] * uy for p in pts_a]
        rb = [p[0] * ux + p[1] * uy for p in pts_b]
        ov = min(max(ra), max(rb)) - max(min(ra), min(rb))
        if ov > best:
            best = ov
    return max(best, 0.0)


def union_increment(claimed, zone, gx, gy, area=None):
    """UNION, NEVER SUM, between DISTINCT work zones on ONE host (FRAME AP-01b r2, O1).

    `claimed` is the union of the zones already counted on this host's lattice (None when nothing is yet), `zone`
    the next zone on the SAME lattice. Returns (increment, increment_SF, claimed'): the cells of `zone` not already
    claimed, their area, and the grown union. Material-neutral: it knows cells, never a covering.

    Calling it once per zone, in any order, partitions the union: the increments are disjoint and their areas sum
    to exactly the union's cell count x cell area — so the HOST total is the geometric union whatever the order,
    and only WHICH zone carries a shared cell depends on order. The lattice must be the one the zones were carved
    on; two zones on different lattices are not comparable and are refused rather than silently summed.

    `area` is the carve's own figure for `zone`. When no cell of `zone` was already claimed it is returned AS IS, so
    every appurtenance that overlaps nothing keeps the exact float it always had (cells x cell would differ from the
    carve's own product in the last bit); only a zone that really shares cells is re-measured."""
    ex = getattr(zone, "exact", None)                 # FRAME WS03d (D3): the zone's exact geometry, when it carries one
    z = np.asarray(zone, dtype=bool)
    gx = np.asarray(gx, dtype=float)
    gy = np.asarray(gy, dtype=float)
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0])) if len(gx) > 1 and len(gy) > 1 else 0.0
    own = float(z.sum()) * cell if area is None else float(area)
    if claimed is None:
        return z, own, (z.copy(), gx, gy, [ex] if ex is not None else None)
    c_mask, c_gx, c_gy = claimed[:3]
    c_ex = claimed[3] if len(claimed) > 3 else None
    if c_mask.shape != z.shape or not (np.array_equal(c_gx, gx) and np.array_equal(c_gy, gy)):
        raise ValueError("union_increment: two zones on one host were carved on different lattices "
                         f"({c_mask.shape} vs {z.shape}); refusing to sum them")
    inc = z & ~c_mask
    n_inc = int(inc.sum())
    if ex is not None and c_ex is not None:
        # FRAME WS03d (Director v2.406 D3): the increment is the EXACT union growth — area(claimed + zone) less area(claimed)
        # on the governed geometry, not a count of cells; a zone that shares nothing keeps its own figure as is.
        # FRAME WS03f (Director v2.410 IQA5-B1): on a repaired host `ex` is the appurtenance's EXACT RETAINED SET (kept
        # components only, possibly empty), so the increment is area(K minus H) with H the union of the earlier retained sets,
        # with NO second one-shake test; the display masks above never decide ownership or billing.
        # FRAME WS03g (Director v2.412 IQA6-R1): the growth is integrated DIRECTLY as area(zone outside the claimed union)
        # (exact_growth_area), not as the difference of two separately integrated unions, whose last digits differ: a zone
        # wholly inside the earlier claims grows by exactly 0.0; a genuine unique part, however narrow, bills its measured area.
        growth = exact_growth_area(c_ex, ex)
        shared = own - growth
        inc_area = own if shared <= 1e-9 else growth
        return inc, inc_area, (c_mask | z, gx, gy, c_ex + [ex])
    inc_area = own if n_inc == int(z.sum()) else float(n_inc) * cell
    return inc, inc_area, (c_mask | z, gx, gy, None)


def appurtenance_base_fits_point_zone(app_geom, clearance_in):
    """FRAME v103 (Joseph, 2026-10-30): does the measured base fit inside the clearance square in BOTH axes?
    Per axis, never by area — a 6in x 30in base sticks out of a 21in square. No measured base (a hand-placed
    marker) fits.

    FRAME v106.6c: the square is the OWNING PACKAGE's clearance, not core's old 21 in, so the question is
    asked in the same units the carve will use.

    RETIRED IN v106.6g, AND IT ROUTES NOTHING. Nothing in production calls this. It is kept, with its
    arithmetic still asserted, because a capability with no caller is a smaller change than deleting a public
    function, and appurtenance_routing_regression pins it as exactly that — so the day a build wires
    size-based routing back in, a check says so. Do NOT read the paragraph above as a live constraint: the
    threshold and the carve no longer have to be one number, because there is no threshold. Formula Spec v3.4
    section 9 always forbade inferring point vs. dimensioned from size, and this function was the inference.
    What killed it was Yager's F73 — a nominal 6in vent measuring 6.0022 x 5.9975in — missing a 6in square by
    two thousandths of an inch and routing as a curb on a membrane facet."""
    lim = float(clearance_in) / 12.0
    w = float(app_geom.get("w") or 0.0); h = float(app_geom.get("h") or 0.0)
    return w <= lim and h <= lim

def appurtenance_zone_geometry(app_geom, kind_label, other_category=None):
    """Route an appurtenance's geometry to its disturbance zone BY TYPE, and by nothing else. A BASE_FLASHED
    type -> kind "point", carrying that type's standard flashing base; a CURB_FLASHED type, and any type this
    table does not declare, -> app_geom unchanged, to be measured.

    FRAME v106.6g: there is NO clearance parameter. It was the third positional parameter through v106.6c and
    v106.6f, because routing then needed to compare a measured base against the package's square. Routing no
    longer asks how big anything is, so the parameter is gone rather than ignored: sizing happens at the ONE
    site that sizes a zone, and threading a clearance back in here is a TypeError, not a quiet regression.

    SUPERSEDED, and recorded so that nobody restores it: FRAME v103 ruled a step at the 21in boundary — over
    21in it is not a vent flashing but a curb, so a 21in base scoped 7 EA and a 22in base the ring, and that
    step was "RULED, not an artefact: do not floor, taper or blend it." Formula Spec v3.4 section 9 had always
    said the opposite ("the disturbance footprint is set by the appurtenance TYPE, never by a size
    threshold... The program must NOT infer point vs. dimensioned from size"), and the step is what made
    Yager's F73 — a nominal 6in vent measuring 6.0022 x 5.9975in — route as a curb on a membrane facet. The
    spec wins. The step does not exist: a base-flashed type is a point at any measured size, and
    appurtenance_routing_regression sweeps 6in to 48in to assert the disturbance never moves.

    The routed geometry KEEPS any measured w/h. appurt_rect ignores them for a point, so they no longer size the
    ZONE — but module1_m2interface._surface_appurts reads exactly those keys for Appurt.affected_SF, which drives
    APPURT_IWS. Joseph (v102 Q2): IWS follows the measured footprint. Keeping the keys is the separation: the zone
    is the type's, the IWS is the measurement's, and module1_m2interface stays byte-identical."""
    if app_geom is None or not hasattr(app_geom, "keys"):
        return app_geom
    # FRAME v106.6g: routed by the TYPE's flashing method and by nothing else. Formula Spec v3.4 section 9:
    # "the disturbance footprint is set by the appurtenance TYPE, never by a size threshold... The program
    # must NOT infer point vs. dimensioned from size." The measured base is no longer consulted, so an item
    # of a type behaves identically whether EagleView measured it or a user placed it - Joseph's requirement,
    # 2026-11-06. A curb-flashed or unknown type keeps its measured geometry, unchanged.
    # C-2: a row may say OTHER and name its real thing as a CATEGORY (a user picking "other" and then "pipe
    # jack flashing"). Both names are keys into the shared type table, so ONE resolver takes both and the
    # table decides. Two drafts got this wrong and both were caught by a reader, not by a gate:
    #   * the first read kind_label alone, and billed a declared pipe jack as a curb;
    #   * the second resolved a category by SCANNING THE LABEL TABLE for a matching one, which works only for
    #     categories that happen to have a label. VENT_CAP has none — page 2 offers it under "other" and
    #     always has — so it fell through to unknown, went curb-flashed, and billed about 19 SF instead of
    #     about 3 on shake. That is the 4-7x overbill Joseph refused on 2026-11-06, reintroduced by the build
    #     meant to prevent it. A category is now LOOKED UP, never inferred from the labels.
    _t = _resolve_type(kind_label, other_category)
    if _t is None or _t.flashing_method != _BASE_FLASHED:
        return app_geom
    base_in = _t.standard_base_in
    if base_in is None:
        return app_geom
    routed = dict(app_geom)
    routed["kind"] = "point"
    # The type's own base travels with the zone so that the ONE site which sizes it can, without having to
    # know the type. Core still holds no material number: this came from the shared type table, and the
    # allowance it gets added to comes from the package.
    routed["standard_base_in"] = float(base_in)
    return routed

def appurtenance_zone_holes(app_geom, holes, system_id=None):
    """FRAME v103: the holes carved from an appurtenance's OWN disturbance zone. A point zone is not carved by the
    hole it sits in — a vent flange sits ON shakes, which come off to install the flashing, so nothing beneath it is
    subtracted (Joseph). Its own hole is the one containing its centre: the detected penetration's polygon, a
    hand-dimensioned footprint centred on the marker, or the detected polygon a hand marker was placed on. Every
    other hole keeps carving; a dimensioned zone (chimney, skylight, curb) keeps carving its own, because it IS a
    hole in the deck and only the ring around it is scope."""
    holes = list(holes)
    # FRAME WS03d (Director v2.406 D2; Formula Spec v3.4 §6 / §7): on a package that DECLARES its affected area net of every
    # physical opening (declares_net_of_all_openings — today wood shake), a point zone's own opening is subtracted like any
    # other: no shakes lie in the opening itself. The flange, its base and its IWS ring are a different thing and are untouched
    # (WS-K-02 ring: the package; base: point_flashing_base_ft). Every other package keeps the v103 rule below unchanged.
    # Rule conflict reported to the Owner with this change: the v103 note above ("nothing beneath it is subtracted").
    if system_id is not None and declares_net_of_all_openings(system_id):
        return holes
    if app_geom is None or not hasattr(app_geom, "get") or app_geom.get("kind") != "point":
        return holes
    c = (float(app_geom["cx"]), float(app_geom["cy"]))
    return [h for h in holes if not Path(np.asarray(h, dtype=float)[:, :2]).contains_point(c)]


def declares_net_of_all_openings(system_id):
    """FRAME WS03d (D2): does the package registered as `system_id` DECLARE its affected area net of EVERY physical opening
    (Formula Spec v3.4 §6: chimneys, vents, pipes; no size cut-off; a point zone's own opening included)? Read from the module
    that registered the system's expand_scope, the same convention as declares_nominal_point_base; no registry field, no
    package name here. Undeclared / unregistered / unresolved -> False: the dimensional holes and the v103 rule."""
    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "AFFECTED_AREA_OPENINGS", None) == "ALL_PHYSICAL_OPENINGS"

def declares_one_physical_slope(system_id):
    """FRAME WS03j (Director v2.425; Owner ruling WS-K-08): does the package registered as `system_id` DECLARE that an artificial
    HIDDEN subdivision of one continuous plane is ONE physical slope for repair and full replacement? Read like
    declares_all_source_edge_contact; undeclared -> False (members stay separate facets, exactly as before)."""
    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "PHYSICAL_SLOPE_SCOPE", None) == "ONE_PHYSICAL_SLOPE"


def merged_candidate_is_one_slope(candidate, confirmed_selection):
    """FRAME WS03j1 (Director v2.427; WS-K-08): may this merged-slope candidate host an appurtenance carve as ONE slope on this
    claim? A candidate around a real notch: yes (unchanged). A PLAIN split (one plane divided only by HIDDEN lines): only when
    every member is in scope and all carry ONE covering whose package declares one physical slope; otherwise each member stays
    its own facet, exactly as before (a plain split across two coverings, or of an undeclared covering, is never merged)."""
    params = getattr(candidate, "params", None) or {}
    if params.get("notch_polygon_point_ids"):
        return True
    from roof_systems import system_for_facet as _sff, excluded_facets as _excl
    members = [str(f) for f in params.get("member_face_ids", ())]
    sel = confirmed_selection or {}
    try:
        if len(members) < 2 or any(m in {str(x) for x in _excl(sel)} for m in members):
            return False
        systems = {str(_sff(m, sel)) for m in members}
    except Exception:
        return False
    return len(systems) == 1 and declares_one_physical_slope(next(iter(systems)))


def declares_all_source_edge_contact(system_id):
    """FRAME WS03h (Director v2.419; Owner rule WS-K-07): does the package registered as `system_id` DECLARE that its physical
    edge contact counts EVERY qualifying repair source (valley / notch zones AND the cut-backs around curbs and penetrations),
    once per physical run? Read like declares_net_of_all_openings; undeclared -> False (contact from valley zones only, as before)."""
    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "REPAIR_EDGE_CONTACT", None) == "ALL_QUALIFYING_SOURCES"


def exact_edge_contact_intervals(zone, A, B, holes=None):
    """FRAME WS03h (Director v2.419): the CONTACTED PORTIONS of the edge A->B by an exact zone (ExactZone or ExactRetained) on the
    same facet frame, as sorted, merged (d0, d1) distances (ft) from A. An edge point is contacted when the zone covers the
    shakes on the facet's side of it: the zone's column holds the point offset inward by the frame's declared coincidence
    tolerance (exact_coincidence_tol_ft). Computed EXACTLY on the zone's arrangement — in each slab every zone interval end is
    one straight segment, so each contacted piece is solved linearly, with no sampling or bisection: a run's exact share (19 of
    20 ft) is 19.0. A contacted piece no longer than 16 tolerances is a point contact (tangency), not a run.
    FRAME WS03i (Director v2.421): the run's MATERIAL side is read from the governing clipped geometry — inside the zone's facet
    ring and outside every notch / void polygon (`holes`; default the zone's own notches) — not from the outer ring alone, which
    called both sides of a notch wall interior. A run with material on both sides (an interior separator) or on neither has no
    single material side and is contacted nowhere."""
    A = (float(A[0]), float(A[1])); B = (float(B[0]), float(B[1]))
    L = _math.hypot(B[0] - A[0], B[1] - A[1])
    if L <= 0:
        return []
    tau = exact_coincidence_tol_ft(zone.facet)
    dx, dy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
    nrm = (-dy, dx)
    mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
    _ring = Path(zone.facet)
    _voids = [Path(h) for h in ((getattr(zone, "nots", None) or []) if holes is None else holes) if len(h) >= 3]
    def _material(q):
        return _ring.contains_point(q) and not any(v.contains_point(q) for v in _voids)
    _m_pos = _material((mid[0] + nrm[0] * 1e-3, mid[1] + nrm[1] * 1e-3))
    _m_neg = _material((mid[0] - nrm[0] * 1e-3, mid[1] - nrm[1] * 1e-3))
    if _m_pos == _m_neg:
        return []
    if not _m_pos:
        nrm = (-nrm[0], -nrm[1])
    out = []
    if abs(B[0] - A[0]) <= tau:                                   # a vertical edge in the frame: one column just inside it
        xc = 0.5 * (A[0] + B[0]) + (tau if nrm[0] > 0 else -tau)
        lo_e, hi_e = min(A[1], B[1]), max(A[1], B[1])
        for a, b in _ex_set(zone, xc):
            a, b = max(a, lo_e), min(b, hi_e)
            if b > a:
                out.append((abs(a - A[1]), abs(b - A[1])) if B[1] >= A[1] else (abs(b - A[1]), abs(a - A[1])))
    else:
        s = tau if nrm[1] > 0 else -tau
        x0, x1 = min(A[0], B[0]), max(A[0], B[0])
        slope = (B[1] - A[1]) / (B[0] - A[0])
        ye = lambda x: A[1] + (x - A[0]) * slope + s
        xs = sorted({x0, x1} | {v for v in _ex_arrangement([zone]) if x0 < v < x1})
        per = L / abs(B[0] - A[0])
        def solve(a, b, depth=0):
            q1, q3 = a + 0.25 * (b - a), a + 0.75 * (b - a)
            I1, I3 = _ex_set(zone, q1), _ex_set(zone, q3)
            if len(I1) != len(I3) and depth < 30 and (b - a) > 1e-9:
                m = 0.5 * (a + b); solve(a, m, depth + 1); solve(m, b, depth + 1); return
            _w = q3 - q1
            for j in range(min(len(I1), len(I3))):
                (l1, h1), (l3, h3) = I1[j], I3[j]
                if not _w > 0:                                    # WS03j2 D1: a slab narrower than float spacing — its two samples
                    l3, h3, _w = l1, h1, 1.0                      # collapse to one x, so each interval end is that sample (exact)
                lo = lambda x, l1=l1, l3=l3, w=_w: l1 + (l3 - l1) * (x - q1) / w
                hi = lambda x, h1=h1, h3=h3, w=_w: h1 + (h3 - h1) * (x - q1) / w
                lo_x, hi_x = a, b
                for g in (lambda x: ye(x) - lo(x), lambda x: hi(x) - ye(x)):   # each linear: keep where >= 0
                    ga, gb = g(a), g(b)
                    if ga >= 0 and gb >= 0:
                        continue
                    if ga < 0 and gb < 0:
                        lo_x, hi_x = 1.0, 0.0; break
                    r = a + (b - a) * ga / (ga - gb)
                    if ga < 0: lo_x = max(lo_x, r)
                    else: hi_x = min(hi_x, r)
                if hi_x > lo_x:
                    out.append(((lo_x - x0) * per, (hi_x - x0) * per) if B[0] >= A[0] else ((x1 - hi_x) * per, (x1 - lo_x) * per))
        for a, b in zip(xs[:-1], xs[1:]):
            if b > a:
                solve(a, b)
    merged = []
    for a, b in sorted(out):
        if merged and a <= merged[-1][1] + tau:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if b - a > 16.0 * tau]


def contact_interval_union(interval_lists, tol=0.0):
    """FRAME WS03h (WS-K-07): one physical run's contacted portions from several sources, counted ONCE — the union of their
    (d0, d1) intervals (overlaps once, disjoint parts kept); returns (union_length_LF, merged_intervals)."""
    ivs = sorted((float(a), float(b)) for lst in interval_lists for a, b in lst if b > a)
    merged = []
    for a, b in ivs:
        if merged and a <= merged[-1][1] + tol:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return _math.fsum(b - a for a, b in merged), merged


def edge_contacts_per_edge(facet, valleys, edges, penetrations=None, notches=None, appurtenances=None, res=0.04,
                           shake_measurements=None):
    """FRAME WS03h (Director v2.419, same-type identity): edge_contacts measured PER EDGE — a list aligned with `edges`, each
    entry (contact_lf, total_lf) or None for a VALLEY edge. edge_contacts maps by edge TYPE, so a facet with two runs of one
    type got the LAST run's figures on both; this keeps each physical run's own measurement (same rule, same zone)."""
    out = []
    for A, B, et, tot in edges:
        if 'VALLEY' in str(et).upper():
            out.append(None); continue
        out.append(edge_contacts(facet, valleys, [(A, B, et, tot)], penetrations=penetrations, notches=notches,
                                 appurtenances=appurtenances, res=res, shake_measurements=shake_measurements)[et])
    return out


def _shadow_fill_column(fld, bnd):
    """Shared shadow rule: within each contiguous field segment, fill from the
    first band-hit upward to the top of that segment. Used by valley AND
    appurtenance events identically.

    REFERENCE IMPLEMENTATION (v3.8): retained verbatim as the definition of the
    rule and as the equivalence oracle for the vectorized `shadow_fill` below.
    It is no longer called per-column in the hot path (that cost 46% of runtime);
    `shadow_fill` computes the identical result for the whole grid at once."""
    out=np.zeros(len(fld),bool); i=0; N=len(fld)
    while i<N:
        if not fld[i]: i+=1; continue
        k=i
        while k<N and fld[k]: k+=1
        seg=bnd[i:k]
        if seg.any(): out[i+int(np.argmax(seg)):k]=True
        i=k
    return out

def shadow_fill(field, band):
    """VECTORIZED shadow fill (v3.8 performance). Bit-identical to applying
    `_shadow_fill_column` down every column, computed over the whole 2-D grid in
    one pass.

    The RULE IS UNCHANGED: within each contiguous True-run of `field` down a
    column, fill from that run's first band-hit row through the end of the run.
    Implementation: label each contiguous field run down a column (`segid`), take
    the minimum band-hit row within each (segment, column) via `np.minimum.at`,
    then keep the field cells at or below their segment's first hit. `big` (= n)
    is the "no hit in this segment" sentinel, so segments without a hit stay
    empty exactly as the per-column version leaves them.

    Formulation: a cell is filled iff it is field AND at least one band-hit has
    occurred at-or-above it WITHIN its own contiguous run. Let c = cumulative
    count of hits down the column. For a run beginning at row s, the number of
    hits inside the run at-or-above row r is c[r] - c_excl[s], where c_excl[s] is
    the hit count strictly above s. Because run starts move downward and c_excl is
    non-decreasing, `np.maximum.accumulate` of "c_excl at run starts, -1 elsewhere"
    propagates each run's baseline to its own rows. This uses only cumsum and
    maximum.accumulate (fast C reductions) — no `np.minimum.at`, which is an
    unbuffered scatter and was itself a major cost.

    field, band: 2-D bool arrays (rows = y, cols = x). Returns a 2-D bool array."""
    F=np.asarray(field,bool); B=np.asarray(band,bool)&F
    n,m=F.shape
    if n==0 or m==0: return np.zeros(F.shape,bool)
    prevF=np.vstack([np.zeros((1,m),bool),F[:-1,:]])
    start=F&~prevF                                     # first row of each contiguous field run
    c=np.cumsum(B,axis=0,dtype=np.int32)               # hits at-or-above, cumulative
    c_excl=c-B                                         # hits strictly above this row
    base=np.where(start,c_excl,-1).astype(np.int32)    # baseline recorded at each run start
    seg_base=np.maximum.accumulate(base,axis=0)        # each cell inherits its run's baseline
    return F&(seg_base>=0)&((c-seg_base)>0)            # a hit occurred at-or-above, within this run

# ---- v3.8 performance: per-facet grid + point-in-polygon mask cache ----------
# The meshgrid and the containment masks depend ONLY on the facet polygon, the
# penetration holes, the notch holes, `res`, and the resolved shake measurements.
# They do NOT depend on which valley is being processed, yet affected_area was
# rebuilding them on every call (79 calls on Yager). Cache them on a key that
# includes every one of those inputs, so a different facet / hole set / resolution
# / measurement profile can never hit a stale entry (and neither can another roof,
# since its polygons differ).
_GRID_CACHE = {}
_GRID_CACHE_MAX = 64          # bounded: cannot grow without limit across roofs

def _poly_key(poly):
    return tuple((float(x),float(y)) for x,y in poly)

# ---- FRAME ARC-06a (F-1 / F-2): THE PROFILE FINGERPRINT — package-neutral cache identity -------------------------
# Until ARC-06a both cache keys read prof["width_in"] and prof["exposure_in"] — wood-shake course dimensions — out of
# EVERY resolved profile (F-1: a membrane had to invent them to reach core geometry) and NOTHING ELSE from it (F-2: a
# package's own setting, e.g. a band width, did not reach the key, so a changed setting was served the stale area).
#
# THE CONTRACT. A package's resolved profile is OPAQUE to core. Core never names a setting; it fingerprints the WHOLE
# resolved profile, together with the roof system that resolved it, as data:
#   * canonical, type-tagged form: None, bool, int (incl. numpy integers), float (exact: float.hex, so 0.1 and the
#     next double apart are different; NaN refused), str, Mapping with str keys (sorted), list/tuple (ordered),
#     set/frozenset (sorted by canonical form) — recursively, any depth;
#   * the system id rides OUTSIDE the profile dict as well, so two systems can never share a key even if a package
#     forgot to label its profile;
#   * SHA-256 over the canonical JSON, prefixed by a format tag ("frame-profile-v1") so a later change of form is a
#     clean miss, never a collision with an old key.
# ANY value that cannot be canonicalised (an object, a callable, a non-str key, NaN, a numpy bool …) makes the
# profile UNFINGERPRINTABLE: the cache is BYPASSED for that call (computed, never stored, never served) — a slower
# answer is acceptable, a shared answer across unknown semantics is not.
# Type tags mean 7 and 7.0 are different keys: that can only cost a cache MISS, never return a wrong area.
class _Unfingerprintable(Exception):
    """A resolved profile holds a value core cannot canonicalise: do not cache this call."""


def _fp_canon(v):
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", v]
    if isinstance(v, _numbers.Integral):
        return ["i", int(v)]
    if isinstance(v, _numbers.Real):
        f = float(v)
        if f != f:
            raise _Unfingerprintable("NaN in a resolved profile")
        return ["f", f.hex()]
    if isinstance(v, str):
        return ["s", v]
    if isinstance(v, _Mapping):
        items = []
        for k in v:
            if not isinstance(k, str):
                raise _Unfingerprintable(f"non-string profile key {k!r}")
            items.append(k)
        return ["d", [[k, _fp_canon(v[k])] for k in sorted(items)]]
    if isinstance(v, (list, tuple)):
        return ["l", [_fp_canon(x) for x in v]]
    if isinstance(v, (set, frozenset)):
        return ["S", sorted(_json.dumps(_fp_canon(x), separators=(",", ":")) for x in v)]
    raise _Unfingerprintable(f"profile value of type {type(v).__name__}")


def profile_fingerprint(system_id, prof):
    """Deterministic, collision-resistant identity of (roof system, fully resolved profile). Raises
    _Unfingerprintable when the profile holds a value core cannot canonicalise (the callers then bypass the cache)."""
    canon = ["frame-profile-v1", str(system_id), _fp_canon(prof)]
    return _hashlib.sha256(_json.dumps(canon, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


def _grid_cache_key(facet,pens,nots,res,prof,system_id=None):
    """The grid depends on the facet, its holes and the resolution only; the profile identity is kept in the key all
    the same (FRAME v104b K9: grids of two systems are never shared), now as the package-neutral fingerprint
    (ARC-06a F-1: no course dimension is read). Raises _Unfingerprintable -> the caller computes without caching."""
    return (_poly_key(facet),
            tuple(_poly_key(h) for h in (pens or [])),
            tuple(_poly_key(h) for h in (nots or [])),
            float(res),
            profile_fingerprint(prof.get("system_id") if system_id is None else system_id, prof))

def clear_grid_cache():
    """Drop all cached grids/masks (e.g. between roofs). Purely a memory control:
    correctness never depends on this, because the key is complete."""
    _GRID_CACHE.clear()
    _CONTACT_CACHE.clear()                           # FRAME IMPFIX33

_AREA_CACHE = {}
_AREA_CACHE_MAX = 64

# FRAME IMPFIX33: edge-contact lengths already measured on an ExactZone. Key: one SHA-256 digest (_contact_cache_key). Value: one
# float. No array, name, id or record is kept, and a key that cannot be made is never stored.
_CONTACT_CACHE = {}
_CONTACT_CACHE_MAX = 1024     # bounded: cleared when full, like the two caches above

def _hashable_valleys(valleys):
    out=[]
    for vs,va,fan in valleys:
        out.append((tuple(float(v) for v in np.asarray(vs,float).ravel()),
                    tuple(float(v) for v in np.asarray(va,float).ravel()),
                    repr(fan)))
    return tuple(out)

def _hashable_apps(apps):
    return tuple(tuple(sorted((str(k),repr(v)) for k,v in a.items())) for a in (apps or []))

def _band_key(bands):
    return tuple((float(b["x0"]),float(b["x1"]),float(b["y0"]),float(b["y1"])) for b in (bands or []))

def _area_cache_key(facet,valleys,pens,nots,apps,res,prof,return_zone,bands=None,facet_system_id=None):
    """COMPLETE key: every input affected_area's result depends on. Any difference in
    facet, valleys, penetration holes, notch holes, appurtenances, resolution, the
    resolved measurements, or the ROOF SYSTEM that resolved them is a MISS, so a stale
    result can never be reused (across facets, measurement profiles, roofs, or systems).
    FRAME v104b (K9): until v104b the system id was missing, so this claim was false — two
    systems at the same width and exposure shared one entry. Dispatch made it reachable.

    FRAME v106.6c: `facet_system_id` joins the key, and it is NOT redundant with the profile's system id.
    The appurtenance clearance now comes from the FACET's declared covering while `prof` still carries the
    PREDOMINANT system's measurements, so the same facet, appurtenance and profile can be carved at 21 in
    (as wood shake) or at 6 in (as a membrane). Without this term the first of those two carves would be
    served to the second from cache — a stale area, silently. That is the same defect K9 fixed one layer up,
    and the docstring above would have gone back to being false.

    FRAME ARC-06a (F-2): the docstring above was false again in one respect — "the resolved measurements" meant two
    wood-shake dimensions only, so a package setting that changes the disturbance (a band width) was not in the key and
    a changed setting was served the stale area (independent QA: 27.3393 SF returned for band_ft=2). The profile is
    now fingerprinted WHOLE (profile_fingerprint). An unfingerprintable profile raises _Unfingerprintable, which the
    caller treats exactly like an unhashable input: compute, never cache."""
    return (_poly_key(facet),
            _hashable_valleys(valleys),
            tuple(_poly_key(h) for h in (pens or [])),
            tuple(_poly_key(h) for h in (nots or [])),
            _hashable_apps(apps),
            float(res),
            # FRAME ARC-06a (F-1/F-2): the WHOLE resolved profile and the system that resolved it, fingerprinted as
            # opaque data — every package setting reaches the key; no course dimension is required of any package.
            # (Replaces float(width_in), float(exposure_in), str(system_id); K9's system separation is inside it.)
            profile_fingerprint(prof.get("system_id"), prof),
            bool(return_zone),
            _band_key(bands),
            None if facet_system_id is None else str(facet_system_id))   # FRAME v106.6c

def clear_area_cache():
    _AREA_CACHE.clear()
    _CONTACT_CACHE.clear()                           # FRAME IMPFIX33

def _facet_grid(facet,pens,nots,res,prof):
    """Return (gx,gy,X,Y,pts,inside,field) for this facet, from cache when the
    exact same inputs were seen before."""
    try:
        key=_grid_cache_key(facet,pens,nots,res,prof)
    except (_Unfingerprintable, TypeError):
        key=None                                     # ARC-06a: cannot identify the profile -> compute, never cache
    hit=_GRID_CACHE.get(key) if key is not None else None
    if hit is not None: return hit
    pf=Path(facet)
    pen_paths=[Path(h) for h in (pens or [])]
    not_paths=[Path(h) for h in (nots or [])]
    top_y=max(p[1] for p in facet); y0=min(p[1] for p in facet)
    gx=np.arange(min(p[0] for p in facet)-0.3,max(p[0] for p in facet)+0.3,res)
    gy=np.arange(y0-0.3,top_y+0.3,res)
    X,Y=np.meshgrid(gx,gy)
    pts=np.column_stack([X.ravel(),Y.ravel()])
    in_facet=pf.contains_points(pts).reshape(X.shape)
    in_pen=np.zeros(X.shape,bool); in_not=np.zeros(X.shape,bool)
    for h in pen_paths: in_pen|=h.contains_points(pts).reshape(X.shape)
    for h in not_paths: in_not|=h.contains_points(pts).reshape(X.shape)
    inside=in_facet&~in_pen&~in_not                 # countable shake field
    field =in_facet&~in_not                          # shadow medium
    val=(gx,gy,X,Y,pts,inside,field)
    if key is not None:
        if len(_GRID_CACHE)>=_GRID_CACHE_MAX: _GRID_CACHE.clear()
        _GRID_CACHE[key]=val
    return val

# ---- FRAME WS03d (Director v2.406 D3): AUTHORITATIVE raw area from governed geometry --------------------------------------
# The raster mask (cell centres on a res grid) stays the DISPLAY / occupancy / edge-probe surface. The raw AREA a scope line
# bills is integrated here from the same governed shapes — the facet, its penetrations (shadow passes through, not countable)
# and notches (shadow stops), each event's band — column by column: in every fall-line column x the zone is a union of exact
# y-intervals, and the area is the integral of their length over x. Between consecutive breakpoints (every vertex x and every
# x where a band piece's edge starts or ends) that length is continuous and piecewise linear; FRAME WS03e (D7b) integrates it
# BIAS-FREE on the zone's arrangement (every such x and every crossing of two boundary segments: _ex_arrangement), where the
# midpoint value times the slab width is exact, in place of WS03d's trimmed adaptive trapezoid. No new dependency; the
# semantics are the raster's, taken to the limit: union never sum, shadow within each contiguous field run from the run's first band hit, holes netted once.

def _ex_poly_col(poly, x):
    """Sorted y-intervals where the vertical line X = x lies inside `poly` (even-odd; half-open on vertices)."""
    ys = []
    n = len(poly)
    for i in range(n):
        x1, y1 = float(poly[i][0]), float(poly[i][1])
        x2, y2 = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        if (x1 <= x < x2) or (x2 <= x < x1):
            ys.append(y1 + (x - x1) / (x2 - x1) * (y2 - y1))
    ys.sort()
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2) if ys[i + 1] > ys[i]]

def _ex_union(ivs):
    out = []
    for a, b in sorted(ivs):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            if b > out[-1][1]:
                out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out

def _ex_inter(A, B):
    out = []; i = j = 0
    while i < len(A) and j < len(B):
        a = max(A[i][0], B[j][0]); b = min(A[i][1], B[j][1])
        if b > a:
            out.append((a, b))
        if A[i][1] < B[j][1]:
            i += 1
        else:
            j += 1
    return out

def _ex_minus(A, B):
    out = []
    for a, b in A:
        cur = a
        for c, d in B:
            if d <= cur or c >= b:
                continue
            if c > cur:
                out.append((cur, c))
            cur = max(cur, d)
            if cur >= b:
                break
        if cur < b:
            out.append((cur, b))
    return out

def _ex_len(A):
    return sum(b - a for a, b in A)

def _ex_band_col(pieces, x):
    """y-intervals of a band given as pieces (ya, yb, l0, l1, h0, h1): ya <= y < yb and l0 + l1*y <= x <= h0 + h1*y."""
    out = []
    for ya, yb, l0, l1, h0, h1 in pieces:
        lo, hi = ya, yb
        if l1 == 0.0:
            if not (l0 <= x):
                continue
        elif l1 > 0:
            hi = min(hi, (x - l0) / l1)
        else:
            lo = max(lo, (x - l0) / l1)
        if h1 == 0.0:
            if not (h0 >= x):
                continue
        elif h1 > 0:
            lo = max(lo, (x - h0) / h1)
        else:
            hi = min(hi, (x - h0) / h1)
        if hi > lo:
            out.append((lo, hi))
    return _ex_union(out)

def _ex_integrate(f, bps, k):
    """FRAME WS03e (Director v2.408 D7b): integral over x of the k-vector f(x), BIAS-FREE. `bps` is the zone's ARRANGEMENT
    (_ex_arrangement: every vertex x and every x where two boundary segments cross), so within each slab every interval end is
    one fixed straight segment and every interval length is linear in x: the midpoint value times the slab width is the slab's
    exact integral. No trimmed end, no adaptive guess; the only error is float rounding, bounded by exact_area_bound."""
    acc = [[] for _ in range(k)]
    for a, b in zip(bps[:-1], bps[1:]):
        if b <= a:
            continue
        v = f(0.5 * (a + b))
        for i in range(k):
            acc[i].append((b - a) * v[i])
    return [_math.fsum(c) for c in acc]


# ---- FRAME WS03e (Director v2.408): the arrangement, the declared rounding bound, and EXACT connected remainders -------------
# The arrangement of a zone is every boundary segment it is built from — the facet, its holes and notches, each polygon event's
# edges and each band piece's four edges — and every x where two of them cross. Between consecutive arrangement x's the
# column picture cannot change topology, so a slab is a set of trapezoids, each bounded by two fixed segments.
# DECLARED BOUND (truthful, demonstrated): every coordinate the integrator forms is one interpolation along a segment of the
# facet frame, in float64; its error is a few units in the last place of the frame's scale S + W + H (largest |coordinate| plus
# width plus height). The declared coincidence tolerance is 2^-36 of that scale and the declared area bound per area term is
# 2^-36 * (S + W + H) * (W + H) — tens of thousands of times the rounding any column of up to thousands of interval ends can
# accumulate, and still far below any physical quantity (1e-7 SF on a 40 ft facet). Below that tolerance two ends are one end.
_EX_BOUND_REL = 2.0 ** -36


def _ex_scale(facet):
    xs = [float(p[0]) for p in facet]; ys = [float(p[1]) for p in facet]
    S = max(max(abs(v) for v in xs), max(abs(v) for v in ys))
    return S, max(xs) - min(xs), max(ys) - min(ys)


def exact_coincidence_tol_ft(facet):
    """FRAME WS03e: two interval ends closer than this (ft) are the same physical end (a float-rounding sliver, not material)."""
    S, W, H = _ex_scale(facet)
    return _EX_BOUND_REL * (S + W + H)


def exact_area_bound(facet, terms=1):
    """FRAME WS03e (D7b): the declared bound (SF) on the float-rounding error of `terms` exact areas integrated on `facet`."""
    S, W, H = _ex_scale(facet)
    return float(terms) * _EX_BOUND_REL * (S + W + H) * (W + H)


def _ex_segments(zone):
    """Every boundary segment (x1, y1, x2, y2) the zone is built from, band pieces clipped to the facet's y-range."""
    if hasattr(zone, "segments"):                       # FRAME WS03f: a retained set states its own boundary
        return list(zone.segments())
    segs = []
    def ring(poly):
        n = len(poly)
        for i in range(n):
            segs.append((float(poly[i][0]), float(poly[i][1]), float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])))
    ring(zone.facet)
    for h in zone.pens + zone.nots:
        ring(h)
    ylo = min(p[1] for p in zone.facet) - 1.0; yhi = max(p[1] for p in zone.facet) + 1.0
    for ev in zone.events:
        if ev[0] == "POLY":
            ring(ev[1])
            continue
        for ya, yb, l0, l1, h0, h1 in ev[2]:
            a = max(ya, ylo) if np.isfinite(ya) else ylo
            b = min(yb, yhi) if np.isfinite(yb) else yhi
            if b <= a:
                continue
            for y in (a, b):
                segs.append((l0 + l1 * y, y, h0 + h1 * y, y))
            segs.append((l0 + l1 * a, a, l0 + l1 * b, b))
            segs.append((h0 + h1 * a, a, h0 + h1 * b, b))
    return segs


def _ex_arrangement(zones):
    """Sorted x's of the zones' arrangement: their breakpoints plus every crossing of two boundary segments, in the facet."""
    zones = [z for z in zones if z is not None]
    xs = set()
    segs = []
    for z in zones:
        xs.update(z.breakpoints())
        segs.extend(_ex_segments(z))
    lo = min(p[0] for p in zones[0].facet); hi = max(p[0] for p in zones[0].facet)
    xs.update(v for s in segs for v in (s[0], s[2]) if lo <= v <= hi)
    if len(segs) > 1:
        S = np.asarray(segs, float)
        P = S[:, :2]; D = S[:, 2:] - S[:, :2]
        n = len(S)
        step = max(1, 4000000 // n)
        for i0 in range(0, n, step):
            Pi = P[i0:i0 + step, None, :]; Di = D[i0:i0 + step, None, :]
            Q = P[None, :, :] - Pi
            den = Di[..., 0] * D[None, :, 1] - Di[..., 1] * D[None, :, 0]
            with np.errstate(divide="ignore", invalid="ignore"):
                t_ = (Q[..., 0] * D[None, :, 1] - Q[..., 1] * D[None, :, 0]) / den
                u_ = (Q[..., 0] * Di[..., 1] - Q[..., 1] * Di[..., 0]) / den
            ok = (den != 0) & (t_ >= 0) & (t_ <= 1) & (u_ >= 0) & (u_ <= 1)
            X = (Pi[..., 0] + t_ * Di[..., 0])[ok]
            xs.update(float(v) for v in X if lo <= v <= hi)
    return sorted(xs)


def _ex_set(zone, x):
    """The zone's countable point set in column x: union of its events, within its field net of holes."""
    _f, inside, dists = zone.column(x)
    return _ex_inter(_ex_union([iv for d in dists for iv in d]), inside)


def _ex_remainder_cells(U, R=None):
    """FRAME WS03f: the trapezoid cells of U minus R on the arrangement, with their connected component: a list of
    (x_a, x_b, (lo_a, hi_a), (lo_b, hi_b), area_SF, component_root). The engine of exact_remainder_components (WS03e)."""
    tau = exact_coincidence_tol_ft(U.facet)
    def col(x):
        A = _ex_set(U, x)
        if R is not None:
            A = _ex_minus(A, _ex_set(R, x))
        return [iv for iv in A if iv[1] - iv[0] > tau]
    xs = _ex_arrangement([U, R])
    parent = []; area = []; xr = []; ends_of = []
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    prev = []                                          # (lo, hi, cell) at the previous slab's right edge
    def slab(a, b, depth):
        q1, q3, m = a + 0.25 * (b - a), a + 0.75 * (b - a), 0.5 * (a + b)
        I1, Im, I3 = col(q1), col(m), col(q3)
        if not (len(I1) == len(Im) == len(I3)) and depth < 30 and (b - a) > 1e-9:
            return slab(a, m, depth + 1) + slab(m, b, depth + 1)
        out = []
        for j, (lo_m, hi_m) in enumerate(Im):
            if len(I1) == len(Im) == len(I3):
                (l1, h1), (l3, h3) = I1[j], I3[j]
                ext = lambda v1, v3, x: v1 + (v3 - v1) * (x - q1) / (q3 - q1)
                ends = ((ext(l1, l3, a), ext(h1, h3, a)), (ext(l1, l3, b), ext(h1, h3, b)))
            else:
                ends = ((lo_m, hi_m), (lo_m, hi_m))
            out.append((a, b, (b - a) * (hi_m - lo_m), ends))
        return [out]
    for a, b in zip(xs[:-1], xs[1:]):
        if b <= a:
            continue
        for cells in slab(a, b, 0):
            cur = []
            for (ca, cb, ar, (left, right)) in cells:
                idx = len(parent); parent.append(idx); area.append(ar); xr.append((ca, cb)); ends_of.append((left, right))
                for lo, hi, j in prev:
                    if min(hi, left[1]) - max(lo, left[0]) > tau:
                        ri, rj = find(idx), find(j)
                        if ri != rj:
                            parent[ri] = rj
                cur.append((right[0], right[1], idx))
            prev = cur
    return [(xr[i][0], xr[i][1], ends_of[i][0], ends_of[i][1], area[i], find(i)) for i in range(len(parent))]


def exact_remainder_components(U, R=None):
    """FRAME WS03e (Director v2.408 B1 IQA4-D3a): the EXACT connected components of the physical remainder U minus R — U and R
    two exact zones of one host on the same holes (a union and the repairs it is the increment over; R None: U itself) — as
    a list of (area_SF, x_min, x_max), largest first. Connectivity is the raster's own meaning taken to the limit: two pieces
    are connected only across a SHARED BOUNDARY OF POSITIVE LENGTH (the 4-connected filter); a point or corner contact never
    bridges. Built on the arrangement, so each slab is a set of trapezoids; trapezoids of adjacent slabs connect when their
    edges on the common x overlap by more than the declared coincidence tolerance. Areas are exact up to exact_area_bound."""
    comps = {}
    for a, b, _l, _r, ar, root in _ex_remainder_cells(U, R):
        c = comps.setdefault(root, [[], float("inf"), float("-inf")])
        c[0].append(ar); c[1] = min(c[1], a); c[2] = max(c[2], b)
    return sorted(((_math.fsum(v[0]), v[1], v[2]) for v in comps.values()), key=lambda c: -c[0])


class ExactRetained:
    """FRAME WS03f (Director v2.410 IQA5-B1): the EXACT RETAINED SET of one appurtenance on a repaired host — the connected
    components of its remainder over the repairs that passed the one-shake filter (WS03e), as trapezoid cells; possibly EMPTY.
    It answers the same column question as an ExactZone (column / breakpoints, plus its own boundary segments for the
    arrangement), so exact_union_area unions it with other retained sets or zones; a dropped component is not in it, so it
    owns nothing, blocks nothing and cannot come back."""
    def __init__(self, facet, cells):
        self.facet = [(float(p[0]), float(p[1])) for p in facet]
        self.pens = []; self.nots = []; self.events = []
        self.cells = sorted(cells, key=lambda c: (c[0], c[2][0]))
        self.area = _math.fsum(c[4] for c in self.cells)
        self._starts = [c[0] for c in self.cells]
    def breakpoints(self):
        return sorted({v for c in self.cells for v in (c[0], c[1])})
    def segments(self):
        out = []
        for a, b, (la, ha), (lb, hb), _ar in self.cells:
            out.append((a, la, b, lb)); out.append((a, ha, b, hb))
        return out
    def column(self, x):
        ivs = []
        for a, b, (la, ha), (lb, hb), _ar in self.cells:
            if a < x < b:
                f = (x - a) / (b - a)
                ivs.append((la + (lb - la) * f, ha + (hb - ha) * f))
        return None, [(float("-inf"), float("inf"))], [ivs]


def exact_retained_remainder(U, R, threshold_sf):
    """FRAME WS03f (IQA5-B1): (kept_SF, marks, ExactRetained) — exact_kept_remainder_area's answer together with the retained
    set itself (the kept components' cells; empty when every component drops). One filter, here, before any union."""
    bound = exact_area_bound(U.facet)
    cells = _ex_remainder_cells(U, R)
    comps = {}
    for c in cells:
        comps.setdefault(c[5], []).append(c[4])
    sizes = {r: _math.fsum(v) for r, v in comps.items()}
    keep = {r for r, a in sizes.items() if a >= threshold_sf - bound}
    marks = sorted(((a, r in keep) for r, a in sizes.items()), key=lambda m: -m[0])
    ret = ExactRetained(U.facet, [c[:5] for c in cells if c[5] in keep])
    return _math.fsum(a for a, k in marks if k), marks, ret


def exact_kept_remainder_area(U, R, threshold_sf):
    """FRAME WS03e (B1 IQA4-D3a): the authoritative increment of U over R that is billed — the sum of the exact connected
    remainder components whose exact area reaches `threshold_sf` (one replaceable shake; EQUALITY IS KEPT, and an area within
    the declared rounding bound of the threshold is that equality). Returns (kept_SF, [(area_SF, kept) ...]).
    FRAME WS03f: delegates to exact_retained_remainder (same answer)."""
    kept, marks, _ret = exact_retained_remainder(U, R, threshold_sf)
    return kept, marks


def with_exact(mask, exact):
    """FRAME WS03f (IQA5-B1): a display mask carrying `exact` (an ExactZone or ExactRetained) as `.exact`, the way an
    affected_area zone carries its ExactZone, so union_increment unions the governed geometry and never the cells."""
    m = np.asarray(mask, dtype=bool).view(_ExactMask)
    m.exact = exact
    return m


def exact_difference_area(U, R):
    """FRAME WS03e (Director v2.408, transition band): the exact area of U minus R (all of it, no threshold) — the governed
    increment a region adds over the zone without it; zero exactly when R already covers U to the coincidence tolerance."""
    return _math.fsum(c[0] for c in exact_remainder_components(U, R))


def exact_growth_area(claimed, zone):
    """FRAME WS03g (Director v2.412 IQA6-R1): the exact area of `zone` (an ExactZone or ExactRetained) OUTSIDE the union of the
    `claimed` exact sets on the same host — area(K minus H) — integrated directly on the common arrangement as one stable
    difference, column by column. A part of K outside H narrower than the frame's declared coincidence tolerance
    (exact_coincidence_tol_ft, WS03e: 2^-36 of the frame scale, set by float64 rounding of the interval ends) — across y in a
    column, or across x between two arrangement x's — is the same physical edge reached by two computations, not new roof;
    anything wider is real growth and is measured (what is set aside is within exact_area_bound). So a zone wholly
    contained in earlier claims grows by exactly 0.0, with no area cutoff, no refilter and no change of any global tolerance."""
    zones = [z for z in (claimed or []) if z is not None]
    if zone is None:
        return 0.0
    tau = exact_coincidence_tol_ft(zone.facet)
    def f(x):
        A = _ex_set(zone, x)
        if not A:
            return 0.0
        B = []
        for z in zones:
            B.extend(_ex_set(z, x))
        return _math.fsum(b - a for a, b in _ex_minus(A, _ex_union(B)) if b - a > tau)
    xs = _ex_arrangement(zones + [zone])
    # the same rule across x: two arrangement x's closer than tau are one physical edge, so that slab is not new roof
    return _math.fsum((b - a) * f(0.5 * (a + b)) for a, b in zip(xs[:-1], xs[1:]) if b - a > tau)


def exact_union_area(zones):
    """FRAME WS03d (D3): the exact area of the UNION of several ExactZones on one host (each zone's events within its own
    countable field), integrated like ExactZone.areas — the authority union_increment uses for overlapping zones."""
    zones = [z for z in zones if z is not None]
    if not zones:
        return 0.0
    def f(x):
        acc = []
        for z in zones:
            _f, inside, dists = z.column(x)
            acc.extend(_ex_inter(_ex_union([iv for d in dists for iv in d]), inside))
        return [_ex_len(_ex_union(acc))]
    return _ex_integrate(f, _ex_arrangement(zones), 1)[0]   # FRAME WS03e (D7b): bias-free on the arrangement


class _ExactMask(np.ndarray):
    """FRAME WS03d (D3): the display mask of an affected_area call, carrying the call's ExactZone as `.exact` so a caller
    that unions zones (union_increment) can take the exact area of the union. np.asarray() returns a plain mask."""
    pass


class ExactZone:
    """The governed zone of one affected_area call, as exact column intervals. events: list of ("BAND", shadow_rule, pieces)
    or ("POLY", polygon) — a polygon event (appurtenance cut-back, transition band) is clipped to the field, never shadowed."""
    def __init__(self, facet, pens, nots, events):
        self.facet = [(float(p[0]), float(p[1])) for p in facet]
        self.pens = [[(float(q[0]), float(q[1])) for q in h] for h in (pens or [])]
        self.nots = [[(float(q[0]), float(q[1])) for q in h] for h in (nots or [])]
        self.events = list(events)

    def column(self, x):
        """(field, inside, [dist_e ...]) as interval lists in column x."""
        F = _ex_union(_ex_poly_col(self.facet, x))
        N = _ex_union([iv for h in self.nots for iv in _ex_poly_col(h, x)])
        field = _ex_minus(F, N) if N else F
        P = _ex_union([iv for h in self.pens for iv in _ex_poly_col(h, x)])
        inside = _ex_minus(field, P) if P else field
        dists = []
        for ev in self.events:
            if ev[0] == "BAND":
                band = _ex_inter(_ex_band_col(ev[2], x), field)
                if ev[1] == PROPAGATE_TO_RIDGE:
                    d = []
                    for a, b in field:
                        hit = [iv for iv in band if iv[1] > a and iv[0] < b]
                        if hit:
                            d.append((max(a, min(iv[0] for iv in hit)), b))
                    dists.append(d)
                else:
                    dists.append(band)
            else:
                dists.append(_ex_inter(_ex_union(_ex_poly_col(ev[1], x)), field))
        return field, inside, dists

    def lengths(self, x):
        _f, inside, dists = self.column(x)
        per = [_ex_len(_ex_inter(d, inside)) for d in dists]
        uni = _ex_len(_ex_inter(_ex_union([iv for d in dists for iv in d]), inside))
        return per + [uni]

    def contains(self, x, y):
        """Is (x, y) in the zone (union of events, within the countable field)?"""
        _f, inside, dists = self.column(x)
        U = _ex_inter(_ex_union([iv for d in dists for iv in d]), inside)
        return any(a <= y <= b for a, b in U)

    def breakpoints(self):
        xs = {p[0] for p in self.facet}
        for h in self.pens + self.nots:
            xs.update(q[0] for q in h)
        for ev in self.events:
            if ev[0] == "BAND":
                for ya, yb, l0, l1, h0, h1 in ev[2]:
                    for k0, k1 in ((l0, l1), (h0, h1)):
                        if k1 == 0.0:
                            xs.add(k0)
                        else:
                            for yy in (ya, yb):
                                if np.isfinite(yy):
                                    xs.add(k0 + k1 * yy)
            else:
                xs.update(float(q[0]) for q in ev[1])
        lo, hi = min(p[0] for p in self.facet), max(p[0] for p in self.facet)
        return sorted(v for v in xs if lo <= v <= hi)

    def areas(self):
        """(per-event areas, union area), integrated exactly (see the block comment)."""
        tot = _ex_integrate(self.lengths, _ex_arrangement([self]), len(self.events) + 1)   # FRAME WS03e (D7b)
        return tot[:-1], tot[-1]

    def edge_contact_lf(self, A, B, depth=1e-6, n=4000):
        """Exact-zone contact length along edge A->B: the measure of edge points whose point `depth` ft inside the facet is
        in the zone, found on n sub-segments with each change of state located by bisection to 1e-9 of the edge."""
        A = np.asarray(A, float)[:2]; B = np.asarray(B, float)[:2]
        L = float(np.hypot(*(B - A)))
        if L <= 0:
            return 0.0
        d = (B - A) / L; nrm = np.array([-d[1], d[0]])
        mid = (A + B) / 2
        if not Path(self.facet).contains_point(tuple(mid + nrm * 1e-3)):
            nrm = -nrm
        def inz(tt):
            p = A + tt * (B - A) + nrm * depth
            return self.contains(float(p[0]), float(p[1]))
        ts = np.linspace(0.0, 1.0, n + 1)
        st = [inz(float(tt)) for tt in ts]
        total = 0.0
        for i in range(n):
            a, b = float(ts[i]), float(ts[i + 1])
            sa, sb = st[i], st[i + 1]
            if sa and sb:
                total += b - a
            elif sa != sb:
                lo, hi = a, b
                for _ in range(40):
                    m = 0.5 * (lo + hi)
                    if inz(m) == sa:
                        lo = m
                    else:
                        hi = m
                total += (lo - a) if sa else (b - lo)
        return total * L


def affected_area(facet,valleys,penetrations=None,notches=None,
                  appurtenances=None,res=0.04,return_zone=False,
                  shake_measurements=None, width_in=None, exposure_in=None,
                  transition_bands=None, facet_system_id=None):
    """Union of per-event zones (valleys + appurtenances), shadow-filled per
    rule (C), clipped to facet minus all holes. Source-agnostic: events from
    EagleView and user placement are identical here (rule F).
    penetrations: ROOFPENETRATION holes (shadow continues through).
    notches: dormer/separate-section holes (shadow stops).
    appurtenances: list of dict(cx,cy,w,h) confirmed appurtenance events.
    transition_bands: list of dict(x0,x1,y0,y1) in FACET-FRAME coords — the tear-off band of a
    user-confirmed pitch-transition repair event (spec amendment: Transition Repair Events v0.1).
    ADDITIVE: default None -> not one bit of existing behavior changes. Like appurtenances, a
    transition band is a localized strip (its extent is specified: to the top of the 3rd course
    up-slope — three_course_extent_ft, v90 — / 1 course down-slope), so it is clipped to the facet
    and UNIONED with every other event's zone —
    never summed.
    return_zone: if True, also return (zone_mask, gx, gy) for edge-contact
    extraction (v3.3 stable). Default False keeps the frozen (per, area) signature."""
    if shake_measurements is None and (width_in is not None or exposure_in is not None):
        # FRAME v95: a falsy value was replaced here by the shake constant; it is now dropped, and the
        # package's resolver supplies the same default from the same constant. Identical result, and no
        # material constant in core.
        shake_measurements = {k: v for k, v in (("width_in", width_in), ("exposure_in", exposure_in)) if v}
    # FRAME v95: the roof system is LOOKED UP, never assumed. system_for_profile raises on an unknown
    # system_id, and on a profile without one unless a registered package has claimed unlabelled profiles
    # (the package's own declaration — core/registry/roof_systems.py, bridge 1).
    _system = system_for_profile(shake_measurements)
    prof = _system.resolve_profile(shake_measurements)
    if prof.get("system_id") != _system.system_id:
        raise ValueError(f"roof system {_system.system_id!r} resolved a profile labelled "
                         f"{prof.get('system_id')!r}; a package must label the profiles it resolves")
    # v3.8: memoize the whole result. edge_contacts() calls affected_area once per
    # component and Module 2 calls it again directly, so the SAME (facet, valleys,
    # holes, appurtenances, res, measurements) zone was being recomputed many times
    # (79 calls for ~13 distinct inputs on Yager). The key below is complete, so this
    # is a pure speed change. `per` is copied out so no caller can mutate cached state;
    # the mask/grid arrays are treated as read-only by every caller (verified).
    try:
        _key=_area_cache_key(facet,valleys,penetrations,notches,appurtenances,res,prof,return_zone,
                             transition_bands,facet_system_id)
    except (TypeError, _Unfingerprintable):
        _key=None                                    # unhashable input / unfingerprintable profile -> compute, never cache
    if _key is not None:
        _hit=_AREA_CACHE.get(_key)
        if _hit is not None:
            if return_zone:
                _per,_area,_zone,_gx,_gy=_hit
                return list(_per),_area,_zone,_gx,_gy
            _per,_area=_hit
            return list(_per),_area
    # v3.8: grid + containment masks are identical for every valley on this facet ->
    # build once and reuse (cache key covers facet, holes, res, and measurements).
    gx,gy,X,Y,pts,inside,field=_facet_grid(facet,penetrations,notches,res,prof)
    union=np.zeros(X.shape,bool); per=[]
    _ex_events=[]                                     # FRAME WS03d (D3): the same events as exact geometry
    # ---- VALLEY events — FRAME v95: the PACKAGE's disturbance strategy (Package Contract §1 item 3) ----
    # The package returns (mask, shadow_rule); core applies the rule, clips to the field, unions and integrates.
    if valleys:
        _valley = _system.disturbance.get("VALLEY")
        if _valley is None:
            raise ValueError(f"roof system {_system.system_id!r} supplies no VALLEY disturbance strategy")
        _grid = FacetGrid(gx, gy, X, Y)
    for vs,va,fan in valleys:
        mask, shadow_rule = _valley((vs, va, fan), facet, _grid, prof)
        mask = np.asarray(mask)
        _pieces_fn = getattr(_sys.modules.get(getattr(_valley, "__module__", "") or ""), "VALLEY_EXACT_BAND_PIECES", None)
        _ex_events.append(("BAND", shadow_rule, _pieces_fn((vs, va, fan), facet, prof)) if _pieces_fn is not None else None)
        if mask.shape != X.shape or mask.dtype != bool:
            raise ValueError(f"{_system.system_id!r} VALLEY strategy must return a boolean mask over the facet "
                             f"grid {X.shape}; got {mask.dtype} {mask.shape}")
        if shadow_rule == PROPAGATE_TO_RIDGE:
            # v3.8: whole-grid vectorized shadow fill, bit-identical to the per-column loop.
            dist=shadow_fill(field, mask&field)
        elif shadow_rule == BOUNDED:
            dist=mask&field
        else:
            raise ValueError(f"{_system.system_id!r} VALLEY strategy returned shadow rule {shadow_rule!r}; "
                             f"must be one of {sorted(SHADOW_RULES)}")
        per.append((dist&inside).sum()*res*res)
        union|=dist
    # ---- TRANSITION repair events (user-confirmed; band of defined extent) ----
    # The band's extent is SPECIFIED (to the top of the 3rd course up-slope on the upper facet —
    # three_course_extent_ft, v90; was 36 in — and 1 course down-slope on the lower one), so like an
    # appurtenance it is a localized strip: clipped to the facet, unioned with every other zone. It is
    # NOT valley-style shadow-filled to the ridge — that would erase the specified extent and strip the
    # whole upper slope.
    for band in (transition_bands or []):
        bx0=float(band["x0"]); bx1=float(band["x1"]); by0=float(band["y0"]); by1=float(band["y1"])
        dist=(X>=bx0-1e-9)&(X<=bx1+1e-9)&(Y>=by0-1e-9)&(Y<=by1+1e-9)&field
        per.append((dist&inside).sum()*res*res)
        union|=dist
        _ex_events.append(("POLY", [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]))

    # ---- APPURTENANCE events (localized spot repair, no valley-style shadow fill) ----
    # FRAME v106.6c: the clearance is the OWNING PACKAGE's, looked up exactly as the VALLEY strategy is. The
    # facet's declared covering decides it (facet_system_id), falling back to the profile's system when the
    # caller names none — which is every pre-v106.6c caller, and for them the number is unchanged because wood
    # shake declares the same 21 in core used to hold. A package that declares no clearance RAISES, named.
    # FRAME v106.6g: this is now the ONLY site that resolves an appurtenance clearance. Five others used to,
    # all of them only to ask "is this a point?", and the TYPE answers that itself now (appurtenance_types).
    # The allowance is picked per zone by its flashing method, because the two are different distances for
    # different reasons: a curb-flashed item needs an 18in IWS strip round its perimeter, a base-flashed one
    # needs room to set a flange and lap it. A zone carrying a standard base came from the type table and is
    # base-flashed; anything else takes the curb allowance. "Anything else" is NOT the same as "measured":
    # a dimensioned item is measured, and an UNTYPED POINT item keeps its point shape and takes a bare
    # allowance square. A hand-placed marker is not in that bucket merely for being hand-placed either - a
    # hand-placed PIPE carries its type's standard base exactly as an EagleView one does, which was the whole
    # point of the type table. An earlier comment here said otherwise and was wrong on both counts.
    # FRAME MB-01b R4a r1: the per-zone choice of allowance below now lives in ONE named helper,
    # appurtenance_cutback_rect (above appurtenance_zone_geometry), so the overlap detector that decides whether two
    # membrane repair cut-backs overlap reads the SAME rectangle this carve does instead of copying the rule. The curb
    # allowance is still resolved eagerly here, exactly as before, so a package declaring none raises at the same point.
    if appurtenances:
        _clr_system = _rs_get(facet_system_id) if facet_system_id is not None else _system
        _appurtenance_clearance_in(_clr_system.system_id)
    for app in (appurtenances or []):
        _rect_poly=appurtenance_cutback_rect(app, _clr_system.system_id)
        rect=Path(_rect_poly)
        dist=rect.contains_points(pts).reshape(X.shape)&field
        per.append((dist&inside).sum()*res*res)
        union|=dist
        _ex_events.append(("POLY", [(float(q[0]), float(q[1])) for q in _rect_poly]))
    zone=union&inside
    area=zone.sum()*res*res
    # FRAME WS03d (Director v2.406 D3): the AUTHORITATIVE per-event and union areas are integrated from the governed geometry
    # (ExactZone), not counted from cell centres; the mask above stays the display / occupancy surface. A valley strategy whose
    # package declares no exact band keeps the raster figures for the whole call (none does today: wood shake declares it and
    # MODBIT refuses valleys).
    if all(ev is not None for ev in _ex_events):
        _ez=ExactZone(facet, penetrations, notches, _ex_events)
        _per_ex, _area_ex = _ez.areas()
        per=[float(v) for v in _per_ex]; area=float(_area_ex)
        zone=zone.view(_ExactMask); zone.exact=_ez
    if _key is not None:
        if len(_AREA_CACHE)>=_AREA_CACHE_MAX: _AREA_CACHE.clear()
        _AREA_CACHE[_key]=(list(per),area,zone,gx,gy) if return_zone else (list(per),area)
    if return_zone:
        return per,area,zone,gx,gy
    return per,area

# ---- v3.3 RELEASED: edge-contact extractor (Module 1 output -> contacted_edges[]) ----
def edge_contact_lf(A,B,zone,gx,gy,res,facet):
    """Strip-integration contact length (diagonal-stable). Probes PERPENDICULAR
    into the facet at depths 1-4 cells and counts an along-edge position as
    contacted when a majority of those depths fall in the zone. Averaging over
    depth makes it orientation-independent and convergent across resolution for
    the edges that drive materials (ridge/eave/rake/hip). An earlier
    perpendicular-only/omnidirectional probe under-counted steep diagonals
    (a 45-deg edge staircases through the grid); this does not.
    NOTE: valleys are NOT measured by contact (scoped by their own length);
    edge_contacts() skips them. Valley contact is intrinsically unstable here
    (sub-cell gap on a 45-deg edge) and unused."""
    A=np.asarray(A,float); B=np.asarray(B,float); L=float(np.hypot(*(B-A)))
    if L<=0: return 0.0
    d=(B-A)/L; nrm=np.array([-d[1],d[0]])
    pf=Path([tuple(p) for p in facet]); mid=(A+B)/2
    if not pf.contains_point(tuple(mid+nrm*res*3)): nrm=-nrm   # inward normal
    H,W=zone.shape; n=max(int(L/(res*0.5)),2)
    # v3.8: vectorized over the n along-edge positions x 4 probe depths. Same rule,
    # same arithmetic, same rounding (np.rint == round-half-to-even, matching Python's
    # round() used before), same majority threshold (>=2 of 4 depths inside the zone).
    t=((np.arange(n)+0.5)/n)[:,None]                       # (n,1)
    base=A[None,:]+t*(B-A)[None,:]                         # (n,2)
    k=np.array([1.0,2.0,3.0,4.0])[None,:,None]             # (1,4,1)
    p=base[:,None,:]+nrm[None,None,:]*(k*res)              # (n,4,2)
    jx=np.rint((p[:,:,0]-gx[0])/res).astype(np.int64)
    iy=np.rint((p[:,:,1]-gy[0])/res).astype(np.int64)
    ok=(iy>=0)&(iy<H)&(jx>=0)&(jx<W)
    z=np.zeros((n,4),bool)
    z[ok]=zone[iy[ok],jx[ok]]
    hit=int((z.sum(axis=1)>=2).sum())
    return hit/n*L

def edge_contacts(facet,valleys,edges,penetrations=None,notches=None,
                  appurtenances=None,res=0.04,shake_measurements=None):
    """edges: list of (A, B, etype, total_lf). Returns {etype: (contact_lf,
    total_lf)} — the contacted_edges[] interface Module 2 consumes. VALLEY-type
    edges are SKIPPED (valley metal/underlayment scoped by the valley's own
    length, never by contact). Contact is honest geometry; Module 2 applies the
    material rules (95% round-to-full on ridge/hip caps, drip edge, transition)."""
    _,_,zone,gx,gy=affected_area(facet,valleys,penetrations,notches,
                                 appurtenances,res=res,return_zone=True,
                                 shake_measurements=shake_measurements)
    # FRAME WS03d (Director v2.406 D3): contact is measured on the SAME exact governed zone the authoritative area integrates
    # (ExactZone.edge_contact_lf: an edge point is contacted when the point just inside it is in the zone), not probed on the
    # display raster; a call whose valley package declares no exact band keeps the raster probe.
    _ez = _exact_zone_for(facet, valleys, penetrations, notches, appurtenances, shake_measurements)
    _ctx = _contact_context(_ez, facet, valleys, penetrations, notches, appurtenances, res, shake_measurements)   # FRAME IMPFIX33
    out={}
    for A,B,et,tot in edges:
        if 'VALLEY' in et.upper():
            continue
        out[et]=((_exact_contact_once(_ez,_ctx,A,B) if _ez is not None else edge_contact_lf(A,B,zone,gx,gy,res,facet)),tot)
    return out

def _contact_context(zone, facet, valleys, penetrations, notches, appurtenances, res, shake_measurements):
    """FRAME IMPFIX33: everything an exact contact length depends on except the edge, in the exact form of _fp_canon: the complete
    area key of this call (facet, valleys, holes, notches, appurtenances, resolution, whole profile and system), the measured
    zone's own numbers (all that ExactZone.edge_contact_lf reads), and that method's own depth and sample count. None when any
    part cannot be identified: the contact is then measured and never stored."""
    if zone is None:
        return None
    try:
        prof = system_for_profile(shake_measurements).resolve_profile(shake_measurements)
        return _fp_canon((_area_cache_key(facet, valleys, penetrations, notches, appurtenances, res, prof, True),
                          zone.facet, zone.pens, zone.nots, zone.events, ExactZone.edge_contact_lf.__defaults__))
    except (_Unfingerprintable, TypeError, ValueError):
        return None

def _contact_cache_key(context, A, B):
    """FRAME IMPFIX33: the digest of `context` and the two end points, unrounded and in order (A->B and B->A are two keys)."""
    if context is None:
        return None
    try:
        ends = [_fp_canon([float(v) for v in np.asarray(p, float).ravel()]) for p in (A, B)]
    except (_Unfingerprintable, TypeError, ValueError):
        return None
    canon = ["frame-contact-v1", context, ends]
    return _hashlib.sha256(_json.dumps(canon, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()

def _exact_contact_once(zone, context, A, B):
    """FRAME IMPFIX33: zone.edge_contact_lf(A, B), measured once per identical zone and edge. The measurement itself is unchanged;
    an exception passes through and nothing is stored."""
    key = _contact_cache_key(context, A, B)
    if key is not None:
        hit = _CONTACT_CACHE.get(key)
        if hit is not None:
            return hit
    lf = zone.edge_contact_lf(A, B)
    if key is not None and _math.isfinite(lf):
        if len(_CONTACT_CACHE) >= _CONTACT_CACHE_MAX: _CONTACT_CACHE.clear()
        _CONTACT_CACHE[key] = lf
    return lf

def _exact_zone_for(facet, valleys, penetrations=None, notches=None, appurtenances=None, shake_measurements=None):
    """FRAME WS03d (D3): the ExactZone of a valley(-and-appurtenance) call, built exactly as affected_area builds its events;
    None when a valley package declares no exact band. Appurtenances here take the profile system's clearance, as
    affected_area does when it is given no facet_system_id."""
    _system = system_for_profile(shake_measurements)
    prof = _system.resolve_profile(shake_measurements)
    events = []
    if valleys:
        _valley = _system.disturbance.get("VALLEY")
        _pieces_fn = getattr(_sys.modules.get(getattr(_valley, "__module__", "") or ""), "VALLEY_EXACT_BAND_PIECES", None)
        if _pieces_fn is None:
            return None
        for vs, va, fan in valleys:
            events.append(("BAND", PROPAGATE_TO_RIDGE, _pieces_fn((vs, va, fan), facet, prof)))
    for app in (appurtenances or []):
        events.append(("POLY", [(float(q[0]), float(q[1])) for q in appurtenance_cutback_rect(app, _system.system_id)]))
    return ExactZone(facet, penetrations, notches, events)


def transition_detect(eA, eB, pA, pB, fA, fB):
    """Return (two_condition, true_transition) for a shared roof edge.

    Production transition primitive formerly hosted in regression_test.py and
    consumed by transition_enumerator.py.
    """
    c1 = abs(pA - pB) > 0.5
    dz = abs(eA[2] - eB[2])
    ln = np.hypot(eA[0] - eB[0], eA[1] - eB[1])
    c2 = degrees(atan2(dz, ln)) <= 15
    c3 = np.dot(fA, fB) > 0
    return (c1 and c2), (c1 and c2 and c3)

# ---- XML helpers ----
def getP(txt,ids):
    P={}
    for c in ids:
        m=re.search(rf'POINT id="{c}" data="([-\d.]+),([-\d.]+),([-\d.]+)"',txt)
        if m: P[c]=tuple(float(z) for z in m.groups())
    return P

def mkframe_pts(points3d_order, eave_a, eave_b):
    """Fall-line frame per rule (D). FRAME v105.1: the basis is facet_basis.facet_frame_axes — THE ONE copy, flat
    facets included (v105 guarded it here only; four other copies still divided by a zero fall)."""
    O,x,up=facet_frame_axes(points3d_order, eave_a, eave_b)
    return lambda p3: np.array([np.dot(np.array(p3,float)-O,x),
                                np.dot(np.array(p3,float)-O,up)])

def excluded_region_aware_notch_fan(facet, holes, seg_a, seg_b, band=2.0, reach=8.0, res=0.4):
    """Excluded-region-aware notch fan (general, topology-driven).

    On a merged slope, a repair cascade must fan into the OPEN roof field -- inside the
    merged facet and OUTSIDE every excluded region. An excluded region is any hole in the
    repair field: a dormer, a courtyard, a chimney chase, a mechanical well, a cluster of
    skylights -- they are ALL treated identically here. The rule never asks what created a
    hole; it only asks which side of the valley leads to open field.

    Determined as PURE GEOMETRY, before any affected_area/cascade runs:
      1. Adjacency: if exactly one side within `band` of the valley is blocked (inside an
         excluded region or outside the facet), fan to the clear side.
      2. Otherwise, fan toward the side whose LOCAL open field (up the fall line, within
         `reach`, inside facet and outside all excluded regions) is larger -- the connected
         repair region, not merely the nearest hole.
      3. If both sides are geometrically symmetric, mark ambiguous and fall back
         deterministically toward the facet centroid x.

    Returns +1 (fan toward +x in the frame) or -1. Independent of cascade fragmentation.
    """
    fp = np.asarray(facet, dtype=float)[:, :2]
    def _pip(pt, poly):
        x, y = pt; n = len(poly); c = False; j = n - 1
        for i in range(n):
            xi, yi = poly[i][0], poly[i][1]; xj, yj = poly[j][0], poly[j][1]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-30) + xi):
                c = not c
            j = i
        return c
    def _in_excluded(pt):
        return any(_pip(pt, h) for h in holes)
    a = np.asarray(seg_a, dtype=float)[:2]; b = np.asarray(seg_b, dtype=float)[:2]
    mid = (a + b) / 2.0
    d = b - a; d = d / (np.linalg.norm(d) + 1e-30)
    nrm = np.array([-d[1], d[0]])
    def _xfan(vec): return 1 if vec[0] > 0 else -1
    p_plus = mid + nrm * band; p_minus = mid - nrm * band
    plus_valid = _pip(p_plus, fp) and not _in_excluded(p_plus)
    minus_valid = _pip(p_minus, fp) and not _in_excluded(p_minus)
    if plus_valid and not minus_valid:
        return _xfan(nrm)
    if minus_valid and not plus_valid:
        return _xfan(-nrm)
    up = float(fp[:, 1].max() - mid[1]); up = up if up > 1.0 else 25.0
    def _open(side):
        perp = side * nrm; area = 0.0
        for i in range(1, int(reach / res) + 1):
            for k in range(0, int(up / res) + 1):
                pt = mid + perp * (i * res) + np.array([0.0, k * res])
                if _pip(pt, fp) and not _in_excluded(pt):
                    area += res * res
        return area
    pa, ma = _open(1), _open(-1)
    if abs(pa - ma) > 3.0:
        return _xfan(nrm) if pa > ma else _xfan(-nrm)
    cen = fp.mean(axis=0)
    return 1 if cen[0] > mid[0] else -1


# =============================================================================================
# FRAME v104d — A RIDGE OR HIP GETS AN IDENTITY: THE CONTINUOUS RUN (ledger entry 94, Joseph)
# =============================================================================================
# "One material is picked for the whole length of the continuous ridge or hip ... wherever there is a ridge or hip
# that is adjoining 2 separate roof coverings then the ridge and hip caps connecting those 2 separate roof systems
# have to be defined by the user." The unit of declaration is the CONTINUOUS RUN — not the segment, not the facet.
# This builds the identity only (the per-run material control waits for a second covering).
#
# A run is a maximal chain of ridge (or hip) LINEs joined end to end: two lines of the SAME type join when they share
# an endpoint (by point id, or by coordinates — EagleView may repeat a corner under two ids across a facet boundary)
# AND they continue in a straight line through it (opposite directions from the shared point). A ridge meeting hips
# at a junction is not collinear with them, so it ends there. The run id is DERIVED FROM ITS MEMBER LINE IDS, never
# from iteration order: "<TYPE>:<ids joined by '+'>", ids in natural order — the same XML always yields the same ids,
# so a run survives a claim save and a re-parse.
RUN_EDGE_TYPES = ("RIDGE", "HIP")
_RUN_COLLINEAR_COS = 0.999       # within ~2.6 degrees: a straight continuation, not a bend
_RUN_POINT_DIGITS = 4            # coordinates equal to 1e-4 ft are the same point


def _run_natural_key(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(s))]


def _run_len3d(pts):
    return float(sum(np.linalg.norm(np.subtract(pts[k + 1], pts[k])) for k in range(len(pts) - 1)))


def ridge_hip_runs(geom):
    """The continuous ridge and hip runs of an EagleView geometry (duck-typed: .lines, .points, .faces).

    Returns a list, sorted by run id, of dicts:
      run_id         "<TYPE>:<member ids>" — derived from the members, stable across save and re-parse
      type           "RIDGE" or "HIP"
      edge_ids       the member LINE ids, in natural order
      total_LF       the run's 3D length: the sum of its members' lengths
      facets_left / facets_right
                     the ROOF facets bordering the run on each side (plan view, looking along the run from its
                     first point), facet ids in natural order
    Every RIDGE/HIP line belongs to exactly one run (a partition)."""
    pts = geom.points
    lines = [l for l in geom.lines.values() if l.type in RUN_EDGE_TYPES and len(l.path) >= 2]

    def _key(pid):
        return tuple(round(float(c), _RUN_POINT_DIGITS) for c in pts[pid])

    def _unit(a, b):
        v = np.subtract(pts[b], pts[a]).astype(float)
        n = float(np.linalg.norm(v))
        return v / n if n > 0 else v

    parent = {l.id: l.id for l in lines}

    def _find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    # endpoint -> [(line, direction pointing AWAY from that endpoint)]
    ends = {}
    for l in lines:
        ends.setdefault(_key(l.path[0]), []).append((l, _unit(l.path[0], l.path[1])))
        ends.setdefault(_key(l.path[-1]), []).append((l, _unit(l.path[-1], l.path[-2])))
    for members in ends.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                (la, da), (lb, db) = members[i], members[j]
                if la.id != lb.id and la.type == lb.type and float(np.dot(da, db)) <= -_RUN_COLLINEAR_COS:
                    ra, rb = _find(la.id), _find(lb.id)
                    if ra != rb:
                        parent[rb] = ra

    groups = {}
    for l in lines:
        groups.setdefault(_find(l.id), []).append(l)

    roof_faces = {fid: f for fid, f in geom.faces.items() if getattr(f, "type", "") == "ROOF"}
    out = []
    for members in groups.values():
        members = sorted(members, key=lambda l: _run_natural_key(l.id))
        ids = [l.id for l in members]
        typ = members[0].type
        total = sum(_run_len3d([pts[p] for p in l.path]) for l in members)
        # a reference direction for the whole run (all members are collinear): the first member, as written
        a0, b0 = members[0].path[0], members[0].path[-1]
        ref = np.subtract(pts[b0], pts[a0]).astype(float)[:2]
        left, right = set(), set()
        idset = set(ids)
        for fid, f in roof_faces.items():
            if not idset.intersection(f.line_ids):
                continue
            fpts = [pts[p] for lid in f.line_ids for p in geom.lines[lid].path if lid in geom.lines]
            cx = float(np.mean([p[0] for p in fpts])); cy = float(np.mean([p[1] for p in fpts]))
            side = ref[0] * (cy - pts[a0][1]) - ref[1] * (cx - pts[a0][0])
            (left if side > 0 else right).add(fid)
        out.append({"run_id": f"{typ}:{'+'.join(ids)}", "type": typ, "edge_ids": ids, "total_LF": total,
                    "facets_left": sorted(left, key=_run_natural_key),
                    "facets_right": sorted(right, key=_run_natural_key)})
    return sorted(out, key=lambda r: _run_natural_key(r["run_id"]))
