#!/usr/bin/env python3
"""Layer 3 Piece B: Workbench diagram drawing-data exporter.

This module is intentionally an exporter, not a calculator.  The UI selection is
translated through the same confirmation seam as Piece A, then the frozen Module
1 service and affected_area(return_zone=True) engine path are used to expose the
already-computed affected regions as JSON-safe drawing data.

Returned polygons are raster-zone outlines re-projected into the same shared
roof coordinate frame used by workbench_roof_layout.  They are for drawing red
affected regions and labeling the verified per-event shake count; they are not
per-shake footprints.
"""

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
from module2_assembly import _replacement_facet_area, encoding_b_zone, _encoding_b_candidate   # v62/v69: ONE authority for replacement area and for
                                                       # diagram total can never disagree with the scope.
# FRAME ARC-05a: the per-event piece count is a PACKAGE OPERATION (field_piece_count), asked of the one installed package
# that declares it — no longer a direct import of the wood-shake package's _shake_count (package isolation exception E3
# retired). module1_service (imported above) has already registered the installed packages.
from roof_systems import operation_owner as _operation_owner, require_operation as _require_operation
from roof_systems import declares_operation as _declares_operation   # FRAME ARC-06a (E)
from roof_systems import system_for_facet as _system_for_facet, system_for_facets as _system_for_facets
from roof_systems import system_for_profile as _system_for_profile
from roof_systems import excluded_facets as _excluded_facets   # FRAME WS03 (D7): an excluded facet is not a slope member
from roof_systems import geometry_profile_for_facet as _geometry_profile_for_facet   # FRAME ARC-06a (B1)


def _piece_count(affected_sf, measured_profile) -> int:
    """How many pieces of the field covering `affected_sf` takes, from the claim's measured profile: the
    `field_piece_count` operation of the ONE installed package that declares it, repair_factor 1.0 (the diagram's
    fixed value). Before ARC-05a this was _shake_count(sf, 1.0, width, exposure) imported from the wood-shake package,
    with width / exposure read from the profile beside a 7.0 / 10.0 fallback written HERE; the package now reads its
    own settings and its own defaults from the same profile, so every count is unchanged. A covering that declares no
    piece count (a membrane) is never asked; with no declarer, or two, this raises by name (ARC-06 decides mixed
    ownership) — it never fabricates a count."""
    owner = _operation_owner("field_piece_count", "the diagram's per-event piece count")
    return _require_operation(owner, "field_piece_count")(float(affected_sf), 1.0, measured_profile)


def _facet_ids_of(facet_id) -> list:
    """The member facets an event names: 'F7', or a notch's members joined by '/' (the diagram) or '+' (the engine)."""
    return [x for x in str(facet_id).replace("+", "/").split("/") if x]


def _event_piece_system(facet_id, confirmed_selection):
    """FRAME ARC-06a (E): the roof system whose `field_piece_count` answers for THIS event — the event's own facet's
    system (members of a merge must agree: system_for_facets raises otherwise, and such a merge never reaches here)."""
    ids = _facet_ids_of(facet_id)
    return _system_for_facets(ids, confirmed_selection) if len(ids) > 1 else _system_for_facet(ids[0], confirmed_selection)


def _event_piece_count(affected_sf, measured_profile, facet_id, confirmed_selection):
    """FRAME ARC-06a (E): the per-event piece count, PER FACET. Until ARC-06a every event was counted by the one
    package that declares `field_piece_count` (wood shake) — including events on MODBIT facets, a borrowed wood-shake
    EA. Now: the event's own facet's package answers if it declares the operation; otherwise the count is NOT
    APPLICABLE (None) and is never fabricated. `confirmed_selection` None = the pre-ARC-06a call, unchanged."""
    if confirmed_selection is None:
        return _piece_count(affected_sf, measured_profile)
    sid = _event_piece_system(facet_id, confirmed_selection)
    if not _declares_operation(sid, "field_piece_count"):
        return None
    return _require_operation(sid, "field_piece_count")(float(affected_sf), 1.0, measured_profile)
from workbench_seam import XML_TEXT_KEYS, _selection_for_candidate_display
from roof_systems import roof_system_keys, validate_roof_system_selection   # FRAME v104a: the per-facet system contract
from roof_systems import PROJECT_CONFIG_KEY   # FRAME ARC-03a
from geometry_core import exact_difference_area, exact_area_bound   # FRAME WS03e (Director v2.408): exact increment; declared bound


_REQUIRED_CONFIRMED_KEYS = {
    "selected_valley_ids",
    "single_valley_repairs",
    "multi_valley_facets",
    "penetration_appurtenance_repairs",
    "notch_repairs",
}


