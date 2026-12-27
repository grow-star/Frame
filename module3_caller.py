#!/usr/bin/env python3
"""Module 3 render-prep caller.

Projection only: turns real upstream outputs into the Module 3 renderer read-map
contract. It performs no geometry, scope, comparison, or prose authoring.
"""

from __future__ import annotations

import copy
from typing import Any, Iterable, Mapping, Optional, Sequence

from manual_carrier_entry import building_labels   # FRAME IMPFIX6: the ONE authority on a building's words in the report
from module3_render_engine import own_citation, render
from scope_argument_builder import required_work_of, supported_references   # FRAME IMPFIX26
from module3_keying import dual_field_ids, FIELD_BASIS_PHYSICAL_LINES   # FRAME MB01d-K9 r1e: the ONE comparison-basis resolver

DIAGRAM_PENDING = "DIAGRAM_PENDING_PAGE2"


def build_module3_inputs(
    module1_result: Any,
    module2_result: Any,
    comparison_result: Optional[Mapping[str, Any]],
    argument_pack: Mapping[str, Any],
    verified_claim_info: Mapping[str, Any],
    carrier_summary: Optional[Mapping[str, Any]],
    photos: Optional[Sequence[Any]] = None,
    attachments: Optional[Sequence[Mapping[str, Any]]] = None,
    reference_tags: Optional[Sequence[str]] = None,
    diagram_pct: Optional[float] = None,
    non_roof_summary: Optional[Mapping[str, Any]] = None,
) -> Mapping[str, Any]:
    """Project locked upstream outputs into the renderer read-map contract.

    diagram_pct: the authoritative percentage of the roof affected, from the SAME diagram data the
    page-2 totals come from. Optional — when absent the renderer OMITS the phrase rather than
    printing a placeholder token.
    """
    sc = _project_scope_comparison(comparison_result, module2_result)
    # v72 DEFECT 2 (no-haul-off): carry the carrier-derived stated gaps into the comparison section.
    if isinstance(carrier_summary, Mapping) and carrier_summary.get("stated_gaps"):
        sc = {**dict(sc), "stated_gaps": list(carrier_summary.get("stated_gaps"))}
    # FRAME IMPFIX6 (D2): on several buildings a statement belongs to one of them. Only a building with scoped work gets it, under its label.
    if isinstance(carrier_summary, Mapping) and carrier_summary.get("stated_gaps_by_building"):
        _labels = _building_labels(module2_result)
        _scoped = {str(s or "") for s, ls in ((module2_result.get("aggregated_scope_by_structure", ()) if isinstance(module2_result, Mapping)
                                               else getattr(module2_result, "aggregated_scope_by_structure", ())) or ()) if ls}
        _mine = sorted((_labels[s], g) for s, g in carrier_summary["stated_gaps_by_building"].items() if s in _scoped and _labels.get(s))
        if _mine:
            sc = {**dict(sc), "stated_gaps": [*(sc.get("stated_gaps") or ()), *(f"{label}: {g}" for label, g in _mine)]}
    sc = {**dict(sc), **_required_by_building(comparison_result, module2_result, verified_claim_info.get("roof_structure_id"))}   # FRAME IMPFIX29
    css = _project_css(comparison_result, carrier_summary)
    inputs = {
        "VCI": dict(verified_claim_info),
        "M1": _project_m1(module1_result, module2_result, diagram_pct),
        "M2": _project_m2(module2_result, argument_pack, reference_tags, verified_claim_info.get("roof_structure_id")),
        "CSS": css,
        "SC": sc,
        "P2": _project_p2(sc, css),
        "P3": _project_p3(argument_pack, photos, attachments, non_roof_summary),
    }
    return {"status": "MODULE3_INPUTS_READY", "inputs": inputs, "sc": sc, "diagram_status": DIAGRAM_PENDING}


def render_module3_report(module3_projection: Mapping[str, Any]) -> Mapping[str, Any]:
    """Run the production render engine on an already-built projection."""
    return render(module3_projection["inputs"], module3_projection["sc"])


