"""APPURTENANCE TYPE ATTRIBUTES — what an item IS, independent of the roof it sits on.

FRAME v106.6g. This module exists because of a diagnosis Joseph made (2026-11-06) after four builds of
appurtenance defects in a row: "I just couldn't understand why appurtenances were being so difficult, and
thought maybe what we discussed was the issue since I keep hearing things live in different spots."

He was right, and the scattering was the cause. FRAME's architecture is already the one he described — an
appurtenance is a data record (scope_contract.Appurt), a roof-system package is an object whose methods get
called on it (roof_systems.RoofSystem is a namedtuple of function references, one of them expand_scope), and
the registry dispatches. What was wrong is that THREE attributes belonging to the TYPE did not live with the
type:

  1. point vs dimensioned        -> was POINT_APPURTENANCE_CATEGORIES in core, PLUS a size test that could
                                    override it, which Formula Spec v3.4 section 9 explicitly forbids
  2. the standard flashing base  -> did not exist at all, so the MEASURED polygon was used instead. That is
                                    why an XML-derived box vent and a hand-placed one behaved differently,
                                    which is the complaint Joseph raised before either of us knew the cause
  3. the per-side allowance      -> correctly the package's, but one number where two are needed

(1) and (2) live here. (3) stays with the package, where it belongs, keyed by the flashing method below.

WHY HERE AND NOT IN CORE. geometry_core says it "keeps the rectangle's SHAPE (geometry) and holds none of
its SIZE (material)". A standard flashing base IS a size, so core must not hold it. But it is not a package's
either: a box vent is a 12in box vent on shake, on modified bitumen and on asphalt. It is shared vocabulary,
exactly like shared_category_registry, and it lives beside it.

THE DISTINCTION IS FLASHING METHOD, NOT SIZE. Joseph, 2026-11-06: "Skylights and chimneys genuinely need a
21 inch clearance around the perimeter of these areas to get an 18 inch strip around the dimensional
appurtenance. The smaller stuff doesn't need an 18 inch strip around the flashing."

  CURB_FLASHED (chimney, skylight)  -> an 18in IWS strip around the perimeter: 21in per side on shake.
  BASE_FLASHED (vents, pipe jacks)  -> room to set the flange plus a small strip: about 6in per side.

QA had proposed collapsing both into one rule. Joseph refused and was right: measured, that would have
billed FOUR TO SEVEN TIMES too much for every vent on a shake roof, because a 12in box vent is 3.06 SF as a
fixed point square and 20.25 SF as a measured footprint plus 21in on each side.

TWO KEYS, ONE DECLARATION. A row reaches the engine either as a dropdown LABEL ("TURTLE") or, when the user
picks "other" and then names the real thing, as kind_label OTHER plus a billing CATEGORY ("BOX_VENT"). Those
are two names for one physical object, so each object is declared ONCE below, carrying its category, and the
table is indexed both ways. The category index is not a convenience: page 2 offers eleven categories under
OTHER and that is a live scoping path, which v106.6g's FIRST DRAFT broke. It resolved a category by scanning
the LABEL table for a matching one, so a category with no label of its own — VENT_CAP — fell through to
"unknown", went curb-flashed, and billed about 19 SF instead of about 3 on shake. The builder caught it and
stopped. (FRAME AP-04a, 2026-11-15: VENT_CAP has since become a first-class LABEL as well — the same record, moved
— and the category path it was rescued onto still resolves it for saved OTHER + VENT_CAP rows.) Nothing had read the hand-written point set that used to carry VENT_CAP, so re-adding it there
would have changed nothing; a category must be LOOKED UP, which is what happens now.

EVERY CATEGORY PAGE 2 OFFERS IS DECLARED HERE, EXPLICITLY, including the four that are measured anyway. A
category that falls through to the default is indistinguishable from one somebody forgot, and that is exactly
how the VENT_CAP defect hid. appurtenance_routing_regression asserts the two lists against each other, so a
category added to page 2 without a declaration here fails rather than defaulting.

AN UNKNOWN TYPE IS CURB_FLASHED. What follows from that depends on the item's shape, and the distinction
matters because the two paths bill very differently:

  * a DIMENSIONED item is measured — its own footprint plus the package's curb allowance per side. This is
    the conservative reading on a claim: an unidentified item gets the larger disturbance, visible and
    arguable rather than quietly short. It is also what the tree did before this module existed, which is
    why the frozen Yager anchor does not move — the anchor's only appurtenance is F69 on F7, "Facet P
    chimney appurtenance", carrying no kind_label at all.
  * a POINT item is NOT measured. It keeps its point shape and takes the bare allowance square: 21in on
    shake, 6in on a membrane. On a membrane that is 0.25 SF, the SMALLEST zone the system can produce and
    about a fourteenth of a declared pipe jack's 3.36 — so for a point item the "conservative direction"
    claim is false, and an earlier draft of this docstring said otherwise. The behaviour predates v106.6g
    and is unchanged by it. It is recorded as a known-open for Joseph's ruling, not fixed here.
"""
from __future__ import annotations

