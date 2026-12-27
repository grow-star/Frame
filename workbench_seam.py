#!/usr/bin/env python3
# CHANGELOG 2026-07-04: notch valley_ids threaded from UI; fallback preserves anchor 3691.
"""Layer 3 Piece A: headless Workbench UI -> frozen engine seam.

This module intentionally contains no UI, browser, diagram, geometry math, or
scope math.  It only translates a Workbench-style selection payload into the
existing engine confirmation payload, then delegates all calculation to the
frozen Module 2 assembly engine.
"""

from __future__ import annotations

from typing import Any, Mapping, MutableMapping

from candidate_display import confirmed_candidates_from_selection
from confirmation_builder import build_confirmation_from_selections
from confirmation_builder import classify_valley_id, classify_valley_id_list, valley_id_text   # FRAME WS03j4 (Director v2.433 A)
from confirmation_builder import ConfirmationValidationError   # FRAME WS03j5 (Director v2.436 B): named refusals
from eagleview_geometry_parser import EagleViewGeometry, parse_eagleview_geometry
from module2_assembly import RoofAssemblyResult, assemble_full_roof_scope
from roof_systems import roof_system_keys, validate_roof_system_selection   # FRAME v104a: the per-facet system contract
from roof_systems import PROJECT_CONFIG_KEY   # FRAME ARC-03a: a schema_version 1 project's header rides under this key


XML_TEXT_KEYS = ("xml_text", "_xml_text", "eagleview_xml", "source_xml")


