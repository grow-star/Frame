
""












from __future__ import annotations

from dataclasses import asdict, is_dataclass
from math import ceil
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np

from candidate_display import confirmed_candidates_from_selection
from confirmation_builder import build_confirmation_from_selections
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry, _frame_anchor_line
from module1_service import (
    _confirmed_mapping,
    _derived_notch_union_area,
    _dimensional_pens,
    _require_bordering_face,
    _require_candidate,
    _require_notch_candidate,
    _valley_event_for_notch,
    affected_area,
    run_module1_service,
)
from workbench_roof_layout import _xy, _facet_local_to_shared, _local_to_shared_transform
from module2_assembly import _replacement_facet_area, encoding_b_zone, _encoding_b_candidate   
                                                       



from roof_systems import operation_owner as _operation_owner, require_operation as _require_operation
from roof_systems import declares_operation as _declares_operation   
from roof_systems import system_for_facet as _system_for_facet, system_for_facets as _system_for_facets
from roof_systems import system_for_profile as _system_for_profile
from roof_systems import excluded_facets as _excluded_facets   
from roof_systems import geometry_profile_for_facet as _geometry_profile_for_facet   


def _piece_count(affected_sf, measured_profile) -> int:
    ""






    owner = _operation_owner("field_piece_count", "the diagram's per-event piece count")
    return _require_operation(owner, "field_piece_count")(float(affected_sf), 1.0, measured_profile)


def _facet_ids_of(facet_id) -> list:
    ""
    return [x for x in str(facet_id).replace("+", "/").split("/") if x]


def _event_piece_system(facet_id, confirmed_selection):
    ""

    ids = _facet_ids_of(facet_id)
    return _system_for_facets(ids, confirmed_selection) if len(ids) > 1 else _system_for_facet(ids[0], confirmed_selection)


def _event_piece_count(affected_sf, measured_profile, facet_id, confirmed_selection):
    ""



    if confirmed_selection is None:
        return _piece_count(affected_sf, measured_profile)
    sid = _event_piece_system(facet_id, confirmed_selection)
    if not _declares_operation(sid, "field_piece_count"):
        return None
    return _require_operation(sid, "field_piece_count")(float(affected_sf), 1.0, measured_profile)
from workbench_seam import XML_TEXT_KEYS, _selection_for_candidate_display
from roof_systems import roof_system_keys, validate_roof_system_selection   
from roof_systems import PROJECT_CONFIG_KEY   
from geometry_core import exact_difference_area, exact_area_bound   


_REQUIRED_CONFIRMED_KEYS = {
    "selected_valley_ids",
    "single_valley_repairs",
    "multi_valley_facets",
    "penetration_appurtenance_repairs",
    "notch_repairs",
}


def build_diagram_data(geom_or_xml: EagleViewGeometry | str, ui_selection: Mapping[str, Any] | None) -> dict[str, Any]:
    ""
















    selection: Mapping[str, Any] = ui_selection or {}
    
    from module2_assembly import refuse_caller_internal_records
    refuse_caller_internal_records(selection, caller=True)
    geom, xml_text = _resolve_geometry_and_xml(geom_or_xml, selection)
    confirmed_selection = _confirmed_selection_from_ui(geom, selection)
    
    
    
    from module2_assembly import _ws08_canonical_selection
    from notch_candidate_emitter import emit_merged_slope_candidates as _emsc
    confirmed_selection, _held_sel, _info = _ws08_canonical_selection(
        geom, {tuple(c.source_ids): c for c in _emsc(geom)}, confirmed_selection)
    
    
    from module2_assembly import _refuse_scoped_exclusions
    _refuse_scoped_exclusions(confirmed_selection, _excluded_facets(confirmed_selection))
    _held_receipts = [{"face_id": h[0], "component": h[1], "event": h[2], "reason": h[3]} for h in _held_sel]

    service_result = run_module1_service(xml_text, confirmed_selection)

    
    
    
    
    
    
    _unsupported: list = []
    events = _event_regions(service_result.candidate_package.geom, service_result, confirmed_selection,
                            unsupported_out=_unsupported)
    
    
    
    from module2_assembly import boundary_valley_repair_refusals as _bvrr
    _bv_refusals = _bvrr(service_result.candidate_package.geom, confirmed_selection)
    if not events:
        _empty = {
            "events": [],
            "summary": {
                "total_SF": 0.0,
                "total_EA": 0,
                "pct_of_roof": 0.0,
            },
        }
        if _unsupported:
            _empty["summary"]["unsupported_events"] = _unsupported   
        if _held_receipts:
            _empty["summary"]["held_selection"] = _held_receipts     
        if _bv_refusals:
            _empty["summary"]["boundary_valley_repair_refusals"] = _bv_refusals   
        _rpo = _repair_patch_outlines(geom, selection, confirmed_selection)    
        if _rpo:
            _empty["repair_patch_clusters"] = _rpo
        _fro = _field_repair_outlines(geom, selection, confirmed_selection)    
        if _fro:
            _empty["field_repairs"] = _fro
        _snp = _splice_not_pictured(geom, _final_authority_selection(selection, confirmed_selection), xml_text)        
        if _snp:
            _empty["summary"]["not_pictured"] = _snp
        return _empty
    
    
    
    
    
    
    
    
    
    
    
    
    
    total_sf = round(float(sum(float(e["affected_SF"]) for e in events)), 1)
    total_ea = int(sum(int(e["shake_count"]) for e in events))
    
    
    
    
    
    
    
    
    
    
    geom = service_result.candidate_package.geom
    shakeable_sf = round(float(sum(_round_sf(_replacement_facet_area(geom, f)) for f in geom.roof_faces)), 1)
    pct = round((total_sf / shakeable_sf) * 100.0, 2) if shakeable_sf else 0.0
    out = {
        "events": events,
        "summary": {
            "total_SF": total_sf,
            "total_EA": total_ea,
            "pct_of_roof": pct,
        },
    }
    
    
    _shares = _slope_shares(geom, events, confirmed_selection)
    for _e in events:                       
        _e.pop(_RAW_KEY, None)
    if _shares:
        out["summary"]["slope_shares"] = _shares
    
    if _unsupported:
        out["summary"]["unsupported_events"] = _unsupported
    if _held_receipts:
        out["summary"]["held_selection"] = _held_receipts           
    if _bv_refusals:
        out["summary"]["boundary_valley_repair_refusals"] = _bv_refusals   
    _na = [e["event_label"] for e in events if e.get("piece_count_applicable") is False]
    if _na:
        out["summary"]["piece_count_not_applicable_events"] = _na
    _rpo = _repair_patch_outlines(geom, selection, confirmed_selection)    
    if _rpo:
        out["repair_patch_clusters"] = _rpo
    _fro = _field_repair_outlines(geom, selection, confirmed_selection)    
    if _fro:
        out["field_repairs"] = _fro
    _snp = _splice_not_pictured(geom, _final_authority_selection(selection, confirmed_selection), xml_text)        
    if _snp:
        out["summary"]["not_pictured"] = _snp
    return out








_SEAM_ROW_KEYS = ("appurtenance_components", "chimney_top_components", "repair_patch_clusters", "field_repairs",
                  "field_repair_groups", "wall_runs",
                  "localized_transition_repairs",    
                  "low_slope_components", "low_slope_marker_inventory")   