from collections import namedtuple
from typing import Optional

BASE_FLASHED = "BASE_FLASHED"
CURB_FLASHED = "CURB_FLASHED"
FLASHING_METHODS = (BASE_FLASHED, CURB_FLASHED)
FLASHING_METHOD_SET = frozenset(FLASHING_METHODS)

# standard_base_in is the type's COMMON FLASHING BASE SIZE, in inches, square.
# None means "measure it" — the item has no standard size, so its own footprint is used.
# category is the registry id this type BILLS as, and the second key this table is indexed by.
AppurtType = namedtuple("AppurtType", "flashing_method standard_base_in category note")

# Joseph confirmed every base size below on 2026-11-06, against the question "what is the common flashing
# base size for each of these". They are what makes an item of a type behave identically whether EagleView
# measured it or a user placed it, which was his stated requirement: "I just want every box vent to act the
# same whether XML derived or user placed. Same for pipe jacks, and turbine vents, and 6 inch pipe jacks."
#
# Keyed by the page-2 dropdown LABEL. Each entry's `category` must equal geometry_core's
# APPURT_LABEL_CATEGORY for the same label; the gate asserts it, because this module cannot import
# geometry_core (geometry_core imports this one).
APPURTENANCE_TYPES = {
    "PIPE":       AppurtType(BASE_FLASHED, 10.0, "PIPE_JACK_FLASH", "pipe jack flashing, 1.5-2in pipe"),
    "TURTLE":     AppurtType(BASE_FLASHED, 12.0, "BOX_VENT", "box / turtle vent"),
    "TURBINE":    AppurtType(BASE_FLASHED, 14.0, "TURBINE_VENT", "turbine vent"),
    "POWER_VENT": AppurtType(BASE_FLASHED, 18.0, "POWER_VENT", "power attic vent"),
    # FRAME AP-04a (owner decision A, 2026-11-15): the roof-mounted EXHAUST CAP — Xactimate's "vent cap", a
    # Broan-style bath / dryer / kitchen exhaust cap — is a FIRST-CLASS type, not only an OTHER category. It is the
    # SAME record that lived in CATEGORY_ONLY_TYPES through r7 (base-flashed, 10in, category VENT_CAP), MOVED here,
    # so the item's geometry is unchanged; what changes is that a user can now choose it by name and the packages
    # bill it as an ordinary line instead of a user-defined one (AUD-01). It is NOT the vent-pipe rain cap / cap &
    # collar, which is a separate, later item (AP-04b, RAIN_CAP).
    "VENT_CAP":   AppurtType(BASE_FLASHED, 10.0, "VENT_CAP", "roof exhaust cap (Broan-style vent cap)"),
    # FRAME AP-04b r1 (owner, 2026-11-18; base sizes his historical 2026-11-06 ruling): the 6in and 8in NOMINAL
    # pipe jacks of a furnace / HVAC exhaust vent pipe, as first-class types beside the generic 1.5-2in PIPE. Their
    # standard square flashing bases are 16in and 18in — the BASE, never the pipe diameter and never an XML polygon.
    # They bill the SAME category as the generic jack (one physical jack, PIPE_JACK_FLASH 1 EA); the size lives in the
    # label and the line's item text. Larger jacks are NOT declared: they stay a future feature, never a default.
    # The vent pipe's rain cap / cap & collar is NOT part of this record (it needs a category id of its own; deferred
    # by the owner's r1a decision, 2026-11-18).
    "PIPE_6":     AppurtType(BASE_FLASHED, 16.0, "PIPE_JACK_FLASH", "pipe jack flashing, 6in nominal pipe"),
    "PIPE_8":     AppurtType(BASE_FLASHED, 18.0, "PIPE_JACK_FLASH", "pipe jack flashing, 8in nominal pipe"),
    "CHIMNEY":    AppurtType(CURB_FLASHED, None, "CHIMNEY_FLASH",
                             "measured; an 18in IWS strip around the perimeter"),
    "SKYLIGHT":   AppurtType(CURB_FLASHED, None, "SKYLIGHT_FLASH",
                             "measured; an 18in IWS strip around the perimeter"),
}