def build_scope_from_ui_selection(geom: EagleViewGeometry | str, ui_selection: Mapping[str, Any] | None, *,
                                  allowed_objectives=None) -> RoofAssemblyResult:
    """Return the frozen engine's assembled scope for a UI selection.

    Parameters
    ----------
    geom:
        Either parsed EagleView geometry or the EagleView XML text.  The seam
        needs parsed geometry for candidate translation and XML text for the
        existing assembly function, so a parsed geometry call must include the
        source XML under one of XML_TEXT_KEYS in ``ui_selection``.
    ui_selection:
        Additive per-intersection Workbench selection. Empty/None means nothing
        selected and is valid.

    The function computes no scope or geometry quantities. All confirmed routing
    is delegated to candidate_display.py and confirmation_builder.py; all scope
    quantities are delegated to module2_assembly.py.

    allowed_objectives (FRAME ARC-07a, keyword only): passed to project_config.carry_to_engine for a schema_version 1
    project. None — every existing caller, the bridge and the pages — keeps the browser's objectives exactly; only the
    headless workflow layer passes project_config.HEADLESS_WORKFLOW_OBJECTIVES.
    """
    selection: Mapping[str, Any] = ui_selection or {}
    # FRAME WS03j8 (Director v2.442 D): FRAME's internal records (valley references, claim origin) are never taken from a caller
    from module2_assembly import refuse_caller_internal_records, engine_records, EngineOrigin
    refuse_caller_internal_records(selection, caller=True)
    parsed_geom, xml_text = _resolve_geometry_and_xml(geom, selection)

    # FRAME WS03j6 (Director v2.438 B, I3): the shape is read ONCE, by module2_assembly.confirmed_selection_shape (a confirmed payload
    # missing one of its five keys used to fall into the page conversion and lose every repair behind an open export gate)
    from module2_assembly import confirmed_selection_shape, confirmed_row_claim_flags, SLOPE_VALLEY_REFERENCES_KEY
    _confirmed = confirmed_selection_shape(selection)
    _page_shape = _confirmed is None
    if _page_shape:
        engine_selection = _selection_for_candidate_display(selection)
    else:
        # the confirmed shape's own claim authority is selected_valley_ids: a row's disagreeing or unreadable claim flag is held
        # here, before candidate translation drops the flag (the engine applies the same check on the direct route)
        engine_selection, _flag_holds = confirmed_row_claim_flags(_confirmed)
        if _flag_holds:
            engine_selection = {**dict(engine_selection), SLOPE_VALLEY_REFERENCES_KEY:
                                engine_records(list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ()) + _flag_holds)}
    engine_selection = _validate_valley_fields(parsed_geom, engine_selection)   # FRAME WS03j4 (Director v2.433 A): both shapes
    if _page_shape:
        engine_selection = _claim_merged_slope_valleys(parsed_geom, engine_selection)   # FRAME WS03j (Director v2.425 A1)
    else:
        # FRAME WS03j6 (Director v2.438 C): an unresolved valley reference on a roof facet is isolated (held by name) on this shape too
        _prior = list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ())
        engine_selection, _urefs = _unresolved_member_valley_picks(parsed_geom, engine_selection)
        if _urefs:
            engine_selection = {**dict(engine_selection), SLOPE_VALLEY_REFERENCES_KEY: engine_records(_prior + _urefs)}
    # FRAME WS03j10 (Director v2.446 R4): the markers are carried below, not through candidate display (which refuses them)
    confirmed_candidates = confirmed_candidates_from_selection(
        parsed_geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed_selection = build_confirmation_from_selections(confirmed_candidates, geom=parsed_geom)
    # FRAME WS03j2 (Director v2.429 D4): the merged-slope valley references ride past the candidate allowlists, like the
    # user-defined appurtenances below; the engine's canonical selection reads them and removes the key.
    _vrefs = list(engine_selection.get("slope_valley_references", ()) or ())
    if _vrefs:
        confirmed_selection = {**dict(confirmed_selection), "slope_valley_references": engine_records(_vrefs)}
    # User-defined appurtenances carve directly in the assembly engine (no candidate translation),
    # so they are carried onto the confirmed selection rather than through candidate_display.
    user_rows = list(engine_selection.get("user_appurtenance_repairs", ()))
    if user_rows:
        confirmed_selection = {**dict(confirmed_selection), "user_appurtenance_repairs": user_rows}
    # PATH B: user-confirmed pitch-transition repair events ride onto the confirmed selection the
    # same way. Each row is {edge_id, exposed, damaged}; the engine (transition_events) requires
    # BOTH assertions to be explicitly True, so the gate cannot be bypassed by the payload.
    transition_rows = [dict(r) for r in (selection.get("transition_repairs", ()) or ())]
    if transition_rows:
        confirmed_selection = {**dict(confirmed_selection), "transition_repairs": transition_rows}
    # Facets the user asserted are 2-story. STEEP is derived from geometry and needs no payload;
    # HIGH-SLOPE is a HEIGHT charge that the roof geometry cannot possibly tell us.
    high_slope_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r), "high": True}
                       for r in (selection.get("high_slope_facets", ()) or ())]
    if high_slope_rows:
        confirmed_selection = {**dict(confirmed_selection), "high_slope_facets": high_slope_rows}
    # Ridge vents: a MATERIAL item on an already-in-scope ridge run, never a repair event.
    ridge_vent_rows = [dict(r) for r in (selection.get("ridge_vents", ()) or ()) if isinstance(r, dict)]
    if ridge_vent_rows:
        confirmed_selection = {**dict(confirmed_selection), "ridge_vents": ridge_vent_rows}
    # FRAME AP-04b r2: the vent-pipe rain cap / cap + collar — a MATERIAL item on a 6 in / 8 in pipe jack's own marker,
    # chosen whether or not the jack itself is replaced, never geometry. Carried as rows exactly like ridge_vents, so the
    # three geometry whitelists are untouched; module2_assembly validates every row against the roof and the confirmed
    # markers before anything is billed. A row that is not a record is refused here, never dropped.
    if "appurtenance_components" in selection:
        _comp = selection.get("appurtenance_components")
        if not isinstance(_comp, (list, tuple)) or any(not isinstance(r, Mapping) for r in _comp):
            raise TypeError("appurtenance_components must be a list of records")
        if _comp:
            confirmed_selection = {**dict(confirmed_selection),
                                   "appurtenance_components": [dict(r) for r in _comp]}
    # FRAME AP-04c r1: the chimney-top parts — MATERIAL items on a chimney's own marker, chosen whether or not its flashing
    # is repaired, never geometry. Carried as rows exactly like the rain caps; module2_assembly validates every row (and
    # every linked chimney's rows together) against the roof and the confirmed markers before anything is billed. A row
    # that is not a record is refused here, never dropped.
    if "chimney_top_components" in selection:
        _ctc = selection.get("chimney_top_components")
        if not isinstance(_ctc, (list, tuple)) or any(not isinstance(r, Mapping) for r in _ctc):
            raise TypeError("chimney_top_components must be a list of records")
        if _ctc:
            confirmed_selection = {**dict(confirmed_selection),
                                   "chimney_top_components": [dict(r) for r in _ctc]}
    # FRAME MB-01b R4a r1: the estimator's confirmed combined repair patches (Owner field ruling MB-01 Q6) — one record per
    # confirmed rectangle on one facet, naming its members. Carried as rows exactly like the chimney-top parts; module2_assembly
    # validates every row against the roof and the confirmed appurtenances (validated_repair_patch_clusters) before anything
    # is billed. A row that is not a record is refused here, never dropped.
    if "repair_patch_clusters" in selection:
        _rpc = selection.get("repair_patch_clusters")
        if not isinstance(_rpc, (list, tuple)) or any(not isinstance(r, Mapping) for r in _rpc):
            raise TypeError("repair_patch_clusters must be a list of records")
        if _rpc:
            confirmed_selection = {**dict(confirmed_selection),
                                   "repair_patch_clusters": [dict(r) for r in _rpc]}
    # FRAME MB-01b R4b r1: the estimator's field repairs and field-repair decisions (Owner field ruling MB-01 Q2) — one record
    # per confirmed damage rectangle / per decision on one facet. Carried as rows exactly like the combined patches;
    # module2_assembly validates every row against the roof (_fr_validate_rows / _fr_validate_groups) before anything is
    # billed. A key that is present is never dropped: a row that is not a record is refused here.
    for _frk in ("field_repairs", "field_repair_groups"):
        if _frk in selection:
            _frv = selection.get(_frk)
            if not isinstance(_frv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _frv):
                raise TypeError(f"{_frk} must be a list of records")
            if _frv:
                confirmed_selection = {**dict(confirmed_selection), _frk: [dict(r) for r in _frv]}
    # FRAME MB-01b OS-LOCAL r1: the estimator's localized pitch-break repairs (Owner Q2 / Q3, OD-R3-1L, OD-R3-1W A1) — the optional
    # event record of the Add Field Repair workflow, carried exactly like the field repairs; module2_assembly validates every row
    # (_lt_validate_rows) before anything is billed. A key that is present is never dropped.
    if "localized_transition_repairs" in selection:
        _ltv = selection.get("localized_transition_repairs")
        if not isinstance(_ltv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _ltv):
            raise TypeError("localized_transition_repairs must be a list of records")
        if _ltv:
            confirmed_selection = {**dict(confirmed_selection), "localized_transition_repairs": [dict(r) for r in _ltv]}
    # FRAME MB-01c / Q8-A r1: the shared low-slope component records and their canonical marker inventory (r1b §2.2; Director C2),
    # carried exactly like the localized repairs; module2_assembly validates both before anything is recorded or billed. A key that
    # is present is never dropped, and a non-list is refused here.
    for _lsk in ("low_slope_components", "low_slope_marker_inventory"):
        if _lsk in selection:
            _lsv = selection.get(_lsk)
            if not isinstance(_lsv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _lsv):
                raise TypeError(f"{_lsk} must be a list of records")
            if _lsv:
                confirmed_selection = {**dict(confirmed_selection), _lsk: [dict(r) for r in _lsv]}
    # FRAME MB-01b R5a r1: the estimator's wall-run answers (Owner field ruling MB-01 Q1, R5a rulings Q-R5-1 / Q-R5-2) — one
    # record per answered wall run. Carried as rows exactly like the field repairs; module2_assembly validates every row
    # against the engine's own wall-run inventory before anything is billed. A key that is present is never dropped.
    if "wall_runs" in selection:
        _wrv = selection.get("wall_runs")
        if not isinstance(_wrv, (list, tuple)) or any(not isinstance(r, Mapping) for r in _wrv):
            raise TypeError("wall_runs must be a list of records")
        if _wrv:
            confirmed_selection = {**dict(confirmed_selection), "wall_runs": [dict(r) for r in _wrv]}
    # FRAME MB-01b Q4-EDGE r1: the estimator's confirmed application methods (one record per facet; a group edit on page 2 writes
    # one record per facet, so there is exactly one effective assignment per host) and edge-assembly answers (one record per
    # eave / rake run). Carried as rows exactly like the wall-run answers; module2_assembly validates every row against the
    # engine's own edge-run inventory before anything is billed. A key that is present is never dropped.
    # FRAME MB-01b Q2-VALLEY r1: the estimator's valley-assembly answers (one record per physical valley run), carried the same way.
    # FRAME MB-01b Q5-LAYERS r1: the estimator's layer-stack assignments (one group answer for many facets, per-facet overrides),
    # carried the same way; module2_assembly validates every record against the roof before anything is recorded or billed.
    for _q4k in ("application_methods", "edge_assemblies", "valley_assemblies", "layer_stacks"):
        if _q4k in selection:
            _q4v = selection.get(_q4k)
            if not isinstance(_q4v, (list, tuple)) or any(not isinstance(r, Mapping) for r in _q4v):
                raise TypeError(f"{_q4k} must be a list of records")
            if _q4v:
                confirmed_selection = {**dict(confirmed_selection), _q4k: [dict(r) for r in _q4v]}
    # v61 full slope replacement: a neutral stored fact "this facet is a replacement" (comparison vs
    # repair-scope wording is decided in the report on page 3, so page 2 stays mode-neutral). Carried
    # onto the confirmed selection exactly like ridge_vents / high_slope_facets.
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in (selection.get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed_selection = {**dict(confirmed_selection), "replaced_facets": replaced_rows}
    # v71 DEFECT 3: eave ICE & WATER assertion (page 2 checkboxes) and the measured soffit depth
    # (page 1). Neutral stored facts carried onto the confirmed selection exactly like the rows above;
    # the engine fires eave IWS only when code and/or existing is asserted on exposed eaves.
    _eave_iws = selection.get("eave_iws")
    if isinstance(_eave_iws, Mapping) and (_eave_iws.get("code") or _eave_iws.get("existing")):
        confirmed_selection = {**dict(confirmed_selection),
                               "eave_iws": {"code": bool(_eave_iws.get("code")),
                                            "existing": bool(_eave_iws.get("existing"))}}
    if selection.get("soffit_depth_in") not in (None, ""):
        confirmed_selection = {**dict(confirmed_selection),
                               "soffit_depth_in": float(selection["soffit_depth_in"])}
    if PROJECT_CONFIG_KEY in selection:
        # FRAME ARC-03a — A SCHEMA_VERSION 1 PROJECT. Its declared configuration is validated in full against THIS
        # roof (record id, parser facets/structures, profiles through each package's resolver, exclusions, every
        # in-scope facet declared) and carried onto the confirmed selection by the ONE shared carry. No legacy
        # material key is read; a selection that sends one too is refused.
        import module1_service  # noqa: F401 — registers every installed roof-system package (its registration site)
        from project_config import carry_to_engine
        validate_roof_system_selection(roof_system_keys(selection), parsed_geom.roof_faces)   # one authority; exclusions
        confirmed_selection = {**dict(confirmed_selection),
                               **carry_to_engine(selection, xml_text=xml_text, geometry=parsed_geom,
                                                 allowed_objectives=allowed_objectives)}
        return assemble_full_roof_scope(xml_text, confirmed_selection)
    shake_measurements = selection.get("shake_measurements") or selection.get("shakeMeasurements") or selection.get("shake_profile")
    if shake_measurements:
        confirmed_selection = {**dict(confirmed_selection), "shake_measurements": shake_measurements}
    # FRAME v104a: the claim's roof system — predominant_system_id + facet_systems (exceptions only) — rides onto the
    # confirmed selection exactly as given, and is validated against THIS roof's facets. NOTHING READS IT TO DECIDE
    # SCOPE (v104b dispatches on it). A selection declaring neither key is untouched, so every claim renders as before.
    _systems = roof_system_keys(selection)
    if _systems:
        validate_roof_system_selection(_systems, parsed_geom.roof_faces)
        confirmed_selection = {**dict(confirmed_selection), **_systems}
    return assemble_full_roof_scope(xml_text, confirmed_selection)


def _claim_merged_slope_valleys(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]) -> Mapping[str, Any]:
    """FRAME WS03j (Director v2.425 A1): a valley picked on a merged slope reaches the engine as that slope's notch row — page 2
    sends no valley_intersections claim for it — so its valley length claim was lost (no valley metal, no valley ice & water).
    Each notch row's valley ids are kept ONLY when they are VALLEY lines bordering the row's own members (a stale, unknown or
    non-valley id is never forwarded), duplicates are dropped, and each surviving valley is claimed in selected_valley_ids
    once (a valley shared with another slope is still claimed once: the engine's claim-once rule decides who bills it).
    FRAME WS03j2 (Director v2.429 D4): what the row NAMED is no longer lost on the way. Every row is recorded under
    module2_assembly.SLOPE_VALLEY_REFERENCES_KEY — whether it named its valleys and, by name, every named id that is not a valley
    of its members — so an explicit stale, unknown or empty reference becomes the engine's named hold instead of the unnamed
    fallback. A merged-slope member's own valley pick naming such an id is recorded the same way (and kept out of the candidate
    lookup, which had no valley to find and stopped with an unnamed error).
    FRAME WS03j3 (Director v2.431 A/B): a slope-keyed record could not tell several rows on one slope apart (the last row's record
    replaced the others'), so each row now carries its own named list onward (each id once, unresolved ids and an empty list
    included) and the engine judges every row by itself; only the member-pick references remain recorded here. The claim in
    selected_valley_ids is unchanged: only a row's valid valleys, once."""
    from module2_assembly import SLOPE_VALLEY_REFERENCES_KEY, engine_records
    rows = list(engine_selection.get("notch_repairs", ()) or ())
    prior_refs = list(engine_selection.get(SLOPE_VALLEY_REFERENCES_KEY, ()) or ())   # FRAME WS03j4: validation holds kept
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
            # FRAME WS03j3 (Director v2.431 A): the row carries its OWN named list onward (once each, unresolved ids included,
            # an empty list kept), so the engine judges each row by itself; only its valid valleys are claimed below
            new["valley_ids"] = named
        out_rows.append(new)
        for v in (vids if "valley_ids" in row else []):
            if v not in claimed:
                claimed.append(v)
    return {**dict(engine_selection), "notch_repairs": out_rows, "selected_valley_ids": claimed,
            **({SLOPE_VALLEY_REFERENCES_KEY: engine_records(refs)} if refs else {})}


