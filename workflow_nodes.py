
""












































from __future__ import annotations

import copy
import json
from collections.abc import Mapping

import module1_service  
import project_config as _PC
import roof_systems as _RS
import workflow_contract as WC
from comparison_caller import build_scope_comparison, carrier_record_problems
from eagleview_geometry_parser import parse_eagleview_geometry
from manual_carrier_entry import (build_carrier_summary_from_manual_entry, carrier_lines_to_compare,
                                  measurement_conflict)
from module2_assembly import field_by_system_display
from workbench_seam import XML_TEXT_KEYS, build_scope_from_ui_selection, scope_export_gate

ENGINE_ENTRY = "workbench_seam.build_scope_from_ui_selection"
COMPARISON_ENTRY = "comparison_caller.build_scope_comparison"
CARRIER_NORMALIZER = "manual_carrier_entry.build_carrier_summary_from_manual_entry"
TAKEOFF_ADAPTER = {
    "name": "full_facet_replacement_takeoff -> replaced_facets",
    "engine_input_key": "replaced_facets",
    "note": ("an explicit ESTIMATING choice, computed by the engine's existing full-facet replacement rule; "
             "not a damage finding"),
}


_EVENT_FACET_KEYS = (("valley_intersections", ("face_id",)), ("single_valley_repairs", ("face_id",)),
                     ("multi_valley_facets", ("face_id",)), ("replaced_facets", ("face_id",)),
                     ("appurtenances", ("host_face_id", "host_facet_id")),
                     ("penetration_appurtenance_repairs", ("host_face_id",)),
                     ("user_appurtenance_repairs", ("host_face_id",)))
_EVENT_MEMBER_KEYS = (("notches", ("member_face_ids", "source_ids")), ("notch_repairs", ("member_face_ids",)))


def _refuse(code, msg):
    raise WC.WorkflowRequestRefused(code, msg)








_CARRIER_DATA_ERRORS = (TypeError, ValueError, OverflowError, RecursionError)
_TOO_DEEP = ("the carrier input is nested too deeply, or refers to itself, to be read (RecursionError); nothing was "
             "compared")


def _why(e: BaseException, limit: int = 400) -> str:
    ""

    try:
        text = f"{type(e).__name__}: {e}"
    except _CARRIER_DATA_ERRORS:
        text = type(e).__name__
    return text if len(text) <= limit else text[:limit] + "..."


def _record(value) -> None:
    ""


    WC.canonical_json(value)
    WC.fingerprint(value)

















CARRIER_MAX_CONTAINER_DEPTH = 500
_TOO_DEEP_TO_READ = (f"the carrier input is nested too deeply, or refers to itself, to be read: containers nest more "
                     f"than {CARRIER_MAX_CONTAINER_DEPTH} deep (measured without copying it); nothing was compared")
_SHARED = ("the carrier input uses the same container in two places; plain JSON data is a tree, so it was refused "
           "before being read (measured without copying it); nothing was compared")


_TYPE_NAME = type.__dict__["__name__"]           


def _type_name(value) -> str:
    try:
        name = _TYPE_NAME.__get__(type(value))
    except Exception:                            
        name = "object"
    return name[:60] if type(name) is str else "object"


def _not_plain(value) -> str:
    return ("the carrier input holds a value with no canonical form: a " + _type_name(value) + " is not plain "
            "JSON data (text, a finite number, true/false, null, a list, or an object with text keys), so it could not "
            "be read or copied; nothing was compared")


def _bad_key(key) -> str:
    return ("the carrier input holds an object key that is a " + _type_name(key) + ", not text; plain JSON "
            "object keys are always text (a key 1 would be confused with \"1\"), so nothing was read, copied or compared")


def _is_leaf(v) -> bool:
    t = type(v)                                  
    return t is str or t is int or t is float or t is bool or v is None