# Things page 2 offers as a CATEGORY under "other" but which have no dropdown label of their own. They are
# reachable only as kind_label OTHER plus other_category, and that is a real scoping path on all three
# surfaces (page2.html: APPURTENANCE_CATEGORIES, "Defined ONCE and used by all three surfaces").
#
# VENT_CAP's 10in base is the figure Joseph gave on 2026-11-06 listing the standard flashing bases, and it is
# the right figure under BOTH readings of this id, which is why it is safe to set before v106.6h renames
# anything: as the Broan-style exhaust cap Xactimate means by "vent cap" it is a capped penetration with a
# base of its own; as the rain cap FRAME's comparison layer currently means by it, Joseph's rule is that it is
# "sized by the jack beneath it — no zone of its own, same hole", which is a base, not a bare clearance
# square. v106.6h settles the NAMES (VENT_CAP taking Xactimate's meaning, a new RAIN_CAP for the rain cap and
# collar); it does not change this geometry.
#
# The four measured ones are declared, not left to the default, so that the coverage check has teeth.
#
# FRAME AP-04a: VENT_CAP is no longer here — it moved to APPURTENANCE_TYPES above, unchanged, when it became a
# first-class type. It stays reachable as a CATEGORY too (the index below is built from both tables), so a saved
# OTHER + VENT_CAP row still resolves to the same 10in base-flashed record; appurtenance_review asks the user what
# such a row should be rather than reinterpreting it.
CATEGORY_ONLY_TYPES = {
    "ENDWALL_FLASH":    AppurtType(CURB_FLASHED, None, "ENDWALL_FLASH", "measured; a run, not a penetration"),
    "RIDGE_VENT":       AppurtType(CURB_FLASHED, None, "RIDGE_VENT", "measured; a run along the ridge"),
    "STEP_FLASH":       AppurtType(CURB_FLASHED, None, "STEP_FLASH", "measured; a run up a wall"),
    "TRANSITION_FLASH": AppurtType(CURB_FLASHED, None, "TRANSITION_FLASH",
                                   "measured; a run along a system boundary"),
}

# The second index. Built from the same records, so a type cannot be base-flashed by one key and
# curb-flashed by the other.
#
# FRAME AP-04b r1: ONE CATEGORY CAN NOW HAVE SEVERAL LABELS (PIPE, PIPE_6 and PIPE_8 all bill PIPE_JACK_FLASH), so the
# category index must say WHICH record a bare category means. It means the record whose label is that category's
# CANONICAL one — for PIPE_JACK_FLASH the generic PIPE, 10in — because that is what every saved OTHER + PIPE_JACK_FLASH
# row has always meant. A plain {category: record} comprehension is "last one wins": it would have re-pointed every such
# saved row at the 8in jack's 18in base without a word. The canonical label is named, and asserted below.
CATEGORY_CANONICAL_LABEL = {"PIPE_JACK_FLASH": "PIPE"}
APPURTENANCE_TYPES_BY_CATEGORY = {}
for _lab, _t in APPURTENANCE_TYPES.items():
    _canon = CATEGORY_CANONICAL_LABEL.get(_t.category)
    if _canon is not None and _lab != _canon:
        continue                                        # a sized variant: reachable by its LABEL only
    assert _t.category not in APPURTENANCE_TYPES_BY_CATEGORY, (
        f"category {_t.category!r} has two labels and no canonical one; name it in CATEGORY_CANONICAL_LABEL")
    APPURTENANCE_TYPES_BY_CATEGORY[_t.category] = _t
assert APPURTENANCE_TYPES_BY_CATEGORY["PIPE_JACK_FLASH"] is APPURTENANCE_TYPES["PIPE"], \
    "a bare PIPE_JACK_FLASH must keep meaning the generic 10in pipe jack"
del _lab, _t, _canon
for _cat, _t in CATEGORY_ONLY_TYPES.items():
    assert _cat == _t.category, f"category-only entry {_cat!r} declares category {_t.category!r}"
    assert _cat not in APPURTENANCE_TYPES_BY_CATEGORY, (
        f"{_cat!r} is already reachable through a label; declare it once, in APPURTENANCE_TYPES")
    APPURTENANCE_TYPES_BY_CATEGORY[_cat] = _t
del _cat, _t


def _norm(v) -> str:
    return str(v or "").strip().upper()


def resolve_type(appurt_type=None, category=None) -> Optional[AppurtType]:
    """The declared AppurtType for a row: by dropdown LABEL first, then by billing CATEGORY.

    This is the one resolver. A row saying OTHER carries no usable label, so its category is what names the
    physical thing — and a category with no label of its own (VENT_CAP) is reachable ONLY this way. Returns
    None when neither key is declared, which the callers below read as "unknown"."""
    t = APPURTENANCE_TYPES.get(_norm(appurt_type))
    if t is not None:
        return t
    return APPURTENANCE_TYPES_BY_CATEGORY.get(_norm(category))


def flashing_method(appurt_type: Optional[str] = None, category: Optional[str] = None) -> str:
    """How this item is flashed, which is what decides its disturbance footprint.

    An unknown type is CURB_FLASHED. See the module docstring for what that means for a dimensioned item
    (measured, the larger allowance) versus a point item (the bare allowance square)."""
    t = resolve_type(appurt_type, category)
    return t.flashing_method if t is not None else CURB_FLASHED


def standard_base_in(appurt_type: Optional[str] = None,
                     category: Optional[str] = None) -> Optional[float]:
    """The item's common flashing base size in inches, or None when it must be measured."""
    t = resolve_type(appurt_type, category)
    return t.standard_base_in if t is not None else None


