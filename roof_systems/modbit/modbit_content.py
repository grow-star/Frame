#!/usr/bin/env python3
"""
roof_systems/modbit/modbit_content.py — what the MODBIT package SAYS (FRAME v106.4)
===================================================================================
The words that are modified bitumen's, registered with core/registry/package_content.py so that core's
machinery — the label map, Layer A's matcher — never names this material. Imported by modbit_categories.py,
so the bridge's one boot-helper line loads it on every page.

WHAT THIS MODULE DELIBERATELY DOES NOT REGISTER, and why each omission is a decline rather than a gap:

  * `texts` (sec3_title / method_explanation / felt_interlayment_callout) — NONE. §3 is a REPAIR argument,
    and a membrane facet has no repair scope to argue: patches are ruled out of scope (Joseph, 2026-11-01 —
    "we don't typically argue repairs"), so a MODBIT facet is scoped as a full replacement. There is no
    MODBIT repair argument to state, and inventing one would be writing a carrier argument Joseph has not
    made. The felt callout is a shake concept outright — a membrane has no interlayment. This is the same
    DECLINE as a non-coursed package omitting course_top_ft (v105.4): the package says what it cannot answer,
    and core must omit rather than raise.

  * `repair_entries` — NONE, for the same reason. The authored entries (S-1..S-3) argue detach-and-reset and
    install-only against R&R on a coursed covering; none of that reasoning transfers, and a wrong argument is
    worse than no argument.

So §3 stays wood shake's analysis on a mixed roof — correctly, because wood shake is the only registered
system with a repair argument. v106.4's renderer change must make that an OMISSION, not a raise.
"""
from package_content import BY_EVIDENCE, LOCAL_REPAIR, SECTION_REPLACEMENT, CarrierPattern, register_package_content
from modbit_categories import ADDITIONAL_BASE_SHEET_CATEGORY_ID, FIELD_CATEGORY_ID, PATCH_CATEGORY_ID, SYSTEM_ID
from modbit_categories import REPAIR_BASE_SHEET_CATEGORY_ID, REPAIR_CAP_SHEET_CATEGORY_ID   # FRAME MB-01b R4b r1
from modbit_categories import PARAPET_FLASHING_CATEGORY_ID                                  # FRAME MB-01b R5b r1
from modbit_categories import EDGE_STRIPPING_PLY_CATEGORY_ID                                # FRAME MB-01b Q4-EDGE r1
from modbit_categories import (VALLEY_BASE_SHEET_CATEGORY_ID, VALLEY_CAP_SHEET_CATEGORY_ID,  # FRAME MB-01b Q2-VALLEY r1
                               VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID)
from modbit_categories import CURB_FLASHING_CATEGORY_ID                                     # FRAME MB-01c / Q8-B r1

