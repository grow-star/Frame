#!/usr/bin/env python3
"""
workflow_nodes.py — FRAME ARC-07a: THREE OBJECTIVES AS COMPOSITIONS OF THE SAME NODES (headless engine API)
=========================================================================================================
    run_quick_estimate(xml_text, project_config, surface_selection, operation)   -> WorkflowResult
    run_repair_analysis(xml_text, project_config, confirmed_selection)           -> WorkflowResult
    run_carrier_comparison(required_result, normalized_carrier_input)            -> ComparisonWorkflowResult

THE NODES (each is one function below; the objectives only choose and order them):
    N1 source          _require_xml + parse_eagleview_geometry           the measurement, parsed once
    N2 project         _validate_project                                  project_config.validate_project_config,
                                                                          THE one ProjectConfig validator
    N3 surfaces        resolve_surface_selection                          quick only: selector -> parser facet ids
    N4 takeoff adapter _takeoff_engine_selection                          quick only: THE one translation of an
                                                                          explicit takeoff operation into the engine's
                                                                          existing input (see below)
    N5 compute         _compute -> workbench_seam.build_scope_from_ui_selection -> module2_assembly -> packages
                                                                          THE one engine; per-facet systems through
                                                                          project_config.carry_to_engine
    N6 shape           _shape_scope / _shape_result                       a read-only view of the engine's OWN result
                                                                          and its export gate (scope_export_gate)
    N7 carrier read    workflow_contract.classify_carrier_input +          today's carrier path, bounded states
                       manual_carrier_entry.build_carrier_summary_from_manual_entry
    N8 compare         comparison_caller.build_scope_comparison            on a COPY of the completed engine result
    N9 firewall        WorkflowResult.verify_integrity + fingerprints      before and after N7/N8 (r2: one snapshot)

    quick estimate    = N1 N2 N3 N4 N5 N6
    repair analysis   = N1 N2       N5 N6        (the confirmed selection is the seam's own input, unchanged)
    carrier comparison=                    N9 N7 N8 N9   (no N1-N5: it NEVER reads the measurement or runs geometry)

NOTHING HERE COMPUTES A ROOF. No coverage formula, no area, no geometry, no material rule, no normalizer, no report
arithmetic and no material name: every quantity is the engine's, every unit is the package's, every refusal is the
engine's or the package's own words. A workflow may validate, select, orchestrate and shape — nothing else.

THE TAKEOFF ADAPTER (N4), stated once. A quick estimate's `full_facet_replacement_takeoff` of facets S is computed by
the engine's EXISTING full-facet replacement rule, so it is handed to the engine as `replaced_facets = S` — the same
input page 2 sends when a user marks a facet replaced. That is the ONLY place the translation happens. The result is
never presented as a damage finding: objective quick_estimate, basis ESTIMATING_TAKEOFF, operation
full_facet_replacement_takeoff, every component SELECTED_TAKEOFF (or CONSEQUENTIAL_TO_SELECTION when the engine's
existing rules add work off the selection — e.g. a tie-in on the adjacent slope), no event facets, no required_scope.

OBJECTIVES. The engine is run with project_config.HEADLESS_WORKFLOW_OBJECTIVES — an isolated headless scope. The
browser's pages and saved claims still validate with SELECTABLE_JOB_OBJECTIVES (repair only), so nothing here makes a
page or a .wsclaim accept a quick-estimate project. Quick-mode SAVING IS NOT IMPLEMENTED: a saved claim declaring
quick_estimate is refused by the page-1 loader, exactly as before (fail closed).
"""
from __future__ import annotations

import copy
import json
from collections.abc import Mapping

