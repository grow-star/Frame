#!/usr/bin/env python3
"""
roof_systems/modbit/modbit_categories.py — the category ids the MODBIT package OWNS (FRAME v106.4).

THE SECOND ROOF-SYSTEM PACKAGE. Mirrors wood_shake_categories structurally (Migration Plan Amendment A2 §1):
core owns the vocabulary every roof system can use; each package owns its own ids and registers them here, at
import. MODBIT owns exactly ONE id, its field covering, and declares it USES none of core's — see USES below
for why each candidate is left out rather than declared and unemitted.

Light on purpose: it imports only the registry, so the bridge's shared boot helper can load it on every page
(page 3's carrier paths never import the geometry). BRIDGE 3: registration by import side effect.
"""
from shared_category_registry import register_package_categories

SYSTEM_ID = "modbit"

# The field covering, DECLARED (Package Contract §1 item 6). Core reads it through
# shared_category_registry.field_category_id() and never names it.
#
# ONE field line, and it carries the WHOLE system — base sheet AND cap sheet (Joseph, 2026-11-01: "The entire
# system (base and cap sheet for MODBIT) is included"). That settles the one-ply-or-two question AT THIS LINE:
# base + cap is what is scoped, and Mule-Hide's two-ply SA build-up (MH-MB-WFT06) is a 20-year-warranty
# UPGRADE argument, not the default. ISO board is scoped separately on the SINGLE-PLY systems (EPDM, TPO)
# only, so MODBIT owns no substrate id.
FIELD_CATEGORY_ID = "MODBIT_FIELD_RR"

# FRAME v106.6 — the patch is OWNED, not shared, and that is the Finding 4 test applied honestly: a patch
# is made OF the membrane, so a MODBIT patch and a TPO patch are different materials whose lines must NOT
# merge. Sharing the id would merge them. (Counterflashing is the opposite case — metal, no system in its
# text, must merge — which is why it is in the SHARED tier and not here.)
PATCH_CATEGORY_ID = "MODBIT_PATCH"

# FRAME MB-01b S1 (Owner, 2026-11-25: "Yes. Create an additional base sheet category") — ONE ADDITIONAL BASE-SHEET PLY,
# over and above the single base sheet that FIELD_CATEGORY_ID's base-and-cap covering already contains. It is NOT a
# second covering, not a cap sheet, not a patch band and not tear-off, so it can never ride on FIELD_CATEGORY_ID (that
# would price a base-only ply at the full base-and-cap rate) and it is never this package's field id. OWNED, like the
# patch, because it is made OF the membrane: a MODBIT base sheet and a future TPO / EPDM ply are different materials
# whose lines must not merge, so the id is material-SPLIT by default (shared_category_registry.material_splits). One
# identity for every additional MODBIT base ply, so a later build (Q5 layer stacks) reuses it rather than minting a
# category per roof detail. Its first and only emitter is the MB-01b S1 pitch-break reinforcement strip
# (modbit_scope_expansion). Estimating translation is deliberately NOT declared here: the Owner's Xactimate evidence
# ties `RFG BISAABS +` to a CONFIRMED self-adhering `RFG BISA` assembly only, and FRAME does not yet capture the method.
ADDITIONAL_BASE_SHEET_CATEGORY_ID = "MODBIT_ADDITIONAL_BASE_SHEET"

# FRAME MB-01b R4b r1 (Owner build authorization 2026-11-26, Option 1: "Yes.") — THE TWO FIELD-REPAIR LAYER PLIES of the Owner's
# Q2 field repairs (full-depth, cap-sheet replacement, cap-sheet overlay). A field repair's new BASE sheet and new CAP sheet
# have DIFFERENT areas (a 1 x 1 ft full-depth damage takes a 4 SF base and a 9 SF cap), so neither can ride on
# FIELD_CATEGORY_ID (one base-and-cap system at ONE area), on PATCH_CATEGORY_ID (a penetration cut-back patch billed EA by
# band) or on ADDITIONAL_BASE_SHEET_CATEGORY_ID (a ply over and above the field covering's base). OWNED and material-SPLIT,
# like the others, because they are made OF the membrane. PHYSICAL takeoff only: SQ with the SF in the line's own words, no
# estimating selector, no price, no carrier pattern (modbit_content registers labels only), and the comparison states them
# NOT COMPARED (comparison_caller._surface_field_repair) — never an agreement, never an omission.
REPAIR_BASE_SHEET_CATEGORY_ID = "MODBIT_REPAIR_BASE_SHEET"
REPAIR_CAP_SHEET_CATEGORY_ID = "MODBIT_REPAIR_CAP_SHEET"

