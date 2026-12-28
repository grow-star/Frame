

""







from __future__ import annotations

from typing import Any, Mapping, MutableMapping

from candidate_display import confirmed_candidates_from_selection
from confirmation_builder import build_confirmation_from_selections
from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text   
from confirmation_builder import ConfirmationValidationError   
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry
from module2_assembly import RoofAssemblyResult, assemble_full_roof_scope
from roof_systems import roof_system_keys, validate_roof_system_selection   
from roof_systems import PROJECT_CONFIG_KEY   


XML_TEXT_KEYS = ("xml_text", "_xml_text", "eagleview_xml", "source_xml")


def build_scope_from_ui_selection(geom: EagleViewGeometry | str, ui_selection: Mapping[str, Any] | None, *,
                                  allowed_objectives=None) -> RoofAssemblyResult:
    ""




















    selection: Mapping[str, Any] = ui_selection or {}
    
    from module2_assembly import refuse_caller_internal_records, engine_records, EngineOrigin
    refuse_caller_internal_records(selection, caller=True)
    parsed_geom, xml_text = _resolve_geometry_and_xml(geom, selection)

    
    
    from module2_assembly import confirmed_selection_shape, confirmed_row_claim_flags, SLOPE_VALLEY_REFERENCES_KEY
    _confirmed = confirmed_selection_shape(selection)
    _page_shape = _confirmed is None
    if _page_shape:
        engine_selection = _selection_for_candidate_display(selection)
    else:
        
        
        engine_selection, _flag_holds = confirmed_row_claim_flags(_confirmed)
        if _flag_holds:
            engine_selection = {**dict(engine_selection), SLOPE_VALLEY_REFERENCES_KEY:
                                engine_records(list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ()) + _flag_holds)}
    engine_selection = _validate_valley_fields(parsed_geom, engine_selection)   
    if _page_shape:
        engine_selection = _claim_merged_slope_valleys(parsed_geom, engine_selection)   
    else:
        
        _prior = list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ())
        engine_selection, _urefs = _unresolved_member_valley_picks(parsed_geom, engine_selection)
        if _urefs:
            engine_selection = {**dict(engine_selection), SLOPE_VALLEY_REFERENCES_KEY: engine_records(_prior + _urefs)}
    
    confirmed_candidates = confirmed_candidates_from_selection(
        parsed_geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed_selection = build_confirmation_from_selections(confirmed_candidates, geom=parsed_geom)
    
    
    _vrefs = list(engine_selection.get("slope_valley_references", ()) or ())
    if _vrefs:
        confirmed_selection = {**dict(confirmed_selection), "slope_valley_references": engine_records(_vrefs)}
    
    
    user_rows = list(engine_selection.get("user_appurtenance_repairs", ()))
    if user_rows:
        confirmed_selection = {**dict(confirmed_selection), "user_appurtenance_repairs": user_rows}
    
    
    
    transition_rows = [dict(r) for r in (selection.get("transition_repairs", ()) or ())]
    if transition_rows:
        confirmed_selection = {**dict(confirmed_selection), "transition_repairs": transition_rows}
    
    
    high_slope_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r), "high": True}
                       for r in (selection.get("high_slope_facets", ()) or ())]
    if high_slope_rows:
        confirmed_selection = {**dict(confirmed_selection), "high_slope_facets": high_slope_rows}
    
    ridge_vent_rows = [dict(r) for r in (selection.get("ridge_vents", ()) or ()) if isinstance(r, dict)]
    if ridge_vent_rows:
        confirmed_selection = {**dict(confirmed_selection), "ridge_vents": ridge_vent_rows}
    
    
    
    
    if "appurtenance_components" in selection:
        _comp = selection.get("appurtenance_components")
        if not isinstance(_comp, (list, tuple)) or any(not isinstance(r, Mapping) for r in _comp):
            raise TypeError("appurtenance_components must be a list of records")
        if _comp:
            confirmed_selection = {**dict(confirmed_selection),
                                   "appurtenance_components": [dict(r) for r in _comp]}
    
    
    
    
    if "chimney_top_components" in selection:
        _ctc = selection.get("chimney_top_components")
        if not isinstance(_ctc, (list, tuple)) or any(not isinstance(r, Mapping) for r in _ctc):
            raise TypeError("chimney_top_components must be a list of records")
        if _ctc:
            confirmed_selection = {**dict(confirmed_selection),
                                   "chimney_top_components": [dict(r) for r in _ctc]}
    
    
    
    
    if "repair_patch_clusters" in selection:
        _rpc = selection.get("repair_patch_clusters")
        if not isinstance(_rpc, (list, tuple)) or any(not isinstance(r, Mapping) for r in _rpc):
            raise TypeError("repair_patch_clusters must be a list of records")
        if _rpc:
            confirmed_selection = {**dict(confirmed_selection),
                                   "repair_patch_clusters": [dict(r) for r in _rpc]}
    
    
    
    
    for _frk in ("field_repairs", "field_repair_groups"):
        if _frk in selection:
            _frv = selection.get(_frk)
            if not isinstance(_frv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _frv):
                raise TypeError(f"{_frk} must be a list of records")
            if _frv:
                confirmed_selection = {**dict(confirmed_selection), _frk: [dict(r) for r in _frv]}
    
    
    
    if "localized_transition_repairs" in selection:
        _ltv = selection.get("localized_transition_repairs")
        if not isinstance(_ltv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _ltv):
            raise TypeError("localized_transition_repairs must be a list of records")
        if _ltv:
            confirmed_selection = {**dict(confirmed_selection), "localized_transition_repairs": [dict(r) for r in _ltv]}
    
    
    
    for _lsk in ("low_slope_components", "low_slope_marker_inventory"):
        if _lsk in selection:
            _lsv = selection.get(_lsk)
            if not isinstance(_lsv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _lsv):
                raise TypeError(f"{_lsk} must be a list of records")
            if _lsv:
                confirmed_selection = {**dict(confirmed_selection), _lsk: [dict(r) for r in _lsv]}
    
    
    
    if "wall_runs" in selection:
        _wrv = selection.get("wall_runs")
        if not isinstance(_wrv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _wrv):
            raise TypeError("wall_runs must be a list of records")
        if _wrv:
            confirmed_selection = {**dict(confirmed_selection), "wall_runs": [dict(r) for r in _wrv]}
    
    
    
    
    
    
    
    for _q4k in ("application_methods", "edge_assemblies", "valley_assemblies", "layer_stacks"):
        if _q4k in selection:
            _q4v = selection.get(_q4k)
            if not isinstance(_q4v, (list, tuple)) or any(not isinstance(r, Mapping) for r in _q4v):
                raise TypeError(f"{_q4k} must be a list of records")
            if _q4v:
                confirmed_selection = {**dict(confirmed_selection), _q4k: [dict(r) for r in _q4v]}
    
    
    
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in (selection.get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed_selection = {**dict(confirmed_selection), "replaced_facets": replaced_rows}
    
    
    
    _eave_iws = selection.get("eave_iws")
    if isinstance(_eave_iws, Mapping) and (_eave_iws.get("code") or _eave_iws.get("existing")):
        confirmed_selection = {**dict(confirmed_selection),
                               "eave_iws": {"code": bool(_eave_iws.get("code")),
                                            "existing": bool(_eave_iws.get("existing"))}}
    if selection.get("soffit_depth_in") not in (None, ""):
        confirmed_selection = {**dict(confirmed_selection),
                               "soffit_depth_in": float(selection["soffit_depth_in"])}
    if PROJECT_CONFIG_KEY in selection:
        
        
        
        
        import module1_service  
        from project_config import carry_to_engine
        validate_roof_system_selection(roof_system_keys(selection), parsed_geom.roof_faces)   
        confirmed_selection = {**dict(confirmed_selection),
                               **carry_to_engine(selection, xml_text=xml_text, geometry=parsed_geom,
                                                 allowed_objectives=allowed_objectives)}
        return assemble_full_roof_scope(xml_text, confirmed_selection)
    shake_measurements = selection.get("shake_measurements") or selection.get("shakeMeasurements") or selection.get("shake_profile")
    if shake_measurements:
        confirmed_selection = {**dict(confirmed_selection), "shake_measurements": shake_measurements}
    
    
    
    _systems = roof_system_keys(selection)
    if _systems:
        validate_roof_system_selection(_systems, parsed_geom.roof_faces)
        confirmed_selection = {**dict(confirmed_selection), **_systems}
    return assemble_full_roof_scope(xml_text, confirmed_selection)


def _claim_merged_slope_valleys(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]) -> Mapping[str, Any]:
    ""













    from module2_assembly import SLOPE_VALLEY_REFERENCES_KEY, engine_records
    rows = list(engine_selection.get("notch_repairs", ()) or ())
    prior_refs = list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ())   
    engine_selection, refs = _unresolved_member_valley_picks(geom, engine_selection)
    refs = prior_refs + refs
    if not rows and not refs:
        return engine_selection
    claimed = [str(v) for v in engine_selection.get("selected_valley_ids", ())]
    out_rows = []
    for row in rows:
        members = [str(m) for m in row.get("member_face_ids", ())]
        ok = []
        for m in members:
            face = geom.faces.get(m)
            for lid in (face.line_ids if face is not None else ()):
                ln = geom.lines.get(lid)
                if ln is not None and str(ln.type).upper() == "VALLEY" and str(lid) not in ok:
                    ok.append(str(lid))
        vids, named = [], []
        for v in row.get("valley_ids", ()) or ():
            if str(v) not in named:
                named.append(str(v))
            if str(v) in ok and str(v) not in vids:
                vids.append(str(v))
        new = dict(row)
        if row.get("valley_ids") is not None:
            
            
            new["valley_ids"] = named
        out_rows.append(new)
        for v in (vids if "valley_ids" in row else []):
            if v not in claimed:
                claimed.append(v)
    return {**dict(engine_selection), "notch_repairs": out_rows, "selected_valley_ids": claimed,
            **({SLOPE_VALLEY_REFERENCES_KEY: engine_records(refs)} if refs else {})}