def _project_scope_comparison(comparison_result: Optional[Mapping[str, Any]], module2_result: Any) -> Mapping[str, Any]:
    if comparison_result and comparison_result.get("status") == "CARRIER_NEEDS_ESTIMATE_SELECTION":
        return {"mode": "REQUIRED_SCOPE_ONLY", "comparison_precondition": "CARRIER_NEEDS_ESTIMATE_SELECTION",
                "lines": [], "required_scope": _required_scope_from_module2(module2_result),
                "shake_dual": _shake_dual_from_required(comparison_result.get("required")),
                "structure_alignments": []}
    # The carrier's building names do not line up with the scoped structures — the comparison is
    # withheld and the required scope is presented one-sided, the same graceful degradation the
    # multi-estimate gate uses. The renderer states WHY (the mapping is unset) rather than guessing.
    if comparison_result and comparison_result.get("status") == "CARRIER_NEEDS_STRUCTURE_MAPPING":
        return {"mode": "REQUIRED_SCOPE_ONLY", "comparison_precondition": "CARRIER_NEEDS_STRUCTURE_MAPPING",
                "lines": [], "required_scope": _required_scope_from_module2(module2_result),
                "shake_dual": _shake_dual_from_required(comparison_result.get("required")),
                "unmapped_carrier_structures": list(comparison_result.get("unmapped_carrier_structures") or ()),
                "scoped_structures_without_carrier": list(comparison_result.get("scoped_structures_without_carrier") or ()),
                "structure_alignments": []}

    comparison = None
    if comparison_result:
        comparison = comparison_result.get("scope_comparison", comparison_result)
    if not isinstance(comparison, Mapping):
        comparison = {"mode": "REQUIRED_SCOPE_ONLY", "comparison_precondition": "NO_RESOLVED_COMPARISON", "lines": []}

    sc = dict(comparison)
    sc.setdefault("mode", "REQUIRED_SCOPE_ONLY")
    sc.setdefault("lines", [])
    sc.setdefault("comparison_precondition", "NO_RESOLVED_COMPARISON")
    sc.setdefault("estimate_name", _estimate_name(comparison_result))
    sc.setdefault("structure_alignments", [{"program_structure_id": "DWELLING", "carrier_structure_id": "DWELLING", "confirmed": True}]
                  if sc.get("mode") == "COMPARISON" else [])
    sc["lines"] = [_with_field_citation(_line_with_render_defaults(line), (comparison_result or {}).get("required"))   # MB01d-K9 r1e
                   for line in sc.get("lines", [])]
    sc.setdefault("shake_dual", _shake_dual_from_lines(sc["lines"], comparison_result))
    sc.setdefault("required_scope", _required_scope_from_comparison(comparison_result, module2_result))
    # PER-STRUCTURE §5: carry each scoped structure's own comparison lines through to the renderer. The
    # heading is resolved downstream from M2.structure_blocks (ONE heading authority for §3 and §5).
    # Absent for a single-structure roof, so §5 renders byte-identically.
    if comparison_result and comparison_result.get("structure_comparisons"):
        sc["structure_comparisons"] = [
            {"structure_id": b.get("structure_id"),
             "mode": (b.get("scope_comparison") or {}).get("mode", "COMPARISON"),
             "lines": [_with_field_citation(_line_with_render_defaults(line), b.get("required"))   # FRAME MB01d-K9 r1e
                       for line in ((b.get("scope_comparison") or {}).get("lines") or [])]}
            for b in comparison_result["structure_comparisons"]]
    return sc


def _required_by_building(comparison_result: Optional[Mapping[str, Any]], module2_result: Any, roof_structure_id: Optional[str]) -> Mapping[str, Any]:
    """FRAME IMPFIX29 (Owner v2.538): the required scope as one table for each selected building, for a report without a comparison; {} with fewer than
    two. The figures are the comparison step's own per-building views. A withheld comparison has none, so there each building's lines are listed as they
    are, as the claim's are today. Every row cites that building's own lines, never another building's standard."""
    lines = {str(g["structure_id"]): g["lines"] for g in _m2_required_lines_by_structure(module2_result) if g["lines"]}
    if len(lines) < 2:
        return {}
    given = {str(x["structure_id"]): x["required_view"] for x in (comparison_result or {}).get("required_by_building") or ()}
    out = []
    for b in _structure_blocks(module2_result, roof_structure_id):           # the order and headings of section 3
        sid = str(b["structure_id"])
        if sid not in lines:
            continue
        view = given.get(sid) or {"required_scope": [{"category_id": l["category_id"], "quantity": l["qty"], "unit": l["unit"], "citation": l["citation"]}
                                                     for l in lines[sid]]}
        if sid in given:
            view = dict(view, required_scope=[dict(r, citation=own_citation(lines[sid], r["category_id"])) for r in view["required_scope"]])
        out.append({"structure_id": b["structure_id"], "heading": b["heading"], "view": dict(view, mode="REQUIRED_SCOPE_ONLY")})
    return {"required_by_building": out}