import module1_service  # noqa: F401 — registers every installed roof-system package (as workbench_seam does)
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
# The keys of a confirmed (page-2 shaped) selection that NAME the facets of a confirmed event. Read only to report
# which facets the user's confirmed rows name (event_facet_ids); nothing is computed from them here.
_EVENT_FACET_KEYS = (("valley_intersections", ("face_id",)), ("single_valley_repairs", ("face_id",)),
                     ("multi_valley_facets", ("face_id",)), ("replaced_facets", ("face_id",)),
                     ("appurtenances", ("host_face_id", "host_facet_id")),
                     ("penetration_appurtenance_repairs", ("host_face_id",)),
                     ("user_appurtenance_repairs", ("host_face_id",)))
_EVENT_MEMBER_KEYS = (("notches", ("member_face_ids", "source_ids")), ("notch_repairs", ("member_face_ids",)))


def _refuse(code, msg):
    raise WC.WorkflowRequestRefused(code, msg)


# ------------------------------------------------------------------------------- the carrier boundary (r2, F-D/F-E)
# The DATA-ORIGIN refusals a carrier value can raise on the carrier path: a value with no canonical / JSON form
# (TypeError, ValueError), a quantity that overflows (OverflowError), an input nested too deeply or referring to itself
# (RecursionError). They are caught ONLY at the named seams of run_carrier_comparison, and only these four types — never
# a blanket catch. A WorkflowRequestRefused is a ValueError but a CALLER refusal: it is always re-raised. MemoryError,
# WorkflowIntegrityError and every other RuntimeError are not carrier-data refusals and propagate unchanged.
_CARRIER_DATA_ERRORS = (TypeError, ValueError, OverflowError, RecursionError)
_TOO_DEEP = ("the carrier input is nested too deeply, or refers to itself, to be read (RecursionError); nothing was "
             "compared")


def _why(e: BaseException, limit: int = 400) -> str:
    """'Type: message' for a carrier reason: bounded in length, and never a second failure while being written (the
    message of a KeyError on an int past the digit limit raises again when printed)."""
    try:
        text = f"{type(e).__name__}: {e}"
    except _CARRIER_DATA_ERRORS:
        text = type(e).__name__
    return text if len(text) <= limit else text[:limit] + "..."


def _record(value) -> None:
    """A carrier-derived value enters a comparison result only if it is WRITABLE (canonical JSON) and IDENTIFIABLE (a
    value-form fingerprint); otherwise the result itself, or its fingerprint, would be the next exception. (An int
    past the digit limit has no JSON; a JSON integer of a few hundred digits has no float value for the fingerprint.)"""
    WC.canonical_json(value)
    WC.fingerprint(value)


# ------------------------------------------------------- the carrier preflight (r3 F-G depth; ARC-07b N-7/N-10/N-11/N-12)
# A normalized carrier input must be ALREADY-PARSED, TREE-SHAPED, PLAIN JSON DATA — what json.loads and the browser's
# JavaScript-to-Python conversion produce: exact builtin dict (text keys only) and list; exact builtin str, int, float,
# bool and None leaves. It is checked FIRST, by one iterative walk with an explicit stack that never copies, never
# recurses, and never runs caller code: exact-type checks only (type(x) is dict, never isinstance), base-type access
# (dict.keys / dict.values on an exact dict; an exact list's own iteration), and container IDENTITY tracking.
# Refused (UNREADABLE, nothing read, copied, canonicalised, normalised or compared, nothing echoed):
#   * any other type anywhere — subclasses of dict / list / str / int, custom mappings or sequences, tuples, sets,
#     dataclasses, numpy values, bytes, locks, generators, arbitrary objects (N-10, N-12): their methods never run;
#   * an object key that is not text, e.g. {1: "a", "1": "b"} — no silent alias collision or lost field (N-7);
#   * the same container reached twice — a shared subtree (N-11: a 32-list Fibonacci DAG would expand to millions of
#     nodes) or a container inside itself;
#   * nesting deeper than the r3 rule (F-G): counting the carrier object as container 1, at most
#     CARRIER_MAX_CONTAINER_DEPTH = 500 nested containers; one more is refused. Keys are text, so add no depth.
# Root-level None / text / bytes are left to classify_carrier_input, which reports them exactly as before.
CARRIER_MAX_CONTAINER_DEPTH = 500
_TOO_DEEP_TO_READ = (f"the carrier input is nested too deeply, or refers to itself, to be read: containers nest more "
                     f"than {CARRIER_MAX_CONTAINER_DEPTH} deep (measured without copying it); nothing was compared")