# ---- the label ------------------------------------------------------------------------------------------
DISPLAY_LABELS = {FIELD_CATEGORY_ID: "Modified bitumen field",
                  # FRAME v106.6: the repair patch. The system IS in the words, deliberately — a patch is
                  # made OF the membrane, and Finding 4's ruling is that FRAME writes the system into the
                  # text whenever the part is, so a MODBIT patch never merges with a TPO one.
                  PATCH_CATEGORY_ID: "Modified bitumen roof patch",
                  # FRAME MB-01b S1: the Owner-approved label, verbatim. The system is in the words (it is a membrane
                  # ply). NO carrier pattern is added for it below: no estimate data yet proves how carriers write an
                  # additional base sheet across platforms, so a carrier line is never auto-mapped to it (a user may
                  # still map one by hand on page 3, and the comparison then states it without agreement).
                  ADDITIONAL_BASE_SHEET_CATEGORY_ID: "Additional modified-bitumen base sheet",
                  # FRAME MB-01b R4b r1: the two field-repair layer plies (Owner Q2). Physical words only; NO carrier
                  # pattern is added below for either — no estimate evidence shows how carriers write a field-repair
                  # ply, so a carrier line is never auto-mapped to one (the comparison states them not compared).
                  REPAIR_BASE_SHEET_CATEGORY_ID: "Modified-bitumen field-repair base sheet",
                  REPAIR_CAP_SHEET_CATEGORY_ID: "Modified-bitumen field-repair cap sheet",
                  # FRAME MB-01b R5b r1: the parapet membrane flashing (Owner Q1 items 3-4; R5b build authorization). Physical
                  # words only; NO carrier pattern is added below — no estimate evidence verifies how carriers write it (the
                  # FLPB / FLPB6 selectors stay unmapped), so a carrier line is never auto-mapped to it and the comparison
                  # states it not compared.
                  PARAPET_FLASHING_CATEGORY_ID: "Modified-bitumen parapet flashing",
                  # FRAME MB-01b Q4-EDGE r1: the Method 2 stripping ply (Owner Q4). Physical words only; NO carrier pattern
                  # (no estimate evidence verifies how carriers write it), so the comparison states it not compared.
                  EDGE_STRIPPING_PLY_CATEGORY_ID: "Modified-bitumen edge stripping ply (cap sheet)",
                  # FRAME MB-01b Q2-VALLEY r1
                  VALLEY_BASE_SHEET_CATEGORY_ID: "Modified-bitumen valley base sheet",
                  VALLEY_CAP_SHEET_CATEGORY_ID: "Modified-bitumen valley cap sheet",
                  VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID: "Modified-bitumen field base sheet under the valley channel",
                  CURB_FLASHING_CATEGORY_ID: "Modified-bitumen curb flashing ply"}                # FRAME MB-01c / Q8-B r1

# ---- Package Contract item 10 — how a carrier writes this material --------------------------------------
# Joseph, binding: "Symbility (Cotality) have similar items but can be named different." So this matches the
# MATERIAL as written in prose, never a selector code.
#
# `field=True` makes this the least specific rule for the system: a carrier line that also names a specific
# component — a tear-off, a flashing, a pipe jack — is that component, not the field. That is what keeps
# "Tear off, haul and dispose of modified bitumen roofing" off the field line without a second pattern here.
#
# "modified bitumen" and "mod bit" only. NOT bare "bitumen": asphalt shingles are bituminous, and a pattern
# matching them would read an asphalt field line as MODBIT. NOT "SBS" or "APP" either — those are modifier
# chemistries Joseph has not ruled on, and a guess here mis-attributes a whole field line.
CARRIER_PATTERNS = (
    CarrierPattern(r"modified\s*bitumen|\bmod\.?\s*bit\b|\bmodbit\b", FIELD_CATEGORY_ID, True, "high", True),
)

# ---- FRAME IMPFIX26: what this package's required work is, in its own words. NO method, reason or reference is declared: none has been ruled, so
# none is printed. The field line alone does not say whether a facet is replaced, and the repair plies are also used by splices and overlaps, so
# both are read by their recorded provenance (BY_EVIDENCE; the field covering is read that way without a rule).
WORK = {
    "name": "modified bitumen",
    "rules": {(REPAIR_BASE_SHEET_CATEGORY_ID, "SQ"): BY_EVIDENCE, (REPAIR_CAP_SHEET_CATEGORY_ID, "SQ"): BY_EVIDENCE},
    "operations": {
        LOCAL_REPAIR: {"title": "Modified Bitumen Membrane Repair", "phrase": "localized modified bitumen membrane repair",
                       "callout_label": "Localized membrane repair"},
        SECTION_REPLACEMENT: {
            "title": "Modified Bitumen Slope Replacement",
            "phrase": "full replacement of one or more modified bitumen slopes",
            "callout_label": "Slope replacement",
            "replacement_note": (
                "The listed modified bitumen slope(s) are scoped for full replacement. The replacement quantity is the <strong>net facet "
                "area</strong> (penetrations and any exposed valley channel removed) in <strong>squares (SQ)</strong>. <strong>No waste "
                "factor</strong> and <strong>no repair or contingency multiplier</strong> have been applied to the replacement area.")},
    },
}

register_package_content(
    SYSTEM_ID,
    display_labels=DISPLAY_LABELS,
    carrier_patterns=CARRIER_PATTERNS,
    work=WORK,
)