def _unresolved_member_valley_picks(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]):
    """FRAME WS03j2 (Director v2.429 D4) / WS03j6 (C): (selection, references). A roof facet's own valley pick (single or
    multi; a merged-slope member or not) naming an id that is not a VALLEY line of that facet is taken out of the candidate lookup — which had no valley to
    find and stopped with an unnamed error — and returned by name as a reference for the engine's named hold; its valid ids
    are kept. Picks on facets outside any merged slope, and every valid pick, are returned untouched (the same objects)."""
    from module2_assembly import emit_merged_slope_candidates
    refs = []
    # FRAME WS03j6 (Director v2.438 C): every ROOF FACET of the report, not only merged-slope members - a single facet's stale,
    # non-valley or wrong-side reference is held by name on that facet (the engine words what the id is) instead of refusing the
    # whole request. A facet id that is not a roof facet of this report is not taken out: it keeps its strict named refusal.
    members_any = {str(f) for f in geom.roof_faces}
    def _face_valleys(f):
        face = geom.faces.get(str(f))
        return [str(l) for l in (face.line_ids if face is not None else ())
                if geom.lines.get(l) is not None and str(geom.lines[l].type).upper() == "VALLEY"]
    drop_claims = set()
    rejected = []          # FRAME WS03j7 (Director v2.440 A): (facet, REAL valley) of each rejected pick - its claim needs other authority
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
    # FRAME WS03j7 (Director v2.440 A): a rejected pick contributes no claim; the claim on its real valley survives only on independent
    # authority (module2_assembly.claim_authority_after_rejection - one rule for every route)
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
    """Normalize display-shaped UI clicks into the engine confirmation shape.

    The candidate-display helper already accepts the five-collection pipeline
    shape, so that shape is passed through unchanged. Display-shaped valley
    intersections are grouped by facet here to preserve the required
    one-facet/one-candidate behavior. Valley LF selection is explicit:
    rows may set claim_valley_lf/include_valley_lf/select_valley_lf true, or
    callers may pass selected_valley_ids directly. This avoids treating
    multi-valley boundary lines as automatically claimed valley-LF scope.
    """
    # FRAME WS03j6 (Director v2.438 B): a confirmed selection (ANY of its repair collections present) passes through with its absent
    # keys read as empty (module2_assembly.confirmed_selection_shape, the one reading); transition_repairs (if any) ride along
    # untouched. The exposed+damaged gate is enforced downstream in transition_events.
    from module2_assembly import confirmed_selection_shape, engine_records, EngineOrigin
    _confirmed = confirmed_selection_shape(selection)
    if _confirmed is not None:
        return _confirmed

    face_to_valleys: dict[str, list[str]] = {}
    face_options: dict[str, dict[str, Any]] = {}
    malformed_refs: list[dict[str, Any]] = []
    # FRAME WS03j7 (B): a page-shaped collection that is present must be a list of records (null was a raw TypeError)
    for _pk in ("valley_intersections", "appurtenances", "notches"):
        if _pk in selection and not isinstance(selection.get(_pk), (list, tuple)):
            raise TypeError(f"{_pk} must be a list of records")
    # FRAME WS03j4: the claim list is read once, in _validate_valley_fields. FRAME WS03j5 (Director v2.436 B): only a submitted
    # LIST is carried on; null or any other value is held by name for the engine (it used to be dropped silently, and text was
    # split into one-character "ids"), and the explicit picks below are still claimed beside the hold.
    _sel_raw = selection.get("selected_valley_ids", ())
    _row_claims: dict[str, list[str]] = {}   # FRAME WS03j7 (A): valley -> the facets whose own accepted row claimed it
    _page_flags: dict[tuple[str, str], set] = {}   # FRAME WS03j8 (B): one physical pick (facet, valley) -> the claims its rows sent
    if isinstance(_sel_raw, (list, tuple)):
        selected_valley_ids: list[Any] = list(_sel_raw)
    else:
        selected_valley_ids = []
        if "selected_valley_ids" in selection:
            malformed_refs.append({"selection_field": "selected_valley_ids",
                                   "malformed": "selected_valley_ids is not a list of valley ids"})
    for _ri, row_obj in enumerate(selection.get("valley_intersections", ()) or (), 1):  # type: ignore[union-attr]
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"valley_intersections row {_ri} is not a record (rows must be mappings)")   # FRAME WS03j7 (B)
        # FRAME WS03j5 (Director v2.436 B): a pick with no facet cannot be held on one or priced anywhere: refused by name
        face_id = _required_face_id(row_obj, "valley_intersections")
        # FRAME WS03j4 (Director v2.433 A): the valley id is read once, before any coercion; a malformed one is held by name
        # for the engine (no row, no claim, no guessed zone) instead of becoming text like "None" or "{...}"
        _st, valley_id, _problem = classify_valley_id(row_obj)
        if _problem:
            malformed_refs.append({"face_id": face_id, "malformed": _problem})
            continue
        # FRAME WS03j5 (Director v2.436 A, IQA15-D1): the valley-length claim is read STRICTLY (_claim_flag) — true or false;
        # missing / null is no claim. Any other value, or aliases on this row that disagree, is never read as a claim either
        # way: the row is held by name for its facet and nothing is priced from it.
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

    # FRAME WS03j8 (Director v2.442 B): repeated rows of ONE pick (the same facet and valley) are one repair (counted once above);
    # a true and a false on that one repair are irreconcilable - no claim is taken from those rows and a named VALLEY CLAIM hold
    # is returned. The page's own selected_valley_ids, and another facet's own claim, stay independent authority.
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
    for _ri, row_obj in enumerate(selection.get("appurtenances", ()) or (), 1):  # type: ignore[union-attr]
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"appurtenances row {_ri} is not a record (rows must be mappings)")   # FRAME WS03j7 (B)
        penetration_rows.append({
            "label": row_obj.get("label") or str(row_obj.get("penetration_face_id")),
            "host_face_id": str(row_obj.get("host_face_id") or row_obj.get("host_facet_id") or ""),
            "penetration_face_id": str(row_obj["penetration_face_id"]),
            "kind_label": row_obj.get("kind_label") or row_obj.get("type") or "CHIMNEY",
            "group": row_obj.get("group") or str(row_obj["penetration_face_id"]),
            "contacted": row_obj.get("contacted", True),
            "size_class": row_obj.get("size_class"),
            # POWER ATTIC VENT: cover-only vs fan/full unit. THIS DICT IS A WHITELIST — a key that is
            # not listed here is SILENTLY DROPPED, and an operation dropped here would have left the
            # engine defaulting to "carve" while page 2 showed the user "cover only". That is exactly
            # the failure mode this project has hit repeatedly: a feature specified, implemented,
            # believed live, and never once firing because the payload never reached the engine.
            # Carried explicitly, and locked by power_vent_regression's end-to-end page-2 payload test.
            "operation": row_obj.get("operation") or row_obj.get("power_vent_operation"),
            # v71 DEFECT 2: a user-defined appurtenance (kind_label=OTHER) names itself with
            # other_label ('6" pipe jack'). This is the THIRD key the fixed-key rebuild has eaten
            # (after operation, structure). Carried through all three allowlists, exactly like
            # operation, so the material list and comparison use the user's own words.
            **({"other_label": row_obj["other_label"]} if row_obj.get("other_label") not in (None, "") else {}),
            **({"other_category": row_obj["other_category"]} if row_obj.get("other_category") not in (None, "") else {}),
        })

    notch_rows = []
    for _ri, row_obj in enumerate(selection.get("notches", ()) or (), 1):  # type: ignore[union-attr]
        if not isinstance(row_obj, Mapping):
            raise TypeError(f"notches row {_ri} is not a record (rows must be mappings)")   # FRAME WS03j7 (B)
        notch_rows.append({
            "label": row_obj.get("label") or "+".join(str(v) for v in row_obj.get("member_face_ids", row_obj.get("source_ids", ()))),
            "member_face_ids": [str(v) for v in row_obj.get("member_face_ids", row_obj.get("source_ids", ()))],
            # FRAME WS03j3 (B) / WS03j4 (A): whatever was submitted travels on UNCHANGED (null and malformed values included) to
            # _validate_valley_fields, which reads it once; only an omitted key stays omitted (the legacy unnamed request)
            **({"valley_ids": row_obj["valley_ids"]} if "valley_ids" in row_obj else {}),
        })

    return {
        "selected_valley_ids": selected_valley_ids,
        "single_valley_repairs": single_valley_repairs,
        "multi_valley_facets": multi_valley_facets,
        "penetration_appurtenance_repairs": penetration_rows,
        "notch_repairs": notch_rows,
        "user_appurtenance_repairs": list(selection.get("user_appurtenance_repairs", ())),
        # PATH B: user-confirmed pitch-transition repair events. Each row is
        # {edge_id, exposed, damaged}. The engine (transition_events) enforces that BOTH
        # assertions are explicitly True — the UI gate is not the enforcement point, so a
        # payload cannot smuggle in an unasserted transition.
        "transition_repairs": [dict(r) for r in (selection.get("transition_repairs", ()) or ())],
        **({"slope_valley_references": engine_records(malformed_refs)} if malformed_refs else {}),
        # FRAME WS03j7 (Director v2.440 A): the payload's own list is independent authority; row claims are the rows' own
        "valley_claim_origin": EngineOrigin({"shape": "page", "rows": _row_claims,
                                "explicit": [str(v) for v in (_sel_raw if isinstance(_sel_raw, (list, tuple)) else ())]}),
    }


