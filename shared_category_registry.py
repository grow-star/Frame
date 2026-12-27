#!/usr/bin/env python3
"""Shared Category Registry v1 — canonical production home.

Authority: Wood_Shake_Shared_Category_Registry_v1.md. This module is shared
infrastructure for Module 3 keying/comparison and Carrier Parser Part B.
"""

import hashlib
from typing import Mapping, Optional

# v58: POWER_VENT added (28 -> 29 ids). v74: DEBRIS_DISPOSAL, ROOFER_LABOR, EQUIPMENT, FLUE_CAP added
# (29 -> 33 ids) — a controlled operation guarded by the hash below. The constant was literally named
# REGISTRY_28, which became a lie the moment a 29th id landed, so it is now REGISTRY, with REGISTRY_28
# kept as a DEPRECATED ALIAS so every existing import keeps working byte-for-byte. Do not add ids to
# the alias. The four v74 ids are RECEIVE-ONLY (recognised on the carrier side, never emitted by the
# required scope) — the GENERAL_LABOR precedent. See PART 2 of the v74 build.
#
# FRAME v97 (Migration Plan Amendment A2 §1): THE REGISTRY IS TWO-TIER.
#   CORE_REGISTRY   the vocabulary every roof system can use (32 ids). Changes only deliberately.
#   package ids     each roof-system package OWNS its own ids and registers them at import
#                   (register_package_categories). wood_shake owns exactly one: its field-covering id.
#   REGISTRY        the COMPOSITE: core ∪ every registered package, kept sorted, updated IN PLACE so every
#                   module that bound it at import (`from shared_category_registry import REGISTRY_28`) sees
#                   the same object. With only wood_shake loaded it is today's 33 ids, exactly.
# Three hashes replace one, all from the UNCHANGED registry_fingerprint():
#   CORE_REGISTRY_HASH (pinned below), each package's own hash (pinned by the package),
#   composite_registry_hash() (moves when a package is added — correctly and visibly).
# REGISTRY_HASH is the LEGACY anchor (72dc2aee…). The composite equalled it with only wood_shake loaded until FRAME
# AP-04b r2, which added the two catalog-owned shared ids (CATALOG_SHARED_IDS, below; owner-approved Route B). What keeps
# historical claims verifiable is the receipt's OWN data, registry_fingerprint(LEGACY_REGISTRY_33) == REGISTRY_HASH,
# asserted permanently (two_tier_registry_regression, arc00_anchor_golden_regression); the wood-shake-only composite
# minus CATALOG_SHARED_IDS is still exactly the legacy 33 ids, and that is asserted too.
#
# BRIDGE 3 (Joseph 2026-10-29), retiring at Migration Plan step 4 with bridges 1 and 2: a package registers its
# ids by import side effect. The app imports its packages ONCE, in the bridge's shared boot helper, before any
# page Python runs. Read the registry before any package has registered and it RAISES (RegistryWiringError) —
# a short registry never fails quietly as a data problem downstream.
CORE_REGISTRY = (
    "APPURT_IWS","BOX_VENT","CHIMNEY_CHASE_COVER","CHIMNEY_FLASH","DEBRIS_DISPOSAL",
    "DRIP_EDGE","ENDWALL_FLASH","EQUIPMENT","FIELD_COVERING","FIELD_FELT",
    "FIELD_TEAROFF","FLUE_CAP","GABLE_CORNICE","GENERAL_LABOR","HIGH_SLOPE_CHARGE",
    "HIP_CAPS","IWS","PIPE_JACK_FLASH","POWER_VENT","RIDGE_CAPS",
    "RIDGE_HIP_CAP","RIDGE_VENT","ROOFER_LABOR","SKYLIGHT_FLASH",
    "STARTER","STEEP_CHARGE","STEP_FLASH","TRANSITION_FLASH","TURBINE_VENT",
    "UNMAPPED","VALLEY_METAL","VENT_CAP",
)
CORE_REGISTRY_SET = frozenset(CORE_REGISTRY)