def _final_authority_selection(selection: Mapping[str, Any], confirmed_selection: Mapping[str, Any]) -> Mapping[str, Any]:
    sel, out = selection or {}, dict(confirmed_selection or {})
    if "high_slope_facets" not in out:
        rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r), "high": True}
                for r in (sel.get("high_slope_facets", ()) or ())]
        if rows:
            out["high_slope_facets"] = rows
    if "ridge_vents" not in out:
        rows = [dict(r) for r in (sel.get("ridge_vents", ()) or ()) if isinstance(r, dict)]
        if rows:
            out["ridge_vents"] = rows
    for k in _SEAM_ROW_KEYS:
        if k in sel and k not in out:
            v = sel.get(k)
            if not isinstance(v, (list, tuple)) or any(not isinstance(r, Mapping) for r in v):
                raise TypeError(f"{k} must be a list of records")        
            if v:
                out[k] = [dict(r) for r in v]
    if "eave_iws" not in out:
        e = sel.get("eave_iws")
        if isinstance(e, Mapping) and (e.get("code") or e.get("existing")):
            out["eave_iws"] = {"code": bool(e.get("code")), "existing": bool(e.get("existing"))}
    if "soffit_depth_in" not in out and sel.get("soffit_depth_in") not in (None, ""):
        out["soffit_depth_in"] = float(sel["soffit_depth_in"])
    return out


def _splice_not_pictured(geom: EagleViewGeometry, confirmed_selection: Mapping[str, Any],
                         xml_text: str | None = None) -> list[dict[str, Any]]:
    ""




    if not confirmed_selection.get("replaced_facets"):
        return []
    from transition_events import one_sided_splice_states
    out: list[dict[str, Any]] = []
    for eid, st in sorted(one_sided_splice_states(geom, confirmed_selection).items()):
        if not st.get("eligible") or st.get("lead") != eid:
            continue
        out.append({"kind": "PITCH_BREAK_SPLICE_NOT_PICTURED", "edge_id": eid, "run": list(st["run"]),
                    "retained_face_id": st["retained"], "mode": st["mode"],
                    "reason": (f"One-sided pitch-break splice {'+'.join(st['run'])} on retained {st['retained']} is not "
                               f"pictured: this diagram draws affected area only. Its work is listed in the scope — the "
                               f"existing base and cap sheets cut back 12 in from the break, the new base sheet to the cut "
                               f"line and the new cap sheet 6 in past it; at the break the layers are the base sheet, then the "
                               f"separate reinforcement strip, then the cap sheet.")})
    
    
    from transition_events import CONVEX_OVERLAP_OK
    from module2_assembly import convex_overlap_final_states
    for eid, st in sorted(convex_overlap_final_states(geom, confirmed_selection).items()):
        if st.get("status") != CONVEX_OVERLAP_OK or st.get("lead") != eid:
            continue
        out.append({"kind": "CONVEX_OVERLAP_NOT_PICTURED", "edge_id": eid, "run": list(st["run"]),
                    "upper_face_id": st["upper_face_id"], "lower_face_id": st["lower_face_id"],
                    "reason": (f"Convex pitch-break overlap {'+'.join(st['run'])} ({st['lower_face_id']} lower, "
                               f"{st['upper_face_id']} upper) is not pictured: this diagram draws affected area only. Its four "
                               f"layers are listed in the scope — each facet's new base sheet lapped 12 in and cap sheet lapped "
                               f"18 in over the break onto the other facet, installed lower base, upper base, lower cap, upper "
                               f"cap; no separate reinforcement strip.")})
    
    
    
    from transition_events import MIXED_OK
    from module2_assembly import mixed_transition_final_states
    for eid, st in sorted(mixed_transition_final_states(geom, confirmed_selection).items()):
        if not st.get("eligible") or st.get("hold") or st.get("status") != MIXED_OK or st.get("lead") != eid:
            continue
        band = (f" The three shake courses opened on {st['shake_face_id']} (removed and replaced) are in the scope's area and "
                f"count but are not drawn as a separate region here." if st["mode"] == "MODBIT_ONLY_RR" else "")
        out.append({"kind": "MIXED_TRANSITION_NOT_PICTURED", "edge_id": eid, "run": list(st["run"]), "mode": st["mode"],
                    "shake_face_id": st["shake_face_id"], "membrane_face_id": st["membrane_face_id"],
                    "reason": (f"Mixed pitch transition {'+'.join(st['run'])} ({st['membrane_face_id']} membrane below, "
                               f"{st['shake_face_id']} wood shake above) is not pictured: this diagram draws affected area "
                               f"only. Its items are listed in the scope — "
                               + ("the new membrane run up under the first three shake courses and the base-sheet "
                                  "reinforcement strip (installed on the base sheet and under the cap sheet), " if st["mode"]
                                  != "SHAKE_ONLY" else "")
                               + "the shake-side starter course a few inches above the seam and the transition metal along "
                                 "the full run." + band)})
    
    
    from module2_assembly import edge_assembly_final_states
    
    for rid, e in sorted(edge_assembly_final_states(geom, confirmed_selection, xml_text).items()):
        f = e.get("facts") or {}
        strip = (f" and a {float(f['strip_width_in']):g} in cap-sheet stripping ply over the metal flange"
                 if f.get("method") == "METHOD_2" else "")
        lap = "".join(f" At its common corner with run {c['with']} both stripping plies run to their own ends and overlap, "
                      f"the eave run {c['over']}'s ply over the rake run {c['under']}'s; both are counted in full."
                      for c in (e.get("corner_laps") or ()))
        out.append({"kind": "EDGE_ASSEMBLY_NOT_PICTURED", "edge_id": rid, "host_face_id": e.get("host_face_id"),
                    "method": f.get("method"),
                    "reason": (f"Perimeter edge assembly on {str(e.get('edge_type') or '').lower()} run {rid} (facet "
                               f"{e.get('host_face_id')}) is not pictured: this diagram draws affected area only. Its items "
                               f"are listed in the scope — the edge metal, roofing mastic along the run{strip}.{lap}")})
    
    
    
    from module2_assembly import valley_assembly_final_states
    for rid, e in sorted(valley_assembly_final_states(geom, confirmed_selection, xml_text).items()):
        f = e.get("facts") or {}
        out.append({"kind": "VALLEY_ASSEMBLY_NOT_PICTURED", "edge_id": rid,
                    "host_face_ids": list(e.get("host_face_ids") or ()),
                    "reason": (f"Valley assembly on valley run {rid} (facets {'+'.join(str(h) for h in e.get('host_face_ids') or ())}"
                               f") is not pictured as its own plies: this diagram draws affected area only, and the run lies "
                               f"inside the replaced facets drawn here. Its plies are listed in the scope — the "
                               f"{float(f.get('base_width_in', 0)):g} in valley base sheet, the {float(f.get('cap_width_in', 0)):g} in "
                               f"valley cap sheet with each field cap lapped {float(f.get('lap_in', 0)):g} in over it, and the field "
                               f"base under the exposed {float(f.get('channel_in', 0)):g} in channel.")})
    return out