def _validate_valley_fields(geom: EagleViewGeometry, engine_selection: Mapping[str, Any]) -> Mapping[str, Any]:
    """FRAME WS03j4 (Director v2.433 A): the ONE validation of every submitted valley reference on the scope and diagram
    routes, before any truth test, iteration, coercion or candidate lookup (confirmation_builder's classifier). Five-collection
    selections in, five-collection selections out; the same object back when every field is well formed.
    - a notch row whose valley_ids is null / not a list is removed and held by name for the engine; a list keeps its usable ids
      (an empty list stays explicitly empty) and any entries that are not valley ids are held by name beside them;
    - a single repair whose valley_id is not one valley id, and a multi repair whose valley_ids is not a list, are removed and
      held by name for their facet; a multi list keeps its usable ids;
    - selected_valley_ids keeps its usable ids; other entries are held by name.
    Holds ride under module2_assembly.SLOPE_VALLEY_REFERENCES_KEY; their text names the field, never the submitted value."""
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
    # FRAME WS03j5 (Director v2.436 B): a submitted null is a malformed claim list (held by name), not an empty one; only an
    # omitted key is "nothing claimed"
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
    """FRAME ARC-03a r1 — THE engine-side check of a saved claim, run by page 1 (bridge validateProjectConfig) BEFORE
    anything is written to the session:
      1. the project against THIS XML — record id, parser facets / structures, profiles through each package's
         resolver, exclusions, every roof facet declared, no second material authority (project_config.carry_to_engine);
      2. the confirmed selection as the engine receives it MUST COMPUTE (build_scope_from_ui_selection): ids that are
         not on this roof, rows the engine refuses, or a selection it cannot read are a refusal here, not on page 4.
    Returns the validated header. Raises; it never repairs a claim."""
    from project_config import ProjectConfigError, carry_to_engine
    if not isinstance(selection, Mapping):
        raise ProjectConfigError("FRAME ARC-03a: the saved selection must be an object")
    ui = {**dict(selection), PROJECT_CONFIG_KEY: project_config}
    import module1_service  # noqa: F401 — registers every installed roof-system package
    parsed = parse_eagleview_geometry(xml_text)
    header = carry_to_engine(ui, xml_text=xml_text, geometry=parsed)[PROJECT_CONFIG_KEY]
    build_scope_from_ui_selection(xml_text, ui)
    return header