def is_base_flashed(appurt_type: Optional[str] = None, category: Optional[str] = None) -> bool:
    return flashing_method(appurt_type, category) == BASE_FLASHED


def declared_types():
    """Every LABEL this table knows, sorted — for a gate that wants to enumerate rather than hard-code."""
    return tuple(sorted(APPURTENANCE_TYPES))


def declared_categories():
    """Every CATEGORY this table knows, sorted. A gate asserts page 2's offered list against this."""
    return tuple(sorted(APPURTENANCE_TYPES_BY_CATEGORY))


# FRAME AP-01a (owner decision B, 2026-11-15) — THE RUN CATEGORIES. These four bill a quantity ALONG A RUN (LF): a
# ridge vent along its ridge, step / endwall flashing along a wall, transition flashing along a pitch or system
# boundary. A single appurtenance — one penetration, one placed marker — is never one of them, so "OTHER + one of
# these" can only mean a mis-selection, and billing it as "<category> 1 EA" is incoherent (AUD-02: a 6in exhaust cap
# entered as Other -> Ridge vent billed RIDGE_VENT 1 EA, unreviewed, beside the ridge workflow's LF line).
# They stay DECLARED above, so a legacy row still resolves and nothing defaults silently; what they are not is
# OFFERABLE for a single item. Page 2's OTHER chooser is asserted equal to point_item_categories(), the packages
# route such a row to UNMAPPED instead of billing the run category, and appurtenance_review refuses it (blocking,
# not confirmable) until the user reclassifies the item. Their real LF workflows (ridge vents on the ridge, the
# edge-driven flashings) do not read this set and are unchanged.
RUN_CATEGORIES = frozenset({"ENDWALL_FLASH", "RIDGE_VENT", "STEP_FLASH", "TRANSITION_FLASH"})
assert RUN_CATEGORIES <= set(APPURTENANCE_TYPES_BY_CATEGORY), "every run category must stay declared"


def is_run_category(category) -> bool:
    """True when `category` is one of the four run (LF) categories a single appurtenance can never be."""
    return _norm(category) in RUN_CATEGORIES


def point_item_categories():
    """Every declared category a SINGLE appurtenance may carry, sorted — Page 2's OTHER chooser is asserted
    against this. The declared categories minus RUN_CATEGORIES."""
    return tuple(sorted(c for c in APPURTENANCE_TYPES_BY_CATEGORY if c not in RUN_CATEGORIES))


# A measurement this many times the type's standard base says the label is probably not what the item is.
# Joseph, 2026-11-07: "I can't have the program just accept a label from a user when it is obviously not even
# close ... Pershing should give a prompt or warning to confirm the label since the size suggests otherwise."
#
# WHY A WARNING IS NOT OPTIONAL HERE, and why sizing the zone from the measurement does not make it so.
# Taking the larger of base and measurement fixes the zone's EXTENT. It cannot fix its BORDER, because the
# border comes from the flashing method and the method comes from the label. Measured on Yager's F70, which
# is 24in x 46.3in and is plainly a chimney:
#       labelled PIPE / TURTLE / POWER_VENT (base-flashed, 6in a side) -> 14.64 SF
#       labelled CHIMNEY / SKYLIGHT        (curb-flashed, 21in a side) -> 25.8016 SF
# So a mislabel still under-scopes by 11.16 SF, 43%, with the extent already truthful. Only the user can
# correct a flashing method, so the only fix is to ask - which is what this threshold exists to trigger.
#
# WHY 2.0. It has to clear the ordinary case and catch the real one, and on the live fixtures it does: a
# genuine pipe jack's EagleView polygon runs a little over its nominal base (Devore F48 and Pershing F52 both
# measure 12in against a 10in standard, 1.2x) while the mislabels are nowhere near (F70 at 4.6x, Yager F71 at
# 7.8x, Pershing F54 at 13.8x). It is a WARNING threshold, never a billing one: the figure is already
# truthful whether or not this fires, so getting it slightly wrong costs noise rather than money. That is
# also why it is one number here rather than a per-package or per-type table.
MISLABEL_FACTOR = 2.0


def size_suggests_mislabel(appurt_type=None, category=None, width_ft=None, height_ft=None):
    """Does this item measure so much more than its declared type's standard base that the label is in doubt?

    Returns None when there is nothing to doubt - no declared type, no standard base (a curb-flashed item is
    measured by definition, so a large one says nothing), or no measurement (a hand-placed point states no
    size, so there is nothing to disagree with). Otherwise returns the facts a caller needs to say so:
    (standard_base_in, measured_in, factor), measured on whichever axis is worse."""
    t = resolve_type(appurt_type, category)
    if t is None or t.standard_base_in is None:
        return None
    return base_size_suggests_mislabel(t.standard_base_in, width_ft, height_ft)