def _carrier_shape_problem(value, limit: int = CARRIER_MAX_CONTAINER_DEPTH):
    ""

    t = type(value)
    if value is None or t is str or t is bytes or t is bytearray:
        return None                              
    if _is_leaf(value):
        return None
    if t is not dict and t is not list:
        return _not_plain(value)
    seen, on_path = set(), set()
    stack = [(value, 1, False)]
    while stack:
        v, depth, leaving = stack.pop()
        if leaving:
            on_path.discard(id(v))
            continue
        if id(v) in on_path:
            return _TOO_DEEP_TO_READ             
        if id(v) in seen:
            return _SHARED
        if depth > limit:
            return _TOO_DEEP_TO_READ
        seen.add(id(v))
        on_path.add(id(v))
        stack.append((v, depth, True))
        if type(v) is dict:
            for k in dict.keys(v):
                if type(k) is not str:
                    return _bad_key(k)
            kids = list(dict.values(v))
        else:
            kids = list(v)                       
        for c in reversed(kids):                 
            tc = type(c)
            if tc is dict or tc is list:
                stack.append((c, depth + 1, False))
            elif not _is_leaf(c):
                return _not_plain(c)
    return None


def _read_carrier(normalized_carrier_input):
    ""




    problem = _carrier_shape_problem(normalized_carrier_input)
    if problem is not None:
        return WC.COMPARISON_UNREADABLE, problem
    try:
        return WC.classify_carrier_input(normalized_carrier_input)
    except WC.WorkflowRequestRefused:
        raise
    except RecursionError:
        return WC.COMPARISON_UNREADABLE, _TOO_DEEP
    except (TypeError, ValueError, OverflowError) as e:
        return WC.COMPARISON_UNREADABLE, (f"the carrier input could not be read or copied ({_why(e)}); every value "
                                          "must be text, a finite number, true/false, null, a list or an object — "
                                          "nothing was compared")



def _require_xml(xml_text):
    if not isinstance(xml_text, str) or not xml_text.strip():
        _refuse("MISSING_XML", "the measurement XML text is required (pass the EagleView XML exactly as received).")
    try:
        return parse_eagleview_geometry(xml_text)
    except Exception as e:                                         
        _refuse("MISSING_XML", f"the measurement could not be read: {type(e).__name__}: {e}")


def _roof_ids(geom):
    return sorted((str(f) for f in geom.roof_faces), key=WC.id_sort_key)



def _validate_project(project_config, objective, xml_text, geom, excluded):
    ""


    if project_config is None:
        _refuse("MISSING_PROJECT_CONFIG", "a schema_version 1 project_config is required: it declares the roof "
                "system of every facet. Nothing is assumed.")
    if not isinstance(project_config, Mapping):
        _refuse("PROJECT_CONFIG_INVALID", f"project_config must be an object; got {type(project_config).__name__}")
    if "selection" in project_config:
        _refuse("PROJECT_CONFIG_INVALID", "pass the project header only; the selection is the workflow's own input.")
    declared = project_config.get("job_objective")
    if declared in _PC.JOB_OBJECTIVES and declared != objective:
        _refuse("OBJECTIVE_MISMATCH", f"this project is declared {declared!r}; a {objective} is a different "
                f"objective. Declare the project as {objective!r} to run it (nothing is re-labelled).")
    rid = ((project_config.get("source") or {}) if isinstance(project_config.get("source"), Mapping) else {}).get(
        "record_id")
    if isinstance(rid, str) and rid.startswith("sha256:") and rid != _PC.source_record_id(xml_text):
        _refuse("SOURCE_MISMATCH", f"project_config.source.record_id {rid[:19]}… does not identify this measurement "
                f"({_PC.source_record_id(xml_text)[:19]}…). The project was declared for a different XML.")
    try:
        return _PC.validate_project_config(project_config, xml_text=xml_text, geometry=geom,
                                           selection={_RS.EXCLUDED_FACETS_KEY: list(excluded)} if excluded else {},
                                           allowed_objectives=_PC.HEADLESS_WORKFLOW_OBJECTIVES)
    except _PC.MaterialDeclarationMissing as e:
        _refuse("MATERIAL_DECLARATION_MISSING", str(e))
    except _PC.ProjectConfigError as e:
        _refuse("PROJECT_CONFIG_INVALID", str(e))