def _unresolved_member_valley_picks(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]):
    ""



    from module2_assembly import emit_merged_slope_candidates
    refs = []
    
    
    
    members_any = {str(f) for f in geom.roof_faces}
    def _face_valleys(f):
        face = geom.faces.get(str(f))
        return [str(l) for l in (face.line_ids if face is not None else ())
                if geom.lines.get(l) is not None and str(geom.lines[l].type).upper() == "VALLEY"]
    drop_claims = set()
    rejected = []          
    _valleys = {str(l) for l, ln in geom.lines.items() if str(ln.type).upper() == "VALLEY"}
    singles, multis = [], []
    for row in list(engine_selection.get("single_valley_repairs", ()) or ()):
        f = str(row.get("face_id"))
        v = str(row.get("valley_id"))
        if f in members_any and v not in _face_valleys(f):
            refs.append({"face_id": f, "unresolved_valley_ids": [v]})
            if v not in _valleys:
                drop_claims.add(v)
            else:
                rejected.append((f, v))
            continue
        singles.append(row)
    for row in list(engine_selection.get("multi_valley_facets", ()) or ()):
        f = str(row.get("face_id"))
        ok_f = _face_valleys(f)
        bad = [str(v) for v in dict.fromkeys(row.get("valley_ids", ()) or ()) if str(v) not in ok_f]
        if f in members_any and bad:
            refs.append({"face_id": f, "unresolved_valley_ids": bad})
            drop_claims |= {v for v in bad if v not in _valleys}
            rejected += [(f, v) for v in bad if v in _valleys]
            good = [str(v) for v in dict.fromkeys(row.get("valley_ids", ()) or ()) if str(v) in ok_f]
            if len(good) == 1:
                singles.append({k: x for k, x in dict(row).items() if k != "valley_ids"} | {"valley_id": good[0]})
            elif good:
                multis.append({**dict(row), "valley_ids": good})
            continue
        multis.append(row)
    if not refs:
        return engine_selection, refs
    claimed = [str(v) for v in engine_selection.get("selected_valley_ids", ()) if str(v) not in drop_claims]
    out = {**dict(engine_selection), "selected_valley_ids": claimed, "single_valley_repairs": singles, "multi_valley_facets": multis}
    
    
    from module2_assembly import claim_authority_after_rejection, CLAIM_ORIGIN_KEY
    out, _crecs = claim_authority_after_rejection(out, engine_selection.get(CLAIM_ORIGIN_KEY), rejected)
    return out, refs + _crecs


