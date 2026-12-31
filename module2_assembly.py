











""







from __future__ import annotations

from dataclasses import dataclass, replace
from dataclasses import field as _dc_field   
from typing import Dict, Iterable, List, Mapping, MutableMapping, NamedTuple, Optional, Sequence, Tuple   

import re   
from types import SimpleNamespace   
import numpy as np

from candidate_model import Candidate
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry, _frame_anchor_line   
from module1_m2interface import affected_area, build_m1_interface_for_face, edge_contacts, _quiet_import_regression_symbol
from module1_selected_valley_handoff import selected_valley_handoff
from scope_contract import field_edge_anchor as _field_edge_anchor   
from scope_contract import (Edge, M1Interface, ScopeLine, SYSTEM_BOUNDARY,   
                            CAP_THRESHOLD,   
                            Transition)   
from facet_basis import facet_frame_axes   
from geometry_core import shared_edge_overlap_ft   
from geometry_core import shared_edge_overlap_points_ft, face_plan_points   
from geometry_core import union_increment   
from geometry_core import appurtenance_cutback_rect   
from geometry_core import appurtenance_cutback_allowance_ft   
from geometry_core import point_flashing_base_ft   
from geometry_core import declares_nominal_point_base   
from geometry_core import declares_net_of_all_openings   
from geometry_core import exact_retained_remainder, with_exact   
from geometry_core import declares_one_physical_slope   
from geometry_core import merged_candidate_is_one_slope   
from geometry_core import (declares_all_source_edge_contact, exact_edge_contact_intervals, contact_interval_union,
                           _exact_zone_for)   



from roof_systems import operation_owner, require_operation   
from roof_systems import declares_operation   
from roof_systems import declares_course_top_ft   


from roof_systems import get as roof_system, system_for_facet, system_for_facets   
from roof_systems import excluded_facets   
from roof_systems import PROJECT_CONFIG_KEY   
from roof_systems import system_for_profile   
from roof_systems import system_boundary_tie_in_ft   
from roof_systems import appurtenance_clearance_for_facet   
from roof_systems import appurtenance_clearance_for_facets   
from roof_systems import claim_geometry_profile as _claim_geometry_profile   
from roof_systems import geometry_profile_for_facet as _geometry_profile_for_facet   
from roof_systems import geometry_profile_for_facets as _geometry_profile_for_facets   
from roof_systems import RegistryWiringError as _RegistryWiringError   





import installed_packages as _installed_packages
_installed_packages.install_assembly_roof_systems()
from candidate_emitters import emit_valley_candidates          
from operation_dimension import R_AND_R, REPLACE                  
from transition_events import (
    replaced_face_ids,                                            
    active_transitions as _active_transitions,
    engine_bands,
    selected_transition_repairs,
    transition_metal_facts,
    path_r_transitions,
    transition_bands_by_face,
    system_boundary_band_for_face,                                
    transition_contact_lf,
    held_transitions as _held_transitions,                        
    reinforcement_width_states as _reinforcement_width_states,    
    WIDTH_OK as _WIDTH_OK,                                        
    convex_geometry as _convex_geometry,                          
    non_coursed_transitions as _non_coursed_transitions,          
    one_sided_splice_states as _one_sided_splice_states,          
    splice_slab_clip as _splice_slab_clip,                        
    SPLICE_OK as _SPLICE_OK,                                      
    TRANSITION_HOLD_UNSUPPORTED as _TRANSITION_HOLD_UNSUPPORTED,  
    convex_overlap_states as _convex_overlap_states,              
    convex_overlap_released as _convex_overlap_released,          
    convex_overlap_hold_reason as _convex_overlap_hold_reason,    
    CONVEX_OVERLAP_OK as _CONVEX_OVERLAP_OK,                      
    CONVEX_HOLD_INTERFERENCE as _CONVEX_HOLD_INTERFERENCE,        
    mixed_transition_states as _mixed_transition_states,          
    mixed_reason as _mixed_reason,                                
    mixed_hold_record as _mixed_hold_record,                      
    MIXED_OK as _MIXED_OK,                                        
    MIXED_PENDING as _MIXED_PENDING,                              
    MIXED_HOLD_INTERACTION as _MIXED_HOLD_INTERACTION,            
    _pt2 as _edge_pt2,                                            
    localized_transition_geometry as _localized_transition_geometry,   
    localized_frame_box as _localized_frame_box,                       
    _poly_area as _edge_poly_area,                                
    pitch_break_zone as _pitch_break_zone,                        
)
from notch_candidate_emitter import emit_notch_candidates, encoding_b_candidate as _emit_encoding_b_candidate
from notch_candidate_emitter import emit_merged_slope_candidates   
from notch_candidate_emitter import indeterminate_plain_splits   


from shared_category_registry import appurtenance_carves, is_power_vent
from shared_category_registry import package_uses as _package_uses   
from shared_category_registry import low_slope_line_problems   
import json as _lsc_json   

from appurtenance_types import JackComponentError, component_line as _component_line, \
    validate_component_row as _validate_component_row

from appurtenance_types import ChimneyTopError, validate_chimney_top_row as _validate_chimney_top_row, \
    check_chimney_top_group as _check_chimney_top_group, chimney_top_lines as _chimney_top_line_parts, \
    chimney_top_category_on_other as _chimney_top_category_on_other, CHIMNEY_HOST_TYPE as _CHIMNEY_HOST_TYPE
from appurtenance_types import other_category_not_single_item as _other_category_not_single_item   
from shared_category_registry import (field_category_id, line_system, material_splits,   
                                      sole_category_package, RegistryWiringError)       


@dataclass(frozen=True)
class EdgeContribution:
    line_id: str
    edge_type: str
    contact_LF: float
    edge_total_LF: float
    component: str
    
    
    system_id: str = ""
    
    
    
    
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
    # ANDRPT1: the measured building of face_id. `label` is display text and never says which building a facet is on.
    # None = not recorded (a result made before this field, or members measured on different buildings).
    structure_id: Optional[str] = None


@dataclass(frozen=True)
class AggregatedScopeLine:
    item: str
    category_id: str
    qty: float
    unit: str
    gate: str
    
    
    
    xact_code: Optional[str] = None
    
    
    
    
    
    
    citation: Optional[str] = None
    
    
    material_profile_id: Optional[str] = None
    
    
    field_receipts: Tuple[object, ...] = _dc_field(default=(), compare=False, repr=False)
    
    provenance: Optional[str] = _dc_field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class SystemBoundaryDisclosure:
    ""







    face_id: str
    designator: str
    edge_id: str
    edge_type: str
    dropped_SF: float
    reason: str


@dataclass(frozen=True)
class UnsupportedOperation:
    ""







    face_id: str
    designator: str
    component_type: str
    event: str
    system_id: str
    kind: str          
    reason: str


@dataclass(frozen=True)
class HeldOperation:
    ""





    operation: str
    system_id: str
    basis: Tuple[Tuple[str, float], ...]       
    edge_ids: Tuple[str, ...]
    reason: str
    cause: str = ""                            
    building: str = ""                         


HOLD_NO_PACKAGE_RULE = "NO_PACKAGE_RULE"
HOLD_NO_UNIQUE_BUILDING = "NO_UNIQUE_BUILDING"


@dataclass(frozen=True)
class PendingConfirmation:
    ""



















    kind: str
    host_face_id: str
    members: Tuple[str, ...]                       
    member_keys: Tuple[Tuple[str, str], ...]       
    basis: Tuple[Tuple[str, float], ...]           
    covering: Tuple[float, float, float, float]    
    reason: str
    
    
    
    member_boxes: Tuple[Tuple[str, float, float, float, float], ...] = ()
    billed_now: Tuple[str, ...] = ()
    as_one: Tuple[str, ...] = ()


LOW_SLOPE_CATEGORY_IDS = frozenset(("ROOF_DRAIN", "ROOF_PITCH_POCKET", "CUSTOM_PAN_FLASHING"))   
LOW_SLOPE_B_CATEGORY_IDS = frozenset(("ROOF_SCUPPER", "ROOF_CURB", "ROOF_CURB_WOOD_NAILER"))   


def lsc_b_refused_other_categories():
    ""

    from shared_category_registry import low_slope_ply_category, registered_packages
    return LOW_SLOPE_B_CATEGORY_IDS | frozenset(c for c in (low_slope_ply_category(x) for x in registered_packages()) if c)


class LowSlopeComponentError(ValueError):
    ""




@dataclass(frozen=True)
class LowSlopeHold:
    ""


    record_class: str                          
    code: str
    object_id: str
    kind: str
    part: Optional[str]
    host_keys: Tuple[Tuple[str, str], ...]     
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
    
    
    
    replacement_facets: Tuple[str, ...] = ()
    repair_facets: Tuple[str, ...] = ()
    
    
    
    
    
    aggregated_scope_by_structure: Tuple[Tuple[str, Tuple[AggregatedScopeLine, ...]], ...] = ()
    
    
    
    structure_facet_counts: Tuple[Tuple[str, int], ...] = ()
    
    
    
    structure_affected_SF: Tuple[Tuple[str, float], ...] = ()
    replacement_facets_by_structure: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    repair_facets_by_structure: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    
    
    
    
    
    eave_iws: Optional[Mapping[str, object]] = None
    
    
    
    
    two_facet_operations: Tuple[Tuple[str, str, str, Optional[str]], ...] = ()
    
    
    
    system_boundary_disclosures: Tuple[SystemBoundaryDisclosure, ...] = ()
    
    
    
    
    
    
    system_affected_SF: Tuple[Tuple[str, float], ...] = ()
    structure_system_affected_SF: Tuple[Tuple[str, Tuple[Tuple[str, float], ...]], ...] = ()
    
    
    
    unsupported_operations: Tuple[UnsupportedOperation, ...] = ()
    
    held_operations: Tuple[HeldOperation, ...] = ()
    
    
    
    
    pending_confirmations: Tuple[PendingConfirmation, ...] = ()
    repair_patch_clusters: Tuple[Mapping[str, object], ...] = ()
    
    
    
    
    field_repairs: Tuple[Mapping[str, object], ...] = ()
    field_repair_groups: Tuple[Mapping[str, object], ...] = ()
    
    
    
    
    wall_runs: Tuple[Mapping[str, object], ...] = ()
    
    
    
    
    
    pitch_break_transitions: Tuple[Mapping[str, object], ...] = ()
    
    
    
    
    
    
    
    application_methods: Tuple[Mapping[str, object], ...] = ()
    edge_assemblies: Tuple[Mapping[str, object], ...] = ()
    
    
    valley_assemblies: Tuple[Mapping[str, object], ...] = ()
    
    
    
    
    
    layer_stacks: Tuple[Mapping[str, object], ...] = ()
    
    
    localized_transition_repairs: Tuple[Mapping[str, object], ...] = ()
    
    
    
    low_slope_components: Tuple[Mapping[str, object], ...] = ()
    low_slope_holds: Tuple["LowSlopeHold", ...] = ()
    
    field_by_building: Tuple[Mapping[str, object], ...] = ()
    # FRAME ANDINT1 (N5): every measured roof face with its one measured building, from the geometry itself. The report checks each component's
    # face, building and receipts against it. () = a result made before this field.
    face_structures: Tuple[Tuple[str, str], ...] = ()
    # FRAME ANDINT2 (F2): what the assembly itself billed, row by row: ("*", the whole claim) and then each building. The report checks the rows it is
    # handed against this and against the components. A record only: no quantity is read from it.
    billed_rows: Tuple[Tuple[str, Tuple[Tuple[object, ...], ...]], ...] = ()
    # FRAME ANDINT3 (N4): what was billed beside the components' own lines, before anything was added up: (place, EDGE or OTHER, category, unit,
    # quantity). place = "*" for the claim, or the building. Components + these = the rows, both ways. A record only.
    billed_beside: Tuple[Tuple[str, str, str, str, float], ...] = ()
    
    
    building_names: Mapping[str, str] = _dc_field(default_factory=dict, compare=False, repr=False)
    
    
    field_covering: Tuple[Mapping[str, object], ...] = ()


mkframe_pts = _quiet_import_regression_symbol("mkframe_pts")
appurtenance_zone_geometry = _quiet_import_regression_symbol("appurtenance_zone_geometry")   
appurtenance_zone_holes = _quiet_import_regression_symbol("appurtenance_zone_holes")         

_EDGE_DRIVEN_CATEGORIES = {
    "RIDGE_CAPS",
    "HIP_CAPS",
    "STARTER",
    "DRIP_EDGE",
    "STEP_FLASH",
    "ENDWALL_FLASH",
}




















_APPURT_MATERIAL_CATEGORIES = {
    "CHIMNEY_FLASH", "SKYLIGHT_FLASH", "PIPE_JACK_FLASH", "BOX_VENT",
    "TURBINE_VENT", "VENT_CAP", "CHIMNEY_CHASE_COVER", "RIDGE_VENT", "UNMAPPED",
    
    
    
    "SKYLIGHT_UNIT",
}


def _shake_measurements_from_selection(confirmed_selection: Mapping[str, object]) -> Mapping[str, object]:
    
    
    return _claim_geometry_profile(confirmed_selection)


def _facet_geometry_profile(face_id, confirmed_selection) -> Mapping[str, object]:
    ""




    return _geometry_profile_for_facet(face_id, confirmed_selection or {},
                                       _shake_measurements_from_selection(confirmed_selection or {}))


def _members_geometry_profile(member_face_ids, confirmed_selection, context) -> Mapping[str, object]:
    ""


    return _geometry_profile_for_facets([str(m) for m in member_face_ids], confirmed_selection or {},
                                        _shake_measurements_from_selection(confirmed_selection or {}), context)


def _unsupported_record(geom, face_id, component_type, event, confirmed_selection, exc, kind):
    ""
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





















SLOPE_VALLEY_REFERENCES_KEY = "slope_valley_references"   







class EngineRecords(list):
    ""


class EngineOrigin(dict):
    ""


class CallerInternalRecordError(ValueError):
    ""


def engine_records(rows) -> "EngineRecords":
    return EngineRecords(list(rows or ()))


def refuse_caller_internal_records(selection: Mapping[str, object], *, caller: bool = False) -> None:
    ""


    sel = selection if isinstance(selection, Mapping) else {}
    for key, kind in ((SLOPE_VALLEY_REFERENCES_KEY, EngineRecords), (CLAIM_ORIGIN_KEY, EngineOrigin)):
        if key in sel and (caller or not isinstance(sel.get(key), kind)):
            raise CallerInternalRecordError(
                f"FRAME: the request carries {key}, a record FRAME writes for itself while it reads the submitted rows (a stale, "
                f"replayed or altered copy could invent a hold or a claim decision). It cannot be supplied by a caller; nothing was "
                f"computed. Remove {key} and build again - FRAME recomputes it from the rows (Director v2.442).")









CONFIRMED_REPAIR_KEYS = ("single_valley_repairs", "multi_valley_facets", "penetration_appurtenance_repairs", "notch_repairs")
CONFIRMED_SHAPE_KEYS = ("selected_valley_ids",) + CONFIRMED_REPAIR_KEYS
PAGE_SHAPE_KEYS = ("valley_intersections", "appurtenances", "notches")


def confirmed_selection_shape(selection: Mapping[str, object]):
    ""

    from confirmation_builder import ConfirmationValidationError
    sel = selection or {}
    present = [k for k in CONFIRMED_REPAIR_KEYS if k in sel]
    if not present:
        return None
    for k in present:
        if not isinstance(sel.get(k), (list, tuple)):
            raise ConfirmationValidationError(f"{k} must be a list of records (a confirmed selection's repair collection)")
        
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


CLAIM_ORIGIN_KEY = "valley_claim_origin"   


def confirmed_row_claim_flags(selection: Mapping[str, object]):
    ""


















    from workbench_seam import _claim_flag, _CLAIM_FLAG_KEYS
    from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text
    sel = selection or {}
    raw = sel.get("selected_valley_ids", ())
    listed = [t for t in (valley_id_text(v) for v in raw) if t is not None] if isinstance(raw, (list, tuple)) else []
    holds, changed, out, affirmed = [], False, {}, {}
    marks: Dict[Tuple[str, ...], Dict[str, set]] = {}     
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
            if not vids and has_flag:                         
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
            
            
            
            for vid in vids:
                _run = ("R", str(row.get("face_id")), vid)
                faces_of[_run] = str(row.get("face_id"))
                marks.setdefault(_run, {}).setdefault(vid, set()).add(True if vid in yes else (False if vid in no else None))
            if has_flag:
                kept.append({k: v for k, v in row.items() if k not in _CLAIM_FLAG_KEYS}); changed = True
            else:
                kept.append(it)
        out[key] = kept
    support = set()                                           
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
            drop.append(v)                                    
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
    ""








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
            continue                                   
        kept = _repaired_by(v)
        if v in explicit and (origin.get("shape") == "page" or not kept):
            continue                                   
        drop.add(v)
        if v in explicit:                              
            recs.append({"claim_unattributed": v, "face_id": kept[0], "kept": kept, "rejected": rf})
    if drop:
        sel["selected_valley_ids"] = [v for v in claims if v not in drop]
    return sel, recs


def _ws09_union_overlapping_valley_rows(geom: EagleViewGeometry, sel: dict, ident) -> None:
    ""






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
                    overlap = True                     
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
    ""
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
    ""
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
    ""
    out: List[str] = []
    for f in members:
        for lid in geom.faces[str(f)].line_ids:
            if str(geom.lines[lid].type).upper() == "VALLEY" and str(lid) not in out:
                out.append(str(lid))
    return sorted(out, key=_id_sort_key)


def _ws08_unnamed_valleys(geom: EagleViewGeometry, members: Sequence[str], candidate: Candidate, selection: Mapping[str, object]) -> List[str]:
    ""


    _ok = _ws08_group_valleys(geom, members)
    _sel = [str(v) for v in (selection.get("selected_valley_ids", ()) or ()) if str(v) in _ok]
    if _sel:
        return sorted(set(_sel), key=_id_sort_key)
    return [str(v) for v in candidate.params.get("bordering_valley_line_ids", ())]


def _ws08_canonical_selection(geom: EagleViewGeometry, notch_candidates, confirmed_selection: Mapping[str, object]):
    ""

    
    
    
    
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
    
    
    from workbench_seam import _validate_valley_fields
    _shape = _validate_valley_fields(geom, _shape)
    sel = dict(_shape)
    _origin = sel.pop(CLAIM_ORIGIN_KEY, None)          
    _rej_real: List[Tuple[str, str]] = []              
    _vrefs_claim: List[Mapping[str, object]] = []      
    if _claim_holds:
        sel[SLOPE_VALLEY_REFERENCES_KEY] = engine_records(list(sel.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ()) + _claim_holds)
    
    
    
    
    _vrefs_f: List[Mapping[str, object]] = []
    _vrefs_mal: List[Mapping[str, object]] = []      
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
        ""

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
        ""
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
        ""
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
        
        t = "".join(ch for ch in str(v) if ch.isprintable() and ch not in "{}[]")
        return t if len(t) <= 40 else t[:39] + "…"
    def _ws08_flush(keys):
        for _k in keys:
            p = _vpending.pop(_k, None)
            if p is None or not (p["unres"] or p["empty"] or p.get("malformed") or p.get("omitted") or p.get("flags")
                                 or p.get("wrong")):
                continue
            _u = [_ws08_safe(v) for v in p["unres"][:8]] + ([f"and {len(p['unres']) - 8} more"] if len(p["unres"]) > 8 else [])
            
            
            _what = ("names " + "; ".join(_ws08_describe(v, _k) for v in p["unres"][:8])
                     + (f"; and {len(p['unres']) - 8} more" if len(p["unres"]) > 8 else "")) if _u else "names no valley"
            if _u and p["empty"]:                      
                _what += ", and a pick on them names no valley"
            _extra = []                                
            if p.get("malformed"):
                _m = p["malformed"][:4]
                _extra.append("carries a malformed valley reference (" + "; ".join(_m) + (f"; and {len(p['malformed']) - 4} more" if len(p["malformed"]) > 4 else "")
                              + "), which FRAME does not read as any valley")
            if p.get("omitted"):
                _extra.append("sits beside a pick on the same slope with no valley list (FRAME will not guess which valleys the "
                              "unnamed pick meant; clarify it on page 2)")
            for _mf, _mv, _own in (p.get("wrong") or [])[:6]:      
                _extra.append(f"names {_ws08_safe(_mv)} on {_mf}, but {_ws08_safe(_mv)} is a valley of {', '.join(_own) or 'another facet'}, "
                              f"not of {_mf} (FRAME does not move a pick to another facet)")
            if p.get("flags"):                                     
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
    
    
    
    
    
    
    
    from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text
    _pre: Dict[Tuple[str, ...], Dict[str, object]] = {}
    def _pre_note(key, malformed=None, omitted=0, flag=None):
        q = _pre.setdefault(tuple(key), {"malformed": [], "omitted": 0, "flags": []})
        if malformed and malformed not in q["malformed"]:
            q["malformed"].append(str(malformed))
        if flag and flag not in q["flags"]:           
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
                      flag=_rm["malformed"] if _rm.get("claim_flag") else None)   
        else:
            _pre_note(("selection",), _rm["malformed"])
    _explicit_keys = {k for k in _pre if len(k) >= 2}
    _n_rows = []                                 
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
    def _row_face(_row, _what):        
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
    _member_faces |= {str(_rm.get("face_id")) for _rm in _vrefs_f}   
    _kept_n = []
    for _key, _st, _it in _n_rows:
        if _st == "absent" and (_key in _explicit_keys or (len(_key) >= 2 and set(_key) & _member_faces)):
            _pre_note(_key, omitted=1); _changed = True
        else:
            _kept_n.append(_it)
    _sraw = sel.get("selected_valley_ids", ())
    _sids = [valley_id_text(v) for v in (_sraw if isinstance(_sraw, (list, tuple)) else ())]
    _sbad = sum(1 for v in _sids if v is None)
    if not isinstance(_sraw, (list, tuple)):           
        _pre_note(("selection",), "selected_valley_ids is not a list of valley ids")
        _sbad += 1
    elif _sbad:
        _pre_note(("selection",), f"selected_valley_ids has {_sbad} {'entry' if _sbad == 1 else 'entries'} that "
                                   f"{'is not a valley id' if _sbad == 1 else 'are not valley ids'}")
    if _changed or _sbad or _pre:
        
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
    
    _plain = {k for k, c in notch_candidates.items() if len(k) >= 2 and not c.params.get("notch_polygon_point_ids")}
    _keep_notch, _back_single, _back_multi = [], [], []
    for _it in (sel.get("notch_repairs", ()) or ()):
        _row = dict(_as_mapping(_it))
        _key = tuple(sorted((str(v) for v in _row.get("member_face_ids", ())), key=_id_sort_key))
        if _key in _plain and _key not in groups:
            _exp, _vids, _unres = _ws08_named(_row, _key, set(_ws08_group_valleys(geom, _key)))   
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
    _pre_inject([k for k in list(_pre) if k not in groups])      
    _ws08_flush(list(_vpending))
    _pre_inject(list(_pre))                                      
    
    
    
    
    
    
    
    
    
    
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
    
    
    
    
    
    
    def _own_valleys(_f):
        return {str(l) for l in geom.faces[_f].line_ids if str(geom.lines[l].type).upper() == "VALLEY"} if _f in geom.faces else set()
    _c_drop, _c_changed, _c_s, _c_m = set(), False, [], []
    def _c_isolate(_f, _v, _valid):
        if _ws08_owners(_v):
            _ws08_wrong((_f,), _f, _v, valid=_valid)
            _rej_real.append((_f, str(_v)))                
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
    for _rm in _vrefs_f:                     
        _f = str(_rm["face_id"])
        _g = next((g for g in groups if _f in g), None)
        _gk = _g if _g is not None else (_f,)
        _uv = [str(v) for v in (_rm.get("unresolved_valley_ids") or ())]
        
        _kept_here = _g is None and any(str(_as_mapping(r).get("face_id")) == _f for r in
                                        list(sel.get("single_valley_repairs", ()) or ()) + list(sel.get("multi_valley_facets", ()) or ()))
        _ws08_note(_gk, [v for v in _uv if not _ws08_owners(v)], valid=_kept_here)
        for v in _uv:                        
            if _ws08_owners(v):
                _ws08_wrong(_gk, _f, v)
    _ws08_flush([k for k in list(_vpending) if not (set(k) & _member_any)])
    if not groups:
        
        
        sel, _cr = claim_authority_after_rejection(sel, _origin, _rej_real)
        for _rc in list(_vrefs_claim) + list(_cr):
            _kf = str(_rc.get("face_id")); _kg = next((g for g in groups if _kf in g), None)
            _key = "+".join(_kg) if _kg is not None else _kf
            held.append(_valley_claim_hold(_rc, _key, _ws08_safe(_rc.get("claim_unattributed"))))
            if _rc.get("no_metal", True):          
                _nv = str(_rc.get("claim_unattributed"))
                sel["selected_valley_ids"] = [x for x in (sel.get("selected_valley_ids", ()) or ()) if str(x) != _nv]
        return sel, held, info
    member_of = {f: g for g in groups for f in g}
    
    merged: Dict[Tuple[str, ...], Dict[str, object]] = {}
    keep_notch = []
    for _it in (sel.get("notch_repairs", ()) or ()):
        _row = dict(_as_mapping(_it))
        _key = tuple(sorted((str(v) for v in _row.get("member_face_ids", ())), key=_id_sort_key))
        if _key not in groups:
            keep_notch.append(_row); continue
        _ok = _ws08_group_valleys(geom, _key)
        _exp, _vids, _unres = _ws08_named(_row, _key, set(_ok))   
        if _exp:
            _ws08_note(_key, _unres, empty=not _vids and not _unres, valid=bool(_vids))
        else:
            _vids = [str(x) for x in _ws08_unnamed_valleys(geom, _key, groups[_key], sel) if str(x) in _ok]   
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
            
            
            
            
            _ok = [v for v in _ws08_group_valleys(geom, _g) if v in {str(x) for x in geom.faces[_f].line_ids}]
            _slope_ok = _ws08_group_valleys(geom, _g)
            _m = merged.setdefault(_g, {"label": f"Slope {'+'.join(_g)}", "member_face_ids": list(_g), "valley_ids": []})
            _m["valley_ids"] = sorted(set(_m["valley_ids"]) | {v for v in _vs if v in _ok}, key=_id_sort_key)
            _bad = [v for v in dict.fromkeys(_vs) if v not in _slope_ok]    
            if _bad:
                _ws08_note(_g, _bad, valid=any(v in _ok for v in _vs))
            for v in dict.fromkeys(_vs):
                if v in _slope_ok and v not in _ok:
                    _ws08_wrong(_g, _f, v, valid=any(x in _ok for x in _vs))
                    _rej_real.append((_f, v))                  
    sel["single_valley_repairs"], sel["multi_valley_facets"] = keep_single, keep_multi
    sel["notch_repairs"] = keep_notch + [m for m in merged.values() if m["valley_ids"]]
    for _k in list(_vpending):
        if _k in merged and merged[_k]["valley_ids"]:
            _vpending[_k]["valid"] = True
    _ws08_flush(list(_vpending))
    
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
    
    
    sel, _cr = claim_authority_after_rejection(sel, _origin, _rej_real)
    for _rc in list(_vrefs_claim) + list(_cr):
        _kf = str(_rc.get("face_id")); _kg = next((g for g in groups if _kf in g), None)
        _key = "+".join(_kg) if _kg is not None else _kf
        held.append(_valley_claim_hold(_rc, _key, _ws08_safe(_rc.get("claim_unattributed"))))
        if _rc.get("no_metal", True):          
            _nv = str(_rc.get("claim_unattributed"))
            sel["selected_valley_ids"] = [x for x in (sel.get("selected_valley_ids", ()) or ()) if str(x) != _nv]
    return sel, held, info