def _field_repair_outlines(geom: EagleViewGeometry, selection: Mapping[str, Any],
                           confirmed_selection: Mapping[str, Any]) -> list[dict[str, Any]]:
    ""




    keys = ("field_repairs", "field_repair_groups")
    lkeys = keys + ("localized_transition_repairs",)    
    if not any(selection.get(k) or confirmed_selection.get(k) for k in lkeys):
        return []
    from module2_assembly import field_repair_outline_rows
    cs = {**dict(confirmed_selection), **{k: list(selection.get(k) or confirmed_selection.get(k) or ()) for k in keys}}
    _lt = list(selection.get("localized_transition_repairs") or confirmed_selection.get("localized_transition_repairs") or ())
    if _lt:
        cs["localized_transition_repairs"] = _lt
    _rows = field_repair_outline_rows(geom, cs)
    if _lt:
        from module2_assembly import localized_transition_outline_rows   
        _rows = list(_rows) + localized_transition_outline_rows(geom, cs)
    out: list[dict[str, Any]] = []
    for row in _rows:
        to_shared = _facet_local_to_shared(geom, str(row["host_face_id"]))
        layers = []
        for role, b in row["boxes"]:
            corners = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]
            layers.append({"role": role, "width_ft": round(b[2] - b[0], 4), "height_ft": round(b[3] - b[1], 4),
                           "area_SF": round((b[2] - b[0]) * (b[3] - b[1]), 4),
                           "polygon": [[round(float(v), 4) for v in to_shared(pt)] for pt in corners]})
        out.append({"id": str(row["id"]), "host_face_id": str(row["host_face_id"]),
                    "repair_type": str(row["repair_type"]), "layers": layers})
    return out


def _repair_patch_outlines(geom: EagleViewGeometry, selection: Mapping[str, Any],
                           confirmed_selection: Mapping[str, Any]) -> list[dict[str, Any]]:
    ""





    rows = selection.get("repair_patch_clusters") or confirmed_selection.get("repair_patch_clusters") or ()
    if not rows:
        return []
    from module2_assembly import validated_repair_patch_clusters
    checked = validated_repair_patch_clusters(geom, {**dict(confirmed_selection), "repair_patch_clusters": list(rows)})
    out: list[dict[str, Any]] = []
    for row, _meta, _problems in checked:
        x, y, w, h = (float(row[k]) for k in ("x", "y", "width", "height"))
        to_shared = _facet_local_to_shared(geom, str(row["host_face_id"]))
        corners = [(x - w / 2.0, y - h / 2.0), (x + w / 2.0, y - h / 2.0), (x + w / 2.0, y + h / 2.0),
                   (x - w / 2.0, y + h / 2.0)]
        out.append({
            "cluster_id": str(row["cluster_id"]),
            "host_face_id": str(row["host_face_id"]),
            "members": [str(m["marker_id"]) for m in row["members"]],
            "width_ft": round(w, 4), "height_ft": round(h, 4), "area_SF": round(w * h, 4),
            "polygon": [[round(float(v), 4) for v in to_shared(pt)] for pt in corners],
        })
        
        
        from module2_assembly import repair_patch_opening_basis
        ob = repair_patch_opening_basis(geom, confirmed_selection, str(row["host_face_id"]),
                                        (x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0),
                                        [(str(m["source"]), str(m["marker_id"])) for m in row["members"]])
        if ob["status"] in ("DEDUCT", "HOLD"):
            out[-1].update({"opening_deduction_SF": round(ob["deduction_SF"], 4),
                            "net_SF": round(ob["net_SF"], 4) if ob["status"] == "DEDUCT" else None,
                            "opening_hold": ob["status"] == "HOLD"})
    return out


def _resolve_geometry_and_xml(geom_or_xml: EagleViewGeometry | str, selection: Mapping[str, Any]) -> tuple[EagleViewGeometry, str]:
    if isinstance(geom_or_xml, str):
        return parse_eagleview_geometry(geom_or_xml), geom_or_xml
    for key in XML_TEXT_KEYS:
        value = selection.get(key)
        if isinstance(value, str) and value.strip():
            return geom_or_xml, value
    raise ValueError(
        "build_diagram_data needs XML text for the Module 1 service. "
        "Pass XML text as geom_or_xml, or include it in ui_selection under one of: "
        + ", ".join(XML_TEXT_KEYS)
    )