def resolve_surface_selection(geom, surface_selection) -> dict:
    ""




    sel = WC.validate_surface_selection(surface_selection)
    roofs = _roof_ids(geom)
    roof_set = set(roofs)
    excluded = sel["excluded_facet_ids"]
    unknown_ex = [f for f in excluded if f not in roof_set]
    if unknown_ex:
        _refuse("UNKNOWN_EXCLUDED_FACET", f"excluded_facet_ids names {unknown_ex}, which are not roof facets of this "
                "measurement.")
    ex = set(excluded)
    omitted = []
    if sel["kind"] == WC.SELECTOR_FACETS:
        unknown = [f for f in sel["facet_ids"] if f not in roof_set]
        if unknown:
            _refuse("UNKNOWN_FACET", f"{unknown} are not roof facets of this measurement (its facets: {roofs}).")
        clash = [f for f in sel["facet_ids"] if f in ex]
        if clash:
            _refuse("EXCLUDED_FACET_SELECTED", f"{clash} are selected AND excluded. An exclusion is a decision; it is "
                    "not overridden by a selection. Remove the facet from one of the two lists.")
        chosen = list(sel["facet_ids"])
    elif sel["kind"] == WC.SELECTOR_STRUCTURES:
        smap = {str(fid): str(getattr(f, "structure_id", "") or "") for fid, f in geom.roof_faces.items()}
        known = sorted({s for s in smap.values() if s}, key=WC.id_sort_key)
        unknown = [s for s in sel["structure_ids"] if s not in known]
        if unknown:
            _refuse("UNKNOWN_STRUCTURE", f"{unknown} are not structures of this measurement (its structures, from "
                    f"the parser's <ROOF> nesting: {known}).")
        want = set(sel["structure_ids"])
        members = [f for f in roofs if smap[f] in want]
        omitted = [f for f in members if f in ex]
        chosen = [f for f in members if f not in ex]
    else:
        omitted = [f for f in roofs if f in ex]
        chosen = [f for f in roofs if f not in ex]
    if not chosen:
        _refuse("EMPTY_SELECTION", "the selection resolves to no roof facet (everything selected is excluded).")
    return {**sel, "selected_facet_ids": sorted(chosen, key=WC.id_sort_key),
            "omitted_excluded_facet_ids": sorted(omitted, key=WC.id_sort_key)}



def _takeoff_engine_selection(operation, selected_facet_ids, excluded_facet_ids) -> dict:
    ""
    if operation != WC.OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF:          
        _refuse("OPERATION_UNSUPPORTED", f"no engine adapter exists for {operation!r}")
    sel = {TAKEOFF_ADAPTER["engine_input_key"]: [{"face_id": f} for f in selected_facet_ids]}
    if excluded_facet_ids:
        sel[_RS.EXCLUDED_FACETS_KEY] = list(excluded_facet_ids)
    return sel



def _compute(xml_text, engine_selection, header):
    sel = {**copy.deepcopy(dict(engine_selection)), _RS.PROJECT_CONFIG_KEY: copy.deepcopy(header)}
    try:
        return build_scope_from_ui_selection(xml_text, sel, allowed_objectives=_PC.HEADLESS_WORKFLOW_OBJECTIVES)
    except _PC.MaterialDeclarationMissing as e:
        _refuse("MATERIAL_DECLARATION_MISSING", str(e))
    except _PC.ProjectConfigError as e:
        _refuse("PROJECT_CONFIG_INVALID", str(e))
    except WC.WorkflowRequestRefused:
        raise
    except Exception as e:                                          
        _refuse("ENGINE_REFUSED", f"the engine refused this computation — {type(e).__name__}: {e}")



def _line(l):
    return {"category_id": l.category_id, "item": getattr(l, "item", None), "qty": float(l.qty), "unit": l.unit,
            "gate": getattr(l, "gate", None), "system_id": getattr(l, "material_profile_id", None),
            "xact_code": getattr(l, "xact_code", None), "citation": getattr(l, "citation", None)}


def _origin(face_id, basis, selected):
    if basis == WC.BASIS_CONFIRMED_REPAIR_SCOPE:
        return WC.ORIGIN_CONFIRMED_EVENTS
    members = [m for m in str(face_id).split(_PC.MEMBER_JOIN) if m]
    return WC.ORIGIN_SELECTED_TAKEOFF if members and all(m in selected for m in members) else WC.ORIGIN_CONSEQUENTIAL