def _ws08_seam_runs(geom: EagleViewGeometry, groups) -> Mapping[str, object]:
    ""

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
    ""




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
    ""


    if not _excluded:
        return
    
    
    
    
    _SCOPING_KEYS = (
        ("single_valley_repairs", "a valley repair", ("face_id",)),
        ("multi_valley_facets", "a multi-valley repair", ("face_id",)),
        ("replaced_facets", "a full replacement", ("face_id",)),
        ("penetration_appurtenance_repairs", "an appurtenance repair", ("host_face_id",)),
        ("user_appurtenance_repairs", "a user appurtenance", ("host_facet_id",)),
        ("notch_repairs", "a notch merge", ("member_face_ids",)),
        ("high_slope_facets", "a high-slope flag", ("face_id",)),
        ("appurtenance_components", "a rain cap", ("host_face_id",)),   
        ("chimney_top_components", "a chimney top", ("host_face_id",)),   
        ("repair_patch_clusters", "a combined repair patch", ("host_face_id",)),   
        ("field_repairs", "a field repair", ("host_face_id",)),                    
        ("field_repair_groups", "a field-repair decision", ("host_face_id",)),     
        ("wall_runs", "a wall-run answer", ("host_face_id",)),                     
        ("low_slope_components", "a shared low-slope object", ("facets",)),        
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
    ""
    geom = parse_eagleview_geometry(xml_text)
    notch_candidates = {tuple(c.source_ids): c for c in emit_merged_slope_candidates(geom)}   
    
    confirmed_selection, _ws08_held, _ws08 = _ws08_canonical_selection(geom, notch_candidates, confirmed_selection)
    _ws08_seam = _ws08_seam_runs(geom, _ws08["groups"])
    shake_measurements = _shake_measurements_from_selection(confirmed_selection)
    
    
    
    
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
    
    
    
    _valley_pairs = {str(c.source_ids[0]): tuple(str(f) for f in c.params.get("bordering_roof_face_ids", ()))
                     for c in emit_valley_candidates(geom)}
    _boundary_valleys = _system_boundary_valley_ids(_valley_pairs, confirmed_selection)

    
    
    
    
    
    
    
    
    
    
    
    
    _high_slope = _high_slope_faces(confirmed_selection)

    active_transitions = _active_transitions(geom, confirmed_selection)
    
    
    
    
    
    
    
    _active_all = list(active_transitions)
    _transition_holds = _held_transitions(geom, confirmed_selection)
    if _transition_holds:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _transition_holds]
    
    
    
    
    _convex_states = _convex_overlap_states(geom, confirmed_selection)
    _convex_released = _convex_overlap_released(geom, confirmed_selection, _convex_states)
    if _convex_released:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _convex_released]
    
    
    
    
    
    _mixed_states = _mixed_transition_states(geom, confirmed_selection)
    _mixed_edges = frozenset(e for e, s in _mixed_states.items() if s.get("eligible"))
    if _mixed_edges:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _mixed_edges]
        _mixed_safe = _mixed_safeguards(geom, confirmed_selection, _mixed_states, _transition_holds)
        if _mixed_safe:
            _transition_holds = {**_transition_holds, **_mixed_safe}
    
    
    
    
    _width_states = _reinforcement_width_states(geom, confirmed_selection, _transition_holds)
    _width_withheld = {e for e, s in _width_states.items() if s["eligible"] and s["status"] != _WIDTH_OK}
    _reinforcement_widths = _threaded_widths(_width_states)        
    if _width_withheld:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _width_withheld]
    
    
    
    
    
    _splice_states = _one_sided_splice_states(geom, confirmed_selection, _transition_holds)
    _splice_withheld = {e for e, s in _splice_states.items() if s["eligible"] and s["status"] != _SPLICE_OK}
    if _splice_withheld:
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _splice_withheld]
    bands_by_face = transition_bands_by_face(geom, confirmed_selection, shake_measurements) if active_transitions else {}
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    for _vid, _band_face, _band_lf, _band_ft in _system_boundary_bands(
            geom, _boundary_valleys, _valley_pairs, confirmed_selection, shake_measurements):
        bands_by_face.setdefault(_band_face, []).append(
            system_boundary_band_for_face(geom, _band_face, _vid, _band_lf, _band_ft, shake_measurements))
    
    
    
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
    
    _excluded = excluded_facets(confirmed_selection)
    _boundary_disclosures: List[SystemBoundaryDisclosure] = []
    
    
    
    
    
    
    
    lsc_validate_shapes(confirmed_selection)
    _refuse_scoped_exclusions(confirmed_selection, _excluded)

    
    
    
    
    
    for _key, _src in (("penetration_appurtenance_repairs", "penetration"), ("user_appurtenance_repairs", "user item")):
        for _it in (confirmed_selection.get(_key, ()) or ()):
            _row = _as_mapping(_it)
            if _chimney_top_category_on_other(_row.get("kind_label"), _row.get("other_category")):
                raise ChimneyTopError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an OTHER item "
                    f"cannot be given the chimney-top category {_row.get('other_category')!r}. A chimney-top part is chosen "
                    f"on its chimney (Page 2, chimney top), never as a separate roof item.")

    
    
    
    
    for _key, _src in (("penetration_appurtenance_repairs", "penetration"), ("user_appurtenance_repairs", "user item")):
        for _it in (confirmed_selection.get(_key, ()) or ()):
            _row = _as_mapping(_it)
            if (str(_row.get("kind_label") or "").strip().upper() == "OTHER"
                    and str(_row.get("other_category") or "").strip().upper() in LOW_SLOPE_CATEGORY_IDS):
                raise LowSlopeComponentError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an Other item "
                    f"cannot carry the shared low-slope category {_row.get('other_category')!r}; a drain, pitch pocket or "
                    f"custom pan is recorded as a shared low-slope object (Page 2), never as an ordinary roof item.")
            
            
            if (str(_row.get("kind_label") or "").strip().upper() == "OTHER"
                    and str(_row.get("other_category") or "").strip().upper() in lsc_b_refused_other_categories()):
                raise LowSlopeComponentError(
                    f"{_src} {_row.get('penetration_face_id') or _row.get('designator') or _row.get('label')}: an Other item "
                    f"cannot carry the scupper / curb category {_row.get('other_category')!r}; a scupper or curb (with its "
                    f"flashing plies and wood nailers) is recorded as a shared low-slope object (Page 2), never as an ordinary "
                    f"roof item.")

    
    
    
    
    
    
    
    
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

    _unsupported: List[UnsupportedOperation] = []   
    for _hf, _hc, _he, _hr in _ws08_held:            
        _unsupported.append(_unsupported_record(geom, _hf, _hc, _he, confirmed_selection, ValueError(_hr), "PHYSICAL_SLOPE"))
    
    
    _valley_states = valley_assembly_states(geom, confirmed_selection, _excluded)
    _valley_lines_q2 = frozenset(l for _vs in _valley_states.values() if _vs.get("mode") == "REPAIR_PICK"
                                 or _vs.get("picks") for l in _vs["line_ids"])
    _valley_details = valley_host_details(_valley_states)
    for item in confirmed_selection.get("single_valley_repairs", ()):  
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        valley_id = str(row["valley_id"])
        _require_valley_borders_face(geom, valley_id, face_id)
        if valley_id in _valley_lines_q2:
            continue                                     
        
        
        
        _claimed_before = set(valley_lf_claimed)
        try:
            valley_lf = _claim_valley_lf_once(geom, valley_id, selected_valley_ids, valley_lf_claimed,
                                              _boundary_valleys)
            affected = _single_valley_area(geom, face_id, valley_id, confirmed_selection)
            _gp = _facet_geometry_profile(face_id, confirmed_selection)
            _sv_edges = _face_edge_contributions(geom, face_id, (valley_id,), str(row.get("label", face_id)), _gp,
                                                 system_id=system_for_facet(face_id, confirmed_selection or {}))   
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
            
            extra_edges=_system_boundary_edges(geom, face_id, (valley_id,), _boundary_valleys,
                                               _valley_pairs, confirmed_selection, shake_measurements),
            geometry_profile=_gp,   
        )
        edge_contribs = _sv_edges
        components.append(_component(row, face_id, "single_valley", "derived", "fully_surfaced", "face, valley event, edges, and valley LF derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"{row.get('label', face_id)}|VALLEY:{valley_id}"))   
        breakdown.append(_breakdown(components[-1]))

    for item in confirmed_selection.get("multi_valley_facets", ()):  
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        valley_ids = tuple(str(v) for v in row.get("valley_ids", ()))
        for valley_id in valley_ids:
            _require_valley_borders_face(geom, valley_id, face_id)
        if valley_ids and all(v in _valley_lines_q2 for v in valley_ids):
            continue                                     
        _claimed_before = set(valley_lf_claimed)   
        try:
            valley_lf = sum(_claim_valley_lf_once(geom, valley_id, selected_valley_ids, valley_lf_claimed,
                                                  _boundary_valleys) for valley_id in valley_ids)
            affected = _multi_valley_union_area(geom, face_id, valley_ids, confirmed_selection, include_child_penetrations=bool(row.get("include_child_penetrations", True)))
            _gp = _facet_geometry_profile(face_id, confirmed_selection)
            _mv_edges = _face_edge_contributions(geom, face_id, valley_ids, str(row.get("label", face_id)), _gp,
                                                 system_id=system_for_facet(face_id, confirmed_selection or {}))   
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
            geometry_profile=_gp,   
        )
        edge_contribs = _mv_edges
        components.append(_component(row, face_id, "multi_valley", "derived", "fully_surfaced", "multi-valley union, edges, and non-duplicated selected valley LF derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    
    
    
    
    
    
    
    
    
    _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
    if _replaced_ids:
        
        
        for _it in (*confirmed_selection.get("single_valley_repairs", ()), *confirmed_selection.get("multi_valley_facets", ())):
            if str(_as_mapping(_it)["face_id"]) in _replaced_ids:
                raise ValueError(f"facet {_as_mapping(_it)['face_id']} is marked for BOTH replacement and repair")
    _ws08_rep_member = {f: g for g in _ws08["replaced_groups"] for f in g}   
    for item in confirmed_selection.get("replaced_facets", ()):
        row = _as_mapping(item)
        face_id = str(row["face_id"])
        if face_id not in geom.roof_faces:
            raise ValueError(f"replaced facet {face_id} is not a roof facet")
        if face_id in _ws08_rep_member:
            continue                                     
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
            
            
            extra_edges=(tuple(_system_boundary_edges(geom, face_id, _facet_valley_ids(geom, face_id),
                                                      _boundary_valleys, _valley_pairs, confirmed_selection,
                                                      shake_measurements))
                         
                         + tuple(Edge("VALLEY", 0.0, 0.0, edge_detail=dict(_vd)) for _vd in _valley_details.get(face_id, ()))),
        )
        edge_contribs = _replacement_edge_contributions(geom, face_id, label)
        components.append(_component(row, face_id, "replacement", "derived", "fully_surfaced",
            "full slope replacement: whole facet net of penetrations, 100% perimeter contact, all valleys fully in scope", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))
    
    
    
    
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

    
    
    
    
    
    
    _appurt_claimed: Dict[str, object] = {}
    
    
    _patch_members: List[Dict[str, object]] = []
    _iws_union: dict = {}   
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()):  
        row = _as_mapping(item)
        penetration_id = str(row["penetration_face_id"])
        host_face_id = str(row.get("host_face_id") or _host_face_for_penetration(geom, penetration_id))
        candidate = _penetration_candidate_from_geom(geom, host_face_id, penetration_id)
        
        
        
        candidate = Candidate(kind=candidate.kind, source_ids=candidate.source_ids, origin=candidate.origin,
            params={**candidate.params, "appurtenance_geometry": appurtenance_zone_geometry(
                candidate.params.get("appurtenance_geometry"), row.get("kind_label", "CHIMNEY"),
                row.get("other_category"))})   
        _rfacets = set()
        for _it in confirmed_selection.get("single_valley_repairs", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("multi_valley_facets", ()): _rfacets.add(str(_as_mapping(_it)["face_id"]))
        for _it in confirmed_selection.get("notch_repairs", ()):
            for _m in _as_mapping(_it).get("member_face_ids", ()): _rfacets.add(str(_m))
        
        
        
        
        
        
        
        _carves = appurtenance_carves(row)
        _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
        try:   
            _zo = {}   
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
        appurt_candidate = _with_iws_coverage(appurt_candidate, geom, host_face_id, candidate, confirmed_selection, _iws_union)   
        iface = build_m1_interface_for_face(
            geom,
            host_face_id,
            confirmed_valley_line_ids=(),
            affected_SF=affected,
            valley_LF_in_scope=0.0,
            confirmed_appurtenance_candidates=(appurt_candidate,),
            shake_measurements=shake_measurements,
            
            
            facet_pitch_tier=_facet_pitch_tier(geom, host_face_id),
            high_slope_user_flag=(str(host_face_id) in _high_slope),
        )
        iface = _with_appurt_iws_facts(iface, appurt_candidate, host_face_id, confirmed_selection)   
        
        edge_contribs, _app_edges = _appurtenance_edge_contributions(geom, host_face_id, _zo.get("zone"), _zo.get("zone_host"),
                                                                     str(row.get("label", host_face_id)), confirmed_selection, shake_measurements)
        if _app_edges is not None:
            iface = replace(iface, edges=_app_edges)
        components.append(_component(row, host_face_id, "penetration_appurtenance", "derived", "fully_surfaced", "host facet, appurtenance footprint, edges, and Appurt payload derived from parser/candidates", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"XML:{penetration_id}"))   
        _patch_members.append({"source": "XML", "marker_id": penetration_id, "host": str(host_face_id),
                               "comp": len(components) - 1, "candidate": candidate})   
        breakdown.append(_breakdown(components[-1]))

    for _user_index, item in enumerate(confirmed_selection.get("user_appurtenance_repairs", ())):  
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
        
        
        
        _carves = appurtenance_carves(row)
        _replaced_ids = {str(_as_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", ())}
        try:   
            _zo = {}   
            affected = _claim_appurtenance_union_area(_appurt_claimed, geom, host_face_id, candidate, confirmed_selection, _carves, _replaced_ids, _rfacets, zone_out=_zo)
        except NotImplementedError as _e:
            _unsupported.append(_unsupported_record(geom, host_face_id, "user_appurtenance",
                                                    f"APPURTENANCE {row.get('designator') or row.get('label') or 'user'} "
                                                    f"(deduped against a refused repair zone on its host)",
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        
        
        
        
        
        _ugroup = _user_appurtenance_group(row, _user_index)
        appurt_candidate = _with_appurtenance_label(candidate, str(row.get("kind_label", "OTHER")), _ugroup, row.get("contacted"), row.get("size_class"), carves=_carves, other_label=row.get("other_label"), other_category=row.get("other_category"),
            operation=(row.get("operation") or row.get("skylight_operation") or row.get("power_vent_operation")),
            host_replaced=str(host_face_id) in _replaced_ids,
            shared_edge_ft=_group_shared_edge_ft(geom, row, None, host_face_id, confirmed_selection, user_index=_user_index))
        appurt_candidate = _with_iws_coverage(appurt_candidate, geom, host_face_id, candidate, confirmed_selection, _iws_union)   
        iface = build_m1_interface_for_face(
            geom,
            host_face_id,
            confirmed_valley_line_ids=(),
            affected_SF=affected,
            valley_LF_in_scope=0.0,
            confirmed_appurtenance_candidates=(appurt_candidate,),
            shake_measurements=shake_measurements,
            
            
            facet_pitch_tier=_facet_pitch_tier(geom, host_face_id),
            high_slope_user_flag=(str(host_face_id) in _high_slope),
        )
        iface = _with_appurt_iws_facts(iface, appurt_candidate, host_face_id, confirmed_selection)   
        
        edge_contribs, _app_edges = _appurtenance_edge_contributions(geom, host_face_id, _zo.get("zone"), _zo.get("zone_host"),
                                                                     str(row.get("label", row.get("designator", host_face_id))), confirmed_selection, shake_measurements)
        if _app_edges is not None:
            iface = replace(iface, edges=_app_edges)
        components.append(_component(row, host_face_id, "user_appurtenance", "derived", "fully_surfaced", "host facet and user-entered appurtenance footprint supplied by confirmed selection", iface, edge_contribs, confirmed_selection=confirmed_selection, source_id=f"USER:{row.get('designator') or row.get('label') or ''}#{_user_index}"))   
        _patch_members.append({"source": "USER", "marker_id": str(row.get("designator") or row.get("label") or f"user#{_user_index}"),
                               "host": str(host_face_id), "comp": len(components) - 1,
                               "candidate": candidate})   
        breakdown.append(_breakdown(components[-1]))

    for item in confirmed_selection.get("notch_repairs", ()):  
        row = _as_mapping(item)
        member_face_ids = tuple(str(v) for v in row["member_face_ids"])
        candidate = _require_notch_candidate(notch_candidates, member_face_ids)
        
        
        _nid = "+".join(member_face_ids)
        _claimed_before = set(valley_lf_claimed)
        try:
            _gp = _geometry_profile_for_facets(member_face_ids, confirmed_selection, shake_measurements,
                                              f"module2_assembly: the notch merge {_nid}")
        except Exception as _e:
            from project_config import ProjectConfigError as _PCE   
            if not isinstance(_e, (_RegistryWiringError, _PCE)):
                raise
            _unsupported.append(_unsupported_record(geom, _nid, "notch", "NOTCH MERGE " + _nid,
                                                    confirmed_selection, _e, "SYSTEM_BOUNDARY"))
            continue
        try:
            iface, edge_contribs = _build_m1_interface_for_notch(geom, candidate, selected_valley_ids, valley_lf_claimed, str(row.get("label", _nid)), confirmed_selection=confirmed_selection, override_valley_ids=row.get("valley_ids"), shake_measurements=shake_measurements, boundary_valleys=_boundary_valleys, geometry_profile=_gp)
            if tuple(sorted(member_face_ids, key=_id_sort_key)) in _ws08["groups"]:
                
                
                _gk = tuple(sorted(member_face_ids, key=_id_sort_key))
                iface = replace(iface, facet_pitch_tier=_facet_pitch_tier(geom, _gk[0]), high_slope_user_flag=(_gk in _ws08["high_groups"]))
        except NotImplementedError as _e:
            valley_lf_claimed.clear(); valley_lf_claimed.update(_claimed_before)
            _unsupported.append(_unsupported_record(geom, _nid, "notch", "NOTCH VALLEY " + _nid,
                                                    confirmed_selection, _e, "PACKAGE_REFUSED"))
            continue
        components.append(_component(row, "+".join(member_face_ids), "notch", "derived", "fully_surfaced", "merged facet, notch polygon, RIDGE anchor, VALLEY events, and edges derived from notch candidate", iface, edge_contribs, confirmed_selection=confirmed_selection))
        breakdown.append(_breakdown(components[-1]))

    
    
    
    
    
    _splice_safe = _splice_safeguards(geom, confirmed_selection, _splice_states, _transition_holds, components)
    if _splice_safe:
        _transition_holds = {**_transition_holds, **_splice_safe}
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _splice_safe]
        _width_states = _reinforcement_width_states(geom, confirmed_selection, _transition_holds)
        _width_withheld = {e for e, s in _width_states.items() if s["eligible"] and s["status"] != _WIDTH_OK}
        _reinforcement_widths = _threaded_widths(_width_states)
        active_transitions = [t for t in active_transitions if str(t.edge_id) not in _width_withheld]
    _splice_kwargs = _splice_transition_kwargs(_splice_states, _transition_holds)
    
    
    
    _convex_safe = _convex_safeguards(confirmed_selection, _convex_states, _transition_holds)
    if _convex_safe:
        _transition_holds = {**_transition_holds, **_convex_safe}
    _convex_scope = _convex_scope_runs(geom, _convex_states, _transition_holds)
    _mixed_scope = _mixed_scope_runs(geom, _mixed_states, _transition_holds) if _mixed_edges else []   
    
    
    
    
    for _eid in sorted(_transition_holds, key=_id_sort_key):
        _h = _transition_holds[_eid]
        
        
        _unsupported.append(_unsupported_record(
            geom, f"{_h['face_a_id']}+{_h['face_b_id']}", "transition",
            f"TRANSITION {_eid}" + (f": {_h['hold']}" if _h.get("hold") else ""), confirmed_selection,
            ValueError(_h["reason"]), _h["kind"]))

    
    
    
    
    
    
    
    
    valley_threaded_faces = set()
    for item in confirmed_selection.get("single_valley_repairs", ()):  
        valley_threaded_faces.add(str(_as_mapping(item)["face_id"]))
    for item in confirmed_selection.get("multi_valley_facets", ()):    
        valley_threaded_faces.add(str(_as_mapping(item)["face_id"]))

    
    
    
    
    
    _replaced_band_ids = {str(_as_mapping(_it)["face_id"])
                          for _it in confirmed_selection.get("replaced_facets", ())}

    for face_id, bands in sorted(bands_by_face.items()):
        if face_id in valley_threaded_faces:
            continue                                   
        if str(face_id) in _replaced_band_ids:
            continue                                   
        engine_face = geom.engine_facet(face_id)
        pens = _penetrations_with_user_footprints(geom, confirmed_selection, face_id)
        apps = _confirmed_appurtenance_geometries_for_face(geom, confirmed_selection, face_id)
        
        
        
        
        _facet_sys = system_for_facet(face_id, confirmed_selection)
        _band_gp = _facet_geometry_profile(face_id, confirmed_selection)   
        _p0, area_without = affected_area(
            engine_face.facet, [], appurtenances=apps, penetrations=pens,
            shake_measurements=_band_gp, facet_system_id=_facet_sys)
        _p1, area_with = affected_area(
            engine_face.facet, [], appurtenances=apps, penetrations=pens,
            shake_measurements=_band_gp, transition_bands=engine_bands(bands),
            facet_system_id=_facet_sys)
        net_area = max(0.0, float(area_with) - float(area_without))   

        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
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

    
    
    
    
    
    
    transition_scope_lines: tuple = ()
    _convex_echo_lines: dict = {}                                       
    _mixed_echo_lines: dict = {}                                        
    if active_transitions or _convex_scope or _mixed_scope:
        selected_ids = set(selected_transition_repairs(confirmed_selection))
        metal_facts = transition_metal_facts(confirmed_selection)      
        path_r_ids = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}   
        valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
        transitions_for_scope = [
            Transition(
                contact_LF=transition_contact_lf(geom, t, valley_ids, confirmed_selection),   
                edge_total_LF=float(t.edge_total_LF),
                selected=t.edge_id in selected_ids,
                metal=metal_facts.get(str(t.edge_id)),               
                replaced=t.edge_id in path_r_ids,                    
                reinforcement_width_in=_reinforcement_widths.get(str(t.edge_id)),   
                **_splice_kwargs.get(str(t.edge_id), {}),                
            )
            for t in active_transitions
        ] + [_tr for _run, _tr, _sys in _convex_scope] \
          + [_tr for _run, _tr, _sys in _mixed_scope]                   
        
        
        
        
        _trans_sys = [system_for_facets((t.face_a_id, t.face_b_id), confirmed_selection,
                                        f"module2_assembly: the roof-level transition {t.edge_id}")
                      for t in active_transitions] + [_sys for _run, _tr, _sys in _convex_scope] \
            + [_sys for _run, _tr, _sys in _mixed_scope]                
        _trans_groups: Dict[str, List[Transition]] = {}
        for _sys, tr in zip(_trans_sys, transitions_for_scope):
            _trans_groups.setdefault(_sys, []).append(tr)
        transition_scope_lines = tuple(
            l for _sys, _trs in _trans_groups.items()
            for l in roof_system(_sys).expand_scope(M1Interface(transitions=_trs, measured_profile=shake_measurements),
                                                    repair_factor=1.0))
        
        
        
        
        _per_transition_lines = [
            (t, tr, tuple(roof_system(_sys).expand_scope(M1Interface(transitions=[tr], measured_profile=shake_measurements),
                                                         repair_factor=1.0)))
            for t, tr, _sys in zip(list(active_transitions) + [_run for _run, _tr, _s in _convex_scope]
                                   + [_run for _run, _tr, _s in _mixed_scope],                       
                                   transitions_for_scope, _trans_sys)]
        _flash_edges = [t for t, _tr, _ls in _per_transition_lines
                        if any(l.category_id == "TRANSITION_FLASH" for l in _ls)
                        and getattr(_tr, "mixed_mode", None) is None]   
        _splice_echo_lines = {str(t.edge_id): [[l.category_id, l.item, l.qty, l.unit] for l in _ls
                                               if l.category_id in SPLICE_LINE_CATEGORIES]
                              for t, _tr, _ls in _per_transition_lines if getattr(_tr, "splice_lead", False)}
        
        
        _convex_echo_lines = _convex_lines_checked(_per_transition_lines)
        _mixed_echo_lines = _mixed_lines_checked(_per_transition_lines)   
    else:
        _flash_edges = []
        _splice_echo_lines = {}

    
    
    
    
    
    _fr_any = bool(confirmed_selection.get(FIELD_REPAIRS_KEY) or confirmed_selection.get(FIELD_REPAIR_GROUPS_KEY))
    _lt_any = bool(confirmed_selection.get(LOCAL_TRANSITION_REPAIRS_KEY))       
    _fr_eligible = (_eligible_patch_members(geom, confirmed_selection, components, _patch_members) if (_fr_any or _lt_any)
                    else {})
    _lt_components = components                         
    components, _pending_confirmations, _repair_patch_clusters = _repair_patch_step(
        geom, confirmed_selection, components, _patch_members)
    
    
    
    _fr_lines, _fr_pending, _fr_unsupported, _fr_echo, _fr_group_echo = _field_repair_step(
        geom, confirmed_selection, _fr_eligible, _repair_patch_clusters)
    if _fr_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_fr_pending)
    _unsupported.extend(_fr_unsupported)
    
    
    
    _lt_lines, _lt_pending, _lt_unsupported, _lt_echo = _localized_transition_step(
        geom, confirmed_selection, _lt_components, _fr_eligible, _repair_patch_clusters, _splice_states)
    if _lt_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_lt_pending)
    _unsupported.extend(_lt_unsupported)
    
    
    
    _wall_lines, _wall_pending, _wall_unsupported, _wall_echo, _wall_superseded = _wall_assembly_step(
        geom, confirmed_selection, _excluded)
    if _wall_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_wall_pending)
    _unsupported.extend(_wall_unsupported)
    
    
    
    _pbt_pending, _pbt_echo = _pitch_break_step(geom, confirmed_selection, _active_all, _transition_holds, _width_states,
                                                _splice_states, _splice_echo_lines,
                                                convex_scope=_convex_scope, convex_lines=_convex_echo_lines,   
                                                mixed_states=_mixed_states, mixed_lines=_mixed_echo_lines,     
                                                mixed_receipts=_issued_run_receipts(transition_scope_lines))   
    if _pbt_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_pbt_pending)
    
    

    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    all_edge_contribs: List[EdgeContribution] = []
    for comp in components:
        
        if comp.edge_contributions:
            _csys = system_for_facet(comp.face_id, confirmed_selection)
            all_edge_contribs.extend(replace(c, system_id=_csys) for c in comp.edge_contributions)

    
    
    _unsupported.extend(_native_parapet_holds(geom, xml_text, components, confirmed_selection, _wall_echo))
    
    
    
    
    
    _edge_filter_holds = ({**{e: {"kind": SYSTEM_BOUNDARY} for e in _mixed_edges}, **_transition_holds} if _mixed_edges
                          else _transition_holds)
    all_edge_contribs = _held_boundary_edge_filter(all_edge_contribs, _edge_filter_holds)
    deduped_edge_contribs = _dedupe_edge_contributions(all_edge_contribs)
    deduped_edges = [Edge(c.edge_type, c.contact_LF, c.edge_total_LF) for c in deduped_edge_contribs]
    
    
    
    
    
    _valley_pending, _valley_unsupported, _valley_echo = _valley_assembly_step(geom, confirmed_selection, _valley_states,
                                                                               components)
    if _valley_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_valley_pending)
    _unsupported.extend(_valley_unsupported)
    _edge_pending, _edge_unsupported, _edge_details, _app_echo, _edge_echo = _edge_assembly_step(
        geom, confirmed_selection, _excluded, deduped_edge_contribs, _wall_echo, _pbt_echo,
        valley_echo=_valley_echo)                                                   
    if _edge_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_edge_pending)
    _unsupported.extend(_edge_unsupported)
    
    
    
    
    _ls_lines, _ls_pending, _ls_unsupported, _ls_echo = _layer_stack_step(
        geom, confirmed_selection, _excluded, components,
        (tuple(_fr_echo) + tuple({"host_face_id": f} for e in _lt_echo for f in (e["lower_face_id"], e["upper_face_id"]) if f)
         if _lt_echo else _fr_echo),                    
        _repair_patch_clusters)
    if _ls_pending:
        _pending_confirmations = list(_pending_confirmations) + list(_ls_pending)
    _unsupported.extend(_ls_unsupported)
    
    
    
    
    
    
    
    
    _lsc_lines, _lsc_holds, _lsc_echo, _lsc_attrib, components = _low_slope_component_step(
        geom, confirmed_selection, components, _patch_members, xml_text, _wall_echo, _edge_echo, _repair_patch_clusters)
    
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
                    continue                
                _seen_appurt_groups.add(key)
            non_edge_lines.append(line)
    
    
    edge_scope_lines = _edge_lines_with_ridge_vents(_ws08_join_seam_runs(deduped_edge_contribs, geom, _ws08_seam,   
                                                        keep_ids=frozenset(_ridge_vents(confirmed_selection)) | frozenset(_edge_details or {})
                                                        | frozenset(_wall_superseded or ())),
                                                    _ridge_vents(confirmed_selection),
                                                    edge_details=_edge_details,               
                                                    superseded=frozenset(_wall_superseded))   
    
    
    
    
    eave_iws_lines: List[Tuple[str, ScopeLine]] = []                     
    _eave_by_building: List[Tuple[str, ScopeLine]] = []
    eave_iws_meta = None
    _held: List[HeldOperation] = []
    if _eave_iws_basis:
        
        
        
        
        
        
        
        
        
        
        
        
        _buildings = {str(getattr(f, "structure_id", "") or "") for f in geom.roof_faces.values()}
        _edge_buildings: Dict[str, set] = {}
        for _f in geom.roof_faces.values():
            for _lid in _f.line_ids:
                _edge_buildings.setdefault(str(_lid), set()).add(str(getattr(_f, "structure_id", "") or ""))
        from manual_carrier_entry import building_labels      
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
                    "structure_id": _esid, "system_id": _esys,                   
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
                    reason=(f"eave ice & water was chosen for this claim, but these {_eave_lf} LF of eave "
                            f"{f'on {_building_words(_building_label, _esid)} ' if len(_buildings) > 1 else ''}belong to "
                            f"facets whose covering has no eave ice & water rule in FRAME. Another covering's rule is never "
                            f"borrowed, and nothing was counted for these eaves. On page 2, clear the eave ice & water choice, or take "
                            f"these facets out of the work.")))
        if len(_buildings) > 1:                    
            _eave_by_building = eave_iws_lines
        if len(_billed_meta) == 1:
            eave_iws_meta = _billed_meta[0]
        elif _billed_meta:   
            eave_iws_meta = {"entries": tuple(_billed_meta)}
    
    
    _component_lines = _jack_component_lines(geom, confirmed_selection)
    
    _component_lines = [*_component_lines, *_chimney_top_lines(geom, confirmed_selection)]
    
    
    _component_lines = [*_component_lines, *_fr_lines]
    
    
    _component_lines = [*_component_lines, *_lt_lines]
    
    
    _component_lines = [*_component_lines, *_wall_lines]
    
    
    _component_lines = [*_component_lines, *_ls_lines]
    
    
    _component_lines = [*_component_lines, *_lsc_lines]
    aggregated = _aggregate_lines([*non_edge_lines, *edge_scope_lines, *transition_scope_lines,
                                   *(l for _sid, l in eave_iws_lines),
                                   *(l for _sid, l in _component_lines)])
    _beside = [*_beside_rows("*", "EDGE", edge_scope_lines),                                         # ANDINT3 N4
               *_beside_rows("*", "OTHER", [*transition_scope_lines, *(l for _sid, l in eave_iws_lines), *(l for _sid, l in _component_lines)])]
    aggregated_by_structure = _aggregate_by_structure(geom, components, confirmed_selection, active_transitions,
                                                      component_lines=[*_eave_by_building, *_component_lines],   
                                                      transition_holds=_edge_filter_holds,  
                                                      superseded=_wall_superseded,          
                                                      reinforcement_widths=_reinforcement_widths,   
                                                      splice_kwargs=_splice_kwargs,                 
                                                      convex_scope=_convex_scope,                   
                                                      mixed_scope=_mixed_scope,                     
                                                      edge_details=_edge_details,                   
                                                      beside=_beside)                               # ANDINT3 N4
    _facet_counts: MutableMapping[str, int] = {}
    for _f in geom.roof_faces.values():
        _facet_counts[(getattr(_f, "structure_id", "") or "")] = _facet_counts.get((getattr(_f, "structure_id", "") or ""), 0) + 1
    structure_facet_counts = tuple(sorted(_facet_counts.items(), key=lambda kv: _struct_sort_key(kv[0])))
    raw_total = sum(comp.iface.affected_SF for comp in components)
    display_total = round(sum(round(comp.iface.affected_SF, 1) for comp in components), 1)
    _repl = tuple(c.label for c in components if c.component_type == "replacement")
    
    _rep = tuple(c.label for c in components if c.component_type in ("single_valley", "multi_valley", "notch"))
    
    
    
    _aff_by_struct: MutableMapping[str, float] = {}
    _repl_by_struct: MutableMapping[str, List[str]] = {}
    _rep_by_struct: MutableMapping[str, List[str]] = {}
    for c in components:
        sid = _structure_of_face(geom, c.face_id)
        _aff_by_struct[sid] = _aff_by_struct.get(sid, 0.0) + float(c.iface.affected_SF)
        if c.component_type == "replacement":
            _repl_by_struct.setdefault(sid, []).append(c.label)
        elif c.component_type in ("single_valley", "multi_valley", "notch"):   
            _rep_by_struct.setdefault(sid, []).append(c.label)
    
    
    for _csid, _l in _component_lines:
        _aff_by_struct.setdefault(_csid, 0.0)
    structure_affected_SF = tuple(sorted(_aff_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    
    
    
    _aff_by_sys: MutableMapping[str, List[float]] = {}
    _aff_by_struct_sys: MutableMapping[str, MutableMapping[str, float]] = {}
    for _ci, c in enumerate(components):
        
        
        _mats = {l.material_profile_id for l in c.scope_lines} | _lsc_attrib.get(_ci, frozenset())
        _sysid = next(iter(_mats)) if len(_mats) == 1 and None not in _mats else ""
        if not _sysid and not float(c.iface.affected_SF):
            continue                                     
        _sid = _structure_of_face(geom, c.face_id)
        _aff_by_sys.setdefault(_sysid, []).append(c.iface.affected_SF)
        _ss = _aff_by_struct_sys.setdefault(_sid, {})
        _ss[_sysid] = _ss.get(_sysid, 0.0) + float(c.iface.affected_SF)
    system_affected_SF = tuple(sorted((k, float(sum(v))) for k, v in _aff_by_sys.items()))
    structure_system_affected_SF = tuple((sid, tuple(sorted(v.items())))
                                         for sid, v in sorted(_aff_by_struct_sys.items(), key=lambda kv: _struct_sort_key(kv[0])))
    replacement_facets_by_structure = tuple((sid, tuple(v)) for sid, v in sorted(_repl_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    repair_facets_by_structure = tuple((sid, tuple(v)) for sid, v in sorted(_rep_by_struct.items(), key=lambda kv: _struct_sort_key(kv[0])))
    
    
    
    
    
    
    _valley_lf_billed = round(float(sum(l.qty for l in aggregated if l.category_id == "VALLEY_METAL")), 2)
    
    
    
    
    _replaced = replaced_face_ids(confirmed_selection)
    
    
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
        components=tuple(_with_measured_building(geom, c) for c in components),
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
        field_by_building=field_by_building_display(aggregated_by_structure, structure_facet_counts),      
        building_names=measured_building_names(aggregated_by_structure, structure_facet_counts),           
        field_covering=tuple(field_by_system_display(SimpleNamespace(aggregated_scope=aggregated))),        
        structure_facet_counts=structure_facet_counts,
        structure_affected_SF=structure_affected_SF,
        system_affected_SF=system_affected_SF,
        structure_system_affected_SF=structure_system_affected_SF,
        replacement_facets_by_structure=replacement_facets_by_structure,
        repair_facets_by_structure=repair_facets_by_structure,
        eave_iws=eave_iws_meta,
        two_facet_operations=tuple(two_facet_votes),
        system_boundary_disclosures=tuple(_boundary_disclosures),
        unsupported_operations=tuple(_unsupported),   
        held_operations=tuple(_held),                  
        pending_confirmations=tuple(_pending_confirmations),   
        repair_patch_clusters=tuple(_repair_patch_clusters),   
        field_repairs=_fr_echo,                                 
        field_repair_groups=_fr_group_echo,                     
        wall_runs=_wall_echo,                                   
        pitch_break_transitions=_pbt_echo,                      
        application_methods=_app_echo,                          
        edge_assemblies=_edge_echo,                             
        valley_assemblies=_valley_echo,                         
        layer_stacks=_ls_echo,                                  
        localized_transition_repairs=_lt_echo,                  
        low_slope_components=_lsc_echo,                         
        low_slope_holds=tuple(_lsc_holds),                      
        face_structures=tuple(sorted((str(f), _structure_of_face(geom, f)) for f in geom.roof_faces)),   # ANDINT1 N5
        billed_rows=tuple((str(sid), tuple(billed_row(l) for l in lines)) for sid, lines in (("*", aggregated), *aggregated_by_structure)),   # ANDINT2 F2
        billed_beside=tuple(_beside),                                                                    # ANDINT3 N4
    )















REPAIR_PATCH_CLUSTERS_KEY = "repair_patch_clusters"
REPAIR_PATCH_OPERATION = "combined_repair_patch"
REPAIR_PATCH_CLUSTER_ROW_KEYS = frozenset(("cluster_id", "host_face_id", "members", "x", "y", "width", "height"))
REPAIR_PATCH_MEMBER_KEYS = frozenset(("source", "marker_id"))
REPAIR_PATCH_OVERLAP = "REPAIR_PATCH_OVERLAP"
REPAIR_PATCH_RECONFIRM = "REPAIR_PATCH_RECONFIRM"
REPAIR_PATCH_CROSS_FACET = "REPAIR_PATCH_CROSS_FACET"
_OVERLAP_MIN_SF = 1e-6      
_COVER_TOL_FT = 1e-6        


REPAIR_PATCH_BOUNDARY = "REPAIR_PATCH_BOUNDARY"
_BOUNDARY_TOL_FT = 0.01     


class RepairPatchClusterError(ValueError):
    ""




def _rect_box(poly):
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return (min(xs), min(ys), max(xs), max(ys))


def _box_area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _box_intersection(b1, b2):
    return _box_area((max(b1[0], b2[0]), max(b1[1], b2[1]), min(b1[2], b2[2]), min(b1[3], b2[3])))


def _box_union_area(boxes):
    ""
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
    ""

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
    ""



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
    ""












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






















def _clip_polygon_to_box(poly, box):
    ""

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
    ""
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
    ""



    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(str(host_face_id)).facet]
    a = float(allowance_ft)
    mx, my = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    core = (min(box[0] + a, mx), min(box[1] + a, my), max(box[2] - a, mx), max(box[3] - a, my))   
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
    ""


    hosts = sorted({str(m["host"]) for m in eligible.values()}, key=_id_sort_key)
    if len(hosts) < 2:
        return []
    out, done = [], set()
    for cand in emit_notch_candidates(geom):
        members_faces = {str(v) for v in cand.params.get("member_face_ids", ())}
        group = [m for m in eligible.values() if str(m["host"]) in members_faces]
        if len({str(m["host"]) for m in group}) < 2:
            continue
        
        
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

















REPAIR_PATCH_OPENING = "REPAIR_PATCH_OPENING"
_OPENING_MIN_SF = 1e-9


def _host_opening_polygons(geom, host):
    ""

    pens = list(geom.engine_facet(str(host)).penetrations)
    kids = [c for c in getattr(geom.faces[str(host)], "children", ()) or ()
            if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
    return [(str(kids[i]) if i < len(kids) else f"opening#{i + 1}", [(float(p[0]), float(p[1])) for p in pen])
            for i, pen in enumerate(pens)]


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_meet(a, b, c, d):
    ""
    o1, o2, o3, o4 = _orient(a, b, c), _orient(a, b, d), _orient(c, d, a), _orient(c, d, b)
    if ((o1 > 0 and o2 < 0) or (o1 < 0 and o2 > 0)) and ((o3 > 0 and o4 < 0) or (o3 < 0 and o4 > 0)):
        return True

    def on(p, q, r):
        return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])
    return ((o1 == 0 and on(a, b, c)) or (o2 == 0 and on(a, b, d)) or (o3 == 0 and on(c, d, a))
            or (o4 == 0 and on(c, d, b)))


def _opening_polygon_problem(poly):
    ""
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
    ""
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
    ""
    app = dict(cand.params.get("appurtenance_geometry") or {})
    cx, cy = float(app.get("cx")), float(app.get("cy"))
    w, h = app.get("w"), app.get("h")
    if w is None or h is None or str(app.get("kind")) == "point":
        return (cx, cy, cx, cy)
    return (cx - float(w) / 2.0, cy - float(h) / 2.0, cx + float(w) / 2.0, cy + float(h) / 2.0)


def _point_in_or_on_polygon(q, poly):
    ""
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
    ""
    if fb[0] == fb[2] and fb[1] == fb[3]:
        return box[0] <= fb[0] <= box[2] and box[1] <= fb[1] <= box[3]
    return _box_intersection(box, fb) > _OPENING_MIN_SF


def _same_boundary(p, q):
    ""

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
    ""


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
    ""


    tq = _triangulate_simple(q)
    if tq is None:
        return None
    pb = _clip_polygon_to_box(p, box)
    if len(pb) < 3:
        return 0.0
    return float(sum(_shoelace(_clip_polygon_to_convex(pb, t)) for t in tq))


def repair_patch_opening_basis(geom, confirmed_selection, host, box, member_keys, eligible=None):
    ""



    import math
    host = str(host)
    gross = _box_area(box)
    members = {(str(s), str(m)) for s, m in member_keys}
    member_ids = {m for _s, m in members}
    problems, openings = [], []
    sel = confirmed_selection or {}
    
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
        except Exception:   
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
                problems.append(f"opening {pid} {why}")       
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
    
    
    
    
    groups = []                                   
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
    comp = list(range(n_g))                       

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
    kept = []                                     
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
    ""
    eligible = _eligible_patch_members(geom, confirmed_selection, components, patch_members)
    rows = validated_repair_patch_clusters(geom, confirmed_selection, eligible=eligible, components=components,
                                           patch_members=patch_members)
    if not eligible and not rows:
        return list(components), [], []
    pending: List[PendingConfirmation] = []
    cluster_out: List[Mapping[str, object]] = []
    disp = lambda k: str(k[1])
    billable = []       
    reconfirm_keys = set()
    opening_basis = {}  
    for row, meta, problems in rows:
        
        
        
        
        
        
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
                   if _ob.get("status") == "DEDUCT" else {})       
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
        
        
        _ob = opening_basis.get(row["cluster_id"]) or {}
        if _ob.get("status") in ("DEDUCT", "HOLD"):
            cluster_out[-1].update({
                "opening_deduction_SF": round(_ob["deduction_SF"], 4),
                "net_SF": round(_ob["net_SF"], 4) if _ob["status"] == "DEDUCT" else None,
                "openings": [[o, round(a, 4)] for o, a in _ob["openings"]],
                "opening_hold": _ob["status"] == "HOLD"})
    return comps, pending, cluster_out




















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