# =============================================================================================
# FRAME v106.6 — THE POST-LEGACY SHARED TIER, and why it is a third tier rather than more core
#
# Joseph ruled on 2026-11-04 that the flat-roof appurtenance detail is the FLAT FAMILY'S, not one
# package's: "your proposals are good for the MODBIT and really for TPO and EPDM as well." Two of the ids
# it needs belong to NO system — counterflashing is metal (Finding 4: metal belongs to no system, so it
# must MERGE with the steep side's) and a skylight's own detach-and-reset is not roofing material at all.
#
# A package may only `use` ids it does not own, and until now that meant CORE ids. But CORE CANNOT GROW.
# `two_tier_registry_regression` asserts, in its own words, "COMPOSITE == LEGACY 72dc2aee… with only
# wood_shake loaded — PERMANENT (historical receipts verifiable)", and `registry_page_drift_gate` asserts
# the same equality for the live pages. Those receipts have gone to carriers. Adding an id to CORE_REGISTRY
# would retire that guarantee to record a line item, which is the wrong trade and Joseph made the call:
# keep the anchor.
#
# SO THE SHARED TIER IS OWNERLESS, AND IT IS LAZY. A shared id enters the composite REGISTRY only when a
# registered package declares it uses it — exactly as a package's own ids do. With only wood_shake loaded
# no package-declared shared id is used, so the composite is the legacy 72dc2aee plus only the catalog-owned ids
# (FRAME AP-04b r2), and the legacy receipt stands on its own data rather than on that equality.
#
# WHAT BELONGS HERE, and what does not. A shared id is one that more than one package legitimately emits
# AND whose lines must MERGE across them — which is the same physical test as Finding 4: the part is metal,
# or it is not roofing material at all, so it carries no system in its text. A part made OF the membrane
# (a patch, a curb flashing, a parapet flash) is the owning package's, because a MODBIT patch and a TPO
# patch are different materials and must NOT merge. That is why MODBIT's patch id is not here.
SHARED_REGISTRY = (
    "COUNTERFLASHING",      # metal lapping over a membrane's vertical termination. NOT `FLCAP` — that is a
                            # coping cap for the TOP of a parapet (Joseph, 2026-11-01, correcting QA).
    "SKYLIGHT_UNIT",        # the skylight ITSELF: detach-and-reset, or replace when it is damaged. Joseph,
                            # 2026-11-04: a skylight gets no counterflashing because a 4in curb has no room
                            # for one, so the unit comes off instead. Not SKYLIGHT_FLASH, which is the
                            # coursed side's flashing KIT and a different part.
    "RAIN_CAP",             # FRAME AP-04b r2: the rain cap on a 6in / 8in furnace / HVAC vent pipe (CATALOG-OWNED, below)
    "RAIN_CAP_COLLAR",      # FRAME AP-04b r2: that rain cap together with its collar, as ONE item (CATALOG-OWNED, below)
    "CHIMNEY_SHROUD",       # FRAME AP-04c r1: the decorative / protective shroud on top of a chimney (CATALOG-OWNED, below)
    # FRAME MB-01b R5a r1 (Owner build authorization 2026-11-27, D-R5a-2): the two wall-assembly parts. Both belong to no
    # system (Joseph: "Any system can use drip edge, termination bars, cap flashing"; a cant strip is a fibre / wood strip,
    # not membrane), so they are shared and enter the composite LAZILY, only when a package declares it uses them
    # (MODBIT does). CORE_REGISTRY, the legacy anchor, LEGACY_REGISTRY_33 and every package's owned-id hash are untouched;
    # composite_now == composite_r4b_r1a | {TERMINATION_BAR, CANT_STRIP} (mb01b_r5a_registry_successor).
    "TERMINATION_BAR",      # metal bar fastening the top of a membrane's vertical leg to the wall
    "CANT_STRIP",           # the strip that relieves the 90-degree roof-to-wall corner under the membrane
    # FRAME MB-01b R5b r1 (Owner build authorization 2026-11-27, "Yes": both new categories): the metal coping / cap flashing on
    # the top of a parapet (the `FLCAP` part noted above, distinct from COUNTERFLASHING). It belongs to no system ("metals are
    # metals"), so it is shared and enters the composite LAZILY, only when a package declares it uses it (MODBIT does). Its
    # operation (detach and reset the existing metal, or remove and replace) is the estimator's explicit choice (Owner Q-R5-3).
    # CORE_REGISTRY, the legacy anchor, LEGACY_REGISTRY_33 and every package's owned-id hash except MODBIT's (which moves only
    # for its own new owned id) are untouched; composite_now == composite_r5a_r1 | {COPING, MODBIT_PARAPET_FLASHING}
    # (mb01b_r5b_registry_successor).
    "COPING",               # metal coping / cap flashing at the top of a parapet wall
    # FRAME MB-01b Q4-EDGE r1 (Owner authorization 2026-12-01: the three proposed physical identities). Gutter apron is edge metal
    # that is NOT drip edge (Owner Q4: "drip edge OR gutter apron", one per run, never both); roofing mastic is the sealant run
    # along the metal (Owner Q4: `RFG SEAL`, LF — a reference only, no code mapped). Neither belongs to a system, so both are
    # shared and enter the composite LAZILY, only when a package declares it uses them (MODBIT does). CORE_REGISTRY, the legacy
    # anchor, LEGACY_REGISTRY_33 and every other package's owned-id hash are untouched; composite_now == composite_r3c_r1b |
    # {GUTTER_APRON, ROOFING_MASTIC, MODBIT_EDGE_STRIPPING_PLY} (mb01b_q4_registry_successor).
    "GUTTER_APRON",         # edge metal at a gutter line, distinct from drip edge (one metal per run)
    "ROOFING_MASTIC",       # roofing mastic sealing the membrane / metal edge, along the run (LF)
    # FRAME MB-01b Q5-LAYERS r1 (Owner dispatch 2026-12-03: the two proposed shared physical category identities). An ISO insulation
    # board and a cover board are not made of any covering's membrane and are recorded the same way under MODBIT, TPO or EPDM, so
    # both are shared and enter the composite LAZILY, only when a package declares it uses them (MODBIT does, for its confirmed
    # whole-facet board operations). Physical installed area in SF — no price, estimating code, carrier pattern or automatic
    # comparison (NOT COMPARED). Merge treatment is unruled, so both SPLIT (the default below). CORE_REGISTRY, the legacy anchor,
    # LEGACY_REGISTRY_33 and every package's owned-id hash are untouched; composite_now == composite_q2_valley_r1b |
    # {ROOF_COVER_BOARD, ROOF_ISO_INSULATION_BOARD} whenever MODBIT is registered (mb01b_q5_layers_r1_registry_successor).
    "ROOF_ISO_INSULATION_BOARD",   # rigid ISO (polyisocyanurate) roof insulation board, per installed layer (SF)
    "ROOF_COVER_BOARD",            # roof cover board over insulation / deck, per installed layer (SF)
    # FRAME MB-01c / Q8-A r1 (Owner Stage B authorization 2026-12-06; Director C1–C4): the three provisional shared physical
    # low-slope component identities. A roof drain, a pitch pocket and a custom-fabricated pan flashing are physical objects
    # recorded the same way on any low-slope covering, so they are shared and enter the composite LAZILY, only when a package
    # declares it uses them (MODBIT does, through low_slope_component_scope). 1 EA per confirmed piece / operation; no price,
    # estimating code or carrier pattern (NOT COMPARED). CORE_REGISTRY, the legacy anchor, LEGACY_REGISTRY_33 and every
    # package's owned-id hash are untouched; composite_now == composite_os_local_r1 | {ROOF_DRAIN, ROOF_PITCH_POCKET,
    # CUSTOM_PAN_FLASHING} whenever MODBIT is registered (mb01c_q8_shared_r1_registry_successor). A Q8 id is never a
    # single-item OTHER category: module2_assembly and the claim codec refuse it on an ordinary OTHER row.
    "ROOF_DRAIN",                  # roof drain hardware (body / clamping ring / strainer-dome, or the complete assembly), EA
    "ROOF_PITCH_POCKET",           # pitch pocket / pitch pan, complete assembly R&R when its flashing is impacted, EA
    "CUSTOM_PAN_FLASHING",         # custom-fabricated bonderized metal pan flashing at a junction, custom bid item, EA
    # FRAME MB-01c / Q8-B r1 (Owner Stage B implementation authorization 2026-12-09; Director A01–A04; D1 / D2-PROFILES): the three
    # further shared physical low-slope identities. A scupper, a roof curb and the wood nailers that raise a curb are physical
    # objects recorded the same way on any low-slope covering (a future TPO / EPDM package reuses them), so they are shared and
    # enter the composite LAZILY, only when a package declares it uses them (MODBIT does, through low_slope_component_scope). No
    # price, estimating code or carrier pattern (NOT COMPARED). CORE_REGISTRY, the legacy anchor, LEGACY_REGISTRY_33 and every
    # package's owned-id hash except MODBIT's (its one owned curb-flashing ply id) are untouched; composite_now ==
    # composite_q8a_r1 | {ROOF_SCUPPER, ROOF_CURB, ROOF_CURB_WOOD_NAILER, MODBIT_CURB_FLASHING} whenever MODBIT is registered
    # (mb01c_q8b_r1_registry_successor). Never a single-item OTHER category (module2_assembly, the claim codec and page 2 refuse it).
    "ROOF_SCUPPER",                # scupper hardware (through-wall / parapet or roof edge), D&R or R&R, 1 EA
    "ROOF_CURB",                   # site-built curb rebuild lumber: on-edge frame INSTALL / R_AND_R and measured REMOVE, by size, LF or BF (D6)
    "ROOF_CURB_WOOD_NAILER",       # wood nailers raising a sound curb to its required minimum, and a rebuild's flat finishing courses:
                                   # LF (1x2, 2x2) or BF (1x4, 2x4)
)
SHARED_REGISTRY_SET = frozenset(SHARED_REGISTRY)
_SHARED_IN_USE = set()    # shared ids some registered package declared — the ONLY route into REGISTRY

# =============================================================================================
# FRAME AP-04b r2 — CATALOG-OWNED SHARED IDS (owner authorization 2026-11-20, "Yes. I approve of this build";
# the Director's registry Route B). The vent-pipe RAIN CAP and RAIN CAP + COLLAR belong to the shared appurtenance
# catalog (appurtenance_types.JACK_COMPONENTS), never to a roof-system package: they are metal parts on a pipe jack,
# they disturb no roof covering, and the same choice must produce the same line on any covering. So no package
# declares them in `uses` (every package file stays byte-identical); instead they enter the registry, like every
# shared id, LAZILY — the moment ANY package registers. With no package registered the registry still raises.
#
# WHAT MOVES, AND WHAT DOES NOT. CORE_REGISTRY, CORE_REGISTRY_HASH, the legacy REGISTRY_HASH 72dc2aee… and the
# historical LEGACY_REGISTRY_33 receipt are untouched, and so is every package's owned-id hash. Only the CURRENT
# composite grows, by exactly these two ids: composite_now == composite_before ∪ CATALOG_SHARED_IDS, which the
# regressions assert set for set (registry_fingerprint(composite_now − CATALOG_SHARED_IDS) is the r1d value).
# They are NOT VENT_CAP (the Broan-style exhaust cap), NOT FLUE_CAP (the chimney-top item, AP-04c) and NOT
# PIPE_JACK_FLASH (the base flashing): reusing any of those would let a carrier line agree with the wrong part.
#
# FRAME AP-04c r1 (Owner chimney-top rulings v3, 2026-11-21; the Director's r1 contract): ONE more catalog-owned shared id,
# CHIMNEY_SHROUD — the chimney shroud, a distinct physical chimney-top part (max one per physical chimney, exclusive of every
# other chimney-top accessory). The other chimney-top parts reuse ids that already exist: CORE FLUE_CAP and
# CHIMNEY_CHASE_COVER, and the shared RAIN_CAP / RAIN_CAP_COLLAR (the SAME vent-pipe assembly, routed through a chimney).
# The same proof as r2: composite_now == composite_r2c ∪ {CHIMNEY_SHROUD}; CORE, the legacy anchor, LEGACY_REGISTRY_33 and
# every package hash are untouched (ap04c_r1_registry_successor).
CATALOG_SHARED_IDS = ("RAIN_CAP", "RAIN_CAP_COLLAR", "CHIMNEY_SHROUD")
assert set(CATALOG_SHARED_IDS) <= SHARED_REGISTRY_SET, "a catalog-owned id must be a shared id"

