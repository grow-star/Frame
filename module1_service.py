




""











from __future__ import annotations

from dataclasses import dataclass
import contextlib
import importlib.util
import io
import os
from typing import List, Mapping, Sequence, Tuple

import numpy as np


from shared_category_registry import appurtenance_carves
from geometry_core import union_increment   
from geometry_core import merged_candidate_is_one_slope   
from notch_candidate_emitter import emit_merged_slope_candidates   
from shared_category_registry import field_category_ids   
from candidate_emitters import (
    emit_face_candidates,
    emit_penetration_candidates,
    emit_transition_candidates,
    emit_valley_candidates,
)
from candidate_model import Candidate
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry, _frame_anchor_line   
from module1_selected_valley_handoff import selected_valley_handoff
from scope_contract import M1Interface   
from facet_basis import facet_frame_axes   

from roof_systems import get as roof_system, sole_registered_system, system_for_facet, system_for_profile   
from roof_systems import system_for_facets   
from roof_systems import appurtenance_clearance_for_facet   
from roof_systems import appurtenance_clearance_for_facets   
from roof_systems import claim_geometry_profile as _claim_geometry_profile   
from roof_systems import geometry_profile_for_facet as _geometry_profile_for_facet   
from roof_systems import geometry_profile_for_facets as _geometry_profile_for_facets   
from roof_systems import RegistryWiringError as _RegistryWiringError   
from notch_candidate_emitter import emit_notch_candidates


def _quiet_import_regression_engine():
    spec = importlib.util.find_spec("geometry_core")
    if spec is None or spec.loader is None:
        raise ImportError("geometry_core")
    module = importlib.util.module_from_spec(spec)
    cwd = os.getcwd()
    try:
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                spec.loader.exec_module(module)
            except SystemExit as exc:
                if exc.code not in (0, None):
                    raise
    finally:
        os.chdir(cwd)
    return module


_engine = _quiet_import_regression_engine()
affected_area = _engine.affected_area
mkframe_pts = _engine.mkframe_pts
appurtenance_zone_geometry = _engine.appurtenance_zone_geometry   
appurtenance_zone_holes = _engine.appurtenance_zone_holes         
declares_net_of_all_openings = _engine.declares_net_of_all_openings   
exact_retained_remainder = _engine.exact_retained_remainder   
with_exact = _engine.with_exact   




import installed_packages as _installed_packages
_installed_packages.install_roof_systems()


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


@dataclass(frozen=True)
class CandidatePackage:
    geom: EagleViewGeometry
    faces: List[Candidate]
    valleys: List[Candidate]
    penetrations: List[Candidate]
    transitions: List[Candidate]
    notches: List[Candidate]


@dataclass(frozen=True)
class Module1ComponentResult:
    label: str
    affected_SF_raw: float
    geometry_status: str
    source: str
    zone: object = None      
    gx: object = None        
    gy: object = None        
    face_id: object = None   
    
    
    
    unsupported_reason: object = None


@dataclass(frozen=True)
class Module1ServiceResult:
    candidate_package: CandidatePackage
    components: List[Module1ComponentResult]
    selected_valley_LF_total: float
    scope_lines: list
    affected_SF_raw_total: float
    affected_SF_display: float
    affected_SQ_raw: float
    affected_SQ_display: float
    shake_EA: int
    derivation_report: List[Mapping[str, str]]


def build_candidate_package(xml_text: str) -> CandidatePackage:
    geom = parse_eagleview_geometry(xml_text)
    return CandidatePackage(
        geom=geom,
        faces=emit_face_candidates(geom),
        valleys=emit_valley_candidates(geom),
        penetrations=emit_penetration_candidates(geom),
        transitions=emit_transition_candidates(geom),
        notches=emit_merged_slope_candidates(geom),   
    )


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

def _refused_component(label, face_id, exc) -> "Module1ComponentResult":
    ""

    return Module1ComponentResult(label=str(label), affected_SF_raw=0.0, geometry_status="refused",
                                  source="the facet's own roof-system package refused this event",
                                  zone=None, gx=None, gy=None, face_id=face_id,
                                  unsupported_reason=str(exc) or type(exc).__name__)