FIELD_REPAIR_SUITABILITY_UNCONFIRMED = "FIELD_REPAIR_SUITABILITY_UNCONFIRMED"
FIELD_REPAIR_NOT_SUITABLE = "FIELD_REPAIR_NOT_SUITABLE"
FIELD_REPAIR_BASE_OVERLAP = "FIELD_REPAIR_BASE_OVERLAP"
FIELD_REPAIR_CAP_OVERLAP = "FIELD_REPAIR_CAP_OVERLAP"
FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP = "FIELD_REPAIR_FULL_DEPTH_CAP_OVERLAP"
FIELD_REPAIR_RECONFIRM = "FIELD_REPAIR_RECONFIRM"

FIELD_REPAIR_AT_EDGE = "FIELD_REPAIR_AT_EDGE"
FIELD_REPAIR_VALLEY = "FIELD_REPAIR_VALLEY"
FIELD_REPAIR_CROSS_FACET = "FIELD_REPAIR_CROSS_FACET"
FIELD_REPAIR_SYSTEM = "FIELD_REPAIR_SYSTEM"
FIELD_REPAIR_PENETRATION_OVERLAP = "FIELD_REPAIR_PENETRATION_OVERLAP"
FIELD_REPAIR_OPENING_OVERLAP = "FIELD_REPAIR_OPENING_OVERLAP"
FIELD_REPAIR_MIXED_OVERLAP = "FIELD_REPAIR_MIXED_OVERLAP"

FR_BILLED, FR_HELD, FR_INCLUDED = "BILLED", "HELD", "INCLUDED_IN_REPLACEMENT"
FR_MOOT = "MOOT"
FR_ACCEPTED = "ACCEPTED"     


_FIELD_REPAIR_VALLEY_BAND_FT = 1.5


FIELD_REPAIR_MIXED_CAP_UNIT = "MIXED_CAP_ONLY"
_FR_TOL_FT = 0.01           
_FR_COPLANAR_EDGE_TYPES = ("HIDDEN",)   


class FieldRepairError(ValueError):
    ""




def _fr_box_xywh(x, y, w, h):
    return (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0)


def _fr_contains(outer, inner):
    return (outer[0] <= inner[0] + _COVER_TOL_FT and outer[1] <= inner[1] + _COVER_TOL_FT
            and outer[2] >= inner[2] - _COVER_TOL_FT and outer[3] >= inner[3] - _COVER_TOL_FT)


def _fr_layer_boxes(layers):
    ""
    out = [("removal", b) for b in layers.get("removals", ())]
    if layers.get("base") is not None:
        out.append(("base", layers["base"]))
    out.append(("cap", layers["cap"]))
    return out


def _fr_seg_hits_box(a, b, box):
    ""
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
    ""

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
        except Exception:   
            pass
        out.append((name, box))
    return out