UNRESOLVED_EXPORT_REASON = "UNRESOLVED_ROOF_SYSTEM_OPERATIONS"


def scope_export_gate(module2_result) -> Mapping[str, Any]:
    """FRAME ARC-06a — THE export authority for roof-system completeness. A scope with ANY refused event
    (module2_assembly.UnsupportedOperation: the facet's own package refused it, or a merge spans materials) or ANY
    held roof-level operation (HeldOperation: work whose mixed-material rule the owner has not ruled) is NOT a complete
    required scope, so it must never leave the program as a report or a comparison. Returns
    {"blocked": False} or {"blocked": True, "reason", "message", "unsupported": [...], "held": [...]} — every item
    named by facet/event/system (or system/edges) in the engine's own words. Recomputed from the result every time;
    no page flag can clear it."""
    uo = list(getattr(module2_result, "unsupported_operations", ()) or ())
    ho = list(getattr(module2_result, "held_operations", ()) or ())
    pc = list(getattr(module2_result, "pending_confirmations", ()) or ())   # FRAME MB-01b R4a r1
    ls = list(getattr(module2_result, "low_slope_holds", ()) or ())         # FRAME MB-01c / Q8-A r1 (r1b §3.2; Director C3)
    if not uo and not ho and not pc:
        if not ls:            # FRAME MB-01c / Q8-A r1: the historical condition line is kept as it was (R4a M12 still plants on it)
            return {"blocked": False}
    items = [f"facet {u.designator or u.face_id} — {u.event} [{u.system_id}]: refused by its roof-system package"
             if u.kind == "PACKAGE_REFUSED" else
             # FRAME WS03j2 (Director v2.429 D4): a held selection on one physical slope, in the engine's own words
             f"{u.event} on {u.designator or u.face_id} [{u.system_id}]: held — {str(u.reason).removesuffix('.')}"
             if u.kind == "PHYSICAL_SLOPE" else
             f"{u.event} spans facets of different roof systems [{u.system_id}]: not computed" for u in uo]
    # FRAME IMPFIX30: an owner ruling settles a package without a rule; it cannot say which building an edge is on. Told apart by the hold's own
    # `cause`, each with its own action. Both block.
    from module2_assembly import HOLD_NO_UNIQUE_BUILDING
    unplaced = [h for h in ho if h.cause == HOLD_NO_UNIQUE_BUILDING]
    ruling = [h for h in ho if h.cause != HOLD_NO_UNIQUE_BUILDING]
    held_words = lambda h: (f"{h.operation} on {h.system_id} eaves{f' of {h.building}' if h.building else ''} "
                            f"({', '.join(f'{k} {v}' for k, v in h.basis)}; edges {', '.join(h.edge_ids)})")
    items += [f"{held_words(h)}: held for an owner decision" for h in ruling]
    # FRAME MB-01b R4a r1: the estimator's own confirmation outstanding — its own words, never an "owner decision" or a
    # package refusal (PendingConfirmation.reason already names the facet, the members and what to do on page 2).
    items += [f"awaiting the estimator's confirmation on page 2 — {p.reason}" for p in pc]
    # FRAME MB-01c / Q8-A r1: the old message is built from the old items ONLY (byte-identical when no Q8 hold exists); the shared
    # low-slope sentence is appended after it in the engine's own words — estimator actions (STALE / PENDING) apart from work
    # FRAME does not compute or bill yet (HELD / UNSUPPORTED). Never "owner decision" or "eave" wording for a Q8 hold.
    old_message = None
    if uo or ruling or pc:
        old_message = (("This claim contains work FRAME will not compute or bill yet, so no report can be exported as a "
                     "complete scope: " + "; ".join(items) + ". Change or remove these events (or exclude the facet) "
                     "— or wait for the owner ruling — and build again.") if (uo or ruling) else
                    # FRAME MB-01b R4a r1: ONLY estimator confirmations outstanding — say exactly that.
                    # FRAME MB-01b Q2-VALLEY r1 (QA-Q4-r1a-U1): a last reason that already ends its sentence is not given a
                    # second full stop; every other message is byte-identical.
                    ("This claim needs the estimator's confirmation before a report can be exported: "
                     + "; ".join(items).removesuffix(".") + ". Return to page 2, confirm it, and press Continue."))
    if unplaced:                               # FRAME IMPFIX30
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
        # FRAME MB-01b R4a r1: present ONLY when an estimator confirmation is outstanding, so every other gate is S1's
        **({"pending": [{"kind": p.kind, "host_face_id": p.host_face_id, "members": list(p.members),
                         "reason": p.reason} for p in pc]} if pc else {}),
        # FRAME MB-01c / Q8-A r1: present ONLY when a shared low-slope object blocks, so every other gate dict is byte-identical
        **({"low_slope": [{"record_class": h.record_class, "code": h.code, "object_id": h.object_id, "kind": h.kind,
                           "part": h.part, "host_keys": [list(k) for k in h.host_keys], "facet_ids": list(h.facet_ids),
                           "structure_id": h.structure_id, "system_id": h.system_id, "reason": h.reason} for h in ls]}
           if ls else {}),
    }