def _project_css(comparison_result: Optional[Mapping[str, Any]], carrier_summary: Optional[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    if carrier_summary is None:
        return None
    if comparison_result and comparison_result.get("status") == "CARRIER_NEEDS_ESTIMATE_SELECTION":
        return {
            "present": True,
            "parser_status": "NEEDS_CONFIRMATION",
            "acknowledged": dict(carrier_summary.get("acknowledged", {})),
            "reference_totals": dict(carrier_summary.get("reference_totals", {})),
            "platform_identity": _platform_identity(carrier_summary),
        }
    if not comparison_result or comparison_result.get("status") not in ("COMPARISON_READY", "REQUIRED_SCOPE_ONLY"):
        return None
    if comparison_result.get("status") != "COMPARISON_READY":
        return None
    return {
        "present": True,
        "parser_status": carrier_summary.get("parser_status", "SUCCESS"),
        "input_state": carrier_summary.get("input_state"),
        "acknowledged": dict(carrier_summary.get("acknowledged", {})),
        "reference_totals": dict(carrier_summary.get("reference_totals", {})),
        "platform_identity": _platform_identity(carrier_summary),
    }


def _project_m1(module1_result: Any, module2_result: Any, diagram_pct: Optional[float] = None) -> Mapping[str, Any]:
    return {
        "affected_polygons": DIAGRAM_PENDING,
        "affected_SF": {"total": _affected_display(module2_result)},
        "facet_valley_assignments": DIAGRAM_PENDING,
        # The real number, from the SAME diagram data the totals come from. DIAGRAM_PENDING_PAGE2 was
        # a leftover from when the diagram was a stub and page-2 data did not exist. It does now.
        # If it is genuinely unavailable the renderer OMITS the phrase — it never prints a token.
        "authoritative_pct": ({"of roof": f"{float(diagram_pct):.2f}%"} if diagram_pct is not None else {}),
        # v63 DEFECT 4: §4 needs to know the roof is (partly) a replacement so it can draw it as
        # replaced and show the legend swatch. Designators from the SAME source §3 uses.
        "replacement_facets": (list(getattr(module2_result, "replacement_facets", ()) or ())
                               if not isinstance(module2_result, Mapping)
                               else list(module2_result.get("replacement_facets", ()) or ())),
    }


def _project_m2(module2_result: Any, argument_pack: Mapping[str, Any], reference_tags: Optional[Sequence[str]], roof_structure_id: Optional[str] = None) -> Mapping[str, Any]:
    def _facets(name):
        if isinstance(module2_result, Mapping):
            return list(module2_result.get(name, ()) or ())
        return list(getattr(module2_result, name, ()) or ())
    work = argument_pack.get("work") or required_work_of(module2_result)       # FRAME IMPFIX26: the pack's one derivation; made here only without it
    return {
        "work": work,
        "required_lines": _m2_required_lines(module2_result),
        "required_lines_by_structure": _m2_required_lines_by_structure(module2_result),
        # FRAME v106.1: facets this claim did NOT scope, and the area each withheld. Empty for every claim
        # that excludes nothing, so those reports render byte-identically.
        "system_boundary_disclosures": _m2_boundary_disclosures(module2_result),
        # v69: ordered per-structure blocks for §2's dual and §3's slope callouts (empty for a single
        # structure, so those sections render byte-identically).
        "structure_blocks": _structure_blocks(module2_result, roof_structure_id),
        # FRAME IMPFIX6: {building id: its words}, so no section prints an id. One building has no words ("").
        "building_labels": _building_labels(module2_result),
        "per_shake_reasoning": argument_pack.get("per_shake_labor_explanation") or argument_pack.get("wood_shake_method_explanation"),
        "citations": supported_references(work, reference_tags or ())[0],       # FRAME IMPFIX26: by the work each package declares they support
        "material_list_ref": "Material list (internal estimating support)",
        # v61 full slope replacement: which facets are replacement vs repair (designators).
        "replacement_facets": _facets("replacement_facets"),
        "repair_facets": _facets("repair_facets"),
        # v71 DEFECT 3: eave ICE & WATER metadata (basis, coverage, layer count) or None. The report
        # cites the basis and states the layer count as a consequence; it never narrates a defaulted
        # soffit (that warning lives on page 2).
        "eave_iws": (module2_result.get("eave_iws") if isinstance(module2_result, Mapping)
                     else getattr(module2_result, "eave_iws", None)),
        # FRAME MB-01b R5a r1 (Owner 13-path amendment, DEP-02): the engine's validated per-run wall facts — the run, its
        # structure and length, and the termination / cant answer in the engine's own words, INCLUDING the affirmative facts
        # that bill no line (no separate termination, a retained cant, no cant required). Read-only, independent of the
        # comparison; present ONLY when a billed wall run exists, so every other report's inputs are unchanged.
        **_m2_wall_runs(module2_result),
        # FRAME MB-01b Q5-LAYERS r1: the engine's confirmed whole-facet layer facts (removed layers as UNPRICED physical facts,
        # retained layers, installed boards, buildup change) for every RELEASED facet. Read-only, independent of the comparison;
        # present ONLY when a released layer stack exists, so every other report's inputs are unchanged.
        **_m2_layer_stacks(module2_result),
        # FRAME MB-01c / Q8-A r1: the engine's shared low-slope objects (status, hosts, facets, operations, inclusions, lines,
        # superseded identity lines, facts, holds, receipts), copied from its echo. Present ONLY when the claim carries one, so
        # every other report's inputs are unchanged.
        **_m2_low_slope_components(module2_result),
    }


def _m2_wall_runs(module2_result: Any) -> Mapping[str, Any]:
    """FRAME MB-01b R5a r1: {"wall_runs": [...]} for every wall run the engine BILLED (complete answers), else {}. Each entry is
    copied from the engine's echo (module2 result `wall_runs`); nothing is computed, validated or re-worded here."""
    echo = (module2_result.get("wall_runs") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "wall_runs", ())) or ()
    rows = []
    for e in echo:
        if not isinstance(e, Mapping) or e.get("status") != "BILLED":
            continue
        facts = e.get("facts") or {}
        answers = e.get("answers") or {}
        row = {"line_id": e.get("line_id"), "designators": e.get("designators"),
               "structure_id": e.get("structure_id"), "run_LF": e.get("run_LF"), "edge_type": e.get("edge_type"),
               "termination": answers.get("termination"), "cant": answers.get("cant"),
               "termination_fact": facts.get("termination"), "cant_fact": facts.get("cant")}
        # FRAME MB-01b R5b r1: a BILLED parapet run (estimator-designated or native EagleView PARAPET) also carries the engine's
        # parapet facts verbatim — sections, areas, derivation, operation / coverage, source. Copied, never computed here; an
        # ordinary run's projection is unchanged (no added key).
        if isinstance(facts.get("parapet"), Mapping):
            row["designation"] = "PARAPET"
            row["parapet"] = dict(facts["parapet"])
        rows.append(row)
    return {"wall_runs": rows} if rows else {}


def _m2_layer_stacks(module2_result: Any) -> Mapping[str, Any]:
    """FRAME MB-01b Q5-LAYERS r1: {"layer_stacks": [...]} for every facet the engine RELEASED with confirmed layer facts, else {}.
    Each entry is copied from the engine's echo (module2 result `layer_stacks`); nothing is computed, validated or re-worded here."""
    echo = (module2_result.get("layer_stacks") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "layer_stacks", ())) or ()
    rows = []
    for e in echo:
        if not isinstance(e, Mapping) or e.get("status") != "RELEASED":
            continue
        rows.append({k: (copy.deepcopy(e.get(k))) for k in ("face_id", "designator", "structure_id", "assignment_id",
                                                             "assignment_kind", "area_SF", "deck", "removal_facts", "retained",
                                                             "installed", "receipts", "buildup_change_in")})
    return {"layer_stacks": rows} if rows else {}