# The tier's WORDS live with its ids, and they are lazy in exactly the same way. QA put these in core's
# label map first and the page-drift gate caught it within the hour: with only wood shake loaded the label
# map then held two keys the registry did not, and "every page-side copy equals the composite registry" is
# the whole point of that gate. A label that exists for an id that does not is the same drift in miniature.
SHARED_DISPLAY_LABELS = {
    "COUNTERFLASHING": "Counterflashing",
    "SKYLIGHT_UNIT": "Skylight (detach and reset, or replace)",
    "RAIN_CAP": "Rain cap",                                  # FRAME AP-04b r2
    "RAIN_CAP_COLLAR": "Rain cap and collar",                # FRAME AP-04b r2
    "CHIMNEY_SHROUD": "Chimney shroud",                      # FRAME AP-04c r1
    "TERMINATION_BAR": "Termination bar",                    # FRAME MB-01b R5a r1
    "CANT_STRIP": "Cant strip",                              # FRAME MB-01b R5a r1
    "COPING": "Coping / cap flashing",                       # FRAME MB-01b R5b r1
    "GUTTER_APRON": "Gutter apron",                          # FRAME MB-01b Q4-EDGE r1
    "ROOFING_MASTIC": "Roofing mastic",                      # FRAME MB-01b Q4-EDGE r1
    "ROOF_ISO_INSULATION_BOARD": "ISO insulation board",     # FRAME MB-01b Q5-LAYERS r1
    "ROOF_COVER_BOARD": "Cover board",                       # FRAME MB-01b Q5-LAYERS r1
    "ROOF_DRAIN": "Roof drain",                              # FRAME MB-01c / Q8-A r1
    "ROOF_PITCH_POCKET": "Pitch pocket",                     # FRAME MB-01c / Q8-A r1
    "CUSTOM_PAN_FLASHING": "Custom pan flashing",            # FRAME MB-01c / Q8-A r1
    "ROOF_SCUPPER": "Scupper",                               # FRAME MB-01c / Q8-B r1
    "ROOF_CURB": "Roof curb",                                # FRAME MB-01c / Q8-B r1
    "ROOF_CURB_WOOD_NAILER": "Curb wood nailer",             # FRAME MB-01c / Q8-B r1
}


def shared_labels_in_use():
    """{id: label} for the shared ids a registered package actually declared — empty when none has."""
    return {c: SHARED_DISPLAY_LABELS[c] for c in sorted(_SHARED_IN_USE) if c in SHARED_DISPLAY_LABELS}


# FRAME MB-01c / Q8-A r1 (r1a §6.3; Director D2, Option A) — THE ONE PACKAGE-NEUTRAL (kind, part, operation) LINE CONTRACT for
# shared low-slope hardware. Core decides WHETHER a part is billed (decision tables, confirmation, gate); the covering's adapter
# (package operation low_slope_component_scope) MATERIALIZES the requested line from this table; core then validates the returned
# line against this same table. The item text is a function of (kind, part, operation) only and is never parsed. 1 EA per piece /
# operation, gate CONFIRM, no estimating code, no price; material_profile_id is the declaring package. No package-specific copy.
_LOW_SLOPE_OP_WORDS = {"D_AND_R": "detach and reset", "R_AND_R": "remove and replace", "INSTALL": "install (required new piece)"}
_LOW_SLOPE_PART_WORDS = {"BODY": "drain body", "RING": "clamping ring", "STRAINER": "strainer / dome"}
LOW_SLOPE_LINE_TABLE = {}
for _p in ("BODY", "RING", "STRAINER"):
    for _o in ("D_AND_R", "R_AND_R"):
        LOW_SLOPE_LINE_TABLE[("DRAIN", _p, _o)] = ("ROOF_DRAIN", f"Roof drain — {_LOW_SLOPE_PART_WORDS[_p]} — {_LOW_SLOPE_OP_WORDS[_o]}")
LOW_SLOPE_LINE_TABLE[("DRAIN", "COMPLETE", "R_AND_R")] = (
    "ROOF_DRAIN", "Roof drain — complete assembly (body, clamping ring, strainer / dome) — remove and replace")
LOW_SLOPE_LINE_TABLE[("PITCH_POCKET", "POCKET", "R_AND_R")] = ("ROOF_PITCH_POCKET", "Pitch pocket — complete assembly — remove and replace")
for _o in ("R_AND_R", "D_AND_R", "INSTALL"):
    LOW_SLOPE_LINE_TABLE[("CUSTOM_PAN", "PAN", _o)] = (
        "CUSTOM_PAN_FLASHING", f"Custom-fabricated bonderized metal pan flashing — {_LOW_SLOPE_OP_WORDS[_o]} — custom bid item")
del _p, _o
LOW_SLOPE_LINE_CITATION = ("Owner Q8 shared low-slope component ruling (MB-01c / Q8-A r1): 1 EA per confirmed piece / operation; "
                           "not compared line for line; no price")


def low_slope_line_spec(kind, part, operation):
    """(category_id, item) for ONE shared low-slope hardware line, or KeyError naming the triple: the table is finite and nothing
    outside it is ever billed (FRAME MB-01c / Q8-A r1, Director D2)."""
    key = (str(kind), str(part), str(operation))
    if key not in LOW_SLOPE_LINE_TABLE:
        raise KeyError(f"FRAME: no shared low-slope line exists for {key}; the (kind, part, operation) table is finite")
    return LOW_SLOPE_LINE_TABLE[key]


def low_slope_line_problems(line, kind, part, operation, system_id):
    """[] when `line` is EXACTLY the table's line for (kind, part, operation) under `system_id`; otherwise the named differences.
    Core's validation of an adapter's materialized line (D2): identity, qty 1 EA, gate, no code, the declaring material."""
    try:
        cat, item = low_slope_line_spec(kind, part, operation)
    except KeyError as exc:
        return [str(exc)]
    out = []
    for name, want in (("category_id", cat), ("item", item), ("unit", "EA"), ("gate", "CONFIRM"), ("xact_code", None),
                       ("material_profile_id", system_id), ("citation", LOW_SLOPE_LINE_CITATION)):
        got = getattr(line, name, "<absent>")
        if got != want:
            out.append(f"{name} {got!r} != {want!r}")
    q = getattr(line, "qty", None)
    if isinstance(q, bool) or not isinstance(q, (int, float)) or float(q) != 1.0:
        out.append(f"qty {q!r} != 1")
    return out


# FRAME MB-01c / Q8-B r1 (Director D1 / D2-PROFILES / A01–A04; Stage A §5) — THE SECOND, TYPED LINE CONTRACT for the scupper and curb
# kinds. The Q8-A table and its 1 EA validator above are untouched (byte-identical); a B line is validated ONLY here. Core decides
# whether and how much (decision tables, its own quantity oracle, confirmation, gate); the covering's adapter materializes the line
# from this table with core's requested quantity; core validates the returned line against this same table: exact category, item,
# unit, quantity, gate CONFIRM, no estimating code, the declaring material and this citation. A wood nailer's unit follows its
# canonical profile (D2-PROFILES: LF for 1x2 / 2x2, BF for 1x4 / 2x4) and is never a free choice; a curb-flashing ply is the
# DECLARING package's own declared ply id (declare_low_slope_ply_category), in SQ. No price, no carrier pattern, no mapping.
LOW_SLOPE_NAILER_PROFILES = {   # profile -> (nominal thickness in, nominal width in, actual course gain in, released unit)
    "1X2": (1, 2, "0.75", "LF"), "2X2": (2, 2, "1.5", "LF"), "1X4": (1, 4, "0.75", "BF"), "2X4": (2, 4, "1.5", "BF")}
_LOW_SLOPE_NAILER_WORDS = {"1X2": "1×2", "2X2": "2×2", "1X4": "1×4", "2X4": "2×4"}
LOW_SLOPE_PLY = "<declared curb-flashing ply>"     # the table's marker for the declaring package's own ply id
LOW_SLOPE_B_LINE_TABLE = {}     # (kind, part, operation) -> (category_id | LOW_SLOPE_PLY, unit, item)
for _o in ("D_AND_R", "R_AND_R"):
    LOW_SLOPE_B_LINE_TABLE[("SCUPPER", "THROUGH_WALL", _o)] = (
        "ROOF_SCUPPER", "EA", f"Scupper — through-wall / parapet — {_LOW_SLOPE_OP_WORDS[_o]}")
    LOW_SLOPE_B_LINE_TABLE[("SCUPPER", "ROOF_EDGE", _o)] = ("ROOF_SCUPPER", "EA", f"Scupper — roof edge — {_LOW_SLOPE_OP_WORDS[_o]}")
    LOW_SLOPE_B_LINE_TABLE[("CURB", "OCCUPANT_SKYLIGHT", _o)] = (
        "SKYLIGHT_UNIT", "EA", f"Skylight on roof curb — {_LOW_SLOPE_OP_WORDS[_o]}")