def report_profile_for_selection(xml_text: str, ui_selection: Mapping[str, Any] | None) -> Mapping[str, Any]:
    """FRAME ARC-03a: the claim-level profile the REPORT's derivation text renders from, for a schema_version 1
    selection — the SAME projection the scope was computed with (project_config.carry_to_engine), i.e. the user's
    declared profile. {} for a legacy selection (the bridge reads its legacy key first, exactly as before) and for a
    project whose in-scope facets carry no profile of that package. Presentation only; no quantity depends on it."""
    sel = ui_selection or {}
    if PROJECT_CONFIG_KEY not in sel:
        return {}
    import module1_service  # noqa: F401 — registers every installed roof-system package
    from project_config import carry_to_engine
    return carry_to_engine(sel, xml_text=xml_text, geometry=parse_eagleview_geometry(xml_text)).get(
        "shake_measurements") or {}


_CLAIM_FLAG_KEYS = ("claim_valley_lf", "include_valley_lf", "select_valley_lf")


def _claim_flag(row: Mapping[str, Any], valley_id: str) -> tuple[bool, str | None]:
    """FRAME WS03j5 (Director v2.436 A, IQA15-D1): (claimed, problem) for one valley pick's valley-length claim.
    The supported contract is the one page 2 and the claim codec emit: a JSON / Python boolean under any of the three aliases;
    a missing key or null means "not set" (no claim, the legacy reading). No text encoding is documented, so text such as
    "false" or "true", a number, a collection or any other value is malformed and is never read as a claim either way; aliases
    on ONE row that disagree are a conflict. The submitted value is described by its kind, never echoed."""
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
    """FRAME WS03j5 (Director v2.436 B): a valley pick's facet id as text; a pick with none is refused by name."""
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