def _resolve_geometry_and_xml(geom: EagleViewGeometry | str, selection: Mapping[str, Any]) -> tuple[EagleViewGeometry, str]:
    if isinstance(geom, str):
        return parse_eagleview_geometry(geom), geom

    for key in XML_TEXT_KEYS:
        value = selection.get(key)
        if isinstance(value, str) and value.strip():
            return geom, value

    raise ValueError(
        "build_scope_from_ui_selection needs XML text for the frozen assembly engine. "
        "Pass XML text as geom, or include it in ui_selection under one of: "
        + ", ".join(XML_TEXT_KEYS)
    )


def _selection_for_candidate_display(selection: Mapping[str, Any]) -> Mapping[str, Any]:
    ""









    
    
    
    from module2_assembly import confirmed_selection_shape, engine_records, EngineOrigin
    _confirmed = confirmed_selection_shape(selection)
    if _confirmed is not None:
        return _confirmed

    face_to_valleys: dict[str, list[str]] = {}
    face_options: dict[str, dict[str, Any]] = {}
    malformed_refs: list[dict[str, Any]] = []
    
    for _pk in ("valley_intersections", "appurtenances", "notches"):
        if _pk in selection and not isinstance(selection.get(_pk), (list, tuple)):
            raise TypeError(f"{_pk} must be a list of records")
    
    
    
    _sel_raw = selection.get("selected_valley_ids", ())
    _row_claims: dict[str, list[str]] = {}   
    _page_flags: dict[tuple[str, str], set] = {}   
    if isinstance(_sel_raw, (list, tuple)):
        selected_valley_ids: list[Any] = list(_sel_raw)
    else:
        selected_valley_ids = []
        if "selected_valley_ids" in selection:
            malformed_refs.append({"selection_field": "selected_valley_ids",
                                   "malformed": "selected_valley_ids is not a list of valley ids"})
    for _ri, row_obj in enumerate(selection.get("valley_intersections", ()) or (), 1):  
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"valley_intersections row {_ri} is not a record (rows must be mappings)")   
        
        face_id = _required_face_id(row_obj, "valley_intersections")
        
        
        _st, valley_id, _problem = classify_valley_id(row_obj)
        if _problem:
            malformed_refs.append({"face_id": face_id, "malformed": _problem})
            continue
        
        
        
        _claimed, _flag_problem = _claim_flag(row_obj, valley_id)
        if _flag_problem:
            malformed_refs.append({"face_id": face_id, "malformed": _flag_problem, "claim_flag": True})
            continue
        face_to_valleys.setdefault(face_id, [])
        if valley_id not in face_to_valleys[face_id]:
            face_to_valleys[face_id].append(valley_id)
        _page_flags.setdefault((face_id, str(valley_id)), set()).add(
            True if _claimed else (False if any(row_obj.get(k) is not None for k in _CLAIM_FLAG_KEYS) else None))
        if _claimed:
            _row_claims.setdefault(str(valley_id), [])
            if face_id not in _row_claims[str(valley_id)]:
                _row_claims[str(valley_id)].append(face_id)
        if _claimed and valley_id not in selected_valley_ids:
            selected_valley_ids.append(valley_id)
        if row_obj.get("include_child_penetrations") is not None:
            face_options.setdefault(face_id, {})["include_child_penetrations"] = row_obj.get("include_child_penetrations")

    
    
    
    _own_list = {str(v) for v in (_sel_raw if isinstance(_sel_raw, (list, tuple)) else ())}
    for (_cf, _cv), _vals in _page_flags.items():
        if True in _vals and False in _vals:
            if _cf in _row_claims.get(_cv, []):
                _row_claims[_cv].remove(_cf)
                if not _row_claims[_cv]:
                    del _row_claims[_cv]
            if _cv not in _own_list and _cv not in _row_claims:
                selected_valley_ids = [v for v in selected_valley_ids if str(v) != _cv]
            malformed_refs.append({"claim_unattributed": _cv, "reason": "conflict", "face_id": _cf, "kept": [_cf], "rejected": [],
                                   "no_metal": _cv not in {str(v) for v in selected_valley_ids}})

    single_valley_repairs: list[dict[str, Any]] = []
    multi_valley_facets: list[dict[str, Any]] = []
    for face_id in sorted(face_to_valleys, key=_id_sort_key):
        valley_ids = sorted(face_to_valleys[face_id], key=_id_sort_key)
        include_children = bool(face_options.get(face_id, {}).get("include_child_penetrations", True))
        if len(valley_ids) == 1:
            single_valley_repairs.append({
                "label": f"Facet {face_id} - Valley {valley_ids[0]}",
                "face_id": face_id,
                "valley_id": valley_ids[0],
                "include_child_penetrations": include_children,
            })
        else:
            multi_valley_facets.append({
                "label": f"Facet {face_id} multi-valley union",
                "face_id": face_id,
                "valley_ids": valley_ids,
                "include_child_penetrations": include_children,
            })

    penetration_rows = []
    for _ri, row_obj in enumerate(selection.get("appurtenances", ()) or (), 1):  
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"appurtenances row {_ri} is not a record (rows must be mappings)")   
        penetration_rows.append({
            "label": row_obj.get("label") or str(row_obj.get("penetration_face_id")),
            "host_face_id": str(row_obj.get("host_face_id") or row_obj.get("host_facet_id") or ""),
            "penetration_face_id": str(row_obj["penetration_face_id"]),
            "kind_label": row_obj.get("kind_label") or row_obj.get("type") or "CHIMNEY",
            "group": row_obj.get("group") or str(row_obj["penetration_face_id"]),
            "contacted": row_obj.get("contacted", True),
            "size_class": row_obj.get("size_class"),
            
            
            
            
            
            
            "operation": row_obj.get("operation") or row_obj.get("power_vent_operation"),
            
            
            
            
            **({"other_label": row_obj["other_label"]} if row_obj.get("other_label") not in (None, "") else {}),
            **({"other_category": row_obj["other_category"]} if row_obj.get("other_category") not in (None, "") else {}),
        })

    notch_rows = []
    for _ri, row_obj in enumerate(selection.get("notches", ()) or (), 1):  
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"notches row {_ri} is not a record (rows must be mappings)")   
        notch_rows.append({
            "label": row_obj.get("label") or "+".join(str(v) for v in row_obj.get("member_face_ids", row_obj.get("source_ids", ()))),
            "member_face_ids": [str(v) for v in row_obj.get("member_face_ids", row_obj.get("source_ids", ()))],
            
            
            **({"valley_ids": row_obj["valley_ids"]} if "valley_ids" in row_obj else {}),
        })

    return {
        "selected_valley_ids": selected_valley_ids,
        "single_valley_repairs": single_valley_repairs,
        "multi_valley_facets": multi_valley_facets,
        "penetration_appurtenance_repairs": penetration_rows,
        "notch_repairs": notch_rows,
        "user_appurtenance_repairs": list(selection.get("user_appurtenance_repairs", ())),
        
        
        
        
        "transition_repairs": [dict(r) for r in (selection.get("transition_repairs", ()) or ())],
        **({"slope_valley_references": engine_records(malformed_refs)} if malformed_refs else {}),
        
        "valley_claim_origin": EngineOrigin({"shape": "page", "rows": _row_claims,
                                "explicit": [str(v) for v in (_sel_raw if isinstance(_sel_raw, (list, tuple)) else ())]}),
    }