def _confirmed_selection_from_ui(geom: EagleViewGeometry, selection: Mapping[str, Any]) -> Mapping[str, Any]:
    
    
    if PROJECT_CONFIG_KEY in selection:
        
        
        from project_config import carry_to_engine
        validate_roof_system_selection(roof_system_keys(selection), geom.roof_faces)   
        _carried = carry_to_engine(selection, xml_text=None, geometry=geom)
        _plain = {k: v for k, v in selection.items() if k not in (PROJECT_CONFIG_KEY,)}
        return {**dict(_confirmed_selection_from_ui(geom, _plain)), **_carried}
    _systems = roof_system_keys(selection)
    if _systems:
        validate_roof_system_selection(_systems, geom.roof_faces)
    
    
    from module2_assembly import confirmed_selection_shape
    _confirmed = confirmed_selection_shape(selection)
    if _confirmed is not None:
        return _confirmed
    engine_selection = _selection_for_candidate_display(selection)
    
    
    
    from workbench_seam import _validate_valley_fields, _claim_merged_slope_valleys
    engine_selection = _validate_valley_fields(geom, engine_selection)
    engine_selection = _claim_merged_slope_valleys(geom, engine_selection)
    _vrefs = list(engine_selection.get("slope_valley_references", ()) or ())
    
    confirmed_candidates = confirmed_candidates_from_selection(
        geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed = build_confirmation_from_selections(confirmed_candidates, geom=geom)
    if _vrefs:
        from module2_assembly import engine_records
        confirmed = {**dict(confirmed), "slope_valley_references": engine_records(_vrefs)}
    
    
    user_rows = list(engine_selection.get("user_appurtenance_repairs", ()))
    if user_rows:
        confirmed = {**dict(confirmed), "user_appurtenance_repairs": user_rows}
    
    
    
    
    
    
    transition_rows = [dict(r) for r in (selection.get("transition_repairs", ()) or ())]
    if transition_rows:
        confirmed = {**dict(confirmed), "transition_repairs": transition_rows}
    
    
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in (selection.get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed = {**dict(confirmed), "replaced_facets": replaced_rows}
    
    
    
    
    
    
    shake_measurements = selection.get("shake_measurements") or selection.get("shakeMeasurements") or selection.get("shake_profile")
    if shake_measurements:
        confirmed = {**dict(confirmed), "shake_measurements": shake_measurements}
    if _systems:
        confirmed = {**dict(confirmed), **_systems}
    
    
    for _q4k in ("application_methods", "edge_assemblies", "valley_assemblies",   
                 "layer_stacks"):                                            
        if selection.get(_q4k):
            confirmed = {**dict(confirmed), _q4k: [dict(r) for r in selection.get(_q4k)]}
    return confirmed


def _event_regions(geom: EagleViewGeometry, service_result: Any, confirmed_selection: Mapping[str, Any],
                   unsupported_out: list | None = None) -> list[dict[str, Any]]:
    valley_candidates = {c.source_ids[0]: c for c in service_result.candidate_package.valleys}
    penetration_candidates = {c.source_ids[0]: c for c in service_result.candidate_package.penetrations}
    notch_candidates = {tuple(c.source_ids): c for c in service_result.candidate_package.notches}
    components = iter(service_result.components)
    
    unsupported: list[dict[str, Any]] = unsupported_out if unsupported_out is not None else []
    repair_facet_ids = _repair_facet_ids(confirmed_selection)
    replaced_facet_ids = {str(_confirmed_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", [])}
    out: list[dict[str, Any]] = []
    shake_measurements = confirmed_selection.get("shake_measurements") or confirmed_selection.get("shake_profile") or {"width_in": 7.0, "exposure_in": 10.0}
    
    
    _claim = _system_for_profile(shake_measurements).resolve_profile(shake_measurements)
    _sel = confirmed_selection

    def _gp(fid):
        return _geometry_profile_for_facet(fid, _sel, _claim)

    def _refused(component, kind, face_id):
        
        
        if getattr(component, "unsupported_reason", None) is None:
            return False
        unsupported.append({"event_label": str(component.label), "facet_id": str(face_id), "kind": kind,
                            "reason": str(component.unsupported_reason)})
        return True

    for item in confirmed_selection.get("single_valley_repairs", []):
        row = _confirmed_mapping(item)
        component = next(components)
        face_id = str(row["face_id"])
        valley_id = str(row["valley_id"])
        cand = _require_candidate(valley_candidates, valley_id, "valley")
        _require_bordering_face(cand, face_id)
        if _refused(component, "single_valley", face_id):
            continue
        
        
        
        ebz = encoding_b_zone(geom, face_id, [valley_id], confirmed_selection, _gp(face_id))
        if ebz is not None:
            area, zone, gx, gy, _facet = ebz
            _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, _encoding_b_candidate(geom, face_id))
            out.append(_event_dict(row.get("label", f"{face_id}:{valley_id}"), face_id, area, zone, gx, gy, to_shared, _gp(face_id), confirmed_selection=_sel))
            continue
        to_shared = _facet_local_to_shared(geom, face_id)  
        out.append(_event_dict(row.get("label", f"{face_id}:{valley_id}"), face_id, component.affected_SF_raw, component.zone, component.gx, component.gy, to_shared, _gp(face_id), confirmed_selection=_sel))

    for item in confirmed_selection.get("multi_valley_facets", []):
        row = _confirmed_mapping(item)
        component = next(components)
        face_id = str(row["face_id"])
        valley_ids = tuple(str(v) for v in row.get("valley_ids", ()))
        for valley_id in valley_ids:
            cand = _require_candidate(valley_candidates, valley_id, "valley")
            _require_bordering_face(cand, face_id)
        if _refused(component, "multi_valley", face_id):
            continue
        ebz = encoding_b_zone(geom, face_id, list(valley_ids), confirmed_selection, _gp(face_id))
        if ebz is not None:
            area, zone, gx, gy, _facet = ebz
            _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, _encoding_b_candidate(geom, face_id))
            out.append(_event_dict(row.get("label", f"{face_id}:multi-valley"), face_id, area, zone, gx, gy, to_shared, _gp(face_id), confirmed_selection=_sel))
            continue
        to_shared = _facet_local_to_shared(geom, face_id)  
        out.append(_event_dict(row.get("label", f"{face_id}:multi-valley"), face_id, component.affected_SF_raw, component.zone, component.gx, component.gy, to_shared, _gp(face_id), confirmed_selection=_sel))

    
    
    
    
    
    
    for item in confirmed_selection.get("replaced_facets", []):
        row = _confirmed_mapping(item)
        face_id = str(row["face_id"])
        polygon = [_xy(geom.points[pid]) for pid in geom.ordered_face_point_ids(face_id)]
        out.append({
            "event_label": str(row.get("label", f"{face_id}:replacement")),
            "facet_id": face_id,
            "affected_polygon": [polygon],       
            "affected_SF": _round_sf(_replacement_facet_area(geom, face_id)),
            "shake_count": 0,
            "kind": "replacement",              
            _RAW_KEY: _slope_member_net_area(geom, face_id, confirmed_selection),   
        })

    for item in confirmed_selection.get("penetration_appurtenance_repairs", []):
        row = _confirmed_mapping(item)
        component = next(components)
        penetration_id = str(row["penetration_face_id"])
        cand = _require_candidate(penetration_candidates, penetration_id, "penetration")
        host_face_id = str(row.get("host_face_id") or cand.params["host_facet_id"])
        if host_face_id != cand.params["host_facet_id"]:
            raise ValueError(f"penetration {penetration_id} is not hosted by {host_face_id}")
        if _refused(component, "penetration_appurtenance", host_face_id):
            continue
        zone_face_id = str(component.face_id or host_face_id)
        if "+" in zone_face_id:
            member_face_ids = tuple(zone_face_id.split("+"))
            notch_cand = _require_notch_candidate(notch_candidates, member_face_ids)
            _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, notch_cand)
        else:
            to_shared = _facet_local_to_shared(geom, zone_face_id)
        
        
        
        _union = host_face_id in replaced_facet_ids
        out.append(_event_dict(
            row.get("label", f"{host_face_id}:{penetration_id}:appurtenance"),
            host_face_id,
            component.affected_SF_raw,
            component.zone,
            component.gx,
            component.gy,
            to_shared,
            _gp(host_face_id),
            affected_SF=0.0 if _union else None,
            shake_count=0 if _union else None,
            confirmed_selection=_sel,
            share_raw=0.0 if _union else None,   
        ))
        if _union:
            out[-1]["kind"] = "subsumed"     

    for item in confirmed_selection.get("user_appurtenance_repairs", []):
        row = _confirmed_mapping(item)
        if not bool(row.get("repair_event", True)):
            continue
        component = next(components)
        host_face_id = str(row["host_facet_id"])
        if _refused(component, "user_appurtenance", host_face_id):
            continue
        zone_face_id = str(component.face_id or host_face_id)
        if "+" in zone_face_id:
            member_face_ids = tuple(zone_face_id.split("+"))
            notch_cand = _require_notch_candidate(notch_candidates, member_face_ids)
            _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, notch_cand)
        else:
            to_shared = _facet_local_to_shared(geom, zone_face_id)
        label = row.get("designator") or row.get("label") or f"{host_face_id}:user-appurtenance"
        _union = host_face_id in replaced_facet_ids   
        out.append(_event_dict(
            label,
            host_face_id,
            component.affected_SF_raw,
            component.zone,
            component.gx,
            component.gy,
            to_shared,
            _gp(host_face_id),
            affected_SF=0.0 if _union else None,
            shake_count=0 if _union else None,
            confirmed_selection=_sel,
            share_raw=0.0 if _union else None,   
        ))
        if _union:
            out[-1]["kind"] = "subsumed"     

    for item in confirmed_selection.get("notch_repairs", []):
        row = _confirmed_mapping(item)
        component = next(components)
        member_face_ids = tuple(str(v) for v in row["member_face_ids"])
        cand = _require_notch_candidate(notch_candidates, member_face_ids)
        if _refused(component, "notch", "/".join(member_face_ids)):
            continue
        _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, cand)  
        out.append(_event_dict(row.get("label", ":".join(member_face_ids) + ":notch"), "/".join(member_face_ids), component.affected_SF_raw, component.zone, component.gx, component.gy, to_shared,
                               _geometry_profile_for_facet(member_face_ids[0], _sel, _claim), confirmed_selection=_sel))

    out.extend(_transition_regions(geom, confirmed_selection, shake_measurements, _gp, unsupported_out=unsupported))
    return out