def base_size_suggests_mislabel(standard_base_in, width_ft=None, height_ft=None):
    """size_suggests_mislabel's own test on a KNOWN standard base (FRAME WS03, Director v2.391 WS-K-05): split out
    so that geometry_core, which carries the base the router stamped but not the type, asks THIS function rather
    than re-deriving the factor test. Same arithmetic, same None cases, same triple; the factor is unchanged."""
    if standard_base_in is None:
        return None
    try:
        worst_ft = max(float(width_ft or 0.0), float(height_ft or 0.0))
    except (TypeError, ValueError):
        return None
    if worst_ft <= 0.0:
        return None
    measured_in = worst_ft * 12.0
    if measured_in < float(standard_base_in) * MISLABEL_FACTOR:
        return None
    return (standard_base_in, round(measured_in, 1), round(measured_in / float(standard_base_in), 1))


def mislabel_citation(mis):
    """The clause a package appends to a scope line's citation when size_suggests_mislabel fired.

    THE CATALOG OWNS THE WORDING, NOT THE PACKAGES. v106.6g2 first wrote this f-string three times - once
    on the coursed side, twice on the membrane side - and three copies of a sentence drift. What the
    catalog does NOT own is the decision to flag or where the clause lands: each package applies this to
    its own line, because which line carries an appurtenance differs by material (one on shake, up to three
    on a membrane) and that is the package's business. See the module docstring.

    Takes size_suggests_mislabel's triple, returns a clause that begins with '; ' so it concatenates onto
    an existing citation. Returns '' for None so a caller may append unconditionally."""
    if mis is None:
        return ""
    standard_in, measured_in, factor = mis
    return (f"; SIZE DOES NOT MATCH THE LABEL: measures {measured_in:g}in against a "
            f"{standard_in:g}in standard base ({factor:g}x) — confirm the type")


# =============================================================================================
# FRAME AP-04b r2 — THE VENT-PIPE RAIN CAP AND COLLAR: OPTIONAL COMPONENTS OF A 6 IN / 8 IN PIPE JACK
#
# Owner (2026-11-18 / 11-20): a furnace / HVAC vent pipe has its base flashing (the 6 in or 8 in nominal pipe jack
# above), a sliding / sealed collar and a rain cap. The cap and the cap-with-collar are OPTIONAL WORK ON THE SAME
# PENETRATION: never a second opening, never a footprint, never roof area, never ice & water or a membrane patch. They
# are chosen by the user on the jack's own marker, independently of whether the jack itself is replaced, and never
# preselected. A 6 in jack takes a 5 in or 6 in cap; an 8 in jack takes an 8 in cap. The collar is chosen only WITH a
# cap — there is no collar-only item. The generic 1.5-2 in PIPE and every other type take no component in AP-04b.
#
# One marker = one physical jack (pipe jacks are not linkable), so a valid choice bills AT MOST ONE line per marker:
# RAIN_CAP for the cap alone, RAIN_CAP_COLLAR for the cap with its collar — never both. The item text names the
# nominal cap size, so 5 in and 6 in caps never aggregate into one size-less line. Platform translation (which
# estimating program writes the collar inside the jack line, which writes it with the cap) is ARC-08's; these lines
# are the physical, platform-neutral required scope.
RAIN_CAP_CATEGORY = "RAIN_CAP"
RAIN_CAP_COLLAR_CATEGORY = "RAIN_CAP_COLLAR"
JACK_COMPONENT_CATEGORIES = (RAIN_CAP_CATEGORY, RAIN_CAP_COLLAR_CATEGORY)
JACK_COMPONENTS = {"PIPE_6": (5, 6), "PIPE_8": (8,)}       # jack type -> the nominal rain-cap sizes it takes, inches
assert set(JACK_COMPONENTS) <= set(APPURTENANCE_TYPES), "a component host must be a declared jack type"
assert all(APPURTENANCE_TYPES[t].category == "PIPE_JACK_FLASH" for t in JACK_COMPONENTS), "components ride on pipe jacks"
assert not set(JACK_COMPONENT_CATEGORIES) & set(APPURTENANCE_TYPES_BY_CATEGORY), \
    "a rain cap is a component, never an appurtenance type of its own (no footprint, no OTHER category)"

# The confirmed-selection row (`appurtenance_components`, one per marker with a rain cap). Exactly these keys.
COMPONENT_ROW_KEYS = ("marker_id", "source", "host_face_id", "jack_type", "rain_cap", "collar")
COMPONENT_SOURCES = ("XML", "USER")


class JackComponentError(ValueError):
    """A rain-cap / collar row that is not a valid choice on its marker. Raised before anything is billed."""


def rain_cap_sizes(jack_type) -> tuple:
    """The nominal rain-cap sizes (inches) a jack type takes; () for every type that takes none."""
    return JACK_COMPONENTS.get(_norm(jack_type), ())