# ------------------------- verification helpers -------------------------
# These helpers are deliberately outside the production seam. They exist so this
# file can be run directly and produce the Piece-A receipts.


def _ui_selection_from_confirmed_selection(confirmed: Mapping[str, Any], *, xml_text: str | None = None) -> dict[str, Any]:
    """Reconstruct the additive display-selection shape from a pipeline selection."""
    out: dict[str, Any] = {
        "valley_intersections": [],
        "appurtenances": [],
        "notches": [],
    }
    if xml_text is not None:
        out["xml_text"] = xml_text

    selected = {str(v) for v in confirmed.get("selected_valley_ids", ())}

    for row in confirmed.get("single_valley_repairs", ()):  # type: ignore[union-attr]
        r = dict(row)
        valley_id = str(r["valley_id"])
        selected.add(valley_id)
        out["valley_intersections"].append({
            "face_id": str(r["face_id"]),
            "valley_id": valley_id,
            "claim_valley_lf": valley_id in selected,
        })

    for row in confirmed.get("multi_valley_facets", ()):  # type: ignore[union-attr]
        r = dict(row)
        face_id = str(r["face_id"])
        include = bool(r.get("include_child_penetrations", True))
        for valley_id_obj in r.get("valley_ids", ()):  # type: ignore[union-attr]
            valley_id = str(valley_id_obj)
            out["valley_intersections"].append({
                "face_id": face_id,
                "valley_id": valley_id,
                "include_child_penetrations": include,
                "claim_valley_lf": valley_id in selected,
            })

    # UI-selected standalone valley lines with no repair facet are valid, too.
    already_rows = {(r["face_id"], r["valley_id"]) for r in out["valley_intersections"]}
    # There is no facet-free display row; selected_valley_ids are represented by
    # the facet rows above in the Yager round trip. Any leftover selected valley
    # would be ignored rather than guessed to a facet.
    _ = selected, already_rows

    for row in confirmed.get("penetration_appurtenance_repairs", ()):  # type: ignore[union-attr]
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
            # Power-vent operation must survive the round trip too, or a test that reconstructs the
            # display payload from a confirmed selection would silently lose the user's choice.
            "operation": r.get("operation") or r.get("power_vent_operation"),
            # v71 DEFECT 2: the user-defined name survives the round trip too.
            **({"other_label": r["other_label"]} if r.get("other_label") not in (None, "") else {}),
            **({"other_category": r["other_category"]} if r.get("other_category") not in (None, "") else {}),
        })

    for row in confirmed.get("notch_repairs", ()):  # type: ignore[union-attr]
        r = dict(row)
        out["notches"].append({
            "label": r.get("label"),
            "member_face_ids": [str(v) for v in r.get("member_face_ids", ())],
        })

    # FRAME v104a: the claim's roof system survives the reverse conversion too (absent stays absent).
    out.update(roof_system_keys(confirmed))
    return out