def _transition_regions(geom: EagleViewGeometry, confirmed_selection: Mapping[str, Any], shake_measurements, profile_for_face=None,
                        unsupported_out: list | None = None) -> list[dict[str, Any]]:
    ""













































    import numpy as _np
    from module2_assembly import _confirmed_appurtenance_geometries_for_face, _penetrations_with_user_footprints
    from transition_events import engine_bands, transition_bands_by_face

    
    
    
    
    
    
    bands_by_face = transition_bands_by_face(geom, confirmed_selection, shake_measurements)
    if profile_for_face is not None and unsupported_out is not None:
        from transition_events import held_transitions
        for _eid, _h in sorted(held_transitions(geom, confirmed_selection).items()):
            unsupported_out.append({
                "event_label": f"Transition {_eid}", "facet_id": f"{_h['face_a_id']}+{_h['face_b_id']}",
                "kind": _h["kind"], "reason": _h["reason"]})
    if not bands_by_face:
        return []

    
    
    
    valley_events_by_face: dict[str, list[Any]] = {}
    for item in confirmed_selection.get("single_valley_repairs", []):
        row = _confirmed_mapping(item)
        face_id = str(row["face_id"])
        valley_events_by_face.setdefault(face_id, []).append(
            geom.valley_event_for_face(face_id, str(row["valley_id"])))
    for item in confirmed_selection.get("multi_valley_facets", []):
        row = _confirmed_mapping(item)
        face_id = str(row["face_id"])
        for valley_id in row.get("valley_ids", ()):
            valley_events_by_face.setdefault(face_id, []).append(
                geom.valley_event_for_face(face_id, str(valley_id)))

    out: list[dict[str, Any]] = []
    for face_id, bands in sorted(bands_by_face.items()):
        engine_face = geom.engine_facet(face_id)
        pens = _penetrations_with_user_footprints(geom, confirmed_selection, face_id)
        valley_events = valley_events_by_face.get(face_id, [])
        apps = [] if valley_events else _confirmed_appurtenance_geometries_for_face(geom, confirmed_selection, face_id)
        
        
        _fp = shake_measurements if profile_for_face is None else profile_for_face(face_id)
        try:
            _p0, area_without, zone_without, gx, gy = affected_area(
                engine_face.facet, valley_events, appurtenances=apps, penetrations=pens,
                return_zone=True, shake_measurements=_fp)
            _p1, area_with, zone_with, _gx, _gy = affected_area(
                engine_face.facet, valley_events, appurtenances=apps, penetrations=pens,
                return_zone=True, shake_measurements=_fp,
                transition_bands=engine_bands(bands))
        except NotImplementedError:
            continue
        net_zone = _np.asarray(zone_with, bool) & ~_np.asarray(zone_without, bool)      
        cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
        
        
        
        _ex_w, _ex_o = getattr(zone_with, "exact", None), getattr(zone_without, "exact", None)
        net_sf = (float(exact_difference_area(_ex_w, _ex_o)) if _ex_w is not None and _ex_o is not None
                  else float(net_zone.sum() * cell))
        if net_sf <= 0:
            continue                          
        if valley_events:
            
            
            
            sf_receipt: float | None = round(_round_sf(area_with) - _round_sf(area_without), 1)
            _cw = _event_piece_count(area_with, _fp, face_id, confirmed_selection if profile_for_face else None)
            _co = _event_piece_count(area_without, _fp, face_id, confirmed_selection if profile_for_face else None)
            count: int | None = (None if _cw is None or _co is None else int(_cw - _co))
        else:
            
            sf_receipt, count = None, None
        edge_ids = ", ".join(sorted({str(b["edge_id"]) for b in bands}))
        to_shared = _facet_local_to_shared(geom, face_id)
        out.append(_event_dict(f"Transition {edge_ids}", face_id, net_sf, net_zone, gx, gy,
                               to_shared, _fp,
                               affected_SF=sf_receipt, shake_count=count,
                               confirmed_selection=(confirmed_selection if profile_for_face else None)))
    return out


def _repair_facet_ids(confirmed_selection: Mapping[str, Any]) -> set[str]:
    out: set[str] = set()
    for item in confirmed_selection.get("single_valley_repairs", []):
        out.add(str(_confirmed_mapping(item)["face_id"]))
    for item in confirmed_selection.get("multi_valley_facets", []):
        out.add(str(_confirmed_mapping(item)["face_id"]))
    for item in confirmed_selection.get("notch_repairs", []):
        for member in _confirmed_mapping(item).get("member_face_ids", []):
            out.add(str(member))
    return out


def _notch_zone_inputs(geom: EagleViewGeometry, candidate: Any):
    anchor_line_id = str(candidate.params["anchor_line_id"])
    anchor_line = geom.lines[anchor_line_id]
    frame_ids = tuple(str(pid) for pid in candidate.params["frame_point_ids"])
    from module1_service import mkframe_pts
    frame = mkframe_pts(
        [geom.points[pid] for pid in frame_ids],
        geom.points[anchor_line.path[0]],
        geom.points[anchor_line.path[-1]],
    )
    to_shared = _local_to_shared_transform(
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
        for line_id in candidate.params["bordering_valley_line_ids"]
    ]
    pens = []
    for member_face_id in candidate.params["member_face_ids"]:
        member_face = geom.faces.get(str(member_face_id))
        for child_id in (member_face.children if member_face else []):
            pen_face = geom.penetration_faces.get(child_id)
            if pen_face is not None and getattr(pen_face, "size", 0) > 0:
                pens.append([tuple(frame(geom.points[pid])) for pid in geom.ordered_face_point_ids(child_id)])
    return facet, valleys, notches, pens, to_shared


def _event_dict(
    label: object,
    facet_id: str,
    affected_sf_raw: float,
    zone: Any,
    gx: Sequence[float],
    gy: Sequence[float],
    to_shared: Callable[[Sequence[float]], list[float]],
    shake_measurements: Mapping[str, Any] | None = None,
    affected_SF: float | None = None,
    shake_count: int | None = None,
    confirmed_selection: Mapping[str, Any] | None = None,
    share_raw: float | None = None,
) -> dict[str, Any]:
    
    
    
    
    
    
    
    
    
    
    
    applicable = True
    if shake_count is None:
        _c = _event_piece_count(affected_sf_raw, shake_measurements, facet_id, confirmed_selection)
        applicable = _c is not None
        count = int(_c) if applicable else 0
    else:
        count = int(shake_count)
        if confirmed_selection is not None:
            applicable = _declares_operation(_event_piece_system(facet_id, confirmed_selection), "field_piece_count")
    out = {
        "event_label": str(label),
        "facet_id": str(facet_id),
        "affected_polygon": _zone_to_polygon(zone, gx, gy, to_shared, affected_sf_raw),
        "affected_SF": _round_sf(affected_sf_raw) if affected_SF is None else _round_sf(affected_SF),
        "shake_count": count,
        
        
        
        
        
        _RAW_KEY: (float(share_raw) if share_raw is not None else
                   (float(affected_sf_raw) if affected_sf_raw is not None else None)),
    }
    if not applicable:
        out["piece_count_applicable"] = False
        out["piece_count_system"] = str(_event_piece_system(facet_id, confirmed_selection))
    return out