def _shape_scope(result, basis, selected_facet_ids=()) -> dict:
    ""
    selected = set(selected_facet_ids)
    comps = []
    for c in result.components:
        comps.append({"label": c.label, "face_id": str(c.face_id),
                      "member_facet_ids": [m for m in str(c.face_id).split(_PC.MEMBER_JOIN) if m],
                      "component_type": c.component_type, "origin": _origin(c.face_id, basis, selected),
                      "geometry_status": c.geometry_status, "surface_status": c.surface_status, "reason": c.reason,
                      "affected_SF": float(getattr(c.iface, "affected_SF", 0.0) or 0.0),
                      "is_replacement": bool(getattr(c.iface, "is_replacement", False)),
                      "lines": [_line(l) for l in c.scope_lines]})
    return {
        "basis": basis,
        "lines": [_line(l) for l in result.aggregated_scope],
        "lines_by_structure": [[str(sid), [_line(l) for l in lines]]
                               for sid, lines in (result.aggregated_scope_by_structure or ())],
        "components": comps,
        "edges": [{"line_id": e.line_id, "edge_type": e.edge_type, "contact_LF": float(e.contact_LF),
                   "edge_total_LF": float(e.edge_total_LF), "component": e.component, "system_id": e.system_id}
                  for e in result.deduped_edges],
        "field_by_system": WC.canonical(field_by_system_display(result)),
        "affected_SF_raw_total": float(result.affected_SF_raw_total),
        "affected_SF_display_total": float(result.affected_SF_display_total),
        "system_affected_SF": WC.canonical(result.system_affected_SF),
        "structure_affected_SF": WC.canonical(result.structure_affected_SF),
        "structure_facet_counts": WC.canonical(result.structure_facet_counts),
        "selected_valley_LF_total": float(result.selected_valley_LF_total),
        "replacement_facets": list(result.replacement_facets),
        "repair_facets": list(result.repair_facets),
        "system_boundary_disclosures": WC.canonical(result.system_boundary_disclosures),
        "derivation_breakdown": WC.canonical(result.derivation_breakdown),
    }


def _shape_result(*, objective, operation, header, engine_selection, result, scope, surface_selection,
                  selected_facet_ids, excluded_facet_ids, event_facet_ids, adapter, nodes):
    gate = WC.canonical(scope_export_gate(result))
    status = WC.STATUS_UNRESOLVED if gate.get("blocked") else WC.STATUS_COMPLETE
    payload = {
        "contract_version": WC.WORKFLOW_CONTRACT_VERSION,
        "objective": objective,
        "status": status,
        "project_id": header["project_id"],
        "source_record_id": header["source"]["record_id"],
        "operation": operation,
        "surface_selection": surface_selection,
        "selected_facet_ids": list(selected_facet_ids),
        "excluded_facet_ids": list(excluded_facet_ids),
        "event_facet_ids": list(event_facet_ids),
        "required_scope": scope if objective == WC.OBJECTIVE_REPAIR_ANALYSIS else None,
        "quantity_takeoff": scope if objective == WC.OBJECTIVE_QUICK_ESTIMATE else None,
        "comparison_status": WC.COMPARISON_NOT_REQUESTED,
        "unsupported_operations": WC.canonical(result.unsupported_operations),
        "held_operations": WC.canonical(result.held_operations),
        "export_gate": gate,
        "receipt": {
            "contract_version": WC.WORKFLOW_CONTRACT_VERSION,
            "nodes": list(nodes),
            "engine_entry": ENGINE_ENTRY,
            "allowed_objectives": list(_PC.HEADLESS_WORKFLOW_OBJECTIVES),
            "adapter": adapter,
            "project_config_fingerprint": WC.fingerprint(header),
            "engine_selection_fingerprint": WC.fingerprint(engine_selection),
            "engine_result_fingerprint": WC.fingerprint(result),
        },
    }
    return WC._workflow_issuer()(payload, result)        



def run_quick_estimate(xml_text, project_config, surface_selection, operation) -> WC.WorkflowResult:
    ""

    geom = _require_xml(xml_text)
    op = WC.validate_operation(operation)
    surfaces = resolve_surface_selection(geom, surface_selection)
    header = _validate_project(project_config, WC.OBJECTIVE_QUICK_ESTIMATE, xml_text, geom,
                               surfaces["excluded_facet_ids"])
    engine_selection = _takeoff_engine_selection(op, surfaces["selected_facet_ids"], surfaces["excluded_facet_ids"])
    result = _compute(xml_text, engine_selection, header)
    scope = _shape_scope(result, WC.BASIS_ESTIMATING_TAKEOFF, surfaces["selected_facet_ids"])
    return _shape_result(objective=WC.OBJECTIVE_QUICK_ESTIMATE, operation=op, header=header,
                         engine_selection=engine_selection, result=result, scope=scope, surface_selection=surfaces,
                         selected_facet_ids=surfaces["selected_facet_ids"],
                         excluded_facet_ids=surfaces["excluded_facet_ids"], event_facet_ids=(),
                         adapter=dict(TAKEOFF_ADAPTER),
                         nodes=("N1 source", "N2 project", "N3 surfaces", "N4 takeoff adapter", "N5 compute",
                                "N6 shape"))