def build_diagram_data(geom_or_xml: EagleViewGeometry | str, ui_selection: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return JSON-safe affected-region drawing data for the Workbench UI.

    Parameters
    ----------
    geom_or_xml:
        Either EagleView XML text or a parsed EagleViewGeometry.  If parsed
        geometry is supplied, include the source XML text in ``ui_selection``
        under one of workbench_seam.XML_TEXT_KEYS.
    ui_selection:
        A Workbench display-shaped selection, or the five-collection confirmed
        selection shape. Empty/None is valid and returns no events.

    The function does not compute affected area. It asks the frozen engine for
    the zone mask using affected_area(..., return_zone=True), then traces the
    mask into a drawable outline. The verified affected_SF remains the value
    emitted by run_module1_service.
    """
    selection: Mapping[str, Any] = ui_selection or {}
    # FRAME WS03j8 (Director v2.442 D): FRAME's internal records are never taken from a caller (the scope's own refusal)
    from module2_assembly import refuse_caller_internal_records
    refuse_caller_internal_records(selection, caller=True)
    geom, xml_text = _resolve_geometry_and_xml(geom_or_xml, selection)
    confirmed_selection = _confirmed_selection_from_ui(geom, selection)
    # FRAME WS03j2 (Director v2.429 D3/D5): the diagram draws, counts and shares exactly the selection the SCOPE accepts —
    # module2_assembly's own canonical selection (one physical slope per WS-K-08, repeated compatible rows once, stale ids and
    # partial or indeterminate picks HELD by name). A held pick is never drawn; its receipt is carried in the summary.
    from module2_assembly import _ws08_canonical_selection
    from notch_candidate_emitter import emit_merged_slope_candidates as _emsc
    confirmed_selection, _held_sel, _info = _ws08_canonical_selection(
        geom, {tuple(c.source_ids): c for c in _emsc(geom)}, confirmed_selection)
    # FRAME WS03j5 (Director v2.436 B): an excluded facet that the selection also asks to scope is refused by the SAME check and
    # message as the scope (module2_assembly's one authority) — never drawn while the scope refuses it.
    from module2_assembly import _refuse_scoped_exclusions
    _refuse_scoped_exclusions(confirmed_selection, _excluded_facets(confirmed_selection))
    _held_receipts = [{"face_id": h[0], "component": h[1], "event": h[2], "reason": h[3]} for h in _held_sel]

    service_result = run_module1_service(xml_text, confirmed_selection)

    # COMPUTE THE EVENTS, THEN DECIDE. Module 1 builds `components` from valleys / notches /
    # appurtenances only, so a TRANSITION-ONLY selection has ZERO components — yet it is a real
    # repair event whose bands are computed inside _event_regions(). Early-returning on empty
    # components skipped the band code entirely: no shading, and the Continue gate's in-zone
    # penetration check ran against an empty diagram. Emptiness is a property of the EVENTS,
    # not of Module-1's components.
    _unsupported: list = []
    events = _event_regions(service_result.candidate_package.geom, service_result, confirmed_selection,
                            unsupported_out=_unsupported)
    # FRAME MB-01a r1 (MB01-G07): the valley sides page 2 must not offer as a valley repair (the membrane side of a
    # dead-valley system boundary), from the engine's one authority. Present ONLY when non-empty, so every
    # single-covering diagram is byte-identical.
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
            _empty["summary"]["unsupported_events"] = _unsupported   # FRAME ARC-06a (B1)
        if _held_receipts:
            _empty["summary"]["held_selection"] = _held_receipts     # FRAME WS03j2 (D3)
        if _bv_refusals:
            _empty["summary"]["boundary_valley_repair_refusals"] = _bv_refusals   # FRAME MB-01a r1 (G07)
        _rpo = _repair_patch_outlines(geom, selection, confirmed_selection)    # FRAME MB-01b R4a r1
        if _rpo:
            _empty["repair_patch_clusters"] = _rpo
        _fro = _field_repair_outlines(geom, selection, confirmed_selection)    # FRAME MB-01b R4b r1
        if _fro:
            _empty["field_repairs"] = _fro
        _snp = _splice_not_pictured(geom, _final_authority_selection(selection, confirmed_selection), xml_text)        # FRAME MB-01b R3a-OS r1 (Q4-EDGE r1a: + the source)
        if _snp:
            _empty["summary"]["not_pictured"] = _snp
        return _empty
    # THE DIAGRAM READS FROM THE MATH. total_SF used to come from `service_result` — a Module-1 value
    # computed BEFORE the transition bands exist — while total_EA was summed from the events (which
    # DO include them). So EA moved and SF did not, and the header contradicted the picture beneath
    # it. Both totals are now summed from the same events, so the summary can never disagree with
    # what was actually drawn, and it matches the scope.
    #
    # This IS the scope's own convention: affected_SF_display_total rounds EACH COMPONENT to 1 dp and
    # sums those (Yager: 1639.4 — the raw component sum is 1639.60 and rounding once at the end would
    # print 1639.6, moving the anchor). So the diagram must likewise sum the per-event DISPLAY values.
    # The corollary matters when one scope component is drawn as TWO regions (a valley zone + the
    # incremental transition band on the same facet): the band region must carry the component's
    # ROUNDED REMAINDER, not its own independent rounding, or the split leaks 0.1 SF. That is done at
    # source, in _transition_regions — not papered over here.
    total_sf = round(float(sum(float(e["affected_SF"]) for e in events)), 1)
    total_ea = int(sum(int(e["shake_count"]) for e in events))
    # pct_of_roof (§4's most persuasive number). TWO fixes from v63:
    #   (2a) it must count REPLACEMENTS, not repair events only — the numerator is total_sf, summed from
    #        ALL events (repairs + replacements), so a full replacement is no longer 0%.
    #   (2b/2c) numerator and denominator must SHARE A BASIS. total_sf is NET of penetrations, so the
    #        denominator is the SHAKEABLE area (facet area minus penetrations), computed by the SAME
    #        per-facet function and per-facet rounding the replacement events use. That makes a
    #        fully-replaced roof read EXACTLY 100.0% by construction: when every facet is marked the
    #        numerator is the sum of _round_sf(_replacement_facet_area) over every facet, which is the
    #        denominator itself — no residual (the old ~1.21 SF gap was exactly the mismatch between the
    #        penetration-inclusive facet-area denominator and the penetration-net numerator).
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
    # FRAME WS02 (Director v2.384 D7): the per-MERGED-PHYSICAL-SLOPE share and the >= 75% FULL FACET REPLACEMENT flag,
    # for user verification and decision only. Present ONLY when a coursed slope carries affected area.
    _shares = _slope_shares(geom, events, confirmed_selection)
    for _e in events:                       # FRAME WS03 (D7): the raw transport never leaves this function
        _e.pop(_RAW_KEY, None)
    if _shares:
        out["summary"]["slope_shares"] = _shares
    # FRAME ARC-06a: present ONLY when there is something to say, so a single-covering diagram is byte-identical.
    if _unsupported:
        out["summary"]["unsupported_events"] = _unsupported
    if _held_receipts:
        out["summary"]["held_selection"] = _held_receipts           # FRAME WS03j2 (D3): what was held, by name
    if _bv_refusals:
        out["summary"]["boundary_valley_repair_refusals"] = _bv_refusals   # FRAME MB-01a r1 (G07)
    _na = [e["event_label"] for e in events if e.get("piece_count_applicable") is False]
    if _na:
        out["summary"]["piece_count_not_applicable_events"] = _na
    _rpo = _repair_patch_outlines(geom, selection, confirmed_selection)    # FRAME MB-01b R4a r1
    if _rpo:
        out["repair_patch_clusters"] = _rpo
    _fro = _field_repair_outlines(geom, selection, confirmed_selection)    # FRAME MB-01b R4b r1
    if _fro:
        out["field_repairs"] = _fro
    _snp = _splice_not_pictured(geom, _final_authority_selection(selection, confirmed_selection), xml_text)        # FRAME MB-01b R3a-OS r1 (Q4-EDGE r1a: + the source)
    if _snp:
        out["summary"]["not_pictured"] = _snp
    return out


# FRAME MB-01b Q2-VALLEY r1b (QA-Q2-r1a-F1, Director r1b contract RB03): the not-pictured receipts below name ONLY what the FULL
# assembly releases (module2_assembly.*_final_states), and that assembly must read the SAME confirmed selection the scope seam
# builds — otherwise a run the scope holds (e.g. VALLEY_STEEP_OR_HIGH on a facet ticked 2-story) is named as billed here. The
# drawing's own confirmed selection is untouched (every drawn region and total is byte-identical); the final-assembly authority
# gets each key workbench_seam.build_scope_from_ui_selection carries that the drawing conversion does not, with the seam's own
# shape and guards (a key the confirmed selection already holds — an already-confirmed or project-config input — is kept).
_SEAM_ROW_KEYS = ("appurtenance_components", "chimney_top_components", "repair_patch_clusters", "field_repairs",
                  "field_repair_groups", "wall_runs",
                  "localized_transition_repairs",    # FRAME MB-01b OS-LOCAL r1: carried exactly as the seam carries it
                  "low_slope_components", "low_slope_marker_inventory")   # FRAME MB-01c / Q8-A r1: the same authority (no drawn region)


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
                raise TypeError(f"{k} must be a list of records")        # the scope refuses the same selection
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
    """FRAME MB-01b R3a-OS r1 (Owner build authorization 2026-11-29, OS10 / OS-LAYER-01) — a named NOT-PICTURED receipt for every
    one-sided concave pitch-break splice core has released (transition_events.one_sided_splice_states). This diagram draws
    affected AREA only; the splice's layers are not area and no cross-section is drawn, so nothing is invented: the receipt
    states the run and the Owner-ruled layer order in words. Present ONLY when such a splice exists, so every other diagram is
    byte-identical."""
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
    # FRAME MB-01b R3b r1: every convex run the overlap rule released (transition_events.convex_overlap_states, the one
    # authority, after the assembly's own safeguard: module2_assembly.convex_overlap_final_states) — named, not drawn: its four overlap layers are not area and no new drawing is generated (ARC-12).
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
    # FRAME MB-01b R3c r1: every mixed membrane / wood-shake run the assembly releases (transition_events §1j, after the
    # assembly's own safeguard: module2_assembly.mixed_transition_final_states) — named, not drawn: its tie-in, strip, starter and
    # metal are not affected area, and a membrane-only run's three-course band is in the scope but no new region is drawn for it.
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
    # FRAME MB-01b Q4-EDGE r1: every perimeter edge-assembly run the assembly releases (module2_assembly.edge_assembly_final_states,
    # the same step) — named, not drawn: its metal, mastic and any stripping ply are not affected area and no new drawing is made.
    from module2_assembly import edge_assembly_final_states
    # FRAME MB-01b Q4-EDGE r1a (F-Q4-DIAGRAM-01): read from the FULL assembly's own echo (a held run is never named here).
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
    # FRAME MB-01b Q2-VALLEY r1: every valley run the FULL assembly bills (module2_assembly.valley_assembly_final_states — a held or
    # pending run is never named) — named, not drawn: its plies lie inside the replaced facets already drawn, and are listed in
    # the scope; no new drawing is made and no area is summed from it.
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
    """FRAME MB-01b R4b r1 — every field repair's damage / base / cap rectangle (and every confirmed continuous-removal or
    combined-cap rectangle) as OUTLINES in the shared roof frame, from THE engine authority
    (module2_assembly.field_repair_outline_rows, which asks the host covering's package for the Q2 footprints). They are NOT
    events: no SF, count or percentage is summed from them, so every total above is unchanged. Present ONLY when the
    selection carries a field repair, so every other diagram is byte-identical."""
    keys = ("field_repairs", "field_repair_groups")
    lkeys = keys + ("localized_transition_repairs",)    # FRAME MB-01b OS-LOCAL r1: its outlines are drawn the same way
    if not any(selection.get(k) or confirmed_selection.get(k) for k in lkeys):
        return []
    from module2_assembly import field_repair_outline_rows
    cs = {**dict(confirmed_selection), **{k: list(selection.get(k) or confirmed_selection.get(k) or ()) for k in keys}}
    _lt = list(selection.get("localized_transition_repairs") or confirmed_selection.get("localized_transition_repairs") or ())
    if _lt:
        cs["localized_transition_repairs"] = _lt
    _rows = field_repair_outline_rows(geom, cs)
    if _lt:
        from module2_assembly import localized_transition_outline_rows   # FRAME MB-01b OS-LOCAL r1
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
    """FRAME MB-01b R4a r1 — the estimator-confirmed combined repair patches, as OUTLINES in the shared roof frame (the
    frame every event polygon uses), so what is billed is drawn (R19). They are NOT events: no SF or piece count is
    summed from them, so every total above is unchanged. Each row is validated by THE engine authority
    (module2_assembly.validated_repair_patch_clusters — shape, host, covering and declaration; an impossible row raises
    there exactly as it does in the scope). Present ONLY when the selection carries one, so every other diagram is
    byte-identical."""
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
        # FRAME MB-01d K9 r1: the outline stays the GROSS rectangle; an unrepaired opening inside it is stated (deducted, or
        # unresolved) by THE engine authority (module2_assembly.repair_patch_opening_basis). Absent otherwise (byte-identical).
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
    # FRAME v104a: the claim's roof system is validated against this roof's facets on BOTH shapes, and (below) rides
    # onto the converted selection exactly as given — carried to module1_service, read by nothing yet (v104b).
    if PROJECT_CONFIG_KEY in selection:
        # FRAME ARC-03a: a schema_version 1 project — THE SAME carry the scope seam uses (project_config.carry_to_engine),
        # so the diagram and the scope cannot read the project differently. No legacy material key is read.
        from project_config import carry_to_engine
        validate_roof_system_selection(roof_system_keys(selection), geom.roof_faces)   # one authority; exclusions
        _carried = carry_to_engine(selection, xml_text=None, geometry=geom)
        _plain = {k: v for k, v in selection.items() if k not in (PROJECT_CONFIG_KEY,)}
        return {**dict(_confirmed_selection_from_ui(geom, _plain)), **_carried}
    _systems = roof_system_keys(selection)
    if _systems:
        validate_roof_system_selection(_systems, geom.roof_faces)
    # FRAME WS03j6 (Director v2.438 B): the scope's own shape reading - a confirmed selection with ANY repair collection present is
    # confirmed, its absent keys empty (it used to need all five, else it fell into the page conversion and drew nothing)
    from module2_assembly import confirmed_selection_shape
    _confirmed = confirmed_selection_shape(selection)
    if _confirmed is not None:
        return _confirmed
    engine_selection = _selection_for_candidate_display(selection)
    # FRAME WS03j2 (D4) / WS03j4 (Director v2.433 A, C): the SAME conversion as the scope seam — every valley reference read once
    # and held by name when malformed, then the merged-slope claim (which also holds a member's unknown valley pick) — so a
    # physical valley the slope claims is claimed here too and an adjacent facet's repair of that run confirms the same way.
    from workbench_seam import _validate_valley_fields, _claim_merged_slope_valleys
    engine_selection = _validate_valley_fields(geom, engine_selection)
    engine_selection = _claim_merged_slope_valleys(geom, engine_selection)
    _vrefs = list(engine_selection.get("slope_valley_references", ()) or ())
    # FRAME WS03j10 (Director v2.446 R4): the markers are carried below, not through candidate display (which refuses them)
    confirmed_candidates = confirmed_candidates_from_selection(
        geom, {k: v for k, v in dict(engine_selection).items() if k != "user_appurtenance_repairs"})
    confirmed = build_confirmation_from_selections(confirmed_candidates, geom=geom)
    if _vrefs:
        from module2_assembly import engine_records
        confirmed = {**dict(confirmed), "slope_valley_references": engine_records(_vrefs)}
    # User-defined appurtenances carve directly in the engine (no candidate translation),
    # so carry them onto the confirmed selection rather than through candidate_display.
    user_rows = list(engine_selection.get("user_appurtenance_repairs", ()))
    if user_rows:
        confirmed = {**dict(confirmed), "user_appurtenance_repairs": user_rows}
    # BUG FIX: user-confirmed pitch-transition repair events were being SILENTLY DROPPED here.
    # `workbench_seam` carries them (which is why the REPORT was right) but this conversion did not
    # (which is why the DIAGRAM was wrong): the band never became an event, so it neither shaded nor
    # contributed EA/SF. Carried now by exactly the same pattern, from the same source dict.
    # The exposed+damaged gate is NOT duplicated here — it stays enforced downstream in
    # transition_events.selected_transition_repairs(), which requires BOTH to be explicitly True.
    transition_rows = [dict(r) for r in (selection.get("transition_repairs", ()) or ())]
    if transition_rows:
        confirmed = {**dict(confirmed), "transition_repairs": transition_rows}
    # v62 DEFECT 1: replaced facets were dropped here (like transitions once were), so the diagram
    # produced no replacement events and reported ~0 SF for a full roof. Carried now, same pattern.
    replaced_rows = [dict(r) if isinstance(r, dict) else {"face_id": str(r)}
                     for r in (selection.get("replaced_facets", ()) or ())]
    if replaced_rows:
        confirmed = {**dict(confirmed), "replaced_facets": replaced_rows}
    # FRAME v104a.1 (K8): the job's MEASURED shake profile was SILENTLY DROPPED here — the third carry this
    # conversion was missing (transitions v55, replaced facets v62, now this). workbench_seam carries it, so the
    # SCOPE was right; this did not, so every DIAGRAM built from a UI selection fell back to 7 x 10in in
    # _event_regions, and the report's "% of roof" (and the diagram's SF / EA) were wrong on any job measured
    # otherwise. Same three aliases, same order, same guard as workbench_seam: only set when one is present, so a
    # selection with no profile converts exactly as before and _event_regions' fallback is untouched.
    shake_measurements = selection.get("shake_measurements") or selection.get("shakeMeasurements") or selection.get("shake_profile")
    if shake_measurements:
        confirmed = {**dict(confirmed), "shake_measurements": shake_measurements}
    if _systems:
        confirmed = {**dict(confirmed), **_systems}
    # FRAME MB-01b Q4-EDGE r1: the confirmed application methods and edge-assembly answers, carried exactly as workbench_seam
    # carries them (only when present), so the diagram's not-pictured receipt reads the same answers as the scope.
    for _q4k in ("application_methods", "edge_assemblies", "valley_assemblies",   # + FRAME MB-01b Q2-VALLEY r1
                 "layer_stacks"):                                            # + FRAME MB-01b Q5-LAYERS r1
        if selection.get(_q4k):
            confirmed = {**dict(confirmed), _q4k: [dict(r) for r in selection.get(_q4k)]}
    return confirmed


def _event_regions(geom: EagleViewGeometry, service_result: Any, confirmed_selection: Mapping[str, Any],
                   unsupported_out: list | None = None) -> list[dict[str, Any]]:
    valley_candidates = {c.source_ids[0]: c for c in service_result.candidate_package.valleys}
    penetration_candidates = {c.source_ids[0]: c for c in service_result.candidate_package.penetrations}
    notch_candidates = {tuple(c.source_ids): c for c in service_result.candidate_package.notches}
    components = iter(service_result.components)
    # FRAME ARC-06a (B1): events the facet's own package refused — collected into the caller's list when it passes one
    unsupported: list[dict[str, Any]] = unsupported_out if unsupported_out is not None else []
    repair_facet_ids = _repair_facet_ids(confirmed_selection)
    replaced_facet_ids = {str(_confirmed_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", [])}
    out: list[dict[str, Any]] = []
    shake_measurements = confirmed_selection.get("shake_measurements") or confirmed_selection.get("shake_profile") or {"width_in": 7.0, "exposure_in": 10.0}
    # FRAME ARC-06a (B1): the claim profile RESOLVED by its own package (so a facet of that package is handed exactly
    # this profile back), and each facet's geometry asks ITS OWN profile (roof_systems.geometry_profile_for_facet).
    _claim = _system_for_profile(shake_measurements).resolve_profile(shake_measurements)
    _sel = confirmed_selection

    def _gp(fid):
        return _geometry_profile_for_facet(fid, _sel, _claim)

    def _refused(component, kind, face_id):
        # FRAME ARC-06a (B1): module1_service left a placeholder for an event the facet's package refused: list it,
        # draw nothing, count nothing.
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
        # v69 NINTH DIVERGENCE FIX: an Encoding-B face (self-bounding HIDDEN slit) is reframed in the
        # SCOPE (module2). The diagram must draw the SAME zone, from the SAME authority — never a second
        # reframing here. encoding_b_zone returns the reframed mask+area (or None for a plain facet).
        ebz = encoding_b_zone(geom, face_id, [valley_id], confirmed_selection, _gp(face_id))
        if ebz is not None:
            area, zone, gx, gy, _facet = ebz
            _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, _encoding_b_candidate(geom, face_id))
            out.append(_event_dict(row.get("label", f"{face_id}:{valley_id}"), face_id, area, zone, gx, gy, to_shared, _gp(face_id), confirmed_selection=_sel))
            continue
        to_shared = _facet_local_to_shared(geom, face_id)  # Module 1's mask, drawn directly (no re-derivation)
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
        to_shared = _facet_local_to_shared(geom, face_id)  # Module 1's mask, drawn directly
        out.append(_event_dict(row.get("label", f"{face_id}:multi-valley"), face_id, component.affected_SF_raw, component.zone, component.gx, component.gy, to_shared, _gp(face_id), confirmed_selection=_sel))

    # v62 DEFECT 1: a REPLACED facet must emit a diagram event, or page 2 reports ~0 for a full roof
    # while the scope reports the whole roof. It is NOT a run_module1_service component (that builder
    # skips replacement, exactly like this iterator did), so it does not consume `next(components)` —
    # the iterator stays aligned. The whole facet comes off: the polygon is the facet itself, the area
    # is the SAME authority the scope bills (`_replacement_facet_area`, net of penetrations), and the
    # count is 0 because a replacement bills SQ, not EA. Diagram total == scope total by construction.
    for item in confirmed_selection.get("replaced_facets", []):
        row = _confirmed_mapping(item)
        face_id = str(row["face_id"])
        polygon = [_xy(geom.points[pid]) for pid in geom.ordered_face_point_ids(face_id)]
        out.append({
            "event_label": str(row.get("label", f"{face_id}:replacement")),
            "facet_id": face_id,
            "affected_polygon": [polygon],       # list-of-rings, like every other event
            "affected_SF": _round_sf(_replacement_facet_area(geom, face_id)),
            "shake_count": 0,
            "kind": "replacement",              # v63: drawn as REPLACED in §4, not as a red repair zone
            _RAW_KEY: _slope_member_net_area(geom, face_id, confirmed_selection),   # FRAME WS03 (D7): the share's own basis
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
        # v62 DEFECT 2: appurtenance on a REPLACED facet is unioned into the replacement — its area and
        # count are 0 in the diagram too, so the diagram total stays equal to the scope total. (The
        # material line and IWS are scope-only concerns; the diagram only reports affected area/count.)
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
            share_raw=0.0 if _union else None,   # FRAME WS03a (B): unioned into the replacement, which carries the area
        ))
        if _union:
            out[-1]["kind"] = "subsumed"     # v63: inside a full replacement — not a separate §4 box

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
        _union = host_face_id in replaced_facet_ids   # v62: unioned into the full replacement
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
            share_raw=0.0 if _union else None,   # FRAME WS03a (B): unioned into the replacement, which carries the area
        ))
        if _union:
            out[-1]["kind"] = "subsumed"     # v63: inside a full replacement — not a separate §4 box

    for item in confirmed_selection.get("notch_repairs", []):
        row = _confirmed_mapping(item)
        component = next(components)
        member_face_ids = tuple(str(v) for v in row["member_face_ids"])
        cand = _require_notch_candidate(notch_candidates, member_face_ids)
        if _refused(component, "notch", "/".join(member_face_ids)):
            continue
        _f, _v, _n, _p, to_shared = _notch_zone_inputs(geom, cand)  # transform only; mask is Module 1's
        out.append(_event_dict(row.get("label", ":".join(member_face_ids) + ":notch"), "/".join(member_face_ids), component.affected_SF_raw, component.zone, component.gx, component.gy, to_shared,
                               _geometry_profile_for_facet(member_face_ids[0], _sel, _claim), confirmed_selection=_sel))

    out.extend(_transition_regions(geom, confirmed_selection, shake_measurements, _gp, unsupported_out=unsupported))
    return out


def _transition_regions(geom: EagleViewGeometry, confirmed_selection: Mapping[str, Any], shake_measurements, profile_for_face=None,
                        unsupported_out: list | None = None) -> list[dict[str, Any]]:
    """Shade the tear-off band of every ACTIVE transition (Path A or Path B), on EVERY facet it
    carves — including facets that also carry a valley repair.

    THE DIAGRAM READS FROM THE MATH, NEVER THE REVERSE. The scope counts this band, so the diagram
    must draw it — otherwise the picture and the numbers disagree, which is exactly the failure the
    regression's diagram==count check exists to catch.

    BUG FIX (v56): this loop used to SKIP any facet that carried a valley component, on the false
    assumption that the valley zone it had already drawn contained the band. It does not.
    module2_assembly threads the bands into the SAME affected_area call as that facet's valley
    events, so the SCOPE's valley component is the UNION of valley zone + band. The DIAGRAM's valley
    zone, however, comes from module1_service — which NEVER receives the bands. So the band was in
    the scope and absent from the picture: on Yager (L79 confirmed + the Q side of L83/L84 repaired)
    the diagram was 11.3 SF short; on Devore (L24 confirmed + a valley on O) it was missing the whole
    70.4 SF upper band. It also punched a hole in the page-2 Continue gate, which reads the DIAGRAM
    events to decide whether a penetration sits in an affected zone.

    ONE ZONE AUTHORITY. The fix is NOT to thread bands into module1_service as well — that would
    leave two zone derivations to keep in step by hand, which IS the bug. The band's region is
    derived here, once, as the INCREMENTAL area it contributes beyond everything else already drawn
    on that facet:

        net_zone = zone(that facet's other events + band) MINUS zone(that facet's other events)

    Union-correct by construction: the region added is exactly what the band opens up beyond the rest
    of that facet, so diagram total == scope total and no pixel is counted twice. Where a valley zone
    already sweeps the band (Yager's V under the default selection), net_zone is empty and the band
    adds ZERO — the anchor cannot move.

    "That facet's other events" is whatever the SCOPE nets the band against on that facet, mirrored
    exactly:
      * VALLEY facet — module2_assembly's `_single_valley_area` / `_multi_valley_union_area` pass the
        bands into affected_area alongside the valley events and the penetrations, and NOT the
        appurtenances (an appurtenance is its own component, already netted against the valley zone).
        So the "other events" here are the valley events + penetrations.
      * NON-VALLEY facet — module2_assembly emits a standalone transition component whose area is
        netted against that facet's appurtenances + penetrations. Unchanged from v55.

    The SHAKE COUNT follows the same mirror, because EA is ceil()ed once PER SCOPE COMPONENT:
      * VALLEY facet — the band lives INSIDE the valley component, which ceils the union once. The
        band region therefore carries the INCREMENTAL count, count(union) - count(valley alone), so
        that valley_region_EA + band_region_EA == the component's single ceil. Counting ceil(net_SF)
        instead would over-count by up to one shake per band.
      * NON-VALLEY facet — the band IS its own scope component, so it carries ceil(net_SF), exactly
        as the scope does. Unchanged from v55.
    """
    import numpy as _np
    from module2_assembly import _confirmed_appurtenance_geometries_for_face, _penetrations_with_user_footprints
    from transition_events import engine_bands, transition_bands_by_face

    # FRAME MB-01a r1 (MB01-F01 / C01): THE held-transition authority (transition_events.held_transitions) decides what
    # is pictured, exactly as it decides what is billed. transition_bands_by_face already carves NO band for a held edge
    # (a non-coursed system on both facets, or a non-valley SYSTEM BOUNDARY), so no wood-shake course band is ever drawn
    # on a membrane; each held edge is listed ONCE as unsupported, in the authority's own words and kind, so the page
    # can tell a held edge from a computed one. ARC-06a r1's cross-material case is the SYSTEM_BOUNDARY kind of the same
    # rule (it computed its own list here; one authority now). Only on the registry-aware path (profile_for_face given).
    bands_by_face = transition_bands_by_face(geom, confirmed_selection, shake_measurements)
    if profile_for_face is not None and unsupported_out is not None:
        from transition_events import held_transitions
        for _eid, _h in sorted(held_transitions(geom, confirmed_selection).items()):
            unsupported_out.append({
                "event_label": f"Transition {_eid}", "facet_id": f"{_h['face_a_id']}+{_h['face_b_id']}",
                "kind": _h["kind"], "reason": _h["reason"]})
    if not bands_by_face:
        return []

    # The valley events the SCOPE unions the band into, per facet. Notch members are deliberately
    # absent: module2_assembly does not thread bands into a notch component either, so a banded notch
    # member is a NON-VALLEY facet on both sides of the seam and stays byte-for-byte as it was.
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
        # FRAME ARC-06a (B1): the facet's own profile; a facet whose package refuses its valley geometry draws no band
        # region here (the refused event is listed once, as unsupported, by _event_regions).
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
        net_zone = _np.asarray(zone_with, bool) & ~_np.asarray(zone_without, bool)      # the DISPLAY region
        cell = float((gx[1] - gx[0]) * (gy[1] - gy[0]))
        # FRAME WS03e (Director v2.408): the region's RAW area — its event raw, its piece count and the D7 share numerator — is
        # the exact governed increment (the zone with the band minus the zone without it, same holes, same exclusions), not a
        # count of display cells; the raster count stays only for a zone that carries no exact geometry.
        _ex_w, _ex_o = getattr(zone_with, "exact", None), getattr(zone_without, "exact", None)
        net_sf = (float(exact_difference_area(_ex_w, _ex_o)) if _ex_w is not None and _ex_o is not None
                  else float(net_zone.sum() * cell))
        if net_sf <= 0:
            continue                          # the facet's own zone already sweeps the band: ZERO new area
        if valley_events:
            # The band is INSIDE the valley component. Carry that component's REMAINDER so the two
            # regions sum to exactly the one component the scope billed (Devore: 161.7 - 91.2 = 70.5,
            # not round(70.44) = 70.4, which would leak 0.1 SF; 349 - 204 = 145 EA, not ceil(70.44)).
            sf_receipt: float | None = round(_round_sf(area_with) - _round_sf(area_without), 1)
            _cw = _event_piece_count(area_with, _fp, face_id, confirmed_selection if profile_for_face else None)
            _co = _event_piece_count(area_without, _fp, face_id, confirmed_selection if profile_for_face else None)
            count: int | None = (None if _cw is None or _co is None else int(_cw - _co))
        else:
            # The band IS its own scope component. Its own area, its own rounding. Unchanged from v55.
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
    # `affected_SF` / `shake_count` are explicit REMAINDER values, supplied ONLY by an incremental
    # transition-band region drawn on a facet whose band the scope counts INSIDE another component
    # (see _transition_regions). Both SF and EA are rounded/ceil()ed ONCE PER SCOPE COMPONENT, so a
    # region that is only PART of a component must carry that component's remainder rather than its
    # own independent rounding — otherwise the two regions sum to 0.1 SF (and up to one shake) less
    # than the single component they are drawing. The POLYGON is always the region's true traced
    # zone; only the receipt it is labelled with is the remainder. Every other event is a component in
    # its own right and derives both values from its own area, exactly as before.
    # FRAME ARC-06a (E): the count is the EVENT'S OWN FACET's package's piece count, or NOT APPLICABLE when that package
    # declares none (a membrane) — then shake_count is 0 (no pieces are billed by piece) and the event says so; a
    # wood-shake EA is never borrowed for it. Events of a declaring package carry exactly the keys they always did.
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
        # FRAME WS03 (D7 F07) / WS03a (B): the event's UNROUNDED area for the per-slope share — its own raw area, unless the
        # caller says explicitly what it contributes (share_raw: 0 for an event unioned into a replacement). A rounded display
        # receipt of 0.0 (a transition band's remainder) never zeroes a positive raw increment. Private: build_diagram_data
        # strips it before returning, so page 2's diagram is unchanged. FRAME WS03d (D2): the raw is already NET of every
        # physical opening (the one affected-area figure the scope bills), so no zone travels with it for a second subtraction.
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
    """Trace the engine zone mask into a JSON-safe polygon ring.

    The affected area is not derived here. The frozen engine returns the zone
    mask and Module 1 returns the verified SF; this exporter only converts the
    occupied mask cells into a drawable rectilinear outline. When ``to_shared``
    is supplied, each traced local point is re-projected into the same shared
    roof frame used by workbench_roof_layout. ``target_area`` is retained for
    call compatibility and intentionally not used for centroid rescaling.
    """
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

    # Preserve the single-ring UI contract. When the mask contains holes or rare
    # disconnected islands, concatenate the rings with zero-area bridge segments.
    # The shoelace area remains the signed sum of the engine mask boundaries, and
    # SVG still receives one closed [x, y] path.  # TODO multi-component
    cleaned_rings = [to_points(ring) for ring in sorted(rings, key=lambda r: abs(_signed_shoelace_area(r)), reverse=True)]
    cleaned_rings = [ring for ring in cleaned_rings if len(ring) >= 4]
    if not cleaned_rings:
        return []

    # Multi-ring: return each connected mask boundary (and hole) as its OWN ring,
    # drawn with fill-rule=evenodd on the client. No zero-area bridge segments, so
    # no stray connector lines. Largest ring first (used for the label centroid).
    if to_shared is None:
        return cleaned_rings
    return [[to_shared(pt) for pt in ring] for ring in cleaned_rings]


def _mask_boundary_rings(arr: Any) -> list[list[tuple[int, int]]]:
    """Return directed boundary rings of a boolean cell mask.

    Nodes are integer grid-corner coordinates (col, row). The directed edges are
    emitted clockwise around True cells, which makes holes naturally carry the
    opposite signed area.
    """
    import numpy as np
    from collections import defaultdict

    mask = np.asarray(arr, dtype=bool)
    if mask.size == 0 or not mask.any():
        return []

    nrows, ncols = mask.shape
    # FRAME IMPFIX33: a cell whose four neighbours are all True adds no edge below, so only the others are visited, in the same
    # row-by-row order. Cells on the array's border are never treated as inner; slices only, so nothing wraps around.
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
    """Choose a deterministic continuation at a boundary corner."""
    if len(candidates) == 1:
        return candidates[0]

    dx = current[0] - prev[0]
    dy = current[1] - prev[1]
    # Prefer right turn, then straight, then left, then reverse for clockwise
    # cell boundaries with the occupied mask on the right-hand side.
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
    """Return one occupied [start,end] column run per occupied row."""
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
    """Keep the largest 4-connected mask component without new dependencies."""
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
    """Preserve the engine's surface-area receipt after shared-frame placement.

    The shared roof frame is the parser POINT x/y drawing frame.  For pitched
    facets, a 3D -> x/y projection naturally has smaller shoelace area than the
    surface-area returned by affected_area.  The UI still needs the verified SF
    receipt to reconcile, so after landing the polygon in the shared frame we
    scale about its centroid to keep the polygon's drawable area equal to the
    frozen engine affected area.  This changes only drawing coordinates.
    """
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


# local/shared affine helpers are imported from workbench_roof_layout so layout export
# and diagram drawing share one coordinate transform implementation.

def _grid_res(values: Sequence[float]) -> float:
    return abs(float(values[1]) - float(values[0])) if len(values) > 1 else 0.04


# FRAME WS02 (Director v2.384 D7) / WS03 (Director v2.391 D7 F07-F10). Formula Spec v3.4 (the percentage paragraph after the
# per-line ceil rule) and Program Logic v2.5 (OUTPUT; step 6): "Percentage = affected_SF / slope_SF, where slope_SF is the MERGED
# PHYSICAL SLOPE net of the same penetration holes the affected-area numerator subtracts (net/net — hidden-line separated facets
# are artificial EagleView divisions, not separate roof planes). Displayed for user verification. At >= 75% of the merged slope,
# flag FULL FACET REPLACEMENT for user decision."
#   WS03/WS03a: the decision is on RAW figures — the events' unrounded post-union areas net of the laid-over holes their zones
#   cover, over the slope's raw area net of the union of ALL its actual holes (WS03a, Director v2.393 B: the same holes on both
#   sides) — compared across the declared precision; display rounding is separate. The share threshold is the WOOD SHAKE package's
#   own declaration (FULL_FACET_REPLACEMENT_FLAG_SHARE in its module), found through its registry entry; a package that declares
#   none (MODBIT, any future package) is never flagged. Incomplete attribution or an unavailable denominator is reported as
#   such, never as an authoritative share or flag.
_RAW_KEY = "_affected_SF_raw_ws03"
from fractions import Fraction as _Fraction


def _declared_flag_share(system_id):
    """The full-facet-replacement share a roof-system package DECLARES for itself, or None. Read from the package module that
    registered the system's own expand_scope (the registry entry, unchanged): no new registry field, no operation type, no
    package name in core. A value outside (0, 1] is treated as no declaration."""
    import sys as _sys
    try:
        from roof_systems import get as _rs_get
        entry = _rs_get(system_id)
    except Exception:                                         # an unregistered or unresolved system declares nothing
        return None
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    v = getattr(mod, "FULL_FACET_REPLACEMENT_FLAG_SHARE", None)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0.0 < float(v) <= 1.0):
        return None
    return float(v)


def _physical_slopes(geom: EagleViewGeometry, excluded=frozenset()) -> list:
    """Merged physical slopes: the roof faces joined by HIDDEN lines on one plane, by the SAME authority that builds merged-slope
    (notch) candidates (notch_candidate_emitter's hidden same-plane pairs and connected groups); every other roof face is its own
    slope. FRAME WS03: a facet the claim EXCLUDES is not a member of any slope (it is not in this claim's scope). Sorted member
    tuples, in a stable order; a group left empty by exclusion is dropped."""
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
    """Area of a hole polygon INSIDE the facet polygon (its actual intersection). Exact (Sutherland-Hodgman) when the facet is
    convex; otherwise a 0.01 ft sample of the hole's own bounding box, which bounds the error far below the 0.1 SF display."""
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


_LATTICE_FT = 0.01      # FRAME WS03a (B): hole-union sample spacing (ft); each sample stands for 0.0001 SF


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
    """FRAME WS03a (B): EVERY actual hole of a member facet, any size — the XML openings (all of them, not only the >= 0.5 SF the
    repair zones carve) and the confirmed user footprints — each with whether it is DIMENSIONAL (the unchanged
    module2_assembly._dimensional_pens authority). FRAME WS03d (D2): every opening with area is dimensional and every zone
    carves it, so the flag no longer separates anything. Facet-local frame."""
    from module2_assembly import _dimensional_pens, _user_footprints_for_face
    ef = geom.engine_facet(str(face_id))
    polys = [[(float(x), float(y)) for x, y in h] for h in ef.penetrations]
    polys += [[(float(x), float(y)) for x, y in h] for h in _user_footprints_for_face(confirmed_selection or {}, str(face_id))]
    return ef.facet, [(h, bool(_dimensional_pens([h]))) for h in polys if len(h) >= 3]


def _lattice_samples(facet, polys, exclude=()):
    """Sample points (facet-local) of the UNION of `polys` inside the facet and outside every polygon in `exclude`, on ONE
    lattice (k * 0.01 + 0.005 ft), so overlapping or duplicate holes are counted once."""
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
    """FRAME WS03a (B, Director v2.393): a member facet's RAW area net of the UNION of ALL its actual holes (XML openings of every
    size and user footprints, a duplicate or overlapping pair counted once), each by its actual intersection with the facet —
    and the precision of that figure. An isolated hole in a convex facet is exact (polygon clipping); a cluster of
    overlapping holes, or a non-convex facet, is sampled at 0.01 ft and its bound is the holes' perimeters x 0.005 ft.
    Returns (net_SF, bound_SF). Unrounded. The replacement scope and the whole-roof display keep their own basis.
    FRAME WS03j2 (Director v2.429 D2): `extra_holes` — the OTHER members' actual holes placed in this facet's frame — join the
    same union, so an opening that crosses the hidden line is clipped by each member it covers and counted once in all
    (only those whose box meets this facet are kept; with none, the figure is exactly the old one)."""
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
    """FRAME WS03 (D7 F07), basis corrected by WS03a (B): the member facet's raw area net of the union of ALL its actual holes
    (see _slope_member_hole_basis). Also the raw a full replacement of the facet contributes to its slope's numerator."""
    return _slope_member_hole_basis(geom, face_id, confirmed_selection)[0]


def _share_decision(a, a_bound, d, d_bound, share) -> str:
    """FRAME WS03a (B): FLAG / NO_FLAG only when the raw comparison holds across the declared precision of both figures; else
    WITHIN_PRECISION (never a guessed side). With no hole approximation (both bounds 0) the comparison is the exact WS03 one.
    FRAME WS03e (D7b): the numerator's bound is the declared exact-integration rounding bound, so it is no longer 0."""
    s = _Fraction(str(share)); A = _Fraction(a); D = _Fraction(d); BN = _Fraction(a_bound); BD = _Fraction(d_bound)
    if BN == 0 and BD == 0:
        return "FLAG" if A >= s * D else "NO_FLAG"
    if A - BN >= s * (D + BD):
        return "FLAG"
    if A + BN < s * (D - BD):
        return "NO_FLAG"
    return "WITHIN_PRECISION"


def _slope_shares(geom: EagleViewGeometry, events, confirmed_selection: Mapping[str, Any]) -> list:
    """Per merged physical slope that carries affected area, on a package that DECLARES the share. FRAME WS03a (Director v2.393
    B/C; corrected by WS03d D2): the NUMERATOR is the events' raw post-union area as billed (each event already the union
    increment its component billed, so a coverage union contributes once, and already net of every physical opening); the
    DENOMINATOR is the members' raw area net of the union of ALL their actual holes — the same holes on both sides, once. A flag is information for the user's decision: it
    changes no selection, no scope and no saved state; a slope already fully replaced has no decision pending.
    NO authoritative flag or boolean without COMPLETE attribution, a usable denominator and an eligible slope:
      * an event whose facets do not fall in exactly one slope, or whose raw area is absent, is never attributed by guess — it is reported (even when it is the only thing to report), and while one exists
        every slope's share is a LOWER BOUND: state PROVISIONAL (reason incomplete_attribution), flag False, with
        lower_bound_reaches_share saying whether the attributed area alone already reaches the share;
      * a complete share whose comparison falls within the declared precision of the denominator's hole figure is PROVISIONAL (reason
        within_precision), flag False — never a guessed side;
      * a zero / unavailable denominator is UNAVAILABLE."""
    excluded = frozenset(str(f) for f in (_excluded_facets(confirmed_selection) or ()))
    slopes = _physical_slopes(geom, excluded)
    slope_of = {f: g for g in slopes for f in g}
    replaced = {str(_confirmed_mapping(_it)["face_id"]) for _it in confirmed_selection.get("replaced_facets", [])}
    affected: dict = {}
    n_events: dict = {}                               # FRAME WS03e (D7b): area terms behind each slope's numerator
    unattributed: list = []
    reasons: dict = {}
    for e in events:
        ids = _facet_ids_of(e.get("facet_id"))
        if ids and all(i in excluded for i in ids):
            continue                                  # an excluded facet carries no in-scope event; nothing to attribute
        owners = {slope_of.get(i) for i in ids}
        label = str(e.get("event_label"))
        if not ids or None in owners or len(owners) != 1:
            unattributed.append(label); reasons[label] = "not_in_one_slope"
            continue
        raw = e.get(_RAW_KEY)
        if raw is None:                               # WS03a (B): never the display value in its place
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
            continue                                  # no package-owned share (MODBIT / undeclared / mixed): no row
        share = shares.pop()
        # FRAME WS03j2 (Director v2.429 D2): the DENOMINATOR is the physical slope's area net of the union of EVERY actual
        # opening (XML and user) of ANY member, clipped by each member it covers — so a hole crossing the hidden line is
        # subtracted whole, once. Each member's holes are placed in the others' frames (one plane: module2's fitted map);
        # frames that do not describe one plane give no denominator (never a guessed one). The numerator is untouched.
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
                            extra.append(q)       # only a hole that can reach this member; none -> the old call, unchanged
                basis.append(_slope_member_hole_basis(geom, f, confirmed_selection, extra) if extra
                             else _slope_member_hole_basis(geom, f, confirmed_selection))
        else:
            basis = [_slope_member_hole_basis(geom, f, confirmed_selection) for f in g]
        slope_sf = float(sum(b[0] for b in basis)) if frames_ok else 0.0
        d_bound = float(sum(b[1] for b in basis))
        # FRAME WS03d (Director v2.406 D2): the numerator is the events' raw post-union area AS BILLED — already net of every
        # physical opening once and integrated exactly (D3) — so nothing is subtracted here a second time (WS03a/b did).
        # FRAME WS03e (Director v2.408 D7b): that raw is integrated bias-free, and its precision is the DECLARED rounding bound
        # (geometry_core.exact_area_bound: two area terms per event — an increment is a difference — on every member facet), not
        # zero; an exact tie is therefore never decided on rounding: it is PROVISIONAL within_precision unless proved past the bound.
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
            state = decision                          # FLAG / NO_FLAG: complete, usable, eligible, decided past the bounds
        out.append({
            "slope_id": "+".join(g),
            "member_face_ids": list(g),
            "affected_SF": round(a, 1),               # DISPLAY values; the decision above used the raw ones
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


if __name__ == "__main__":
    # FRAME ARC-04a: the self-receipt `_run_receipts` MOVED, byte-for-byte, to
    # verification/workbench_diagram_receipts_regression.py (it held a shipped material-term site) and now runs in the
    # suite. Running this module no longer runs it; it says where it went and exits non-zero rather than passing silently.
    import sys as _sys
    print("deploy/workbench_diagram_data.py: the diagram self-receipt moved to "
          "verification/workbench_diagram_receipts_regression.py (FRAME ARC-04a).")
    _sys.exit(2)