def _zone_to_polygon(
    zone: Any,
    gx: Sequence[float],
    gy: Sequence[float],
    to_shared: Callable[[Sequence[float]], list[float]] | None = None,
    target_area: float | None = None,
) -> list[list[float]]:
    ""








    arr = np.asarray(zone, dtype=bool)
    if arr.size == 0 or not arr.any():
        return []

    res_x = _grid_res(gx)
    res_y = _grid_res(gy)
    rings = _mask_boundary_rings(arr)
    if not rings:
        return []

    x0 = float(gx[0]) - res_x / 2.0
    y0 = float(gy[0]) - res_y / 2.0

    def to_points(ring: Sequence[tuple[int, int]]) -> list[list[float]]:
        return _round_and_clean_ring([(x0 + col * res_x, y0 + row * res_y) for col, row in ring])

    
    
    
    
    cleaned_rings = [to_points(ring) for ring in sorted(rings, key=lambda r: abs(_signed_shoelace_area(r)), reverse=True)]
    cleaned_rings = [ring for ring in cleaned_rings if len(ring) >= 4]
    if not cleaned_rings:
        return []

    
    
    
    if to_shared is None:
        return cleaned_rings
    return [[to_shared(pt) for pt in ring] for ring in cleaned_rings]


def _mask_boundary_rings(arr: Any) -> list[list[tuple[int, int]]]:
    ""





    import numpy as np
    from collections import defaultdict

    mask = np.asarray(arr, dtype=bool)
    if mask.size == 0 or not mask.any():
        return []

    nrows, ncols = mask.shape
    
    
    inner = np.zeros_like(mask)
    inner[1:-1, 1:-1] = mask[1:-1, 1:-1] & mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]
    ys, xs = np.nonzero(mask & ~inner)
    outgoing: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    directed_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()

    def add(a: tuple[int, int], b: tuple[int, int]) -> None:
        edge = (a, b)
        if edge not in directed_edges:
            directed_edges.add(edge)
            outgoing[a].append(b)

    for i, j in zip(ys.tolist(), xs.tolist()):
        below_empty = i == 0 or not mask[i - 1, j]
        above_empty = i == nrows - 1 or not mask[i + 1, j]
        left_empty = j == 0 or not mask[i, j - 1]
        right_empty = j == ncols - 1 or not mask[i, j + 1]

        if below_empty:
            add((j + 1, i), (j, i))
        if above_empty:
            add((j, i + 1), (j + 1, i + 1))
        if left_empty:
            add((j, i), (j, i + 1))
        if right_empty:
            add((j + 1, i + 1), (j + 1, i))

    visited: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    rings: list[list[tuple[int, int]]] = []

    for edge in list(directed_edges):
        if edge in visited:
            continue
        start, nxt = edge
        ring = [start]
        current = start
        next_node = nxt
        while True:
            step = (current, next_node)
            if step in visited:
                break
            visited.add(step)
            ring.append(next_node)
            current = next_node
            if current == start:
                rings.append(ring)
                break
            candidates = outgoing.get(current, [])
            unvisited = [cand for cand in candidates if (current, cand) not in visited]
            if not unvisited:
                break
            next_node = _choose_boundary_successor(ring[-2], current, unvisited)

    return rings


def _choose_boundary_successor(prev: tuple[int, int], current: tuple[int, int], candidates: Sequence[tuple[int, int]]) -> tuple[int, int]:
    ""
    if len(candidates) == 1:
        return candidates[0]

    dx = current[0] - prev[0]
    dy = current[1] - prev[1]
    
    
    ranked: list[tuple[int, tuple[int, int]]] = []
    for cand in candidates:
        ndx = cand[0] - current[0]
        ndy = cand[1] - current[1]
        cross = dx * ndy - dy * ndx
        dot = dx * ndx + dy * ndy
        if cross < 0:
            rank = 0
        elif cross == 0 and dot > 0:
            rank = 1
        elif cross > 0:
            rank = 2
        else:
            rank = 3
        ranked.append((rank, cand))
    ranked.sort(key=lambda item: (item[0], item[1]))
    return ranked[0][1]


def _row_runs(arr: Any) -> list[tuple[int, int, int]]:
    ""
    import numpy as np

    mask = np.asarray(arr, dtype=bool)
    rows = np.flatnonzero(mask.any(axis=1))
    out: list[tuple[int, int, int]] = []
    for row in rows.tolist():
        cols = np.flatnonzero(mask[row])
        if cols.size:
            out.append((int(row), int(cols.min()), int(cols.max())))
    return out


def _largest_mask_component(arr: Any) -> Any:
    ""
    import numpy as np
    from collections import deque

    mask = np.asarray(arr, dtype=bool)
    ys, xs = np.nonzero(mask)
    if ys.size == 0:
        return mask

    occupied = set(zip(ys.tolist(), xs.tolist()))
    best: set[tuple[int, int]] = set()
    while occupied:
        start = occupied.pop()
        component = {start}
        q: deque[tuple[int, int]] = deque([start])
        while q:
            y, x = q.popleft()
            for nb in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if nb in occupied:
                    occupied.remove(nb)
                    component.add(nb)
                    q.append(nb)
        if len(component) > len(best):
            best = component

    out = np.zeros_like(mask, dtype=bool)
    if best:
        by, bx = zip(*best)
        out[list(by), list(bx)] = True
    return out


def _round_and_clean_ring(points: Sequence[Sequence[float]]) -> list[list[float]]:
    cleaned: list[tuple[float, float]] = []
    for x, y in points:
        pt = (round(float(x), 4), round(float(y), 4))
        if not cleaned or cleaned[-1] != pt:
            cleaned.append(pt)

    if len(cleaned) > 1 and cleaned[0] == cleaned[-1]:
        open_pts = cleaned[:-1]
    else:
        open_pts = cleaned

    changed = True
    while changed and len(open_pts) >= 3:
        changed = False
        next_pts: list[tuple[float, float]] = []
        n = len(open_pts)
        for idx, pt in enumerate(open_pts):
            prev_pt = open_pts[(idx - 1) % n]
            next_pt = open_pts[(idx + 1) % n]
            collinear_vertical = prev_pt[0] == pt[0] == next_pt[0]
            collinear_horizontal = prev_pt[1] == pt[1] == next_pt[1]
            if collinear_vertical or collinear_horizontal:
                changed = True
                continue
            next_pts.append(pt)
        open_pts = next_pts

    if not open_pts:
        return []
    if open_pts[0] != open_pts[-1]:
        open_pts.append(open_pts[0])
    return [[float(x), float(y)] for x, y in open_pts]


def _scale_polygon_to_area(poly: Sequence[Sequence[float]], target_area: float) -> list[list[float]]:
    ""








    current = _shoelace_area(poly)
    if current <= 0 or target_area <= 0:
        return [[round(float(p[0]), 6), round(float(p[1]), 6)] for p in poly]
    factor = (target_area / current) ** 0.5
    closed = len(poly) > 1 and list(poly[0]) == list(poly[-1])
    pts = list(poly[:-1] if closed else poly)
    cx = sum(float(p[0]) for p in pts) / len(pts)
    cy = sum(float(p[1]) for p in pts) / len(pts)
    scaled = [
        [round(cx + (float(p[0]) - cx) * factor, 6), round(cy + (float(p[1]) - cy) * factor, 6)]
        for p in pts
    ]
    if closed:
        scaled.append(list(scaled[0]))
    return scaled