def _event_facet_ids(selection):
    out = set()
    for key, fields in _EVENT_FACET_KEYS:
        for row in selection.get(key, ()) or ():
            if isinstance(row, Mapping):
                for f in fields:
                    v = row.get(f)
                    if isinstance(v, str) and v.strip():
                        out.add(v.strip())
                        break
            elif isinstance(row, str) and row.strip():
                out.add(row.strip())
    for key, fields in _EVENT_MEMBER_KEYS:
        for row in selection.get(key, ()) or ():
            if isinstance(row, Mapping):
                for f in fields:
                    if row.get(f):
                        out.update(str(m) for m in row.get(f))
                        break
    return sorted(out, key=WC.id_sort_key)


def run_repair_analysis(xml_text, project_config, confirmed_selection) -> WC.WorkflowResult:
    ""


    geom = _require_xml(xml_text)
    if not isinstance(confirmed_selection, Mapping):
        _refuse("CONFIRMED_SELECTION_MALFORMED", f"confirmed_selection must be an object (the page-2 selection); got "
                f"{type(confirmed_selection).__name__}. An empty object means zero confirmed events.")
    second = [k for k in (_RS.PROJECT_CONFIG_KEY,) + tuple(_PC.LEGACY_MATERIAL_KEYS) if k in confirmed_selection]
    if second:
        _refuse("SECOND_MATERIAL_AUTHORITY", f"the confirmed selection carries {second}; the project_config argument "
                "is the ONE material authority. Remove them from the selection.")
    xml_keys = [k for k in XML_TEXT_KEYS if k in confirmed_selection]
    if xml_keys:
        _refuse("CONFIRMED_SELECTION_MALFORMED", f"the confirmed selection carries the measurement again ({xml_keys}); "
                "it is passed once, as xml_text.")
    try:
        excluded = sorted(_RS.excluded_facets(confirmed_selection), key=WC.id_sort_key)
    except TypeError as e:
        _refuse("CONFIRMED_SELECTION_MALFORMED", str(e))
    header = _validate_project(project_config, WC.OBJECTIVE_REPAIR_ANALYSIS, xml_text, geom, excluded)
    engine_selection = copy.deepcopy(dict(confirmed_selection))
    result = _compute(xml_text, engine_selection, header)
    scope = _shape_scope(result, WC.BASIS_CONFIRMED_REPAIR_SCOPE)
    return _shape_result(objective=WC.OBJECTIVE_REPAIR_ANALYSIS, operation=WC.REPAIR_ANALYSIS_OPERATION,
                         header=header, engine_selection=engine_selection, result=result, scope=scope,
                         surface_selection=None, selected_facet_ids=(), excluded_facet_ids=excluded,
                         event_facet_ids=_event_facet_ids(confirmed_selection), adapter=None,
                         nodes=("N1 source", "N2 project", "N5 compute", "N6 shape"))