# FRAME MB-01c / Q8-B D6 (Owner 2026-12-11): there is NO generic curb construction item (the former CURB / CURB / R_AND_R 1 EA entry
# is gone). Curb flashing is the membrane; building a curb is lumber. A deteriorated existing SITE-BUILT WOODEN curb is rebuilt from
# its measured lumber: the old stock removed by profile, a new on-edge picture frame and flat finishing courses, with like-for-like
# regular lumber of one profile on one curb paired as remove-and-replace (Owner: "you can do R&R of regular lumber"). This stock, its
# units and these typed parts are SHARED and package-neutral (Owner: "a shared feature with many flat roof packages"); a package only
# materializes them at core's quantity. Internal physical takeoff only: the selectors, units, inclusions and prices of the larger
# stock, the removal and the remove-and-replace lines are UNVERIFIED (no mapping, no price).
LOW_SLOPE_WOOD_PROFILES = {     # profile -> (nominal thickness in, nominal width in, released unit): every curb lumber profile
    "1X2": (1, 2, "LF"), "2X2": (2, 2, "LF"), "1X4": (1, 4, "BF"), "2X4": (2, 4, "BF"),
    "2X6": (2, 6, "BF"), "2X8": (2, 8, "BF"), "2X10": (2, 10, "BF"), "2X12": (2, 12, "BF")}
LOW_SLOPE_FRAME_STOCK = {       # on-edge picture-frame stock -> its standard dressed on-edge height (in), exact decimal text
    "2X4": "3.5", "2X6": "5.5", "2X8": "7.25", "2X10": "9.25", "2X12": "11.25"}
LOW_SLOPE_FINISH_FAMILIES = {   # flat finishing family -> (thick 2x profile, thin 1x profile); D5 thick-first, at most one 1x course
    "MIXED_2": ("2X2", "1X2"), "MIXED_4": ("2X4", "1X4")}
_LOW_SLOPE_WOOD_WORDS = {p: p.replace("X", "×") for p in LOW_SLOPE_WOOD_PROFILES}
_LOW_SLOPE_WOOD_OP_WORDS = {"INSTALL": "install", "R_AND_R": "remove and replace (like-for-like)", "REMOVE": "remove"}
for _p, (_t, _w, _g, _u) in LOW_SLOPE_NAILER_PROFILES.items():
    LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_NAILER_" + _p, "INSTALL")] = (
        "ROOF_CURB_WOOD_NAILER", _u, f"Curb raise — {_LOW_SLOPE_NAILER_WORDS[_p]} wood nailer — install ({_u})")
for _p in LOW_SLOPE_FRAME_STOCK:
    for _o in ("INSTALL", "R_AND_R"):
        _u = LOW_SLOPE_WOOD_PROFILES[_p][2]
        LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_FRAME_" + _p, _o)] = (
            "ROOF_CURB", _u, f"Curb rebuild — {_LOW_SLOPE_WOOD_WORDS[_p]} on-edge frame — {_LOW_SLOPE_WOOD_OP_WORDS[_o]} ({_u})")
for _p, (_t, _w, _u) in LOW_SLOPE_WOOD_PROFILES.items():
    LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_REMOVE_" + _p, "REMOVE")] = (
        "ROOF_CURB", _u, f"Curb rebuild — existing {_LOW_SLOPE_WOOD_WORDS[_p]} curb lumber — remove ({_u})")
for _p in sorted({x for fam in LOW_SLOPE_FINISH_FAMILIES.values() for x in fam}, key=list(LOW_SLOPE_WOOD_PROFILES).index):
    for _o in ("INSTALL", "R_AND_R"):
        _u = LOW_SLOPE_WOOD_PROFILES[_p][2]
        LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_FINISH_" + _p, _o)] = (
            "ROOF_CURB_WOOD_NAILER", _u,
            f"Curb rebuild — {_LOW_SLOPE_WOOD_WORDS[_p]} flat finishing course — {_LOW_SLOPE_WOOD_OP_WORDS[_o]} ({_u})")
LOW_SLOPE_B_LINE_TABLE[("CURB", "BASE_PLY", "R_AND_R")] = (
    LOW_SLOPE_PLY, "SQ", "Curb flashing — base ply — full curb height plus roof lap — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CAP_PLY", "R_AND_R")] = (
    LOW_SLOPE_PLY, "SQ", "Curb flashing — cap ply — full curb height plus roof lap — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CANT", "R_AND_R")] = ("CANT_STRIP", "LF", "Cant strip at roof curb — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CANT", "INSTALL")] = (
    "CANT_STRIP", "LF", "Cant strip at roof curb — install (no existing cant)")
del _p, _o, _t, _w, _g, _u
LOW_SLOPE_B_LINE_CITATION = ("Owner Q8 shared low-slope component ruling (MB-01c / Q8-B r1: scupper, curb, curb flashing, wood-nailer "
                             "raise, occupant): physical scope; not compared line for line; no price")
_LOW_SLOPE_PLY_CATEGORY = {}    # system_id -> its declared curb-flashing ply id (one of its own owned, non-field ids)


def declare_low_slope_ply_category(system_id, category_id):
    """Called BY a package at import (after register_package_categories): the ONE owned id its curb-flashing base / cap plies bill
    under. RAISES unless the id is one the package owns and is not its field covering; an identical re-declaration is idempotent."""
    owned = _PACKAGE_OWNED.get(system_id)
    if owned is None:
        raise ValueError(f"{system_id}: declare its categories before its curb-flashing ply id")
    if category_id not in owned or category_id == _PACKAGE_FIELD.get(system_id):
        raise ValueError(f"{system_id}: curb-flashing ply id {category_id!r} must be one of its own non-field ids {list(owned)}")
    prior = _LOW_SLOPE_PLY_CATEGORY.get(system_id)
    if prior is not None and prior != category_id:
        raise ValueError(f"{system_id}: already declared {prior!r} as its curb-flashing ply id")
    _LOW_SLOPE_PLY_CATEGORY[system_id] = category_id


def low_slope_ply_category(system_id):
    """The declared curb-flashing ply id of `system_id`, or None when the package declared none."""
    return _LOW_SLOPE_PLY_CATEGORY.get(str(system_id))


def low_slope_b_line_spec(kind, part, operation, system_id=None):
    """(category_id, unit, item) for ONE Q8-B line, or KeyError naming the triple. A ply's category is `system_id`'s declared ply
    id (KeyError when it declared none)."""
    key = (str(kind), str(part), str(operation))
    if key not in LOW_SLOPE_B_LINE_TABLE:
        raise KeyError(f"FRAME: no Q8-B low-slope line exists for {key}; the (kind, part, operation) table is finite")
    cat, unit, item = LOW_SLOPE_B_LINE_TABLE[key]
    if cat == LOW_SLOPE_PLY:
        cat = low_slope_ply_category(system_id)
        if cat is None:
            raise KeyError(f"FRAME: {system_id!r} declares no curb-flashing ply id; {key} cannot be billed under it")
    return cat, unit, item


def low_slope_b_line_problems(line, kind, part, operation, system_id, quantity):
    """[] when `line` is EXACTLY the Q8-B table's line for (kind, part, operation) under `system_id` with core's `quantity` (1 for an
    EA line); otherwise the named differences (wrong category / item / unit / quantity / gate / code / material / citation)."""
    try:
        cat, unit, item = low_slope_b_line_spec(kind, part, operation, system_id)
    except KeyError as exc:
        return [str(exc)]
    out = []
    for name, want in (("category_id", cat), ("item", item), ("unit", unit), ("gate", "CONFIRM"), ("xact_code", None),
                       ("material_profile_id", system_id), ("citation", LOW_SLOPE_B_LINE_CITATION)):
        got = getattr(line, name, "<absent>")
        if got != want:
            out.append(f"{name} {got!r} != {want!r}")
    q = getattr(line, "qty", None)
    if isinstance(q, bool) or not isinstance(q, (int, float)) or isinstance(quantity, bool) \
            or not isinstance(quantity, (int, float)) or float(q) != float(quantity):
        out.append(f"qty {q!r} != {quantity!r}")
    return out