def validate_component_row(row) -> dict:
    """The one shape check for an `appurtenance_components` row. Returns a normalized copy; RAISES JackComponentError
    (never a default, never a correction) on anything else: an unknown or missing key, an unknown source, a jack type
    that takes no rain cap, a cap size that jack does not take (an 8 in cap on a 6 in jack), a non-integer size, or a
    collar that is not a plain true / false."""
    if not isinstance(row, dict):
        raise JackComponentError(f"a rain-cap row must be a record; got {type(row).__name__}")
    keys = set(row)
    if keys != set(COMPONENT_ROW_KEYS):
        raise JackComponentError(f"a rain-cap row carries exactly {list(COMPONENT_ROW_KEYS)}; got {sorted(keys)}")
    mid, src, host = row["marker_id"], row["source"], row["host_face_id"]
    if not isinstance(mid, str) or not mid.strip() or not isinstance(host, str) or not host.strip():
        raise JackComponentError(f"a rain-cap row names its marker and host facet; got {mid!r} on {host!r}")
    if src not in COMPONENT_SOURCES:
        raise JackComponentError(f"rain-cap row {mid}: source must be one of {list(COMPONENT_SOURCES)}; got {src!r}")
    jt = row["jack_type"]
    if not isinstance(jt, str) or jt not in JACK_COMPONENTS:
        raise JackComponentError(f"rain-cap row {mid}: a rain cap is chosen only on a 6 in or 8 in pipe jack "
                                 f"({sorted(JACK_COMPONENTS)}); got {jt!r}")
    cap = row["rain_cap"]
    if isinstance(cap, bool) or not isinstance(cap, int) or cap not in JACK_COMPONENTS[jt]:
        raise JackComponentError(f"rain-cap row {mid}: a {jt} takes a rain cap of {list(JACK_COMPONENTS[jt])} in; "
                                 f"got {cap!r}")
    if not isinstance(row["collar"], bool):
        raise JackComponentError(f"rain-cap row {mid}: collar must be true or false; got {row['collar']!r}")
    return {"marker_id": mid, "source": src, "host_face_id": host, "jack_type": jt, "rain_cap": cap,
            "collar": row["collar"]}


def component_line(rain_cap: int, collar: bool):
    """(category_id, item text) for ONE marker's choice — the cap alone, or the cap with its collar; never both."""
    if collar:
        return RAIN_CAP_COLLAR_CATEGORY, f"Rain cap and collar – {int(rain_cap)} in"
    return RAIN_CAP_CATEGORY, f"Rain cap – {int(rain_cap)} in"


# =============================================================================================
# FRAME AP-04c r1 — CHIMNEY-TOP COMPONENTS: OPTIONAL R&R PARTS OWNED BY ONE PHYSICAL CHIMNEY
#
# Owner chimney-top rulings v3 (2026-11-21) with the v2 shroud-exclusivity ruling, under the Director's r1 contract:
#   * a FLUE CAP is its own item (never the vent-pipe rain cap): one physical flue cap = 1 EA, the user gives the count,
#     no size is asked;
#   * at most ONE CHIMNEY CHASE COVER per physical chimney (1 EA, a physical count, not a platform area unit);
#   * at most ONE CHIMNEY SHROUD per physical chimney (1 EA, `Chimney shroud`), and a shroud EXCLUDES every other
#     chimney-top part on that chimney — chase cover, flue caps, rain caps, rain caps and collars;
#   * a vent pipe routed through a chimney carries the SAME rain cap / rain cap and collar as AP-04b: the same two shared
#     categories, each entry its own nominal size (5, 6 or 8 in — the sizes AP-04b established) and 1 EA; never a pipe jack;
#   * every selected part is REMOVE & REPLACE (R&R); nothing is preselected, nothing follows from chimney flashing, and a
#     chimney-top part opens no roof (no carve, IWS, patch, membrane, counterflashing or area).
# One physical chimney may be several LINKED markers; linking unifies the HOST, not the quantities. So each marker holds
# its own explicit entries and the group is checked: each KIND of part (flue caps / chase cover / shroud / vent caps) is
# entered on at most ONE marker of a linked chimney — two markers both listing flue caps could describe the same caps twice,
# so that is refused, never summed and never guessed — and the shroud rule is judged over the whole group.
# The confirmed-selection rows are `chimney_top_components`, one per marker that carries chimney-top work.
CHIMNEY_HOST_TYPE = "CHIMNEY"
FLUE_CAP_CATEGORY = "FLUE_CAP"
CHASE_COVER_CATEGORY = "CHIMNEY_CHASE_COVER"
SHROUD_CATEGORY = "CHIMNEY_SHROUD"
CHIMNEY_TOP_CATEGORIES = (FLUE_CAP_CATEGORY, CHASE_COVER_CATEGORY, SHROUD_CATEGORY) + JACK_COMPONENT_CATEGORIES
FLUE_CAP_ITEM = "Flue cap"
CHASE_COVER_ITEM = "Chimney chase cover"
SHROUD_ITEM = "Chimney shroud"
# The nominal vent-pipe rain-cap sizes the catalog already knows (AP-04b), and no others: a larger size needs its own
# authorized catalog rule, never a substitute.
CHIMNEY_VENT_CAP_SIZES = tuple(sorted({s for _sizes in JACK_COMPONENTS.values() for s in _sizes}))
assert CHIMNEY_VENT_CAP_SIZES == (5, 6, 8), "the chimney-hosted rain cap sizes are exactly AP-04b's"
# The one operation of a selected chimney-top part in this build. The value is operation_dimension.R_AND_R (asserted by the
# AP-04c regression; this catalog module imports nothing from the comparison layer).
CHIMNEY_TOP_OPERATION = "R_AND_R"
CHIMNEY_TOP_ROW_KEYS = ("marker_id", "source", "host_face_id", "group", "flue_caps", "chase_cover", "shroud",
                        "vent_caps", "operation")