def _validate_valley_fields(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]) -> Mapping[str, Any]:
    ""








    from module2_assembly import SLOPE_VALLEY_REFERENCES_KEY, engine_records
    refs = list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ())
    n0 = len(refs)
    changed = False
    notch = []
    for row in list(engine_selection.get("notch_repairs", ()) or ()):
        if not isinstance(row, Mapping):
            notch.append(row); continue
        st, ids, problem = classify_valley_id_list(row)
        members = [str(v) for v in row.get("member_face_ids", ())]
        if st == "absent":
            notch.append(row); continue
        if problem:
            refs.append({"member_face_ids": members, "malformed": problem})
        if st == "invalid" or (problem and not ids):
            changed = True; continue
        if list(row.get("valley_ids")) != ids:
            changed = True
        notch.append({**dict(row), "valley_ids": ids})
    singles = []
    for row in list(engine_selection.get("single_valley_repairs", ()) or ()):
        if not isinstance(row, Mapping):
            singles.append(row); continue
        st, vid, problem = classify_valley_id(row)
        if problem:
            refs.append({"face_id": str(row.get("face_id")), "malformed": problem}); changed = True; continue
        if row.get("valley_id") != vid:
            changed = True
        singles.append({**dict(row), "valley_id": vid})
    multis = []
    for row in list(engine_selection.get("multi_valley_facets", ()) or ()):
        if not isinstance(row, Mapping):
            multis.append(row); continue
        st, ids, problem = classify_valley_id_list(row)
        if st != "list" or problem:
            refs.append({"face_id": str(row.get("face_id")), "malformed": problem or "valley_ids is missing"}); changed = True
            if st != "list" or not ids:
                continue
        if len(ids) == 1:
            singles.append({k: v for k, v in dict(row).items() if k != "valley_ids"} | {"valley_id": ids[0]}); changed = True
            continue
        if list(row.get("valley_ids")) != ids:
            changed = True
        multis.append({**dict(row), "valley_ids": ids})
    
    
    sel_raw = engine_selection.get("selected_valley_ids", ())
    sel_raw = () if sel_raw is None and "selected_valley_ids" not in engine_selection else sel_raw
    sel_ids = [valley_id_text(v) for v in (sel_raw if isinstance(sel_raw, (list, tuple)) else ())]
    bad_sel = sum(1 for v in sel_ids if v is None)
    if not isinstance(sel_raw, (list, tuple)):
        refs.append({"selection_field": "selected_valley_ids", "malformed": "selected_valley_ids is not a list of valley ids"})
        sel_raw = ()
        changed = True
    if bad_sel:
        refs.append({"selection_field": "selected_valley_ids", "malformed": f"selected_valley_ids has {bad_sel} "
                     f"{'entry' if bad_sel == 1 else 'entries'} that {'is not a valley id' if bad_sel == 1 else 'are not valley ids'}"})
    clean_sel = [v for v in sel_ids if v is not None]
    if bad_sel or list(sel_raw) != clean_sel:
        changed = True
    if not changed and len(refs) == n0:
        return engine_selection
    out = {**dict(engine_selection), "notch_repairs": notch, "single_valley_repairs": singles, "multi_valley_facets": multis,
           "selected_valley_ids": clean_sel}
    if refs:
        out[SLOPE_VALLEY_REFERENCES_KEY] = engine_records(refs)
    return out