def _fr_touches(box, target):
    ""
    if target[2] - target[0] <= 0 or target[3] - target[1] <= 0:
        return box[0] < target[0] < box[2] and box[1] < target[1] < box[3]
    return _box_intersection(box, target) > _OVERLAP_MIN_SF


def _fr_physical_holds(geom, host, layers, ctx):
    ""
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
    ""


    cs = confirmed_selection or {}
    if not cs.get(FIELD_REPAIRS_KEY) and not cs.get(FIELD_REPAIR_GROUPS_KEY):
        return [], [], [], (), ()
    rows = _fr_validate_rows(geom, cs)
    groups = _fr_validate_groups(geom, cs, rows)
    replaced = replaced_face_ids(cs)
    pending: List[PendingConfirmation] = []
    unsupported: List[UnsupportedOperation] = []
    lines: List[Tuple[str, ScopeLine]] = []
    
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
        except Exception as exc:   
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
    
    used_groups, group_status, group_holds, group_units = set(), {}, {}, {}
    comp_pending = []   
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
        
        for a in fd:
            for b in cap:
                if any(_box_intersection(x, y) > _OVERLAP_MIN_SF for _r1, x in _fr_layer_boxes(live[a]["layers"])
                       for _r2, y in _fr_layer_boxes(live[b]["layers"])):
                    for k, o in ((a, b), (b, a)):
                        _ow = live[o]["type"].lower().replace("_", " ")
                        live[k]["holds"].append((FIELD_REPAIR_MIXED_OVERLAP, f"it overlaps {o} ({_ow})"))
        
        units = []   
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
            group_status[gid] = FR_MOOT      
            continue
        group_status[gid] = FR_HELD
        group_holds.setdefault(gid, []).append((FIELD_REPAIR_RECONFIRM, (
            f"this {g['decision'].lower().replace('_', ' ')} decision no longer matches the repairs whose layers overlap "
            f"now ({', '.join(mem)} changed or moved); remove it and decide again")))
    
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
    ""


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

































LOCAL_TRANSITION_REPAIRS_KEY = "localized_transition_repairs"
LT_REMOVAL_LAYERS = ("base", "cap", "strip")         
LT_REMOVAL_FIELDS = tuple(f"{l}_cut_{k}" for l in LT_REMOVAL_LAYERS for k in ("s0", "s1", "d0", "d1"))
LT_FACT_FIELDS = ("s0", "s1", "d0", "d1") + LT_REMOVAL_FIELDS + ("strip_s0", "strip_s1", "strip_width_in",
                                                                  "existing_strip_width_in")
LOCAL_TRANSITION_ROW_KEYS = frozenset(("repair_id", "edge_id") + LT_FACT_FIELDS + ("confirmation",))
LOCAL_TRANSITION_CONFIRMATION_KEYS = frozenset(("binding", "assembly_known", "strip_disturbed", "retained_suitable",
                                                "interfaces_sufficient"))
LOCAL_TRANSITION_OPERATION = "localized_transition_repair_scope"
LOCAL_TRANSITION_UNCONFIRMED = "FIELD_REPAIR_LOCAL_UNCONFIRMED"     
LOCAL_TRANSITION_STALE = "FIELD_REPAIR_LOCAL_STALE"                 
LOCAL_TRANSITION_FIT = "LOCAL_TRANSITION_FIT"
LOCAL_TRANSITION_INTERFERENCE = "LOCAL_TRANSITION_INTERFERENCE"
LOCAL_TRANSITION_DUPLICATE = "LOCAL_TRANSITION_DUPLICATE"
LOCAL_TRANSITION_HIGH = "LOCAL_TRANSITION_HIGH"
LOCAL_TRANSITION_ASSEMBLY = "LOCAL_TRANSITION_ASSEMBLY"
LOCAL_TRANSITION_NOT_DISTURBED = "LOCAL_TRANSITION_NOT_DISTURBED"
LOCAL_TRANSITION_RETAINED_UNSUITABLE = "LOCAL_TRANSITION_RETAINED_UNSUITABLE"
LOCAL_TRANSITION_INTERFACE = "LOCAL_TRANSITION_INTERFACE"   
LT_BILLED, LT_PENDING, LT_STALE, LT_HELD = "BILLED", "PENDING", "STALE", "HELD"
_LT_WIDTH_RANGE_IN = (12.0, 18.0)       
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
    ""



def _lt_num(v):
    import math
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _lt_present(confirmed_selection):
    ""

    cs = confirmed_selection or {}
    return isinstance(cs, Mapping) and LOCAL_TRANSITION_REPAIRS_KEY in cs


def _lt_validate_rows(geom, confirmed_selection):
    ""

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
    ""
    def box(p):
        return (float(r[f"{p}s0"]), float(r[f"{p}d0"]), float(r[f"{p}s1"]), float(r[f"{p}d1"]))
    return {"label": r["repair_id"], "run": "+".join(g["run"]) if g.get("run") else str(r["edge_id"]),
            "lower_face_id": g["lower_face_id"], "upper_face_id": g["upper_face_id"], "damage": box(""),
            "removal": {l: box(f"{l}_cut_") for l in LT_REMOVAL_LAYERS},
            "strip": {"s0": float(r["strip_s0"]), "s1": float(r["strip_s1"]), "width_in": float(r["strip_width_in"]),
                      "existing_width_in": float(r["existing_strip_width_in"])}}


LT_FOOTPRINT_ROLES = ("removal_cap", "removal_base", "strip_removed", "base", "cap", "strip")


def _lt_methods(confirmed_selection, faces):
    ""
    rows = {str(_as_mapping(r).get("face_id")): _as_mapping(r)
            for r in ((confirmed_selection or {}).get("application_methods", ()) or ())}
    return ";".join(f"{f}:{rows[f].get('existing')}>{rows[f].get('proposed')}" if f in rows else f"{f}:-" for f in faces)


def _lt_part(box, side):
    ""
    if box is None:
        return None
    if side < 0:
        top = min(box[3], 0.0)
        return (box[0], box[1], box[2], top) if top - box[1] > _LT_TOL else None
    bot = max(box[1], 0.0)
    return (box[0], bot, box[2], box[3]) if box[3] - bot > _LT_TOL else None


def _lt_ctx(geom, cs, hosts, patch_eligible, patch_clusters):
    ""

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
    ""

    out = {}
    for f, side in ((g["lower_face_id"], -1), (g["upper_face_id"], 1)):
        fr = g["frames"][f]
        out[f] = {}
        for role in LT_FOOTPRINT_ROLES:
            part = _lt_part(layers.get(role), side)
            out[f][role] = None if part is None else _localized_frame_box(fr, part)
    return out


def _localized_transition_step(geom, confirmed_selection, components, patch_eligible, patch_clusters, splice_states):
    ""

    cs = confirmed_selection or {}
    rows = _lt_validate_rows(geom, cs)          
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
                except Exception:      
                    theirs = None
                if theirs is None or any(_box_intersection(a, b) > _OVERLAP_MIN_SF for a in mine for b in theirs):
                    hits.append(f"field repair {x.get('repair_id')} on {f}")
            if cs.get(FIELD_REPAIR_GROUPS_KEY):
                if groups is None:
                    groups = _splice_finalized_groups(geom, cs)   
                if groups == _SPLICE_GROUPS_UNREADABLE:
                    hits.append("the field-repair decisions (unreadable)")
                else:
                    for gid, host, decision, status, gboxes in groups:
                        if host != f:
                            continue
                        what = f"field-repair decision {gid} ({decision.lower().replace('_', ' ')}) on {f}"
                        if gboxes:   
                            if any(_box_intersection(a, tuple(b)) > _OVERLAP_MIN_SF for a in mine for b in gboxes):
                                hits.append(what)
                        elif status == FR_HELD:   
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
    ""


    cs = confirmed_selection or {}
    out = []
    for r in _lt_validate_rows(geom, cs):      
        rid, eid = str(r.get("repair_id")), str(r.get("edge_id"))
        try:
            faces = {str(f) for f, fc in geom.roof_faces.items() if eid in fc.line_ids}
        except Exception:  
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
        except Exception:  
            boxes = None
        out.append((rid, boxes))
    return out


def localized_transition_outline_rows(geom, confirmed_selection):
    ""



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
    ""

    cs = confirmed_selection or {}
    if not cs.get(LOCAL_TRANSITION_REPAIRS_KEY) or xml_text is None:
        return {}
    res = assemble_full_roof_scope(xml_text, cs)
    return {str(e["repair_id"]): e for e in (res.localized_transition_repairs or ())}


def _two_facet_operation(pair, replaced) -> Optional[str]:
    ""








    pair = tuple(str(f) for f in (pair or ()))
    if len(pair) != 2 or pair[0] == pair[1]:
        return None
    return REPLACE if (pair[0] in replaced and pair[1] in replaced) else R_AND_R


def _component(row: Mapping[str, object], face_id: str, component_type: str, geometry_status: str, surface_status: str, reason: str, iface: M1Interface, edge_contribs: Sequence[EdgeContribution], *, confirmed_selection: Mapping[str, object],
               source_id: Optional[str] = None) -> ComponentAssembly:
    
    
    if PROJECT_CONFIG_KEY in (confirmed_selection or {}):
        
        
        from project_config import material_profile_for_facet
        iface = replace(iface, material_profile=material_profile_for_facet(face_id,
                                                                           confirmed_selection[PROJECT_CONFIG_KEY]))
    lines = tuple(roof_system(system_for_facet(face_id, confirmed_selection)).expand_scope(iface, repair_factor=1.0))
    
    
    lines = _stamp_steep_tier(lines, iface.facet_pitch_tier)
    
    
    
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


_DIM_MIN_SF = 0.5  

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
    ""



    if declares_net_of_all_openings(system_id):
        return [p for p in polys if _polyarea_xy(p) > 0.0]
    return _dimensional_pens(polys)


_ONE_SHAKE_SF = 1.0 / 2.25

def _filter_subshake_components(mask, gx, gy, threshold_sf: float = _ONE_SHAKE_SF):
    ""

    src = np.asarray(mask, dtype=bool)
    out = np.zeros_like(src, dtype=bool)
    if src.size == 0 or len(gx) < 2 or len(gy) < 2:
        return out
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
    visited = np.zeros_like(src, dtype=bool)
    rows, cols = src.shape
    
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
    ""

    out = []
    for item in confirmed_selection.get("penetration_appurtenance_repairs", ()) or ():
        row = _as_mapping(item)
        
        
        
        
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
            
            
            out.append(dict(appurtenance_zone_geometry(
                candidate.params["appurtenance_geometry"], row.get("kind_label", "CHIMNEY"),
                row.get("other_category"))))   
        except Exception:
            continue
    for row in _user_footprints_for_face(confirmed_selection, face_id) or ():
        if isinstance(row, dict) and {"cx", "cy", "w", "h"} <= set(row):
            out.append(dict(row))
    return out



















VENT_SHINGLE_OVER = "SHINGLE_OVER"
VENT_ALUMINUM = "ALUMINUM"


def _ridge_vents(confirmed_selection: Mapping[str, object]) -> dict:
    ""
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
            continue                       
        out[str(edge_id)] = {"vent_type": vent_type, "vented_LF": vented}
    return out


def _edge_lines_with_ridge_vents(contribs, ridge_vents: Mapping[str, Mapping[str, object]], superseded=frozenset(),
                                 edge_details=None):
    ""





    out = []
    for contrib in contribs:
        edge = Edge(contrib.edge_type, contrib.contact_LF, contrib.edge_total_LF)
        
        
        
        _q4 = (edge_details or {}).get(str(contrib.line_id), False) if edge_details else False
        if _q4:
            edge = Edge(contrib.edge_type, contrib.contact_LF, contrib.edge_total_LF, edge_detail=dict(_q4))
        
        if not contrib.system_id:
            raise RegistryWiringError(
                f"FRAME: edge {contrib.line_id}'s contribution carries no roof system — it must be stamped where its "
                f"component's face id is in hand (v105.3).")
        lines = list(roof_system(contrib.system_id).expand_scope(M1Interface(edges=[edge]), repair_factor=1.0))
        lines = list(_with_field_anchor(lines, _field_edge_anchor(contrib.line_id, contrib.component)))   
        
        
        
        
        if str(contrib.line_id) in superseded:
            _fcat = field_category_id(contrib.system_id)
            lines = [l for l in lines if l.category_id != _fcat]
        if _q4 is None:                                   
            lines = [l for l in lines if l.category_id != "DRIP_EDGE"]
        vent = ridge_vents.get(str(contrib.line_id)) if contrib.edge_type == "RIDGE" else None
        if not vent:
            out.extend(lines)
            continue

        
        cap_line = next((l for l in lines if l.category_id == "RIDGE_CAPS"), None)
        contacted_caps = float(cap_line.qty) if cap_line else 0.0
        if contacted_caps <= 0:
            
            out.extend(lines)
            continue

        
        vented = min(float(vent["vented_LF"]), contacted_caps)

        for line in lines:
            if line.category_id != "RIDGE_CAPS":
                out.append(line)
                continue
            if vent["vent_type"] == VENT_ALUMINUM:
                remaining = round(max(0.0, contacted_caps - vented), 2)
                if remaining > 0:
                    out.append(replace(line, qty=remaining))
                
            else:
                out.append(line)          

        label = "Ridge vent (aluminum)" if vent["vent_type"] == VENT_ALUMINUM else "Ridge vent (shingle-over)"
        out.append(ScopeLine(label, "RIDGE_VENT", round(vented, 2), "LF", "CONFIRM",
                             "ventilation; mfr ridge vent"))
    return tuple(out)












STEEP_TIER_79 = "7-9"
STEEP_TIER_1012 = "10-12"
STEEP_TIER_GT12 = ">12"


def _steep_tier_for_pitch(pitch) -> Optional[str]:
    ""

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
    ""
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
    ""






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
    ""


    cache = confirmed_selection.get("_transition_bands_by_face") if isinstance(confirmed_selection, dict) else None
    if not cache:
        return []
    return engine_bands(cache.get(face_id) or [])


def _encoding_b_candidate(geom: EagleViewGeometry, face_id: str) -> Optional[Candidate]:
    ""





    return _emit_encoding_b_candidate(geom, str(face_id))


def _encoding_b_reframed_area(geom: EagleViewGeometry, b_cand: Candidate, valley_ids: Sequence[str], confirmed_selection: Mapping[str, object], shake_measurements) -> float:
    ""




    iface, _edge_contribs = _build_m1_interface_for_notch(
        geom, b_cand, [], set(), "encoding_b_area",
        confirmed_selection=confirmed_selection, override_valley_ids=list(valley_ids),
        shake_measurements=shake_measurements)
    return float(iface.affected_SF)


def _single_valley_area(geom: EagleViewGeometry, face_id: str, valley_id: str, confirmed_selection: Mapping[str, object]) -> float:
    shake_measurements = _facet_geometry_profile(face_id, confirmed_selection)   
    b_cand = _encoding_b_candidate(geom, face_id)
    if b_cand is not None and not _transition_bands_for(confirmed_selection, face_id):
        
        
        
        
        return _encoding_b_reframed_area(geom, b_cand, [valley_id], confirmed_selection, shake_measurements)
    engine_face = geom.engine_facet(face_id)
    valley_event = geom.valley_event_for_face(face_id, valley_id)
    _per_event, area = affected_area(engine_face.facet, [valley_event], penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, face_id), shake_measurements=shake_measurements, transition_bands=_transition_bands_for(confirmed_selection, face_id))
    return float(area)


def _multi_valley_union_area(geom: EagleViewGeometry, face_id: str, valley_ids: Sequence[str], confirmed_selection: Mapping[str, object], include_child_penetrations: bool = True) -> float:
    shake_measurements = _facet_geometry_profile(face_id, confirmed_selection)   
    b_cand = _encoding_b_candidate(geom, face_id)
    if b_cand is not None and not _transition_bands_for(confirmed_selection, face_id):
        return _encoding_b_reframed_area(geom, b_cand, list(valley_ids), confirmed_selection, shake_measurements)
    engine_face = geom.engine_facet(face_id)
    valley_events = [geom.valley_event_for_face(face_id, valley_id) for valley_id in valley_ids]
    
    _per_event, area = affected_area(engine_face.facet, valley_events, penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, face_id), shake_measurements=shake_measurements, transition_bands=_transition_bands_for(confirmed_selection, face_id))
    return float(area)


def _notch_reframe_geometry(geom: EagleViewGeometry, candidate: Candidate, confirmed_selection: Mapping[str, object] | None, override_valley_ids=None):
    ""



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
        candidate.params["member_face_ids"], confirmed_selection or {}, "a merged slope's openings"))   


def encoding_b_zone(geom: EagleViewGeometry, face_id: str, valley_ids, confirmed_selection: Mapping[str, object] | None = None, shake_measurements=None):
    ""



    b_cand = _encoding_b_candidate(geom, str(face_id))
    if b_cand is None or _transition_bands_for(confirmed_selection or {}, str(face_id)):
        
        
        
        return None
    vids = [str(v) for v in valley_ids] if valley_ids else None
    _frame, facet, notches, _vidt, valley_events, pens = _notch_reframe_geometry(geom, b_cand, confirmed_selection, override_valley_ids=vids)
    _per, affected, zone, gx, gy = affected_area(facet, valley_events, notches=notches, penetrations=pens, shake_measurements=shake_measurements, return_zone=True)
    return float(affected), zone, gx, gy, facet


def _build_m1_interface_for_notch(geom: EagleViewGeometry, candidate: Candidate, selected_valley_ids: Sequence[str], claimed: set[str], label: str, confirmed_selection: Mapping[str, object] | None = None, override_valley_ids=None, shake_measurements=None, boundary_valleys: frozenset = frozenset(), geometry_profile=None) -> Tuple[M1Interface, Tuple[EdgeContribution, ...]]:
    
    
    _geo = shake_measurements if geometry_profile is None else geometry_profile
    frame, facet, notches, valley_ids, valley_events, pens = _notch_reframe_geometry(geom, candidate, confirmed_selection, override_valley_ids=override_valley_ids)
    _per_event, affected = affected_area(facet, valley_events, notches=notches, penetrations=pens, shake_measurements=_geo)
    edge_tuples_with_ids = _notch_outer_edge_tuples_with_ids(geom, candidate, frame)
    edge_tuples = [(a, b, edge_type, total_lf) for _line_id, a, b, edge_type, total_lf in edge_tuples_with_ids]
    
    try:
        _nsys = system_for_facets(candidate.params["member_face_ids"], confirmed_selection or {}, "the notch edge contact")
    except Exception:
        _nsys = None
    _decl = _nsys is not None and declares_all_source_edge_contact(_nsys)
    
    
    edges, edge_contribs = _surface_physical_edges(facet, valley_events, edge_tuples_with_ids, label, _geo,
                                                   notches=(notches if _decl else None))
    if _decl and valley_events:
        _ez = _exact_zone_for(facet, valley_events, notches=notches, shake_measurements=_geo)
        if _ez is not None:
            edge_contribs = _with_contact_intervals(edge_contribs, _ez, geom, frame, holes=notches)   
            
            
            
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
    ""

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
    
    
    if system_id is not None and valley_events and declares_all_source_edge_contact(system_id):
        _ez = _exact_zone_for(engine_face.facet, valley_events, shake_measurements=shake_measurements)
        if _ez is not None:
            contribs = _with_contact_intervals(contribs, _ez, geom, geom.face_frame(face_id))
    return tuple(contribs)


def _line_frame_endpoints(geom: EagleViewGeometry, line_id: str, frame):
    ""
    line = geom.lines[str(line_id)]
    return (tuple(float(v) for v in frame(geom.points[line.path[0]])[:2]),
            tuple(float(v) for v in frame(geom.points[line.path[-1]])[:2]))


def _with_contact_intervals(contribs, exact_zone, geom: EagleViewGeometry, frame, holes=None):
    ""


    out = []
    for c in contribs:
        p0, p1 = _line_frame_endpoints(geom, c.line_id, frame)
        out.append(replace(c, contact_intervals=tuple(exact_edge_contact_intervals(exact_zone, p0, p1, holes=holes))))
    return out


def _merged_notch_polygons(geom: EagleViewGeometry, notch_candidate: Candidate, frame):
    ""

    return [[tuple(float(v) for v in frame(geom.points[str(pid)])[:2]) for pid in ids]
            for ids in notch_candidate.params.get("notch_polygon_point_ids", ())]


def _merged_frame(geom: EagleViewGeometry, notch_candidate: Candidate):
    ""
    anchor_line = geom.lines[str(notch_candidate.params["anchor_line_id"])]
    frame_ids = tuple(str(pid) for pid in notch_candidate.params["frame_point_ids"])
    return mkframe_pts([geom.points[pid] for pid in frame_ids], geom.points[anchor_line.path[0]], geom.points[anchor_line.path[-1]])


def _appurtenance_edge_contributions(geom: EagleViewGeometry, host_face_id: str, zone, zone_host, label: str,
                                     confirmed_selection: Mapping[str, object], shake_measurements=None) -> Tuple[Tuple[EdgeContribution, ...], Optional[List[Edge]]]:
    ""





    legacy = _face_edge_contributions(geom, host_face_id, (), label, shake_measurements)
    _sys_id = system_for_facet(host_face_id, confirmed_selection or {})
    _ex = getattr(zone, "exact", None) if zone is not None else None
    if zone is None and declares_all_source_edge_contact(_sys_id):
        
        
        
        return tuple(replace(c, contact_intervals=()) for c in legacy), None
    if _ex is None or not declares_all_source_edge_contact(_sys_id):
        return legacy, None
    merged = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection) if "+" in str(zone_host) else None
    frame = _merged_frame(geom, merged) if merged is not None else geom.face_frame(host_face_id)
    _holes = _merged_notch_polygons(geom, merged, frame) if merged is not None else None   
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
                
                
                
                lf = float(contact_interval_union((ivs,))[0]) if ivs else 0.0
                contribs.append(EdgeContribution(str(line_id), str(line.type), lf, float(_length_3d([geom.points[q] for q in line.path])),
                                                 label, contact_intervals=ivs))
    return tuple(contribs), edges


def _surface_physical_edges(facet, valley_events, edge_tuples_with_ids, label: str, shake_measurements=None, notches=None) -> Tuple[List[Edge], List[EdgeContribution]]:
    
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
    ""
    return tuple(lid for lid in geom.faces[face_id].line_ids
                 if lid in geom.lines and geom.lines[lid].type.upper() == "VALLEY")


def _claim_replacement_valley_lf(geom: EagleViewGeometry, valley_id: str, claimed: set,
                                 boundary_valleys: frozenset = frozenset()) -> float:
    ""






    if valley_id in boundary_valleys:
        return 0.0
    if valley_id in claimed or valley_id not in geom.valley_lengths:
        return 0.0
    claimed.add(valley_id)
    return float(geom.valley_lengths[valley_id])


def _replacement_facet_area(geom: EagleViewGeometry, face_id: str) -> float:
    ""



    face = geom.roof_faces[face_id]
    gross = float(face.unrounded_size if face.unrounded_size is not None else (face.size or 0.0))
    engine_face = geom.engine_facet(face_id)

    def _poly_area(q):
        n = len(q)
        return abs(sum(q[i][0] * q[(i + 1) % n][1] - q[(i + 1) % n][0] * q[i][1] for i in range(n))) / 2.0

    pen = sum(_poly_area(p) for p in engine_face.penetrations if _poly_area(p) >= 0.5)
    return max(gross - pen, 0.0)


def _replacement_edge_contributions(geom: EagleViewGeometry, face_id: str, label: str) -> Tuple[EdgeContribution, ...]:
    ""




    engine_face = geom.engine_facet(face_id)
    contribs: List[EdgeContribution] = []
    for line_id, edge in zip(geom.faces[face_id].line_ids, engine_face.edges):
        _a, _b, edge_type, total_lf = edge
        if str(edge_type).upper() == "VALLEY":
            continue
        contribs.append(EdgeContribution(str(line_id), str(edge_type), float(total_lf), float(total_lf), label))
    return tuple(contribs)


def _dedupe_edge_contributions(contribs: Sequence[EdgeContribution]) -> Tuple[EdgeContribution, ...]:
    
    
    
    groups: Dict[str, List[EdgeContribution]] = {}
    for contrib in contribs:
        group = groups.setdefault(contrib.line_id, [])
        prior = group[0] if group else None
        
        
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
    ""












    return _appurtenance_union_affected_zone(geom, host_face_id, candidate, confirmed_selection, carves,
                                             replaced_ids, repair_facet_ids)[0]


def _appurtenance_union_affected_zone(geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids):
    ""


    if not carves or host_face_id in replaced_ids:
        return 0.0, None, None, None, host_face_id
    if host_face_id in repair_facet_ids:
        return _appurtenance_net_affected_area(geom, host_face_id, candidate, confirmed_selection)
    return _appurtenance_affected_area(geom, host_face_id, candidate, confirmed_selection)