CHIMNEY_VENT_CAP_KEYS = ("rain_cap", "collar")
# The kinds a linked chimney may list on only ONE of its markers (the ownership rule above).
CHIMNEY_TOP_KINDS = ("flue caps", "chase cover", "shroud", "rain caps")
assert not set(CHIMNEY_TOP_CATEGORIES[:3]) & set(APPURTENANCE_TYPES_BY_CATEGORY), \
    "a chimney-top part is never an appurtenance type of its own (no footprint, no OTHER category)"


class ChimneyTopError(ValueError):
    """A chimney-top row (or group of rows) that is not a valid physical choice. Raised before anything is billed."""


def _is_count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def validate_chimney_top_row(row) -> dict:
    """The one shape check for a `chimney_top_components` row. Returns a normalized copy; RAISES ChimneyTopError (never a
    default, never a correction) on: an unknown or missing key, an unknown source, a flue-cap count that is not a whole
    number >= 0, a chase cover / shroud that is not a plain true / false, a rain-cap entry that is not exactly
    {rain_cap: 5 | 6 | 8, collar: true | false}, an operation other than R&R, or a row that holds no work at all."""
    if not isinstance(row, dict):
        raise ChimneyTopError(f"a chimney-top row must be a record; got {type(row).__name__}")
    if set(row) != set(CHIMNEY_TOP_ROW_KEYS):
        raise ChimneyTopError(f"a chimney-top row carries exactly {list(CHIMNEY_TOP_ROW_KEYS)}; got {sorted(row)}")
    mid, src, host, group = row["marker_id"], row["source"], row["host_face_id"], row["group"]
    for name, v in (("marker", mid), ("host facet", host), ("chimney group", group)):
        if not isinstance(v, str) or not v.strip():
            raise ChimneyTopError(f"a chimney-top row names its {name}; got {v!r} (marker {mid!r})")
    if src not in COMPONENT_SOURCES:
        raise ChimneyTopError(f"chimney-top marker {mid}: source must be one of {list(COMPONENT_SOURCES)}; got {src!r}")
    if not _is_count(row["flue_caps"]):
        raise ChimneyTopError(f"chimney-top marker {mid}: the flue-cap count must be a whole number of 0 or more; "
                              f"got {row['flue_caps']!r}")
    for k in ("chase_cover", "shroud"):
        if not isinstance(row[k], bool):
            raise ChimneyTopError(f"chimney-top marker {mid}: {k.replace('_', ' ')} must be true or false; got {row[k]!r}")
    vents = row["vent_caps"]
    if not isinstance(vents, list):
        raise ChimneyTopError(f"chimney-top marker {mid}: rain caps must be a list; got {type(vents).__name__}")
    out_vents = []
    for v in vents:
        if not isinstance(v, dict) or set(v) != set(CHIMNEY_VENT_CAP_KEYS):
            raise ChimneyTopError(f"chimney-top marker {mid}: a rain cap is exactly {list(CHIMNEY_VENT_CAP_KEYS)}; got {v!r}")
        cap = v["rain_cap"]
        if isinstance(cap, bool) or not isinstance(cap, int) or cap not in CHIMNEY_VENT_CAP_SIZES:
            raise ChimneyTopError(f"chimney-top marker {mid}: a rain cap through a chimney is {list(CHIMNEY_VENT_CAP_SIZES)} in "
                                  f"(no other size is in the catalog); got {cap!r}")
        if not isinstance(v["collar"], bool):
            raise ChimneyTopError(f"chimney-top marker {mid}: collar must be true or false; got {v['collar']!r}")
        out_vents.append({"rain_cap": cap, "collar": v["collar"]})
    if row["operation"] != CHIMNEY_TOP_OPERATION:
        raise ChimneyTopError(f"chimney-top marker {mid}: every selected chimney-top part is Remove & Replace "
                              f"({CHIMNEY_TOP_OPERATION}); got {row['operation']!r}")
    norm = {"marker_id": mid, "source": src, "host_face_id": host, "group": group, "flue_caps": row["flue_caps"],
            "chase_cover": row["chase_cover"], "shroud": row["shroud"], "vent_caps": out_vents,
            "operation": CHIMNEY_TOP_OPERATION}
    if not chimney_top_kinds(norm):
        raise ChimneyTopError(f"chimney-top marker {mid}: the row holds no chimney-top part (no work is sent as no row)")
    return norm