def validate_saved_claim(xml_text: str, selection: Mapping[str, Any], project_config: Mapping[str, Any]) -> Mapping[str, Any]:
    ""






    from project_config import ProjectConfigError, carry_to_engine
    if not isinstance(selection, Mapping):
        raise ProjectConfigError("FRAME ARC-03a: the saved selection must be an object")
    ui = {**dict(selection), PROJECT_CONFIG_KEY: project_config}
    import module1_service  
    parsed = parse_eagleview_geometry(xml_text)
    header = carry_to_engine(ui, xml_text=xml_text, geometry=parsed)[PROJECT_CONFIG_KEY]
    build_scope_from_ui_selection(xml_text, ui)
    return header


UNRESOLVED_EXPORT_REASON = "UNRESOLVED_ROOF_SYSTEM_OPERATIONS"


def scope_export_gate(module2_result) -> Mapping[str, Any]:
    ""






    uo = list(getattr(module2_result, "unsupported_operations", ()) or ())
    ho = list(getattr(module2_result, "held_operations", ()) or ())
    pc = list(getattr(module2_result, "pending_confirmations", ()) or ())   
    ls = list(getattr(module2_result, "low_slope_holds", ()) or ())         
    if not uo and not ho and not pc:
        if not ls:            
            return {"blocked": False}
    
    
    plain = lambda t: str(t or "").removeprefix("FRAME: ").removesuffix(".")
    place = lambda u: "" if str(u.reason or "").removeprefix("FRAME: ").lower().startswith("facet ") else f"facet {u.designator or u.face_id}: "
    items = [f"{place(u)}{plain(u.reason)}"
             if u.kind == "PACKAGE_REFUSED" else
             
             f"{u.event} on {u.designator or u.face_id} [{u.system_id}]: held — {str(u.reason).removesuffix('.')}"
             if u.kind == "PHYSICAL_SLOPE" else
             f"{u.event} spans facets of different roof systems [{u.system_id}]: not computed" for u in uo]
    
    
    from module2_assembly import HOLD_NO_UNIQUE_BUILDING
    unplaced = [h for h in ho if h.cause == HOLD_NO_UNIQUE_BUILDING]
    ruling = [h for h in ho if h.cause != HOLD_NO_UNIQUE_BUILDING]
    held_words = lambda h: (f"{str(h.operation).replace('_', ' ')}{f' on {h.building}' if h.building else ''} "      
                            f"(edges {', '.join(h.edge_ids)})")
    items += [f"{held_words(h)}: {plain(h.reason) or 'FRAME does not have a rule for this work'}" for h in ruling]   
    
    
    items += [f"awaiting the estimator's confirmation on page 2 — {p.reason}" for p in pc]
    
    
    
    old_message = None
    if uo or ruling or pc:
        old_message = (("Some selected work cannot be calculated as entered, so the report is not ready: "
                     + "; ".join(items).removesuffix(".") + ". Go back to page 2, change or remove that work, and press Continue.")
                    if (uo or ruling) else
                    
                    
                    
                    ("This claim needs the estimator's confirmation before a report can be exported: "
                     + "; ".join(items).removesuffix(".") + ". Return to page 2, confirm it, and press Continue."))
    if unplaced:                               
        old_message = ((old_message + " ") if old_message else "This claim cannot be exported as a complete scope. ") + (
            "Work held because the measurement does not place it on one building: "
            + "; ".join(f"{held_words(h)}: {str(h.reason).removesuffix('.')}" for h in unplaced)
            + ". For these edges, check the roof measurement, then correct it or change the selections that call for this work, and build again.")
    message = old_message
    if ls:
        _wait = [f"shared low-slope object {h.object_id}: {h.reason}" for h in ls if h.record_class in ("STALE", "PENDING")]
        _hard = [f"shared low-slope object {h.object_id}: {h.reason}" for h in ls if h.record_class in ("HELD", "UNSUPPORTED")]
        _q8 = ("" if old_message else "This claim cannot be exported as a complete scope. ")
        if _hard:
            _q8 += "Shared low-slope work FRAME does not compute or bill yet: " + "; ".join(_hard).removesuffix(".") + ". "
        if _wait:
            _q8 += ("Shared low-slope objects awaiting the estimator's confirmation on page 2: "
                    + "; ".join(_wait).removesuffix(".") + ". ")
        _q8 += "Change, confirm or remove them on page 2 and build again."
        message = _q8 if not old_message else old_message + " " + _q8
    return {
        "blocked": True,
        "reason": UNRESOLVED_EXPORT_REASON,
        "message": message,
        "unsupported": [{"face_id": u.face_id, "designator": u.designator, "component_type": u.component_type,
                         "event": u.event, "system_id": u.system_id, "kind": u.kind, "reason": u.reason} for u in uo],
        "held": [{"operation": h.operation, "system_id": h.system_id, "basis": [list(b) for b in h.basis],
                  "edge_ids": list(h.edge_ids), "reason": h.reason, "cause": h.cause, "building": h.building} for h in ho],
        
        **({"pending": [{"kind": p.kind, "host_face_id": p.host_face_id, "members": list(p.members),
                         "reason": p.reason} for p in pc]} if pc else {}),
        
        **({"low_slope": [{"record_class": h.record_class, "code": h.code, "object_id": h.object_id, "kind": h.kind,
                           "part": h.part, "host_keys": [list(k) for k in h.host_keys], "facet_ids": list(h.facet_ids),
                           "structure_id": h.structure_id, "system_id": h.system_id, "reason": h.reason} for h in ls]}
           if ls else {}),
    }