CORE_REGISTRY_HASH = "7a86a944c0652eb49e15875e9d9adc1c4cc5bc4d53ba3d90bf18f7855ec32d62"
REGISTRY_HASH = "72dc2aee2f78e7e90eda4d4a1c437f4730c922255135371a390cf73931f83da6"   # LEGACY anchor (v74-v96)
LEGACY_REGISTRY_HASH = REGISTRY_HASH

# FRAME v106.6f — THE HISTORICAL RECEIPT NOW STANDS ON ITS OWN DATA. FRAME ARC-04a: that data, the LEGACY_REGISTRY_33
# tuple, now lives in verification/legacy_registry_receipt.py — moved byte-for-byte with the v106.6f rationale, its
# 33 ids and order unchanged. No production code ever read it (the purity gate classed it UNREFERENCED); it is the
# historical receipt a v74-v96 claim is verified against, which is a verification fixture's job, and shipped here it was
# the one material-term site in this module. REGISTRY_HASH / LEGACY_REGISTRY_HASH above stay: they are live (the
# carrier parser and manual entry read REGISTRY_HASH), and registry_fingerprint(LEGACY_REGISTRY_33) == REGISTRY_HASH
# is still asserted, permanently, by two_tier_registry_regression and arc00_anchor_golden_regression.


def registry_fingerprint(ids):
    data = "".join(x + "\n" for x in sorted(set(ids)))
    return hashlib.sha256(data.encode()).hexdigest()


class RegistryWiringError(LookupError):
    """The category registry was read before any roof-system package registered its ids. This is a WIRING
    error, never a data error, and the message says how to fix it."""


def _no_package_error():
    return RegistryWiringError(
        "FRAME wiring: no roof-system package has registered its category ids with shared_category_registry, "
        "so the registry holds only the core vocabulary and would silently miss every package-owned id. This "
        "is missing wiring, not a data problem. Fix: import the installed packages' category modules (the "
        "bridge's shared boot helper does this for every page; a script must import one itself, e.g. any "
        "deploy/roof_systems/<system>/<system>_categories.py) before reading the registry.")


_PACKAGE_OWNED = {}       # system_id -> tuple of ids it owns
_PACKAGE_USES = {}        # system_id -> tuple of core ids it declares it uses
_PACKAGE_HASHES = {}      # system_id -> registry_fingerprint(owned ids)
_PACKAGE_FIELD = {}       # system_id -> its DECLARED field-covering id (FRAME v98)


def _guard():
    if not _PACKAGE_OWNED:
        raise _no_package_error()


class _CompositeList(list):
    """REGISTRY: a real list (and REGISTRY_28 is the SAME object), guarded so that reading it with no package
    registered raises instead of returning the short core-only list."""
    def __contains__(self, x): _guard(); return list.__contains__(self, x)
    def __iter__(self): _guard(); return list.__iter__(self)
    def __len__(self): _guard(); return list.__len__(self)
    def __getitem__(self, i): _guard(); return list.__getitem__(self, i)
    def __reversed__(self): _guard(); return list.__reversed__(self)
    def __eq__(self, o): _guard(); return list.__eq__(self, o)
    def __ne__(self, o): _guard(); return list.__ne__(self, o)
    def index(self, *a): _guard(); return list.index(self, *a)
    def count(self, x): _guard(); return list.count(self, x)
    def copy(self): _guard(); return list(list.__iter__(self))
    def __add__(self, o): _guard(); return list(list.__iter__(self)) + list(o)
    def __radd__(self, o): _guard(); return list(o) + list(list.__iter__(self))
    __hash__ = None


class _CompositeSet(set):
    """REGISTRY_SET: a real set, guarded the same way. The comparison/operator overrides matter because
    `plain_set <= REGISTRY_SET` calls this subclass's reflected method first."""
    def __contains__(self, x): _guard(); return set.__contains__(self, x)
    def __iter__(self): _guard(); return set.__iter__(self)
    def __len__(self): _guard(); return set.__len__(self)
    def __eq__(self, o): _guard(); return set.__eq__(self, o)
    def __ne__(self, o): _guard(); return set.__ne__(self, o)
    def __le__(self, o): _guard(); return set.__le__(self, o)
    def __lt__(self, o): _guard(); return set.__lt__(self, o)
    def __ge__(self, o): _guard(); return set.__ge__(self, o)
    def __gt__(self, o): _guard(); return set.__gt__(self, o)
    def __and__(self, o): _guard(); return set(set.__iter__(self)) & set(o)
    def __or__(self, o): _guard(); return set(set.__iter__(self)) | set(o)
    def __sub__(self, o): _guard(); return set(set.__iter__(self)) - set(o)
    def __xor__(self, o): _guard(); return set(set.__iter__(self)) ^ set(o)
    def __rand__(self, o): _guard(); return set(o) & set(set.__iter__(self))
    def __ror__(self, o): _guard(); return set(o) | set(set.__iter__(self))
    def __rsub__(self, o): _guard(); return set(o) - set(set.__iter__(self))
    def __rxor__(self, o): _guard(); return set(o) ^ set(set.__iter__(self))
    def issubset(self, o): _guard(); return set.issubset(self, o)
    def issuperset(self, o): _guard(); return set.issuperset(self, o)
    def isdisjoint(self, o): _guard(); return set.isdisjoint(self, o)
    def union(self, *o): _guard(); return set(set.__iter__(self)).union(*o)
    def intersection(self, *o): _guard(); return set(set.__iter__(self)).intersection(*o)
    def difference(self, *o): _guard(); return set(set.__iter__(self)).difference(*o)
    def copy(self): _guard(); return set(set.__iter__(self))
    __hash__ = None


REGISTRY = _CompositeList(sorted(CORE_REGISTRY))
REGISTRY_28 = REGISTRY          # DEPRECATED ALIAS — the name is historical; there are 33 ids now.
REGISTRY_SET = _CompositeSet(CORE_REGISTRY)


def _rebuild():
    # FRAME v106.6: core, plus every registered package's OWN ids, plus only those SHARED ids a registered
    # package declared it uses. The shared tier is lazy by construction — with no package using one, the
    # composite is bit-for-bit what it was before the tier existed, which is what keeps the legacy anchor
    # literally true rather than restated.
    ids = sorted(CORE_REGISTRY_SET.union(_SHARED_IN_USE, *[set(v) for v in _PACKAGE_OWNED.values()]))
    list.__init__(REGISTRY, ids)                     # IN PLACE: every module's bound reference sees it
    set.clear(REGISTRY_SET); set.update(REGISTRY_SET, ids)