# FRAME MB-01b R5b r1 (Owner build authorization 2026-11-27, "Yes": the ten-path contract and BOTH new categories) — THE PARAPET
# MEMBRANE FLASHING of an estimator-designated parapet wall run: the membrane flashed up the parapet's full inside face, plus the
# top (coping INSIDE_AND_TOP) or the top and the outside drop (wrap), as the estimator recorded it (Owner field ruling MB-01 Q1
# items 3-4, R5b rulings Q-R5-3 / Q-R5-4 / Q-R5b-5). It is made OF the membrane, so it is OWNED and material-SPLIT (the registry's
# own rule: "a parapet flash is the owning package's"), never FIELD_CATEGORY_ID (Q1.5: the parapet flashing is an estimating item
# of its own, and riding the field id would fold it into the field comparison), never the patch / additional base / repair plies.
# PHYSICAL takeoff only: SQ with the exact SF stated in the line's own words, no estimating selector (no FLPB / FLPB6), no price,
# no carrier pattern (modbit_content registers its label only), and the comparison states it NOT COMPARED.
PARAPET_FLASHING_CATEGORY_ID = "MODBIT_PARAPET_FLASHING"

# FRAME MB-01b Q4-EDGE r1 (Owner field ruling MB-01 Q4; Q4-EDGE r1 build authorization 2026-12-01): the Method 2 cap-sheet
# stripping ply laid over the edge metal flange. A MEMBRANE ply, so MODBIT owns it (SQ; raw SF kept in the receipt).
EDGE_STRIPPING_PLY_CATEGORY_ID = "MODBIT_EDGE_STRIPPING_PLY"

# FRAME MB-01b Q2-VALLEY r1 (Owner Q2, 2026-11-25 sequence; 2026-12-01 cap-lap ruling): the three physical identities of a released
# MODBIT / MODBIT valley assembly — the 36 in valley BASE sheet, the centred valley CAP sheet, and the ordinary field BASE under the
# exposed channel (the field cap stops at the channel edge; NOT extra reinforcement and NOT extra removal).
VALLEY_BASE_SHEET_CATEGORY_ID = "MODBIT_VALLEY_BASE_SHEET"
VALLEY_CAP_SHEET_CATEGORY_ID = "MODBIT_VALLEY_CAP_SHEET"
VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID = "MODBIT_VALLEY_CHANNEL_FIELD_BASE"

CURB_FLASHING_CATEGORY_ID = "MODBIT_CURB_FLASHING"                              # FRAME MB-01c / Q8-B r1 (Director D1)

OWNS = (FIELD_CATEGORY_ID, PATCH_CATEGORY_ID, ADDITIONAL_BASE_SHEET_CATEGORY_ID,
        REPAIR_BASE_SHEET_CATEGORY_ID, REPAIR_CAP_SHEET_CATEGORY_ID,
        PARAPET_FLASHING_CATEGORY_ID)                                           # FRAME MB-01b R5b r1
OWNS = OWNS + (EDGE_STRIPPING_PLY_CATEGORY_ID,)                                 # FRAME MB-01b Q4-EDGE r1
OWNS = OWNS + (VALLEY_BASE_SHEET_CATEGORY_ID, VALLEY_CAP_SHEET_CATEGORY_ID,
               VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID)                           # FRAME MB-01b Q2-VALLEY r1
OWNS = OWNS + (CURB_FLASHING_CATEGORY_ID,)                                     # FRAME MB-01c / Q8-B r1: the curb base / cap plies

# USES names the core ids THIS package's engine actually emits, and nothing it does not. A declared id that is
# never emitted reads as coverage and provides none — "a guard with no receipt is a claim" (entry 120).
#
# FRAME v106.5: DRIP_EDGE, now that the engine emits it. The 12" wall leg needs no id of its own — it is
# field membrane and rides on the id MODBIT already OWNS (Joseph: "into field SQ").
#   * NOT FIELD_TEAROFF. Measured: no package emits a tear-off line and the assembly does not either — a
#     Yager full replacement produces 13 lines and none is FIELD_TEAROFF. Tear-off lives on the CARRIER side
#     only. Declaring it here because MODBIT's `BIRMV` exists in Xactimate would be declaring an id nothing
#     emits (see modbit_scope_expansion's header).
#   * NOT STEP_FLASH, and that is the point of the leg: on a membrane the wall is NOT flashed with a
#     separate metal item, so the shake-side id would be the wrong one. The metal that TERMINATES the leg is
#     a later build.
# Note wood shake declares two ids it does not emit (FIELD_TEAROFF, FIELD_COVERING). That is pre-existing
# looseness, logged here rather than copied.
# FRAME AP-04a: VENT_CAP, now that the engine emits it for the first-class exhaust-cap type.
# FRAME MB-01b R5a r1: TERMINATION_BAR and CANT_STRIP, now that wall_assembly_scope emits them (shared tier; OWNS unchanged,
# so MODBIT_CATEGORY_HASH below does not move).
# FRAME MB-01b R5b r1: COPING (shared metal coping / cap flashing at a parapet top), now that wall_assembly_scope emits it for a
# COPING parapet run with an explicitly selected operation (D&R or R&R; Owner Q-R5-3). Shared tier; USES is not part of the owned
# hash, so only the new OWNED id below moves MODBIT_CATEGORY_HASH.
USES = ("BOX_VENT", "CANT_STRIP", "COPING", "COUNTERFLASHING", "DRIP_EDGE", "GUTTER_APRON", "PIPE_JACK_FLASH",
        "POWER_VENT", "ROOFING_MASTIC", "SKYLIGHT_UNIT", "TERMINATION_BAR", "TURBINE_VENT", "UNMAPPED",
        "VENT_CAP")                                                             # FRAME MB-01b Q4-EDGE r1: +GUTTER_APRON, +ROOFING_MASTIC