def _claim_appurtenance_union_area(claimed, geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids, zone_out=None):
    ""



    area, zone, gx, gy, zone_host = _appurtenance_union_affected_zone(
        geom, host_face_id, candidate, confirmed_selection, carves, replaced_ids, repair_facet_ids)
    if zone_out is not None:
        zone_out["zone"], zone_out["zone_host"] = zone, zone_host
    if zone is None:
        return float(area)
    key = str(zone_host)
    _inc, inc_area, claimed[key] = union_increment(claimed.get(key), zone, gx, gy, area)
    return float(inc_area)





_PAGE2_LINKABLE_KIND_LABELS = frozenset({"CHIMNEY", "SKYLIGHT", "OTHER"})


def _user_marker_place(row: Mapping[str, object]):
    ""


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
    ""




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
    ""


    op = dict(_user_marker_operation(row))
    from shared_category_registry import skylight_operation as _sky_op
    norm = _sky_op(row)
    if norm is not None:
        op["operation"] = ("SKYLIGHT", norm)
    elif op.get("operation") is not None:
        op["operation"] = ("RAW", str(op["operation"]).strip().upper())
    return tuple(sorted((k, repr(v)) for k, v in op.items()))


def _ws11_xml_openings(geom, xml_rows):
    ""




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
        kind = str(m.get("kind_label") or "CHIMNEY").strip().upper()     
        g = m.get("group", pen)
        out.setdefault((pen, host), (host, cx, cy, pen, kind, (str(g) if g not in (None, "") else None)))
    return list(out.values())


def _ws11_markers_at_places(geom, xml_rows, rows):
    ""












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
    ""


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
    ""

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
    ""

    keys = ("group", "designator", "label")
    if str(row.get("kind_label") or "").strip().upper() not in _PAGE2_LINKABLE_KIND_LABELS:
        keys = ("designator", "label")
    for key in keys:
        v = row.get(key)
        if v not in (None, ""):
            return str(v)
    return f"user#{int(user_index)}"


def _appurtenance_net_affected_area(geom: EagleViewGeometry, host_face_id: str, candidate: Candidate, confirmed_selection: Mapping[str, object]):
    shake_measurements = _facet_geometry_profile(host_face_id, confirmed_selection)   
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
        facet_system_id=system_for_facet(host_face_id, confirmed_selection or {}),   
        penetrations=appurtenance_zone_holes(candidate.params["appurtenance_geometry"], _penetrations_with_user_footprints(geom, confirmed_selection, host_face_id), system_for_facet(host_face_id, confirmed_selection or {})),  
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
        
        
        _kept, _marks, _retained = exact_retained_remainder(_ex_u, _ex_r, _ONE_SHAKE_SF)
        return float(_kept), with_exact(net_zone, _retained), gx, gy, host_face_id
    _dropped = float(net_raw.sum() - net_zone.sum()) * cell
    return float(max(float(_union_area) - float(_repair_area) - _dropped, 0.0)), net_zone, gx, gy, host_face_id


def _merged_appurtenance_net_affected_area(geom: EagleViewGeometry, notch_candidate: Candidate, appurtenance_candidate: Candidate, confirmed_selection: Mapping[str, object]):
    shake_measurements = _members_geometry_profile(notch_candidate.params["member_face_ids"], confirmed_selection,
                                                   "an appurtenance carve on a merged slope")   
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
                              "an appurtenance carve on a merged slope")   
    holes = _opening_pens(pens, _msys)
    app = _candidate_appurtenance_geometry_in_frame(geom, appurtenance_candidate, frame)
    _per_app, _app_area, app_zone, gx, gy = affected_area(
        facet, [], notches=notches, appurtenances=[app], penetrations=appurtenance_zone_holes(app, holes, _msys), return_zone=True,  
        facet_system_id=system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                          "an appurtenance carve on a merged slope"),   
        shake_measurements=shake_measurements
    )

    member_set = {str(v) for v in notch_candidate.params.get("member_face_ids", ())}
    repair_masks = []
    _all_repair_events = []                                         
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
    
    
    
    _fsys = system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                              "an appurtenance carve on a merged slope")
    _p_r, _rep_union_area, _rep_union_zone, _rgx, _rgy = affected_area(facet, _all_repair_events, notches=notches, penetrations=holes,
                                                                     return_zone=True, shake_measurements=shake_measurements)
    _p_u, _all_union_area, _all_union_zone, _ugx, _ugy = affected_area(facet, _all_repair_events, notches=notches, appurtenances=[app],
                                                                     penetrations=holes, facet_system_id=_fsys, return_zone=True,
                                                                     shake_measurements=shake_measurements)
    _ex_u, _ex_r = getattr(_all_union_zone, "exact", None), getattr(_rep_union_zone, "exact", None)
    if _ex_u is not None and _ex_r is not None:
        
        _kept, _marks, _retained = exact_retained_remainder(_ex_u, _ex_r, _ONE_SHAKE_SF)
        return float(_kept), with_exact(net_zone, _retained), gx, gy, "+".join(str(v) for v in notch_candidate.params["member_face_ids"])
    _dropped = float(net_raw.sum() - net_zone.sum()) * cell
    return (float(max(float(_all_union_area) - float(_rep_union_area) - _dropped, 0.0)), net_zone, gx, gy,
            "+".join(str(v) for v in notch_candidate.params["member_face_ids"]))

def _appurtenance_affected_area(geom: EagleViewGeometry, host_face_id: str, candidate: Candidate, confirmed_selection: Mapping[str, object] | None = None):
    shake_measurements = _facet_geometry_profile(host_face_id, confirmed_selection or {})   
    merged_candidate = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection)
    if merged_candidate is not None:
        return _merged_appurtenance_affected_area(geom, merged_candidate, candidate, confirmed_selection or {})

    engine_face = geom.engine_facet(host_face_id)
    _per_event, area, zone, gx, gy = affected_area(
        engine_face.facet,
        [],
        appurtenances=[dict(candidate.params["appurtenance_geometry"])],
        facet_system_id=system_for_facet(host_face_id, confirmed_selection or {}),   
        penetrations=appurtenance_zone_holes(candidate.params["appurtenance_geometry"], _penetrations_with_user_footprints(geom, confirmed_selection or {}, host_face_id), system_for_facet(host_face_id, confirmed_selection or {})),  
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    return float(area), zone, gx, gy, host_face_id


def _merged_candidate_for_member_face(geom: EagleViewGeometry, face_id: str, confirmed_selection=None) -> Candidate | None:
    for candidate in emit_merged_slope_candidates(geom):
        if str(face_id) in {str(v) for v in candidate.params.get("member_face_ids", ())}:
            
            return candidate if merged_candidate_is_one_slope(candidate, confirmed_selection) else None
    return None


def _merged_appurtenance_affected_area(geom: EagleViewGeometry, notch_candidate: Candidate, appurtenance_candidate: Candidate, confirmed_selection: Mapping[str, object] | None = None):
    shake_measurements = _members_geometry_profile(notch_candidate.params["member_face_ids"], confirmed_selection,
                                                   "an appurtenance carve on a merged slope")   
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
                              "an appurtenance carve on a merged slope")   
    app = _candidate_appurtenance_geometry_in_frame(geom, appurtenance_candidate, frame)
    _per_event, area, zone, gx, gy = affected_area(
        facet,
        [],
        notches=notches,
        appurtenances=[app],
        facet_system_id=system_for_facets(notch_candidate.params["member_face_ids"], confirmed_selection or {},
                                          "an appurtenance carve on a merged slope"),   
        penetrations=appurtenance_zone_holes(app, _opening_pens(pens, _msys), _msys),  
        return_zone=True,
        shake_measurements=shake_measurements,
    )
    return float(area), zone, gx, gy, "+".join(str(v) for v in notch_candidate.params["member_face_ids"])


def _penetrations_with_user_footprints(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object], face_id: str):
    ""
    engine_face = geom.engine_facet(str(face_id))
    _sid = system_for_facet(str(face_id), confirmed_selection or {})   
    pens = list(_opening_pens(engine_face.penetrations, _sid))
    pens.extend(_user_footprints_for_face(confirmed_selection, str(face_id)))
    return _opening_pens(pens, _sid)


def _user_footprints_for_face(confirmed_selection: Mapping[str, object], face_id: str):
    out = []
    for item in confirmed_selection.get("user_appurtenance_repairs", ()):  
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
    for item in confirmed_selection.get("user_appurtenance_repairs", ()):  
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
    ""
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
            
            
            
            
            
            
            "appurtenance_geometry": appurtenance_zone_geometry(
                app_geom, row.get("kind_label") or "OTHER",
                row.get("other_category")),   
            "kind_label": str(row.get("kind_label") or "OTHER"),
            "designator": str(row.get("designator") or row.get("label") or "user"),
        },
    )


def _candidate_appurtenance_geometry_in_frame(geom: EagleViewGeometry, candidate: Candidate, frame) -> Mapping[str, float | str]:
    params = candidate.params
    if params.get("penetration_face_id"):
        
        
        
        app = _appurtenance_geometry_in_frame(geom, str(params["penetration_face_id"]), frame)
        
        
        
        
        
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
        
        
        
        
        
        _out = {"cx": cx, "cy": cy, "kind": "point"}
        if app.get("standard_base_in") is not None:
            _out["standard_base_in"] = float(app["standard_base_in"])
        return _out
    return {"cx": cx, "cy": cy, "w": float(app["w"]), "h": float(app["h"]), "kind": "dimensioned"}


def _face_local_point_to_3d(geom: EagleViewGeometry, face_id: str, x_local: float, y_local: float):
    face = geom.faces[str(face_id)]
    point_ids = geom.ordered_face_point_ids(str(face_id))
    
    
    
    anchor_line_id = _frame_anchor_line(face.line_ids, geom.lines)
    anchor_path = geom.lines[anchor_line_id].path
    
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
    ""










    
    
    
    
    
    
    
    
    
    
    
    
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
    ""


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
    ""


    merged = _merged_candidate_for_member_face(geom, host_face_id, confirmed_selection)
    if merged is None:
        return candidate.params["appurtenance_geometry"]
    anchor_line = geom.lines[str(merged.params["anchor_line_id"])]
    frame = mkframe_pts([geom.points[str(pid)] for pid in merged.params["frame_point_ids"]],
                        geom.points[anchor_line.path[0]], geom.points[anchor_line.path[-1]])
    return _candidate_appurtenance_geometry_in_frame(geom, candidate, frame)


def _with_iws_coverage(appurt_candidate: Mapping[str, object], geom: EagleViewGeometry, host_face_id: str,
                       candidate: Candidate, confirmed_selection: Mapping[str, object], union_state: dict) -> Mapping[str, object]:
    ""











    ag = (appurt_candidate.get("params") or {}).get("appurtenance_geometry")
    if not hasattr(ag, "get"):
        return appurt_candidate
    is_point = ag.get("kind") == "point"
    _nominal_first = declares_nominal_point_base(system_for_facet(host_face_id, confirmed_selection or {}))   
    if is_point and point_flashing_base_ft(ag, _nominal_first) is None:
        return appurt_candidate
    try:
        area, zone, gx, gy, host = _appurtenance_affected_area(geom, host_face_id, candidate, confirmed_selection)
    except NotImplementedError:
        return appurt_candidate
    params = dict(appurt_candidate["params"])
    if not is_point:
        params["iws_zone_SF"] = float(area)
    
    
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


_IWS_LATTICE_FT = 0.01   


def _same_plane_group(geom: EagleViewGeometry, face_id: str, cache: dict):
    ""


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
    ""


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
    ""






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
    ""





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
                                            system_for_facet(str(host_face_id), confirmed_selection or {}))   
        for h in holes:
            keep &= ~_Path(fwd(h, maps[(m, anchor)])).contains_points(PA)
    keep &= on_slope
    return np.unique((I[keep] + (1 << 30)) * (1 << 31) + (J[keep] + (1 << 30)))


def _with_appurt_iws_facts(iface, appurt_candidate: Mapping[str, object], host_face_id=None, confirmed_selection=None):
    ""





    params = appurt_candidate.get("params") or {}
    ag = params.get("appurtenance_geometry")
    if not getattr(iface, "appurts", None) or not hasattr(ag, "get"):
        return iface
    _nominal_first = (declares_nominal_point_base(system_for_facet(host_face_id, confirmed_selection or {}))
                      if host_face_id is not None else False)   
    base = point_flashing_base_ft(ag, _nominal_first) if ag.get("kind") == "point" else None
    zone = params.get("iws_zone_SF")
    overlap = params.get("iws_overlap_SF")                     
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
    
    
    
    if other_label not in (None, ""):
        params["other_label"] = str(other_label)
    if other_category not in (None, ""):
        params["other_category"] = str(other_category)
    
    
    
    if operation not in (None, ""):
        params["operation"] = str(operation)
    
    
    params["shared_edge_ft"] = float(shared_edge_ft or 0.0)
    
    
    
    
    
    
    
    
    params["host_replaced"] = bool(host_replaced)
    if not carves:
        
        
        
        
        
        
        
        params.pop("appurtenance_geometry", None)
    return {"kind": candidate.kind, "source_ids": candidate.source_ids, "origin": candidate.origin, "confirmed": candidate.confirmed, "params": params}





_XACT_SIZE_LABEL = {
    "RFG FLCH<": "Chimney flashing — Small (24x24)",
    "RFG FLCH":  "Chimney flashing — Average (32x36)",
    "RFG FLCH>": "Chimney flashing — Large (60x24)",
}


















WALL_RUNS_KEY = "wall_runs"
WALL_ASSEMBLY_OPERATION = "wall_assembly_scope"
WALL_RUN_ROW_KEYS = ("line_id", "host_face_id", "designation", "termination", "cant", "cant_existing", "cant_confirmed")
WALL_RUN_STALE = "WALL_RUN_STALE"
WALL_RUN_AMBIGUOUS_HOST = "WALL_RUN_AMBIGUOUS_HOST"
WALL_RUN_UNSUPPORTED_DESIGNATION = "WALL_RUN_UNSUPPORTED_DESIGNATION"


class WallRunError(ValueError):
    ""


def _pitch_break_step(geom, confirmed_selection, active_all, transition_holds, width_states, splice_states=None,
                      splice_lines=None, convex_scope=None, convex_lines=None, mixed_states=None, mixed_lines=None,
                      mixed_receipts=None):
    ""


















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
            return                                       
        pending.append(PendingConfirmation(
            kind=sp["status"], host_face_id=f"{sp.get('face_a_id') or ''}+{sp.get('face_b_id') or ''}"
            if sp.get("face_a_id") else entry["host_face_id"], members=tuple(sp.get("run") or [entry["edge_id"]]),
            member_keys=tuple(("TRANSITION", r) for r in (sp.get("run") or [entry["edge_id"]])),
            basis=tuple([("edge_LF", float(sp["LF"]))] if sp.get("LF") is not None else []),
            covering=(0.0, 0.0, 0.0, 0.0), reason=sp["reason"]))

    from scope_contract import field_run_id as _field_run_id   
    for eid, ms in sorted((mixed_states or {}).items(), key=lambda kv: _id_sort_key(kv[0])):   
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
        if eid in width_states:                           
            _width(e, width_states[eid])
            if e["status"] == "BILLED" and e["holds"]:
                e["status"] = "PENDING"
        echo.append(e)
        listed.add(eid)
    for key, ms in sorted((mixed_states or {}).items(), key=lambda kv: _id_sort_key(kv[0])):   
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
    for run, _tr, _sys in (convex_scope or ()):         
        for eid, lf in run.edge_LF:
            e = _entry(eid, run.face_a_id, run.face_b_id, run.system, run.system, float(lf), run.geometry)
            e["status"] = "BILLED"
            e["convex"] = {"status": "OK", "lead": run.edge_id, "run": list(run.run), "LF": run.LF,
                           "upper_face_id": run.upper_face_id, "lower_face_id": run.lower_face_id,
                           "base_lap_in": run.layers[0][4], "cap_lap_in": run.layers[2][4],   
                           "layers": [{"source": x[0], "layer": x[1], "from_face_id": x[2], "onto_face_id": x[3],
                                       "lap_in": x[4], "SF": x[5]} for x in run.layers],
                           "lines": list((convex_lines or {}).get(run.edge_id, [])) if eid == run.edge_id else []}
            if eid in width_states:                       
                _width(e, width_states[eid])
                if e["holds"]:
                    e["status"] = "PENDING"
            echo.append(e)
            listed.add(eid)
    for t in active_all:
        eid = str(t.edge_id)
        if eid in listed:
            continue                                     
        fa, fb = str(t.face_a_id), str(t.face_b_id)
        h = transition_holds.get(eid)
        st = width_states.get(eid)
        if h is None and st is None:
            continue                                     
        sa = h["system_a"] if h else (st or {}).get("system")
        sb = h["system_b"] if h else (st or {}).get("system")
        e = _entry(eid, fa, fb, sa, sb, float(t.edge_total_LF), _convex_geometry(geom, t) or "CONCAVE")
        if h is not None:
            e["status"] = "HELD"
            e["holds"].append(h.get("hold") or h["kind"])
            e["reasons"].append(h["reason"])
            e["mode"] = h.get("mode")                     
            e["retained_face_id"] = h.get("retained")
            if h.get("binding"):                          
                e["splice"] = {"status": h["hold"], "lead": h.get("lead"), "run": list(h.get("run") or []),
                               "binding": h["binding"], "answer": None, "cut_SF": None, "cap_SF": None,
                               "metal_LF": None, "ends": [], "cutback_in": 12.0, "cap_in": 18.0, "lines": []}
            if st is not None:
                _width(e, st)
        else:
            _width(e, st)
            sp = splice_states.get(eid)
            if sp is not None and sp.get("eligible"):
                _splice(e, sp)                            
            elif st is not None:
                e["mode"] = st.get("mode")
            e["status"] = "BILLED" if (st["status"] == _WIDTH_OK and (
                sp is None or not sp.get("eligible") or sp["status"] == _SPLICE_OK)) else "PENDING"
        echo.append(e)
        listed.add(eid)
    for eid in sorted(transition_holds, key=_id_sort_key):
        if eid in listed:
            continue
        h = transition_holds[eid]                        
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
            continue                                     
        e = _entry(eid, str(t.face_a_id), str(t.face_b_id), sa, sb, float(t.edge_total_LF),
                   _convex_geometry(geom, t) or "CONCAVE")
        e["status"] = "INACTIVE"
        echo.append(e)
        listed.add(eid)
    for eid in sorted(width_states, key=_id_sort_key):
        if eid in listed:
            continue
        st = width_states[eid]                           
        host = str(st.get("host") or "")
        fa, _sep, fb = host.partition("+")
        e = _entry(eid, fa, fb, st.get("system"), st.get("system"), st.get("edge_total_LF"), None)
        e["status"] = "STALE"
        _width(e, st)
        echo.append(e)
    for key in sorted(splice_states, key=_id_sort_key):
        sp = splice_states[key]
        if not sp.get("orphan"):
            continue                                     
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





SPLICE_HOLD_STEEP = "TRANSITION_SPLICE_STEEP"        
SPLICE_HOLD_OVERLAP = "TRANSITION_SPLICE_OVERLAP"    
_SPLICE_AREA_TOL_SF = 1e-9


def _threaded_widths(width_states):
    ""


    return {e: s["width_in"] for e, s in width_states.items()
            if s["eligible"] and s["status"] == _WIDTH_OK and s["width_in"] is not None
            and not (s.get("default_in") is not None and float(s["width_in"]) == float(s["default_in"]))}


def _splice_ok_leads(states, holds, any_status=False):
    ""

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
            
            
            "lead": st.get("lead"), "run": list(st.get("run") or []), "binding": st.get("binding")}


def _box_poly(b):
    return [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]


def _clip_area(poly):
    n = len(poly)
    if n < 3:
        return 0.0
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2.0


def _splice_band_hits(st, poly, depth_ft=None):
    ""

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
    ""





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
    ""




    leads = _splice_ok_leads(states, holds, any_status=True)   
    if not leads:
        return {}
    cs = confirmed_selection or {}
    out = {}
    refused = {}
    groups = None   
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
            except Exception:   
                boxes = None
            if boxes is None or any(_splice_band_hits(st, _box_poly(b)) for b in boxes):
                hits.append(f"field repair {r.get('repair_id')}")
        
        
        
        
        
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
    ""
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






CONVEX_LINE_CATEGORIES = ("MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_BASE_SHEET", "MODBIT_REPAIR_CAP_SHEET",
                          "MODBIT_REPAIR_CAP_SHEET")      


class _ConvexRun(NamedTuple):
    edge_id: str          
    face_a_id: str
    face_b_id: str
    run: tuple
    edge_LF: tuple        
    LF: float
    geometry: str
    upper_face_id: str
    lower_face_id: str
    layers: tuple         
    system: str


def _convex_leads(states, holds):
    ""
    out = {}
    for e, st in (states or {}).items():
        if st["status"] != _CONVEX_OVERLAP_OK or st["lead"] in out:
            continue
        if any(r in (holds or {}) for r in st["run"]):
            continue
        out[st["lead"]] = st
    return out


def _convex_safeguards(confirmed_selection, states, holds) -> dict:
    ""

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
    ""


    states = _convex_overlap_states(geom, confirmed_selection)
    refused = _convex_safeguards(confirmed_selection, states, {})
    return {e: (dict(st, status=refused[e]["hold"]) if e in refused else st) for e, st in states.items()}


def _convex_scope_runs(geom, states, holds):
    ""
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
        sys_id = st["system"]                  
        tr = Transition(contact_LF=0.0, edge_total_LF=float(st["LF"]), selected=False, replaced=True, metal=None,
                        convex_mode=st["geometry"], convex_edge_ids=tuple(st["run"]),
                        convex_upper_face_id=st["upper_face_id"], convex_lower_face_id=st["lower_face_id"],
                        convex_lower_base_SF=lay[0][5], convex_upper_base_SF=lay[1][5],
                        convex_lower_cap_SF=lay[2][5], convex_upper_cap_SF=lay[3][5])
        out.append((run, tr, sys_id))
    return out


def _convex_lines_checked(per_transition_lines) -> dict:
    ""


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








MIXED_SHAKE_LINE_CATEGORIES = ("STARTER", "TRANSITION_FLASH")
MIXED_STRIP_CATEGORY = "MODBIT_ADDITIONAL_BASE_SHEET"   
_MIXED_SCOPING_KEYS = (("single_valley_repairs", "a valley repair", "face_id"),
                       ("multi_valley_facets", "a multi-valley repair", "face_id"),
                       ("notch_repairs", "a notch merge", "member_face_ids"),
                       ("penetration_appurtenance_repairs", "an appurtenance repair", "host_face_id"),
                       ("repair_patch_clusters", "a combined repair patch", "host_face_id"),
                       ("wall_runs", "a wall-run answer", "host_face_id"))


class _MixedRun(NamedTuple):
    edge_id: str          
    face_a_id: str
    face_b_id: str
    run: tuple
    edge_LF: tuple        
    LF: float
    mode: str
    shake_face_id: str
    membrane_face_id: str
    shake_system: str
    membrane_system: str
    structure_id: str


def _mixed_leads(states, holds, any_status=False):
    ""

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
    ""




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
                except Exception:   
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
    ""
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
        
        for e, ws in _reinforcement_width_states(geom, cs, holds).items():
            if not ws.get("eligible") or ws.get("status") != _WIDTH_OK or face_id not in str(ws.get("host") or "").split("+"):
                continue
            w = ws.get("width_in") if ws.get("width_in") is not None else ws.get("default_in")
            pg = _pitch_break_zone(geom, face_id, [e], float(w) / 24.0)
            out.append((pg if pg else [(-1e9, -1e9), (1e9, -1e9), (1e9, 1e9), (-1e9, 1e9)],
                        f"the reinforcement strip of {e}"))
    except Exception:   
        out.append(([(-1e9, -1e9), (1e9, -1e9), (1e9, 1e9), (-1e9, 1e9)], "a neighbouring pitch-break answer (unreadable)"))
    return out


def mixed_transition_final_states(geom, confirmed_selection) -> dict:
    ""


    states = _mixed_transition_states(geom, confirmed_selection)
    holds = {e: s for e, s in states.items() if s.get("eligible") and s.get("hold")}
    refused = _mixed_safeguards(geom, confirmed_selection, states, holds)
    return {e: (dict(st, hold=refused[e]["hold"], reason=refused[e]["reason"]) if e in refused else st)
            for e, st in states.items()}


def _mixed_scope_runs(geom, states, holds):
    ""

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
    ""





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
    ""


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
    ""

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
        if p.get(k) is not None and type(p.get(k)) is not bool:     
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
        
        if not isinstance(r, Mapping) or set(r.keys()) - {WALL_RUN_PARAPET_KEY} != set(WALL_RUN_ROW_KEYS):
            raise WallRunError(f"FRAME: a wall-run answer must carry exactly {list(WALL_RUN_ROW_KEYS)} "
                               f"(and '{WALL_RUN_PARAPET_KEY}' only on a PARAPET row); got {r!r}")
        lid, host = r.get("line_id"), r.get("host_face_id")
        if not isinstance(lid, str) or not lid or not isinstance(host, str) or not host:
            raise WallRunError(f"FRAME: a wall-run answer names its line and host facet; got {r!r}")
        
        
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
    ""

    out = {k: row[k] for k in WALL_RUN_ROW_KEYS if k not in ("line_id", "host_face_id")}
    if WALL_RUN_PARAPET_KEY in row:
        out[WALL_RUN_PARAPET_KEY] = row[WALL_RUN_PARAPET_KEY]
    return out


