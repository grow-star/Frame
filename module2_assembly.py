#!/usr/bin/env python3
# CHANGELOG 2026-07-04: notch valley set now selection-driven (override_valley_ids); fallback preserves anchor 3691.
# CHANGELOG 2026-06-29 (Phase-2 re-baseline 3709->3691 EA / 1645.6->1638.0 SF):
#   Consistent clipped penetration exclusion across single/multi/notch paths,
#   dimensional-only (footprint >= 0.5 SF carves; point < 0.5 SF lays over).
#   - multi path: no longer include_child_penetrations flag-gated; always passes
#     dimensional penetrations to affected_area's existing clipped exclusion.
#   - notch path: now carves member-facet dimensional penetrations (frame-transformed).
#   - dedup-as-subsumed-event: in-field appurtenance (host is a confirmed repair facet)
#     contributes flashing/IWS only, 0 double-counted field shakes.
#   Prior multi/notch skipped the exclusion the single path already ran; only F70
#   (in-zone chimney on F4) moves the total. See module1_yager_proof.py.
"""Full-roof Module 2 assembly with physical shared-edge deduplication.

Assembly/translation only. Frozen expand_scope remains the material-rule engine;
this layer prevents physical edges shared by two in-scope facets from being
scoped twice by unioning contact by XML line id before one final edge-only
expand_scope call.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from dataclasses import field as _dc_field   # FRAME MB01d-K9 r1e C4: one additive, uncompared field
from typing import Dict, Iterable, List, Mapping, MutableMapping, NamedTuple, Optional, Sequence, Tuple   # R3b r1: NamedTuple

import re   # FRAME MB-01b R5b r1: the native parapet summary attributes
from types import SimpleNamespace   # FRAME IMPFIX30: one building's lines, for the field-quantity authority
import numpy as np

from candidate_model import Candidate
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry, _frame_anchor_line   # v105.2: THE ONE anchor rule
from module1_m2interface import affected_area, build_m1_interface_for_face, edge_contacts, _quiet_import_regression_symbol
from module1_selected_valley_handoff import selected_valley_handoff
from scope_contract import field_edge_anchor as _field_edge_anchor   # FRAME MB01d-K9 r1e C5: the one edge-receipt anchor
from scope_contract import (Edge, M1Interface, ScopeLine, SYSTEM_BOUNDARY,   # FRAME v106.3b: the boundary edge type
                            CAP_THRESHOLD,   # FRAME MB-01b Q4-EDGE r1: the drip edge's own 95% continuous-run rule
                            Transition)   # FRAME v104b: the contract from core (the same objects)
from facet_basis import facet_frame_axes   # FRAME v105.1: THE ONE fall-line basis
from geometry_core import shared_edge_overlap_ft   # FRAME v106.6d: the cut line two split markers share
from geometry_core import shared_edge_overlap_points_ft, face_plan_points   # FRAME AP-01b r2 (G1b): the same cut line, a hand marker on one side
from geometry_core import union_increment   # FRAME AP-01b r2 (O1): distinct zones on one host count ONCE
from geometry_core import appurtenance_cutback_rect   # FRAME MB-01b R4a r1: THE cut-back rectangle (the carve's own)
from geometry_core import appurtenance_cutback_allowance_ft   # FRAME MB-01b R4a r1: D-5's bound, from the same declaration
from geometry_core import point_flashing_base_ft   # FRAME WS02 (WS-K-02): the one point-base rule
from geometry_core import declares_nominal_point_base   # FRAME WS03a (A): the owning package's base rule
from geometry_core import declares_net_of_all_openings   # FRAME WS03d (D2): the owning package's opening rule
from geometry_core import exact_retained_remainder, with_exact   # FRAME WS03f (IQA5-B1): the exact retained set, carried
from geometry_core import declares_one_physical_slope   # FRAME WS03j (WS-K-08): one physical Wood Shake slope
from geometry_core import merged_candidate_is_one_slope   # FRAME WS03j1 (WS-K-08): a plain split merges only where declared
from geometry_core import (declares_all_source_edge_contact, exact_edge_contact_intervals, contact_interval_union,
                           _exact_zone_for)   # FRAME WS03h (WS-K-07): physical-run contact from every qualifying source
# FRAME ARC-05a: the eave-IWS helpers are no longer imported from the wood-shake package (package isolation exception
# E2 retired). The roof-level eave ice & water line is a PACKAGE OPERATION, asked of the one installed package that
# declares it (roof_systems.operation_owner / require_operation) — the same two functions, the same answer.
from roof_systems import operation_owner, require_operation   # FRAME ARC-05a
from roof_systems import declares_operation   # FRAME ARC-06a: per-edge ownership of a roof-level operation
from roof_systems import declares_course_top_ft   # FRAME MB-01a r1: which side of a boundary valley is coursed
# FRAME v104b: the scope engine is ASKED FOR, never imported (bridge 6 retired). With a facet in hand, system_for_facet;
# with none (per-transition, per-edge, per-structure calls), the sole registered system — both v104a's, no third path.
from roof_systems import get as roof_system, system_for_facet, system_for_facets   # FRAME v105.3: never the SOLE system
from roof_systems import excluded_facets   # FRAME v106.1: facets this claim does not scope
from roof_systems import PROJECT_CONFIG_KEY   # FRAME ARC-03a: a schema_version 1 project's header
from roof_systems import system_for_profile   # FRAME v105.4: the profile's OWN package resolves it
from roof_systems import system_boundary_tie_in_ft   # FRAME v106.3b: THE ONE evaluation of the boundary ruling
from roof_systems import appurtenance_clearance_for_facet   # FRAME v106.6c: the facet's own setback
from roof_systems import appurtenance_clearance_for_facets   # FRAME v106.6c: a merged slope's setback
from roof_systems import claim_geometry_profile as _claim_geometry_profile   # FRAME ARC-06a
from roof_systems import geometry_profile_for_facet as _geometry_profile_for_facet   # FRAME ARC-06a (B1)
from roof_systems import geometry_profile_for_facets as _geometry_profile_for_facets   # FRAME ARC-06a (B1)
from roof_systems import RegistryWiringError as _RegistryWiringError   # ARC-06a: a cross-material union
# FRAME ARC-05a: this module dispatches to roof-system engines, so a roof system must be registered before it can run
# (A11). Until ARC-05a that was a by-product of the E2 import above, which registered the wood-shake package only; ARC-05a
# kept that set as data (installed_packages.ASSEMBLY_ENTRY_PACKAGES). FRAME ARC-06a: that set is now every installed
# package (owner direction), so page 2 — which reaches the engine through this module — lists every installed covering
# on a fresh load and requires an explicit declaration. This module still names no package.
import installed_packages as _installed_packages
_installed_packages.install_assembly_roof_systems()
from candidate_emitters import emit_valley_candidates          # v93: THE valley facet-pair source (bordering_roof_face_ids)
from operation_dimension import R_AND_R, REPLACE                  # v93: the canonical operation constants
from transition_events import (
    replaced_face_ids,                                            # v93: THE replaced-facet set (the one Path R reads)
    active_transitions as _active_transitions,
    engine_bands,
    selected_transition_repairs,
    transition_metal_facts,
    path_r_transitions,
    transition_bands_by_face,
    system_boundary_band_for_face,                                # FRAME v106.3b: the same band, on a boundary
    transition_contact_lf,
    held_transitions as _held_transitions,                        # FRAME MB-01a r1: THE transition hold authority
    reinforcement_width_states as _reinforcement_width_states,    # FRAME MB-01b R3a r1: the editable S1 width (§1g)
    WIDTH_OK as _WIDTH_OK,                                        # FRAME MB-01b R3a r1
    convex_geometry as _convex_geometry,                          # FRAME MB-01b R3a r1: the echo's geometry label
    non_coursed_transitions as _non_coursed_transitions,          # FRAME MB-01b R3a r1: the echo's membrane breaks
    one_sided_splice_states as _one_sided_splice_states,          # FRAME MB-01b R3a-OS r1: the one-sided splice (§1h)
    splice_slab_clip as _splice_slab_clip,                        # FRAME MB-01b R3a-OS r1: the ONE band clip
    SPLICE_OK as _SPLICE_OK,                                      # FRAME MB-01b R3a-OS r1
    TRANSITION_HOLD_UNSUPPORTED as _TRANSITION_HOLD_UNSUPPORTED,  # FRAME MB-01b R3a-OS r1: the hold vocabulary
    convex_overlap_states as _convex_overlap_states,              # FRAME MB-01b R3b r1: the convex overlap (§1i)
    convex_overlap_released as _convex_overlap_released,          # FRAME MB-01b R3b r1
    convex_overlap_hold_reason as _convex_overlap_hold_reason,    # FRAME MB-01b R3b r1
    CONVEX_OVERLAP_OK as _CONVEX_OVERLAP_OK,                      # FRAME MB-01b R3b r1
    CONVEX_HOLD_INTERFERENCE as _CONVEX_HOLD_INTERFERENCE,        # FRAME MB-01b R3b r1
    mixed_transition_states as _mixed_transition_states,          # FRAME MB-01b R3c r1: the mixed non-valley run (§1j)
    mixed_reason as _mixed_reason,                                # FRAME MB-01b R3c r1
    mixed_hold_record as _mixed_hold_record,                      # FRAME MB-01b R3c r1
    MIXED_OK as _MIXED_OK,                                        # FRAME MB-01b R3c r1
    MIXED_PENDING as _MIXED_PENDING,                              # FRAME MB-01b R3c r1
    MIXED_HOLD_INTERACTION as _MIXED_HOLD_INTERACTION,            # FRAME MB-01b R3c r1
    _pt2 as _edge_pt2,                                            # FRAME MB-01b Q4-EDGE r1: a point on the facet's own plane
    localized_transition_geometry as _localized_transition_geometry,   # FRAME MB-01b OS-LOCAL r1: the run and frames (§1k)
    localized_frame_box as _localized_frame_box,                       # FRAME MB-01b OS-LOCAL r1
    _poly_area as _edge_poly_area,                                # FRAME MB-01b Q4-EDGE r1
    pitch_break_zone as _pitch_break_zone,                        # FRAME MB-01b R3c r1: a neighbouring strip's footprint
)
from notch_candidate_emitter import emit_notch_candidates, encoding_b_candidate as _emit_encoding_b_candidate
from notch_candidate_emitter import emit_merged_slope_candidates   # FRAME WS03j (WS-K-08): plain splits too
from notch_candidate_emitter import indeterminate_plain_splits   # FRAME WS03j1 (WS-K-08): no frame anchor -> held
# ONE AUTHORITY for "does this appurtenance disturb the shake field?". module1_service imports
# the SAME function for the diagram, so the picture cannot disagree with the scope.
from shared_category_registry import appurtenance_carves, is_power_vent
from shared_category_registry import package_uses as _package_uses   # FRAME MB-01b Q4-EDGE r1: membership only
from shared_category_registry import low_slope_line_problems   # FRAME MB-01c / Q8-A r1: core validates the adapter's lines (D2)
import json as _lsc_json   # FRAME MB-01c / Q8-A r1: the canonical binding
# FRAME AP-04b r2: the vent-pipe rain cap / cap + collar — the SHARED component catalog (never a package's)
from appurtenance_types import JackComponentError, component_line as _component_line, \
    validate_component_row as _validate_component_row
# FRAME AP-04c r1: the chimney-top parts — the SAME shared catalog (never a package's)
from appurtenance_types import ChimneyTopError, validate_chimney_top_row as _validate_chimney_top_row, \
    check_chimney_top_group as _check_chimney_top_group, chimney_top_lines as _chimney_top_line_parts, \
    chimney_top_category_on_other as _chimney_top_category_on_other, CHIMNEY_HOST_TYPE as _CHIMNEY_HOST_TYPE
from appurtenance_types import other_category_not_single_item as _other_category_not_single_item   # FRAME AP-03 r1 (M2)
from shared_category_registry import (field_category_id, line_system, material_splits,   # FRAME v104c: per system
                                      sole_category_package, RegistryWiringError)       # v104d: the mixed-roof gate


@dataclass(frozen=True)
class EdgeContribution:
    line_id: str
    edge_type: str
    contact_LF: float
    edge_total_LF: float
    component: str
    # FRAME v105.3: the roof system of the facet(s) that contributed this edge — stamped where the component's face id
    # is in hand (never looked up from the line). The per-edge scope line is expanded by THIS system's engine.
    system_id: str = ""
    # FRAME WS03h (Director v2.419; Owner rule WS-K-07): the CONTACTED PORTIONS of this physical run, as (d0, d1) distances
    # along the run from its line's first point, when the owning package declares all-source contact; None = a contact
    # length only (every other package, exactly as before). Uncompared and unserialised: the dedupe reads it to count a
    # run's contact ONCE across sources; no output carries it.
    contact_intervals: Optional[Tuple[Tuple[float, float], ...]] = _dc_field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class ComponentAssembly:
    label: str
    face_id: str
    component_type: str
    geometry_status: str
    surface_status: str
    reason: str
    iface: M1Interface
    scope_lines: Tuple[ScopeLine, ...]
    edge_contributions: Tuple[EdgeContribution, ...]


@dataclass(frozen=True)
class AggregatedScopeLine:
    item: str
    category_id: str
    qty: float
    unit: str
    gate: str
    # The Xactimate code the line will actually be billed under. Additive: defaults to None, so every
    # existing construction is unchanged. It was previously DROPPED at aggregation, so the size the
    # user set on page 2 never reached the report at all.
    xact_code: Optional[str] = None
    # THE AUTHORITY that puts this item in a proper repair — "IRC drip edge", "CSSB ridge detail",
    # "mfr / IRC flashing". Every ScopeLine has carried one all along; _aggregate_lines DROPPED it,
    # exactly as it dropped xact_code (fixed in v48). The consequence was severe: §5 could only print
    # the bare word "required", which is the TOOL drawing the conclusion — the very thing an adjuster
    # pushes back on. The report is supposed to DEMONSTRATE and let the reader conclude; it could not,
    # because the reason was destroyed before it reached the renderer.
    citation: Optional[str] = None
    # FRAME v104c: the roof system the merged lines came from. A SPLIT category (the default) never mixes systems,
    # so it carries its one material; a MERGED category carries the common material, or None when two systems summed.
    material_profile_id: Optional[str] = None
    # FRAME MB01d-K9 r1e C4: every field-material receipt (scope_contract.FieldMaterialReceipt) of the lines merged into this
    # one, in collection order. Additive: never part of the merge key, the quantity, equality, repr or any display.
    field_receipts: Tuple[object, ...] = _dc_field(default=(), compare=False, repr=False)


@dataclass(frozen=True)
class SystemBoundaryDisclosure:
    """A facet this claim does NOT scope, and what reached it anyway (FRAME v106.1).

    THE REASON THIS EXISTS AT ALL is the rule already written into this file for appurtenance dedupe:
    "An over-scope is visible and correctable; an under-scope is not." Dropping an excluded facet's band
    silently would be exactly that invisible under-scope — the tear-off that vanished on Killarney F36 at
    v90, which entry 91 then "fixed" by billing shake onto a surface that is not shake. So every drop
    leaves a receipt the report prints.
    """
    face_id: str
    designator: str
    edge_id: str
    edge_type: str
    dropped_SF: float
    reason: str


@dataclass(frozen=True)
class UnsupportedOperation:
    """FRAME ARC-06a (B1) — a confirmed repair event the facet's OWN roof-system package REFUSED, or a union that spans
    two materials, recorded instead of computed.

    Until ARC-06a such an event was computed with WOOD SHAKE's geometry (the claim-level profile) and billed as if it
    were a valid membrane repair. Now the facet's package is asked; when it refuses by name (MODBIT: "what a membrane
    valley repair disturbs has not been ruled on"), the component contributes NO area, NO lines and NO valley LF, the
    rest of the roof is computed exactly as before, and this receipt names the facet, the event, the system and the
    package's own words. Any entry makes the claim UNRESOLVED: comparison and report export refuse it (page 4)."""
    face_id: str
    designator: str
    component_type: str
    event: str
    system_id: str
    kind: str          # "PACKAGE_REFUSED" (the package raised NotImplementedError) | "SYSTEM_BOUNDARY" (cross-material union)
    reason: str


@dataclass(frozen=True)
class HeldOperation:
    """FRAME ARC-06a (E) — physical work the engine can LOCATE but may not PRICE OR SCOPE, because the owning roof
    system's package declares no rule for it and the owner has not ruled one. Nothing is billed for it; the measured
    basis is kept so the owner sees exactly what is held; any entry makes the claim UNRESOLVED (export refuses).
    One operation is held today, eave ice & water, for one of two causes (FRAME IMPFIX30: `cause` says which, so no reader has to
    read the sentence): HOLD_NO_PACKAGE_RULE, the eave's covering declares no `roof_eave_ice_and_water` operation, which needs an owner
    ruling; HOLD_NO_UNIQUE_BUILDING, the measurement does not place the edge on one building, which no ruling settles."""
    operation: str
    system_id: str
    basis: Tuple[Tuple[str, float], ...]       # (name, value) — e.g. (("eave_LF", 22.4),)
    edge_ids: Tuple[str, ...]
    reason: str
    cause: str = ""                            # FRAME IMPFIX30: HOLD_NO_PACKAGE_RULE | HOLD_NO_UNIQUE_BUILDING
    building: str = ""                         # FRAME IMPFIX30: the building's own words when the measurement holds several and this one is known


HOLD_NO_PACKAGE_RULE = "NO_PACKAGE_RULE"
HOLD_NO_UNIQUE_BUILDING = "NO_UNIQUE_BUILDING"


@dataclass(frozen=True)
class PendingConfirmation:
    """FRAME MB-01b R4a r1 — work the engine HAS computed but may not export until the ESTIMATOR confirms one fact on page 2.

    Distinct from UnsupportedOperation (a package refused the event) and HeldOperation (an OWNER ruling is missing): this
    is the estimator's own decision outstanding, and its words say so. The first kinds (Owner field ruling MB-01 Q6):
      REPAIR_PATCH_OVERLAP     the repair cut-backs of two or more appurtenances on one facet overlap and no confirmed
                               combined patch covers exactly them — separate patches would bill the shared area twice;
      REPAIR_PATCH_RECONFIRM   a confirmed combined patch no longer covers a member's cut-back (or a member no longer
                               bills a patch) after an edit — the estimator confirms it again (FRAME MB-01b R4a r3,
                               QA-R4a-r2-F1: also when the members' CURRENT cut-backs no longer form one connected group
                               of positive-area overlaps — a member moved apart; re-confirming alone cannot clear it);
      REPAIR_PATCH_CROSS_FACET overlapping cut-backs on two facets of ONE merged (coplanar) slope — combining across facets
                               is not supported yet (Director ruling D-4), so it is held, never merged or double-billed;
      REPAIR_PATCH_BOUNDARY    (FRAME MB-01b R4a r2, QA-R4a-O1) a confirmed combined patch that reaches off its host
                               facet's PHYSICAL roof surface by more than the package's cut-back allowance, beyond what
                               its members' own cut-backs need — it is never billed or resized; the estimator adjusts it.
      REPAIR_PATCH_OPENING     (FRAME MB-01d K9 r1, QA-A-F-01) a confirmed combined patch covers an opening or item FRAME
                               cannot measure as membrane (malformed / overlapping opening geometry, an opening over a
                               repaired footprint, selected or hand-placed work that is not a member) — never billed gross.
    The scope lines stay exactly as they were computed (the separate patches), so page 2 shows what is billed now; any
    entry makes the claim UNRESOLVED and workbench_seam.scope_export_gate refuses every export."""
    kind: str
    host_face_id: str
    members: Tuple[str, ...]                       # display ids (XML penetration id / hand designator)
    member_keys: Tuple[Tuple[str, str], ...]       # (source, marker_id): ("XML", "F96") / ("USER", "U1")
    basis: Tuple[Tuple[str, float], ...]           # (name, value) — cut-backs, overlap, union, covering rectangle
    covering: Tuple[float, float, float, float]    # the smallest covering rectangle (x, y, width, height), facet frame
    reason: str
    # For page 2's panel, all from the engine (the page holds no band or cut-back rule): each member's cut-back rectangle
    # (marker_id, x0, y0, x1, y1) in the host frame, the repair-patch lines billed NOW for these members, and the lines
    # ONE patch of the smallest covering rectangle would bill (a preview — nothing is billed until confirmed).
    member_boxes: Tuple[Tuple[str, float, float, float, float], ...] = ()
    billed_now: Tuple[str, ...] = ()
    as_one: Tuple[str, ...] = ()


LOW_SLOPE_CATEGORY_IDS = frozenset(("ROOF_DRAIN", "ROOF_PITCH_POCKET", "CUSTOM_PAN_FLASHING"))   # FRAME MB-01c / Q8-A r1
LOW_SLOPE_B_CATEGORY_IDS = frozenset(("ROOF_SCUPPER", "ROOF_CURB", "ROOF_CURB_WOOD_NAILER"))   # FRAME MB-01c / Q8-B r1


def lsc_b_refused_other_categories():
    """FRAME MB-01c / Q8-B r1: the ids an ordinary OTHER row may never carry — the three B shared ids and every registered package's
    declared curb-flashing ply id (read from the registry declaration; core names no package id)."""
    from shared_category_registry import low_slope_ply_category, registered_packages
    return LOW_SLOPE_B_CATEGORY_IDS | frozenset(c for c in (low_slope_ply_category(x) for x in registered_packages()) if c)


class LowSlopeComponentError(ValueError):
    """FRAME MB-01c / Q8-A r1 — a shared low-slope component record (or its marker inventory) that the engine refuses by name: a
    malformed, crafted or incomplete-authority record, or a Q8 category on an ordinary OTHER row. Nothing is billed; the claim is
    refused before any output (the r1b R1 / R2 classes)."""


@dataclass(frozen=True)
class LowSlopeHold:
    """FRAME MB-01c / Q8-A r1 (r1b §3.1; Director C3) — ONE blocking outcome of a shared low-slope object, in the engine's own
    words: STALE / PENDING (the estimator's action on page 2) or HELD / UNSUPPORTED (work FRAME does not compute or bill yet).
    workbench_seam.scope_export_gate reads these directly; a claim with none is byte-identical (default ())."""
    record_class: str                          # "STALE" | "PENDING" | "HELD" | "UNSUPPORTED"
    code: str
    object_id: str
    kind: str
    part: Optional[str]
    host_keys: Tuple[Tuple[str, str], ...]     # (source, marker_id)
    facet_ids: Tuple[str, ...]
    structure_id: str
    system_id: str
    reason: str


@dataclass(frozen=True)
class RoofAssemblyResult:
    components: Tuple[ComponentAssembly, ...]
    aggregated_scope: Tuple[AggregatedScopeLine, ...]
    affected_SF_raw_total: float
    affected_SF_display_total: float
    selected_valley_LF_total: float
    derivation_breakdown: Tuple[Mapping[str, str], ...]
    deduped_edges: Tuple[EdgeContribution, ...]
    edge_scope_lines: Tuple[ScopeLine, ...]
    # v61 full slope replacement: facet designators by kind, so the report can label the two shake
    # lines ("Slope replacement (facets M, O)" vs "Slope repair (facets J, K, N)"). Empty when a
    # roof has no replacement (repair-only) or no repair (full replacement) — additive, default ().
    replacement_facets: Tuple[str, ...] = ()
    repair_facets: Tuple[str, ...] = ()
    # v65 structure separation: {structure_id: (AggregatedScopeLine, ...)} keyed by the <ROOF id="…">
    # each facet belongs to. Additive and default-empty. For a single-structure roof the ONE entry is
    # byte-identical to aggregated_scope (a lone structure shares no edge across a boundary, so its
    # per-structure dedup equals the global dedup). The report shows structure headings only when this
    # has 2+ entries; otherwise it renders exactly as before.
    aggregated_scope_by_structure: Tuple[Tuple[str, Tuple[AggregatedScopeLine, ...]], ...] = ()
    # v65: (structure_id, total ROOF facet count) for every structure in the geometry — the count the
    # report heading shows ("Dwelling — 14 facets"). From the parser, not from what was repaired, so it
    # reflects the structure's size. Empty/single-entry when the XML has no multi-ROOF nesting.
    structure_facet_counts: Tuple[Tuple[str, int], ...] = ()
    # v69: per-structure affected SF (for §2's per-structure dual) and the replacement/repair facet
    # labels grouped by structure (for §3's per-structure slope callouts). Additive; empty/one-entry
    # for a single-structure roof, where the report renders byte-identically to before.
    structure_affected_SF: Tuple[Tuple[str, float], ...] = ()
    replacement_facets_by_structure: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    repair_facets_by_structure: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    # v71 DEFECT 3: eave ICE & WATER metadata for the report — basis (code/existing), computed
    # coverage, exposed eave LF, layer count, and the soffit depth used (None when defaulted). FRAME IMPFIX29: one building's own record (with its
    # structure_id and system_id); with several, {"entries": (each building's own record, ...)} and no combined figure. None
    # when the user did not assert eave IWS. The report cites the basis and states the layer count;
    # the "defaulted" fact never reaches the report (the page-2 warning carries that).
    eave_iws: Optional[Mapping[str, object]] = None
    # v93: ONE VOTE PER TWO-FACET COMPONENT — (structure_id, category_id, component_id, operation) for every
    # TRANSITION_FLASH-emitting transition and every billed VALLEY_METAL valley. The operation is decided
    # HERE, where the component's own two facets are known (Joseph 2026-10-26, see _two_facet_operation);
    # comparison_caller turns the votes into build_comparison's required_operations. Additive, default ().
    two_facet_operations: Tuple[Tuple[str, str, str, Optional[str]], ...] = ()
    # FRAME v106.1: one entry per facet-band this claim DECLINED to scope because the facet is excluded.
    # Additive and default-empty, like every field above it: a claim that excludes nothing is byte-identical.
    # The report prints these, so an excluded facet is never a silent subtraction.
    system_boundary_disclosures: Tuple[SystemBoundaryDisclosure, ...] = ()
    # FRAME v104d (QA Q1 (a)): the affected SF PER ROOF SYSTEM — claim-level and per structure — summed from the SAME
    # components, in the same order, as affected_SF_raw_total and structure_affected_SF, so with one system each is
    # that figure exactly. A component's system is the material its engine stamped on its lines. A component with area
    # whose lines carry no single material is filed under "" (unattributed), and comparison_caller then falls back
    # to the claim-level figure (which raises on a mixed roof). Additive, default (). Read by comparison_caller, which
    # hands key_and_normalize {system_id: SF} so each field covering's dual uses ITS system's area.
    system_affected_SF: Tuple[Tuple[str, float], ...] = ()
    structure_system_affected_SF: Tuple[Tuple[str, Tuple[Tuple[str, float], ...]], ...] = ()
    # FRAME ARC-06a (B1): repair events the facet's own package refused, or unions spanning materials — NOT computed,
    # NOT billed. Additive, default (): a claim with none is byte-identical. Non-empty = the claim is UNRESOLVED and
    # page 4 refuses to export it (workbench_seam / the bridge carry these to the pages).
    unsupported_operations: Tuple[UnsupportedOperation, ...] = ()
    # FRAME ARC-06a (E): roof-level work held for an owner ruling (see HeldOperation). Additive, default ().
    held_operations: Tuple[HeldOperation, ...] = ()
    # FRAME MB-01b R4a r1: estimator confirmations outstanding (PendingConfirmation) and every combined repair patch the
    # claim carries, as the engine validated it ({cluster_id, host_face_id, members, member_keys, x, y, width, height,
    # area_SF, union_SF, billed, bands}). Additive, default (): a claim with no overlapping repair cut-backs is
    # byte-identical. Non-empty pending = UNRESOLVED (export refused).
    pending_confirmations: Tuple[PendingConfirmation, ...] = ()
    repair_patch_clusters: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b R4b r1: every field repair and field-repair decision the claim carries, echoed with the engine's own layer
    # footprints, physical SF, status (BILLED / HELD / INCLUDED_IN_REPLACEMENT; decisions ACCEPTED / HELD / MOOT), holds and
    # the lines billed — so page 2 and every test can see a repair fired. Additive, default (): a claim without field repairs
    # is byte-identical.
    field_repairs: Tuple[Mapping[str, object], ...] = ()
    field_repair_groups: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b R5a r1: every ordinary wall run of a replaced facet whose covering declares `wall_assembly_scope`, and every
    # saved wall-run answer that no longer matches one, echoed with the engine's own status, holds, facts and billed lines —
    # so page 2 lists exactly the runs the engine found and the report states each run's facts. Additive, default (): a claim
    # with no such run and no answer is byte-identical.
    wall_runs: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b R3a r1: every ACTIVE pitch break with a facet of a covering that has no course geometry, and every affected
    # convex break the convex reader holds, echoed with the engine's own status (BILLED / PENDING / HELD), holds, words and —
    # for a released concave reinforcement — the width billed (default or confirmed); plus every saved width answer that no
    # longer applies (STALE). So page 2 shows exactly the breaks the engine found, in its own words, and never borrows
    # coursed (wood-shake) wording for a membrane break. Additive, default (): a claim with no such break is byte-identical.
    pitch_break_transitions: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b Q4-EDGE r1 — the perimeter edge assembly (Owner field ruling MB-01 Q4 / Q5; Q4-EDGE r1 build authorization
    # 2026-12-01). `application_methods`: one entry per replaced, in-scope facet whose covering bills the edge assembly — its
    # existing / proposed application method answer, its eave / rake runs and status (ANSWERED / PENDING / NOT_REQUIRED /
    # STALE). `edge_assemblies`: one entry per eave / rake run of such a facet that qualifies for ordinary drip edge (the 95%
    # continuous-run rule) — its answer, its binding, its status (BILLED / PENDING / HELD / STALE), its lines and its RAW
    # receipts (the one source the report reconciles from). Both additive, default (): a claim with no such facet and no saved
    # answer is byte-identical.
    application_methods: Tuple[Mapping[str, object], ...] = ()
    edge_assemblies: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b Q2-VALLEY r1: one entry per MODBIT-style valley RUN with work on this claim (BILLED / PENDING / STALE / HELD), its
    # facts, per-facet footprints, lines and one raw receipt per line (the comparison's canonical source). () on every other claim.
    valley_assemblies: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b Q5-LAYERS r1: one entry per replaced, in-scope facet whose covering declares `layer_stack_scope` (RELEASED /
    # PENDING / HELD), plus every saved layer-stack facet record that no longer applies (STALE / HELD) — its effective assignment
    # (group or override), the confirmed layers, boards, deck and suitability, the physical removal facts (unpriced), retained
    # layers, installed boards and one raw receipt per installed-board line (the comparison's canonical source), and the net board
    # buildup change (inches; known boards only). () on every other claim: a claim with no such facet and no answer is byte-identical.
    layer_stacks: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01b OS-LOCAL r1: one entry per localized pitch-break repair the claim carries (BILLED / PENDING / STALE / HELD) — its
    # run, facets, binding, confirmation, developed-surface layers, per-facet boxes, areas and lines. () on every other claim.
    localized_transition_repairs: Tuple[Mapping[str, object], ...] = ()
    # FRAME MB-01c / Q8-A r1: one entry per shared low-slope object (drain, pitch pocket, custom pan, expansion-joint identity;
    # scupper / curb identity only) and every blocking outcome as a typed LowSlopeHold (the export gate's Q8 source). () on every
    # other claim — the raw payload gains exactly these two empty keys (Director C3, A05-B1); every other output is byte-identical.
    low_slope_components: Tuple[Mapping[str, object], ...] = ()
    low_slope_holds: Tuple["LowSlopeHold", ...] = ()
    # FRAME IMPFIX30 (Owner v2.540): each building's own field covering, for display (field_by_building_display). () for one measured building.
    field_by_building: Tuple[Mapping[str, object], ...] = ()
    # FRAME IMPFIX31: the claim's field covering per system (field_by_system_display), so page 2 has the package's own label beside the one-system
    # figure too. Display only; nothing is saved or summed from it.
    field_covering: Tuple[Mapping[str, object], ...] = ()


mkframe_pts = _quiet_import_regression_symbol("mkframe_pts")
appurtenance_zone_geometry = _quiet_import_regression_symbol("appurtenance_zone_geometry")   # FRAME v102: the TYPE decides the zone
appurtenance_zone_holes = _quiet_import_regression_symbol("appurtenance_zone_holes")         # FRAME v103: a point zone is not carved by its own hole

_EDGE_DRIVEN_CATEGORIES = {
    "RIDGE_CAPS",
    "HIP_CAPS",
    "STARTER",
    "DRIP_EDGE",
    "STEP_FLASH",
    "ENDWALL_FLASH",
}

# ---- THE CROSS-COMPONENT APPURTENANCE DEDUPE SET — ONE DEFINITION, TWO CALL SITES ------------------
# FRAME v106.6b. This set decides which lines collapse to ONE when the user has linked several markers as
# one physical object. The rule it encodes, unchanged since the grouping build:
#
#   A COUNT OF THE PHYSICAL OBJECT DEDUPES. A QUANTITY OF MATERIAL DOES NOT.
#
# One chimney gets one flashing however many planes it penetrates, so CHIMNEY_FLASH is here. But the
# carved affected AREA, the APPURT_IWS and — new at v106.6b — the membrane LEG and the repair PATCH are
# quantities of material on each plane the object really does penetrate, so they are NOT here and must
# never be added. Deduping a material quantity under-scopes the claim invisibly; an over-scope is visible
# and correctable, an under-scope is not.
#
# WHY IT IS ONE NAME NOW. Until v106.6b this nine-id set existed as TWO identical literals 1,034 lines
# apart — one local to `assemble_full_roof_scope`, one module-level for `_aggregate_by_structure`. Adding
# SKYLIGHT_UNIT to one and not the other would make the whole-roof scope and the per-structure scope
# disagree, silently, on multi-structure claims only. Nothing linked them and nothing would have caught
# the drift, so the duplicate is removed rather than kept in sync by hand.
#
# THIS NAME IS AUTHORITATIVE. Both call sites read it and no other copy exists.
_APPURT_MATERIAL_CATEGORIES = {
    "CHIMNEY_FLASH", "SKYLIGHT_FLASH", "PIPE_JACK_FLASH", "BOX_VENT",
    "TURBINE_VENT", "VENT_CAP", "CHIMNEY_CHASE_COVER", "RIDGE_VENT", "UNMAPPED",
    # FRAME v106.6b: the skylight UNIT — its own detach-and-reset or replacement. One skylight is one
    # unit however many planes its curb crosses, so it is a count and it dedupes. Its sibling line, the
    # 4in membrane curb leg, bills MODBIT_FIELD_RR and is deliberately absent: that is material.
    "SKYLIGHT_UNIT",
}


def _shake_measurements_from_selection(confirmed_selection: Mapping[str, object]) -> Mapping[str, object]:
    # FRAME ARC-06a: the ONE claim-level profile read is roof_systems.claim_geometry_profile (identical logic). This
    # helper and the two below are byte-identical in module1_service.py and module2_assembly.py (appurtenance A8b).
    return _claim_geometry_profile(confirmed_selection)


def _facet_geometry_profile(face_id, confirmed_selection) -> Mapping[str, object]:
    """FRAME ARC-06a (B1): the profile the GEOMETRY of `face_id`'s repair events runs with — the facet's own package
    and profile (roof_systems.geometry_profile_for_facet). The claim-level profile when the facet's system is the
    claim profile's system (every single-system claim: unchanged); otherwise the facet's own. The SCOPE side
    (M1Interface.measured_profile) is untouched: it keeps the claim-level profile exactly as before. One registry
    function for both the diagram and the scope, so the diagram draws exactly what the scope computes."""
    return _geometry_profile_for_facet(face_id, confirmed_selection or {},
                                       _shake_measurements_from_selection(confirmed_selection or {}))


def _members_geometry_profile(member_face_ids, confirmed_selection, context) -> Mapping[str, object]:
    """FRAME ARC-06a (B1): the ONE profile a union across several facets (a merged slope) runs with. The members must
    carry one roof system (system_for_facets raises RegistryWiringError on a SYSTEM BOUNDARY) and, in a project, one
    profile; a union across materials is never computed with either side's geometry."""
    return _geometry_profile_for_facets([str(m) for m in member_face_ids], confirmed_selection or {},
                                        _shake_measurements_from_selection(confirmed_selection or {}), context)


def _unsupported_record(geom, face_id, component_type, event, confirmed_selection, exc, kind):
    """One UnsupportedOperation receipt — the facet, its event, the system it resolves to and the refusal's words."""
    fid = str(face_id)
    members = fid.split("+")
    designator = "+".join(str(getattr(geom.faces.get(m), "designator", "") or m) if m in geom.faces else m
                          for m in members)
    try:
        sid = system_for_facets(members, confirmed_selection) if len(members) > 1 else system_for_facet(fid, confirmed_selection)
    except _RegistryWiringError:
        sid = "+".join(str(system_for_facet(m, confirmed_selection)) for m in members)
    return UnsupportedOperation(face_id=fid, designator=designator, component_type=component_type, event=str(event),
                                system_id=str(sid), kind=kind, reason=str(exc) or type(exc).__name__)


# FRAME ARC-04a: `_iface_profile` RETIRED. It projected the measured profile onto M1Interface's three wood-shake fields
# with core-held 7.0 / 10.0 / 24.0 fallbacks. The interface now carries the resolved profile opaquely
# (`measured_profile=`), and the scoping package resolves its own dimensions and defaults (the wood-shake package's
# interface_profile — "all three, never a subset" is kept there).

# FRAME WS03j (Director v2.425; Owner ruling WS-K-08, 2026-12-21) — ONE PHYSICAL WOOD SHAKE SLOPE.
# "A merged slope should be treated as one slope for both repairs and full replacement." An EagleView HIDDEN-line
# subdivision of one continuous plane (the merged-slope candidates of notch_candidate_emitter: same pitch and fall direction,
# joined by HIDDEN lines — a plain split or around a notch) whose members all carry ONE covering that DECLARES the rule
# (geometry_core.declares_one_physical_slope) is ONE slope before any selection is applied:
#   * a valley repair picked on any member is the slope's merged repair (one datum, course grid, net area, valley claim);
#   * a full replacement through EVERY member is one replacement of the slope; through only some members it is HELD by name
#     (no partial output) — an older or stale payload is never silently expanded;
#   * a repair on a slope that is also replaced is refused, as it always was for one facet;
#   * a high-roof (2-story) assertion on only some members is HELD by name (conflicting), never guessed;
#   * collinear runs of one type meeting at a seam point are ONE run for the existing per-run rules and rounding.
# Source member ids are kept for picking, audit and drawing. An undeclared covering (MODBIT) keeps every member separate,
# exactly as before; a plain split it is handed as a merged pick is returned to its members' own picks.

SLOPE_VALLEY_REFERENCES_KEY = "slope_valley_references"   # FRAME WS03j2 (Director v2.429 D4): set by workbench_seam only


# FRAME WS03j8 (Director v2.442 D): the valley reference records (SLOPE_VALLEY_REFERENCES_KEY) and the claim origin (CLAIM_ORIGIN_KEY)
# are decisions FRAME writes for itself while it reads a request. A caller (page payload, saved or replayed selection, direct
# engine call) cannot supply them: a stale, repeated or altered copy could fabricate a hold or a claim decision, or contradict the
# work billed. FRAME's own records travel as these two private types; any other value under either key is refused by name
# (refuse_caller_internal_records) and nothing is computed from it - the records are always recomputed from the submitted rows.
class EngineRecords(list):
    """FRAME's own valley reference records (never a caller's list)."""


class EngineOrigin(dict):
    """FRAME's own claim origin record (never a caller's mapping)."""


class CallerInternalRecordError(ValueError):
    """A request that carries one of FRAME's internal records (refused by name; nothing is computed from it)."""


def engine_records(rows) -> "EngineRecords":
    return EngineRecords(list(rows or ()))


def refuse_caller_internal_records(selection: Mapping[str, object], *, caller: bool = False) -> None:
    """Refuse by name a selection that carries an internal record FRAME did not write in this build. caller=True (the public
    entries: workbench_seam / workbench_diagram_data) refuses the keys whatever their value; otherwise (the engine) only a value
    that is not FRAME's own record type is refused. The submitted value is never echoed."""
    sel = selection if isinstance(selection, Mapping) else {}
    for key, kind in ((SLOPE_VALLEY_REFERENCES_KEY, EngineRecords), (CLAIM_ORIGIN_KEY, EngineOrigin)):
        if key in sel and (caller or not isinstance(sel.get(key), kind)):
            raise CallerInternalRecordError(
                f"FRAME: the request carries {key}, a record FRAME writes for itself while it reads the submitted rows (a stale, "
                f"replayed or altered copy could invent a hold or a claim decision). It cannot be supplied by a caller; nothing was "
                f"computed. Remove {key} and build again - FRAME recomputes it from the rows (Director v2.442).")


# FRAME WS03j6 (Director v2.438 B, I3): THE ONE reading of which shape a selection is. A selection carrying ANY of the four confirmed
# repair collections is the five-collection confirmed shape (page 2 never sends them: page2.buildUiSelection emits only the
# page-shaped collections); its absent keys read exactly as the engine always read them (module1_service / this module use
# .get(key, [])): an absent repair collection is empty and an absent claim list is no claim (WS-K-09: no metal is invented). It used
# to be confirmed only when all five keys were present, so a payload missing one fell into the page conversion, lost every valid
# repair and returned an empty scope with export open. A repair collection that is not a list, and page-shaped rows beside
# confirmed collections (two readings of one request), are refused by name: FRAME does not choose which to read.
CONFIRMED_REPAIR_KEYS = ("single_valley_repairs", "multi_valley_facets", "penetration_appurtenance_repairs", "notch_repairs")
CONFIRMED_SHAPE_KEYS = ("selected_valley_ids",) + CONFIRMED_REPAIR_KEYS
PAGE_SHAPE_KEYS = ("valley_intersections", "appurtenances", "notches")


def confirmed_selection_shape(selection: Mapping[str, object]):
    """None for a page-shaped (or empty) selection; otherwise the confirmed selection with every absent confirmed key present and
    empty (the same object when nothing is absent). Raises ConfirmationValidationError for a malformed or mixed request."""
    from confirmation_builder import ConfirmationValidationError
    sel = selection or {}
    present = [k for k in CONFIRMED_REPAIR_KEYS if k in sel]
    if not present:
        return None
    for k in present:
        if not isinstance(sel.get(k), (list, tuple)):
            raise ConfirmationValidationError(f"{k} must be a list of records (a confirmed selection's repair collection)")
        # FRAME WS03j7 (Director v2.440 B): a nested entry that is not a record is refused by collection and row (1-based), never echoed
        for _i, _row in enumerate(sel.get(k), 1):
            if not isinstance(_row, Mapping):
                raise ConfirmationValidationError(f"{k} row {_i} is not a record (each confirmed repair row must be a mapping)")
    page = [k for k in PAGE_SHAPE_KEYS if k in sel and sel.get(k) not in (None, [], ())]
    if page:
        raise ConfirmationValidationError(
            f"the selection carries confirmed repair collections ({', '.join(present)}) and page-shaped rows ({', '.join(page)}) "
            f"- two readings of one request; FRAME does not choose which to read. Send one shape.")
    missing = [k for k in CONFIRMED_SHAPE_KEYS if k not in sel]
    if not missing:
        return sel
    return {**dict(sel), **{k: [] for k in missing}}


CLAIM_ORIGIN_KEY = "valley_claim_origin"   # FRAME WS03j7: who authorized each claim (set by the seam / confirmed_row_claim_flags)


def confirmed_row_claim_flags(selection: Mapping[str, object]):
    """FRAME WS03j6 / WS03j7 / WS03j8 (Director v2.442 B, C, CQ1-CQ3; WS-K-08 / WS-K-09): (selection, holds) for the confirmed shape.
    A single / multi row that carries a valley-length claim flag is read strictly (workbench_seam._claim_flag):
    - unreadable, or aliases on ONE row that disagree: the row is removed and held by name for its facet (a genuine conflict);
    - every submitted valley id is CLASSIFIED first (confirmation_builder's one classifier): a malformed id never becomes a claim
      (it used to be claimed as its text - "None", "True", a list or record rendered as text) and the row goes on unchanged to the
      field validation, which holds it by field without echoing it;
    - repeated rows of ONE physical repair (the same facet and valley - or valley set - whatever their labels, flag presence or
      flag values) are read as one repair: its flags are pooled (a true and an omitted / null flag agree), but a true and a false
      on the same repair are irreconcilable - no claim is taken from those picks and a named VALLEY CLAIM hold is returned;
    - true (CQ1): that repair's own authority - its valley is claimed once, even with an empty or absent claim list; a false on
      another repair never vetoes it;
    - false / null / no flag: the row claims nothing and vetoes nothing, EXCEPT (CQ2) where every repair of a valley the claim list
      names explicitly declines it and no repair affirms it or is silent: FRAME cannot tell which is meant, so that valley is
      taken off the claim list (no metal, no valley ice & water) and a named VALLEY CLAIM hold is returned. Repeating the list entry
      adds no authority; a silent repair of that valley, or a slope (notch) row naming it, keeps the listed claim; with no list
      entry a decline is a genuine zero-metal case (valid, no hold).
    The flags are consumed here: the returned rows carry no claim-flag keys (candidate display refuses them by name). The origin
    is recorded under CLAIM_ORIGIN_KEY as FRAME's own record (EngineOrigin) so a claim whose only authority is later rejected can be
    told apart from an independent one (claim_authority_after_rejection)."""
    from workbench_seam import _claim_flag, _CLAIM_FLAG_KEYS
    from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text
    sel = selection or {}
    raw = sel.get("selected_valley_ids", ())
    listed = [t for t in (valley_id_text(v) for v in raw) if t is not None] if isinstance(raw, (list, tuple)) else []
    holds, changed, out, affirmed = [], False, {}, {}
    marks: Dict[Tuple[str, ...], Dict[str, set]] = {}     # one physical repair -> {valley -> flags seen}
    faces_of: Dict[Tuple[str, ...], str] = {}
    def _ids(key, row):
        if key == "single_valley_repairs":
            _st, _vid, _p = classify_valley_id(row)
            return ([_vid] if _st == "ok" else []), _st == "ok"
        _st, _vids, _p = classify_valley_id_list(row)
        return (list(dict.fromkeys(_vids)) if _st == "list" else []), (_st == "list" and not _p)
    for key in ("single_valley_repairs", "multi_valley_facets"):
        rows = sel.get(key, ())
        if not isinstance(rows, (list, tuple)):
            continue
        kept = []
        for it in rows:
            row = it if isinstance(it, Mapping) else None
            if row is None:
                kept.append(it); continue
            vids, _clean = _ids(key, row)
            ident = ("S" if key == "single_valley_repairs" else "M", str(row.get("face_id")),
                     "+".join(sorted(vids, key=_id_sort_key)))
            faces_of[ident] = str(row.get("face_id"))
            has_flag = any(k in row for k in _CLAIM_FLAG_KEYS)
            problem, yes, no = None, [], []
            if not vids and has_flag:                         # no usable id: the flag itself must still be readable
                _c, problem = _claim_flag(row, "(not named)")
            for vid in vids:
                claimed, problem = _claim_flag(row, vid)
                if problem:
                    break
                set_ = any(row.get(k) is not None for k in _CLAIM_FLAG_KEYS)
                (yes if claimed else (no if set_ else [])).append(vid)
            if problem:
                holds.append({"face_id": str(row.get("face_id")), "malformed": problem, "claim_flag": True}); changed = True
                continue
            # FRAME WS03j9 (Director v2.444 N1): the claim evidence is pooled per RUN on its side - (facet, valley) - so a single
            # repair also named inside a same-facet multi is the same intent for that run (a true and a false there disagree; a
            # silent copy is no second, independent repair); the multi's other runs keep their own evidence
            for vid in vids:
                _run = ("R", str(row.get("face_id")), vid)
                faces_of[_run] = str(row.get("face_id"))
                marks.setdefault(_run, {}).setdefault(vid, set()).add(True if vid in yes else (False if vid in no else None))
            if has_flag:
                kept.append({k: v for k, v in row.items() if k not in _CLAIM_FLAG_KEYS}); changed = True
            else:
                kept.append(it)
        out[key] = kept
    support = set()                                           # valleys a slope (notch) row names: silent support for the list
    for r in (sel.get("notch_repairs", ()) or ()):
        if isinstance(r, Mapping):
            _st, _vids, _p = classify_valley_id_list(r)
            support.update(_vids if _st == "list" else ())
    drop = []
    valleys = list(dict.fromkeys(v for m in marks.values() for v in m))
    for v in valleys:
        aff = [i for i, m in marks.items() if v in m and True in m[v] and False not in m[v]]
        con = [i for i, m in marks.items() if v in m and True in m[v] and False in m[v]]
        dec = [i for i, m in marks.items() if v in m and False in m[v] and True not in m[v]]
        sil = [i for i, m in marks.items() if v in m and m[v] == {None}]
        for i in aff:
            affirmed.setdefault(v, [])
            if faces_of[i] not in affirmed[v]:
                affirmed[v].append(faces_of[i])
        for i in con:
            holds.append({"claim_unattributed": v, "reason": "conflict", "face_id": faces_of[i], "kept": [faces_of[i]],
                          "rejected": [], "no_metal": not aff})
        if con and not aff and v in listed:
            drop.append(v)
        elif not aff and not con and v in listed and dec and not sil and v not in support:
            drop.append(v)                                    # CQ2: the list's only repairs decline it
            _kf = list(dict.fromkeys(faces_of[i] for i in dec))
            holds.append({"claim_unattributed": v, "reason": "declined", "face_id": _kf[0], "kept": _kf, "rejected": [],
                          "no_metal": True})
    extra = [v for v in affirmed if v not in listed]
    origin = EngineOrigin({"shape": "confirmed", "explicit": [v for v in listed if v not in drop], "rows": affirmed})
    res = dict(sel)
    if changed:
        res.update(out)
    if extra or drop:
        res["selected_valley_ids"] = [v for v in (list(raw) if isinstance(raw, (list, tuple)) else [])
                                      if valley_id_text(v) not in drop] + extra
    res[CLAIM_ORIGIN_KEY] = origin
    return res, holds


def claim_authority_after_rejection(selection: Mapping[str, object], origin, rejected):
    """FRAME WS03j7 (Director v2.440 A, I1 / I3-b): (selection, records). `rejected` lists (facet, valley) for rows that named a REAL
    valley of the report but were not accepted (wrong side, another member's valley). Such a row contributes no claim. A claim on
    that valley survives only on independent authority:
    - an accepted row that affirmed it (its own true flag);
    - page shape: the payload's own selected_valley_ids (supplied beside the rows, not derived from them);
    - confirmed shape: its claim list - unless an accepted repair of that valley remains and no accepted row affirms it: the list is
      the confirmed shape's only claim channel, so FRAME cannot tell whether the listed claim belongs to that repair or came from
      the rejected pick; it is NOT billed and a named VALLEY CLAIM hold record is returned (no guessed billing).
    Otherwise the claim is removed. An ID is never removed while valid authority survives; malformed input never creates a claim."""
    sel = dict(selection or {})
    if not rejected:
        return sel, []
    raw = sel.get("selected_valley_ids", ())
    claims = [str(v) for v in raw] if isinstance(raw, (list, tuple)) else []
    origin = origin or {"shape": "confirmed", "explicit": list(claims), "rows": {}}
    rej: Dict[str, List[str]] = {}
    for f, v in rejected:
        rej.setdefault(str(v), [])
        if str(f) not in rej[str(v)]:
            rej[str(v)].append(str(f))
    def _repaired_by(v):
        fs = []
        for r in (sel.get("single_valley_repairs", ()) or ()):
            if isinstance(r, Mapping) and str(r.get("valley_id")) == v:
                fs.append(str(r.get("face_id")))
        for r in (sel.get("multi_valley_facets", ()) or ()):
            if isinstance(r, Mapping) and v in [str(x) for x in (r.get("valley_ids") or ())]:
                fs.append(str(r.get("face_id")))
        for r in (sel.get("notch_repairs", ()) or ()):
            if isinstance(r, Mapping) and v in [str(x) for x in (r.get("valley_ids") or ())]:
                fs.append("+".join(str(m) for m in (r.get("member_face_ids") or ())))
        return list(dict.fromkeys(fs))
    drop, recs = set(), []
    explicit = {str(v) for v in (origin.get("explicit") or ())}
    for v, rf in rej.items():
        if [f for f in (origin.get("rows", {}) or {}).get(v, []) if f not in rf]:
            continue                                   # an accepted row's own claim
        kept = _repaired_by(v)
        if v in explicit and (origin.get("shape") == "page" or not kept):
            continue                                   # an independent list entry (page), or a listed claim with nothing to bill
        drop.add(v)
        if v in explicit:                              # confirmed shape: ambiguous authority - held, not billed
            recs.append({"claim_unattributed": v, "face_id": kept[0], "kept": kept, "rejected": rf})
    if drop:
        sel["selected_valley_ids"] = [v for v in claims if v not in drop]
    return sel, recs


def _ws09_union_overlapping_valley_rows(geom: EagleViewGeometry, sel: dict, ident) -> None:
    """FRAME WS03j9 (Director v2.444 D2-b): valley repair rows of ONE facet (singles or multis naming different valleys) whose
    repair zones physically overlap are one repair over the union of those zones - the equivalent multi-valley repair, so the
    shared zone is never added twice. Overlap is measured with the engine's own zone areas (the same _multi_valley_union_area
    the multi path bills): two rows overlap when the union of their valleys' zone is smaller than the sum of their own zones.
    Rows whose zones do not touch stay separate lines (disjoint work keeps its own line and rounding); rows on different facets,
    opposite sides or a merged slope are never touched (no pooling by facet). Each valley stays named once, so its length is
    claimed once. A row whose area cannot be computed is left as it is."""
    singles = list(sel.get("single_valley_repairs", ()) or ())
    multis = list(sel.get("multi_valley_facets", ()) or ())
    rows = []
    for k, src in (("single_valley_repairs", singles), ("multi_valley_facets", multis)):
        for it in src:
            try:
                m = _as_mapping(it); idn = ident(k, m)
            except Exception:
                idn = None
            if idn is None:
                rows.append(None); continue
            vs = (idn[2],) if k == "single_valley_repairs" else tuple(idn[2])
            rows.append((k, it, str(idn[1]), vs))
    by_face: Dict[str, List[int]] = {}
    for i, r in enumerate(rows):
        if r is not None:
            by_face.setdefault(r[2], []).append(i)
    _area_memo: Dict[Tuple[str, Tuple[str, ...]], Optional[float]] = {}
    def _area(face, vs):
        key = (face, tuple(sorted(set(vs), key=_id_sort_key)))
        if key not in _area_memo:
            try:
                _area_memo[key] = float(_multi_valley_union_area(geom, face, list(key[1]), sel))
            except Exception:
                _area_memo[key] = None
        return _area_memo[key]
    parent = {}
    def _find(i):
        while parent.get(i, i) != i:
            i = parent[i]
        return i
    changed = False
    for face, idx in by_face.items():
        if len(idx) < 2:
            continue
        for a_i in range(len(idx)):
            for b_i in range(a_i + 1, len(idx)):
                a, b = rows[idx[a_i]], rows[idx[b_i]]
                if set(a[3]) & set(b[3]):
                    overlap = True                     # a shared valley: the same band
                else:
                    aa, ab, au = _area(face, a[3]), _area(face, b[3]), _area(face, a[3] + b[3])
                    if aa is None or ab is None or au is None:
                        continue
                    overlap = au < aa + ab - 1e-6 * max(1.0, aa + ab)
                if overlap:
                    ra, rb = _find(idx[a_i]), _find(idx[b_i])
                    if ra != rb:
                        parent[rb] = ra; changed = True
    if not changed:
        return
    groups: Dict[int, List[int]] = {}
    for face, idx in by_face.items():
        for i in idx:
            groups.setdefault(_find(i), []).append(i)
    new_s, new_m, done = [], [], set()
    order = [i for i, r in enumerate(rows)]
    for i in order:
        r = rows[i]
        if r is None:
            (new_s if i < len(singles) else new_m).append((singles + multis)[i]); continue
        g = groups.get(_find(i), [i])
        if len(g) < 2:
            (new_s if r[0] == "single_valley_repairs" else new_m).append(r[1]); continue
        root = _find(i)
        if root in done:
            continue
        done.add(root)
        first = _as_mapping(rows[min(g)][1])
        vs = list(dict.fromkeys(v for j in sorted(g) for v in rows[j][3]))
        merged = {k: v for k, v in first.items() if k not in ("valley_id", "valley_ids")}
        merged["face_id"] = r[2]
        merged["valley_ids"] = vs
        merged["label"] = " + ".join(dict.fromkeys(str(_as_mapping(rows[j][1]).get("label", r[2])) for j in sorted(g)))
        new_m.append(merged)
    sel["single_valley_repairs"] = new_s
    sel["multi_valley_facets"] = new_m


def _valley_claim_hold(rc: Mapping[str, object], key: str, v: str):
    """FRAME WS03j7 / WS03j8 (Director v2.440 A, v2.442 B / CQ2): the named VALLEY CLAIM hold for one claim record."""
    reason = rc.get("reason") or "rejected"
    if reason == "declined":
        return (key, "valley_claim", "VALLEY CLAIM declined",
                f"selected_valley_ids lists {v}, but every repair of {v} (on {key}) declines its valley length (claim flag false) and "
                f"no repair claims it. FRAME cannot tell which is meant, so it bills no valley metal or valley ice & water for {v}; "
                f"the repair on {key} is kept. Claim {v} on that repair's own pick (claim_valley_lf: true), or remove {v} from the "
                f"claim list, and build again (Director v2.442).")
    if reason == "conflict":
        tail = (f"so it bills no valley metal or valley ice & water for {v}" if rc.get("no_metal", True)
                else f"so no claim is taken from those picks ({v} is claimed by another source and billed once)")
        return (key, "valley_claim", "VALLEY CLAIM picks disagree",
                f"Repeated picks of the one repair on {key} disagree on the valley length of {v} (one claims it, one declines it). "
                f"FRAME does not guess, {tail}; the repair on {key} is counted once. Send the pick once with one claim, and build "
                f"again (Director v2.442).")
    rj = ", ".join(str(x) for x in (rc.get("rejected") or ()))
    return (key, "valley_claim", "VALLEY CLAIM not attributed",
            f"selected_valley_ids lists {v}, and a rejected pick on {rj} also named {v}; no accepted pick claims it. FRAME cannot "
            f"tell whether the listed claim belongs to the repair on {key} or came from the rejected pick, so it bills no valley "
            f"metal or valley ice & water for {v}; the repair on {key} is kept. Claim {v} on that repair's own pick "
            f"(claim_valley_lf: true), or remove the claim, and build again (Director v2.440).")


def _ws08_groups(geom: EagleViewGeometry, notch_candidates: Mapping[Tuple[str, ...], Candidate], selection: Mapping[str, object]):
    """The declaring physical slopes: {members tuple -> candidate}, members of one covering that declares WS-K-08, none excluded."""
    _excl = {str(x) for x in (selection.get("excluded_facets", ()) or ())}
    out = {}
    for key, cand in notch_candidates.items():
        if len(key) < 2 or any(str(f) in _excl for f in key):
            continue
        try:
            systems = {str(system_for_facet(str(f), selection)) for f in key}
        except Exception:
            continue
        if len(systems) == 1 and declares_one_physical_slope(next(iter(systems))):
            out[tuple(str(f) for f in key)] = cand
    return out


def _ws08_group_valleys(geom: EagleViewGeometry, members: Sequence[str]) -> List[str]:
    """The VALLEY lines that border the slope's members (the valleys a repair of this slope may name)."""
    out: List[str] = []
    for f in members:
        for lid in geom.faces[str(f)].line_ids:
            if str(geom.lines[lid].type).upper() == "VALLEY" and str(lid) not in out:
                out.append(str(lid))
    return sorted(out, key=_id_sort_key)


def _ws08_unnamed_valleys(geom: EagleViewGeometry, members: Sequence[str], candidate: Candidate, selection: Mapping[str, object]) -> List[str]:
    """A merged pick that names no valleys: the slope's valleys the claim SELECTED (page 2 sends them in selected_valley_ids),
    else the candidate's own bordering valleys — exactly the old notch fallback. Never every valley of the slope (no silent
    expansion of a selection that did not name them)."""
    _ok = _ws08_group_valleys(geom, members)
    _sel = [str(v) for v in (selection.get("selected_valley_ids", ()) or ()) if str(v) in _ok]
    if _sel:
        return sorted(set(_sel), key=_id_sort_key)
    return [str(v) for v in candidate.params.get("bordering_valley_line_ids", ())]


def _ws08_canonical_selection(geom: EagleViewGeometry, notch_candidates, confirmed_selection: Mapping[str, object]):
    """(selection, held [(face_id, component_type, event, reason)], info) — the selection with every WS-K-08 slope treated as
    one slope. A claim with no declaring multi-member slope is returned unchanged (the same object's contents)."""
    # FRAME WS03j6 (Director v2.438 B, I3): the one shape reading (confirmed_selection_shape) - absent confirmed keys read as empty,
    # malformed or mixed requests refused by name; page-shaped rows are never read here, so rows that reach this engine without
    # confirmed collections are refused by name rather than silently priced as nothing.
    # FRAME WS03j8 (Director v2.442 D): an internal record this engine did not receive from FRAME itself is refused by name
    refuse_caller_internal_records(confirmed_selection or {})
    _shape = confirmed_selection_shape(confirmed_selection)
    if _shape is None:
        _pg = [k for k in PAGE_SHAPE_KEYS if (confirmed_selection or {}).get(k) not in (None, [], ())]
        if _pg:
            from confirmation_builder import ConfirmationValidationError
            raise ConfirmationValidationError(f"the selection carries page-shaped rows ({', '.join(_pg)}) and no confirmed repair "
                                              f"collections; the engine reads only the confirmed shape (convert it through workbench_seam)")
        _shape = confirmed_selection or {}
    _shape, _claim_holds = confirmed_row_claim_flags(_shape)
    # FRAME WS03j8 (Director v2.442 C): the same ONE field validation as the seam (a no-op on a selection the seam already read),
    # so a malformed valley id that reaches this engine directly, or the drawing, is held by field - never read as its text
    from workbench_seam import _validate_valley_fields
    _shape = _validate_valley_fields(geom, _shape)
    sel = dict(_shape)
    _origin = sel.pop(CLAIM_ORIGIN_KEY, None)          # FRAME WS03j7 (A): who authorized each claim
    _rej_real: List[Tuple[str, str]] = []              # (facet, real valley) for rows rejected here
    _vrefs_claim: List[Mapping[str, object]] = []      # VALLEY CLAIM records the seam already decided
    if _claim_holds:
        sel[SLOPE_VALLEY_REFERENCES_KEY] = engine_records(list(sel.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ()) + _claim_holds)
    # FRAME WS03j2 (Director v2.429 D4): the page-2 route's record of a merged-slope MEMBER pick whose valley could not be found
    # (kept out of the candidate lookup by workbench_seam). FRAME WS03j3 (Director v2.431 A): a slope row's own intent now
    # travels on the row itself — its named list, even an empty one, survives conversion — so no slope-keyed record is read: a
    # slope key cannot tell several rows on one slope apart.
    _vrefs_f: List[Mapping[str, object]] = []
    _vrefs_mal: List[Mapping[str, object]] = []      # FRAME WS03j4 (Director v2.433 A): malformed values held by the seam
    for _r in (sel.pop(SLOPE_VALLEY_REFERENCES_KEY, ()) or ()):
        _rm = _as_mapping(_r)
        if _rm.get("claim_unattributed"):
            _vrefs_claim.append(_rm)
        elif _rm.get("malformed"):
            _vrefs_mal.append(_rm)
        elif _rm.get("face_id") is not None and not _rm.get("member_face_ids"):
            _vrefs_f.append(_rm)
    groups = _ws08_groups(geom, notch_candidates, sel)
    info = {"groups": groups, "replaced_groups": [], "high_groups": set()}
    held: List[Tuple[str, str, str, str]] = []
    _vpending: Dict[Tuple[str, ...], Dict[str, object]] = {}
    def _ws08_named(row, key, ok):
        """(explicit, valid ids once, unresolved ids once) for ONE row: explicit when it NAMED its valleys (a list, even an
        empty one); valid = the named ids that are VALLEY lines of this slope; unresolved = every other named id, by name."""
        if row.get("valley_ids") is not None:
            raw = [str(v) for v in (row.get("valley_ids") or ())]
        else:
            return False, [], []
        valid: List[str] = []
        unres: List[str] = []
        for v in raw:
            if v in valid or v in unres:
                continue
            (valid if v in ok else unres).append(v)
        return True, valid, unres
    def _ws08_note(key, unres=(), empty=False, valid=False):
        p = _vpending.setdefault(tuple(key), {"unres": [], "empty": False, "valid": False, "malformed": [], "omitted": 0})
        p["unres"] += [v for v in unres if v not in p["unres"]]
        p["empty"] = p["empty"] or empty
        p["valid"] = p["valid"] or valid
    def _ws08_owners(v):
        """FRAME WS03j5: the roof facets a real VALLEY line borders ([] when it is not a valley line of this report)."""
        v = str(v)
        if v not in geom.lines or str(geom.lines[v].type).upper() != "VALLEY":
            return []
        return sorted((str(f) for f in geom.roof_faces if v in {str(x) for x in geom.faces[f].line_ids}), key=_id_sort_key)
    def _ws08_wrong(key, member, v, valid=False):
        p = _vpending.setdefault(tuple(key), {"unres": [], "empty": False, "valid": False, "malformed": [], "omitted": 0})
        w = (str(member), str(v), [f for f in _ws08_owners(v) if f != str(member)])
        p.setdefault("wrong", [])
        if w not in p["wrong"]:
            p["wrong"].append(w)
        p["valid"] = p["valid"] or valid
    def _ws08_describe(v, key):
        """FRAME WS03j6 (C): one unresolved id, described by what it is in this roof report."""
        t = _ws08_safe(v)
        ln = geom.lines.get(str(v))
        if ln is None:
            return f"{t}, which is not a line of this roof report (a stale or unknown id)"
        ty = str(ln.type).upper()
        if ty != "VALLEY":
            return f"{t}, which is a {ty} line of this roof report, not a valley"
        own = [f for f in _ws08_owners(v) if f not in set(key)]
        return f"{t}, which is a valley of {', '.join(own) or 'other facets'}, not of {', '.join(key)}"
    def _ws08_safe(v):
        # FRAME WS03j4 (A): a named id is shown printable and bounded, never as a nested payload
        t = "".join(ch for ch in str(v) if ch.isprintable() and ch not in "{}[]")
        return t if len(t) <= 40 else t[:39] + "…"
    def _ws08_flush(keys):
        for _k in keys:
            p = _vpending.pop(_k, None)
            if p is None or not (p["unres"] or p["empty"] or p.get("malformed") or p.get("omitted") or p.get("flags")
                                 or p.get("wrong")):
                continue
            _u = [_ws08_safe(v) for v in p["unres"][:8]] + ([f"and {len(p['unres']) - 8} more"] if len(p["unres"]) > 8 else [])
            # FRAME WS03j6 (Director v2.438 C): what each id IS - a missing line, a known line of another type, or a valley that
            # does not bound these facets - instead of one phrase for all three
            _what = ("names " + "; ".join(_ws08_describe(v, _k) for v in p["unres"][:8])
                     + (f"; and {len(p['unres']) - 8} more" if len(p["unres"]) > 8 else "")) if _u else "names no valley"
            if _u and p["empty"]:                      # FRAME WS03j3 (B): an explicitly empty row beside an unresolved one
                _what += ", and a pick on them names no valley"
            _extra = []                                # FRAME WS03j4 (Director v2.433 A, B)
            if p.get("malformed"):
                _m = p["malformed"][:4]
                _extra.append("carries a malformed valley reference (" + "; ".join(_m) + (f"; and {len(p['malformed']) - 4} more" if len(p["malformed"]) > 4 else "")
                              + "), which FRAME does not read as any valley")
            if p.get("omitted"):
                _extra.append("sits beside a pick on the same slope with no valley list (FRAME will not guess which valleys the "
                              "unnamed pick meant; clarify it on page 2)")
            for _mf, _mv, _own in (p.get("wrong") or [])[:6]:      # FRAME WS03j5 (Director v2.436 B): a member-side pick
                _extra.append(f"names {_ws08_safe(_mv)} on {_mf}, but {_ws08_safe(_mv)} is a valley of {', '.join(_own) or 'another facet'}, "
                              f"not of {_mf} (FRAME does not move a pick to another facet)")
            if p.get("flags"):                                     # FRAME WS03j5 (Director v2.436 A): never read as a claim
                _fl = p["flags"][:4]
                _extra.append("has a valley-length claim FRAME cannot use (" + "; ".join(_fl)
                              + (f"; and {len(p['flags']) - 4} more" if len(p["flags"]) > 4 else "")
                              + "), so FRAME reads it neither as a claim nor as no claim")
            if _extra:
                _what = ", and ".join(([_what] if (p["unres"] or p["empty"]) else []) + _extra)
            held.append(("+".join(_k), "valley_reference", "VALLEY REFERENCE not resolved",
                         f"The valley pick on {', '.join(_k)} {_what}. FRAME does not guess "
                         + ("whether the valley length was claimed" if p.get("flags") and not (p["unres"] or p["empty"]
                            or p.get("malformed") or p.get("omitted") or p.get("wrong")) else "which valley was meant")
                         + ("; the pick's valid valleys are kept once" if p["valid"] else "; nothing was billed for this pick")
                         + ". Confirm the valley on page 2, or remove the reference, and build again (Director v2.429)."))
    # FRAME WS03j4 (Director v2.433 A): every valley reference of the confirmed / direct shapes is read ONCE, by
    # confirmation_builder's classifier, before anything here tests, iterates or coerces it (the seam has done the same on its
    # routes and handed its holds over as records). A malformed value is removed and HELD by name — never the legacy unnamed
    # request, never a valley, never metal; usable ids beside it are kept once.
    # FRAME WS03j4 (Director v2.433 B, fail-closed): a slope row with NO valley list beside a row that names valleys (or a
    # malformed / member pick) on the same physical slope is ambiguous: the unnamed row is HELD and not priced; the explicit work
    # is kept once. A standalone omission keeps its documented legacy reading.
    from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text
    _pre: Dict[Tuple[str, ...], Dict[str, object]] = {}
    def _pre_note(key, malformed=None, omitted=0, flag=None):
        q = _pre.setdefault(tuple(key), {"malformed": [], "omitted": 0, "flags": []})
        if malformed and malformed not in q["malformed"]:
            q["malformed"].append(str(malformed))
        if flag and flag not in q["flags"]:           # FRAME WS03j5 (Director v2.436 A): an unreadable valley-length claim
            q["flags"].append(str(flag))
        q["omitted"] += omitted
    def _face_key(f):
        g = next((g for g in groups if str(f) in g), None)
        return g if g is not None else (str(f),)
    def _mkey(members):
        return tuple(sorted((str(v) for v in (members or ())), key=_id_sort_key))
    for _rm in _vrefs_mal:
        if _rm.get("member_face_ids"):
            _pre_note(_mkey(_rm["member_face_ids"]), _rm["malformed"])
        elif _rm.get("face_id") is not None:
            _pre_note(_face_key(_rm["face_id"]), None if _rm.get("claim_flag") else _rm["malformed"],
                      flag=_rm["malformed"] if _rm.get("claim_flag") else None)   # FRAME WS03j5 (A): a claim flag, not an id
        else:
            _pre_note(("selection",), _rm["malformed"])
    _explicit_keys = {k for k in _pre if len(k) >= 2}
    _n_rows = []                                 # (key, status, row-or-None) in the submitted order
    _changed = False
    for _it in (sel.get("notch_repairs", ()) or ()):
        _row = _as_mapping(_it)
        _st, _ids, _problem = classify_valley_id_list(_row)
        _key = _mkey(_row.get("member_face_ids", ()))
        if _st == "absent":
            _n_rows.append((_key, "absent", _it)); continue
        _explicit_keys.add(_key)
        if _problem:
            _pre_note(_key, _problem)
        if _st == "invalid" or (_problem and not _ids):
            _changed = True; continue
        if list(_row.get("valley_ids")) != _ids:
            _changed = True
            _n_rows.append((_key, "list", {**dict(_row), "valley_ids": list(_ids)}))
        else:
            _n_rows.append((_key, "list", _it))
    _member_faces = set()
    _s_rows, _m_rows = [], []
    def _row_face(_row, _what):        # FRAME WS03j5 (Director v2.436 B): named, was a raw KeyError in the member merge
        _fv = _row.get("face_id")
        if isinstance(_fv, bool) or not isinstance(_fv, (str, int)) or not str(_fv).strip():
            from confirmation_builder import ConfirmationValidationError
            raise ConfirmationValidationError(f"a {_what} row has no facet id (face_id): FRAME cannot place the pick on a facet")
    for _it in (sel.get("single_valley_repairs", ()) or ()):
        _row = _as_mapping(_it)
        _row_face(_row, "single valley repair")
        _st, _vid, _problem = classify_valley_id(_row)
        if _problem:
            _pre_note(_face_key(_row.get("face_id")), _problem); _member_faces.add(str(_row.get("face_id"))); _changed = True; continue
        _member_faces.add(str(_row.get("face_id")))
        if _row.get("valley_id") != _vid:
            _changed = True
        _s_rows.append(_it if _row.get("valley_id") == _vid else {**dict(_row), "valley_id": _vid})
    for _it in (sel.get("multi_valley_facets", ()) or ()):
        _row = _as_mapping(_it)
        _row_face(_row, "multi-valley repair")
        _st, _ids, _problem = classify_valley_id_list(_row)
        _member_faces.add(str(_row.get("face_id")))
        if _st != "list" or _problem:
            _pre_note(_face_key(_row.get("face_id")), _problem or "valley_ids is missing"); _changed = True
            if _st != "list" or not _ids:
                continue
            if len(_ids) == 1:
                _s_rows.append({k: v for k, v in dict(_row).items() if k != "valley_ids"} | {"valley_id": _ids[0]})
                continue
        if list(_row.get("valley_ids")) != _ids:
            _changed = True
        _m_rows.append(_it if list(_row.get("valley_ids")) == _ids else {**dict(_row), "valley_ids": list(_ids)})
    _member_faces |= {str(_rm.get("face_id")) for _rm in _vrefs_f}   # FRAME WS03j5 (Director v2.436 B): a held member pick counts
    _kept_n = []
    for _key, _st, _it in _n_rows:
        if _st == "absent" and (_key in _explicit_keys or (len(_key) >= 2 and set(_key) & _member_faces)):
            _pre_note(_key, omitted=1); _changed = True
        else:
            _kept_n.append(_it)
    _sraw = sel.get("selected_valley_ids", ())
    _sids = [valley_id_text(v) for v in (_sraw if isinstance(_sraw, (list, tuple)) else ())]
    _sbad = sum(1 for v in _sids if v is None)
    if not isinstance(_sraw, (list, tuple)):           # FRAME WS03j5 (Director v2.436 B): null too — held, never "nothing"
        _pre_note(("selection",), "selected_valley_ids is not a list of valley ids")
        _sbad += 1
    elif _sbad:
        _pre_note(("selection",), f"selected_valley_ids has {_sbad} {'entry' if _sbad == 1 else 'entries'} that "
                                   f"{'is not a valley id' if _sbad == 1 else 'are not valley ids'}")
    if _changed or _sbad or _pre:
        # rows are rebuilt only when something was malformed, ambiguous or re-typed; well-formed selections pass on untouched
        sel["notch_repairs"] = _kept_n
        sel["single_valley_repairs"] = _s_rows
        sel["multi_valley_facets"] = _m_rows
        sel["selected_valley_ids"] = [v for v in _sids if v is not None]
    def _pre_inject(keys):
        for _k in keys:
            q = _pre.pop(_k)
            p = _vpending.setdefault(_k, {"unres": [], "empty": False, "valid": False, "malformed": [], "omitted": 0})
            p["malformed"] += [m for m in q["malformed"] if m not in p["malformed"]]
            p.setdefault("flags", [])
            p["flags"] += [m for m in q.get("flags", ()) if m not in p["flags"]]
            p["omitted"] += q["omitted"]
            _fs = set(_k)
            if any(str(_as_mapping(r).get("face_id")) in _fs for r in list(sel.get("single_valley_repairs", ()) or ()) + list(sel.get("multi_valley_facets", ()) or ())) \
                    or any(_mkey(_as_mapping(r).get("member_face_ids")) == _k and _as_mapping(r).get("valley_ids") for r in (sel.get("notch_repairs", ()) or ())):
                p["valid"] = True
    # FRAME WS03j1 (Director v2.427): a declared plain split whose merged boundary has neither a ridge nor an eave has no frame
    # the unsplit plane would share; any selection touching it is HELD by name and removed from what is priced (never priced
    # per member, never guessed).
    for _g in indeterminate_plain_splits(geom):
        try:
            _sys = {str(system_for_facet(str(f), sel)) for f in _g}
        except Exception:
            continue
        if len(_sys) != 1 or not declares_one_physical_slope(next(iter(_sys))):
            continue
        _gs = {str(f) for f in _g}
        def _touch(row):
            m = _as_mapping(row) if not isinstance(row, str) else {"face_id": row}
            ids = {str(m.get(k)) for k in ("face_id", "host_face_id", "host_facet_id") if m.get(k) is not None}
            ids |= {str(v) for v in (m.get("member_face_ids", ()) or ())}
            return bool(ids & _gs)
        _hit = False
        for _k in ("single_valley_repairs", "multi_valley_facets", "notch_repairs", "penetration_appurtenance_repairs",
                   "user_appurtenance_repairs", "replaced_facets", "high_slope_facets"):
            _rows = list(sel.get(_k, ()) or ())
            _kept = [r for r in _rows if not _touch(r)]
            if len(_kept) != len(_rows):
                _hit = True; sel[_k] = _kept
        if _hit:
            held.append(("+".join(_g), "physical_slope", "PHYSICAL SLOPE frame indeterminate",
                         f"{', '.join(sorted(_g, key=_id_sort_key))} are one physical Wood Shake slope joined by hidden lines, but its "
                         f"boundary carries neither a ridge nor an eave, so FRAME cannot place it as the same plane unsplit would be "
                         f"placed. The selection on it is held, not priced per member (Director v2.427 / WS-K-08). Nothing was billed "
                         f"for it."))
    # an undeclared covering's PLAIN split handed as a merged pick goes back to its members' own picks (the old behaviour)
    _plain = {k for k, c in notch_candidates.items() if len(k) >= 2 and not c.params.get("notch_polygon_point_ids")}
    _keep_notch, _back_single, _back_multi = [], [], []
    for _it in (sel.get("notch_repairs", ()) or ()):
        _row = dict(_as_mapping(_it))
        _key = tuple(sorted((str(v) for v in _row.get("member_face_ids", ())), key=_id_sort_key))
        if _key in _plain and _key not in groups:
            _exp, _vids, _unres = _ws08_named(_row, _key, set(_ws08_group_valleys(geom, _key)))   # FRAME WS03j2 D4
            if _exp:
                _ws08_note(_key, _unres, empty=not _vids and not _unres, valid=bool(_vids))
            else:
                _vids = [str(v) for v in _ws08_unnamed_valleys(geom, _key, notch_candidates[_key], sel)]
            for _f in _key:
                _own = [v for v in _vids if v in geom.faces[_f].line_ids]
                if len(_own) == 1:
                    _back_single.append({"label": f"Facet {_f} - Valley {_own[0]}", "face_id": _f, "valley_id": _own[0]})
                elif _own:
                    _back_multi.append({"label": f"Facet {_f} multi-valley union", "face_id": _f, "valley_ids": _own})
        elif _key not in groups and _row.get("valley_ids") is not None and all(f in geom.faces for f in _key):
            # FRAME WS03j3 (Director v2.431 A/B): any other merged / notch row that NAMES its valleys keeps only the named ids that
            # are valleys of its facets; the rest, and an explicitly empty list, are the named hold below — never a silent pick
            # of another valley, never a legacy unnamed request. A row that names nothing is passed on exactly as before.
            _exp, _vids, _unres = _ws08_named(_row, _key, set(_ws08_group_valleys(geom, _key)))
            _ws08_note(_key, _unres, empty=not _vids and not _unres, valid=bool(_vids))
            if _vids:
                _keep_notch.append({**_row, "valley_ids": _vids})
        else:
            _keep_notch.append(_row)
    if _back_single or _back_multi or _vpending:
        sel["notch_repairs"] = _keep_notch
        sel["single_valley_repairs"] = list(sel.get("single_valley_repairs", ()) or ()) + _back_single
        sel["multi_valley_facets"] = list(sel.get("multi_valley_facets", ()) or ()) + _back_multi
    _pre_inject([k for k in list(_pre) if k not in groups])      # FRAME WS03j4: holds outside a declaring slope go now
    _ws08_flush(list(_vpending))
    _pre_inject(list(_pre))                                      # FRAME WS03j4: a declaring slope's holds wait for its picks
    # FRAME WS03j2 (Director v2.429 D3): a repeated compatible row has ONE effect (an identical repair row, or the same facet
    # replaced twice, is kept once — never drawn or counted twice); a replaced id that is not a roof facet of this report is
    # HELD by name (it used to stop the build, and the drawing, with an exception), never substituted.
    # FRAME WS03j8 (Director v2.442 B): a valley or slope repair is ONE physical repair by what it repairs - its facet (or slope
    # members) and its valley (or valley set) - never by its label or claim-flag presentation (the flags were read once, above), so
    # relabelled or re-flagged copies are counted once; distinct facets, valleys and sides stay distinct. A single valley repair
    # whose facet also carries a multi-valley repair naming that valley is inside that union (the same band) and is not counted
    # again. FRAME WS03j9 (Director v2.444 D2-c): include_child_penetrations is not part of that identity - the option changes no
    # work in this engine (every area path nets the facet's openings the same way and a child penetration is its own row), so a
    # copy that differs only in it is the same repair and can never become a second base repair.
    from confirmation_builder import valley_id_text as _vt
    def _ident(_k, _m):
        _inc = True
        if _k == "single_valley_repairs":
            _v = _vt(_m.get("valley_id"))
            return None if _v is None else ("S", str(_m.get("face_id")), _v, _inc)
        if _k == "multi_valley_facets":
            _vs = _m.get("valley_ids")
            if not isinstance(_vs, (list, tuple)) or any(_vt(x) is None for x in _vs):
                return None
            return ("M", str(_m.get("face_id")), tuple(sorted({_vt(x) for x in _vs}, key=_id_sort_key)), _inc)
        if _k == "notch_repairs":
            _vs = _m.get("valley_ids")
            _vk = ("absent",) if "valley_ids" not in _m else (
                tuple(sorted({_vt(x) for x in _vs}, key=_id_sort_key)) if isinstance(_vs, (list, tuple)) and all(_vt(x) is not None for x in _vs) else None)
            return None if _vk is None else ("N", tuple(sorted((str(x) for x in (_m.get("member_face_ids") or ())), key=_id_sort_key)), _vk)
        if _k == "user_appurtenance_repairs":
            return _user_marker_identity(_m)
        return None
    for _k in ("single_valley_repairs", "multi_valley_facets", "notch_repairs", "penetration_appurtenance_repairs",
               "user_appurtenance_repairs"):
        _rows = list(sel.get(_k, ()) or ())
        if _k == "user_appurtenance_repairs":
            # FRAME WS03j10 (Director v2.446 R1 / Owner decision R3): every hand-placed marker at one place is read together
            # (order-independent), never pairwise against the first row seen - see _ws11_markers_at_places (WS03j11).
            # FRAME WS03j11 (Director v2.448 A / B): the SELECTED XML openings (already read once above) are compared too
            _kept_u, _holds_u = _ws11_markers_at_places(geom, sel.get("penetration_appurtenance_repairs", ()) or (), _rows)
            held.extend(_holds_u)
            if len(_kept_u) != len(_rows):
                sel[_k] = _kept_u
            continue
        _seen, _once, _ops = set(), [], {}
        for _it in _rows:
            try:
                _phys = _ident(_k, _as_mapping(_it))
                _sig = _phys or repr(sorted(_as_mapping(_it).items()))
            except Exception:
                _phys, _sig = None, None
            if _sig is not None and _sig in _seen:
                continue
            if _sig is not None:
                _seen.add(_sig)
            _once.append(_it)
        if len(_once) != len(_rows):
            sel[_k] = _once
    _in_multi = set()
    for _it in (sel.get("multi_valley_facets", ()) or ()):
        try:
            _mi = _ident("multi_valley_facets", _as_mapping(_it))
        except Exception:
            _mi = None
        if _mi is not None:
            _in_multi.update((_mi[1], _v, _mi[3]) for _v in _mi[2])
    if _in_multi:
        _sv = list(sel.get("single_valley_repairs", ()) or ())
        _keep_sv = []
        for _it in _sv:
            try:
                _si = _ident("single_valley_repairs", _as_mapping(_it))
            except Exception:
                _si = None
            if _si is not None and (_si[1], _si[2], _si[3]) in _in_multi:
                continue
            _keep_sv.append(_it)
        if len(_keep_sv) != len(_sv):
            sel["single_valley_repairs"] = _keep_sv
    _ws09_union_overlapping_valley_rows(geom, sel, _ident)
    if sel.get("replaced_facets"):
        _rseen, _ronce, _stale = set(), [], []
        for _it in (sel.get("replaced_facets", ()) or ()):
            _fid = str(_it if isinstance(_it, str) else _as_mapping(_it)["face_id"])
            if _fid not in geom.roof_faces:
                if _fid not in _stale:
                    _stale.append(_fid)
                continue
            if _fid in _rseen:
                continue
            _rseen.add(_fid); _ronce.append(_it)
        if len(_ronce) != len(sel["replaced_facets"]):
            sel["replaced_facets"] = _ronce
        for _fid in _stale:
            held.append((_fid, "replacement", "FULL REPLACEMENT reference not resolved",
                         f"Full replacement is selected on {_fid}, which is not a roof facet of this roof report (a stale or "
                         f"unknown facet id). FRAME does not guess which facet was meant; nothing was billed for it. Remove it, "
                         f"or select the facet again on page 2, and build again (Director v2.429)."))
    _member_any = {f for g in groups for f in g}
    # FRAME WS03j6 (Director v2.438 C, I1 / I2): a single / multi valley repair on a ROOF FACET of this report (outside any declaring
    # slope - members are judged in the merge below) that names a valley which does not bound that facet is isolated: the reference
    # is held by name on its own facet (a missing line, a known line of another type, or another facet's valley, each worded as
    # such), nothing is priced from it, its valid ids are kept once, and an id that is not a valley of the report leaves the claim
    # list with it. The rest of the request computes. A row whose facet is not a roof facet of this report, a row with no facet,
    # an exclusion contradiction and a claim naming an unknown valley with no row keep their strict named refusals.
    def _own_valleys(_f):
        return {str(l) for l in geom.faces[_f].line_ids if str(geom.lines[l].type).upper() == "VALLEY"} if _f in geom.faces else set()
    _c_drop, _c_changed, _c_s, _c_m = set(), False, [], []
    def _c_isolate(_f, _v, _valid):
        if _ws08_owners(_v):
            _ws08_wrong((_f,), _f, _v, valid=_valid)
            _rej_real.append((_f, str(_v)))                # FRAME WS03j7 (A): its claim needs independent authority
        else:
            _ws08_note((_f,), [str(_v)], valid=_valid)
            _c_drop.add(str(_v))
    for _it in (sel.get("single_valley_repairs", ()) or ()):
        _row = _as_mapping(_it); _f = str(_row.get("face_id")); _v = str(_row.get("valley_id"))
        if _f in _member_any or _f not in geom.roof_faces or _v in _own_valleys(_f):
            _c_s.append(_it); continue
        _c_isolate(_f, _v, False); _c_changed = True
    for _it in (sel.get("multi_valley_facets", ()) or ()):
        _row = _as_mapping(_it); _f = str(_row.get("face_id")); _ids = [str(v) for v in dict.fromkeys(_row.get("valley_ids", ()) or ())]
        if _f in _member_any or _f not in geom.roof_faces:
            _c_m.append(_it); continue
        _own = _own_valleys(_f); _good = [v for v in _ids if v in _own]; _bad = [v for v in _ids if v not in _own]
        if not _bad:
            _c_m.append(_it); continue
        for _v in _bad:
            _c_isolate(_f, _v, bool(_good))
        _c_changed = True
        if len(_good) == 1:
            _c_s.append({k: x for k, x in dict(_row).items() if k != "valley_ids"} | {"valley_id": _good[0]})
        elif _good:
            _c_m.append({**dict(_row), "valley_ids": _good})
    if _c_changed:
        sel["single_valley_repairs"], sel["multi_valley_facets"] = _c_s, _c_m
        if _c_drop:
            sel["selected_valley_ids"] = [v for v in (sel.get("selected_valley_ids", ()) or ()) if str(v) not in _c_drop]
    for _rm in _vrefs_f:                     # FRAME WS03j2 D4: a member pick whose valley the seam could not resolve
        _f = str(_rm["face_id"])
        _g = next((g for g in groups if _f in g), None)
        _gk = _g if _g is not None else (_f,)
        _uv = [str(v) for v in (_rm.get("unresolved_valley_ids") or ())]
        # FRAME WS03j6 (C): a pick whose valid valleys the seam kept says so (it used to say nothing was billed)
        _kept_here = _g is None and any(str(_as_mapping(r).get("face_id")) == _f for r in
                                        list(sel.get("single_valley_repairs", ()) or ()) + list(sel.get("multi_valley_facets", ()) or ()))
        _ws08_note(_gk, [v for v in _uv if not _ws08_owners(v)], valid=_kept_here)
        for v in _uv:                        # FRAME WS03j5 (Director v2.436 B): a real valley, but of another facet
            if _ws08_owners(v):
                _ws08_wrong(_gk, _f, v)
    _ws08_flush([k for k in list(_vpending) if not (set(k) & _member_any)])
    if not groups:
        # FRAME WS03j7 (Director v2.440 A): a claim whose only authority was a rejected row is not billed (claim_authority_after_rejection);
        # an ambiguous confirmed-shape claim is held by name - decided here (direct engine, drawing) or by the seam (its records)
        sel, _cr = claim_authority_after_rejection(sel, _origin, _rej_real)
        for _rc in list(_vrefs_claim) + list(_cr):
            _kf = str(_rc.get("face_id")); _kg = next((g for g in groups if _kf in g), None)
            _key = "+".join(_kg) if _kg is not None else _kf
            held.append(_valley_claim_hold(_rc, _key, _ws08_safe(_rc.get("claim_unattributed"))))
            if _rc.get("no_metal", True):          # FRAME WS03j8 (D): a hold that bills no metal for a run never sits beside its charge
                _nv = str(_rc.get("claim_unattributed"))
                sel["selected_valley_ids"] = [x for x in (sel.get("selected_valley_ids", ()) or ()) if str(x) != _nv]
        return sel, held, info
    member_of = {f: g for g in groups for f in g}
    # --- repairs: every pick on a member is the slope's merged repair; duplicate views of one slope are one row ---
    merged: Dict[Tuple[str, ...], Dict[str, object]] = {}
    keep_notch = []
    for _it in (sel.get("notch_repairs", ()) or ()):
        _row = dict(_as_mapping(_it))
        _key = tuple(sorted((str(v) for v in _row.get("member_face_ids", ())), key=_id_sort_key))
        if _key not in groups:
            keep_notch.append(_row); continue
        _ok = _ws08_group_valleys(geom, _key)
        _exp, _vids, _unres = _ws08_named(_row, _key, set(_ok))   # FRAME WS03j2 (Director v2.429 D4): named ids are never guessed
        if _exp:
            _ws08_note(_key, _unres, empty=not _vids and not _unres, valid=bool(_vids))
        else:
            _vids = [str(x) for x in _ws08_unnamed_valleys(geom, _key, groups[_key], sel) if str(x) in _ok]   # never a stale id
        _m = merged.setdefault(_key, {"label": _row.get("label") or f"Slope {'+'.join(_key)}", "member_face_ids": list(_key), "valley_ids": []})
        _m["valley_ids"] = sorted(set(_m["valley_ids"]) | set(_vids), key=_id_sort_key)
    keep_single, keep_multi = [], []
    for _k, _src in (("single_valley_repairs", keep_single), ("multi_valley_facets", keep_multi)):
        for _it in (sel.get(_k, ()) or ()):
            _row = _as_mapping(_it)
            _f = str(_row["face_id"])
            _g = member_of.get(_f)
            if _g is None:
                _src.append(_it); continue
            _vs = [str(_row["valley_id"])] if _k == "single_valley_repairs" else [str(v) for v in _row.get("valley_ids", ())]
            # FRAME WS03j5 (Director v2.436 B): a MEMBER-side pick is that member's repair: only a valley bordering the member
            # itself is accepted (then it is the slope's merged repair, WS-K-08). A valley of the slope that borders a DIFFERENT
            # member is held by name — never moved to that member, never priced (a confirmed slope pick, a notch row, is
            # unchanged above and may name any valley of the slope).
            _ok = [v for v in _ws08_group_valleys(geom, _g) if v in {str(x) for x in geom.faces[_f].line_ids}]
            _slope_ok = _ws08_group_valleys(geom, _g)
            _m = merged.setdefault(_g, {"label": f"Slope {'+'.join(_g)}", "member_face_ids": list(_g), "valley_ids": []})
            _m["valley_ids"] = sorted(set(_m["valley_ids"]) | {v for v in _vs if v in _ok}, key=_id_sort_key)
            _bad = [v for v in dict.fromkeys(_vs) if v not in _slope_ok]    # FRAME WS03j2 D4: surfaced by name, not dropped
            if _bad:
                _ws08_note(_g, _bad, valid=any(v in _ok for v in _vs))
            for v in dict.fromkeys(_vs):
                if v in _slope_ok and v not in _ok:
                    _ws08_wrong(_g, _f, v, valid=any(x in _ok for x in _vs))
                    _rej_real.append((_f, v))                  # FRAME WS03j7 (A)
    sel["single_valley_repairs"], sel["multi_valley_facets"] = keep_single, keep_multi
    sel["notch_repairs"] = keep_notch + [m for m in merged.values() if m["valley_ids"]]
    for _k in list(_vpending):
        if _k in merged and merged[_k]["valley_ids"]:
            _vpending[_k]["valid"] = True
    _ws08_flush(list(_vpending))
    # --- full replacement: through EVERY member = one replacement of the slope; through only some = HELD, no partial output ---
    _rep_rows = [_as_mapping(r) if not isinstance(r, str) else {"face_id": r} for r in (sel.get("replaced_facets", ()) or ())]
    _rep_ids = {str(r["face_id"]) for r in _rep_rows}
    _partial = [g for g in groups if set(g) & _rep_ids and not set(g) <= _rep_ids]
    info["replaced_groups"] = [g for g in groups if set(g) <= _rep_ids]
    for g in _partial:
        held.append(("+".join(g), "replacement", "FULL REPLACEMENT of part of one physical slope",
                     f"Full replacement is selected on {', '.join(sorted(set(g) & _rep_ids, key=_id_sort_key))} but not on "
                     f"{', '.join(sorted(set(g) - _rep_ids, key=_id_sort_key))}, which are the same physical Wood Shake slope "
                     f"(an EagleView subdivision joined by hidden lines). A slope is replaced whole, through any of its members "
                     f"(Owner ruling WS-K-08); this older or partial selection is not expanded or applied. Nothing was billed "
                     f"for it: confirm the whole slope's replacement, or remove it."))
    if _partial:
        _drop = {f for g in _partial for f in g}
        sel["replaced_facets"] = [r for r in (sel.get("replaced_facets", ()) or ())
                                  if str((r if isinstance(r, str) else _as_mapping(r)["face_id"])) not in _drop]
    for g in info["replaced_groups"]:
        if any(tuple(sorted((str(v) for v in _as_mapping(n)["member_face_ids"]), key=_id_sort_key)) == g
               for n in (sel.get("notch_repairs", ()) or ())):
            raise ValueError(f"physical slope {'+'.join(g)} is marked for BOTH replacement and repair")
    # --- high roof (2-story): one assertion per physical slope; a split assertion is HELD by name ---
    _high = _high_slope_faces(sel)
    _worked = ({g for g in info["replaced_groups"]}
               | {tuple(sorted((str(v) for v in _as_mapping(n)["member_face_ids"]), key=_id_sort_key)) for n in (sel.get("notch_repairs", ()) or ())}
               | {member_of[str(_as_mapping(r).get("host_face_id") or "")] for r in (sel.get("penetration_appurtenance_repairs", ()) or ())
                  if str(_as_mapping(r).get("host_face_id") or "") in member_of}
               | {member_of[str(_as_mapping(r).get("host_facet_id") or "")] for r in (sel.get("user_appurtenance_repairs", ()) or ())
                  if str(_as_mapping(r).get("host_facet_id") or "") in member_of})
    _drop_high = set()
    for g in groups:
        _fl = [f for f in g if f in _high]
        if not _fl:
            continue
        if len(_fl) == len(g):
            info["high_groups"].add(g); continue
        _drop_high |= set(g)
        if g in _worked:
            held.append(("+".join(g), "high_slope", "HIGH ROOF (2-story) assertion on part of one physical slope",
                         f"{', '.join(_fl)} {'is' if len(_fl) == 1 else 'are'} asserted high (2-story) but "
                         f"{', '.join(f for f in g if f not in _high)} {'is' if len(g) - len(_fl) == 1 else 'are'} not, and they "
                         f"are one physical Wood Shake slope (Owner ruling WS-K-08). The assertions conflict, so no high-roof "
                         f"charge is billed for this slope and export is held until the slope's assertion is made once."))
    if _drop_high:
        sel["high_slope_facets"] = [r for r in (sel.get("high_slope_facets", ()) or ())
                                    if str(r if isinstance(r, str) else _as_mapping(r).get("face_id")) not in _drop_high]
    # FRAME WS03j7 (Director v2.440 A): a claim whose only authority was a rejected row is not billed (claim_authority_after_rejection);
    # an ambiguous confirmed-shape claim is held by name - decided here (direct engine, drawing) or by the seam (its records)
    sel, _cr = claim_authority_after_rejection(sel, _origin, _rej_real)
    for _rc in list(_vrefs_claim) + list(_cr):
        _kf = str(_rc.get("face_id")); _kg = next((g for g in groups if _kf in g), None)
        _key = "+".join(_kg) if _kg is not None else _kf
        held.append(_valley_claim_hold(_rc, _key, _ws08_safe(_rc.get("claim_unattributed"))))
        if _rc.get("no_metal", True):          # FRAME WS03j8 (D): a hold that bills no metal for a run never sits beside its charge
            _nv = str(_rc.get("claim_unattributed"))
            sel["selected_valley_ids"] = [x for x in (sel.get("selected_valley_ids", ()) or ()) if str(x) != _nv]
    return sel, held, info


def _ws08_seam_runs(geom: EagleViewGeometry, groups) -> Mapping[str, object]:
    """{line_id: (group, p0, p1)} for every non-hidden line of a declaring slope's members, and its seam points (the ends of the
    HIDDEN lines that join the members) — the facts the seam-run join reads."""
    lines, seam_pts = {}, set()
    for g in groups:
        for f in g:
            for lid in geom.faces[f].line_ids:
                ln = geom.lines[lid]
                if str(ln.type).upper() == "HIDDEN":
                    if sum(1 for m in g if lid in geom.faces[m].line_ids) >= 2:
                        seam_pts.update((ln.path[0], ln.path[-1]))
                    continue
                lines[str(lid)] = (g, ln.path[0], ln.path[-1])
    return {"lines": lines, "seam_points": seam_pts}


def _ws08_join_seam_runs(contribs, geom: EagleViewGeometry, seam, keep_ids=frozenset()):
    """FRAME WS03j (WS-K-08): collinear runs of ONE type and ONE covering that meet at a seam point of one physical slope are ONE
    run for the existing per-run rules (the inclusive 95% run, caps, per-line rounding) — a subdivision alone creates no run
    break or rounding boundary. The joined run's contact is the sum of its parts' (they are disjoint lines) and so is its
    length; its id names the member lines. Runs carrying a per-line answer (ridge vent, Q4 run, superseded leg) stay apart.
    Only the expansion reads the join: the deduped per-line runs (audit, eave ice & water, the diagram) are unchanged."""
    if not seam or not seam.get("seam_points"):
        return list(contribs)
    L, S = seam["lines"], seam["seam_points"]
    def _dir(lid):
        _g, a, b = L[lid]
        pa, pb = geom.points[a], geom.points[b]
        v = [float(pb[i]) - float(pa[i]) for i in range(3)]
        n = sum(x * x for x in v) ** 0.5 or 1.0
        return [x / n for x in v]
    items = list(contribs)
    parent = list(range(len(items)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    idx = {str(c.line_id): i for i, c in enumerate(items)}
    for i, c in enumerate(items):
        ci = str(c.line_id)
        if ci not in L or ci in keep_ids:
            continue
        for j in range(i + 1, len(items)):
            d = items[j]; dj = str(d.line_id)
            if dj not in L or dj in keep_ids or d.edge_type != c.edge_type or d.system_id != c.system_id or L[ci][0] != L[dj][0]:
                continue
            shared = {L[ci][1], L[ci][2]} & {L[dj][1], L[dj][2]}
            if not (shared & S):
                continue
            u, w = _dir(ci), _dir(dj)
            if abs(abs(sum(a * b for a, b in zip(u, w))) - 1.0) > 1e-9:
                continue
            parent[find(i)] = find(j)
    groups: Dict[int, List[int]] = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    out = []
    for root in sorted(groups, key=lambda r: min(groups[r])):
        mem = sorted(groups[root])
        if len(mem) == 1:
            out.append(items[mem[0]]); continue
        parts = [items[k] for k in mem]
        out.append(EdgeContribution(
            line_id="+".join(sorted((str(p.line_id) for p in parts), key=_id_sort_key)), edge_type=parts[0].edge_type,
            contact_LF=float(sum(p.contact_LF for p in parts)), edge_total_LF=float(sum(p.edge_total_LF for p in parts)),
            component=";".join(sorted({x for p in parts for x in p.component.split(";")})), system_id=parts[0].system_id))
    return out


def _refuse_scoped_exclusions(confirmed_selection: Mapping[str, object], _excluded) -> None:
    """FRAME WS03j5 (Director v2.436 B): the ONE excluded-facet contradiction check, moved verbatim out of
    assemble_full_roof_scope so the drawing (workbench_diagram_data) refuses the SAME selection by the same name instead of
    drawing an excluded facet's repair the scope refuses. Unchanged for the scope: same order, same rows, same message."""
    if not _excluded:
        return
    # EACH LIST IS READ BY ITS OWN KEY. They genuinely differ — face_id, host_face_id, host_facet_id,
    # and notch_repairs carries a LIST of member_face_ids — so one hard-coded "face_id" would KeyError on
    # an appurtenance and silently miss a notch, billing shake on an excluded member. (QA wrote exactly
    # that bug first; the gate's selections were too simple to catch it.)
    _SCOPING_KEYS = (
        ("single_valley_repairs", "a valley repair", ("face_id",)),
        ("multi_valley_facets", "a multi-valley repair", ("face_id",)),
        ("replaced_facets", "a full replacement", ("face_id",)),
        ("penetration_appurtenance_repairs", "an appurtenance repair", ("host_face_id",)),
        ("user_appurtenance_repairs", "a user appurtenance", ("host_facet_id",)),
        ("notch_repairs", "a notch merge", ("member_face_ids",)),
        ("high_slope_facets", "a high-slope flag", ("face_id",)),
        ("appurtenance_components", "a rain cap", ("host_face_id",)),   # FRAME AP-04b r2
        ("chimney_top_components", "a chimney top", ("host_face_id",)),   # FRAME AP-04c r1
        ("repair_patch_clusters", "a combined repair patch", ("host_face_id",)),   # FRAME MB-01b R4a r1
        ("field_repairs", "a field repair", ("host_face_id",)),                    # FRAME MB-01b R4b r1
        ("field_repair_groups", "a field-repair decision", ("host_face_id",)),     # FRAME MB-01b R4b r1
        ("wall_runs", "a wall-run answer", ("host_face_id",)),                     # FRAME MB-01b R5a r1
        ("low_slope_components", "a shared low-slope object", ("facets",)),        # FRAME MB-01c / Q8-A r1 (r1b §2.6)
    )
    _asked: Dict[str, List[str]] = {}
    for _key, _label, _fields in _SCOPING_KEYS:
        for _it in (confirmed_selection.get(_key, ()) or ()):
            if isinstance(_it, str):
                _ids = [_it]
            else:
                _row = _as_mapping(_it)
                _ids = []
                for _f in _fields:
                    _v = _row.get(_f)
                    if _v is None:
                        continue
                    _ids.extend(_v if isinstance(_v, (list, tuple, set, frozenset)) else [_v])
            for _fid in (str(x) for x in _ids):
                if _fid in _excluded:
                    _asked.setdefault(_fid, []).append(_label)
    if _asked:
        _detail = "; ".join(f"{f}: {', '.join(sorted(set(v)))}" for f, v in sorted(_asked.items()))
        raise ValueError(
            f"FRAME: {sorted(_asked)} are listed in excluded_facets but the selection also asks to scope "
            f"them ({_detail}). An excluded facet is not scoped at all. Fix: remove each facet from "
            f"excluded_facets, or remove the repair that scopes it.")


def assemble_full_roof_scope(xml_text: str, confirmed_selection: Mapping[str, object]) -> RoofAssemblyResult:
    """Build full roof scope from confirmed selections using surfaced M1 interfaces."""
    geom = parse_eagleview_geometry(xml_text)
    notch_candidates = {tuple(c.source_ids): c for c in emit_merged_slope_candidates(geom)}   # FRAME WS03j
    # FRAME WS03j (WS-K-08): every declaring physical slope is one slope BEFORE any selection is read
    confirmed_selection, _ws08_held, _ws08 = _ws08_canonical_selection(geom, notch_candidates, confirmed_selection)
    _ws08_seam = _ws08_seam_runs(geom, _ws08["groups"])
    shake_measurements = _shake_measurements_from_selection(confirmed_selection)
    # v71 DEFECT 3: eave ICE & WATER. The assertion (page 2) fires it only when code and/or existing
    # is marked; the measured soffit depth (page 1) sets the coverage width and layer count. Both are
    # roof-level and are threaded onto the FACET interfaces only (eaves are per-facet perimeter edges,
    # never shared across facets, so no double count) — not the appurtenance host interfaces.
    _eave_iws = confirmed_selection.get("eave_iws")
    _eave_iws_basis = (_eave_iws if isinstance(_eave_iws, Mapping)
                       and (_eave_iws.get("code") or _eave_iws.get("existing")) else None)
    _soffit_depth = confirmed_selection.get("soffit_depth_in")
    if _soffit_depth in (None, "") and isinstance(shake_measurements, Mapping):
        _soffit_depth = shake_measurements.get("soffit_depth_in")
    selected_valley_ids = tuple(str(v) for v in confirmed_selection.get("selected_valley_ids", ()))
    selected_meta = selected_valley_handoff(xml_text, selected_valley_ids) if selected_valley_ids else {"selected_valley_LF_total": 0.0}
    selected_valley_lf = float(selected_meta["selected_valley_LF_total"])
    valley_lf_claimed: set[str] = set()
    # FRAME v106.4 — THE VALLEY FACET-PAIR MAP, computed ONCE here and reused by the operation vote below.
    # It was built at the vote site only; the boundary test needs it before the claim loops run, and a second
    # walk of emit_valley_candidates would be a second source for the same fact.
    _valley_pairs = {str(c.source_ids[0]): tuple(str(f) for f in c.params.get("bordering_roof_face_ids", ()))
                     for c in emit_valley_candidates(geom)}
    _boundary_valleys = _system_boundary_valley_ids(_valley_pairs, confirmed_selection)

    # --- PATH B: user-confirmed transition repair events (spec amendment v0.1) ---------------
    # The gate (exposed AND damaged) is enforced in transition_events at the DATA layer, so a
    # hand-crafted payload cannot bypass it. Only DETECTED transitions can be selected — the
    # three-condition detector is untouched and edge_total_LF is never user-edited.
    # Bands are precomputed per facet and handed to the SAME affected_area call as that facet's
    # valley events, so the zones UNION (never sum). No transition selected -> empty dict ->
    # every existing call is bit-for-bit unchanged and the anchor holds by construction.
    # BUILD 2b — PATH A IS NOW LIVE. This line used to be `transitions=[]`, hardcoded, so the >=95%
    # passive rule NEVER RAN on a real roof: Yager's L33 is swept 100% by the standard repair and was
    # being silently dropped. Both paths are evaluated now, each transition appearing exactly ONCE.
    # Facets the USER asserted are high (2-story). EagleView cannot tell us this — it gives roof
    # geometry, not wall heights — so it is an explicit assertion, and page 2 forces the decision.
    _high_slope = _high_slope_faces(confirmed_selection)

    active_transitions = _active_transitions(geom, confirmed_selection)
    # FRAME MB-01a r1 (MB01-F01 / G06): an active transition this engine cannot compute — a non-coursed system on both
    # facets, or two systems (a non-valley SYSTEM BOUNDARY) — is HELD per edge (transition_events.transition_hold, the
    # one authority). It carves nothing (transition_bands_by_face skips it), bills nothing at the roof level, and leaves
    # one named UnsupportedOperation receipt below; every other transition and every other component is unchanged.
    # FRAME MB-01b R3a r1: asked on EVERY claim, not only one with an active detected transition — an affected CONVEX break
    # (convex_transition_holds) is not a detected transition, and the shake-only side of a mixed convex boundary
    # (E.MX.convex_rep_F33) has none. A claim with no such edge gets exactly the MB-01a / S1 dict (empty when nothing fires).
    _active_all = list(active_transitions)
    _transition_holds = _held_transitions(geom, confirmed_selection)
    if _transition_holds:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _transition_holds]
    # FRAME MB-01b R3b r1 — THE CONVEX DIRECTIONAL OVERLAP (transition_events §1i, the one authority; Owner OD-R3-2). A released
    # convex run (both facets replaced MODBIT, the overlap fits) is NOT held and is never an ordinary active transition here: a
    # pitched convex break the detector confirms is taken out of the S1 / width / splice / band list (flat-to-falling is not
    # in it at all). Its four layers are threaded to the package below, once the safeguards that need the components ran.
    _convex_states = _convex_overlap_states(geom, confirmed_selection)
    _convex_released = _convex_overlap_released(geom, confirmed_selection, _convex_states)
    if _convex_released:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _convex_released]
    # FRAME MB-01b R3c r1 — THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION (transition_events §1j, the one authority; Owner
    # MB-01 Q3 / OD-R3-3). A mixed run a replacement reaches is never an ordinary active transition here: held by its own code
    # (already in the holds), or released / pending — decided by its receipt and threaded below. The assembly's safeguard reads
    # the claim's other work near the run's zones BEFORE any component exists (a membrane-only run's band is a component). An
    # eligible run's line is also kept out of the cross-system edge dedupe (it is the boundary itself; it bills no edge line).
    _mixed_states = _mixed_transition_states(geom, confirmed_selection)
    _mixed_edges = frozenset(e for e, s in _mixed_states.items() if s.get("eligible"))
    if _mixed_edges:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _mixed_edges]
        _mixed_safe = _mixed_safeguards(geom, confirmed_selection, _mixed_states, _transition_holds)
        if _mixed_safe:
            _transition_holds = {**_transition_holds, **_mixed_safe}
    # FRAME MB-01b R3a r1 — THE EDITABLE PITCH-BREAK REINFORCEMENT WIDTH (transition_events §1g, the one authority). A released
    # S1 break whose width answer is not OK (unconfirmed, invalid, conflicting, stale) bills NOTHING while the estimator's
    # decision is outstanding (a named PendingConfirmation below); an OK confirmed width is threaded onto the break's
    # Transition at the roof level and per structure, and the package bills it. No answer: S1 exactly.
    _width_states = _reinforcement_width_states(geom, confirmed_selection, _transition_holds)
    _width_withheld = {e for e, s in _width_states.items() if s["eligible"] and s["status"] != _WIDTH_OK}
    _reinforcement_widths = _threaded_widths(_width_states)        # FRAME MB-01b R3a-OS r1: canonical (F2)
    if _width_withheld:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _width_withheld]
    # FRAME MB-01b R3a-OS r1 — THE ONE-SIDED CONCAVE SPLICE (transition_events §1h, the one authority; Owner build authorization
    # 2026-11-29). A released one-sided run whose bound estimator answer is not OK (unanswered, malformed, conflicting, stale)
    # bills NOTHING — neither its strip nor its splice — while the decision is outstanding (a named PendingConfirmation in the
    # echo step below). An OK run is checked against this claim's other work once the components exist (_splice_safeguards)
    # and only then threaded onto its Transitions for the package. No one-sided break and no answer: R3a r1 exactly.
    _splice_states = _one_sided_splice_states(geom, confirmed_selection, _transition_holds)
    _splice_withheld = {e for e, s in _splice_states.items() if s["eligible"] and s["status"] != _SPLICE_OK}
    if _splice_withheld:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _splice_withheld]
    bands_by_face = transition_bands_by_face(geom, confirmed_selection, shake_measurements) if active_transitions else {}
    # FRAME v106.3b — THE COURSED SIDE OF A SYSTEM BOUNDARY IS OPENED TOO, and its band joins the SAME dict,
    # so every rule below it applies unchanged: the incremental union-correct carve, the v72 skip for a facet
    # already fully replaced, the v106.1 disclosure for an excluded facet, and the per-facet component.
    #
    # JOSEPH, 2026-11-04, asked what a FLAT-ONLY replacement does at the transition area. Measured answer
    # before this: the membrane billed its 0.7608 SQ run up the slope and the shake side billed NOTHING —
    # yet 20.75 LF x 44 in of existing shake has to come off for that membrane to get under it. He ruled it
    # should be billed, with the same lines a transition band bills.
    #
    # AND IT IS THE SAME RULE, not a new one: transition_bands_by_face's v91 MEMBRANE branch already says
    # "the steep (UPPER) side is still opened — three courses lifted to tuck the membrane under", and Joseph
    # approved "the band still carves the untouched slope" on 2026-10-25. It never fired here only because
    # EagleView types these lines VALLEY, so the geometric detector never offers them.
    #
    # NOT SYMMETRIC WITH THE TIE-IN, and deliberately so. The membrane's own line fires when the MEMBRANE is
    # replaced; this band fires on the coursed side when the FLAT side is replaced. Both follow from one
    # physical fact: new membrane cannot get under courses that are still nailed down, while existing
    # membrane under courses nobody lifts simply stays. Replace the shake alone and neither fires — the
    # shake field already covers the courses it relays, which is Joseph's ruling of 2026-11-04 holding by
    # construction through the v72 skip below.
    for _vid, _band_face, _band_lf, _band_ft in _system_boundary_bands(
            geom, _boundary_valleys, _valley_pairs, confirmed_selection, shake_measurements):
        bands_by_face.setdefault(_band_face, []).append(
            system_boundary_band_for_face(geom, _band_face, _vid, _band_lf, _band_ft, shake_measurements))
    # FRAME MB-01b R3c r1: a released MEMBRANE-ONLY mixed run opens the retained shake facet's three courses through the SAME
    # band and the SAME union-correct carve as the boundary band above (the shake package's own count and felt); the estimator
    # confirmed those courses are removed and replaced. §1j already refused a band the existing mechanics cannot represent.
    for _ml, _ms in sorted(_mixed_leads(_mixed_states, _transition_holds).items(), key=lambda kv: _id_sort_key(kv[0])):
        if _ms["mode"] != "MODBIT_ONLY_RR":
            continue
        for _me in _ms["run"]:
            bands_by_face.setdefault(_ms["shake_face_id"], []).append(system_boundary_band_for_face(
                geom, _ms["shake_face_id"], _me, float(_ms["edge_LF"][_me]), float(_ms["tie_in_ft"]), _ms["profile"]))
    if bands_by_face:
        confirmed_selection = {**dict(confirmed_selection), "_transition_bands_by_face": bands_by_face}

    components: List[ComponentAssembly] = []
    breakdown: List[Mapping[str, str]] = []
    # FRAME v106.1 — the facets this claim does not scope, and the receipts for what was declined.
    _excluded = excluded_facets(confirmed_selection)
    _boundary_disclosures: List[SystemBoundaryDisclosure] = []
    # AN EXPLICIT REPAIR ON AN EXCLUDED FACET IS A CONTRADICTION, AND IT RAISES. A transition BAND reaching
    # an excluded facet is not user error — the band lands on both facets of a shared edge by itself, so that
    # case is disclosed below. But a valley repair, a full replacement or an appurtenance on an excluded facet
    # is the user asserting two incompatible things, and core will not pick one. Silently dropping the repair
    # would be an invisible under-scope; silently billing it is the F36 defect. So it stops and says which.
    # FRAME MB-01c / Q8-A r1 (r1b §2.5): every shared low-slope record and inventory row is shape-checked FIRST (R1, by name), so
    # the excluded-facet guard below reads only well-formed `facets` lists. A claim without the key returns at once (unchanged).
    lsc_validate_shapes(confirmed_selection)
    _refuse_scoped_exclusions(confirmed_selection, _excluded)

    # FRAME AP-04c r1 — A CHIMNEY-TOP PART HAS ONE ROUTE INTO THE SCOPE: its chimney's own chimney-top row. An OTHER item
    # that names FLUE_CAP, CHIMNEY_CHASE_COVER, CHIMNEY_SHROUD, RAIN_CAP or RAIN_CAP_COLLAR as its category would bill the
    # part a SECOND way, through an appurtenance footprint that carves the roof and adds ice & water. Page 2 never offers
    # such a category and the claim file refuses one; a payload that carries one anyway is refused HERE, before anything
    # is billed. Every other OTHER item is untouched.
    for _key, _src in (("penetration_appurtenance_repairs", "penetration"), ("user_appurtenance_repairs", "user item")):
        for _it in (confirmed_selection.get(_key, ()) or ()):
            _row = _as_mapping(_it)
            if _chimney_top_category_on_other(_row.get("kind_label"), _row.get("other_category")):
                raise ChimneyTopError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an OTHER item "
                    f"cannot be given the chimney-top category {_row.get('other_category')!r}. A chimney-top part is chosen "
                    f"on its chimney (Page 2, chimney top), never as a separate roof item.")

    # FRAME MB-01c / Q8-A r1 (r1a §6.2; the chimney-top precedent just above) — A SHARED LOW-SLOPE CATEGORY HAS ONE ROUTE INTO THE
    # SCOPE: its shared low-slope object record. An ordinary OTHER row (XML or USER, any covering) that names ROOF_DRAIN,
    # ROOF_PITCH_POCKET or CUSTOM_PAN_FLASHING as its category is refused HERE, before either package route, so it can never bill a
    # drain / pocket / pan a second way. Page 2 never offers such a category; every other OTHER item is untouched.
    for _key, _src in (("penetration_appurtenance_repairs", "penetration"), ("user_appurtenance_repairs", "user item")):
        for _it in (confirmed_selection.get(_key, ()) or ()):
            _row = _as_mapping(_it)
            if (str(_row.get("kind_label") or "").strip().upper() == "OTHER"
                    and str(_row.get("other_category") or "").strip().upper() in LOW_SLOPE_CATEGORY_IDS):
                raise LowSlopeComponentError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an Other item "
                    f"cannot carry the shared low-slope category {_row.get('other_category')!r}; a drain, pitch pocket or "
                    f"custom pan is recorded as a shared low-slope object (Page 2), never as an ordinary roof item.")
            # FRAME MB-01c / Q8-B r1 (DIR-Q8B-A02): the same single route for the three B shared ids and every package's declared
            # curb-flashing ply id — refused here, by name, before either package route
            if (str(_row.get("kind_label") or "").strip().upper() == "OTHER"
                    and str(_row.get("other_category") or "").strip().upper() in lsc_b_refused_other_categories()):
                raise LowSlopeComponentError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an Other item "
                    f"cannot carry the scupper / curb category {_row.get('other_category')!r}; a scupper or curb (with its "
                    f"flashing plies and wood nailers) is recorded as a shared low-slope object (Page 2), never as an ordinary "
                    f"roof item.")

    # FRAME AP-03 r1 (M2) — AN OTHER ITEM NEVER BORROWS A MATERIAL CATEGORY AND IS NEVER DROPPED. An OTHER row whose
    # category is not one a single item can carry (appurtenance_types.other_category_not_single_item: a field, membrane,
    # ice & water, edge-driven or unknown id) would otherwise be billed "1 EA" under that id by the package — or, for an
    # edge-driven id (ridge / hip cap, starter, drip edge), silently skipped below, because those lines are rebuilt from
    # the edges. Such a row is billed here exactly as an OTHER item with NO category: one UNMAPPED line under the user's
    # label, with the footprint it already had (none of these ids names a flashing method, so resolve_type gave nothing
    # for them either way). appurtenance_review blocks it, not confirmable, until the user reclassifies it. The legacy
    # run categories and the chimney-top refusal above are unchanged; every other row is passed through untouched.
    _m2_keys = ("penetration_appurtenance_repairs", "user_appurtenance_repairs")
    if any(_other_category_not_single_item(_as_mapping(_it).get("kind_label"), _as_mapping(_it).get("other_category"))
           for _key in _m2_keys for _it in (confirmed_selection.get(_key, ()) or ())):
        confirmed_selection = dict(confirmed_selection)
        for _key in _m2_keys:
            if _key in confirmed_selection:
                confirmed_selection[_key] = [
                    {k: v for k, v in _as_mapping(_it).items() if k != "other_category"}
                    if _other_category_not_single_item(_as_mapping(_it).get("kind_label"),
                                                       _as_mapping(_it).get("other_category"))
                    else _it
                    for _it in (confirmed_selection.get(_key, ()) or ())]

    _unsupported: List[UnsupportedOperation] = []   # FRAME ARC-06a (B1): refused events, never billed
    for _hf, _hc, _he, _hr in _ws08_held:            # FRAME WS03j (WS-K-08): a partly selected physical slope, by name
        _unsupported.append(_unsupported_record(geom, _hf, _hc, _he, confirmed_selection, ValueError(_hr), "PHYSICAL_SLOPE"))
    # FRAME MB-01b Q2-VALLEY r1 — every MODBIT-style valley run with work, decided before any component (selection + geometry only).
    # A valley repair pick on such a run is the run's named hold below (one per run), never the package's per-pick refusal.
    _valley_states = valley_assembly_states(geom, confirmed_selection, _excluded)
    _valley_lines_q2 = frozenset(l for _vs in _valley_states.values() if _vs.get("mode") == "REPAIR_PICK"
                                 or _vs.get("picks") for l in _vs["line_ids"])
    _valley_details = valley_host_details(_valley_states)
    for item in confirmed_selection.get("single_valley_repairs", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        valley_id = str(row["valley_id"])
        _require_valley_borders_face(geom, valley_id, face_id)
        if valley_id in _valley_lines_q2:
            continue                                     # FRAME MB-01b Q2-VALLEY r1: held at the run (_valley_assembly_step)
        # FRAME ARC-06a (B1): the facet's OWN package computes its valley geometry. A package that refuses the event
        # (NotImplementedError, by name) leaves a receipt instead of a component, and gives back the valley LF it was
        # about to claim — so nothing of the refused event is billed and every other component is untouched.
        _claimed_before = set(valley_lf_claimed)
        try:
            valley_lf = _claim_valley_lf_once(geom, valley_id, selected_valley_ids, valley_lf_claimed,
                                              _boundary_valleys)
            affected = _single_valley_area(geom, face_id, valley_id, confirmed_selection)
            _gp = _facet_geometry_profile(face_id, confirmed_selection)
            _sv_edges = _face_edge_contributions(geom, face_id, (valley_id,), str(row.get("label", face_id)), _gp,
                                                 system_id=system_for_facet(face_id, confirmed_selection or {}))   # FRAME WS03h
        except NotImplementedError as _e:
            valley_lf_claimed.clear(); valley_lf_claimed.update(_claimed_before)
            _unsupported.append(_unsupported_record(geom, face_id, "single_valley", f"VALLEY {valley_id}",
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        iface = build_m1_interface_for_face(
            geom,
            face_id,
            confirmed_valley_line_ids=(valley_id,),
            affected_SF=affected,
            valley_LF_in_scope=valley_lf,
            confirmed_appurtenance_candidates=(),
            shake_measurements=shake_measurements,
            facet_pitch_tier=_facet_pitch_tier(geom, face_id),
            high_slope_user_flag=(str(face_id) in _high_slope),
            # FRAME v106.3b: the repair's OWN valley, so a boundary at the other end of the facet is untouched.
            extra_edges=_system_boundary_edges(geom, face_id, (valley_id,), _boundary_valleys,
                                               _valley_pairs, confirmed_selection, shake_measurements),
            geometry_profile=_gp,   # FRAME ARC-06a (B1): edge contact runs the facet's own valley geometry
        )
        edge_contribs = _sv_edges
        components.append(_component(row, face_id, "single_valley", "derived", "fully_surfaced", "face, valley event, edges, and valley LF derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"{row.get('label', face_id)}|VALLEY:{valley_id}"))   # C5
        breakdown.append(_breakdown(components[-1]))

    for item in confirmed_selection.get("multi_valley_facets", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        valley_ids = tuple(str(v) for v in row.get("valley_ids", ()))
        for valley_id in valley_ids:
            _require_valley_borders_face(geom, valley_id, face_id)
        if valley_ids and all(v in _valley_lines_q2 for v in valley_ids):
            continue                                     # FRAME MB-01b Q2-VALLEY r1: held at the run(s) (_valley_assembly_step)
        _claimed_before = set(valley_lf_claimed)   # FRAME ARC-06a (B1): see the single-valley loop
        try:
            valley_lf = sum(_claim_valley_lf_once(geom, valley_id, selected_valley_ids, valley_lf_claimed,
                                                  _boundary_valleys) for valley_id in valley_ids)
            affected = _multi_valley_union_area(geom, face_id, valley_ids, confirmed_selection, include_child_penetrations=bool(row.get("include_child_penetrations", True)))
            _gp = _facet_geometry_profile(face_id, confirmed_selection)
            _mv_edges = _face_edge_contributions(geom, face_id, valley_ids, str(row.get("label", face_id)), _gp,
                                                 system_id=system_for_facet(face_id, confirmed_selection or {}))   # FRAME WS03h
        except NotImplementedError as _e:
            valley_lf_claimed.clear(); valley_lf_claimed.update(_claimed_before)
            _unsupported.append(_unsupported_record(geom, face_id, "multi_valley", "VALLEY " + ", ".join(valley_ids),
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        iface = build_m1_interface_for_face(
            geom,
            face_id,
            confirmed_valley_line_ids=valley_ids,
            affected_SF=affected,
            valley_LF_in_scope=valley_lf,
            confirmed_appurtenance_candidates=(),
            shake_measurements=shake_measurements,
            facet_pitch_tier=_facet_pitch_tier(geom, face_id),
            high_slope_user_flag=(str(face_id) in _high_slope),
            extra_edges=_system_boundary_edges(geom, face_id, valley_ids, _boundary_valleys,
                                               _valley_pairs, confirmed_selection, shake_measurements),
            geometry_profile=_gp,   # FRAME ARC-06a (B1)
        )
        edge_contribs = _mv_edges
        components.append(_component(row, face_id, "multi_valley", "derived", "fully_surfaced", "multi-valley union, edges, and non-duplicated selected valley LF derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    # --- PATH C: FULL SLOPE REPLACEMENT (v61) -------------------------------------------------
    # A facet marked for full replacement: the WHOLE facet (net of penetrations) comes off, billed in
    # SQUARES (a stripped slope is conventional square-based work; billing EA would claim the repair
    # labor premium a full slope does not involve). The perimeter falls out of the EXISTING edge rules
    # at 100% contact, deduped against an adjoining facet. VALLEY_METAL/IWS bill ONLY from
    # valley_LF_in_scope, so every valley on the facet's perimeter is claimed here (the whole valley
    # comes out — you cannot replace half a W-metal), deduped against any facet that also claims it.
    # Steep/high-slope and felt are area-driven and fire automatically on the full area. No facet
    # marked -> this loop is empty and every existing selection is bit-for-bit unchanged.
    _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
    if _replaced_ids:
        # MUTUAL EXCLUSION (rule 2): a facet cannot be replaced AND repaired. The UI clears the repair
        # selection; enforce it at the DATA layer so a hand-built payload cannot double-count a slope.
        for _it in (*confirmed_selection.get("single_valley_repairs", ()), *confirmed_selection.get("multi_valley_facets", ())):
            if str(_as_mapping(_it)["face_id"]) in _replaced_ids:
                raise ValueError(f"facet {_as_mapping(_it)['face_id']} is marked for BOTH replacement and repair")
    _ws08_rep_member = {f: g for g in _ws08["replaced_groups"] for f in g}   # FRAME WS03j (WS-K-08)
    for item in confirmed_selection.get("replaced_facets", ()):
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        if face_id not in geom.roof_faces:
            raise ValueError(f"replaced facet {face_id} is not a roof facet")
        if face_id in _ws08_rep_member:
            continue                                     # FRAME WS03j: replaced once, below, as its physical slope
        label = str(row.get("label", face_id))
        affected = _replacement_facet_area(geom, face_id)
        valley_lf = sum(_claim_replacement_valley_lf(geom, vid, valley_lf_claimed, _boundary_valleys)
                        for vid in _facet_valley_ids(geom, face_id))
        iface = build_m1_interface_for_face(
            geom,
            face_id,
            confirmed_valley_line_ids=(),
            affected_SF=affected,
            valley_LF_in_scope=valley_lf,
            confirmed_appurtenance_candidates=(),
            shake_measurements=shake_measurements,
            facet_pitch_tier=_facet_pitch_tier(geom, face_id),
            high_slope_user_flag=(face_id in _high_slope),
            is_replacement=True,
            # FRAME v106.3b: a stripped facet takes its WHOLE perimeter, so EVERY boundary on it is in scope —
            # the same `_facet_valley_ids` the valley claim two lines above uses, for the same reason.
            extra_edges=(tuple(_system_boundary_edges(geom, face_id, _facet_valley_ids(geom, face_id),
                                                      _boundary_valleys, _valley_pairs, confirmed_selection,
                                                      shake_measurements))
                         # FRAME MB-01b Q2-VALLEY r1: each released valley run of this facet, for its package (no contact LF)
                         + tuple(Edge("VALLEY", 0.0, 0.0, edge_detail=dict(_vd)) for _vd in _valley_details.get(face_id, ()))),
        )
        edge_contribs = _replacement_edge_contributions(geom, face_id, label)
        components.append(_component(row, face_id, "replacement", "derived", "fully_surfaced",
            "full slope replacement: whole facet net of penetrations, 100% perimeter contact, all valleys fully in scope", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))
    # FRAME WS03j (Director v2.425; Owner ruling WS-K-08): a physical slope replaced through every member is ONE replacement —
    # its net area once (the members' own net areas, summed unrounded), each of its valleys claimed once, its actual perimeter
    # (the members' runs; the hidden seams between them are not a perimeter), its pitch tier and its one high-roof assertion —
    # so the existing replacement rules and line rounding apply once, exactly as on the equivalent unsplit slope.
    for _g in _ws08["replaced_groups"]:
        _gid = "+".join(_g)
        _desig = "+".join(str(getattr(geom.faces[m], "designator", "") or m) for m in _g)
        row = {"label": f"Slope {_desig}", "face_id": _gid}
        _aff = sum(_replacement_facet_area(geom, m) for m in _g)
        _gv = [v for m in _g for v in _facet_valley_ids(geom, m)]
        _gv = sorted(dict.fromkeys(_gv), key=_id_sort_key)
        _vlf = sum(_claim_replacement_valley_lf(geom, vid, valley_lf_claimed, _boundary_valleys) for vid in _gv)
        _seams = {lid for m in _g for lid in geom.faces[m].line_ids
                  if str(geom.lines[lid].type).upper() == "HIDDEN" and sum(1 for k in _g if lid in geom.faces[k].line_ids) >= 2}
        _ifs = []
        for m in _g:
            _ifs.append(build_m1_interface_for_face(
                geom, m, confirmed_valley_line_ids=(), affected_SF=0.0, valley_LF_in_scope=0.0, confirmed_appurtenance_candidates=(),
                shake_measurements=shake_measurements, facet_pitch_tier=_facet_pitch_tier(geom, m), high_slope_user_flag=False,
                is_replacement=True,
                extra_edges=(tuple(_system_boundary_edges(geom, m, _facet_valley_ids(geom, m), _boundary_valleys, _valley_pairs,
                                                          confirmed_selection, shake_measurements))
                             + tuple(Edge("VALLEY", 0.0, 0.0, edge_detail=dict(_vd)) for _vd in _valley_details.get(m, ())))))
        iface = replace(_ifs[0], affected_SF=float(_aff), valley_LF_in_scope=float(_vlf),
                        edges=[e for _i in _ifs for e in _i.edges if str(e.edge_type).upper() != "HIDDEN"],
                        facet_pitch_tier=_facet_pitch_tier(geom, _g[0]), high_slope_user_flag=(_g in _ws08["high_groups"]))
        edge_contribs = tuple(c for m in _g for c in _replacement_edge_contributions(geom, m, row["label"]) if str(c.line_id) not in _seams)
        components.append(_component(row, _gid, "replacement", "derived", "fully_surfaced",
            "full replacement of one physical slope (WS-K-08): every member, net of penetrations, once; 100% perimeter contact; "
            "all its valleys fully in scope", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    # FRAME AP-01b r2 (O1): UNION, NEVER SUM, BETWEEN DISTINCT APPURTENANCES ON ONE HOST. Every appurtenance is
    # still its own component (its own material line, its own APPURT_IWS from its own footprint), but two zones
    # that overlap on one host carve the shared cells ONCE: each component's affected_SF is the part of its zone
    # not already counted by an earlier appurtenance on the same host (XML rows in selection order, then hand rows
    # in selection order — the order module1_service draws them in). The host total is the geometric union in any
    # order. Keyed by the zone's own host (a merged slope's members share one key and one lattice).
    _appurt_claimed: Dict[str, object] = {}
    # FRAME MB-01b R4a r1: every appurtenance component, with the facts the repair-patch overlap step needs (its routed
    # zone geometry in its host's frame, its component index). Nothing reads it until that step, after every component.
    _patch_members: List[Dict[str, object]] = []
    _iws_union: dict = {}   # FRAME WS03 (F03): per-host-frame union of appurtenance ice & water coverage, XML then user rows
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        penetration_id = str(row["penetration_face_id"])
        host_face_id = str(row.get("host_face_id") or _host_face_for_penetration(geom, penetration_id))
        candidate = _penetration_candidate_from_geom(geom, host_face_id, penetration_id)
        # FRAME v102: the TYPE decides the zone. The parser always measures a penetration as "dimensioned" (its
        # polygon); route it by the row's label, with the assembly's own unlabelled default (CHIMNEY), so only a
        # point category reroutes. Measured w/h ride along for APPURT_IWS (geometry_core.appurtenance_zone_geometry).
        candidate = Candidate(kind=candidate.kind, source_ids=candidate.source_ids, origin=candidate.origin,
            params={**candidate.params, "appurtenance_geometry": appurtenance_zone_geometry(
                candidate.params.get("appurtenance_geometry"), row.get("kind_label", "CHIMNEY"),
                row.get("other_category"))})   # FRAME v106.6g: routed by TYPE; no clearance resolved here
        _rfacets = set()
        for _it in confirmed_selection.get("single_valley_repairs", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("multi_valley_facets", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("notch_repairs", ()):
            for _m in _as_mapping(_it).get("member_face_ids", ()): _rfacets.add(str(_m))
        # In-field appurtenance dedup is union-not-sum: only the overlap with
        # already-scoped repair zones is subsumed. Any portion of the 21in
        # disturbance zone outside the host/merged-plane repair union still counts.
        # THE FAN CARVES. THE COVER DOES NOT. One authority for the question, imported from
        # shared_category_registry so the SCOPE and the DIAGRAM (module1_service) can never drift.
        # A cover-only power vent contributes ZERO affected area — the carve is the ONLY thing that
        # differs between the two operations; the material line below is identical for both.
        _carves = appurtenance_carves(row)
        _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
        try:   # FRAME ARC-06a (B1): its net area is deduped against the host's repair zone, which the package may refuse
            _zo = {}   # FRAME WS03h: the claimed cut-back, for its physical edge contact
            affected = _claim_appurtenance_union_area(_appurt_claimed, geom, host_face_id, candidate, confirmed_selection, _carves, _replaced_ids, _rfacets, zone_out=_zo)
        except NotImplementedError as _e:
            _unsupported.append(_unsupported_record(geom, host_face_id, "penetration_appurtenance",
                                                    f"APPURTENANCE {penetration_id} (deduped against a refused repair "
                                                    f"zone on its host)", confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        appurt_candidate = _with_appurtenance_label(candidate, str(row.get("kind_label", "CHIMNEY")), str(row.get("group", penetration_id)), row.get("contacted"), row.get("size_class"), carves=_carves, other_label=row.get("other_label"), other_category=row.get("other_category"),
            operation=(row.get("operation") or row.get("skylight_operation") or row.get("power_vent_operation")),
            host_replaced=str(host_face_id) in _replaced_ids,
            shared_edge_ft=_group_shared_edge_ft(geom, row, penetration_id, host_face_id, confirmed_selection))
        appurt_candidate = _with_iws_coverage(appurt_candidate, geom, host_face_id, candidate, confirmed_selection, _iws_union)   # FRAME WS02 (WS-K-03) / WS03 (F03)
        iface = build_m1_interface_for_face(
            geom,
            host_face_id,
            confirmed_valley_line_ids=(),
            affected_SF=affected,
            valley_LF_in_scope=0.0,
            confirmed_appurtenance_candidates=(appurt_candidate,),
            shake_measurements=shake_measurements,
            # THE FACET IS host_face_id here, not the loop's `face_id` — reading the wrong variable
            # made a 7-9 appurtenance emit a ">12" steep charge and a high-slope charge nobody asserted.
            facet_pitch_tier=_facet_pitch_tier(geom, host_face_id),
            high_slope_user_flag=(str(host_face_id) in _high_slope),
        )
        iface = _with_appurt_iws_facts(iface, appurt_candidate, host_face_id, confirmed_selection)   # FRAME WS02 (WS-K-02 / K-03) / WS03a (A)
        # FRAME WS03h (WS-K-07): the cut-back's actual contact on its host's runs (was: zero on every run without a valley)
        edge_contribs, _app_edges = _appurtenance_edge_contributions(geom, host_face_id, _zo.get("zone"), _zo.get("zone_host"),
                                                                     str(row.get("label", host_face_id)), confirmed_selection, shake_measurements)
        if _app_edges is not None:
            iface = replace(iface, edges=_app_edges)
        components.append(_component(row, host_face_id, "penetration_appurtenance", "derived", "fully_surfaced", "host facet, appurtenance footprint, edges, and Appurt payload derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"XML:{penetration_id}"))   # C5
        _patch_members.append({"source": "XML", "marker_id": penetration_id, "host": str(host_face_id),
                               "comp": len(components) - 1, "candidate": candidate})   # FRAME MB-01b R4a r1
        breakdown.append(_breakdown(components[-1]))

    for _user_index, item in enumerate(confirmed_selection.get("user_appurtenance_repairs", ())):  # type: ignore[union-attr]
        row = _as_mapping(item)
        if not bool(row.get("repair_event", True)):
            continue
        host_face_id = str(row["host_facet_id"])
        candidate = _user_appurtenance_candidate_from_row(row, confirmed_selection)
        _rfacets = set()
        for _it in confirmed_selection.get("single_valley_repairs", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("multi_valley_facets", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("notch_repairs", ()):
            for _m in _as_mapping(_it).get("member_face_ids", ()): _rfacets.add(str(_m))
        # THE FAN CARVES. THE COVER DOES NOT — same single authority as the XML-detected path above.
        # A user-placed power vent behaves identically to a detected one; nothing about the rule
        # depends on where the marker came from.
        _carves = appurtenance_carves(row)
        _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
        try:   # FRAME ARC-06a (B1): see the XML-detected appurtenance loop above
            _zo = {}   # FRAME WS03h: the claimed cut-back, for its physical edge contact
            affected = _claim_appurtenance_union_area(_appurt_claimed, geom, host_face_id, candidate, confirmed_selection, _carves, _replaced_ids, _rfacets, zone_out=_zo)
        except NotImplementedError as _e:
            _unsupported.append(_unsupported_record(geom, host_face_id, "user_appurtenance",
                                                    f"APPURTENANCE {row.get('designator') or row.get('label') or 'user'} "
                                                    f"(deduped against a refused repair zone on its host)",
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        # FRAME AP-01b r2 (G1b): the PAGE 2 LINK is the group — the same authority the XML loop reads. It used to be
        # the designator, so a hand marker linked to another marker was always a group of one and its physical
        # object billed once per marker. Unlinked, page 2 sends the designator itself; with no group at all the
        # fallback is the old designator/label identity, and a row with neither gets its own position (never a
        # shared literal that would merge unrelated anonymous rows).
        _ugroup = _user_appurtenance_group(row, _user_index)
        appurt_candidate = _with_appurtenance_label(candidate, str(row.get("kind_label", "OTHER")), _ugroup, row.get("contacted"), row.get("size_class"), carves=_carves, other_label=row.get("other_label"), other_category=row.get("other_category"),
            operation=(row.get("operation") or row.get("skylight_operation") or row.get("power_vent_operation")),
            host_replaced=str(host_face_id) in _replaced_ids,
            shared_edge_ft=_group_shared_edge_ft(geom, row, None, host_face_id, confirmed_selection, user_index=_user_index))
        appurt_candidate = _with_iws_coverage(appurt_candidate, geom, host_face_id, candidate, confirmed_selection, _iws_union)   # FRAME WS02 (WS-K-03) / WS03 (F03)
        iface = build_m1_interface_for_face(
            geom,
            host_face_id,
            confirmed_valley_line_ids=(),
            affected_SF=affected,
            valley_LF_in_scope=0.0,
            confirmed_appurtenance_candidates=(appurt_candidate,),
            shake_measurements=shake_measurements,
            # THE FACET IS host_face_id here, not the loop's `face_id` — reading the wrong variable
            # made a 7-9 appurtenance emit a ">12" steep charge and a high-slope charge nobody asserted.
            facet_pitch_tier=_facet_pitch_tier(geom, host_face_id),
            high_slope_user_flag=(str(host_face_id) in _high_slope),
        )
        iface = _with_appurt_iws_facts(iface, appurt_candidate, host_face_id, confirmed_selection)   # FRAME WS02 (WS-K-02 / K-03) / WS03a (A)
        # FRAME WS03h (WS-K-07): an equivalent hand marker's cut-back contacts its host's runs exactly as a detected one does
        edge_contribs, _app_edges = _appurtenance_edge_contributions(geom, host_face_id, _zo.get("zone"), _zo.get("zone_host"),
                                                                     str(row.get("label", row.get("designator", host_face_id))), confirmed_selection, shake_measurements)
        if _app_edges is not None:
            iface = replace(iface, edges=_app_edges)
        components.append(_component(row, host_face_id, "user_appurtenance", "derived", "fully_surfaced", "host facet and user-entered appurtenance footprint supplied by confirmed selection", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"USER:{row.get('designator') or row.get('label') or ''}#{_user_index}"))   # C5
        _patch_members.append({"source": "USER", "marker_id": str(row.get("designator") or row.get("label") or f"user#{_user_index}"),
                               "host": str(host_face_id), "comp": len(components) - 1,
                               "candidate": candidate})   # FRAME MB-01b R4a r1
        breakdown.append(_breakdown(components[-1]))

    for item in confirmed_selection.get("notch_repairs", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        member_face_ids = tuple(str(v) for v in row["member_face_ids"])
        candidate = _require_notch_candidate(notch_candidates, member_face_ids)
        # FRAME ARC-06a (B1): a merge spanning materials is never computed with either side's geometry — it is a
        # SYSTEM_BOUNDARY receipt; one material, its own profile; a package refusal, a PACKAGE_REFUSED receipt.
        _nid = "+".join(member_face_ids)
        _claimed_before = set(valley_lf_claimed)
        try:
            _gp = _geometry_profile_for_facets(member_face_ids, confirmed_selection, shake_measurements,
                                              f"module2_assembly: the notch merge {_nid}")
        except Exception as _e:
            from project_config import ProjectConfigError as _PCE   # call time, as _component imports it
            if not isinstance(_e, (_RegistryWiringError, _PCE)):
                raise
            _unsupported.append(_unsupported_record(geom, _nid, "notch", "NOTCH MERGE " + _nid,
                                                    confirmed_selection, _e, "SYSTEM_BOUNDARY"))
            continue
        try:
            iface, edge_contribs = _build_m1_interface_for_notch(geom, candidate, selected_valley_ids, valley_lf_claimed, str(row.get("label", _nid)), confirmed_selection=confirmed_selection, override_valley_ids=row.get("valley_ids"), shake_measurements=shake_measurements, boundary_valleys=_boundary_valleys, geometry_profile=_gp)
            if tuple(sorted(member_face_ids, key=_id_sort_key)) in _ws08["groups"]:
                # FRAME WS03j (Director v2.425 A2; WS-K-08): the physical slope's own pitch tier (its members share one plane and
                # pitch) and its ONE high-roof assertion ride on the merged interface, as on any facet's interface.
                _gk = tuple(sorted(member_face_ids, key=_id_sort_key))
                iface = replace(iface, facet_pitch_tier=_facet_pitch_tier(geom, _gk[0]), high_slope_user_flag=(_gk in _ws08["high_groups"]))
        except NotImplementedError as _e:
            valley_lf_claimed.clear(); valley_lf_claimed.update(_claimed_before)
            _unsupported.append(_unsupported_record(geom, _nid, "notch", "NOTCH VALLEY " + _nid,
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        components.append(_component(row, "+".join(member_face_ids), "notch", "derived", "fully_surfaced", "merged facet, notch polygon, RIDGE anchor, VALLEY events, and edges derived from notch candidate", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    # FRAME MB-01b R3a-OS r1 — the assembly's physical safeguards for an OK one-sided splice, now that every component exists
    # (steep >= 7/12 on either facet, other scoped work on the retained facet, a field repair / opening / hand item / another
    # splice inside the 18 in band — and, R3a-OS r1a, a confirmed field-repair decision judged by its FINALIZED footprints —
    # rake metal already scoped). A refused run becomes a named hold in the SAME dict, so its
    # receipt, the echo, the width eligibility and the export gate all read one answer.
    _splice_safe = _splice_safeguards(geom, confirmed_selection, _splice_states, _transition_holds, components)
    if _splice_safe:
        _transition_holds = {**_transition_holds, **_splice_safe}
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _splice_safe]
        _width_states = _reinforcement_width_states(geom, confirmed_selection, _transition_holds)
        _width_withheld = {e for e, s in _width_states.items() if s["eligible"] and s["status"] != _WIDTH_OK}
        _reinforcement_widths = _threaded_widths(_width_states)
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _width_withheld]
    _splice_kwargs = _splice_transition_kwargs(_splice_states, _transition_holds)
    # FRAME MB-01b R3b r1 — the assembly's safeguard for a released convex run, now that every component exists: a hand-placed
    # item inside an 18 in overlap band refuses the run by name (the geometry-only refusals — steep, ends, room, lines, openings,
    # metal, valley path, interacting runs — were decided by §1i). A refused run becomes a hold in the SAME dict.
    _convex_safe = _convex_safeguards(confirmed_selection, _convex_states, _transition_holds)
    if _convex_safe:
        _transition_holds = {**_transition_holds, **_convex_safe}
    _convex_scope = _convex_scope_runs(geom, _convex_states, _transition_holds)
    _mixed_scope = _mixed_scope_runs(geom, _mixed_states, _transition_holds) if _mixed_edges else []   # FRAME MB-01b R3c r1
    # FRAME MB-01a r1 (MB01-F01 / G06): ONE named receipt per HELD transition edge — the edge, both facets, both systems
    # and the authority's own words. kind PACKAGE_REFUSED (one non-coursed system: its package has no transition rule
    # yet) or SYSTEM_BOUNDARY (two systems). Either makes the claim UNRESOLVED: workbench_seam.scope_export_gate blocks
    # the report and the comparison. The edge's facets keep their own independently computed work.
    for _eid in sorted(_transition_holds, key=_id_sort_key):
        _h = _transition_holds[_eid]
        # FRAME MB-01b R3a r1: a named hold (the convex reader's CONVEX_TRANSITION_UNRULED) is carried in the event, as the
        # wall-run holds are ("WALL RUN Lnn: <kind>"); every other transition receipt is byte-identical.
        _unsupported.append(_unsupported_record(
            geom, f"{_h['face_a_id']}+{_h['face_b_id']}", "transition",
            f"TRANSITION {_eid}" + (f": {_h['hold']}" if _h.get("hold") else ""), confirmed_selection,
            ValueError(_h["reason"]), _h["kind"]))

    # --- PATH B: carve the band on every facet the transition touches --------------------------
    # UNION, NEVER SUM. A facet that carries a VALLEY component already had its band unioned INTO
    # that component's affected_area call (the bands were threaded through the valley area helpers),
    # so it needs nothing more. Any OTHER facet the transition touches (e.g. Yager's P, which carries
    # only a chimney appurtenance) gets a transition component whose area is the band's INCREMENTAL
    # contribution: the facet's area WITH the band minus the same facet's area WITHOUT it, computed
    # over the identical set of that facet's other events. Overlap with an appurtenance (or anything
    # else already counted on that facet) therefore cancels out exactly — no double count.
    valley_threaded_faces = set()
    for item in confirmed_selection.get("single_valley_repairs", ()):  # type: ignore[union-attr]
        valley_threaded_faces.add(str(_as_mapping(item)["face_id"]))
    for item in confirmed_selection.get("multi_valley_facets", ()):    # type: ignore[union-attr]
        valley_threaded_faces.add(str(_as_mapping(item)["face_id"]))

    # v72 DEFECT 4: a transition band on a FULLY REPLACED facet lies inside a facet already 100%
    # scoped — exactly the appurtenance double-count fixed in v63, applied here to the transition path.
    # The band is UNIONED: it contributes NO incremental area and NO shakes (or the roof bills 186 EA
    # of shakes on a SQ replacement and gains +90.1632 SF). TRANSITION_FLASH and its underlayment still
    # fire — they are emitted at the ROOF level below, untouched by this skip.
    _replaced_band_ids = {str(_as_mapping(_it)["face_id"])
                          for _it in confirmed_selection.get("replaced_facets", ())}

    for face_id, bands in sorted(bands_by_face.items()):
        if face_id in valley_threaded_faces:
            continue                                   # band already unioned into the valley zone
        if str(face_id) in _replaced_band_ids:
            continue                                   # v72: band inside a fully-replaced facet -> unioned
        engine_face = geom.engine_facet(face_id)
        pens = _penetrations_with_user_footprints(geom, confirmed_selection, face_id)
        apps = _confirmed_appurtenance_geometries_for_face(geom, confirmed_selection, face_id)
        # FRAME v106.6c: this pair measures a transition band's INCREMENTAL area, differencing two carves of
        # the same facet. Both must name the facet's covering, and name the SAME one — a band's net area is
        # `area_with - area_without`, so if the two carves used different clearances the appurtenance zones
        # would not cancel and the band would absorb the difference as if it were band.
        _facet_sys = system_for_facet(face_id, confirmed_selection)
        _band_gp = _facet_geometry_profile(face_id, confirmed_selection)   # FRAME ARC-06a: the facet's own profile
        _p0, area_without = affected_area(
            engine_face.facet, [], appurtenances=apps, penetrations=pens,
            shake_measurements=_band_gp, facet_system_id=_facet_sys)
        _p1, area_with = affected_area(
            engine_face.facet, [], appurtenances=apps, penetrations=pens,
            shake_measurements=_band_gp, transition_bands=engine_bands(bands),
            facet_system_id=_facet_sys)
        net_area = max(0.0, float(area_with) - float(area_without))   # incremental, union-correct

        # FRAME v106.1 — AN EXCLUDED FACET TAKES NO BAND, AND LEAVES A RECEIPT. A transition's band lands on
        # BOTH its facets automatically; when one of them is not scoped by this claim, billing it is the
        # Killarney F36 defect (entry 115d): 5.6112 SF and 12 EA of wood shake carved onto a surface that is
        # not wood shake. Dropping it SILENTLY would be the opposite error and the worse one — this file's own
        # rule, written for appurtenance dedupe, is that an over-scope is visible and an under-scope is not —
        # so the drop is disclosed with the exact area it withheld.
        #
        # The check sits HERE, after net_area, and not at the top of the loop, so the disclosed figure is the
        # SAME arithmetic that would have billed it: one computation, then the decision. A separate helper
        # would be a second copy of the union-correct incremental carve, free to drift from this one.
        #
        # The scoped side is untouched: the roof-level TRANSITION_FLASH still bills at edge_total_LF, because
        # the trade doing the scoped side installs the flashing (Joseph, entry 104 — each side applies its own
        # termination).
        # ONE row per excluded FACET, not per edge: net_area is the facet's whole incremental carve for ALL
        # its bands together (Killarney F36 takes bands from both L24 and L34, totalling 5.6112 SF). A row per
        # edge would repeat that figure and read as twice the area withheld.
        if str(face_id) in _excluded:
            _lids = sorted({str(_as_mapping(_b)["edge_id"]) for _b in bands}, key=_id_sort_key)
            _boundary_disclosures.append(SystemBoundaryDisclosure(
                face_id=str(face_id),
                designator=str(geom.faces[face_id].designator or ""),
                edge_id=", ".join(_lids),
                edge_type=", ".join(sorted({str(geom.lines[l].type) for l in _lids if l in geom.lines})),
                dropped_SF=round(net_area, 4),
                reason="facet excluded from this scope: not the scoped roof system"))
            continue

        iface = build_m1_interface_for_face(
            geom,
            face_id,
            confirmed_valley_line_ids=(),
            affected_SF=net_area,
            valley_LF_in_scope=0.0,
            confirmed_appurtenance_candidates=(),
            shake_measurements=shake_measurements,
            facet_pitch_tier=_facet_pitch_tier(geom, face_id),
            high_slope_user_flag=(str(face_id) in _high_slope),
        )
        edge_ids = ", ".join(sorted({str(b["edge_id"]) for b in bands}))
        row = {"label": f"Transition {edge_ids} on {geom.faces[face_id].designator}", "face_id": face_id}
        components.append(_component(
            row, face_id, "transition_repair", "derived", "fully_surfaced",
            "user-confirmed transition repair event (exposed + damaged); band carved on both facets",
            iface, (), confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    # FRAME MB-01a r1 (MB01-F02 / G02) — A SELECTED HEIGHT OR STEEP CONDITION IS NEVER DROPPED SILENTLY.
    # Every component carries its facet's own pitch tier and the user's high (2-story) assertion on its interface, and
    # the facet's OWN package decides what to bill for them. A package that emits no line for a condition that applies
    # to scoped area (affected_SF > 0) has no rule for it: until MB-01a that condition simply vanished on a membrane
    # facet. It is now HELD, one named receipt per facet and condition, never billed with another package's line
    # (Owner Q7, 2026-11-25: the labor item must be appropriate to the covering, never a wood-shake substitute; hold and
    # name it until the mapping is established). The basis is the facet's scoped area summed over its components —
    # union-correct, because components on one facet are carved as increments of one another — so one fact on one
    # facet is one receipt, however many events touch it. A package that bills the condition (wood shake emits
    # STEEP_CHARGE / HIGH_SLOPE_CHARGE for exactly these interface fields) is never held; an unscoped facet has no
    # component and is never held. Branch (b) of the MB-01a assignment §C: no MODBIT charge line is emitted.
    _cond_sf: Dict[Tuple[str, str], float] = {}
    _cond_tier: Dict[str, str] = {}
    for _c in components:
        _csf = float(_c.iface.affected_SF or 0.0)
        if _csf <= 0.0:
            continue
        _ccats = {l.category_id for l in _c.scope_lines}
        if _c.iface.high_slope_user_flag and "HIGH_SLOPE_CHARGE" not in _ccats:
            _cond_sf[(str(_c.face_id), "HIGH")] = _cond_sf.get((str(_c.face_id), "HIGH"), 0.0) + _csf
        if _c.iface.facet_pitch_tier and "STEEP_CHARGE" not in _ccats:
            _cond_sf[(str(_c.face_id), "STEEP")] = _cond_sf.get((str(_c.face_id), "STEEP"), 0.0) + _csf
            _cond_tier[str(_c.face_id)] = str(_c.iface.facet_pitch_tier)
    for (_cf, _ck) in sorted(_cond_sf, key=lambda k: (_id_sort_key(k[0].split("+")[0]), k[0], k[1])):
        _csys = "+".join(str(system_for_facet(m, confirmed_selection)) for m in _cf.split("+"))
        _carea = round(_cond_sf[(_cf, _ck)], 2)
        if _ck == "HIGH":
            _cevent = "HIGH ROOF (2-story) condition"
            _creason = (f"{_cf} ({_csys}) carries {_carea} SF of scoped work and is asserted high (2-story). The "
                        f"{_csys!r} package bills no high-roof charge and no verified estimating line for one exists "
                        f"yet; another covering's line is never borrowed (MB-01 Q7). The condition is HELD, not "
                        f"dropped: nothing was billed for it, and export is held until a verified operation exists "
                        f"or the assertion is removed.")
        else:
            _cpitch = getattr(geom.faces.get(_cf.split("+")[0]), "pitch", None)
            _cevent = f"STEEP PITCH condition ({_cond_tier.get(_cf, '')})"
            _creason = (f"{_cf} ({_csys}) carries {_carea} SF of scoped work at pitch {_cpitch}/12, steep tier "
                        f"{_cond_tier.get(_cf, '')}. The {_csys!r} package bills no steep charge and no verified "
                        f"estimating line for one exists yet; another covering's line is never borrowed, and the "
                        f"facet's actual pitch is kept as measured (MB-01 Q7). The condition is HELD, not dropped: "
                        f"nothing was billed for it, and export is held until a verified operation exists.")
        _unsupported.append(_unsupported_record(geom, _cf, "facet_condition", _cevent, confirmed_selection,
                                                ValueError(_creason), "PACKAGE_REFUSED"))

    # ONE TRANSITION_FLASH per transition, emitted at the ROOF level (never per facet), exactly as
    # edge_scope_lines are. This is the structural de-dupe: the transition has TWO facets but only
    # ONE flashing line, at edge_total_LF — the true geometric length.
    # Each active transition is handed to expand_scope with its REAL contact_LF and its selected
    # flag, so the frozen rule there decides: Path A (contact >= 95%) OR Path B (user-confirmed).
    # De-dupe is structural at both levels — one entry per transition here, one `if` there.
    transition_scope_lines: tuple = ()
    _convex_echo_lines: dict = {}                                       # FRAME MB-01b R3b r1
    _mixed_echo_lines: dict = {}                                        # FRAME MB-01b R3c r1
    if active_transitions or _convex_scope or _mixed_scope:
        selected_ids = set(selected_transition_repairs(confirmed_selection))
        metal_facts = transition_metal_facts(confirmed_selection)      # v91: what is AT each transition
        path_r_ids = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}   # v92 Path R
        valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
        transitions_for_scope = [
            Transition(
                contact_LF=transition_contact_lf(geom, t, valley_ids, confirmed_selection),   # ARC-06a: per facet
                edge_total_LF=float(t.edge_total_LF),
                selected=t.edge_id in selected_ids,
                metal=metal_facts.get(str(t.edge_id)),               # None = never answered
                replaced=t.edge_id in path_r_ids,                    # v92: a facet is fully replaced
                reinforcement_width_in=_reinforcement_widths.get(str(t.edge_id)),   # FRAME MB-01b R3a r1 (None = default)
                **_splice_kwargs.get(str(t.edge_id), {}),                # FRAME MB-01b R3a-OS r1 (empty = both replaced)
            )
            for t in active_transitions
        ] + [_tr for _run, _tr, _sys in _convex_scope] \
          + [_tr for _run, _tr, _sys in _mixed_scope]                   # FRAME MB-01b R3b r1 / R3c r1 (one per side)
        # FRAME v105.3: each transition's engine is ITS facets' roof system (they must agree — a boundary raises). The
        # transitions are grouped by system in first-appearance order, each group expanded once, and concatenated; with
        # one system that is one group, the same list in the same order. The expander treats transitions independently
        # (the flash probe below expands them one at a time).
        _trans_sys = [system_for_facets((t.face_a_id, t.face_b_id), confirmed_selection,
                                        f"module2_assembly: the roof-level transition {t.edge_id}")
                      for t in active_transitions] + [_sys for _run, _tr, _sys in _convex_scope] \
            + [_sys for _run, _tr, _sys in _mixed_scope]                # FRAME MB-01b R3b r1 / R3c r1
        _trans_groups: Dict[str, List[Transition]] = {}
        for _sys, tr in zip(_trans_sys, transitions_for_scope):
            _trans_groups.setdefault(_sys, []).append(tr)
        transition_scope_lines = tuple(
            l for _sys, _trs in _trans_groups.items()
            for l in roof_system(_sys).expand_scope(M1Interface(transitions=_trs, measured_profile=shake_measurements),
                                                    repair_factor=1.0))
        # v93: which of these transitions actually BILL flashing — asked of the same emission authority, one
        # transition at a time, so a transition answered NONE / MEMBRANE (no flashing line) casts no vote.
        # FRAME MB-01b R3a-OS r1: the SAME one-at-a-time answer (no new dispatch site) also names each billed one-sided
        # splice run's own lines for the echo the comparison reads (the strip is reported by the width echo, not here).
        _per_transition_lines = [
            (t, tr, tuple(roof_system(_sys).expand_scope(M1Interface(transitions=[tr], measured_profile=shake_measurements),
                                                         repair_factor=1.0)))
            for t, tr, _sys in zip(list(active_transitions) + [_run for _run, _tr, _s in _convex_scope]
                                   + [_run for _run, _tr, _s in _mixed_scope],                       # FRAME MB-01b R3c r1
                                   transitions_for_scope, _trans_sys)]
        _flash_edges = [t for t, _tr, _ls in _per_transition_lines
                        if any(l.category_id == "TRANSITION_FLASH" for l in _ls)
                        and getattr(_tr, "mixed_mode", None) is None]   # FRAME MB-01b R3c r1: a mixed metal run casts no vote
        _splice_echo_lines = {str(t.edge_id): [[l.category_id, l.item, l.qty, l.unit] for l in _ls
                                               if l.category_id in SPLICE_LINE_CATEGORIES]
                              for t, _tr, _ls in _per_transition_lines if getattr(_tr, "splice_lead", False)}
        # FRAME MB-01b R3b r1: each released convex run's own four layers, from the same one-at-a-time answer — and the package
        # MUST answer a convex run with exactly its four overlap layers and nothing else (never an S1 strip, never a splice).
        _convex_echo_lines = _convex_lines_checked(_per_transition_lines)
        _mixed_echo_lines = _mixed_lines_checked(_per_transition_lines)   # FRAME MB-01b R3c r1: each side exactly its own lines
    else:
        _flash_edges = []
        _splice_echo_lines = {}

    # FRAME MB-01b R4a r1 — OVERLAPPING REPAIR CUT-BACKS (Owner field ruling MB-01 Q6). After EVERY component exists and
    # BEFORE either aggregation reads one: detect, hold or consolidate (see _repair_patch_step). Both the roof-level list
    # below and _aggregate_by_structure read the SAME component lines, so they agree by construction.
    # FRAME MB-01b R4b r1: the R4a members' cut-backs, read from the components AS BUILT (before R4a consolidates any line),
    # so a field repair meeting penetration work is held by name. Computed only when the claim carries field repairs.
    _fr_any = bool(confirmed_selection.get(FIELD_REPAIRS_KEY) or confirmed_selection.get(FIELD_REPAIR_GROUPS_KEY))
    _lt_any = bool(confirmed_selection.get(LOCAL_TRANSITION_REPAIRS_KEY))       # FRAME MB-01b OS-LOCAL r1
    _fr_eligible = (_eligible_patch_members(geom, confirmed_selection, components, _patch_members) if (_fr_any or _lt_any)
                    else {})
    _lt_components = components                         # FRAME MB-01b OS-LOCAL r1: as built (the eligible members' indices)
    components, _pending_confirmations, _repair_patch_clusters = _repair_patch_step(
        geom, confirmed_selection, components, _patch_members)
    # FRAME MB-01b R4b r1 — ADD FIELD REPAIR (Owner Q2). AFTER the R4a step, reading its outputs and never changing them:
    # the field-repair lines join the no-geometry component lines below (zero affected area, so system_affected_SF and every
    # comparison dual are exactly R4a r3's), its holds join the same pending / unsupported lists the one export gate reads.
    _fr_lines, _fr_pending, _fr_unsupported, _fr_echo, _fr_group_echo = _field_repair_step(
        geom, confirmed_selection, _fr_eligible, _repair_patch_clusters)
    if _fr_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_fr_pending)
    _unsupported.extend(_fr_unsupported)
    # FRAME MB-01b OS-LOCAL r1 — A LOCALIZED REPAIR ACROSS A CONCAVE PITCH BREAK (Owner Q2 / Q3, OD-R3-1L, OD-R3-1W A1). After R4b,
    # reading its inputs and the R4a outputs and changing neither: its lines join the no-geometry component lines below (zero
    # affected area), its holds and pending answers the same lists the one export gate reads. Empty without the optional key.
    _lt_lines, _lt_pending, _lt_unsupported, _lt_echo = _localized_transition_step(
        geom, confirmed_selection, _lt_components, _fr_eligible, _repair_patch_clusters, _splice_states)
    if _lt_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_lt_pending)
    _unsupported.extend(_lt_unsupported)
    # FRAME MB-01b R5a r1 — THE ORDINARY WALL ASSEMBLY (Owner Q1, Q-R5-1 / Q-R5-2). After R4a / R4b, reading neither's output
    # and changing no component, edge or leg: its lines join the no-geometry component lines below (zero affected area), its
    # pending answers and named holds join the same lists the one export gate reads.
    _wall_lines, _wall_pending, _wall_unsupported, _wall_echo, _wall_superseded = _wall_assembly_step(
        geom, confirmed_selection, _excluded)
    if _wall_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_wall_pending)
    _unsupported.extend(_wall_unsupported)
    # FRAME MB-01b R3a r1 — the pitch-break reinforcement width answers outstanding (named, the same pending list the one
    # export gate reads) and the echo page 2 reads for every non-coursed pitch break the engine found (billed / pending /
    # held) and every width answer that no longer applies. Empty on a claim with no such break and no answer.
    _pbt_pending, _pbt_echo = _pitch_break_step(geom, confirmed_selection, _active_all, _transition_holds, _width_states,
                                                _splice_states, _splice_echo_lines,
                                                convex_scope=_convex_scope, convex_lines=_convex_echo_lines,   # R3b r1
                                                mixed_states=_mixed_states, mixed_lines=_mixed_echo_lines,     # R3c r1
                                                mixed_receipts=_issued_run_receipts(transition_scope_lines))   # C6
    if _pbt_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_pbt_pending)
    # FRAME MB-01c / Q8-A r1 — THE SHARED LOW-SLOPE STEP runs below, after the edge-assembly and layer-stack steps (FRAME MB-01c /
    # Q8-B r1, DIR-Q8B-A01: a scupper's flange coverage is judged against the RELEASED wall and edge runs).

    # ONE PHYSICAL OBJECT -> ONE MATERIAL LINE.
    # EagleView splits one physical chimney into one marker per facet it crosses. expand_scope
    # already dedupes appurtenances by `group` — but only WITHIN one M1Interface, and the assembly
    # gives every marker its OWN component/M1Interface, so that dedupe is never asked the question.
    # (That is why regression test 28 passed while two grouped markers still billed 2 flashings.)
    # The user links the markers of one physical object; the duplicate MATERIAL line is dropped here.
    #
    # CRITICAL — THE MATERIAL LINE ONLY:
    #   * the carved affected AREA stays per marker (the chimney really does penetrate both planes), and
    #   * APPURT_IWS stays per marker (both planes need ice & water).
    # Deduping either would silently UNDER-SCOPE the claim — invisible, and therefore worse than no
    # feature at all. An over-scope is visible and correctable; an under-scope is not.
    # The set itself is _APPURT_MATERIAL_CATEGORIES, defined once near the top of this module.
    # FRAME MB-01c / Q8-B r1 (F-B-02): the edge contributions are collected here, exactly as before (the shared low-slope step never
    # changes an edge contribution); the material lines are collected after that step below, in the same component order.
    all_edge_contribs: List[EdgeContribution] = []
    for comp in components:
        # FRAME v105.3: stamp each edge contribution with its component's roof system, where the face id is in hand.
        if comp.edge_contributions:
            _csys = system_for_facet(comp.face_id, confirmed_selection)
            all_edge_contribs.extend(replace(c, system_id=_csys) for c in comp.edge_contributions)

    # FRAME MB-01b R5b r1 (Owner native-PARAPET amendment, D-N3 / D-N4): the native EagleView PARAPET safety holds, judged on
    # the PER-HOST contributions before boundary filtering or dedupe can merge hosts (H1), and on the source (H2, H3).
    _unsupported.extend(_native_parapet_holds(geom, xml_text, components, confirmed_selection, _wall_echo))
    # FRAME MB-01a r1 (G06): the line of a HELD non-valley SYSTEM BOUNDARY transition, contributed by components on BOTH
    # of its (different-system) facets, is the same held edge — its receipt above names it. It is withheld from the
    # dedupe instead of raising for the whole claim (_held_boundary_edge_filter); every other edge is untouched.
    # FRAME MB-01b R3c r1: an eligible mixed run's line is the boundary itself (it bills no edge line in either engine), kept out
    # of the cross-system dedupe exactly as a held boundary is — released, pending or held alike.
    _edge_filter_holds = ({**{e: {"kind": SYSTEM_BOUNDARY} for e in _mixed_edges}, **_transition_holds} if _mixed_edges
                          else _transition_holds)
    all_edge_contribs = _held_boundary_edge_filter(all_edge_contribs, _edge_filter_holds)
    deduped_edge_contribs = _dedupe_edge_contributions(all_edge_contribs)
    deduped_edges = [Edge(c.edge_type, c.contact_LF, c.edge_total_LF) for c in deduped_edge_contribs]
    # FRAME MB-01b Q4-EDGE r1 — THE PERIMETER EDGE ASSEMBLY (Owner Q4 / Q5). After every other step, reading the deduped edges
    # (the drip edge's own inventory), the wall-run and pitch-break echoes, and changing none of them: its pending answers and
    # named holds join the same lists the one export gate reads; each Q4 run's lines replace that run's drip edge below.
    # FRAME MB-01b Q2-VALLEY r1 — the valley-assembly runs: pending answers and named holds join the same lists the one export gate
    # reads; a released run's lines are already its facets' component lines (the package billed them on each facet).
    _valley_pending, _valley_unsupported, _valley_echo = _valley_assembly_step(geom, confirmed_selection, _valley_states,
                                                                               components)
    if _valley_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_valley_pending)
    _unsupported.extend(_valley_unsupported)
    _edge_pending, _edge_unsupported, _edge_details, _app_echo, _edge_echo = _edge_assembly_step(
        geom, confirmed_selection, _excluded, deduped_edge_contribs, _wall_echo, _pbt_echo,
        valley_echo=_valley_echo)                                                   # FRAME MB-01b Q2-VALLEY r1
    if _edge_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_edge_pending)
    _unsupported.extend(_edge_unsupported)
    # FRAME MB-01b Q5-LAYERS r1 — CONFIRMED WHOLE-FACET LAYER STACKS AND BOARDS (Owner Q5). After every other step, reading only the
    # components, the field-repair echo and the patch clusters (which facets carry localized work) and changing none of them: its
    # pending answers and named holds join the same lists the one export gate reads; its installed-board lines join the no-geometry
    # component lines below (zero affected area — never another field, valley or tie-in figure); its removal facts are echoed only.
    _ls_lines, _ls_pending, _ls_unsupported, _ls_echo = _layer_stack_step(
        geom, confirmed_selection, _excluded, components,
        (tuple(_fr_echo) + tuple({"host_face_id": f} for e in _lt_echo for f in (e["lower_face_id"], e["upper_face_id"]) if f)
         if _lt_echo else _fr_echo),                    # FRAME MB-01b OS-LOCAL r1: its two facets carry localized work too
        _repair_patch_clusters)
    if _ls_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_ls_pending)
    _unsupported.extend(_ls_unsupported)
    # FRAME MB-01c / Q8-A r1 (r1b §3.3) — THE SHARED LOW-SLOPE STEP: after every component and R4a's combined patches exist, before the
    # group dedupe below. It decides every object (no mutation), then removes ONLY the exactly-matched identity lines of BILLED /
    # RETAINED objects (dataclasses.replace, the R4a pattern). Its hardware lines are only RETURNED here and merged ONCE below, with
    # the other no-geometry lines. Inert (components untouched) on a claim without the key.
    # FRAME MB-01c / Q8-B r1 (DIR-Q8B-A01; F-B-02): moved here, after the wall, edge-assembly, valley and layer-stack steps, so a
    # scupper's coverage reads the RELEASED wall / edge runs and R4a's patch lines. Those steps read no identity line this step
    # removes (the valley step reads only its own valley lines; the layer-stack and native-parapet steps read component types and
    # edge contributions), so every one of them is unchanged; the material-line collection below follows this step.
    _lsc_lines, _lsc_holds, _lsc_echo, _lsc_attrib, components = _low_slope_component_step(
        geom, confirmed_selection, components, _patch_members, xml_text, _wall_echo, _edge_echo, _repair_patch_clusters)
    # ONE PHYSICAL OBJECT -> ONE MATERIAL LINE (the group dedupe described above), over the components as the low-slope step left them.
    _seen_appurt_groups: set = set()
    non_edge_lines: List[ScopeLine] = []
    for comp in components:
        gid = next((a.group for a in comp.iface.appurts if a.group is not None), None)
        for line in comp.scope_lines:
            if line.category_id in _EDGE_DRIVEN_CATEGORIES:
                continue
            if gid is not None and line.category_id in _APPURT_MATERIAL_CATEGORIES:
                key = (gid, line.category_id)
                if key in _seen_appurt_groups:
                    continue                # same physical object -> its material line is already billed
                _seen_appurt_groups.add(key)
            non_edge_lines.append(line)
    # Ridge vents adjust the CAPS on their own ridge (aluminum) or ride alongside them (shingle-over).
    # With no ridge marked, this is bit-for-bit the old single expand_scope call.
    edge_scope_lines = _edge_lines_with_ridge_vents(_ws08_join_seam_runs(deduped_edge_contribs, geom, _ws08_seam,   # FRAME WS03j
                                                        keep_ids=frozenset(_ridge_vents(confirmed_selection)) | frozenset(_edge_details or {})
                                                        | frozenset(_wall_superseded or ())),
                                                    _ridge_vents(confirmed_selection),
                                                    edge_details=_edge_details,               # FRAME MB-01b Q4-EDGE r1
                                                    superseded=frozenset(_wall_superseded))   # FRAME MB-01b R5b r1
    # v71 DEFECT 3: eave ICE & WATER at the ROOF level, from the DEDUPED eave contributions (the same
    # authority that bills STARTER, so it can never disagree and never double-counts). Fires only when
    # the user asserted code and/or existing AND there is exposed eave. Reuses the IWS id (registry
    # stays 29) so it folds into the IWS comparison total — exactly the Devore 537.16-vs-119.85 gap.
    eave_iws_lines: List[Tuple[str, ScopeLine]] = []                     # FRAME IMPFIX29: each with its building, like the no-geometry lines below
    _eave_by_building: List[Tuple[str, ScopeLine]] = []
    eave_iws_meta = None
    _held: List[HeldOperation] = []
    if _eave_iws_basis:
        # FRAME ARC-06a (E): PER-EDGE OWNERSHIP. Every eave belongs to exactly ONE facet (eaves are per-facet perimeter
        # edges, never shared — see the threading note at the top of this function) and every deduped contribution is
        # stamped with that facet's roof system (v105.3). So the eave LF is grouped BY THE SYSTEM THAT OWNS THE EAVE,
        # and each group is answered by ITS OWN package's `roof_eave_ice_and_water` operation. A system whose package
        # declares no such operation (MODBIT) is NOT billed with another package's rule: its eaves are HELD for an
        # owner ruling (HeldOperation), and the claim is unresolved until then. With one system this is the same one
        # group, the same LF (same contributions, same order, same rounding) and the same single line as before.
        # FRAME IMPFIX29 (Owner v2.538: "separate buildings should not be summed. they get their own lines for their structure."): AND BY
        # BUILDING, before the length is rounded and before the package answers, so each building has its own length, area and line and no pooled
        # figure is ever shared out. The building is the one whose roof facets carry this physical edge in the measurement: never an order, an
        # area, a label or the first facet of a merged slope. With several buildings, an edge on facets of two of them, on a facet in no named
        # building, or on no roof facet has no building: it is HELD, not billed and not put with another. One building is the one group as before.
        _buildings = {str(getattr(f, "structure_id", "") or "") for f in geom.roof_faces.values()}
        _edge_buildings: Dict[str, set] = {}
        for _f in geom.roof_faces.values():
            for _lid in _f.line_ids:
                _edge_buildings.setdefault(str(_lid), set()).add(str(getattr(_f, "structure_id", "") or ""))
        from manual_carrier_entry import building_labels      # function-local: the one authority on a building's words, for the hold sentences
        _building_label = building_labels(_buildings)
        _eave_groups: Dict[Tuple[str, str], List[EdgeContribution]] = {}
        for c in deduped_edge_contribs:
            if c.edge_type == "EAVE" and c.contact_LF > 0:
                _of = _buildings if len(_buildings) == 1 else _edge_buildings.get(str(c.line_id), set())
                _eave_groups.setdefault((next(iter(_of)) if len(_of) == 1 else "", str(c.system_id or "")), []).append(c)
        _billed_meta = []
        for (_esid, _esys), _ecs in sorted(_eave_groups.items(), key=lambda kv: _struct_sort_key(kv[0][0])):
            _eave_lf = round(sum(c.contact_LF for c in _ecs), 2)
            if _eave_lf <= 0:
                continue
            if len(_buildings) > 1 and not _esid:
                _eids = tuple(sorted({str(c.line_id) for c in _ecs}, key=_id_sort_key))
                _where = "; ".join(f"edge {i} is {_edge_place(_edge_buildings.get(i, set()), _building_label)}" for i in _eids)
                _held.append(HeldOperation(
                    operation="roof_eave_ice_and_water", system_id=_esys or "(unattributed)",
                    basis=(("eave_LF", float(_eave_lf)),),
                    edge_ids=_eids, cause=HOLD_NO_UNIQUE_BUILDING,
                    reason=(f"eave ice & water was asserted for this claim, but the measurement does not place these {_eave_lf} LF of eave on "
                            f"the facets of exactly one named building: {_where}. Each building is listed with its own quantity, so this length is not given "
                            f"to a building by guess and not added to another. Nothing was billed for these eaves.")))
            elif _esys and declares_operation(_esys, "roof_eave_ice_and_water"):
                _eave_op = require_operation(_esys, "roof_eave_ice_and_water")
                _cov, _layers, _defaulted, _eave_cite = _eave_op(_eave_lf, _soffit_depth, _eave_iws_basis)
                eave_iws_lines.append((_esid, ScopeLine("Ice & water barrier (eaves)", "IWS", _cov, "SF",
                                                        "CONFIRM", _eave_cite)))
                _billed_meta.append({
                    "structure_id": _esid, "system_id": _esys,                   # FRAME IMPFIX29: whose figures these are
                    "eave_LF": _eave_lf, "coverage_SF": _cov, "layers": _layers,
                    "code": bool(_eave_iws_basis.get("code")),
                    "existing": bool(_eave_iws_basis.get("existing")),
                    "soffit_depth_in": (None if _defaulted else float(_soffit_depth)),
                    "citation": _eave_cite,
                })
            else:
                _held.append(HeldOperation(
                    operation="roof_eave_ice_and_water", system_id=_esys or "(unattributed)",
                    basis=(("eave_LF", float(_eave_lf)),),
                    edge_ids=tuple(sorted({str(c.line_id) for c in _ecs}, key=_id_sort_key)),
                    cause=HOLD_NO_PACKAGE_RULE, building=_building_words(_building_label, _esid) if len(_buildings) > 1 else "",
                    reason=(f"eave ice & water was asserted for this claim, but these {_eave_lf} LF of eave "
                            f"{f'on {_building_words(_building_label, _esid)} ' if len(_buildings) > 1 else ''}belong to "
                            f"facets covered by {_esys or 'an unattributed system'!r}, whose roof-system package "
                            f"declares no eave ice & water rule. Another covering's rule is never borrowed. "
                            f"Owner decision needed (ARC-06a Q-E1): what eave underlayment treatment, if any, this "
                            f"covering requires. Nothing was billed for these eaves.")))
        if len(_buildings) > 1:                    # a measurement of one building keeps its lists exactly as they were (no report reads that list)
            _eave_by_building = eave_iws_lines
        if len(_billed_meta) == 1:
            eave_iws_meta = _billed_meta[0]
        elif _billed_meta:   # FRAME IMPFIX29: several buildings (or declaring packages), each with its own figures; none stands for the others
            eave_iws_meta = {"entries": tuple(_billed_meta)}
    # FRAME AP-04b r2: the vent-pipe rain cap / cap + collar — one line per chosen marker, NO geometry (see
    # _jack_component_lines). Joined into the SAME aggregation as every other line, and into its marker's structure.
    _component_lines = _jack_component_lines(geom, confirmed_selection)
    # FRAME AP-04c r1: the chimney-top parts — the same no-geometry treatment, joined to the same lines and structures.
    _component_lines = [*_component_lines, *_chimney_top_lines(geom, confirmed_selection)]
    # FRAME MB-01b R4b r1: the confirmed, unheld field-repair layer lines — the same no-geometry treatment, joined to the same
    # lines and to their host's structure (a structure whose only work is a field repair lists those lines alone).
    _component_lines = [*_component_lines, *_fr_lines]
    # FRAME MB-01b OS-LOCAL r1: the confirmed, unheld localized pitch-break repair lines — the same no-geometry treatment, joined to
    # the same lines and to the run's ONE structure.
    _component_lines = [*_component_lines, *_lt_lines]
    # FRAME MB-01b R5a r1: the wall-assembly lines of complete-or-partly-answered runs — the same no-geometry treatment, joined to
    # the same lines and to their run's ONE structure.
    _component_lines = [*_component_lines, *_wall_lines]
    # FRAME MB-01b Q5-LAYERS r1: the installed-board lines of released layer stacks — the same no-geometry treatment, joined to the same
    # lines and to their facet's structure.
    _component_lines = [*_component_lines, *_ls_lines]
    # FRAME MB-01c / Q8-A r1: the shared low-slope hardware lines of BILLED objects — merged ONCE, here, so the roof list and every
    # structure list read the same inputs (a structure whose only work is such a line is listed with zero area, as above).
    _component_lines = [*_component_lines, *_lsc_lines]
    aggregated = _aggregate_lines([*non_edge_lines, *edge_scope_lines, *transition_scope_lines,
                                   *(l for _sid, l in eave_iws_lines),
                                   *(l for _sid, l in _component_lines)])
    aggregated_by_structure = _aggregate_by_structure(geom, components, confirmed_selection, active_transitions,
                                                      component_lines=[*_eave_by_building, *_component_lines],   # FRAME IMPFIX29
                                                      transition_holds=_edge_filter_holds,  # MB-01a r1; R3c r1
                                                      superseded=_wall_superseded,          # FRAME MB-01b R5b r1
                                                      reinforcement_widths=_reinforcement_widths,   # FRAME MB-01b R3a r1
                                                      splice_kwargs=_splice_kwargs,                 # FRAME MB-01b R3a-OS r1
                                                      convex_scope=_convex_scope,                   # FRAME MB-01b R3b r1
                                                      mixed_scope=_mixed_scope,                     # FRAME MB-01b R3c r1
                                                      edge_details=_edge_details)                   # FRAME MB-01b Q4-EDGE r1
    _facet_counts: MutableMapping[str, int] = {}
    for _f in geom.roof_faces.values():
        _facet_counts[(getattr(_f, "structure_id", "") or "")] = _facet_counts.get((getattr(_f, "structure_id", "") or ""), 0) + 1
    structure_facet_counts = tuple(sorted(_facet_counts.items(), key=lambda kv: _struct_sort_key(kv[0])))
    raw_total = sum(comp.iface.affected_SF for comp in components)
    display_total = round(sum(round(comp.iface.affected_SF, 1) for comp in components), 1)
    _repl = tuple(c.label for c in components if c.component_type == "replacement")
    # FRAME WS03j (WS-K-08): a merged physical slope's valley repair is a repaired slope like any other (the report labels it)
    _rep = tuple(c.label for c in components if c.component_type in ("single_valley", "multi_valley", "notch"))
    # v69: per-structure exposure for the report's §2 dual and slope callouts. Purely additive — summed
    # from the SAME components already built; no scope number changes. Grouped by the structure each
    # facet belongs to (_structure_of_face), ordered by the ROOF id's trailing integer.
    _aff_by_struct: MutableMapping[str, float] = {}
    _repl_by_struct: MutableMapping[str, List[str]] = {}
    _rep_by_struct: MutableMapping[str, List[str]] = {}
    for c in components:
        sid = _structure_of_face(geom, c.face_id)
        _aff_by_struct[sid] = _aff_by_struct.get(sid, 0.0) + float(c.iface.affected_SF)
        if c.component_type == "replacement":
            _repl_by_struct.setdefault(sid, []).append(c.label)
        elif c.component_type in ("single_valley", "multi_valley", "notch"):   # FRAME WS03j (WS-K-08)
            _rep_by_struct.setdefault(sid, []).append(c.label)
    # FRAME AP-04b r2: a structure whose only work is a rain cap is listed with ZERO affected area (a cap disturbs no
    # roof); every structure with a component keeps exactly its own sum.
    for _csid, _l in _component_lines:
        _aff_by_struct.setdefault(_csid, 0.0)
    structure_affected_SF = tuple(sorted(_aff_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    # FRAME v104d (QA Q1 (a)): the same sums, per roof system — the system is the material the engine stamped.
    # The claim-level sum uses sum() exactly as raw_total does (sum() is compensated, a += loop is not: on Killarney the
    # two differ in the last bit); the per-structure sums use += exactly as _aff_by_struct does.
    _aff_by_sys: MutableMapping[str, List[float]] = {}
    _aff_by_struct_sys: MutableMapping[str, MutableMapping[str, float]] = {}
    for _ci, c in enumerate(components):
        # FRAME MB-01c / Q8-A r1 (r1b §3.3.4): a superseded identity line still attributes its component's area to its material
        # (the union equals the pre-Q8 set exactly); empty on a claim without the key.
        _mats = {l.material_profile_id for l in c.scope_lines} | _lsc_attrib.get(_ci, frozenset())
        _sysid = next(iter(_mats)) if len(_mats) == 1 and None not in _mats else ""
        if not _sysid and not float(c.iface.affected_SF):
            continue                                     # no area, no system: contributes nothing either way
        _sid = _structure_of_face(geom, c.face_id)
        _aff_by_sys.setdefault(_sysid, []).append(c.iface.affected_SF)
        _ss = _aff_by_struct_sys.setdefault(_sid, {})
        _ss[_sysid] = _ss.get(_sysid, 0.0) + float(c.iface.affected_SF)
    system_affected_SF = tuple(sorted((k, float(sum(v))) for k, v in _aff_by_sys.items()))
    structure_system_affected_SF = tuple((sid, tuple(sorted(v.items())))
                                         for sid, v in sorted(_aff_by_struct_sys.items(), key=lambda kv: _struct_sort_key(kv[0])))
    replacement_facets_by_structure = tuple((sid, tuple(v)) for sid, v in sorted(_repl_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    repair_facets_by_structure = tuple((sid, tuple(v)) for sid, v in sorted(_rep_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    # v63 DEFECT 3: the valley-LF total the header reports must be the SAME authority that bills the
    # metal. VALLEY_METAL is billed from valley_LF_in_scope, which a replaced facet claims for every
    # valley on it; the user-selected LF (selected_valley_lf) ignores replacement, so a full
    # replacement showed 0.00 in the page-2 header while the report billed 39.95. Report the billed
    # VALLEY_METAL quantity instead — identical to the selected LF on a repair-only roof (anchor: both
    # 134.03), correct on a replacement, and it can never disagree with the report line it comes from.
    _valley_lf_billed = round(float(sum(l.qty for l in aggregated if l.category_id == "VALLEY_METAL")), 2)
    # v93: the operation of each TWO-FACET component, from its OWN two facets (Joseph 2026-10-26).
    #   transitions: the candidate's face_a_id / face_b_id (transition_enumerator) — only those billing flashing
    #   valleys:     candidate_emitters.emit_valley_candidates' bordering_roof_face_ids — only valleys whose LF
    #                was claimed into VALLEY_METAL (valley_lf_claimed, the claim-once authority)
    _replaced = replaced_face_ids(confirmed_selection)
    # FRAME v106.4: built ONCE at the top of this function (the boundary test needs it before the claim
    # loops), so the vote reuses it rather than walking emit_valley_candidates a second time.
    two_facet_votes = [
        (_structure_of_face(geom, t.face_a_id), "TRANSITION_FLASH", str(t.edge_id),
         _two_facet_operation((t.face_a_id, t.face_b_id), _replaced))
        for t in _flash_edges]
    for vid in sorted(valley_lf_claimed, key=_id_sort_key):
        if float(geom.valley_lengths.get(vid, 0.0)) <= 0:
            continue
        pair = _valley_pairs.get(vid, ())
        two_facet_votes.append((_structure_of_face(geom, pair[0]) if pair else "", "VALLEY_METAL", vid,
                                _two_facet_operation(pair, _replaced)))
    return RoofAssemblyResult(
        components=tuple(components),
        aggregated_scope=tuple(aggregated),
        affected_SF_raw_total=float(raw_total),
        affected_SF_display_total=float(display_total),
        selected_valley_LF_total=_valley_lf_billed,
        derivation_breakdown=tuple(breakdown),
        deduped_edges=tuple(deduped_edge_contribs),
        edge_scope_lines=edge_scope_lines,
        replacement_facets=_repl,
        repair_facets=_rep,
        aggregated_scope_by_structure=aggregated_by_structure,
        field_by_building=field_by_building_display(aggregated_by_structure, structure_facet_counts),      # FRAME IMPFIX30
        field_covering=tuple(field_by_system_display(SimpleNamespace(aggregated_scope=aggregated))),        # FRAME IMPFIX31
        structure_facet_counts=structure_facet_counts,
        structure_affected_SF=structure_affected_SF,
        system_affected_SF=system_affected_SF,
        structure_system_affected_SF=structure_system_affected_SF,
        replacement_facets_by_structure=replacement_facets_by_structure,
        repair_facets_by_structure=repair_facets_by_structure,
        eave_iws=eave_iws_meta,
        two_facet_operations=tuple(two_facet_votes),
        system_boundary_disclosures=tuple(_boundary_disclosures),
        unsupported_operations=tuple(_unsupported),   # FRAME ARC-06a (B1)
        held_operations=tuple(_held),                  # FRAME ARC-06a (E)
        pending_confirmations=tuple(_pending_confirmations),   # FRAME MB-01b R4a r1
        repair_patch_clusters=tuple(_repair_patch_clusters),   # FRAME MB-01b R4a r1
        field_repairs=_fr_echo,                                 # FRAME MB-01b R4b r1
        field_repair_groups=_fr_group_echo,                     # FRAME MB-01b R4b r1
        wall_runs=_wall_echo,                                   # FRAME MB-01b R5a r1
        pitch_break_transitions=_pbt_echo,                      # FRAME MB-01b R3a r1
        application_methods=_app_echo,                          # FRAME MB-01b Q4-EDGE r1
        edge_assemblies=_edge_echo,                             # FRAME MB-01b Q4-EDGE r1
        valley_assemblies=_valley_echo,                         # FRAME MB-01b Q2-VALLEY r1
        layer_stacks=_ls_echo,                                  # FRAME MB-01b Q5-LAYERS r1
        localized_transition_repairs=_lt_echo,                  # FRAME MB-01b OS-LOCAL r1
        low_slope_components=_lsc_echo,                         # FRAME MB-01c / Q8-A r1
        low_slope_holds=tuple(_lsc_holds),                      # FRAME MB-01c / Q8-A r1
    )


# =====================================================================================================================
# FRAME MB-01b R4a r1 — ONE CONTINUOUS REPAIR PATCH FOR OVERLAPPING CUT-BACKS (Owner field ruling MB-01 Q6, 2026-11-25;
# Owner build authorization and Director rulings D-1..D-5, Q-R4a-1, 2026-11-25).
#
#   SHARED (here, core): which appurtenances are repair-patch members, the ONE cut-back rectangle each has (the carve's
#   own: geometry_core.appurtenance_cutback_rect), positive-area overlap, the estimator's confirmed rectangle and its
#   validation, the holds, and the consolidation of component lines.
#   PACKAGE (its declared operation `combined_repair_patch`): the lines of one patch of the confirmed area — its bands,
#   its item text, its category. A covering that declares no such operation (wood shake) is never examined.
#
# Nothing here changes a flashing, leg, counterflashing, vent, carve, field row or any line of another category: only
# the members' own repair-patch lines are replaced, and only by a patch the estimator confirmed.
# =====================================================================================================================
REPAIR_PATCH_CLUSTERS_KEY = "repair_patch_clusters"
REPAIR_PATCH_OPERATION = "combined_repair_patch"
REPAIR_PATCH_CLUSTER_ROW_KEYS = frozenset(("cluster_id", "host_face_id", "members", "x", "y", "width", "height"))
REPAIR_PATCH_MEMBER_KEYS = frozenset(("source", "marker_id"))
REPAIR_PATCH_OVERLAP = "REPAIR_PATCH_OVERLAP"
REPAIR_PATCH_RECONFIRM = "REPAIR_PATCH_RECONFIRM"
REPAIR_PATCH_CROSS_FACET = "REPAIR_PATCH_CROSS_FACET"
_OVERLAP_MIN_SF = 1e-6      # a positive-area intersection; touching edges (zero area) are not an overlap
_COVER_TOL_FT = 1e-6        # a confirmed rectangle covers a cut-back when it contains it to this tolerance
# FRAME MB-01b R4a r2 (QA-R4a-O1, Director B0; Owner build authorization 2026-11-26) — the PHYSICAL boundary of a confirmed
# combined patch. See repair_patch_boundary_check below.
REPAIR_PATCH_BOUNDARY = "REPAIR_PATCH_BOUNDARY"
_BOUNDARY_TOL_FT = 0.01     # 1/8 in: a confirmed patch may overshoot the allowed reach by less than this (typing precision)


class RepairPatchClusterError(ValueError):
    """A `repair_patch_clusters` row that cannot be true of this claim (a tampered or contradictory roster). Raised by
    name; nothing is billed. An EDIT that merely stales a confirmed patch is not this — it is a REPAIR_PATCH_RECONFIRM
    hold, so page 2 can show it and ask again."""


def _rect_box(poly):
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return (min(xs), min(ys), max(xs), max(ys))


def _box_area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _box_intersection(b1, b2):
    return _box_area((max(b1[0], b2[0]), max(b1[1], b2[1]), min(b1[2], b2[2]), min(b1[3], b2[3])))


def _box_union_area(boxes):
    """EXACT area of a union of axis-aligned rectangles (coordinate compression — no raster)."""
    boxes = list(boxes)
    if not boxes:
        return 0.0
    xs = sorted({b[0] for b in boxes} | {b[2] for b in boxes})
    ys = sorted({b[1] for b in boxes} | {b[3] for b in boxes})
    total = 0.0
    for i in range(len(xs) - 1):
        cx = (xs[i] + xs[i + 1]) / 2.0
        for j in range(len(ys) - 1):
            cy = (ys[j] + ys[j + 1]) / 2.0
            if any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes):
                total += (xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])
    return total


def _covering_box(boxes):
    boxes = list(boxes)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _box_xywh(b):
    return (round((b[0] + b[2]) / 2.0, 6), round((b[1] + b[3]) / 2.0, 6), round(b[2] - b[0], 6), round(b[3] - b[1], 6))


def _finite_positive(v) -> bool:
    import math
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and math.isfinite(v) and v > 0


def _finite(v) -> bool:
    import math
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and math.isfinite(v)


def _connected_components(n, edges):
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    groups: Dict[int, List[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return [sorted(g) for g in groups.values()]


def _patch_category(system_id, cache) -> Optional[str]:
    """The repair-patch category the package's operation bills, or None when the covering declares no such operation.
    Asked of the operation itself (one call on a well-formed probe) so core never names a package's category id."""
    if system_id in cache:
        return cache[system_id]
    cat = None
    if declares_operation(system_id, REPAIR_PATCH_OPERATION):
        lines = require_operation(system_id, REPAIR_PATCH_OPERATION)(1.0, ("a", "b"), 1.0, 1.0)
        cats = {l.category_id for l in lines}
        if len(cats) != 1:
            raise RepairPatchClusterError(f"FRAME: {system_id!r}'s {REPAIR_PATCH_OPERATION} must bill ONE category; "
                                          f"it billed {sorted(cats)}")
        cat = next(iter(cats))
    cache[system_id] = cat
    return cat


def _member_order_key(m):
    return (0 if m["source"] == "XML" else 1, _id_sort_key(str(m["marker_id"])))


def _eligible_patch_members(geom, confirmed_selection, components, patch_members):
    """Every repair-patch MEMBER: an appurtenance component on a facet whose covering declares `combined_repair_patch`,
    whose own lines bill that operation's category (so: contacted, a repair event, a non-replaced host, and an operation
    that disturbs the membrane — a cover-only power vent bills no patch, R4a-C0), with its cut-back rectangle in its host
    facet's frame. Keyed (source, marker_id)."""
    cache: Dict[str, Optional[str]] = {}
    out: Dict[Tuple[str, str], Dict[str, object]] = {}
    for m in patch_members:
        host = str(m["host"])
        sys_id = system_for_facet(host, confirmed_selection)
        cat = _patch_category(sys_id, cache)
        if cat is None:
            continue
        comp = components[int(m["comp"])]
        if not any(l.category_id == cat for l in comp.scope_lines):
            continue
        app = dict(m["candidate"].params["appurtenance_geometry"])
        box = _rect_box(appurtenance_cutback_rect(app, sys_id))
        out[(str(m["source"]), str(m["marker_id"]))] = {**m, "system": sys_id, "category": cat, "box": box,
                                                         "candidate": m["candidate"]}
    return out


def _facet_local_box(geom, face_id):
    return _rect_box(geom.engine_facet(str(face_id)).facet)


def validated_repair_patch_clusters(geom, confirmed_selection, eligible=None, components=None, patch_members=None):
    """The `repair_patch_clusters` rows, validated against THIS roof and THESE members. RAISES RepairPatchClusterError by
    name on a row that cannot be true (Director ruling D-5: invalid / contradictory inputs are refused by name):
      * not a list of records, unknown or missing keys, a member record of the wrong shape, a source not XML / USER;
      * an empty or repeated cluster_id; a host that is not a roof facet, is replaced, or whose covering declares no
        `combined_repair_patch`;
      * fewer than two members, a member named twice, a member in two clusters, a member that is not an appurtenance
        of this claim, or one that sits on another facet;
      * a non-finite position, a non-finite or non-positive width / height;
      * a rectangle outside the host's facet-local bounding box (with every member's cut-back) grown by one cut-back
        allowance on each side.
    Returns [(row, members_meta, problems)] where `problems` lists the members the rectangle no longer covers or that
    no longer bill a patch (an EDIT: a reconfirm hold, not a refusal). Callable without the assembly's member registry
    (workbench_diagram_data reads only the rows), in which case only the shape is checked and problems is None."""
    raw = (confirmed_selection or {}).get(REPAIR_PATCH_CLUSTERS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)) or any(not isinstance(r, Mapping) for r in raw):
        raise RepairPatchClusterError("FRAME: repair_patch_clusters must be a list of combined-repair-patch records")
    replaced = replaced_face_ids(confirmed_selection)
    known: Dict[Tuple[str, str], str] = {}
    for m in (patch_members or ()):
        known[(str(m["source"]), str(m["marker_id"]))] = str(m["host"])
    seen_ids, seen_members, out = set(), {}, []
    for r in raw:
        keys = set(r.keys())
        if keys != REPAIR_PATCH_CLUSTER_ROW_KEYS:
            raise RepairPatchClusterError(f"FRAME: a combined repair patch carries the keys {sorted(keys)}; it must carry "
                                          f"exactly {sorted(REPAIR_PATCH_CLUSTER_ROW_KEYS)}")
        cid, host = r.get("cluster_id"), r.get("host_face_id")
        if not isinstance(cid, str) or not cid.strip():
            raise RepairPatchClusterError(f"FRAME: a combined repair patch has no id ({cid!r})")
        if cid in seen_ids:
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} is listed twice")
        seen_ids.add(cid)
        if not isinstance(host, str) or host not in geom.roof_faces:
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: {host!r} is not a roof facet of this "
                                          f"measurement")
        if host in replaced:
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} is on {host}, which is fully replaced — a "
                                          f"replaced facet bills its whole area and no repair patch")
        sys_id = system_for_facet(host, confirmed_selection)
        if not declares_operation(sys_id, REPAIR_PATCH_OPERATION):
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} is on {host}, whose covering "
                                          f"{sys_id!r} has no repair patch to combine")
        mem = r.get("members")
        if not isinstance(mem, (list, tuple)) or any(not isinstance(x, Mapping) or set(x.keys()) != REPAIR_PATCH_MEMBER_KEYS
                                                    for x in mem):
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: members must be records "
                                          f"{sorted(REPAIR_PATCH_MEMBER_KEYS)}")
        mkeys = []
        for x in mem:
            src, mid = x.get("source"), x.get("marker_id")
            if src not in ("XML", "USER") or not isinstance(mid, str) or not mid:
                raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: member {dict(x)!r} is not an XML or "
                                              f"hand-placed marker")
            mkeys.append((src, mid))
        if len(mkeys) < 2:
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} covers {len(mkeys)} member(s); a "
                                          f"combined patch covers two or more")
        if len(set(mkeys)) != len(mkeys):
            raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} names a member twice")
        for k in mkeys:
            if k in seen_members:
                raise RepairPatchClusterError(f"FRAME: {k[1]} is a member of combined repair patches {seen_members[k]!r} "
                                              f"and {cid!r}; one cut-back is in one patch")
            seen_members[k] = cid
        for v in ("x", "y"):
            if not _finite(r.get(v)):
                raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: {v} = {r.get(v)!r} is not a number")
        for v in ("width", "height"):
            if not _finite_positive(r.get(v)):
                raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: {v} = {r.get(v)!r} must be a "
                                              f"finite, positive number of feet")
        if patch_members is None:
            out.append((dict(r), None, None))
            continue
        for k in mkeys:
            if k not in known:
                raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r}: {k[1]} is not a confirmed "
                                              f"appurtenance repair of this claim")
            if known[k] != host:
                raise RepairPatchClusterError(f"FRAME: combined repair patch {cid!r} is on {host}, but its member {k[1]} "
                                              f"is on {known[k]}; a combined patch never crosses facets")
        x, y, w, h = (float(r[v]) for v in ("x", "y", "width", "height"))
        box = (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)
        metas = [eligible.get(k) for k in mkeys]
        live_boxes = [mm["box"] for mm in metas if mm is not None]
        cap = _covering_box([_facet_local_box(geom, host)] + live_boxes)
        allowance = appurtenance_cutback_allowance_ft(sys_id)
        cap = (cap[0] - allowance, cap[1] - allowance, cap[2] + allowance, cap[3] + allowance)
        if box[0] < cap[0] - _COVER_TOL_FT or box[1] < cap[1] - _COVER_TOL_FT or box[2] > cap[2] + _COVER_TOL_FT \
                or box[3] > cap[3] + _COVER_TOL_FT:
            raise RepairPatchClusterError(
                f"FRAME: combined repair patch {cid!r} ({w:g} x {h:g} ft at {x:g}, {y:g}) reaches outside {host} — it must "
                f"lie within the facet (and its members' cut-backs) plus {allowance * 12:g} in on each side")
        problems = []
        for k, mm in zip(mkeys, metas):
            if mm is None:
                problems.append((k, "no longer bills a repair patch"))
                continue
            b = mm["box"]
            if not (box[0] <= b[0] + _COVER_TOL_FT and box[1] <= b[1] + _COVER_TOL_FT
                    and box[2] >= b[2] - _COVER_TOL_FT and box[3] >= b[3] - _COVER_TOL_FT):
                problems.append((k, "is no longer covered by the confirmed rectangle"))
        out.append((dict(r), {"keys": mkeys, "box": box, "host": host, "system": sys_id}, problems))
    return out


# =====================================================================================================================
# FRAME MB-01b R4a r2 — THE PHYSICAL BOUNDARY OF A CONFIRMED COMBINED PATCH (QA-R4a-O1; Director B0; Owner build
# authorization 2026-11-26).
#
# r1's D-5 cap compared the confirmed rectangle with the host facet's axis-aligned BOUNDING BOX grown by one cut-back
# allowance. On a triangular or concave facet that box is mostly roof-exterior space: a 13.07 x 22.09 ft rectangle
# (288.7 SF) on a 144.3 SF triangle passed, and the package billed twenty patches. The rule is now the facet's ACTUAL
# polygon (geom.engine_facet(host).facet — the same facet-frame polygon D-5's box and every member's cut-back are
# measured in) and the SAME allowance (geometry_core.appurtenance_cutback_allowance_ft — the package's declared 6 in):
#
#   A confirmed patch R may reach past the roof only where it must — to cover its members' own cut-backs C (the
#   smallest covering rectangle of their cut-back rectangles, which near an edge may itself overhang the facet, exactly
#   as a single item's patch does today) — and otherwise by at most one allowance a past the facet's physical edge.
#
# Computed exactly, with no raster: shrink R and C by a on every side (R' = R - a, B = C - a; a cut-back is its item's
# base grown by a, so B covers the members' bases); every part of R' outside B must lie on the facet polygon P. Each
# such part is an axis-aligned rectangle; its area outside P is found by clipping P to it (Sutherland-Hodgman; P may be
# concave, the clip window is convex). Pure geometry: nothing is resized, merged or billed here; a violation is a
# REPAIR_PATCH_BOUNDARY hold, by name, through the one export gate (workbench_seam.scope_export_gate).
# =====================================================================================================================
def _clip_polygon_to_box(poly, box):
    """Sutherland-Hodgman: `poly` (any simple polygon, [(x, y)]) clipped to the axis-aligned `box`. The result may carry
    zero-width bridges where a concave polygon leaves and re-enters the box; its (shoelace) AREA is exact."""
    out = [(float(p[0]), float(p[1])) for p in poly]
    for axis, bound, keep_ge in ((0, box[0], True), (0, box[2], False), (1, box[1], True), (1, box[3], False)):
        if not out:
            break
        inside = (lambda q, a=axis, b=bound, g=keep_ge: q[a] >= b if g else q[a] <= b)
        src, out = out, []
        for i, cur in enumerate(src):
            prev = src[i - 1]
            ci, pi = inside(cur), inside(prev)
            if ci != pi:
                t = (bound - prev[axis]) / (cur[axis] - prev[axis])
                out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
            if ci:
                out.append(cur)
    return out


def _shoelace(poly):
    n = len(poly)
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2.0 \
        if n >= 3 else 0.0


def _box_minus_box(outer, hole):
    """`outer` minus `hole`, as at most four disjoint axis-aligned boxes (empty ones dropped)."""
    if hole is None:
        parts = [outer]
    else:
        hx0, hx1 = max(outer[0], hole[0]), min(outer[2], hole[2])
        hy0, hy1 = max(outer[1], hole[1]), min(outer[3], hole[3])
        if hx0 >= hx1 or hy0 >= hy1:
            parts = [outer]
        else:
            parts = [(outer[0], outer[1], hx0, outer[3]), (hx1, outer[1], outer[2], outer[3]),
                     (hx0, outer[1], hx1, hy0), (hx0, hy1, hx1, outer[3])]
    return [b for b in parts if b[2] - b[0] > 0.0 and b[3] - b[1] > 0.0]


def repair_patch_boundary_check(geom, host_face_id, box, member_boxes, allowance_ft):
    """FRAME MB-01b R4a r2 — does the confirmed combined patch `box` (x0, y0, x1, y1, host facet frame) stay on the roof?
    Returns {"ok", "excess_SF", "off_facet_SF", "facet_SF", "confirmed_SF"}: `excess_SF` is the area of R' outside B and
    outside the facet (0 when the patch is physical; each part is first shrunk by _BOUNDARY_TOL_FT, so an overshoot under
    1/8 in never holds); `off_facet_SF` is the plain area of R off the facet polygon, for the estimator's message."""
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(str(host_face_id)).facet]
    a = float(allowance_ft)
    mx, my = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    core = (min(box[0] + a, mx), min(box[1] + a, my), max(box[2] - a, mx), max(box[3] - a, my))   # never inverted
    need = None
    if member_boxes:
        c = _covering_box(member_boxes)
        need = (c[0] + a, c[1] + a, c[2] - a, c[3] - a)
    excess = 0.0
    tol = _BOUNDARY_TOL_FT
    for part in _box_minus_box(core, need):
        part = (part[0] + tol, part[1] + tol, part[2] - tol, part[3] - tol)
        if part[2] <= part[0] or part[3] <= part[1]:
            continue
        excess += max(0.0, _box_area(part) - _shoelace(_clip_polygon_to_box(poly, part)))
    on = _shoelace(_clip_polygon_to_box(poly, box))
    return {"ok": excess <= 1e-9, "excess_SF": excess, "off_facet_SF": max(0.0, _box_area(box) - on),
            "facet_SF": _shoelace(poly), "confirmed_SF": _box_area(box)}


def _cross_facet_overlaps(geom, eligible):
    """[(m1, m2, overlap SF)] for eligible members on two DIFFERENT facets of ONE merged (coplanar) slope whose cut-backs
    overlap in that slope's own frame (Director ruling D-4). Adjacent NON-coplanar facets are not compared: each plane
    keeps its own patch (the v106.6d per-plane rule)."""
    hosts = sorted({str(m["host"]) for m in eligible.values()}, key=_id_sort_key)
    if len(hosts) < 2:
        return []
    out, done = [], set()
    for cand in emit_notch_candidates(geom):
        members_faces = {str(v) for v in cand.params.get("member_face_ids", ())}
        group = [m for m in eligible.values() if str(m["host"]) in members_faces]
        if len({str(m["host"]) for m in group}) < 2:
            continue
        # The merged plane's own frame from THE named rule-C reader (_notch_reframe_geometry — the ridge-anchored frame
        # the scope bills and the diagram draws), never a second copy of the anchor choice (one_anchor_rule A16).
        frame = _notch_reframe_geometry(geom, cand, None)[0]
        boxes = {}
        for m in group:
            app = _candidate_appurtenance_geometry_in_frame(geom, m["candidate"], frame)
            boxes[(m["source"], m["marker_id"])] = _rect_box(appurtenance_cutback_rect(dict(app), m["system"]))
        for a, b in __import__("itertools").combinations(sorted(group, key=_member_order_key), 2):
            if str(a["host"]) == str(b["host"]):
                continue
            key = tuple(sorted(((a["source"], a["marker_id"]), (b["source"], b["marker_id"]))))
            if key in done:
                continue
            ov = _box_intersection(boxes[(a["source"], a["marker_id"])], boxes[(b["source"], b["marker_id"])])
            if ov > _OVERLAP_MIN_SF:
                done.add(key)
                out.append((a, b, ov))
    return out


# =====================================================================================================================
# FRAME MB-01d K9 r1 — AN UNREPAIRED OPENING INSIDE A COMBINED PATCH (QA-A-F-01 / TD-07 / BLD-R4a-r2-F03; Owner ruling
# D-MBD-05, 2026-12-13: "Deduct the unrepaired opening from the membrane repair area."; Owner authorization D-MBD-06).
#
# The confirmed rectangle stays the GROSS physical patch (validated, drawn and cited as before). The membrane it bills is that
# rectangle LESS the actual covered area of every unrepaired opening on the SAME host: a ROOFPENETRATION child of the host
# facet, in the host's own facet-local frame (the same engine_facet(host).penetrations the R4b physical holds read), clipped
# exactly to the rectangle (Sutherland-Hodgman + shoelace, as repair_patch_boundary_check) — never its bounding box. Distinct
# openings sum; an exact duplicate representation counts once. Anything FRAME cannot measure or attribute is a named
# REPAIR_PATCH_OPENING pending (nothing billed for the combined patch, the export gate shut): an opening whose polygon is
# malformed, two openings overlapping each other, an opening over a repaired item's footprint, a selected repair inside the
# rectangle that is not one of its members, a hand-placed item not marked for repair inside it (FRAME cannot tell whether it is
# an opening), a child reference with no geometry, or no positive membrane left. No flashing, termination or other work is
# added or removed for an untouched opening: this changes only the membrane quantity the package bands.
# =====================================================================================================================
REPAIR_PATCH_OPENING = "REPAIR_PATCH_OPENING"
_OPENING_MIN_SF = 1e-9


def _host_opening_polygons(geom, host):
    """[(penetration id, polygon in the host's frame)] — the R4b physical-hold derivation (engine_facet(host).penetrations
    paired in order with the host's ROOFPENETRATION children)."""
    pens = list(geom.engine_facet(str(host)).penetrations)
    kids = [c for c in getattr(geom.faces[str(host)], "children", ()) or ()
            if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
    return [(str(kids[i]) if i < len(kids) else f"opening#{i + 1}", [(float(p[0]), float(p[1])) for p in pen])
            for i, pen in enumerate(pens)]


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_meet(a, b, c, d):
    """Do closed segments ab and cd share any point (a proper crossing, a touch or a collinear overlap)?"""
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return True

    def on(p, q, r):
        return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])
    return ((o1 == 0 and on(a, b, c)) or (o2 == 0 and on(a, b, d)) or (o3 == 0 and on(c, d, a))
            or (o4 == 0 and on(c, d, b)))


def _opening_polygon_problem(poly):
    """None for a simple polygon enclosing area; else what is wrong with it, in words."""
    import math
    if len(poly) < 3:
        return "has fewer than three corners"
    if any(not math.isfinite(v) for p in poly for v in p):
        return "has a corner that is not a number"
    n = len(poly)
    if any(poly[i] == poly[(i + 1) % n] for i in range(n)):
        return "repeats a corner"
    if _shoelace(poly) <= _OPENING_MIN_SF:
        return "encloses no area"
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _segments_meet(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n]):
                return "crosses itself"
    return None


def _is_convex(poly):
    n, sign = len(poly), 0
    for i in range(n):
        o = _orient(poly[i], poly[(i + 1) % n], poly[(i + 2) % n])
        if o != 0:
            s = 1 if o > 0 else -1
            if sign and s != sign:
                return False
            sign = s
    return True


def _clip_polygon_to_convex(poly, clip):
    """Sutherland-Hodgman: `poly` clipped to the CONVEX polygon `clip`; its shoelace area is exact (as _clip_polygon_to_box)."""
    ccw = sum(clip[i][0] * clip[(i + 1) % len(clip)][1] - clip[(i + 1) % len(clip)][0] * clip[i][1]
              for i in range(len(clip))) > 0
    out = [(float(p[0]), float(p[1])) for p in poly]
    for i in range(len(clip)):
        if not out:
            break
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inside = (lambda q, a=a, b=b: _orient(a, b, q) >= 0) if ccw else (lambda q, a=a, b=b: _orient(a, b, q) <= 0)
        src, out = out, []
        for k, cur in enumerate(src):
            prev = src[k - 1]
            ci, pi = inside(cur), inside(prev)
            if ci != pi:
                den = (cur[0] - prev[0]) * (b[1] - a[1]) - (cur[1] - prev[1]) * (b[0] - a[0])
                t = ((a[0] - prev[0]) * (b[1] - a[1]) - (a[1] - prev[1]) * (b[0] - a[0])) / den if den else 0.0
                out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
            if ci:
                out.append(cur)
    return out


def _item_footprint_box(cand):
    """An appurtenance candidate's own FOOTPRINT (not its cut-back) in its host frame: a rectangle, or a point box."""
    app = dict(cand.params.get("appurtenance_geometry") or {})
    cx, cy = float(app.get("cx")), float(app.get("cy"))
    w, h = app.get("w"), app.get("h")
    if w is None or h is None or str(app.get("kind")) == "point":
        return (cx, cy, cx, cy)
    return (cx - float(w) / 2.0, cy - float(h) / 2.0, cx + float(w) / 2.0, cy + float(h) / 2.0)


def _point_in_or_on_polygon(q, poly):
    """Is point q inside the simple polygon or on its boundary?"""
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if _orient(a, b, q) == 0 and min(a[0], b[0]) <= q[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= q[1] <= max(a[1], b[1]):
            return True
    c, j = False, n - 1
    for i in range(n):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > q[1]) != (yj > q[1]) and q[0] < (xj - xi) * (q[1] - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def _box_meets(box, fb):
    """Does footprint box `fb` (possibly a point) meet the rectangle `box` (positive area, or a point inside it)?"""
    if fb[0] == fb[2] and fb[1] == fb[3]:
        return box[0] <= fb[0] <= box[2] and box[1] <= fb[1] <= box[3]
    return _box_intersection(box, fb) > _OPENING_MIN_SF


def _same_boundary(p, q):
    """FRAME MB-01d K9 r1a: is `q` exactly the same closed boundary as `p` — the same unrounded vertex sequence, from any
    start vertex, in either winding? (Equal vertex SETS are not enough: two different polygons can share every vertex.)"""
    a = [(float(x), float(y)) for x, y in p]
    b = [(float(x), float(y)) for x, y in q]
    n = len(a)
    if n != len(b) or n == 0:
        return False
    for seq in (b, b[::-1]):
        for s in range(n):
            if all(a[i] == seq[(s + i) % n] for i in range(n)):
                return True
    return False


def _point_in_or_on_triangle(q, a, b, c):
    o1, o2, o3 = _orient(a, b, q), _orient(b, c, q), _orient(c, a, q)
    return (o1 >= 0 and o2 >= 0 and o3 >= 0) or (o1 <= 0 and o2 <= 0 and o3 <= 0)


def _triangulate_simple(poly):
    """FRAME MB-01d K9 r1a: ear-clipping triangulation of a SIMPLE polygon (already checked by _opening_polygon_problem).
    Collinear corners are dropped (they enclose nothing). Returns counter-clockwise triangles whose areas sum to the
    polygon's, or None when no proven ear exists (the caller then holds by name rather than guess)."""
    pts = [(float(x), float(y)) for x, y in poly]
    if sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) < 0:
        pts = pts[::-1]
    idx = list(range(len(pts)))
    tris = []
    while len(idx) > 3:
        found = False
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            o = _orient(a, b, c)
            if o == 0:
                del idx[k]
                found = True
                break
            if o < 0:
                continue
            if any(_point_in_or_on_triangle(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((a, b, c))
            del idx[k]
            found = True
            break
        if not found:
            return None
    if len(idx) == 3 and _orient(pts[idx[0]], pts[idx[1]], pts[idx[2]]) > 0:
        tris.append(tuple(pts[i] for i in idx))
    if abs(sum(_shoelace(t) for t in tris) - _shoelace(pts)) > 1e-9 * max(1.0, _shoelace(pts)):
        return None
    return tris


def _overlap_area_in_box(p, q, box):
    """FRAME MB-01d K9 r1a: exact area of (p ∩ q) inside the axis-aligned `box`, for two simple polygons (either may be
    concave): q is split into proven triangles and p, clipped to the box, is clipped to each (Sutherland-Hodgman against
    a convex window gives an exact area). None when q cannot be triangulated."""
    tq = _triangulate_simple(q)
    if tq is None:
        return None
    pb = _clip_polygon_to_box(p, box)
    if len(pb) < 3:
        return 0.0
    return float(sum(_shoelace(_clip_polygon_to_convex(pb, t)) for t in tq))


def repair_patch_opening_basis(geom, confirmed_selection, host, box, member_keys, eligible=None):
    """FRAME MB-01d K9 r1 — the unrepaired-opening deduction of one combined patch `box` (x0, y0, x1, y1, host frame) whose
    members are `member_keys` [(source, marker_id)]. Returns {"status": NONE | DEDUCT | HOLD, "gross_SF", "deduction_SF",
    "net_SF", "openings": [(id, covered SF)], "problems": [str]}. Pure geometry and selection facts; nothing is billed here.
    `eligible` (the R4a patch members) are left to the overlap graph, which already holds them by name."""
    import math
    host = str(host)
    gross = _box_area(box)
    members = {(str(s), str(m)) for s, m in member_keys}
    member_ids = {m for _s, m in members}
    problems, openings = [], []
    sel = confirmed_selection or {}
    # selected XML repairs on this host, and the members' own footprints
    selected_xml, foot = {}, []
    for item in sel.get("penetration_appurtenance_repairs", ()) or ():
        row = _as_mapping(item)
        pid = str(row.get("penetration_face_id"))
        rhost = str(row.get("host_face_id") or "")
        if not rhost:
            try:
                rhost = _host_face_for_penetration(geom, pid)
            except ValueError:
                continue
        if rhost != host:
            continue
        selected_xml[pid] = row
    for i, item in enumerate(sel.get("user_appurtenance_repairs", ()) or ()):
        row = _as_mapping(item)
        if str(row.get("host_facet_id")) != host:
            continue
        name = str(row.get("designator") or row.get("label") or f"user#{i}")
        try:
            fb = _item_footprint_box(_user_appurtenance_candidate_from_row(row, sel))
        except Exception:   # noqa: BLE001 — an item whose footprint cannot be read is held below if it could be inside
            fb = None
        if ("USER", name) in members:
            if fb is not None:
                foot.append((name, fb))
            continue
        if eligible is not None and ("USER", name) in eligible:
            continue
        if fb is None:
            pos = row.get("position") if isinstance(row.get("position"), Mapping) else {}
            try:
                px, py = float(pos["x"]), float(pos["y"])
                fb = (px, py, px, py)
            except (KeyError, TypeError, ValueError):
                problems.append(f"hand-placed item {name} has no readable position")
                continue
        if _box_meets(box, fb):
            if bool(row.get("repair_event", True)):
                problems.append(f"{name} is selected for repair inside the patch but is not one of its items")
            else:
                problems.append(f"hand-placed item {name} inside the patch is not marked for repair, so FRAME cannot tell "
                                f"whether it is an opening to leave out")
    face = geom.faces.get(host)
    for c in (getattr(face, "children", ()) or ()):
        if c not in geom.faces:
            problems.append(f"{host} lists opening {c} with no measured geometry")
    polys = _host_opening_polygons(geom, host)
    for pid, poly in polys:
        if pid in member_ids and ("XML", pid) in members:
            if poly:
                foot.append((pid, _rect_box(poly)))
    cands = []
    for pid, poly in polys:
        if ("XML", pid) in members:
            continue
        why = _opening_polygon_problem(poly)
        if why is not None:
            finite = bool(poly) and all(math.isfinite(v) for p in poly for v in p)
            pb = _rect_box(poly) if finite else None
            if pb is None or (pb[0] <= box[2] and pb[2] >= box[0] and pb[1] <= box[3] and pb[3] >= box[1]):
                problems.append(f"opening {pid} {why}")       # not locatable, or it may lie inside: never skipped silently
            continue
        covered = _shoelace(_clip_polygon_to_box(poly, box))
        if covered <= _OPENING_MIN_SF:
            continue
        if pid in selected_xml:
            problems.append(f"{pid} is selected for repair inside the patch but is not one of its items")
            continue
        hit = [n for n, fb in foot if (_point_in_or_on_polygon((fb[0], fb[1]), poly) if (fb[0] == fb[2] and fb[1] == fb[3])
                                       else _shoelace(_clip_polygon_to_box(poly, fb)) > _OPENING_MIN_SF)]
        if hit:
            problems.append(f"opening {pid} overlaps the footprint of repaired item {', '.join(hit)}")
            continue
        cands.append((pid, poly, covered))
    # FRAME MB-01d K9 r1a (F-K9-D01): overlapping representations. Only the SAME closed boundary (the same exact vertex
    # sequence, in any start position or winding) is a duplicate and counts once; a shared vertex SET is not the same
    # polygon. Distinct openings that overlap inside the patch are counted as their exact union (two at a time: area A +
    # area B - area of A∩B inside the patch); anything FRAME cannot measure that way holds by name. Order never matters.
    groups = []                                   # [[ids], poly, covered] — one per distinct boundary
    for pid, poly, covered in cands:
        for g in groups:
            if _same_boundary(poly, g[1]):
                g[0].append(pid)
                break
        else:
            groups.append([[pid], poly, covered])
    for g in groups:
        g[0].sort()
    groups.sort(key=lambda g: g[0][0])
    n_g = len(groups)
    inter = {}
    for i in range(n_g):
        for j in range(i + 1, n_g):
            if _box_intersection(_rect_box(groups[i][1]), _rect_box(groups[j][1])) <= _OPENING_MIN_SF:
                continue
            a = _overlap_area_in_box(groups[i][1], groups[j][1], box)
            if a is None or not math.isfinite(a) or a > _OPENING_MIN_SF:
                inter[(i, j)] = a
    comp = list(range(n_g))                       # connected components of the overlap graph (union-find)

    def _root(k):
        while comp[k] != k:
            comp[k] = comp[comp[k]]
            k = comp[k]
        return k
    for i, j in inter:
        comp[_root(i)] = _root(j)
    members_of = {}
    for k in range(n_g):
        members_of.setdefault(_root(k), []).append(k)
    kept = []                                     # (display id, covered SF)
    for ks in sorted(members_of.values(), key=lambda ks: groups[ks[0]][0][0]):
        names = [groups[k][0][0] for k in ks]
        if len(ks) == 1:
            kept.append((names[0], groups[ks[0]][2]))
            continue
        a = inter.get((ks[0], ks[1])) if len(ks) == 2 else None
        ca, cb = groups[ks[0]][2], groups[ks[1]][2] if len(ks) == 2 else 0.0
        union = ca + cb - a if a is not None else None
        if (len(ks) != 2 or union is None or not math.isfinite(union)
                or union < max(ca, cb) - 1e-9 or union > ca + cb + 1e-9):
            problems.append(f"openings {', '.join(names)} overlap each other in a way FRAME cannot measure, so their "
                            f"area cannot be counted once")
            continue
        kept.append(("+".join(names), union))
    deduction = float(sum(c for _p, c in kept))
    net = gross - deduction
    if kept and (not math.isfinite(net) or net <= _OPENING_MIN_SF):
        problems.append("the unrepaired openings leave no membrane to bill")
    openings = list(kept)
    status = "HOLD" if problems else ("DEDUCT" if openings else "NONE")
    return {"status": status, "gross_SF": gross, "deduction_SF": deduction, "net_SF": net, "openings": openings,
            "problems": problems}


def _repair_patch_step(geom, confirmed_selection, components, patch_members):
    """(components', pending, clusters) — the R4a step. See the banner above."""
    eligible = _eligible_patch_members(geom, confirmed_selection, components, patch_members)
    rows = validated_repair_patch_clusters(geom, confirmed_selection, eligible=eligible, components=components,
                                           patch_members=patch_members)
    if not eligible and not rows:
        return list(components), [], []
    pending: List[PendingConfirmation] = []
    cluster_out: List[Mapping[str, object]] = []
    disp = lambda k: str(k[1])
    billable = []       # (row, meta)
    reconfirm_keys = set()
    opening_basis = {}  # FRAME MB-01d K9 r1: cluster_id -> repair_patch_opening_basis of its confirmed rectangle
    for row, meta, problems in rows:
        # FRAME MB-01b R4a r3 (QA-R4a-r2-F1, Director B0; Owner build authorization 2026-11-26): a combined patch is ONE
        # repair only while its members' CURRENT cut-back rectangles (read from this call's eligible members — never the
        # page-2 signature, a stale position or the all-member covering box) form exactly ONE connected group of
        # positive-area overlaps (_OVERLAP_MIN_SF; touching edges are not an overlap; a chain A-B-C with A and C apart is
        # one group). A member moved apart and a larger rectangle re-confirmed is therefore held by name: nothing is
        # billed for the combined patch, the rectangle is not resized or removed, and the export gate stays shut.
        conn = [k for k in meta["keys"] if k in eligible and str(eligible[k]["host"]) == str(meta["host"])]
        if len(conn) >= 2:
            cboxes = [eligible[k]["box"] for k in conn]
            groups = _connected_components(len(conn), [(a, b) for a in range(len(conn)) for b in range(a + 1, len(conn))
                                                       if _box_intersection(cboxes[a], cboxes[b]) > _OVERLAP_MIN_SF])
            if len(groups) > 1:
                reconfirm_keys.update(meta["keys"])
                cov = _box_xywh(_covering_box(cboxes))
                apart = " | ".join(" + ".join(disp(conn[i]) for i in g) for g in groups)
                pending.append(PendingConfirmation(
                    kind=REPAIR_PATCH_RECONFIRM, host_face_id=meta["host"], members=tuple(disp(k) for k in meta["keys"]),
                    member_keys=tuple(meta["keys"]),
                    basis=(("confirmed_SF", round(float(row["width"]) * float(row["height"]), 4)),
                           ("union_SF", round(_box_union_area(cboxes), 4)), ("overlap_groups", len(groups))),
                    covering=tuple(float(v) for v in cov),
                    reason=(f"The combined repair patch {row['cluster_id']} on {meta['host']} "
                            f"({float(row['width']):.2f} x {float(row['height']):.2f} ft) no longer joins items whose "
                            f"cut-backs overlap: {apart} are apart, so they are not one repair and nothing is billed for "
                            f"the combined patch. Press Remove to bill each item's own patch, or move the items back so "
                            f"their cut-backs overlap and confirm the patch again."
                            + (" Also: " + "; ".join(f"{disp(k)} {why}" for k, why in problems) + "." if problems else "")),
                    member_boxes=tuple((disp(k),) + tuple(round(v, 6) for v in eligible[k]["box"]) for k in conn)))
                continue
        # FRAME MB-01b R4a r2 (QA-R4a-O1): the confirmed rectangle must stay on the host facet's PHYSICAL roof surface
        # (beyond what its members' own cut-backs need, at most one allowance past the edge). Never resized: held.
        live = [eligible[k]["box"] for k in meta["keys"] if k in eligible]
        bound = repair_patch_boundary_check(geom, meta["host"], meta["box"], live,
                                            appurtenance_cutback_allowance_ft(meta["system"]))
        if not bound["ok"]:
            reconfirm_keys.update(meta["keys"])
            cov = _box_xywh(_covering_box(live)) if live else (row["x"], row["y"], row["width"], row["height"])
            allow_in = appurtenance_cutback_allowance_ft(meta["system"]) * 12.0
            pending.append(PendingConfirmation(
                kind=REPAIR_PATCH_BOUNDARY, host_face_id=meta["host"], members=tuple(disp(k) for k in meta["keys"]),
                member_keys=tuple(meta["keys"]),
                basis=(("confirmed_SF", round(bound["confirmed_SF"], 4)), ("off_facet_SF", round(bound["off_facet_SF"], 4)),
                       ("facet_SF", round(bound["facet_SF"], 4)), ("union_SF", round(_box_union_area(live), 4)),
                       ("covering_SF", round(float(cov[2]) * float(cov[3]), 4))),
                covering=tuple(float(v) for v in cov),
                reason=(f"The combined repair patch {row['cluster_id']} on {meta['host']} "
                        f"({float(row['width']):.2f} x {float(row['height']):.2f} ft = {bound['confirmed_SF']:.2f} SF) "
                        f"reaches off the roof: {bound['off_facet_SF']:.2f} SF of it lies outside facet {meta['host']} "
                        f"({bound['facet_SF']:.2f} SF), more than its members' cut-backs need and more than "
                        f"{allow_in:g} in past the facet's edge. A patch cannot be laid off the roof, so nothing is billed "
                        f"for it. Press Adjust and make it smaller or move it onto the facet (the smallest rectangle "
                        f"covering the cut-backs is {float(cov[2]):.2f} x {float(cov[3]):.2f} ft), or, if the whole facet "
                        f"needs new membrane, mark {meta['host']} replaced instead."),
                member_boxes=tuple((disp(k),) + tuple(round(v, 6) for v in eligible[k]["box"])
                                   for k in meta["keys"] if k in eligible)))
            continue
        if problems:
            reconfirm_keys.update(meta["keys"])
            boxes = [eligible[k]["box"] for k in meta["keys"] if k in eligible]
            cov = _box_xywh(_covering_box(boxes)) if boxes else (row["x"], row["y"], row["width"], row["height"])
            pending.append(PendingConfirmation(
                kind=REPAIR_PATCH_RECONFIRM, host_face_id=meta["host"], members=tuple(disp(k) for k in meta["keys"]),
                member_keys=tuple(meta["keys"]),
                basis=(("confirmed_SF", round(float(row["width"]) * float(row["height"]), 4)),
                       ("union_SF", round(_box_union_area(boxes), 4))),
                covering=tuple(float(v) for v in cov),
                reason=(f"The combined repair patch {row['cluster_id']} on {meta['host']} must be confirmed again: "
                        + "; ".join(f"{disp(k)} {why}" for k, why in problems) + "."),
                member_boxes=tuple((disp(k),) + tuple(round(v, 6) for v in eligible[k]["box"])
                                   for k in meta["keys"] if k in eligible)))
        else:
            # FRAME MB-01d K9 r1: an unrepaired opening inside the confirmed rectangle is deducted (Owner D-MBD-05); one
            # FRAME cannot measure or attribute is held by name, and nothing is billed for the combined patch.
            ob = repair_patch_opening_basis(geom, confirmed_selection, meta["host"], meta["box"], meta["keys"], eligible)
            opening_basis[row["cluster_id"]] = ob
            if ob["status"] == "HOLD":
                reconfirm_keys.update(meta["keys"])
                pending.append(PendingConfirmation(
                    kind=REPAIR_PATCH_OPENING, host_face_id=meta["host"], members=tuple(disp(k) for k in meta["keys"]),
                    member_keys=tuple(meta["keys"]),
                    basis=(("confirmed_SF", round(ob["gross_SF"], 4)), ("opening_SF", round(ob["deduction_SF"], 4))),
                    covering=tuple(float(row[v]) for v in ("x", "y", "width", "height")),
                    reason=(f"The combined repair patch {row['cluster_id']} on {meta['host']} "
                            f"({float(row['width']):.2f} x {float(row['height']):.2f} ft = {ob['gross_SF']:.2f} SF) covers "
                            f"something FRAME cannot measure as membrane: " + "; ".join(ob["problems"]) + ". Nothing is "
                            f"billed for the combined patch. Press Adjust so the patch no longer covers it, or resolve the "
                            f"item on page 2."),
                    member_boxes=tuple((disp(k),) + tuple(round(v, 6) for v in eligible[k]["box"])
                                       for k in meta["keys"] if k in eligible)))
                continue
            billable.append((row, meta))
    # the overlap graph, per host: billable clusters are one node (their rectangle); every other eligible member is one
    clustered = {k for _r, meta in billable for k in meta["keys"]}
    by_host: Dict[str, List[Tuple[str, object]]] = {}
    for row, meta in billable:
        by_host.setdefault(meta["host"], []).append(("cluster", (row, meta)))
    for k, m in sorted(eligible.items(), key=lambda kv: _member_order_key(kv[1])):
        if k not in clustered:
            by_host.setdefault(str(m["host"]), []).append(("member", k))
    resolved_clusters = set()
    for host in sorted(by_host, key=_id_sort_key):
        nodes = by_host[host]
        boxes = [n[1][1]["box"] if n[0] == "cluster" else eligible[n[1]]["box"] for n in nodes]
        edges = [(i, j) for i in range(len(nodes)) for j in range(i + 1, len(nodes))
                 if _box_intersection(boxes[i], boxes[j]) > _OVERLAP_MIN_SF]
        for comp_nodes in _connected_components(len(nodes), edges):
            if len(comp_nodes) == 1:
                if nodes[comp_nodes[0]][0] == "cluster":
                    resolved_clusters.add(nodes[comp_nodes[0]][1][0]["cluster_id"])
                continue
            keys = []
            for i in comp_nodes:
                keys.extend(nodes[i][1][1]["keys"] if nodes[i][0] == "cluster" else [nodes[i][1]])
            keys = sorted(set(keys), key=lambda k: _member_order_key({"source": k[0], "marker_id": k[1]}))
            if set(keys) <= reconfirm_keys:
                continue
            mboxes = [eligible[k]["box"] for k in keys]
            pair = [(disp(keys[a]), disp(keys[b]), _box_intersection(mboxes[a], mboxes[b]))
                    for a in range(len(keys)) for b in range(a + 1, len(keys))
                    if _box_intersection(mboxes[a], mboxes[b]) > _OVERLAP_MIN_SF]
            cov = _covering_box(mboxes)
            union = _box_union_area(mboxes)
            total_ov = sum(p[2] for p in pair)
            _cat = eligible[keys[0]]["category"]
            _now = tuple(l.item for k in keys for l in components[int(eligible[k]["comp"])].scope_lines
                         if l.category_id == _cat)
            _cx, _cy, _cw, _ch = _box_xywh(cov)
            # FRAME MB-01d K9 r1: the preview is priced exactly as the confirmed patch would be — less any unrepaired opening
            # inside the covering rectangle, or nothing previewed when that opening cannot be measured (it would be held).
            _ob = repair_patch_opening_basis(geom, confirmed_selection, host, cov, keys, eligible)
            _kw, _xb, _xr = {}, [], ""
            if _ob["status"] == "DEDUCT":
                _kw = {"deduction_SF": _ob["deduction_SF"], "openings": [o for o, _a in _ob["openings"]]}
                _xb = [("opening_SF", round(_ob["deduction_SF"], 4)), ("net_SF", round(_cw * _ch - _ob["deduction_SF"], 4))]
                _xr = (f" One patch of the smallest covering rectangle would bill its {_cw * _ch:.2f} SF less "
                       f"{_ob['deduction_SF']:.2f} SF of unrepaired opening ({', '.join(o for o, _a in _ob['openings'])}).")
            elif _ob["status"] == "HOLD":
                _xb = [("opening_unresolved", 1.0)]
                _xr = (" One patch of the smallest covering rectangle could not be billed yet: "
                       + "; ".join(_ob["problems"]) + ".")
            _one = (tuple(l.item for l in require_operation(eligible[keys[0]]["system"], REPAIR_PATCH_OPERATION)(
                _cw * _ch, [disp(k) for k in keys], _cw, _ch, **_kw)) if _ob["status"] != "HOLD" else ())
            pending.append(PendingConfirmation(
                kind=REPAIR_PATCH_OVERLAP, host_face_id=host, members=tuple(disp(k) for k in keys),
                member_keys=tuple(keys),
                basis=tuple([(f"cutback_SF:{disp(k)}", round(_box_area(eligible[k]["box"]), 4)) for k in keys]
                            + [(f"overlap_SF:{a}&{b}", round(o, 4)) for a, b, o in pair]
                            + [("union_SF", round(union, 4)), ("covering_SF", round(_box_area(cov), 4))] + _xb),
                covering=tuple(float(v) for v in _box_xywh(cov)),
                reason=(f"The repair cut-backs of {' and '.join(disp(k) for k in keys)} on {host} overlap "
                        f"(by {total_ov:.2f} SF); separate patches would bill that area twice. Confirm one combined "
                        f"patch on page 2." + _xr),
                member_boxes=tuple((disp(k),) + tuple(round(v, 6) for v in eligible[k]["box"]) for k in keys),
                billed_now=_now, as_one=_one))
    for a, b, ov in _cross_facet_overlaps(geom, eligible):
        ka, kb = (a["source"], a["marker_id"]), (b["source"], b["marker_id"])
        pending.append(PendingConfirmation(
            kind=REPAIR_PATCH_CROSS_FACET, host_face_id=f"{a['host']}+{b['host']}",
            members=(disp(ka), disp(kb)), member_keys=(ka, kb),
            basis=(("overlap_SF", round(ov, 4)),), covering=(0.0, 0.0, 0.0, 0.0),
            reason=(f"The repair cut-backs of {disp(ka)} ({a['host']}) and {disp(kb)} ({b['host']}) overlap on one roof "
                    f"plane that the measurement splits into two facets. Combining a repair patch across facets is not "
                    f"supported yet, so this claim is held: move or remove one item, or wait for that support.")))
    # consolidation: ONLY a billable cluster that is alone in its overlap component, on a claim with no cross-facet hold
    # touching its members
    cross_keys = {k for p in pending if p.kind == REPAIR_PATCH_CROSS_FACET for k in p.member_keys}
    comps = list(components)
    for row, meta, problems in rows:
        keys = meta["keys"]
        boxes = [eligible[k]["box"] for k in keys if k in eligible]
        area = float(row["width"]) * float(row["height"])
        billed = (not problems and row["cluster_id"] in resolved_clusters and not (set(keys) & cross_keys))
        bands = []
        if billed:
            sys_id, cat = meta["system"], eligible[keys[0]]["category"]
            ordered = sorted((eligible[k] for k in keys), key=_member_order_key)
            for mm in ordered:
                c = comps[int(mm["comp"])]
                comps[int(mm["comp"])] = replace(c, scope_lines=tuple(l for l in c.scope_lines if l.category_id != cat))
            _ob = opening_basis.get(row["cluster_id"]) or {}
            _kw = ({"deduction_SF": _ob["deduction_SF"], "openings": [o for o, _a in _ob["openings"]]}
                   if _ob.get("status") == "DEDUCT" else {})       # FRAME MB-01d K9 r1: net of unrepaired openings
            new_lines = tuple(require_operation(sys_id, REPAIR_PATCH_OPERATION)(
                area, [str(mm["marker_id"]) for mm in ordered], float(row["width"]), float(row["height"]), **_kw))
            if any(l.category_id != cat for l in new_lines) or not new_lines:
                raise RepairPatchClusterError(f"FRAME: {sys_id!r}'s {REPAIR_PATCH_OPERATION} billed outside its own "
                                              f"repair-patch category")
            lead = int(ordered[0]["comp"])
            comps[lead] = replace(comps[lead], scope_lines=tuple(comps[lead].scope_lines) + new_lines)
            bands = [l.item for l in new_lines]
        cluster_out.append({
            "cluster_id": row["cluster_id"], "host_face_id": meta["host"],
            "members": [disp(k) for k in keys], "member_keys": [list(k) for k in keys],
            "x": float(row["x"]), "y": float(row["y"]), "width": float(row["width"]), "height": float(row["height"]),
            "area_SF": round(area, 4), "union_SF": round(_box_union_area(boxes), 4) if boxes else 0.0,
            "billed": bool(billed), "bands": bands,
            "member_boxes": [[disp(k)] + [round(v, 6) for v in eligible[k]["box"]] for k in keys if k in eligible]})
        # FRAME MB-01d K9 r1: only when an unrepaired opening meets the rectangle, so every other cluster row is unchanged.
        # area_SF stays the GROSS confirmed rectangle; net_SF is what the bands were applied to.
        _ob = opening_basis.get(row["cluster_id"]) or {}
        if _ob.get("status") in ("DEDUCT", "HOLD"):
            cluster_out[-1].update({
                "opening_deduction_SF": round(_ob["deduction_SF"], 4),
                "net_SF": round(_ob["net_SF"], 4) if _ob["status"] == "DEDUCT" else None,
                "openings": [[o, round(a, 4)] for o, a in _ob["openings"]],
                "opening_hold": _ob["status"] == "HOLD"})
    return comps, pending, cluster_out


# =====================================================================================================================
# FRAME MB-01b R4b r1 — ADD FIELD REPAIR (Owner field ruling MB-01 Q2; Owner build authorization 2026-11-26, Option 1;
# Director rulings D-R4b-1..7).
#
#   PACKAGE (declared operations): the Q2 layer footprints of one repair (`field_repair_layers`) and the material lines of a
#   confirmed, unheld repair unit (`field_repair_scope`). Core holds none of the 6 in numbers.
#   CORE (here): the rows and their validation, the host checks, the physical holds, the overlap graph between repairs, the
#   estimator's group decisions and their validation under CURRENT geometry (the R4a r2 / r3 lessons), replacement
#   suppression, the per-structure lines and an echo of every row received (so a repair can be shown to have fired).
#
# FAIL CLOSED, BY NAME. An impossible row RAISES FieldRepairError (nothing billed). A legitimate state the estimator must
# resolve is a PendingConfirmation (suitability not affirmed, an overlap without a decision, a stale decision). A condition
# no Owner rule covers yet is an UnsupportedOperation receipt (edge, valley, coplanar sibling, another covering, a
# penetration / opening / hand item, a full-depth repair meeting a cap-only repair). Either keeps every export route shut
# through the one gate (workbench_seam.scope_export_gate). A HELD repair bills NOTHING — no separate lines are kept as a
# silent Keep Separate. Nothing is merged, subtracted, resized or lapped automatically, and nothing here touches an R4a
# patch member, an R4a cluster, an appurtenance line, the field covering, an edge line or the affected area.
# =====================================================================================================================
FIELD_REPAIRS_KEY = "field_repairs"
FIELD_REPAIR_GROUPS_KEY = "field_repair_groups"
FIELD_REPAIR_ROW_KEYS = frozenset(("repair_id", "host_face_id", "repair_type", "x", "y", "width", "height",
                                   "suitability_confirmed"))
FIELD_REPAIR_GROUP_ROW_KEYS = frozenset(("group_id", "host_face_id", "members", "decision", "x", "y", "width", "height"))
FIELD_REPAIR_TYPES = ("FULL_DEPTH", "CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_CAP_ONLY_TYPES = ("CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_DECISIONS = ("CONTINUOUS", "COMBINE_CAP", "KEEP_SEPARATE")
FIELD_REPAIR_LAYERS_OPERATION = "field_repair_layers"
FIELD_REPAIR_SCOPE_OPERATION = "field_repair_scope"
# estimator decisions outstanding (PendingConfirmation kinds)
FIELD_REPAIR_SUITABILITY_UNCONFIRMED = "FIELD_REPAIR_SUITABILITY_UNCONFIRMED"
FIELD_REPAIR_NOT_SUITABLE = "FIELD_REPAIR_NOT_SUITABLE"
FIELD_REPAIR_BASE_OVERLAP = "FIELD_REPAIR_BASE_OVERLAP"
FIELD_REPAIR_CAP_OVERLAP = "FIELD_REPAIR_CAP_OVERLAP"
FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP = "FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP"
FIELD_REPAIR_RECONFIRM = "FIELD_REPAIR_RECONFIRM"
# conditions no Owner rule covers yet (UnsupportedOperation receipts, named in their event)
FIELD_REPAIR_AT_EDGE = "FIELD_REPAIR_AT_EDGE"
FIELD_REPAIR_VALLEY = "FIELD_REPAIR_VALLEY"
FIELD_REPAIR_CROSS_FACET = "FIELD_REPAIR_CROSS_FACET"
FIELD_REPAIR_SYSTEM = "FIELD_REPAIR_SYSTEM"
FIELD_REPAIR_PENETRATION_OVERLAP = "FIELD_REPAIR_PENETRATION_OVERLAP"
FIELD_REPAIR_OPENING_OVERLAP = "FIELD_REPAIR_OPENING_OVERLAP"
FIELD_REPAIR_MIXED_OVERLAP = "FIELD_REPAIR_MIXED_OVERLAP"
# statuses echoed per repair / group
FR_BILLED, FR_HELD, FR_INCLUDED = "BILLED", "HELD", "INCLUDED_IN_REPLACEMENT"
FR_MOOT = "MOOT"
FR_ACCEPTED = "ACCEPTED"     # a decision the engine applied (its repairs bill unless they are held for their own reasons)
# Owner Q2 valley rule 1: the MODBIT valley base sheet is 36 in wide, centred on the valley (18 in each side). A field
# repair any part of which comes within that band is valley work, never a field spot — held, never priced as field.
_FIELD_REPAIR_VALLEY_BAND_FT = 1.5
# FRAME MB-01b R4b r1a (F-R4b-MIXCAP-01): the unit type core hands the package for a Combine Cap Sheets group whose members
# are of DIFFERENT cap-only types (cap-sheet replacement + cap-sheet overlay); the unit then carries `member_types`.
FIELD_REPAIR_MIXED_CAP_UNIT = "MIXED_CAP_ONLY"
_FR_TOL_FT = 0.01           # the same 1/8 in typing tolerance as R4a r2's _BOUNDARY_TOL_FT
_FR_COPLANAR_EDGE_TYPES = ("HIDDEN",)   # the split line the measurement draws inside one plane (one merged slope)


class FieldRepairError(ValueError):
    """A field-repair or field-repair-group row that cannot be true of this claim (tampered, contradictory, impossible).
    Raised by name; nothing is billed. An EDIT that merely stales a decision is not this — it is a FIELD_REPAIR_RECONFIRM
    hold, so page 2 can show it and ask again."""


def _fr_box_xywh(x, y, w, h):
    return (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)


def _fr_contains(outer, inner):
    return (outer[0] <= inner[0] + _COVER_TOL_FT and outer[1] <= inner[1] + _COVER_TOL_FT
            and outer[2] >= inner[2] - _COVER_TOL_FT and outer[3] >= inner[3] - _COVER_TOL_FT)


def _fr_layer_boxes(layers):
    """[(role, box)] for every physical footprint of a repair or a unit (removal boxes first)."""
    out = [("removal", b) for b in layers.get("removals", ())]
    if layers.get("base") is not None:
        out.append(("base", layers["base"]))
    out.append(("cap", layers["cap"]))
    return out


def _fr_seg_hits_box(a, b, box):
    """Liang-Barsky: does segment a-b pass through the OPEN box?"""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-15:
            if q <= 0:
                return False
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 >= t1:
            return False
    return True


def _fr_seg_box_distance(a, b, box):
    if _fr_seg_hits_box(a, b, box):
        return 0.0
    import math

    def pt_box(p):
        dx = max(box[0] - p[0], 0.0, p[0] - box[2])
        dy = max(box[1] - p[1], 0.0, p[1] - box[3])
        return math.hypot(dx, dy)

    def pt_seg(p):
        vx, vy = b[0] - a[0], b[1] - a[1]
        L = vx * vx + vy * vy or 1e-30
        t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L))
        return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))
    corners = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
    return min([pt_box(a), pt_box(b)] + [pt_seg(c) for c in corners])


def _fr_validate_rows(geom, confirmed_selection):
    raw = (confirmed_selection or {}).get(FIELD_REPAIRS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)) or any(not isinstance(r, Mapping) for r in raw):
        raise FieldRepairError("FRAME: field_repairs must be a list of field-repair records")
    out, seen = [], set()
    for r in raw:
        keys = set(r.keys())
        if keys != FIELD_REPAIR_ROW_KEYS:
            raise FieldRepairError(f"FRAME: a field repair carries the keys {sorted(keys)}; it must carry exactly "
                                   f"{sorted(FIELD_REPAIR_ROW_KEYS)}")
        rid, host, rt = r.get("repair_id"), r.get("host_face_id"), r.get("repair_type")
        if not isinstance(rid, str) or not rid.strip():
            raise FieldRepairError(f"FRAME: a field repair has no id ({rid!r})")
        if rid in seen:
            raise FieldRepairError(f"FRAME: field repair {rid!r} is listed twice")
        seen.add(rid)
        if not isinstance(host, str) or host not in geom.roof_faces:
            raise FieldRepairError(f"FRAME: field repair {rid!r}: {host!r} is not a roof facet of this measurement")
        if rt not in FIELD_REPAIR_TYPES:
            raise FieldRepairError(f"FRAME: field repair {rid!r}: {rt!r} is not a field-repair type; known: "
                                   f"{list(FIELD_REPAIR_TYPES)}")
        for v in ("x", "y"):
            if not _finite(r.get(v)):
                raise FieldRepairError(f"FRAME: field repair {rid!r}: {v} = {r.get(v)!r} is not a number")
        for v in ("width", "height"):
            if not _finite_positive(r.get(v)):
                raise FieldRepairError(f"FRAME: field repair {rid!r}: {v} = {r.get(v)!r} must be a finite, positive "
                                       f"number of feet")
        s = r.get("suitability_confirmed")
        if rt == "FULL_DEPTH":
            if s is not None:
                raise FieldRepairError(f"FRAME: field repair {rid!r} is full depth; suitability_confirmed applies to a "
                                       f"cap-sheet replacement or overlay only and must be null here (got {s!r})")
        elif s not in (True, False, None):
            raise FieldRepairError(f"FRAME: field repair {rid!r}: suitability_confirmed must be true, false or null "
                                   f"(unknown); got {s!r}")
        out.append(dict(r))
    return out


def _fr_validate_groups(geom, confirmed_selection, rows):
    raw = (confirmed_selection or {}).get(FIELD_REPAIR_GROUPS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)) or any(not isinstance(r, Mapping) for r in raw):
        raise FieldRepairError("FRAME: field_repair_groups must be a list of field-repair decision records")
    by_id = {r["repair_id"]: r for r in rows}
    out, seen, member_of = [], set(), {}
    for g in raw:
        keys = set(g.keys())
        if keys != FIELD_REPAIR_GROUP_ROW_KEYS:
            raise FieldRepairError(f"FRAME: a field-repair decision carries the keys {sorted(keys)}; it must carry exactly "
                                   f"{sorted(FIELD_REPAIR_GROUP_ROW_KEYS)}")
        gid, host, dec, mem = g.get("group_id"), g.get("host_face_id"), g.get("decision"), g.get("members")
        if not isinstance(gid, str) or not gid.strip():
            raise FieldRepairError(f"FRAME: a field-repair decision has no id ({gid!r})")
        if gid in seen:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r} is listed twice")
        seen.add(gid)
        if dec not in FIELD_REPAIR_DECISIONS:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: {dec!r} is not one of "
                                   f"{list(FIELD_REPAIR_DECISIONS)}")
        if not isinstance(host, str) or host not in geom.roof_faces:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: {host!r} is not a roof facet")
        if not isinstance(mem, (list, tuple)) or len(mem) < 2 or any(not isinstance(m, str) or not m for m in mem):
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r} names {mem!r}; a decision covers two or more "
                                   f"field repairs by id")
        if len(set(mem)) != len(mem):
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r} names a repair twice")
        kinds = set()
        for m in mem:
            if m not in by_id:
                raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: {m} is not a confirmed field repair of "
                                       f"this claim")
            if by_id[m]["host_face_id"] != host:
                raise FieldRepairError(f"FRAME: field-repair decision {gid!r} is on {host}, but {m} is on "
                                       f"{by_id[m]['host_face_id']}; a decision never crosses facets")
            if m in member_of:
                raise FieldRepairError(f"FRAME: {m} is in field-repair decisions {member_of[m]!r} and {gid!r}; one repair "
                                       f"takes one decision")
            member_of[m] = gid
            kinds.add("FD" if by_id[m]["repair_type"] == "FULL_DEPTH" else "CAP")
        if dec == "CONTINUOUS" and kinds != {"FD"}:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: a continuous repair joins full-depth repairs "
                                   f"only")
        if dec == "COMBINE_CAP" and kinds != {"CAP"}:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: Combine Cap Sheets joins cap-sheet "
                                   f"replacements / overlays only")
        if dec == "KEEP_SEPARATE" and len(kinds) != 1:
            raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: Keep Separate cannot join a full-depth repair "
                                   f"with a cap-only repair (that overlap is held, FIELD_REPAIR_MIXED_OVERLAP)")
        rect = [g.get(v) for v in ("x", "y", "width", "height")]
        if dec == "KEEP_SEPARATE":
            if any(v is not None for v in rect):
                raise FieldRepairError(f"FRAME: field-repair decision {gid!r} (Keep Separate) carries a rectangle; it "
                                       f"must carry none (x, y, width, height null)")
        else:
            if not (_finite(rect[0]) and _finite(rect[1]) and _finite_positive(rect[2]) and _finite_positive(rect[3])):
                raise FieldRepairError(f"FRAME: field-repair decision {gid!r}: the confirmed rectangle {rect!r} must be "
                                       f"a finite position and a finite, positive width and height in feet")
        out.append(dict(g))
    return out


def _fr_echo_layers(layers):
    def b(x):
        return None if x is None else [round(v, 6) for v in x]
    return {"removals": [[rid, role, b(box)] for rid, role, box in layers.get("removal_rows", ())],
            "base": b(layers.get("base")), "cap": b(layers.get("cap"))}


def _fr_hand_items_on(confirmed_selection, host):
    """[(designator, box)] for EVERY hand-placed item on `host` (a repair event or not): its cut-back rectangle when it
    has one, else the point itself — a field repair meeting any of them is held (Q-R4b-1 default)."""
    out = []
    sys_id = None
    for i, row in enumerate(confirmed_selection.get("user_appurtenance_repairs", ()) or ()):
        row = _as_mapping(row)
        if str(row.get("host_facet_id")) != str(host):
            continue
        name = str(row.get("designator") or row.get("label") or f"user#{i}")
        pos = row.get("position") if isinstance(row.get("position"), Mapping) else {}
        try:
            px, py = float(pos["x"]), float(pos["y"])
        except (KeyError, TypeError, ValueError):
            continue
        box = (px, py, px, py)
        try:
            if sys_id is None:
                sys_id = system_for_facet(host, confirmed_selection)
            cand = _user_appurtenance_candidate_from_row(row, confirmed_selection)
            box = _rect_box(appurtenance_cutback_rect(dict(cand.params["appurtenance_geometry"]), sys_id))
        except Exception:   # an item with no footprint (a top-only chimney) is held by its own point
            pass
        out.append((name, box))
    return out


def _fr_touches(box, target):
    """Positive-area intersection, or a degenerate (point) target strictly inside the box."""
    if target[2] - target[0] <= 0 or target[3] - target[1] <= 0:
        return box[0] < target[0] < box[2] and box[1] < target[1] < box[3]
    return _box_intersection(box, target) > _OVERLAP_MIN_SF


def _fr_physical_holds(geom, host, layers, ctx):
    """[(hold, detail)] for one repair or unit's footprints on its host (see the hold constants)."""
    holds = []
    ef = ctx["facet"][host]
    poly = [(float(p[0]), float(p[1])) for p in ef.facet]
    edges = [((float(e[0][0]), float(e[0][1])), (float(e[1][0]), float(e[1][1])), str(e[2])) for e in ef.edges]
    crossed, off = set(), False
    for _role, box in _fr_layer_boxes(layers):
        core = (box[0] + _FR_TOL_FT, box[1] + _FR_TOL_FT, box[2] - _FR_TOL_FT, box[3] - _FR_TOL_FT)
        if core[2] > core[0] and core[3] > core[1]:
            if _box_area(core) - _shoelace(_clip_polygon_to_box(poly, core)) > 1e-9:
                off = True
                crossed |= {t for a, b, t in edges if _fr_seg_hits_box(a, b, core)}
    if off:
        cop = (crossed & set(_FR_COPLANAR_EDGE_TYPES)) if host in ctx["coplanar"] else set()
        if cop:
            holds.append((FIELD_REPAIR_CROSS_FACET, f"it reaches across the {'/'.join(sorted(cop))} line into "
                                                    f"{', '.join(sorted(ctx['coplanar'][host], key=_id_sort_key))}, "
                                                    f"another facet of the same roof plane"))
        rest = sorted(crossed - cop - {"VALLEY"})
        if rest:
            holds.append((FIELD_REPAIR_AT_EDGE, f"it reaches past the facet's {', '.join(rest)} edge"
                                                + ("s" if len(rest) > 1 else "")))
        elif not cop and "VALLEY" not in crossed:
            holds.append((FIELD_REPAIR_AT_EDGE, "part of it lies outside the facet"))
    if any(_fr_seg_box_distance(a, b, box) < _FIELD_REPAIR_VALLEY_BAND_FT - 1e-9
           for a, b, t in edges if t == "VALLEY" for _r, box in _fr_layer_boxes(layers)):
        holds.append((FIELD_REPAIR_VALLEY, f"it comes within {_FIELD_REPAIR_VALLEY_BAND_FT * 12:g} in of a valley "
                                           f"(the valley base-sheet band), so it is valley work, not a field repair"))
    hits = []
    for pid, pen in ctx["openings"][host]:
        for _r, box in _fr_layer_boxes(layers):
            if _shoelace(_clip_polygon_to_box(pen, box)) > _OVERLAP_MIN_SF:
                hits.append(pid)
                break
    if hits:
        holds.append((FIELD_REPAIR_OPENING_OVERLAP, f"it covers part of the roof opening {', '.join(hits)}"))
    meet = []
    for name, target in ctx["penetrations"][host]:
        if any(_fr_touches(box, target) for _r, box in _fr_layer_boxes(layers)) and name not in meet:
            meet.append(name)
    if meet:
        holds.append((FIELD_REPAIR_PENETRATION_OVERLAP, f"it meets the penetration repair work of {', '.join(meet)}"))
    return holds


_FR_HOLD_WORDS = {
    FIELD_REPAIR_AT_EDGE: "a field repair at a roof edge (the edge assembly is separate work, not yet supported)",
    FIELD_REPAIR_VALLEY: "a field repair at a valley (valley repair is separate work, not yet supported)",
    FIELD_REPAIR_CROSS_FACET: "a field repair crossing into another facet of the same plane (not yet supported)",
    FIELD_REPAIR_SYSTEM: "a field repair on a covering that offers no field repair",
    FIELD_REPAIR_PENETRATION_OVERLAP: ("a field repair meeting penetration repair work or a hand-placed item (combining "
                                       "them has no Owner rule yet)"),
    FIELD_REPAIR_OPENING_OVERLAP: "a field repair over a roof opening (no Owner rule yet)",
    FIELD_REPAIR_MIXED_OVERLAP: ("a full-depth repair overlapping a cap-sheet replacement or overlay (no Owner rule "
                                 "yet)"),
}


def _field_repair_step(geom, confirmed_selection, patch_eligible, patch_clusters):
    """(lines [(structure_id, ScopeLine)], pending, unsupported, repair_echo, group_echo) — the R4b step (see the banner).
    Runs only when the selection carries field_repairs / field_repair_groups; otherwise returns empty and the claim is
    byte-identical to R4a r3."""
    cs = confirmed_selection or {}
    if not cs.get(FIELD_REPAIRS_KEY) and not cs.get(FIELD_REPAIR_GROUPS_KEY):
        return [], [], [], (), ()
    rows = _fr_validate_rows(geom, cs)
    groups = _fr_validate_groups(geom, cs, rows)
    replaced = replaced_face_ids(cs)
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    lines: List[Tuple[str, ScopeLine]] = []
    # ---- per repair: host, covering, layers --------------------------------------------------------------------------
    recs: Dict[str, Dict[str, object]] = {}
    for r in sorted(rows, key=lambda r: (_id_sort_key(r["host_face_id"]), _id_sort_key(r["repair_id"]))):
        host = r["host_face_id"]
        rec = {"row": r, "host": host, "type": r["repair_type"], "holds": [], "pending": [], "overlap": set(),
               "group": None,
               "damage": _fr_box_xywh(float(r["x"]), float(r["y"]), float(r["width"]), float(r["height"])),
               "system": None, "layers": None, "status": FR_HELD, "lines": []}
        recs[r["repair_id"]] = rec
        try:
            sys_id = system_for_facet(host, cs)
        except Exception as exc:   # an undeclared / ambiguous covering is held, never guessed
            sys_id = None
            rec["system_error"] = str(exc)
        rec["system"] = sys_id
        if sys_id is not None and declares_operation(sys_id, FIELD_REPAIR_LAYERS_OPERATION):
            lay = require_operation(sys_id, FIELD_REPAIR_LAYERS_OPERATION)(r["repair_type"], rec["damage"])
            rem = lay.get("removal")
            rec["layers"] = {"removals": [rem[1]] if rem else [],
                             "removal_rows": [(r["repair_id"], rem[0], rem[1])] if rem else [],
                             "base": lay.get("base"), "cap": lay["cap"]}
        if host in replaced:
            rec["status"] = FR_INCLUDED
            continue
        if rec["layers"] is None:
            rec["holds"].append((FIELD_REPAIR_SYSTEM, f"the covering of {host} ({sys_id or 'undeclared'}) offers no field "
                                                      f"repair"))
    live = {k: v for k, v in recs.items() if v["status"] != FR_INCLUDED and v["layers"] is not None}
    # ---- the context the physical holds read: facets, coplanar siblings, openings, penetration work --------------------
    hosts = sorted({v["host"] for v in recs.values()}, key=_id_sort_key)
    ctx = {"facet": {h: geom.engine_facet(h) for h in hosts}, "coplanar": {}, "openings": {}, "penetrations": {}}
    if any(v["host"] in hosts for v in live.values()):
        for cand in emit_notch_candidates(geom):
            members = [str(m) for m in cand.params.get("member_face_ids", ())]
            for h in members:
                if h in hosts and len(members) > 1:
                    ctx["coplanar"].setdefault(h, set()).update(m for m in members if m != h)
    for h in hosts:
        pens = list(ctx["facet"][h].penetrations)
        kids = [c for c in getattr(geom.faces[h], "children", ()) or ()
                if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
        ctx["openings"][h] = [(str(kids[i]) if i < len(kids) else f"opening#{i + 1}",
                               [(float(p[0]), float(p[1])) for p in pen]) for i, pen in enumerate(pens)]
        work = [(str(m["marker_id"]), m["box"]) for m in (patch_eligible or {}).values() if str(m["host"]) == h]
        work += [(f"combined patch {c['cluster_id']}", _fr_box_xywh(float(c["x"]), float(c["y"]), float(c["width"]),
                                                                     float(c["height"])))
                 for c in (patch_clusters or ()) if str(c.get("host_face_id")) == h]
        work += [(n, b) for n, b in _fr_hand_items_on(cs, h) if n not in {w[0] for w in work}]
        ctx["penetrations"][h] = work
    # ---- per repair: suitability (Owner Q2 / D-R4b-7) and physical holds ------------------------------------------------
    for rid, rec in live.items():
        r = rec["row"]
        if rec["type"] in FIELD_REPAIR_CAP_ONLY_TYPES:
            s = r["suitability_confirmed"]
            what = ("the existing base sheet is sound and will be retained" if rec["type"] == "CAP_REPLACEMENT" else
                    "the existing membrane is otherwise sound and this overlay is suitable for the actual assembly")
            if s is False:
                rec["pending"].append((FIELD_REPAIR_NOT_SUITABLE,
                                       f"the estimator recorded that {what} is NOT the case, so this "
                                       f"{rec['type'].lower().replace('_', ' ')} cannot be billed; choose another repair "
                                       f"type (for example full depth) or remove it"))
            elif s is not True:
                rec["pending"].append((FIELD_REPAIR_SUITABILITY_UNCONFIRMED,
                                       f"the estimator has not confirmed that {what}; nothing is billed until that is "
                                       f"affirmed on page 2"))
        rec["holds"].extend(_fr_physical_holds(geom, rec["host"], rec["layers"], ctx))
    # ---- overlaps between repairs, per host (positive area only; touching is not an overlap) ---------------------------
    used_groups, group_status, group_holds, group_units = set(), {}, {}, {}
    comp_pending = []   # (kind, host, members, covering box, detail) — ONE per overlapping group of repairs
    gby = {g["group_id"]: g for g in groups}
    member_group = {m: g["group_id"] for g in groups for m in g["members"]}

    def comps(ids, role_of):
        ids = sorted(ids, key=_id_sort_key)
        bx = [role_of(i) for i in ids]
        ed = [(a, b) for a in range(len(ids)) for b in range(a + 1, len(ids))
              if _box_intersection(bx[a], bx[b]) > _OVERLAP_MIN_SF]
        return [[ids[i] for i in c] for c in _connected_components(len(ids), ed)]

    def group_for(members, decisions):
        gids = {member_group.get(m) for m in members}
        if len(gids) == 1 and None not in gids:
            g = gby[next(iter(gids))]
            if g["decision"] in decisions and set(g["members"]) == set(members):
                return g
        return None

    for host in hosts:
        fd = [k for k, v in live.items() if v["host"] == host and v["type"] == "FULL_DEPTH"]
        cap = [k for k, v in live.items() if v["host"] == host and v["type"] in FIELD_REPAIR_CAP_ONLY_TYPES]
        # mixed: any layer of a full-depth repair meeting any layer of a cap-only repair
        for a in fd:
            for b in cap:
                if any(_box_intersection(x, y) > _OVERLAP_MIN_SF for _r1, x in _fr_layer_boxes(live[a]["layers"])
                       for _r2, y in _fr_layer_boxes(live[b]["layers"])):
                    for k, o in ((a, b), (b, a)):
                        _ow = live[o]["type"].lower().replace("_", " ")
                        live[k]["holds"].append((FIELD_REPAIR_MIXED_OVERLAP, f"it overlaps {o} ({_ow})"))
        # full depth: base components -> continuous repairs
        units = []   # (members, layers, kind, group)
        for c in comps(fd, lambda i: live[i]["layers"]["base"]):
            if len(c) == 1:
                units.append((c, live[c[0]]["layers"], "SINGLE", None))
                continue
            g = group_for(c, ("CONTINUOUS",))
            if g is None:
                cov = _covering_box([live[i]["damage"] for i in c])
                for i in c:
                    live[i]["overlap"].add(FIELD_REPAIR_BASE_OVERLAP)
                comp_pending.append((FIELD_REPAIR_BASE_OVERLAP, host, c, cov, (
                    f"the new base sheets of {' and '.join(c)} overlap; confirm one continuous repair — its removal "
                    f"rectangle, from which the base and cap are derived (the smallest rectangle covering the damage is "
                    f"{cov[2] - cov[0]:.2f} x {cov[3] - cov[1]:.2f} ft). Nothing is billed until then.")))
                continue
            used_groups.add(g["group_id"])
            rect = _fr_box_xywh(float(g["x"]), float(g["y"]), float(g["width"]), float(g["height"]))
            miss = [i for i in c if not _fr_contains(rect, live[i]["damage"])]
            if miss:
                group_holds.setdefault(g["group_id"], []).append((FIELD_REPAIR_RECONFIRM, (
                    f"the confirmed continuous removal rectangle no longer covers the damage of {', '.join(miss)}; "
                    f"adjust it and confirm again")))
                units.append((c, None, "CONTINUOUS", g))
                continue
            sys_id = live[c[0]]["system"]
            lay = require_operation(sys_id, FIELD_REPAIR_LAYERS_OPERATION)("FULL_DEPTH", rect)
            units.append((c, {"removals": [lay["removal"][1]], "removal_rows": [("+".join(c), lay["removal"][0],
                                                                                  lay["removal"][1])],
                              "base": lay["base"], "cap": lay["cap"]}, "CONTINUOUS", g))
        # full depth: caps of separate units that overlap (bases apart) -> explicit Keep Separate only
        uidx = list(range(len(units)))
        capped = [u for u in uidx if units[u][1] is not None]
        ed = [(a, b) for ai, a in enumerate(capped) for b in capped[ai + 1:]
              if _box_intersection(units[a][1]["cap"], units[b][1]["cap"]) > _OVERLAP_MIN_SF]
        ks_with = {}
        for cc in _connected_components(len(capped), [(capped.index(a), capped.index(b)) for a, b in ed]):
            if len(cc) < 2:
                continue
            members = sorted({m for i in cc for m in units[capped[i]][0]}, key=_id_sort_key)
            g = group_for(members, ("KEEP_SEPARATE",))
            if g is None:
                for m in members:
                    live[m]["overlap"].add(FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP)
                cov = _covering_box([units[capped[i]][1]["cap"] for i in cc])
                comp_pending.append((FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP, host, members, cov, (
                    f"the new cap sheets of {' and '.join(members)} overlap while their bases do not; their removals and "
                    f"bases stay separate, and the estimator must explicitly confirm Keep Separate (each cap billed in "
                    f"full, nothing subtracted, no lap assumed). Nothing is billed until then.")))
            else:
                used_groups.add(g["group_id"])
                for m in members:
                    ks_with[m] = [x for x in members if x != m]
        # cap-only: cap components -> Combine Cap Sheets / Keep Separate
        for c in comps(cap, lambda i: live[i]["layers"]["cap"]):
            if len(c) == 1:
                units.append((c, live[c[0]]["layers"], "SINGLE", None))
                continue
            g = group_for(c, ("COMBINE_CAP", "KEEP_SEPARATE"))
            if g is None:
                for i in c:
                    live[i]["overlap"].add(FIELD_REPAIR_CAP_OVERLAP)
                cov = _covering_box([live[i]["layers"]["cap"] for i in c])
                comp_pending.append((FIELD_REPAIR_CAP_OVERLAP, host, c, cov, (
                    f"the new cap sheets of {' and '.join(c)} overlap; choose Combine Cap Sheets (one confirmed cap "
                    f"rectangle; each repair's removal stays its own) or Keep Separate (each cap billed in full, nothing "
                    f"subtracted). Nothing is billed until then.")))
                continue
            used_groups.add(g["group_id"])
            if g["decision"] == "KEEP_SEPARATE":
                for i in c:
                    ks_with[i] = [x for x in c if x != i]
                    units.append(([i], live[i]["layers"], "SINGLE", None))
                continue
            rect = _fr_box_xywh(float(g["x"]), float(g["y"]), float(g["width"]), float(g["height"]))
            miss = [i for i in c if not _fr_contains(rect, live[i]["layers"]["cap"])]
            if miss:
                group_holds.setdefault(g["group_id"], []).append((FIELD_REPAIR_RECONFIRM, (
                    f"the confirmed combined cap rectangle no longer covers the cap of {', '.join(miss)}; adjust it and "
                    f"confirm again")))
                units.append((c, None, "COMBINE_CAP", g))
                continue
            rows_ = [rr for i in c for rr in live[i]["layers"]["removal_rows"]]
            units.append((c, {"removals": [x[2] for x in rows_], "removal_rows": rows_, "base": None, "cap": rect},
                          "COMBINE_CAP", g))
        # every unit: physical holds of a GROUP's own (derived / confirmed) footprints, then lines
        for members, lay, kind, g in units:
            if g is not None:
                for m in members:
                    live[m]["group"] = g["group_id"]
                if lay is not None:
                    gh = _fr_physical_holds(geom, host, lay, ctx)
                    if gh:
                        group_holds.setdefault(g["group_id"], []).extend(gh)
                group_units[g["group_id"]] = (members, lay, kind)
            blocked = (lay is None or (g is not None and group_holds.get(g["group_id"]))
                       or any(live[m]["holds"] or live[m]["pending"] or live[m]["overlap"] for m in members))
            if blocked:
                continue
            # FRAME MB-01b R4b r1a (F-R4b-MIXCAP-01): a unit's repair type is the type ALL its members share; a Combine Cap
            # Sheets group of a cap-sheet replacement and a cap-sheet overlay has no single type, so it goes to the package
            # as a MIXED cap unit carrying each member's own type (never the first member's type for all of them).
            mtypes = sorted({live[m]["type"] for m in members})
            mixed = kind == "COMBINE_CAP" and len(mtypes) > 1
            t = FIELD_REPAIR_MIXED_CAP_UNIT if mixed else mtypes[0]
            unit = {"label": " + ".join(members) + (" (continuous)" if kind == "CONTINUOUS" else
                                                     " (combined cap)" if kind == "COMBINE_CAP" else ""),
                    "repair_type": t, "kind": kind,
                    "removals": [(rid_, role, round(b[2] - b[0], 6), round(b[3] - b[1], 6))
                                 for rid_, role, b in lay["removal_rows"]],
                    "base": None if lay["base"] is None else (round(lay["base"][2] - lay["base"][0], 6),
                                                              round(lay["base"][3] - lay["base"][1], 6)),
                    "cap": (round(lay["cap"][2] - lay["cap"][0], 6), round(lay["cap"][3] - lay["cap"][1], 6)),
                    "keep_separate_with": sorted({x for m in members for x in ks_with.get(m, ())} - set(members),
                                                 key=_id_sort_key)}
            if mixed:
                unit["member_types"] = [(m, live[m]["type"]) for m in members]
            new = list(require_operation(live[members[0]]["system"], FIELD_REPAIR_SCOPE_OPERATION)([unit]))
            sid = _structure_of_face(geom, host)
            lines.extend((sid, l) for l in new)
            for m in members:
                live[m]["status"] = FR_BILLED
                live[m]["lines"] = [l.item for l in new]
    # ---- decisions that match nothing current: moot Keep Separate, otherwise reconfirm ---------------------------------
    for g in groups:
        gid = g["group_id"]
        if gid in used_groups:
            group_status[gid] = FR_HELD if group_holds.get(gid) else FR_ACCEPTED
            continue
        mem = [m for m in g["members"]]
        if any(recs[m]["status"] == FR_INCLUDED for m in mem):
            group_status[gid] = FR_INCLUDED
            continue
        boxes = [recs[m]["layers"]["cap"] for m in mem if recs[m]["layers"] is not None]
        still = len(boxes) == len(mem) and any(_box_intersection(boxes[a], boxes[b]) > _OVERLAP_MIN_SF
                                              for a in range(len(boxes)) for b in range(a + 1, len(boxes)))
        if g["decision"] == "KEEP_SEPARATE" and not still:
            group_status[gid] = FR_MOOT      # the overlap is gone: nothing to decide, nothing billed for the decision
            continue
        group_status[gid] = FR_HELD
        group_holds.setdefault(gid, []).append((FIELD_REPAIR_RECONFIRM, (
            f"this {g['decision'].lower().replace('_', ' ')} decision no longer matches the repairs whose layers overlap "
            f"now ({', '.join(mem)} changed or moved); remove it and decide again")))
    # ---- holds -> receipts / pending, per repair and per decision ------------------------------------------------------
    for rid, rec in sorted(recs.items(), key=lambda kv: (_id_sort_key(kv[1]["host"]), _id_sort_key(kv[0]))):
        des = str(getattr(geom.faces.get(rec["host"]), "designator", "") or rec["host"])
        for hold, detail in rec["holds"]:
            unsupported.append(UnsupportedOperation(
                face_id=rec["host"], designator=des, component_type="field_repair",
                event=f"FIELD REPAIR {rid}: {hold}", system_id=str(rec["system"] or "(undeclared)"),
                kind="PACKAGE_REFUSED",
                reason=(f"Field repair {rid} on {rec['host']} is held: {detail}. This is {_FR_HOLD_WORDS[hold]}, so "
                        f"nothing is billed for it and no report can be exported. Move, resize or remove the repair, or "
                        f"mark the facet replaced if the whole facet needs new membrane.")))
        for kind, detail in dict.fromkeys(rec["pending"]):
            d = rec["damage"]
            pending.append(PendingConfirmation(
                kind=kind, host_face_id=rec["host"], members=(rid,), member_keys=(("FIELD", rid),),
                basis=(("damage_SF", round(_box_area(d), 4)),), covering=tuple(float(v) for v in _box_xywh(d)),
                reason=f"Field repair {rid} on {rec['host']}: {detail}",
                member_boxes=((rid,) + tuple(round(v, 6) for v in d),)))
    for kind, host_, mem, cov, detail in comp_pending:
        pending.append(PendingConfirmation(
            kind=kind, host_face_id=host_, members=tuple(mem), member_keys=tuple(("FIELD", m) for m in mem),
            basis=tuple((f"damage_SF:{m}", round(_box_area(recs[m]["damage"]), 4)) for m in mem),
            covering=tuple(float(v) for v in _box_xywh(cov)),
            reason=f"Field repairs on {host_}: {detail}",
            member_boxes=tuple((m,) + tuple(round(v, 6) for v in recs[m]["damage"]) for m in mem)))
    for gid, hl in group_holds.items():
        g = gby[gid]
        for hold, detail in dict.fromkeys(hl):
            if hold == FIELD_REPAIR_RECONFIRM:
                mem = list(g["members"])
                boxes = [recs[m]["damage"] for m in mem]
                cov = _covering_box(boxes)
                pending.append(PendingConfirmation(
                    kind=FIELD_REPAIR_RECONFIRM, host_face_id=g["host_face_id"], members=tuple(mem),
                    member_keys=tuple(("FIELD", m) for m in mem),
                    basis=(("decision_rectangle_SF", round(float(g["width"] or 0) * float(g["height"] or 0), 4)),),
                    covering=tuple(float(v) for v in _box_xywh(cov)),
                    reason=f"Field-repair decision {gid} ({g['decision'].lower().replace('_', ' ')}) on "
                           f"{g['host_face_id']}: {detail}. Nothing is billed for it.",
                    member_boxes=tuple((m,) + tuple(round(v, 6) for v in recs[m]["damage"]) for m in mem)))
            else:
                des = str(getattr(geom.faces.get(g["host_face_id"]), "designator", "") or g["host_face_id"])
                unsupported.append(UnsupportedOperation(
                    face_id=g["host_face_id"], designator=des, component_type="field_repair",
                    event=f"FIELD REPAIR {gid}: {hold}", system_id=str(recs[g["members"][0]]["system"]),
                    kind="PACKAGE_REFUSED",
                    reason=(f"Field-repair decision {gid} ({' + '.join(g['members'])}) on {g['host_face_id']} is held: "
                            f"{detail}. This is {_FR_HOLD_WORDS[hold]}, so nothing is billed for it.")))
    # ---- echo ----------------------------------------------------------------------------------------------------------
    echo = []
    for rid, rec in sorted(recs.items(), key=lambda kv: (_id_sort_key(kv[1]["host"]), _id_sort_key(kv[0]))):
        lay = rec["layers"]
        d = rec["damage"]
        echo.append({
            "repair_id": rid, "host_face_id": rec["host"], "repair_type": rec["type"],
            "x": float(rec["row"]["x"]), "y": float(rec["row"]["y"]), "width": float(rec["row"]["width"]),
            "height": float(rec["row"]["height"]), "suitability_confirmed": rec["row"]["suitability_confirmed"],
            "status": rec["status"], "group_id": rec["group"],
            "holds": sorted({h for h, _d in rec["holds"]} | {k for k, _d in rec["pending"]} | set(rec["overlap"])),
            "damage_SF": round(_box_area(d), 4),
            "removal": (None if not lay or not lay["removal_rows"] else lay["removal_rows"][0][1]),
            "removal_SF": round(sum(_box_area(b) for b in (lay["removals"] if lay else ())), 4),
            "base_SF": round(_box_area(lay["base"]), 4) if lay and lay["base"] is not None else 0.0,
            "cap_SF": round(_box_area(lay["cap"]), 4) if lay else 0.0,
            "layers": _fr_echo_layers(lay) if lay else None,
            "lines": list(rec["lines"])})
    gecho = []
    for g in groups:
        gid = g["group_id"]
        members, lay, kind = group_units.get(gid, (list(g["members"]), None, g["decision"]))
        gecho.append({"group_id": gid, "host_face_id": g["host_face_id"], "members": list(g["members"]),
                      "decision": g["decision"], "x": g["x"], "y": g["y"], "width": g["width"], "height": g["height"],
                      "status": group_status.get(gid, FR_HELD),
                      "holds": sorted({h for h, _d in group_holds.get(gid, ())}),
                      "removal_SF": round(sum(_box_area(b) for b in (lay["removals"] if lay else ())), 4),
                      "base_SF": round(_box_area(lay["base"]), 4) if lay and lay.get("base") is not None else 0.0,
                      "cap_SF": round(_box_area(lay["cap"]), 4) if lay else 0.0,
                      "layers": _fr_echo_layers(lay) if lay else None})
    return lines, pending, unsupported, tuple(echo), tuple(gecho)


def field_repair_outline_rows(geom, confirmed_selection):
    """FRAME MB-01b R4b r1 — what the diagram draws: every field repair's (and confirmed decision's) layer rectangles in its
    host facet's frame, as the engine derives them (shape-validated rows; impossible rows raise as in the scope). No area,
    count or line is derived from them."""
    cs = confirmed_selection or {}
    rows = _fr_validate_rows(geom, cs)
    groups = _fr_validate_groups(geom, cs, rows)
    out = []
    for r in rows:
        try:
            sys_id = system_for_facet(r["host_face_id"], cs)
        except Exception:
            continue
        if not declares_operation(sys_id, FIELD_REPAIR_LAYERS_OPERATION):
            continue
        d = _fr_box_xywh(float(r["x"]), float(r["y"]), float(r["width"]), float(r["height"]))
        lay = require_operation(sys_id, FIELD_REPAIR_LAYERS_OPERATION)(r["repair_type"], d)
        out.append({"id": r["repair_id"], "host_face_id": r["host_face_id"], "repair_type": r["repair_type"],
                    "boxes": [("damage", d)] + ([("base", lay["base"])] if lay.get("base") is not None else [])
                             + [("cap", lay["cap"])]})
    for g in groups:
        if g["decision"] == "KEEP_SEPARATE":
            continue
        rect = _fr_box_xywh(float(g["x"]), float(g["y"]), float(g["width"]), float(g["height"]))
        out.append({"id": g["group_id"], "host_face_id": g["host_face_id"], "repair_type": g["decision"],
                    "boxes": [("confirmed_" + ("removal" if g["decision"] == "CONTINUOUS" else "cap"), rect)]})
    return out


# =====================================================================================================================
# FRAME MB-01b OS-LOCAL r1 — ONE LOCALIZED FULL-DEPTH REPAIR ACROSS A GENUINE CONCAVE PITCH BREAK (Owner field rulings MB-01 Q2 /
# Q3, OD-R3-1L, OD-R3-1W A1, 2026-11-29; OS-LOCAL r1 build authorization 2026-12-05)
#
# An OPTIONAL event record of the Add Field Repair workflow, `localized_transition_repairs`: one record per localized repair the
# estimator places across a pitch break, in the run's developed-surface frame (transition_events §1k): the damage rectangle
# (s0..s1 along the break, d0..d1 across it: negative onto the lower facet, positive up the steeper upper facet), the confirmed
# actual removal of EACH existing layer (base sheet, cap sheet, reinforcement strip — Director continuation DIR-OL-B-01,
# 2026-12-05), the confirmed restored strip (its stations and width) and the existing strip's actual width, and — only after
# the engine has shown the derived layers — the estimator's confirmation bound to them. Exactly these keys:
#   repair_id, edge_id, s0, s1, d0, d1, base_cut_s0, base_cut_s1, base_cut_d0, base_cut_d1, cap_cut_s0, cap_cut_s1,
#   cap_cut_d0, cap_cut_d1, strip_cut_s0, strip_cut_s1, strip_cut_d0, strip_cut_d1, strip_s0, strip_s1, strip_width_in,
#   existing_strip_width_in, confirmation (null, or exactly {binding, assembly_known, strip_disturbed, retained_suitable,
#   interfaces_sufficient}).
# Feet / inches, finite numbers (never a bool or text), positive extents, widths 12–18 in. A row that cannot be true RAISES
# (LocalTransitionRepairError, nothing billed). The key is OPTIONAL: a claim WITHOUT it is byte-identical (this step returns
# empty), and an explicit empty list means no events; a PRESENT value of any other type — null, false, 0, "", {} or anything
# not a list — is refused by name at this entry (DIR-OL-B-02), never read as "absent".
#
# THE ONE AUTHORITY for each event: transition_events §1k names the run and frames (a refused route is a named hold); the covering's
# package (`localized_transition_repair_scope`) derives the base / cap, checks the restored-strip fit and words the lines; THIS step
# validates every layer against the run's interior and each real facet polygon (edges, valley band, openings — the R4b
# _fr_physical_holds, per facet), against every other disturbance on either facet (ordinary field repairs and their FINALIZED
# decisions, penetration work and hand items, other localized events, a one-sided splice band, an active transition on the run,
# any other scoped work on the facet), the R2 high flag, and the estimator's bound confirmation. Holds are UnsupportedOperation
# receipts (component_type field_repair, event "LOCALIZED PITCH-BREAK REPAIR <id>: <code>"); an unconfirmed or stale answer is a
# FIELD_REPAIR_LOCAL_* PendingConfirmation — both shut every export through the one gate. A held or pending event bills NOTHING.
# The binding is recomputed from the run, facets, covering, structure, measured geometry, the facets' recorded application
# methods and every fact of the event; any change stales the confirmation (page 2 also clears it on edit, so a change back
# never revives it). The ordinary R4b field repair, every whole-facet splice, Q5 and every other step are unchanged.
# =====================================================================================================================
LOCAL_TRANSITION_REPAIRS_KEY = "localized_transition_repairs"
LT_REMOVAL_LAYERS = ("base", "cap", "strip")         # each existing layer's own confirmed removal (DIR-OL-B-01)
LT_REMOVAL_FIELDS = tuple(f"{l}_cut_{k}" for l in LT_REMOVAL_LAYERS for k in ("s0", "s1", "d0", "d1"))
LT_FACT_FIELDS = ("s0", "s1", "d0", "d1") + LT_REMOVAL_FIELDS + ("strip_s0", "strip_s1", "strip_width_in",
                                                                  "existing_strip_width_in")
LOCAL_TRANSITION_ROW_KEYS = frozenset(("repair_id", "edge_id") + LT_FACT_FIELDS + ("confirmation",))
LOCAL_TRANSITION_CONFIRMATION_KEYS = frozenset(("binding", "assembly_known", "strip_disturbed", "retained_suitable",
                                                "interfaces_sufficient"))
LOCAL_TRANSITION_OPERATION = "localized_transition_repair_scope"
LOCAL_TRANSITION_UNCONFIRMED = "FIELD_REPAIR_LOCAL_UNCONFIRMED"     # pending: the estimator has not confirmed the shown layers
LOCAL_TRANSITION_STALE = "FIELD_REPAIR_LOCAL_STALE"                 # pending: the confirmation was given for other facts
LOCAL_TRANSITION_FIT = "LOCAL_TRANSITION_FIT"
LOCAL_TRANSITION_INTERFERENCE = "LOCAL_TRANSITION_INTERFERENCE"
LOCAL_TRANSITION_DUPLICATE = "LOCAL_TRANSITION_DUPLICATE"
LOCAL_TRANSITION_HIGH = "LOCAL_TRANSITION_HIGH"
LOCAL_TRANSITION_ASSEMBLY = "LOCAL_TRANSITION_ASSEMBLY"
LOCAL_TRANSITION_NOT_DISTURBED = "LOCAL_TRANSITION_NOT_DISTURBED"
LOCAL_TRANSITION_RETAINED_UNSUITABLE = "LOCAL_TRANSITION_RETAINED_UNSUITABLE"
LOCAL_TRANSITION_INTERFACE = "LOCAL_TRANSITION_INTERFACE"   # the estimator did not confirm the new layers' laps onto retained
LT_BILLED, LT_PENDING, LT_STALE, LT_HELD = "BILLED", "PENDING", "STALE", "HELD"
_LT_WIDTH_RANGE_IN = (12.0, 18.0)       # Owner MB-01 Q3 (the package re-checks its own copy, REINFORCEMENT_WIDTH_RANGE_IN)
_LT_TOL = 1e-9
_LT_HOLD_WORDS = {
    "LOCAL_TRANSITION_NOT_CONCAVE": "a localized repair at a break that is not a genuine concave pitch break",
    "LOCAL_TRANSITION_RUN": "a localized repair on a split, branching, non-level or unresolvable pitch-break run",
    "LOCAL_TRANSITION_PITCH": "a localized repair between facets that are not two pitched slopes with the steeper one above",
    "LOCAL_TRANSITION_STEEP": "a localized repair at the steep tier (the R2 development restriction stays)",
    "LOCAL_TRANSITION_SYSTEM": "a localized repair between facets that are not one membrane covering offering it",
    "LOCAL_TRANSITION_FACET": "a localized repair touching a replaced or excluded facet or two structures",
    LOCAL_TRANSITION_HIGH: "a localized repair on a facet marked 2-story (the R2 development restriction stays)",
    LOCAL_TRANSITION_FIT: "a localized repair whose layers do not fit inside the run and its two facets",
    LOCAL_TRANSITION_INTERFERENCE: "a localized repair meeting other work on the same membrane (combining them has no rule)",
    LOCAL_TRANSITION_DUPLICATE: "more than one localized repair at the same pitch break, or two that overlap",
    LOCAL_TRANSITION_ASSEMBLY: "a localized repair on an assembly that is not one known base sheet, strip and cap sheet",
    LOCAL_TRANSITION_NOT_DISTURBED: "a localized repair that does not disturb the reinforcement strip (the localized "
                                    "pitch-break rule does not apply)",
    LOCAL_TRANSITION_RETAINED_UNSUITABLE: "a localized repair whose surrounding retained membrane is not sound, dry and "
                                          "compatible",
    LOCAL_TRANSITION_INTERFACE: "a localized repair whose new layers' overlap onto the retained layers is not confirmed "
                                "sufficient (no lap length is assumed)",
    "LOCAL_TRANSITION_NOT_AT_BREAK": "a localized repair whose damage does not reach the pitch break",
    "LOCAL_TRANSITION_CUTOUT": "a localized repair whose confirmed removal of a layer is not physically consistent with the "
                               "damage, the other layers' removal, or the new layer that must cover it",
    "LOCAL_TRANSITION_STRIP": "a localized repair whose confirmed restored strip does not fit the settled layer order or cover "
                              "the removed strip",
}


class LocalTransitionRepairError(ValueError):
    """A localized pitch-break repair row that cannot be true of this claim (malformed, nonfinite, wrong keys, duplicate, an
    edge that is not a line of this roof, a width outside 12–18 in). Raised by name; nothing is billed."""


def _lt_num(v):
    import math
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _lt_present(confirmed_selection):
    """True when the OPTIONAL key is present in the selection at all (whatever its value) — DIR-OL-B-02: presence, never
    truthiness, decides whether the value is validated."""
    cs = confirmed_selection or {}
    return isinstance(cs, Mapping) and LOCAL_TRANSITION_REPAIRS_KEY in cs


def _lt_validate_rows(geom, confirmed_selection):
    """The validated rows ([] when the key is absent or an explicit empty list). A PRESENT value that is not a list of records
    — null, false, 0, "", {}, text, a tuple from nowhere — raises by name (DIR-OL-B-02): it is never coerced to "no events"."""
    if not _lt_present(confirmed_selection):
        return []
    raw = confirmed_selection[LOCAL_TRANSITION_REPAIRS_KEY]
    if not isinstance(raw, (list, tuple)) or any(not isinstance(r, Mapping) for r in raw):
        raise LocalTransitionRepairError(f"FRAME: localized_transition_repairs = {raw!r:.80} — when present it must be a list "
                                         f"of localized pitch-break repair records (leave the key out for none)")
    others = {str(r.get("repair_id")) for r in ((confirmed_selection or {}).get(FIELD_REPAIRS_KEY, ()) or ())
              if isinstance(r, Mapping)}
    out, seen = [], set()
    for r in raw:
        keys = set(r.keys())
        if keys != LOCAL_TRANSITION_ROW_KEYS:
            raise LocalTransitionRepairError(f"FRAME: a localized pitch-break repair carries the keys {sorted(keys)}; it must "
                                             f"carry exactly {sorted(LOCAL_TRANSITION_ROW_KEYS)}")
        rid, eid = r.get("repair_id"), r.get("edge_id")
        if not isinstance(rid, str) or not rid.strip() or rid != rid.strip():
            raise LocalTransitionRepairError(f"FRAME: a localized pitch-break repair has no id ({rid!r})")
        if rid in seen or rid in others:
            raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r} is listed twice (or shares an id "
                                             f"with a field repair)")
        seen.add(rid)
        if not isinstance(eid, str) or eid not in geom.lines:
            raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: {eid!r} is not a line of this "
                                             f"measurement")
        for k in LT_FACT_FIELDS:
            if not _lt_num(r.get(k)):
                raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: {k} = {r.get(k)!r} is not a "
                                                 f"finite number")
        for a, b in (("s0", "s1"), ("d0", "d1"), ("strip_s0", "strip_s1"),
                     *((f"{l}_cut_{x}0", f"{l}_cut_{x}1") for l in LT_REMOVAL_LAYERS for x in ("s", "d"))):
            if not float(r[b]) > float(r[a]):
                raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: {b} must be greater than {a}")
        for k in ("strip_width_in", "existing_strip_width_in"):
            if not (_LT_WIDTH_RANGE_IN[0] <= float(r[k]) <= _LT_WIDTH_RANGE_IN[1]):
                raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: {k} = {r[k]!r} is outside the "
                                                 f"{_LT_WIDTH_RANGE_IN[0]:g}–{_LT_WIDTH_RANGE_IN[1]:g} in the Owner rule "
                                                 f"allows")
        c = r.get("confirmation")
        if c is not None:
            if not isinstance(c, Mapping) or set(c.keys()) != LOCAL_TRANSITION_CONFIRMATION_KEYS:
                raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: the confirmation must be null or "
                                                 f"exactly {sorted(LOCAL_TRANSITION_CONFIRMATION_KEYS)}")
            if not isinstance(c.get("binding"), str) or not c["binding"]:
                raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: the confirmation does not record "
                                                 f"what it was given for (binding)")
            for k in ("assembly_known", "strip_disturbed", "retained_suitable", "interfaces_sufficient"):
                if type(c.get(k)) is not bool:
                    raise LocalTransitionRepairError(f"FRAME: localized pitch-break repair {rid!r}: {k} = {c.get(k)!r} is not "
                                                     f"yes / no")
        out.append(dict(r))
    return out


def _lt_fmt(v):
    return f"{float(v):.6f}"


def _lt_binding(g, row, methods):
    facts = ",".join(_lt_fmt(row[k]) for k in LT_FACT_FIELDS)
    return (f"{g['edge_id']}|{g['lower_face_id']}+{g['upper_face_id']}|{g['system']}|struct={g['structure_id']}|"
            f"geom={g['signature']}|methods={methods}|facts={facts}")


def _lt_unit(r, g):
    """The package unit of one validated row: the damage, each existing layer's confirmed removal, the restored-strip facts."""
    def box(p):
        return (float(r[f"{p}s0"]), float(r[f"{p}d0"]), float(r[f"{p}s1"]), float(r[f"{p}d1"]))
    return {"label": r["repair_id"], "run": "+".join(g["run"]) if g.get("run") else str(r["edge_id"]),
            "lower_face_id": g["lower_face_id"], "upper_face_id": g["upper_face_id"], "damage": box(""),
            "removal": {l: box(f"{l}_cut_") for l in LT_REMOVAL_LAYERS},
            "strip": {"s0": float(r["strip_s0"]), "s1": float(r["strip_s1"]), "width_in": float(r["strip_width_in"]),
                      "existing_width_in": float(r["existing_strip_width_in"])}}


LT_FOOTPRINT_ROLES = ("removal_cap", "removal_base", "strip_removed", "base", "cap", "strip")


def _lt_methods(confirmed_selection, faces):
    """The facets' recorded application methods (Q4 rows), as text — part of the binding, so a changed method stales it."""
    rows = {str(_as_mapping(r).get("face_id")): _as_mapping(r)
            for r in ((confirmed_selection or {}).get("application_methods", ()) or ())}
    return ";".join(f"{f}:{rows[f].get('existing')}>{rows[f].get('proposed')}" if f in rows else f"{f}:-" for f in faces)


def _lt_part(box, side):
    """The part of a developed-surface box on one side of the break (side -1: d <= 0; +1: d >= 0), or None."""
    if box is None:
        return None
    if side < 0:
        top = min(box[3], 0.0)
        return (box[0], box[1], box[2], top) if top - box[1] > _LT_TOL else None
    bot = max(box[1], 0.0)
    return (box[0], bot, box[2], box[3]) if box[3] - bot > _LT_TOL else None


def _lt_ctx(geom, cs, hosts, patch_eligible, patch_clusters):
    """The physical-hold context for `hosts` — built exactly as the R4b step builds it (facets, coplanar siblings, openings,
    penetration work and hand items)."""
    ctx = {"facet": {h: geom.engine_facet(h) for h in hosts}, "coplanar": {}, "openings": {}, "penetrations": {}}
    for cand in emit_notch_candidates(geom):
        members = [str(m) for m in cand.params.get("member_face_ids", ())]
        for h in members:
            if h in hosts and len(members) > 1:
                ctx["coplanar"].setdefault(h, set()).update(m for m in members if m != h)
    for h in hosts:
        pens = list(ctx["facet"][h].penetrations)
        kids = [c for c in getattr(geom.faces[h], "children", ()) or ()
                if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
        ctx["openings"][h] = [(str(kids[i]) if i < len(kids) else f"opening#{i + 1}",
                               [(float(p[0]), float(p[1])) for p in pen]) for i, pen in enumerate(pens)]
        work = [(str(m["marker_id"]), m["box"]) for m in (patch_eligible or {}).values() if str(m["host"]) == h]
        work += [(f"combined patch {c['cluster_id']}", _fr_box_xywh(float(c["x"]), float(c["y"]), float(c["width"]),
                                                                     float(c["height"])))
                 for c in (patch_clusters or ()) if str(c.get("host_face_id")) == h]
        work += [(n, b) for n, b in _fr_hand_items_on(cs, h) if n not in {w[0] for w in work}]
        ctx["penetrations"][h] = work
    return ctx


def _lt_facet_boxes(g, layers):
    """{face_id: {role: box in that facet's frame or None}} — each layer's part on each facet (LT_FOOTPRINT_ROLES: each
    existing layer's confirmed removal and each new layer)."""
    out = {}
    for f, side in ((g["lower_face_id"], -1), (g["upper_face_id"], 1)):
        fr = g["frames"][f]
        out[f] = {}
        for role in LT_FOOTPRINT_ROLES:
            part = _lt_part(layers.get(role), side)
            out[f][role] = None if part is None else _localized_frame_box(fr, part)
    return out


def _localized_transition_step(geom, confirmed_selection, components, patch_eligible, patch_clusters, splice_states):
    """(lines [(structure_id, ScopeLine)], pending, unsupported, echo) — the OS-LOCAL r1 step (see the banner). Empty for a claim
    without localized_transition_repairs."""
    cs = confirmed_selection or {}
    rows = _lt_validate_rows(geom, cs)          # DIR-OL-B-02: a present value is validated BEFORE any "no events" return
    if not rows:
        return [], [], [], ()
    recs = []
    for r in rows:
        rid = r["repair_id"]
        g = _localized_transition_geometry(geom, cs, r["edge_id"])
        rec = {"row": r, "id": rid, "g": g, "holds": [], "pending": None, "status": LT_HELD, "res": None, "binding": None,
               "fboxes": {}, "lines": []}
        recs.append(rec)
        if g["hold"] is not None:
            rec["holds"].append((g["hold"], g["problem"]))
            continue
        lower, upper = g["lower_face_id"], g["upper_face_id"]
        high = sorted(f for f in (lower, upper) if f in _high_slope_faces(cs))
        if high:
            rec["holds"].append((LOCAL_TRANSITION_HIGH, f"{', '.join(high)} is marked 2-story; the R2 development restriction "
                                                        f"stays"))
        unit = _lt_unit(r, g)
        res = require_operation(g["system"], LOCAL_TRANSITION_OPERATION)([unit])
        if not isinstance(res, (list, tuple)) or len(res) != 1 or not isinstance(res[0], Mapping):
            raise RuntimeError(f"FRAME: the covering answered localized pitch-break repair {rid} with {res!r}")
        res = res[0]
        rec["res"] = res
        rec["holds"].extend((str(h[0]), str(h[1])) for h in res.get("holds") or ())
        lay = res["layers"]
        L = min(fr["L"] for fr in g["frames"].values())
        if any(b is not None and (b[0] < -_LT_TOL or b[2] > L + _LT_TOL) for b in lay.values()):
            rec["holds"].append((LOCAL_TRANSITION_FIT, f"its layers reach past an end of the {L:.2f} ft run {_lt_run_words(g)}; the "
                                                       f"localized route is for an interior segment of the break"))
        fboxes = _lt_facet_boxes(g, lay)
        rec["fboxes"] = fboxes
        if any(b is None for f in fboxes for role, b in fboxes[f].items() if role not in ("strip", "strip_removed")
               and lay.get(role) is not None and _lt_part(lay[role], -1 if f == lower else 1) is not None):
            rec["holds"].append((LOCAL_TRANSITION_FIT, "the break is not aligned with a facet's slope frame"))
        rec["binding"] = _lt_binding(g, r, _lt_methods(cs, (lower, upper)))
    hosts = sorted({f for rec in recs if rec["fboxes"] for f in rec["fboxes"]}, key=_id_sort_key)
    ctx = _lt_ctx(geom, cs, hosts, patch_eligible, patch_clusters) if hosts else None
    fr_rows = [_as_mapping(x) for x in (cs.get(FIELD_REPAIRS_KEY, ()) or ())]
    groups = None
    active = None
    elig_comps = {int(m["comp"]) for m in (patch_eligible or {}).values() if "comp" in m}
    for rec in recs:
        if not rec["fboxes"] or any(c == LOCAL_TRANSITION_FIT for c, _w in rec["holds"]):
            continue
        g, lower, upper = rec["g"], rec["g"]["lower_face_id"], rec["g"]["upper_face_id"]
        hits = []
        for f in (lower, upper):
            fb = rec["fboxes"][f]
            layers = {"removals": [fb[k] for k in ("removal_cap", "removal_base") if fb[k] is not None], "base": fb["base"],
                      "cap": fb["cap"]}
            for code, detail in _fr_physical_holds(geom, f, layers, ctx):
                if code in (FIELD_REPAIR_PENETRATION_OVERLAP, FIELD_REPAIR_OPENING_OVERLAP):
                    hits.append(f"on {f}, {detail}")
                else:
                    rec["holds"].append((LOCAL_TRANSITION_FIT, f"on {f}, {detail}"))
            mine = [b for b in fb.values() if b is not None]
            for x in fr_rows:
                if str(x.get("host_face_id")) != f:
                    continue
                try:
                    dmg = _fr_box_xywh(float(x["x"]), float(x["y"]), float(x["width"]), float(x["height"]))
                    sys_f = system_for_facet(f, cs)
                    fl = require_operation(sys_f, FIELD_REPAIR_LAYERS_OPERATION)(x["repair_type"], dmg)
                    theirs = [dmg] + [b for b in (fl.get("base"), fl.get("cap")) if b is not None]
                    if fl.get("removal"):
                        theirs.append(fl["removal"][1])
                except Exception:      # an unreadable field repair beside a localized repair is refused, never assumed clear
                    theirs = None
                if theirs is None or any(_box_intersection(a, b) > _OVERLAP_MIN_SF for a in mine for b in theirs):
                    hits.append(f"field repair {x.get('repair_id')} on {f}")
            if cs.get(FIELD_REPAIR_GROUPS_KEY):
                if groups is None:
                    groups = _splice_finalized_groups(geom, cs)   # OS-LOCAL r1 (own text: never an R3a-OS mutant anchor)
                if groups == _SPLICE_GROUPS_UNREADABLE:
                    hits.append("the field-repair decisions (unreadable)")
                else:
                    for gid, host, decision, status, gboxes in groups:
                        if host != f:
                            continue
                        what = f"field-repair decision {gid} ({decision.lower().replace('_', ' ')}) on {f}"
                        if gboxes:   # OS-LOCAL r1 (own text: never an R3a-OS mutant anchor)
                            if any(_box_intersection(a, tuple(b)) > _OVERLAP_MIN_SF for a in mine for b in gboxes):
                                hits.append(what)
                        elif status == FR_HELD:   # OS-LOCAL r1 (own text: never an R3a-OS mutant anchor)
                            hits.append(f"{what}, awaiting reconfirmation so its footprint cannot be checked")
            for st in (splice_states or {}).values():
                if not st.get("eligible") or st.get("lead") is None or st.get("retained") != f or not st.get("slab"):
                    continue
                if any(_splice_band_hits(st, _box_poly(b)) for b in mine):
                    hits.append(f"the one-sided splice band of {'+'.join(st['run'])} on {f}")
            other = sorted({str(c.label) for i, c in enumerate(components) if f in str(c.face_id).split("+")
                            and i not in elig_comps})
            if other:
                hits.append(f"other scoped work on {f} ({', '.join(other)})")
        if active is None:
            active = {str(t.edge_id) for t in _active_transitions(geom, cs)}
        if any(e in active for e in g["run"]):
            hits.append(f"the break {'+'.join(g['run'])} itself is an active transition repair in this claim")
        if hits:
            rec["holds"].append((LOCAL_TRANSITION_INTERFERENCE, "it meets " + "; ".join(hits)))
    # more than one event at one break, or two events overlapping on a shared facet
    live = [rec for rec in recs if rec["g"]["hold"] is None]
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            pa = {a["g"]["lower_face_id"], a["g"]["upper_face_id"]}
            pb = {b["g"]["lower_face_id"], b["g"]["upper_face_id"]}
            same = pa == pb
            lap = any(a["fboxes"].get(f, {}).get(r1) is not None and b["fboxes"].get(f, {}).get(r2) is not None
                      and _box_intersection(a["fboxes"][f][r1], b["fboxes"][f][r2]) > _OVERLAP_MIN_SF
                      for f in pa & pb for r1 in ("removal_cap", "base", "cap") for r2 in ("removal_cap", "base", "cap"))
            if same or lap:
                for x, y in ((a, b), (b, a)):
                    x["holds"].append((LOCAL_TRANSITION_DUPLICATE, f"{y['id']} is also at {'+'.join(y['g']['run'])}"
                                                                   + (" and their layers overlap" if lap else "")))
    # the estimator's confirmation, then the lines
    lines, pending, unsupported, echo = [], [], [], []
    for rec in recs:
        r, g, rid = rec["row"], rec["g"], rec["id"]
        c = r.get("confirmation")
        if not rec["holds"] and rec["res"] is not None:
            if c is None:
                rec["pending"] = (LOCAL_TRANSITION_UNCONFIRMED, (
                    f"Localized pitch-break repair {rid} at {'+'.join(g['run'])}: review the layers the engine derived and "
                    f"confirm that the existing assembly is one known modified-bitumen base sheet, reinforcement strip and cap "
                    f"sheet, that the repair actually disturbs the strip, that the retained membrane around it is sound, dry "
                    f"and compatible, and that each new layer overlaps the retained layer of its kind sufficiently around its "
                    f"confirmed removal; nothing is billed until then."))
                rec["status"] = LT_PENDING
            elif c["binding"] != rec["binding"]:
                rec["pending"] = (LOCAL_TRANSITION_STALE, (
                    f"Localized pitch-break repair {rid} at {'+'.join(g['run'])}: the confirmation was given for other facts "
                    f"(the break, its facets, covering, geometry, methods or the repair's own extents changed). Confirm it again "
                    f"on page 2; nothing is billed until then."))
                rec["status"] = LT_STALE
            else:
                if c["assembly_known"] is not True:
                    rec["holds"].append((LOCAL_TRANSITION_ASSEMBLY, "the estimator recorded that the existing assembly is NOT "
                                                                    "one known base sheet, reinforcement strip and cap sheet"))
                if c["strip_disturbed"] is not True:
                    rec["holds"].append((LOCAL_TRANSITION_NOT_DISTURBED, "the estimator recorded that the repair does NOT "
                                                                         "disturb the reinforcement strip"))
                if c["retained_suitable"] is not True:
                    rec["holds"].append((LOCAL_TRANSITION_RETAINED_UNSUITABLE, "the estimator recorded that the retained "
                                                                               "membrane around it is NOT sound, dry and "
                                                                               "compatible"))
                if c["interfaces_sufficient"] is not True:
                    rec["holds"].append((LOCAL_TRANSITION_INTERFACE, "the estimator did not confirm that each new layer "
                                                                     "overlaps the retained layer of its kind sufficiently "
                                                                     "around its confirmed removal"))
                if not rec["holds"]:
                    new = list(rec["res"].get("lines") or ())
                    cats = tuple(l.category_id for l in new)
                    if cats != ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET"):
                        raise RuntimeError(f"FRAME: the covering answered localized pitch-break repair {rid} with {list(cats)}, "
                                           f"not its base, strip and cap layers")
                    lines.extend((g["structure_id"], l) for l in new)
                    rec["lines"] = new
                    rec["status"] = LT_BILLED
        host = g["lower_face_id"] or str(next(iter(geom.lines[r["edge_id"]].path), ""))
        des = str(getattr(geom.faces.get(g["lower_face_id"]), "designator", "") or g["lower_face_id"] or r["edge_id"])
        for code, detail in dict.fromkeys(rec["holds"]):
            rec["status"] = LT_HELD
            unsupported.append(UnsupportedOperation(
                face_id=str(g["lower_face_id"] or r["edge_id"]), designator=des, component_type="field_repair",
                event=f"LOCALIZED PITCH-BREAK REPAIR {rid}: {code}", system_id=str(g["system"] or "(undeclared)"),
                kind="PACKAGE_REFUSED",
                reason=(f"Localized pitch-break repair {rid} at {'+'.join(g['run'])} is held: {detail}. This is "
                        f"{_LT_HOLD_WORDS.get(code, 'a localized repair the settled rules do not cover')}, so nothing is billed "
                        f"for it and no report can be exported. Correct, move or remove it on page 2.")))
        if rec["holds"]:
            rec["pending"] = None
            rec["lines"] = []
        if rec["pending"] is not None:
            kind, reason = rec["pending"]
            d = (float(r["s0"]), float(r["d0"]), float(r["s1"]), float(r["d1"]))
            pending.append(PendingConfirmation(
                kind=kind, host_face_id=str(host), members=(rid,), member_keys=(("LOCAL", rid),),
                basis=(("damage_SF", round(_box_area(d), 4)),), covering=tuple(float(v) for v in _box_xywh(d)),
                reason=reason, member_boxes=((rid,) + tuple(round(v, 6) for v in d),)))
        res = rec["res"] or {}
        lay, facts = res.get("layers") or {}, res.get("facts") or {}

        def bx(b):
            return None if b is None else [round(float(v), 6) for v in b]
        echo.append({
            "repair_id": rid, "edge_id": r["edge_id"], "run": list(g["run"]), "lower_face_id": g["lower_face_id"],
            "upper_face_id": g["upper_face_id"], "structure_id": g["structure_id"], "system": g["system"],
            "run_LF": g["LF"], "status": rec["status"],
            "holds": sorted({h for h, _d in rec["holds"]} | ({rec["pending"][0]} if rec["pending"] else set())),
            "binding": rec["binding"], "confirmation": r["confirmation"],
            "layers": {k: bx(v) for k, v in lay.items()},
            "facets": {f: {k: bx(v) for k, v in rec["fboxes"][f].items()} for f in rec["fboxes"]},
            "damage_SF": round(float(facts.get("damage_SF", 0.0)), 4),
            "removal_base_SF": round(float(facts.get("removal_base_SF", 0.0)), 4),
            "removal_base_split_SF": [round(float(v), 4) for v in facts.get("removal_base_split_SF", ())],
            "removal_cap_SF": round(float(facts.get("removal_cap_SF", 0.0)), 4),
            "removal_cap_split_SF": [round(float(v), 4) for v in facts.get("removal_cap_split_SF", ())],
            "base_SF": round(float(facts.get("base_SF", 0.0)), 4),
            "base_split_SF": [round(float(v), 4) for v in facts.get("base_split_SF", ())],
            "cap_SF": round(float(facts.get("cap_SF", 0.0)), 4),
            "cap_split_SF": [round(float(v), 4) for v in facts.get("cap_split_SF", ())],
            "strip_SF": round(float(facts.get("strip_SF", 0.0)), 4),
            "strip_removed_SF": round(float(facts.get("strip_removed_SF", 0.0)), 4),
            "strip_removed_split_SF": [round(float(v), 4) for v in facts.get("strip_removed_split_SF", ())],
            "lines": [[l.category_id, l.item, l.qty, l.unit] for l in rec["lines"]]})
    return lines, pending, unsupported, tuple(echo)


def _lt_footprints_on(geom, confirmed_selection, face_id):
    """[(repair_id, [box, ...] | None)] — every localized pitch-break repair whose break borders `face_id`, with its derived layer
    footprints on that facet (its frame), or None when they cannot be derived (a refused route or an unreadable row). Pure; []
    without any. Read by the one-sided splice safeguard so the two never stack on the same retained membrane."""
    cs = confirmed_selection or {}
    out = []
    for r in _lt_validate_rows(geom, cs):      # DIR-OL-B-02: a malformed present value is refused by name here too
        rid, eid = str(r.get("repair_id")), str(r.get("edge_id"))
        try:
            faces = {str(f) for f, fc in geom.roof_faces.items() if eid in fc.line_ids}
        except Exception:  # noqa: BLE001
            faces = set()
        if face_id not in faces:
            continue
        try:
            g = _localized_transition_geometry(geom, cs, eid)
            if g["hold"] is not None:
                raise ValueError(g["hold"])
            unit = _lt_unit(r, g)
            lay = require_operation(g["system"], LOCAL_TRANSITION_OPERATION)([unit])[0]["layers"]
            boxes = [b for b in _lt_facet_boxes(g, lay)[face_id].values() if b is not None]
        except Exception:  # noqa: BLE001 — refused, never assumed clear
            boxes = None
        out.append((rid, boxes))
    return out


def localized_transition_outline_rows(geom, confirmed_selection):
    """FRAME MB-01b OS-LOCAL r1 — what the diagram draws for each localized pitch-break repair: its damage, base, restored strip
    and cap PARTS on each of its two facets, in that facet's frame, as the step derives them (shape-validated rows; impossible
    rows raise as in the scope). A repair whose route is refused has no frame and is not drawn (it is held by name). No area,
    count or line is derived from these outlines."""
    cs = confirmed_selection or {}
    out = []
    for r in _lt_validate_rows(geom, cs):
        g = _localized_transition_geometry(geom, cs, r["edge_id"])
        if g["hold"] is not None:
            continue
        unit = _lt_unit(r, g)
        lay = require_operation(g["system"], LOCAL_TRANSITION_OPERATION)([unit])[0]["layers"]
        for f, side in ((g["lower_face_id"], -1), (g["upper_face_id"], 1)):
            boxes = []
            for role, key in (("damage", "damage"), ("base", "base"), ("strip", "strip"), ("cap", "cap")):
                part = _lt_part(lay.get(key), side)
                b = None if part is None else _localized_frame_box(g["frames"][f], part)
                if b is not None:
                    boxes.append((role, b))
            if boxes:
                out.append({"id": r["repair_id"], "host_face_id": f, "repair_type": "LOCALIZED_PITCH_BREAK", "boxes": boxes})
    return out


def _lt_run_words(g):
    return "+".join(g.get("run") or [g.get("edge_id") or ""])


def localized_transition_final_states(geom, confirmed_selection, xml_text=None) -> dict:
    """FRAME MB-01b OS-LOCAL r1: {repair_id: echo} — the localized pitch-break repairs as the FULL assembly decides them, for a
    reader without the assembly (the diagram's not-pictured receipt). {} without any."""
    cs = confirmed_selection or {}
    if not cs.get(LOCAL_TRANSITION_REPAIRS_KEY) or xml_text is None:
        return {}
    res = assemble_full_roof_scope(xml_text, cs)
    return {str(e["repair_id"]): e for e in (res.localized_transition_repairs or ())}


def _two_facet_operation(pair, replaced) -> Optional[str]:
    """The operation of a TWO-FACET component (TRANSITION_FLASH, VALLEY_METAL) from its OWN two facets.

    Joseph, 2026-10-26: "If both facets of the transition flashing is being replaced, then the activity code
    would be replace. If one facet of the transition is set for replacement and the other facet set for
    repairs or is not affected, then the flashing would be R&R." / "Valley metal would be the same."
    Both slopes come off -> the metal comes off with them; removal is already in the tear-off -> REPLACE.
    One slope stays -> the metal must be carefully removed from the staying slope -> R&R (remove_existing).
    The test is BOTH FACETS REPLACED, not "neither facet repaired": an untouched facet is R&R exactly as a
    repaired one is. A component without exactly two facets cannot be decided here -> None (unresolved)."""
    pair = tuple(str(f) for f in (pair or ()))
    if len(pair) != 2 or pair[0] == pair[1]:
        return None
    return REPLACE if (pair[0] in replaced and pair[1] in replaced) else R_AND_R


def _component(row: Mapping[str, object], face_id: str, component_type: str, geometry_status: str, surface_status: str, reason: str, iface: M1Interface, edge_contribs: Sequence[EdgeContribution], *, confirmed_selection: Mapping[str, object],
               source_id: Optional[str] = None) -> ComponentAssembly:
    # FRAME v104b: the component's own facet decides its scope engine (v104a's system_for_facet). A notch's face_id is its
    # members joined ('F21+F22'), which no exception can name, so it takes the predominant / sole system.
    if PROJECT_CONFIG_KEY in (confirmed_selection or {}):
        # FRAME ARC-03a: the opaque material handoff, from THE one resolver — the same call that decides the engine
        # below. Legacy selections leave it None, so their interfaces are exactly what they were.
        from project_config import material_profile_for_facet
        iface = replace(iface, material_profile=material_profile_for_facet(face_id,
                                                                           confirmed_selection[PROJECT_CONFIG_KEY]))
    lines = tuple(roof_system(system_for_facet(face_id, confirmed_selection)).expand_scope(iface, repair_factor=1.0))
    # The steep line leaves expand_scope with no tier on it, so three tiers would merge into one.
    # Stamp the component's own tier here — the single place every component's lines are produced.
    lines = _stamp_steep_tier(lines, iface.facet_pitch_tier)
    # FRAME MB01d-K9 r1e C4: where this component's field-material receipts came from (its type, label and facet).
    # FRAME MB01d-K9 r1e C5 (F-K9R1E-C4-LINEAGE-01): where one facet hosts several components of one type (each valley repair,
    # each appurtenance marker), the component's OWN source identity joins it — two genuine contributions never share a receipt.
    _src = row.get('label', face_id) if source_id is None else source_id
    lines = _with_field_anchor(lines, f"COMPONENT:{component_type}:{_src}:{face_id}")
    return ComponentAssembly(
        label=str(row.get("label", face_id)),
        face_id=face_id,
        component_type=component_type,
        geometry_status=geometry_status,
        surface_status=surface_status,
        reason=reason,
        iface=iface,
        scope_lines=lines,
        edge_contributions=tuple(edge_contribs),
    )


def _breakdown(component: ComponentAssembly) -> Mapping[str, str]:
    return {
        "component": component.label,
        "geometry_status": component.geometry_status,
        "surface_status": component.surface_status,
        "reason": component.reason,
    }


_DIM_MIN_SF = 0.5  # footprint >= 0.5 SF => dimensional (carve); below => point (lay over)

def _polyarea_xy(poly) -> float:
    a = 0.0; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][0], poly[i][1]
        x2, y2 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0

def _dimensional_pens(polys):
    return [p for p in polys if _polyarea_xy(p) >= _DIM_MIN_SF]


def _opening_pens(polys, system_id):
    """FRAME WS03d (Director v2.406 D2; Formula Spec v3.4 §6 / §7): the holes a facet's affected area is net of. A package that
    DECLARES it (geometry_core.declares_net_of_all_openings — today wood shake) subtracts EVERY physical opening with area,
    chimneys, vents and pipes alike, whatever their size, so its line driver and its slope-share numerator are one net
    figure; every other package keeps the dimensional (>= 0.5 SF) holes it always had."""
    if declares_net_of_all_openings(system_id):
        return [p for p in polys if _polyarea_xy(p) > 0.0]
    return _dimensional_pens(polys)


_ONE_SHAKE_SF = 1.0 / 2.25

def _filter_subshake_components(mask, gx, gy, threshold_sf: float = _ONE_SHAKE_SF):
    """Drop 4-connected mask components smaller than one replaceable shake. FRAME WS03e (Director v2.408): DISPLAY only — the
    billed increment is decided on exact components (geometry_core.exact_kept_remainder_area)."""
    src = np.asarray(mask, dtype=bool)
    out = np.zeros_like(src, dtype=bool)
    if src.size == 0 or len(gx) < 2 or len(gy) < 2:
        return out
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
    visited = np.zeros_like(src, dtype=bool)
    rows, cols = src.shape
    # FRAME IMPFIX33: only occupied cells can start a component. They are visited in the same row-by-row order, one row at a time.
    for r in np.flatnonzero(src.any(axis=1)).tolist():
        for c in np.flatnonzero(src[r]).tolist():
            if visited[r, c]:
                continue
            stack = [(r, c)]
            visited[r, c] = True
            cells = []
            while stack:
                cr, cc = stack.pop()
                cells.append((cr, cc))
                for nr, nc in ((cr - 1, cc), (cr + 1, cc), (cr, cc - 1), (cr, cc + 1)):
                    if 0 <= nr < rows and 0 <= nc < cols and src[nr, nc] and not visited[nr, nc]:
                        visited[nr, nc] = True
                        stack.append((nr, nc))
            if len(cells) * cell >= threshold_sf:
                for cr, cc in cells:
                    out[cr, cc] = True
    return out

def _confirmed_appurtenance_geometries_for_face(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object], face_id: str):
    """Appurtenance rectangles already confirmed on this facet. Used ONLY to cancel overlap when
    measuring a transition band's incremental area, so nothing is ever counted twice."""
    out = []
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()) or ():
        row = _as_mapping(item)
        # A NON-CARVING appurtenance (cover-only power vent) disturbs nothing, so it must not cancel
        # any of a transition band's incremental area. Overlap is only subtracted for area that is
        # genuinely already counted elsewhere; a cover-only vent counts none. Same single authority
        # as the carve itself — if it does not carve, it does not cancel.
        if not appurtenance_carves(row):
            continue
        pen_id = str(row.get("penetration_face_id") or row.get("penetration_id") or "")
        if not pen_id:
            continue
        try:
            host = _host_face_for_penetration(geom, pen_id)
        except Exception:
            continue
        if str(host) != str(face_id):
            continue
        try:
            candidate = _penetration_candidate_from_geom(geom, host, pen_id)
            # FRAME v102: this list rebuilds the penetration candidate itself, so it routes it the same way the
            # assembly's penetration loop does — the band must cancel the zone the appurtenance actually claims.
            out.append(dict(appurtenance_zone_geometry(
                candidate.params["appurtenance_geometry"], row.get("kind_label", "CHIMNEY"),
                row.get("other_category"))))   # FRAME v106.6g: routed by TYPE; no clearance here
        except Exception:
            continue
    for row in _user_footprints_for_face(confirmed_selection, face_id) or ():
        if isinstance(row, dict) and {"cx", "cy", "w", "h"} <= set(row):
            out.append(dict(row))
    return out


# ================================ RIDGE VENTS ================================
# A RIDGE VENT IS NOT A REPAIR EVENT. Marking a ridge vented creates NO affected area, NO carve, NO
# shading and NO new repair event. It changes NOTHING about EA, SF, the shake count or the diagram's
# affected zones. It is a MATERIAL ITEM on a ridge run that is ALREADY IN SCOPE: ridge caps only bill
# where the affected area from the user's EXISTING repairs contacts the ridge (contact_LF > 0), and a
# vent only changes WHAT MATERIAL goes on that already-contacted run.
#
# THE TWO TYPES BEHAVE DIFFERENTLY (Joseph — binding):
#   SHINGLE-OVER = an ACCESSORY. The cap shakes lay OVER the vent, so the ridge STILL GETS ITS FULL
#                  CAPS. It ADDS a line and takes nothing away:   RIDGE_VENT = V, RIDGE_CAPS = C.
#   ALUMINUM     = a SUBSTITUTION. It is self-capping, so it REPLACES the caps on its own run:
#                                                                 RIDGE_VENT = V, RIDGE_CAPS = C - V.
# Modelling shingle-over as a substitution would silently DELETE caps the job actually needs.
#
# THE VENTED LF IS A USER INPUT. A vent may cover only part of a ridge, and we do not know WHERE on
# the ridge it sits, so V is defined as "the vent LF being replaced WITHIN THIS REPAIR". That
# sidesteps the positional problem and puts the judgement with the person looking at the roof.
VENT_SHINGLE_OVER = "SHINGLE_OVER"
VENT_ALUMINUM = "ALUMINUM"


def _ridge_vents(confirmed_selection: Mapping[str, object]) -> dict:
    """{edge_id: {"vent_type": ..., "vented_LF": float}} for ridges the user marked vented."""
    out: dict = {}
    for row in (confirmed_selection.get("ridge_vents", ()) or ()):
        if not isinstance(row, Mapping):
            continue
        edge_id = row.get("edge_id")
        vent_type = str(row.get("vent_type") or "").upper()
        try:
            vented = float(row.get("vented_LF") or 0.0)
        except (TypeError, ValueError):
            vented = 0.0
        if not edge_id or vent_type not in (VENT_SHINGLE_OVER, VENT_ALUMINUM) or vented <= 0:
            continue                       # never guess: an incomplete assertion creates nothing
        out[str(edge_id)] = {"vent_type": vent_type, "vented_LF": vented}
    return out


def _edge_lines_with_ridge_vents(contribs, ridge_vents: Mapping[str, Mapping[str, object]], superseded=frozenset(),
                                 edge_details=None):
    """Edge-driven scope lines, with any user-marked ridge vent applied.

    Expanded PER EDGE (the expander's edge loop already treats every edge independently, so this is
    identical to expanding them together) — which is what lets the caps be adjusted for ONE ridge
    without touching module2_scope_expansion.py at all. Same trick as v51's steep tier.
    """
    out = []
    for contrib in contribs:
        edge = Edge(contrib.edge_type, contrib.contact_LF, contrib.edge_total_LF)
        # FRAME MB-01b Q4-EDGE r1: a Q4 run. Released: the package bills its confirmed assembly (edge_detail) in place of the
        # drip edge. Pending / held (None): the drip edge is withheld — never billed as the complete assembly. Every other
        # edge (and every edge of a claim with no Q4 run) is exactly the old call.
        _q4 = (edge_details or {}).get(str(contrib.line_id), False) if edge_details else False
        if _q4:
            edge = Edge(contrib.edge_type, contrib.contact_LF, contrib.edge_total_LF, edge_detail=dict(_q4))
        # FRAME v105.3: the edge's own roof system, stamped on the contribution at its component.
        if not contrib.system_id:
            raise RegistryWiringError(
                f"FRAME: edge {contrib.line_id}'s contribution carries no roof system — it must be stamped where its "
                f"component's face id is in hand (v105.3).")
        lines = list(roof_system(contrib.system_id).expand_scope(M1Interface(edges=[edge]), repair_factor=1.0))
        lines = list(_with_field_anchor(lines, _field_edge_anchor(contrib.line_id, contrib.component)))   # FRAME MB01d-K9 r1e C4 / C5
        # FRAME MB-01b R5b r1: a parapet run whose membrane line the package emitted REPLACES this edge's ordinary leg — the
        # field-category line of THIS edge's own expansion (an edge-only call emits field membrane only as that leg). Every
        # other line of the edge, every other edge, the raw / deduped edges and the diagram are untouched. A native PARAPET
        # edge has no leg to remove, so nothing is removed from it.
        if str(contrib.line_id) in superseded:
            _fcat = field_category_id(contrib.system_id)
            lines = [l for l in lines if l.category_id != _fcat]
        if _q4 is None:                                   # FRAME MB-01b Q4-EDGE r1: a pending / held Q4 run's drip edge
            lines = [l for l in lines if l.category_id != "DRIP_EDGE"]
        vent = ridge_vents.get(str(contrib.line_id)) if contrib.edge_type == "RIDGE" else None
        if not vent:
            out.extend(lines)
            continue

        # C = the CONTACTED cap run the engine already computed for THIS ridge.
        cap_line = next((l for l in lines if l.category_id == "RIDGE_CAPS"), None)
        contacted_caps = float(cap_line.qty) if cap_line else 0.0
        if contacted_caps <= 0:
            # No contact -> no caps -> this ridge is not in the repair at all, so it cannot be vented.
            out.extend(lines)
            continue

        # You cannot replace more vent than the ridge you are actually working on.
        vented = min(float(vent["vented_LF"]), contacted_caps)

        for line in lines:
            if line.category_id != "RIDGE_CAPS":
                out.append(line)
                continue
            if vent["vent_type"] == VENT_ALUMINUM:
                remaining = round(max(0.0, contacted_caps - vented), 2)
                if remaining > 0:
                    out.append(replace(line, qty=remaining))
                # V >= C -> the vent covers the whole contacted run: NO caps, and NO zero-qty line.
            else:
                out.append(line)          # SHINGLE-OVER: the caps lay over the vent — unchanged

        label = "Ridge vent (aluminum)" if vent["vent_type"] == VENT_ALUMINUM else "Ridge vent (shingle-over)"
        out.append(ScopeLine(label, "RIDGE_VENT", round(vented, 2), "LF", "CONFIRM",
                             "ventilation; mfr ridge vent"))
    return tuple(out)


# ============================ STEEP & HIGH-SLOPE (labor modifiers) ============================
# BOTH charges were DEAD CODE. module2_scope_expansion could emit them all along, but:
#   * facet_pitch_tier was NEVER computed -> STEEP CHARGE HAS NEVER FIRED, on a roof that is mostly
#     13/12-18/12. Yager has been silently under-scoped.
#   * high_slope_user_flag had NO UI -> HIGH-SLOPE CHARGE HAS NEVER FIRED.
#
# STEEP is pitch: derivable from the XML alone, so it is AUTO — the user confirms nothing.
# HIGH-SLOPE is a HEIGHT charge ("high roof, 2 story" — parser spec §category table). EagleView gives
# roof geometry, NOT wall heights or storey counts; it cannot be derived. It is a per-facet USER
# assertion, and page 2 now forces an explicit decision rather than letting it default to nothing.
STEEP_TIER_79 = "7-9"
STEEP_TIER_1012 = "10-12"
STEEP_TIER_GT12 = ">12"


def _steep_tier_for_pitch(pitch) -> Optional[str]:
    """The steep tier a facet's pitch falls in — read from the geometry, never re-measured.
    Below 7/12 there is no steep charge at all."""
    try:
        p = float(pitch)
    except (TypeError, ValueError):
        return None
    if p >= 13:
        return STEEP_TIER_GT12
    if p >= 10:
        return STEEP_TIER_1012
    if p >= 7:
        return STEEP_TIER_79
    return None


def _facet_pitch_tier(geom: EagleViewGeometry, face_id: str) -> Optional[str]:
    face = geom.faces.get(str(face_id))
    return _steep_tier_for_pitch(getattr(face, "pitch", None)) if face else None


def _high_slope_faces(confirmed_selection: Mapping[str, object]) -> set:
    """Facets the USER asserted are high (2-story). Only the user can know the storey count."""
    out = set()
    for item in (confirmed_selection.get("high_slope_facets", ()) or ()):
        if isinstance(item, Mapping):
            fid = item.get("face_id")
            if fid and item.get("high") is not False:
                out.add(str(fid))
        elif item:
            out.add(str(item))
    return out


def _stamp_steep_tier(lines, tier: Optional[str]):
    """Carry the TIER on the steep line itself, so the three tiers become three lines — exactly as
    carriers write them (spec fixture: STEEP_CHARGE SQ 6.45 (7-9), 55.27 (10-12), 1.40 (>12)).

    Done HERE rather than in module2_scope_expansion so that file stays BYTE-IDENTICAL: the tier is
    stamped onto the existing `xact_code` discriminator, which _aggregate_lines already keys on
    (the v48 chimney-size precedent). Same-tier components therefore MERGE; different tiers SPLIT.
    """
    if not tier:
        return lines
    out = []
    for line in lines:
        if line.category_id == "STEEP_CHARGE":
            out.append(replace(line, item=f"Steep charge ({tier})", xact_code=f"STEEP_{tier}"))
        else:
            out.append(line)
    return tuple(out)


def _transition_bands_for(confirmed_selection: Mapping[str, object], face_id: str):
    """Bands a user-confirmed transition carves on this facet. Empty when none is selected, so
    every existing call is bit-for-bit unchanged. Passing them INTO the same affected_area call as
    the valley events is what makes the zones UNION rather than sum."""
    cache = confirmed_selection.get("_transition_bands_by_face") if isinstance(confirmed_selection, dict) else None
    if not cache:
        return []
    return engine_bands(cache.get(face_id) or [])


def _encoding_b_candidate(geom: EagleViewGeometry, face_id: str) -> Optional[Candidate]:
    """The Encoding-B reframing candidate for a face with a self-bounding HIDDEN line, or None.

    Built on demand via the emitter's single authority. It is NOT one of the page-2 selectable notch
    candidates (those are Encoding A, two-face merges); it exists only to reframe this face's own valley
    sweep so the slit stops acting as a barrier. Yager has no self-bounding hidden line, so this is None
    for every Yager face — the anchor can never take the reframing branch."""
    return _emit_encoding_b_candidate(geom, str(face_id))


def _encoding_b_reframed_area(geom: EagleViewGeometry, b_cand: Candidate, valley_ids: Sequence[str], confirmed_selection: Mapping[str, object], shake_measurements) -> float:
    """Reframed affected area for an Encoding-B face's valleys, through the SAME ridge-anchored notch
    machinery Encoding A uses (one authority). Only the AREA is taken from the notch builder; the
    component's interface (pitch tier, edges, transitions) is still built by the plain path, so nothing
    face-level is lost. A throwaway `claimed` set and empty selected_valley_ids mean this call never
    claims valley LF — that is claimed once on the plain path."""
    iface, _edge_contribs = _build_m1_interface_for_notch(
        geom, b_cand, [], set(), "encoding_b_area",
        confirmed_selection=confirmed_selection, override_valley_ids=list(valley_ids),
        shake_measurements=shake_measurements)
    return float(iface.affected_SF)


def _single_valley_area(geom: EagleViewGeometry, face_id: str, valley_id: str, confirmed_selection: Mapping[str, object]) -> float:
    shake_measurements = _facet_geometry_profile(face_id, confirmed_selection)   # FRAME ARC-06a (B1): the facet's own
    b_cand = _encoding_b_candidate(geom, face_id)
    if b_cand is not None and not _transition_bands_for(confirmed_selection, face_id):
        # ENCODING B (v65): self-bounding HIDDEN line (slit around a lobe). Reframe the valley sweep so
        # the slit stops barriering the lobe-side zones. A face with a user-confirmed transition keeps
        # the plain path (its band is unioned in the face's own frame there, and the slit barely moves
        # the sweep on such a face).
        return _encoding_b_reframed_area(geom, b_cand, [valley_id], confirmed_selection, shake_measurements)
    engine_face = geom.engine_facet(face_id)
    valley_event = geom.valley_event_for_face(face_id, valley_id)
    _per_event, area = affected_area(engine_face.facet, [valley_event], penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, face_id), shake_measurements=shake_measurements, transition_bands=_transition_bands_for(confirmed_selection, face_id))
    return float(area)


def _multi_valley_union_area(geom: EagleViewGeometry, face_id: str, valley_ids: Sequence[str], confirmed_selection: Mapping[str, object], include_child_penetrations: bool = True) -> float:
    shake_measurements = _facet_geometry_profile(face_id, confirmed_selection)   # FRAME ARC-06a (B1): the facet's own
    b_cand = _encoding_b_candidate(geom, face_id)
    if b_cand is not None and not _transition_bands_for(confirmed_selection, face_id):
        return _encoding_b_reframed_area(geom, b_cand, list(valley_ids), confirmed_selection, shake_measurements)
    engine_face = geom.engine_facet(face_id)
    valley_events = [geom.valley_event_for_face(face_id, valley_id) for valley_id in valley_ids]
    # uniform clipped exclusion: dimensional XML penetrations plus confirmed user dimensioned footprint holes
    _per_event, area = affected_area(engine_face.facet, valley_events, penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, face_id), shake_measurements=shake_measurements, transition_bands=_transition_bands_for(confirmed_selection, face_id))
    return float(area)


def _notch_reframe_geometry(geom: EagleViewGeometry, candidate: Candidate, confirmed_selection: Mapping[str, object] | None, override_valley_ids=None):
    """The merged-facet reframing geometry for a notch/Encoding-B candidate: the ridge-anchored frame,
    the merged facet, the lobe notches, the reframed valley events, and the dimensional penetrations.
    ONE authority — `_build_m1_interface_for_notch` (which the SCOPE bills) and `encoding_b_zone` (which
    the DIAGRAM draws) both build their geometry here, so the picture can never disagree with the math."""
    anchor_line = geom.lines[str(candidate.params["anchor_line_id"])]
    frame_ids = tuple(str(pid) for pid in candidate.params["frame_point_ids"])
    frame = mkframe_pts(
        [geom.points[pid] for pid in frame_ids],
        geom.points[anchor_line.path[0]],
        geom.points[anchor_line.path[-1]],
    )
    facet = [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in candidate.params["merged_facet_point_ids"]]
    notches = [
        [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in notch_ids]
        for notch_ids in candidate.params["notch_polygon_point_ids"]
    ]
    valley_ids = tuple(str(v) for v in (override_valley_ids if override_valley_ids else candidate.params["bordering_valley_line_ids"]))
    valley_events = [_valley_event_for_notch(geom, candidate, frame, facet, valley_id) for valley_id in valley_ids]
    _notch_pens = []
    # FRAME WS03j1 (Director v2.427): a package that nets EVERY opening keeps a small opening the parser's rounded size reports
    # as 0, exactly as on a single host (_opening_pens below decides by polygon area); other packages unchanged
    _net_all = declares_net_of_all_openings(system_for_facets(candidate.params["member_face_ids"], confirmed_selection or {},
                                                              "a merged slope's openings"))
    for _mfid in candidate.params["member_face_ids"]:
        for _pf in geom.penetration_faces.values():
            if (getattr(_pf, "size", 0) > 0 or _net_all) and _host_face_for_penetration(geom, _pf.id) == str(_mfid):
                _poly = []
                for _lid in _pf.line_ids:
                    for _pid in geom.lines[_lid].path:
                        if _pid not in _poly: _poly.append(_pid)
                _notch_pens.append([tuple(float(v) for v in frame(geom.points[str(_pid)])) for _pid in _poly])
    _notch_pens.extend(_user_footprints_for_merged_members(geom, confirmed_selection or {}, candidate.params["member_face_ids"], frame))
    return frame, facet, notches, valley_ids, valley_events, _opening_pens(_notch_pens, system_for_facets(
        candidate.params["member_face_ids"], confirmed_selection or {}, "a merged slope's openings"))   # FRAME WS03d (D2)


def encoding_b_zone(geom: EagleViewGeometry, face_id: str, valley_ids, confirmed_selection: Mapping[str, object] | None = None, shake_measurements=None):
    """Reframed ZONE for an Encoding-B face, from the SAME authority the scope bills. Returns
    (affected_SF, zone_mask, gx, gy, merged_facet) so the diagram can draw exactly what the scope
    counted. Returns None when the face is not Encoding-B (no self-bounding hidden line). Do NOT
    reimplement the reframing anywhere else — call this."""
    b_cand = _encoding_b_candidate(geom, str(face_id))
    if b_cand is None or _transition_bands_for(confirmed_selection or {}, str(face_id)):
        # Not Encoding-B, or a face carrying a transition (which the SCOPE keeps on the plain path) —
        # the same gate _single_valley_area/_multi_valley_union_area use, so the diagram never reframes
        # a facet the scope did not.
        return None
    vids = [str(v) for v in valley_ids] if valley_ids else None
    _frame, facet, notches, _vidt, valley_events, pens = _notch_reframe_geometry(geom, b_cand, confirmed_selection, override_valley_ids=vids)
    _per, affected, zone, gx, gy = affected_area(facet, valley_events, notches=notches, penetrations=pens, shake_measurements=shake_measurements, return_zone=True)
    return float(affected), zone, gx, gy, facet


def _build_m1_interface_for_notch(geom: EagleViewGeometry, candidate: Candidate, selected_valley_ids: Sequence[str], claimed: set[str], label: str, confirmed_selection: Mapping[str, object] | None = None, override_valley_ids=None, shake_measurements=None, boundary_valleys: frozenset = frozenset(), geometry_profile=None) -> Tuple[M1Interface, Tuple[EdgeContribution, ...]]:
    # FRAME ARC-06a (B1): the GEOMETRY runs with the merged members' own profile (geometry_profile); the interface
    # keeps the claim-level profile for the scope (measured_profile), exactly as before. None = the old single profile.
    _geo = shake_measurements if geometry_profile is None else geometry_profile
    frame, facet, notches, valley_ids, valley_events, pens = _notch_reframe_geometry(geom, candidate, confirmed_selection, override_valley_ids=override_valley_ids)
    _per_event, affected = affected_area(facet, valley_events, notches=notches, penetrations=pens, shake_measurements=_geo)
    edge_tuples_with_ids = _notch_outer_edge_tuples_with_ids(geom, candidate, frame)
    edge_tuples = [(a, b, edge_type, total_lf) for _line_id, a, b, edge_type, total_lf in edge_tuples_with_ids]
    # FRAME WS03h (WS-K-07): on a declaring package each merged run also carries its contacted portions, from the same zone
    try:
        _nsys = system_for_facets(candidate.params["member_face_ids"], confirmed_selection or {}, "the notch edge contact")
    except Exception:
        _nsys = None
    _decl = _nsys is not None and declares_all_source_edge_contact(_nsys)
    # FRAME WS03j (Director v2.425 A3): on a declaring package the valley disturbance is clipped by the slope's REAL notches
    # (the zone the area is computed from), so a run's contact is measured on that clipped zone.
    edges, edge_contribs = _surface_physical_edges(facet, valley_events, edge_tuples_with_ids, label, _geo,
                                                   notches=(notches if _decl else None))
    if _decl and valley_events:
        _ez = _exact_zone_for(facet, valley_events, notches=notches, shake_measurements=_geo)
        if _ez is not None:
            edge_contribs = _with_contact_intervals(edge_contribs, _ez, geom, frame, holes=notches)   # FRAME WS03i: material side
            # FRAME WS03j (A3; WS-K-07): the physical walls AROUND a notch (its ring's non-valley, non-hidden runs — a dormer front
            # wall, a step-flashed cheek) are runs of this slope too: each takes exactly the portions the clipped zone reaches on
            # its material side (none, either or both walls), never assumed.
            for _lid, _a, _b, _et, _tot in _notch_ring_edge_tuples_with_ids(geom, candidate, frame):
                p0, p1 = _line_frame_endpoints(geom, _lid, frame)
                _ivs = tuple(exact_edge_contact_intervals(_ez, p0, p1, holes=notches))
                _lf = float(contact_interval_union((_ivs,))[0])
                edges.append(Edge(str(_et), _lf, float(_tot)))
                edge_contribs = list(edge_contribs) + [EdgeContribution(str(_lid), str(_et), _lf, float(_tot), label, contact_intervals=_ivs)]
    valley_lf = sum(_claim_valley_lf_once(geom, valley_id, selected_valley_ids, claimed, boundary_valleys)
                    for valley_id in valley_ids)
    return M1Interface(affected_SF=float(affected), valley_LF_in_scope=float(valley_lf), edges=edges, appurts=[], transitions=[], measured_profile=shake_measurements), tuple(edge_contribs)


def _notch_ring_edge_tuples_with_ids(geom: EagleViewGeometry, candidate: Candidate, frame) -> List[Tuple[str, Tuple[float, float], Tuple[float, float], str, float]]:
    """FRAME WS03j (A3): the runs around each notch of a merged slope (its ring's lines) that are physical walls of the slope —
    every type but VALLEY (billed from the valley claim) and HIDDEN (never a run)."""
    line_by_edge = {_edge_key(line.path[0], line.path[-1]): (line_id, line) for line_id, line in geom.lines.items()}
    out = []
    for ring in candidate.params.get("notch_polygon_point_ids", ()):
        ids = tuple(str(pid) for pid in ring)
        for a_id, b_id in zip(ids, list(ids[1:]) + [ids[0]]):
            hit = line_by_edge.get(_edge_key(a_id, b_id))
            if hit is None:
                continue
            line_id, line = hit
            if str(line.type).upper() in ("VALLEY", "HIDDEN"):
                continue
            out.append((line_id, tuple(float(v) for v in frame(geom.points[a_id])), tuple(float(v) for v in frame(geom.points[b_id])),
                        line.type, _length_3d([geom.points[p] for p in line.path])))
    return out


def _notch_outer_edge_tuples_with_ids(geom: EagleViewGeometry, candidate: Candidate, frame) -> List[Tuple[str, Tuple[float, float], Tuple[float, float], str, float]]:
    line_by_edge = {_edge_key(line.path[0], line.path[-1]): (line_id, line) for line_id, line in geom.lines.items()}
    ids = tuple(str(pid) for pid in candidate.params["merged_facet_point_ids"])
    out = []
    for a_id, b_id in zip(ids, list(ids[1:]) + [ids[0]]):
        line_id, line = line_by_edge[_edge_key(a_id, b_id)]
        out.append((
            line_id,
            tuple(float(v) for v in frame(geom.points[a_id])),
            tuple(float(v) for v in frame(geom.points[b_id])),
            line.type,
            _length_3d([geom.points[p] for p in line.path]),
        ))
    return out


def _valley_event_for_notch(geom: EagleViewGeometry, candidate: Candidate, frame, facet, line_id: str):
    line = geom.lines[line_id]
    a_id, b_id = line.path[0], line.path[-1]
    apex_id, start_id = (a_id, b_id) if geom.points[a_id][2] >= geom.points[b_id][2] else (b_id, a_id)
    start = np.array(frame(geom.points[start_id]), dtype=float)
    apex = np.array(frame(geom.points[apex_id]), dtype=float)
    fan = _notch_valley_fan(geom, candidate, frame, facet, line_id)
    return (tuple(float(v) for v in start), tuple(float(v) for v in apex), int(fan))


def _notch_valley_fan(geom: EagleViewGeometry, candidate: Candidate, frame, facet, line_id: str) -> int:
    from geometry_core import excluded_region_aware_notch_fan
    line = geom.lines[line_id]
    seg_a = tuple(float(v) for v in frame(geom.points[line.path[0]])[:2])
    seg_b = tuple(float(v) for v in frame(geom.points[line.path[-1]])[:2])
    holes = [[tuple(float(v) for v in frame(geom.points[pid])[:2]) for pid in poly]
             for poly in candidate.params["notch_polygon_point_ids"]]
    return excluded_region_aware_notch_fan(facet, holes, seg_a, seg_b)


def _face_edge_contributions(geom: EagleViewGeometry, face_id: str, valley_ids: Sequence[str], label: str, shake_measurements=None, system_id=None) -> Tuple[EdgeContribution, ...]:
    engine_face = geom.engine_facet(face_id)
    valley_events = [geom.valley_event_for_face(face_id, valley_id) for valley_id in valley_ids]
    tuples_with_ids = []
    for line_id, edge in zip(geom.faces[face_id].line_ids, engine_face.edges):
        a, b, edge_type, total_lf = edge
        tuples_with_ids.append((line_id, a, b, edge_type, total_lf))
    _edges, contribs = _surface_physical_edges(engine_face.facet, valley_events, tuples_with_ids, label, shake_measurements)
    # FRAME WS03h (WS-K-07): on a declaring package, each run also carries its contacted portions, from the SAME valley zone
    # the contact figure is read from (its contact figure is unchanged), so the dedupe can count the run once across sources.
    if system_id is not None and valley_events and declares_all_source_edge_contact(system_id):
        _ez = _exact_zone_for(engine_face.facet, valley_events, shake_measurements=shake_measurements)
        if _ez is not None:
            contribs = _with_contact_intervals(contribs, _ez, geom, geom.face_frame(face_id))
    return tuple(contribs)


def _line_frame_endpoints(geom: EagleViewGeometry, line_id: str, frame):
    """FRAME WS03h: a line's first and last points in a facet frame (the run's canonical direction for its contact portions)."""
    line = geom.lines[str(line_id)]
    return (tuple(float(v) for v in frame(geom.points[line.path[0]])[:2]),
            tuple(float(v) for v in frame(geom.points[line.path[-1]])[:2]))


def _with_contact_intervals(contribs, exact_zone, geom: EagleViewGeometry, frame, holes=None):
    """FRAME WS03h (WS-K-07): the same contributions, each carrying the contacted portions of its run by `exact_zone`, measured
    along the run's line direction (so two hosts that traverse a shared run in opposite directions agree).
    FRAME WS03i: `holes` = the slope's notch polygons in `frame` (the material side of each run)."""
    out = []
    for c in contribs:
        p0, p1 = _line_frame_endpoints(geom, c.line_id, frame)
        out.append(replace(c, contact_intervals=tuple(exact_edge_contact_intervals(exact_zone, p0, p1, holes=holes))))
    return out


def _merged_notch_polygons(geom: EagleViewGeometry, notch_candidate: Candidate, frame):
    """FRAME WS03i (Director v2.421): the merged slope's notch / void polygons in `frame` — the same polygons its zones are clipped
    by (notch_polygon_point_ids) — so a run's material side is the governing clipped geometry, not the outer ring alone."""
    return [[tuple(float(v) for v in frame(geom.points[str(pid)])[:2]) for pid in ids]
            for ids in notch_candidate.params.get("notch_polygon_point_ids", ())]


def _merged_frame(geom: EagleViewGeometry, notch_candidate: Candidate):
    """FRAME WS03h: the merged slope's own frame, built exactly as _merged_appurtenance_net_affected_area builds it."""
    anchor_line = geom.lines[str(notch_candidate.params["anchor_line_id"])]
    frame_ids = tuple(str(pid) for pid in notch_candidate.params["frame_point_ids"])
    return mkframe_pts([geom.points[pid] for pid in frame_ids], geom.points[anchor_line.path[0]], geom.points[anchor_line.path[-1]])


def _appurtenance_edge_contributions(geom: EagleViewGeometry, host_face_id: str, zone, zone_host, label: str,
                                     confirmed_selection: Mapping[str, object], shake_measurements=None) -> Tuple[Tuple[EdgeContribution, ...], Optional[List[Edge]]]:
    """FRAME WS03h (Director v2.419; Owner rule WS-K-07): the physical edge contact of ONE appurtenance's governing cut-back —
    the exact zone it claims on its host (its clipped net zone on an unrepaired host; its exact RETAINED set beside a repair,
    so a dropped piece contacts nothing) — on every run of its host facet, measured exactly, each run carrying its contacted
    portions for the once-per-run union. On a merged host the zone is in the merged slope's frame, and a run of another member
    that the cut-back actually reaches is added. Returns (contributions, the component's per-run Edges) — or, when the package
    does not declare all-source contact or the zone carries no exact geometry, the old zero-contact contributions and None."""
    legacy = _face_edge_contributions(geom, host_face_id, (), label, shake_measurements)
    _sys_id = system_for_facet(host_face_id, confirmed_selection or {})
    _ex = getattr(zone, "exact", None) if zone is not None else None
    if zone is None and declares_all_source_edge_contact(_sys_id):
        # FRAME WS03i (Director v2.421): an item that claims NO zone (a cover-only vent, or a host already replaced) is a PROVEN
        # zero: its runs carry an EMPTY set of contacted portions, so the once-per-run union neither adds length for it nor
        # loses the portions of any other source, in any order.
        return tuple(replace(c, contact_intervals=()) for c in legacy), None
    if _ex is None or not declares_all_source_edge_contact(_sys_id):
        return legacy, None
    merged = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection) if "+" in str(zone_host) else None
    frame = _merged_frame(geom, merged) if merged is not None else geom.face_frame(host_face_id)
    _holes = _merged_notch_polygons(geom, merged, frame) if merged is not None else None   # FRAME WS03i: material side
    engine_face = geom.engine_facet(host_face_id)
    contribs: List[EdgeContribution] = []
    edges: List[Edge] = []
    seen = set()
    for line_id, (_a, _b, edge_type, total_lf) in zip(geom.faces[host_face_id].line_ids, engine_face.edges):
        seen.add(str(line_id))
        if str(edge_type).upper() == "VALLEY":
            continue
        p0, p1 = _line_frame_endpoints(geom, line_id, frame)
        ivs = tuple(exact_edge_contact_intervals(_ex, p0, p1, holes=_holes))
        lf = float(contact_interval_union((ivs,))[0])
        contribs.append(EdgeContribution(str(line_id), str(edge_type), lf, float(total_lf), label, contact_intervals=ivs))
        edges.append(Edge(str(edge_type), lf, float(total_lf)))
    if merged is not None:
        for member in merged.params["member_face_ids"]:
            for line_id in geom.faces[str(member)].line_ids:
                line = geom.lines.get(str(line_id))
                if str(line_id) in seen or line is None or str(line.type).upper() in ("VALLEY", "HIDDEN"):
                    continue
                seen.add(str(line_id))
                p0, p1 = _line_frame_endpoints(geom, line_id, frame)
                ivs = tuple(exact_edge_contact_intervals(_ex, p0, p1, holes=_holes))
                # FRAME WS03j1 (Director v2.427; WS-K-07/08): every run of the physical slope is listed, as an unsplit host lists
                # all of its runs - an untouched run carries its proven zero (empty portions), so the seam join and each run's
                # own-length tests (drip 95%) see the whole physical run, never one member's piece of it
                lf = float(contact_interval_union((ivs,))[0]) if ivs else 0.0
                contribs.append(EdgeContribution(str(line_id), str(line.type), lf, float(_length_3d([geom.points[q] for q in line.path])),
                                                 label, contact_intervals=ivs))
    return tuple(contribs), edges


def _surface_physical_edges(facet, valley_events, edge_tuples_with_ids, label: str, shake_measurements=None, notches=None) -> Tuple[List[Edge], List[EdgeContribution]]:
    # FRAME WS03j (A3): `notches` = a merged slope's real notch polygons (a declaring package's clipped zone); None = as before.
    edges: List[Edge] = []
    contribs: List[EdgeContribution] = []
    for line_id, a, b, edge_type, total_lf in edge_tuples_with_ids:
        if edge_type == "VALLEY":
            continue
        single_edge = [(a, b, edge_type, total_lf)]
        contacts = edge_contacts(facet, valley_events, single_edge, notches=notches, res=0.04, shake_measurements=shake_measurements) if valley_events else {}
        contact_lf = float(contacts.get(edge_type, (0.0, total_lf))[0])
        total = float(contacts.get(edge_type, (contact_lf, total_lf))[1])
        edges.append(Edge(edge_type, contact_lf, total))
        contribs.append(EdgeContribution(str(line_id), str(edge_type), contact_lf, total, label))
    return edges, contribs


def _facet_valley_ids(geom: EagleViewGeometry, face_id: str) -> Tuple[str, ...]:
    """Every VALLEY line bordering this facet (line ids) — for full-slope replacement."""
    return tuple(lid for lid in geom.faces[face_id].line_ids
                 if lid in geom.lines and geom.lines[lid].type.upper() == "VALLEY")


def _claim_replacement_valley_lf(geom: EagleViewGeometry, valley_id: str, claimed: set,
                                 boundary_valleys: frozenset = frozenset()) -> float:
    """The WHOLE valley on a replaced facet's perimeter is in scope (you cannot replace half a
    W-metal), independent of the user's selected_valley_ids — but claimed ONCE, deduped against any
    adjoining facet (repair or replacement) that also claims it, exactly like _claim_valley_lf_once.

    FRAME v106.4: and a SYSTEM BOUNDARY valley is claimed by NEITHER side (_system_boundary_valley_ids).
    Which side claimed first used to decide whether a boundary valley was billed at all, because one
    system's engine bills from valley_LF_in_scope and the other's does not read it."""
    if valley_id in boundary_valleys:
        return 0.0
    if valley_id in claimed or valley_id not in geom.valley_lengths:
        return 0.0
    claimed.add(valley_id)
    return float(geom.valley_lengths[valley_id])


def _replacement_facet_area(geom: EagleViewGeometry, face_id: str) -> float:
    """Whole facet, net of penetrations >= 0.5 SF. The facet's surface area is EagleView's own
    unrounded_size (equal to the facet polygon area); penetrations are the same holes every carved
    zone excludes, subtracted here so a stripped slope is NET area — consistent with every other zone
    and with the roof-area convention the diagram uses. NO waste factor is added (rule 8)."""
    face = geom.roof_faces[face_id]
    gross = float(face.unrounded_size if face.unrounded_size is not None else (face.size or 0.0))
    engine_face = geom.engine_facet(face_id)

    def _poly_area(q):
        n = len(q)
        return abs(sum(q[i][0] * q[(i + 1) % n][1] - q[(i + 1) % n][0] * q[i][1] for i in range(n))) / 2.0

    pen = sum(_poly_area(p) for p in engine_face.penetrations if _poly_area(p) >= 0.5)
    return max(gross - pen, 0.0)


def _replacement_edge_contributions(geom: EagleViewGeometry, face_id: str, label: str) -> Tuple[EdgeContribution, ...]:
    """A stripped facet contacts its WHOLE perimeter, so every non-valley edge bills at 100% contact
    through the SAME edge machinery (ridge/hip/starter/step/drip + the §6 95% run + shared-run
    dedupe). Valley edges are excluded here — VALLEY_METAL/IWS bill from valley_LF_in_scope, never
    from edge contact. This writes no new perimeter rule; it feeds the existing one the physical
    truth for a full replacement (100% contact)."""
    engine_face = geom.engine_facet(face_id)
    contribs: List[EdgeContribution] = []
    for line_id, edge in zip(geom.faces[face_id].line_ids, engine_face.edges):
        _a, _b, edge_type, total_lf = edge
        if str(edge_type).upper() == "VALLEY":
            continue
        contribs.append(EdgeContribution(str(line_id), str(edge_type), float(total_lf), float(total_lf), label))
    return tuple(contribs)


def _dedupe_edge_contributions(contribs: Sequence[EdgeContribution]) -> Tuple[EdgeContribution, ...]:
    # FRAME WS03i (Director v2.421): every run's contributions are gathered FIRST and combined once, so the answer cannot depend
    # on their order. Folding them pairwise let a contribution carrying no portions (a cover-only vent) turn the run's union into
    # the larger figure, and every later cut-back then met that figure instead of the union.
    groups: Dict[str, List[EdgeContribution]] = {}
    for contrib in contribs:
        group = groups.setdefault(contrib.line_id, [])
        prior = group[0] if group else None
        # FRAME v105.3: two facets contributing ONE edge must carry ONE roof system. If they differ, the edge is a SYSTEM
        # BOUNDARY — what it bills is each system's own termination (Joseph, 2026-11-01), which core will not guess.
        if prior is not None and prior.system_id != contrib.system_id:
            raise RegistryWiringError(
                f"FRAME: edge {contrib.line_id} is shared by facets carrying DIFFERENT roof systems "
                f"({' / '.join(sorted((prior.system_id, contrib.system_id)))}). That edge is a SYSTEM BOUNDARY: what it "
                f"bills is each system's own termination, which core will not guess. (v105.3)")
        group.append(contrib)
    by_line: Dict[str, EdgeContribution] = {}
    for line_id, group in groups.items():
        if len(group) == 1:
            by_line[line_id] = group[0]
            continue
        # FRAME WS03h (WS-K-07) / WS03i: the run's contact is the UNION of every source's contacted portions — overlaps once,
        # disjoint portions kept (neither the larger figure nor the sum). A source whose portions are EMPTY (a proven zero) adds
        # nothing; a zero-length source carrying no portions cannot add length either, so it never displaces the others'. A
        # POSITIVE source carrying no portions (today only a full-facet replacement, whose contact is the whole run) is never
        # read as zero and its location is never guessed: the run takes the larger of the union and that figure, as before, and
        # carries no portions. With no portions anywhere (every undeclared package) it is the larger figure, exactly as before.
        known = [c.contact_intervals for c in group if c.contact_intervals is not None]
        unknown = [float(c.contact_LF) for c in group if c.contact_intervals is None]
        if known:
            _u_lf, _u_iv = contact_interval_union(known)
            _pos = [v for v in unknown if v > 0.0]
            if _pos:
                _contact, _ivs = max([float(_u_lf)] + _pos), None
            else:
                _contact, _ivs = float(_u_lf), tuple(_u_iv)
        else:
            _contact, _ivs = max(unknown), None
        by_line[line_id] = EdgeContribution(
            line_id=line_id,
            edge_type=group[0].edge_type,
            contact_LF=_contact,
            edge_total_LF=max(c.edge_total_LF for c in group),
            component=";".join(sorted({part for c in group for part in c.component.split(";")})),
            system_id=group[0].system_id,
            contact_intervals=_ivs,
        )
    return tuple(sorted(by_line.values(), key=lambda c: _id_sort_key(c.line_id)))



def _appurtenance_union_affected_area(geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids):
    """The appurtenance's affected AREA under the union-not-sum rule (v56 transitions, v62 replacement).

    A cover that does not carve contributes 0. On a REPLACED facet the whole facet is already 100%
    scoped, so the footprint is UNIONED in and adds NO area (0) and NO shakes — exactly like a
    transition band unioned into a valley zone. Crucially this zeros only `iface.affected_SF` (the
    shake/felt driver); the Appurt's OWN affected_SF (built from the candidate) still drives APPURT_IWS
    and the material line, so a box vent on a stripped slope still bills its vent and its deck-level
    IWS. On a repair facet only the increment beyond the repair zone counts; otherwise the full
    footprint counts.

    FRAME AP-01b r2: the assembly now calls _claim_appurtenance_union_area (this answer, net of cells an earlier
    distinct appurtenance on the same host already counted). This single-item answer is kept, delegating to the one
    zone function, so the two can never disagree."""
    return _appurtenance_union_affected_zone(geom, host_face_id, candidate, confirmed_selection, carves,
                                             replaced_ids, repair_facet_ids)[0]


def _appurtenance_union_affected_zone(geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids):
    """The same answer as _appurtenance_union_affected_area, with its zone: (area, zone or None, gx, gy, zone host).

    None means the appurtenance carves nothing (a cover, or a replaced host) and claims no cells (FRAME AP-01b r2)."""
    if not carves or host_face_id in replaced_ids:
        return 0.0, None, None, None, host_face_id
    if host_face_id in repair_facet_ids:
        return _appurtenance_net_affected_area(geom, host_face_id, candidate, confirmed_selection)
    return _appurtenance_affected_area(geom, host_face_id, candidate, confirmed_selection)


def _claim_appurtenance_union_area(claimed, geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids, zone_out=None):
    """FRAME AP-01b r2 (O1): this appurtenance's affected area NET OF the cells an earlier distinct appurtenance on the
    same host already counted, recording its own cells as counted. The only call site for an appurtenance
    component's affected_SF, so the host's sum is the union (geometry_core.union_increment).
    FRAME WS03h: `zone_out` (a dict) receives the claimed zone and its host key — the cut-back its edge contact is read from."""
    area, zone, gx, gy, zone_host = _appurtenance_union_affected_zone(
        geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids)
    if zone_out is not None:
        zone_out["zone"], zone_out["zone_host"] = zone, zone_host
    if zone is None:
        return float(area)
    key = str(zone_host)
    _inc, inc_area, claimed[key] = union_increment(claimed.get(key), zone, gx, gy, area)
    return float(inc_area)


# The types page 2 lets the user link as one physical object (page2.html LINKABLE_TYPES; parity pinned by
# ap01b_overlap_multi_host_regression). A hand row of any other type is never a group member, whatever `group` a
# crafted or legacy payload carries — so this correction does not widen linking (OBS-AP04a-1 stays the owner's).
_PAGE2_LINKABLE_KIND_LABELS = frozenset({"CHIMNEY", "SKYLIGHT", "OTHER"})


def _user_marker_place(row: Mapping[str, object]):
    """FRAME WS03j10 (Owner decision R3): a hand-placed item's PLACE on the roof - its host facet and its exact centre in the facet's
    own frame. Two items with one place are on top of each other, whatever their type, size or link; nearby centres, overlapping
    repair zones, zero incremental area and shared flashing groups are never read as one place. None = no usable place."""
    import math
    try:
        pos = row.get("position")
        if not isinstance(pos, Mapping):
            return None
        x, y = float(pos["x"]), float(pos["y"])
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        return (str(row.get("host_facet_id")), x, y)
    except (KeyError, TypeError, ValueError):
        return None


def _ws11_real_link_groups(xml_rows, user_rows) -> set:
    """FRAME WS03j11 (Director v2.448 B): the group ids that are REAL links. Page 2's producer (userAppRowsForEngine) sends
    group = groupIdOf(designator) || designator, so every unlinked marker carries its own designator as a default, and
    linkMarkers writes one id to EVERY member of a link. A group id is therefore a membership only when two or more distinct
    records carry it (hand-placed markers by designator, XML penetrations by id, an XML row's own id being its default group);
    a default alone, or an id no other record carries, links nothing and reads exactly like an absent group."""
    holders: Dict[str, set] = {}
    for r in xml_rows or ():
        try:
            m = _as_mapping(r); pen = str(m.get("penetration_face_id") or "")
        except Exception:
            continue
        g = m.get("group", pen)
        if g not in (None, "") and pen:
            holders.setdefault(str(g), set()).add(("xml", pen))
    for i, r in enumerate(user_rows or ()):
        try:
            m = _as_mapping(r)
        except Exception:
            continue
        g = m.get("group")
        if g not in (None, ""):
            holders.setdefault(str(g), set()).add(("user", str(m.get("designator") or m.get("label") or f"row {i + 1}")))
    return {g for g, h in holders.items() if len(h) >= 2}


def _ws11_operation_signature(row: Mapping[str, object]) -> tuple:
    """FRAME WS03j11 (Director v2.448 B): _user_marker_operation with the skylight's operation read through the registry
    (shared_category_registry.skylight_operation: RESET = D&R = DR = DETACH_AND_RESET ...), so only PROVEN equivalents are
    equal. An unknown or unstated skylight operation keeps its own raw value, so it never equals a stated one."""
    op = dict(_user_marker_operation(row))
    from shared_category_registry import skylight_operation as _sky_op
    norm = _sky_op(row)
    if norm is not None:
        op["operation"] = ("SKYLIGHT", norm)
    elif op.get("operation") is not None:
        op["operation"] = ("RAW", str(op["operation"]).strip().upper())
    return tuple(sorted((k, repr(v)) for k, v in op.items()))


def _ws11_xml_openings(geom, xml_rows):
    """FRAME WS03j11 (Director v2.448 A): each SELECTED XML opening as (host, centre x, centre y, id, kind, group) in its host
    facet's own frame - EagleViewGeometry.penetration_appurtenance_for_face, the established centre (the penetration polygon's
    box centre in face_frame, the same facet_basis.facet_frame_axes / anchor rule that page 2's tap and every hand-placed
    position use). One record per penetration id and host, so a repeated record of one opening counts once. A row whose host
    or centre cannot be established is skipped here (nothing is inferred; the existing route reports it)."""
    out: Dict[Tuple[str, str], tuple] = {}
    if geom is None:
        return []
    for r in xml_rows or ():
        try:
            m = _as_mapping(r)
            pen = str(m["penetration_face_id"])
            host = str(m.get("host_face_id") or _host_face_for_penetration(geom, pen))
            c = geom.penetration_appurtenance_for_face(host, pen)
            cx, cy = float(c["cx"]), float(c["cy"])
        except Exception:
            continue
        kind = str(m.get("kind_label") or "CHIMNEY").strip().upper()     # the assembly's own unlabelled default
        g = m.get("group", pen)
        out.setdefault((pen, host), (host, cx, cy, pen, kind, (str(g) if g not in (None, "") else None)))
    return list(out.values())


def _ws11_markers_at_places(geom, xml_rows, rows):
    """FRAME WS03j11 (Director v2.448; Owner decision R3) - (kept hand-placed rows, holds). WS03j10's rule, all markers at one
    place compared together in any order, with two corrections:
    B - links are read as page 2 produces them (_ws11_real_link_groups): a default group is no link, so repeated copies of one
      intent are one item with no hold; the copy that is a real member is kept when one is (else the lowest designator); two
      real groups claiming one intent at one place stay a conflict. Skylight operations compare through the registry aliases.
    A - a hand-placed OPENING (a registry penetration type, APPURTENANCE_TYPES; any shape the engine supports) at the established
      centre of a SELECTED XML opening on the same host (_ws11_xml_openings) is on top of it - whatever the two kinds or sizes,
      repair event or not - unless it is the SAME kind and a real member of the XML opening's own link (page 2's "same physical
      item"), which keeps its existing meaning. Centres are compared in that one host frame, to floating-point identity only
      (_COVER_TOL_FT, 1e-6 ft): no proximity threshold, no overlap, group, zero-area or screen-coordinate test. OTHER and
      non-opening items get no XML rule (no new policy); unselected XML openings are not read.
    One hold per conflicting place names the host and every entry; every entry is kept as entered (XML rows are not touched);
    export stays blocked until one is moved, corrected or removed. No override, winner, relocation or deletion."""
    from appurtenance_types import APPURTENANCE_TYPES as _APT
    real = _ws11_real_link_groups(xml_rows, rows)
    places: Dict[Tuple[str, float, float], List[Tuple[int, Mapping[str, object], tuple, Optional[str]]]] = {}
    keep: set = set()
    seen_sig: set = set()
    for i, it in enumerate(rows):
        try:
            m = _as_mapping(it)
            place = _user_marker_place(m)
        except Exception:
            m, place = None, None
        if place is None:
            try:
                sig = repr(sorted(_as_mapping(it).items()))
            except Exception:
                sig = None
            if sig is None or sig not in seen_sig:
                keep.add(i)
                if sig is not None:
                    seen_sig.add(sig)
            continue
        intent = (str(m.get("kind_label") or "OTHER").strip().upper(), str(m.get("other_category") or ""),
                  _ws11_operation_signature(m))
        grp = m.get("group")
        grp = str(grp) if grp not in (None, "") and str(grp) in real else None
        places.setdefault(place, []).append((i, m, intent, grp))
    def _name(m, i):
        return str(m.get("designator") or m.get("label") or f"row {i + 1}")
    # A: the selected XML openings under each hand-placed place
    xml = [x for x in _ws11_xml_openings(geom, xml_rows) if x[4] in _APT]
    under: Dict[Tuple[str, float, float], List[tuple]] = {}
    for place, items in places.items():
        for x in xml:
            if x[0] != place[0] or abs(x[1] - place[1]) > _COVER_TOL_FT or abs(x[2] - place[2]) > _COVER_TOL_FT:
                continue
            hits = [it for it in items if it[2][0] in _APT
                    and str(it[1].get("shape") or it[1].get("appurtenance_shape") or "point").lower() in ("dimensioned", "point")
                    and not (it[2][0] == x[4] and it[3] is not None and it[3] == x[5] and x[5] in real)]
            if hits:
                under.setdefault(place, []).append(x)
    holds = []
    for place, items in places.items():
        by_intent: Dict[tuple, List[Tuple[int, Mapping[str, object], tuple, Optional[str]]]] = {}
        for x in items:
            by_intent.setdefault(x[2], []).append(x)
        reps, two_groups = [], False
        for intent, its in by_intent.items():
            groups = sorted({x[3] for x in its if x[3] is not None})
            if len(groups) >= 2:
                two_groups = True
                for g in groups:
                    reps.append(min((x for x in its if x[3] == g), key=lambda x: (_name(x[1], x[0]), x[0])))
            else:
                pool = [x for x in its if x[3] is not None] or its
                reps.append(min(pool, key=lambda x: (_name(x[1], x[0]), x[0])))
        keep.update(x[0] for x in reps)
        xs = under.get(place, [])
        if len(reps) < 2 and not xs:
            continue
        host = place[0]
        entries = "; ".join(sorted(
            [f"XML {x[4].lower()} {x[3]}" for x in xs]
            + [f"{('hand-placed ' if xs else '')}{intent[0].lower()} {', '.join(sorted(_name(x[1], x[0]) for x in its))}"
               for intent, its in by_intent.items()]))
        kinds = {x[2][0] for x in reps}
        if xs or len(kinds) > 1:
            holds.append((host, "user_appurtenance", "USER APPURTENANCE items on top of each other",
                          f"{'Items' if xs else 'Hand-placed items'} on {host} sit directly on top of each other (the same centre): "
                          f"{entries}. Two openings cannot occupy one place, so this is not a valid estimate. "
                          f"{'Every entry is' if xs else 'Both are'} kept as entered and nothing exports until one is moved, "
                          f"corrected or removed (Owner decision R3, Director v2.446 / v2.448)."))
        else:
            fields = sorted({k for a in reps for b in reps for k, va in _user_marker_operation(a[1]).items()
                             if _user_marker_operation(b[1]).get(k) != va
                             and not (k == "operation" and _ws11_operation_signature(a[1]) == _ws11_operation_signature(b[1]))})
            if two_groups:
                fields.append("linked group")
            holds.append((host, "user_appurtenance", "USER APPURTENANCE identity uncertain",
                          f"Hand-placed {next(iter(kinds)).lower()} markers on {host} are centred at the same place but disagree on "
                          f"{', '.join(fields) or 'their details'}: {entries}. FRAME cannot tell whether this is one item entered "
                          f"twice or separate items, so it keeps one of each as entered and does not export until they are "
                          f"corrected or removed (Director v2.444 / v2.446 / v2.448)."))
    return [it for i, it in enumerate(rows) if i in keep], holds


def _user_marker_identity(row: Mapping[str, object]):
    """FRAME WS03j9 (Director v2.444 C): a hand-placed marker's PHYSICAL place - host facet, type, shape and centre (facet-local
    position). None when the row does not state a usable place (it then keeps the identical-row rule). Label, designator, group,
    area and zero SF are never part of it."""
    import math
    try:
        pos = row.get("position")
        if not isinstance(pos, Mapping):
            return None
        x, y = float(pos["x"]), float(pos["y"])
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        return ("USER", str(row.get("kind_label") or "OTHER").strip().upper(), str(row.get("host_facet_id")),
                str(row.get("other_category") or ""), x, y)
    except (KeyError, TypeError, ValueError):
        return None


def _user_marker_operation(row: Mapping[str, object]) -> dict:
    """FRAME WS03j9 (Director v2.444 C): what a marker at its place asks for - its shape and size, class, contact, operation and
    whether it is a repair event. Two rows at one place that agree on all of it are one item entered twice."""
    shape = str(row.get("shape") or row.get("appurtenance_shape") or "point").lower()
    def _num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return v
    return {"shape": shape, "width": _num(row.get("width")) if shape == "dimensioned" else None,
            "height": _num(row.get("height")) if shape == "dimensioned" else None, "size_class": row.get("size_class"),
            "contacted": row.get("contacted"), "repair_event": bool(row.get("repair_event", True)),
            "operation": row.get("operation") or row.get("skylight_operation") or row.get("power_vent_operation"),
            "other_label": row.get("other_label")}


def _user_appurtenance_group(row, user_index) -> str:
    """A hand-placed marker's physical-object identity (FRAME AP-01b r2, G1b): the page 2 link when one is sent for
    a linkable type, else the old designator/label identity, else its own position in the list."""
    keys = ("group", "designator", "label")
    if str(row.get("kind_label") or "").strip().upper() not in _PAGE2_LINKABLE_KIND_LABELS:
        keys = ("designator", "label")
    for key in keys:
        v = row.get(key)
        if v not in (None, ""):
            return str(v)
    return f"user#{int(user_index)}"


def _appurtenance_net_affected_area(geom: EagleViewGeometry, host_face_id: str, candidate: Candidate, confirmed_selection: Mapping[str, object]):
    shake_measurements = _facet_geometry_profile(host_face_id, confirmed_selection)   # FRAME ARC-06a (B1)
    merged_candidate = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection)
    if merged_candidate is not None:
        return _merged_appurtenance_net_affected_area(geom, merged_candidate, candidate, confirmed_selection)

    engine_face = geom.engine_facet(host_face_id)
    repair_events = []
    for item in confirmed_selection.get("single_valley_repairs", ()):
        row = _as_mapping(item)
        if str(row["face_id"]) == host_face_id:
            repair_events.append(geom.valley_event_for_face(host_face_id, str(row["valley_id"])))
    for item in confirmed_selection.get("multi_valley_facets", ()):
        row = _as_mapping(item)
        if str(row["face_id"]) == host_face_id:
            repair_events.extend(geom.valley_event_for_face(host_face_id, str(v)) for v in row.get("valley_ids", ()))

    _per_app, _app_area, app_zone, gx, gy = affected_area(
        engine_face.facet,
        [],
        appurtenances=[dict(candidate.params["appurtenance_geometry"])],
        facet_system_id=system_for_facet(host_face_id, confirmed_selection or {}),   # FRAME v106.6c
        penetrations=appurtenance_zone_holes(candidate.params["appurtenance_geometry"], _penetrations_with_user_footprints(geom, confirmed_selection, host_face_id), system_for_facet(host_face_id, confirmed_selection or {})),  # FRAME v103 / WS03d (D2)
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    if not repair_events:
        return float(_app_area), app_zone, gx, gy, host_face_id
    _per_repair, _repair_area, repair_zone, _gx, _gy = affected_area(
        engine_face.facet,
        repair_events,
        penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, host_face_id),
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
    net_raw = (np.asarray(app_zone, bool) & ~np.asarray(repair_zone, bool))
    net_zone = _filter_subshake_components(net_raw, gx, gy)
    # FRAME WS03d (Director v2.406 D2/D3): the net AREA is the exact union increment — area(appurtenance U repairs) less
    # area(repairs), on the same holes. FRAME WS03e (Director v2.408 B1 IQA4-D3a): the sub-shake drop is decided on the EXACT
    # connected components of that physical remainder (geometry_core.exact_kept_remainder_area: shared positive-length
    # boundary = connected, exact area >= one shake kept, equality kept); the raster filter above is DISPLAY only and no raster
    # count or classification reaches the billed figure. The raster formula below stays only for a zone that carries no exact
    # geometry (a valley package declaring no exact band: none today).
    _per_u, _union_area, _union_zone, _ugx, _ugy = affected_area(
        engine_face.facet,
        repair_events,
        appurtenances=[dict(candidate.params["appurtenance_geometry"])],
        facet_system_id=system_for_facet(host_face_id, confirmed_selection or {}),
        penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, host_face_id),
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    _ex_u, _ex_r = getattr(_union_zone, "exact", None), getattr(repair_zone, "exact", None)
    if _ex_u is not None and _ex_r is not None:
        # FRAME WS03f (Director v2.410 IQA5-B1): the display mask also CARRIES the exact retained set (the kept components,
        # possibly empty), so the host's later claim (union_increment) owns and bills that set — never the cells.
        _kept, _marks, _retained = exact_retained_remainder(_ex_u, _ex_r, _ONE_SHAKE_SF)
        return float(_kept), with_exact(net_zone, _retained), gx, gy, host_face_id
    _dropped = float(net_raw.sum() - net_zone.sum()) * cell
    return float(max(float(_union_area) - float(_repair_area) - _dropped, 0.0)), net_zone, gx, gy, host_face_id


def _merged_appurtenance_net_affected_area(geom: EagleViewGeometry, notch_candidate: Candidate, appurtenance_candidate: Candidate, confirmed_selection: Mapping[str, object]):
    shake_measurements = _members_geometry_profile(notch_candidate.params["member_face_ids"], confirmed_selection,
                                                   "an appurtenance carve on a merged slope")   # FRAME ARC-06a (B1)
    anchor_line = geom.lines[str(notch_candidate.params["anchor_line_id"])]
    frame_ids = tuple(str(pid) for pid in notch_candidate.params["frame_point_ids"])
    frame = mkframe_pts(
        [geom.points[pid] for pid in frame_ids],
        geom.points[anchor_line.path[0]],
        geom.points[anchor_line.path[-1]],
    )
    facet = [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in notch_candidate.params["merged_facet_point_ids"]]
    notches = [
        [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in notch_ids]
        for notch_ids in notch_candidate.params["notch_polygon_point_ids"]
    ]
    pens = []
    # FRAME WS03j1 (Director v2.427): the openings are chosen exactly as on a single host (_opening_pens on the polygons): a package
    # that nets EVERY opening (WS03d D2) keeps a point item's own small opening, which the parser's rounded size reports as 0 and
    # which this filter used to drop (the +0.25 SF of a 0.5 x 0.5 pipe on every merged-slope carve). Other packages: unchanged.
    _net_all = declares_net_of_all_openings(system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                                              "an appurtenance carve on a merged slope"))
    for member_face_id in notch_candidate.params["member_face_ids"]:
        member_face = geom.faces.get(str(member_face_id))
        for child_id in (member_face.children if member_face else []):
            pen_face = geom.penetration_faces.get(child_id)
            if pen_face is not None and (getattr(pen_face, "size", 0) > 0 or _net_all):
                pens.append([tuple(float(v) for v in frame(geom.points[pid])) for pid in geom.ordered_face_point_ids(child_id)])
    pens.extend(_user_footprints_for_merged_members(geom, confirmed_selection, notch_candidate.params["member_face_ids"], frame))
    _msys = system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                              "an appurtenance carve on a merged slope")   # FRAME WS03d (D2)
    holes = _opening_pens(pens, _msys)
    app = _candidate_appurtenance_geometry_in_frame(geom, appurtenance_candidate, frame)
    _per_app, _app_area, app_zone, gx, gy = affected_area(
        facet, [], notches=notches, appurtenances=[app], penetrations=appurtenance_zone_holes(app, holes, _msys), return_zone=True,  # FRAME v103 / WS03d
        facet_system_id=system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                          "an appurtenance carve on a merged slope"),   # FRAME v106.6c: a point zone is not carved by its own hole
        shake_measurements=shake_measurements
    )

    member_set = {str(v) for v in notch_candidate.params.get("member_face_ids", ())}
    repair_masks = []
    _all_repair_events = []                                         # FRAME WS03d (D2/D3)
    for item in confirmed_selection.get("notch_repairs", ()):
        row = _as_mapping(item)
        if {str(v) for v in row.get("member_face_ids", ())} == member_set:
            valley_ids = tuple(str(v) for v in row.get("valley_ids", notch_candidate.params["bordering_valley_line_ids"]))
            valley_events = [_valley_event_for_notch(geom, notch_candidate, frame, facet, valley_id) for valley_id in valley_ids]
            _per_r, _area_r, z_r, _gx, _gy = affected_area(
                facet, valley_events, notches=notches, penetrations=holes, return_zone=True,
                shake_measurements=shake_measurements
            )
            repair_masks.append(np.asarray(z_r, bool))
            _all_repair_events.extend(valley_events)
    if not repair_masks:
        return float(_app_area), app_zone, gx, gy, "+".join(str(v) for v in notch_candidate.params["member_face_ids"])
    repair_union = np.logical_or.reduce(repair_masks)
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
    net_raw = (np.asarray(app_zone, bool) & ~repair_union)
    net_zone = _filter_subshake_components(net_raw, gx, gy)
    # FRAME WS03d (Director v2.406 D2/D3): exact union increment over the union of the repairs, on the same holes. FRAME WS03e
    # (Director v2.408 B1 IQA4-D3a): the sub-shake drop is decided on the EXACT connected components of that remainder (as the
    # single-facet twin above); the raster filter is DISPLAY only; the raster formula stays only for a zone with no exact geometry.
    _fsys = system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                              "an appurtenance carve on a merged slope")
    _p_r, _rep_union_area, _rep_union_zone, _rgx, _rgy = affected_area(facet, _all_repair_events, notches=notches, penetrations=holes,
                                                                     return_zone=True, shake_measurements=shake_measurements)
    _p_u, _all_union_area, _all_union_zone, _ugx, _ugy = affected_area(facet, _all_repair_events, notches=notches, appurtenances=[app],
                                                                     penetrations=holes, facet_system_id=_fsys, return_zone=True,
                                                                     shake_measurements=shake_measurements)
    _ex_u, _ex_r = getattr(_all_union_zone, "exact", None), getattr(_rep_union_zone, "exact", None)
    if _ex_u is not None and _ex_r is not None:
        # FRAME WS03f (IQA5-B1): the exact retained set rides on the display mask (as the single-facet twin above).
        _kept, _marks, _retained = exact_retained_remainder(_ex_u, _ex_r, _ONE_SHAKE_SF)
        return float(_kept), with_exact(net_zone, _retained), gx, gy, "+".join(str(v) for v in notch_candidate.params["member_face_ids"])
    _dropped = float(net_raw.sum() - net_zone.sum()) * cell
    return (float(max(float(_all_union_area) - float(_rep_union_area) - _dropped, 0.0)), net_zone, gx, gy,
            "+".join(str(v) for v in notch_candidate.params["member_face_ids"]))

def _appurtenance_affected_area(geom: EagleViewGeometry, host_face_id: str, candidate: Candidate, confirmed_selection: Mapping[str, object] | None = None):
    shake_measurements = _facet_geometry_profile(host_face_id, confirmed_selection or {})   # FRAME ARC-06a (B1)
    merged_candidate = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection)
    if merged_candidate is not None:
        return _merged_appurtenance_affected_area(geom, merged_candidate, candidate, confirmed_selection or {})

    engine_face = geom.engine_facet(host_face_id)
    _per_event, area, zone, gx, gy = affected_area(
        engine_face.facet,
        [],
        appurtenances=[dict(candidate.params["appurtenance_geometry"])],
        facet_system_id=system_for_facet(host_face_id, confirmed_selection or {}),   # FRAME v106.6c
        penetrations=appurtenance_zone_holes(candidate.params["appurtenance_geometry"], _penetrations_with_user_footprints(geom, confirmed_selection or {}, host_face_id), system_for_facet(host_face_id, confirmed_selection or {})),  # FRAME v103 / WS03d (D2)
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    return float(area), zone, gx, gy, host_face_id


def _merged_candidate_for_member_face(geom: EagleViewGeometry, face_id: str, confirmed_selection=None) -> Candidate | None:
    for candidate in emit_merged_slope_candidates(geom):
        if str(face_id) in {str(v) for v in candidate.params.get("member_face_ids", ())}:
            # FRAME WS03j1 (WS-K-08): a plain split hosts a carve as one slope only for a declaring single covering
            return candidate if merged_candidate_is_one_slope(candidate, confirmed_selection) else None
    return None


def _merged_appurtenance_affected_area(geom: EagleViewGeometry, notch_candidate: Candidate, appurtenance_candidate: Candidate, confirmed_selection: Mapping[str, object] | None = None):
    shake_measurements = _members_geometry_profile(notch_candidate.params["member_face_ids"], confirmed_selection,
                                                   "an appurtenance carve on a merged slope")   # FRAME ARC-06a (B1)
    anchor_line = geom.lines[str(notch_candidate.params["anchor_line_id"])]
    frame_ids = tuple(str(pid) for pid in notch_candidate.params["frame_point_ids"])
    frame = mkframe_pts(
        [geom.points[pid] for pid in frame_ids],
        geom.points[anchor_line.path[0]],
        geom.points[anchor_line.path[-1]],
    )
    facet = [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in notch_candidate.params["merged_facet_point_ids"]]
    notches = [
        [tuple(float(v) for v in frame(geom.points[str(pid)])) for pid in notch_ids]
        for notch_ids in notch_candidate.params["notch_polygon_point_ids"]
    ]
    pens = []
    # FRAME WS03j1 (Director v2.427): the openings are chosen exactly as on a single host (_opening_pens on the polygons): a package
    # that nets EVERY opening (WS03d D2) keeps a point item's own small opening, which the parser's rounded size reports as 0 and
    # which this filter used to drop (the +0.25 SF of a 0.5 x 0.5 pipe on every merged-slope carve). Other packages: unchanged.
    _net_all = declares_net_of_all_openings(system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                                              "an appurtenance carve on a merged slope"))
    for member_face_id in notch_candidate.params["member_face_ids"]:
        member_face = geom.faces.get(str(member_face_id))
        for child_id in (member_face.children if member_face else []):
            pen_face = geom.penetration_faces.get(child_id)
            if pen_face is not None and (getattr(pen_face, "size", 0) > 0 or _net_all):
                pens.append([tuple(float(v) for v in frame(geom.points[pid])) for pid in geom.ordered_face_point_ids(child_id)])
    pens.extend(_user_footprints_for_merged_members(geom, confirmed_selection or {}, notch_candidate.params["member_face_ids"], frame))
    _msys = system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                              "an appurtenance carve on a merged slope")   # FRAME WS03d (D2)
    app = _candidate_appurtenance_geometry_in_frame(geom, appurtenance_candidate, frame)
    _per_event, area, zone, gx, gy = affected_area(
        facet,
        [],
        notches=notches,
        appurtenances=[app],
        facet_system_id=system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                          "an appurtenance carve on a merged slope"),   # FRAME v106.6c
        penetrations=appurtenance_zone_holes(app, _opening_pens(pens, _msys), _msys),  # FRAME v103 / WS03d (D2): the package decides
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    return float(area), zone, gx, gy, "+".join(str(v) for v in notch_candidate.params["member_face_ids"])


def _penetrations_with_user_footprints(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object], face_id: str):
    """Return XML dimensional penetrations plus confirmed user dimensioned footprint holes in facet-local frame."""
    engine_face = geom.engine_facet(str(face_id))
    _sid = system_for_facet(str(face_id), confirmed_selection or {})   # FRAME WS03d (D2): the facet's own package decides
    pens = list(_opening_pens(engine_face.penetrations, _sid))
    pens.extend(_user_footprints_for_face(confirmed_selection, str(face_id)))
    return _opening_pens(pens, _sid)


def _user_footprints_for_face(confirmed_selection: Mapping[str, object], face_id: str):
    out = []
    for item in confirmed_selection.get("user_appurtenance_repairs", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        if str(row.get("host_facet_id")) != str(face_id):
            continue
        poly = _user_footprint_polygon_local(row)
        if poly is not None:
            out.append(poly)
    return out


def _user_footprints_for_merged_members(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object], member_face_ids, frame):
    member_set = {str(v) for v in member_face_ids}
    out = []
    for item in confirmed_selection.get("user_appurtenance_repairs", ()):  # type: ignore[union-attr]
        row = _as_mapping(item)
        host_face_id = str(row.get("host_facet_id"))
        if host_face_id not in member_set:
            continue
        poly = _user_footprint_polygon_local(row)
        if poly is None:
            continue
        transformed = []
        for x, y in poly:
            pt3 = _face_local_point_to_3d(geom, host_face_id, float(x), float(y))
            transformed.append(tuple(float(v) for v in frame(pt3)))
        out.append(transformed)
    return out


def _user_footprint_polygon_local(row: Mapping[str, object]):
    """Raw dimensioned user footprint (not the 21in band) as a facet-local hole polygon."""
    shape = str(row.get("shape") or row.get("appurtenance_shape") or "point").lower()
    if shape != "dimensioned":
        return None
    position = row.get("position")
    if not isinstance(position, Mapping):
        return None
    try:
        cx = float(position["x"]); cy = float(position["y"])
        w = float(row.get("width", 0.0)); h = float(row.get("height", 0.0))
    except (TypeError, ValueError, KeyError):
        return None
    if not (w > 0 and h > 0 and w * h >= _DIM_MIN_SF):
        return None
    hw = w / 2.0; hh = h / 2.0
    return [(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)]


def _user_appurtenance_candidate_from_row(row: Mapping[str, object],
                                          confirmed_selection: Mapping[str, object] | None = None) -> Candidate:
    # FRAME v106.6c: the selection is needed to route this row's zone by the HOST FACET's covering.
    # It defaults to None so the signature stays additive, and None resolves exactly as before:
    # system_for_facet falls through to the predominant system, then to the sole registered one.
    host_face_id = str(row["host_facet_id"])
    position = row.get("position")
    if not isinstance(position, Mapping):
        raise ValueError("user appurtenance requires position {x, y}")
    x = float(position["x"])
    y = float(position["y"])
    shape = str(row.get("shape") or row.get("appurtenance_shape") or "point").lower()
    if shape == "dimensioned":
        w = float(row.get("width", 0.0))
        h = float(row.get("height", 0.0))
        if not (w > 0 and h > 0):
            raise ValueError("dimensioned user appurtenance requires positive width and height")
        app_geom = {"cx": x, "cy": y, "w": w, "h": h, "kind": "dimensioned"}
    elif shape == "point":
        app_geom = {"cx": x, "cy": y, "kind": "point"}
    else:
        raise ValueError(f"unknown user appurtenance shape {shape!r}")
    return Candidate(
        kind="appurtenance",
        source_ids=(str(row.get("designator") or row.get("label") or "user"),),
        origin="user",
        confirmed=False,
        params={
            "host_facet_id": host_face_id,
            "position": {"x": x, "y": y},
            "width": app_geom.get("w"),
            "height": app_geom.get("h"),
            "appurtenance_shape": shape,
            # FRAME v102/v106.6g: the TYPE decides the zone, by its FLASHING METHOD and by nothing else.
            # A base-flashed type becomes a point carrying its own STANDARD FLASHING BASE, to which the
            # package adds its base allowance - not the 21" curb zone an earlier comment here named, and not
            # the declared shape. Everything else keeps app_geom exactly as built above (geometry_core).
            # The row's other_category is passed because a row saying OTHER names its real thing there, and
            # some categories (VENT_CAP) are reachable ONLY that way.
            "appurtenance_geometry": appurtenance_zone_geometry(
                app_geom, row.get("kind_label") or "OTHER",
                row.get("other_category")),   # FRAME v106.6g: routed by TYPE; no clearance resolved here
            "kind_label": str(row.get("kind_label") or "OTHER"),
            "designator": str(row.get("designator") or row.get("label") or "user"),
        },
    )


def _candidate_appurtenance_geometry_in_frame(geom: EagleViewGeometry, candidate: Candidate, frame) -> Mapping[str, float | str]:
    params = candidate.params
    if params.get("penetration_face_id"):
        # A merged plane re-measures the penetration in its own frame (always "dimensioned"). FRAME v102: the
        # candidate's geometry was routed BY TYPE where it was built, so a point-routed penetration keeps the
        # point zone here too — the type decides, never this re-measurement.
        app = _appurtenance_geometry_in_frame(geom, str(params["penetration_face_id"]), frame)
        # FRAME v106.6g: `app` here is a FRESH re-measurement of the penetration face, not the routed
        # candidate geometry, so spreading it carries none of the routing. The TYPE's standard flashing base
        # has to be taken from the routed geometry explicitly. QA swept for this pattern, saw this line, and
        # judged it safe because it spreads a dict - the dict it spreads is the wrong one. Yager's F71 on the
        # merged plane read 3.0976 SF, the bare clearance square, until this carried the base.
        _routed = params.get("appurtenance_geometry") or {}
        if _routed.get("kind") == "point":
            _out = {**app, "kind": "point"}
            if _routed.get("standard_base_in") is not None:
                _out["standard_base_in"] = float(_routed["standard_base_in"])
            return _out
        return app
    app = params.get("appurtenance_geometry")
    if not isinstance(app, Mapping):
        raise ValueError("appurtenance candidate missing appurtenance_geometry")
    host_face_id = str(params["host_facet_id"])
    center = _face_local_point_to_3d(geom, host_face_id, float(app["cx"]), float(app["cy"]))
    cx, cy = (float(v) for v in frame(center))
    if app.get("kind") == "point":
        # FRAME v106.6g: the TYPE's standard flashing base travels with the zone, so it must survive being
        # rebuilt in a facet frame. Dropping it silently reverts a merged-plane vent to the bare clearance
        # square - Yager's F71 read 3.0976 SF instead of 3.3856 until this line carried it. Same shape as
        # v106.6d's shared_edge_ft carry-through: a reader that reconstructs a record loses every field it
        # does not name.
        _out = {"cx": cx, "cy": cy, "kind": "point"}
        if app.get("standard_base_in") is not None:
            _out["standard_base_in"] = float(app["standard_base_in"])
        return _out
    return {"cx": cx, "cy": cy, "w": float(app["w"]), "h": float(app["h"]), "kind": "dimensioned"}


def _face_local_point_to_3d(geom: EagleViewGeometry, face_id: str, x_local: float, y_local: float):
    face = geom.faces[str(face_id)]
    point_ids = geom.ordered_face_point_ids(str(face_id))
    # FRAME v105.2: THE ONE anchor rule (eave, else ridge, else the first edge) — the rule every producer of
    # facet-local coordinates uses (face_frame, engine_facet, the layout's affine, page 2's tap). This reader used
    # EAVE-else-first, which mirrored a hand-placed point on a facet with a ridge and no eave.
    anchor_line_id = _frame_anchor_line(face.line_ids, geom.lines)
    anchor_path = geom.lines[anchor_line_id].path
    # FRAME v105.1: THE ONE fall-line basis (facet_basis.facet_frame_axes), flat facets included.
    origin, x_axis, up = facet_frame_axes([geom.points[pid] for pid in point_ids],
                                          geom.points[anchor_path[0]], geom.points[anchor_path[-1]])
    return origin + float(x_local) * x_axis + float(y_local) * up


def _appurtenance_geometry_in_frame(geom: EagleViewGeometry, penetration_id: str, frame) -> Mapping[str, float | str]:
    pts = [np.array(frame(geom.points[pid]), dtype=float) for pid in geom.ordered_face_point_ids(penetration_id)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {
        "cx": float((min(xs) + max(xs)) / 2.0),
        "cy": float((min(ys) + max(ys)) / 2.0),
        "w": float(max(xs) - min(xs)),
        "h": float(max(ys) - min(ys)),
        "kind": "dimensioned",
    }


def _group_shared_edge_ft(geom, row, penetration_id, host_face_id, confirmed_selection, user_index=None) -> float:
    """How much of THIS marker's perimeter is the cut line EagleView made, not a chase wall (FRAME v106.6d).

    Summed over this marker's group-mates on ADJACENT facets, because one object may cross more than one
    ridge: a three-member chain A-B-C charges A for its overlap with B, C for its overlap with B, and B for
    both — so every cut line is charged exactly twice, once from each side, which is exactly how many
    phantom walls the split created.

    Only a LINKED group is corrected. The group id comes from the user's "Same physical item as..." link on
    page 2, the same authority that already decides the flashing dedupe, and an unlinked marker's group
    defaults to its own penetration id — so it has no mates and is corrected by nothing. Two separate
    chimneys either side of a ridge really do have four walls each."""
    # NO early return for "gid == own penetration id". It would be redundant under page 2's own convention,
    # which mints a group id as 'grp_' + the anchor's id (linkMarkers), so a group id never equals a member's
    # penetration id and an unlinked marker has no mate whose group matches — the loop below returns 0.0 on its
    # own. It would also be HARMFUL under the other convention a producer might reasonably pick: naming the
    # group after the anchor ("F68"). Under that convention the guard fires on the anchor and not on the
    # follower, so only ONE of the two phantom walls comes off and the correction silently halves. Deleting the
    # guard makes this helper correct under both conventions and keeps the symmetry the docstring promises.
    # Found by mutation: removing the guard changed nothing on any real claim, which is what proved it dead.
    # FRAME AP-01b r2 (G1b): a group may hold HAND-PLACED markers too — page 2 links them under the same rules — so
    # the mates are read from BOTH lists, each marker's footprint as plan points, and measured by the ONE function
    # (geometry_core.shared_edge_overlap_points_ft). An XML-only group goes through exactly the old arithmetic.
    # `penetration_id` names an XML marker; `user_index` names a hand marker (its position in the hand list).
    if user_index is None:
        gid = str(row.get("group", penetration_id))
        me = ("xml", str(penetration_id))
    else:
        gid = _user_appurtenance_group(row, user_index)
        me = ("user", int(user_index))
    my_pts = _marker_plan_points(geom, me, row, host_face_id)
    total = 0.0
    for other in confirmed_selection.get("penetration_appurtenance_repairs", ()) or ():
        o = _as_mapping(other)
        o_pen = str(o.get("penetration_face_id") or "")
        if not o_pen or me == ("xml", o_pen):
            continue
        if str(o.get("group", o_pen)) != gid:
            continue
        o_host = str(o.get("host_face_id") or "")
        if me[0] == "xml":
            total += shared_edge_overlap_ft(geom, str(host_face_id), o_host, str(penetration_id), o_pen)
        else:
            total += shared_edge_overlap_points_ft(geom, str(host_face_id), o_host, my_pts,
                                                   _marker_plan_points(geom, ("xml", o_pen), o, o_host))
    for o_index, other in enumerate(confirmed_selection.get("user_appurtenance_repairs", ()) or ()):
        o = _as_mapping(other)
        if me == ("user", o_index) or not bool(o.get("repair_event", True)):
            continue
        if _user_appurtenance_group(o, o_index) != gid:
            continue
        o_host = str(o.get("host_facet_id") or "")
        total += shared_edge_overlap_points_ft(geom, str(host_face_id), o_host, my_pts,
                                               _marker_plan_points(geom, ("user", o_index), o, o_host))
    return total


def _marker_plan_points(geom, marker, row, host_face_id):
    """A marker's footprint as points in the roof's shared plan frame: an XML marker's own face points, a hand
    marker's dimensioned rectangle lifted from its facet's local frame. A point hand marker has no footprint, so no
    cut line to correct (0.0 downstream: the over-bill direction, never an invented correction)."""
    kind, ident = marker
    try:
        if kind == "xml":
            return face_plan_points(geom, str(ident))
        poly = _user_footprint_polygon_local(row)
        if poly is None or not host_face_id:
            return []
        return [_face_local_point_to_3d(geom, str(host_face_id), float(x), float(y)) for x, y in poly]
    except (KeyError, AttributeError, ValueError):
        return []


def _iws_frame_geometry(geom: EagleViewGeometry, host_face_id: str, candidate: Candidate, confirmed_selection=None):
    """FRAME WS03 (F03): the appurtenance's routed geometry in the SAME frame _appurtenance_affected_area sizes its zone in — the
    host facet's own frame, or the merged physical slope's frame when the host is a hidden-line member (built exactly as
    _merged_appurtenance_affected_area builds it, from the same notch candidate). Read-only; calls the twin helpers unchanged."""
    merged = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection)
    if merged is None:
        return candidate.params["appurtenance_geometry"]
    anchor_line = geom.lines[str(merged.params["anchor_line_id"])]
    frame = mkframe_pts([geom.points[str(pid)] for pid in merged.params["frame_point_ids"]],
                        geom.points[anchor_line.path[0]], geom.points[anchor_line.path[-1]])
    return _candidate_appurtenance_geometry_in_frame(geom, candidate, frame)


def _with_iws_coverage(appurt_candidate: Mapping[str, object], geom: EagleViewGeometry, host_face_id: str,
                       candidate: Candidate, confirmed_selection: Mapping[str, object], union_state: dict) -> Mapping[str, object]:
    """FRAME WS02 (WS-K-03) + WS03 (Director v2.391, Owner rule WS-K-06, finding F03): the GEOMETRY facts an appurtenance's ice &
    water rule needs, measured on the SAME zone mask and grid the carve uses (_appurtenance_affected_area, unchanged):
      * a DIMENSIONED curb -> `iws_zone_SF`, its own governed disturbance SF (clipped, net of the host's holes) — WS02;
      * every typed carving item -> `iws_overlap_SF`, the part of its coverage that items assembled EARLIER on the same host
        frame already cover. Coverage is the curb's zone, or a point's zone minus its OWN flashing base (the WS-K-02 ring),
        held as a per-host union so overlapping coverage on one plane is billed once: union, not sum, and never an
        all-outers-minus-all-bases rule (a neighbour's base inside this ring stays this ring's coverage).
    No cross-plane netting: a different host (a split chimney's other plane) has its own union. FRAME WS03b: a host that is
    one member of a plane split only by HIDDEN lines shares ONE union with the other members (_iws_union_route), since a
    hidden line is measurement segmentation, not a plane boundary. Core names no package: the
    wood-shake package bills APPURT_IWS from these facts; MODBIT bills none and never reads them. A non-carving marker (no
    geometry), an untyped point (no base) and a package refusal of the zone gain nothing — the prior basis, never a guess."""
    ag = (appurt_candidate.get("params") or {}).get("appurtenance_geometry")
    if not hasattr(ag, "get"):
        return appurt_candidate
    is_point = ag.get("kind") == "point"
    _nominal_first = declares_nominal_point_base(system_for_facet(host_face_id, confirmed_selection or {}))   # FRAME WS03a (A)
    if is_point and point_flashing_base_ft(ag, _nominal_first) is None:
        return appurt_candidate
    try:
        area, zone, gx, gy, host = _appurtenance_affected_area(geom, host_face_id, candidate, confirmed_selection)
    except NotImplementedError:
        return appurt_candidate
    params = dict(appurt_candidate["params"])
    if not is_point:
        params["iws_zone_SF"] = float(area)
    # FRAME WS03b (Director v2.394 seam 1, WS-K-06): a host that is one member of a physical slope split ONLY by hidden lines
    # (no merged notch frame) unions its coverage with the other members' in ONE common plane frame; see _iws_union_route.
    route = _iws_union_route(geom, host_face_id, confirmed_selection, union_state)
    if zone is not None and route["basis"] == "PHYSICAL_SLOPE":
        Z = np.asarray(zone, dtype=bool)
        GX, GY = np.asarray(gx, dtype=float), np.asarray(gy, dtype=float)
        if GX.ndim == 1 and GY.ndim == 1 and Z.shape == (GY.size, GX.size) and GX.size > 1 and GY.size > 1:
            cov_idx = _physical_slope_coverage(geom, route, host_face_id, candidate, is_point, _nominal_first, Z, GX, GY,
                                               confirmed_selection, union_state)
            key = ("PHYSICAL_SLOPE",) + tuple(route["members"])
            prior = union_state.get(key)
            params["iws_overlap_SF"] = (float(np.intersect1d(cov_idx, prior, assume_unique=True).size) * _IWS_LATTICE_FT ** 2
                                        if prior is not None else 0.0)
            union_state[key] = cov_idx if prior is None else np.union1d(prior, cov_idx)
        return {**appurt_candidate, "params": params}
    if zone is not None:
        Z = np.asarray(zone, dtype=bool)
        GX, GY = np.asarray(gx, dtype=float), np.asarray(gy, dtype=float)
        if GX.ndim == 1 and GY.ndim == 1 and Z.shape == (GY.size, GX.size) and GX.size > 1 and GY.size > 1:
            cov = Z
            if is_point:
                app = _iws_frame_geometry(geom, host_face_id, candidate, confirmed_selection)
                base = point_flashing_base_ft(app, _nominal_first)
                if base is not None:
                    X, Y = np.meshgrid(GX, GY)
                    cov = Z & ~((np.abs(X - float(app["cx"])) <= base[0] / 2.0) & (np.abs(Y - float(app["cy"])) <= base[1] / 2.0))
            key = (str(host), Z.shape, round(float(GX[0]), 6), round(float(GY[0]), 6), round(float(GX[1] - GX[0]), 9))
            prior = union_state.get(key)
            cell = float(GX[1] - GX[0]) * float(GY[1] - GY[0])
            params["iws_overlap_SF"] = (float(np.count_nonzero(cov & prior)) * cell) if prior is not None else 0.0
            union_state[key] = cov if prior is None else (prior | cov)
    return {**appurt_candidate, "params": params}


_IWS_LATTICE_FT = 0.01   # FRAME WS03b (seam 1): the common-frame coverage lattice of an artificially split slope; 0.0001 SF a point


def _same_plane_group(geom: EagleViewGeometry, face_id: str, cache: dict):
    """FRAME WS03b (seam 1): the roof faces joined to `face_id` by HIDDEN lines on one plane — the SAME authority the merged
    (notch) candidates and the D7 slope share use (notch_candidate_emitter's hidden same-plane pairs, same tolerances). A
    hidden line is measurement segmentation, not a plane boundary. None when the face stands alone."""
    groups = cache.get("__ws03b_same_plane_groups__")
    if groups is None:
        from notch_candidate_emitter import _connected_face_groups, _hidden_same_plane_pairs
        groups = [tuple(sorted(str(f) for f in g)) for g in
                  _connected_face_groups(_hidden_same_plane_pairs(geom, pitch_tol=1e-6, fall_cos_tol=0.999))]
        cache["__ws03b_same_plane_groups__"] = groups
    for g in groups:
        if str(face_id) in g:
            return g
    return None


def _face_to_face_affine(geom: EagleViewGeometry, src_face: str, dst_face: str):
    """FRAME WS03b (seam 1): the map from one face's own frame to another's, for two faces of ONE plane: fitted on the source
    face's vertices (each placed in both frames) and accepted only when every vertex lands within 1e-4 ft — otherwise None
    (the frames do not describe one plane and no union is claimed). A 3x2 matrix: [x, y, 1] @ M."""
    fs, fd = geom.face_frame(str(src_face)), geom.face_frame(str(dst_face))
    pts = [geom.points[pid] for pid in geom.ordered_face_point_ids(str(src_face))]
    S = np.array([[float(v) for v in fs(p)][:2] for p in pts]); D = np.array([[float(v) for v in fd(p)][:2] for p in pts])
    if len(S) < 3:
        return None
    A = np.column_stack([S, np.ones(len(S))])
    M = np.linalg.lstsq(A, D, rcond=None)[0]
    if not np.all(np.isfinite(M)) or float(np.max(np.abs(A @ M - D))) > 1e-4:
        return None
    return M


def _iws_union_route(geom: EagleViewGeometry, host_face_id: str, confirmed_selection, cache: dict) -> dict:
    """FRAME WS03b (Director v2.394 seam 1, Owner rule WS-K-06): WHERE an appurtenance's ice & water coverage is unioned.
      * MERGED_FRAME — the host is a member of a merged (notch) slope: the existing merged frame, keyed by the members (WS03).
      * HOST_FRAME — the host stands alone on its plane, or its hidden-line neighbours carry a different roof system (no
        cross-package netting): the existing per-host union (WS03), unchanged.
      * PHYSICAL_SLOPE — the host is one member of a plane split only by hidden lines: the coverage of every member is held
        in ONE common frame (the first member's), so overlap across the artificial line is billed once.
    Raises when the members' frames cannot be placed in one plane frame: a visible failure, never a guessed union."""
    if _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection) is not None:
        return {"basis": "MERGED_FRAME", "physical_slope": str(host_face_id)}
    g = _same_plane_group(geom, host_face_id, cache)
    if not g or len(g) < 2:
        return {"basis": "HOST_FRAME", "physical_slope": str(host_face_id)}
    if len({system_for_facet(f, confirmed_selection or {}) for f in g}) != 1:
        return {"basis": "HOST_FRAME", "physical_slope": str(host_face_id), "note": "members carry different roof systems"}
    anchor = g[0]
    maps = cache.setdefault("__ws03b_frame_maps__", {})
    for m in g:
        for k in ((m, anchor), (anchor, m)):
            if k not in maps:
                maps[k] = _face_to_face_affine(geom, k[0], k[1])
            if maps[k] is None:
                raise ValueError(f"FRAME WS03b (WS-K-06): faces {'+'.join(g)} are joined by hidden lines on one plane, but "
                                 f"{k[0]} cannot be placed in {k[1]}'s frame; their ice & water coverage union cannot be "
                                 f"established, so it is not guessed.")
    return {"basis": "PHYSICAL_SLOPE", "physical_slope": "+".join(g), "frame_face": anchor, "members": g,
            "lattice_ft": _IWS_LATTICE_FT}


def _physical_slope_coverage(geom, route, host_face_id, candidate, is_point, nominal_first, Z, GX, GY, confirmed_selection,
                             cache):
    """FRAME WS03b (seam 1): one item's ice & water coverage as lattice points of the physical slope's common frame.
      * a POINT item: its governed full ring — the package's own cut-back rectangle (appurtenance_cutback_rect) less its own
        flashing base (WS-K-02) — wherever it lies on the PHYSICAL slope, across hidden lines; clipped only by the slope's
        real outline, as the WS03 per-host coverage is, and net of the holes the carve cuts (the point's own hole is not one);
      * a DIMENSIONED curb: its governed clipped zone exactly as carved (Z), unchanged in basis.
    Sorted unique int64 lattice keys."""
    from matplotlib.path import Path as _Path
    L = _IWS_LATTICE_FT
    anchor, members = route["frame_face"], route["members"]
    maps = cache["__ws03b_frame_maps__"]
    to_a, from_a = maps[(str(host_face_id), anchor)], maps[(anchor, str(host_face_id))]
    fwd = lambda P, M: np.column_stack([np.asarray(P, dtype=float)[:, :2], np.ones(len(P))]) @ M
    if is_point:
        app = candidate.params["appurtenance_geometry"]
        rect = np.asarray(appurtenance_cutback_rect(app, system_for_facet(host_face_id, confirmed_selection or {})), dtype=float)[:, :2]
        corners = rect
    else:
        rows, cols = np.nonzero(Z)
        if rows.size == 0:
            return np.zeros(0, dtype=np.int64)
        dx, dy = float(GX[1] - GX[0]), float(GY[1] - GY[0])
        x0, x1 = float(GX[cols.min()]) - dx, float(GX[cols.max()]) + dx
        y0, y1 = float(GY[rows.min()]) - dy, float(GY[rows.max()]) + dy
        corners = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    ca = fwd(corners, to_a)
    i0, i1 = int(np.floor(ca[:, 0].min() / L)), int(np.ceil(ca[:, 0].max() / L))
    j0, j1 = int(np.floor(ca[:, 1].min() / L)), int(np.ceil(ca[:, 1].max() / L))
    I, J = np.meshgrid(np.arange(i0, i1 + 1, dtype=np.int64), np.arange(j0, j1 + 1, dtype=np.int64))
    I, J = I.ravel(), J.ravel()
    PA = np.column_stack([I * L + L / 2.0, J * L + L / 2.0])
    PH = fwd(PA, from_a)
    if is_point:
        keep = _Path(rect).contains_points(PH)
        base = point_flashing_base_ft(app, nominal_first)
        keep &= ~((np.abs(PH[:, 0] - float(app["cx"])) <= base[0] / 2.0) & (np.abs(PH[:, 1] - float(app["cy"])) <= base[1] / 2.0))
    else:
        col = np.rint((PH[:, 0] - GX[0]) / (GX[1] - GX[0])).astype(int); row = np.rint((PH[:, 1] - GY[0]) / (GY[1] - GY[0])).astype(int)
        ok = (col >= 0) & (col < Z.shape[1]) & (row >= 0) & (row < Z.shape[0])
        keep = np.zeros(len(PA), dtype=bool); keep[ok] = Z[row[ok], col[ok]]
    on_slope = np.zeros(len(PA), dtype=bool)
    for m in members:
        on_slope |= _Path(fwd(geom.engine_facet(m).facet, maps[(m, anchor)])).contains_points(PA)
        holes = _penetrations_with_user_footprints(geom, confirmed_selection or {}, m)
        if is_point and m == str(host_face_id):
            holes = appurtenance_zone_holes(candidate.params["appurtenance_geometry"], holes,
                                            system_for_facet(str(host_face_id), confirmed_selection or {}))   # FRAME WS03d (D2)
        for h in holes:
            keep &= ~_Path(fwd(h, maps[(m, anchor)])).contains_points(PA)
    keep &= on_slope
    return np.unique((I[keep] + (1 << 30)) * (1 << 31) + (J[keep] + (1 << 30)))


def _with_appurt_iws_facts(iface, appurt_candidate: Mapping[str, object], host_face_id=None, confirmed_selection=None):
    """FRAME WS02 (Director v2.384 WS-K-02 / WS-K-03): attach the two GEOMETRY facts a package's appurtenance ice & water
    rule needs to the Appurt this assembly just surfaced, from the SAME routed geometry the zone was sized from:
      * a point (base-flashed) zone -> its verified flashing base per axis (geometry_core.point_flashing_base_ft);
      * a dimensioned curb          -> its own governed disturbance SF (`iws_zone_SF`, set by _with_curb_iws_zone).
    Done HERE, after build_m1_interface_for_face, so module1_m2interface stays byte-identical (it is pinned). A marker
    with no geometry (a non-carving cover) gains nothing, and an interface with no appurtenance is returned unchanged."""
    params = appurt_candidate.get("params") or {}
    ag = params.get("appurtenance_geometry")
    if not getattr(iface, "appurts", None) or not hasattr(ag, "get"):
        return iface
    _nominal_first = (declares_nominal_point_base(system_for_facet(host_face_id, confirmed_selection or {}))
                      if host_face_id is not None else False)   # FRAME WS03a (A): the host package's base rule
    base = point_flashing_base_ft(ag, _nominal_first) if ag.get("kind") == "point" else None
    zone = params.get("iws_zone_SF")
    overlap = params.get("iws_overlap_SF")                     # FRAME WS03 (F03)
    if base is None and zone is None and overlap is None:
        return iface
    appurts = [replace(a, flashing_base_w_ft=(base[0] if base else None), flashing_base_h_ft=(base[1] if base else None),
                       iws_zone_SF=(float(zone) if zone is not None else None),
                       iws_overlap_SF=(float(overlap) if overlap is not None else None)) for a in iface.appurts]
    return replace(iface, appurts=type(iface.appurts)(appurts))


def _with_appurtenance_label(candidate: Candidate, kind_label: str, group: Optional[str], contacted=None, size_class=None, carves: bool = True, other_label=None, other_category=None, operation=None, host_replaced: bool = False, shared_edge_ft: float = 0.0) -> Mapping[str, object]:
    params = dict(candidate.params)
    params["kind_label"] = kind_label
    if group is not None:
        params["group"] = group
    if contacted is not None:
        params["contacted"] = bool(contacted)
    if size_class not in (None, ""):
        params["size_class"] = str(size_class)
    # v71 DEFECT 2: a user-defined appurtenance (kind_label=OTHER) names itself with other_label; carry
    # it (and any explicit other_category) into the params module1_m2interface._surface_appurts reads,
    # so the engine bills the user's own words instead of the generic 'User-defined appurtenance'.
    if other_label not in (None, ""):
        params["other_label"] = str(other_label)
    if other_category not in (None, ""):
        params["other_category"] = str(other_category)
    # FRAME v106.6 — the SECOND assertion (skylight reset-vs-replace, power vent cover-vs-fan), carried to
    # the engine that bills the line. The assembly already reads this same key for the area carve, so the
    # picture and the line read ONE answer.
    if operation not in (None, ""):
        params["operation"] = str(operation)
    # FRAME v106.6d — the cut line this marker contributes that is not a wall. Always carried, including the
    # 0.0 case, so the engine reads one key rather than inferring an absent one.
    params["shared_edge_ft"] = float(shared_edge_ft or 0.0)
    # FRAME v106.6 — IS THE HOST FACET BEING REPLACED? Joseph, 2026-11-04: the repair patch is "only for
    # repairs, not for facet replacement. Replacement facet just gets the SQ."
    #
    # QA GOT THIS WRONG FIRST and the gate caught it: the engine read `iface.is_replacement`, which is FALSE
    # on an appurtenance component even when its host facet IS being replaced — only the replacement loop
    # sets that flag, and an appurtenance repair is its own component. The fact the rule needs is about the
    # HOST FACET, not about this component, so it is carried as its own fact under its own name rather than
    # borrowed from a flag that means something else.
    params["host_replaced"] = bool(host_replaced)
    if not carves:
        # A NON-CARVING appurtenance (today: a cover-only power attic vent) has NO disturbance
        # footprint at all, so it is handed to Module 2 with no appurtenance_geometry.
        # module1_m2interface._surface_appurts derives Appurt.affected_SF from exactly this key, so
        # dropping it yields affected_SF == 0 and APPURT_IWS — which fires only on affected_SF > 0 —
        # never triggers. THAT IS THE WHOLE MECHANISM: the geometry is absent because there is no
        # disturbance, and the ice & water falls out of the zero. No IWS special case exists, and
        # none may be added. module1_m2interface stays byte-identical.
        params.pop("appurtenance_geometry", None)
    return {"kind": candidate.kind, "source_ids": candidate.source_ids, "origin": candidate.origin, "confirmed": candidate.confirmed, "params": params}


# RFG FLCH< / RFG FLCH / RFG FLCH> are THREE DIFFERENT XACTIMATE LINE ITEMS AT THREE DIFFERENT PRICES.
# They cannot be billed as one line of qty 3. Derived here (from the code) so that
# module2_scope_expansion.py — which already stamps the code correctly — stays BYTE-IDENTICAL.
_XACT_SIZE_LABEL = {
    "RFG FLCH<": "Chimney flashing — Small (24x24)",
    "RFG FLCH":  "Chimney flashing — Average (32x36)",
    "RFG FLCH>": "Chimney flashing — Large (60x24)",
}


# Module-level copy of the appurtenance-material categories, so per-structure aggregation dedupes one
# physical object exactly the way the global loop does. Kept in sync with the local set in the assembly.


# =====================================================================================================================
# FRAME MB-01b R5a r1 — THE ORDINARY WALL ASSEMBLY ON A REPLACED FACET (Owner field ruling MB-01 Q1, 2026-11-25; R5a rulings
# Q-R5-1 / Q-R5-2 and the Owner build authorization, 2026-11-27).
#
#   CORE (here): the physical wall-run INVENTORY — every non-valley line of a replaced, in-scope facet whose covering declares
#   `wall_assembly_scope`, deduped to ONE run per line (a line shared by two such facets is one run, its hosts listed once,
#   its length the existing contribution rule's max); ownership (a run whose hosts sit in TWO structures is held by name,
#   never assigned arbitrarily); the estimator's saved answers (`wall_runs` rows) — shape, duplicates and staleness; the
#   pending / held receipts the ONE export gate reads; the echo page 2 and the report read.
#   PACKAGE (wall_assembly_scope): which edge types are walls, the answer vocabulary, what each answer bills, the words.
# The 12 in leg is NOT touched: it is still emitted per edge by the package's expand_scope through the roof-level dispatch.
# =====================================================================================================================
WALL_RUNS_KEY = "wall_runs"
WALL_ASSEMBLY_OPERATION = "wall_assembly_scope"
WALL_RUN_ROW_KEYS = ("line_id", "host_face_id", "designation", "termination", "cant", "cant_existing", "cant_confirmed")
WALL_RUN_STALE = "WALL_RUN_STALE"
WALL_RUN_AMBIGUOUS_HOST = "WALL_RUN_AMBIGUOUS_HOST"
WALL_RUN_UNSUPPORTED_DESIGNATION = "WALL_RUN_UNSUPPORTED_DESIGNATION"


class WallRunError(ValueError):
    """A saved wall-run answer that is not a well-formed record (refused by name, never dropped or coerced)."""


def _pitch_break_step(geom, confirmed_selection, active_all, transition_holds, width_states, splice_states=None,
                      splice_lines=None, convex_scope=None, convex_lines=None, mixed_states=None, mixed_lines=None,
                      mixed_receipts=None):
    """FRAME MB-01b R3a r1 — (pending, echo) for the claim's non-coursed pitch breaks (see RoofAssemblyResult.
    pitch_break_transitions). Reads only what the transition authority already decided (transition_events: the holds, the
    width states, the convex reader's geometry); decides nothing and calculates no quantity — the package bills the strip.
    FRAME MB-01b R3a-OS r1: also the one-sided splice states (§1h) — each entry gains `mode` and `retained_face_id`, and a
    one-sided entry a `splice` record {status, lead, run, binding, answer, cut_SF, cap_SF, metal_LF, ends, lines}; an
    outstanding splice answer is a named PendingConfirmation (once per run, on its lead); a splice answer that no longer
    applies is a STALE entry. With no one-sided break and no splice answer every entry is exactly R3a r1's plus `mode` None.
    FRAME MB-01b R3b r1: every edge of a released convex run (`convex_scope`) is a BILLED entry with its geometry and a `convex`
    record {status, lead, run, upper_face_id, lower_face_id, base_lap_in, cap_lap_in, layers, lines} — fixed widths, nothing to
    answer; a width or splice answer saved on such an edge does not apply (named, pending). Without one: exactly R3a-OS r1a's.
    FRAME MB-01b R3c r1: every edge of an eligible mixed run (`mixed_states`, transition_events §1j) is an entry with a `mixed`
    record {status, lead, run, mode, binding, answer, shake / membrane facets and systems, metal / strip widths and sources,
    defaults, tie-in, starter / metal LF, lines} — BILLED (released), PENDING (the estimator's answer outstanding: a named
    PendingConfirmation once per run, on its lead) or HELD (by its own code); a mixed answer that applies to no run's lead is a
    STALE entry (pending). Without a mixed run or answer: exactly R3b r1a's.
    FRAME MB01d-K9 r1e C6 (Owner v2.227 / Director v2.228): a released run's lead entry's `mixed` record also carries
    `field_receipts` — the field-material receipt(s) the package ISSUED for that run on its billed lines (`mixed_receipts`, by the
    run's own identity scope_contract.field_run_id), each as its own facts by the contract's field names; every other entry [].
    Result content only: no field of RoofAssemblyResult, no persisted shape, no quantity changes."""
    splice_states = splice_states or {}
    splice_lines = splice_lines or {}
    pending: List[PendingConfirmation] = []
    echo: List[Mapping[str, object]] = []
    listed = set()

    def _desig(fid):
        return str(getattr(geom.faces.get(fid), "designator", "") or fid)

    def _entry(eid, fa, fb, sa, sb, lf, geometry):
        return {"edge_id": eid, "face_a_id": fa, "face_b_id": fb, "host_face_id": f"{fa}+{fb}",
                "designators": f"{_desig(fa)}+{_desig(fb)}", "system_a": sa, "system_b": sb,
                "structure_id": _structure_of_face(geom, fa), "edge_total_LF": lf, "geometry": geometry,
                "status": None, "holds": [], "reasons": [], "width_in": None, "default_width_in": None,
                "width_source": None, "answer": None, "mode": None, "retained_face_id": None}

    def _width(entry, st):
        entry["answer"] = st.get("answer")
        entry["default_width_in"] = st.get("default_in")
        if st["status"] == _WIDTH_OK:
            entry["width_in"] = st["width_in"] if st["width_in"] is not None else st["default_in"]
            entry["width_source"] = st["source"]
            return
        entry["holds"].append(st["status"])
        entry["reasons"].append(st["reason"])
        lf = st.get("edge_total_LF")
        w = (st.get("answer") or {}).get("reinforcement_width_in")
        pending.append(PendingConfirmation(
            kind=st["status"], host_face_id=str(st.get("host") or entry["host_face_id"]), members=(entry["edge_id"],),
            member_keys=(("TRANSITION", entry["edge_id"]),),
            basis=tuple([("edge_LF", float(lf))] if lf is not None else []) + tuple(
                [("width_in", float(w))] if _json_number(w) else []),
            covering=(0.0, 0.0, 0.0, 0.0), reason=st["reason"]))

    def _splice(entry, sp):
        entry["mode"] = sp.get("mode")
        entry["retained_face_id"] = sp.get("retained")
        lead = sp.get("lead")
        entry["splice"] = {"status": sp["status"], "lead": lead, "run": list(sp.get("run") or []),
                           "binding": sp.get("binding"), "answer": sp.get("answer"),
                           "cut_SF": sp.get("cut_SF"), "cap_SF": sp.get("cap_SF"), "metal_LF": sp.get("metal_LF"),
                           "ends": [[str(x[1]), str(x[2]), x[3]] for x in (sp.get("ends") or [])],
                           "cutback_in": 12.0, "cap_in": 18.0,
                           "lines": list(splice_lines.get(lead, [])) if lead == entry["edge_id"] else []}
        if sp["status"] == _SPLICE_OK:
            return
        entry["holds"].append(sp["status"])
        entry["reasons"].append(sp["reason"])
        if lead not in (None, entry["edge_id"]):
            return                                       # one pending decision per run, on its lead
        pending.append(PendingConfirmation(
            kind=sp["status"], host_face_id=f"{sp.get('face_a_id') or ''}+{sp.get('face_b_id') or ''}"
            if sp.get("face_a_id") else entry["host_face_id"], members=tuple(sp.get("run") or [entry["edge_id"]]),
            member_keys=tuple(("TRANSITION", r) for r in (sp.get("run") or [entry["edge_id"]])),
            basis=tuple([("edge_LF", float(sp["LF"]))] if sp.get("LF") is not None else []),
            covering=(0.0, 0.0, 0.0, 0.0), reason=sp["reason"]))

    from scope_contract import field_run_id as _field_run_id   # FRAME MB01d-K9 r1e C6: the one run identity
    for eid, ms in sorted((mixed_states or {}).items(), key=lambda kv: _id_sort_key(kv[0])):   # FRAME MB-01b R3c r1
        if not ms.get("eligible"):
            continue
        h = transition_holds.get(eid)
        e = _entry(eid, ms["face_a_id"], ms["face_b_id"],
                   ms["shake_system"] if ms["face_a_id"] == ms["shake_face_id"] else ms["membrane_system"],
                   ms["shake_system"] if ms["face_b_id"] == ms["shake_face_id"] else ms["membrane_system"],
                   float(ms["edge_LF"].get(eid, ms["LF"])), "CONCAVE")
        e["mode"] = ms["mode"]
        lead = ms["lead"]
        _bound = h is None or bool(h.get("binding")) or str(h.get("hold") or "") == _MIXED_HOLD_INTERACTION
        e["mixed"] = {"status": (h.get("hold") or h["kind"]) if h else ms["status"], "lead": lead, "run": list(ms["run"]),
                      "mode": ms["mode"], "LF": ms["LF"], "binding": ms.get("binding") if _bound else None,
                      "answer": ms.get("answer") if _bound else None,
                      "shake_face_id": ms["shake_face_id"], "membrane_face_id": ms["membrane_face_id"],
                      "shake_system": ms["shake_system"], "membrane_system": ms["membrane_system"],
                      "metal_width_in": ms.get("metal_width_in"), "metal_source": ms.get("metal_source"),
                      "metal_default_in": 14.0, "metal_widths_in": [14.0, 20.0],
                      "strip_width_in": ms.get("strip_width_in"), "strip_source": ms.get("strip_source"),
                      "strip_default_in": ms.get("strip_default_in"),
                      "tie_in_in": (round(float(ms["tie_in_ft"]) * 12.0, 4) if ms.get("tie_in_ft") else None),
                      "tie_in_SF": ms.get("tie_in_SF"), "strip_SF_membrane": ms.get("strip_SF_membrane"),
                      "strip_SF_shake": ms.get("strip_SF_shake"), "starter_LF": ms.get("starter_LF"),
                      "metal_LF": ms.get("metal_LF"),
                      "ends": [[str(x[1]), str(x[2])] for x in (ms.get("ends") or [])],
                      "lines": list((mixed_lines or {}).get(lead, [])) if eid == lead else [],
                      # FRAME MB01d-K9 r1e C6: the run's own ISSUED receipt(s), from its billed lines (never recomputed)
                      "field_receipts": (list((mixed_receipts or {}).get(_field_run_id(ms["run"]), []))
                                         if eid == lead else [])}
        if h is not None:
            e["status"] = "HELD"
            e["holds"].append(h.get("hold") or h["kind"])
            e["reasons"].append(h["reason"])
        elif ms["status"] == _MIXED_OK:
            e["status"] = "BILLED"
        else:
            e["status"] = "PENDING"
            e["holds"].append(ms["status"])
            e["reasons"].append(ms["reason"])
            if eid == lead:
                pending.append(PendingConfirmation(
                    kind=ms["status"], host_face_id=f"{ms['face_a_id']}+{ms['face_b_id']}", members=tuple(ms["run"]),
                    member_keys=tuple(("TRANSITION", r) for r in ms["run"]),
                    basis=(("edge_LF", float(ms["LF"])),), covering=(0.0, 0.0, 0.0, 0.0), reason=ms["reason"]))
        if eid in width_states:                           # a width answer saved here does not apply: named, pending
            _width(e, width_states[eid])
            if e["status"] == "BILLED" and e["holds"]:
                e["status"] = "PENDING"
        echo.append(e)
        listed.add(eid)
    for key, ms in sorted((mixed_states or {}).items(), key=lambda kv: _id_sort_key(kv[0])):   # FRAME MB-01b R3c r1
        if not ms.get("orphan"):
            continue
        eid = str(ms["edge_id"])
        if eid in listed:
            e = next(x for x in echo if str(x["edge_id"]) == eid)
            e["holds"].append(ms["status"])
            e["reasons"].append(ms["reason"])
            if e["status"] == "BILLED":
                e["status"] = "PENDING"
        else:
            e = {"edge_id": eid, "face_a_id": None, "face_b_id": None, "host_face_id": "", "designators": "",
                 "system_a": None, "system_b": None, "structure_id": None, "edge_total_LF": None, "geometry": None,
                 "status": "STALE", "holds": [ms["status"]], "reasons": [ms["reason"]], "width_in": None,
                 "default_width_in": None, "width_source": None, "answer": None, "mode": None, "retained_face_id": None}
            echo.append(e)
            listed.add(eid)
        e["mixed_answer_stale"] = dict(ms.get("answer") or {})
        pending.append(PendingConfirmation(
            kind=ms["status"], host_face_id=str(e.get("host_face_id") or ""), members=(eid,),
            member_keys=(("TRANSITION", eid),), basis=(), covering=(0.0, 0.0, 0.0, 0.0), reason=ms["reason"]))
    for run, _tr, _sys in (convex_scope or ()):         # FRAME MB-01b R3b r1: the released convex runs
        for eid, lf in run.edge_LF:
            e = _entry(eid, run.face_a_id, run.face_b_id, run.system, run.system, float(lf), run.geometry)
            e["status"] = "BILLED"
            e["convex"] = {"status": "OK", "lead": run.edge_id, "run": list(run.run), "LF": run.LF,
                           "upper_face_id": run.upper_face_id, "lower_face_id": run.lower_face_id,
                           "base_lap_in": run.layers[0][4], "cap_lap_in": run.layers[2][4],   # core's laps (§1i)
                           "layers": [{"source": x[0], "layer": x[1], "from_face_id": x[2], "onto_face_id": x[3],
                                       "lap_in": x[4], "SF": x[5]} for x in run.layers],
                           "lines": list((convex_lines or {}).get(run.edge_id, [])) if eid == run.edge_id else []}
            if eid in width_states:                       # a width answer saved here does not apply: named, pending
                _width(e, width_states[eid])
                if e["holds"]:
                    e["status"] = "PENDING"
            echo.append(e)
            listed.add(eid)
    for t in active_all:
        eid = str(t.edge_id)
        if eid in listed:
            continue                                     # FRAME MB-01b R3b r1: a released convex run, listed above
        fa, fb = str(t.face_a_id), str(t.face_b_id)
        h = transition_holds.get(eid)
        st = width_states.get(eid)
        if h is None and st is None:
            continue                                     # a coursed break (computed as before) carrying no width answer
        sa = h["system_a"] if h else (st or {}).get("system")
        sb = h["system_b"] if h else (st or {}).get("system")
        e = _entry(eid, fa, fb, sa, sb, float(t.edge_total_LF), _convex_geometry(geom, t) or "CONCAVE")
        if h is not None:
            e["status"] = "HELD"
            e["holds"].append(h.get("hold") or h["kind"])
            e["reasons"].append(h["reason"])
            e["mode"] = h.get("mode")                     # FRAME MB-01b R3a-OS r1: a held one-sided break names its mode
            e["retained_face_id"] = h.get("retained")
            if h.get("binding"):                          # held on the estimator's own answer: page 2 may change it
                e["splice"] = {"status": h["hold"], "lead": h.get("lead"), "run": list(h.get("run") or []),
                               "binding": h["binding"], "answer": None, "cut_SF": None, "cap_SF": None,
                               "metal_LF": None, "ends": [], "cutback_in": 12.0, "cap_in": 18.0, "lines": []}
            if st is not None:
                _width(e, st)
        else:
            _width(e, st)
            sp = splice_states.get(eid)
            if sp is not None and sp.get("eligible"):
                _splice(e, sp)                            # FRAME MB-01b R3a-OS r1
            elif st is not None:
                e["mode"] = st.get("mode")
            e["status"] = "BILLED" if (st["status"] == _WIDTH_OK and (
                sp is None or not sp.get("eligible") or sp["status"] == _SPLICE_OK)) else "PENDING"
        echo.append(e)
        listed.add(eid)
    for eid in sorted(transition_holds, key=_id_sort_key):
        if eid in listed:
            continue
        h = transition_holds[eid]                        # an affected convex break that is not a detected transition
        e = _entry(eid, h["face_a_id"], h["face_b_id"], h["system_a"], h["system_b"],
                   float(h.get("edge_total_LF") or 0.0), h.get("geometry"))
        e["status"] = "HELD"
        e["holds"].append(h.get("hold") or h["kind"])
        e["reasons"].append(h["reason"])
        if eid in width_states:
            _width(e, width_states[eid])
        echo.append(e)
        listed.add(eid)
    for t, sa, sb in _non_coursed_transitions(geom, confirmed_selection):
        eid = str(t.edge_id)
        if eid in listed or eid in width_states:
            continue                                     # a detected membrane break nothing fires (described, never billed)
        e = _entry(eid, str(t.face_a_id), str(t.face_b_id), sa, sb, float(t.edge_total_LF),
                   _convex_geometry(geom, t) or "CONCAVE")
        e["status"] = "INACTIVE"
        echo.append(e)
        listed.add(eid)
    for eid in sorted(width_states, key=_id_sort_key):
        if eid in listed:
            continue
        st = width_states[eid]                           # a width answer on an edge that is no longer a released break
        host = str(st.get("host") or "")
        fa, _sep, fb = host.partition("+")
        e = _entry(eid, fa, fb, st.get("system"), st.get("system"), st.get("edge_total_LF"), None)
        e["status"] = "STALE"
        _width(e, st)
        echo.append(e)
    for key in sorted(splice_states, key=_id_sort_key):
        sp = splice_states[key]
        if not sp.get("orphan"):
            continue                                     # FRAME MB-01b R3a-OS r1: a splice answer that no longer applies
        eid = str(sp["edge_id"])
        if eid in listed:
            e = next(x for x in echo if str(x["edge_id"]) == eid)
            e["holds"].append(sp["status"])
            e["reasons"].append(sp["reason"])
            if e["status"] in ("BILLED", "INACTIVE"):
                e["status"] = "PENDING" if e["status"] == "BILLED" else "STALE"
        else:
            e = {"edge_id": eid, "face_a_id": None, "face_b_id": None, "host_face_id": "", "designators": "",
                 "system_a": None, "system_b": None, "structure_id": None, "edge_total_LF": None, "geometry": None,
                 "status": "STALE", "holds": [sp["status"]], "reasons": [sp["reason"]], "width_in": None,
                 "default_width_in": None, "width_source": None, "answer": None, "mode": None, "retained_face_id": None}
            echo.append(e)
            listed.add(eid)
        e["splice_answer_stale"] = dict(sp.get("answer") or {})
        pending.append(PendingConfirmation(
            kind=sp["status"], host_face_id=str(e.get("host_face_id") or ""), members=(eid,),
            member_keys=(("TRANSITION", eid),), basis=(), covering=(0.0, 0.0, 0.0, 0.0), reason=sp["reason"]))
    echo.sort(key=lambda x: _id_sort_key(str(x["edge_id"])))
    return pending, tuple(echo)


# ============================== FRAME MB-01b R3a-OS r1 — THE ONE-SIDED SPLICE IN THE ASSEMBLY ==============================
# transition_events §1h decides the geometry, the run, the bound answer and the physical holds it can see from the break
# alone. The assembly adds what only it can see — the claim's other work — and threads the released facts to the package.
SPLICE_HOLD_STEEP = "TRANSITION_SPLICE_STEEP"        # Owner: the R2 development restriction (>= 7/12) stays for this work
SPLICE_HOLD_OVERLAP = "TRANSITION_SPLICE_OVERLAP"    # other work disturbing the same retained membrane: not combined here
_SPLICE_AREA_TOL_SF = 1e-9


def _threaded_widths(width_states):
    """{edge_id: width} the package bills — OK eligible answers only, and (FRAME MB-01b R3a-OS r1, QA-R3a-r1-F2) a width
    EQUAL to the declared default is threaded as the default (absent), so an explicit 18 in and an absent answer are one
    canonical group. Invalid / unconfirmed / conflicting / stale answers were already withheld by name, never normalized."""
    return {e: s["width_in"] for e, s in width_states.items()
            if s["eligible"] and s["status"] == _WIDTH_OK and s["width_in"] is not None
            and not (s.get("default_in") is not None and float(s["width_in"]) == float(s["default_in"]))}


def _splice_ok_leads(states, holds, any_status=False):
    """{lead edge: state} — released one-sided runs whose answer is OK (or, `any_status`, whatever their answer state) and
    none of whose edges is held."""
    out = {}
    for e, st in states.items():
        if not st.get("eligible") or st.get("lead") != e or (not any_status and st["status"] != _SPLICE_OK):
            continue
        if any(r in holds for r in st["run"]):
            continue
        out[e] = st
    return out


def _splice_hold_record(geom, st, code, problem):
    fa, fb = st["face_a_id"], st["face_b_id"]
    lf = float(st["LF"])
    reason = (f"One-sided pitch transition {'+'.join(st['run'])} ({lf:g} LF) joins {fa} and {fb}, both {st['system']!r} "
              f"({st['mode']}, retained {st['retained']}). Its Owner-ruled splice (MB-01b R3a-OS) cuts back the retained "
              f"membrane 12 in from the break and laps the new cap 18 in onto it. Here {problem}. Nothing was billed for "
              f"this edge. Export is held until the condition is resolved or the work touching the edge is removed.")
    return {"face_a_id": fa, "system_a": st["system"], "face_b_id": fb, "system_b": st["system"],
            "kind": _TRANSITION_HOLD_UNSUPPORTED, "reason": reason, "hold": code, "mode": st["mode"],
            "retained": st["retained"], "edge_total_LF": lf,
            # FRAME MB-01b R3a-OS r1: the supported run's lead and binding, so page 2 keeps showing (and the engine keeps
            # honouring) the estimator's answer while another disturbance holds the run by name
            "lead": st.get("lead"), "run": list(st.get("run") or []), "binding": st.get("binding")}


def _box_poly(b):
    return [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]


def _clip_area(poly):
    n = len(poly)
    if n < 3:
        return 0.0
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2.0


def _splice_band_hits(st, poly, depth_ft=None):
    """True when `poly` (the retained facet's frame) overlaps the run's 18 in cap band by positive area, or — a degenerate
    point item — lies inside it."""
    d = float(depth_ft) if depth_ft is not None else 1.5
    pts = [(float(p[0]), float(p[1])) for p in poly]
    if _clip_area(pts) <= _SPLICE_AREA_TOL_SF:
        cx = sum(p[0] for p in pts) / max(len(pts), 1)
        cy = sum(p[1] for p in pts) / max(len(pts), 1)
        ox, oy = st["slab"]["origin"]
        nx, ny = st["slab"]["normal"]
        dep = (cx - ox) * nx + (cy - oy) * ny
        if not (-1e-9 <= dep <= d + 1e-9):
            return False
        return _point_in_poly((cx, cy), st["cap_polygon"])
    return _clip_area(_splice_slab_clip(pts, st["slab"], d)) > _SPLICE_AREA_TOL_SF


def _point_in_poly(p, poly):
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


_SPLICE_GROUPS_UNREADABLE = "UNREADABLE"


def _splice_finalized_groups(geom, confirmed_selection):
    """FRAME MB-01b R3a-OS r1a (F-R3a-OS-GROUP-01) — [(group_id, host, decision, status, boxes | None)] for every confirmed
    field-repair decision, read from the R4b step's OWN group echo (`_field_repair_step`, the one implementation): `boxes` are
    that decision's finalized removal / base / cap rectangles in its host facet's frame, None when the step derived no
    footprint for it (held for reconfirmation, Keep Separate, moot or included). The step is asked without the R4a patch
    context: that context only adds penetration holds and never moves a footprint. Pure; the claim's real R4b step later is
    unchanged. _SPLICE_GROUPS_UNREADABLE when the decisions cannot be read (refused, never assumed clear); [] without any."""
    cs = confirmed_selection or {}
    if not cs.get(FIELD_REPAIR_GROUPS_KEY):
        return []
    try:
        gecho = _field_repair_step(geom, cs, None, ())[4]
    except Exception:
        return _SPLICE_GROUPS_UNREADABLE
    out = []
    for g in gecho:
        lay = g.get("layers")
        boxes = None
        if lay:
            boxes = [tuple(r[2]) for r in lay.get("removals", ()) if r[2]] + \
                    [tuple(b) for b in (lay.get("base"), lay.get("cap")) if b]
        out.append((str(g["group_id"]), str(g["host_face_id"]), str(g["decision"]), g["status"], boxes or None))
    return out


def _splice_safeguards(geom, confirmed_selection, states, holds, components) -> dict:
    """{edge_id: hold record} for every edge of a released one-sided run (answered or not) that this claim's OTHER work or the
    R2 restriction refuses
    (see the banner). Empty when no run is OK. Reads geometry, the components as built, the raw field-repair rows (each
    repair's own Q2 layer footprints from its package's `field_repair_layers`) and — R3a-OS r1a — every confirmed
    field-repair decision's finalized footprints from the R4b step itself (`_splice_finalized_groups`); changes nothing."""
    leads = _splice_ok_leads(states, holds, any_status=True)   # a physical refusal is not waiting on the estimator's answer
    if not leads:
        return {}
    cs = confirmed_selection or {}
    out = {}
    refused = {}
    groups = None   # FRAME MB-01b R3a-OS r1a: the finalized field-repair decisions, read once when a run reaches that check
    for e, st in leads.items():
        ret, rep = st["retained"], st["replaced"]
        steep = [(f, _facet_pitch_tier(geom, f)) for f in (ret, rep) if _facet_pitch_tier(geom, f)]
        if steep:
            refused[e] = (SPLICE_HOLD_STEEP, "; ".join(
                f"{f} is in the steep tier {tier} ({getattr(geom.faces.get(f), 'pitch', '?')}/12)" for f, tier in steep)
                + " — the R2 development restriction (7/12 and steeper) stays for this work")
            continue
        other = sorted({str(c.label) for c in components if ret in str(c.face_id).split("+")})
        if other:
            refused[e] = (SPLICE_HOLD_OVERLAP, f"the retained facet {ret} also carries other scoped work ({', '.join(other)}); "
                                               f"a combined operation on the same retained membrane is not supported here")
            continue
        end_lines = {r[1] for r in st["ends"]}
        scoped = sorted({str(c.line_id) for comp in components for c in (comp.edge_contributions or ())
                         if str(getattr(c, "line_id", "")) in end_lines})
        if scoped:
            refused[e] = (SPLICE_HOLD_OVERLAP, f"the rake drip edge at the run's end ({', '.join(scoped)}) is already in "
                                               f"this claim's ordinary scope; the segment would be counted twice")
            continue
        hits = []
        for r in (cs.get(FIELD_REPAIRS_KEY, ()) or ()):
            r = _as_mapping(r)
            if str(r.get("host_face_id")) != ret:
                continue
            try:
                damage = _fr_box_xywh(float(r["x"]), float(r["y"]), float(r["width"]), float(r["height"]))
                lay = require_operation(st["system"], FIELD_REPAIR_LAYERS_OPERATION)(r["repair_type"], damage)
                boxes = [damage] + [b for b in (lay.get("base"), lay.get("cap")) if b is not None]
                rem = lay.get("removal")
                if rem:
                    boxes.append(rem[1])
            except Exception:   # an unreadable repair row near a splice is refused, never assumed clear
                boxes = None
            if boxes is None or any(_splice_band_hits(st, _box_poly(b)) for b in boxes):
                hits.append(f"field repair {r.get('repair_id')}")
        # FRAME MB-01b R3a-OS r1a (F-R3a-OS-GROUP-01): a confirmed field-repair DECISION is judged by its FINALIZED footprints,
        # exactly as the R4b step derives them (a Combine Cap Sheets group's confirmed cap rectangle; a continuous repair's
        # removal and the base / cap derived from it), never by its members' own rectangles alone. A decision on the
        # retained facet that is held without a finalized footprint (reconfirm) cannot be judged, so it refuses the run too.
        # Keep Separate / moot / included decisions have no footprint of their own: their members were judged above.
        if groups is None:
            groups = _splice_finalized_groups(geom, cs)
        if groups == _SPLICE_GROUPS_UNREADABLE:
            hits.append("the field-repair decisions (unreadable)")
        else:
            for gid, host, decision, status, gboxes in groups:
                if host != ret:
                    continue
                what = f"field-repair decision {gid} ({decision.lower().replace('_', ' ')})"
                if gboxes:
                    if any(_splice_band_hits(st, _box_poly(b)) for b in gboxes):
                        hits.append(what)
                elif status == FR_HELD:
                    hits.append(f"{what}, awaiting reconfirmation so its footprint cannot be checked")
        # FRAME MB-01b OS-LOCAL r1: a localized pitch-break repair on the retained facet is judged by its own derived layers on that
        # facet (the same footprints its step bills from); one whose footprint cannot be derived is refused, never assumed clear.
        for lid, lboxes in _lt_footprints_on(geom, cs, ret):
            if lboxes is None or any(_splice_band_hits(st, _box_poly(b)) for b in lboxes):
                hits.append(f"localized pitch-break repair {lid}")
        frame_pens = list(geom.engine_facet(ret).penetrations)
        kids = [c for c in getattr(geom.faces[ret], "children", ()) or ()
                if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
        for i, pen in enumerate(frame_pens):
            if _splice_band_hits(st, pen):
                hits.append(f"opening {kids[i] if i < len(kids) else '#' + str(i + 1)}")
        for name, b in _fr_hand_items_on(cs, ret):
            if _splice_band_hits(st, _box_poly(b)):
                hits.append(f"item {name}")
        if hits:
            refused[e] = (SPLICE_HOLD_OVERLAP, f"inside the 18 in splice band on the retained facet {ret}: "
                                               f"{', '.join(hits)}; overlapping disturbance is not combined or merged here")
    rest = [e for e in leads if e not in refused]
    for i, a in enumerate(rest):
        for b in rest[i + 1:]:
            sa, sb = leads[a], leads[b]
            if sa["retained"] != sb["retained"]:
                continue
            if _clip_area(_splice_slab_clip(sa["cap_polygon"], sb["slab"], 1.5)) > _SPLICE_AREA_TOL_SF:
                for x, y in ((a, b), (b, a)):
                    refused[x] = (SPLICE_HOLD_OVERLAP, f"its 18 in splice band on {leads[x]['retained']} overlaps the "
                                                       f"splice band of {'+'.join(leads[y]['run'])}; two splices on the same "
                                                       f"retained membrane are not combined here")
    for e, (code, problem) in refused.items():
        st = leads[e]
        for r in st["run"]:
            out[r] = {"edge_id": r, **_splice_hold_record(geom, st, code, problem)}
    return out


def _splice_transition_kwargs(states, holds) -> dict:
    """{edge_id: Transition keyword facts} for every edge of an OK, unheld one-sided run (the lead carries the layers)."""
    out = {}
    for e, st in _splice_ok_leads(states, holds).items():
        common = {"splice_mode": st["mode"], "splice_edge_ids": tuple(st["run"]),
                  "splice_retained_face_id": st["retained"], "splice_replaced_face_id": st["replaced"]}
        for r in st["run"]:
            out[r] = dict(common)
        out[e].update(splice_lead=True,
                      splice_removal_base_SF=float(st["cut_SF"]), splice_removal_cap_SF=float(st["cut_SF"]),
                      splice_new_base_SF=float(st["cut_SF"]), splice_new_cap_SF=float(st["cap_SF"]),
                      splice_rake_metal=tuple((str(x[1]), float(x[3])) for x in st["ends"]))
    return out


SPLICE_LINE_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET", "DRIP_EDGE")


# ============================== FRAME MB-01b R3b r1 — THE CONVEX DIRECTIONAL OVERLAP IN THE ASSEMBLY ==============================
# transition_events §1i decides the run, its upper and lower facet, every geometry-only refusal and the four layer areas. The
# assembly adds the one check that needs the claim's hand-placed items, threads each released run to its package as ONE
# Transition (the lead's), requires the package to answer it with exactly its four overlap layers, and echoes it for page 2.
CONVEX_LINE_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET",
                          "MODBIT_REPAIR_CAP_SHEET")      # the package's four layers, in installation order


class _ConvexRun(NamedTuple):
    edge_id: str          # the run's lead
    face_a_id: str
    face_b_id: str
    run: tuple
    edge_LF: tuple        # ((edge id, LF), ...) in run order
    LF: float
    geometry: str
    upper_face_id: str
    lower_face_id: str
    layers: tuple         # ((source, layer, from, onto, lap_in, SF), ...) in installation order
    system: str


def _convex_leads(states, holds):
    """{lead: state} — released convex runs none of whose edges is held (by the assembly's own safeguard)."""
    out = {}
    for e, st in (states or {}).items():
        if st["status"] != _CONVEX_OVERLAP_OK or st["lead"] in out:
            continue
        if any(r in (holds or {}) for r in st["run"]):
            continue
        out[st["lead"]] = st
    return out


def _convex_safeguards(confirmed_selection, states, holds) -> dict:
    """{edge_id: hold record} for every edge of a released convex run that a hand-placed item inside one of its 18 in overlap
    bands refuses (an unreadable item is judged by its own point, as the splice does). Empty when nothing refuses."""
    out = {}
    for lead, st in _convex_leads(states, holds).items():
        hits = []
        for f, rcv in sorted(st["receivers"].items()):
            band = {"slab": rcv["slab"], "cap_polygon": rcv["cap_polygon"]}
            for name, b in _fr_hand_items_on(confirmed_selection, f):
                if _splice_band_hits(band, _box_poly(b)):
                    hits.append(f"item {name} on {f}")
        if not hits:
            continue
        ref = dict(st, status=_CONVEX_HOLD_INTERFERENCE,
                   problem=f"inside an 18 in overlap band: {', '.join(hits)}; an overlap around an item is not ruled")
        for r in st["run"]:
            rs = states[r]
            out[r] = {"edge_id": r, "face_a_id": rs["face_a_id"], "system_a": rs["system"], "face_b_id": rs["face_b_id"],
                      "system_b": rs["system"], "kind": _TRANSITION_HOLD_UNSUPPORTED,
                      "reason": _convex_overlap_hold_reason(ref), "hold": _CONVEX_HOLD_INTERFERENCE,
                      "geometry": rs["geometry"], "paths": list(rs["paths"]), "edge_total_LF": float(rs["edge_LF"])}
    return out


def convex_overlap_final_states(geom, confirmed_selection) -> dict:
    """FRAME MB-01b R3b r1: the convex overlap states (transition_events §1i) after the assembly's own safeguard — what the
    scope bills — for a reader without the assembly (the diagram's not-pictured receipt). A run the safeguard refuses carries
    its hold code as its status. Pure."""
    states = _convex_overlap_states(geom, confirmed_selection)
    refused = _convex_safeguards(confirmed_selection, states, {})
    return {e: (dict(st, status=refused[e]["hold"]) if e in refused else st) for e, st in states.items()}


def _convex_scope_runs(geom, states, holds):
    """[(_ConvexRun, Transition, system_id)] — one per released, unrefused convex run, lead order (deterministic)."""
    out = []
    for lead, st in sorted(_convex_leads(states, holds).items(), key=lambda kv: _id_sort_key(kv[0])):
        lay = tuple((x["source"], x["layer"], x["from_face_id"], x["onto_face_id"], float(x["lap_in"]), float(x["SF"]))
                    for x in st["layers"])
        if len(lay) != 4:
            raise RuntimeError(f"FRAME: the released convex run {lead} does not carry its four overlap layers")
        run = _ConvexRun(edge_id=lead, face_a_id=st["face_a_id"], face_b_id=st["face_b_id"], run=tuple(st["run"]),
                         edge_LF=tuple((r, float(states[r]["edge_LF"])) for r in st["run"]), LF=float(st["LF"]),
                         geometry=st["geometry"], upper_face_id=st["upper_face_id"], lower_face_id=st["lower_face_id"],
                         layers=lay, system=st["system"])
        sys_id = st["system"]                  # §1i: both facets carry this one covering (checked there)
        tr = Transition(contact_LF=0.0, edge_total_LF=float(st["LF"]), selected=False, replaced=True, metal=None,
                        convex_mode=st["geometry"], convex_edge_ids=tuple(st["run"]),
                        convex_upper_face_id=st["upper_face_id"], convex_lower_face_id=st["lower_face_id"],
                        convex_lower_base_SF=lay[0][5], convex_upper_base_SF=lay[1][5],
                        convex_lower_cap_SF=lay[2][5], convex_upper_cap_SF=lay[3][5])
        out.append((run, tr, sys_id))
    return out


def _convex_lines_checked(per_transition_lines) -> dict:
    """{lead: [[category, item, qty, unit], ...]} — the package's own answer for each convex run, which must be exactly its
    four overlap layers (base, base, cap, cap: installation order). Anything else RAISES: core never ships a convex run the
    package answered with a strip, a splice or nothing."""
    out = {}
    for t, tr, ls in per_transition_lines:
        if getattr(tr, "convex_mode", None) is None:
            continue
        cats = tuple(l.category_id for l in ls)
        if cats != CONVEX_LINE_CATEGORIES:
            raise RuntimeError(f"FRAME: the package answered the released convex run {t.edge_id} with {list(cats)}, not its "
                               f"four overlap layers {list(CONVEX_LINE_CATEGORIES)}; nothing is billed from a wrong answer")
        out[str(t.edge_id)] = [[l.category_id, l.item, l.qty, l.unit] for l in ls]
    return out


# ============================== FRAME MB-01b R3c r1 — THE MIXED NON-VALLEY TRANSITION IN THE ASSEMBLY ==============================
# transition_events §1j decides the run, the mode, the bound answer, every geometry-only refusal and every quantity. The
# assembly adds what only it can see — the claim's other work near the run's zones — BEFORE any component is built (a
# membrane-only run's three-course band is a component), threads each released run to BOTH packages as one Transition per
# side (each package bills only its own components of the one physical boundary), requires each package to answer with
# exactly its own lines, and echoes the run for page 2. Pooled and per-structure lists read the same Transitions.
MIXED_SHAKE_LINE_CATEGORIES = ("STARTER", "TRANSITION_FLASH")
MIXED_STRIP_CATEGORY = "MODBIT_ADDITIONAL_BASE_SHEET"   # the membrane side's tie-in is its own field id (field_category_id)
_MIXED_SCOPING_KEYS = (("single_valley_repairs", "a valley repair", "face_id"),
                       ("multi_valley_facets", "a multi-valley repair", "face_id"),
                       ("notch_repairs", "a notch merge", "member_face_ids"),
                       ("penetration_appurtenance_repairs", "an appurtenance repair", "host_face_id"),
                       ("repair_patch_clusters", "a combined repair patch", "host_face_id"),
                       ("wall_runs", "a wall-run answer", "host_face_id"))


class _MixedRun(NamedTuple):
    edge_id: str          # the run's lead
    face_a_id: str
    face_b_id: str
    run: tuple
    edge_LF: tuple        # ((edge id, LF), ...) in run order
    LF: float
    mode: str
    shake_face_id: str
    membrane_face_id: str
    shake_system: str
    membrane_system: str
    structure_id: str


def _mixed_leads(states, holds, any_status=False):
    """{lead: state} — eligible, geometrically supported mixed runs (OK, or with `any_status` also pending) none of whose edges
    is held."""
    out = {}
    for e, st in (states or {}).items():
        if not st.get("eligible") or st.get("hold") or st.get("lead") != e or not st.get("zones"):
            continue
        if not any_status and st.get("status") != _MIXED_OK:
            continue
        if any(r in (holds or {}) for r in st["run"]):
            continue
        out[e] = st
    return out


def _mixed_zone_hits(zone, poly):
    return _splice_band_hits({"slab": zone["slab"], "cap_polygon": zone["polygon"]}, poly, zone["depth_ft"])


def _mixed_safeguards(geom, confirmed_selection, states, holds) -> dict:
    """{edge_id: hold record} for every edge of a supported mixed run (answered or not) whose zones this claim's OTHER work
    reaches (see the banner): a hand-placed item or an opening inside a zone on either facet; on a RETAINED membrane facet, a
    field repair or confirmed field-repair decision (its finalized footprints) reaching the membrane at the break, or other
    scoped work there whose footprint is not read here; another mixed run, a released one-sided splice or a released convex
    overlap sharing a zone. Pure; empty when nothing refuses."""
    leads = _mixed_leads(states, holds, any_status=True)
    if not leads:
        return {}
    cs = confirmed_selection or {}
    refused = {}
    fr_groups = None
    zones_by_face: Dict[str, List[Tuple[str, Mapping]]] = {}
    for e, st in leads.items():
        for z in st["zones"].values():
            zones_by_face.setdefault(z["face_id"], []).append((e, z))
    for e, st in leads.items():
        hits = []
        mem, shake = st["membrane_face_id"], st["shake_face_id"]
        for z in st["zones"].values():
            f = z["face_id"]
            kids = [c for c in getattr(geom.faces[f], "children", ()) or ()
                    if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
            for i, pen in enumerate(list(geom.engine_facet(f).penetrations)):
                if _mixed_zone_hits(z, pen):
                    hits.append(f"opening {kids[i] if i < len(kids) else '#' + str(i + 1)} on {f}")
            for name, b in _fr_hand_items_on(cs, f):
                if _mixed_zone_hits(z, _box_poly(b)):
                    hits.append(f"item {name} on {f}")
        if st["mode"] == "SHAKE_ONLY":
            z = st["zones"].get("membrane_check")
            for r in (cs.get(FIELD_REPAIRS_KEY, ()) or ()):
                r = _as_mapping(r)
                if str(r.get("host_face_id")) != mem:
                    continue
                try:
                    damage = _fr_box_xywh(float(r["x"]), float(r["y"]), float(r["width"]), float(r["height"]))
                    lay = require_operation(st["membrane_system"], FIELD_REPAIR_LAYERS_OPERATION)(r["repair_type"], damage)
                    boxes = [damage] + [b for b in (lay.get("base"), lay.get("cap")) if b is not None]
                    if lay.get("removal"):
                        boxes.append(lay["removal"][1])
                except Exception:   # an unreadable repair row near the break is refused, never assumed clear
                    boxes = None
                if boxes is None or any(_mixed_zone_hits(z, _box_poly(b)) for b in boxes):
                    hits.append(f"field repair {r.get('repair_id')} on {mem}")
            if fr_groups is None:
                fr_groups = _splice_finalized_groups(geom, cs)
            if fr_groups == _SPLICE_GROUPS_UNREADABLE:
                hits.append("the field-repair decisions (unreadable)")
            else:
                for gid, ghost, decision, gstatus, gb in fr_groups:
                    if ghost != mem:
                        continue
                    what = f"field-repair decision {gid} ({decision.lower().replace('_', ' ')}) on {mem}"
                    if gb and any(_mixed_zone_hits(z, _box_poly(b)) for b in gb):
                        hits.append(what)
                    if not gb and gstatus == FR_HELD:
                        hits.append(f"{what}, awaiting reconfirmation so its footprint cannot be checked")
            for key, label, field in _MIXED_SCOPING_KEYS:
                for it in (cs.get(key, ()) or ()):
                    row = _as_mapping(it) if not isinstance(it, str) else {field: it}
                    v = row.get(field)
                    ids = [str(x) for x in (v if isinstance(v, (list, tuple, set, frozenset)) else [v]) if x is not None]
                    if mem in ids:
                        hits.append(f"{label} on the retained membrane facet {mem}, whose footprint at the break is not "
                                    f"read here")
                        break
        for o, zo in ((o, zo) for zs in zones_by_face.values() for (o, zo) in zs):
            if o == e:
                continue
            for z in st["zones"].values():
                if zo["face_id"] == z["face_id"] and _clip_area(_splice_slab_clip(zo["polygon"], z["slab"], z["depth_ft"])) \
                        > _SPLICE_AREA_TOL_SF:
                    hits.append(f"the zone of the mixed run {'+'.join(states[o]['run'])} on {z['face_id']}")
                    break
        for f in (mem, shake):
            for z in [z for z in st["zones"].values() if z["face_id"] == f]:
                for other_poly, what in _released_special_bands(geom, cs, f, holds):
                    if _clip_area(_splice_slab_clip(other_poly, z["slab"], z["depth_ft"])) > _SPLICE_AREA_TOL_SF:
                        hits.append(f"{what} on {f}")
        if hits:
            seen, uniq = set(), []
            for h in hits:
                if h not in seen:
                    seen.add(h)
                    uniq.append(h)
            refused[e] = (f"other work reaches the mixed transition's zones: {', '.join(uniq)}; overlapping work at the "
                          f"break is not combined here")
    out = {}
    for e, problem in refused.items():
        st = dict(leads[e], hold=_MIXED_HOLD_INTERACTION, problem=problem)
        st["reason"] = _mixed_reason(st)
        for r in st["run"]:
            out[r] = _mixed_hold_record(dict(st, edge_id=r))
    return out


def _released_special_bands(geom, cs, face_id, holds):
    """[(polygon, words)] — the bands of the one-sided splices and convex overlaps released on `face_id` (their facet frames)."""
    out = []
    try:
        for e, sp in _one_sided_splice_states(geom, cs, holds).items():
            if sp.get("eligible") and sp.get("lead") == e and sp.get("retained") == face_id and sp.get("cap_polygon"):
                out.append((sp["cap_polygon"], f"the one-sided splice band of {'+'.join(sp['run'])}"))
        for e, cv in _convex_overlap_states(geom, cs).items():
            if cv.get("status") != _CONVEX_OVERLAP_OK or cv.get("lead") != e:
                continue
            rcv = (cv.get("receivers") or {}).get(face_id)
            if rcv and rcv.get("cap_polygon"):
                out.append((rcv["cap_polygon"], f"the convex overlap band of {'+'.join(cv['run'])}"))
        # a released same-system reinforcement strip (S1 / R3a width; one-sided runs carry it too): half its width each side
        for e, ws in _reinforcement_width_states(geom, cs, holds).items():
            if not ws.get("eligible") or ws.get("status") != _WIDTH_OK or face_id not in str(ws.get("host") or "").split("+"):
                continue
            w = ws.get("width_in") if ws.get("width_in") is not None else ws.get("default_in")
            pg = _pitch_break_zone(geom, face_id, [e], float(w) / 24.0)
            out.append((pg if pg else [(-1e9, -1e9), (1e9, -1e9), (1e9, 1e9), (-1e9, 1e9)],
                        f"the reinforcement strip of {e}"))
    except Exception:   # an unreadable neighbour is refused, never assumed clear
        out.append(([(-1e9, -1e9), (1e9, -1e9), (1e9, 1e9), (-1e9, 1e9)], "a neighbouring pitch-break answer (unreadable)"))
    return out


def mixed_transition_final_states(geom, confirmed_selection) -> dict:
    """FRAME MB-01b R3c r1: the mixed-run states (transition_events §1j) after the assembly's own safeguard — what the scope
    bills — for a reader without the assembly (the diagram's not-pictured receipt). A run the safeguard refuses carries its
    hold. Pure."""
    states = _mixed_transition_states(geom, confirmed_selection)
    holds = {e: s for e, s in states.items() if s.get("eligible") and s.get("hold")}
    refused = _mixed_safeguards(geom, confirmed_selection, states, holds)
    return {e: (dict(st, hold=refused[e]["hold"], reason=refused[e]["reason"]) if e in refused else st)
            for e, st in states.items()}


def _mixed_scope_runs(geom, states, holds):
    """[(_MixedRun, Transition, system_id)] — per released, unrefused mixed run (lead order): the shake side's Transition and,
    when the membrane is replaced, the membrane side's."""
    out = []
    for lead, st in sorted(_mixed_leads(states, holds).items(), key=lambda kv: _id_sort_key(kv[0])):
        run = _MixedRun(edge_id=lead, face_a_id=st["face_a_id"], face_b_id=st["face_b_id"], run=tuple(st["run"]),
                        edge_LF=tuple((r, float(st["edge_LF"][r])) for r in st["run"]), LF=float(st["LF"]), mode=st["mode"],
                        shake_face_id=st["shake_face_id"], membrane_face_id=st["membrane_face_id"],
                        shake_system=st["shake_system"], membrane_system=st["membrane_system"],
                        structure_id=st["structure_id"])
        common = dict(contact_LF=0.0, edge_total_LF=float(st["LF"]), selected=False, replaced=True, metal=None,
                      mixed_mode=st["mode"], mixed_edge_ids=tuple(st["run"]), mixed_shake_face_id=st["shake_face_id"],
                      mixed_membrane_face_id=st["membrane_face_id"])
        if st["mode"] != "SHAKE_ONLY":
            ssf = float(st["strip_SF_membrane"]) + float(st["strip_SF_shake"])
            out.append((run, Transition(mixed_side="MEMBRANE", mixed_tie_in_SF=float(st["tie_in_SF"]),
                                        mixed_tie_in_in=round(float(st["tie_in_ft"]) * 12.0, 6), mixed_strip_SF=ssf,
                                        mixed_strip_width_in=float(st["strip_width_in"]),
                                        mixed_strip_split_SF=(float(st["strip_SF_membrane"]), float(st["strip_SF_shake"])),
                                        **common), st["membrane_system"]))
        out.append((run, Transition(mixed_side="SHAKE", mixed_starter_LF=float(st["starter_LF"]),
                                    mixed_metal_LF=float(st["metal_LF"]), mixed_metal_width_in=float(st["metal_width_in"]),
                                    **common), st["shake_system"]))
    return out


def _issued_run_receipts(lines) -> dict:
    """FRAME MB01d-K9 r1e C6 (Owner v2.227 / Director v2.228; F-K9R1E-C5-RUNFACT-01(b)) — {run id: [record, ...]}: every
    field-material receipt the package ISSUED on a billed transition line that names a released run (its `run_id`), read from the
    billed lines themselves (transition_scope_lines: the very lines every view aggregates) — never recomputed from a view, a line's
    words or a quantity, never re-stamped. Each record is the receipt's own facts under the contract's own field names
    (scope_contract.FieldMaterialReceipt; plain values), so a consumer can compare the FULL issued identity, its package-owned kind
    included, with no package's vocabulary named here."""
    from dataclasses import fields as _fields
    out: Dict[str, list] = {}
    for l in lines or ():
        r = getattr(l, "field_receipt", None)
        rid = getattr(r, "run_id", None) if r is not None else None
        if rid is None:
            continue
        out.setdefault(str(rid), []).append({f.name: getattr(r, f.name) for f in _fields(r)})
    return out


def _mixed_lines_checked(per_transition_lines) -> dict:
    """{lead: [[category, item, qty, unit], ...]} — each package's own answer for each mixed run side, which must be exactly its
    own components (shake: starter, metal; membrane: tie-in, strip). Anything else RAISES: core never ships a mixed run a package
    answered with another side's component, an ordinary transition line or nothing."""
    out: Dict[str, list] = {}

    def _sys_of_side(run, s):
        return run.shake_system if s == "SHAKE" else run.membrane_system
    for t, tr, ls in per_transition_lines:
        side = getattr(tr, "mixed_side", None)
        if getattr(tr, "mixed_mode", None) is None:
            continue
        want = (MIXED_SHAKE_LINE_CATEGORIES if side == "SHAKE"
                else (field_category_id(_sys_of_side(t, side)), MIXED_STRIP_CATEGORY))
        cats = tuple(l.category_id for l in ls)
        if cats != want:
            raise RuntimeError(f"FRAME: the {side} package answered the released mixed run {t.edge_id} with {list(cats)}, not "
                               f"its own components {list(want)}; nothing is billed from a wrong answer")
        out.setdefault(str(t.edge_id), []).extend([l.category_id, l.item, l.qty, l.unit] for l in ls)
    return out


def _wall_host_key(hosts) -> str:
    return "+".join(sorted({str(h) for h in hosts}, key=_id_sort_key))


# FRAME MB-01b R5b r1 — the optional parapet record of a PARAPET row (K2). Core owns its SHAPE (exact keys, JSON types); the
# package (wall_assembly_scope) owns its vocabulary, branch rules, grid and arithmetic. Keys named here once, in the package's
# order; a copy-check in mb01b_r5b_parapet_regression.py compares them with modbit_scope_expansion.PARAPET_KEYS.
WALL_RUN_PARAPET_KEY = "parapet"
WALL_PARAPET_KEYS = ("sections", "termination", "coping_operation", "coping_coverage", "coping_top_width_in",
                     "coping_top_width_confirmed", "wrap_top_width_in", "wrap_top_width_confirmed", "wrap_exterior_drop_in",
                     "cant_existing", "cant", "cant_confirmed")
WALL_PARAPET_SECTION_KEYS = ("start_ft", "end_ft", "start_height_ft", "end_height_ft")
_PARAPET_TEXT_KEYS = ("termination", "coping_operation", "coping_coverage", "cant")
_PARAPET_BOOL_KEYS = ("coping_top_width_confirmed", "wrap_top_width_confirmed", "cant_existing", "cant_confirmed")
_PARAPET_NUMBER_KEYS = ("coping_top_width_in", "wrap_top_width_in", "wrap_exterior_drop_in")


def _json_number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and v == v and v not in (float("inf"), float("-inf"))


def _wall_parapet_shape(lid, p):
    """RAISE WallRunError by name unless `p` is a well-formed parapet record (exact keys, JSON types). An explicit null record is
    refused: a PARAPET row without details simply omits the key."""
    if not isinstance(p, Mapping) or set(p.keys()) != set(WALL_PARAPET_KEYS):
        raise WallRunError(f"FRAME: wall run {lid}: a parapet record must carry exactly {list(WALL_PARAPET_KEYS)}; got {p!r}")
    secs = p.get("sections")
    if not isinstance(secs, (list, tuple)):
        raise WallRunError(f"FRAME: wall run {lid}: parapet sections must be a list; got {secs!r}")
    for i, s in enumerate(secs, 1):
        if not isinstance(s, Mapping) or set(s.keys()) != set(WALL_PARAPET_SECTION_KEYS):
            raise WallRunError(f"FRAME: wall run {lid}: parapet section {i} must carry exactly "
                               f"{list(WALL_PARAPET_SECTION_KEYS)}; got {s!r}")
        for k in WALL_PARAPET_SECTION_KEYS:
            if not _json_number(s.get(k)):
                raise WallRunError(f"FRAME: wall run {lid}: parapet section {i} {k} must be a finite number; got {s.get(k)!r}")
    for k in _PARAPET_TEXT_KEYS:
        if p.get(k) is not None and not isinstance(p.get(k), str):
            raise WallRunError(f"FRAME: wall run {lid}: parapet {k} must be one text value or unanswered; got {p.get(k)!r}")
    for k in _PARAPET_BOOL_KEYS:
        if p.get(k) is not None and type(p.get(k)) is not bool:     # true booleans only (never 1 / 0 / a string)
            raise WallRunError(f"FRAME: wall run {lid}: parapet {k} must be yes / no / unanswered; got {p.get(k)!r}")
    for k in _PARAPET_NUMBER_KEYS:
        if p.get(k) is not None and not _json_number(p.get(k)):
            raise WallRunError(f"FRAME: wall run {lid}: parapet {k} must be a finite number or unanswered; got {p.get(k)!r}")


def _wall_rows(confirmed_selection):
    raw = (confirmed_selection or {}).get(WALL_RUNS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise WallRunError("FRAME: wall_runs must be a list of wall-run answer records")
    out = {}
    for r in raw:
        # FRAME MB-01b R5b r1: exactly the seven R5a keys, or those plus `parapet` on a PARAPET row (checked below)
        if not isinstance(r, Mapping) or set(r.keys()) - {WALL_RUN_PARAPET_KEY} != set(WALL_RUN_ROW_KEYS):
            raise WallRunError(f"FRAME: a wall-run answer must carry exactly {list(WALL_RUN_ROW_KEYS)} "
                               f"(and '{WALL_RUN_PARAPET_KEY}' only on a PARAPET row); got {r!r}")
        lid, host = r.get("line_id"), r.get("host_face_id")
        if not isinstance(lid, str) or not lid or not isinstance(host, str) or not host:
            raise WallRunError(f"FRAME: a wall-run answer names its line and host facet; got {r!r}")
        # FRAME MB-01b R5b r1 (QA-R5a-r1-F2): a saved / engine row states its designation; a null one is refused by name (an
        # unanswered run simply has no row, and core passes ORDINARY for it with no answers).
        if r.get("designation") is None:
            raise WallRunError(f"FRAME: wall run {lid}: the designation is null; a saved wall-run answer states ORDINARY, "
                               f"PARAPET or UNSUPPORTED")
        for k in ("designation", "termination", "cant"):
            if r.get(k) is not None and not isinstance(r.get(k), str):
                raise WallRunError(f"FRAME: wall run {lid}: {k} must be one text value or unanswered; got {r.get(k)!r}")
        if WALL_RUN_PARAPET_KEY in r:
            if r.get("designation") != "PARAPET":
                raise WallRunError(f"FRAME: wall run {lid}: a parapet record is carried only by a PARAPET row (designation "
                                   f"{r.get('designation')!r})")
            _wall_parapet_shape(lid, r[WALL_RUN_PARAPET_KEY])
        for k in ("cant_existing", "cant_confirmed"):
            if r.get(k) not in (None, True, False):
                raise WallRunError(f"FRAME: wall run {lid}: {k} must be yes / no / unanswered; got {r.get(k)!r}")
        if lid in out:
            raise WallRunError(f"FRAME: wall run {lid} is answered twice; one physical run takes one answer")
        out[lid] = dict(r)
    return out


def _wall_answers_echo(row):
    """The answers a saved wall-run row carries, for the echo — the seven R5a fields, plus (FRAME MB-01b R5b r1) the parapet
    record when the row carries one. An ordinary row's echo is byte-identical to R5a."""
    out = {k: row[k] for k in WALL_RUN_ROW_KEYS if k not in ("line_id", "host_face_id")}
    if WALL_RUN_PARAPET_KEY in row:
        out[WALL_RUN_PARAPET_KEY] = row[WALL_RUN_PARAPET_KEY]
    return out


def _wall_assembly_step(geom, confirmed_selection, excluded):
    """(lines [(structure_id, ScopeLine)], pending, unsupported, echo) for the claim's ordinary wall runs. Empty when no
    replaced, in-scope facet's covering declares `wall_assembly_scope` and no wall-run answer is saved."""
    rows = _wall_rows(confirmed_selection)
    excluded = set(excluded or ())
    for lid, r in rows.items():
        hit = [m for m in r["host_face_id"].split("+") if m in excluded]
        if hit:
            raise ValueError(f"FRAME: {sorted(hit)} are listed in excluded_facets but the selection also asks to scope them "
                             f"(a wall-run answer on {lid}). An excluded facet is not scoped at all. Fix: remove the answer "
                             f"or put the facet back in scope.")
    replaced = [str(_as_mapping(it)["face_id"]) for it in (confirmed_selection.get("replaced_facets", ()) or ())]
    cands: Dict[str, Dict[str, object]] = {}
    systems: Dict[str, str] = {}
    for fid in sorted(set(replaced), key=_id_sort_key):
        if fid in excluded or fid not in geom.roof_faces:
            continue
        sid = system_for_facet(fid, confirmed_selection)
        if not sid or not declares_operation(sid, WALL_ASSEMBLY_OPERATION):
            continue
        systems[fid] = sid
        for lid, e in zip(geom.faces[fid].line_ids, geom.engine_facet(fid).edges):
            if str(e[2]).upper() == "VALLEY":
                continue
            c = cands.setdefault(str(lid), {"edge_type": str(e[2]), "LF": 0.0, "hosts": []})
            c["LF"] = max(float(c["LF"]), float(e[3]))
            c["hosts"].append(fid)
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    lines: List[Tuple[str, ScopeLine]] = []
    echo: List[Mapping[str, object]] = []
    walls: Dict[str, Mapping[str, object]] = {}
    superseded: Dict[str, str] = {}          # FRAME MB-01b R5b r1: run line id -> its structure (leg replaced by parapet line)
    by_sys: Dict[str, List[str]] = {}
    for lid in sorted(cands, key=_id_sort_key):
        by_sys.setdefault(systems[cands[lid]["hosts"][0]], []).append(lid)
    for sid, lids in sorted(by_sys.items()):
        units, meta = [], []
        for lid in lids:
            c = cands[lid]
            hosts = sorted(set(c["hosts"]), key=_id_sort_key)
            key = _wall_host_key(hosts)
            structs = sorted({_structure_of_face(geom, h) for h in hosts})
            desig = "+".join(str(getattr(geom.faces.get(h), "designator", "") or h) for h in hosts)
            row = rows.get(lid)
            usable = row is not None and row["host_face_id"] == key and len(structs) == 1
            ans = row if usable else {}
            # FRAME MB-01b R5b r1: the designation is ALWAYS explicit (an unanswered / unusable run is ORDINARY with no answers,
            # `answered` False — QA-R5a-r1-F2); a PARAPET row's parapet record rides along (None when the row carries none).
            # The run's native EagleView line type stays in `edge_type`, re-derived from the XML on every compute.
            units.append({"run_id": lid, "label": f"wall run {lid} (facet {desig})", "edge_type": c["edge_type"],
                          "run_LF": c["LF"], "designation": (ans.get("designation") if usable else "ORDINARY"),
                          "termination": ans.get("termination"),
                          "cant": ans.get("cant"), "cant_existing": ans.get("cant_existing"),
                          "cant_confirmed": ans.get("cant_confirmed"), "answered": bool(usable),
                          "parapet": ans.get(WALL_RUN_PARAPET_KEY)})
            meta.append((lid, hosts, key, structs, desig, row, usable))
        results = require_operation(sid, WALL_ASSEMBLY_OPERATION)(units)
        if not isinstance(results, list) or len(results) != len(units):
            raise _RegistryWiringError(f"FRAME: {sid}'s wall_assembly_scope must answer every candidate run "
                                       f"({len(units)}); it returned {results!r}")
        for (lid, hosts, key, structs, desig, row, usable), res in zip(meta, results):
            if res is None:
                continue                      # not a wall of this covering
            walls[lid] = res
            base = {"line_id": lid, "host_face_id": key, "hosts": list(hosts), "designators": desig,
                    "structure_id": structs[0] if len(structs) == 1 else None, "structures": list(structs),
                    "edge_type": cands[lid]["edge_type"], "run_LF": float(res["run_LF"]), "system_id": sid,
                    "answers": (_wall_answers_echo(row) if usable else None)}
            if len(structs) > 1:
                words = (f"wall run {lid} (facet {desig}) is shared by facets in different structures "
                         f"({', '.join(s or '(unnamed)' for s in structs)}); which structure owns its wall assembly is "
                         f"not decided, so it is held — never assigned to one of them or billed twice.")
                unsupported.append(_unsupported_record(geom, key, "wall_run", f"WALL RUN {lid}: {WALL_RUN_AMBIGUOUS_HOST}",
                                                       confirmed_selection, Exception(words), "PACKAGE_REFUSED"))
                echo.append({**base, "status": "HELD", "holds": [WALL_RUN_AMBIGUOUS_HOST], "reasons": [words],
                             "facts": {"termination": None, "cant": None}, "lines": []})
                continue
            holds = list(res["holds"])
            kinds, reasons = [], []
            if row is not None and not usable:
                words = (f"wall run {lid}: the saved answer was recorded for facet {row['host_face_id']}, but the run now "
                         f"belongs to {key}. Reconfirm it on page 2 (or remove it).")
                kinds.append(WALL_RUN_STALE)
                reasons.append(words)
                pending.append(PendingConfirmation(kind=WALL_RUN_STALE, host_face_id=key, members=(lid,),
                                                   member_keys=(("WALL", lid),), basis=(("run_LF", float(res["run_LF"])),),
                                                   covering=(0.0, 0.0, 0.0, 0.0), reason=words))
            for kind, words in holds:
                kinds.append(kind)
                reasons.append(words)
                if kind == WALL_RUN_UNSUPPORTED_DESIGNATION:
                    unsupported.append(_unsupported_record(geom, key, "wall_run", f"WALL RUN {lid}: {kind}",
                                                           confirmed_selection, Exception(words), "PACKAGE_REFUSED"))
                else:
                    pending.append(PendingConfirmation(kind=kind, host_face_id=key, members=(lid,),
                                                       member_keys=(("WALL", lid),),
                                                       basis=(("run_LF", float(res["run_LF"])),),
                                                       covering=(0.0, 0.0, 0.0, 0.0), reason=words))
            for ln in res["lines"]:
                lines.append((structs[0], ln))
            # FRAME MB-01b R5b r1: this run's ordinary edge leg is replaced by its parapet membrane line — only for a CURRENT
            # answer (usable: same host, one structure), and only in that run's own structure.
            if usable and res.get("supersedes_edge_scope") is True:
                superseded[lid] = structs[0]
            status = ("HELD" if WALL_RUN_UNSUPPORTED_DESIGNATION in kinds else
                      ("PENDING" if kinds else "BILLED"))
            echo.append({**base, "status": status, "holds": kinds, "reasons": reasons, "facts": dict(res["facts"]),
                         "lines": [[ln.category_id, ln.item, float(ln.qty), ln.unit] for ln in res["lines"]]})
    # an answer for a line that is no longer a wall run of an in-scope, replaced facet of a covering with a wall assembly
    for lid in sorted(set(rows) - set(walls), key=_id_sort_key):
        r = rows[lid]
        members = r["host_face_id"].split("+")
        if any(m not in geom.roof_faces for m in members):
            why = "that facet is not on this roof"
        elif not all(m in set(replaced) for m in members):
            why = "the facet is no longer marked for replacement"
        elif not all(m in systems for m in members):
            why = "the facet's covering has no wall assembly"
        else:
            why = "that line is not a wall run of the facet"
        words = f"wall run {lid} on {r['host_face_id']}: this saved answer no longer matches a wall run in scope ({why}). Remove it on page 2."
        pending.append(PendingConfirmation(kind=WALL_RUN_STALE, host_face_id=r["host_face_id"], members=(lid,),
                                           member_keys=(("WALL", lid),), basis=(), covering=(0.0, 0.0, 0.0, 0.0),
                                           reason=words))
        echo.append({"line_id": lid, "host_face_id": r["host_face_id"], "hosts": members, "designators": r["host_face_id"],
                     "structure_id": None, "structures": [], "edge_type": None, "run_LF": None, "system_id": None,
                     "answers": _wall_answers_echo(r),
                     "status": "STALE", "holds": [WALL_RUN_STALE], "reasons": [words],
                     "facts": {"termination": None, "cant": None}, "lines": []})
    echo.sort(key=lambda e: _id_sort_key(str(e["line_id"])))
    return lines, pending, unsupported, tuple(echo), superseded


# =====================================================================================================================
# FRAME MB-01b Q2-VALLEY r1 — THE MODBIT / MODBIT VALLEY ASSEMBLY (Owner field ruling MB-01 Q2: corrected sequence 2026-11-25,
# full-run supersession 2026-11-28, cap-lap ruling 2026-12-01; Q2-VALLEY r1 build authorization 2026-12-01, Amendment A2).
#
# A VALLEY line whose two roof facets resolve to ONE covering whose package declares `valley_assembly_spec` (MODBIT) is a
# valley-assembly candidate. Collinear connected segments between the SAME two facets, meeting at a point no other line of
# either facet touches, are ONE physical run (never merged across a junction, branch or host change). For each run:
#   BOTH facets replaced (primary scope) — the estimator confirms, per run: the actual valley-cap width W (no default), the
#     field-cap lap L each side (6 in suggested; a suggestion is never a confirmation), the assembly (a separate centred valley
#     cap; the overlapping-field-cap method is deferred Q2-ALT-CAP-01 and HELD) and the material's suitability. Exposed channel
#     C = W - 2L. Core measures both slope-plane footprints on each facet (valley base 36 in, valley cap W, channel C), each the
#     band from the centreline to the offset line clipped ONLY by the run's own eave line (low end) and ridge / hip line (high
#     end) — the physically installed ends; any other line, opening or footprint inside the band, or an end line too short to
#     take the full width, HOLDS the run (never truncated, never extrapolated). Released, the facet's package bills the valley
#     plies and the field base under the channel, and its paired field omits the channel (Edge.edge_detail on the facet).
#   ONE facet replaced, a valley repair pick, an excluded facet — the retained side's removal, cutback and tie-in dimensions are
#     not ruled: the WHOLE run is HELD by name (one hold per run, however many picks); nothing of it is billed or invented.
#   Neither facet worked — nothing.
# Steep / high / unknown pitch, two structures, an unordinary termination (anything but eave at the low end and ridge / hip at
# the high end on both facets), a level run, unequal proposed application methods, a lap under the 6 in containment, an
# unsuitable / unknown material and a Q4 Method 2 stripping ply on the run's eave are HELD by name. A missing, stale or
# geometrically invalid (W <= 2L) answer is a named PendingConfirmation. Every held / pending run blocks export. No IWS, metal
# valley, waste, labour, price or code; no other covering's rule; no wood-shake course or shadow.
# =====================================================================================================================
VALLEY_ASSEMBLIES_KEY = "valley_assemblies"
VALLEY_ASSEMBLY_ROW_KEYS = ("run_id", "line_ids", "host_face_ids", "structure_id", "run_LF", "proposed_method", "assembly",
                            "cap_width_in", "lap_in", "suitability", "confirmed")
VALLEY_SPEC_OPERATION = "valley_assembly_spec"
VALLEY_SUITABILITY_VALUES = ("SUITABLE", "UNSUITABLE", "UNKNOWN")
VALLEY_ASSEMBLY_APPLICATION_METHOD = "VALLEY_ASSEMBLY_APPLICATION_METHOD"   # pending: a host's methods are not confirmed
VALLEY_ASSEMBLY_ANSWER = "VALLEY_ASSEMBLY_ANSWER"                           # pending: the run's assembly is not confirmed
VALLEY_ASSEMBLY_STALE = "VALLEY_ASSEMBLY_STALE"                             # pending: an answer recorded on other facts
VALLEY_ASSEMBLY_INVALID = "VALLEY_ASSEMBLY_INVALID"                         # pending: W <= 2L (no exposed channel)
VALLEY_ONE_SIDED = "VALLEY_ONE_SIDED"                                       # hold: one facet replaced (retained side unruled)
VALLEY_HOST_EXCLUDED = "VALLEY_HOST_EXCLUDED"                               # hold: a facet of the run is excluded
VALLEY_REPAIR_UNRULED = "VALLEY_REPAIR_UNRULED"                             # hold: a valley repair pick (retained sides)
VALLEY_CROSS_STRUCTURE = "VALLEY_CROSS_STRUCTURE"                           # hold: the facets are two structures
VALLEY_STEEP_OR_HIGH = "VALLEY_STEEP_OR_HIGH"                               # hold: steep / high / unknown pitch
VALLEY_TERMINATION = "VALLEY_TERMINATION"                                   # hold: not eave -> ridge / hip on both facets
VALLEY_METHOD_MISMATCH = "VALLEY_METHOD_MISMATCH"                           # hold: unequal proposed application methods
VALLEY_ALT_CAP_METHOD = "VALLEY_ALT_CAP_METHOD"                             # hold: Q2-ALT-CAP-01 (deferred assembly)
VALLEY_SUITABILITY = "VALLEY_SUITABILITY"                                   # hold: material not confirmed suitable
VALLEY_LAP_BELOW_MINIMUM = "VALLEY_LAP_BELOW_MINIMUM"                       # hold: lap under the 6 in containment
VALLEY_FIT = "VALLEY_FIT"                                                   # hold: the footprints do not fit the facets
VALLEY_INTERACTION = "VALLEY_INTERACTION"                                   # hold: an opening / footprint in the band
VALLEY_EDGE_STRIP_INTERACTION = "VALLEY_EDGE_STRIP_INTERACTION"             # hold: a Q4 Method 2 strip on the run's eave
VALLEY_BASE_HALF_FT_FALLBACK = None                                         # (never used: the package declares the base)
_VALLEY_TOL = 1e-6
_VALLEY_LEVEL_FT = 0.01                                                     # a run rising less than this is not eave -> ridge
_VALLEY_LOW_END_TYPES = ("EAVE",)
_VALLEY_HIGH_END_TYPES = ("RIDGE", "HIP")


class ValleyAssemblyError(ValueError):
    """A saved valley-assembly answer that is not a well-formed record (refused by name, never dropped, defaulted or coerced)."""


def _valley_assembly_rows(confirmed_selection, spec_assemblies=None):
    raw = (confirmed_selection or {}).get(VALLEY_ASSEMBLIES_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise ValleyAssemblyError("FRAME: valley_assemblies must be a list of valley-assembly answer records")
    out, seen_lines = {}, {}
    for r in raw:
        if not isinstance(r, Mapping) or set(r.keys()) != set(VALLEY_ASSEMBLY_ROW_KEYS):
            raise ValleyAssemblyError(f"FRAME: a valley-assembly answer must carry exactly {list(VALLEY_ASSEMBLY_ROW_KEYS)}; "
                                      f"got {r!r}")
        rid = r.get("run_id")
        if not isinstance(rid, str) or not rid:
            raise ValleyAssemblyError(f"FRAME: a valley-assembly answer names its run; got {r!r}")
        lids, hosts = r.get("line_ids"), r.get("host_face_ids")
        if not isinstance(lids, (list, tuple)) or not lids or any(not isinstance(x, str) or not x for x in lids) \
                or len(set(lids)) != len(lids):
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: line_ids must list the run's valley lines once each; "
                                      f"got {lids!r}")
        if not isinstance(hosts, (list, tuple)) or len(hosts) != 2 or any(not isinstance(x, str) or not x for x in hosts) \
                or hosts[0] == hosts[1]:
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: host_face_ids must name its two facets; got {hosts!r}")
        if not isinstance(r.get("structure_id"), str):
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: structure_id must be text; got {r.get('structure_id')!r}")
        if not _is_num(r.get("run_LF")) or not float(r.get("run_LF")) > 0:
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: run_LF must be a positive length; got {r.get('run_LF')!r}")
        if not isinstance(r.get("proposed_method"), str) or not r.get("proposed_method"):
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: proposed_method must be the facets' confirmed method; "
                                      f"got {r.get('proposed_method')!r}")
        if spec_assemblies is not None and r.get("assembly") not in spec_assemblies:
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: assembly must be one of {list(spec_assemblies)}; "
                                      f"got {r.get('assembly')!r}")
        if not isinstance(r.get("assembly"), str) or not r.get("assembly"):
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: assembly must be stated; got {r.get('assembly')!r}")
        for k in ("cap_width_in", "lap_in"):
            if not _is_num(r.get(k)) or not float(r.get(k)) > 0:
                raise ValleyAssemblyError(f"FRAME: valley run {rid}: {k} must be a confirmed positive number of inches (no "
                                          f"default, no text, no fallback); got {r.get(k)!r}")
        if r.get("suitability") not in VALLEY_SUITABILITY_VALUES:
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: suitability must be one of {list(VALLEY_SUITABILITY_VALUES)}; "
                                      f"got {r.get('suitability')!r}")
        if r.get("confirmed") is not True:
            raise ValleyAssemblyError(f"FRAME: valley run {rid}: a valley-assembly answer is saved only once confirmed "
                                      f"(confirmed must be true); got {r.get('confirmed')!r}")
        if rid in out:
            raise ValleyAssemblyError(f"FRAME: valley run {rid} is answered twice; one physical run takes one answer")
        for x in lids:
            if x in seen_lines:
                raise ValleyAssemblyError(f"FRAME: valley line {x} is answered in two runs ({seen_lines[x]}, {rid}); one "
                                          f"physical run takes one answer")
            seen_lines[x] = rid
        out[rid] = dict(r)
    return out


def _valley_capable(system_id):
    try:
        return bool(system_id) and declares_operation(system_id, VALLEY_SPEC_OPERATION)
    except Exception:                                    # noqa: BLE001 — an unregistered system has no valley assembly
        return False


def _valley_spec(system_id):
    spec = dict(require_operation(system_id, VALLEY_SPEC_OPERATION)())
    if not (_is_num(spec.get("base_width_in")) and float(spec["base_width_in"]) > 0 and _is_num(spec.get("min_lap_in"))
            and _is_num(spec.get("default_lap_in")) and spec.get("assemblies") and spec.get("kind")):
        raise _RegistryWiringError(f"FRAME: {system_id}'s {VALLEY_SPEC_OPERATION} is incomplete: {spec!r}")
    return spec


def _valley_faces_of_line(geom):
    out: Dict[str, List[str]] = {}
    for fid, f in geom.roof_faces.items():
        for lid in f.line_ids:
            out.setdefault(str(lid), []).append(str(fid))
    return out


def _valley_dir3(geom, lid):
    p = geom.lines[lid].path
    a, b = geom.points[p[0]], geom.points[p[-1]]
    v = [float(b[i]) - float(a[i]) for i in range(3)]
    n = sum(c * c for c in v) ** 0.5
    return [c / n for c in v] if n > 0 else [0.0, 0.0, 0.0]


def _valley_len3(geom, lid):
    p = geom.lines[lid].path
    return sum(sum((float(geom.points[p[i + 1]][k]) - float(geom.points[p[i]][k])) ** 2 for k in range(3)) ** 0.5
               for i in range(len(p) - 1))


def valley_run_inventory(geom, confirmed_selection):
    """Every MODBIT-style valley RUN of this roof (both facets one valley-capable covering): {run_id: run}. A run is the chain
    of collinear valley lines between the SAME two facets joined at points no other line of either facet touches. Pure
    geometry + coverings; nothing about the claim's work."""
    fol = _valley_faces_of_line(geom)
    cand: Dict[str, Tuple[str, str]] = {}
    sys_of: Dict[str, str] = {}
    for lid, line in geom.lines.items():
        if str(line.type).upper() != "VALLEY":
            continue
        faces = fol.get(str(lid), [])
        if len(faces) != 2:
            continue
        try:
            sa, sb = system_for_facet(faces[0], confirmed_selection), system_for_facet(faces[1], confirmed_selection)
        except Exception:                                # noqa: BLE001 — an unresolved covering is never a valley assembly
            continue
        if sa and sa == sb and _valley_capable(sa):
            cand[str(lid)] = tuple(sorted(faces, key=_id_sort_key))
            sys_of[str(lid)] = sa
    ends = {lid: (geom.lines[lid].path[0], geom.lines[lid].path[-1]) for lid in cand}
    parent = {lid: lid for lid in cand}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    by_pt: Dict[str, List[str]] = {}
    for lid, (a, b) in ends.items():
        by_pt.setdefault(a, []).append(lid)
        by_pt.setdefault(b, []).append(lid)
    for pt, lids in by_pt.items():
        if len(lids) != 2:
            continue
        la, lb = lids
        if cand[la] != cand[lb]:
            continue
        da, db = _valley_dir3(geom, la), _valley_dir3(geom, lb)
        cr = (da[1] * db[2] - da[2] * db[1], da[2] * db[0] - da[0] * db[2], da[0] * db[1] - da[1] * db[0])
        if sum(c * c for c in cr) ** 0.5 >= 1e-6:
            continue
        others = [o for h in cand[la] for o in geom.faces[h].line_ids if str(o) not in (la, lb)
                  and pt in (geom.lines[o].path[0], geom.lines[o].path[-1])]
        if others:
            continue
        parent[find(la)] = find(lb)
    groups: Dict[str, List[str]] = {}
    for lid in cand:
        groups.setdefault(find(lid), []).append(lid)
    runs = {}
    for members in groups.values():
        members = sorted(members, key=_id_sort_key)
        cnt: Dict[str, int] = {}
        for m in members:
            for p in ends[m]:
                cnt[p] = cnt.get(p, 0) + 1
        tips = sorted(p for p, c in cnt.items() if c == 1)
        if len(tips) != 2:
            continue                                     # not a simple chain (cannot arise from the merge rule above)
        za, zb = float(geom.points[tips[0]][2]), float(geom.points[tips[1]][2])
        low, high = (tips[0], tips[1]) if za <= zb else (tips[1], tips[0])
        order, cur, left = [], low, set(members)
        while left:
            nxt = next((m for m in left if cur in ends[m]), None)
            if nxt is None:
                break
            order.append(nxt)
            left.discard(nxt)
            cur = ends[nxt][1] if ends[nxt][0] == cur else ends[nxt][0]
        rid = "+".join(members)
        hosts = cand[members[0]]
        runs[rid] = {"run_id": rid, "line_ids": members, "chain": order, "hosts": list(hosts), "system_id": sys_of[members[0]],
                     "low": low, "high": high, "rise_ft": abs(zb - za), "LF": float(sum(_valley_len3(geom, m) for m in members))}
    return dict(sorted(runs.items(), key=lambda kv: _id_sort_key(kv[0].split("+")[0])))


def _valley_seg_cross(p, q, r, t):
    d1 = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d2 = (q[0] - p[0]) * (t[1] - p[1]) - (q[1] - p[1]) * (t[0] - p[0])
    d3 = (t[0] - r[0]) * (p[1] - r[1]) - (t[1] - r[1]) * (p[0] - r[0])
    d4 = (t[0] - r[0]) * (q[1] - r[1]) - (t[1] - r[1]) * (q[0] - r[0])
    return (d1 > _VALLEY_TOL and d2 < -_VALLEY_TOL or d1 < -_VALLEY_TOL and d2 > _VALLEY_TOL) and \
           (d3 > _VALLEY_TOL and d4 < -_VALLEY_TOL or d3 < -_VALLEY_TOL and d4 > _VALLEY_TOL)


def _valley_in_poly(pt, poly):
    c = False
    for k in range(len(poly)):
        (x1, y1), (x2, y2) = poly[k], poly[(k + 1) % len(poly)]
        if (y1 > pt[1]) != (y2 > pt[1]) and pt[0] < (x2 - x1) * (pt[1] - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _valley_end_line(geom, host, run, pid):
    """(line id, type) of the ONE line of `host` other than the run's own that meets the run's end `pid`; (None, problem)."""
    lids = [str(o) for o in geom.faces[host].line_ids if str(o) not in run["line_ids"]
            and pid in (geom.lines[o].path[0], geom.lines[o].path[-1])]
    if len(lids) != 1:
        return None, (f"{len(lids)} lines of the facet meet the run's end there" if lids
                      else "no line of the facet meets the run's end there")
    return lids[0], str(geom.lines[lids[0]].type).upper()


def valley_band_zone(geom, host, run, half_ft):
    """The band of one valley ply on ONE facet's own slope plane: from the centreline to the offset line `half_ft` into the facet,
    clipped ONLY by the run's own low-end (eave) and high-end (ridge / hip) lines — the physically installed ends. {polygon, SF,
    end_lines} or {problem}. HOLD (problem) when an end line is too short to take the full width, when any other line of the
    facet, or an opening / footprint on it, lies in the band, or when the band is degenerate. Never truncated or extrapolated."""
    frame = geom.face_frame(host)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(host).facet]
    p0, p1 = _edge_pt2(frame, geom.points[run["low"]]), _edge_pt2(frame, geom.points[run["high"]])
    ux, uy = p1[0] - p0[0], p1[1] - p0[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _VALLEY_TOL or len(poly) < 3:
        return {"problem": f"the run or the facet {host} is degenerate"}
    ux, uy = ux / ul, uy / ul
    nx, ny = -uy, ux
    mid = ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0)
    if not _valley_in_poly((mid[0] + nx * 1e-3, mid[1] + ny * 1e-3), poly):
        nx, ny = -nx, -ny
        if not _valley_in_poly((mid[0] + nx * 1e-3, mid[1] + ny * 1e-3), poly):
            return {"problem": f"facet {host} does not lie on one side of the run"}
    e_low, t_low = _valley_end_line(geom, host, run, run["low"])
    e_high, t_high = _valley_end_line(geom, host, run, run["high"])
    if e_low is None or e_high is None:
        return {"problem": (t_low if e_low is None else t_high)}
    quad_ends = []
    for e, p in ((e_low, p0), (e_high, p1)):
        path = geom.lines[e].path
        far = path[-1] if _edge_pt2(frame, geom.points[path[0]]) == p else path[0]
        xq = _edge_pt2(frame, geom.points[far])
        vx, vy = xq[0] - p[0], xq[1] - p[1]
        dn = vx * nx + vy * ny
        if dn <= _VALLEY_TOL:
            return {"problem": f"the end line {e} does not run into the facet from the run's end"}
        s = half_ft / dn
        if s > 1.0 + 1e-9:
            return {"problem": f"the end line {e} ({str(geom.lines[e].type).lower()}) is too short to take the full "
                               f"{half_ft * 12:g} in width (it reaches {dn * 12:.1f} in from the valley)"}
        quad_ends.append((p[0] + s * vx, p[1] + s * vy))
    q0, q1 = quad_ends
    if (q1[0] - p0[0]) * ux + (q1[1] - p0[1]) * uy <= (q0[0] - p0[0]) * ux + (q0[1] - p0[1]) * uy + _VALLEY_TOL:
        return {"problem": f"the run is too short for a {half_ft * 12:g} in band between its end lines"}
    quad = [p0, p1, q1, q0]
    hits = []
    for o in geom.faces[host].line_ids:
        o = str(o)
        if o in run["line_ids"] or o in (e_low, e_high):
            continue
        op = geom.lines[o].path
        a2, b2 = _edge_pt2(frame, geom.points[op[0]]), _edge_pt2(frame, geom.points[op[-1]])
        if any(_valley_seg_cross(a2, b2, quad[k], quad[(k + 1) % 4]) for k in range(4)) \
                or _valley_in_poly(a2, quad) or _valley_in_poly(b2, quad):
            hits.append(f"{o} ({str(geom.lines[o].type).lower()})")
    if hits:
        return {"problem": f"within {half_ft * 12:g} in of the valley the facet also meets " + ", ".join(sorted(hits))}
    sf = _edge_poly_area(quad)
    if not sf > _VALLEY_TOL:
        return {"problem": "the band has no area on the facet"}
    return {"polygon": quad, "SF": float(sf), "end_lines": (e_low, e_high), "end_types": (t_low, t_high)}


def _valley_band_obstructions(geom, confirmed_selection, host, quad):
    """Openings (the facet's child penetrations) and confirmed hand footprints that reach into the band."""
    out = []
    try:
        polys = _penetrations_with_user_footprints(geom, confirmed_selection, host)
    except Exception:                                    # noqa: BLE001 — an unreadable footprint is a reason to hold, not guess
        return ["a footprint on the facet that could not be read"]
    for k, pg in enumerate(polys):
        pts = [(float(p[0]), float(p[1])) for p in pg]
        if any(_valley_in_poly(p, quad) for p in pts) or any(_valley_in_poly(p, pts) for p in quad) or \
                any(_valley_seg_cross(pts[i], pts[(i + 1) % len(pts)], quad[j], quad[(j + 1) % 4])
                    for i in range(len(pts)) for j in range(4)):
            out.append(f"an opening / footprint (#{k + 1}) on facet {host}")
    return out


def _valley_picks(confirmed_selection, run_of_line):
    """{run_id: [picks]} for every valley repair pick naming a valley-assembly run's line (any host, any duplicate)."""
    out: Dict[str, List[str]] = {}
    for it in (confirmed_selection.get("single_valley_repairs", ()) or ()):
        row = _as_mapping(it)
        rid = run_of_line.get(str(row.get("valley_id")))
        if rid:
            out.setdefault(rid, []).append(f"{row.get('face_id')}:{row.get('valley_id')}")
    for it in (confirmed_selection.get("multi_valley_facets", ()) or ()):
        row = _as_mapping(it)
        for v in (row.get("valley_ids", ()) or ()):
            rid = run_of_line.get(str(v))
            if rid:
                out.setdefault(rid, []).append(f"{row.get('face_id')}:{v}")
    return out


def valley_assembly_states(geom, confirmed_selection, excluded=()):
    """FRAME MB-01b Q2-VALLEY r1 — every valley-assembly run with work, decided BEFORE any component exists: {run_id: state}.
    state: run facts + status (BILLED / PENDING / STALE / HELD) + kind + reasons + per-host detail (released runs only).
    Reads the claim's selection and geometry only; core measures, the package's declared spec sizes the base."""
    runs = valley_run_inventory(geom, confirmed_selection)
    run_of_line = {lid: rid for rid, r in runs.items() for lid in r["line_ids"]}
    specs = {}
    for r in runs.values():
        if r["system_id"] not in specs:
            specs[r["system_id"]] = _valley_spec(r["system_id"])
    all_assemblies = set()
    for sp in specs.values():
        all_assemblies.update(sp["assemblies"])
        all_assemblies.update(sp.get("deferred_assemblies", {}).keys())
    rows = _valley_assembly_rows(confirmed_selection, all_assemblies or None)
    apps = _application_method_rows(confirmed_selection)
    excluded = set(excluded or ())
    replaced = {str(_as_mapping(it)["face_id"]) for it in (confirmed_selection.get("replaced_facets", ()) or ())}
    picks = _valley_picks(confirmed_selection, run_of_line)
    high = _high_slope_faces(confirmed_selection)
    edge_rows = _edge_assembly_rows(confirmed_selection)
    states: Dict[str, Dict[str, object]] = {}
    for rid, run in runs.items():
        hosts = run["hosts"]
        rep = [h in replaced for h in hosts]
        exc = [h in excluded for h in hosts]
        if not any(rep) and rid not in picks:
            continue
        spec = specs[run["system_id"]]
        desig = "+".join(str(getattr(geom.faces.get(h), "designator", "") or h) for h in hosts)
        struct_a, struct_b = _structure_of_face(geom, hosts[0]), _structure_of_face(geom, hosts[1])
        row = rows.get(rid)
        st = {"run_id": rid, "line_ids": list(run["line_ids"]), "host_face_ids": list(hosts), "designator": desig,
              "structure_id": struct_a, "run_LF": float(run["LF"]), "system_id": run["system_id"],
              "mode": ("BOTH_REPLACED" if all(rep) else "ONE_SIDED" if any(rep) else "REPAIR_PICK"),
              "picks": sorted(picks.get(rid, ())), "proposed_method": None,
              "suggested": {"lap_in": float(spec["default_lap_in"]), "base_width_in": float(spec["base_width_in"]),
                            "assembly": spec["assemblies"][0]},
              "answers": ({k: row[k] for k in VALLEY_ASSEMBLY_ROW_KEYS if k != "run_id"} if row else None),
              "status": None, "kind": None, "reasons": [], "hosts": None, "facts": None}
        states[rid] = st
        label = f"valley run {rid} (facets {desig}, {float(run['LF']):.2f} LF)"

        def hold(kind, words, _st=st):
            _st.update(status="HELD", kind=kind, reasons=[words])

        def pend(kind, words, status="PENDING", _st=st):
            _st.update(status=status, kind=kind, reasons=[words])
        if any(exc):
            hold(VALLEY_HOST_EXCLUDED, f"{label}: facet {hosts[exc.index(True)]} is excluded from this claim, so the valley's "
                                       f"assembly cannot be completed; the whole run is held (nothing of it is billed).")
            continue
        if not all(rep):
            if any(rep):
                kept = hosts[rep.index(False)]
                hold(VALLEY_ONE_SIDED, f"{label}: only one facet is replaced. The whole valley is replaced with its "
                                       f"assembly (Owner Q2, 2026-11-28), but how far the retained facet {kept}'s membrane "
                                       f"is removed, cut back and tied in is not ruled, so the whole run is held — no "
                                       f"retained-side work is invented, and no replacement is assumed.")
            else:
                hold(VALLEY_REPAIR_UNRULED, f"{label}: a valley repair is the whole valley assembly (Owner Q2, 2026-11-28), "
                                            f"but the retained facets' removal, cutback and tie-in dimensions are not ruled, "
                                            f"so the whole run is held (picks: {', '.join(st['picks'])}). No narrow repair or "
                                            f"facet replacement is assumed.")
            continue
        if struct_a != struct_b:
            hold(VALLEY_CROSS_STRUCTURE, f"{label}: its facets belong to two structures ({struct_a or '(unnamed)'} / "
                                         f"{struct_b or '(unnamed)'}); a valley assembly across structures is held.")
            continue
        bad = []
        for h in hosts:
            pitch = getattr(geom.faces.get(h), "pitch", None)
            if pitch is None or not _is_num(pitch):
                bad.append(f"{h} has no measured pitch")
            elif _facet_pitch_tier(geom, h):
                bad.append(f"{h} is {float(pitch):g}/12 ({_facet_pitch_tier(geom, h)})")
            if h in high:
                bad.append(f"{h} is asserted high (2-story)")
        if bad:
            hold(VALLEY_STEEP_OR_HIGH, f"{label}: {'; '.join(bad)}. A steep, high or unmeasured valley's assembly and charges "
                                       f"are not ruled, so the run is held.")
            continue
        if float(run["rise_ft"]) < _VALLEY_LEVEL_FT:
            hold(VALLEY_TERMINATION, f"{label}: the run is level (it does not rise from an eave toward a ridge), so the eave "
                                     f"→ ridge valley sequence does not apply; the run is held.")
            continue
        term = []
        for h in hosts:
            e_lo, t_lo = _valley_end_line(geom, h, run, run["low"])
            e_hi, t_hi = _valley_end_line(geom, h, run, run["high"])
            if e_lo is None or t_lo not in _VALLEY_LOW_END_TYPES:
                term.append(f"facet {h} low end: " + (t_lo if e_lo is None else f"{e_lo} ({t_lo.lower()})"))
            if e_hi is None or t_hi not in _VALLEY_HIGH_END_TYPES:
                term.append(f"facet {h} high end: " + (t_hi if e_hi is None else f"{e_hi} ({t_hi.lower()})"))
        if term:
            hold(VALLEY_TERMINATION, f"{label}: only an ordinary termination is supported (an eave at the low end and a ridge "
                                     f"or hip at the high end, on both facets); here {'; '.join(term)}. Its termination "
                                     f"treatment is not ruled, so the run is held.")
            continue
        missing = [h for h in hosts if h not in apps]
        if missing:
            pend(VALLEY_ASSEMBLY_APPLICATION_METHOD,
                 f"{label}: confirm the existing and proposed application method of facet{'s' if len(missing) > 1 else ''} "
                 f"{', '.join(missing)} before the valley can be answered. Use the “Edge assembly” panel.")
            continue
        methods = {apps[h]["proposed"] for h in hosts}
        if len(methods) != 1:
            _ms = ", ".join(f"{h}: {apps[h]['proposed']}" for h in hosts)
            hold(VALLEY_METHOD_MISMATCH, f"{label}: its facets' proposed application methods differ ({_ms}); how two "
                                         f"methods meet in one valley is not ruled, so the run is held.")
            continue
        method = methods.pop()
        st["proposed_method"] = method
        if row is None:
            pend(VALLEY_ASSEMBLY_ANSWER,
                 f"{label}: confirm its valley assembly — the actual valley cap width (inches; no default), the field-cap lap "
                 f"each side (suggested {float(spec['default_lap_in']):g} in; confirm or change it) and that the materials "
                 f"suit this valley. Use the “Valley assembly” panel.")
            continue
        changed = []
        if list(row["line_ids"]) != list(run["line_ids"]):
            changed.append(f"lines {'+'.join(row['line_ids'])} → {rid}")
        if sorted(row["host_face_ids"], key=_id_sort_key) != list(hosts):
            changed.append(f"facets {'+'.join(row['host_face_ids'])} → {'+'.join(hosts)}")
        if row["structure_id"] != struct_a:
            changed.append(f"structure {row['structure_id'] or '(unnamed)'} → {struct_a or '(unnamed)'}")
        if abs(float(row["run_LF"]) - round(float(run["LF"]), 2)) > 0.005 + _VALLEY_TOL:
            changed.append(f"run length {float(row['run_LF']):.2f} → {float(run['LF']):.2f} LF")
        if row["proposed_method"] != method:
            changed.append(f"proposed application method {row['proposed_method']} → {method}")
        if changed:
            pend(VALLEY_ASSEMBLY_STALE, f"{label}: the saved valley-assembly answer was recorded on other facts "
                                        f"({'; '.join(changed)}). Reconfirm it on page 2.", status="STALE")
            continue
        if row["assembly"] not in spec["assemblies"]:
            hold(VALLEY_ALT_CAP_METHOD, f"{label}: the assembly {row['assembly']} "
                                        f"({spec.get('deferred_assemblies', {}).get(row['assembly'], 'unsupported')}: field "
                                        f"cap sheets overlapping with no separate valley cap) is deferred and not supported; "
                                        f"the run is held — no other assembly is substituted.")
            continue
        if row["suitability"] != "SUITABLE":
            hold(VALLEY_SUITABILITY, f"{label}: the materials are recorded as {row['suitability'].lower()} for this valley; "
                                     f"the run is held until the estimator confirms a suitable assembly.")
            continue
        w, lap = float(row["cap_width_in"]), float(row["lap_in"])
        if lap < float(spec["min_lap_in"]) - _VALLEY_TOL:
            hold(VALLEY_LAP_BELOW_MINIMUM, f"{label}: a field-cap lap of {lap:g} in is under the {float(spec['min_lap_in']):g} "
                                           f"in this build supports; a smaller lap needs a verified applicable detail and an "
                                           f"explicit Owner disposition, so the run is held (the lap is never reset to "
                                           f"{float(spec['default_lap_in']):g} in).")
            continue
        channel = w - 2.0 * lap
        if not channel > _VALLEY_TOL:
            pend(VALLEY_ASSEMBLY_INVALID, f"{label}: a {w:g} in valley cap with {lap:g} in laps each side leaves no exposed "
                                          f"channel (cap width must exceed twice the lap). Correct the width or the lap on "
                                          f"page 2.")
            continue
        base_half = float(spec["base_width_in"]) / 24.0
        widest = max(base_half, w / 24.0)
        per_host, problem, obstruct = [], None, []
        for h in hosts:
            zw = valley_band_zone(geom, h, run, widest)
            if "problem" in zw:
                problem = f"on facet {h}: {zw['problem']}"
                break
            obstruct.extend(_valley_band_obstructions(geom, confirmed_selection, h, zw["polygon"]))
            zb, zc, zch = (valley_band_zone(geom, h, run, base_half), valley_band_zone(geom, h, run, w / 24.0),
                           valley_band_zone(geom, h, run, channel / 24.0))
            if any("problem" in z for z in (zb, zc, zch)):
                problem = f"on facet {h}: " + next(z["problem"] for z in (zb, zc, zch) if "problem" in z)
                break
            per_host.append({"face_id": h, "designator": str(getattr(geom.faces.get(h), "designator", "") or h),
                             "facet_SF": float(_replacement_facet_area(geom, h)), "base_SF": zb["SF"], "cap_SF": zc["SF"],
                             "channel_SF": zch["SF"], "end_lines": list(zw["end_lines"]),
                             "base_polygon": [list(p) for p in zb["polygon"]],
                             "cap_polygon": [list(p) for p in zc["polygon"]],
                             "channel_polygon": [list(p) for p in zch["polygon"]]})
        if problem:
            hold(VALLEY_FIT, f"{label}: the valley plies do not fit — {problem}. Their footprints are never truncated or "
                             f"extended past the facets, so the run is held.")
            continue
        if obstruct:
            hold(VALLEY_INTERACTION, f"{label}: {', '.join(obstruct)} lies within the valley plies' footprint; how the valley "
                                     f"assembly meets it is not ruled, so the run is held.")
            continue
        strips = sorted({str(e) for ph in per_host for e in ph["end_lines"]
                         if e in edge_rows and edge_rows[e].get("method") == "METHOD_2"}, key=_id_sort_key)
        if strips:
            hold(VALLEY_EDGE_STRIP_INTERACTION, f"{label}: a Method 2 edge stripping ply is answered on {', '.join(strips)}, "
                                                f"which ends at this valley; how the stripping ply and the valley plies lap is "
                                                f"not ruled (the eave / rake corner ruling does not extend to valleys), so the "
                                                f"run is held. Method 1 at that eave is supported.")
            continue
        for ph in per_host:
            if not ph["channel_SF"] < ph["facet_SF"]:
                problem = f"the channel reaches the whole of facet {ph['face_id']}"
        if problem:
            hold(VALLEY_FIT, f"{label}: {problem}; the run is held.")
            continue
        facts = {"base_width_in": float(spec["base_width_in"]), "cap_width_in": w, "lap_in": lap, "channel_in": channel,
                 "assembly": row["assembly"], "suitability": row["suitability"], "proposed_method": method,
                 "base_SF": sum(ph["base_SF"] for ph in per_host), "cap_SF": sum(ph["cap_SF"] for ph in per_host),
                 "channel_SF": sum(ph["channel_SF"] for ph in per_host),
                 "facet_SF": sum(ph["facet_SF"] for ph in per_host)}
        # FRAME MB-01b Q2-VALLEY r1a: not released yet — every measured run is first judged against the other runs on its
        # facets (_valley_cross_run_pass); only a run that survives it is BILLED.
        st.update(status="_MEASURED", kind=None, hosts=per_host, facts=facts, label=label, base_half=base_half)
    _valley_cross_run_pass(geom, runs, specs, states)
    for rid in sorted(set(rows) - set(states), key=_id_sort_key):
        r = rows[rid]
        why = ("that run is not on this roof" if rid not in runs else
               "neither of its facets is worked any more")
        words = f"valley run {rid}: this saved valley-assembly answer no longer applies ({why}). Remove it on page 2."
        states[rid] = {"run_id": rid, "line_ids": list(r["line_ids"]), "host_face_ids": list(r["host_face_ids"]),
                       "designator": "+".join(r["host_face_ids"]), "structure_id": r["structure_id"],
                       "run_LF": float(r["run_LF"]), "system_id": None, "mode": "NO_WORK", "picks": [],
                       "proposed_method": None, "suggested": None,
                       "answers": {k: r[k] for k in VALLEY_ASSEMBLY_ROW_KEYS if k != "run_id"},
                       "status": "STALE", "kind": VALLEY_ASSEMBLY_STALE, "reasons": [words], "hosts": None, "facts": None}
    return states


# FRAME MB-01b Q2-VALLEY r1a (F-Q2-SHARED-HOST-01 / F-Q2-INTERACTION-01) — RUNS THAT SHARE A FACET. Each run's plies are
# measured on its own (valley_band_zone); here every run that would be released is judged against every other valley run on the
# SAME receiving facet, in that facet's own slope plane, from the actual installed ply polygons (valley base, valley cap and the
# exposed channel — never a nominal centre distance or an aggregate):
#   * a positive-area intersection of any ply of one run with any ply of another run is UNRULED (how two valley assemblies lap
#     on one facet is not an Owner ruling): BOTH runs are HELD by name (VALLEY_RUN_INTERACTION) before any line or channel
#     deduction exists — nothing is unioned, deducted, truncated or re-ordered;
#   * a run that would be released next to a run that is NOT released (pending, stale or held for another reason) is judged
#     against that run's valley BASE footprint (its width is the package's declared base, known before any answer); if the
#     neighbour's base cannot be measured, a ply of this run within the base half-width of the neighbour's centreline is
#     treated as touching it (unresolved -> held, never released);
#   * the released channels on one facet must leave paired field on it, or every run on that facet is held (VALLEY_FIT);
#   * an exact touch (zero area within _VALLEY_OVERLAP_TOL_SF, numerical precision only) and physically disjoint runs on a
#     shared facet are NOT held: each is released, each ply billed on its own footprint once.
# Polygons that cannot be measured (non-convex, degenerate) are a named hold, never an exception. States are rebuilt from the
# current facts on every call, so a run's later confirmation re-judges every run on its facets (no stale release).
VALLEY_RUN_INTERACTION = "VALLEY_RUN_INTERACTION"                         # hold: two valley runs' plies overlap on one facet
_VALLEY_OVERLAP_TOL_SF = 1e-6                                            # numerical precision only (1e-6 SF = 0.000144 in2)
_VALLEY_PLY_WORDS = (("base_polygon", "valley base"), ("cap_polygon", "valley cap"), ("channel_polygon", "exposed channel"))


def _valley_signed_area(pg):
    return 0.5 * sum(pg[k][0] * pg[(k + 1) % len(pg)][1] - pg[(k + 1) % len(pg)][0] * pg[k][1] for k in range(len(pg)))


def _valley_convex(pg):
    """The polygon as counter-clockwise (x, y) tuples when it is a non-degenerate convex polygon; None otherwise."""
    pts = [(float(p[0]), float(p[1])) for p in (pg or ())]
    if len(pts) < 3 or any(v != v or abs(v) == float("inf") for p in pts for v in p):
        return None
    a = _valley_signed_area(pts)
    if not abs(a) > _VALLEY_TOL:
        return None
    if a < 0:
        pts = pts[::-1]
    n = len(pts)
    for k in range(n):
        (x1, y1), (x2, y2), (x3, y3) = pts[k], pts[(k + 1) % n], pts[(k + 2) % n]
        if (x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2) < -_VALLEY_TOL:
            return None
    return pts


def _valley_overlap_sf(pa, pb):
    """The area (SF) of the intersection of two convex polygons on one slope plane (Sutherland-Hodgman); None when either polygon
    cannot be measured."""
    a, b = _valley_convex(pa), _valley_convex(pb)
    if a is None or b is None:
        return None
    out = a
    for k in range(len(b)):
        (cx1, cy1), (cx2, cy2) = b[k], b[(k + 1) % len(b)]
        side = lambda p: (cx2 - cx1) * (p[1] - cy1) - (cy2 - cy1) * (p[0] - cx1)   # noqa: E731
        src, out = out, []
        if not src:
            break
        for i in range(len(src)):
            p, q = src[i], src[(i + 1) % len(src)]
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return abs(_valley_signed_area(out)) if len(out) >= 3 else 0.0


def _valley_seg_poly_distance(a, b, pg):
    """The least distance (ft) from segment a-b to a polygon (0 when they meet)."""
    pts = [(float(p[0]), float(p[1])) for p in pg]
    if _valley_in_poly(a, pts) or _valley_in_poly(b, pts) or any(
            _valley_seg_cross(a, b, pts[k], pts[(k + 1) % len(pts)]) for k in range(len(pts))):
        return 0.0

    def pd(p, u, v):
        dx, dy = v[0] - u[0], v[1] - u[1]
        L = dx * dx + dy * dy
        t = 0.0 if L <= 0 else max(0.0, min(1.0, ((p[0] - u[0]) * dx + (p[1] - u[1]) * dy) / L))
        return ((p[0] - u[0] - t * dx) ** 2 + (p[1] - u[1] - t * dy) ** 2) ** 0.5
    return min([pd(p, a, b) for p in pts] + [pd(a, pts[k], pts[(k + 1) % len(pts)]) for k in range(len(pts))]
               + [pd(b, pts[k], pts[(k + 1) % len(pts)]) for k in range(len(pts))])


def _valley_cross_run_pass(geom, runs, specs, states):
    """Release (BILLED) or hold every measured run of `states` by the shared-facet rules in the banner above. Mutates states."""
    measured = [rid for rid, st in states.items() if st.get("status") == "_MEASURED"]
    held: Dict[str, List[str]] = {}

    def note(rid, words):
        held.setdefault(rid, [])
        if words not in held[rid]:
            held[rid].append(words)
    by_face: Dict[str, List[str]] = {}
    for rid in measured:
        for ph in states[rid]["hosts"]:
            by_face.setdefault(str(ph["face_id"]), []).append(rid)
    poly_of = {(rid, str(ph["face_id"])): ph for rid in measured for ph in states[rid]["hosts"]}
    # 1. measured run against measured run, on each shared facet
    for face, rids in sorted(by_face.items(), key=lambda kv: _id_sort_key(kv[0])):
        rids = sorted(set(rids), key=lambda k: _id_sort_key(k.split("+")[0]))
        for i in range(len(rids)):
            for j in range(i + 1, len(rids)):
                ra, rb = rids[i], rids[j]
                pa, pb = poly_of[(ra, face)], poly_of[(rb, face)]
                hits, unread = [], False
                for ka, wa in _VALLEY_PLY_WORDS:
                    for kb, wb in _VALLEY_PLY_WORDS:
                        ov = _valley_overlap_sf(pa[ka], pb[kb])
                        if ov is None:
                            unread = True
                        elif ov > _VALLEY_OVERLAP_TOL_SF:
                            hits.append(f"run {ra}'s {wa} and run {rb}'s {wb} overlap by {ov:.4f} SF")
                if hits or unread:
                    what = ("; ".join(hits) if hits else "their ply footprints could not be measured against each other")
                    for me, other in ((ra, rb), (rb, ra)):
                        note(me, f"on facet {face} it meets valley run {other}: {what}")
    # 2. measured run against a neighbouring run that is not released (its valley base footprint is still physical)
    for rid in measured:
        for ph in states[rid]["hosts"]:
            face = str(ph["face_id"])
            for orid, ost in states.items():
                if orid == rid or ost.get("status") == "_MEASURED" or orid not in runs \
                        or face not in [str(h) for h in runs[orid]["hosts"]]:
                    continue
                orun = runs[orid]
                spec = specs.get(orun["system_id"]) or {}
                try:
                    ohalf = float(spec["base_width_in"]) / 24.0
                except (KeyError, TypeError, ValueError):
                    note(rid, f"on facet {face} it meets valley run {orid} ({ost.get('status', '').lower()}), whose valley "
                              f"base width is not declared")
                    continue
                oz = valley_band_zone(geom, face, orun, ohalf)
                status = str(ost.get("status") or "").lower()
                if "problem" not in oz:
                    hits = []
                    for ka, wa in _VALLEY_PLY_WORDS:
                        ov = _valley_overlap_sf(ph[ka], oz["polygon"])
                        if ov is None or ov > _VALLEY_OVERLAP_TOL_SF:
                            hits.append(f"its {wa} " + ("cannot be measured against" if ov is None else
                                                        f"overlaps by {ov:.4f} SF") + f" the valley base of run {orid}")
                    if hits:
                        note(rid, f"on facet {face} {'; '.join(hits)} ({status}; not released)")
                else:
                    frame = geom.face_frame(face)
                    a2 = _edge_pt2(frame, geom.points[orun["low"]])
                    b2 = _edge_pt2(frame, geom.points[orun["high"]])
                    near = min(_valley_seg_poly_distance(a2, b2, ph[k]) for k, _w in _VALLEY_PLY_WORDS)
                    if near < ohalf - _VALLEY_TOL:
                        note(rid, f"on facet {face} its plies come within {near * 12:.1f} in of valley run {orid} "
                                  f"({status}; not released), whose valley base footprint cannot be measured there "
                                  f"({oz['problem']})")
    # 3. the released channels on one facet must leave paired field on it
    for face, rids in sorted(by_face.items(), key=lambda kv: _id_sort_key(kv[0])):
        live = sorted({r for r in rids if r not in held}, key=lambda k: _id_sort_key(k.split("+")[0]))
        if not live:
            continue
        fsf = float(poly_of[(live[0], face)]["facet_SF"])
        ch = sum(float(poly_of[(r, face)]["channel_SF"]) for r in live)
        if not ch < fsf - _VALLEY_TOL:
            for r in live:
                states[r].update(status="HELD", kind=VALLEY_FIT, reasons=[
                    f"{states[r]['label']}: the exposed channels of valley run{'s' if len(live) > 1 else ''} "
                    f"{', '.join(live)} ({ch:.2f} SF) leave no paired field on facet {face} ({fsf:.2f} SF); the run is held."])
                held.setdefault(r, [])
    released = {r for r in measured if not held.get(r) and states[r].get("status") == "_MEASURED"}
    for rid in measured:
        st = states[rid]
        if st.get("status") == "HELD":
            pass
        elif held.get(rid):
            st.update(status="HELD", kind=VALLEY_RUN_INTERACTION, reasons=[
                f"{st['label']}: " + "; ".join(held[rid]) + ". How two valley assemblies meet on one facet is not ruled, so "
                f"the run is held — nothing of it is billed, no channel is taken from the field, and no ply is unioned, "
                f"deducted, truncated or re-ordered."])
        else:
            f = st["facts"]
            other = 0.0
            for ph in st["hosts"]:
                face = str(ph["face_id"])
                other += sum(float(poly_of[(r, face)]["channel_SF"]) for r in set(by_face.get(face, ()))
                             if r != rid and r in released)
            f["shared_channel_SF"] = other
            f["paired_field_SF"] = f["facet_SF"] - f["channel_SF"] - other
            f["base_total_SF"] = f["facet_SF"] + f["base_SF"]
            f["cap_total_SF"] = f["paired_field_SF"] + f["cap_SF"]
            st.update(status="BILLED", kind=None)
        if st.get("status") != "BILLED":
            st.update(hosts=None, facts=None)
    for st in states.values():
        st.pop("label", None)
        st.pop("base_half", None)


def valley_host_details(states):
    """{host facet: [edge_detail ...]} — the released runs' per-facet facts threaded to each facet's package."""
    out: Dict[str, List[Dict[str, object]]] = {}
    for rid, st in states.items():
        if st.get("status") != "BILLED":
            continue
        f = st["facts"]
        for ph in st["hosts"]:
            out.setdefault(ph["face_id"], []).append({
                "kind": "MODBIT_VALLEY_ASSEMBLY", "run_id": rid, "host_face_id": ph["face_id"], "host_label": ph["designator"],
                "run_LF": float(st["run_LF"]), "base_width_in": float(f["base_width_in"]),
                "cap_width_in": float(f["cap_width_in"]), "lap_in": float(f["lap_in"]), "channel_in": float(f["channel_in"]),
                "base_SF": float(ph["base_SF"]), "cap_SF": float(ph["cap_SF"]), "channel_SF": float(ph["channel_SF"])})
    return out


def _valley_assembly_step(geom, confirmed_selection, states, components):
    """(pending, unsupported, echo) for the claim's valley-assembly runs. A released run's lines are read back from its hosts'
    components (the package billed them); each line gets ONE raw receipt (its own measured footprint, unrounded)."""
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    echo: List[Dict[str, object]] = []
    by_face = {str(c.face_id): c for c in components if c.component_type == "replacement"}
    cats = None
    for rid in sorted(states, key=lambda k: _id_sort_key(k.split("+")[0])):
        st = dict(states[rid])
        hosts = st["host_face_ids"]
        lead = hosts[0]
        if st["status"] in ("PENDING", "STALE"):
            pending.append(PendingConfirmation(kind=st["kind"], host_face_id="+".join(hosts), members=(rid,),
                                               member_keys=(("VALLEY", rid),), basis=(("run_LF", float(st["run_LF"])),),
                                               covering=(0.0, 0.0, 0.0, 0.0), reason=st["reasons"][0]))
        elif st["status"] == "HELD":
            unsupported.append(_unsupported_record(geom, lead, "valley_assembly", f"VALLEY RUN {rid}: {st['kind']}",
                                                   confirmed_selection, Exception(st["reasons"][0]), "PACKAGE_REFUSED"))
        lines, receipts = [], []
        if st["status"] == "BILLED":
            for ph in st["hosts"]:
                comp = by_face.get(ph["face_id"])
                if comp is None:
                    raise _RegistryWiringError(f"FRAME: valley run {rid}: facet {ph['face_id']} has no replacement component")
                mine = [l for l in comp.scope_lines if f"valley {rid}" in l.item and l.category_id.startswith("MODBIT_VALLEY")]
                raw_of = {"MODBIT_VALLEY_BASE_SHEET": ph["base_SF"], "MODBIT_VALLEY_CAP_SHEET": ph["cap_SF"],
                          "MODBIT_VALLEY_CHANNEL_FIELD_BASE": ph["channel_SF"]}
                if sorted(l.category_id for l in mine) != sorted(raw_of):
                    raise _RegistryWiringError(f"FRAME: {st['system_id']}'s engine billed valley run {rid} on facet "
                                               f"{ph['face_id']} as {[(l.category_id, l.item) for l in mine]!r}; a released run "
                                               f"is one base, one cap and one channel-base line per facet")
                for l in mine:
                    raw = float(raw_of[l.category_id])
                    if l.unit != "SQ" or abs(round(raw / 100.0, 4) - float(l.qty)) > 1e-9:
                        raise _RegistryWiringError(f"FRAME: valley run {rid}'s {l.category_id} line on {ph['face_id']} "
                                                   f"({l.qty} {l.unit}) is not its measured footprint {raw} SF")
                    lines.append([l.category_id, l.item, float(l.qty), l.unit, ph["face_id"]])
                    receipts.append({"run_id": rid, "structure_id": st["structure_id"], "host_face_id": ph["face_id"],
                                     "category_id": l.category_id, "item": l.item, "unit": l.unit, "raw": raw,
                                     "raw_unit": "SF", "qty": float(l.qty), "cap_width_in": st["facts"]["cap_width_in"],
                                     "lap_in": st["facts"]["lap_in"], "channel_in": st["facts"]["channel_in"]})
        st["lines"] = lines
        st["receipts"] = receipts
        echo.append(st)
    return pending, unsupported, tuple(echo)


_FINAL_ONCE = {}


def _final_assembly_once(xml_text, sel):
    """FRAME MB-01b Q2-VALLEY r1: the FULL assembly for the diagram's not-pictured receipts, computed once per (source, answers)
    and shared by the edge and valley receipts (one entry kept; the same call, answers and holds as the scope). RAISES as the
    assembly raises."""
    import hashlib as _hashlib
    import json as _json
    key = (_hashlib.sha256(str(xml_text).encode("utf-8")).hexdigest(), _json.dumps(sel, sort_keys=True, default=str))
    if key not in _FINAL_ONCE:
        _FINAL_ONCE.clear()
        _FINAL_ONCE[key] = assemble_full_roof_scope(xml_text, sel)
    return _FINAL_ONCE[key]


def valley_assembly_final_states(geom, confirmed_selection, xml_text=None):
    """{run id -> run echo} for the runs the FINAL assembly bills (the diagram's one authority, as edge_assembly_final_states).
    No source XML, no valley answers, or a refused claim: nothing is named."""
    sel = confirmed_selection or {}
    if not sel.get("replaced_facets") or not sel.get(VALLEY_ASSEMBLIES_KEY) or not xml_text:
        return {}
    try:
        r = _final_assembly_once(xml_text, sel)
    except Exception:                                    # noqa: BLE001 — fail closed: nothing is named as billed
        return {}
    return {str(e["run_id"]): e for e in (getattr(r, "valley_assemblies", ()) or ()) if e.get("status") == "BILLED"}


# =====================================================================================================================
# FRAME MB-01b Q4-EDGE r1 — THE PERIMETER EDGE ASSEMBLY (Owner field ruling MB-01 Q4 / Q5; Q4-EDGE r1 build authorization
# 2026-12-01, Amendment A2). On a WHOLE-FACET replacement of a covering whose engine bills the edge assembly, every actual
# EAVE / RAKE run that qualifies for ordinary drip edge today (the drip edge's own 95% continuous-run rule, CAP_THRESHOLD) takes
# ONE confirmed assembly instead of the bare drip edge:
#   Method 1  ONE metal (drip edge OR gutter apron) sandwiched in the covering's own plies + roofing mastic along the run;
#   Method 2  the same, plus a confirmed 6 in or 8 in cap-sheet stripping ply over the metal flange (actual facet-clipped
#             footprint on the facet's own slope plane; never a nominal rectangle past the facet; never a truncated width).
# Core MEASURES and VALIDATES (the run, its host, structure, length, the band's footprint, the estimator's answers and their
# binding); the covering's package decides the lines and their words (Edge.edge_detail). Nothing here is answered for the
# estimator: a facet with no confirmed application method, a run with no confirmed answer, an answer recorded on other facts
# (STALE) is a named PendingConfirmation; a strip that does not fit, two strips meeting at a common corner, a strip meeting
# other scoped work at its end, or a run shared by facets is a named physical hold (UnsupportedOperation; export blocked). Every
# such run's ordinary drip edge is withheld (never billed as the "complete" assembly). Valleys, pitch breaks, walls, parapets,
# ridges, hips, coursed (shake) work, repair facets and unworked / excluded facets are never touched. No automatic IWS.
# The EXISTING application method is captured (a method, or an explicit UNKNOWN — distinct from no answer) and the proposed
# method is confirmed; in this slice no Q4 physical detail depends on the existing method (the whole facet is torn off by the
# field line already billed), so an UNKNOWN existing method holds nothing. A proposed-method change makes every answer recorded
# on the old method STALE (reconfirm), and preserves every other answer.
# =====================================================================================================================
APPLICATION_METHODS_KEY = "application_methods"
EDGE_ASSEMBLIES_KEY = "edge_assemblies"
APPLICATION_METHOD_ROW_KEYS = ("face_id", "existing", "proposed", "confirmed")
EDGE_ASSEMBLY_ROW_KEYS = ("line_id", "host_face_id", "structure_id", "edge_type", "run_LF", "proposed_method", "method",
                          "metal", "metal_operation", "strip_width_in", "confirmed")
EDGE_ASSEMBLY_EDGE_TYPES = ("EAVE", "RAKE")
EDGE_ASSEMBLY_METHODS = ("METHOD_1", "METHOD_2")
EDGE_ASSEMBLY_METALS = ("DRIP_EDGE", "GUTTER_APRON")          # shared metal identities; one per run, never both
EDGE_ASSEMBLY_METAL_OPERATIONS = (R_AND_R, "INSTALL_ONLY")     # operation_dimension's canonical vocabulary
EDGE_ASSEMBLY_STRIP_WIDTHS_IN = (6.0, 8.0)                     # Method 2 only; no default, no rounding (7 in is refused)
EXISTING_METHOD_UNKNOWN = "UNKNOWN"
# The proposed method's SUGGESTED assembly (Owner Q4: an editable suggestion, never an installed fact); keyed by the package's
# own declared application-method vocabulary (its `application` profile setting). A method outside the table suggests nothing.
_EDGE_METHOD_SUGGESTION = {"COLD_ADHESIVE": "METHOD_1", "SELF_ADHERING": "METHOD_1",
                           "HOT_MOPPED": "METHOD_2", "TORCH": "METHOD_2"}
EDGE_ASSEMBLY_APPLICATION_METHOD = "EDGE_ASSEMBLY_APPLICATION_METHOD"   # pending: the facet's methods are not confirmed
EDGE_ASSEMBLY_ANSWER = "EDGE_ASSEMBLY_ANSWER"                           # pending: the run's assembly is not confirmed
EDGE_ASSEMBLY_STALE = "EDGE_ASSEMBLY_STALE"                             # pending: an answer recorded on other facts
EDGE_ASSEMBLY_STRIP_FIT = "EDGE_ASSEMBLY_STRIP_FIT"                     # hold: the strip does not fit on the facet
EDGE_ASSEMBLY_STRIP_CORNER = "EDGE_ASSEMBLY_STRIP_CORNER"               # hold: two strips overlap at a common corner
EDGE_ASSEMBLY_INTERACTION = "EDGE_ASSEMBLY_INTERACTION"                 # hold: a strip end meets other scoped work
EDGE_ASSEMBLY_AMBIGUOUS_HOST = "EDGE_ASSEMBLY_AMBIGUOUS_HOST"           # hold: the run is not owned by one facet
_EDGE_TOL = 1e-6


class EdgeAssemblyError(ValueError):
    """A saved application-method or edge-assembly answer that is not a well-formed record (refused by name, never dropped,
    defaulted or coerced)."""


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def _application_method_rows(confirmed_selection):
    raw = (confirmed_selection or {}).get(APPLICATION_METHODS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise EdgeAssemblyError("FRAME: application_methods must be a list of application-method answer records")
    out = {}
    for r in raw:
        if not isinstance(r, Mapping) or set(r.keys()) != set(APPLICATION_METHOD_ROW_KEYS):
            raise EdgeAssemblyError(f"FRAME: an application-method answer must carry exactly "
                                    f"{list(APPLICATION_METHOD_ROW_KEYS)}; got {r!r}")
        fid = r.get("face_id")
        if not isinstance(fid, str) or not fid or "+" in fid:
            raise EdgeAssemblyError(f"FRAME: an application-method answer names one facet; got {r!r}")
        for k in ("existing", "proposed"):
            if not isinstance(r.get(k), str) or not r.get(k) or r.get(k) != r.get(k).strip():
                raise EdgeAssemblyError(f"FRAME: facet {fid}: the {k} application method must be one stated value; "
                                        f"got {r.get(k)!r}")
        if r.get("proposed") == EXISTING_METHOD_UNKNOWN:
            raise EdgeAssemblyError(f"FRAME: facet {fid}: the proposed application method is never UNKNOWN — the estimator "
                                    f"confirms the method the replacement uses")
        if r.get("confirmed") is not True:
            raise EdgeAssemblyError(f"FRAME: facet {fid}: an application-method answer is saved only once confirmed "
                                    f"(confirmed must be true); got {r.get('confirmed')!r}")
        if fid in out:
            raise EdgeAssemblyError(f"FRAME: facet {fid} carries two application-method answers; one facet takes one "
                                    f"effective assignment (a group edit writes one answer per facet)")
        out[fid] = dict(r)
    return out


def _edge_assembly_rows(confirmed_selection):
    raw = (confirmed_selection or {}).get(EDGE_ASSEMBLIES_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise EdgeAssemblyError("FRAME: edge_assemblies must be a list of edge-assembly answer records")
    out = {}
    for r in raw:
        if not isinstance(r, Mapping) or set(r.keys()) != set(EDGE_ASSEMBLY_ROW_KEYS):
            raise EdgeAssemblyError(f"FRAME: an edge-assembly answer must carry exactly {list(EDGE_ASSEMBLY_ROW_KEYS)}; "
                                    f"got {r!r}")
        lid, host = r.get("line_id"), r.get("host_face_id")
        if not isinstance(lid, str) or not lid or not isinstance(host, str) or not host:
            raise EdgeAssemblyError(f"FRAME: an edge-assembly answer names its run and host facet; got {r!r}")
        if not isinstance(r.get("structure_id"), str):
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: structure_id must be text; got {r.get('structure_id')!r}")
        if r.get("edge_type") not in EDGE_ASSEMBLY_EDGE_TYPES:
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: edge_type must be one of {list(EDGE_ASSEMBLY_EDGE_TYPES)}; "
                                    f"got {r.get('edge_type')!r}")
        if not _is_num(r.get("run_LF")) or not float(r.get("run_LF")) > 0:
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: run_LF must be a positive length; got {r.get('run_LF')!r}")
        if not isinstance(r.get("proposed_method"), str) or not r.get("proposed_method"):
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: proposed_method must be the facet's confirmed method; "
                                    f"got {r.get('proposed_method')!r}")
        for k, allowed in (("method", EDGE_ASSEMBLY_METHODS), ("metal", EDGE_ASSEMBLY_METALS),
                           ("metal_operation", EDGE_ASSEMBLY_METAL_OPERATIONS)):
            if r.get(k) not in allowed:
                raise EdgeAssemblyError(f"FRAME: edge run {lid}: {k} must be one of {list(allowed)}; got {r.get(k)!r}")
        w = r.get("strip_width_in")
        if r.get("method") == "METHOD_1":
            if w is not None:
                raise EdgeAssemblyError(f"FRAME: edge run {lid}: Method 1 takes no stripping ply, so strip_width_in must be "
                                        f"null; got {w!r}")
        elif not _is_num(w) or float(w) not in EDGE_ASSEMBLY_STRIP_WIDTHS_IN:
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: a Method 2 stripping ply is 6 in or 8 in, confirmed (no default, "
                                    f"no other or intermediate width); got {w!r}")
        if r.get("confirmed") is not True:
            raise EdgeAssemblyError(f"FRAME: edge run {lid}: an edge-assembly answer is saved only once confirmed "
                                    f"(confirmed must be true); got {r.get('confirmed')!r}")
        if lid in out:
            raise EdgeAssemblyError(f"FRAME: edge run {lid} is answered twice; one physical run takes one answer")
        out[lid] = dict(r)
    return out


def _edge_capable(system_id):
    """Does this covering's engine bill the Q4 edge assembly? MEMBERSHIP, from the package's own declarations: it USES the shared
    gutter-apron and mastic identities, declares an `application` profile setting, and is not coursed."""
    try:
        uses = set(_package_uses(system_id))
        choices = _application_choices(system_id)
    except Exception:                                    # noqa: BLE001 — an unregistered system bills no edge assembly
        return False
    return {"GUTTER_APRON", "ROOFING_MASTIC"} <= uses and bool(choices) and not declares_course_top_ft(system_id)


def _application_choices(system_id):
    """The package's own declared `application` choices (its frozen profile_settings: pairs of pairs), () when none."""
    settings = dict(roof_system(system_id).profile_settings or ())
    return tuple(str(c) for c in (dict(settings.get("application") or ()).get("choices") or ()))


def _edge_strip_zone(geom, face_id, lid, width_in):
    """The Method 2 strip's actual footprint on the facet's OWN slope plane: the facet, clipped to the band 0..width
    perpendicular to the run and to the run's own extent along it (transition_events' one band clip, twice). An end line that
    slants inward clips it (that is the facet's real edge, not a truncated width); the strip never extends past the run's ends
    or the facet. HOLD when, anywhere along the run, the full width does not lie on the facet without crossing a line other
    than the run and the two lines meeting its ends. {polygon, SF, slab, depth_ft, ends, end_lines} or {problem}."""
    path = geom.lines[lid].path
    ends = (path[0], path[-1])
    depth = float(width_in) / 12.0
    frame = geom.face_frame(face_id)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(face_id).facet]
    a2, b2 = _edge_pt2(frame, geom.points[ends[0]]), _edge_pt2(frame, geom.points[ends[1]])
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _EDGE_TOL or len(poly) < 3:
        return {"problem": f"the run or the facet {face_id} is degenerate"}
    ux, uy = ux / ul, uy / ul
    nx, ny = -uy, ux
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    if (cx - a2[0]) * nx + (cy - a2[1]) * ny < 0:
        nx, ny = -nx, -ny                                  # into the facet
    slab = {"origin": a2, "normal": (nx, ny)}
    along = {"origin": a2, "normal": (ux, uy)}
    end_lines, other = set(), []
    for o in geom.faces[face_id].line_ids:
        if o == lid:
            continue
        op = geom.lines[o].path
        seg = (_edge_pt2(frame, geom.points[op[0]]), _edge_pt2(frame, geom.points[op[-1]]))
        if op[0] in ends or op[-1] in ends:
            end_lines.add(o)
        else:
            other.append((o, seg))

    def _cross(p, q, r, t):
        d1 = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        d2 = (q[0] - p[0]) * (t[1] - p[1]) - (q[1] - p[1]) * (t[0] - p[0])
        d3 = (t[0] - r[0]) * (p[1] - r[1]) - (t[1] - r[1]) * (p[0] - r[0])
        d4 = (t[0] - r[0]) * (q[1] - r[1]) - (t[1] - r[1]) * (q[0] - r[0])
        return (d1 > _EDGE_TOL and d2 < -_EDGE_TOL or d1 < -_EDGE_TOL and d2 > _EDGE_TOL) and \
               (d3 > _EDGE_TOL and d4 < -_EDGE_TOL or d3 < -_EDGE_TOL and d4 > _EDGE_TOL)

    def _inside(pt):
        c = False
        for k in range(len(poly)):
            (x1, y1), (x2, y2) = poly[k], poly[(k + 1) % len(poly)]
            if (y1 > pt[1]) != (y2 > pt[1]) and pt[0] < (x2 - x1) * (pt[1] - y1) / (y2 - y1) + x1:
                c = not c
        return c
    # the full width along the run: rays of length `depth` from points along the run (ends excluded — an end line meets the
    # run there by definition), each landing on the facet and crossing no line but an end line
    hits, short = set(), False
    for k in range(1, 40):
        f = k / 40.0
        p = (a2[0] + ux * ul * f + nx * 1e-4, a2[1] + uy * ul * f + ny * 1e-4)
        q = (p[0] + nx * depth, p[1] + ny * depth)
        crossed = [o for o, seg in other if _cross(p, q, seg[0], seg[1])]
        hits.update(crossed)
        if not crossed and not _inside(q):
            ends_cross = any(_cross(p, q, _edge_pt2(frame, geom.points[geom.lines[e].path[0]]),
                                    _edge_pt2(frame, geom.points[geom.lines[e].path[-1]])) for e in end_lines)
            if not ends_cross:
                short = True
    if hits:
        return {"problem": f"within {float(width_in):g} in of the run the facet also meets "
                           + ", ".join(f"{o} ({str(geom.lines[o].type).lower()})" for o in sorted(hits, key=_id_sort_key))}
    if short:
        return {"problem": f"the facet is not {float(width_in):g} in deep along the whole run"}
    pg = _splice_slab_clip(_splice_slab_clip(poly, slab, depth), along, ul)
    sf = _edge_poly_area(pg) if pg else 0.0
    if not sf > _EDGE_TOL:
        return {"problem": "the strip has no area on the facet"}
    return {"polygon": pg, "SF": float(sf), "slab": slab, "along": along, "run_len": ul, "depth_ft": depth, "ends": ends,
            "end_lines": sorted(end_lines, key=_id_sort_key)}


def _edge_strip_overlap_SF(geom, face_id, za, zb):
    """Area (SF) the two strips on one facet share: strip A clipped to strip B's band."""
    pg = _splice_slab_clip(_splice_slab_clip(za["polygon"], zb["slab"], zb["depth_ft"]), zb["along"], zb["run_len"])
    return _edge_poly_area(pg) if pg else 0.0


def _edge_ordinary_corner(geom, face_id, la, lb, run_echo, zones):
    """FRAME MB-01b Q4-EDGE r1a — {eave, rake, point} when two released Method 2 runs of ONE facet meet as an ORDINARY common
    eave / rake corner (the Owner's 2026-12-01 corner ruling), else None. Proven, never inferred from adjacency, shared ids or
    bounding boxes: one EAVE and one RAKE; their lines share exactly ONE end point and each is the other's end line; they are
    not (near-)collinear; and the overlap of the two strips is LOCAL to that point — every vertex of the shared region lies within
    the corner parallelogram's reach ((w_a + w_b) / sin θ) of the point and its area does not exceed that parallelogram's
    (w_a · w_b / sin θ). Any other overlap (eave / eave, rake / rake, a nonadjacent intersection, a corner whose overlap runs past
    the corner) is not this ruling's."""
    ta, tb = run_echo[la].get("edge_type"), run_echo[lb].get("edge_type")
    if {ta, tb} != {"EAVE", "RAKE"}:
        return None
    za, zb = zones[la], zones[lb]
    shared = set(za["ends"]) & set(zb["ends"])
    if len(shared) != 1 or lb not in za["end_lines"] or la not in zb["end_lines"]:
        return None
    pid = next(iter(shared))
    ua, ub = za["along"]["normal"], zb["along"]["normal"]
    sin_t = abs(ua[0] * ub[1] - ua[1] * ub[0])
    if sin_t < 0.05:
        return None
    wa, wb = float(za["depth_ft"]), float(zb["depth_ft"])
    v = _edge_pt2(geom.face_frame(face_id), geom.points[pid])
    reach, cap = (wa + wb) / sin_t + 1e-3, wa * wb / sin_t + 1e-4
    for x, y in ((za, zb), (zb, za)):
        pg = _splice_slab_clip(_splice_slab_clip(x["polygon"], y["slab"], y["depth_ft"]), y["along"], y["run_len"])
        if not pg:
            continue
        if _edge_poly_area(pg) > cap or any(((p[0] - v[0]) ** 2 + (p[1] - v[1]) ** 2) ** 0.5 > reach for p in pg):
            return None
    return {"eave": la if ta == "EAVE" else lb, "rake": lb if ta == "EAVE" else la, "point": str(pid)}


def _edge_assembly_detail_lines(contrib, detail):
    """The lines the covering's engine emits for one released run — through the SAME per-edge dispatch the roof and structure
    levels use (_edge_lines_with_ridge_vents: the contribution's own stamped system), so no new dispatch site exists."""
    lines = _edge_lines_with_ridge_vents([contrib], {}, edge_details={str(contrib.line_id): dict(detail)})
    if not lines or any(l.unit not in ("LF", "SQ") for l in lines) or any(l.category_id == "DRIP_EDGE" and
                                                                          detail["metal"] != "DRIP_EDGE" for l in lines):
        raise _RegistryWiringError(f"FRAME: {contrib.system_id}'s engine answered edge run {detail['run_id']} with {lines!r}; an "
                                   f"edge assembly is LF metal / mastic lines and at most one SQ stripping-ply line")
    return lines


def _edge_receipts(detail, lines, structure_id):
    """One RAW receipt per line: metal / mastic in LF (the measured run, unrounded), the strip in SF (the measured footprint,
    unrounded) — the report aggregates these ONCE and rounds once."""
    out = []
    for l in lines:
        if l.unit == "LF":
            raw, raw_unit = float(detail["run_LF"]), "LF"
        else:
            raw, raw_unit = float(detail["strip_SF"]), "SF"
        out.append({"run_id": detail["run_id"], "structure_id": structure_id, "category_id": l.category_id,
                    "item": l.item, "unit": l.unit, "raw": raw, "raw_unit": raw_unit, "qty": float(l.qty),
                    "operation": detail["metal_operation"] if l.category_id == detail["metal"] else None,
                    "method": detail["method"], "strip_width_in": detail["strip_width_in"]})
    return out


def _edge_assembly_step(geom, confirmed_selection, excluded, deduped_contribs, wall_echo=(), pbt_echo=(), valley_echo=()):
    """(pending, unsupported, details {run line id -> detail | None}, application echo, run echo) for the claim's Q4 edge runs.
    `details` names EVERY Q4 run: a released run maps to its detail (the package bills its assembly in place of the drip
    edge); a pending or held run maps to None (its drip edge is withheld). Empty when no replaced, in-scope facet's covering
    bills the edge assembly and no answer is saved."""
    apps = _application_method_rows(confirmed_selection)
    rows = _edge_assembly_rows(confirmed_selection)
    excluded = set(excluded or ())
    hit = sorted({m for f in list(apps) + [r["host_face_id"] for r in rows.values()] for m in f.split("+") if m in excluded})
    if hit:
        raise ValueError(f"FRAME: {hit} are listed in excluded_facets but the selection also asks to scope them (an "
                         f"application-method or edge-assembly answer). An excluded facet is not scoped at all. Fix: remove "
                         f"the answer or put the facet back in scope.")
    replaced = {str(_as_mapping(it)["face_id"]) for it in (confirmed_selection.get("replaced_facets", ()) or ())}
    eligible: Dict[str, str] = {}
    for fid in sorted(replaced, key=_id_sort_key):
        if fid in excluded or fid not in geom.roof_faces:
            continue
        sid = system_for_facet(fid, confirmed_selection)
        if sid and _edge_capable(sid):
            eligible[fid] = sid
    by_line = {str(c.line_id): c for c in deduped_contribs}
    cands: Dict[str, Dict[str, object]] = {}
    for fid, sid in eligible.items():
        for lid, e in zip(geom.faces[fid].line_ids, geom.engine_facet(fid).edges):
            lid = str(lid)
            if str(e[2]).upper() not in EDGE_ASSEMBLY_EDGE_TYPES:
                continue
            c = by_line.get(lid)
            if c is None or c.edge_type not in EDGE_ASSEMBLY_EDGE_TYPES or not float(c.edge_total_LF) > 0 \
                    or float(c.contact_LF) < CAP_THRESHOLD * float(c.edge_total_LF):
                continue                                   # not a drip-edge run today: Q4 never reaches it
            if c.system_id != sid:
                continue
            ent = cands.setdefault(lid, {"edge_type": c.edge_type, "LF": float(c.edge_total_LF), "hosts": []})
            ent["hosts"].append(fid)
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    details: Dict[str, Optional[Mapping[str, object]]] = {}
    runs_by_face: Dict[str, List[str]] = {}
    for lid, c in cands.items():
        for h in c["hosts"]:
            runs_by_face.setdefault(h, []).append(lid)

    def _pend(kind, host, members, words, basis=()):
        pending.append(PendingConfirmation(kind=kind, host_face_id=host, members=tuple(members),
                                           member_keys=tuple(("EDGE", m) for m in members), basis=tuple(basis),
                                           covering=(0.0, 0.0, 0.0, 0.0), reason=words))

    def _hold(host, lid, kind, words):
        unsupported.append(_unsupported_record(geom, host, "edge_assembly", f"EDGE RUN {lid}: {kind}", confirmed_selection,
                                               Exception(words), "PACKAGE_REFUSED"))

    # ---- the facets: one effective application-method assignment each
    app_echo: List[Mapping[str, object]] = []
    for fid, sid in eligible.items():
        runs = sorted(runs_by_face.get(fid, ()), key=_id_sort_key)
        a = apps.get(fid)
        choices = _application_choices(sid)
        desig = str(getattr(geom.faces.get(fid), "designator", "") or fid)
        if a is not None:
            bad = [k for k in ("existing", "proposed") if a[k] not in choices + ((EXISTING_METHOD_UNKNOWN,) if k == "existing"
                                                                                  else ())]
            if bad:
                raise EdgeAssemblyError(f"FRAME: facet {fid}: {bad[0]} application method {a[bad[0]]!r} is not one of "
                                        f"{list(choices)}" + (" or UNKNOWN" if bad[0] == "existing" else ""))
        status = "ANSWERED" if a is not None else ("PENDING" if runs else "NOT_REQUIRED")
        reasons = []
        if a is None and runs:
            words = (f"facet {desig} ({fid}): confirm its existing and proposed application method before its edge runs "
                     f"({', '.join(runs)}) can be answered. Use the “Edge assembly” panel.")
            reasons.append(words)
            _pend(EDGE_ASSEMBLY_APPLICATION_METHOD, fid, runs, words)
        app_echo.append({"face_id": fid, "designator": desig, "structure_id": _structure_of_face(geom, fid), "system_id": sid,
                         "choices": list(choices), "existing": a["existing"] if a else None,
                         "proposed": a["proposed"] if a else None,
                         "suggested_method": _EDGE_METHOD_SUGGESTION.get(a["proposed"]) if a else None,
                         "runs": runs, "status": status, "reasons": reasons})
    for fid in sorted(set(apps) - set(eligible), key=_id_sort_key):
        a = apps[fid]
        if fid not in geom.roof_faces:
            why = "that facet is not on this roof"
        elif fid not in replaced:
            why = "the facet is no longer marked for replacement"
        else:
            why = "the facet's covering bills no edge assembly"
        words = f"facet {fid}: this saved application-method answer no longer applies ({why}). Remove it on page 2."
        _pend(EDGE_ASSEMBLY_STALE, fid, (fid,), words)
        app_echo.append({"face_id": fid, "designator": fid, "structure_id": None, "system_id": None, "choices": [],
                         "existing": a["existing"], "proposed": a["proposed"], "suggested_method": None, "runs": [],
                         "status": "STALE", "reasons": [words]})

    # ---- the runs
    run_echo: Dict[str, Dict[str, object]] = {}
    zones: Dict[str, Mapping[str, object]] = {}
    ready: Dict[str, Dict[str, object]] = {}
    for lid in sorted(cands, key=_id_sort_key):
        c = cands[lid]
        hosts = sorted(set(c["hosts"]), key=_id_sort_key)
        fid = hosts[0]
        sid = eligible[fid]
        struct = _structure_of_face(geom, fid)
        desig = "+".join(str(getattr(geom.faces.get(h), "designator", "") or h) for h in hosts)
        a = apps.get(fid)
        row = rows.get(lid)
        base = {"run_id": lid, "host_face_id": "+".join(hosts), "designator": desig, "structure_id": struct,
                "edge_type": c["edge_type"], "run_LF": float(c["LF"]), "system_id": sid,
                "existing_method": a["existing"] if a else None, "proposed_method": a["proposed"] if a else None,
                "suggested_method": _EDGE_METHOD_SUGGESTION.get(a["proposed"]) if a else None,
                "answers": ({k: row[k] for k in EDGE_ASSEMBLY_ROW_KEYS if k not in ("line_id",)} if row else None),
                "status": None, "holds": [], "reasons": [], "facts": None, "lines": [], "receipts": []}
        run_echo[lid] = base
        details[lid] = None
        if len(hosts) > 1:
            words = (f"edge run {lid} (facet {desig}) is shared by more than one facet; which facet's edge assembly it is "
                     f"is not decided, so it is held — never assigned to one of them or billed twice.")
            base.update(status="HELD", holds=[EDGE_ASSEMBLY_AMBIGUOUS_HOST], reasons=[words])
            _hold(base["host_face_id"], lid, EDGE_ASSEMBLY_AMBIGUOUS_HOST, words)
            continue
        if a is None:
            base.update(status="PENDING", holds=[EDGE_ASSEMBLY_APPLICATION_METHOD],
                        reasons=[f"edge run {lid}: facet {desig}'s application method is not confirmed yet."])
            continue
        if row is None:
            words = (f"edge run {lid} ({c['edge_type'].lower()}, {float(c['LF']):.2f} LF, facet {desig}): confirm its edge "
                     f"assembly — Method 1 or Method 2 (suggested: "
                     f"{(base['suggested_method'] or 'none').replace('_', ' ').title()}), the metal (drip edge or gutter "
                     f"apron), whether the existing metal is replaced or none exists, and for Method 2 the 6 in or 8 in "
                     f"stripping ply. Use the “Edge assembly” panel.")
            base.update(status="PENDING", holds=[EDGE_ASSEMBLY_ANSWER], reasons=[words])
            _pend(EDGE_ASSEMBLY_ANSWER, fid, (lid,), words, basis=(("run_LF", float(c["LF"])),))
            continue
        changed = []
        if row["host_face_id"] != fid:
            changed.append(f"facet {row['host_face_id']} → {fid}")
        if row["structure_id"] != struct:
            changed.append(f"structure {row['structure_id'] or '(unnamed)'} → {struct or '(unnamed)'}")
        if row["edge_type"] != c["edge_type"]:
            changed.append(f"edge type {row['edge_type']} → {c['edge_type']}")
        if abs(float(row["run_LF"]) - round(float(c["LF"]), 2)) > 0.005 + _EDGE_TOL:
            changed.append(f"run length {float(row['run_LF']):.2f} → {float(c['LF']):.2f} LF")
        if row["proposed_method"] != a["proposed"]:
            changed.append(f"proposed application method {row['proposed_method']} → {a['proposed']}")
        if changed:
            words = (f"edge run {lid} (facet {desig}): the saved edge-assembly answer was recorded on other facts "
                     f"({'; '.join(changed)}). Reconfirm it on page 2.")
            base.update(status="STALE", holds=[EDGE_ASSEMBLY_STALE], reasons=[words])
            _pend(EDGE_ASSEMBLY_STALE, fid, (lid,), words, basis=(("run_LF", float(c["LF"])),))
            continue
        strip_sf = None
        if row["method"] == "METHOD_2":
            z = _edge_strip_zone(geom, fid, lid, float(row["strip_width_in"]))
            if "problem" in z:
                words = (f"edge run {lid} (facet {desig}): the {float(row['strip_width_in']):g} in Method 2 stripping ply does "
                         f"not fit — {z['problem']}. Its footprint is never extrapolated past the facet nor its width "
                         f"truncated, so the run's edge assembly is held.")
                base.update(status="HELD", holds=[EDGE_ASSEMBLY_STRIP_FIT], reasons=[words])
                _hold(fid, lid, EDGE_ASSEMBLY_STRIP_FIT, words)
                continue
            zones[lid] = z
            strip_sf = float(z["SF"])
        ready[lid] = {"run_id": lid, "edge_type": c["edge_type"], "run_LF": float(c["LF"]), "method": row["method"],
                      "metal": row["metal"], "metal_operation": row["metal_operation"],
                      "strip_width_in": (float(row["strip_width_in"]) if row["strip_width_in"] is not None else None),
                      "strip_SF": strip_sf}
    # ---- common corners and interactions (Method 2 strips only: a metal / mastic run is LF along its own run, exactly the
    # drip edge's rule; a strip is AREA, and two areas — or an area and other work — may share a corner)
    held_now: Dict[str, Tuple[str, str]] = {}
    m2 = sorted(zones, key=_id_sort_key)
    laps: Dict[str, List[Dict[str, object]]] = {}
    for i, la in enumerate(m2):
        for lb in m2[i + 1:]:
            fa, fb = run_echo[la]["host_face_id"], run_echo[lb]["host_face_id"]
            if fa != fb:
                continue
            ov = max(_edge_strip_overlap_SF(geom, fa, zones[la], zones[lb]),
                     _edge_strip_overlap_SF(geom, fa, zones[lb], zones[la]))
            if ov > 1e-4:
                # FRAME MB-01b Q4-EDGE r1a — the Owner's corner ruling (2026-12-01): at an ORDINARY common eave / rake corner of
                # one facet both stripping plies are installed to their own actual ends, overlapping (never butt-jointed or
                # mitered), eave ply over rake ply; each is counted in full from its own footprint (no union, deduction, waste or
                # lap allowance). Only a proven ordinary corner is released (_edge_ordinary_corner); every other overlap stays
                # held by name.
                corner = _edge_ordinary_corner(geom, fa, la, lb, run_echo, zones)
                if corner is not None:
                    eave, rake = corner["eave"], corner["rake"]
                    for x, y in ((la, lb), (lb, la)):
                        laps.setdefault(x, []).append({"with": y, "corner_point": corner["point"],
                                                       "overlap_SF": round(float(ov), 6), "over": eave, "under": rake,
                                                       "order": "eave ply over rake ply"})
                    continue
                for x, y in ((la, lb), (lb, la)):
                    words = (f"edge run {x} (facet {run_echo[x]['designator']}): its Method 2 stripping ply and run {y}'s "
                             f"overlap ({ov:.3f} SF) where they are not an ordinary common eave / rake corner of this facet. "
                             f"Only that corner is ruled (both plies full length, eave over rake); this overlap's lap or end "
                             f"treatment is not ruled (no union, seam or allowance is invented), so both runs' edge "
                             f"assemblies are held.")
                    held_now.setdefault(x, (EDGE_ASSEMBLY_STRIP_CORNER, words))
    scoped_lines: Dict[str, List[str]] = {}
    for w in (wall_echo or ()):
        if w.get("status") in ("BILLED", "PENDING", "HELD"):
            for h in (w.get("hosts") or []):
                scoped_lines.setdefault(str(h), []).append(f"wall run {w.get('line_id')}")
    for t in (pbt_echo or ()):
        if t.get("status") in ("BILLED", "PENDING", "HELD"):
            for h in (t.get("face_a_id"), t.get("face_b_id")):
                if h:
                    scoped_lines.setdefault(str(h), []).append(f"pitch break {t.get('edge_id')}")
    # FRAME MB-01b Q2-VALLEY r1: a valley-assembly run with work (released, pending or held) is scoped work at each of its lines
    for v in (valley_echo or ()):
        if v.get("status") in ("BILLED", "PENDING", "STALE", "HELD") and v.get("mode") != "NO_WORK":
            for h in (v.get("host_face_ids") or ()):
                for ln in (v.get("line_ids") or ()):
                    scoped_lines.setdefault(str(h), []).append(f"valley run {v.get('run_id')} line {ln}")
    for lid in m2:
        if lid in held_now:
            continue
        fid = run_echo[lid]["host_face_id"]
        work = {str(x.split(" ")[-1]): x for x in scoped_lines.get(fid, ())}
        meet = [work[e] for e in zones[lid]["end_lines"] if e in work]
        if meet:
            words = (f"edge run {lid} (facet {run_echo[lid]['designator']}): its Method 2 stripping ply ends at "
                     f"{', '.join(meet)}, which carries its own scoped work on this facet. Whether the same ply or membrane "
                     f"covers both is not ruled, so the run's edge assembly is held (supported work on the other run keeps "
                     f"its own quantities).")
            held_now[lid] = (EDGE_ASSEMBLY_INTERACTION, words)
    for lid, (kind, words) in sorted(held_now.items(), key=lambda kv: _id_sort_key(kv[0])):
        ready.pop(lid, None)
        run_echo[lid].update(status="HELD", holds=[kind], reasons=[words])
        _hold(run_echo[lid]["host_face_id"], lid, kind, words)
    for lid, d in ready.items():
        e = run_echo[lid]
        lines = _edge_assembly_detail_lines(by_line[lid], d)
        details[lid] = d
        e.update(status="BILLED", facts=dict(d), lines=[[l.category_id, l.item, float(l.qty), l.unit] for l in lines],
                 receipts=_edge_receipts(d, lines, e["structure_id"]))
        # FRAME MB-01b Q4-EDGE r1a: the ruled ordinary corner laps this run's full ply takes part in (a FACT for the receipt and
        # a future ARC-12 illustration; never a quantity — each ply is already counted in full from its own footprint)
        e["corner_laps"] = [dict(x) for x in laps.get(lid, ()) if x["with"] in ready]
    # ---- an answer for a line that is no longer a Q4 run in scope
    out_runs = [run_echo[k] for k in sorted(run_echo, key=_id_sort_key)]
    for lid in sorted(set(rows) - set(cands), key=_id_sort_key):
        r = rows[lid]
        host = r["host_face_id"]
        if host not in geom.roof_faces:
            why = "that facet is not on this roof"
        elif host not in replaced:
            why = "the facet is no longer marked for replacement"
        elif host not in eligible:
            why = "the facet's covering bills no edge assembly"
        else:
            why = "that line is not an eave or rake run that takes drip edge on the facet"
        words = f"edge run {lid} on {host}: this saved edge-assembly answer no longer matches a run in scope ({why}). Remove it on page 2."
        _pend(EDGE_ASSEMBLY_STALE, host, (lid,), words)
        out_runs.append({"run_id": lid, "host_face_id": host, "designator": host, "structure_id": None,
                         "edge_type": r["edge_type"], "run_LF": None, "system_id": None, "existing_method": None,
                         "proposed_method": None, "suggested_method": None,
                         "answers": {k: r[k] for k in EDGE_ASSEMBLY_ROW_KEYS if k != "line_id"},
                         "status": "STALE", "holds": [EDGE_ASSEMBLY_STALE], "reasons": [words], "facts": None, "lines": [],
                         "receipts": []})
    out_runs.sort(key=lambda e: _id_sort_key(str(e["run_id"])))
    return pending, unsupported, details, tuple(app_echo), tuple(out_runs)


def edge_assembly_final_states(geom, confirmed_selection, xml_text=None):
    """FRAME MB-01b Q4-EDGE r1 / r1a (F-Q4-DIAGRAM-01) — {run id: echo entry} for every edge run the FULL assembly releases
    (status BILLED in RoofAssemblyResult.edge_assemblies), for the diagram's not-pictured receipt ONLY. r1 re-ran the step
    without the wall-run / pitch-break echoes, so a run the assembly HOLDS (INTERACTION) was named as released; r1a reads the
    one authoritative echo — the same call, answers and holds as the scope — and never derives a quantity. No source XML, no
    answers, or a refused claim: nothing is named."""
    sel = confirmed_selection or {}
    if not sel.get("replaced_facets") or not sel.get("edge_assemblies") or not xml_text:
        return {}
    try:
        r = _final_assembly_once(xml_text, sel)          # FRAME MB-01b Q2-VALLEY r1: shared with the valley receipt
    except Exception:                                    # noqa: BLE001 — the assembly names the refusal; nothing is drawn
        return {}
    return {e["run_id"]: e for e in (getattr(r, "edge_assemblies", ()) or ()) if e.get("status") == "BILLED"}


# =====================================================================================================================
# FRAME MB-01b Q5-LAYERS r1 — CONFIRMED WHOLE-FACET LAYER STACKS AND BOARDS (Owner field ruling MB-01 Q5; the Q5 shared layer-stack
# note; Q5-LAYERS r1 build contract, Owner dispatch 2026-12-03; Director Stage B clearance 2026-12-03).
#
# SHARED (here, core): the estimator's assignment records — ONE group answer for many facets, explicit per-facet overrides (one
# effective assignment per facet; an override always wins and a group edit never rewrites it) — their validation, which facets
# need one (every replaced, in-scope facet whose covering declares `layer_stack_scope`), the physical facet area (the same whole-
# facet true area the ordinary field is built from: never its laps, channel deductions or tie-in strips), staleness, the ordered
# accessible-removal rule (a lower layer is never removed while material above it stays), Unknown / verification-required states,
# board suitability and like-kind confirmations, the holds, the gate and the receipts.
# PACKAGE (its declared operation `layer_stack_scope`): what its own layer words mean, which proposed sequence it supports and the
# physical facts / installed-board lines of a released facet.
#
# Nothing is inferred: no concealed layer from the visible covering, occupancy, a carrier estimate or an application method; an
# absent record is never a confirmed "no board / no extra layer"; Unknown is never absent; no sheathing, deck, fastener, attachment,
# waste, disposal, height change or curb work is generated. Removed layers are UNPRICED physical facts (never a tear-off line); only
# a like-kind Remove & Replace board adds a line (installed area, SF, NOT COMPARED). The ordinary new field stays ONE base + cap
# system, untouched. Every outstanding answer, stale record and named hold joins the one export gate.
# =====================================================================================================================
LAYER_STACKS_KEY = "layer_stacks"
LAYER_STACK_OPERATION = "layer_stack_scope"
LAYER_STACK_ROW_KEYS = ("assignment_id", "kind", "facets", "stack_status", "layers", "board_status", "deck", "substrate_suitable",
                        "confirmed")
LAYER_STACK_FACET_KEYS = ("face_id", "structure_id", "area_SF", "existing_method", "proposed_method")
# FRAME MB-01b Q5-LAYERS r1 (Director DIR-Q5-B-03 / BLD-Q5-B-14, persisted binding): each facet record also carries the facet's
# existing and proposed application methods AS RECORDED WHEN ITS LAYER STACK WAS CONFIRMED (both null = no application-method
# answer was recorded for that facet then). The confirmation judged the existing layers and the support's suitability for the new
# system on those methods, so a facet whose current methods differ is STALE (confirm it again) — in a group or an override, per
# facet, whatever the claim's other parts say. A record without the binding (an unapproved earlier build's shape) is refused by
# name; it is never back-filled with the current methods as if it had been confirmed on them.
LAYER_STACK_FACET_PRE_BINDING_KEYS = ("face_id", "structure_id", "area_SF")
LAYER_RECORD_KEYS = ("layer_id", "kind", "board_type", "material", "thickness_in", "operation", "suitable", "like_kind")
LAYER_ASSIGNMENT_KINDS = ("GROUP", "OVERRIDE")
LAYER_KINDS = ("ASSEMBLY", "PLY", "COVERING", "BOARD")
LAYER_BOARD_TYPES = ("ISO", "COVER")
LAYER_STATUS_VALUES = ("KNOWN", "UNKNOWN")
LAYER_DECK_VALUES = ("CONTINUOUS_WOOD", "SPACED_WOOD", "CONCRETE", "STEEL", "UNKNOWN")
LAYER_SUITABILITY_VALUES = ("SUITABLE", "UNSUITABLE", "UNKNOWN")
LAYER_MEMBRANE_OPERATIONS = ("REMOVE", "RETAIN")
LAYER_BOARD_OPERATIONS = ("RETAIN", "REMOVE_ONLY", R_AND_R)
LAYER_BOARD_MAX_THICKNESS_IN = 12.0
LAYER_STACK_AREA_TOL_SF = 0.01
LAYER_STACK_ANSWER = "LAYER_STACK_ANSWER"                       # pending: replaced facets with no confirmed stack
LAYER_STACK_STALE = "LAYER_STACK_STALE"                         # pending: an answer recorded on other facts / not applicable
LAYER_STACK_VERIFICATION = "LAYER_STACK_VERIFICATION_REQUIRED"  # hold: an Unknown that materially affects the work
LAYER_STACK_INACCESSIBLE = "LAYER_STACK_INACCESSIBLE_REMOVAL"   # hold: a lower layer removed under retained material
LAYER_STACK_SUBSTRATE = "LAYER_STACK_SUBSTRATE_UNSUITABLE"      # hold: the resulting support is not suitable (unruled work)
LAYER_BOARD_RETAIN = "LAYER_BOARD_RETAIN_UNSUITABLE"            # hold: a retained board not confirmed suitable
LAYER_BOARD_CHANGED = "LAYER_BOARD_CHANGED_UNRULED"             # hold: a replacement board that is not like kind
LAYER_STACK_LOCALIZED = "LAYER_STACK_LOCALIZED_UNRULED"         # hold: a declared stack on a facet with localized work only


class LayerStackError(ValueError):
    """A saved layer-stack answer that is not a well-formed record (refused by name, never dropped, defaulted or coerced)."""


def _ls_text(v, limit=80):
    return isinstance(v, str) and bool(v) and v == v.strip() and len(v) <= limit


def _ls_layer(aid, lay, seen):
    if not isinstance(lay, Mapping) or set(lay.keys()) != set(LAYER_RECORD_KEYS):
        raise LayerStackError(f"FRAME: layer-stack {aid}: a layer record carries exactly {list(LAYER_RECORD_KEYS)}; got {lay!r}")
    lid = lay.get("layer_id")
    if not _ls_text(lid, 40):
        raise LayerStackError(f"FRAME: layer-stack {aid}: a layer names its id; got {lid!r}")
    if lid in seen:
        raise LayerStackError(f"FRAME: layer-stack {aid}: layer {lid} is listed twice; each physical layer is listed once")
    seen.add(lid)
    kind = lay.get("kind")
    if kind not in LAYER_KINDS:
        raise LayerStackError(f"FRAME: layer-stack {aid}: layer {lid}: kind must be one of {list(LAYER_KINDS)}; got {kind!r}")
    if not _ls_text(lay.get("material"), 40):
        raise LayerStackError(f"FRAME: layer-stack {aid}: layer {lid}: the material is one stated value; got {lay.get('material')!r}")
    op, t = lay.get("operation"), lay.get("thickness_in")
    if kind == "BOARD":
        if lay.get("board_type") not in LAYER_BOARD_TYPES:
            raise LayerStackError(f"FRAME: layer-stack {aid}: board {lid}: board_type must be one of {list(LAYER_BOARD_TYPES)}; "
                                  f"got {lay.get('board_type')!r}")
        if not _is_num(t) or not 0.0 < float(t) <= LAYER_BOARD_MAX_THICKNESS_IN:
            raise LayerStackError(f"FRAME: layer-stack {aid}: board {lid}: the thickness is the measured inches (0 < t <= "
                                  f"{LAYER_BOARD_MAX_THICKNESS_IN:g}); got {t!r}")
        if op not in LAYER_BOARD_OPERATIONS:
            raise LayerStackError(f"FRAME: layer-stack {aid}: board {lid}: operation must be one of "
                                  f"{list(LAYER_BOARD_OPERATIONS)}; got {op!r}")
        if (op == "RETAIN") != isinstance(lay.get("suitable"), bool) or (op != "RETAIN" and lay.get("suitable") is not None):
            raise LayerStackError(f"FRAME: layer-stack {aid}: board {lid}: a Retain Existing board states whether it is "
                                  f"confirmed suitable (true / false); any other operation carries null; got {lay.get('suitable')!r}")
        if (op == R_AND_R) != isinstance(lay.get("like_kind"), bool) or (op != R_AND_R and lay.get("like_kind") is not None):
            raise LayerStackError(f"FRAME: layer-stack {aid}: board {lid}: a Remove & Replace board states whether the "
                                  f"replacement is like kind (true / false); any other operation carries null; "
                                  f"got {lay.get('like_kind')!r}")
    else:
        for k in ("board_type", "thickness_in", "suitable", "like_kind"):
            if lay.get(k) is not None:
                raise LayerStackError(f"FRAME: layer-stack {aid}: layer {lid}: a {kind.lower()} carries no {k}; got {lay.get(k)!r}")
        if op not in LAYER_MEMBRANE_OPERATIONS:
            raise LayerStackError(f"FRAME: layer-stack {aid}: layer {lid}: operation must be one of "
                                  f"{list(LAYER_MEMBRANE_OPERATIONS)}; got {op!r}")
    return dict(lay)


def _layer_stack_rows(confirmed_selection):
    """The saved assignment records, validated (raises LayerStackError by name). Returns (rows by id in order, group_of, override_of)."""
    raw = (confirmed_selection or {}).get(LAYER_STACKS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise LayerStackError("FRAME: layer_stacks must be a list of layer-stack assignment records")
    rows: Dict[str, Dict[str, object]] = {}
    group_of: Dict[str, str] = {}
    override_of: Dict[str, str] = {}
    for r in raw:
        if not isinstance(r, Mapping) or set(r.keys()) != set(LAYER_STACK_ROW_KEYS):
            raise LayerStackError(f"FRAME: a layer-stack assignment must carry exactly {list(LAYER_STACK_ROW_KEYS)}; got {r!r}")
        aid = r.get("assignment_id")
        if not _ls_text(aid, 64):
            raise LayerStackError(f"FRAME: a layer-stack assignment names its id; got {aid!r}")
        if aid in rows:
            raise LayerStackError(f"FRAME: layer-stack assignment {aid} is saved twice; one assignment, one record")
        kind = r.get("kind")
        if kind not in LAYER_ASSIGNMENT_KINDS:
            raise LayerStackError(f"FRAME: layer-stack {aid}: kind must be one of {list(LAYER_ASSIGNMENT_KINDS)}; got {kind!r}")
        fs = r.get("facets")
        if not isinstance(fs, (list, tuple)) or not fs:
            raise LayerStackError(f"FRAME: layer-stack {aid}: facets must be a non-empty list of facet records")
        if kind == "OVERRIDE" and len(fs) != 1:
            raise LayerStackError(f"FRAME: layer-stack {aid}: an override names exactly one facet; got {len(fs)}")
        facets = []
        for f in fs:
            if isinstance(f, Mapping) and set(f.keys()) == set(LAYER_STACK_FACET_PRE_BINDING_KEYS):
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {f.get('face_id')!r} was saved without the application "
                                      f"methods its layer stack was confirmed on (existing_method / proposed_method). It is not "
                                      f"read as confirmed on today's methods; confirm the facet's layer stack again on page 2.")
            if not isinstance(f, Mapping) or set(f.keys()) != set(LAYER_STACK_FACET_KEYS):
                raise LayerStackError(f"FRAME: layer-stack {aid}: a facet record carries exactly {list(LAYER_STACK_FACET_KEYS)}; "
                                      f"got {f!r}")
            fid = f.get("face_id")
            if not _ls_text(fid, 40) or "+" in fid:
                raise LayerStackError(f"FRAME: layer-stack {aid}: a facet record names one facet; got {fid!r}")
            if not isinstance(f.get("structure_id"), str):
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {fid}: structure_id must be text; got {f.get('structure_id')!r}")
            if not _is_num(f.get("area_SF")) or not float(f.get("area_SF")) > 0:
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {fid}: area_SF is the confirmed facet area (positive); "
                                      f"got {f.get('area_SF')!r}")
            em, pm = f.get("existing_method"), f.get("proposed_method")
            if not ((em is None and pm is None)
                    or (_ls_text(em, 40) and _ls_text(pm, 40) and pm != EXISTING_METHOD_UNKNOWN)):
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {fid}: existing_method / proposed_method are the facet's "
                                      f"application methods as recorded when the stack was confirmed — both stated (the proposed "
                                      f"method never UNKNOWN), or both null when no method was recorded; got {em!r} / {pm!r}")
            if fid in {x["face_id"] for x in facets}:
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {fid} is listed twice in one assignment")
            facets.append({"face_id": fid, "structure_id": f["structure_id"], "area_SF": float(f["area_SF"]),
                           "existing_method": em, "proposed_method": pm})
            book = group_of if kind == "GROUP" else override_of
            if fid in book:
                raise LayerStackError(f"FRAME: facet {fid} is in two layer-stack {'groups' if kind == 'GROUP' else 'overrides'} "
                                      f"({book[fid]}, {aid}); one facet takes one effective assignment")
            book[fid] = aid
        ss = r.get("stack_status")
        if ss not in LAYER_STATUS_VALUES:
            raise LayerStackError(f"FRAME: layer-stack {aid}: stack_status must be one of {list(LAYER_STATUS_VALUES)}; got {ss!r}")
        ls = r.get("layers")
        if not isinstance(ls, (list, tuple)):
            raise LayerStackError(f"FRAME: layer-stack {aid}: layers must be a list (top to bottom)")
        seen: set = set()
        layers = [_ls_layer(aid, lay, seen) for lay in ls]
        if ss == "UNKNOWN" and layers:
            raise LayerStackError(f"FRAME: layer-stack {aid}: an Unknown stack lists no layers (verification required); "
                                  f"got {len(layers)}")
        if ss == "KNOWN" and not any(l["kind"] != "BOARD" for l in layers):
            raise LayerStackError(f"FRAME: layer-stack {aid}: a known stack names at least one existing roof assembly, ply or "
                                  f"covering")
        bs = r.get("board_status")
        if not isinstance(bs, Mapping) or set(bs.keys()) != set(LAYER_BOARD_TYPES) \
                or any(v not in LAYER_STATUS_VALUES for v in bs.values()):
            raise LayerStackError(f"FRAME: layer-stack {aid}: board_status states each board type {list(LAYER_BOARD_TYPES)} "
                                  f"as KNOWN or UNKNOWN; got {bs!r}")
        for l in layers:
            if l["kind"] == "BOARD" and bs[l["board_type"]] != "KNOWN":
                raise LayerStackError(f"FRAME: layer-stack {aid}: board {l['layer_id']} is listed but its type "
                                      f"{l['board_type']} is marked UNKNOWN")
        if r.get("deck") not in LAYER_DECK_VALUES:
            raise LayerStackError(f"FRAME: layer-stack {aid}: deck must be one of {list(LAYER_DECK_VALUES)}; got {r.get('deck')!r}")
        if r.get("substrate_suitable") not in LAYER_SUITABILITY_VALUES:
            raise LayerStackError(f"FRAME: layer-stack {aid}: substrate_suitable must be one of "
                                  f"{list(LAYER_SUITABILITY_VALUES)}; got {r.get('substrate_suitable')!r}")
        if r.get("confirmed") is not True:
            raise LayerStackError(f"FRAME: layer-stack {aid}: a layer-stack answer is saved only once confirmed (confirmed must "
                                  f"be true); got {r.get('confirmed')!r}")
        rows[aid] = {"assignment_id": aid, "kind": kind, "facets": facets, "stack_status": ss, "layers": layers,
                     "board_status": dict(bs), "deck": r["deck"], "substrate_suitable": r["substrate_suitable"]}
    return rows, group_of, override_of


def _layer_stack_capable(system_id):
    try:
        return bool(system_id) and declares_operation(system_id, LAYER_STACK_OPERATION)
    except Exception:                                    # noqa: BLE001 — an unregistered system takes no layer stack
        return False


def _ls_core_holds(row, label):
    """The shared holds of one facet's effective answer: [(kind, words)] (empty = released to the package)."""
    holds = []
    layers = row["layers"]
    unknown = []
    if row["stack_status"] == "UNKNOWN":
        unknown.append("the existing roof layers")
    unknown += [f"whether any {'ISO insulation' if t == 'ISO' else 'cover'} board is present" for t in LAYER_BOARD_TYPES
                if row["board_status"][t] == "UNKNOWN"]
    removing = [l["operation"] != "RETAIN" for l in layers]
    first_kept = next((i for i, rem in enumerate(removing) if not rem), len(layers))
    if row["stack_status"] == "KNOWN" and first_kept == len(layers) and row["deck"] == "UNKNOWN":
        unknown.append("the deck the removal exposes")
    if row["substrate_suitable"] == "UNKNOWN":
        unknown.append("whether the support left after the removal suits the new system")
    if unknown:
        holds.append((LAYER_STACK_VERIFICATION,
                      f"{label}: verification required — {', '.join(unknown)} "
                      f"{'is' if len(unknown) == 1 else 'are'} Unknown. Nothing is assumed for it (Unknown is not absent): "
                      f"confirm it on page 2, or keep it Unknown and the facet stays held."))
    late = [l["layer_id"] for l in layers[first_kept + 1:] if l["operation"] != "RETAIN"]
    if late:
        holds.append((LAYER_STACK_INACCESSIBLE,
                      f"{label}: {', '.join(late)} cannot be removed while {layers[first_kept]['layer_id']} above it stays — "
                      f"removal is ordered from the top; correct the stack or the operations."))
    if row["substrate_suitable"] == "UNSUITABLE":
        holds.append((LAYER_STACK_SUBSTRATE,
                      f"{label}: the support left after the removal is marked not suitable for the new system. The work it "
                      f"needs (sheathing, a deck repair, other boards) is not ruled in this build and nothing is generated for "
                      f"it, so the facet is held."))
    for l in layers:
        if l["kind"] != "BOARD":
            continue
        if l["operation"] == "RETAIN" and l["suitable"] is not True:
            holds.append((LAYER_BOARD_RETAIN,
                          f"{label}: board {l['layer_id']} is kept but not confirmed sound and suitable; Retain Existing is "
                          f"never assumed — confirm it, or choose Remove Only / Remove & Replace."))
        if l["operation"] == R_AND_R and l["like_kind"] is not True:
            holds.append((LAYER_BOARD_CHANGED,
                          f"{label}: board {l['layer_id']} is replaced with something other than like kind (a changed "
                          f"material, thickness or buildup); that design is not ruled in this build, so the facet is held."))
    return holds


def _layer_stack_step(geom, confirmed_selection, excluded, components, field_repair_echo=(), patch_clusters=()):
    """(lines [(structure_id, ScopeLine)], pending, unsupported, echo) for the claim's Q5 layer stacks. Empty when no replaced,
    in-scope facet's covering declares `layer_stack_scope` and no answer is saved — a claim without one is byte-identical."""
    rows, group_of, override_of = _layer_stack_rows(confirmed_selection)
    excluded = set(excluded or ())
    hit = sorted({fid for fid in list(group_of) + list(override_of) if fid in excluded}, key=_id_sort_key)
    if hit:
        raise ValueError(f"FRAME: {hit} are listed in excluded_facets but a layer-stack answer also scopes them. An excluded "
                         f"facet is not scoped at all. Fix: remove the facet from its layer-stack answer or put it back in scope.")
    replaced = set(replaced_face_ids(confirmed_selection))
    eligible: Dict[str, str] = {}
    for fid in sorted(replaced, key=_id_sort_key):
        if fid in excluded or fid not in geom.roof_faces:
            continue
        sid = system_for_facet(fid, confirmed_selection)
        if _layer_stack_capable(sid):
            eligible[fid] = sid
    if not eligible and not rows:
        return [], [], [], ()
    localized = {str(c.face_id) for c in components if getattr(c, "component_type", "") != "replacement"}
    localized |= {str(e.get("host_face_id")) for e in field_repair_echo or () if isinstance(e, Mapping)}
    localized |= {str(c.get("host_face_id")) for c in patch_clusters or () if isinstance(c, Mapping)}
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    echo: List[Mapping[str, object]] = []
    lines: List[Tuple[str, ScopeLine]] = []

    def _pend(kind, host, members, words):
        pending.append(PendingConfirmation(kind=kind, host_face_id=host, members=tuple(members),
                                           member_keys=tuple(("FACET", m) for m in members), basis=(),
                                           covering=(0.0, 0.0, 0.0, 0.0), reason=words))

    def _desig(fid):
        return str(getattr(geom.faces.get(fid), "designator", "") or fid)

    # ---- every saved facet record that no longer applies (named; the estimator removes or re-confirms it)
    stale_ids = set()
    # the facets' CURRENT application methods (the claim's own answers, read exactly as the edge step reads them; (None, None) =
    # no answer recorded) — each facet record is bound to the methods it was confirmed on (Director DIR-Q5-B-03 / BLD-Q5-B-14)
    _apps_now = _application_method_rows(confirmed_selection) if rows else {}

    def _methods_now(fid):
        a = _apps_now.get(fid)
        return (a["existing"], a["proposed"]) if a is not None else (None, None)

    def _methods_words(pair):
        return ("no application method recorded" if pair == (None, None)
                else f"existing {pair[0]} / proposed {pair[1]}")
    for aid, row in rows.items():
        for f in row["facets"]:
            fid = f["face_id"]
            why = None
            if fid not in geom.roof_faces:
                why = "that facet is not on this roof"
            elif fid not in replaced:
                if fid in localized:
                    words = (f"facet {_desig(fid)} ({fid}): layer-stack answer {aid} is saved for a facet whose only work is a "
                             f"localized repair. What that repair would disturb in a declared stack is not ruled, so it is held "
                             f"— no extra removal or board is added; remove the answer or replace the whole facet.")
                    unsupported.append(_unsupported_record(geom, fid, "layer_stack", f"LAYER STACK {aid}: "
                                                           f"{LAYER_STACK_LOCALIZED}", confirmed_selection, Exception(words),
                                                           "PACKAGE_REFUSED"))
                    stale_ids.add((aid, fid))
                    echo.append({"face_id": fid, "designator": _desig(fid), "structure_id": _structure_of_face(geom, fid),
                                 "assignment_id": aid, "assignment_kind": row["kind"], "status": "HELD",
                                 "holds": [LAYER_STACK_LOCALIZED], "reasons": [words]})
                    continue
                why = "the facet is no longer marked for replacement"
            elif fid not in eligible:
                why = "the facet's covering takes no layer stack in this build"
            elif str(f["structure_id"]) != str(_structure_of_face(geom, fid)):
                why = (f"it was recorded on structure {f['structure_id'] or '(none)'} and the facet now belongs to "
                       f"{_structure_of_face(geom, fid) or '(none)'}")
            elif abs(float(f["area_SF"]) - _replacement_facet_area(geom, fid)) > LAYER_STACK_AREA_TOL_SF:
                why = (f"it was recorded for {float(f['area_SF']):.2f} SF and the facet now measures "
                       f"{_replacement_facet_area(geom, fid):.2f} SF")
            elif (f["existing_method"], f["proposed_method"]) != _methods_now(fid):
                why = (f"it was confirmed on application methods "
                       f"{_methods_words((f['existing_method'], f['proposed_method']))} and the facet's methods are now "
                       f"{_methods_words(_methods_now(fid))}")
            if why is None:
                continue
            words = (f"facet {_desig(fid)} ({fid}): layer-stack answer {aid} no longer applies ({why}). Confirm the facet's "
                     f"stack again (or remove it from the answer) on page 2.")
            _pend(LAYER_STACK_STALE, fid, (fid,), words)
            stale_ids.add((aid, fid))
            echo.append({"face_id": fid, "designator": _desig(fid), "structure_id": None, "assignment_id": aid,
                         "assignment_kind": row["kind"], "status": "STALE", "holds": [], "reasons": [words]})

    # ---- the facets that need an answer: one effective assignment each (an override wins over its group)
    unanswered = []
    units, unit_ctx = [], []
    for fid, sid in eligible.items():
        aid = override_of.get(fid) or group_of.get(fid)
        area = _replacement_facet_area(geom, fid)
        sid_struct = _structure_of_face(geom, fid)
        base = {"face_id": fid, "designator": _desig(fid), "structure_id": sid_struct, "system_id": sid, "area_SF": area,
                "assignment_id": aid, "assignment_kind": rows[aid]["kind"] if aid else None, "status": None, "holds": [],
                "reasons": [], "stack_status": None, "deck": None, "substrate_suitable": None, "board_status": None,
                "layers": [], "removal_facts": [], "retained": [], "installed": [], "receipts": [], "buildup_change_in": None}
        echo.append(base)
        if aid is None:
            unanswered.append(fid)
            base.update(status="PENDING", holds=[LAYER_STACK_ANSWER])
            continue
        row = rows[aid]
        base.update(stack_status=row["stack_status"], deck=row["deck"], substrate_suitable=row["substrate_suitable"],
                    board_status=dict(row["board_status"]), layers=[dict(l) for l in row["layers"]])
        if (aid, fid) in stale_ids:
            base.update(status="PENDING", holds=[LAYER_STACK_STALE],
                        reasons=[f"facet {_desig(fid)}: its layer-stack answer {aid} must be confirmed again."])
            continue
        label = f"facet {_desig(fid)} ({fid}, layer-stack answer {aid})"
        holds = _ls_core_holds(row, label)
        if holds:
            base.update(status="HELD", holds=[k for k, _w in holds], reasons=[w for _k, w in holds])
            for k, w in holds:
                unsupported.append(_unsupported_record(geom, fid, "layer_stack", f"LAYER STACK {aid}: {k}", confirmed_selection,
                                                       Exception(w), "PACKAGE_REFUSED"))
            continue
        units.append({"face_id": fid, "structure_id": sid_struct, "label": label, "area_SF": area,
                      "layers": [dict(l) for l in row["layers"]], "deck": row["deck"]})
        unit_ctx.append((sid, base, aid))
    if unanswered:
        names = ", ".join(_desig(f) for f in unanswered)
        _pend(LAYER_STACK_ANSWER, unanswered[0], unanswered,
              f"{len(unanswered)} replaced facet{'s' if len(unanswered) != 1 else ''} ({names}) need{'s' if len(unanswered) == 1 else ''} "
              f"the existing roof layers, boards and deck confirmed (or marked Unknown) before the replacement can be exported. "
              f"Use the “Layer stack” panel: one answer for a group of facets, with overrides only where a facet differs.")

    # ---- released facets: the package's physical facts, per covering
    by_sys: Dict[str, List[int]] = {}
    for i, (sid, _b, _a) in enumerate(unit_ctx):
        by_sys.setdefault(sid, []).append(i)
    for sid, idx in by_sys.items():
        res = require_operation(sid, LAYER_STACK_OPERATION)([units[i] for i in idx])
        if not isinstance(res, list) or len(res) != len(idx):
            raise ValueError(f"FRAME: {sid}'s layer_stack_scope returned {len(res) if isinstance(res, list) else res!r} results "
                             f"for {len(idx)} facets")
        for i, out in zip(idx, res):
            u = units[i]
            _sid, base, aid = unit_ctx[i]
            if out.get("holds"):
                base.update(status="HELD", holds=[k for k, _w in out["holds"]], reasons=[w for _k, w in out["holds"]])
                for k, w in out["holds"]:
                    unsupported.append(_unsupported_record(geom, u["face_id"], "layer_stack", f"LAYER STACK {aid}: {k}",
                                                           confirmed_selection, Exception(w), "PACKAGE_REFUSED"))
                continue
            receipts = []
            for ln, inst in zip(out.get("lines") or (), out.get("installed") or ()):
                if ln.category_id != inst.get("category_id") or abs(float(ln.qty) - float(inst["SF"])) > 1e-9:
                    raise ValueError(f"FRAME: {sid}'s layer_stack_scope line {ln.item!r} does not match its installed fact")
                lines.append((u["structure_id"], ln))
                receipts.append({"structure_id": u["structure_id"], "face_id": u["face_id"], "designator": base["designator"],
                                 "assignment_id": aid, "layer_id": inst["layer_id"], "category_id": ln.category_id,
                                 "board_type": inst["board_type"], "material": inst["material"],
                                 "thickness_in": float(inst["thickness_in"]), "item": ln.item, "SF": float(inst["SF"])})
            if len(out.get("lines") or ()) != len(out.get("installed") or ()):
                raise ValueError(f"FRAME: {sid}'s layer_stack_scope returned lines and installed facts that do not pair")
            rem_boards = sum(float(f["thickness_in"]) for f in out.get("removal_facts") or () if f.get("kind") == "BOARD")
            new_boards = sum(float(f["thickness_in"]) for f in out.get("installed") or ())
            base.update(status="RELEASED", removal_facts=[dict(f) for f in out.get("removal_facts") or ()],
                        retained=[dict(f) for f in out.get("retained") or ()],
                        installed=[dict(f) for f in out.get("installed") or ()], receipts=receipts,
                        buildup_change_in=round(float(new_boards) - float(rem_boards), 4))
    echo.sort(key=lambda e: (_struct_sort_key(str(e.get("structure_id") or "")), _id_sort_key(str(e["face_id"])),
                             str(e.get("assignment_id") or "")))
    return lines, pending, unsupported, tuple(echo)


def layer_stack_totals(echo, structure_id=None):
    """Raw physical sums from the engine's own layer-stack echo (released facets only), optionally for one structure — the ONE
    authority the reports and the comparison reconcile against. {"removed": {(kind, material, thickness_in): SF},
    "installed": {(category_id, material, thickness_in): SF}, "retained": {...}, "facets": n}. Never rounded here."""
    out = {"removed": {}, "installed": {}, "retained": {}, "facets": 0}
    for e in echo or ():
        if e.get("status") != "RELEASED" or (structure_id is not None and str(e.get("structure_id")) != str(structure_id)):
            continue
        out["facets"] += 1
        for key, src in (("removed", "removal_facts"), ("retained", "retained")):
            for f in e.get(src) or ():
                k = (f["kind"], f["material"], f.get("thickness_in"))
                out[key][k] = out[key].get(k, 0.0) + float(f["SF"])
        for r in e.get("receipts") or ():
            k = (r["category_id"], r["material"], r["thickness_in"])
            out["installed"][k] = out["installed"].get(k, 0.0) + float(r["SF"])
    return out


# =====================================================================================================================
# FRAME MB-01b R5b r1 — NATIVE EagleView PARAPET SAFETY HOLDS (Owner native-PARAPET amendment 2026-11-27: D-N3 H1-H3, D-N4)
#
# EagleView documents a `PARAPET` line type. A replaced MODBIT facet's native PARAPET run is answered by the package's own parapet
# assessment (wall_assembly_scope). Everything else a native parapet touches is HELD here by name — never billed, never given
# another package's rule, never silently dropped. Quantity-neutral: these receipts only make the claim UNRESOLVED (the one
# export gate). No summary-based billing, no count / length reconciliation, no invented host, facet, structure or length.
# Line types compare case-insensitively, as VALLEY does.
# =====================================================================================================================
NATIVE_PARAPET_TYPE = "PARAPET"
NATIVE_PARAPET_CONTACT_UNSUPPORTED = "NATIVE_PARAPET_CONTACT_UNSUPPORTED"
NATIVE_PARAPET_UNASSOCIATED = "NATIVE_PARAPET_UNASSOCIATED"
NATIVE_PARAPET_SUMMARY_WITHOUT_LINES = "NATIVE_PARAPET_SUMMARY_WITHOUT_LINES"
NATIVE_PARAPET_SUMMARY_NAMES = ("TotalParapetsCount", "TotalParapetsLength")
_NATIVE_ROOF_LEVEL = "(roof — EagleView XML)"


def _native_parapet_lines(geom) -> Tuple[str, ...]:
    return tuple(sorted((lid for lid, ln in geom.lines.items()
                         if str(getattr(ln, "type", "") or "").strip().upper() == NATIVE_PARAPET_TYPE), key=_id_sort_key))


# FRAME MB-01b R5b r1a (F-R5b-H3-QUOTE-01): the summary reader recognizes a named ATTRIBUTE whatever its quote style. XML
# allows single- or double-quoted attribute values in any order; r1 read double quotes only, so a single-quoted positive
# summary was silently missed and the export gate opened. Bounded to <ATTRIBUTE …> tags: no other XML is interpreted, no
# summary is billed or reconciled, and a summary tag this reader cannot read is returned as UNREADABLE (held by H3, by name).
_NATIVE_SUMMARY_TAG_START = re.compile(r"<ATTRIBUTE(?=[\s/>])")
_NATIVE_SUMMARY_TAG_BODY = re.compile(r"((?:[^>\"'<]|\"[^\"<]*\"|'[^'<]*')*)>")   # '<' is never legal inside a value
_NATIVE_SUMMARY_ATTR = re.compile(r"\s*([A-Za-z_:][-\w.:]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
_NATIVE_SUMMARY_ENTITY = re.compile(r"&(?:#x([0-9A-Fa-f]+)|#([0-9]+)|([A-Za-z]+));")
_XML_PREDEFINED_ENTITIES = {"lt": "<", "gt": ">", "amp": "&", "quot": '"', "apos": "'"}


def _native_summary_text(raw):
    """An attribute value with XML's predefined / numeric character references decoded; None when it holds a reference
    this bounded reader does not decode (the caller then treats it as unreadable)."""
    bad = []

    def one(m):
        try:
            if m.group(1):
                return chr(int(m.group(1), 16))
            if m.group(2):
                return chr(int(m.group(2)))
        except (ValueError, OverflowError):
            bad.append(m.group(0))
            return ""
        if m.group(3) in _XML_PREDEFINED_ENTITIES:
            return _XML_PREDEFINED_ENTITIES[m.group(3)]
        bad.append(m.group(0))
        return ""
    text = _NATIVE_SUMMARY_ENTITY.sub(one, raw)
    return None if bad else text


def _native_parapet_summary(xml_text) -> List[Tuple[str, str]]:
    """[(name, raw value)] of every parapet SUMMARY attribute (<ATTRIBUTE name="TotalParapets…" value="…"/>), attributes read
    by name in any order, single- or double-quoted (FRAME MB-01b R5b r1a). A missing or undecodable value is returned as None;
    a summary-looking tag whose attributes cannot be read (unquoted or unbalanced value, duplicate attribute) is returned with
    a None value too — never dropped, never given a number."""
    out = []
    text = str(xml_text or "")
    for start in _NATIVE_SUMMARY_TAG_START.finditer(text):
        pos = start.end()
        body_m = _NATIVE_SUMMARY_TAG_BODY.match(text, pos)
        if body_m:
            body, readable = body_m.group(1), True
        else:                                      # unbalanced quotes: the raw text up to the next '>' (or end), unreadable
            end = text.find(">", pos)
            body, readable = text[pos:(end if end >= 0 else len(text))], False
        attrs, i, rest = {}, 0, body.rstrip()
        if rest.endswith("/"):
            rest = rest[:-1]
        while readable and i < len(rest):
            a = _NATIVE_SUMMARY_ATTR.match(rest, i)
            if not a:
                readable = rest[i:].strip() == ""
                break
            key = a.group(1)
            val = a.group(2) if a.group(2) is not None else a.group(3)
            if key in attrs:                       # a duplicate attribute is not well-formed XML
                readable = False
                break
            attrs[key] = _native_summary_text(val)
            i = a.end()
        if readable:
            name = attrs.get("name")
            if name in NATIVE_PARAPET_SUMMARY_NAMES:
                out.append((name, attrs.get("value")))
        elif "TotalParapets" in body:
            named = [n for n in NATIVE_PARAPET_SUMMARY_NAMES if n in body]
            out.append((named[0] if len(named) == 1 else "TotalParapets (unreadable ATTRIBUTE)", None))
    return out


def _roof_level_receipt(event, words):
    return UnsupportedOperation(face_id="", designator=_NATIVE_ROOF_LEVEL, component_type="native_parapet", event=str(event),
                                system_id="all roof systems", kind="PACKAGE_REFUSED", reason=str(words))


def _native_parapet_holds(geom, xml_text, components, confirmed_selection, wall_echo) -> List[UnsupportedOperation]:
    out: List[UnsupportedOperation] = []
    native = _native_parapet_lines(geom)
    native_set = set(native)
    # H3 — a parapet summary with no native line to place it: fail closed (positive, negative, non-finite or unparseable)
    if not native:
        bad = []
        for name, raw in _native_parapet_summary(xml_text):
            try:
                v = float(raw)
            except (TypeError, ValueError):
                bad.append(f"{name}={raw!r} (unreadable)")
                continue
            if v != v or v in (float("inf"), float("-inf")) or v < 0:
                bad.append(f"{name}={raw!r} (invalid)")
            elif v > 0:
                bad.append(f"{name}={raw!r}")
        if bad:
            out.append(_roof_level_receipt(
                f"PARAPET SUMMARY: {NATIVE_PARAPET_SUMMARY_WITHOUT_LINES}",
                f"the EagleView file reports parapets ({'; '.join(bad)}) but contains no PARAPET line to locate them on a "
                f"facet, so their length, host and structure are unknown. Nothing is billed from a summary; the claim is held "
                f"until a file with parapet lines is used or the parapets are otherwise resolved."))
        return out
    # H2 — a native line no ROOF face references (including a line only a WALL / other face references)
    roof_refs = {lid for f in geom.roof_faces.values() for lid in f.line_ids}
    for lid in native:
        if lid not in roof_refs:
            other = sorted({fid for fid, f in geom.faces.items() if lid in f.line_ids}, key=_id_sort_key)
            out.append(_roof_level_receipt(
                f"NATIVE PARAPET {lid}: {NATIVE_PARAPET_UNASSOCIATED}",
                f"EagleView line {lid} is typed PARAPET but no roof facet references it"
                + (f" (only {', '.join(other)}, not roof facets)" if other else "")
                + ", so its host facet, structure and length cannot be resolved. Nothing is billed for it and no facet is "
                  "assumed; the claim is held."))
    # H1 — positive contact of an affected host that no supported native assessment covers (judged per host, before dedupe)
    covered: Dict[str, set] = {}
    for e in wall_echo or ():
        if str(e.get("edge_type") or "").strip().upper() == NATIVE_PARAPET_TYPE and e.get("status") != "STALE":
            covered.setdefault(str(e["line_id"]), set()).update(str(h) for h in (e.get("hosts") or ()))
    replaced = set(replaced_face_ids(confirmed_selection))
    seen = set()
    for comp in components:
        for c in (comp.edge_contributions or ()):
            lid = str(c.line_id)
            if lid not in native_set or float(c.contact_LF) <= 0:
                continue
            members = [m for m in str(comp.face_id).split("+") if m]
            if members and all(m in covered.get(lid, ()) for m in members):
                continue
            key = (lid, str(comp.face_id))
            if key in seen:
                continue
            seen.add(key)
            sid = ""
            try:
                sid = system_for_facets(members, confirmed_selection, "module2_assembly: native PARAPET contact") \
                    if len(members) > 1 else system_for_facet(members[0], confirmed_selection)
            except Exception:  # noqa: BLE001  (a multi-system host is itself the unsupported condition)
                sid = "+".join(str(system_for_facet(m, confirmed_selection)) for m in members)
            if not sid or not declares_operation(sid, WALL_ASSEMBLY_OPERATION):
                why = f"the {sid or 'unattributed'} roof-system package has no parapet assembly (no other package's rule is borrowed)"
            elif not all(m in replaced for m in members):
                why = "the facet is not marked for full replacement, and partial parapet work is not supported"
            else:
                why = "no current parapet assessment covers this host (shared, stale or unresolved host / structure)"
            out.append(_unsupported_record(
                geom, comp.face_id, "native_parapet", f"NATIVE PARAPET {lid}: {NATIVE_PARAPET_CONTACT_UNSUPPORTED}",
                confirmed_selection,
                Exception(f"EagleView line {lid} is typed PARAPET and this work touches {float(c.contact_LF):.2f} LF of it on "
                          f"{comp.face_id}, but {why}. Nothing is billed for the parapet here; the claim is held."),
                "PACKAGE_REFUSED"))
    return out


def _structure_of_face(geom: EagleViewGeometry, face_id: str) -> str:
    """The <ROOF id="…"> a component sits in. A notch label like 'F21+F22' takes its first member; an
    empty structure_id (no ROOF nesting in the XML) collapses to '' so a lone structure stays anonymous."""
    first = str(face_id).split("+")[0]
    face = geom.faces.get(first)
    return (getattr(face, "structure_id", "") or "") if face is not None else ""


def _held_boundary_edge_filter(contribs, transition_holds):
    """FRAME MB-01a r1 (G06): drop the contributions of a held SYSTEM_BOUNDARY transition's line ONLY when they come
    from facets of DIFFERENT systems — exactly the case _dedupe_edge_contributions would otherwise raise on for the whole
    claim. That line is the held edge itself, already named by its receipt (and its EagleView type bills nothing in
    either engine today). A line contributed by one system only, and every other line, passes unchanged; with no held
    boundary this returns the list as given."""
    lines = {eid for eid, h in (transition_holds or {}).items() if h.get("kind") == SYSTEM_BOUNDARY}
    if not lines:
        return contribs
    systems: Dict[str, set] = {}
    for c in contribs:
        if c.line_id in lines:
            systems.setdefault(c.line_id, set()).add(c.system_id)
    mixed = {lid for lid, ss in systems.items() if len(ss) > 1}
    if not mixed:
        return contribs
    return [c for c in contribs if c.line_id not in mixed]


def _aggregate_by_structure(geom: EagleViewGeometry, components, confirmed_selection, active_transitions,
                            component_lines=(), transition_holds=None,
                            superseded=None,
                            reinforcement_widths=None,
                            splice_kwargs=None,
                            convex_scope=None,
                            mixed_scope=None,
                            edge_details=None) -> Tuple[Tuple[str, Tuple[AggregatedScopeLine, ...]], ...]:
    """Per-structure material lists, one aggregation per <ROOF id>. Reuses the SAME steps the global
    aggregation uses (appurtenance dedup, edge dedup + ridge vents, transition expansion, trade-order
    aggregation), scoped to each structure's own components. Physically separate structures share no
    edge, so per-structure edge dedup equals the global dedup — which is why the single-structure entry
    comes out byte-identical to aggregated_scope."""
    comps_by_structure: "MutableMapping[str, List]" = {}
    for comp in components:
        comps_by_structure.setdefault(_structure_of_face(geom, comp.face_id), []).append(comp)
    # FRAME WS03j (WS-K-08): the same seam runs the roof-level expansion joins (one authority, re-read from the geometry)
    _ws08_seam_s = _ws08_seam_runs(geom, _ws08_groups(geom, {tuple(c.source_ids): c for c in emit_merged_slope_candidates(geom)},
                                                      confirmed_selection))

    trans_by_structure: "MutableMapping[str, List]" = {}
    trans_sys_by_structure: "MutableMapping[str, List[str]]" = {}        # FRAME v105.3: each transition's roof system
    _profile = _shake_measurements_from_selection(confirmed_selection)   # v90: same profile the bands used
    if active_transitions:
        selected_ids = set(selected_transition_repairs(confirmed_selection))
        metal_facts = transition_metal_facts(confirmed_selection)      # v91: same reading as the roof level
        path_r_ids = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}   # v92 Path R
        valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
        for t in active_transitions:
            sid = _structure_of_face(geom, t.face_a_id)
            trans_sys_by_structure.setdefault(sid, []).append(system_for_facets(
                (t.face_a_id, t.face_b_id), confirmed_selection, f"module2_assembly: the per-structure transition {t.edge_id}"))
            trans_by_structure.setdefault(sid, []).append(Transition(
                contact_LF=transition_contact_lf(geom, t, valley_ids, confirmed_selection),   # ARC-06a: per facet
                edge_total_LF=float(t.edge_total_LF),
                selected=t.edge_id in selected_ids,
                metal=metal_facts.get(str(t.edge_id)),
                replaced=t.edge_id in path_r_ids,
                reinforcement_width_in=(reinforcement_widths or {}).get(str(t.edge_id)),   # FRAME MB-01b R3a r1
                **(splice_kwargs or {}).get(str(t.edge_id), {})))                          # FRAME MB-01b R3a-OS r1
    # FRAME MB-01b R3b r1: each released convex run joins its OWN structure (its lead's facets), after that structure's ordinary
    # transitions — the same Transition the roof level bills, so the per-structure and pooled layers agree by construction.
    for _run, _tr, _sys in (convex_scope or ()):
        sid = _structure_of_face(geom, _run.face_a_id)
        trans_sys_by_structure.setdefault(sid, []).append(_sys)
        trans_by_structure.setdefault(sid, []).append(_tr)
    # FRAME MB-01b R3c r1: each released mixed run's two sides join its OWN structure (§1j: both hosts in one structure), after the
    # convex runs — the same Transitions the roof level bills, so the per-structure and pooled lines agree by construction.
    for _mrun, _mtr, _msys in (mixed_scope or ()):
        _msid = _structure_of_face(geom, _mrun.shake_face_id)
        trans_sys_by_structure.setdefault(_msid, []).append(_msys)
        trans_by_structure.setdefault(_msid, []).append(_mtr)

    # FRAME AP-04b r2: each rain-cap line joins its marker's structure — including a structure whose ONLY work is a
    # rain cap, which then lists that line alone (no edge, transition or area is invented for it). FRAME IMPFIX29: each building's own eave ice &
    # water line comes the same way; its building always has the component whose eave it is.
    _cl_by_structure: "MutableMapping[str, List[ScopeLine]]" = {}
    for _sid, _l in component_lines:
        _cl_by_structure.setdefault(_sid, []).append(_l)
    out: List[Tuple[str, Tuple[AggregatedScopeLine, ...]]] = []
    for sid in sorted(set(comps_by_structure) | set(_cl_by_structure), key=_struct_sort_key):
        if sid not in comps_by_structure:
            out.append((sid, tuple(_aggregate_lines(_cl_by_structure[sid]))))
            continue
        seen_appurt: set = set()
        non_edge: List[ScopeLine] = []
        edge_contribs: List[EdgeContribution] = []
        for comp in comps_by_structure[sid]:
            gid = next((a.group for a in comp.iface.appurts if a.group is not None), None)
            for line in comp.scope_lines:
                if line.category_id in _EDGE_DRIVEN_CATEGORIES:
                    continue
                if gid is not None and line.category_id in _APPURT_MATERIAL_CATEGORIES:
                    key = (gid, line.category_id)
                    if key in seen_appurt:
                        continue
                    seen_appurt.add(key)
                non_edge.append(line)
            # FRAME v105.3: stamped exactly as at the roof level — the component's face id is in hand.
            if comp.edge_contributions:
                _csys = system_for_facet(comp.face_id, confirmed_selection)
                edge_contribs.extend(replace(c, system_id=_csys) for c in comp.edge_contributions)
        deduped = _dedupe_edge_contributions(_held_boundary_edge_filter(edge_contribs, transition_holds))   # MB-01a r1
        _sup_ids = frozenset(l for l, s in (superseded or {}).items() if s == sid)
        deduped = _ws08_join_seam_runs(deduped, geom, _ws08_seam_s,                                  # FRAME WS03j (WS-K-08)
                                       keep_ids=frozenset(_ridge_vents(confirmed_selection)) | frozenset(edge_details or {}) | _sup_ids)
        edge_lines = _edge_lines_with_ridge_vents(deduped, _ridge_vents(confirmed_selection),   # R5b r1: own structure only
                                                  edge_details=edge_details,   # FRAME MB-01b Q4-EDGE r1
                                                  superseded=frozenset(l for l, s in (superseded or {}).items() if s == sid))
        # FRAME v105.3: grouped by roof system in first-appearance order, as at the roof level — one group, one list,
        # the same order, when there is one system.
        _groups: Dict[str, List[Transition]] = {}
        for _sys, tr in zip(trans_sys_by_structure.get(sid, ()), trans_by_structure.get(sid, ())):
            _groups.setdefault(_sys, []).append(tr)
        trans_lines = tuple(l for _sys, _trs in _groups.items()
                            for l in roof_system(_sys).expand_scope(M1Interface(transitions=_trs, measured_profile=_profile),
                                                                    repair_factor=1.0))
        out.append((sid, tuple(_aggregate_lines([*non_edge, *edge_lines, *trans_lines,
                                                 *_cl_by_structure.get(sid, ())]))))
    return tuple(out)


# ============================== FRAME AP-04b r2 — THE VENT-PIPE RAIN CAP AND COLLAR ==============================
# The owner's physical rule: a rain cap (alone, or with its collar) is OPTIONAL WORK ON A 6 IN / 8 IN PIPE JACK'S OWN
# PENETRATION, chosen by the user on that marker and independent of whether the jack itself is replaced. It opens no
# roof: this pass reads NO geometry beyond the marker's identity and host, makes NO component, carves nothing, and
# emits no APPURT_IWS, patch, jack line or area. Each chosen marker bills exactly ONE line, RAIN_CAP or
# RAIN_CAP_COLLAR (appurtenance_types.component_line), 1 EA, platform-neutral, under the host's structure. Pipe jacks
# are not linkable, so nothing is deduplicated by group: two markers are two caps.
#
# FAIL CLOSED. The rows are the derived `appurtenance_components` overlay page 2 builds from its markers. Every row is
# checked against what the engine itself knows before ANY line is billed: its shape and size
# (validate_component_row), that its XML marker is a penetration of this roof hosted where the row says, that a hand
# marker is a confirmed hand item of the same jack type on the same facet, that an XML marker billed as a repair has the
# same jack type, and that no marker is named twice. Anything else RAISES JackComponentError — the scope is refused,
# nothing is billed, nothing can be exported.
JACK_COMPONENT_CITATION = "vent-pipe termination"


def _jack_component_lines(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object]):
    """[(structure_id, ScopeLine)] — one rain-cap line per chosen marker, in a fixed order (XML markers, then hand
    markers, each by id). Empty when the selection has no `appurtenance_components` (every claim before AP-04b r2)."""
    raw = confirmed_selection.get("appurtenance_components", ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise JackComponentError("appurtenance_components must be a list of rain-cap rows")
    if not raw:
        return []
    xml_rows = {}
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()) or ():
        r = _as_mapping(item)
        xml_rows[str(r.get("penetration_face_id"))] = r
    user_rows = {}
    for item in confirmed_selection.get("user_appurtenance_repairs", ()) or ():
        r = _as_mapping(item)
        if r.get("designator") is not None:
            user_rows[str(r.get("designator"))] = r
    checked, seen = [], set()
    for item in raw:
        row = _validate_component_row(dict(item) if isinstance(item, Mapping) else item)
        mid, host, jt = row["marker_id"], row["host_face_id"], row["jack_type"]
        key = (row["source"], mid)
        if key in seen:
            raise JackComponentError(f"rain-cap marker {mid} is named twice; one marker is one pipe jack")
        seen.add(key)
        if host not in geom.roof_faces:
            raise JackComponentError(f"rain-cap marker {mid}: host {host!r} is not a roof facet of this measurement")
        if row["source"] == "XML":
            if mid not in geom.penetration_faces:
                raise JackComponentError(f"rain-cap marker {mid} is not a penetration of this measurement")
            if _host_face_for_penetration(geom, mid) != host:
                raise JackComponentError(f"rain-cap marker {mid} is hosted by {_host_face_for_penetration(geom, mid)}, "
                                         f"not {host}")
            billed = xml_rows.get(mid)
            if billed is not None and str(billed.get("kind_label") or "").strip().upper() != jt:
                raise JackComponentError(f"rain-cap marker {mid} is a {jt} here but billed as "
                                         f"{billed.get('kind_label')!r}")
        else:
            hand = user_rows.get(mid)
            if hand is None:
                raise JackComponentError(f"rain-cap marker {mid} is not a confirmed hand-placed item")
            if str(hand.get("host_facet_id") or "") != host:
                raise JackComponentError(f"rain-cap marker {mid} is on {hand.get('host_facet_id')!r}, not {host}")
            if str(hand.get("kind_label") or "").strip().upper() != jt:
                raise JackComponentError(f"rain-cap marker {mid} is a {jt} here but the item is "
                                         f"{hand.get('kind_label')!r}")
        checked.append(row)
    checked.sort(key=lambda r: (0 if r["source"] == "XML" else 1, _id_sort_key(r["marker_id"])))
    out = []
    for r in checked:
        cat, item_text = _component_line(r["rain_cap"], r["collar"])
        out.append((_structure_of_face(geom, r["host_face_id"]),
                    ScopeLine(item_text, cat, 1.0, "EA", "CONFIRM", JACK_COMPONENT_CITATION)))
    return out


# ============================== FRAME AP-04c r1 — THE CHIMNEY-TOP PARTS ==============================
# Owner chimney-top rulings v3: a chimney's flue caps (the user's count), one chase cover, one shroud (exclusive of every
# other top part) and any number of vent-pipe rain caps / rain caps and collars (AP-04b's assembly, through the chimney) are
# OPTIONAL Remove & Replace work on the chimney, chosen whether or not its flashing is repaired. Like the rain-cap pass
# above, this pass reads NO geometry beyond each marker's identity and host: no component, no carve, no APPURT_IWS, no
# chimney flashing, no jack, no membrane leg, counterflashing or patch, no area. Each part bills under the host's structure,
# platform-neutral, EA, citing its operation.
#
# FAIL CLOSED, before anything is billed: every row's shape (validate_chimney_top_row); an XML marker is a penetration of
# this roof hosted where the row says, billed (if its flashing is repaired) as a CHIMNEY in the same group; a hand marker is
# a confirmed hand CHIMNEY on that host in the same group; no marker is named twice; and, over each linked chimney, each
# kind of part is listed on ONE marker and a shroud stands alone (check_chimney_top_group). Anything else RAISES
# ChimneyTopError — the scope is refused, nothing is billed, nothing can be exported.
CHIMNEY_TOP_CITATION = "chimney top — Remove & Replace"


def _chimney_top_lines(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object]):
    """[(structure_id, ScopeLine)] — the chimney-top parts of every marker that has some, in a fixed order (XML markers,
    then hand markers, each by id). Empty when the selection has no `chimney_top_components` (every claim before AP-04c)."""
    raw = confirmed_selection.get("chimney_top_components", ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise ChimneyTopError("chimney_top_components must be a list of chimney-top rows")
    if not raw:
        return []
    xml_rows = {}
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()) or ():
        r = _as_mapping(item)
        xml_rows[str(r.get("penetration_face_id"))] = r
    user_rows = {}
    for item in confirmed_selection.get("user_appurtenance_repairs", ()) or ():
        r = _as_mapping(item)
        if r.get("designator") is not None:
            user_rows[str(r.get("designator"))] = r
    checked, seen, groups = [], set(), {}
    for item in raw:
        row = _validate_chimney_top_row(dict(item) if isinstance(item, Mapping) else item)
        mid, host, group = row["marker_id"], row["host_face_id"], row["group"]
        key = (row["source"], mid)
        if key in seen:
            raise ChimneyTopError(f"chimney-top marker {mid} is named twice; a marker's chimney-top parts are one row")
        seen.add(key)
        if host not in geom.roof_faces:
            raise ChimneyTopError(f"chimney-top marker {mid}: host {host!r} is not a roof facet of this measurement")
        if row["source"] == "XML":
            if mid not in geom.penetration_faces:
                raise ChimneyTopError(f"chimney-top marker {mid} is not a penetration of this measurement")
            if _host_face_for_penetration(geom, mid) != host:
                raise ChimneyTopError(f"chimney-top marker {mid} is hosted by {_host_face_for_penetration(geom, mid)}, "
                                      f"not {host}")
            billed = xml_rows.get(mid)
            if billed is not None:
                if str(billed.get("kind_label") or "").strip().upper() != _CHIMNEY_HOST_TYPE:
                    raise ChimneyTopError(f"chimney-top marker {mid} is billed as {billed.get('kind_label')!r}; chimney-top "
                                          f"parts are chosen only on a chimney")
                if str(billed.get("group") or mid) != group:
                    raise ChimneyTopError(f"chimney-top marker {mid} belongs to chimney {group!r} here but to "
                                          f"{billed.get('group')!r} in its flashing repair")
        else:
            hand = user_rows.get(mid)
            if hand is None:
                raise ChimneyTopError(f"chimney-top marker {mid} is not a confirmed hand-placed item")
            if str(hand.get("host_facet_id") or "") != host:
                raise ChimneyTopError(f"chimney-top marker {mid} is on {hand.get('host_facet_id')!r}, not {host}")
            if str(hand.get("kind_label") or "").strip().upper() != _CHIMNEY_HOST_TYPE:
                raise ChimneyTopError(f"chimney-top marker {mid} is a {hand.get('kind_label')!r}; chimney-top parts are "
                                      f"chosen only on a chimney")
            if str(hand.get("group") or mid) != group:
                raise ChimneyTopError(f"chimney-top marker {mid} belongs to chimney {group!r} here but to "
                                      f"{hand.get('group')!r} as a placed item")
        checked.append(row)
        groups.setdefault(group, []).append(row)
    for g in sorted(groups, key=_id_sort_key):
        _check_chimney_top_group(groups[g])
    checked.sort(key=lambda r: (0 if r["source"] == "XML" else 1, _id_sort_key(r["marker_id"])))
    out = []
    for r in checked:
        sid = _structure_of_face(geom, r["host_face_id"])
        for cat, item_text, qty in _chimney_top_line_parts(r):
            out.append((sid, ScopeLine(item_text, cat, qty, "EA", "CONFIRM", CHIMNEY_TOP_CITATION)))
    return out


def _struct_sort_key(sid: str):
    """Order structures by the trailing integer of the ROOF id when present (ROOF1, ROOF2, …), else name."""
    import re as _re
    m = _re.search(r"(\d+)$", str(sid))
    return (0, int(m.group(1))) if m else (1, str(sid))


def _with_field_anchor(lines, anchor: str):
    """FRAME MB01d-K9 r1e C4: stamp WHERE each field-material receipt came from (the collection point's own identity) onto
    the receipts that do not carry one yet, numbering repeats of one (anchor, kind) in emission order. Lines without a
    receipt, and every other field, are returned unchanged (same objects)."""
    seen: Dict[Tuple[str, str], int] = {}
    out = []
    for line in lines:
        r = getattr(line, "field_receipt", None)
        if r is None or r.anchor is not None:
            out.append(line)
            continue
        n = seen.get((anchor, r.kind), 0)
        seen[(anchor, r.kind)] = n + 1
        out.append(replace(line, field_receipt=replace(r, anchor=anchor, occurrence=n)))
    return type(lines)(out) if isinstance(lines, tuple) else out


def _aggregate_lines(lines: Iterable[ScopeLine]) -> List[AggregatedScopeLine]:
    """Merge scope lines into the material list.

    The key now includes `xact_code`, so lines that will be BILLED DIFFERENTLY are never merged.
    Same-code lines still merge exactly as before. Verified: CHIMNEY_FLASH is the ONLY category whose
    code varies (S/A/L); every other category emits a single code, so nothing else can split.

    FRAME v104c: across ROOF SYSTEMS, the category decides (shared_category_registry.material_splits — Joseph,
    2026-10-31). A SPLIT category's key carries the line's material, so two systems never merge; a MERGED category's
    does not, so two systems' lines merge exactly when they name the same product (the item text, already in the key —
    "one line only if it's genuinely the same product").
    """
    totals: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], float] = {}
    items: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], str] = {}
    cites: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], List[str]] = {}
    mats: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], set] = {}
    rcpts: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], List[object]] = {}   # FRAME MB01d-K9 r1e C4
    for line in lines:
        code = getattr(line, "xact_code", None)
        # v77 DEFECT 5 (Joseph, binding): GROUP BY THE USER'S LABEL. The item text (the user's own
        # label for a user-placed appurtenance, e.g. '6" pipe jack') now participates in the merge key,
        # matched on case and surrounding whitespace only — so two DIFFERENT labels never merge and two
        # IDENTICAL labels do. Standard categories emit a single stable item per (category, code), so
        # this is a no-op for them and every existing report stays byte-identical.
        item_key = str(getattr(line, "item", line.category_id) or line.category_id).strip().casefold()
        material = getattr(line, "material_profile_id", None)
        key = (line.category_id, line.unit, line.gate, code, item_key,
               material if material_splits(line.category_id) else None)
        totals[key] = totals.get(key, 0.0) + float(line.qty)
        # The citation is ADDITIVE METADATA, deliberately NOT part of the key — it must never split a
        # line. FRAME v104c (QA Q1, reversible): every DISTINCT citation the merged lines carry is kept, in first-seen
        # order, joined — never v98's first-wins setdefault, which silently dropped the others. A merged line exists
        # because each source requires it, and the supplement argues better citing every standard. Identical
        # citations collapse to one, so with one package every line is unchanged (measured: no key in the suite ever
        # received two different citations).
        _c = getattr(line, "citation", None)
        _cl = cites.setdefault(key, [])
        if _c not in (None, "") and _c not in _cl:
            _cl.append(_c)
        mats.setdefault(key, set()).add(material)
        if getattr(line, "field_receipt", None) is not None:                 # FRAME MB01d-K9 r1e C4: lineage, never the key
            rcpts.setdefault(key, []).append(line.field_receipt)
        # A split chimney line names its size, so a human reading the material list can tell the three
        # apart. A category with no code keeps its existing item text, unchanged.
        default_item = getattr(line, "item", line.category_id) or line.category_id
        items.setdefault(key, _XACT_SIZE_LABEL.get(code, default_item) if code else default_item)
    out = [AggregatedScopeLine(item=items[k], category_id=k[0], unit=k[1], gate=k[2],
                               qty=round(v, 4), xact_code=k[3],
                               citation=("; ".join(cites[k]) if cites.get(k) else None),
                               material_profile_id=(next(iter(mats[k])) if len(mats[k]) == 1 else None),
                               field_receipts=tuple(rcpts.get(k, ())))
           for k, v in totals.items()]  # k = (category_id, unit, gate, xact_code, item_key, material-or-None)
    return sorted(out, key=_trade_order_key)


# THE ORDER AN ESTIMATE IS WRITTEN IN — not alphabetical, which buried the shakes in the middle and
# meant nothing to a roofer or an estimator. Defined ONCE, here. An unknown category falls to the end
# (never crashes, never drops a line); UNMAPPED is last of all, so anything unclassified is conspicuous.
#
# FRAME v98 (C-3a): "the field covering is written first" is a CORE rule; WHICH id is the field covering is the
# registered package's answer. So the order is a FUNCTION, called where it is used — a visibly lazy call site,
# not a module-level table (which would call the lookup at import: crashing before a package registers, or
# freezing one system's id once a second loads). Its derived rank and unknown-rank are computed from it per
# call too; none of the three exists at module level any more.
_CORE_TRADE_ORDER = (
    # 1. the field covering — prepended per call by _trade_order()
    # 2. roof covering / underlayment / trim
    "FIELD_TEAROFF", "FIELD_COVERING", "FIELD_FELT", "IWS", "APPURT_IWS",
    "STARTER", "DRIP_EDGE", "RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP", "GABLE_CORNICE",
    # 3. flashings
    "VALLEY_METAL", "STEP_FLASH", "TRANSITION_FLASH", "ENDWALL_FLASH",
    "CHIMNEY_FLASH", "SKYLIGHT_FLASH", "PIPE_JACK_FLASH",
    # 4. vents & other appurtenances
    "BOX_VENT", "TURBINE_VENT", "RIDGE_VENT", "VENT_CAP", "RAIN_CAP", "RAIN_CAP_COLLAR", "CHIMNEY_CHASE_COVER",
    "FLUE_CAP", "CHIMNEY_SHROUD",                     # FRAME AP-04c r1: the chimney-top parts, after the chase cover
    # 5. labor & charges
    "GENERAL_LABOR", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE",
    # 6. anything unclassified, last and conspicuous
    "UNMAPPED",
)


def _trade_order(system_id=None):
    """THE ORDER AN ESTIMATE IS WRITTEN IN: `system_id`'s field covering first, then the core order. Per call.

    FRAME v104c: per SYSTEM. The sort key passes each line's own system (line_system), so on a mixed roof each
    package's field covering ranks first. With no system given — only a reader asking for the canonical order, never
    the sort key — it is the sole category package's (bridge 4, narrowed: raises on two or more)."""
    if system_id is None:
        system_id = sole_category_package("module2_assembly._trade_order() with no system (a reader of the canonical order)")
    return (field_category_id(system_id),) + _CORE_TRADE_ORDER


def _trade_rank(system_id=None):
    """{category_id: rank}, with an unknown category falling to the end (rank == len(order)), never crashing."""
    order = _trade_order(system_id)
    return {cat: i for i, cat in enumerate(order)}, len(order)

# within STEEP_CHARGE the tiers read in slope order, the way a carrier writes them
_STEEP_TIER_RANK = {"STEEP_7-9": 0, "STEEP_10-12": 1, "STEEP_>12": 2}


def _trade_order_key(line: AggregatedScopeLine):
    # FRAME v98: resolved per call, never at import. FRAME v104c: per LINE — the line's own system decides whether
    # its category is that system's field covering. A MERGED category (FIELD_FELT, DRIP_EDGE, the charges) is a core
    # id by Joseph's ruling, and a package's field covering must be one it OWNS (register_package_categories), so a
    # merged line is never a field line and needs no system — which a line summed from two systems does not have.
    if material_splits(line.category_id):
        ranks, unknown = _trade_rank(line_system(line, "module2_assembly._trade_order_key: a line with no material"))
    else:
        ranks, unknown = {cat: i + 1 for i, cat in enumerate(_CORE_TRADE_ORDER)}, len(_CORE_TRADE_ORDER) + 1
    rank = ranks.get(line.category_id, unknown)
    tier = _STEEP_TIER_RANK.get(line.xact_code or "", 0)
    return (rank, line.category_id, tier, line.unit, line.gate, line.xact_code or "")


def _field_unit_order(by_unit):
    """[(qty, unit), ...] from {unit: [qty, ...]}: SQ first, then EA, then any other unit sorted — never trade order."""
    order = [u for u in ("SQ", "EA") if u in by_unit] + sorted(u for u in by_unit if u not in ("SQ", "EA"))
    return [((by_unit[u][0] if len(by_unit[u]) == 1 else round(sum(float(q) for q in by_unit[u]), 4)), u) for u in order]


def field_quantities_by_system(result):
    """THE PER-SYSTEM AUTHORITY for "how much field covering, in which unit" (FRAME v104d, ledger entry 92 §2).

    {system_id: [(qty, unit), ...]} — for each roof system with a field line, ITS field covering's figures, shaped
    exactly as field_quantities shapes one system's (SQ first, then EA, then any other unit). Systems in sorted id
    order; empty when there is no field line. A line is a field line when its category is ITS OWN system's field
    covering (per line, v104c); a merged category is a core id, never a field covering, so it needs no lookup."""
    by_system = {}
    for line in getattr(result, "aggregated_scope", None) or ():
        if not material_splits(line.category_id):
            continue
        sysid = line_system(line, "module2_assembly.field_quantities_by_system: a line with no material")
        if line.category_id == field_category_id(sysid):
            by_system.setdefault(sysid, {}).setdefault(str(line.unit), []).append(line.qty)
    return {sysid: _field_unit_order(by_system[sysid]) for sysid in sorted(by_system)}


def field_by_system_display(result):
    """FRAME ARC-06a r1: field_quantities_by_system's answer for a DISPLAY surface — [{system_id, label, figures}], each
    system's own figures under its own field category's display label (category_display_names: package content for a
    package id). For page 2's tile when a scope carries field covering from two or more systems (e.g. a MODBIT
    replacement whose tie-in bills wood-shake field on the shake side), where field_summary RAISES by design (v104d):
    nothing is summed and nothing is picked — the systems are shown side by side. Systems in sorted id order."""
    from category_display_names import category_display_name   # function-local: display vocabulary, read at call time
    return [{"system_id": sid, "label": str(category_display_name(field_category_id(sid)) or sid),
             "figures": [[float(q), str(u)] for q, u in figs]}
            for sid, figs in field_quantities_by_system(result).items()]


def field_by_building_display(by_structure, facet_counts):
    """FRAME IMPFIX30 (Owner v2.538 / v2.540: work quantities stay with their building) — for page 2's tile when the MEASUREMENT holds two or more
    buildings: [{structure_id, building, systems}] for each building with work, `systems` being field_by_system_display's answer over that
    building's own lines. Nothing is added across buildings, equal figures included, and a single building with work is still named. A building
    whose list holds no field covering has an empty `systems`, which is not a zero. () for a measurement of one building: its tile is unchanged."""
    from manual_carrier_entry import building_labels
    labels = building_labels([*(s for s, _n in facet_counts), *(s for s, _l in by_structure)])
    if not any(labels.values()):
        return ()
    return tuple({"structure_id": sid, "building": _building_words(labels, sid),
                  "systems": field_by_system_display(SimpleNamespace(aggregated_scope=lines))} for sid, lines in by_structure)


def _building_words(labels, structure_id):
    """A building on the estimator's own pages: the report's words for it beside the measurement's id. Facets in no named building have no id."""
    sid = str(structure_id or "")
    return f"{labels[sid]} ({sid})" if sid else labels[sid]


def _edge_place(of, labels):
    """Where the measurement puts an edge that has no one building: `of` = the buildings whose roof facets carry it."""
    if not of:
        return "on no roof facet"
    named = " and ".join(_building_words(labels, s) for s in sorted(of, key=_struct_sort_key) if s)
    return " and ".join(([f"on facets of {named}"] if named else []) + (["on facets in no named building"] if "" in of else []))


def field_quantities(result):
    """THE ONE AUTHORITY for "how much field covering, in which unit" on a scope RESULT (FRAME v98, C-4).

    [(qty, unit), ...] for the registered package's field category: the SQ line FIRST when one exists (a
    full-slope replacement, billed in squares), then the EA line (a localized repair, billed each) — a mixed
    claim carries both. Never raw aggregated_scope order, which is trade order and would make the primary
    figure depend on how the estimate happens to sort. Any other unit follows. Empty when there is no field line.

    FRAME v104d: it DELEGATES to field_quantities_by_system. With one system present it returns exactly that
    system's figures — its v104c value, byte for byte. With TWO OR MORE it RAISES (RegistryWiringError): a claim-level
    single figure has no meaning on a mixed roof, so it neither sums shake squares with another covering's nor picks
    one. Ask field_quantities_by_system instead. The return shape is unchanged (QA §2: it feeds page 2's live tile and
    page 3's comparison).

    Read (through field_summary below) by every copy that used to keep its own loop: pyodide_bridge.js
    _wb_scope_summary (page 2's tile, the LIVE path) and its twin, workbench_seam._receipt_totals,
    verification/workbench_server.py (dev server) and verification/bridge_contract_regression.py's mirror. module3_caller._shake_dual_from_lines is NOT this
    function — it reads serialized report lines; field_quantity_agreement_regression holds the two together."""
    by_system = field_quantities_by_system(result)
    if len(by_system) > 1:
        raise RegistryWiringError(
            f"FRAME v104d: module2_assembly.field_quantities — this scope has field covering from "
            f"{len(by_system)} roof systems ({list(by_system)}), and one claim-level figure would either sum two "
            f"different coverings or pick one. Fix: read module2_assembly.field_quantities_by_system(result), "
            f"which answers per system.")
    return next(iter(by_system.values()), [])


def field_summary(result):
    """The field-covering keys every display / receipt surface emits, shaped ONCE from field_quantities() so no
    surface hand-writes its own selection (FRAME v98, C-4/C-5/C-7):

      field_qty / field_unit           the primary figure — the SQ line when one exists, else the EA line
      field_qty_alt / field_unit_alt   the other field line on a mixed claim, else None
      legacy_total_EA                  total_EA's EXACT v97.1 value and semantics (C-5): the first field line in
                                       aggregated (trade) order, which sorts EA before SQ — so a replacement's SQ
                                       figure, as before. Kept bit-identical because the diagram's independently
                                       summed EA is cross-checked against it; the misleading name is a known-open.
      field_by_system                  FRAME v104d: {system_id: [[qty, unit], ...]}, field_quantities_by_system's
                                       answer in a JSON-plain shape — the per-system figures, beside the existing keys
                                       (which are unchanged). No surface reads it yet; the bridge is not edited.

    The existing keys are claim-level, so with two or more systems this RAISES through field_quantities (v104d)."""
    by_system = field_quantities_by_system(result)
    fq = field_quantities(result)
    prim = fq[0] if fq else (None, None)
    alt = fq[1] if len(fq) > 1 else (None, None)
    legacy = next((q for q, u in fq if u == "EA"), fq[0][0] if fq else None)
    return {"field_qty": float(prim[0]) if prim[0] is not None else None, "field_unit": prim[1],
            "field_qty_alt": float(alt[0]) if alt[0] is not None else None, "field_unit_alt": alt[1],
            "legacy_total_EA": legacy,
            "field_by_system": {sysid: [[q, u] for q, u in v] for sysid, v in by_system.items()}}


def _system_boundary_valley_ids(valley_pairs: Mapping[str, Sequence[str]], confirmed_selection) -> frozenset:
    """THE ONE test for "this valley sits on a SYSTEM BOUNDARY" (FRAME v106.4).

    A valley whose two bordering roof facets resolve to DIFFERENT roof systems is a boundary, and a boundary
    bills NO valley metal and NO valley underlayment from either side. Three things say so, and they agree:

      * Joseph's own ruling, recorded in the roadmap: Yager as a replacement billing 154.78 LF "instead of
        134.03" is a CONFIRMED OVER-BILL, and the 20.75 LF difference is exactly L30 + L36 + L45 + L49 — the
        four shake-to-MODBIT boundaries. So removing them is removing an over-bill, not creating a shortfall.
      * What is physically there. Joseph, on these very edges: "the last roofer decided it was better to put
        a membrane surface in this essentially dead valley area." There is no W-metal valley to bill.
      * The engine ALREADY encodes it elsewhere. `METAL_MEMBRANE` is documented as "flat-roof membrane runs
        up under the courses: it IS the flashing and the underlayment", and wood shake's own
        `transition_emits_underlayment` is literally `metal != METAL_MEMBRANE`. This extends that same rule
        from the transition path to the valley claim; it does not invent one.

    WHY THIS HAD TO BECOME A RULE (QA error 74). `valley_lf_claimed` claims each valley ONCE, for the first
    facet in LIST ORDER that touches it, and that facet's engine then bills from its own
    `valley_LF_in_scope`. At one package every claimer billed identically, so order never mattered. With a
    SECOND package whose engine does not read `valley_LF_in_scope` at all, the claim-once dedupe silently
    decided which system saw a boundary valley: MODBIT first and it was dropped (134.03), shake first and it
    was billed (154.78). Measured on Yager: string-sorted order gave 134.03, page 2's own `naturalCompare`
    order gave 154.78, and shuffles gave 141.15, 147.66 and 153.06. Both paths were affected — the
    replacement claim and, measured separately, the repair claim on all four boundaries.

    Deciding by rule makes it ORDER-INDEPENDENT. Canonicalising the iteration order instead would have kept
    first-claimer semantics as a hidden rule, which is the kind of decision-by-accident this codebase removes.

    ON A SINGLE-PACKAGE CLAIM THIS IS ALWAYS EMPTY: every facet resolves to the same system, so nothing
    changes for any claim that declares one covering or none — which is every saved claim and every frozen
    render.
    """
    out = set()
    for vid, faces in valley_pairs.items():
        if len(faces) < 2:
            continue
        if len({system_for_facet(f, confirmed_selection) for f in faces}) > 1:
            out.add(str(vid))
    return frozenset(out)


def boundary_valley_repair_refusals(geom: EagleViewGeometry, confirmed_selection) -> list:
    """FRAME MB-01a r1 (MB01-G07): the valley sides that must NOT be offered as a valley repair, because the valley is a
    SYSTEM BOUNDARY (_system_boundary_valley_ids — THE one test) and this side's covering declares no course geometry.

    Owner ruling 2026-11-05 (dead valleys): a shake-to-membrane valley is a system boundary, not a valley repair; there
    is no membrane valley disturbance to compute. The membrane side's pick is therefore an invalid selection: page 2
    stops offering it and names any such pick already in a claim (it is never deleted or re-interpreted silently). The
    engine's own refusal of that pick — the facet's package refusing its valley geometry, by name — is unchanged and
    stays the backstop: the pick bills nothing and blocks export. The COURSED side's pick, and the boundary tie-in
    workflow on replacement, are untouched. Returns [{valley_id, face_id, system_id, other_face_id, other_system_id,
    reason}] in valley order; [] on every single-covering claim."""
    pairs = {str(c.source_ids[0]): tuple(str(f) for f in c.params.get("bordering_roof_face_ids", ()))
             for c in emit_valley_candidates(geom)}
    out = []
    for vid in sorted(_system_boundary_valley_ids(pairs, confirmed_selection), key=_id_sort_key):
        faces = pairs.get(vid, ())
        for f in faces:
            sid = str(system_for_facet(f, confirmed_selection))
            if declares_course_top_ft(sid):
                continue
            others = [o for o in faces if o != f]
            osid = str(system_for_facet(others[0], confirmed_selection)) if others else ""
            out.append({
                "valley_id": vid, "face_id": f, "system_id": sid,
                "other_face_id": others[0] if others else "", "other_system_id": osid,
                "reason": (f"Valley {vid} joins {f} ({sid}) and {others[0] if others else '?'} ({osid}): a roof-system "
                           f"boundary (a dead valley), not a valley repair on the {sid} side (Owner ruling "
                           f"2026-11-05). The boundary is handled by the system-boundary tie-in when the {sid} facet "
                           f"is replaced.")})
    return out


def _system_boundary_bands(geom: EagleViewGeometry, boundary_valleys: frozenset,
                           valley_pairs: Mapping[str, Sequence[str]], confirmed_selection,
                           shake_measurements=None):
    """Which COURSED facets have courses to lift, because the FLAT side of a boundary is being replaced.

    Yields (valley_id, coursed_face_id, edge_total_LF, extent_ft) — THE ONE place that decision is made.
    Returns nothing on a single-package claim (no boundaries) and nothing when no flat facet is replaced,
    so every saved claim and frozen render is untouched by construction, exactly as the edges are.

    WHICH SIDE IS COURSED is a registry fact, never an assumption about which way a roof slopes: the coursed
    side is the one whose package declares `course_top_ft`, and the flat side is the one that declares
    `tie_in_courses`. `system_boundary_tie_in_ft` composes exactly those two declarations, so asking it for
    the FLAT side's view returns a positive extent precisely when there is a coursed neighbour with courses
    to lift — and that same number is what the membrane's own tie-in line bills. One call, one number, two
    lines that cannot drift apart.

    A boundary with no flat side (shake meeting shake), or two flat sides (MODBIT meeting TPO), yields
    nothing: the first is not a boundary at all, and in the second neither package declares course geometry
    for the other to measure, so the extent is 0.0.
    """
    if not boundary_valleys:
        return
    replaced = {str(_as_mapping(_it)["face_id"])
                for _it in confirmed_selection.get("replaced_facets", ())}
    if not replaced:
        return
    for vid in sorted(boundary_valleys, key=_id_sort_key):
        faces = [str(f) for f in valley_pairs.get(str(vid), ())]
        if len(faces) < 2:
            continue
        total_lf = float(geom.valley_lengths.get(str(vid), 0.0))
        if total_lf <= 0:
            continue
        for flat_face in faces:
            if flat_face not in replaced:
                continue                      # the flat side must be the one being replaced
            for coursed_face in faces:
                if coursed_face == flat_face:
                    continue
                # THE v72 RULE, STATED HERE RATHER THAN RELIED ON DOWNSTREAM. A band on a facet that is
                # itself fully replaced lies inside a slope already 100% scoped, so it contributes nothing.
                # The band loop below would skip it anyway — but then this generator's output would not mean
                # "bands that get carved", and a reader (or a gate) could not tell the two apart. Stating it
                # here makes the yielded set the BILLED set.
                #
                # A VALLEY-THREADED FACET IS DELIBERATELY *NOT* FILTERED HERE, because that case is a UNION
                # and not a drop: a facet with its own valley repair has the band folded into that zone by
                # the loop below, and its area is still billed. Filtering it here would silently lose it.
                if coursed_face in replaced:
                    continue
                extent = float(system_boundary_tie_in_ft(
                    system_for_facet(flat_face, confirmed_selection),
                    system_for_facet(coursed_face, confirmed_selection), shake_measurements))
                if extent > 0:
                    yield str(vid), coursed_face, total_lf, extent


def _system_boundary_edges(geom: EagleViewGeometry, face_id: str, valley_ids: Sequence[str],
                           boundary_valleys: frozenset, valley_pairs: Mapping[str, Sequence[str]],
                           confirmed_selection, shake_measurements=None) -> Tuple[Edge, ...]:
    """THE ONE site that builds SYSTEM_BOUNDARY edges (FRAME v106.3b). Every boundary edge anywhere in a
    claim comes from here, so there is no second place that decides what a boundary is or how far it reaches.

    REPLACEMENT ONLY, and that is JOSEPH'S RULING of 2026-11-04, in his own words:

    > *"Even if the whole valley or boundary area is affected, if one side of the boundary is marked as a flat
    >  surface, but isn't being replaced, then the flat surface tie-in would still remain untouched. The flat
    >  surface system has to be being replaced in order to trigger replacing the tie-in."*

    So a REPAIR of the flat facet produces no boundary edge, however much of the boundary its zone covers.
    The reason is physical: the tie-in is part of INSTALLING the membrane. You only run new membrane up the
    slope and under the courses when you are laying new membrane; a patch repair does not lift the shake
    courses, and the membrane already under them stays — which is the same thing `METAL_MEMBRANE` has always
    encoded ("it IS the flashing and the underlayment"), and the same reason wood shake's
    `transition_emits_underlayment` is literally `metal != METAL_MEMBRANE`.

    **THE TEST LIVES HERE, NOT AT THE CALL SITES.** The three callers pass the valley ids their own component
    brought into scope — and they still do, because that part is also right: a repair at one valley does not
    disturb a boundary at the other end of a facet, and a replacement takes the whole perimeter (its caller
    passes `_facet_valley_ids`, exactly as the valley claim two lines above it does). But *whether the facet
    is being replaced at all* is one rule, and a rule enforced by call-site discipline is a rule a fourth
    caller gets wrong. QA built it the other way first and Joseph caught it: a MODBIT valley repair billed a
    0.0631 SQ tie-in that no one is installing.

    WHY IT CANNOT LIVE IN module1_m2interface, where the other edges are surfaced: that function receives
    `engine_face.edges` as (a, b, edge_type, total_LF) tuples with NO LINE IDENTITY. It can tell that an edge
    is a valley but never WHICH valley, and a system boundary is identified by line id. Only the assembly has
    the line ids, the boundary set and the registry together — so it builds these and passes them in.

    NOT DEDUPED, and that is the ruling rather than an oversight. Both facets of a boundary get an edge for
    it, because Joseph's ruling of 2026-11-01 is that each side applies its OWN standard termination and FRAME
    bills both. The two edges carry DIFFERENT `tie_in_extent_ft` — each side asks for its own — and on Yager
    the shake side's is 0.0, because a membrane declares no course geometry for shake to run under. Deduping
    them would be the pairwise thinking the ruling rejects.
    """
    if not boundary_valleys:
        return ()
    # JOSEPH'S RULING, 2026-11-04 — the one test, in the one place. `replaced_facets` is read the same way
    # the mutual-exclusion rule and `_replacement_edge_contributions` read it, so "being replaced" means
    # exactly what it means everywhere else in this file.
    if str(face_id) not in {str(_as_mapping(_it)["face_id"])
                            for _it in confirmed_selection.get("replaced_facets", ())}:
        return ()
    out: List[Edge] = []
    this_system = system_for_facet(face_id, confirmed_selection)
    for vid in valley_ids:
        vid = str(vid)
        if vid not in boundary_valleys:
            continue
        # `valley_pairs` is the map built ONCE at the top of assemble_full_roof_scope from
        # emit_valley_candidates' bordering_roof_face_ids — THE valley facet-pair source (v93). The boundary
        # set was derived from the same map, so a second walk here would be a second source for one fact,
        # which is the shape entry 124 was written about.
        others = [f for f in valley_pairs.get(vid, ()) if str(f) != str(face_id)]
        if not others:
            continue
        other_system = system_for_facet(str(others[0]), confirmed_selection)
        total_lf = float(geom.valley_lengths.get(vid, 0.0))
        if total_lf <= 0:
            continue
        # CONTACT EQUALS THE TOTAL, AND THAT IS A FACT OF THE THREE PATHS THAT REACH HERE, NOT AN ASSUMPTION.
        # Every one of them claims a WHOLE valley: a valley repair's zone is built from the valley event and
        # runs the full length of the line (measured: L30 1.72 LF -> 27.0 SF, L45 10.13 LF -> 101.2 SF, both
        # spanning the whole valley), a multi-valley repair is the same per valley, and a replacement takes
        # the facet's entire perimeter. There is no selection anywhere in the program for part of a valley.
        #
        # SO IT IS WRITTEN AS contact, AND THE ENGINE STILL APPLIES THE 95% CONTINUOUS-RUN RULE TO IT. The
        # pair is deliberately redundant TODAY, because a full-run quantity that is safe while every path
        # claims the whole run becomes an over-bill the moment a partial path exists — the same shape as
        # entry 124, where a dedupe that was safe at one answer became a decision at two. If a partial-valley
        # selection is ever added, the engine bills the part and the gate's invariant check fires, instead of
        # this quietly billing a whole boundary for a few feet of work.
        contact_lf = total_lf
        out.append(Edge(SYSTEM_BOUNDARY, contact_lf, total_lf,
                        boundary_system_id=str(other_system),
                        tie_in_extent_ft=float(system_boundary_tie_in_ft(this_system, other_system,
                                                                         shake_measurements))))
    return tuple(out)


def _claim_valley_lf_once(geom: EagleViewGeometry, valley_id: str, selected_valley_ids: Sequence[str],
                          claimed: set[str], boundary_valleys: frozenset = frozenset()) -> float:
    # FRAME v106.4: a SYSTEM BOUNDARY valley is claimed by neither side — see _system_boundary_valley_ids.
    # It is deliberately NOT added to `claimed`: it is not billed as a valley, so it casts no valley
    # operation vote either.
    if valley_id in boundary_valleys:
        return 0.0
    if valley_id not in selected_valley_ids or valley_id in claimed:
        return 0.0
    claimed.add(valley_id)
    return float(geom.valley_lengths[valley_id])


def _require_valley_borders_face(geom: EagleViewGeometry, valley_id: str, face_id: str) -> None:
    if valley_id not in geom.lines or geom.lines[valley_id].type.upper() != "VALLEY":
        raise ValueError(f"missing valley candidate {valley_id}")
    if face_id not in geom.faces:      # FRAME WS03j5 (Director v2.436 B): named, was a raw KeyError
        raise ValueError(f"{face_id} is not a facet of this roof report (a stale or unknown facet id)")
    if valley_id not in geom.faces[face_id].line_ids:
        raise ValueError(f"{valley_id} does not border {face_id}")


# =====================================================================================================================
# FRAME MB-01c / Q8-A r1 — SHARED LOW-SLOPE COMPONENTS (Owner Q8; Stage B authorization + D1–D4 amendment 2026-12-06;
# Director C1–C4; r1a DESIGN §§3–7 / CONTRACT §§2–8 as amended by r1b §§1–3).
#
# Core owns the physical record: strict shape, the COMPLETE hosted-marker inventory (C2), the canonical binding and its
# lifecycle (never-confirmed / changed-since / changed-back), exclusions, the drain / pocket / pan / joint decision tables (C1),
# duplicates, structures, packages, holds, receipts, supersession and the one gate source (LowSlopeHold). The covering's adapter
# (package operation low_slope_component_scope) only MATERIALIZES the hardware lines core requested, from the shared package-neutral
# (kind, part, operation) table, and names its own identity-line predicate; core validates every returned line (D2, Option A).
# Classes (one deterministic order): R1 structural refusal (whole claim) -> S stale -> R2 crafted refusal (whole claim) -> U -> H -> P
# -> BILLED / RETAINED / IDENTITY_ONLY. Nothing that is not BILLED / RETAINED removes or adds a line. A claim without the key is
# byte-identical: this step returns ([], [], (), {}, components) untouched.
# =====================================================================================================================
LOW_SLOPE_COMPONENTS_KEY = "low_slope_components"
LOW_SLOPE_INVENTORY_KEY = "low_slope_marker_inventory"
LOW_SLOPE_OPERATION = "low_slope_component_scope"
_LSC_KINDS = ("DRAIN", "PITCH_POCKET", "CUSTOM_PAN", "EXPANSION_JOINT", "SCUPPER", "CURB")
_LSC_POINT_KINDS = ("DRAIN", "PITCH_POCKET", "SCUPPER", "CURB")
_LSC_RECORD_KEYS = frozenset(("object_id", "kind", "hosts", "facets", "line_ids", "junction_point_id", "facts", "confirmed",
                              "binding"))
_LSC_FACT_KEYS = {
    "DRAIN": ("assembly", "body", "ring", "strainer", "ring_inclusion", "strainer_inclusion", "flashing_disturbed",
              "hardware_only_suitable", "hardware_only_basis", "reuse_on_new_body", "reuse_basis"),
    "PITCH_POCKET": ("flashing_impacted", "filler_exclusion_verified"),
    "CUSTOM_PAN": ("piece_status", "operation", "adjacent_membrane_work", "field_length_in", "field_width_in", "junction_note",
                   "distinct_piece_confirmed", "piece_note"),
    "EXPANSION_JOINT": ("run_kind", "run_basis_confirmed", "estimate_requested", "run_note", "distinct_run_confirmed"),
    "SCUPPER": (),          # FRAME MB-01c / Q8-B r1: replaced by the full B fact table in the Q8-B block below
    "CURB": (),             # FRAME MB-01c / Q8-B r1: likewise
}
_LSC_INV_KEYS = frozenset(("source", "marker_id", "host_face_id", "repair_event", "kind_label", "other_label", "other_category",
                           "group", "user"))
_LSC_INV_MISSING_KEYS = frozenset(("source", "marker_id", "missing"))
_LSC_USER_KEYS = frozenset(("shape", "x", "y", "width", "height"))
_LSC_OPS = ("RETAIN", "D_AND_R", "R_AND_R")
_LSC_MOVED = ("D_AND_R", "R_AND_R")
_LSC_OBJECT_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
_LSC_MARKER_ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
_LSC_KIND_WORDS = {"DRAIN": "drain", "PITCH_POCKET": "pitch pocket", "CUSTOM_PAN": "custom pan", "EXPANSION_JOINT": "expansion joint",
                   "SCUPPER": "scupper", "CURB": "curb"}
_LSC_PART_WORDS = {"BODY": "drain body", "RING": "clamping ring", "STRAINER": "strainer / dome", "ASSEMBLY": "assembly",
                   "POCKET": "pitch pocket", "PAN": "pan", "RUN": "run", "ADJACENT_MEMBRANE": "adjacent membrane answer"}


def _lsc_refuse(msg):
    raise LowSlopeComponentError(f"FRAME MB-01c / Q8-A: {msg}")


def _lsc_u16(s):
    """UTF-16 code-unit order (JS default sort) for a str — so astral characters order identically in both runtimes."""
    return str(s).encode("utf-16-be", "surrogatepass")


def _lsc_num(x) -> str:
    """ECMAScript Number::toString text of a finite double (r1a CONTRACT §4 / r1b §2.3; no rounding)."""
    if isinstance(x, bool):
        _lsc_refuse("a boolean is not a number in the canonical binding")
    if isinstance(x, int):
        if abs(x) > 2 ** 53:
            _lsc_refuse(f"the integer {x} is not exact as a double (|n| > 2^53)")
        x = float(x)
    if not isinstance(x, float) or x != x or x in (float("inf"), float("-inf")):
        _lsc_refuse(f"a non-finite or non-numeric value {x!r} cannot be bound")
    if x == 0:
        return "0"
    neg = x < 0
    r = repr(abs(x))
    mant, _, exp = r.partition("e")
    e10 = int(exp) if exp else 0
    ip, _, fp = mant.partition(".")
    digits = (ip + fp).lstrip("0")
    lead_zeros = len(ip + fp) - len((ip + fp).lstrip("0"))
    n = len(ip) - lead_zeros + e10          # value = 0.D x 10^n
    digits = digits.rstrip("0") or "0"
    k = len(digits)
    if k <= n <= 21:
        s = digits + "0" * (n - k)
    elif 0 < n <= 21:
        s = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        es = ("+" if e >= 0 else "-") + str(abs(e))
        s = (digits + "e" + es) if k == 1 else (digits[0] + "." + digits[1:] + "e" + es)
    return ("-" + s) if neg else s


def lsc_canonical(v) -> str:
    """THE canonical JSON text of a bound value (identical to the page-2 / codec JavaScript): sorted ASCII object keys, no
    whitespace, exact strings (lone surrogates refused), ECMAScript number text. A change detector, never authentication."""
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return _lsc_num(v)
    if isinstance(v, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
            _lsc_refuse("a lone UTF-16 surrogate cannot be bound")
        return _lsc_json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(lsc_canonical(x) for x in v) + "]"
    if isinstance(v, Mapping):
        ks = list(v.keys())
        if any(not isinstance(k, str) or not k.isascii() for k in ks):
            _lsc_refuse("a canonical object key must be an ASCII string")
        return "{" + ",".join(_lsc_json.dumps(k) + ":" + lsc_canonical(v[k]) for k in sorted(ks)) + "}"
    _lsc_refuse(f"a value of type {type(v).__name__} cannot be bound")


def _lsc_is_num(v):
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and v == v and v not in (float("inf"), float("-inf")) \
        and (not isinstance(v, int) or abs(v) <= 2 ** 53)


def _lsc_enum(v, vocab, where, nullable=True):
    if v is None and nullable:
        return
    if type(v) is not str or v not in vocab:
        _lsc_refuse(f"{where}: {v!r} is not one of {list(vocab)}{' or null' if nullable else ''}")


def _lsc_bool(v, where, nullable=False):
    if v is None and nullable:
        return
    if type(v) is not bool:
        _lsc_refuse(f"{where}: {v!r} is not a real boolean{' or null' if nullable else ''}")


def _lsc_str(v, where, nullable=False, maxlen=None, nonempty=False):
    if v is None and nullable:
        return
    if type(v) is not str:
        _lsc_refuse(f"{where}: {v!r} is not a string")
    if maxlen is not None and len(v) > maxlen:
        _lsc_refuse(f"{where}: longer than {maxlen} characters")
    if nonempty and not v.strip():
        _lsc_refuse(f"{where}: must not be blank")
    if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
        _lsc_refuse(f"{where}: carries a lone UTF-16 surrogate")


def _lsc_sorted_unique_strs(v, where):
    if not isinstance(v, (list, tuple)) or any(type(x) is not str for x in v):
        _lsc_refuse(f"{where}: must be a list of strings")
    if list(v) != sorted(v, key=_lsc_u16) or len(set(v)) != len(v):
        _lsc_refuse(f"{where}: must be sorted (UTF-16 order) and unique")
    for x in v:
        _lsc_str(x, where)


def _lsc_drain_static(f, where):
    """r1b §1.2 / §1.3 static applicability (R1): a non-applicable value must be null; an answer and its basis travel together."""
    _lsc_enum(f["assembly"], ("PARTS", "COMPLETE_RR"), f"{where}.assembly")
    for p in ("body", "ring", "strainer"):
        _lsc_enum(f[p], _LSC_OPS, f"{where}.{p}")
    for p in ("ring_inclusion", "strainer_inclusion"):
        _lsc_enum(f[p], ("INCLUDED", "SEPARATE", "UNKNOWN"), f"{where}.{p}")
    for p in ("flashing_disturbed", "hardware_only_suitable", "reuse_on_new_body"):
        _lsc_bool(f[p], f"{where}.{p}", nullable=True)
    for p in ("hardware_only_basis", "reuse_basis"):
        _lsc_str(f[p], f"{where}.{p}", nullable=True, maxlen=120)
    parts = f["assembly"] == "PARTS"
    if not parts and any(f[p] is not None for p in ("body", "ring", "strainer")):
        _lsc_refuse(f"{where}: a part operation is set but the assembly is not PARTS (not applicable -> must be null)")
    for p, part in (("ring_inclusion", "ring"), ("strainer_inclusion", "strainer")):
        if f[p] is not None and not (parts and f["body"] == "R_AND_R" and f[part] == "R_AND_R"):
            _lsc_refuse(f"{where}.{p}: an inclusion applies only when both the body and the {part} are remove-and-replace")
    reuse_app = parts and f["body"] == "R_AND_R" and "D_AND_R" in (f["ring"], f["strainer"])
    if not reuse_app and (f["reuse_on_new_body"] is not None or f["reuse_basis"] is not None):
        _lsc_refuse(f"{where}: reuse on a new body applies only to a replaced body with a detached-and-reset part")
    if (f["reuse_on_new_body"] is None) != (f["reuse_basis"] is None):
        _lsc_refuse(f"{where}: reuse_on_new_body and reuse_basis must be answered together")
    if (f["hardware_only_suitable"] is None) != (f["hardware_only_basis"] is None):
        _lsc_refuse(f"{where}: hardware_only_suitable and hardware_only_basis must be answered together")


def _lsc_facts_static(kind, facts, where):
    if not isinstance(facts, Mapping):
        _lsc_refuse(f"{where}.facts: not a mapping")
    want = set(_LSC_FACT_KEYS[kind])
    have = set(facts.keys())
    if have != want:
        _lsc_refuse(f"{where}.facts: keys {sorted(have, key=str)} != exactly {sorted(want)} (missing {sorted(want - have)}, extra "
                    f"{sorted(map(str, have - want))})")
    f = facts
    if kind == "DRAIN":
        _lsc_drain_static(f, where)
    elif kind == "PITCH_POCKET":
        _lsc_bool(f["flashing_impacted"], f"{where}.flashing_impacted", nullable=True)
        _lsc_bool(f["filler_exclusion_verified"], f"{where}.filler_exclusion_verified")
        if f["filler_exclusion_verified"] and f["flashing_impacted"] is not True:
            _lsc_refuse(f"{where}: filler_exclusion_verified applies only to an impacted pitch pocket")
    elif kind == "CUSTOM_PAN":
        _lsc_enum(f["piece_status"], ("EXISTING", "REQUIRED_NEW"), f"{where}.piece_status")
        _lsc_enum(f["operation"], ("RETAIN", "D_AND_R", "R_AND_R", "INSTALL"), f"{where}.operation")
        _lsc_enum(f["adjacent_membrane_work"], ("NOT_REQUIRED", "REQUIRED", "UNKNOWN"), f"{where}.adjacent_membrane_work")
        for p in ("field_length_in", "field_width_in"):
            if f[p] is not None and not (_lsc_is_num(f[p]) and f[p] > 0):
                _lsc_refuse(f"{where}.{p}: {f[p]!r} is not a finite number > 0 or null")
        _lsc_str(f["junction_note"], f"{where}.junction_note", maxlen=120)
        _lsc_bool(f["distinct_piece_confirmed"], f"{where}.distinct_piece_confirmed")
        _lsc_str(f["piece_note"], f"{where}.piece_note", maxlen=60)
        if f["piece_status"] == "EXISTING" and f["operation"] == "INSTALL":
            _lsc_refuse(f"{where}: an EXISTING pan cannot be installed new")
        if f["piece_status"] == "REQUIRED_NEW" and f["operation"] not in (None, "INSTALL"):
            _lsc_refuse(f"{where}: a REQUIRED_NEW pan is installed, never {f['operation']}")
    elif kind == "EXPANSION_JOINT":
        _lsc_enum(f["run_kind"], ("ROOF_TO_ROOF", "ROOF_TO_WALL"), f"{where}.run_kind")
        _lsc_bool(f["run_basis_confirmed"], f"{where}.run_basis_confirmed")
        _lsc_bool(f["estimate_requested"], f"{where}.estimate_requested")
        _lsc_str(f["run_note"], f"{where}.run_note", maxlen=120)
        _lsc_bool(f["distinct_run_confirmed"], f"{where}.distinct_run_confirmed")
    elif kind == "SCUPPER":                         # FRAME MB-01c / Q8-B r1
        _lsc_scupper_static(f, where)
    elif kind == "CURB":                            # FRAME MB-01c / Q8-B r1
        _lsc_curb_static(f, where)


def lsc_validate_shapes(confirmed_selection):
    """R1, before anything else (r1b §2.5): exact shapes, vocabularies, static applicability and malformed bindings of every Q8
    record and every inventory row. Returns (records, inventory) as plain lists ([] / [] when the claim carries no Q8 key)."""
    sel = confirmed_selection or {}
    recs = sel.get(LOW_SLOPE_COMPONENTS_KEY)
    inv = sel.get(LOW_SLOPE_INVENTORY_KEY)
    if recs is None and inv is None:
        return [], []
    for name, v in ((LOW_SLOPE_COMPONENTS_KEY, recs), (LOW_SLOPE_INVENTORY_KEY, inv)):
        if v is not None and not isinstance(v, (list, tuple)):
            _lsc_refuse(f"{name} must be a list of records (got {type(v).__name__})")
    recs, inv = list(recs or ()), list(inv or ())
    if bool(recs) != bool(inv):
        _lsc_refuse("selection authority incomplete: shared low-slope records and the marker inventory travel together "
                    f"({len(recs)} record(s), {len(inv)} inventory row(s)); nothing is billed")
    if not recs:
        return [], []
    seen_ids = set()
    for i, r in enumerate(recs):
        where = f"{LOW_SLOPE_COMPONENTS_KEY}[{i}]"
        if not isinstance(r, Mapping):
            _lsc_refuse(f"{where}: not a record")
        if set(r.keys()) != _LSC_RECORD_KEYS:
            _lsc_refuse(f"{where}: keys {sorted(map(str, r.keys()))} != exactly {sorted(_LSC_RECORD_KEYS)}")
        oid = r["object_id"]
        if type(oid) is not str or not _LSC_OBJECT_ID_RE.fullmatch(oid):
            _lsc_refuse(f"{where}.object_id {oid!r} is not 1-40 of [A-Za-z0-9_-]")
        if oid in seen_ids:
            _lsc_refuse(f"duplicate object_id {oid!r}")
        seen_ids.add(oid)
        where = f"shared low-slope object {oid}"
        _lsc_enum(r["kind"], _LSC_KINDS, f"{where}.kind", nullable=False)
        kind = r["kind"]
        hosts = r["hosts"]
        if not isinstance(hosts, (list, tuple)):
            _lsc_refuse(f"{where}.hosts: not a list")
        keys = []
        for h in hosts:
            if not isinstance(h, Mapping) or set(h.keys()) != {"source", "marker_id"}:
                _lsc_refuse(f"{where}.hosts: a host is identity only, exactly {{source, marker_id}}")
            _lsc_enum(h["source"], ("XML", "USER"), f"{where}.hosts.source", nullable=False)
            if type(h["marker_id"]) is not str or not _LSC_MARKER_ID_RE.fullmatch(h["marker_id"]):
                _lsc_refuse(f"{where}.hosts.marker_id {h['marker_id']!r} is not 1-64 of [A-Za-z0-9_.:-]")
            keys.append((h["source"], h["marker_id"]))
        if keys != sorted(keys, key=lambda k: (_lsc_u16(k[0]), _lsc_u16(k[1]))) or len(set(keys)) != len(keys):
            _lsc_refuse(f"{where}.hosts: must be sorted by (source, marker_id) and unique")
        _lsc_sorted_unique_strs(r["facets"], f"{where}.facets")
        _lsc_sorted_unique_strs(r["line_ids"], f"{where}.line_ids")
        jp = r["junction_point_id"]
        _lsc_str(jp, f"{where}.junction_point_id", nullable=True, nonempty=True)
        if kind in _LSC_POINT_KINDS:
            if not hosts:
                _lsc_refuse(f"{where}: a {_LSC_KIND_WORDS[kind]} is bound to its marker(s); hosts must not be empty")
            if r["line_ids"] or jp is not None:
                _lsc_refuse(f"{where}: line_ids / junction_point_id apply only to an expansion joint / a hostless pan")
        elif kind == "CUSTOM_PAN":
            if r["line_ids"]:
                _lsc_refuse(f"{where}: line_ids apply only to an expansion joint")
            if bool(hosts) == (jp is not None):
                _lsc_refuse(f"{where}: a pan is either hosted (junction_point_id null) or hostless (junction_point_id set)")
            if not r["facets"]:
                _lsc_refuse(f"{where}: a pan lists its facets")
        elif kind == "EXPANSION_JOINT":
            if hosts or jp is not None:
                _lsc_refuse(f"{where}: an expansion joint has no hosts and no junction point")
        if kind in _LSC_B_KINDS and isinstance(r["facts"], Mapping) and not r["facts"]:
            # FRAME MB-01c / Q8-B r1 (Stage A §6.3): an A-era identity-only `{}` record reads as the full B record with every
            # answer unanswered — PENDING if never confirmed, STALE if confirmed (its binding no longer matches); never billed
            r = recs[i] = dict(r, facts=_lsc_b_empty(kind))
        elif (kind == "CURB" and isinstance(r["facts"], Mapping)
              and set(r["facts"].keys()) == set(_LSC_FACT_KEYS["CURB"]) - {"minimum_clearance_override_in", "wood_rebuild"}):
            # FRAME MB-01c / Q8-B D4: the exact r1c CURB form (no override key) reads with the occupant default (see _lsc_curb_legacy);
            # D6: and with no rebuild takeoff (the R9 pair is validated inside _lsc_curb_legacy before anything is cleared)
            r = recs[i] = dict(r, facts=dict(_lsc_curb_legacy(r["facts"], where), wood_rebuild=None))
        elif (kind == "CURB" and isinstance(r["facts"], Mapping)
              and set(r["facts"].keys()) == set(_LSC_FACT_KEYS["CURB"]) - {"wood_rebuild"}):
            # FRAME MB-01c / Q8-B D6: the exact r1d / r1e CURB form reads with no rebuild takeoff (nothing else is changed; a retained or
            # raised curb binds exactly as before, a replaced one waits for its measured takeoff and is never billed until confirmed)
            r = recs[i] = dict(r, facts=dict(r["facts"], wood_rebuild=None))
        _lsc_facts_static(kind, r["facts"], where)
        if kind == "EXPANSION_JOINT" and not r["line_ids"]:
            if not r["facets"] or not r["facts"]["run_note"].strip():
                _lsc_refuse(f"{where}: an unmeasured expansion joint lists its facets and a run note")
        _lsc_bool(r["confirmed"], f"{where}.confirmed")
        b = r["binding"]
        if type(b) is not str:
            _lsc_refuse(f"{where}.binding: not a string")
        if r["confirmed"] and b == "":
            _lsc_refuse(f"{where}: confirmed with an empty binding")
        if b:
            try:
                parsed = _lsc_json.loads(b)
            except ValueError:
                _lsc_refuse(f"{where}.binding: not JSON")
            if not isinstance(parsed, dict):
                _lsc_refuse(f"{where}.binding: not a JSON object")
            if lsc_canonical(parsed) != b:
                _lsc_refuse(f"{where}.binding: not in canonical form")
            if parsed.get("v") != 1 or type(parsed.get("v")) is not int:
                _lsc_refuse(f"{where}.binding: version is not 1")
            if parsed.get("object_id") != oid:
                _lsc_refuse(f"{where}.binding: bound to object_id {parsed.get('object_id')!r}, not {oid!r}")
    inv_keys = []
    for j, row in enumerate(inv):
        where = f"{LOW_SLOPE_INVENTORY_KEY}[{j}]"
        if not isinstance(row, Mapping):
            _lsc_refuse(f"{where}: not a record")
        ks = set(row.keys())
        if ks == _LSC_INV_MISSING_KEYS:
            if row["source"] != "USER" or row["missing"] is not True:
                _lsc_refuse(f"{where}: only a USER marker can be a missing (tombstone) row, with missing: true")
        elif ks == _LSC_INV_KEYS:
            _lsc_enum(row["source"], ("XML", "USER"), f"{where}.source", nullable=False)
            _lsc_str(row["host_face_id"], f"{where}.host_face_id", nonempty=True)
            _lsc_bool(row["repair_event"], f"{where}.repair_event")
            _lsc_str(row["kind_label"], f"{where}.kind_label", nullable=(row["source"] == "XML"), nonempty=True)
            _lsc_str(row["other_label"], f"{where}.other_label", nullable=True)
            _lsc_str(row["other_category"], f"{where}.other_category", nullable=True)
            _lsc_str(row["group"], f"{where}.group")
            u = row["user"]
            if row["source"] == "XML":
                if u is not None:
                    _lsc_refuse(f"{where}: an XML row carries no user geometry")
            else:
                if not isinstance(u, Mapping) or set(u.keys()) != _LSC_USER_KEYS:
                    _lsc_refuse(f"{where}.user: exactly {sorted(_LSC_USER_KEYS)}")
                _lsc_str(u["shape"], f"{where}.user.shape", nonempty=True)
                for p in ("x", "y"):
                    if not _lsc_is_num(u[p]):
                        _lsc_refuse(f"{where}.user.{p}: not a finite number")
                for p in ("width", "height"):
                    if u[p] is not None and not (_lsc_is_num(u[p]) and u[p] > 0):
                        _lsc_refuse(f"{where}.user.{p}: not a finite number > 0 or null")
            if row["kind_label"] is None and (row["repair_event"] or row["group"]):
                _lsc_refuse(f"{where}: an undefined XML marker cannot be a repair event or a group member (unresolved member)")
        else:
            _lsc_refuse(f"{where}: keys {sorted(map(str, ks))} are neither a marker row nor a missing row")
        if type(row["marker_id"]) is not str or not _LSC_MARKER_ID_RE.fullmatch(row["marker_id"]):
            _lsc_refuse(f"{where}.marker_id {row['marker_id']!r} is not 1-64 of [A-Za-z0-9_.:-]")
        inv_keys.append((row["source"], row["marker_id"]))
    if inv_keys != sorted(inv_keys, key=lambda k: (_lsc_u16(k[0]), _lsc_u16(k[1]))) or len(set(inv_keys)) != len(inv_keys):
        _lsc_refuse(f"{LOW_SLOPE_INVENTORY_KEY}: rows must be sorted by (source, marker_id) and unique")
    return recs, inv


def _lsc_points_of_face(geom, fid):
    pts = set()
    for lid in geom.faces[fid].line_ids:
        ln = geom.lines.get(lid)
        if ln is not None and ln.path:
            pts.add(ln.path[0])
            pts.add(ln.path[-1])
    return pts


def _lsc_faces_of_line(geom, lid):
    return sorted((fid for fid, f in geom.roof_faces.items() if lid in f.line_ids), key=_lsc_u16)


def _lsc_connected(nodes, adj):
    nodes = list(nodes)
    if not nodes:
        return False
    seen, todo = {nodes[0]}, [nodes[0]]
    while todo:
        n = todo.pop()
        for m in nodes:
            if m not in seen and adj(n, m):
                seen.add(m)
                todo.append(m)
    return len(seen) == len(nodes)


def _lsc_faces_adjacent(geom, a, b):
    return bool(set(geom.faces[a].line_ids) & set(geom.faces[b].line_ids))


def _lsc_check_inventory(geom, sel, recs, inv):
    """r1b §2.2 + Director C2 (R1): the inventory is the COMPLETE hosted-marker roster whenever Q8 records are present — every
    engine-hosted XML penetration of this measured roof, every engine-visible USER row, and referenced USER tombstones — and it
    agrees exactly with every authoritative row the engine can see. Returns {(source, marker_id): row}."""
    by_key = {(r["source"], r["marker_id"]): r for r in inv}
    hosted = {}
    for fid, face in geom.roof_faces.items():
        for child in face.children:
            if child in geom.penetration_faces:
                hosted[str(child)] = str(fid)
    inv_xml = {k[1] for k in by_key if k[0] == "XML"}
    if inv_xml != set(hosted):
        _lsc_refuse(f"the marker inventory must list every hosted XML penetration of this roof exactly (missing "
                    f"{sorted(set(hosted) - inv_xml)}, not on this roof {sorted(inv_xml - set(hosted))})")
    repair_rows = {}
    for it in (sel.get("penetration_appurtenance_repairs", ()) or ()):
        row = _as_mapping(it)
        repair_rows[str(row["penetration_face_id"])] = row
    for pid, hf in hosted.items():
        r = by_key[("XML", pid)]
        if r["host_face_id"] != hf:
            _lsc_refuse(f"inventory XML {pid}: host {r['host_face_id']!r} is not its measured host {hf!r}")
        rep = repair_rows.get(pid)
        if r["repair_event"] != (rep is not None):
            _lsc_refuse(f"inventory XML {pid}: repair_event {r['repair_event']} disagrees with the selection's repair rows")
        if rep is not None:
            want = {"kind_label": str(rep.get("kind_label") or "").upper() or None, "other_label": rep.get("other_label"),
                    "other_category": rep.get("other_category")}
            for k, v in want.items():
                if r[k] != v:
                    _lsc_refuse(f"inventory XML {pid}: {k} {r[k]!r} disagrees with its repair row ({v!r})")
            if (r["group"] or pid) != str(rep.get("group") or pid):
                _lsc_refuse(f"inventory XML {pid}: group {r['group']!r} disagrees with its repair row ({rep.get('group')!r})")
    user_rows = {}
    for it in (sel.get("user_appurtenance_repairs", ()) or ()):
        row = _as_mapping(it)
        d = str(row.get("designator") or "")
        if not d:
            _lsc_refuse("a user marker without a designator cannot be inventoried; a shared low-slope claim needs every marker named")
        user_rows[d] = row
    inv_user = {k[1] for k, r in by_key.items() if k[0] == "USER" and "missing" not in r}
    if inv_user != set(user_rows):
        _lsc_refuse(f"the marker inventory must list every placed user marker exactly (missing {sorted(set(user_rows) - inv_user)}, "
                    f"not placed {sorted(inv_user - set(user_rows))})")
    for d, row in user_rows.items():
        r = by_key[("USER", d)]
        pos = row.get("position") or {}
        want = {"host_face_id": str(row.get("host_facet_id")), "repair_event": bool(row.get("repair_event", True)),
                "kind_label": str(row.get("kind_label") or "").upper() or None, "other_label": row.get("other_label"),
                "other_category": row.get("other_category")}
        for k, v in want.items():
            if r[k] != v:
                _lsc_refuse(f"inventory USER {d}: {k} {r[k]!r} disagrees with its user row ({v!r})")
        if (r["group"] or d) != str(row.get("group") or d):
            _lsc_refuse(f"inventory USER {d}: group {r['group']!r} disagrees with its user row ({row.get('group')!r})")
        u = r["user"]
        wu = {"shape": row.get("shape"), "x": pos.get("x"), "y": pos.get("y"), "width": row.get("width"),
              "height": row.get("height")}
        for k, v in wu.items():
            if u[k] != v or type(u[k]) is bool:
                _lsc_refuse(f"inventory USER {d}: user.{k} {u[k]!r} disagrees with its user row ({v!r})")
    referenced = {(h["source"], h["marker_id"]) for r in recs for h in r["hosts"]}
    for k, r in by_key.items():
        if "missing" in r and k not in referenced:
            _lsc_refuse(f"inventory tombstone {k[1]}: not referenced by any shared low-slope object (stray row)")
    for k in referenced:
        if k not in by_key:
            _lsc_refuse(f"marker {k[0]}:{k[1]} is a host of a shared low-slope object but is not in the marker inventory")
    owner = {}
    for r in recs:
        for h in r["hosts"]:
            k = (h["source"], h["marker_id"])
            if k in owner:
                _lsc_refuse(f"marker {k[0]}:{k[1]} is bound to two shared low-slope objects ({owner[k]}, {r['object_id']})")
            owner[k] = r["object_id"]
    groups = {}
    for k, r in by_key.items():
        if "missing" not in r and r["group"]:
            groups.setdefault(r["group"], []).append(k)
    for g, ks in groups.items():
        for k in ks:
            if by_key[k]["kind_label"] is None:
                _lsc_refuse(f"group {g!r} includes an unresolved marker {k[1]}; the object is refused, nothing is billed")
    return by_key


def _lsc_object_rows(rec, by_key):
    """The inventory rows of the object's host set: its referenced hosts plus every row of their non-empty groups (r1b §2.3)."""
    keys = {(h["source"], h["marker_id"]) for h in rec["hosts"]}
    gs = {by_key[k]["group"] for k in keys if "missing" not in by_key[k] and by_key[k]["group"]}
    for k, r in by_key.items():
        if "missing" not in r and r["group"] in gs:
            keys.add(k)
    return [by_key[k] for k in sorted(keys, key=lambda k: (_lsc_u16(k[0]), _lsc_u16(k[1])))]


def _lsc_binding_value(rec, by_key, geom, sel, roof, excluded, replaced):
    facets = []
    for f in rec["facets"]:
        facets.append({"face_id": f, "structure_id": _structure_of_face(geom, f), "system_id": str(system_for_facet(f, sel)),
                       "excluded": f in excluded, "replaced": f in replaced})
    facts = dict(rec["facts"])
    if rec["kind"] == "CURB" and facts.get("wood_rebuild", 0) is None:     # FRAME MB-01c / Q8-B D6: an unanswered takeoff is not bound
        del facts["wood_rebuild"]
    out = {"v": 1, "object_id": rec["object_id"], "roof": roof, "kind": rec["kind"], "facts": facts,
           "hosts": [dict(r) for r in _lsc_object_rows(rec, by_key)], "facets": facets, "line_ids": list(rec["line_ids"]),
           "junction_point_id": rec["junction_point_id"]}
    if rec["kind"] in _LSC_B_KINDS:                 # FRAME MB-01c / Q8-B r1: the B context (A bindings byte-identical)
        out["context"] = _lsc_b_context(rec, by_key, geom, sel)
    return out


def _lsc_changed_sections(stored, now):
    try:
        old = _lsc_json.loads(stored)
    except ValueError:
        return ["binding"]
    out = []
    for k in ("roof", "object_id", "hosts", "facets", "line_ids", "junction_point_id", "kind", "context"):   # Q8-B r1: + context
        if old.get(k) != now.get(k):
            out.append(k)
    of, nf = old.get("facts") or {}, now.get("facts") or {}
    for k in sorted(set(of) | set(nf)):
        if of.get(k) != nf.get(k):
            out.append(f"facts.{k}")
    return out or ["binding"]


def _lsc_geometry(geom, rec, by_key):
    """R1 geometric checks (the measurement is immutable within a claim): facets are roof faces; a point kind's facets are its
    present hosts' facets; one structure for point kinds and pans; a hostless pan's junction is a common vertex of its connected
    facets; a hosted pan's facets are connected and touch a host; a measured joint is one connected run whose facets are exactly
    the faces bordering it, with a geometric run-kind check. Returns the structure id ('' for a multi-structure joint)."""
    oid, kind = rec["object_id"], rec["kind"]
    for f in rec["facets"]:
        if f not in geom.roof_faces:
            _lsc_refuse(f"object {oid}: facet {f!r} is not a roof face of this roof")
    present = [by_key[(h["source"], h["marker_id"])] for h in rec["hosts"]
               if "missing" not in by_key[(h["source"], h["marker_id"])]]
    host_facets = sorted({r["host_face_id"] for r in present}, key=_lsc_u16)
    for hf in host_facets:
        if hf not in geom.roof_faces:
            _lsc_refuse(f"object {oid}: host facet {hf!r} is not a roof face of this roof")
    missing = len(present) != len(rec["hosts"])
    if kind in _LSC_POINT_KINDS:
        if (not missing and list(rec["facets"]) != host_facets) or (missing and not set(host_facets) <= set(rec["facets"])):
            _lsc_refuse(f"object {oid}: facets {list(rec['facets'])} are not its hosts' facets {host_facets}")
    structs = sorted({_structure_of_face(geom, f) for f in rec["facets"]})
    if kind != "EXPANSION_JOINT" and len(structs) > 1:
        _lsc_refuse(f"object {oid}: its facets span two structures {structs}")
    if kind == "CUSTOM_PAN":
        fs = list(rec["facets"])
        if not _lsc_connected(fs, lambda a, b: _lsc_faces_adjacent(geom, a, b)):
            _lsc_refuse(f"object {oid}: the pan's facets {fs} are not connected")
        if rec["junction_point_id"] is not None:
            jp = rec["junction_point_id"]
            if len(fs) < 2:
                _lsc_refuse(f"object {oid}: a hostless pan lists at least two facets")
            if jp not in geom.points or any(jp not in _lsc_points_of_face(geom, f) for f in fs):
                _lsc_refuse(f"object {oid}: junction point {jp!r} is not a common vertex of facets {fs}")
        else:
            for f in fs:
                if f not in host_facets and not any(_lsc_faces_adjacent(geom, f, hf) for hf in host_facets):
                    _lsc_refuse(f"object {oid}: pan facet {f} neither hosts a marker nor adjoins one")
    if kind == "EXPANSION_JOINT" and rec["line_ids"]:
        lids = list(rec["line_ids"])
        for lid in lids:
            if lid not in geom.lines:
                _lsc_refuse(f"object {oid}: line {lid!r} is not a line of this roof")

        def _touch(a, b):
            pa, pb = geom.lines[a].path, geom.lines[b].path
            return bool({pa[0], pa[-1]} & {pb[0], pb[-1]})
        if not _lsc_connected(lids, _touch):
            _lsc_refuse(f"object {oid}: joint lines {lids} are not one connected run")
        border = sorted({f for lid in lids for f in _lsc_faces_of_line(geom, lid)}, key=_lsc_u16)
        if list(rec["facets"]) != border:
            _lsc_refuse(f"object {oid}: facets {list(rec['facets'])} are not the faces bordering the run {border}")
        rk = rec["facts"]["run_kind"]
        if rk is not None:
            need = 2 if rk == "ROOF_TO_ROOF" else 1
            bad = [lid for lid in lids if len(_lsc_faces_of_line(geom, lid)) != need]
            if bad:
                _lsc_refuse(f"object {oid}: run_kind {rk} needs every line to border {need} roof face(s); {bad} do not")
    return structs[0] if len(structs) == 1 else ""


def _lsc_ctx(present, replaced):
    """r1b §1.1 membrane context, derived per object from its present hosts (never asked)."""
    rep = [r["host_face_id"] in replaced for r in present]
    rev = [bool(r["repair_event"]) for r in present]
    if present and all(rep):
        return "REPLACED"
    if present and all(a or b for a, b in zip(rep, rev)) and any(b and not a for a, b in zip(rep, rev)):
        return "REPAIR"
    if present and not any(rep) and not any(rev):
        return "NONE"
    return "MIXED"


def _lsc_drain_basis(ctx, f):
    if f["assembly"] == "COMPLETE_RR":
        return f"{ctx}|COMPLETE_RR"
    return f"{ctx}|BODY={f['body']}|RING={f['ring']}|STRAINER={f['strainer']}"


def _lsc_drain_context_r2(f, ctx):
    """r1b §1.3 contextual applicability (R2): flashing_disturbed only in CTX REPAIR; suitability only where its row applies."""
    parts = f["assembly"] == "PARTS"
    W = [p for p in ("body", "ring", "strainer") if parts and f[p] in _LSC_MOVED]
    bad = []
    if f["flashing_disturbed"] is not None and ctx != "REPAIR":
        bad.append("flashing_disturbed is answered but no marker repair scopes the drain")
    hs_app = (bool(W) or f["assembly"] == "COMPLETE_RR") and (ctx == "NONE" or (ctx == "REPAIR" and f["flashing_disturbed"] is False))
    if f["hardware_only_suitable"] is not None and not hs_app:
        bad.append("hardware_only_suitable is answered where it does not apply")
    return bad


def _lsc_drain_decide(f, ctx):
    """r1b §1.4 + Director C1: every applicable hard reason, then every applicable pending reason, deterministically in table
    order (multi-part named reasons, no first-match masking). Returns (H codes, P codes, [(part, operation)] to bill)."""
    H, P = [], []
    parts = f["assembly"] == "PARTS"
    b, r, s = f["body"], f["ring"], f["strainer"]
    if parts and b in _LSC_MOVED:
        for nm, v in (("RING", r), ("STRAINER", s)):
            if v == "RETAIN":
                H.append(("DRAIN_RETAINED_PART_ON_MOVED_BODY", nm))
    if parts and r == "RETAIN" and ((ctx == "REPAIR" and f["flashing_disturbed"] is True) or ctx == "REPLACED"):
        H.append(("DRAIN_FLASHING_WITH_RETAINED_RING", "RING"))
    inc_app = {"RING": parts and b == "R_AND_R" and r == "R_AND_R", "STRAINER": parts and b == "R_AND_R" and s == "R_AND_R"}
    inc_val = {"RING": f["ring_inclusion"], "STRAINER": f["strainer_inclusion"]}
    for nm in ("RING", "STRAINER"):
        if inc_app[nm] and inc_val[nm] == "UNKNOWN":
            H.append(("DRAIN_INCLUSION_UNKNOWN", nm))
    if f["assembly"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "ASSEMBLY"))
    if parts:
        for nm, v in (("BODY", b), ("RING", r), ("STRAINER", s)):
            if v is None:
                P.append(("LOW_SLOPE_OPERATION_PENDING", nm))
    if ctx == "MIXED":
        P.append(("LOW_SLOPE_HOST_SCOPE_MIXED", None))
    if ctx == "REPAIR" and f["flashing_disturbed"] is None:
        P.append(("DRAIN_FLASHING_UNANSWERED", None))
    complete_parts = parts and None not in (b, r, s)
    W = [p for p, v in (("BODY", b), ("RING", r), ("STRAINER", s)) if complete_parts and v in _LSC_MOVED]
    hs_app = (bool(W) or f["assembly"] == "COMPLETE_RR") and (ctx == "NONE" or (ctx == "REPAIR" and f["flashing_disturbed"] is False))
    if hs_app:
        if f["hardware_only_suitable"] is None:
            P.append(("DRAIN_SUITABILITY_UNCONFIRMED", None))
        elif f["hardware_only_basis"] != _lsc_drain_basis(ctx, f):
            P.append(("DRAIN_SUITABILITY_STALE", None))
        elif f["hardware_only_suitable"] is False:
            P.append(("DRAIN_MEMBRANE_WORK_NOT_SCOPED" if ctx == "NONE" else "DRAIN_FLASHING_FACTS_CONFLICT", None))
    reuse_app = complete_parts and b == "R_AND_R" and "D_AND_R" in (r, s)
    if reuse_app:
        rp = "RING" if r == "D_AND_R" else "STRAINER"
        if f["reuse_on_new_body"] is None:
            P.append(("DRAIN_REUSE_UNCONFIRMED", rp))
        elif f["reuse_basis"] != f"BODY={b}|RING={r}|STRAINER={s}":
            P.append(("DRAIN_REUSE_STALE", rp))
        elif f["reuse_on_new_body"] is False:
            P.append(("DRAIN_REUSE_NOT_SUITABLE", rp))
    for nm in ("RING", "STRAINER"):
        if inc_app[nm] and inc_val[nm] is None:
            P.append(("DRAIN_INCLUSION_UNCONFIRMED", nm))
    bill = []
    if f["assembly"] == "COMPLETE_RR":
        bill = [("COMPLETE", "R_AND_R")]
    elif complete_parts:
        for nm, v in (("BODY", b), ("RING", r), ("STRAINER", s)):
            if v in _LSC_MOVED and not (nm in inc_val and inc_val[nm] == "INCLUDED"):
                bill.append((nm, v))
    return H, P, bill


def _lsc_pocket_decide(f, ctx):
    """r1b §1.5 pitch-pocket table."""
    H, P = [], []
    fi = f["flashing_impacted"]
    if f["filler_exclusion_verified"]:
        H.append(("PITCH_POCKET_FILLER_EXCLUSION_UNRULED", "POCKET"))
    if fi is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "POCKET"))
        return H, P, []
    if ctx == "MIXED":
        P.append(("LOW_SLOPE_HOST_SCOPE_MIXED", None))
        return H, P, []
    if ctx == "REPLACED" and fi is False:
        H.append(("PITCH_POCKET_RETAINED_ON_REPLACED_FACET_UNRULED", "POCKET"))
    if ctx == "NONE" and fi is True:
        P.append(("PITCH_POCKET_MEMBRANE_WORK_NOT_SCOPED", "POCKET"))
    if ctx == "REPAIR" and fi is False:
        P.append(("PITCH_POCKET_REPAIR_IMPACT_CONFLICT", "POCKET"))
    return H, P, ([("POCKET", "R_AND_R")] if fi is True and ctx in ("REPAIR", "REPLACED") else [])


def _lsc_pan_decide(f):
    H, P = [], []
    if f["adjacent_membrane_work"] in ("REQUIRED", "UNKNOWN"):
        H.append(("CUSTOM_PAN_ADJACENT_MEMBRANE_UNRULED", "PAN"))
    if f["piece_status"] is None or f["operation"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "PAN"))
    if f["adjacent_membrane_work"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "ADJACENT_MEMBRANE"))
    op = f["operation"]
    return H, P, ([("PAN", op)] if op in ("D_AND_R", "R_AND_R", "INSTALL") else [])


def _lsc_joint_decide(f):
    H, P = [], []
    if f["estimate_requested"]:
        H.append(("EXPANSION_JOINT_ESTIMATING_UNSUPPORTED", "RUN"))
    if f["run_kind"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "RUN"))
    if not f["run_basis_confirmed"]:
        P.append(("EXPANSION_JOINT_BASIS_PENDING", "RUN"))
    return H, P, []


def _lsc_object_words(rec, present):
    hosts = ", ".join(f"{r['marker_id']} on {r['host_face_id']}" for r in present) or ", ".join(rec["facets"])
    return f"{_LSC_KIND_WORDS[rec['kind']]} {rec['object_id']} ({hosts})"


_LSC_REASONS = {
    "LOW_SLOPE_BINDING_STALE": "{o} was confirmed and {changed} has changed since; review it and confirm it again",
    "LOW_SLOPE_HOST_MISSING": "{o}: marker {m} no longer exists; rebind or remove the object",
    "LOW_SLOPE_HOST_NOT_OTHER": "{o}: marker {m} is no longer a blank-category Other item; rebind or remove the object",
    "LOW_SLOPE_UNCONFIRMED": "{o} is not confirmed yet",
    "LOW_SLOPE_RECONFIRM_REQUIRED": "{o} was edited back to its confirmed values; confirm it again",
    "LOW_SLOPE_OPERATION_PENDING": "{o}: choose the {p}",
    "LOW_SLOPE_HOST_SCOPE_MIXED": "{o}: its markers disagree on repair / replacement; align them",
    "DRAIN_FLASHING_UNANSWERED": "{o}: say whether the drain's own membrane flashing is disturbed",
    "DRAIN_SUITABILITY_UNCONFIRMED": "{o}: confirm whether the selected hardware work can be done without disturbing the drain's flashing",
    "DRAIN_SUITABILITY_STALE": "{o}: confirm whether the selected hardware work can be done without disturbing the drain's flashing "
                               "(asked again because the selection changed)",
    "DRAIN_MEMBRANE_WORK_NOT_SCOPED": "{o}: the selected work disturbs flashing that no repair or replacement on this claim scopes; "
                                      "answer repair on the marker, replace the facet, or change the work",
    "DRAIN_FLASHING_FACTS_CONFLICT": "{o}: the flashing is declared undisturbed but the hardware work is declared to disturb it; "
                                     "correct one answer",
    "DRAIN_REUSE_UNCONFIRMED": "{o}: confirm that the {p} being reset fits the new body and that resetting it is separate work the "
                               "new body does not already include",
    "DRAIN_REUSE_STALE": "{o}: confirm again that the {p} being reset fits the new body (the selection changed)",
    "DRAIN_REUSE_NOT_SUITABLE": "{o}: the {p} being reset does not fit the new body, so choose remove & replace",
    "DRAIN_INCLUSION_UNCONFIRMED": "{o}: say whether the new body includes the {p}",
    "PITCH_POCKET_MEMBRANE_WORK_NOT_SCOPED": "{o}: impacted flashing with no membrane work scoped; correct the answers",
    "PITCH_POCKET_REPAIR_IMPACT_CONFLICT": "{o}: a repaired marker declared unaffected; correct the answers",
    "CUSTOM_PAN_DUPLICATE_LOCATION": "{o}: another pan is recorded at the same junction; confirm distinct pieces with distinct notes, "
                                     "or remove one",
    "EXPANSION_JOINT_DUPLICATE_RUN": "{o}: another expansion joint is recorded on the same run; confirm distinct runs or remove one",
    "EXPANSION_JOINT_BASIS_PENDING": "{o}: confirm the basis of the joint run",
    "LOW_SLOPE_PACKAGE_AMBIGUOUS": "{o}: two coverings at the pan each declare a shared low-slope rule; which one applies is not ruled",
    "DRAIN_RETAINED_PART_ON_MOVED_BODY": "{o}: a detached or replaced body with the {p} retained is not covered by the settled rulings; "
                                         "nothing is billed for this drain",
    "DRAIN_FLASHING_WITH_RETAINED_RING": "{o}: the drain's flashing is disturbed or replaced while its clamping ring is untouched; how "
                                         "that flashing is terminated is not ruled",
    "DRAIN_INCLUSION_UNKNOWN": "{o}: whether the new body includes the {p} is unknown; held for verification",
    "PITCH_POCKET_RETAINED_ON_REPLACED_FACET_UNRULED": "{o}: a retained pitch pocket on a replaced facet — how it is flashed into the "
                                                      "new membrane is not ruled; FRAME does not compute or bill this yet",
    "PITCH_POCKET_FILLER_EXCLUSION_UNRULED": "{o}: a verified filler exclusion — a separately billed filler is not ruled; FRAME does "
                                             "not compute or bill this yet",
    "CUSTOM_PAN_ADJACENT_MEMBRANE_UNRULED": "{o}: membrane work adjoining the pan is required or unknown; FRAME does not compute or "
                                            "bill this yet",
    "EXPANSION_JOINT_ESTIMATING_UNSUPPORTED": "{o}: an estimate of the expansion joint was requested; FRAME does not compute or bill "
                                              "this yet",
    "LOW_SLOPE_KIND_NOT_RELEASED": "{o}: a {k} is recorded as identity only in this release; FRAME does not compute or bill this yet",
    "LOW_SLOPE_PACKAGE_UNSUPPORTED": "{o}: the {system} covering declares no shared low-slope component rule",
    "LOW_SLOPE_MIXED_PACKAGES": "{o}: its markers span two coverings",
    "LOW_SLOPE_KIND_UNSUPPORTED_BY_PACKAGE": "{o}: the {system} covering's package refuses this kind ({why})",
    "LOW_SLOPE_SUPERSEDE_MISMATCH": "{o}: the marker line to replace was not found exactly once; nothing was changed",
}
_LSC_CLASS_STATUS = {"STALE": "STALE", "PENDING": "PENDING", "HELD": "HELD", "UNSUPPORTED": "UNSUPPORTED"}


# =====================================================================================================================
# FRAME MB-01c / Q8-B r1 — SCUPPERS, CURBS AND DISTINCT OCCUPANTS (Owner Stage B implementation authorization 2026-12-09; the
# Director's final contract D1 / D2 / A01–A04 as amended by D2-BF and D2-PROFILES; Stage A DESIGN §§3–7).
#
# The A-era SCUPPER / CURB identity records become full records in the SAME record, inventory, binding, decision pipeline, adapter
# dispatch, receipts, holds and gate. Core owns: the fact tables and their static applicability (R1), the binding context, the host
# line and its classification (E-1: the covering's own wall_assembly_scope answer, no wall vocabulary in core), the scupper's
# coverage judged against the ACTUAL released scope (A01: the wall echo, the Q4 edge echo, the R4a patch lines — never a saved row,
# an any-status echo or a marker list), the decision tables (same class order R1 -> S -> R2 -> U -> H -> P), the physical quantity
# oracle (perimeter, clearances, the curb's required minimum (D4: 4 in skylight / 8 in other, or a higher per-curb minimum), whole
# nailer courses, installed LF, LF / BF by canonical profile, the two
# curb-flashing plies at the full resulting curb height plus each confirmed roof lap), receipts, holds and supersession. The
# covering's adapter only materializes the typed lines core requested (shared_category_registry.LOW_SLOPE_B_LINE_TABLE) and core
# validates every returned line exactly (low_slope_b_line_problems). No default lap, profile, width, perimeter, course, price, code,
# occupant handling or termination item is ever assumed. A held or pending object adds and removes nothing.
# =====================================================================================================================
from fractions import Fraction as _LscFr   # FRAME MB-01c / Q8-B r1: decimal-safe thresholds (0.75 / 1.5 in courses)
from shared_category_registry import (low_slope_b_line_problems, low_slope_b_line_spec,   # FRAME MB-01c / Q8-B r1
                                      LOW_SLOPE_NAILER_PROFILES,
                                      LOW_SLOPE_WOOD_PROFILES, LOW_SLOPE_FRAME_STOCK,     # FRAME MB-01c / Q8-B D6: shared
                                      LOW_SLOPE_FINISH_FAMILIES)                          # curb lumber (package-neutral)
from shared_category_registry import package_categories as _lsc_package_owned   # FRAME MB-01c / Q8-B r1: membership only

_LSC_B_KINDS = ("SCUPPER", "CURB")
_LSC_B_DEFAULTS = {"occupant_note": "", "skylight_distinct_confirmed": False}   # the A-era {} record, read as all-unanswered
LSC_CURB_TARGET_IN = 8          # the Owner's 8 in minimum above the finished roof for every curb that is not a skylight curb
LSC_CURB_MIN_OTHER_IN = LSC_CURB_TARGET_IN   # FRAME MB-01c / Q8-B D4 (Owner 2026-12-11): 8 in for HVAC / hatch / fan / other / none
LSC_CURB_MIN_SKYLIGHT_IN = 4    # FRAME MB-01c / Q8-B D4: 4 in for a curb whose CONFIRMED occupant is a skylight
# Both are FRAME estimating minimums, never a code-compliance statement; the estimator may set a HIGHER per-curb minimum
# (minimum_clearance_override_in), never a lower one. An unanswered occupant never earns the skylight minimum.
_LSC_METHODS = ("METHOD_1", "METHOD_2")
# FRAME MB-01c / Q8-B D5 (Owner 2026-12-11): a raise may use a MIXED family — 2x courses for the bulk of the height, at most one 1x
# course to finish — in the 2-inch (2x2 / 1x2) or the 4-inch (2x4 / 1x4) nominal width. Two values of the existing nailer_profile fact;
# the four single sizes stay as explicit alternatives. Thick-first exact arithmetic: n = ceil(deficit / 0.75), thick = n // 2,
# thin = n % 2 (the smallest attainable height meeting the minimum, and within it the fewest courses).
_LSC_NAILER_CHOICES = tuple(LOW_SLOPE_NAILER_PROFILES) + tuple(LOW_SLOPE_FINISH_FAMILIES)
_LSC_THIN_IN = _LscFr("0.75")
_LSC_THICK_IN = _LscFr("1.5")
# FRAME MB-01c / Q8-B D6 (Owner 2026-12-11): a deteriorated existing SITE-BUILT WOODEN curb is rebuilt from its measured lumber
# (wood_rebuild): the old stock removed by profile, a new on-edge picture frame of confirmed stock on the confirmed support, and flat
# finishing courses for any remaining height (D5 thick-first). Like-for-like regular lumber of one profile on one curb is paired as
# remove-and-replace where the estimator confirms it (rr_profiles); unmatched old stock is removed and unmatched new stock installed.
# No generic curb item; the lumber logic is shared, the membrane flashing stays the package's.
_LSC_WOOD_KEYS = ("base_stock", "support_to_finished_in", "base_lf", "finish_family", "finish_lf", "removed_lf_by_profile",
                  "rr_profiles", "suitable", "suitable_basis")
_LSC_WOOD_ORDER = tuple(LOW_SLOPE_WOOD_PROFILES)
_LSC_OCCUPANTS = ("HVAC", "SKYLIGHT", "HATCH", "EXHAUST_FAN", "OTHER_EQUIPMENT", "NONE")
_LSC_CANT = ("R_AND_R", "RETAIN", "INSTALL", "NOT_REQUIRED")
_LSC_PART_WORDS.update({
    "HOST_TYPE": "scupper configuration (through-wall / parapet, or roof edge)",
    "HOST_LINE": "roof line the scupper discharges through or over",
    "SCUPPER": "scupper hardware operation", "EXISTING_METHOD": "existing flange method", "METHOD": "proposed flange method",
    "FLANGE": "affected flange contact length and width", "THROUGH_WALL": "through-wall / parapet scupper",
    "ROOF_EDGE": "roof-edge scupper", "DIMENSIONS": "curb's outside length and width",
    "CLEARANCE": "measured curb height above the existing finished roof", "BUILDUP": "net change of the finished-roof height at the curb",
    "CONDITION": "curb condition", "CURB": "curb operation", "RAISE_METHOD": "raise method", "NAILER_PROFILE": "wood-nailer profile",
    "NAILER_LF": "measured affected nailer length", "REPLACEMENT_HEIGHT": "planned height of the new curb above the finished roof",
    "FLASHING": "whether the curb's base / cap flashing is disturbed", "AFFECTED_LF": "affected curb-flashing length",
    "LAPS": "base and cap ply roof laps", "TERMINATION": "upper termination of the curb flashing and whether it is affected",
    "CANT": "cant strip answer", "CANT_LF": "affected cant length", "CANT_CONFIRM": "cant confirmation",
    "OCCUPANT": "occupant on the curb", "OCCUPANT_OPERATION": "occupant operation", "HANDLING": "occupant handling answer",
    "HANDLING_KIND": "occupant handling kind", "OCCUPANT_SKYLIGHT": "skylight on the curb", "BASE_PLY": "curb base ply",
    "CAP_PLY": "curb cap ply"})
for _p in LOW_SLOPE_NAILER_PROFILES:
    _LSC_PART_WORDS["WOOD_NAILER_" + _p] = f"{_p.replace('X', '×')} wood nailer"
for _p in LOW_SLOPE_WOOD_PROFILES:                                        # FRAME MB-01c / Q8-B D6
    _LSC_PART_WORDS["WOOD_FRAME_" + _p] = f"{_p.replace('X', '×')} on-edge curb frame"
    _LSC_PART_WORDS["WOOD_REMOVE_" + _p] = f"existing {_p.replace('X', '×')} curb lumber"
    _LSC_PART_WORDS["WOOD_FINISH_" + _p] = f"{_p.replace('X', '×')} flat finishing course"
del _p
_LSC_PART_WORDS.update({                                                  # FRAME MB-01c / Q8-B D6: the rebuild takeoff answers
    "REBUILD": "site-built wooden curb rebuild takeoff (measured old lumber, new on-edge frame, finishing courses)",
    "REBUILD_STOCK": "on-edge frame stock", "REBUILD_SUPPORT": "supporting-surface offset below the proposed finished roof",
    "REBUILD_FRAME_LF": "measured new on-edge frame length (one complete frame)", "REBUILD_REMOVAL": "measured existing lumber "
    "to remove, by profile", "REBUILD_FINISH": "flat finishing width family", "REBUILD_FINISH_LF": "measured finishing length per "
    "course", "REBUILD_PAIRING": "like-for-like remove-and-replace choice", "REBUILD_PLAN": "rebuild plan confirmation"})
_LSC_FACT_KEYS["SCUPPER"] = ("host_type", "host_line_id", "flashing_disturbed", "existing_method", "proposed_method",
                             "flange_contact_length_in", "flange_contact_width_in", "operation", "reuse_suitable", "reuse_basis",
                             "hardware_only_suitable", "hardware_only_basis", "coverage_confirmed", "coverage_basis")
_LSC_FACT_KEYS["CURB"] = ("length_in", "width_in", "existing_clearance_in", "net_buildup_in", "minimum_clearance_override_in",
                          "condition", "curb_operation",
                          "raise_method", "nailer_profile", "nailer_affected_lf", "nailer_profile_suitable",
                          "nailer_suitable_basis", "replacement_clearance_in", "wood_rebuild", "below_target_acknowledged",
                          "below_target_basis",
                          "flashing_disturbed", "affected_flashing_lf", "base_roof_lap_in", "cap_roof_lap_in", "termination_type",
                          "termination_work", "cant_existing", "cant", "cant_confirmed", "cant_lf", "occupant_kind",
                          "occupant_note", "occupant_operation", "occupant_retained_acknowledged", "skylight_distinct_confirmed",
                          "handling", "handling_lift", "handling_crane", "handling_disconnect_reset")


def _lsc_b_empty(kind):
    """The A-era identity-only `{}` facts of a SCUPPER / CURB, read as the full B record with every answer unanswered (D6 / Stage A
    §6.3): never a confirmation, never billed; a confirmed A-era record is then STALE (its binding no longer matches)."""
    return {k: _LSC_B_DEFAULTS.get(k) for k in _LSC_FACT_KEYS[kind]}


def lsc_curb_minimum(f):
    """FRAME MB-01c / Q8-B D4: the curb's required minimum height above the finished roof (exact rationals). The occupant default is
    4 in for a CONFIRMED skylight occupant and 8 in for every other answer, including an unanswered occupant (then `provisional`: the
    skylight minimum is never assumed). A valid estimator-set higher minimum replaces the default; it can never lower it."""
    occ = f["occupant_kind"]
    default = _LscFr(LSC_CURB_MIN_SKYLIGHT_IN if occ == "SKYLIGHT" else LSC_CURB_MIN_OTHER_IN)
    ov = f["minimum_clearance_override_in"]
    req = _lsc_fr(ov) if ov is not None else default
    src = "OVERRIDE" if ov is not None else ("SKYLIGHT_DEFAULT" if occ == "SKYLIGHT" else "DEFAULT")
    return {"default": default, "required": req, "source": src, "provisional": occ is None, "skylight": occ == "SKYLIGHT"}


def _lsc_curb_min_words(m):
    """The required minimum in words (an estimating requirement; never stated as code compliance)."""
    d, r = _lsc_num(float(m["default"])), _lsc_num(float(m["required"]))
    if m["source"] == "OVERRIDE":
        return f"{r} in, set by the estimator (the {d} in {'skylight-curb' if m['skylight'] else 'curb'} default is the lowest allowed)"
    if m["provisional"]:
        return f"{r} in, provisional until the occupant is answered (the 4 in skylight minimum is never assumed)"
    return f"{r} in, the {'skylight-curb' if m['source'] == 'SKYLIGHT_DEFAULT' else 'curb'} default"


def _lsc_curb_legacy(facts, where="shared low-slope object (r1c CURB form)"):
    """FRAME MB-01c / Q8-B D4 compatibility: the EXACT r1c CURB fact shape (every key but minimum_clearance_override_in) reads with the
    override null (the occupant default). A below-target acknowledgment that no longer applies under the occupant minimum (an old 8 in
    acknowledgment on a skylight curb that now meets 4 in) is cleared with its basis; every measured / physical input is kept. A
    confirmed record stays STALE (its binding names the old facts) and a never-confirmed one PENDING: nothing is re-signed or billed.
    R9-C1 (DIR-Q8B-D4-01): the ORIGINAL pair is validated FIRST, with the same checks and names as the static validation (a real boolean
    or null; a string or null of at most 120 characters with no lone surrogate; both answered together). A malformed pair is refused by
    name here, exactly as r1c refused it, and is never cleared; only a valid pair that no longer applies is cleared."""
    f = dict(facts, minimum_clearance_override_in=None)
    _lsc_bool(f["below_target_acknowledged"], f"{where}.below_target_acknowledged", nullable=True)
    _lsc_str(f["below_target_basis"], f"{where}.below_target_basis", nullable=True, maxlen=120)
    _lsc_pair(f, "below_target_acknowledged", "below_target_basis", where)
    if f["below_target_acknowledged"] is not None:
        post = None
        try:
            if f["curb_operation"] == "RETAIN" and _lsc_is_num(f["existing_clearance_in"]) and _lsc_is_num(f["net_buildup_in"]):
                post = _lsc_fr(f["existing_clearance_in"]) - _lsc_fr(f["net_buildup_in"])
            elif f["curb_operation"] == "R_AND_R" and _lsc_is_num(f["replacement_clearance_in"]):
                post = _lsc_fr(f["replacement_clearance_in"])
            if post is not None and f["occupant_kind"] in _LSC_OCCUPANTS + (None,) and post >= lsc_curb_minimum(f)["required"]:
                f["below_target_acknowledged"] = None
                f["below_target_basis"] = None
        except (TypeError, ValueError, KeyError):
            pass                              # a malformed record is refused by the static checks, unchanged
    return f


def _lsc_pos(v, where, nullable=True):
    if v is None and nullable:
        return
    if not (_lsc_is_num(v) and v > 0):
        _lsc_refuse(f"{where}: {v!r} is not a finite number > 0{' or null' if nullable else ''}")


def _lsc_na(f, keys, applies, where, why):
    for k in keys:
        if not applies and f[k] is not None:
            _lsc_refuse(f"{where}.{k}: not applicable ({why}) -> must be null")


def _lsc_pair(f, a, b, where):
    if (f[a] is None) != (f[b] is None):
        _lsc_refuse(f"{where}: {a} and {b} must be answered together")


def _lsc_scupper_static(f, where):
    _lsc_enum(f["host_type"], ("THROUGH_WALL", "ROOF_EDGE"), f"{where}.host_type")
    _lsc_str(f["host_line_id"], f"{where}.host_line_id", nullable=True, maxlen=64, nonempty=True)
    _lsc_bool(f["flashing_disturbed"], f"{where}.flashing_disturbed", nullable=True)
    _lsc_enum(f["existing_method"], _LSC_METHODS + ("UNKNOWN",), f"{where}.existing_method")
    _lsc_enum(f["proposed_method"], _LSC_METHODS, f"{where}.proposed_method")
    for p in ("flange_contact_length_in", "flange_contact_width_in"):
        _lsc_pos(f[p], f"{where}.{p}")
    _lsc_enum(f["operation"], _LSC_OPS, f"{where}.operation")
    for a, b, n in (("reuse_suitable", "reuse_basis", 120), ("hardware_only_suitable", "hardware_only_basis", 120),
                    ("coverage_confirmed", "coverage_basis", 600)):
        _lsc_bool(f[a], f"{where}.{a}", nullable=True)
        _lsc_str(f[b], f"{where}.{b}", nullable=True, maxlen=n)
        _lsc_pair(f, a, b, where)
    dist = f["flashing_disturbed"] is True
    _lsc_na(f, ("existing_method", "proposed_method", "flange_contact_length_in", "flange_contact_width_in", "coverage_confirmed",
                "coverage_basis"), dist, where, "the flange flashing is not declared disturbed")
    _lsc_na(f, ("reuse_suitable", "reuse_basis"), dist and f["operation"] in ("RETAIN", "D_AND_R"), where,
            "reuse is confirmed only for a retained or reset scupper whose flange flashing is disturbed")
    _lsc_na(f, ("hardware_only_suitable", "hardware_only_basis"),
            f["flashing_disturbed"] is False and f["operation"] in _LSC_MOVED, where,
            "hardware-only work is confirmed only for a moved scupper whose flashing is declared undisturbed")


def _lsc_curb_static(f, where):
    for p in ("length_in", "width_in", "existing_clearance_in", "nailer_affected_lf", "replacement_clearance_in",
              "affected_flashing_lf", "base_roof_lap_in", "cap_roof_lap_in", "cant_lf"):
        _lsc_pos(f[p], f"{where}.{p}")
    if f["net_buildup_in"] is not None and not _lsc_is_num(f["net_buildup_in"]):
        _lsc_refuse(f"{where}.net_buildup_in: {f['net_buildup_in']!r} is not a finite number or null")
    _lsc_enum(f["condition"], ("SOUND", "DETERIORATED", "UNKNOWN"), f"{where}.condition")
    _lsc_enum(f["curb_operation"], ("RETAIN", "RAISE_EXTEND", "R_AND_R"), f"{where}.curb_operation")
    _lsc_enum(f["raise_method"], ("WOOD_NAILERS",), f"{where}.raise_method")
    _lsc_enum(f["nailer_profile"], _LSC_NAILER_CHOICES, f"{where}.nailer_profile")      # FRAME MB-01c / Q8-B D5: + MIXED_2 / MIXED_4
    _lsc_enum(f["termination_type"], ("CAP", "TERMINATION_BAR", "OTHER"), f"{where}.termination_type")
    _lsc_enum(f["termination_work"], ("NOT_AFFECTED", "OCCUPANT_UNIT", "SEPARATE_REQUIRED"), f"{where}.termination_work")
    _lsc_enum(f["cant"], _LSC_CANT, f"{where}.cant")
    _lsc_enum(f["occupant_kind"], _LSC_OCCUPANTS, f"{where}.occupant_kind")
    _lsc_enum(f["occupant_operation"], _LSC_OPS, f"{where}.occupant_operation")
    _lsc_enum(f["handling"], ("NONE", "REQUIRED", "UNKNOWN"), f"{where}.handling")
    for p in ("nailer_profile_suitable", "below_target_acknowledged", "flashing_disturbed", "cant_existing", "cant_confirmed",
              "occupant_retained_acknowledged", "handling_lift", "handling_crane", "handling_disconnect_reset"):
        _lsc_bool(f[p], f"{where}.{p}", nullable=True)
    _lsc_bool(f["skylight_distinct_confirmed"], f"{where}.skylight_distinct_confirmed")
    _lsc_str(f["occupant_note"], f"{where}.occupant_note", maxlen=60)
    ov = f["minimum_clearance_override_in"]     # FRAME MB-01c / Q8-B D4: a higher per-curb minimum, never lower than the default
    if ov is not None:
        if not _lsc_is_num(ov):
            _lsc_refuse(f"{where}.minimum_clearance_override_in: {ov!r} is not a finite number or null")
        floor = lsc_curb_minimum(dict(f, minimum_clearance_override_in=None))["default"]
        if _lsc_fr(ov) < floor:
            _lsc_refuse(f"{where}.minimum_clearance_override_in: {_lsc_num(ov)} in is below the {_lsc_num(float(floor))} in minimum for "
                        f"this curb's occupant ({f['occupant_kind'] or 'unanswered'}); a lower requirement is never accepted")
    for a, b in (("nailer_profile_suitable", "nailer_suitable_basis"), ("below_target_acknowledged", "below_target_basis")):
        _lsc_str(f[b], f"{where}.{b}", nullable=True, maxlen=120)
        _lsc_pair(f, a, b, where)
    op = f["curb_operation"]
    _lsc_na(f, ("raise_method", "nailer_profile", "nailer_affected_lf", "nailer_profile_suitable", "nailer_suitable_basis"),
            op == "RAISE_EXTEND", where, "only a raised / extended curb has wood nailers")
    _lsc_na(f, ("replacement_clearance_in",), op == "R_AND_R", where, "only a replaced curb has a planned new height")
    _lsc_na(f, ("wood_rebuild",), op == "R_AND_R", where, "only a replaced curb has a rebuild takeoff")      # FRAME MB-01c / Q8-B D6
    if f["wood_rebuild"] is not None:
        _lsc_wood_static(f["wood_rebuild"], f"{where}.wood_rebuild")
    dist = f["flashing_disturbed"] is True
    _lsc_na(f, ("affected_flashing_lf", "base_roof_lap_in", "cap_roof_lap_in", "termination_type", "termination_work",
                "cant_existing", "cant"), dist, where, "the curb flashing is not declared disturbed")
    c, ce = f["cant"], f["cant_existing"]
    if c is not None and (ce is None or (c in ("R_AND_R", "RETAIN")) != (ce is True)):
        _lsc_refuse(f"{where}: cant treatment {c} contradicts the existing-cant answer {ce!r} (R_AND_R / RETAIN need an existing "
                    f"cant; INSTALL / NOT_REQUIRED need none)")
    _lsc_na(f, ("cant_confirmed",), c in ("RETAIN", "NOT_REQUIRED"), where, "a cant confirmation is recorded only for RETAIN or "
            "NOT_REQUIRED")
    _lsc_na(f, ("cant_lf",), c in ("R_AND_R", "INSTALL"), where, "a cant length is recorded only for a billed cant")
    occ = f["occupant_kind"] not in (None, "NONE")
    _lsc_na(f, ("occupant_operation", "handling"), occ, where, "there is no occupant on the curb")
    _lsc_na(f, ("occupant_retained_acknowledged",),
            f["occupant_operation"] == "RETAIN" and (dist or op in ("RAISE_EXTEND", "R_AND_R")), where,
            "the retained-occupant acknowledgment applies only when the curb or its flashing is worked while the occupant stays")
    if f["skylight_distinct_confirmed"] and f["occupant_kind"] != "SKYLIGHT":
        _lsc_refuse(f"{where}.skylight_distinct_confirmed: applies only to a skylight occupant")
    _lsc_na(f, ("handling_lift", "handling_crane", "handling_disconnect_reset"), f["handling"] == "REQUIRED", where,
            "the handling kinds are named only when handling is required")
    q = lsc_curb_oracle(f)
    rb = q.get("rebuild") or {}                    # FRAME MB-01c / Q8-B D6: the pairing choice must match the measured overlap
    rr = (f["wood_rebuild"] or {}).get("rr_profiles") if f["wood_rebuild"] is not None else None
    if rr is not None:
        if "overlap_profiles" not in rb:
            _lsc_refuse(f"{where}.wood_rebuild.rr_profiles: answered before the old and new lumber inventories are complete")
        if not rb["overlap_profiles"]:
            _lsc_refuse(f"{where}.wood_rebuild.rr_profiles: not applicable (no profile is both removed and installed on this curb) "
                        f"-> must be null")
        bad = [x for x in rr if x not in rb["overlap_profiles"]]
        if bad:
            _lsc_refuse(f"{where}.wood_rebuild.rr_profiles: {bad} have no measured like-for-like overlap on this curb "
                        f"(overlap: {rb['overlap_profiles']})")
    if f["below_target_acknowledged"] is not None and q.get("post_in") is not None and not q["post_below_target"]:
        _lsc_refuse(f"{where}: a below-target acknowledgment applies only while the resulting clearance is below the "
                    f"curb's required minimum ({_lsc_num(float(lsc_curb_minimum(f)['required']))} in)")


def _lsc_fr(x):
    """The exact rational of a finite double's shortest decimal text (decimal-safe thresholds, no binary drift)."""
    return _LscFr(repr(float(x)))


def _lsc_wood_static(w, where):
    """FRAME MB-01c / Q8-B D6: the exact roster of a rebuild takeoff (every answer may still be null = unanswered)."""
    if not isinstance(w, Mapping):
        _lsc_refuse(f"{where}: {w!r} is not a rebuild-takeoff record or null")
    have = set(w.keys())
    if have != set(_LSC_WOOD_KEYS):
        _lsc_refuse(f"{where}: keys {sorted(map(str, have))} != exactly {sorted(_LSC_WOOD_KEYS)}")
    _lsc_enum(w["base_stock"], tuple(LOW_SLOPE_FRAME_STOCK), f"{where}.base_stock")
    d = w["support_to_finished_in"]
    if d is not None and not _lsc_is_num(d):
        _lsc_refuse(f"{where}.support_to_finished_in: {d!r} is not a finite number or null")
    _lsc_pos(w["base_lf"], f"{where}.base_lf")
    _lsc_enum(w["finish_family"], tuple(LOW_SLOPE_FINISH_FAMILIES), f"{where}.finish_family")
    _lsc_pos(w["finish_lf"], f"{where}.finish_lf")
    rm = w["removed_lf_by_profile"]
    if rm is not None:
        if not isinstance(rm, Mapping) or not rm:
            _lsc_refuse(f"{where}.removed_lf_by_profile: {rm!r} is not a non-empty record of profile -> measured LF, or null")
        for k, v in rm.items():
            if type(k) is not str or k not in LOW_SLOPE_WOOD_PROFILES:
                _lsc_refuse(f"{where}.removed_lf_by_profile: {k!r} is not one of {list(_LSC_WOOD_ORDER)}")
            _lsc_pos(v, f"{where}.removed_lf_by_profile.{k}", nullable=False)
    rr = w["rr_profiles"]
    if rr is not None:
        if not isinstance(rr, list):
            _lsc_refuse(f"{where}.rr_profiles: {rr!r} is not a list of profiles or null")
        for x in rr:
            if type(x) is not str or x not in LOW_SLOPE_WOOD_PROFILES:
                _lsc_refuse(f"{where}.rr_profiles: {x!r} is not one of {list(_LSC_WOOD_ORDER)}")
        if len(set(rr)) != len(rr):
            _lsc_refuse(f"{where}.rr_profiles: {rr} names a profile twice")
        if rr != sorted(rr, key=_LSC_WOOD_ORDER.index):
            _lsc_refuse(f"{where}.rr_profiles: {rr} is not in the profile order {list(_LSC_WOOD_ORDER)}")
    _lsc_bool(w["suitable"], f"{where}.suitable", nullable=True)
    _lsc_str(w["suitable_basis"], f"{where}.suitable_basis", nullable=True, maxlen=600)
    _lsc_pair(w, "suitable", "suitable_basis", where)


def _lsc_wood_qty(profile, lf):
    """(unit, exact raw quantity) of `lf` exact LF of a shared curb lumber profile: LF for 1x2 / 2x2, nominal BF otherwise."""
    t, w, unit = LOW_SLOPE_WOOD_PROFILES[profile]
    return unit, (lf if unit == "LF" else _LscFr(t) * _LscFr(w) * lf / 12)


def _lsc_courses(need):
    """D5 thick-first, exact: (n, thick, thin) for a positive exact deficit (n = ceil(need / 0.75), thick = n // 2, thin = n % 2)."""
    n = -((-need) // _LSC_THIN_IN)
    return int(n), int(n // 2), int(n % 2)


def _lsc_rebuild_plan(w, target):
    """FRAME MB-01c / Q8-B D6: the deterministic physical takeoff of a site-built wooden curb rebuild (exact rationals; every value
    present only when its inputs are answered). Returns (plan dict of floats / strings, exact post or None)."""
    out = {}
    bs, d = w["base_stock"], w["support_to_finished_in"]
    base_h = _LscFr(LOW_SLOPE_FRAME_STOCK[bs]) if bs is not None else None
    if bs is not None:
        out.update(base_stock=bs, base_height_in=float(base_h))
    if d is not None:
        out["support_to_finished_in"] = float(d)
    if bs is None and d is not None:
        # FRAME MB-01c / Q8-B R10-C2 (D6 §2): a SUGGESTION only, while the stock is unanswered — the largest standard on-edge stock not
        # taller than the frame height needed from the supporting surface (required minimum + d, exact). None when no standard stock
        # fits or the geometry is inconsistent. Never selected, confirmed, bound or billed; the estimator's chosen stock decides.
        adv_total = target + _lsc_fr(d)
        fit = [s for s in LOW_SLOPE_FRAME_STOCK if _LscFr(LOW_SLOPE_FRAME_STOCK[s]) <= adv_total] if adv_total > 0 else []
        if fit:
            out.update(advisory_stock=max(fit, key=lambda s: _LscFr(LOW_SLOPE_FRAME_STOCK[s])), advisory_total_in=float(adv_total))
    if bs is None or d is None:
        return out, None
    need_total = target + _lsc_fr(d)          # the frame height needed from the supporting surface to the required exposed height
    out["required_total_in"] = float(need_total)
    if need_total <= 0:
        out["geometry_inconsistent"] = True
        return out, None
    short = need_total - base_h
    n, thick, thin = _lsc_courses(short) if short > 0 else (0, 0, 0)
    total = base_h + _LSC_THICK_IN * thick + _LSC_THIN_IN * thin
    post = total - _lsc_fr(d)
    out.update(finish_required=short > 0, finish_shortfall_in=float(max(_LscFr(0), short)), finish_courses=n,
               thick_courses=thick, thin_courses=thin, total_height_in=float(total), exposed_post_in=float(post))
    new = {}                                   # profile -> [(role, exact LF)], frame first (the stable allocation order)
    complete = w["base_lf"] is not None
    if w["base_lf"] is not None:
        new.setdefault(bs, []).append(("FRAME", _lsc_fr(w["base_lf"])))
    if short > 0:
        fam = w["finish_family"]
        if fam is None or w["finish_lf"] is None:
            complete = False
        else:
            thick_p, thin_p = LOW_SLOPE_FINISH_FAMILIES[fam]
            out["finish_profiles"] = {"thick": thick_p, "thin": thin_p}
            for prof, c in ((thick_p, thick), (thin_p, thin)):
                if c:
                    new.setdefault(prof, []).append(("FINISH", _lsc_fr(w["finish_lf"]) * c))
    out["inventory_new"] = [{"profile": prof, "role": role, "raw_lf": float(lf)}
                            for prof in _LSC_WOOD_ORDER for role, lf in new.get(prof, ())]
    rm = w["removed_lf_by_profile"]
    old = {k: _lsc_fr(v) for k, v in rm.items()} if rm is not None else None
    if old is not None:
        out["inventory_old"] = {prof: float(old[prof]) for prof in _LSC_WOOD_ORDER if prof in old}
    if not complete or old is None:
        return out, post
    overlap = [prof for prof in _LSC_WOOD_ORDER if prof in old and prof in new]
    out["overlap_profiles"] = overlap
    rr = w["rr_profiles"]
    if overlap and rr is None:
        return out, post                       # the like-for-like choice is unresolved: no allocation yet
    rr = set(rr or ())
    alloc, cons = [], []
    for prof in _LSC_WOOD_ORDER:
        if prof not in old and prof not in new:
            continue
        o = old.get(prof, _LscFr(0))
        roles = new.get(prof, [])
        nn = sum((lf for _r, lf in roles), _LscFr(0))
        paired = min(o, nn) if prof in rr else _LscFr(0)
        left = paired
        rows = []
        for role, lf in roles:
            rp = min(left, lf)
            left -= rp
            if rp > 0:
                rows.append((role, "R_AND_R", rp))
            if lf - rp > 0:
                rows.append((role, "INSTALL", lf - rp))
        if o - paired > 0:
            rows.append(("REMOVE", "REMOVE", o - paired))
        for role, action, lf in rows:
            unit, raw = _lsc_wood_qty(prof, lf)
            alloc.append({"role": role, "profile": prof, "action": action, "raw_lf": float(lf), "unit": unit,
                          "raw_qty": float(raw), "quantity": round(float(raw), 2),
                          "part": {"FRAME": "WOOD_FRAME_", "FINISH": "WOOD_FINISH_", "REMOVE": "WOOD_REMOVE_"}[role] + prof})
        cons.append({"profile": prof, "old_lf": float(o), "new_lf": float(nn), "paired_lf": float(paired),
                     "removed_only_lf": float(o - paired), "installed_only_lf": float(nn - paired)})
    out["allocation"] = alloc
    out["conservation"] = cons
    return out, post


def lsc_curb_oracle(f):
    """THE independent physical oracle of one curb (raw values, rounded only at the released line). Every value is present only when
    its inputs are confirmed: perimeter_lf, pre_in, need_in, gain_in, courses, raise_in, post_in, installed_lf, raw_bf, released_qty,
    released_unit, base_SF / cap_SF (raw) and base_SQ / cap_SQ (round(SF / 100, 4)), cant_lf."""
    out = {}
    if f["length_in"] is not None and f["width_in"] is not None:
        out["perimeter_lf"] = float(2 * (_lsc_fr(f["length_in"]) + _lsc_fr(f["width_in"])) / 12)
    op = f["curb_operation"]
    pre = None
    if f["existing_clearance_in"] is not None and f["net_buildup_in"] is not None:
        pre = _lsc_fr(f["existing_clearance_in"]) - _lsc_fr(f["net_buildup_in"])
        out["pre_in"] = float(pre)
    mn = lsc_curb_minimum(f)                   # FRAME MB-01c / Q8-B D4: occupant default or the higher per-curb minimum
    target = mn["required"]
    out.update(required_min_in=float(target), default_min_in=float(mn["default"]), min_source=mn["source"],
               min_provisional=mn["provisional"])
    post = None
    if op == "RETAIN" and pre is not None:
        post = pre
    elif op == "R_AND_R" and isinstance(f.get("wood_rebuild"), Mapping):
        # FRAME MB-01c / Q8-B D6: a replaced curb's height is its rebuild plan's ACTUAL exposed height (the prior planned height,
        # replacement_clearance_in, is a legacy answer and never the authority for a rebuild)
        out["rebuild"], post = _lsc_rebuild_plan(f["wood_rebuild"], target)
    elif op == "RAISE_EXTEND" and pre is not None and pre > 0 and pre < target and f["nailer_profile"] in LOW_SLOPE_FINISH_FAMILIES:
        # FRAME MB-01c / Q8-B D5: the mixed family — thick-first, at most one thin course; per-profile quantities, never one aggregate
        thick_p, thin_p = LOW_SLOPE_FINISH_FAMILIES[f["nailer_profile"]]
        need = target - pre
        n, thick, thin = _lsc_courses(need)
        gain = _LSC_THICK_IN * thick + _LSC_THIN_IN * thin
        out.update(need_in=float(need), courses=n, thick_courses=thick, thin_courses=thin, raise_in=float(gain),
                   nailer_family=f["nailer_profile"])
        post = pre + gain
        if f["nailer_affected_lf"] is not None:
            plan = []
            for prof, c, g in ((thick_p, thick, _LSC_THICK_IN), (thin_p, thin, _LSC_THIN_IN)):
                if not c:
                    continue
                inst = _lsc_fr(f["nailer_affected_lf"]) * c
                t, w, _g, unit = LOW_SLOPE_NAILER_PROFILES[prof]
                raw = (_LscFr(t) * _LscFr(w) * inst / 12) if unit == "BF" else None   # nominal t × w × LF / 12, per profile
                plan.append({"profile": prof, "courses": c, "gain_in": float(g), "installed_lf": float(inst), "released_unit": unit,
                             "raw_bf": float(raw) if raw is not None else None,
                             "released_qty": round(float(raw if raw is not None else inst), 2)})
            out["nailer_plan"] = plan
    elif op == "RAISE_EXTEND" and pre is not None and pre > 0 and pre < target and f["nailer_profile"] is not None:
        t, w, g, unit = LOW_SLOPE_NAILER_PROFILES[f["nailer_profile"]]
        gain = _LscFr(g)
        need = target - pre
        courses = -((-need) // gain)               # ceil, exact: a threshold of exactly 0.75 / 1.5 is ONE course, never two
        out.update(need_in=float(need), gain_in=float(gain), courses=int(courses), raise_in=float(courses * gain))
        post = pre + courses * gain
        if f["nailer_affected_lf"] is not None:
            inst = _lsc_fr(f["nailer_affected_lf"]) * courses
            out["installed_lf"] = float(inst)
            out["released_unit"] = unit
            if unit == "BF":
                raw = _LscFr(t) * _LscFr(w) * inst / 12
                out["raw_bf"] = float(raw)
                out["released_qty"] = round(float(raw), 2)
            else:
                out["released_qty"] = round(float(inst), 2)
    if post is not None:
        out["post_in"] = float(post)
        out["post_below_target"] = post < target
        out["shortfall_in"] = float(max(_LscFr(0), target - post))
    if post is not None and f["flashing_disturbed"] is True and f["affected_flashing_lf"] is not None:
        lf = _lsc_fr(f["affected_flashing_lf"])
        for ply, lap in (("base", f["base_roof_lap_in"]), ("cap", f["cap_roof_lap_in"])):
            if lap is not None:
                sf = lf * (post + _lsc_fr(lap)) / 12
                out[f"{ply}_SF"] = float(sf)
                out[f"{ply}_SQ"] = round(float(sf / 100), 4)
    if f["cant"] in ("R_AND_R", "INSTALL") and f["cant_lf"] is not None:
        out["cant_lf"] = round(float(f["cant_lf"]), 2)
    return out


def _lsc_curb_bases(f, q):
    """The engine-built basis strings a curb answer is confirmed for (page 2 copies them only on the estimator's answer)."""
    tg = _lsc_num(q["required_min_in"])          # FRAME MB-01c / Q8-B D4: the effective minimum the answer is confirmed for
    nb = (f"PROFILE={f['nailer_profile']}|LF={_lsc_num(f['nailer_affected_lf'])}|PRE={_lsc_num(q['pre_in'])}|TARGET={tg}"
          if f["nailer_profile"] is not None and f["nailer_affected_lf"] is not None and q.get("pre_in") is not None else None)
    if nb is not None and q.get("nailer_plan"):     # FRAME MB-01c / Q8-B D5: a mixed family binds its complete per-profile plan
        nb += "|PLAN=" + "+".join(f"{x['profile']}x{x['courses']}" for x in q["nailer_plan"])
    bt = (f"POST={_lsc_num(q['post_in'])}|TARGET={tg}"
          if q.get("post_in") is not None and q["post_below_target"] else None)
    out = {"nailer_suitable_basis": nb, "below_target_basis": bt}
    if f["curb_operation"] == "R_AND_R":            # FRAME MB-01c / Q8-B D6: the rebuild plan basis (only for a replaced curb)
        out["rebuild_basis"] = _lsc_rebuild_basis(f, q)
    return out


def _lsc_rebuild_basis(f, q):
    """FRAME MB-01c / Q8-B D6: the basis a rebuild plan is confirmed for — every physical fact, the occupant, the required minimum,
    the support, both measured inventories, the like-for-like choice and the resulting allocation; None until the plan is complete."""
    rb = q.get("rebuild") or {}
    w = f["wood_rebuild"]
    if not isinstance(w, Mapping) or "allocation" not in rb:
        return None
    num = lambda x: _lsc_num(float(x))
    old = ",".join(f"{k}:{num(v)}" for k, v in rb["inventory_old"].items())
    new = ",".join(f"{x['role']}:{x['profile']}:{num(x['raw_lf'])}" for x in rb["inventory_new"])
    alloc = ",".join(f"{x['part']}:{x['action']}:{num(x['raw_lf'])}" for x in rb["allocation"])
    return (f"REBUILD|OCC={f['occupant_kind']}|REQ={_lsc_num(q['required_min_in'])}|D={num(w['support_to_finished_in'])}"
            f"|BASE={w['base_stock']}|FIN={w['finish_family'] or '-'}|OLD={old}|NEW={new}|RR={'+'.join(w['rr_profiles'] or ()) or '-'}"
            f"|PLAN={alloc}|POST={num(rb['exposed_post_in'])}")


def _lsc_host_line(geom, present, lid):
    """{line_id, edge_type, LF, face_id} of `lid` as a line of a present host facet, or None."""
    for r in present:
        fid = r["host_face_id"]
        if fid not in geom.roof_faces:
            continue
        for l2, e in zip(geom.faces[fid].line_ids, geom.engine_facet(fid).edges):
            if str(l2) == str(lid):
                return {"line_id": str(lid), "edge_type": str(e[2]).upper(), "LF": float(e[3]), "face_id": fid}
    return None


def _lsc_is_wall_line(sysid, hl):
    """E-1: the covering's OWN answer whether a line type is a wall of it — its existing wall_assembly_scope operation asked once
    with one unanswered ORDINARY unit (None = not a wall). Core holds no wall vocabulary."""
    if not sysid or not declares_operation(sysid, WALL_ASSEMBLY_OPERATION):
        return False
    res = require_operation(sysid, WALL_ASSEMBLY_OPERATION)([{
        "run_id": hl["line_id"], "label": f"scupper host line {hl['line_id']}", "edge_type": hl["edge_type"],
        "run_LF": max(float(hl["LF"]), 0.01), "designation": "ORDINARY", "termination": None, "cant": None,
        "cant_existing": None, "cant_confirmed": None, "parapet": None}])
    return isinstance(res, list) and len(res) == 1 and res[0] is not None


def _lsc_lines_text(lines):
    return ";".join(f"{c}={_lsc_num(float(q))}{u}" for c, _i, q, u in sorted(
        (str(l[0]), str(l[1]), float(l[2]), str(l[3])) for l in lines))


def _lsc_scupper_cover(f, ctx, hl, present, sysid, wall_echo, edge_echo, patch_info, replaced):
    """DIR-Q8B-A01 — the scupper flange's covering, judged ONLY against the actual released scope. Returns None when it cannot be
    judged yet (an earlier answer is missing), ("WAIT", code, words) while the covering scope itself is not released, ("NOT", why,
    basis) when the released scope does not cover the flange (wrong method, missing mastic / stripping ply, insufficient extent,
    a Method 2 flange with no strip), or ("OK", basis). The basis names the actual line identity, quantity and provenance."""
    if f["flashing_disturbed"] is not True or ctx not in ("REPAIR", "REPLACED") or hl is None:
        return None
    pm_, L, W = f["proposed_method"], f["flange_contact_length_in"], f["flange_contact_width_in"]
    if pm_ is None or L is None or W is None:
        return None
    tail = f"|M={pm_}|L={_lsc_num(L)}|W={_lsc_num(W)}"
    if ctx == "REPAIR":
        parts, fits = [], False
        for r in present:
            if r["host_face_id"] in replaced:
                continue                      # a replaced host carries no patch; its membrane is the facet replacement
            info = patch_info.get((r["source"], r["marker_id"]))
            if not info or not info["lines"]:
                return ("WAIT", "SCUPPER_REPAIR_PATCH_NOT_RELEASED", r["marker_id"])
            parts.append(f"{r['marker_id']}@{info['provenance']}:{_lsc_lines_text(info['lines'])}")
            bw, bh = info["box_in"]
            if max(L, W) <= max(bw, bh) + 1e-9 and min(L, W) <= min(bw, bh) + 1e-9:
                fits = True
        basis = "REPAIR|PATCH:" + ",".join(sorted(parts)) + tail
        if pm_ == "METHOD_2":
            return ("NOT", "a Method 2 flange needs a stripping ply and mastic, and a repair patch scopes neither", basis)
        if not fits:
            return ("NOT", "the affected flange is larger than the marker's repair cut-back footprint", basis)
        return ("OK", basis)
    if f["host_type"] == "THROUGH_WALL":
        e = next((x for x in wall_echo if str(x.get("line_id")) == hl["line_id"]), None)
        if e is None:
            return ("WAIT", "SCUPPER_HOST_NOT_WALL_RUN", "")
        if e.get("status") != "BILLED":
            return ("WAIT", "SCUPPER_WALL_RUN_NOT_RELEASED", str(e.get("status")))
        des = str((e.get("answers") or {}).get("designation") or "ORDINARY")
        run_lf = float(e.get("run_LF") or 0.0)
        basis = (f"REPLACED|WALL:{hl['line_id']}:{des}:{_lsc_num(run_lf)}|LINES:{_lsc_lines_text(e.get('lines') or ())}" + tail)
        if pm_ == "METHOD_2":
            return ("NOT", "a Method 2 flange needs a stripping ply and mastic, and the wall run scopes no stripping ply", basis)
        if L > run_lf * 12 + 1e-9:
            return ("NOT", f"the affected flange ({_lsc_num(L)} in) is longer than the released wall run", basis)
        if des == "ORDINARY" and W > 12 + 1e-9:
            return ("NOT", f"the affected flange ({_lsc_num(W)} in) is wider than the ordinary wall's 12 in leg", basis)
        return ("OK", basis)
    e = next((x for x in edge_echo if str(x.get("run_id")) == hl["line_id"]), None)
    if e is None:
        return ("WAIT", "SCUPPER_EDGE_RUN_UNANSWERED", "")
    if e.get("status") != "BILLED":
        return ("WAIT", "SCUPPER_EDGE_RUN_NOT_RELEASED", str(e.get("status")))
    fx = e.get("facts") or {}
    if fx.get("method") != pm_:
        return ("WAIT", "SCUPPER_METHOD_CONFLICTS_WITH_EDGE_RUN", str(fx.get("method")))
    lines = list(e.get("lines") or ())
    run_lf = float(e.get("run_LF") or 0.0)
    strip = fx.get("strip_width_in")
    basis = (f"REPLACED|EDGE:{hl['line_id']}:{fx.get('method')}:{_lsc_num(strip) if strip is not None else '-'}:"
             f"{_lsc_num(run_lf)}|LINES:{_lsc_lines_text(lines)}" + tail)
    if not any(str(l[0]) == "ROOFING_MASTIC" for l in lines):
        return ("NOT", "the released edge run carries no mastic line", basis)
    if pm_ == "METHOD_2":
        owned = set(_lsc_package_owned(str(e.get("system_id") or sysid)))
        if strip is None or not any(str(l[0]) in owned and str(l[3]) == "SQ" for l in lines):
            return ("NOT", "the released Method 2 edge run carries no stripping ply line", basis)
        if W > float(strip) + 1e-9:
            return ("NOT", f"the affected flange ({_lsc_num(W)} in) is wider than the {_lsc_num(strip)} in stripping ply", basis)
    if L > run_lf * 12 + 1e-9:
        return ("NOT", f"the affected flange ({_lsc_num(L)} in) is longer than the released edge run", basis)
    return ("OK", basis)


def _lsc_scupper_decide(f, ctx, hl, hl_problem, cover):
    """(H, P, bill) — triples (code, part, extra). bill: [(part, operation, spec)]."""
    H, P = [], []
    dist, op = f["flashing_disturbed"], f["operation"]
    if dist is True and f["existing_method"] == "UNKNOWN":
        H.append(("SCUPPER_EXISTING_METHOD_UNVERIFIED", "FLANGE", {}))
    if cover is not None and cover[0] == "NOT":
        H.append(("SCUPPER_FLASHING_BEYOND_SCOPED_WORK", "FLANGE", {"why": cover[1]}))
    elif cover is not None and cover[0] == "OK" and f["coverage_confirmed"] is False and f["coverage_basis"] == cover[1]:
        H.append(("SCUPPER_FLASHING_BEYOND_SCOPED_WORK", "FLANGE",
                  {"why": "the estimator confirmed the already-scoped work does not cover the affected flange"}))
    if f["host_type"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "HOST_TYPE", {}))
    if f["host_line_id"] is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "HOST_LINE", {}))
    elif hl_problem:
        P.append((hl_problem[0], "HOST_LINE", {"why": hl_problem[1]}))
    if op is None:
        P.append(("LOW_SLOPE_OPERATION_PENDING", "SCUPPER", {}))
    if ctx == "MIXED":
        P.append(("LOW_SLOPE_HOST_SCOPE_MIXED", None, {}))
    if dist is None:
        P.append(("SCUPPER_FLASHING_UNANSWERED", None, {}))
    if ctx == "REPLACED" and dist is False:
        P.append(("SCUPPER_FLASHING_CONTEXT_CONFLICT", None, {}))
    if ctx == "NONE" and dist is True:
        P.append(("SCUPPER_MEMBRANE_WORK_NOT_SCOPED", None, {}))
    if dist is True:
        if f["existing_method"] is None:
            P.append(("LOW_SLOPE_OPERATION_PENDING", "EXISTING_METHOD", {}))
        if f["proposed_method"] is None:
            P.append(("LOW_SLOPE_OPERATION_PENDING", "METHOD", {}))
        if f["flange_contact_length_in"] is None or f["flange_contact_width_in"] is None:
            P.append(("LOW_SLOPE_OPERATION_PENDING", "FLANGE", {}))
        if cover is not None and cover[0] == "WAIT":
            P.append((cover[1], None, {"why": cover[2]}))
        if cover is not None and cover[0] == "OK":
            if f["coverage_confirmed"] is None:
                P.append(("SCUPPER_COVERAGE_UNCONFIRMED", None, {}))
            elif f["coverage_basis"] != cover[1]:
                P.append(("SCUPPER_COVERAGE_STALE", None, {}))
        if op in ("RETAIN", "D_AND_R"):
            rb = f"{ctx}|OP={op}|M={f['proposed_method']}"
            if f["reuse_suitable"] is None:
                P.append(("SCUPPER_REUSE_UNCONFIRMED", None, {}))
            elif f["reuse_basis"] != rb:
                P.append(("SCUPPER_REUSE_STALE", None, {}))
            elif f["reuse_suitable"] is False:
                P.append(("SCUPPER_REUSE_NOT_SUITABLE", None, {}))
    if dist is False and op in _LSC_MOVED:
        hb = f"{ctx}|OP={op}"
        if f["hardware_only_suitable"] is None:
            P.append(("SCUPPER_HARDWARE_ONLY_UNCONFIRMED", None, {}))
        elif f["hardware_only_basis"] != hb:
            P.append(("SCUPPER_HARDWARE_ONLY_STALE", None, {}))
        elif f["hardware_only_suitable"] is False:
            P.append(("SCUPPER_HARDWARE_ONLY_NOT_SUITABLE", None, {}))
    bill = [(f["host_type"], op, {"quantity": 1})] if op in _LSC_MOVED and f["host_type"] is not None else []
    return H, P, bill


def _lsc_curb_decide(f, ctx, q, typed_sky):
    H, P = [], []
    op, dist, occ, occ_op = f["curb_operation"], f["flashing_disturbed"], f["occupant_kind"], f["occupant_operation"]
    if f["condition"] == "UNKNOWN":
        H.append(("CURB_CONDITION_UNVERIFIED", "CONDITION", {}))
    if dist is True and f["termination_work"] == "SEPARATE_REQUIRED":
        H.append(("CURB_TERMINATION_SCOPE_UNRESOLVED", "TERMINATION", {}))
    if occ not in (None, "NONE", "SKYLIGHT") and occ_op in _LSC_MOVED:
        H.append(("OCCUPANT_OPERATION_UNRULED", "OCCUPANT", {}))
    if f["handling"] in ("REQUIRED", "UNKNOWN"):
        kinds = [w for k, w in (("handling_lift", "lift"), ("handling_crane", "crane"),
                                ("handling_disconnect_reset", "disconnect / reset")) if f[k] is True]
        H.append(("OCCUPANT_HANDLING_UNRULED", "HANDLING", {"why": ", ".join(kinds) or f["handling"].lower()}))
    pend = lambda part: P.append(("LOW_SLOPE_OPERATION_PENDING", part, {}))
    if f["length_in"] is None or f["width_in"] is None:
        pend("DIMENSIONS")
    if f["existing_clearance_in"] is None:
        pend("CLEARANCE")
    if f["net_buildup_in"] is None:
        pend("BUILDUP")
    if f["condition"] is None:
        pend("CONDITION")
    if op is None:
        pend("CURB")
    if op == "RAISE_EXTEND":
        if f["raise_method"] is None:
            pend("RAISE_METHOD")
        if f["nailer_profile"] is None:
            pend("NAILER_PROFILE")
        if f["nailer_affected_lf"] is None:
            pend("NAILER_LF")
    rb = q.get("rebuild") or {}                    # FRAME MB-01c / Q8-B D6: the rebuild takeoff (no generic curb item)
    if op == "R_AND_R":
        w = f["wood_rebuild"]
        if w is None:
            pend("REBUILD")
        else:
            for k, part in (("base_stock", "REBUILD_STOCK"), ("support_to_finished_in", "REBUILD_SUPPORT"),
                            ("base_lf", "REBUILD_FRAME_LF"), ("removed_lf_by_profile", "REBUILD_REMOVAL")):
                if w[k] is None:
                    pend(part)
            if rb.get("finish_required") is True:
                if w["finish_family"] is None:
                    pend("REBUILD_FINISH")
                if w["finish_lf"] is None:
                    pend("REBUILD_FINISH_LF")
            if rb.get("overlap_profiles") and w["rr_profiles"] is None:
                pend("REBUILD_PAIRING")
    if dist is None:
        pend("FLASHING")
    if dist is True:
        if f["affected_flashing_lf"] is None:
            pend("AFFECTED_LF")
        if f["base_roof_lap_in"] is None or f["cap_roof_lap_in"] is None:
            pend("LAPS")
        if f["termination_type"] is None or f["termination_work"] is None:
            pend("TERMINATION")
        if f["cant_existing"] is None or f["cant"] is None:
            pend("CANT")
        if f["cant"] in ("R_AND_R", "INSTALL") and f["cant_lf"] is None:
            pend("CANT_LF")
        if f["cant"] in ("RETAIN", "NOT_REQUIRED") and f["cant_confirmed"] is None:
            pend("CANT_CONFIRM")
    if occ is None:
        pend("OCCUPANT")
    elif occ != "NONE":
        if occ_op is None:
            pend("OCCUPANT_OPERATION")
        if f["handling"] is None:
            pend("HANDLING")
        elif f["handling"] == "REQUIRED" and not any(f[k] is True for k in ("handling_lift", "handling_crane",
                                                                              "handling_disconnect_reset")):
            pend("HANDLING_KIND")
    if ctx == "MIXED":
        P.append(("LOW_SLOPE_HOST_SCOPE_MIXED", None, {}))
    if (f["condition"] == "SOUND" and op == "R_AND_R") or (f["condition"] == "DETERIORATED" and op in ("RETAIN", "RAISE_EXTEND")):
        P.append(("CURB_CONDITION_OPERATION_CONFLICT", None, {}))
    pre = q.get("pre_in")
    if pre is not None and pre <= 0:
        P.append(("CURB_CLEARANCE_NOT_POSITIVE", None, {}))
    if op == "RAISE_EXTEND" and pre is not None and _lsc_fr(f["existing_clearance_in"]) - _lsc_fr(f["net_buildup_in"]) \
            >= lsc_curb_minimum(f)["required"]:
        P.append(("CURB_RAISE_TARGET_ALREADY_MET", None, {}))
    bases = _lsc_curb_bases(f, q)
    if op == "R_AND_R" and f["wood_rebuild"] is not None:          # FRAME MB-01c / Q8-B D6
        w = f["wood_rebuild"]
        if rb.get("geometry_inconsistent"):
            P.append(("CURB_REBUILD_GEOMETRY_INCONSISTENT", "REBUILD_SUPPORT", {}))
        if rb.get("finish_required") is False and (w["finish_family"] is not None or w["finish_lf"] is not None):
            P.append(("CURB_REBUILD_FINISH_NOT_REQUIRED", "REBUILD_FINISH", {}))
        per0 = q.get("perimeter_lf")
        if per0 is not None and any(w[k] is not None and w[k] > per0 + 1e-9 for k in ("base_lf", "finish_lf")):
            P.append(("CURB_REBUILD_LF_EXCEEDS_PERIMETER", None, {}))
        if bases.get("rebuild_basis") is not None:
            if w["suitable"] is None:
                P.append(("CURB_REBUILD_PLAN_UNCONFIRMED", "REBUILD_PLAN", {}))
            elif w["suitable_basis"] != bases["rebuild_basis"]:
                P.append(("CURB_REBUILD_PLAN_STALE", "REBUILD_PLAN", {}))
            elif w["suitable"] is False:
                P.append(("CURB_REBUILD_PLAN_NOT_SUITABLE", "REBUILD_PLAN", {}))
        if any(x["quantity"] <= 0 for x in rb.get("allocation") or ()):
            P.append(("CURB_QUANTITY_ROUNDS_TO_ZERO", None, {}))
    if op == "R_AND_R" and f["replacement_clearance_in"] is not None:   # FRAME MB-01c / Q8-B D6: a legacy planned height is decided
        rc = _lsc_fr(f["replacement_clearance_in"])
        tgt = lsc_curb_minimum(f)["required"]
        P.append(("CURB_REBUILD_PRIOR_PLAN_PRESENT", "REPLACEMENT_HEIGHT", {"why": (
            f"the prior planned {_lsc_num(f['replacement_clearance_in'])} in is HIGHER than the {_lsc_num(float(tgt))} in minimum: "
            f"set it as this curb's higher required minimum, or replace the prior plan" if rc > tgt else
            f"the prior planned {_lsc_num(f['replacement_clearance_in'])} in is not the rebuild's authority: replace the prior plan")}))
    if op == "RAISE_EXTEND" and any(x["released_qty"] <= 0 for x in q.get("nailer_plan") or ()):     # FRAME MB-01c / Q8-B D5
        P.append(("CURB_QUANTITY_ROUNDS_TO_ZERO", None, {}))
    if op == "RAISE_EXTEND" and "courses" in q and f["nailer_affected_lf"] is not None:
        if f["nailer_profile_suitable"] is None:
            P.append(("CURB_NAILER_SUITABILITY_UNCONFIRMED", "NAILER_PROFILE", {}))
        elif f["nailer_suitable_basis"] != bases["nailer_suitable_basis"]:
            P.append(("CURB_NAILER_SUITABILITY_STALE", "NAILER_PROFILE", {}))
        elif f["nailer_profile_suitable"] is False:
            P.append(("CURB_NAILER_NOT_SUITABLE", "NAILER_PROFILE", {}))
    per = q.get("perimeter_lf")
    if per is not None and f["nailer_affected_lf"] is not None and f["nailer_affected_lf"] > per + 1e-9:
        P.append(("CURB_NAILER_EXCEEDS_PERIMETER", None, {}))
    if q.get("post_in") is not None and q["post_below_target"] and op in ("RETAIN", "R_AND_R") and (pre is None or pre > 0):
        if f["below_target_acknowledged"] is None:
            P.append(("CURB_BELOW_TARGET_UNACKNOWLEDGED", None, {"why": _lsc_curb_min_words(lsc_curb_minimum(f))}))
        elif f["below_target_basis"] != bases["below_target_basis"]:
            P.append(("CURB_BELOW_TARGET_STALE", None, {}))
        elif f["below_target_acknowledged"] is False:
            P.append(("CURB_BELOW_TARGET_NOT_ACCEPTED", None, {}))
    if dist is False and (ctx == "REPLACED" or op in ("RAISE_EXTEND", "R_AND_R")):
        P.append(("CURB_FLASHING_CONTEXT_CONFLICT", None, {}))
    if ctx == "NONE" and dist is True:
        P.append(("CURB_MEMBRANE_WORK_NOT_SCOPED", None, {}))
    if per is not None and f["affected_flashing_lf"] is not None and f["affected_flashing_lf"] > per + 1e-9:
        P.append(("CURB_AFFECTED_EXCEEDS_PERIMETER", None, {}))
    if dist is True and f["termination_work"] == "OCCUPANT_UNIT" and not (occ == "SKYLIGHT" and occ_op in _LSC_MOVED):
        P.append(("CURB_TERMINATION_OCCUPANT_CONFLICT", "TERMINATION", {}))
    if f["cant"] == "RETAIN" and f["cant_confirmed"] is False:
        P.append(("CURB_CANT_RETAIN_NOT_SUITABLE", "CANT", {}))
    if f["cant"] == "NOT_REQUIRED" and f["cant_confirmed"] is False:
        P.append(("CURB_CANT_NOT_REQUIRED_UNCONFIRMED", "CANT", {}))
    if f["cant_lf"] is not None and f["affected_flashing_lf"] is not None and f["cant_lf"] > f["affected_flashing_lf"] + 1e-9:
        P.append(("CURB_CANT_EXCEEDS_AFFECTED", None, {}))
    if occ_op == "RETAIN" and (dist is True or op in ("RAISE_EXTEND", "R_AND_R")) and f["occupant_retained_acknowledged"] is not True:
        P.append(("CURB_OCCUPANT_RETAINED_UNACKNOWLEDGED", "OCCUPANT", {}))
    if occ == "SKYLIGHT" and typed_sky and not f["skylight_distinct_confirmed"]:
        P.append(("CURB_SKYLIGHT_TYPED_MARKER_PRESENT", "OCCUPANT", {"why": ", ".join(m for _s, m in typed_sky)}))
    bill = []
    if op == "R_AND_R":                            # FRAME MB-01c / Q8-B D6: the measured lumber, never a generic curb item
        for x in rb.get("allocation") or ():
            bill.append((x["part"], x["action"], {
                "quantity": x["quantity"], "profile": x["profile"], "role": x["role"], "action": x["action"],
                "raw_lf": x["raw_lf"], "raw_qty": x["raw_qty"], "base_stock": rb["base_stock"],
                "support_to_finished_in": rb["support_to_finished_in"], "total_height_in": rb["total_height_in"],
                "post_in": rb["exposed_post_in"]}))
    if op == "RAISE_EXTEND" and q.get("nailer_plan"):  # FRAME MB-01c / Q8-B D5: one typed line per nonzero profile of the family
        for x in q["nailer_plan"]:
            bill.append(("WOOD_NAILER_" + x["profile"], "INSTALL", {
                "quantity": x["released_qty"], "profile": x["profile"], "family": q["nailer_family"],
                "raw_lf": float(f["nailer_affected_lf"]), "courses": x["courses"], "gain_in": x["gain_in"],
                "installed_lf": x["installed_lf"], "raw_bf": x["raw_bf"], "post_in": q["post_in"]}))
    if op == "RAISE_EXTEND" and "released_qty" in q:
        bill.append(("WOOD_NAILER_" + f["nailer_profile"], "INSTALL", {
            "quantity": q["released_qty"], "profile": f["nailer_profile"], "raw_lf": float(f["nailer_affected_lf"]),
            "courses": q["courses"], "gain_in": q["gain_in"], "installed_lf": q["installed_lf"],
            "raw_bf": q.get("raw_bf"), "post_in": q["post_in"]}))
    if dist is True and "base_SQ" in q and "cap_SQ" in q:
        bill.append(("BASE_PLY", "R_AND_R", {"quantity": q["base_SQ"], "raw_SF": q["base_SF"], "post_in": q["post_in"],
                                              "affected_lf": float(f["affected_flashing_lf"]),
                                              "roof_lap_in": float(f["base_roof_lap_in"])}))
        bill.append(("CAP_PLY", "R_AND_R", {"quantity": q["cap_SQ"], "raw_SF": q["cap_SF"], "post_in": q["post_in"],
                                             "affected_lf": float(f["affected_flashing_lf"]),
                                             "roof_lap_in": float(f["cap_roof_lap_in"])}))
    if dist is True and f["cant"] in ("R_AND_R", "INSTALL") and "cant_lf" in q:
        bill.append(("CANT", f["cant"], {"quantity": q["cant_lf"]}))
    if occ == "SKYLIGHT" and occ_op in _LSC_MOVED:
        bill.append(("OCCUPANT_SKYLIGHT", occ_op, {"quantity": 1}))
    return H, P, bill


def _lsc_scupper_bases(f, ctx, cover):
    """The engine-built basis strings a scupper answer is confirmed for (page 2 copies them only on the estimator's answer)."""
    return {"coverage_basis": (cover[1] if cover is not None and cover[0] == "OK" else
                               cover[2] if cover is not None and cover[0] == "NOT" else None),
            "reuse_basis": (f"{ctx}|OP={f['operation']}|M={f['proposed_method']}"
                            if f["flashing_disturbed"] is True and f["operation"] in ("RETAIN", "D_AND_R") else None),
            "hardware_only_basis": (f"{ctx}|OP={f['operation']}"
                                    if f["flashing_disturbed"] is False and f["operation"] in _LSC_MOVED else None)}


def _lsc_b_stale_bases(rec, present, ctx, geom, sel, wall_echo, edge_echo, patch_info, replaced):
    """The bases of a STALE scupper / curb as it now stands (the same strings the decision would state). Read only: a host line
    that is not usable, or a facet whose package does not declare the operation, states no coverage basis."""
    f = rec["facts"]
    try:
        if rec["kind"] == "CURB":
            return _lsc_curb_bases(f, lsc_curb_oracle(f))
        cover = None
        systems = sorted({str(system_for_facet(r["host_face_id"], sel)) for r in present})
        if (len(systems) == 1 and declares_operation(systems[0], LOW_SLOPE_OPERATION) and f["host_line_id"] is not None
                and f["host_type"] is not None):
            hl = _lsc_host_line(geom, present, f["host_line_id"])
            if hl is not None and not ((f["host_type"] == "ROOF_EDGE" and hl["edge_type"] not in EDGE_ASSEMBLY_EDGE_TYPES)
                                       or (f["host_type"] == "THROUGH_WALL" and not _lsc_is_wall_line(systems[0], hl))):
                cover = _lsc_scupper_cover(f, ctx, hl, present, systems[0], wall_echo, edge_echo,
                                           patch_info() if ctx == "REPAIR" else {}, replaced)
        return _lsc_scupper_bases(f, ctx, cover)
    except LowSlopeComponentError:
        return {}


def _lsc_b_context(rec, by_key, geom, sel):
    """The B binding context (Stage A §6.2): the saved answers an object's decision reads, so any relevant change makes a confirmed
    object STALE. SCUPPER: its host line, that line's saved wall-run and edge-assembly rows, the host facets' saved application
    methods. CURB: the saved layer stacks touching a host facet, the host facets' application methods, the typed skylights on them."""
    present = [r for r in _lsc_object_rows(rec, by_key) if "missing" not in r]
    hf = sorted({r["host_face_id"] for r in present}, key=_lsc_u16)
    apps = _application_method_rows(sel)
    methods = [{"face_id": k, "row": _lsc_plain(v)} for k, v in sorted(apps.items(), key=lambda kv: _lsc_u16(kv[0]))
               if any(m in hf for m in str(k).split("+"))]
    if rec["kind"] == "SCUPPER":
        lid = rec["facts"]["host_line_id"]
        hl = _lsc_host_line(geom, present, lid) if lid is not None else None
        walls, edges = _wall_rows(sel), _edge_assembly_rows(sel)
        return {"host_line": ({"line_id": hl["line_id"], "edge_type": hl["edge_type"]} if hl else None),
                "wall_run": _lsc_plain(walls.get(lid)) if lid is not None else None,
                "edge_run": _lsc_plain(edges.get(lid)) if lid is not None else None, "methods": methods}
    stacks = [_lsc_plain(r) for r in (sel.get(LAYER_STACKS_KEY) or ()) if isinstance(r, Mapping)   # validated by its own step
              and any(str(x.get("face_id") if isinstance(x, Mapping) else x) in hf for x in (r.get("facets") or ()))]
    stacks.sort(key=lambda r: _lsc_u16(str(r.get("assignment_id"))))
    return {"layer_stacks": stacks, "methods": methods, "typed_skylights": [list(k) for k in _lsc_typed_skylights(by_key, hf)]}


def _lsc_plain(v):
    """A saved row as plain JSON-able values (tuples -> lists) for the canonical binding."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, Mapping):
        return {str(k): _lsc_plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_lsc_plain(x) for x in v]
    return str(v)


def _lsc_typed_skylights(by_key, host_facets):
    return sorted(((r["source"], r["marker_id"]) for r in by_key.values()
                   if "missing" not in r and r["host_face_id"] in host_facets
                   and str(r["kind_label"] or "").strip().upper() == "SKYLIGHT"),
                  key=lambda k: (_lsc_u16(k[0]), _lsc_u16(k[1])))


def _lsc_patch_info(geom, sel, components, patch_members, patch_clusters):
    """{(source, marker_id): {"lines": [(category, item, qty, unit)], "provenance": str, "box_in": (w, h)}} — the ACTUAL repair-patch
    lines each marker carries after R4a (its own component's patch lines, or its billed combined patch's lines on the lead) and its
    own cut-back footprint in inches. Read only; nothing is changed."""
    out = {}
    cache: Dict[str, Optional[str]] = {}
    billed = {}
    for c in patch_clusters or ():
        if c.get("billed"):
            for k in c.get("member_keys") or ():
                billed[(str(k[0]), str(k[1]))] = c
    for m in patch_members or ():
        key = (str(m["source"]), str(m["marker_id"]))
        sys_id = system_for_facet(str(m["host"]), sel)
        cat = _patch_category(sys_id, cache)
        if cat is None:
            continue
        app = dict(m["candidate"].params["appurtenance_geometry"])
        x0, y0, x1, y1 = _rect_box(appurtenance_cutback_rect(app, sys_id))
        box_in = (abs(x1 - x0) * 12.0, abs(y1 - y0) * 12.0)
        own = [(l.category_id, l.item, float(l.qty), l.unit) for l in components[int(m["comp"])].scope_lines
               if l.category_id == cat]
        if own:
            out[key] = {"lines": own, "provenance": "OWN", "box_in": box_in}
        elif key in billed:
            cl = billed[key]
            lead = sorted((mm for mm in patch_members if [str(mm["source"]), str(mm["marker_id"])] in
                           [[str(a), str(b)] for a, b in cl["member_keys"]]), key=_member_order_key)
            lines = [(l.category_id, l.item, float(l.qty), l.unit) for l in components[int(lead[0]["comp"])].scope_lines
                     if l.category_id == cat] if lead else []
            out[key] = {"lines": lines, "provenance": f"CLUSTER:{cl['cluster_id']}", "box_in": box_in}
        else:
            out[key] = {"lines": [], "provenance": "NONE", "box_in": box_in}
    return out


_LSC_REASONS.update({
    "LOW_SLOPE_KIND_NOT_RELEASED": "{o}: a {k} is recorded as identity only in this release; FRAME does not compute or bill this yet",
    "SCUPPER_HOST_LINE_NOT_ON_HOST": "{o}: the chosen roof line is not a line of the scupper's host facet; choose it again",
    "SCUPPER_HOST_LINE_TYPE_MISMATCH": "{o}: the chosen roof line is not a {why} line of this covering; choose the line the scupper "
                                       "discharges through or over, or correct the configuration",
    "SCUPPER_FLASHING_UNANSWERED": "{o}: say whether the scupper's flange flashing must be disturbed",
    "SCUPPER_FLASHING_CONTEXT_CONFLICT": "{o}: the facet's membrane is replaced, so the flange flashing is disturbed; correct the answer",
    "SCUPPER_MEMBRANE_WORK_NOT_SCOPED": "{o}: the flange flashing is disturbed but no repair or replacement on this claim scopes the "
                                        "membrane at it; answer repair on the marker, replace the facet, or change the answer",
    "SCUPPER_EXISTING_METHOD_UNVERIFIED": "{o}: the existing flange method is unknown and it affects how the flange is removed; held "
                                          "for verification",
    "SCUPPER_FLASHING_BEYOND_SCOPED_WORK": "{o}: the affected flange is not covered by the released scope ({why}); no added ply, "
                                           "patch, strip or mastic is ruled, so nothing is billed for this scupper",
    "SCUPPER_HOST_NOT_WALL_RUN": "{o}: the through-wall line is not a released wall run of a replaced facet; answer its wall run",
    "SCUPPER_WALL_RUN_NOT_RELEASED": "{o}: the wall run the scupper passes through is not released yet ({why}); finish that run",
    "SCUPPER_EDGE_RUN_UNANSWERED": "{o}: the roof-edge line has no edge-assembly answer; answer that edge run",
    "SCUPPER_EDGE_RUN_NOT_RELEASED": "{o}: the edge run at the scupper is not released yet ({why}); finish that run",
    "SCUPPER_METHOD_CONFLICTS_WITH_EDGE_RUN": "{o}: the proposed flange method differs from the edge run's released method ({why}); "
                                              "align them",
    "SCUPPER_REPAIR_PATCH_NOT_RELEASED": "{o}: marker {why} carries no released repair patch; finish the repair patch first",
    "SCUPPER_COVERAGE_UNCONFIRMED": "{o}: confirm that the released covering scope named in the basis covers the affected flange",
    "SCUPPER_COVERAGE_STALE": "{o}: confirm the flange coverage again (the released covering scope or the flange changed)",
    "SCUPPER_REUSE_UNCONFIRMED": "{o}: confirm the scupper is physically suitable to keep / reset while its flange flashing is replaced",
    "SCUPPER_REUSE_STALE": "{o}: confirm the scupper's reuse again (the work changed)",
    "SCUPPER_REUSE_NOT_SUITABLE": "{o}: the scupper is not suitable for reuse, so choose remove & replace",
    "SCUPPER_HARDWARE_ONLY_UNCONFIRMED": "{o}: confirm the hardware work can be done without disturbing the flange flashing",
    "SCUPPER_HARDWARE_ONLY_STALE": "{o}: confirm the hardware-only work again (the work changed)",
    "SCUPPER_HARDWARE_ONLY_NOT_SUITABLE": "{o}: the hardware work disturbs the flashing; say the flashing is disturbed instead",
    "CURB_CONDITION_UNVERIFIED": "{o}: the curb's condition is unknown; held for verification",
    "CURB_TERMINATION_SCOPE_UNRESOLVED": "{o}: separate work at the curb flashing's upper termination is required and is not ruled or "
                                         "scoped; FRAME does not compute or bill it, so nothing is billed for this curb",
    "OCCUPANT_OPERATION_UNRULED": "{o}: detaching or replacing a non-skylight occupant is not ruled; nothing is billed for this curb",
    "OCCUPANT_HANDLING_UNRULED": "{o}: occupant handling ({why}) is not ruled; FRAME does not compute or bill it",
    "CURB_CONDITION_OPERATION_CONFLICT": "{o}: the curb operation contradicts its condition (a sound curb is not replaced; a "
                                         "deteriorated curb is not kept or raised); correct one answer",
    "CURB_CLEARANCE_NOT_POSITIVE": "{o}: the clearance after the roof buildup is zero or negative; check the measurements",
    "CURB_RAISE_TARGET_ALREADY_MET": "{o}: the curb already reaches its required minimum after the buildup (stated in its facts); no "
                                     "raise is billed — choose retain",
    "CURB_NAILER_SUITABILITY_UNCONFIRMED": "{o}: confirm the selected wood-nailer profile is physically suitable for this curb",
    "CURB_NAILER_SUITABILITY_STALE": "{o}: confirm the wood-nailer profile again (profile, measured length or clearance changed)",
    "CURB_NAILER_NOT_SUITABLE": "{o}: the selected wood-nailer profile is not suitable; choose another profile",
    "CURB_NAILER_EXCEEDS_PERIMETER": "{o}: the measured nailer length is longer than the curb's outside perimeter; correct it",
    "CURB_BELOW_TARGET_UNACKNOWLEDGED": "{o}: the resulting clearance is below the curb's required minimum ({why}); acknowledge it as "
                                        "BELOW the requirement, or raise or replace the curb",
    "CURB_BELOW_TARGET_STALE": "{o}: acknowledge the below-minimum clearance again (the clearance or the required minimum changed)",
    "CURB_BELOW_TARGET_NOT_ACCEPTED": "{o}: the below-minimum clearance is not accepted; raise or replace the curb",
    "CURB_FLASHING_CONTEXT_CONFLICT": "{o}: the curb's flashing is disturbed by this work; correct the flashing answer",
    "CURB_MEMBRANE_WORK_NOT_SCOPED": "{o}: the curb flashing is disturbed but no repair or replacement on this claim scopes the "
                                     "membrane at it; answer repair on the marker, replace the facet, or change the answer",
    "CURB_AFFECTED_EXCEEDS_PERIMETER": "{o}: the affected flashing length is longer than the curb's outside perimeter; correct it",
    "CURB_TERMINATION_OCCUPANT_CONFLICT": "{o}: the termination is said to come with the occupant unit, but no skylight on the curb "
                                          "is reset or replaced; correct one answer",
    "CURB_CANT_RETAIN_NOT_SUITABLE": "{o}: the existing cant is not confirmed dry, sound, undamaged and suitable; choose remove & replace",
    "CURB_CANT_NOT_REQUIRED_UNCONFIRMED": "{o}: confirm that no cant strip is required at the curb",
    "CURB_CANT_EXCEEDS_AFFECTED": "{o}: the cant length is longer than the affected flashing length; correct it",
    "CURB_OCCUPANT_RETAINED_UNACKNOWLEDGED": "{o}: acknowledge that the occupant stays in place while the curb / its flashing is worked",
    "CURB_SKYLIGHT_TYPED_MARKER_PRESENT": "{o}: a typed skylight marker ({why}) sits on the curb's facet; confirm the curb's skylight is "
                                          "a distinct piece, or remove one",
    # FRAME MB-01c / Q8-B D5 / D6
    "CURB_QUANTITY_ROUNDS_TO_ZERO": "{o}: a measured lumber quantity rounds to zero at the released precision; check the measurements",
    "CURB_REBUILD_GEOMETRY_INCONSISTENT": "{o}: the supporting surface is so far above the finished roof that no frame height is "
                                          "needed; check the support offset (held, never approximated)",
    "CURB_REBUILD_FINISH_NOT_REQUIRED": "{o}: the frame alone reaches the required height, so no finishing course is used; clear the "
                                        "finishing answers",
    "CURB_REBUILD_LF_EXCEEDS_PERIMETER": "{o}: a measured frame or finishing length is longer than the curb's outside perimeter; "
                                         "correct it",
    "CURB_REBUILD_PLAN_UNCONFIRMED": "{o}: confirm the rebuild plan (a suitable existing site-built wooden curb; the removal, the "
                                     "frame stock on its support, the finishing courses and the remove-and-replace pairing)",
    "CURB_REBUILD_PLAN_STALE": "{o}: confirm the rebuild plan again (a measurement, the stock, the pairing, the occupant or the "
                               "required minimum changed)",
    "CURB_REBUILD_PLAN_NOT_SUITABLE": "{o}: the rebuild plan is not confirmed suitable; correct the takeoff (nothing is billed)",
    "CURB_REBUILD_PRIOR_PLAN_PRESENT": "{o}: {why}",
})


def _lsc_b_words(rec, plan, q, cover):
    f, kind = rec["facts"], rec["kind"]
    out = []
    if kind == "SCUPPER":
        if cover is not None and cover[0] == "OK" and plan["status"] in ("BILLED", "RETAINED"):
            out.append(f"Membrane at the scupper flange: already-scoped work verified against the released lines ({cover[1]}); "
                       f"affected flange {_lsc_num(f['flange_contact_length_in'])} in × {_lsc_num(f['flange_contact_width_in'])} in; "
                       f"existing {f['existing_method']}, proposed {f['proposed_method']}. Q8 adds no membrane line.")
        if f["flashing_disturbed"] is False and plan["status"] in ("BILLED", "RETAINED"):
            out.append("Flange flashing undisturbed (estimator-confirmed); no membrane work at the scupper.")
        return out
    if "perimeter_lf" in q:
        out.append(f"Curb {_lsc_num(f['length_in'])} × {_lsc_num(f['width_in'])} in, outside perimeter "
                   f"{_lsc_num(round(q['perimeter_lf'], 4))} LF.")
    if "required_min_in" in q:                    # FRAME MB-01c / Q8-B D4
        out.append(f"Required minimum curb height above the finished roof: "
                   f"{_lsc_curb_min_words(lsc_curb_minimum(f))} (a FRAME estimating requirement, not a code-compliance "
                   f"statement; the estimator sets any higher local or manufacturer requirement).")
    if "pre_in" in q:
        out.append(f"Measured clearance {_lsc_num(f['existing_clearance_in'])} in − net roof buildup {_lsc_num(f['net_buildup_in'])} "
                   f"in = {_lsc_num(q['pre_in'])} in before the curb work.")
    if "courses" in q and "gain_in" in q:          # (a single profile; a D5 mixed family is stated per profile below)
        out.append(f"Raise with {f['nailer_profile'].replace('X', '×')} wood nailers: {q['courses']} whole course(s) × "
                   f"{_lsc_num(q['gain_in'])} in = {_lsc_num(q['raise_in'])} in"
                   + (f"; measured {_lsc_num(f['nailer_affected_lf'])} LF × {q['courses']} = {_lsc_num(q['installed_lf'])} LF "
                      f"installed" if "installed_lf" in q else "")
                   + (f" = {_lsc_num(q['raw_bf'])} BF raw, {_lsc_num(q['released_qty'])} BF released"
                      if q.get("raw_bf") is not None else "") + ".")
    if q.get("nailer_plan") is not None or "nailer_family" in q:       # FRAME MB-01c / Q8-B D5: the mixed family, per profile
        fam = LOW_SLOPE_FINISH_FAMILIES[q["nailer_family"]]
        out.append(f"Raise with mixed wood nailers ({fam[0].replace('X', '×')} / {fam[1].replace('X', '×')}, thick courses first, at "
                   f"most one thin course): {q['thick_courses']} × 1.5 in + {q['thin_courses']} × 0.75 in = "
                   f"{_lsc_num(q['raise_in'])} in" + "".join(
                       f"; {x['profile'].replace('X', '×')}: measured {_lsc_num(f['nailer_affected_lf'])} LF × {x['courses']} = "
                       f"{_lsc_num(x['installed_lf'])} LF installed"
                       + (f" = {_lsc_num(x['raw_bf'])} BF raw, {_lsc_num(x['released_qty'])} BF released" if x["raw_bf"] is not None
                          else f", {_lsc_num(x['released_qty'])} LF released") for x in q.get("nailer_plan") or ()) + ".")
    if f["curb_operation"] == "R_AND_R" and f.get("replacement_clearance_in") is not None:      # FRAME MB-01c / Q8-B D6
        out.append(f"Prior planned curb height {_lsc_num(f['replacement_clearance_in'])} in (a legacy answer, shown for the "
                   f"estimator's decision; never the authority for the rebuild).")
    rb = q.get("rebuild") or {}
    if f["curb_operation"] == "R_AND_R":                               # FRAME MB-01c / Q8-B D6: the site-built rebuild, in words
        out.extend(_lsc_rebuild_words(rb))
    if "post_in" in q:
        _ack = (f["below_target_acknowledged"] is True and f["below_target_basis"] is not None
                and f["below_target_basis"] == _lsc_curb_bases(f, q)["below_target_basis"])
        out.append(("Actual exposed r" if f["curb_operation"] == "R_AND_R" else "R")
                   + f"esulting curb height {_lsc_num(q['post_in'])} in above the finished roof"
                   + (f" — BELOW the required {_lsc_num(q['required_min_in'])} in minimum by {_lsc_num(q['shortfall_in'])} in"
                      + (" (acknowledged by the estimator as below the requirement; not stated as meeting it)" if _ack else "")
                      if q["post_below_target"] else f" (meets the required {_lsc_num(q['required_min_in'])} in minimum)") + ".")
    if "base_SF" in q and "cap_SF" in q:
        out.append(f"Curb flashing plies at the full resulting height: base {_lsc_num(f['affected_flashing_lf'])} LF × "
                   f"({_lsc_num(q['post_in'])} + {_lsc_num(f['base_roof_lap_in'])} in lap) / 12 = {_lsc_num(q['base_SF'])} SF; "
                   f"cap {_lsc_num(f['affected_flashing_lf'])} LF × ({_lsc_num(q['post_in'])} + {_lsc_num(f['cap_roof_lap_in'])} in "
                   f"lap) / 12 = {_lsc_num(q['cap_SF'])} SF.")
    if f["termination_type"] is not None:
        out.append(f"Upper termination: {f['termination_type'].replace('_', ' ').lower()}, "
                   f"{(f['termination_work'] or 'unanswered').replace('_', ' ').lower()} (estimator-confirmed; no item assumed).")
    if f["occupant_kind"] is not None:
        out.append(f"Occupant: {f['occupant_kind'].replace('_', ' ').lower()}"
                   + (f" ({f['occupant_note'].strip()})" if f["occupant_note"].strip() else "")
                   + (f", {f['occupant_operation'].replace('_', ' ').lower()}" if f["occupant_operation"] else "") + ".")
    out.append("No automatic occupant replacement, lift, crane, disconnect / reset, separate fasteners or labor, or code minimum is "
               "computed.")
    return out


def _lsc_rebuild_words(rb):
    """FRAME MB-01c / Q8-B D6: a site-built wooden curb rebuild in words (calculation context; the lines carry the quantities)."""
    out = []
    if not rb:
        out.append("Site-built wooden curb rebuild: its measured takeoff is not answered yet (old lumber by profile, new on-edge "
                   "frame, finishing courses). No generic curb item exists; a manufactured, metal or other curb is not rebuilt by "
                   "FRAME.")
        return out
    if "base_stock" in rb:
        out.append(f"Rebuild of the existing site-built wooden curb: new {rb['base_stock'].replace('X', '×')} on-edge picture frame, "
                   f"{_lsc_num(rb['base_height_in'])} in high (standard dressed height; stock and support are estimator-confirmed, "
                   f"no structural sizing is computed).")
    if "required_total_in" in rb:
        out.append(f"Supporting surface {_lsc_num(rb['support_to_finished_in'])} in below the proposed finished roof: required frame "
                   f"height {_lsc_num(rb['required_total_in'])} in from the support.")
    if "total_height_in" in rb:
        if rb["finish_required"]:
            fp = rb.get("finish_profiles") or {}
            out.append(f"Flat finishing courses for the remaining {_lsc_num(rb['finish_shortfall_in'])} in (thick first, at most one "
                       f"thin): {rb['thick_courses']} × 1.5 in"
                       + (f" ({fp['thick'].replace('X', '×')})" if fp else "") + f" + {rb['thin_courses']} × 0.75 in"
                       + (f" ({fp['thin'].replace('X', '×')})" if fp else "") + ".")
        else:
            out.append("The frame alone reaches the required height; no finishing course.")
        out.append(f"Total constructed height {_lsc_num(rb['total_height_in'])} in from the support; actual exposed height "
                   f"{_lsc_num(rb['exposed_post_in'])} in above the finished roof (the flashing plies use the exposed height).")
    if "inventory_old" in rb:
        out.append("Existing lumber to remove (measured): " + ", ".join(
            f"{k.replace('X', '×')} {_lsc_num(v)} LF" for k, v in rb["inventory_old"].items()) + ".")
    if rb.get("inventory_new"):
        out.append("New lumber (measured): " + ", ".join(
            f"{x['profile'].replace('X', '×')} {x['role'].lower()} {_lsc_num(x['raw_lf'])} LF" for x in rb["inventory_new"]) + ".")
    for c in rb.get("conservation") or ():
        if c["paired_lf"] > 0:
            out.append(f"{c['profile'].replace('X', '×')}: {_lsc_num(c['paired_lf'])} LF like-for-like remove-and-replace (measured "
                       f"once), {_lsc_num(c['removed_only_lf'])} LF removed only, {_lsc_num(c['installed_only_lf'])} LF installed "
                       f"only (old {_lsc_num(c['old_lf'])} LF, new {_lsc_num(c['new_lf'])} LF).")
    if "allocation" in rb:
        out.append("No separate labor, fasteners, removal or installation is added for paired work; the lumber selectors, units, "
                   "inclusions and prices are not verified.")
    return out


def _low_slope_component_step(geom, confirmed_selection, components, patch_members, xml_text, wall_echo=(), edge_echo=(),
                              patch_clusters=()):
    """FRAME MB-01c / Q8-A r1 — decide every shared low-slope object, then apply the supersessions atomically.
    Returns (lines [(structure_id, ScopeLine)], holds [LowSlopeHold], echo tuple, attribution {component_index: frozenset},
    components). Phase 1 mutates nothing; phase 2 removes only the exactly-matched identity lines of BILLED / RETAINED objects."""
    sel = confirmed_selection or {}
    recs, inv = lsc_validate_shapes(sel)
    if not recs:
        return [], [], (), {}, components
    by_key = _lsc_check_inventory(geom, sel, recs, inv)
    from appurtenance_review import roof_fingerprint as _roof_fp      # THE fingerprint authority (read at call time)
    roof = _roof_fp(xml_text)
    excluded = excluded_facets(sel)
    replaced = {str(_as_mapping(it)["face_id"]) if isinstance(it, Mapping) else str(it)
                for it in (sel.get("replaced_facets", ()) or ())}
    pm = {(m["source"], m["marker_id"]): m for m in patch_members}
    _b_patch = []          # FRAME MB-01c / Q8-B r1: the actual R4a patch lines per marker, read once and only for a scupper
    plans = []
    structures = {}
    for rec in recs:
        structures[rec["object_id"]] = _lsc_geometry(geom, rec, by_key)
    # duplicates (P), across objects — pans by location, joints by run
    dup = {}
    pans = [r for r in recs if r["kind"] == "CUSTOM_PAN"]
    for i, a in enumerate(pans):
        for b in pans[i + 1:]:
            same = (a["junction_point_id"] is not None and a["junction_point_id"] == b["junction_point_id"]) or \
                ((a["junction_point_id"] is None) != (b["junction_point_id"] is None))
            if same and set(a["facets"]) & set(b["facets"]):
                ok = (a["facts"]["distinct_piece_confirmed"] and b["facts"]["distinct_piece_confirmed"]
                      and a["facts"]["piece_note"].strip() and b["facts"]["piece_note"].strip()
                      and a["facts"]["piece_note"].strip() != b["facts"]["piece_note"].strip())
                if not ok:
                    dup.setdefault(a["object_id"], "CUSTOM_PAN_DUPLICATE_LOCATION")
                    dup.setdefault(b["object_id"], "CUSTOM_PAN_DUPLICATE_LOCATION")
    joints = [r for r in recs if r["kind"] == "EXPANSION_JOINT"]
    for i, a in enumerate(joints):
        for b in joints[i + 1:]:
            if set(a["line_ids"]) & set(b["line_ids"]):
                dup.setdefault(a["object_id"], "EXPANSION_JOINT_DUPLICATE_RUN")
                dup.setdefault(b["object_id"], "EXPANSION_JOINT_DUPLICATE_RUN")
            elif (not a["line_ids"] or not b["line_ids"]) and set(a["facets"]) & set(b["facets"]):
                if not (a["facts"]["distinct_run_confirmed"] and b["facts"]["distinct_run_confirmed"]):
                    dup.setdefault(a["object_id"], "EXPANSION_JOINT_DUPLICATE_RUN")
                    dup.setdefault(b["object_id"], "EXPANSION_JOINT_DUPLICATE_RUN")
    for rec in sorted(recs, key=lambda r: _lsc_u16(r["object_id"])):
        oid, kind, f = rec["object_id"], rec["kind"], rec["facts"]
        rows_h = [by_key[(h["source"], h["marker_id"])] for h in rec["hosts"]]
        present = [r for r in rows_h if "missing" not in r]
        o_words = _lsc_object_words(rec, present)
        sid = structures[oid]
        now = _lsc_binding_value(rec, by_key, geom, sel, roof, excluded, replaced)
        now_text = lsc_canonical(now)
        b = rec["binding"]
        host_probs = []
        for r in rows_h:
            if "missing" in r:
                host_probs.append(("LOW_SLOPE_HOST_MISSING", r["marker_id"]))
            elif r["kind_label"] != "OTHER" or r["other_category"] is not None:
                host_probs.append(("LOW_SLOPE_HOST_NOT_OTHER", r["marker_id"]))
        plan = {"rec": rec, "present": present, "words": o_words, "structure_id": sid, "system_id": "", "status": None,
                "cls": None, "codes": [], "bill": [], "ctx": None, "superseded": [], "removals": [], "lines": [], "facts_words": [],
                "binding_now": now_text}
        plans.append(plan)
        if kind in ("DRAIN", "PITCH_POCKET") + _LSC_B_KINDS and present:      # FRAME MB-01c / Q8-B r1: + SCUPPER / CURB
            # the echo's context, for page 2's questions only (r1b §1.1, derived, never asked); the decision below derives it again
            # at its own step and nothing here reads this value
            plan["ctx"] = _lsc_ctx(present, replaced)
        if b and b != now_text:
            plan["status"], plan["cls"] = "STALE", "STALE"
            ch = ", ".join(_lsc_changed_sections(b, now))
            plan["codes"] = [("LOW_SLOPE_BINDING_STALE", None, {"changed": ch})] + \
                [(c, None, {"m": m}) for c, m in host_probs]
            if kind in _LSC_B_KINDS and present:
                # FRAME MB-01c / Q8-B r1: a STALE object still states the basis strings its questions are confirmed for (as a
                # drain's echo does), so page 2 can take the estimator's re-answer after an edit; nothing is decided or billed
                def _patch_once():
                    if not _b_patch:
                        _b_patch.append(_lsc_patch_info(geom, sel, components, patch_members, patch_clusters))
                    return _b_patch[0]
                st_oracle = {}
                if kind == "CURB":          # FRAME MB-01c / Q8-B D6: read only — the restated plan / overlap the re-answer is asked for
                    try:
                        st_oracle = lsc_curb_oracle(rec["facts"])
                    except LowSlopeComponentError:
                        st_oracle = {}
                plan["b"] = {"cover": None, "oracle": st_oracle,
                             "bases": _lsc_b_stale_bases(rec, present, plan["ctx"], geom, sel, wall_echo, edge_echo, _patch_once,
                                                         replaced)}
            continue
        never = (not rec["confirmed"]) and b == ""
        changed_back = (not rec["confirmed"]) and b != ""
        if host_probs:
            if never:
                plan["status"], plan["cls"] = "PENDING", "PENDING"
                plan["codes"] = [(c, None, {"m": m}) for c, m in host_probs] + [("LOW_SLOPE_UNCONFIRMED", None, {})]
                continue
            _lsc_refuse(f"object {oid}: bound to a marker that is missing or not a blank-category Other item while its binding is "
                        f"unchanged ({[m for _c, m in host_probs]}); a page-2 edit would have changed the binding, so the record "
                        f"is crafted")
        # R2 — the object's host set must be all rows of its one group (or one ungrouped host)
        if kind in _LSC_POINT_KINDS or rec["hosts"]:
            gs = {r["group"] for r in present}
            if "" in gs and len(rec["hosts"]) != 1:
                _lsc_refuse(f"object {oid}: an ungrouped marker is bound alone; hosts {[r['marker_id'] for r in present]}")
            if len(gs) != 1:
                _lsc_refuse(f"object {oid}: its hosts span {len(gs)} link groups; one object binds one physical group")
            g = next(iter(gs))
            if g:
                want = {(r["source"], r["marker_id"]) for r in by_key.values() if "missing" not in r and r["group"] == g}
                have = {(h["source"], h["marker_id"]) for h in rec["hosts"]}
                if want != have:
                    _lsc_refuse(f"object {oid}: its hosts {sorted(have)} are not every marker of group {g!r} {sorted(want)}")
        ctx = _lsc_ctx(present, replaced) if kind in ("DRAIN", "PITCH_POCKET") + _LSC_B_KINDS else None   # Q8-B r1: + B
        plan["ctx"] = ctx
        if kind == "DRAIN":
            r2 = _lsc_drain_context_r2(f, ctx)
            if r2:
                _lsc_refuse(f"object {oid}: " + "; ".join(r2))
        # U — package
        if kind in _LSC_POINT_KINDS:
            systems = sorted({str(system_for_facet(r["host_face_id"], sel)) for r in present})
            if len(systems) > 1:
                plan["system_id"] = "(mixed)"
                plan["status"], plan["cls"], plan["codes"] = "UNSUPPORTED", "UNSUPPORTED", [("LOW_SLOPE_MIXED_PACKAGES", None, {})]
                continue
            plan["system_id"] = systems[0]
            if not declares_operation(systems[0], LOW_SLOPE_OPERATION):
                plan["status"], plan["cls"] = "UNSUPPORTED", "UNSUPPORTED"
                plan["codes"] = [("LOW_SLOPE_PACKAGE_UNSUPPORTED", None, {"system": systems[0]})]
                continue
        else:
            decl = sorted({str(system_for_facet(x, sel)) for x in rec["facets"]
                           if declares_operation(str(system_for_facet(x, sel)), LOW_SLOPE_OPERATION)})
            if not decl:
                plan["system_id"] = "(undeclared)"
                plan["status"], plan["cls"] = "UNSUPPORTED", "UNSUPPORTED"
                plan["codes"] = [("LOW_SLOPE_PACKAGE_UNSUPPORTED", None,
                                  {"system": "+".join(sorted({str(system_for_facet(x, sel)) for x in rec["facets"]}))})]
                continue
            plan["system_id"] = decl[0] if len(decl) == 1 else "(mixed)"
        # FRAME MB-01c / Q8-B r1 — SCUPPER / CURB: the B decision tables (same class order; every applicable code of a class, in
        # table order). A held or pending object adds and removes nothing; a BILLED object's lines are typed and core-quantified.
        if kind in _LSC_B_KINDS:
            if kind == "SCUPPER":
                hl, hlp = None, None
                if f["host_line_id"] is not None:
                    hl = _lsc_host_line(geom, present, f["host_line_id"])
                    if hl is None:
                        if rec["confirmed"]:
                            _lsc_refuse(f"object {oid}: host line {f['host_line_id']!r} is not a line of its host facet(s) while "
                                        f"its binding is unchanged; a page-2 edit would have changed the binding, so the record "
                                        f"is crafted")
                        hlp = ("SCUPPER_HOST_LINE_NOT_ON_HOST", "")
                    elif f["host_type"] == "ROOF_EDGE" and hl["edge_type"] not in EDGE_ASSEMBLY_EDGE_TYPES:
                        hlp = ("SCUPPER_HOST_LINE_TYPE_MISMATCH", "roof-edge (eave / rake)")
                    elif f["host_type"] == "THROUGH_WALL" and not _lsc_is_wall_line(plan["system_id"], hl):
                        hlp = ("SCUPPER_HOST_LINE_TYPE_MISMATCH", "wall")
                cover = None
                if hlp is None and hl is not None and f["host_type"] is not None:
                    if ctx == "REPAIR" and not _b_patch:
                        _b_patch.append(_lsc_patch_info(geom, sel, components, patch_members, patch_clusters))
                    cover = _lsc_scupper_cover(f, ctx, hl, present, plan["system_id"], wall_echo, edge_echo,
                                               _b_patch[0] if _b_patch else {}, replaced)
                H, P, bill = _lsc_scupper_decide(f, ctx, hl, hlp, cover)
                q = {}
                plan["b"] = {"cover": cover, "oracle": q, "bases": _lsc_scupper_bases(f, ctx, cover)}
            else:
                q = lsc_curb_oracle(f)
                typed = _lsc_typed_skylights(by_key, {r["host_face_id"] for r in present})
                H, P, bill = _lsc_curb_decide(f, ctx, q, typed)
                plan["b"] = {"cover": None, "oracle": q, "bases": _lsc_curb_bases(f, q)}
            if never:
                P.insert(0, ("LOW_SLOPE_UNCONFIRMED", None, {}))
            elif changed_back:
                P.insert(0, ("LOW_SLOPE_RECONFIRM_REQUIRED", None, {}))
            if H:
                plan["status"], plan["cls"], plan["codes"] = "HELD", "HELD", list(H)
                continue
            if P:
                plan["status"], plan["cls"], plan["codes"] = "PENDING", "PENDING", list(P)
                continue
            plan["bill"] = bill
            plan["status"] = "BILLED" if bill else "RETAINED"
            continue
        # H then P — every applicable code of each class, in table order
        if kind == "DRAIN":
            H, P, bill = _lsc_drain_decide(f, ctx)
        elif kind == "PITCH_POCKET":
            H, P, bill = _lsc_pocket_decide(f, ctx)
        elif kind == "CUSTOM_PAN":
            H, P, bill = _lsc_pan_decide(f)
            if plan["system_id"] == "(mixed)":
                P.append(("LOW_SLOPE_PACKAGE_AMBIGUOUS", None))
        elif kind == "EXPANSION_JOINT":
            H, P, bill = _lsc_joint_decide(f)
        else:
            H, P, bill = [("LOW_SLOPE_KIND_NOT_RELEASED", None)], [], []
        if oid in dup:
            P.append((dup[oid], None))
        if never:
            P.insert(0, ("LOW_SLOPE_UNCONFIRMED", None))
        elif changed_back:
            P.insert(0, ("LOW_SLOPE_RECONFIRM_REQUIRED", None))
        if H:
            plan["status"], plan["cls"], plan["codes"] = "HELD", "HELD", [(c, p, {}) for c, p in H]
            continue
        if P:
            plan["status"], plan["cls"], plan["codes"] = "PENDING", "PENDING", [(c, p, {}) for c, p in P]
            continue
        plan["bill"] = bill
        plan["status"] = "IDENTITY_ONLY" if kind == "EXPANSION_JOINT" else ("BILLED" if bill else "RETAINED")
    # the adapter (D2, Option A) — only for objects core has fully decided as BILLED / RETAINED
    for plan in plans:
        if plan["status"] not in ("BILLED", "RETAINED"):
            continue
        rec, sysid = plan["rec"], plan["system_id"]
        req = {"kind": rec["kind"], "object_id": rec["object_id"],
               "hosts": [{"source": r["source"], "marker_id": r["marker_id"], "other_label": r["other_label"],
                          "repair_event": r["repair_event"], "host_replaced": r["host_face_id"] in replaced}
                         for r in plan["present"]],
               "lines": [({"part": b[0], "operation": b[1]} if len(b) == 2 else
                          {"part": b[0], "operation": b[1], "quantity": b[2]["quantity"]})   # FRAME MB-01c / Q8-B r1: typed
                         for b in plan["bill"]]}
        resp = require_operation(sysid, LOW_SLOPE_OPERATION)(req)
        if not isinstance(resp, Mapping) or not {"supersede", "facts", "refuse", "lines"} <= set(resp.keys()):
            _lsc_refuse(f"object {rec['object_id']}: the {sysid} adapter returned a malformed answer (package contract violation)")
        if resp["refuse"] is not None:
            plan["status"], plan["cls"] = "UNSUPPORTED", "UNSUPPORTED"
            plan["codes"] = [("LOW_SLOPE_KIND_UNSUPPORTED_BY_PACKAGE", None, {"system": sysid, "why": str(resp["refuse"])})]
            continue
        lines = list(resp["lines"] or ())
        if len(lines) != len(plan["bill"]):
            _lsc_refuse(f"object {rec['object_id']}: the {sysid} adapter returned {len(lines)} line(s) for {len(plan['bill'])} "
                        f"requested (missing / extra / duplicate lines fail closed)")
        for ln, b in zip(lines, plan["bill"]):
            p, o = b[0], b[1]
            probs = (low_slope_b_line_problems(ln, rec["kind"], p, o, sysid, b[2]["quantity"])   # FRAME MB-01c / Q8-B r1
                     if rec["kind"] in _LSC_B_KINDS else low_slope_line_problems(ln, rec["kind"], p, o, sysid))
            if probs:
                _lsc_refuse(f"object {rec['object_id']}: the {sysid} adapter's {p} {o} line is not the shared contract line: "
                            + "; ".join(probs))
        sup = resp["supersede"]
        if not isinstance(sup, Mapping):
            _lsc_refuse(f"object {rec['object_id']}: the {sysid} adapter named no identity-line predicate")
        plan["facts_words"] = [str(x) for x in (resp["facts"] or ())]
        removals, mismatch = [], False
        for r in plan["present"]:
            m = pm.get((r["source"], r["marker_id"]))
            if not r["repair_event"]:
                if m is not None:
                    _lsc_refuse(f"object {rec['object_id']}: marker {r['marker_id']} is not a repair event yet has a component")
                continue
            if m is None:
                mismatch = True
                break
            ci = int(m["comp"])
            item = str(r["other_label"] or "").strip() or sup["item_default"]
            hits = [ln for ln in components[ci].scope_lines
                    if ln.category_id == sup["category_id"] and ln.unit == sup["unit"] and float(ln.qty) == float(sup["qty"])
                    and ln.gate == sup["gate"] and ln.item == item and str(ln.citation or "").startswith(sup["citation_prefix"])
                    and ln.material_profile_id == sup["material_profile_id"] == sysid]
            if len(hits) != 1:
                mismatch = True
                break
            removals.append((ci, hits[0], r))
        if mismatch:
            plan["status"], plan["cls"], plan["codes"] = "UNSUPPORTED", "UNSUPPORTED", [("LOW_SLOPE_SUPERSEDE_MISMATCH", None, {})]
            continue
        plan["removals"] = removals
        plan["lines"] = lines
    # phase 2 — atomic: every planned removal of every BILLED / RETAINED object, then the additions are returned
    comps = list(components)
    attrib = {}
    out_lines = []
    for plan in plans:
        if plan["status"] not in ("BILLED", "RETAINED"):
            continue
        for ci, ln, r in plan["removals"]:
            c = comps[ci]
            comps[ci] = replace(c, scope_lines=tuple(x for x in c.scope_lines if x is not ln))
            attrib[ci] = frozenset(set(attrib.get(ci, frozenset())) | {ln.material_profile_id})
            plan["superseded"].append({"source": r["source"], "marker_id": r["marker_id"], "comp_label": c.label, "item": ln.item,
                                       "category_id": ln.category_id, "qty": float(ln.qty), "unit": ln.unit})
        for ln in plan["lines"]:
            out_lines.append((plan["structure_id"], ln))
    holds, echo = [], []
    for plan in plans:
        rec = plan["rec"]
        host_keys = tuple((h["source"], h["marker_id"]) for h in rec["hosts"])
        for code, part, extra in plan["codes"]:
            reason = _LSC_REASONS[code].format(o=plan["words"], p=_LSC_PART_WORDS.get(part or "", (part or "").lower()),
                                               k=_LSC_KIND_WORDS[rec["kind"]], changed=extra.get("changed", ""),
                                               m=extra.get("m", ""), system=extra.get("system", plan["system_id"]),
                                               why=extra.get("why", ""))
            holds.append(LowSlopeHold(record_class=plan["cls"], code=code, object_id=rec["object_id"], kind=rec["kind"], part=part,
                                      host_keys=host_keys, facet_ids=tuple(rec["facets"]), structure_id=plan["structure_id"],
                                      system_id=plan["system_id"], reason=reason))
        f = rec["facts"]
        if rec["kind"] == "DRAIN":
            ops = {"ASSEMBLY": f["assembly"], "BODY": f["body"], "RING": f["ring"], "STRAINER": f["strainer"]}
            incs = {"RING": f["ring_inclusion"], "STRAINER": f["strainer_inclusion"]}
        elif rec["kind"] == "PITCH_POCKET":
            ops = {"POCKET": "R_AND_R" if plan["bill"] else None}
            incs = {}
        elif rec["kind"] == "CUSTOM_PAN":
            ops, incs = {"PAN": f["operation"]}, {}
        elif rec["kind"] == "SCUPPER":                  # FRAME MB-01c / Q8-B r1
            ops, incs = {"SCUPPER": f["operation"]}, {}
        elif rec["kind"] == "CURB":                     # FRAME MB-01c / Q8-B r1
            ops, incs = {"CURB": f["curb_operation"], "CANT": f["cant"], "OCCUPANT": f["occupant_operation"]}, {}
        else:
            ops, incs = {}, {}
        fw = list(plan["facts_words"])
        if rec["kind"] == "PITCH_POCKET" and plan["status"] == "BILLED":
            fw.append("New filler / sealant is physically required; the Owner believes it is included in the pitch-pocket item "
                      "(no separately billed filler without a verified exclusion).")
        if rec["kind"] == "PITCH_POCKET" and plan["status"] == "RETAINED":
            fw.append("Unaffected pitch pocket retained — no new filler.")
        if rec["kind"] == "DRAIN":
            for nm in ("RING", "STRAINER"):
                if incs.get(nm) == "INCLUDED" and plan["status"] == "BILLED":
                    fw.append(f"{_LSC_PART_WORDS[nm]} included with the new body (estimator-confirmed)")
            if plan["status"] == "BILLED" and f["assembly"] == "COMPLETE_RR":       # r1b §1.4 / A02-I9: the null parts, in words
                fw.append("drain body, clamping ring and strainer / dome included in the complete assembly")
            if plan["status"] == "BILLED" and f["reuse_on_new_body"] is True:        # r1b §1.2 / A02-I11: the reuse fact, printed
                fw.append("each part being detached and reset fits the new drain body; its reset is separate work (estimator-confirmed)")
        if rec["kind"] == "CUSTOM_PAN" and plan["status"] in ("BILLED", "RETAINED"):
            fw.append("custom bid item; estimator-entered price")
        if rec["kind"] in _LSC_B_KINDS:                 # FRAME MB-01c / Q8-B r1: the oracle and cover, in words
            fw.extend(_lsc_b_words(rec, plan, (plan.get("b") or {}).get("oracle") or {}, (plan.get("b") or {}).get("cover")))
        receipts = [{"object_id": rec["object_id"], "kind": rec["kind"], "part": b[0], "operation": b[1],
                     "category_id": ln.category_id, "item_key": f"{rec['kind']}:{b[0]}:{b[1]}", "structure_id": plan["structure_id"],
                     "system_id": plan["system_id"],
                     # FRAME MB-01c / Q8-B r1: a typed receipt adds its exact released quantity, unit and item, and the raw
                     # physical context it was computed from (A receipts keep their 8 keys, byte-identical)
                     **({"quantity": float(ln.qty), "unit": ln.unit, "item": ln.item,
                         **{k: v for k, v in b[2].items() if k != "quantity" and v is not None}} if len(b) == 3 else {})}
                    for b, ln in zip(plan["bill"], plan["lines"])] if plan["status"] == "BILLED" else []
        echo.append({
            "object_id": rec["object_id"], "kind": rec["kind"], "status": plan["status"], "system_id": plan["system_id"],
            "structure_id": plan["structure_id"], "context": plan["ctx"],
            "hosts": [({"source": h["source"], "marker_id": h["marker_id"], "missing": True}
                       if "missing" in by_key[(h["source"], h["marker_id"])] else
                       {"source": h["source"], "marker_id": h["marker_id"],
                        "host_face_id": by_key[(h["source"], h["marker_id"])]["host_face_id"],
                        "repair_event": by_key[(h["source"], h["marker_id"])]["repair_event"],
                        "carve": by_key[(h["source"], h["marker_id"])]["repair_event"],
                        "host_replaced": by_key[(h["source"], h["marker_id"])]["host_face_id"] in replaced})
                      for h in rec["hosts"]],
            "facets": list(rec["facets"]), "line_ids": list(rec["line_ids"]), "junction_point_id": rec["junction_point_id"],
            "facts": dict(f), "facts_words": fw, "operations": ops, "inclusions": incs,
            "lines": [{"item": ln.item, "category_id": ln.category_id, "qty": float(ln.qty), "unit": ln.unit, "gate": ln.gate,
                       "material_profile_id": ln.material_profile_id} for ln in plan["lines"]] if plan["status"] == "BILLED" else [],
            "superseded": list(plan["superseded"]),
            "holds": [{"record": plan["cls"], "code": c, "part": p} for c, p, _x in plan["codes"]],
            "receipts": receipts,
            # page 2 copies these on the estimator's confirmation (the OS-LOCAL precedent): the canonical binding of the object as
            # it stands now, and the exact basis strings a suitability / reuse answer is confirmed for (r1b §1.2). Never trusted
            # back: the engine recomputes both on every build.
            "binding_now": plan["binding_now"],
            "suitability_basis": (_lsc_drain_basis(_lsc_ctx(plan["present"], replaced), f)
                                  if rec["kind"] == "DRAIN" and f["assembly"] is not None else None),
            "reuse_basis": (f"BODY={f['body']}|RING={f['ring']}|STRAINER={f['strainer']}"
                            if rec["kind"] == "DRAIN" and f["assembly"] == "PARTS" else None),
        })
        if rec["kind"] in _LSC_B_KINDS:                 # FRAME MB-01c / Q8-B r1: B-only echo members (A echo byte-identical)
            bx = plan.get("b") or {}
            cov = bx.get("cover")
            echo[-1].update({
                "bases": dict(bx.get("bases") or {}),
                "oracle": dict(bx.get("oracle") or {}),
                "cover": ({"state": cov[0], "code": cov[1] if cov[0] == "WAIT" else None,
                           "basis": cov[1] if cov[0] == "OK" else (cov[2] if cov[0] == "NOT" else None),
                           "why": cov[2] if cov[0] == "WAIT" else (cov[1] if cov[0] == "NOT" else None)} if cov else None)})
    return out_lines, holds, tuple(echo), attrib, comps


def _host_face_for_penetration(geom: EagleViewGeometry, penetration_id: str) -> str:
    for face_id, face in geom.roof_faces.items():
        if penetration_id in face.children:
            return face_id
    raise ValueError(f"missing penetration host for {penetration_id}")


def _penetration_candidate_from_geom(geom: EagleViewGeometry, host_face_id: str, penetration_id: str) -> Candidate:
    if penetration_id not in geom.penetration_faces:
        raise ValueError(f"missing penetration candidate {penetration_id}")
    if penetration_id not in geom.faces[host_face_id].children:
        raise ValueError(f"penetration {penetration_id} is not hosted by {host_face_id}")
    return Candidate(
        kind="penetration",
        source_ids=(penetration_id,),
        origin="xml",
        params={
            "penetration_face_id": penetration_id,
            "host_facet_id": host_face_id,
            "appurtenance_geometry": dict(geom.penetration_appurtenance_for_face(host_face_id, penetration_id)),
        },
        confirmed=False,
    )


def _require_notch_candidate(candidates: Mapping[Tuple[str, ...], Candidate], member_face_ids: Tuple[str, ...]) -> Candidate:
    key = tuple(sorted(member_face_ids, key=_id_sort_key))
    candidate = candidates.get(key)
    if candidate is None:
        raise ValueError(f"missing notch candidate {key}")
    return candidate


def _as_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("confirmed selection entries must be mappings")
    return value


def _face_centroid_x(frame, geom: EagleViewGeometry, face_id: str) -> float:
    pts = [np.array(frame(geom.points[pid]), dtype=float) for pid in geom.ordered_face_point_ids(face_id)]
    return float(np.mean(pts, axis=0)[0])


def _cycle_edges(ids: Sequence[str]):
    return {_edge_key(a, b) for a, b in zip(ids, list(ids[1:]) + [ids[0]])}


def _edge_key(a: str, b: str) -> Tuple[str, str]:
    return tuple(sorted((a, b), key=_id_sort_key))  # type: ignore[return-value]


def _id_sort_key(value: str) -> Tuple[str, int]:
    prefix = "".join(ch for ch in value if not ch.isdigit())
    number = int("".join(ch for ch in value if ch.isdigit()) or "0")
    return (prefix, number)


def _length_3d(points: Sequence[Tuple[float, float, float]]) -> float:
    total = 0.0
    for a, b in zip(points, points[1:]):
        total += float(np.linalg.norm(np.array(b, dtype=float) - np.array(a, dtype=float)))
    return total