def run_module1_service(xml_text: str, confirmed_selection: Mapping[str, object]) -> Module1ServiceResult:
    package = build_candidate_package(xml_text)
    geom = package.geom
    valley_candidates = {c.source_ids[0]: c for c in package.valleys}
    penetration_candidates = {c.source_ids[0]: c for c in package.penetrations}
    notch_candidates = {tuple(c.source_ids): c for c in package.notches}
    components: List[Module1ComponentResult] = []
    derivation_report: List[Mapping[str, str]] = []
    _repair_facet_ids = set()
    for _it in confirmed_selection.get("single_valley_repairs", []): _repair_facet_ids.add(str(_confirmed_mapping(_it)["face_id"]))
    for _it in confirmed_selection.get("multi_valley_facets", []): _repair_facet_ids.add(str(_confirmed_mapping(_it)["face_id"]))
    for _it in confirmed_selection.get("notch_repairs", []):
        for _m in _confirmed_mapping(_it).get("member_face_ids", []): _repair_facet_ids.add(str(_m))

    for item in confirmed_selection.get("single_valley_repairs", []):
        row = _confirmed_mapping(item)
        valley_id = str(row["valley_id"])
        face_id = str(row["face_id"])
        cand = _require_candidate(valley_candidates, valley_id, "valley")
        _require_bordering_face(cand, face_id)
        facet_geom = geom.engine_facet(face_id)
        penetrations = _penetrations_with_user_footprints(geom, confirmed_selection, face_id)  
        try:   
            per_event, _area, _zone, _gx, _gy = affected_area(
                facet_geom.facet,
                [geom.valley_event_for_face(face_id, valley_id)],
                penetrations=penetrations,
                return_zone=True,
                shake_measurements=_facet_geometry_profile(face_id, confirmed_selection),
            )
        except NotImplementedError as _e:
            components.append(_refused_component(str(row.get("label", f"{face_id}:{valley_id}")), face_id, _e))
            continue
        components.append(Module1ComponentResult(
            label=str(row.get("label", f"{face_id}:{valley_id}")),
            affected_SF_raw=float(per_event[0]),
            geometry_status="derived",
            source="confirmed valley candidate + parser face geometry",
            zone=_zone, gx=_gx, gy=_gy, face_id=face_id,
        ))
        derivation_report.append({
            "component": str(row.get("label", f"{face_id}:{valley_id}")),
            "status": "derived",
            "source": "valley candidate bordering_roof_face_ids validated the confirmed face; parser built the facet and valley event",
        })

    for item in confirmed_selection.get("multi_valley_facets", []):
        row = _confirmed_mapping(item)
        face_id = str(row["face_id"])
        valley_ids = tuple(str(v) for v in row.get("valley_ids", ()))
        for valley_id in valley_ids:
            cand = _require_candidate(valley_candidates, valley_id, "valley")
            _require_bordering_face(cand, face_id)
        facet_geom = geom.engine_facet(face_id)
        try:   
            _per_event, area, _zone, _gx, _gy = affected_area(
                facet_geom.facet,
                [geom.valley_event_for_face(face_id, valley_id) for valley_id in valley_ids],
                penetrations=_penetrations_with_user_footprints(geom, confirmed_selection, face_id),  
                return_zone=True,
                shake_measurements=_facet_geometry_profile(face_id, confirmed_selection),
            )
        except NotImplementedError as _e:
            components.append(_refused_component(str(row.get("label", f"{face_id}:multi-valley")), face_id, _e))
            continue
        components.append(Module1ComponentResult(
            label=str(row.get("label", f"{face_id}:multi-valley")),
            affected_SF_raw=float(area),
            geometry_status="derived",
            source="confirmed multi-valley candidate set + parser face geometry",
            zone=_zone, gx=_gx, gy=_gy, face_id=face_id,
        ))
        derivation_report.append({
            "component": str(row.get("label", f"{face_id}:multi-valley")),
            "status": "derived",
            "source": "all valley ids validated against emitted valley candidates bordering the confirmed face; area comes from frozen affected_area",
        })

    
    
    
    
    _appurt_claimed = {}
    _replaced_appurt_hosts = {str(_confirmed_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", [])}

    def _claim(area, zone, gx, gy, zone_face_id, host, carves):
        if zone is None or not carves or str(host) in _replaced_appurt_hosts:
            return area, zone
        inc, inc_area, _appurt_claimed[str(zone_face_id)] = union_increment(
            _appurt_claimed.get(str(zone_face_id)), zone, gx, gy, area)
        return inc_area, inc

    for item in confirmed_selection.get("penetration_appurtenance_repairs", []):
        row = _confirmed_mapping(item)
        penetration_id = str(row["penetration_face_id"])
        cand = _require_candidate(penetration_candidates, penetration_id, "penetration")
        host_face_id = str(row.get("host_face_id") or cand.params["host_facet_id"])
        if host_face_id != cand.params["host_facet_id"]:
            raise ValueError(f"penetration {penetration_id} is not hosted by {host_face_id}")
        
        
        
        cand = Candidate(kind=cand.kind, source_ids=cand.source_ids, origin=cand.origin,
            params={**cand.params, "appurtenance_geometry": appurtenance_zone_geometry(
                cand.params.get("appurtenance_geometry"), row.get("kind_label", "CHIMNEY"),
                row.get("other_category"))})   
        
        
        
        
        
        
        try:   
            if not appurtenance_carves(row):
                area, _zone, _gx, _gy, _zone_face_id = 0.0, None, None, None, host_face_id
            elif host_face_id in _repair_facet_ids:
                area, _zone, _gx, _gy, _zone_face_id = _appurtenance_net_affected_area(geom, host_face_id, cand, confirmed_selection)
            else:
                area, _zone, _gx, _gy, _zone_face_id = _appurtenance_affected_area(geom, host_face_id, cand, confirmed_selection)
        except NotImplementedError as _e:
            components.append(_refused_component(str(row.get("label", f"{host_face_id}:{penetration_id}:appurtenance")),
                                                 host_face_id, _e))
            continue
        area, _zone = _claim(area, _zone, _gx, _gy, _zone_face_id, host_face_id, appurtenance_carves(row))
        components.append(Module1ComponentResult(
            label=str(row.get("label", f"{host_face_id}:{penetration_id}:appurtenance")),
            affected_SF_raw=float(area),
            geometry_status="derived",
            source="confirmed penetration candidate + parser appurtenance footprint",
            zone=_zone, gx=_gx, gy=_gy, face_id=_zone_face_id,
        ))
        derivation_report.append({
            "component": str(row.get("label", f"{host_face_id}:{penetration_id}:appurtenance")),
            "status": "derived",
            "source": "host facet and appurtenance footprint come from the penetration candidate emitted from parser children",
        })

    for item in confirmed_selection.get("user_appurtenance_repairs", []):
        row = _confirmed_mapping(item)
        if not bool(row.get("repair_event", True)):
            continue
        host_face_id = str(row["host_facet_id"])
        cand = _user_appurtenance_candidate_from_row(row, confirmed_selection)
        label = str(row.get("designator") or row.get("label") or f"{host_face_id}:user-appurtenance")
        try:   
            if host_face_id in _repair_facet_ids:
                area, _zone, _gx, _gy, _zone_face_id = _appurtenance_net_affected_area(geom, host_face_id, cand, confirmed_selection)
            else:
                area, _zone, _gx, _gy, _zone_face_id = _appurtenance_affected_area(geom, host_face_id, cand, confirmed_selection)
        except NotImplementedError as _e:
            components.append(_refused_component(label, host_face_id, _e))
            continue
        area, _zone = _claim(area, _zone, _gx, _gy, _zone_face_id, host_face_id, appurtenance_carves(row))
        components.append(Module1ComponentResult(
            label=label,
            affected_SF_raw=float(area),
            geometry_status="derived",
            source="confirmed user-defined appurtenance footprint",
            zone=_zone, gx=_gx, gy=_gy, face_id=_zone_face_id,
        ))
        derivation_report.append({
            "component": label,
            "status": "derived",
            "source": "host facet and user-entered appurtenance footprint supplied by confirmed selection",
        })

    for item in confirmed_selection.get("notch_repairs", []):
        row = _confirmed_mapping(item)
        member_face_ids = tuple(str(v) for v in row["member_face_ids"])
        cand = _require_notch_candidate(notch_candidates, member_face_ids)
        try:   
            area, _zone, _gx, _gy = _derived_notch_union_area(geom, cand, confirmed_selection, override_valley_ids=row.get("valley_ids"))
        except Exception as _e:
            from project_config import ProjectConfigError as _PCE
            if not isinstance(_e, (NotImplementedError, _RegistryWiringError, _PCE)):
                raise
            components.append(_refused_component(str(row.get("label", ":".join(member_face_ids) + ":notch")),
                                                 "+".join(member_face_ids), _e))
            continue
        components.append(Module1ComponentResult(
            label=str(row.get("label", ":".join(member_face_ids) + ":notch")),
            affected_SF_raw=float(area),
            geometry_status="derived",
            source="confirmed notch candidate + derived RIDGE anchor and bordering VALLEY events",
            zone=_zone, gx=_gx, gy=_gy, face_id="+".join(member_face_ids),
        ))
        derivation_report.append({
            "component": str(row.get("label", ":".join(member_face_ids) + ":notch")),
            "status": "derived",
            "source": "notch candidate supplies member faces, merged facet, notch polygon, RIDGE anchor, and VALLEY event ids; frozen affected_area computes the area",
        })

    selected_valley_ids = [str(v) for v in confirmed_selection.get("selected_valley_ids", [])]
    selected_meta = selected_valley_handoff(xml_text, selected_valley_ids) if selected_valley_ids else {"selected_valley_LF_total": 0.0}
    selected_lf = float(selected_meta["selected_valley_LF_total"])

    scope_lines = []
    for component in components:
        if component.unsupported_reason is not None:
            continue   
        _sid = (system_for_facet(component.face_id, confirmed_selection) if component.face_id
                else sole_registered_system("module1_service: a component with no facet"))
        scope_lines.extend(roof_system(_sid).expand_scope(M1Interface(affected_SF=component.affected_SF_raw), repair_factor=1.0))
    if selected_lf > 0:
        scope_lines.extend(roof_system(sole_registered_system("module1_service: the selected-valley LF line")).expand_scope(M1Interface(affected_SF=0.0, valley_LF_in_scope=selected_lf), repair_factor=1.0))

    raw_total = sum(component.affected_SF_raw for component in components)
    display_total = round(sum(round(component.affected_SF_raw, 1) for component in components), 1)
    
    
    
    
    
    _field_ids = field_category_ids()
    shake_ea = sum(line.qty for line in scope_lines if line.category_id in _field_ids and line.unit == "EA")

    return Module1ServiceResult(
        candidate_package=package,
        components=components,
        selected_valley_LF_total=selected_lf,
        scope_lines=scope_lines,
        affected_SF_raw_total=float(raw_total),
        affected_SF_display=float(display_total),
        affected_SQ_raw=float(raw_total / 100.0),
        affected_SQ_display=float(round(display_total / 100.0, 3)),
        shake_EA=int(shake_ea),
        derivation_report=derivation_report,
    )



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


def _derived_notch_union_area(geom: EagleViewGeometry, candidate: Candidate, confirmed_selection: Mapping[str, object] | None = None, override_valley_ids=None):
    anchor_line_id = str(candidate.params["anchor_line_id"])
    anchor_line = geom.lines[anchor_line_id]
    frame_ids = tuple(str(pid) for pid in candidate.params["frame_point_ids"])
    frame = mkframe_pts(
        [geom.points[pid] for pid in frame_ids],
        geom.points[anchor_line.path[0]],
        geom.points[anchor_line.path[-1]],
    )
    facet = [tuple(frame(geom.points[pid])) for pid in candidate.params["merged_facet_point_ids"]]
    notches = [
        [tuple(frame(geom.points[pid])) for pid in notch_ids]
        for notch_ids in candidate.params["notch_polygon_point_ids"]
    ]
    valleys = [
        _valley_event_for_notch(geom, candidate, frame, facet, str(line_id))
        for line_id in (override_valley_ids if override_valley_ids else candidate.params["bordering_valley_line_ids"])
    ]
    _notch_pens = []
    
    
    _net_all = declares_net_of_all_openings(system_for_facets(candidate.params["member_face_ids"], confirmed_selection or {},
                                                              "the diagram's notch merge"))
    for _mfid in candidate.params["member_face_ids"]:
        _mface = geom.faces.get(str(_mfid))
        for _cid in (_mface.children if _mface else []):
            _pf = geom.penetration_faces.get(_cid)
            if _pf is not None and (getattr(_pf, "size", 0) > 0 or _net_all):
                _notch_pens.append([tuple(frame(geom.points[pid])) for pid in geom.ordered_face_point_ids(_cid)])
    _notch_pens.extend(_user_footprints_for_merged_members(geom, confirmed_selection or {}, candidate.params["member_face_ids"], frame))
    _gp = _members_geometry_profile(candidate.params["member_face_ids"], confirmed_selection,
                                    "the diagram's notch merge")   
    _per_event, area, _zone, _gx, _gy = affected_area(facet, valleys, notches=notches, penetrations=_opening_pens(_notch_pens, system_for_facets(candidate.params["member_face_ids"], confirmed_selection or {}, "the diagram's notch merge")), return_zone=True, shake_measurements=_gp)
    return float(area), _zone, _gx, _gy


def _valley_event_for_notch(geom: EagleViewGeometry, candidate: Candidate, frame, facet, line_id: str):
    line = geom.lines[line_id]
    a_id, b_id = line.path[0], line.path[-1]
    apex_id, start_id = (a_id, b_id) if geom.points[a_id][2] >= geom.points[b_id][2] else (b_id, a_id)
    start = np.array(frame(geom.points[start_id]), dtype=float)
    apex = np.array(frame(geom.points[apex_id]), dtype=float)
    fan = _notch_valley_fan(geom, candidate, frame, facet, line_id)
    return (tuple(float(v) for v in start), tuple(float(v) for v in apex), int(fan))


def _winding_fan(poly, p0, p1):
    _pn = np.asarray(poly, dtype=float)[:, :2]; _n = len(_pn)
    _sa = 0.0
    for _i in range(_n):
        _x1,_y1=_pn[_i]; _x2,_y2=_pn[(_i+1)%_n]; _sa += _x1*_y2 - _x2*_y1
    _ccw = _sa > 0
    def _cv(pt): return min(range(_n), key=lambda i:(_pn[i][0]-pt[0])**2+(_pn[i][1]-pt[1])**2)
    _si=_cv(p0); _ai=_cv(p1); _ed=None
    if _ai==(_si+1)%_n: _ed=_pn[_ai]-_pn[_si]
    elif _si==(_ai+1)%_n: _ed=_pn[_si]-_pn[_ai]
    if _ed is None: return None
    _l=float(np.hypot(_ed[0],_ed[1]))
    if _l<1e-9: return None
    _ed=_ed/_l; _nl=np.array([-_ed[1],_ed[0]]); _inw=_nl if _ccw else -_nl
    if abs(_inw[0])<1e-9: return None
    return 1 if _inw[0]>0 else -1


def _notch_valley_fan(geom: EagleViewGeometry, candidate: Candidate, frame, facet, line_id: str) -> int:
    from geometry_core import excluded_region_aware_notch_fan
    line = geom.lines[line_id]
    seg_a = tuple(float(v) for v in frame(geom.points[line.path[0]])[:2])
    seg_b = tuple(float(v) for v in frame(geom.points[line.path[-1]])[:2])
    holes = [[tuple(float(v) for v in frame(geom.points[pid])[:2]) for pid in poly]
             for poly in candidate.params["notch_polygon_point_ids"]]
    return excluded_region_aware_notch_fan(facet, holes, seg_a, seg_b)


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


def _require_candidate(candidates: Mapping[str, Candidate], source_id: str, kind: str) -> Candidate:
    try:
        cand = candidates[source_id]
    except KeyError as exc:
        raise ValueError(f"confirmed {kind} source id {source_id!r} was not emitted as a candidate") from exc
    return cand


def _require_notch_candidate(candidates: Mapping[Tuple[str, ...], Candidate], member_face_ids: Tuple[str, ...]) -> Candidate:
    key = tuple(sorted(member_face_ids, key=_id_sort_key))
    candidate = candidates.get(key)
    if candidate is None:
        raise ValueError(f"missing notch candidate {key}")
    return candidate


def _require_bordering_face(candidate: Candidate, face_id: str) -> None:
    bordering = tuple(candidate.params.get("bordering_roof_face_ids", ()))
    if face_id not in bordering:
        raise ValueError(f"face {face_id!r} does not border candidate {candidate.source_ids}")


def _confirmed_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("confirmed selection entries must be mappings")
    return value


def _as_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise TypeError("confirmed selection entries must be mappings")
    return value