_SHARED = ("the carrier input uses the same container in two places; plain JSON data is a tree, so it was refused "
           "before being read (measured without copying it); nothing was compared")


_TYPE_NAME = type.__dict__["__name__"]           # the builtin slot: a metaclass `__name__` property never runs


def _type_name(value) -> str:
    try:
        name = _TYPE_NAME.__get__(type(value))
    except Exception:                            # noqa: BLE001 — a name is only decoration for the reason text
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
    t = type(v)                                  # identity, never == (a metaclass cannot impersonate a builtin)
    return t is str or t is int or t is float or t is bool or v is None


def _carrier_shape_problem(value, limit: int = CARRIER_MAX_CONTAINER_DEPTH):
    """-> None when `value` is tree-shaped plain JSON data at most `limit` containers deep; otherwise the bounded
    reason it is not. Iterative; never copies, never recurses, never calls a method of the value."""
    t = type(value)
    if value is None or t is str or t is bytes or t is bytearray:
        return None                              # root-level scalars: classify_carrier_input decides, as before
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
            return _TOO_DEEP_TO_READ             # a container inside itself: its nesting has no end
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
            kids = list(v)                       # an EXACT list: its own iteration is the builtin one
        for c in reversed(kids):                 # reversed: the walk visits children in their stored order
            tc = type(c)
            if tc is dict or tc is list:
                stack.append((c, depth + 1, False))
            elif not _is_leaf(c):
                return _not_plain(c)
    return None


def _read_carrier(normalized_carrier_input):
    """N7a intake: classify the carrier side and take its private COPY. A value that cannot be copied at all (a lock,
    a generator, a memoryview) or is nested too deeply to copy is UNREADABLE — a bounded state, not an exception.
    (r3, F-G; ARC-07b) The plain-JSON preflight runs FIRST, without copying, recursing or running caller code: if it
    refuses, nothing else runs. It sits outside the try below, so nothing it might raise (MemoryError, a planted
    fault) becomes a carrier status."""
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


# ------------------------------------------------------------------------------------------------- N1 source
def _require_xml(xml_text):
    if not isinstance(xml_text, str) or not xml_text.strip():
        _refuse("MISSING_XML", "the measurement XML text is required (pass the EagleView XML exactly as received).")
    try:
        return parse_eagleview_geometry(xml_text)
    except Exception as e:                                         # noqa: BLE001 — the parser's own words
        _refuse("MISSING_XML", f"the measurement could not be read: {type(e).__name__}: {e}")


def _roof_ids(geom):
    return sorted((str(f) for f in geom.roof_faces), key=WC.id_sort_key)


# ------------------------------------------------------------------------------------------------ N2 project
def _validate_project(project_config, objective, xml_text, geom, excluded):
    """THE ProjectConfig validator (project_config.validate_project_config) with the headless objective scope, plus
    the objective match: a quick estimate runs only on a project declared quick_estimate, a repair analysis only on
    one declared repair_analysis — neither is disguised as the other."""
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


# ----------------------------------------------------------------------------------------------- N3 surfaces
def resolve_surface_selection(geom, surface_selection) -> dict:
    """Validate a quick-estimate selector (workflow_contract.validate_surface_selection) and resolve it to the
    PARSER's roof facet ids, naturally ordered. Facets: exactly those ids. Structures: the parser's facet->structure
    map. Whole roof: every roof facet. Excluded facets: an explicit facet selection of one is a CONFLICT (refused);
    a structure / whole-roof expansion omits it and reports it. Returns the normalized selector plus
    selected_facet_ids and omitted_excluded_facet_ids."""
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