def _wall_assembly_step(geom, confirmed_selection, excluded):
    ""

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
    superseded: Dict[str, str] = {}          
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
                continue                      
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
            
            
            if usable and res.get("supersedes_edge_scope") is True:
                superseded[lid] = structs[0]
            status = ("HELD" if WALL_RUN_UNSUPPORTED_DESIGNATION in kinds else
                      ("PENDING" if kinds else "BILLED"))
            echo.append({**base, "status": status, "holds": kinds, "reasons": reasons, "facts": dict(res["facts"]),
                         "lines": [[ln.category_id, ln.item, float(ln.qty), ln.unit] for ln in res["lines"]]})
    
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


























VALLEY_ASSEMBLIES_KEY = "valley_assemblies"
VALLEY_ASSEMBLY_ROW_KEYS = ("run_id", "line_ids", "host_face_ids", "structure_id", "run_LF", "proposed_method", "assembly",
                            "cap_width_in", "lap_in", "suitability", "confirmed")
VALLEY_SPEC_OPERATION = "valley_assembly_spec"
VALLEY_SUITABILITY_VALUES = ("SUITABLE", "UNSUITABLE", "UNKNOWN")
VALLEY_ASSEMBLY_APPLICATION_METHOD = "VALLEY_ASSEMBLY_APPLICATION_METHOD"   
VALLEY_ASSEMBLY_ANSWER = "VALLEY_ASSEMBLY_ANSWER"                           
VALLEY_ASSEMBLY_STALE = "VALLEY_ASSEMBLY_STALE"                             
VALLEY_ASSEMBLY_INVALID = "VALLEY_ASSEMBLY_INVALID"                         
VALLEY_ONE_SIDED = "VALLEY_ONE_SIDED"                                       
VALLEY_HOST_EXCLUDED = "VALLEY_HOST_EXCLUDED"                               
VALLEY_REPAIR_UNRULED = "VALLEY_REPAIR_UNRULED"                             
VALLEY_CROSS_STRUCTURE = "VALLEY_CROSS_STRUCTURE"                           
VALLEY_STEEP_OR_HIGH = "VALLEY_STEEP_OR_HIGH"                               
VALLEY_TERMINATION = "VALLEY_TERMINATION"                                   
VALLEY_METHOD_MISMATCH = "VALLEY_METHOD_MISMATCH"                           
VALLEY_ALT_CAP_METHOD = "VALLEY_ALT_CAP_METHOD"                             
VALLEY_SUITABILITY = "VALLEY_SUITABILITY"                                   
VALLEY_LAP_BELOW_MINIMUM = "VALLEY_LAP_BELOW_MINIMUM"                       
VALLEY_FIT = "VALLEY_FIT"                                                   
VALLEY_INTERACTION = "VALLEY_INTERACTION"                                   
VALLEY_EDGE_STRIP_INTERACTION = "VALLEY_EDGE_STRIP_INTERACTION"             
VALLEY_BASE_HALF_FT_FALLBACK = None                                         
_VALLEY_TOL = 1e-6
_VALLEY_LEVEL_FT = 0.01                                                     
_VALLEY_LOW_END_TYPES = ("EAVE",)
_VALLEY_HIGH_END_TYPES = ("RIDGE", "HIP")


class ValleyAssemblyError(ValueError):
    ""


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
    except Exception:                                    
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
    ""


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
        except Exception:                                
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
            continue                                     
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
    ""
    lids = [str(o) for o in geom.faces[host].line_ids if str(o) not in run["line_ids"]
            and pid in (geom.lines[o].path[0], geom.lines[o].path[-1])]
    if len(lids) != 1:
        return None, (f"{len(lids)} lines of the facet meet the run's end there" if lids
                      else "no line of the facet meets the run's end there")
    return lids[0], str(geom.lines[lids[0]].type).upper()


def valley_band_zone(geom, host, run, half_ft):
    ""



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
    ""
    out = []
    try:
        polys = _penetrations_with_user_footprints(geom, confirmed_selection, host)
    except Exception:                                    
        return ["a footprint on the facet that could not be read"]
    for k, pg in enumerate(polys):
        pts = [(float(p[0]), float(p[1])) for p in pg]
        if any(_valley_in_poly(p, quad) for p in pts) or any(_valley_in_poly(p, pts) for p in quad) or \
                any(_valley_seg_cross(pts[i], pts[(i + 1) % len(pts)], quad[j], quad[(j + 1) % 4])
                    for i in range(len(pts)) for j in range(4)):
            out.append(f"an opening / footprint (#{k + 1}) on facet {host}")
    return out


def _valley_picks(confirmed_selection, run_of_line):
    ""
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
    ""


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
                 f"{', '.join(missing)} before the valley can be answered. Use “Edges” on page 2.")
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
                 f"suit this valley. Use “Valley work” on page 2.")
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


















VALLEY_RUN_INTERACTION = "VALLEY_RUN_INTERACTION"                         
_VALLEY_OVERLAP_TOL_SF = 1e-6                                            
_VALLEY_PLY_WORDS = (("base_polygon", "valley base"), ("cap_polygon", "valley cap"), ("channel_polygon", "exposed channel"))


def _valley_signed_area(pg):
    return 0.5 * sum(pg[k][0] * pg[(k + 1) % len(pg)][1] - pg[(k + 1) % len(pg)][0] * pg[k][1] for k in range(len(pg)))


def _valley_convex(pg):
    ""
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
    ""

    a, b = _valley_convex(pa), _valley_convex(pb)
    if a is None or b is None:
        return None
    out = a
    for k in range(len(b)):
        (cx1, cy1), (cx2, cy2) = b[k], b[(k + 1) % len(b)]
        side = lambda p: (cx2 - cx1) * (p[1] - cy1) - (cy2 - cy1) * (p[0] - cx1)   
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
    ""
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
    ""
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
    ""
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
    ""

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
    ""


    import hashlib as _hashlib
    import json as _json
    key = (_hashlib.sha256(str(xml_text).encode("utf-8")).hexdigest(), _json.dumps(sel, sort_keys=True, default=str))
    if key not in _FINAL_ONCE:
        _FINAL_ONCE.clear()
        _FINAL_ONCE[key] = assemble_full_roof_scope(xml_text, sel)
    return _FINAL_ONCE[key]


def valley_assembly_final_states(geom, confirmed_selection, xml_text=None):
    ""

    sel = confirmed_selection or {}
    if not sel.get("replaced_facets") or not sel.get(VALLEY_ASSEMBLIES_KEY) or not xml_text:
        return {}
    try:
        r = _final_assembly_once(xml_text, sel)
    except Exception:                                    
        return {}
    return {str(e["run_id"]): e for e in (getattr(r, "valley_assemblies", ()) or ()) if e.get("status") == "BILLED"}






















APPLICATION_METHODS_KEY = "application_methods"
EDGE_ASSEMBLIES_KEY = "edge_assemblies"
APPLICATION_METHOD_ROW_KEYS = ("face_id", "existing", "proposed", "confirmed")
EDGE_ASSEMBLY_ROW_KEYS = ("line_id", "host_face_id", "structure_id", "edge_type", "run_LF", "proposed_method", "method",
                          "metal", "metal_operation", "strip_width_in", "confirmed")
EDGE_ASSEMBLY_EDGE_TYPES = ("EAVE", "RAKE")
EDGE_ASSEMBLY_METHODS = ("METHOD_1", "METHOD_2")
EDGE_ASSEMBLY_METALS = ("DRIP_EDGE", "GUTTER_APRON")          
EDGE_ASSEMBLY_METAL_OPERATIONS = (R_AND_R, "INSTALL_ONLY")     
EDGE_ASSEMBLY_STRIPPED_METHODS = ("METHOD_2",)                 
EDGE_OPTIONS_OPERATION = "edge_assembly_options"               
EDGE_ASSEMBLY_STRIP_WIDTHS_IN = (6.0, 8.0)                     
EXISTING_METHOD_UNKNOWN = "UNKNOWN"


_EDGE_METHOD_SUGGESTION = {"COLD_ADHESIVE": "METHOD_1", "SELF_ADHERING": "METHOD_1",
                           "HOT_MOPPED": "METHOD_2", "TORCH": "METHOD_2"}
EDGE_ASSEMBLY_APPLICATION_METHOD = "EDGE_ASSEMBLY_APPLICATION_METHOD"   
EDGE_ASSEMBLY_ANSWER = "EDGE_ASSEMBLY_ANSWER"                           
EDGE_ASSEMBLY_STALE = "EDGE_ASSEMBLY_STALE"                             
EDGE_ASSEMBLY_STRIP_FIT = "EDGE_ASSEMBLY_STRIP_FIT"                     
EDGE_ASSEMBLY_STRIP_CORNER = "EDGE_ASSEMBLY_STRIP_CORNER"               
EDGE_ASSEMBLY_INTERACTION = "EDGE_ASSEMBLY_INTERACTION"                 
EDGE_ASSEMBLY_AMBIGUOUS_HOST = "EDGE_ASSEMBLY_AMBIGUOUS_HOST"           
_EDGE_TOL = 1e-6


class EdgeAssemblyError(ValueError):
    ""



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
    ""

    try:
        uses = set(_package_uses(system_id))
        choices = _application_choices(system_id)
    except Exception:                                    
        return False
    return {"GUTTER_APRON", "ROOFING_MASTIC"} <= uses and bool(choices) and not declares_course_top_ft(system_id)


def _edge_option_words(system_id):
    ""

    said = require_operation(system_id, EDGE_OPTIONS_OPERATION)() if declares_operation(system_id, EDGE_OPTIONS_OPERATION) else {}
    plain = lambda v: str(v).replace("_", " ").capitalize()
    out = {}
    for name, ids in (("methods", EDGE_ASSEMBLY_METHODS), ("metals", EDGE_ASSEMBLY_METALS), ("operations", EDGE_ASSEMBLY_METAL_OPERATIONS)):
        by = {str(o.get("id")): o for o in (said.get(name) or ())}
        out[name] = [dict(by.get(i) or {"id": i, "label": plain(i)}) for i in ids]
    for m in out["methods"]:                                 
        m["strip_widths_in"] = list(EDGE_ASSEMBLY_STRIP_WIDTHS_IN) if m["id"] in EDGE_ASSEMBLY_STRIPPED_METHODS else []
    names = said.get("installations") or {}
    out["installations"] = {c: str(names.get(c) or plain(c)) for c in _application_choices(system_id) + (EXISTING_METHOD_UNKNOWN,)}
    out["questions"], out["missing"] = dict(said.get("questions") or {}), dict(said.get("missing") or {})      
    
    name = said.get("installed_setting")
    out["installed_setting"] = name if name in dict(roof_system(system_id).profile_settings or ()) else None
    return out


def _edge_line_xy(geom, line_id):
    ""
    line = geom.lines.get(str(line_id))
    pts = [geom.points[p] for p in (getattr(line, "path", None) or ()) if p in geom.points]
    return [[round(float(p[0]), 6), round(float(p[1]), 6)] for p in pts] if len(pts) >= 2 else []


def _application_choices(system_id):
    ""
    settings = dict(roof_system(system_id).profile_settings or ())
    return tuple(str(c) for c in (dict(settings.get("application") or ()).get("choices") or ()))


def _edge_strip_zone(geom, face_id, lid, width_in):
    ""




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
        nx, ny = -nx, -ny                                  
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
    ""
    pg = _splice_slab_clip(_splice_slab_clip(za["polygon"], zb["slab"], zb["depth_ft"]), zb["along"], zb["run_len"])
    return _edge_poly_area(pg) if pg else 0.0


def _edge_ordinary_corner(geom, face_id, la, lb, run_echo, zones):
    ""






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
    ""

    lines = _edge_lines_with_ridge_vents([contrib], {}, edge_details={str(contrib.line_id): dict(detail)})
    if not lines or any(l.unit not in ("LF", "SQ") for l in lines) or any(l.category_id == "DRIP_EDGE" and
                                                                          detail["metal"] != "DRIP_EDGE" for l in lines):
        raise _RegistryWiringError(f"FRAME: {contrib.system_id}'s engine answered edge run {detail['run_id']} with {lines!r}; an "
                                   f"edge assembly is LF metal / mastic lines and at most one SQ stripping-ply line")
    return lines


def _edge_receipts(detail, lines, structure_id):
    ""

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
    ""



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
                continue                                   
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
            words = (f"facet {desig}: say how its roof covering is installed now and how the new one will be, so its edges can be "
                     f"decided. Use “Edges” on page 2.")
            reasons.append(words)
            _pend(EDGE_ASSEMBLY_APPLICATION_METHOD, fid, runs, words)
        app_echo.append({"face_id": fid, "designator": desig, "structure_id": _structure_of_face(geom, fid), "system_id": sid,
                         "choices": list(choices), "options": _edge_option_words(sid), "existing": a["existing"] if a else None,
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
        app_echo.append({"face_id": fid, "designator": fid, "structure_id": None, "system_id": None, "choices": [], "options": None,
                         "existing": a["existing"], "proposed": a["proposed"], "suggested_method": None, "runs": [],
                         "status": "STALE", "reasons": [words]})

    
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
                "options": _edge_option_words(sid), "line_xy": _edge_line_xy(geom, lid),      
                "status": None, "holds": [], "reasons": [], "facts": None, "lines": [], "receipts": []}
        run_echo[lid] = base
        details[lid] = None
        if len(hosts) > 1:
            words = (f"facet {desig}: one {c['edge_type'].lower()} ({lid}) is shared by these facets, so FRAME cannot tell which of them its metal "
                     f"belongs to. It is not counted. Check the roof measurement, or take one of the facets out of the replacement.")
            base.update(status="HELD", holds=[EDGE_ASSEMBLY_AMBIGUOUS_HOST], reasons=[words])
            _hold(base["host_face_id"], lid, EDGE_ASSEMBLY_AMBIGUOUS_HOST, words)
            continue
        if a is None:
            base.update(status="PENDING", holds=[EDGE_ASSEMBLY_APPLICATION_METHOD],
                        reasons=[f"facet {desig}: how the roof covering is installed is not confirmed yet."])
            continue
        if row is None:
            words = (f"facet {desig}, {c['edge_type'].lower()}, {float(c['LF']):.2f} LF: choose the edge metal work. Use “Edges” on page 2.")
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
                words = (f"facet {desig}, {c['edge_type'].lower()} {lid}: the {float(row['strip_width_in']):g} in strip does "
                         f"not fit ({z['problem']}). Choose a narrower strip, or metal without a strip, under “Edges”.")
                base.update(status="HELD", holds=[EDGE_ASSEMBLY_STRIP_FIT], reasons=[words])
                _hold(fid, lid, EDGE_ASSEMBLY_STRIP_FIT, words)
                continue
            zones[lid] = z
            strip_sf = float(z["SF"])
        ready[lid] = {"run_id": lid, "edge_type": c["edge_type"], "run_LF": float(c["LF"]), "method": row["method"],
                      "metal": row["metal"], "metal_operation": row["metal_operation"],
                      "strip_width_in": (float(row["strip_width_in"]) if row["strip_width_in"] is not None else None),
                      "strip_SF": strip_sf}
    
    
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
                
                
                
                
                
                corner = _edge_ordinary_corner(geom, fa, la, lb, run_echo, zones)
                if corner is not None:
                    eave, rake = corner["eave"], corner["rake"]
                    for x, y in ((la, lb), (lb, la)):
                        laps.setdefault(x, []).append({"with": y, "corner_point": corner["point"],
                                                       "overlap_SF": round(float(ov), 6), "over": eave, "under": rake,
                                                       "order": "eave ply over rake ply"})
                    continue
                for x, y in ((la, lb), (lb, la)):
                    words = (f"facet {run_echo[x]['designator']}: the strips on edges {x} and {y} overlap ({ov:.3f} SF) away from an "
                             f"ordinary corner. FRAME has no rule for that overlap. Choose metal without a strip on one of these edges, under “Edges”.")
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
            words = (f"facet {run_echo[lid]['designator']}: the strip on edge {lid} ends at {', '.join(meet)}, which has its own work. "
                     f"FRAME has no rule for where the two meet. Choose metal without a strip on this edge, under “Edges”. The other work keeps "
                     f"its own quantities.")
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
        
        
        e["corner_laps"] = [dict(x) for x in laps.get(lid, ()) if x["with"] in ready]
    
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
    ""




    sel = confirmed_selection or {}
    if not sel.get("replaced_facets") or not sel.get("edge_assemblies") or not xml_text:
        return {}
    try:
        r = _final_assembly_once(xml_text, sel)          
    except Exception:                                    
        return {}
    return {e["run_id"]: e for e in (getattr(r, "edge_assemblies", ()) or ()) if e.get("status") == "BILLED"}





















LAYER_STACKS_KEY = "layer_stacks"
LAYER_STACK_OPERATION = "layer_stack_scope"
LAYER_STACK_ROW_KEYS = ("assignment_id", "kind", "facets", "stack_status", "layers", "board_status", "deck", "substrate_suitable",
                        "confirmed")




LAYER_SURFACE_KEY = "surface_work"
LAYER_SURFACE_DEFER = "DEFER"
LAYER_SURFACE_LAYER_ID = "surface-work"                         
LAYER_SURFACE_OPERATION = "layer_surface_options"
LAYER_WORDS_OPERATION = "layer_entry_words"                     
LAYER_STACK_FACET_KEYS = ("face_id", "structure_id", "area_SF", "existing_method", "proposed_method")






LAYER_STACK_FACET_PRE_BINDING_KEYS = ("face_id", "structure_id", "area_SF")
LAYER_RECORD_KEYS = ("layer_id", "kind", "board_type", "material", "thickness_in", "operation", "suitable", "like_kind")
LAYER_ASSIGNMENT_KINDS = ("GROUP", "OVERRIDE")
LAYER_KINDS = ("ASSEMBLY", "PLY", "COVERING", "BOARD")
LAYER_BOARD_TYPES = ("ISO", "COVER")
LAYER_STATUS_VALUES = ("KNOWN", "UNKNOWN")                      


LAYER_STACK_STATUS_VALUES = ("KNOWN", "PARTIAL", "UNKNOWN")
LAYER_DECK_VALUES = ("CONTINUOUS_WOOD", "SPACED_WOOD", "CONCRETE", "STEEL", "UNKNOWN")
LAYER_SUITABILITY_VALUES = ("SUITABLE", "UNSUITABLE", "UNKNOWN")
LAYER_MEMBRANE_OPERATIONS = ("REMOVE", "RETAIN")
LAYER_BOARD_OPERATIONS = ("RETAIN", "REMOVE_ONLY", R_AND_R)
LAYER_BOARD_MAX_THICKNESS_IN = 12.0
LAYER_STACK_AREA_TOL_SF = 0.01                                  
LAYER_WORK_AREA_DP = 4                                          
LAYER_STACK_STALE = "LAYER_STACK_STALE"                         
LAYER_STACK_SURFACE_CHOICE = "LAYER_STACK_SURFACE_CHOICE"       
LAYER_STACK_INACCESSIBLE = "LAYER_STACK_INACCESSIBLE_REMOVAL"   

LAYER_NOTE_OPEN = "LAYERS_NOT_KNOWN"
LAYER_NOTE_DEFERRED = "SURFACE_DEFERRED"
LAYER_BOARD_RETAIN = "LAYER_BOARD_RETAIN_UNSUITABLE"            
LAYER_BOARD_CHANGED = "LAYER_BOARD_CHANGED_UNRULED"             
LAYER_STACK_LOCALIZED = "LAYER_STACK_LOCALIZED_UNRULED"         


class LayerStackError(ValueError):
    ""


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
    ""
    raw = (confirmed_selection or {}).get(LAYER_STACKS_KEY, ()) or ()
    if not isinstance(raw, (list, tuple)):
        raise LayerStackError("FRAME: layer_stacks must be a list of layer-stack assignment records")
    rows: Dict[str, Dict[str, object]] = {}
    group_of: Dict[str, str] = {}
    override_of: Dict[str, str] = {}
    for r in raw:
        if not isinstance(r, Mapping) or set(r.keys()) - {LAYER_SURFACE_KEY} != set(LAYER_STACK_ROW_KEYS):
            raise LayerStackError(f"FRAME: a layer-stack assignment must carry exactly {list(LAYER_STACK_ROW_KEYS)} (and may carry "
                                  f"{LAYER_SURFACE_KEY}); got {r!r}")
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
        if ss not in LAYER_STACK_STATUS_VALUES:
            raise LayerStackError(f"FRAME: layer-stack {aid}: stack_status must be one of {list(LAYER_STACK_STATUS_VALUES)}; got {ss!r}")
        ls = r.get("layers")
        if not isinstance(ls, (list, tuple)):
            raise LayerStackError(f"FRAME: layer-stack {aid}: layers must be a list (top to bottom)")
        seen: set = {LAYER_SURFACE_LAYER_ID}
        layers = [_ls_layer(aid, lay, seen) for lay in ls]
        if ss == "UNKNOWN" and layers:
            raise LayerStackError(f"FRAME: layer-stack {aid}: an Unknown stack lists no layers (verification required); "
                                  f"got {len(layers)}")
        if ss == "PARTIAL" and not layers:
            raise LayerStackError(f"FRAME: layer-stack {aid}: a list known in part names at least one layer")
        if ss == "KNOWN" and not any(l["kind"] != "BOARD" for l in layers):
            raise LayerStackError(f"FRAME: layer-stack {aid}: a known stack names at least one existing roof assembly, ply or "
                                  f"covering")
        bs = r.get("board_status")
        if not isinstance(bs, Mapping) or set(bs.keys()) != set(LAYER_BOARD_TYPES) \
                or any(v not in LAYER_STATUS_VALUES for v in bs.values()):
            raise LayerStackError(f"FRAME: layer-stack {aid}: board_status states each board type {list(LAYER_BOARD_TYPES)} "
                                  f"as KNOWN or UNKNOWN; got {bs!r}")
        for l in layers:
            if l["kind"] == "BOARD" and bs[l["board_type"]] != "KNOWN" and ss != "PARTIAL":     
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
                     "board_status": dict(bs), "deck": r["deck"], "substrate_suitable": r["substrate_suitable"],
                     LAYER_SURFACE_KEY: _ls_surface_work(aid, r, facets)}
    return rows, group_of, override_of


def _ls_surface_work(aid, r, facets):
    ""
    if LAYER_SURFACE_KEY not in r:                          
        return None
    work = r[LAYER_SURFACE_KEY]                             
    if r.get("substrate_suitable") != "UNSUITABLE":
        raise LayerStackError(f"FRAME: layer-stack {aid}: work is recorded for a surface that is not marked unsuitable; got {work!r}")
    if not isinstance(work, Mapping) or set(work.keys()) != {"choice", "areas"} or not _ls_text(work.get("choice"), 40) \
            or not isinstance(work.get("areas"), (list, tuple)):
        raise LayerStackError(f"FRAME: layer-stack {aid}: {LAYER_SURFACE_KEY} states one choice and its areas; got {work!r}")
    if work["choice"] == LAYER_SURFACE_DEFER:
        if work["areas"]:
            raise LayerStackError(f"FRAME: layer-stack {aid}: work left for after tear-off carries no area; got {work['areas']!r}")
        return {"choice": LAYER_SURFACE_DEFER, "areas": {}}
    areas = {}
    extent = {f["face_id"]: round(f["area_SF"], LAYER_WORK_AREA_DP) for f in facets}
    for a in work["areas"]:
        if not isinstance(a, Mapping) or set(a.keys()) != {"face_id", "area_SF"} or a.get("face_id") not in extent or a["face_id"] in areas:
            raise LayerStackError(f"FRAME: layer-stack {aid}: each surface-work area names one of its facets, once; got {a!r}")
        sf = a["area_SF"]
        
        if not _is_num(sf) or not 0.0 < float(sf) <= extent[a["face_id"]] or round(float(sf), LAYER_WORK_AREA_DP) != float(sf):
            raise LayerStackError(f"FRAME: layer-stack {aid}: facet {a['face_id']}: the surface-work area must be more than 0 and no more "
                                  f"than the facet's {extent[a['face_id']]:.4f} SF, stated to {LAYER_WORK_AREA_DP} decimals at most; got {sf!r}")
        areas[a["face_id"]] = float(sf)
    if set(areas) != set(extent):
        raise LayerStackError(f"FRAME: layer-stack {aid}: surface work needs an area for every facet of the answer; "
                              f"missing {sorted(set(extent) - set(areas))}")
    return {"choice": work["choice"], "areas": areas}