def report_profile_for_selection(xml_text: str, ui_selection: Mapping[str, Any] | None) -> Mapping[str, Any]:
    ""



    sel = ui_selection or {}
    if PROJECT_CONFIG_KEY not in sel:
        return {}
    import module1_service  
    from project_config import carry_to_engine
    return carry_to_engine(sel, xml_text=xml_text, geometry=parse_eagleview_geometry(xml_text)).get(
        "shake_measurements") or {}


_CLAIM_FLAG_KEYS = ("claim_valley_lf", "include_valley_lf", "select_valley_lf")


def _claim_flag(row: Mapping[str, Any], valley_id: str) -> tuple[bool, str | None]:
    ""




    seen: list[tuple[str, bool]] = []
    for key in _CLAIM_FLAG_KEYS:
        if key not in row or row.get(key) is None:
            continue
        value = row.get(key)
        if not isinstance(value, bool):
            if isinstance(value, str):
                kind = "blank text" if not value.strip() else "text"
            elif isinstance(value, (int, float)):
                kind = "a number"
            elif isinstance(value, Mapping):
                kind = "a record"
            elif isinstance(value, (list, tuple, set, frozenset)):
                kind = "a list"
            else:
                kind = "a value of another kind"
            return False, f"its valley-length claim {key} on valley {valley_id} is {kind}, not true or false"
        seen.append((key, value))
    if len({v for _k, v in seen}) > 1:
        return False, (f"its valley-length claims on valley {valley_id} disagree "
                       f"({', '.join(f'{k} {str(v).lower()}' for k, v in seen)})")
    return bool(seen and seen[0][1]), None