def chimney_top_kinds(row) -> tuple:
    """The KINDS of chimney-top part a (normalized) row holds, in CHIMNEY_TOP_KINDS order."""
    has = {"flue caps": row["flue_caps"] > 0, "chase cover": row["chase_cover"], "shroud": row["shroud"],
           "rain caps": bool(row["vent_caps"])}
    return tuple(k for k in CHIMNEY_TOP_KINDS if has[k])


def check_chimney_top_group(rows) -> None:
    """The physical-chimney rules over ALL the rows of ONE linked chimney (one group). RAISES ChimneyTopError when a kind
    of part is listed on two of its markers (it could be the same part twice), or when a shroud is listed together with any
    other chimney-top part anywhere on that chimney (or on two markers: at most one shroud)."""
    rows = list(rows)
    if not rows:
        return
    names = " + ".join(sorted({r["marker_id"] for r in rows}))
    for kind in CHIMNEY_TOP_KINDS:
        owners = sorted(r["marker_id"] for r in rows if kind in chimney_top_kinds(r))
        if len(owners) > 1:
            raise ChimneyTopError(f"chimney {names}: {kind} are listed on more than one of its linked markers "
                                  f"({', '.join(owners)}); one physical chimney's {kind} are entered on ONE marker, so no "
                                  f"part is counted twice")
    if any(r["shroud"] for r in rows):
        others = sorted({k for r in rows for k in chimney_top_kinds(r) if k != "shroud"})
        if others:
            raise ChimneyTopError(f"chimney {names}: a chimney shroud excludes every other chimney-top part, but "
                                  f"{', '.join(others)} are also listed on this chimney")


def chimney_top_lines(row):
    """[(category_id, item text, quantity EA)] for ONE normalized row: the flue caps as one line of the user's count, one
    chase cover, one shroud, and one line per rain cap (AP-04b's own category and words)."""
    out = []
    if row["flue_caps"] > 0:
        out.append((FLUE_CAP_CATEGORY, FLUE_CAP_ITEM, float(row["flue_caps"])))
    if row["chase_cover"]:
        out.append((CHASE_COVER_CATEGORY, CHASE_COVER_ITEM, 1.0))
    if row["shroud"]:
        out.append((SHROUD_CATEGORY, SHROUD_ITEM, 1.0))
    for v in row["vent_caps"]:
        cat, item = component_line(v["rain_cap"], v["collar"])
        out.append((cat, item, 1.0))
    return out


def chimney_top_category_on_other(kind_label, other_category) -> bool:
    """True when an OTHER item names a chimney-top category (FLUE_CAP, CHIMNEY_CHASE_COVER, CHIMNEY_SHROUD, RAIN_CAP,
    RAIN_CAP_COLLAR). Such an item would bill the part a SECOND way, through a roof-carving appurtenance footprint; it is
    refused (module2_assembly), and the page and the claim file never offer or accept it."""
    return _norm(kind_label) == "OTHER" and _norm(other_category) in CHIMNEY_TOP_CATEGORIES


# ---- FRAME AP-03 r1 (M2) — AN OTHER ITEM'S CATEGORY: ONLY ONE A SINGLE ITEM CAN BE -------------------------------------
# Page 2 offers an OTHER item exactly the single-item categories (point_item_categories()). A saved, restored or crafted
# row can carry anything else. The legacy RUN categories keep their own AP-01a review (is_run_category) and the
# chimney-top categories keep their AP-04c refusal (chimney_top_category_on_other). EVERY OTHER non-blank value — a
# field, membrane, ice & water, edge-driven (ridge / hip cap, starter, drip edge) or unknown id — is "not a category a
# single item can carry": appurtenance_review asks a question no confirmation answers, and module2_assembly bills the
# item as UNMAPPED, so nothing is ever charged under a borrowed material category and nothing is silently dropped. The
# category is matched exactly as Page 2 writes it (the ids, case and all); a blank category is legitimate ("unsure").
OTHER_CATEGORY_NOT_SINGLE_ITEM_WORDING = ("is not a category a single item can carry")


def other_category_not_single_item(kind_label, other_category) -> bool:
    """True when an OTHER item carries a non-blank category that is not a single-item category, not a legacy run
    category and not a chimney-top category (those two keep their own existing handling)."""
    if _norm(kind_label) != "OTHER":
        return False
    cat = str(other_category if other_category is not None else "").strip()
    if not cat or cat in point_item_categories():
        return False
    return not is_run_category(cat) and not chimney_top_category_on_other(kind_label, cat)