def _layer_surface_choices(system_id):
    ""
    if not declares_operation(system_id, LAYER_SURFACE_OPERATION):
        return []
    return [dict(x) for x in require_operation(system_id, LAYER_SURFACE_OPERATION)()]


def _layer_entry_words(system_id):
    ""

    said = require_operation(system_id, LAYER_WORDS_OPERATION)() if declares_operation(system_id, LAYER_WORDS_OPERATION) else {}
    plain = lambda v: str(v).replace("_", " ").capitalize()
    part = lambda name, ids: {i: {"label": str(((said.get(name) or {}).get(i) or {}).get("label") or plain(i)),
                                  "materials": dict(((said.get(name) or {}).get(i) or {}).get("materials") or {})} for i in ids}
    return {"layers": part("layers", [k for k in LAYER_KINDS if k != "BOARD"]), "boards": part("boards", LAYER_BOARD_TYPES),
            "decks": {d: str((said.get("decks") or {}).get(d) or plain(d)) for d in LAYER_DECK_VALUES if d != "UNKNOWN"}}


def _layer_stack_capable(system_id):
    try:
        return bool(system_id) and declares_operation(system_id, LAYER_STACK_OPERATION)
    except Exception:                                    
        return False


def _ls_open_items(row):
    ""

    if row is None:
        return ["the hidden roof layers", "any insulation or cover board", "the deck"]
    out = []
    if row["stack_status"] != "KNOWN":
        out.append("the hidden roof layers" if row["stack_status"] == "UNKNOWN" else "any other hidden roof layers")      
    listed = {l["board_type"] for l in row["layers"] if l["kind"] == "BOARD"}
    boards = [t for t in LAYER_BOARD_TYPES if row["board_status"][t] == "UNKNOWN"]
    if len(boards) == len(LAYER_BOARD_TYPES) and not listed:
        out.append("any insulation or cover board")
    else:
        out += [f"any {'other ' if t in listed else ''}{'insulation' if t == 'ISO' else 'cover'} board" for t in boards]
    if row["deck"] == "UNKNOWN":
        out.append("the deck")
    if row["substrate_suitable"] == "UNKNOWN":
        out.append("the condition of the surface")
    return out


def _ls_core_holds(row, label):
    ""

    holds = []
    layers = row["layers"]
    names = {l["layer_id"]: f"layer {i} from the top" for i, l in enumerate(layers, start=1)}
    removing = [l["operation"] != "RETAIN" for l in layers]
    first_kept = next((i for i, rem in enumerate(removing) if not rem), len(layers))
    late = [names[l["layer_id"]] for l in layers[first_kept + 1:] if l["operation"] != "RETAIN"]
    if late:
        holds.append((LAYER_STACK_INACCESSIBLE,
                      f"{label}: {', '.join(late)} cannot be removed while {names[layers[first_kept]['layer_id']]} stays in place above it. "
                      f"Set the upper layer to Remove, or keep the lower one."))
    for l in layers:
        if l["kind"] != "BOARD":
            continue
        if l["operation"] == "RETAIN" and l["suitable"] is not True:
            holds.append((LAYER_BOARD_RETAIN,
                          f"{label}: the board at {names[l['layer_id']]} is set to stay but is not confirmed sound and suitable. Confirm it, or "
                          f"choose Remove only or Remove & replace."))
        if l["operation"] == R_AND_R and l["like_kind"] is not True:
            holds.append((LAYER_BOARD_CHANGED,
                          f"{label}: the board at {names[l['layer_id']]} is set to be replaced with a different board. FRAME supports only a "
                          f"like-kind replacement here. Choose like kind, or Remove only."))
    return holds


def _layer_stack_step(geom, confirmed_selection, excluded, components, field_repair_echo=(), patch_clusters=()):
    ""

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

    
    stale_ids = set()
    
    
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
                    words = (f"facet {_desig(fid)}: roof layers are entered for a facet whose only work is a localized repair. FRAME supports "
                             f"these entries only where the whole facet is replaced. Remove them under “Under the roof covering”, or replace the "
                             f"whole facet.")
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
                entered = (row[LAYER_SURFACE_KEY] or {"areas": {}})["areas"].get(fid)
                live = round(_replacement_facet_area(geom, fid), LAYER_WORK_AREA_DP)
                if entered is not None and entered > live:
                    why = f"the area entered for its surface is {entered:.4f} SF and the facet measures {live:.4f} SF"
            if why is None:
                continue
            words = (f"facet {_desig(fid)}: what was entered under “Under the roof covering” no longer applies ({why}). Enter it again on "
                     f"page 2, or remove it.")
            _pend(LAYER_STACK_STALE, fid, (fid,), words)
            stale_ids.add((aid, fid))
            echo.append({"face_id": fid, "designator": _desig(fid), "structure_id": None, "assignment_id": aid,
                         "assignment_kind": row["kind"], "status": "STALE", "holds": [], "reasons": [words]})

    
    unchosen: Dict[Tuple[str, str], List[str]] = {}     
    surface_choices: Dict[str, List[Mapping[str, object]]] = {}
    entry_words: Dict[str, Mapping[str, object]] = {}   
    units, unit_ctx = [], []
    for fid, sid in eligible.items():
        aid = override_of.get(fid) or group_of.get(fid)
        area = _replacement_facet_area(geom, fid)
        sid_struct = _structure_of_face(geom, fid)
        base = {"face_id": fid, "designator": _desig(fid), "structure_id": sid_struct, "system_id": sid, "area_SF": area,
                "assignment_id": aid, "assignment_kind": rows[aid]["kind"] if aid else None, "status": None, "holds": [],
                "reasons": [], "stack_status": None, "deck": None, "substrate_suitable": None, "board_status": None,
                "layers": [], "removal_facts": [], "retained": [], "installed": [], "receipts": [], "buildup_change_in": None,
                LAYER_SURFACE_KEY: None, "notes": []}
        echo.append(base)
        if sid not in surface_choices:
            surface_choices[sid] = _layer_surface_choices(sid)
        base["surface_choices"] = [dict(x) for x in surface_choices[sid]]
        base["area_limit_SF"] = round(area, LAYER_WORK_AREA_DP)               
        if sid not in entry_words:
            entry_words[sid] = _layer_entry_words(sid)
        base["entry_words"] = entry_words[sid]
        if aid is None:                                  
            base.update(status="OPEN", notes=[{"kind": LAYER_NOTE_OPEN, "items": _ls_open_items(None)}])
            continue
        row = rows[aid]
        base.update(stack_status=row["stack_status"], deck=row["deck"], substrate_suitable=row["substrate_suitable"],
                    board_status=dict(row["board_status"]), layers=[dict(l) for l in row["layers"]])
        if (aid, fid) in stale_ids:
            base.update(status="PENDING", holds=[LAYER_STACK_STALE],
                        reasons=[f"facet {_desig(fid)}: its layer-stack answer {aid} must be confirmed again."])
            continue
        label = f"facet {_desig(fid)}"
        work = row[LAYER_SURFACE_KEY]
        if row["substrate_suitable"] == "UNSUITABLE" and work is None:          
            words = (f"facet {_desig(fid)}: the surface is marked not suitable. Choose what work to add, or choose Decide after tear-off, under "
                     f"“Under the roof covering”.")
            unchosen.setdefault((str(sid_struct or ""), aid), []).append(fid)
            also = _ls_core_holds(row, label)               
            base.update(status="PENDING", holds=[LAYER_STACK_SURFACE_CHOICE] + [k for k, _w in also], reasons=[words] + [w for _k, w in also])
            for k, w in also:
                unsupported.append(_unsupported_record(geom, fid, "layer_stack", f"LAYER STACK {aid}: {k}", confirmed_selection,
                                                       Exception(w), "PACKAGE_REFUSED"))
            continue
        if work is not None:
            if work["choice"] != LAYER_SURFACE_DEFER and work["choice"] not in {x["id"] for x in surface_choices[sid]}:
                raise LayerStackError(f"FRAME: layer-stack {aid}: facet {fid}: {work['choice']!r} is not surface work its covering records")
            base[LAYER_SURFACE_KEY] = {"choice": work["choice"], "area_SF": work["areas"].get(fid)}
        open_items = _ls_open_items(row)
        base["notes"] = ([{"kind": LAYER_NOTE_DEFERRED, "items": []}] if work is not None and work["choice"] == LAYER_SURFACE_DEFER else []) \
            + ([{"kind": LAYER_NOTE_OPEN, "items": open_items}] if open_items else [])
        holds = _ls_core_holds(row, label)
        if holds:
            base.update(status="HELD", holds=[k for k, _w in holds], reasons=[w for _k, w in holds])
            for k, w in holds:
                unsupported.append(_unsupported_record(geom, fid, "layer_stack", f"LAYER STACK {aid}: {k}", confirmed_selection,
                                                       Exception(w), "PACKAGE_REFUSED"))
            continue
        units.append({"face_id": fid, "structure_id": sid_struct, "label": label, "area_SF": area,
                      "layers": [dict(l) for l in row["layers"]], "deck": row["deck"],
                      LAYER_SURFACE_KEY: ({"choice": work["choice"], "layer_id": LAYER_SURFACE_LAYER_ID, "area_SF": work["areas"][fid]}
                                          if work is not None and work["choice"] != LAYER_SURFACE_DEFER else None)})
        unit_ctx.append((sid, base, aid))
    for (_struct, _aid), fids in unchosen.items():
        _pend(LAYER_STACK_SURFACE_CHOICE, fids[0], fids,
              f"facet{'s' if len(fids) != 1 else ''} {', '.join(_desig(f) for f in fids)}: the surface is marked not suitable. Choose what work to "
              f"add, or choose Decide after tear-off, under “Under the roof covering”.")

    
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
                                 "thickness_in": (float(inst["thickness_in"]) if inst["thickness_in"] is not None else None),
                                 "item": ln.item, "SF": float(inst["SF"])})
            if len(out.get("lines") or ()) != len(out.get("installed") or ()):
                raise ValueError(f"FRAME: {sid}'s layer_stack_scope returned lines and installed facts that do not pair")
            rem_boards = sum(float(f["thickness_in"]) for f in out.get("removal_facts") or () if f.get("kind") == "BOARD")
            unsized = any(f["thickness_in"] is None for f in out.get("installed") or ())    
            new_boards = 0.0 if unsized else sum(float(f["thickness_in"]) for f in out.get("installed") or ())
            base.update(status="RELEASED", removal_facts=[dict(f) for f in out.get("removal_facts") or ()],
                        retained=[dict(f) for f in out.get("retained") or ()],
                        installed=[dict(f) for f in out.get("installed") or ()], receipts=receipts,
                        buildup_change_in=None if unsized else round(float(new_boards) - float(rem_boards), 4))
    echo.sort(key=lambda e: (_struct_sort_key(str(e.get("structure_id") or "")), _id_sort_key(str(e["face_id"])),
                             str(e.get("assignment_id") or "")))
    return lines, pending, unsupported, tuple(echo)


def layer_stack_totals(echo, structure_id=None):
    ""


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











NATIVE_PARAPET_TYPE = "PARAPET"
NATIVE_PARAPET_CONTACT_UNSUPPORTED = "NATIVE_PARAPET_CONTACT_UNSUPPORTED"
NATIVE_PARAPET_UNASSOCIATED = "NATIVE_PARAPET_UNASSOCIATED"
NATIVE_PARAPET_SUMMARY_WITHOUT_LINES = "NATIVE_PARAPET_SUMMARY_WITHOUT_LINES"
NATIVE_PARAPET_SUMMARY_NAMES = ("TotalParapetsCount", "TotalParapetsLength")
_NATIVE_ROOF_LEVEL = "(roof — EagleView XML)"


def _native_parapet_lines(geom) -> Tuple[str, ...]:
    return tuple(sorted((lid for lid, ln in geom.lines.items()
                         if str(getattr(ln, "type", "") or "").strip().upper() == NATIVE_PARAPET_TYPE), key=_id_sort_key))






_NATIVE_SUMMARY_TAG_START = re.compile(r"<ATTRIBUTE(?=[\s/>])")
_NATIVE_SUMMARY_TAG_BODY = re.compile(r"((?:[^>\"'<]|\"[^\"<]*\"|'[^'<]*')*)>")   
_NATIVE_SUMMARY_ATTR = re.compile(r"\s*([A-Za-z_:][-\w.:]*)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
_NATIVE_SUMMARY_ENTITY = re.compile(r"&(?:#x([0-9A-Fa-f]+)|#([0-9]+)|([A-Za-z]+));")
_XML_PREDEFINED_ENTITIES = {"lt": "<", "gt": ">", "amp": "&", "quot": '"', "apos": "'"}


def _native_summary_text(raw):
    ""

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
    ""



    out = []
    text = str(xml_text or "")
    for start in _NATIVE_SUMMARY_TAG_START.finditer(text):
        pos = start.end()
        body_m = _NATIVE_SUMMARY_TAG_BODY.match(text, pos)
        if body_m:
            body, readable = body_m.group(1), True
        else:                                      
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
            if key in attrs:                       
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
            except Exception:  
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
    ""

    first = str(face_id).split("+")[0]
    face = geom.faces.get(first)
    return (getattr(face, "structure_id", "") or "") if face is not None else ""


def _with_measured_building(geom: EagleViewGeometry, component: ComponentAssembly) -> ComponentAssembly:
    """ANDRPT1: the component with the ONE building the measurement puts its facet(s) on; None when there is not exactly one."""
    on = {_structure_of_face(geom, f) if f in geom.faces else None for f in str(component.face_id).split("+")}
    return replace(component, structure_id=next(iter(on)) if len(on) == 1 else None)


def _held_boundary_edge_filter(contribs, transition_holds):
    ""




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
                            edge_details=None,
                            beside=None) -> Tuple[Tuple[str, Tuple[AggregatedScopeLine, ...]], ...]:
    ""




    comps_by_structure: "MutableMapping[str, List]" = {}
    for comp in components:
        comps_by_structure.setdefault(_structure_of_face(geom, comp.face_id), []).append(comp)
    
    _ws08_seam_s = _ws08_seam_runs(geom, _ws08_groups(geom, {tuple(c.source_ids): c for c in emit_merged_slope_candidates(geom)},
                                                      confirmed_selection))

    trans_by_structure: "MutableMapping[str, List]" = {}
    trans_sys_by_structure: "MutableMapping[str, List[str]]" = {}        
    _profile = _shake_measurements_from_selection(confirmed_selection)   
    if active_transitions:
        selected_ids = set(selected_transition_repairs(confirmed_selection))
        metal_facts = transition_metal_facts(confirmed_selection)      
        path_r_ids = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}   
        valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
        for t in active_transitions:
            sid = _structure_of_face(geom, t.face_a_id)
            trans_sys_by_structure.setdefault(sid, []).append(system_for_facets(
                (t.face_a_id, t.face_b_id), confirmed_selection, f"module2_assembly: the per-structure transition {t.edge_id}"))
            trans_by_structure.setdefault(sid, []).append(Transition(
                contact_LF=transition_contact_lf(geom, t, valley_ids, confirmed_selection),   
                edge_total_LF=float(t.edge_total_LF),
                selected=t.edge_id in selected_ids,
                metal=metal_facts.get(str(t.edge_id)),
                replaced=t.edge_id in path_r_ids,
                reinforcement_width_in=(reinforcement_widths or {}).get(str(t.edge_id)),   
                **(splice_kwargs or {}).get(str(t.edge_id), {})))                          
    
    
    for _run, _tr, _sys in (convex_scope or ()):
        sid = _structure_of_face(geom, _run.face_a_id)
        trans_sys_by_structure.setdefault(sid, []).append(_sys)
        trans_by_structure.setdefault(sid, []).append(_tr)
    
    
    for _mrun, _mtr, _msys in (mixed_scope or ()):
        _msid = _structure_of_face(geom, _mrun.shake_face_id)
        trans_sys_by_structure.setdefault(_msid, []).append(_msys)
        trans_by_structure.setdefault(_msid, []).append(_mtr)

    
    
    
    _cl_by_structure: "MutableMapping[str, List[ScopeLine]]" = {}
    for _sid, _l in component_lines:
        _cl_by_structure.setdefault(_sid, []).append(_l)
    out: List[Tuple[str, Tuple[AggregatedScopeLine, ...]]] = []
    for sid in sorted(set(comps_by_structure) | set(_cl_by_structure), key=_struct_sort_key):
        if sid not in comps_by_structure:
            out.append((sid, tuple(_aggregate_lines(_cl_by_structure[sid]))))
            if beside is not None:
                beside.extend(_beside_rows(sid, "OTHER", _cl_by_structure[sid]))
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
            
            if comp.edge_contributions:
                _csys = system_for_facet(comp.face_id, confirmed_selection)
                edge_contribs.extend(replace(c, system_id=_csys) for c in comp.edge_contributions)
        deduped = _dedupe_edge_contributions(_held_boundary_edge_filter(edge_contribs, transition_holds))   
        _sup_ids = frozenset(l for l, s in (superseded or {}).items() if s == sid)
        deduped = _ws08_join_seam_runs(deduped, geom, _ws08_seam_s,                                  
                                       keep_ids=frozenset(_ridge_vents(confirmed_selection)) | frozenset(edge_details or {}) | _sup_ids)
        edge_lines = _edge_lines_with_ridge_vents(deduped, _ridge_vents(confirmed_selection),   
                                                  edge_details=edge_details,   
                                                  superseded=frozenset(l for l, s in (superseded or {}).items() if s == sid))
        
        
        _groups: Dict[str, List[Transition]] = {}
        for _sys, tr in zip(trans_sys_by_structure.get(sid, ()), trans_by_structure.get(sid, ())):
            _groups.setdefault(_sys, []).append(tr)
        trans_lines = tuple(l for _sys, _trs in _groups.items()
                            for l in roof_system(_sys).expand_scope(M1Interface(transitions=_trs, measured_profile=_profile),
                                                                    repair_factor=1.0))
        out.append((sid, tuple(_aggregate_lines([*non_edge, *edge_lines, *trans_lines,
                                                 *_cl_by_structure.get(sid, ())]))))
        if beside is not None:
            beside.extend([*_beside_rows(sid, "EDGE", edge_lines), *_beside_rows(sid, "OTHER", [*trans_lines, *_cl_by_structure.get(sid, ())])])
    return tuple(out)
















JACK_COMPONENT_CITATION = "vent-pipe termination"


def _jack_component_lines(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object]):
    ""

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















CHIMNEY_TOP_CITATION = "chimney top — Remove & Replace"


def _chimney_top_lines(geom: EagleViewGeometry, confirmed_selection: Mapping[str, object]):
    ""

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
    ""
    import re as _re
    m = _re.search(r"(\d+)$", str(sid))
    return (0, int(m.group(1))) if m else (1, str(sid))


def _with_field_anchor(lines, anchor: str):
    ""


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


def billed_row(line) -> Tuple[object, ...]:
    """FRAME ANDINT2 (F2): what makes a billed row itself: category, item, unit, gate, code, covering and quantity. Its citation may be tidied later."""
    return tuple(getattr(line, k, None) for k in ("category_id", "item", "unit", "gate", "xact_code", "material_profile_id", "qty"))


def _beside_rows(place, kind, lines) -> List[Tuple[str, str, str, str, float]]:
    """FRAME ANDINT3 (N4): billed lines that no component carries, as they were billed."""
    return [(str(place), kind, str(l.category_id), str(l.unit), float(l.qty)) for l in lines]


def _aggregate_lines(lines: Iterable[ScopeLine]) -> List[AggregatedScopeLine]:
    ""










    totals: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], float] = {}
    items: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], str] = {}
    cites: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], List[str]] = {}
    mats: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], set] = {}
    rcpts: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], List[object]] = {}   
    froms: MutableMapping[Tuple[str, str, str, Optional[str], str, Optional[str]], List[str]] = {}      
    for line in lines:
        code = getattr(line, "xact_code", None)
        
        
        
        
        
        item_key = str(getattr(line, "item", line.category_id) or line.category_id).strip().casefold()
        material = getattr(line, "material_profile_id", None)
        key = (line.category_id, line.unit, line.gate, code, item_key,
               material if material_splits(line.category_id) else None)
        totals[key] = totals.get(key, 0.0) + float(line.qty)
        
        
        
        
        
        
        _c = getattr(line, "citation", None)
        _cl = cites.setdefault(key, [])
        if _c not in (None, "") and _c not in _cl:
            _cl.append(_c)
        _from = getattr(line, "provenance", None)
        if _from and _from not in froms.setdefault(key, []):
            froms[key].append(_from)
        mats.setdefault(key, set()).add(material)
        if getattr(line, "field_receipt", None) is not None:                 
            rcpts.setdefault(key, []).append(line.field_receipt)
        
        
        default_item = getattr(line, "item", line.category_id) or line.category_id
        items.setdefault(key, _XACT_SIZE_LABEL.get(code, default_item) if code else default_item)
    out = [AggregatedScopeLine(item=items[k], category_id=k[0], unit=k[1], gate=k[2],
                               qty=round(v, 4), xact_code=k[3],
                               citation=("; ".join(cites[k]) if cites.get(k) else None),
                               material_profile_id=(next(iter(mats[k])) if len(mats[k]) == 1 else None),
                               field_receipts=tuple(rcpts.get(k, ())),
                               provenance=("; ".join(froms[k]) if froms.get(k) else None))
           for k, v in totals.items()]  
    return sorted(out, key=_trade_order_key)











_CORE_TRADE_ORDER = (
    
    
    "FIELD_TEAROFF", "FIELD_COVERING", "FIELD_FELT", "IWS", "APPURT_IWS",
    "STARTER", "DRIP_EDGE", "RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP", "GABLE_CORNICE",
    
    "VALLEY_METAL", "STEP_FLASH", "TRANSITION_FLASH", "ENDWALL_FLASH",
    "CHIMNEY_FLASH", "SKYLIGHT_FLASH", "PIPE_JACK_FLASH",
    
    "BOX_VENT", "TURBINE_VENT", "RIDGE_VENT", "VENT_CAP", "RAIN_CAP", "RAIN_CAP_COLLAR", "CHIMNEY_CHASE_COVER",
    "FLUE_CAP", "CHIMNEY_SHROUD",                     
    
    "GENERAL_LABOR", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE",
    
    "UNMAPPED",
)


def _trade_order(system_id=None):
    ""




    if system_id is None:
        system_id = sole_category_package("module2_assembly._trade_order() with no system (a reader of the canonical order)")
    return (field_category_id(system_id),) + _CORE_TRADE_ORDER


def _trade_rank(system_id=None):
    ""
    order = _trade_order(system_id)
    return {cat: i for i, cat in enumerate(order)}, len(order)


_STEEP_TIER_RANK = {"STEEP_7-9": 0, "STEEP_10-12": 1, "STEEP_>12": 2}


def _trade_order_key(line: AggregatedScopeLine):
    
    
    
    
    if material_splits(line.category_id):
        ranks, unknown = _trade_rank(line_system(line, "module2_assembly._trade_order_key: a line with no material"))
    else:
        ranks, unknown = {cat: i + 1 for i, cat in enumerate(_CORE_TRADE_ORDER)}, len(_CORE_TRADE_ORDER) + 1
    rank = ranks.get(line.category_id, unknown)
    tier = _STEEP_TIER_RANK.get(line.xact_code or "", 0)
    return (rank, line.category_id, tier, line.unit, line.gate, line.xact_code or "")


def _field_unit_order(by_unit):
    ""
    order = [u for u in ("SQ", "EA") if u in by_unit] + sorted(u for u in by_unit if u not in ("SQ", "EA"))
    return [((by_unit[u][0] if len(by_unit[u]) == 1 else round(sum(float(q) for q in by_unit[u]), 4)), u) for u in order]


def field_quantities_by_system(result):
    ""





    by_system = {}
    for line in getattr(result, "aggregated_scope", None) or ():
        if not material_splits(line.category_id):
            continue
        sysid = line_system(line, "module2_assembly.field_quantities_by_system: a line with no material")
        if line.category_id == field_category_id(sysid):
            by_system.setdefault(sysid, {}).setdefault(str(line.unit), []).append(line.qty)
    return {sysid: _field_unit_order(by_system[sysid]) for sysid in sorted(by_system)}


def field_by_system_display(result):
    ""




    from category_display_names import category_display_name   
    return [{"system_id": sid, "label": str(category_display_name(field_category_id(sid)) or sid),
             "figures": [[float(q), str(u)] for q, u in figs]}
            for sid, figs in field_quantities_by_system(result).items()]


def measured_building_names(by_structure, facet_counts):
    ""
    from manual_carrier_entry import building_labels
    labels = building_labels([*(s for s, _n in facet_counts), *(s for s, _l in by_structure)])
    return {sid: _building_words(labels, sid) for sid in labels} if any(labels.values()) else {}