def _required_face_id(row: Mapping[str, Any], field: str) -> str:
    ""
    value = row.get("face_id")
    if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
        raise ConfirmationValidationError(f"a {field} row has no facet id (face_id): FRAME cannot place the pick on a facet")
    return str(value)


def _truthy_any(row: Mapping[str, Any], keys: tuple[str, ...]) -> bool:
    return any(bool(row.get(key)) for key in keys)


def _id_sort_key(value: str) -> tuple[str, int, str]:
    prefix = "".join(ch for ch in str(value) if not ch.isdigit())
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return (prefix, int(digits or "0"), str(value))







def _ui_selection_from_confirmed_selection(confirmed: Mapping[str, Any], *, xml_text: str | None = None) -> dict[str, Any]:
    ""
    out: dict[str, Any] = {
        "valley_intersections": [],
        "appurtenances": [],
        "notches": [],
    }
    if xml_text is not None:
        out["xml_text"] = xml_text

    selected = {str(v) for v in confirmed.get("selected_valley_ids", ())}

    for row in confirmed.get("single_valley_repairs", ()):  
        r = dict(row)
        valley_id = str(r["valley_id"])
        selected.add(valley_id)
        out["valley_intersections"].append({
            "face_id": str(r["face_id"]),
            "valley_id": valley_id,
            "claim_valley_lf": valley_id in selected,
        })

    for row in confirmed.get("multi_valley_facets", ()):  
        r = dict(row)
        face_id = str(r["face_id"])
        include = bool(r.get("include_child_penetrations", True))
        for valley_id_obj in r.get("valley_ids", ()):  
            valley_id = str(valley_id_obj)
            out["valley_intersections"].append({
                "face_id": face_id,
                "valley_id": valley_id,
                "include_child_penetrations": include,
                "claim_valley_lf": valley_id in selected,
            })

    
    already_rows = {(r["face_id"], r["valley_id"]) for r in out["valley_intersections"]}
    
    
    
    _ = selected, already_rows

    for row in confirmed.get("penetration_appurtenance_repairs", ()):  
        r = dict(row)
        out["appurtenances"].append({
            "label": r.get("label"),
            "host_face_id": str(r.get("host_face_id", "")),
            "penetration_face_id": str(r["penetration_face_id"]),
            "type": r.get("kind_label") or "CHIMNEY",
            "kind_label": r.get("kind_label") or "CHIMNEY",
            "group": r.get("group") or str(r["penetration_face_id"]),
            "contacted": r.get("contacted", True),
            "size_class": r.get("size_class"),
            
            
            "operation": r.get("operation") or r.get("power_vent_operation"),
            
            **({"other_label": r["other_label"]} if r.get("other_label") not in (None, "") else {}),
            **({"other_category": r["other_category"]} if r.get("other_category") not in (None, "") else {}),
        })

    for row in confirmed.get("notch_repairs", ()):  
        r = dict(row)
        out["notches"].append({
            "label": r.get("label"),
            "member_face_ids": [str(v) for v in r.get("member_face_ids", ())],
        })

    
    out.update(roof_system_keys(confirmed))
    return out