def register_package_categories(system_id, *, owns, uses=(), expected_hash=None, field_category=None):
    """Called BY a roof-system package, at its import, to declare the ids it OWNS (and the core ids it uses).

    RAISES (A2 §1.5): an owned id core already owns; an owned id another package owns; a different
    re-declaration by the same package; a used id that is not core; a package hash other than the one the
    package pinned. An identical re-declaration is idempotent.

    FRAME v98: `field_category` DECLARES which of the owned ids is the package's field covering (Package
    Contract §1 item 6). field_category_id() reads this declaration — never the number of ids a package owns.
    It must be one of `owns`. Optional here so a package that declares none still registers; asking it for
    its field covering then raises."""
    if not isinstance(system_id, str) or not system_id.strip():
        raise ValueError(f"system_id must be a non-empty string; got {system_id!r}")
    owned = tuple(sorted(set(owns)))
    used = tuple(sorted(set(uses)))
    if not owned:
        raise ValueError(f"{system_id}: a package must own at least one category id")
    for cid in owned + used:
        if not isinstance(cid, str) or not cid.strip() or cid != cid.strip():
            raise ValueError(f"{system_id}: category ids must be non-empty strings; got {cid!r}")
    core_clash = [c for c in owned if c in CORE_REGISTRY_SET]
    if core_clash:
        raise ValueError(f"{system_id}: cannot own {core_clash} — core already owns them. A package declares a "
                         f"core id in `uses`, it never re-owns it.")
    # FRAME v106.6: a package may use a CORE id or a SHARED id. Anything else is still a wiring error, and
    # the message names both tiers so the fix is obvious — the old message said "core ids" and would now
    # send a reader looking in the wrong place.
    not_usable = [c for c in used if c not in CORE_REGISTRY_SET and c not in SHARED_REGISTRY_SET]
    if not_usable:
        raise ValueError(f"{system_id}: `uses` names {not_usable}, which are neither core ids nor shared ids "
                         f"(shared: {list(SHARED_REGISTRY)}). A package may use core or shared ids; ids it "
                         f"introduces go in `owns`.")
    if field_category is not None and field_category not in owned:
        raise ValueError(f"{system_id}: field_category {field_category!r} is not one of the ids it owns "
                         f"({list(owned)}); a package names its field covering among its own ids.")
    h = registry_fingerprint(owned)
    if expected_hash is not None and h != expected_hash:
        raise ValueError(f"{system_id}: owned-id hash {h} != the package's pinned {expected_hash}")
    prior = _PACKAGE_OWNED.get(system_id)
    if prior is not None:
        if prior == owned and _PACKAGE_USES.get(system_id) == used \
                and _PACKAGE_FIELD.get(system_id) == field_category:
            return h                                  # identical re-declaration: idempotent
        raise ValueError(f"{system_id}: already registered owning {list(prior)}; a different declaration "
                         f"({list(owned)}) is a conflicting registration.")
    for other, ids in _PACKAGE_OWNED.items():
        clash = sorted(set(ids) & set(owned))
        if clash:
            raise ValueError(f"{system_id}: cannot own {clash} — package {other!r} already owns them.")
    _PACKAGE_OWNED[system_id] = owned
    _PACKAGE_USES[system_id] = used
    _SHARED_IN_USE.update(c for c in used if c in SHARED_REGISTRY_SET)
    _SHARED_IN_USE.update(CATALOG_SHARED_IDS)     # FRAME AP-04b r2: catalog-owned, active with ANY package (Route B)
    _PACKAGE_HASHES[system_id] = h
    if field_category is not None:
        _PACKAGE_FIELD[system_id] = field_category
    _rebuild()
    return h


def registered_packages():
    return tuple(sorted(_PACKAGE_OWNED))


def package_uses(system_id):
    """FRAME MB-01b Q4-EDGE r1: the core / shared ids a registered package DECLARED it uses (read-only; RAISES when the package
    is not loaded). Membership, so core can ask whether a covering's engine emits an id without naming the covering."""
    require_package(system_id)
    return _PACKAGE_USES.get(system_id, ())


def package_registry_hash(system_id):
    """The pinned-able hash of the ids one package owns. RAISES (actionable) when that package is not loaded."""
    require_package(system_id)
    return _PACKAGE_HASHES[system_id]


def package_categories(system_id):
    require_package(system_id)
    return _PACKAGE_OWNED[system_id]


def composite_registry_hash():
    """registry_fingerprint(core ∪ every registered package ∪ the shared ids in use). FRAME AP-04b r2: with only wood_shake
    loaded it is the legacy REGISTRY_HASH plus the catalog-owned shared ids (CATALOG_SHARED_IDS: two in AP-04b r2, a third in
    AP-04c r1)."""
    _guard()
    return registry_fingerprint(list.__iter__(REGISTRY))


def require_package(system_id):
    """RAISES with an actionable message when a package the caller needs has not registered."""
    if system_id not in _PACKAGE_OWNED:
        if not _PACKAGE_OWNED:
            raise _no_package_error()
        raise RegistryWiringError(
            f"FRAME wiring: roof-system package {system_id!r} has not registered its category ids "
            f"(registered: {list(registered_packages())}). This is missing wiring, not a data problem. Fix: "
            f"import {system_id}'s category module before reading its ids.")


def validate_category_id(category_id):
    """Return category_id if it is core or owned by a registered package; RAISE otherwise. UNMAPPED is a core
    id and is the legitimate catch-all for anything unrecognised."""
    _guard()
    if (category_id in CORE_REGISTRY_SET or category_id in _SHARED_IN_USE
            or any(category_id in ids for ids in _PACKAGE_OWNED.values())):
        return category_id
    # A shared id NOT in use is deliberately invalid: it is vocabulary no loaded package emits, so a line
    # carrying it is a wiring error, not a mapping question. The message says so rather than sending the
    # reader to UNMAPPED.
    if category_id in SHARED_REGISTRY_SET:
        raise ValueError(f"category id {category_id!r} is a SHARED id, but no registered package declares it in "
                         f"`uses` (registered: {list(registered_packages())}). A shared id enters the registry "
                         f"only when a package says it emits it.")
    raise ValueError(f"category id {category_id!r} is in neither the core registry nor any registered package "
                     f"(registered: {list(registered_packages())}). Map it to UNMAPPED for human review, or load "
                     f"the package that owns it.")


assert registry_fingerprint(CORE_REGISTRY) == CORE_REGISTRY_HASH, "core registry changed without its hash"


# =============================================================================================
# FRAME v104c — "WHICH CATEGORY IS THE FIELD COVERING?" is asked PER SYSTEM (bridge 4 narrowed)
# =============================================================================================
# v98 answered it once per claim, from the ONE registered package (bridge 4). A mixed roof has no single answer, so
# the question now names its system: field_category_id(system_id) reads the field id that package DECLARED when it
# registered (register_package_categories(field_category=...)). THE NO-ARGUMENT FORM IS GONE — a call that cannot say
# which system it means was the defect.
#
# Where the system comes from:
#   * a LINE in hand -> its own material, ScopeLine.material_profile_id (set by the engine that made it): line_system();
#   * NO line in hand (a carrier row, a category-keyed map, a serialized report line, a bare category id) ->
#     sole_category_package(), the CATEGORY registry's sole package. BRIDGE 4, NARROWED, NOT RETIRED: those sites are
#     an explicit, listed set (FRAME_v104c_Results.md), and with two packages each raises rather than pick.
# Why the CATEGORY registry and not roof_systems.sole_registered_system(): page 3 boots with the category module only
# and never loads the engine or the geometry, so the roof-system registry is EMPTY there (pinned in v104b). A resolver
# reading it would raise on every carrier row a user entered (FRAME v104c Q3).
def field_category_id(system_id):
    """The category id of `system_id`'s field covering, as that package DECLARED it. RAISES (RegistryWiringError,
    actionable, never a default) on an unregistered system, naming the registered ones, and when the package declared
    no field category. It never infers the answer from how many ids a package owns."""
    if system_id not in _PACKAGE_OWNED:
        raise RegistryWiringError(
            f"FRAME wiring: field_category_id({system_id!r}) — no roof-system package by that id has registered its "
            f"category ids (registered: {list(registered_packages())}). Fix: import that package's category module, or "
            f"pass the system the line actually belongs to (ScopeLine.material_profile_id).")
    if system_id not in _PACKAGE_FIELD:
        raise RegistryWiringError(
            f"FRAME wiring: package {system_id!r} registered its category ids but declared no field category, so the "
            f"registry cannot say which is its field covering. Fix: pass field_category=<its field id> to "
            f"register_package_categories in its category module (Package Contract §1 item 6).")
    return _PACKAGE_FIELD[system_id]


_DEFAULT_PACKAGE = None       # FRAME v106.4: set by roof_systems.register — see set_default_category_package


def set_default_category_package(system_id):
    """FRAME v106.4 — PUSHED DOWN from core/registry/roof_systems.py, so the claim is made ONCE.

    A package declares `claims_unlabelled_profiles=True` at ONE place, its roof-system registration. That
    declaration means "I own the pre-declaration case": a profile with no system_id, a claim with no
    predominant_system_id, and a LINE with no material_profile_id are the same case wearing three hats.
    `shared_category_registry` sits BELOW `roof_systems` in the import order and cannot ask it, so
    `roof_systems.register` tells it instead. The alternative — a second `claims_undeclared` flag on
    register_package_categories — would be the same declaration in two places, which is the defect this
    codebase keeps collapsing; and a package that set one and forgot the other would be silently wrong.

    At most one claimant exists: roof_systems.register enforces that before calling here.
    """
    global _DEFAULT_PACKAGE
    if system_id is not None and system_id not in _PACKAGE_OWNED:
        raise RegistryWiringError(
            f"FRAME wiring: {system_id!r} claims unlabelled profiles but has not registered its category ids. Fix: "
            f"call register_package_categories({system_id!r}, ...) before registering the roof system (a package's "
            f"geometry module imports its own categories module for exactly this reason).")
    _DEFAULT_PACKAGE = system_id