def run_carrier_comparison(required_result, normalized_carrier_input) -> WC.ComparisonWorkflowResult:
    ""







    
    
    rtype = type(required_result)
    if rtype is not WC.WorkflowResult and not issubclass(rtype, WC.WorkflowResult):
        _refuse("REQUIRED_RESULT_INVALID", "run_carrier_comparison takes a COMPLETED WorkflowResult from "
                "run_quick_estimate or run_repair_analysis; a hand-built scope is not a completed result.")
    if not WC.is_issued(required_result):                                     
        _refuse("REQUIRED_RESULT_INVALID", "this WorkflowResult was not issued by run_quick_estimate or "
                "run_repair_analysis (it was built with the public constructor or make_workflow_result, or it is a "
                "subclass); a hand-built or relabelled result is not a completed required scope.")
    
    
    
    
    
    payload_json, engine = WC._verified_issued(required_result)                
    req = json.loads(payload_json)
    before = WC.fingerprint(req)                                              
    if req["objective"] not in WC.ENGINE_RUN_OBJECTIVES:
        _refuse("REQUIRED_RESULT_INVALID", f"a {req['objective']} result is not a required scope")
    engine_fp = req["receipt"]["engine_result_fingerprint"]
    scope = req["required_scope"] if req["objective"] == WC.OBJECTIVE_REPAIR_ANALYSIS else req["quantity_takeoff"]

    state, detail = _read_carrier(normalized_carrier_input)                  
    carrier_input = None
    if state is None:
        
        
        
        try:
            carrier_input = WC.canonical(detail)
        except WC.WorkflowRequestRefused:
            raise
        except (TypeError, ValueError) as e:
            state, detail = WC.COMPARISON_UNREADABLE, (
                f"the carrier input holds a value with no canonical form ({e}); every value must be text, a finite "
                "number, true/false, null, a list or an object — nothing was compared")
        except RecursionError:                                                
            state, detail = WC.COMPARISON_UNREADABLE, _TOO_DEEP
    if state is None:
        try:                                                                  
            _record(carrier_input)                                            
        except WC.WorkflowRequestRefused:
            raise
        except RecursionError:
            state, detail = WC.COMPARISON_UNREADABLE, _TOO_DEEP
        except (TypeError, ValueError, OverflowError) as e:
            state, detail = WC.COMPARISON_UNREADABLE, (
                f"the carrier input cannot be recorded ({_why(e)}): it holds an integer too large to be written or "
                "to be a number value; nothing was compared")
    if state is not None:
        carrier_input = None                                                  
    reason, summary, comparison, input_unmodified = (detail if state else None), None, None, None
    if req["status"] != WC.STATUS_COMPLETE:
        status = WC.COMPARISON_REQUIRED_UNRESOLVED
        if state is None:                    
            reason = ("the required side is UNRESOLVED (refused or held work; see its export_gate) — it is not a "
                      "complete scope, so it is not compared")
        
    elif state is not None:
        status = state
    else:
        status = None
        try:                                                                  
            
            summary = build_carrier_summary_from_manual_entry(WC.plain_copy(list(detail["rows"])),
                                                              WC.plain_copy(detail.get("verified_claim_info")))
        except WC.WorkflowRequestRefused:
            raise
        except RecursionError:
            status = state = WC.COMPARISON_UNREADABLE
            reason, summary, carrier_input = _TOO_DEEP, None, None
        except (ValueError, TypeError, KeyError, OverflowError) as e:         
            status, reason, summary = WC.COMPARISON_INVALID, _why(e), None    
        if status is None:
            
            
            
            try:
                _record(summary)
            except WC.WorkflowRequestRefused:
                raise
            except RecursionError:
                status = state = WC.COMPARISON_UNREADABLE
                reason, summary, carrier_input = _TOO_DEEP, None, None
            except (TypeError, ValueError, OverflowError) as e:
                status, summary = WC.COMPARISON_INVALID, None
                reason = (f"the carrier rows normalize to a value with no canonical form ({_why(e)}); a quantity must "
                          "be a finite number — text such as 'NaN' or 'Infinity', or a total that overflows, is "
                          "invalid; nothing was compared")
        if status is None:
            
            
            conflict = measurement_conflict(detail["rows"], req["source_record_id"])
            if conflict:
                status = WC.COMPARISON_NEEDS_STRUCTURE_MAPPING
                reason = ("the carrier rows were confirmed on another roof measurement; confirm them again for this one"
                          if conflict == "OTHER_MEASUREMENT" else
                          "the estimate review does not say which roof measurement it was made on; confirm it again for this one"
                          ) + ". Nothing was compared"
        if status is None and not carrier_lines_to_compare(summary):
            
            
            
            
            if summary.get("estimate_not_compared"):                      
                status = state = WC.COMPARISON_UNREADABLE
                reason, summary, carrier_input = ("an estimate was supplied, but no line of it was read and reviewed; nothing was compared "
                                                  "and nothing is concluded about it"), None, None
            elif not summary.get("reviewed_outside_scope"):
                status = WC.COMPARISON_INVALID
                reason = ("no carrier line to compare was given, and no completed review says that none applies; nothing was compared "
                          "and nothing is concluded about the estimate")
            elif carrier_record_problems(engine, summary):
                status = WC.COMPARISON_NEEDS_STRUCTURE_MAPPING
                reason = ("the estimate review names a structure that is not settled (unnamed, measured, or confirmed on another "
                          "roof); it has to be confirmed again before it can stand, and nothing was compared")
            else:
                status = WC.COMPARISON_REVIEWED_OUTSIDE_SCOPE
                reason = ("the estimate was reviewed line by line and none of its lines applies to this repair, so nothing is compared; "
                          "this is not a finding about the estimate")
        if status is None:
            engine_copy = engine                                               
            node, node_error, too_deep = None, None, False
            try:
                node = build_scope_comparison(engine_copy, summary)
            except WC.WorkflowRequestRefused:
                raise
            except RecursionError:
                too_deep = True
            except (KeyError, ValueError, TypeError, OverflowError) as e:
                
                
                
                node_error = _why(e)
            try:
                WC._trusted_engine(engine_copy)                               
                input_unmodified = WC.fingerprint(engine_copy) == engine_fp   
            except WC.WorkflowRequestRefused:                                 
                raise                                                         
            except _CARRIER_DATA_ERRORS as e:                                 
                raise WC.WorkflowIntegrityError("FRAME ARC-07a: the comparison node left the required scope it was "
                                                "handed with no canonical form; the comparison is discarded.") from e
            if not input_unmodified:
                raise WC.WorkflowIntegrityError("FRAME ARC-07a: the comparison node ALTERED the required scope it was "
                                                "handed; the comparison is discarded.")
            if too_deep:
                status = state = WC.COMPARISON_UNREADABLE
                reason, summary, carrier_input = _TOO_DEEP, None, None
            elif node_error is not None:
                status, comparison = WC.COMPARISON_INVALID, None
                reason = ("the comparison node could not use this carrier input (" + node_error + "); the carrier "
                          "side is not comparable as given")
            else:
                status = WC.NODE_STATUS_TO_COMPARISON.get(node.get("status"))
                if status is None:
                    raise WC.WorkflowIntegrityError(f"FRAME ARC-07a: the comparison node returned an unbounded status "
                                                    f"{node.get('status')!r}")
                try:
                    
                    
                    
                    comparison = WC.canonical(node)
                    _record(comparison)
                except WC.WorkflowRequestRefused:
                    raise
                except RecursionError:
                    status = state = WC.COMPARISON_UNREADABLE
                    reason, summary, carrier_input, comparison = _TOO_DEEP, None, None, None
                except (TypeError, ValueError, OverflowError) as e:
                    status, comparison = WC.COMPARISON_INVALID, None
                    reason = (f"the comparison of this carrier input has no canonical form ({_why(e)}); the carrier "
                              "side is not comparable as given")
                else:
                    
                    
                    
                    reason = node.get("reason")
    payload_after, _ = WC._verified_issued(required_result)                   
    if WC.fingerprint(json.loads(payload_after)) != before:
        raise WC.WorkflowIntegrityError("FRAME ARC-07a: the required result's payload changed during comparison")
    payload = {
        "contract_version": WC.WORKFLOW_CONTRACT_VERSION,
        "objective": WC.OBJECTIVE_CARRIER_COMPARISON,
        "comparison_status": status,
        "comparison_basis": scope["basis"],
        "required_objective": req["objective"],
        "required_fingerprint": before,
        "carrier_input_status": state or "READ",
        "carrier_input_reason": reason,
        "carrier_input": carrier_input,
        "carrier_summary": WC.canonical(summary) if summary is not None else None,
        "comparison": comparison,
        "receipt": {"contract_version": WC.WORKFLOW_CONTRACT_VERSION,
                    "nodes": ["N9 firewall (before)", "N7 carrier read", "N8 compare", "N9 firewall (after)"],
                    "carrier_normalizer": CARRIER_NORMALIZER, "comparison_entry": COMPARISON_ENTRY,
                    "required_engine_fingerprint": engine_fp,
                    "comparison_input_unmodified": input_unmodified},
    }
    try:
        result = WC.make_comparison_result(payload, required_result)
        result.fingerprint                                                    
        return result
    except RecursionError:
        
        
        
        payload.update(comparison_status=(WC.COMPARISON_REQUIRED_UNRESOLVED if req["status"] != WC.STATUS_COMPLETE
                                          else WC.COMPARISON_UNREADABLE),
                       carrier_input_status=WC.COMPARISON_UNREADABLE, carrier_input_reason=_TOO_DEEP,
                       carrier_input=None, carrier_summary=None, comparison=None)
        return WC.make_comparison_result(payload, required_result)