# ------------------------------------------------------------------------------------------ N4 takeoff adapter
def _takeoff_engine_selection(operation, selected_facet_ids, excluded_facet_ids) -> dict:
    """THE ONE translation of an explicit takeoff operation into the engine's existing input (module docstring)."""
    if operation != WC.OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF:          # validate_operation ran; belt and braces
        _refuse("OPERATION_UNSUPPORTED", f"no engine adapter exists for {operation!r}")
    sel = {TAKEOFF_ADAPTER["engine_input_key"]: [{"face_id": f} for f in selected_facet_ids]}
    if excluded_facet_ids:
        sel[_RS.EXCLUDED_FACETS_KEY] = list(excluded_facet_ids)
    return sel


# ------------------------------------------------------------------------------------------------ N5 compute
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
    except Exception as e:                                          # noqa: BLE001 — the engine's own named stop
        _refuse("ENGINE_REFUSED", f"the engine refused this computation — {type(e).__name__}: {e}")


# ------------------------------------------------------------------------------------------------- N6 shape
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
    """A read-only VIEW of the engine's own result — every number is the engine's, in the package's own unit."""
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
    return WC._workflow_issuer()(payload, result)        # (ARC-07b, F-C) ISSUED: sealed over its payload


# ------------------------------------------------------------------------------------------- the objectives
def run_quick_estimate(xml_text, project_config, surface_selection, operation) -> WC.WorkflowResult:
    """QUICK ESTIMATE = N1 N2 N3 N4 N5 N6: an UNPRICED quantity takeoff of explicitly chosen roof surfaces under an
    explicitly named takeoff operation. Needs no damage event and no carrier input, and reads none."""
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
    """REPAIR ANALYSIS = N1 N2 N5 N6: the user's CONFIRMED events (the page-2 selection shape the seam already reads,
    passed through unchanged) on each facet's own package. Zero events is a legitimate EMPTY result, never a
    whole-roof takeoff. Reads no carrier input."""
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
    """CARRIER COMPARISON = N9 N7 N8 N9 over a COMPLETED quick-estimate or repair-analysis result. It never reads the
    measurement and never runs geometry or the engine. The required result is verified before and after; the
    comparison node is handed a COPY of its engine result. A missing / unreadable / invalid carrier side makes the
    COMPARISON unavailable — the required result is returned unchanged (the same object).
    (ARC-07b r3, QA-F-I) That copy is the DETACHED snapshot _verified_issued builds and verifies (FRAME's own walk; no
    copy.deepcopy, so the public copyreg registry is never consulted) BEFORE the carrier is read; the node gets that
    snapshot and nothing is read from the required result again until the after-check, which re-verifies the snapshot
    (structure and fingerprint) and the result itself."""
    # (ARC-07b r2, F-C) decided by type() identity (issubclass of the exact type works on the type's MRO slot), never
    # isinstance(): isinstance() falls back to the object's own __class__, which a caller object can compute.
    rtype = type(required_result)
    if rtype is not WC.WorkflowResult and not issubclass(rtype, WC.WorkflowResult):
        _refuse("REQUIRED_RESULT_INVALID", "run_carrier_comparison takes a COMPLETED WorkflowResult from "
                "run_quick_estimate or run_repair_analysis; a hand-built scope is not a completed result.")
    if not WC.is_issued(required_result):                                     # (ARC-07b, F-C) provenance first
        _refuse("REQUIRED_RESULT_INVALID", "this WorkflowResult was not issued by run_quick_estimate or "
                "run_repair_analysis (it was built with the public constructor or make_workflow_result, or it is a "
                "subclass); a hand-built or relabelled result is not a completed required scope.")
    # (ARC-07b r2, F-C) ONE verified snapshot: the exact payload text and the engine object that were verified are the
    # ones every later step uses — nothing is read from the result again until the after-check (r1 re-read both, and
    # judged them through the values' own methods).
    # (ARC-07b r3, QA-F-I) `engine` is a DETACHED copy, built and verified (structure + sealed fingerprint) here, before
    # the carrier is read: any failure is a WorkflowIntegrityError before intake, normalizer and node.
    payload_json, engine = WC._verified_issued(required_result)                # N9: as issued, unchanged since
    req = json.loads(payload_json)
    before = WC.fingerprint(req)                                              # == required_result.fingerprint
    if req["objective"] not in WC.ENGINE_RUN_OBJECTIVES:
        _refuse("REQUIRED_RESULT_INVALID", f"a {req['objective']} result is not a required scope")
    engine_fp = req["receipt"]["engine_result_fingerprint"]
    scope = req["required_scope"] if req["objective"] == WC.OBJECTIVE_REPAIR_ANALYSIS else req["quantity_takeoff"]

    state, detail = _read_carrier(normalized_carrier_input)                  # N7a: bounded read of the carrier side
    carrier_input = None
    if state is None:
        # N7a (r1, independent QA F-A): the carrier's canonical form IS its entry boundary. A value with no canonical
        # form (bytes, a non-finite number, an arbitrary object — anywhere in the input) makes the carrier UNREADABLE:
        # a bounded state, never an exception and never a silent zero. Only canonical()'s own refusals are caught here.
        try:
            carrier_input = WC.canonical(detail)
        except WC.WorkflowRequestRefused:
            raise
        except (TypeError, ValueError) as e:
            state, detail = WC.COMPARISON_UNREADABLE, (
                f"the carrier input holds a value with no canonical form ({e}); every value must be text, a finite "
                "number, true/false, null, a list or an object — nothing was compared")
        except RecursionError:                                                # (r2, F-E) a cycle / too deep
            state, detail = WC.COMPARISON_UNREADABLE, _TOO_DEEP
    if state is None:
        try:                                                                  # (r2, F-E) and it must be RECORDABLE:
            _record(carrier_input)                                            # writable as JSON, with a fingerprint
        except WC.WorkflowRequestRefused:
            raise
        except RecursionError:
            state, detail = WC.COMPARISON_UNREADABLE, _TOO_DEEP
        except (TypeError, ValueError, OverflowError) as e:
            state, detail = WC.COMPARISON_UNREADABLE, (
                f"the carrier input cannot be recorded ({_why(e)}): it holds an integer too large to be written or "
                "to be a number value; nothing was compared")
    if state is not None:
        carrier_input = None                                                  # a bounded carrier echoes nothing
    reason, summary, comparison, input_unmodified = (detail if state else None), None, None, None
    if req["status"] != WC.STATUS_COMPLETE:
        status = WC.COMPARISON_REQUIRED_UNRESOLVED
        if state is None:                    # a READ carrier: the reason explains why it was not compared (as in r0)
            reason = ("the required side is UNRESOLVED (refused or held work; see its export_gate) — it is not a "
                      "complete scope, so it is not compared")
        # (r1) a carrier in a bounded state keeps ITS reason, so carrier_input_status and carrier_input_reason agree
    elif state is not None:
        status = state
    else:
        status = None
        try:                                                                  # N7b: today's normalizer
            # (ARC-07b r1, N-9) caller-independent copies of the (plain, preflight-checked) carrier side
            summary = build_carrier_summary_from_manual_entry(WC.plain_copy(list(detail["rows"])),
                                                              WC.plain_copy(detail.get("verified_claim_info")))
        except WC.WorkflowRequestRefused:
            raise
        except RecursionError:
            status = state = WC.COMPARISON_UNREADABLE
            reason, summary, carrier_input = _TOO_DEEP, None, None
        except (ValueError, TypeError, KeyError, OverflowError) as e:         # (r2, F-D) + OverflowError: a JSON
            status, reason, summary = WC.COMPARISON_INVALID, _why(e), None    # integer too large for a float
        if status is None:
            # N7b' (r2, independent QA F-D): what the normalizer made must itself have a canonical, writable form. A
            # quantity given as the TEXT "NaN" / "Infinity" / "1e400", or finite quantities whose sum overflows, become
            # non-finite numbers here: the carrier is INVALID and the comparison node never runs.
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
            # FRAME IMPFIX6: rows that name another measurement, or a review that names none, were not confirmed for this roof as far as
            # anyone can tell. The same building ids and facet counts do not settle it. Held, never compared and never called reviewed.
            conflict = measurement_conflict(detail["rows"], req["source_record_id"])
            if conflict:
                status = WC.COMPARISON_NEEDS_STRUCTURE_MAPPING
                reason = ("the carrier rows were confirmed on another roof measurement; confirm them again for this one"
                          if conflict == "OTHER_MEASUREMENT" else
                          "the estimate review does not say which roof measurement it was made on; confirm it again for this one"
                          ) + ". Nothing was compared"
        if status is None and not carrier_lines_to_compare(summary):
            # FRAME IMPFIX5 (F05): with no carrier line to compare, the node would call every required item missing. That is a finding
            # nobody made. The required result is returned untouched and nothing is compared.
            # FRAME IMPFIX6 (D1): three different answers. A completed review of THIS measurement has its own status; one with an open
            # question about a structure is unresolved; no review at all is an input that cannot be used.
            if summary.get("estimate_not_compared"):                      # FRAME IMPFIX6 (R07): an estimate exists; it was not read or reviewed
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
            engine_copy = engine                                               # N8 on the verified, DETACHED copy (r3)
            node, node_error, too_deep = None, None, False
            try:
                node = build_scope_comparison(engine_copy, summary)
            except WC.WorkflowRequestRefused:
                raise
            except RecursionError:
                too_deep = True
            except (KeyError, ValueError, TypeError, OverflowError) as e:
                # The normalizer accepted a row the comparison node cannot use (e.g. an Excluded manual row carries
                # no exclusion reason — page 3 sends Approved rows only). The CARRIER side is not comparable; the
                # required side is untouched. Bounded, named — never a crash that takes the required result with it.
                node_error = _why(e)
            try:
                WC._trusted_engine(engine_copy)                               # (r3) the copy the node was handed is still
                input_unmodified = WC.fingerprint(engine_copy) == engine_fp   # the issued representation (never a view)
            except WC.WorkflowRequestRefused:                                 # (ARC-07b, N-6) a caller refusal is
                raise                                                         # never re-labelled as integrity
            except _CARRIER_DATA_ERRORS as e:                                 # (r2) never a carrier status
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
                    # N8' (r2, F-D): the node's output, too. Its status is bounded (checked above — an unbounded
                    # status stays an integrity error) and its input was canonical, so a refusal here is carrier
                    # arithmetic gone non-finite: INVALID, with no comparison.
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
                    # FRAME IMPFIX12: COMPARED is a processing status: the comparison step ran on a usable input. Whether anything was
                    # compared is `comparison.scope_comparison.comparison_basis`; the reason says so in words, and stays None when
                    # every selected building was compared, no line is held and the estimate was fully read.
                    reason = node.get("reason")
    payload_after, _ = WC._verified_issued(required_result)                   # N9: still unchanged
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
        result.fingerprint                                                    # its identity is computable, too
        return result
    except RecursionError:
        # N9' (r2, F-E): a carrier that fit every seam above can still be a few frames too deep for the result
        # envelope. The same bounded UNREADABLE state, with every carrier-derived field cleared. (Nothing else is
        # caught: each carrier-derived part was already recorded above, so any other refusal is a defect.)
        payload.update(comparison_status=(WC.COMPARISON_REQUIRED_UNRESOLVED if req["status"] != WC.STATUS_COMPLETE
                                          else WC.COMPARISON_UNREADABLE),
                       carrier_input_status=WC.COMPARISON_UNREADABLE, carrier_input_reason=_TOO_DEEP,
                       carrier_input=None, carrier_summary=None, comparison=None)
        return WC.make_comparison_result(payload, required_result)