def default_category_package():
    """The package that DECLARED it owns the undeclared case, or None."""
    return _DEFAULT_PACKAGE


def sole_category_package(context="a call with no line in hand"):
    """The category package a site with NO LINE resolves to — it holds no line and so cannot say which system it
    means.

    FRAME v106.4 — BRIDGE 4 RETIRED HERE. This raised whenever two or more packages were registered, which made it
    one of the hard gates on a second roofing package: measured, it took out `manual_carrier_entry` (five gates on
    its own), three sites in the report renderer and two in `module3_caller`. Most of those sites were asking the
    WRONG QUESTION — "which package?" when they only needed "is this category a field covering?" — and now use
    `field_category_ids()` membership instead. What remains is the genuinely line-less case: a line built OUTSIDE an
    engine (the assembly's eave-IWS and ridge-vent lines) carries no material_profile_id, and `line_system` falls
    back here.

    For that case the answer is the package that CLAIMED the undeclared case — the same declaration, pushed down
    from roof_systems (see set_default_category_package). CORE STILL NEVER PICKS: a package declared this.

    Zero packages RAISES. Two or more with NO claimant RAISES, naming them.
    """
    pk = registered_packages()
    if not pk:
        raise RegistryWiringError(
            f"FRAME wiring: {context} — no roof-system package has registered its category ids, so there is no "
            f"answer. This is missing wiring, not a data problem. Fix: import the installed package's category module "
            f"(the bridge's shared boot helper does this for every page).")
    if _DEFAULT_PACKAGE is not None:
        return _DEFAULT_PACKAGE
    if len(pk) > 1:
        raise RegistryWiringError(
            f"FRAME bridge 4: {context} — {len(pk)} roof-system packages are registered ({list(pk)}), NONE claims "
            f"unlabelled profiles, and this site has no line to say which one it means, so core will not pick. Fix: "
            f"give the site a line (ScopeLine.material_profile_id) or a system id, or have the predominant package "
            f"declare claims_unlabelled_profiles at registration. (v106.4)")
    return pk[0]


def line_system(line, context="a line with no material"):
    """The roof system a line belongs to: its own material_profile_id (a ScopeLine, an AggregatedScopeLine or its
    serialized dict). A line that carries none — built outside an engine, or saved by an older version — falls back
    like a line-less site (bridge 4, narrowed): with two packages it raises rather than pick."""
    mat = line.get("material_profile_id") if isinstance(line, Mapping) else getattr(line, "material_profile_id", None)
    return mat if mat not in (None, "") else sole_category_package(context)


def field_category_ids():
    """FRAME v104e: the set of EVERY registered system's declared field-covering id — "is this category a field
    covering?" answered WITHOUT PICKING A PACKAGE. _PACKAGE_FIELD, read across. It never raises on two or more
    packages (that is the point: bridge 4 retires at the sites that only ask this). With no package registered it
    RAISES, like every registry read (missing wiring, never an empty answer), and so it does when a registered package
    declared no field covering — the set would silently be incomplete (field_category_id raises there too)."""
    _guard()
    undeclared = sorted(sysid for sysid in _PACKAGE_OWNED if sysid not in _PACKAGE_FIELD)
    if undeclared:
        raise RegistryWiringError(
            f"FRAME wiring: field_category_ids() — package(s) {undeclared} registered their category ids but declared "
            f"no field category, so the set of field coverings would be incomplete. Fix: pass field_category=<its "
            f"field id> to register_package_categories in that package's category module (Package Contract §1 item 6).")
    return frozenset(_PACKAGE_FIELD.values())


def system_for_field_category(category_id):
    """FRAME v104e: the system that DECLARES `category_id` as its field covering, or None when it is not a field
    covering — "whose?", for the per-system figures. _PACKAGE_FIELD, inverted; one id belongs to at most one package
    (ownership is exclusive), so this never picks and never raises on two or more packages. With no package
    registered it RAISES, like every registry read."""
    _guard()
    return next((sysid for sysid, fid in _PACKAGE_FIELD.items() if fid == category_id), None)


# FRAME v104c — MERGE OR SPLIT ACROSS ROOF SYSTEMS (Joseph, 2026-10-31; ledger entry 89). A property of the CATEGORY,
# declared once, here, beside the ids. It decides only whether a line's MATERIAL joins the aggregation key; the item
# text is ALWAYS in the key (v77: group by the user's label), and Joseph: "one line only if it's genuinely the same
# product". So a MERGED category sums two systems' lines only when they name the same product; a SPLIT category keeps
# two systems apart even when their text matches. A category a package OWNS always splits (two packages cannot own one
# id). ANY SHARED ID WITHOUT A RULING SPLITS (QA v104c Q2): an unruled merge would silently sum two physical
# materials; an unruled split only shows a line a user can combine — wrong in the recoverable direction. Declared
# against the core ids directly — never by growing a package's USES (that moves its hash).
#
# FRAME v104d — JOSEPH'S RULINGS (ledger entry 93): every emitted unruled id MERGES, "merge like kind" — "IWS is the
# same no matter what roof surface. Step flashing merge. ... Metals are metals. ... Ridge vent merge. Why? Ridge and
# hip caps are different than ridge vent." The principle behind the whole table: material joins the key only for the
# roof surface itself and the pieces CUT FROM IT (field, tear-off, starter, ridge/hip caps); a manufactured part that
# sits on the roof (a vent, a flashing, a metal) is like kind across coverings. Labour is ruled as a kind
# (ROOFER_LABOR named). FRAME v104e (ledger entry 98): DEBRIS_DISPOSAL, EQUIPMENT and FLUE_CAP are ruled MERGE too,
# completing the table — inert today (no scope emitter reaches them, and carrier rows never enter _aggregate_lines).
# THE DEFAULT STAYS SPLIT: material_splits reads the MERGED list, so a future core id defaults to split, never to a
# silent sum of two physical materials.
MATERIAL_MERGED_CATEGORIES = frozenset({
    "APPURT_IWS", "BOX_VENT", "CHIMNEY_CHASE_COVER",
    "CHIMNEY_FLASH", "DEBRIS_DISPOSAL", "DRIP_EDGE", "ENDWALL_FLASH",
    "EQUIPMENT", "FIELD_FELT", "FLUE_CAP", "GABLE_CORNICE", "GENERAL_LABOR",
    "HIGH_SLOPE_CHARGE", "IWS", "PIPE_JACK_FLASH",
    "POWER_VENT", "RIDGE_VENT", "ROOFER_LABOR",
    "SKYLIGHT_FLASH", "STEEP_CHARGE", "STEP_FLASH",
    "TRANSITION_FLASH", "TURBINE_VENT", "UNMAPPED",
    "VALLEY_METAL", "VENT_CAP",
    # FRAME AP-04b r2 (Director: "MERGE treatment appropriate to shared metal components"): the vent-pipe rain cap and
    # rain cap + collar are manufactured metal parts on the pipe, like kind on every covering ("metals are metals"). Their
    # item text names the nominal size, so a 5 in and a 6 in cap still never merge. The two CATALOG-OWNED shared ids
    # (CATALOG_SHARED_IDS) are the only non-core ids in this table.
    "RAIN_CAP", "RAIN_CAP_COLLAR",
    # FRAME AP-04c r1: the chimney shroud is a manufactured metal part on the chimney, like kind on every covering (MERGE),
    # exactly as the chimney chase cover and flue cap already are.
    "CHIMNEY_SHROUD",
})
MATERIAL_SPLIT_CATEGORIES = frozenset({"RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP", "STARTER", "FIELD_TEAROFF",
                                       "FIELD_COVERING"})


def material_splits(category_id):
    """True when a line's material joins the aggregation key for `category_id` (two systems stay apart)."""
    return category_id not in MATERIAL_MERGED_CATEGORIES