def _grid_res(values: Sequence[float]) -> float:
    return abs(float(values[1]) - float(values[0])) if len(values) > 1 else 0.04













_RAW_KEY = "_affected_SF_raw_ws03"
from fractions import Fraction as _Fraction


def _declared_flag_share(system_id):
    ""


    import sys as _sys
    try:
        from roof_systems import get as _rs_get
        entry = _rs_get(system_id)
    except Exception:                                         
        return None
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    v = getattr(mod, "FULL_FACET_REPLACEMENT_FLAG_SHARE", None)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0.0 < float(v) <= 1.0):
        return None
    return float(v)


def _physical_slopes(geom: EagleViewGeometry, excluded=frozenset()) -> list:
    ""



    from notch_candidate_emitter import _connected_face_groups, _hidden_same_plane_pairs
    groups = [tuple(str(f) for f in g) for g in _connected_face_groups(_hidden_same_plane_pairs(geom, pitch_tol=1e-6,
                                                                                                 fall_cos_tol=0.999))]
    grouped = {f for g in groups for f in g}
    allg = groups + [(str(f),) for f in geom.roof_faces if str(f) not in grouped]
    out = [tuple(f for f in g if f not in excluded) for g in allg]
    return sorted([g for g in out if g], key=lambda g: g[0])


def _poly_area_xy(q) -> float:
    n = len(q)
    return abs(sum(float(q[i][0]) * float(q[(i + 1) % n][1]) - float(q[(i + 1) % n][0]) * float(q[i][1]) for i in range(n))) / 2.0


def _hole_area_within(facet, hole) -> float:
    ""

    import numpy as _np
    from matplotlib.path import Path as _Path
    fp = [(float(x), float(y)) for x, y in facet]
    def _convex(poly):
        s = 0
        for i in range(len(poly)):
            (x1, y1), (x2, y2), (x3, y3) = poly[i], poly[(i + 1) % len(poly)], poly[(i + 2) % len(poly)]
            c = (x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2)
            if abs(c) > 1e-12:
                if s == 0: s = 1 if c > 0 else -1
                elif (c > 0) != (s > 0): return False
        return True
    if _convex(fp):
        area = sum((fp[i][0] * fp[(i + 1) % len(fp)][1] - fp[(i + 1) % len(fp)][0] * fp[i][1]) for i in range(len(fp)))
        orient = 1.0 if area > 0 else -1.0
        out = [(float(x), float(y)) for x, y in hole]
        for i in range(len(fp)):
            a, b = fp[i], fp[(i + 1) % len(fp)]
            inside = lambda p: orient * ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) >= -1e-12
            def _x(p, q):
                dx, dy = q[0] - p[0], q[1] - p[1]; ex, ey = b[0] - a[0], b[1] - a[1]
                den = dx * ey - dy * ex
                if abs(den) < 1e-15: return q
                tt = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
                return (p[0] + tt * dx, p[1] + tt * dy)
            src, out = out, []
            for j in range(len(src)):
                p, q = src[j], src[(j + 1) % len(src)]
                if inside(q):
                    if not inside(p): out.append(_x(p, q))
                    out.append(q)
                elif inside(p):
                    out.append(_x(p, q))
            if not out:
                return 0.0
        return _poly_area_xy(out)
    hx = [float(p[0]) for p in hole]; hy = [float(p[1]) for p in hole]
    xs = _np.arange(min(hx) + 0.005, max(hx), 0.01); ys = _np.arange(min(hy) + 0.005, max(hy), 0.01)
    if xs.size == 0 or ys.size == 0:
        return 0.0
    X, Y = _np.meshgrid(xs, ys); pts = _np.column_stack([X.ravel(), Y.ravel()])
    m = _Path(fp).contains_points(pts) & _Path([(x, y) for x, y in zip(hx, hy)]).contains_points(pts)
    return float(m.sum()) * 0.0001


_LATTICE_FT = 0.01      


def _is_convex_xy(poly) -> bool:
    s = 0
    for i in range(len(poly)):
        (x1, y1), (x2, y2), (x3, y3) = poly[i], poly[(i + 1) % len(poly)], poly[(i + 2) % len(poly)]
        c = (x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2)
        if abs(c) > 1e-12:
            if s == 0: s = 1 if c > 0 else -1
            elif (c > 0) != (s > 0): return False
    return True


def _perimeter_xy(q) -> float:
    import math as _m
    n = len(q)
    return sum(_m.hypot(float(q[(i + 1) % n][0]) - float(q[i][0]), float(q[(i + 1) % n][1]) - float(q[i][1])) for i in range(n))


def _facet_holes(geom: EagleViewGeometry, face_id: str, confirmed_selection):
    ""



    from module2_assembly import _dimensional_pens, _user_footprints_for_face
    ef = geom.engine_facet(str(face_id))
    polys = [[(float(x), float(y)) for x, y in h] for h in ef.penetrations]
    polys += [[(float(x), float(y)) for x, y in h] for h in _user_footprints_for_face(confirmed_selection or {}, str(face_id))]
    return ef.facet, [(h, bool(_dimensional_pens([h]))) for h in polys if len(h) >= 3]


def _lattice_samples(facet, polys, exclude=()):
    ""

    import numpy as _np
    from matplotlib.path import Path as _Path
    if not polys:
        return _np.zeros((0, 2))
    L = _LATTICE_FT
    keys = []
    for h in polys:
        hx = [p[0] for p in h]; hy = [p[1] for p in h]
        ix = _np.arange(int(_np.floor(min(hx) / L)), int(_np.ceil(max(hx) / L)) + 1)
        iy = _np.arange(int(_np.floor(min(hy) / L)), int(_np.ceil(max(hy) / L)) + 1)
        X, Y = _np.meshgrid(ix, iy)
        idx = _np.column_stack([X.ravel(), Y.ravel()])
        pts = idx * L + L / 2.0
        keys.append(idx[_Path(h).contains_points(pts)])
    idx = _np.unique(_np.concatenate(keys), axis=0) if keys else _np.zeros((0, 2), dtype=int)
    pts = idx * L + L / 2.0
    if len(pts):
        pts = pts[_Path([(float(x), float(y)) for x, y in facet]).contains_points(pts)]
    for h in exclude:
        if len(pts):
            pts = pts[~_Path(h).contains_points(pts)]
    return pts