# FRAME MB-01b Q5-LAYERS r1: the two shared board identities, now that layer_stack_scope emits them for a confirmed like-kind Remove &
# Replace board. Shared tier; USES is not part of the owned hash, so MODBIT_CATEGORY_HASH below does not move.
USES = tuple(sorted(USES + ("ROOF_COVER_BOARD", "ROOF_ISO_INSULATION_BOARD")))
# FRAME MB-01c / Q8-A r1: the three shared low-slope component identities, now that low_slope_component_scope lets core bill a confirmed
# drain / pitch-pocket / custom-pan line under MODBIT. Shared tier; USES is not part of the owned hash, so MODBIT_CATEGORY_HASH does not move.
USES = tuple(sorted(USES + ("CUSTOM_PAN_FLASHING", "ROOF_DRAIN", "ROOF_PITCH_POCKET")))
USES = tuple(sorted(USES + ("ROOF_CURB", "ROOF_CURB_WOOD_NAILER", "ROOF_SCUPPER")))   # FRAME MB-01c / Q8-B r1

# registry_fingerprint(OWNS), pinned. It moves only when THIS package's ids change; adding another package
# never moves another package's hash (A2 §5.1) — which is why WOOD_SHAKE_CATEGORY_HASH is untouched by this
# build. The COMPOSITE hash does move, because the composite is every package's ids together.
# FRAME MB-01b S1: re-pinned for exactly ONE added owned id (MODBIT_ADDITIONAL_BASE_SHEET). MB-01a value, for the record:
# b0fe2de344d72b2232c76d6460c6f86e29f2a5ac07ec6f2c3ca7ef1f2837a627 = registry_fingerprint(OWNS minus that one id); the
# successor proof (mb01b_s1_registry_successor) recomputes both and asserts every composite minus the one id is MB-01a's.
# FRAME MB-01b R4b r1: re-pinned for exactly TWO added owned ids (MODBIT_REPAIR_BASE_SHEET, MODBIT_REPAIR_CAP_SHEET), through
# the named successor proof verification/mb01b_r4b_registry_successor.py (red on r3, green here). R4a r3 / S1 value, for the
# record: 216e17002b4ae6dbceaecff50ae547503c4ccbbb761aea9f4908384152f573bd = registry_fingerprint(OWNS minus those two ids).
# FRAME MB-01b R5b r1: re-pinned for exactly ONE added owned id (MODBIT_PARAPET_FLASHING), through the named successor proof
# verification/mb01b_r5b_registry_successor.py (red on the R5a r1 tree, green here). R5a r1 / R4b r1a value, for the record:
# cef5925e0e7b1d0fe1c431bcd6af69a96fe114085b00960cfb8294bbb5f3c1ef = registry_fingerprint(OWNS minus MODBIT_PARAPET_FLASHING).
MODBIT_CATEGORY_HASH = "56e22f0ef6da78520e5b16966a544ed9b481847ce6508f3725371e1a6219ba7c"   # FRAME MB-01c / Q8-B r1 (was 2786d315…258a at Q2-VALLEY r1, f7e236d6…f79c at Q4-EDGE r1, 8a332dd1…3aac before; successor: mb01c_q8b_r1_registry_successor)

register_package_categories(SYSTEM_ID, owns=OWNS, uses=USES, expected_hash=MODBIT_CATEGORY_HASH,
                            field_category=FIELD_CATEGORY_ID)

# FRAME MB-01c / Q8-B r1 (Director D1): the curb base / cap plies bill under this package's own declared ply id, never the field,
# patch, parapet or additional base sheet (shared_category_registry validates every returned ply line against this declaration).
from shared_category_registry import declare_low_slope_ply_category  # noqa: E402
declare_low_slope_ply_category(SYSTEM_ID, CURB_FLASHING_CATEGORY_ID)

# The package's words (labels, carrier vocabulary), registered from their own module, imported HERE so the
# bridge's one boot-helper line still loads everything on every page (bridge 3).
import modbit_content  # noqa: E402,F401  (registers with core/registry/package_content.py)