# =============================================================================================
# POWER ATTIC VENT — ONE TYPE, TWO OPERATIONS. **THE FAN CARVES. THE COVER DOES NOT.**
# =============================================================================================
# Binding domain rule (Joseph). A roof-mount power attic vent is detected by EagleView as an
# ordinary PENETRATION, and carriers write it as its own line — Devore's Travelers estimate has
# "12. R&R Roof mount power attic vent  1.00 EA" listed SEPARATELY from
# '11. Exhaust cap - through roof - up to 4"  4.00 EA'. They are NOT the same item and must never
# be conflated: mapping the power vent to VENT_CAP would mis-compare against the carrier.
#
# The two operations differ in EXACTLY ONE THING — whether the shake field is disturbed:
#
#   COVER ONLY   POWER_VENT 1 EA.  ZERO affected area. Nothing is carved. The cover lifts off the
#                                  existing curb; the surrounding shakes are never opened.
#   FAN / UNIT   POWER_VENT 1 EA.  NORMAL footprint carve, exactly like any other appurtenance —
#                                  the unit comes out of the deck, so the field around it is opened.
#
# THIS IS NOT AN ACCESSORY/REPAIR DISTINCTION. It is two operations on ONE type. Both emit the same
# material line; only the carve differs.
#
# APPURT_IWS MUST FALL OUT FOR FREE. module2_scope_expansion emits APPURT_IWS only when the
# appurtenance's affected_SF > 0. A cover-only vent is therefore given NO appurtenance geometry at
# all, so its affected_SF is 0 and the ice & water simply never fires. There is NO if-statement
# suppressing IWS anywhere, and there must never be one: if you find yourself writing one, the
# carve has been modelled in the wrong place.
#
# WHY THE PREDICATE LIVES HERE: the carve is decided in TWO independent places — module2_assembly
# (the SCOPE) and module1_service (the DIAGRAM). This project has shipped the same bug five times by
# letting two consumers each hold their own copy of a rule; the v56 transition-band bug was exactly
# that. One authority, imported by both. This module is the shared vocabulary, it is imported
# everywhere already, and it depends on nothing (hashlib only), so it cannot create a cycle.
POWER_VENT_CATEGORY = "POWER_VENT"
POWER_VENT_COVER = "COVER"          # cover only  -> carves NOTHING
POWER_VENT_FAN = "FAN"              # fan / full unit -> normal footprint carve
POWER_VENT_OPERATIONS = (POWER_VENT_COVER, POWER_VENT_FAN)

# What page 2 may send, normalized. Anything else is not a recognised assertion.
_POWER_VENT_OPERATION_ALIASES = {
    "COVER": POWER_VENT_COVER, "COVER_ONLY": POWER_VENT_COVER, "COVER ONLY": POWER_VENT_COVER,
    "FAN": POWER_VENT_FAN, "UNIT": POWER_VENT_FAN, "FAN_UNIT": POWER_VENT_FAN,
    "FAN / FULL UNIT": POWER_VENT_FAN, "FULL_UNIT": POWER_VENT_FAN, "FULL UNIT": POWER_VENT_FAN,
}


def is_power_vent(row: Optional[Mapping[str, object]]) -> bool:
    """True when this confirmed-selection row is a power attic vent."""
    if not isinstance(row, Mapping):
        return False
    return str(row.get("kind_label") or row.get("type") or "").strip().upper() == POWER_VENT_CATEGORY


def power_vent_operation(row: Optional[Mapping[str, object]]) -> Optional[str]:
    """The normalized operation on a power-vent row, or None if it is not a power vent / not stated.

    NEVER GUESSES. Page 2 makes the choice REQUIRED, so an unstated operation means the payload did
    not come from the UI. See appurtenance_carves for what an unstated operation does."""
    if not is_power_vent(row):
        return None
    raw = str(row.get("operation") or row.get("power_vent_operation") or "").strip().upper()
    return _POWER_VENT_OPERATION_ALIASES.get(raw)


# =============================================================================================
# FRAME v106.6 — THE SKYLIGHT'S OWN OPERATION, on the POWER_VENT pattern and deliberately not a new one
#
# Joseph, 2026-11-04: "Skylight doesn't get counterflashing… there's not typically room. A skylight curb is
# minimum 4", so either skylight needs detached & Reset or replaced depending on if there's damage to the
# skylight." So on a membrane the skylight UNIT comes off instead of being counterflashed — and whether it
# goes back on or is replaced is a DAMAGE judgement FRAME cannot see.
#
# This is the same shape the power vent already has, and the same reasoning applies word for word: one
# appurtenance type, two operations, and a SECOND human assertion that materially changes the scope, so it
# is never automatic. Reusing that shape rather than inventing a second one is the point (the sidewall
# ruling's own note: "Do not invent a second mechanism for this").
SKYLIGHT_CATEGORY = "SKYLIGHT"
SKYLIGHT_RESET = "RESET"            # detach and reset — the skylight is sound
SKYLIGHT_REPLACE = "REPLACE"        # the skylight itself is damaged
SKYLIGHT_OPERATIONS = (SKYLIGHT_RESET, SKYLIGHT_REPLACE)

_SKYLIGHT_OPERATION_ALIASES = {
    "RESET": SKYLIGHT_RESET, "D&R": SKYLIGHT_RESET, "DR": SKYLIGHT_RESET,
    "DETACH_AND_RESET": SKYLIGHT_RESET, "DETACH & RESET": SKYLIGHT_RESET,
    "DETACH AND RESET": SKYLIGHT_RESET, "DETACHED & RESET": SKYLIGHT_RESET,
    "REPLACE": SKYLIGHT_REPLACE, "REPLACEMENT": SKYLIGHT_REPLACE, "NEW": SKYLIGHT_REPLACE,
}


def is_skylight(row):
    """Is this appurtenance row a skylight? Reads the same key the carve test reads, so one payload shape."""
    if not isinstance(row, Mapping):
        return False
    return str(row.get("kind_label") or row.get("type") or "").strip().upper() == SKYLIGHT_CATEGORY


def skylight_operation(row):
    """The normalized operation on a skylight row, or None when it is not a skylight / not stated.

    NEVER GUESSES, and unlike the power vent there is no fail-safe branch to fall back on: a power vent that
    does not say carves, because carving is the conservative answer. A skylight that does not say has no
    conservative answer — reset and replace are different materials, not different areas — so the caller
    emits the line at CONFIRM with the operation unstated rather than picking one."""
    if not is_skylight(row):
        return None
    raw = str(row.get("operation") or row.get("skylight_operation") or "").strip().upper()
    return _SKYLIGHT_OPERATION_ALIASES.get(raw)


def appurtenance_carves(row: Optional[Mapping[str, object]]) -> bool:
    """Does this appurtenance row disturb the shake field?

    THE ONLY PLACE THIS QUESTION IS ANSWERED. Both the scope (module2_assembly) and the diagram
    (module1_service) import this, so the picture cannot disagree with the numbers.

    Everything carves except a power attic vent whose operation is COVER ONLY.

    FAIL-SAFE ON AN UNSTATED OPERATION: a power-vent row with no recognised operation CARVES. Page 2
    makes the choice required, so this only happens to a hand-built payload — and carving is the
    conservative branch, because it is the one the reviewer can see in the diagram and challenge. The
    dangerous default would be to silently carve nothing and quietly under-scope the claim."""
    if not is_power_vent(row):
        return True
    return power_vent_operation(row) != POWER_VENT_COVER


def user_category_or_unmapped(other_category):
    """A user-supplied OTHER category, validated against this registry — or UNMAPPED for human review.

    THE ONE COPY OF THIS RULE. page2.html states the contract in its own words, beside the list of
    categories it offers: "The engine still validates against REGISTRY_28, so this is purely a UI guard
    - no engine change." The coursed side did validate; the membrane side did not, and emitted whatever
    string the payload carried as a category id. Measured on v106.6f: a MODBIT facet given
    other_category "totally bogus !!" billed a line whose category_id WAS "totally bogus !!", which the
    comparison then has to match and the report has to print. The coursed side routed the same payload
    to UNMAPPED, which UNMAPPED_REVIEW surfaces for a human.

    WHICH AUTHORITY, and why this one: REGISTRY is the LIVE composite, not a frozen list. With both
    packages registered it carries 37 ids including MODBIT_FIELD_RR and MODBIT_PATCH, so validating a
    membrane facet's category against it cannot wrongly reject a category MODBIT itself owns. A package
    that registers new ids widens this check by registering, not by editing it.

    This is deliberately NOT per-package behaviour. What a covering does when disturbed is the package's
    business; what counts as a category id at all is the registry's, and two packages answering it
    differently is the divergence this function exists to end."""
    cat = str(other_category).strip() if other_category else ""
    return cat if cat in REGISTRY else "UNMAPPED"