def _m2_low_slope_components(module2_result: Any) -> Mapping[str, Any]:
    """FRAME MB-01c / Q8-A r1: {"low_slope_components": [...]} — every shared low-slope object of the engine's echo, in object order,
    copied (never recomputed, validated or re-worded here); {} when the claim carries none."""
    echo = (module2_result.get("low_slope_components") if isinstance(module2_result, Mapping)
            else getattr(module2_result, "low_slope_components", ())) or ()
    rows = [copy.deepcopy(dict(e)) for e in echo if isinstance(e, Mapping)]
    return {"low_slope_components": rows} if rows else {}


def _building_labels(module2_result: Any) -> Mapping[str, str]:
    """FRAME IMPFIX6: over the measurement's whole inventory (scoped or not), plus any scoped id it does not hold."""
    def _get(name):
        return (module2_result.get(name, ()) if isinstance(module2_result, Mapping) else getattr(module2_result, name, ())) or ()
    return building_labels([*(s for s, _n in _get("structure_facet_counts")), *(s for s, _l in _get("aggregated_scope_by_structure"))])


def _building_heading(label: str, facets: int) -> str:
    return f"{label} — {facets} facets" if facets else label


def _structure_blocks(module2_result: Any, roof_structure_id: Optional[str]) -> Sequence[Mapping[str, Any]]:
    """Ordered per-structure blocks for §2 (affected area + shake quantity) and §3 (slope callouts).
    EMPTY unless the roof has 2+ structures, so single-structure reports render byte-identically.

    ORDERING (unchanged): the structure the roof measurements represent (the user-asserted roof_structure_id) comes
    FIRST; the others follow, ordered by the trailing integer of their ROOF id (ROOF1, ROOF2, ...) as a deterministic
    tiebreak. When no structure was asserted, the one with the most facets leads, then the same tiebreak.
    HEADING (FRAME IMPFIX6): the building's neutral label. Being first or largest says nothing about which building it is."""
    def _get(name):
        return (module2_result.get(name, ()) if isinstance(module2_result, Mapping)
                else getattr(module2_result, name, ())) or ()
    by_lines = {s: ls for s, ls in _get("aggregated_scope_by_structure")}
    if len(by_lines) < 2:
        return ()
    counts = dict(_get("structure_facet_counts"))
    affected = dict(_get("structure_affected_SF"))
    by_system = {s: dict(v) for s, v in _get("structure_system_affected_SF")}
    repl_by = {s: list(v) for s, v in _get("replacement_facets_by_structure")}
    rep_by = {s: list(v) for s, v in _get("repair_facets_by_structure")}
    # ORDER only: the ASSERTED structure (roof_structure_id) first, else the largest; the rest by the trailing integer of their ROOF id.
    labels = _building_labels(module2_result)
    largest = max(counts, key=lambda s: counts.get(s, 0)) if counts else None
    primary = roof_structure_id if roof_structure_id in by_lines else largest

    import re as _re
    def _tiebreak(s):
        m = _re.search(r"(\d+)$", str(s))
        return (0, int(m.group(1))) if m else (1, str(s))
    ordered = sorted(by_lines, key=lambda s: (0, ()) if s == primary else (1, _tiebreak(s)))

    out = []
    for sid in ordered:
        heading = _building_heading(labels[str(sid or "")], counts.get(sid, 0))       # FRAME IMPFIX6
        out.append({
            "structure_id": sid,
            "heading": heading,
            "affected_SQ": round(float(affected.get(sid, 0.0)) / 100.0, 4),
            "system_SQ": {k: round(float(v) / 100.0, 4) for k, v in (by_system.get(sid) or {}).items()},      # FRAME IMPFIX29: per covering
            "replacement_facets": list(repl_by.get(sid, [])),
            "repair_facets": list(rep_by.get(sid, [])),
        })
    return tuple(out)