def _slope_member_hole_basis(geom: EagleViewGeometry, face_id: str, confirmed_selection, extra_holes=()):
    ""







    facet, holes = _facet_holes(geom, face_id, confirmed_selection)
    gross = _poly_area_xy(facet)
    polys = [h for h, _c in holes]
    if extra_holes:
        _fx = [float(p[0]) for p in facet]; _fy = [float(p[1]) for p in facet]
        for h in extra_holes:
            if (min(p[0] for p in h) <= max(_fx) and max(p[0] for p in h) >= min(_fx)
                    and min(p[1] for p in h) <= max(_fy) and max(p[1] for p in h) >= min(_fy)):
                polys.append([(float(x), float(y)) for x, y in h])
    def _bb(h):
        return (min(p[0] for p in h), min(p[1] for p in h), max(p[0] for p in h), max(p[1] for p in h))
    bbs = [_bb(h) for h in polys]
    parent = list(range(len(polys)))
    def _find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            a, b = bbs[i], bbs[j]
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                parent[_find(i)] = _find(j)
    clusters: dict = {}
    for i in range(len(polys)):
        clusters.setdefault(_find(i), []).append(polys[i])
    convex = _is_convex_xy([(float(x), float(y)) for x, y in facet])
    hole_sf, bound = 0.0, 0.0
    for members in clusters.values():
        if len(members) == 1 and convex:
            hole_sf += _hole_area_within(facet, members[0])
        else:
            hole_sf += len(_lattice_samples(facet, members)) * _LATTICE_FT * _LATTICE_FT
            bound += sum(_perimeter_xy(h) for h in members) * _LATTICE_FT / 2.0
    return max(gross - hole_sf, 0.0), bound


def _slope_member_net_area(geom: EagleViewGeometry, face_id: str, confirmed_selection) -> float:
    ""

    return _slope_member_hole_basis(geom, face_id, confirmed_selection)[0]


def _share_decision(a, a_bound, d, d_bound, share) -> str:
    ""


    s = _Fraction(str(share)); A = _Fraction(a); D = _Fraction(d); BN = _Fraction(a_bound); BD = _Fraction(d_bound)
    if BN == 0 and BD == 0:
        return "FLAG" if A >= s * D else "NO_FLAG"
    if A - BN >= s * (D + BD):
        return "FLAG"
    if A + BN < s * (D - BD):
        return "NO_FLAG"
    return "WITHIN_PRECISION"


def _slope_shares(geom: EagleViewGeometry, events, confirmed_selection: Mapping[str, Any]) -> list:
    ""











    excluded = frozenset(str(f) for f in (_excluded_facets(confirmed_selection) or ()))
    slopes = _physical_slopes(geom, excluded)
    slope_of = {f: g for g in slopes for f in g}
    replaced = {str(_confirmed_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", [])}
    affected: dict = {}
    n_events: dict = {}                               
    unattributed: list = []
    reasons: dict = {}
    for e in events:
        ids = _facet_ids_of(e.get("facet_id"))
        if ids and all(i in excluded for i in ids):
            continue                                  
        owners = {slope_of.get(i) for i in ids}
        label = str(e.get("event_label"))
        if not ids or None in owners or len(owners) != 1:
            unattributed.append(label); reasons[label] = "not_in_one_slope"
            continue
        raw = e.get(_RAW_KEY)
        if raw is None:                               
            unattributed.append(label); reasons[label] = "raw_area_unavailable"
            continue
        g = owners.pop()
        affected[g] = affected.get(g, 0.0) + float(raw)
        n_events[g] = n_events.get(g, 0) + 1
    complete = not unattributed
    out = []
    for g in slopes:
        if affected.get(g, 0.0) <= 0:
            continue
        shares = {_declared_flag_share(_system_for_facet(f, confirmed_selection)) for f in g}
        if len(shares) != 1 or None in shares:
            continue                                  
        share = shares.pop()
        
        
        
        
        basis, frames_ok = [], True
        if len(g) > 1:
            from module2_assembly import _face_to_face_affine
            import numpy as _np
            own = {f: [h for h, _c in _facet_holes(geom, f, confirmed_selection)[1]] for f in g}
            for f in g:
                extra = []
                _ff = geom.engine_facet(str(f)).facet
                _bx = (min(float(p[0]) for p in _ff), min(float(p[1]) for p in _ff), max(float(p[0]) for p in _ff), max(float(p[1]) for p in _ff))
                for o in g:
                    if o == f or not own[o]:
                        continue
                    M = _face_to_face_affine(geom, o, f)
                    if M is None:
                        frames_ok = False
                        continue
                    for h in own[o]:
                        q = [tuple(float(v) for v in (_np.array([float(x), float(y), 1.0]) @ M)) for x, y in h]
                        if (min(p[0] for p in q) <= _bx[2] and max(p[0] for p in q) >= _bx[0]
                                and min(p[1] for p in q) <= _bx[3] and max(p[1] for p in q) >= _bx[1]):
                            extra.append(q)       
                basis.append(_slope_member_hole_basis(geom, f, confirmed_selection, extra) if extra
                             else _slope_member_hole_basis(geom, f, confirmed_selection))
        else:
            basis = [_slope_member_hole_basis(geom, f, confirmed_selection) for f in g]
        slope_sf = float(sum(b[0] for b in basis)) if frames_ok else 0.0
        d_bound = float(sum(b[1] for b in basis))
        
        
        
        
        
        a, hole_ok = float(affected[g]), True
        a_bound = float(n_events.get(g, 0)) * sum(exact_area_bound(geom.engine_facet(str(f)).facet, terms=2) for f in g)
        ok = slope_sf > 0.0 and slope_sf == slope_sf and slope_sf != float("inf")
        all_replaced = all(f in replaced for f in g)
        decision = _share_decision(a, a_bound, slope_sf, d_bound, share) if ok else None
        lb_reaches = None
        reason = None
        if not ok:
            state = "UNAVAILABLE"
        elif all_replaced:
            state = "ALREADY_REPLACED"
        elif not complete or not hole_ok:
            state, reason = "PROVISIONAL", "incomplete_attribution"
            lb_reaches = (decision == "FLAG") if hole_ok else None
        elif decision == "WITHIN_PRECISION":
            state, reason = "PROVISIONAL", "within_precision"
        else:
            state = decision                          
        out.append({
            "slope_id": "+".join(g),
            "member_face_ids": list(g),
            "affected_SF": round(a, 1),               
            "slope_SF": round(slope_sf, 1) if ok else None,
            "pct": (round(a / slope_sf * 100.0, 2) if ok else None),
            "affected_SF_raw": a,
            "slope_SF_raw": (slope_sf if ok else None),
            "precision_SF": {"affected": a_bound, "slope": d_bound},
            "share_threshold": share,
            "status": ("ok" if ok else "denominator_unavailable"),
            "complete_attribution": bool(complete and hole_ok),
            "already_replaced": all_replaced,
            "flag_state": state,
            "provisional_reason": reason,
            "lower_bound_reaches_share": lb_reaches,
            "full_facet_replacement_flag": state == "FLAG",
        })
    if unattributed:
        out.append({"slope_id": None, "status": "events_not_attributed", "event_labels": sorted(unattributed),
                    "event_reasons": {k: reasons[k] for k in sorted(reasons)}})
    return out


def _round_sf(value: float) -> float:
    return round(float(value), 1)


def _roof_area_sf(geom: EagleViewGeometry) -> float:
    total = 0.0
    for face in geom.roof_faces.values():
        if face.unrounded_size is not None:
            total += float(face.unrounded_size)
        elif face.size is not None:
            total += float(face.size)
    return total


def _signed_shoelace_area(poly: Sequence[Sequence[float]]) -> float:
    if len(poly) < 3:
        return 0.0
    pts = list(poly)
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += float(x1) * float(y2) - float(x2) * float(y1)
    return area / 2.0

def _shoelace_area(poly: Sequence[Sequence[float]]) -> float:
    if len(poly) < 3:
        return 0.0
    pts = list(poly)
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += float(x1) * float(y2) - float(x2) * float(y1)
    return abs(area) / 2.0