def _receipt_totals(result: RoofAssemblyResult) -> dict[str, float]:
    
    
    
    from module2_assembly import field_summary
    fs = field_summary(result)
    return {
        "EA": fs["legacy_total_EA"] if fs["legacy_total_EA"] is not None else 0.0,
        "field_qty": fs["field_qty"], "field_unit": fs["field_unit"],
        "field_qty_alt": fs["field_qty_alt"], "field_unit_alt": fs["field_unit_alt"],
        "SF": result.affected_SF_display_total,
        "LF": round(float(result.selected_valley_LF_total), 2),
    }
























































def transition_states(geom, ui_selection):
    ""
















    from transition_events import transition_paths, trigger_token
    parsed_geom, xml_text = _resolve_geometry_and_xml(geom, ui_selection or {})
    engine_selection = _selection_for_candidate_display(ui_selection or {})
    from module2_assembly import confirmed_selection_shape, confirmed_row_claim_flags
    if confirmed_selection_shape(ui_selection or {}) is not None:   
        engine_selection = confirmed_row_claim_flags(engine_selection)[0]
    confirmed_candidates = confirmed_candidates_from_selection(      
        parsed_geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed = dict(build_confirmation_from_selections(confirmed_candidates, geom=parsed_geom))
    confirmed["transition_repairs"] = [dict(r) for r in ((ui_selection or {}).get("transition_repairs", ()) or ())]
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in ((ui_selection or {}).get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed["replaced_facets"] = replaced_rows
    return {edge_id: trigger_token(paths) for edge_id, paths in transition_paths(parsed_geom, confirmed).items()}