def field_by_building_display(by_structure, facet_counts):
    ""



    from manual_carrier_entry import building_labels
    labels = building_labels([*(s for s, _n in facet_counts), *(s for s, _l in by_structure)])
    if not any(labels.values()):
        return ()
    return tuple({"structure_id": sid, "building": _building_words(labels, sid),
                  "systems": field_by_system_display(SimpleNamespace(aggregated_scope=lines))} for sid, lines in by_structure)


def _building_words(labels, structure_id):
    ""
    sid = str(structure_id or "")
    return f"{labels[sid]} ({sid})" if sid else labels[sid]


def _edge_place(of, labels):
    ""
    if not of:
        return "on no roof facet"
    named = " and ".join(_building_words(labels, s) for s in sorted(of, key=_struct_sort_key) if s)
    return " and ".join(([f"on facets of {named}"] if named else []) + (["on facets in no named building"] if "" in of else []))


def field_quantities(result):
    ""
















    by_system = field_quantities_by_system(result)
    if len(by_system) > 1:
        raise RegistryWiringError(
            f"FRAME v104d: module2_assembly.field_quantities — this scope has field covering from "
            f"{len(by_system)} roof systems ({list(by_system)}), and one claim-level figure would either sum two "
            f"different coverings or pick one. Fix: read module2_assembly.field_quantities_by_system(result), "
            f"which answers per system.")
    return next(iter(by_system.values()), [])


def field_summary(result):
    ""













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
    ""






























    out = set()
    for vid, faces in valley_pairs.items():
        if len(faces) < 2:
            continue
        if len({system_for_facet(f, confirmed_selection) for f in faces}) > 1:
            out.add(str(vid))
    return frozenset(out)


def boundary_valley_repair_refusals(geom: EagleViewGeometry, confirmed_selection) -> list:
    ""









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
    ""
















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
                continue                      
            for coursed_face in faces:
                if coursed_face == flat_face:
                    continue
                
                
                
                
                
                
                
                
                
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
    ""


































    if not boundary_valleys:
        return ()
    
    
    
    if str(face_id) not in {str(_as_mapping(_it)["face_id"])
                            for _it in confirmed_selection.get("replaced_facets", ())}:
        return ()
    out: List[Edge] = []
    this_system = system_for_facet(face_id, confirmed_selection)
    for vid in valley_ids:
        vid = str(vid)
        if vid not in boundary_valleys:
            continue
        
        
        
        
        others = [f for f in valley_pairs.get(vid, ()) if str(f) != str(face_id)]
        if not others:
            continue
        other_system = system_for_facet(str(others[0]), confirmed_selection)
        total_lf = float(geom.valley_lengths.get(vid, 0.0))
        if total_lf <= 0:
            continue
        
        
        
        
        
        
        
        
        
        
        
        
        contact_lf = total_lf
        out.append(Edge(SYSTEM_BOUNDARY, contact_lf, total_lf,
                        boundary_system_id=str(other_system),
                        tie_in_extent_ft=float(system_boundary_tie_in_ft(this_system, other_system,
                                                                         shake_measurements))))
    return tuple(out)


def _claim_valley_lf_once(geom: EagleViewGeometry, valley_id: str, selected_valley_ids: Sequence[str],
                          claimed: set[str], boundary_valleys: frozenset = frozenset()) -> float:
    
    
    
    if valley_id in boundary_valleys:
        return 0.0
    if valley_id not in selected_valley_ids or valley_id in claimed:
        return 0.0
    claimed.add(valley_id)
    return float(geom.valley_lengths[valley_id])


def _require_valley_borders_face(geom: EagleViewGeometry, valley_id: str, face_id: str) -> None:
    if valley_id not in geom.lines or geom.lines[valley_id].type.upper() != "VALLEY":
        raise ValueError(f"missing valley candidate {valley_id}")
    if face_id not in geom.faces:      
        raise ValueError(f"{face_id} is not a facet of this roof report (a stale or unknown facet id)")
    if valley_id not in geom.faces[face_id].line_ids:
        raise ValueError(f"{valley_id} does not border {face_id}")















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
    "SCUPPER": (),          
    "CURB": (),             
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
    ""
    return str(s).encode("utf-16-be", "surrogatepass")


def _lsc_num(x) -> str:
    ""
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
    n = len(ip) - lead_zeros + e10          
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
    ""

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
    ""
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
    elif kind == "SCUPPER":                         
        _lsc_scupper_static(f, where)
    elif kind == "CURB":                            
        _lsc_curb_static(f, where)


def lsc_validate_shapes(confirmed_selection):
    ""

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
            
            
            r = recs[i] = dict(r, facts=_lsc_b_empty(kind))
        elif (kind == "CURB" and isinstance(r["facts"], Mapping)
              and set(r["facts"].keys()) == set(_LSC_FACT_KEYS["CURB"]) - {"minimum_clearance_override_in", "wood_rebuild"}):
            
            
            r = recs[i] = dict(r, facts=dict(_lsc_curb_legacy(r["facts"], where), wood_rebuild=None))
        elif (kind == "CURB" and isinstance(r["facts"], Mapping)
              and set(r["facts"].keys()) == set(_LSC_FACT_KEYS["CURB"]) - {"wood_rebuild"}):
            
            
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
    ""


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
    ""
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
    if rec["kind"] == "CURB" and facts.get("wood_rebuild", 0) is None:     
        del facts["wood_rebuild"]
    out = {"v": 1, "object_id": rec["object_id"], "roof": roof, "kind": rec["kind"], "facts": facts,
           "hosts": [dict(r) for r in _lsc_object_rows(rec, by_key)], "facets": facets, "line_ids": list(rec["line_ids"]),
           "junction_point_id": rec["junction_point_id"]}
    if rec["kind"] in _LSC_B_KINDS:                 
        out["context"] = _lsc_b_context(rec, by_key, geom, sel)
    return out


def _lsc_changed_sections(stored, now):
    try:
        old = _lsc_json.loads(stored)
    except ValueError:
        return ["binding"]
    out = []
    for k in ("roof", "object_id", "hosts", "facets", "line_ids", "junction_point_id", "kind", "context"):   
        if old.get(k) != now.get(k):
            out.append(k)
    of, nf = old.get("facts") or {}, now.get("facts") or {}
    for k in sorted(set(of) | set(nf)):
        if of.get(k) != nf.get(k):
            out.append(f"facts.{k}")
    return out or ["binding"]


def _lsc_geometry(geom, rec, by_key):
    ""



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
    ""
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
    ""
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
    ""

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
    ""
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


















from fractions import Fraction as _LscFr   
from shared_category_registry import (low_slope_b_line_problems, low_slope_b_line_spec,   
                                      LOW_SLOPE_NAILER_PROFILES,
                                      LOW_SLOPE_WOOD_PROFILES, LOW_SLOPE_FRAME_STOCK,     
                                      LOW_SLOPE_FINISH_FAMILIES)                          
from shared_category_registry import package_categories as _lsc_package_owned   

_LSC_B_KINDS = ("SCUPPER", "CURB")
_LSC_B_DEFAULTS = {"occupant_note": "", "skylight_distinct_confirmed": False}   
LSC_CURB_TARGET_IN = 8          
LSC_CURB_MIN_OTHER_IN = LSC_CURB_TARGET_IN   
LSC_CURB_MIN_SKYLIGHT_IN = 4    


_LSC_METHODS = ("METHOD_1", "METHOD_2")




_LSC_NAILER_CHOICES = tuple(LOW_SLOPE_NAILER_PROFILES) + tuple(LOW_SLOPE_FINISH_FAMILIES)
_LSC_THIN_IN = _LscFr("0.75")
_LSC_THICK_IN = _LscFr("1.5")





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
for _p in LOW_SLOPE_WOOD_PROFILES:                                        
    _LSC_PART_WORDS["WOOD_FRAME_" + _p] = f"{_p.replace('X', '×')} on-edge curb frame"
    _LSC_PART_WORDS["WOOD_REMOVE_" + _p] = f"existing {_p.replace('X', '×')} curb lumber"
    _LSC_PART_WORDS["WOOD_FINISH_" + _p] = f"{_p.replace('X', '×')} flat finishing course"
del _p
_LSC_PART_WORDS.update({                                                  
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
    ""

    return {k: _LSC_B_DEFAULTS.get(k) for k in _LSC_FACT_KEYS[kind]}


def lsc_curb_minimum(f):
    ""


    occ = f["occupant_kind"]
    default = _LscFr(LSC_CURB_MIN_SKYLIGHT_IN if occ == "SKYLIGHT" else LSC_CURB_MIN_OTHER_IN)
    ov = f["minimum_clearance_override_in"]
    req = _lsc_fr(ov) if ov is not None else default
    src = "OVERRIDE" if ov is not None else ("SKYLIGHT_DEFAULT" if occ == "SKYLIGHT" else "DEFAULT")
    return {"default": default, "required": req, "source": src, "provisional": occ is None, "skylight": occ == "SKYLIGHT"}


def _lsc_curb_min_words(m):
    ""
    d, r = _lsc_num(float(m["default"])), _lsc_num(float(m["required"]))
    if m["source"] == "OVERRIDE":
        return f"{r} in, set by the estimator (the {d} in {'skylight-curb' if m['skylight'] else 'curb'} default is the lowest allowed)"
    if m["provisional"]:
        return f"{r} in, provisional until the occupant is answered (the 4 in skylight minimum is never assumed)"
    return f"{r} in, the {'skylight-curb' if m['source'] == 'SKYLIGHT_DEFAULT' else 'curb'} default"


def _lsc_curb_legacy(facts, where="shared low-slope object (r1c CURB form)"):
    ""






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
            pass                              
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
    _lsc_enum(f["nailer_profile"], _LSC_NAILER_CHOICES, f"{where}.nailer_profile")      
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
    ov = f["minimum_clearance_override_in"]     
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
    _lsc_na(f, ("wood_rebuild",), op == "R_AND_R", where, "only a replaced curb has a rebuild takeoff")      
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
    rb = q.get("rebuild") or {}                    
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
    ""
    return _LscFr(repr(float(x)))


def _lsc_wood_static(w, where):
    ""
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
    ""
    t, w, unit = LOW_SLOPE_WOOD_PROFILES[profile]
    return unit, (lf if unit == "LF" else _LscFr(t) * _LscFr(w) * lf / 12)


def _lsc_courses(need):
    ""
    n = -((-need) // _LSC_THIN_IN)
    return int(n), int(n // 2), int(n % 2)


def _lsc_rebuild_plan(w, target):
    ""

    out = {}
    bs, d = w["base_stock"], w["support_to_finished_in"]
    base_h = _LscFr(LOW_SLOPE_FRAME_STOCK[bs]) if bs is not None else None
    if bs is not None:
        out.update(base_stock=bs, base_height_in=float(base_h))
    if d is not None:
        out["support_to_finished_in"] = float(d)
    if bs is None and d is not None:
        
        
        
        adv_total = target + _lsc_fr(d)
        fit = [s for s in LOW_SLOPE_FRAME_STOCK if _LscFr(LOW_SLOPE_FRAME_STOCK[s]) <= adv_total] if adv_total > 0 else []
        if fit:
            out.update(advisory_stock=max(fit, key=lambda s: _LscFr(LOW_SLOPE_FRAME_STOCK[s])), advisory_total_in=float(adv_total))
    if bs is None or d is None:
        return out, None
    need_total = target + _lsc_fr(d)          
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
    new = {}                                   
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
        return out, post                       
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
    ""


    out = {}
    if f["length_in"] is not None and f["width_in"] is not None:
        out["perimeter_lf"] = float(2 * (_lsc_fr(f["length_in"]) + _lsc_fr(f["width_in"])) / 12)
    op = f["curb_operation"]
    pre = None
    if f["existing_clearance_in"] is not None and f["net_buildup_in"] is not None:
        pre = _lsc_fr(f["existing_clearance_in"]) - _lsc_fr(f["net_buildup_in"])
        out["pre_in"] = float(pre)
    mn = lsc_curb_minimum(f)                   
    target = mn["required"]
    out.update(required_min_in=float(target), default_min_in=float(mn["default"]), min_source=mn["source"],
               min_provisional=mn["provisional"])
    post = None
    if op == "RETAIN" and pre is not None:
        post = pre
    elif op == "R_AND_R" and isinstance(f.get("wood_rebuild"), Mapping):
        
        
        out["rebuild"], post = _lsc_rebuild_plan(f["wood_rebuild"], target)
    elif op == "RAISE_EXTEND" and pre is not None and pre > 0 and pre < target and f["nailer_profile"] in LOW_SLOPE_FINISH_FAMILIES:
        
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
                raw = (_LscFr(t) * _LscFr(w) * inst / 12) if unit == "BF" else None   
                plan.append({"profile": prof, "courses": c, "gain_in": float(g), "installed_lf": float(inst), "released_unit": unit,
                             "raw_bf": float(raw) if raw is not None else None,
                             "released_qty": round(float(raw if raw is not None else inst), 2)})
            out["nailer_plan"] = plan
    elif op == "RAISE_EXTEND" and pre is not None and pre > 0 and pre < target and f["nailer_profile"] is not None:
        t, w, g, unit = LOW_SLOPE_NAILER_PROFILES[f["nailer_profile"]]
        gain = _LscFr(g)
        need = target - pre
        courses = -((-need) // gain)               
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
    ""
    tg = _lsc_num(q["required_min_in"])          
    nb = (f"PROFILE={f['nailer_profile']}|LF={_lsc_num(f['nailer_affected_lf'])}|PRE={_lsc_num(q['pre_in'])}|TARGET={tg}"
          if f["nailer_profile"] is not None and f["nailer_affected_lf"] is not None and q.get("pre_in") is not None else None)
    if nb is not None and q.get("nailer_plan"):     
        nb += "|PLAN=" + "+".join(f"{x['profile']}x{x['courses']}" for x in q["nailer_plan"])
    bt = (f"POST={_lsc_num(q['post_in'])}|TARGET={tg}"
          if q.get("post_in") is not None and q["post_below_target"] else None)
    out = {"nailer_suitable_basis": nb, "below_target_basis": bt}
    if f["curb_operation"] == "R_AND_R":            
        out["rebuild_basis"] = _lsc_rebuild_basis(f, q)
    return out


def _lsc_rebuild_basis(f, q):
    ""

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
    ""
    for r in present:
        fid = r["host_face_id"]
        if fid not in geom.roof_faces:
            continue
        for l2, e in zip(geom.faces[fid].line_ids, geom.engine_facet(fid).edges):
            if str(l2) == str(lid):
                return {"line_id": str(lid), "edge_type": str(e[2]).upper(), "LF": float(e[3]), "face_id": fid}
    return None


def _lsc_is_wall_line(sysid, hl):
    ""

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
    ""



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
                continue                      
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
    ""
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
    rb = q.get("rebuild") or {}                    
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
    if op == "R_AND_R" and f["wood_rebuild"] is not None:          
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
    if op == "R_AND_R" and f["replacement_clearance_in"] is not None:   
        rc = _lsc_fr(f["replacement_clearance_in"])
        tgt = lsc_curb_minimum(f)["required"]
        P.append(("CURB_REBUILD_PRIOR_PLAN_PRESENT", "REPLACEMENT_HEIGHT", {"why": (
            f"the prior planned {_lsc_num(f['replacement_clearance_in'])} in is HIGHER than the {_lsc_num(float(tgt))} in minimum: "
            f"set it as this curb's higher required minimum, or replace the prior plan" if rc > tgt else
            f"the prior planned {_lsc_num(f['replacement_clearance_in'])} in is not the rebuild's authority: replace the prior plan")}))
    if op == "RAISE_EXTEND" and any(x["released_qty"] <= 0 for x in q.get("nailer_plan") or ()):     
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
    if op == "R_AND_R":                            
        for x in rb.get("allocation") or ():
            bill.append((x["part"], x["action"], {
                "quantity": x["quantity"], "profile": x["profile"], "role": x["role"], "action": x["action"],
                "raw_lf": x["raw_lf"], "raw_qty": x["raw_qty"], "base_stock": rb["base_stock"],
                "support_to_finished_in": rb["support_to_finished_in"], "total_height_in": rb["total_height_in"],
                "post_in": rb["exposed_post_in"]}))
    if op == "RAISE_EXTEND" and q.get("nailer_plan"):  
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
    ""
    return {"coverage_basis": (cover[1] if cover is not None and cover[0] == "OK" else
                               cover[2] if cover is not None and cover[0] == "NOT" else None),
            "reuse_basis": (f"{ctx}|OP={f['operation']}|M={f['proposed_method']}"
                            if f["flashing_disturbed"] is True and f["operation"] in ("RETAIN", "D_AND_R") else None),
            "hardware_only_basis": (f"{ctx}|OP={f['operation']}"
                                    if f["flashing_disturbed"] is False and f["operation"] in _LSC_MOVED else None)}


def _lsc_b_stale_bases(rec, present, ctx, geom, sel, wall_echo, edge_echo, patch_info, replaced):
    ""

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
    ""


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
    stacks = [_lsc_plain(r) for r in (sel.get(LAYER_STACKS_KEY) or ()) if isinstance(r, Mapping)   
              and any(str(x.get("face_id") if isinstance(x, Mapping) else x) in hf for x in (r.get("facets") or ()))]
    stacks.sort(key=lambda r: _lsc_u16(str(r.get("assignment_id"))))
    return {"layer_stacks": stacks, "methods": methods, "typed_skylights": [list(k) for k in _lsc_typed_skylights(by_key, hf)]}


def _lsc_plain(v):
    ""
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
    ""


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
    if "required_min_in" in q:                    
        out.append(f"Required minimum curb height above the finished roof: "
                   f"{_lsc_curb_min_words(lsc_curb_minimum(f))} (a FRAME estimating requirement, not a code-compliance "
                   f"statement; the estimator sets any higher local or manufacturer requirement).")
    if "pre_in" in q:
        out.append(f"Measured clearance {_lsc_num(f['existing_clearance_in'])} in − net roof buildup {_lsc_num(f['net_buildup_in'])} "
                   f"in = {_lsc_num(q['pre_in'])} in before the curb work.")
    if "courses" in q and "gain_in" in q:          
        out.append(f"Raise with {f['nailer_profile'].replace('X', '×')} wood nailers: {q['courses']} whole course(s) × "
                   f"{_lsc_num(q['gain_in'])} in = {_lsc_num(q['raise_in'])} in"
                   + (f"; measured {_lsc_num(f['nailer_affected_lf'])} LF × {q['courses']} = {_lsc_num(q['installed_lf'])} LF "
                      f"installed" if "installed_lf" in q else "")
                   + (f" = {_lsc_num(q['raw_bf'])} BF raw, {_lsc_num(q['released_qty'])} BF released"
                      if q.get("raw_bf") is not None else "") + ".")
    if q.get("nailer_plan") is not None or "nailer_family" in q:       
        fam = LOW_SLOPE_FINISH_FAMILIES[q["nailer_family"]]
        out.append(f"Raise with mixed wood nailers ({fam[0].replace('X', '×')} / {fam[1].replace('X', '×')}, thick courses first, at "
                   f"most one thin course): {q['thick_courses']} × 1.5 in + {q['thin_courses']} × 0.75 in = "
                   f"{_lsc_num(q['raise_in'])} in" + "".join(
                       f"; {x['profile'].replace('X', '×')}: measured {_lsc_num(f['nailer_affected_lf'])} LF × {x['courses']} = "
                       f"{_lsc_num(x['installed_lf'])} LF installed"
                       + (f" = {_lsc_num(x['raw_bf'])} BF raw, {_lsc_num(x['released_qty'])} BF released" if x["raw_bf"] is not None
                          else f", {_lsc_num(x['released_qty'])} LF released") for x in q.get("nailer_plan") or ()) + ".")
    if f["curb_operation"] == "R_AND_R" and f.get("replacement_clearance_in") is not None:      
        out.append(f"Prior planned curb height {_lsc_num(f['replacement_clearance_in'])} in (a legacy answer, shown for the "
                   f"estimator's decision; never the authority for the rebuild).")
    rb = q.get("rebuild") or {}
    if f["curb_operation"] == "R_AND_R":                               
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
    ""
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
    ""


    sel = confirmed_selection or {}
    recs, inv = lsc_validate_shapes(sel)
    if not recs:
        return [], [], (), {}, components
    by_key = _lsc_check_inventory(geom, sel, recs, inv)
    from appurtenance_review import roof_fingerprint as _roof_fp      
    roof = _roof_fp(xml_text)
    excluded = excluded_facets(sel)
    replaced = {str(_as_mapping(it)["face_id"]) if isinstance(it, Mapping) else str(it)
                for it in (sel.get("replaced_facets", ()) or ())}
    pm = {(m["source"], m["marker_id"]): m for m in patch_members}
    _b_patch = []          
    plans = []
    structures = {}
    for rec in recs:
        structures[rec["object_id"]] = _lsc_geometry(geom, rec, by_key)
    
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
        if kind in ("DRAIN", "PITCH_POCKET") + _LSC_B_KINDS and present:      
            
            
            plan["ctx"] = _lsc_ctx(present, replaced)
        if b and b != now_text:
            plan["status"], plan["cls"] = "STALE", "STALE"
            ch = ", ".join(_lsc_changed_sections(b, now))
            plan["codes"] = [("LOW_SLOPE_BINDING_STALE", None, {"changed": ch})] + \
                [(c, None, {"m": m}) for c, m in host_probs]
            if kind in _LSC_B_KINDS and present:
                
                
                def _patch_once():
                    if not _b_patch:
                        _b_patch.append(_lsc_patch_info(geom, sel, components, patch_members, patch_clusters))
                    return _b_patch[0]
                st_oracle = {}
                if kind == "CURB":          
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
        ctx = _lsc_ctx(present, replaced) if kind in ("DRAIN", "PITCH_POCKET") + _LSC_B_KINDS else None   
        plan["ctx"] = ctx
        if kind == "DRAIN":
            r2 = _lsc_drain_context_r2(f, ctx)
            if r2:
                _lsc_refuse(f"object {oid}: " + "; ".join(r2))
        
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
    
    for plan in plans:
        if plan["status"] not in ("BILLED", "RETAINED"):
            continue
        rec, sysid = plan["rec"], plan["system_id"]
        req = {"kind": rec["kind"], "object_id": rec["object_id"],
               "hosts": [{"source": r["source"], "marker_id": r["marker_id"], "other_label": r["other_label"],
                          "repair_event": r["repair_event"], "host_replaced": r["host_face_id"] in replaced}
                         for r in plan["present"]],
               "lines": [({"part": b[0], "operation": b[1]} if len(b) == 2 else
                          {"part": b[0], "operation": b[1], "quantity": b[2]["quantity"]})   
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
            probs = (low_slope_b_line_problems(ln, rec["kind"], p, o, sysid, b[2]["quantity"])   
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
        elif rec["kind"] == "SCUPPER":                  
            ops, incs = {"SCUPPER": f["operation"]}, {}
        elif rec["kind"] == "CURB":                     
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
            if plan["status"] == "BILLED" and f["assembly"] == "COMPLETE_RR":       
                fw.append("drain body, clamping ring and strainer / dome included in the complete assembly")
            if plan["status"] == "BILLED" and f["reuse_on_new_body"] is True:        
                fw.append("each part being detached and reset fits the new drain body; its reset is separate work (estimator-confirmed)")
        if rec["kind"] == "CUSTOM_PAN" and plan["status"] in ("BILLED", "RETAINED"):
            fw.append("custom bid item; estimator-entered price")
        if rec["kind"] in _LSC_B_KINDS:                 
            fw.extend(_lsc_b_words(rec, plan, (plan.get("b") or {}).get("oracle") or {}, (plan.get("b") or {}).get("cover")))
        receipts = [{"object_id": rec["object_id"], "kind": rec["kind"], "part": b[0], "operation": b[1],
                     "category_id": ln.category_id, "item_key": f"{rec['kind']}:{b[0]}:{b[1]}", "structure_id": plan["structure_id"],
                     "system_id": plan["system_id"],
                     
                     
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
            
            
            
            "binding_now": plan["binding_now"],
            "suitability_basis": (_lsc_drain_basis(_lsc_ctx(plan["present"], replaced), f)
                                  if rec["kind"] == "DRAIN" and f["assembly"] is not None else None),
            "reuse_basis": (f"BODY={f['body']}|RING={f['ring']}|STRAINER={f['strainer']}"
                            if rec["kind"] == "DRAIN" and f["assembly"] == "PARTS" else None),
        })
        if rec["kind"] in _LSC_B_KINDS:                 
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
    return tuple(sorted((a, b), key=_id_sort_key))  


def _id_sort_key(value: str) -> Tuple[str, int]:
    prefix = "".join(ch for ch in value if not ch.isdigit())
    number = int("".join(ch for ch in value if ch.isdigit()) or "0")
    return (prefix, number)


def _length_3d(points: Sequence[Tuple[float, float, float]]) -> float:
    total = 0.0
    for a, b in zip(points, points[1:]):
        total += float(np.linalg.norm(np.array(b, dtype=float) - np.array(a, dtype=float)))
    return total