def _receipt_totals(result: RoofAssemblyResult) -> dict[str, float]:
    # FRAME v98: the field covering from the ONE authority (module2_assembly.field_quantities, shaped by
    # field_summary) — no loop of its own (the old _scope_qty is deleted). "EA" keeps its exact v97.1 value (C-5,
    # additive); the figure IN ITS OWN UNIT rides beside it.
    from module2_assembly import field_summary
    fs = field_summary(result)
    return {
        "EA": fs["legacy_total_EA"] if fs["legacy_total_EA"] is not None else 0.0,
        "field_qty": fs["field_qty"], "field_unit": fs["field_unit"],
        "field_qty_alt": fs["field_qty_alt"], "field_unit_alt": fs["field_unit_alt"],
        "SF": result.affected_SF_display_total,
        "LF": round(float(result.selected_valley_LF_total), 2),
    }


def _run_piece_a_receipts() -> int:
    # Test-only import allowed by the Piece-A prompt. Production function does not
    # import any proof/regression/gate module.
    from module1_yager_proof import YAGER_CONFIRMED_SELECTION

    xml = open("XML.txt", encoding="utf-8").read()

    yager_ui = _ui_selection_from_confirmed_selection(YAGER_CONFIRMED_SELECTION, xml_text=xml)
    yager = build_scope_from_ui_selection(xml, yager_ui)
    yager_totals = _receipt_totals(yager)

    empty = build_scope_from_ui_selection(xml, {})
    empty_totals = _receipt_totals(empty)

    f4_ui = {
        "valley_intersections": [
            {"face_id": "F4", "valley_id": valley_id, "include_child_penetrations": False}
            for valley_id in ("L28", "L29", "L30", "L36", "L37", "L38")
        ]
    }
    f4 = build_scope_from_ui_selection(xml, f4_ui)
    f4_totals = _receipt_totals(f4)
    f4_multi_count = sum(1 for c in f4.components if c.face_id == "F4" and c.component_type == "multi_valley")
    f4_single_count = sum(1 for c in f4.components if c.face_id == "F4" and c.component_type == "single_valley")

    checks = [
        ("round-trip EA", yager_totals["EA"] == 3691),
        ("round-trip SF", yager_totals["SF"] == 1638.0),
        ("round-trip LF", yager_totals["LF"] == 134.03),
        ("empty EA", empty_totals["EA"] == 0.0),
        ("empty SF", empty_totals["SF"] == 0.0),
        ("empty LF", empty_totals["LF"] == 0.0),
        ("F4 one multi", f4_multi_count == 1 and f4_single_count == 0),
        ("F4 SF", round(float(f4.affected_SF_raw_total), 3) == 507.064),
        ("F4 EA", f4_totals["EA"] == 1141),
    ]

    print("PIECE A WORKBENCH SEAM RECEIPTS")
    print(f"  round-trip: EA={yager_totals['EA']} SF={yager_totals['SF']} LF={yager_totals['LF']}")
    print(f"  empty:      EA={empty_totals['EA']} SF={empty_totals['SF']} LF={empty_totals['LF']}")
    print(
        "  F4:         "
        f"raw_SF={round(float(f4.affected_SF_raw_total), 3)} EA={f4_totals['EA']} "
        f"multi_count={f4_multi_count} single_count={f4_single_count}"
    )
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(_run_piece_a_receipts())


def transition_states(geom, ui_selection):
    """Which detected transitions are ACTIVE for this selection, and by which path.

    UI-facing only — the engine decides; the browser just draws what it is told.
      PATH_A : swept >=95% by the repair -> AUTOMATICALLY included. No assertion is being made, so
               the UI must NOT show the exposed/damaged gate, and the user must NOT be able to
               remove it (removing it would mean billing a repair that tears the flashing out and
               then not replacing it). Deselect the triggering valley and it stops firing naturally.
      PATH_B : user-asserted exposed + damaged.
      PATH_R : v92 — a facet of it is fully REPLACED; the tear-off takes it. Consequential, like PATH_A:
               no damage gate, not removable on its own (un-mark the replacement and it stops firing).
      BOTH   : consequential (A or R) AND asserted (still ONE line of each kind).

    v92: this used to compute Path A / Path B ITSELF — a second copy of the trigger logic — and never saw
    `replaced_facets`, so Path R could not reach the page. It now carries the replaced facets exactly as
    build_scope_from_ui_selection does and DELEGATES to transition_events (transition_paths +
    trigger_token), the one authority for which transitions fired and why.
    """
    from transition_events import transition_paths, trigger_token
    parsed_geom, xml_text = _resolve_geometry_and_xml(geom, ui_selection or {})
    engine_selection = _selection_for_candidate_display(ui_selection or {})
    from module2_assembly import confirmed_selection_shape, confirmed_row_claim_flags
    if confirmed_selection_shape(ui_selection or {}) is not None:   # FRAME WS03j8 (D): flags read once, as on the scope route
        engine_selection = confirmed_row_claim_flags(engine_selection)[0]
    confirmed_candidates = confirmed_candidates_from_selection(      # FRAME WS03j10 (R4): markers are not candidates
        parsed_geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed = dict(build_confirmation_from_selections(confirmed_candidates, geom=parsed_geom))
    confirmed["transition_repairs"] = [dict(r) for r in ((ui_selection or {}).get("transition_repairs", ()) or ())]
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in ((ui_selection or {}).get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed["replaced_facets"] = replaced_rows
    return {edge_id: trigger_token(paths) for edge_id, paths in transition_paths(parsed_geom, confirmed).items()}