def _project_p2(sc: Mapping[str, Any], css: Optional[Mapping[str, Any]]) -> Mapping[str, Any]:
    return {"confirmed_carrier": bool(css), "confirmed_loss_location": True, "selected_estimate": sc.get("estimate_name")}


def _project_p3(argument_pack: Mapping[str, Any], photos: Optional[Sequence[Any]], attachments: Optional[Sequence[Mapping[str, Any]]], non_roof_summary: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
    photo_list = list(photos or ())
    return {
        # A photo may now be a real image: {"src": <data URL>, "caption": ...}. The key used to be
        # id/filename and the dict was STRINGIFIED, so an actual image could never reach §6 — the
        # renderer received "{'src': ..., 'caption': ...}" and drew a placeholder box. Prefer the
        # src, so the report can embed the picture. A plain string still behaves exactly as before.
        "photos": [(p.get("src") or p.get("id") or p.get("filename") or str(p))
                   if isinstance(p, Mapping) else str(p) for p in photo_list],
        "captions": {(p.get("src") or p.get("id") or p.get("filename") or str(p)): p.get("caption", "")
                     for p in photo_list if isinstance(p, Mapping)},
        "summary_prose": argument_pack.get("lead_summary", ""),
        "argument_prose": argument_pack.get("lead_summary", ""),
        "attachments": _attachments(attachments),
        "adjuster_email_subject": argument_pack.get("adjuster_email_subject", ""),
        "adjuster_email_body": argument_pack.get("adjuster_email_body", ""),
        # v66: honest acknowledgment that the whole estimate was read. Names the non-roof trades and a
        # count; renders nothing when there are none. No pricing, no conclusions.
        "non_roof_ack": (dict(non_roof_summary) if (non_roof_summary and non_roof_summary.get("count")) else None),
    }


def _one_line(line: Any) -> Mapping[str, Any]:
    from appurtenance_review import strip_internal_question     # FRAME IMPFIX29: these citations are printed now; a report is built only after the
    category_id = _field(line, "category_id")                   # review is resolved, and the bridge clears the clause from the claim's list alone
    return {
        "item": _field(line, "item", category_id),
        "category_id": category_id,
        "xact_code": _field(line, "xact_code", None),
        "citation": strip_internal_question(_field(line, "citation", None)) or None,
        "qty": _field(line, "qty"),
        "unit": _field(line, "unit"),
        "material_profile_id": _field(line, "material_profile_id"),          # FRAME IMPFIX25
        "gate": _field(line, "gate", "module2"),
    }


def _m2_boundary_disclosures(module2_result: Any) -> Sequence[Mapping[str, Any]]:
    """FRAME v106.1 — one row per facet this claim declined to scope, for the report's §3.

    EMPTY unless the selection excluded a facet, so every other report renders byte-identically. Flattened
    to plain mappings here, like every other M2 payload: the renderer never sees an engine dataclass.
    """
    rows = ((module2_result.get("system_boundary_disclosures", ()) if isinstance(module2_result, Mapping)
             else getattr(module2_result, "system_boundary_disclosures", ())) or ())
    out = []
    for d in rows:
        g = (lambda n: d.get(n) if isinstance(d, Mapping) else getattr(d, n, None))
        out.append({"face_id": g("face_id"), "designator": g("designator"), "edge_id": g("edge_id"),
                    "edge_type": g("edge_type"), "dropped_SF": g("dropped_SF"), "reason": g("reason")})
    return tuple(out)


def _m2_required_lines_by_structure(module2_result: Any) -> Sequence[Mapping[str, Any]]:
    """Per-structure material lists for the report's §3. EMPTY unless the roof has 2+ structures, so a
    single-structure roof renders exactly as before (the renderer falls back to the flat required_lines
    and the output is byte-identical). Each entry carries a human heading and the structure's own lines.
    FRAME IMPFIX6: the heading is the building's neutral label, the same one as in every other section."""
    by_structure = (module2_result.get("aggregated_scope_by_structure", ()) if isinstance(module2_result, Mapping)
                    else getattr(module2_result, "aggregated_scope_by_structure", ()))
    if len(by_structure) < 2:
        return ()
    counts = dict((module2_result.get("structure_facet_counts", ()) if isinstance(module2_result, Mapping)
                   else getattr(module2_result, "structure_facet_counts", ())) or ())
    labels = _building_labels(module2_result)
    out = []
    for sid, lines in by_structure:
        n = counts.get(sid, 0)
        heading = _building_heading(labels[str(sid or "")], n)                        # FRAME IMPFIX6
        out.append({"structure_id": sid, "facet_count": n, "heading": heading,
                    "lines": [_one_line(l) for l in lines]})
    return tuple(out)


def _m2_required_lines(module2_result: Any) -> Sequence[Mapping[str, Any]]:
    out = []
    for line in _aggregated_scope(module2_result):
        category_id = _field(line, "category_id")
        out.append({
            "item": _field(line, "item", category_id),
            "category_id": category_id,
            "xact_code": _field(line, "xact_code", None),
            # The AUTHORITY for this item — what puts it in a proper repair. §5 shows it instead of
            # the tool's bare assertion that something is "required".
            "citation": _field(line, "citation", None),
            "qty": _field(line, "qty"),
            "unit": _field(line, "unit"),
            "material_profile_id": _field(line, "material_profile_id"),      # FRAME IMPFIX25: whose engine made the line; never printed
            "gate": _field(line, "gate", "module2"),
            # (There used to be a SECOND "citation" key here assigning the GATE — a duplicate dict
            # key that silently overwrote the real citation with "AUTO"/"CONFIRM". It is why the
            # authority column could only ever have shown the gate. Removed.)
        })
    return tuple(out)


def _aggregated_scope(module2_result: Any) -> Iterable[Any]:
    if isinstance(module2_result, Mapping):
        return module2_result.get("aggregated_scope", ())
    return getattr(module2_result, "aggregated_scope", ())


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _affected_display(module2_result: Any) -> Any:
    for name in ("affected_SF_display_total", "affected_sf_display_total", "affected_SF", "affected_sf"):
        if hasattr(module2_result, name):
            return getattr(module2_result, name)
        if isinstance(module2_result, Mapping) and name in module2_result:
            return module2_result[name]
    return None


def _required_scope_from_comparison(comparison_result: Optional[Mapping[str, Any]], module2_result: Any) -> Sequence[Mapping[str, Any]]:
    if comparison_result and comparison_result.get("required"):
        return _required_scope_from_required_map(comparison_result["required"], module2_result)
    return _required_scope_from_module2(module2_result)


def _scope_citation_map(module2_result: Any) -> Mapping[str, Any]:
    """{category_id -> Module-2 citation}, plus the folded RIDGE_HIP_CAP (§ v73 DEFECT 4). The same
    authority §5 uses, so the NON-comparison report's 'why' column is populated too — the blank
    ridge/hip cell appeared in both modes because required_scope carried no citation at all."""
    m = {}
    for line in _aggregated_scope(module2_result):
        m[_field(line, "category_id")] = _field(line, "citation", None)
    seen = []
    for c in ("RIDGE_CAPS", "HIP_CAPS"):
        if m.get(c) and m[c] not in seen:
            seen.append(m[c])
    if seen:
        m["RIDGE_HIP_CAP"] = "; ".join(seen)
    return m


def _required_scope_from_required_map(required: Mapping[str, Mapping[str, Any]], module2_result: Any = None) -> Sequence[Mapping[str, Any]]:
    cites = _scope_citation_map(module2_result) if module2_result is not None else {}
    # v85 DEFECT — the required-material-scope table (§4) must list each required item ONCE. A combined
    # key (today only RIDGE_HIP_CAP__combined) carries the SUMMED quantity and names its components in
    # `combined_from`; module3_keying leaves those component keys (RIDGE_CAPS / HIP_CAPS) in the required
    # map beside the combined entry. §5 already folds the components out (module3_comparison_oracle._FOLD);
    # §4 did not, so it printed the ridge/hip quantity twice — once as each component, once as the combined
    # line wearing a second name. Fold the components out here too, taking the set to drop from the combined
    # entry's OWN `combined_from`, so what is folded is exactly what was combined — and only when the
    # combined key is present (a lone component, which module3_keying never emits, would be left untouched).
    # This removes duplicate ROWS only: no quantity is read, summed, or altered — the combined line already
    # carries the correct total that §5 renders.
    folded = {comp for val in required.values() for comp in (val.get("combined_from") or ())}
    return tuple({"category_id": (cat := ("RIDGE_HIP_CAP" if key == "RIDGE_HIP_CAP__combined" else key)),
                  "quantity": val.get("comparison_quantity"), "unit": val.get("comparison_unit"),
                  "citation": _field_lines_citation(val) or cites.get(cat)}   # FRAME MB01d-K9 r1e: each line's own authority
                 for key, val in required.items() if key not in folded)


def _required_scope_from_module2(module2_result: Any) -> Sequence[Mapping[str, Any]]:
    cites = _scope_citation_map(module2_result)
    return tuple({"category_id": _field(line, "category_id"), "quantity": _field(line, "qty"),
                  "unit": _field(line, "unit"), "citation": cites.get(_field(line, "category_id"))}
                 for line in _aggregated_scope(module2_result))


def _shake_dual_from_lines(lines: Sequence[Mapping[str, Any]], comparison_result: Optional[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    # FRAME v106.4: BRIDGE 4 RETIRED HERE — membership, no package picked. A comparison row carries a
    # category, not a system, and the only question is "is this row a FIELD covering?", which membership
    # answers at any package count. (Was v104c: field_category_id(sole_category_package(...)); it raised the
    # moment a second package registered, and was the ELEVENTH such site — found by running the suite, not
    # by reading, because `module3_caller` reaches it only through build_module3_inputs.)
    #
    # LOGGED: a "dual" is a SQ quantity with an EA supporting quantity, which only a COURSED covering has —
    # a membrane bills SQ alone. So on a mixed roof the first matching row is the coursed system's in every
    # case this tree can produce, and the single-system result is unchanged. Resolving it from the row's own
    # system (ScopeLine.material_profile_id, which serialization still drops) is the proper retirement.
    _fids = _dual_field_ids()                    # FRAME MB-01b R3c r1b: the COURSED covering's field id only
    for line in lines:
        if line.get("category_id") in _fids:
            return {"comparison_quantity": line.get("required_quantity"), "comparison_unit": line.get("required_unit", "SQ"),
                    "supporting_quantity": line.get("supporting_quantity"), "supporting_unit": line.get("supporting_unit")}
    if comparison_result:
        return _shake_dual_from_required(comparison_result.get("required"))
    return None


def _shake_dual_from_required(required: Optional[Mapping[str, Mapping[str, Any]]]) -> Optional[Mapping[str, Any]]:
    # FRAME v106.4: BRIDGE 4 RETIRED HERE — membership, no package picked. A category-keyed map carries no
    # system, and the question is only "which key is a FIELD covering?". Keys are checked in sorted order so
    # a mixed map resolves deterministically rather than by dict insertion. Same "a dual needs an EA
    # supporting quantity, which only a coursed covering has" note as _shake_dual_from_lines above.
    if not required:
        return None
    # FRAME MB-01b R3c r1b (F-R3c-REPORT-01): the sorted-first FIELD key is NOT the coursed covering on a mixed roof —
    # MODBIT_FIELD_RR sorts first, so the membrane's area (with its zero EA sentinel) was printed as the shake dual.
    # Only a field id whose own roof system is coursed can carry a dual; with none in the map the dual is OMITTED.
    _fid = next((f for f in sorted(_dual_field_ids()) if f in required), None)
    if _fid is None:
        return None
    shake = required[_fid]
    return {"comparison_quantity": shake.get("comparison_quantity"), "comparison_unit": shake.get("comparison_unit"),
            "supporting_quantity": shake.get("supporting_quantity"), "supporting_unit": shake.get("supporting_unit")}


def _dual_field_ids() -> frozenset:
    """FRAME MB-01b R3c r1b (F-R3c-REPORT-01): the field ids that can carry the SQ / EA dual. FRAME MB01d-K9 r1e
    (F-MBD-CMP-QTY-01; Director v2.216): read from THE ONE comparison-basis resolver the keying itself uses
    (module3_keying.dual_field_ids) — never from course geometry, which a future coursed package would satisfy without
    having the dual. A physical-basis field id is never selected, and its EA sentinel is never read as a supporting count."""
    return dual_field_ids()


def _field_lines_citation(entry) -> Optional[str]:
    """FRAME MB01d-K9 r1e (Owner v2.217): the authority cell of a physical-basis field row of more than one line.
    * Not reconciled (c3, Director v2.218 C2-03): a tied breakdown — each line in the package's OWN words, its quantity and unit,
      and its OWN authority, then the total those lines give, which IS the row's figure (checked; a mismatch RAISES). No word is
      added about what a line is beyond the package's own words and authority.
    * Reconciled with additional lines: every DISTINCT authority, joined (the comparison_caller._view_citations rule); the
      reconciliation sentence states each line with its quantity.
    None (the existing citation stands) for the locked dual, a row of one line, or a reconciled row with no additional line."""
    if not isinstance(entry, Mapping) or entry.get("comparison_basis") != FIELD_BASIS_PHYSICAL_LINES \
            or entry.get("field_reconciled") == "MEASURED_ONLY":
        return None
    lines = [ln for ln in (entry.get("field_lines") or ()) if isinstance(ln, Mapping)]
    if not entry.get("field_reconciled") and len(lines) > 1:
        total = round(sum(float(ln["qty"]) for ln in lines), 4)
        if abs(total - float(entry.get("comparison_quantity") or 0.0)) > 1e-9:
            raise ValueError(f"FRAME: a physical field row's lines ({total}) do not give its figure "
                             f"({entry.get('comparison_quantity')}); no report is produced.")
        return "; ".join(f"{ln['item']}, {float(ln['qty']):.4f} {ln['unit']}" + (f" — {ln['citation']}" if ln.get("citation") else "")
                         for ln in lines) + f"; together {total:.4f} SQ"
    out = []
    for ln in lines:
        c = str((ln or {}).get("citation") or "")
        for part in c.split("; "):
            if part and part not in out:
                out.append(part)
    return "; ".join(out) if len(out) > 1 else None


def _with_field_citation(line: Mapping[str, Any], required: Optional[Mapping[str, Any]]) -> Mapping[str, Any]:
    """A comparison line of a physical-basis field row gains its lines' own authorities (see _field_lines_citation), unless the
    comparison already stated the row's authorities."""
    cit = _field_lines_citation((required or {}).get(line.get("category_id"))) if isinstance(required, Mapping) else None
    if cit is None or line.get("row_citation"):
        return line
    return dict(line, row_citation=cit)


def _line_with_render_defaults(line: Mapping[str, Any]) -> Mapping[str, Any]:
    out = dict(line)
    out.setdefault("citation", "Module 2")
    out.setdefault("carrier_source_lines", [])
    return out


def _estimate_name(comparison_result: Optional[Mapping[str, Any]]) -> Optional[str]:
    if not comparison_result:
        return None
    return comparison_result.get("estimate_name") or comparison_result.get("selected_estimate") or "Estimate"


def _platform_identity(carrier_summary: Mapping[str, Any]) -> Mapping[str, Any]:
    advisory = carrier_summary.get("advisory", {}) if isinstance(carrier_summary.get("advisory"), Mapping) else {}
    return {"platform": carrier_summary.get("platform"),
            "inferred_platform": advisory.get("inferred_platform"),
            "inferred_confidence": advisory.get("inferred_confidence"),
            "inferred_basis": advisory.get("inferred_basis")}


def _attachments(attachments: Optional[Sequence[Mapping[str, Any]]]) -> Sequence[Mapping[str, Any]]:
    if attachments is not None:
        return tuple(dict(a) for a in attachments)
    return (
        {"label": "EagleView Report", "source": "system", "included": True},
        {"label": "Carrier Loss Statement", "source": "system", "included": True},
        {"label": "Repair Estimate", "source": "user_upload", "included": True},
        {"label": "Full Replacement Estimate", "source": "user_upload", "included": True},
        {"label": "Photographs", "source": "system", "included": True},
    )
