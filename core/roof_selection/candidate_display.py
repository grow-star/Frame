#!/usr/bin/env python3
# CHANGELOG 2026-07-04: notch valley_ids threaded from UI; fallback preserves anchor 3691.
"""Layer 2 candidate-display and selection-surfacing helpers.

This module is input surfacing only. It does not compute affected area, scope,
comparison states, or report prose. It packages detected Module 1 candidates into
JSON-native display rows and converts user-confirmed display selections into the
confirmed-candidate payloads consumed by build_confirmation_from_selections.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple

from candidate_emitters import emit_face_candidates, emit_penetration_candidates, emit_valley_candidates
from notch_candidate_emitter import emit_notch_candidates
from notch_candidate_emitter import emit_merged_slope_candidates   # FRAME WS03j (WS-K-08): page 2's merged picks
from confirmation_builder import ConfirmationValidationError, classify_valley_id, classify_valley_id_list, valley_id_text   # FRAME WS03j4 (A)


TYPE_OPTIONS = ("PIPE", "CHIMNEY", "SKYLIGHT")
SIZE_OPTIONS = ("S", "A", "L")


def build_display_model(geom: Any) -> dict[str, Any]:
    """Return JSON-native display rows for the Workbench candidate layer."""
    face_candidates = emit_face_candidates(geom)
    valley_candidates = emit_valley_candidates(geom)
    penetration_candidates = emit_penetration_candidates(geom)
    notch_candidates = emit_merged_slope_candidates(geom)   # FRAME WS03j (WS-K-08)
    face_by_id = {str(candidate.source_ids[0]): candidate for candidate in face_candidates}

    valley_rows: List[dict[str, Any]] = []
    for valley in valley_candidates:
        valley_id = str(valley.params["valley_line_id"])
        bordering = [str(face_id) for face_id in valley.params.get("bordering_roof_face_ids", ())]
        pair_label = _valley_pair_label(geom, bordering, valley_id)
        for face_id in bordering:
            face = face_by_id.get(face_id)
            designator = _face_designator(geom, face_id)
            valley_rows.append({
                "id": f"valley_intersection:{face_id}:{valley_id}",
                "kind": "valley_intersection",
                "confirmed_default": False,
                "face_id": face_id,
                "facet_designator": designator,
                "valley_id": valley_id,
                "valley_source_ids": _json_list(valley.source_ids),
                "face_source_ids": _json_list(face.source_ids) if face is not None else [face_id],
                "bordering_roof_face_ids": bordering,
                "endpoint_ids": _json_list(valley.params.get("endpoint_ids", ())),
                "label": f"Facet {designator} - Valley {valley_id}",
                "combined_label_if_both_facets_confirmed": pair_label,
            })

    appurtenance_rows: List[dict[str, Any]] = []
    for candidate in penetration_candidates:
        params = candidate.params
        pen_id = str(params.get("penetration_face_id") or candidate.source_ids[0])
        host_id = str(params.get("host_facet_id") or "")
        designator = _face_designator(geom, host_id) if host_id else host_id
        default_type = _default_appurtenance_type(params)
        appurtenance_rows.append({
            "id": f"appurtenance:{host_id}:{pen_id}",
            "kind": "appurtenance",
            "confirmed_default": False,
            "host_face_id": host_id,
            "host_designator": designator,
            "penetration_face_id": pen_id,
            "source_ids": _json_list(candidate.source_ids),
            "label": f"Facet {designator} - {_title(default_type)}",
            "type_options": list(TYPE_OPTIONS),
            "default_type": default_type,
            "contacted_default": False,
            "size_class_options": list(SIZE_OPTIONS),
            "requires_size_class_for": ["CHIMNEY"],
            "appurtenance_geometry": _json_value(params.get("appurtenance_geometry")),
            "place_new_status": "DETECTED_ONLY_LAYER3_PLACE_NEW_PENDING",
        })

    notch_rows: List[dict[str, Any]] = []
    for candidate in notch_candidates:
        member_ids = [str(face_id) for face_id in candidate.params.get("member_face_ids", candidate.source_ids)]
        label = _notch_label(geom, member_ids)
        notch_rows.append({
            "id": "notch:" + "+".join(member_ids),
            "kind": "notch",
            "confirmed_default": False,
            "source_ids": _json_list(candidate.source_ids),
            "member_face_ids": member_ids,
            "member_designators": [_face_designator(geom, face_id) for face_id in member_ids],
            "label": label,
            "route": "notch_repairs",
            "diagram_interaction_status": "LAYER3_OPEN",
        })

    return {
        "valley_intersections": valley_rows,
        "appurtenances": appurtenance_rows,
        "notches": notch_rows,
        "place_new_appurtenances": {
            "status": "LAYER3_PENDING",
            "message": "Off-XML user placement is not built in Layer 2.",
        },
    }


def confirmed_candidates_from_selection(geom: Any, selection_dict: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Convert confirmed UI/workbench selections into confirmed candidate payloads.

    This accepts either the five-collection confirmation selection used by the
    existing proof gates, or the Layer-2 display-selection shape.
    """
    # FRAME WS03j7 (Director v2.440 B, I3-a / I3-c): this boundary takes the COMPLETE five-collection confirmed shape or the display
    # shape. A partial confirmed payload used to fall into the display path here and confirm nothing (a silent empty success); it
    # is refused by name - workbench_seam reads absent confirmed keys as empty and always hands over the complete shape. A
    # confirmed payload beside page-shaped rows (two readings) is refused too. Layer rule: no import of the engine's shape reader.
    # FRAME WS03j10 (Director v2.446 R4): hand-placed markers are not candidates - this boundary cannot carry them, so a selection
    # holding any used to come back as an incomplete success (the XML work only, or nothing). Refused by name first, both shapes,
    # with or without geometry: the supported route is workbench_seam (scope) / workbench_diagram_data (drawing), which carry the
    # markers onto the confirmed selection themselves. An empty marker list carries nothing and is accepted.
    if selection_dict.get("user_appurtenance_repairs") not in (None, [], ()):
        raise ConfirmationValidationError(
            "candidate display cannot carry hand-placed markers (user_appurtenance_repairs): they are not candidates and would be "
            "left out of the result. Build the scope through workbench_seam.build_scope_from_ui_selection (or the drawing through "
            "workbench_diagram_data.build_diagram_data), which carries them onto the confirmed selection")
    _present = [k for k in _PIPELINE_KEYS[1:] if k in selection_dict]   # a repair collection marks the confirmed shape
    if _present and not _is_pipeline_confirmation_shape(selection_dict):
        _missing = [k for k in _PIPELINE_KEYS if k not in selection_dict]
        raise ConfirmationValidationError(
            f"candidate display takes the complete five-collection confirmed shape or the display shape; this selection carries "
            f"{', '.join(_present)} without {', '.join(_missing)} (convert it through workbench_seam, which reads absent confirmed keys as empty)")
    if _is_pipeline_confirmation_shape(selection_dict):
        _page = [k for k in ("valley_intersections", "appurtenances", "notches") if selection_dict.get(k) not in (None, [], ())]
        if _page:
            raise ConfirmationValidationError(f"the selection carries the confirmed collections and page-shaped rows ({', '.join(_page)}) - "
                                              f"two readings of one request; send one shape")
        for _k in _PIPELINE_KEYS[1:]:
            if not isinstance(selection_dict.get(_k), (list, tuple)):
                raise ConfirmationValidationError(f"{_k} must be a list of records (a confirmed selection's repair collection)")
        return _confirmed_candidates_from_pipeline_selection(geom, selection_dict)
    # FRAME WS03j8 (Director v2.442 D): a claim list with no confirmed repair collections is neither shape - the display shape's rows
    # claim their own valleys and never read selected_valley_ids, so the list was dropped and nothing confirmed (a silent empty
    # result). Refused by name before any loss or pricing.
    if selection_dict.get("selected_valley_ids") not in (None, [], ()):
        raise ConfirmationValidationError(
            "candidate display takes the complete five-collection confirmed shape or the display shape; this selection carries a "
            "claim list (selected_valley_ids) without the confirmed repair collections, which the display shape does not read "
            "(convert it through workbench_seam, which reads absent confirmed keys as empty)")
    return _confirmed_candidates_from_display_selection(geom, selection_dict)


def _confirmed_candidates_from_pipeline_selection(geom: Any, selection_dict: Mapping[str, Any]) -> list[dict[str, Any]]:
    face_candidates = emit_face_candidates(geom)
    valley_candidates = emit_valley_candidates(geom)
    penetration_candidates = emit_penetration_candidates(geom)
    notch_candidates = emit_merged_slope_candidates(geom)   # FRAME WS03j (WS-K-08)

    confirmed: list[dict[str, Any]] = []
    # FRAME WS03j4 (Director v2.433 A): every valley reference is read by confirmation_builder's ONE classifier before any
    # lookup; this boundary cannot hold, so a malformed one is refused by name (the seam has already held it on its routes).
    _sel_ids = selection_dict["selected_valley_ids"]
    if not isinstance(_sel_ids, (list, tuple)) or any(valley_id_text(v) is None for v in _sel_ids):
        raise ConfirmationValidationError("selected_valley_ids must be a list of valley ids")
    for valley_id in _sel_ids:
        confirmed.append(_ui_confirm(_valley_by_id(valley_candidates, valley_id_text(valley_id))))

    for _ri, row_obj in enumerate(selection_dict["single_valley_repairs"], 1):
        row = _row_at(row_obj, "single_valley_repairs", _ri)
        _refuse_claim_flag(row, "single_valley_repairs", _ri)
        _st, _vid, _problem = classify_valley_id(row)
        if _problem:
            raise ConfirmationValidationError(f"single valley repair on {row.get('face_id')!s:.40}: {_problem}")
        confirmed.append(_ui_confirm(
            _face_by_id(face_candidates, _row_face_id(row, "single valley repair")),
            label=row["label"],
            confirmed_valley_line_ids=(_vid,),
        ))

    for _ri, row_obj in enumerate(selection_dict["multi_valley_facets"], 1):
        row = _row_at(row_obj, "multi_valley_facets", _ri)
        _refuse_claim_flag(row, "multi_valley_facets", _ri)
        _st, _vids, _problem = classify_valley_id_list(row)
        if _problem or _st != "list":
            raise ConfirmationValidationError(f"multi-valley repair on {row.get('face_id')!s:.40}: {_problem or 'valley_ids is missing'}")
        confirmed.append(_ui_confirm(
            _face_by_id(face_candidates, _row_face_id(row, "multi-valley repair")),
            label=row["label"],
            confirmed_valley_line_ids=tuple(_vids),
            include_child_penetrations=row.get("include_child_penetrations", True),
        ))

    for _ri, row_obj in enumerate(selection_dict["penetration_appurtenance_repairs"], 1):
        row = _row_at(row_obj, "penetration_appurtenance_repairs", _ri)
        updates = {
            "label": row["label"],
            "host_face_id": row["host_face_id"],
            "kind_label": row.get("kind_label"),
            "group": row.get("group"),
        }
        if row.get("contacted") is not None:
            updates["contacted"] = bool(row["contacted"])
        if row.get("size_class") not in (None, ""):
            updates["size_class"] = str(row["size_class"])
        # POWER ATTIC VENT operation (cover-only vs fan). This is the SECOND of three sequential
        # allowlists between page 2 and the engine (workbench_seam -> here -> confirmation_builder);
        # a field must be threaded through ALL THREE or it is silently dropped and the engine quietly
        # falls back to its default — which for a cover-only vent means carving area that is not
        # disturbed. Guarded by `not in (None, "")` so nothing changes for any other appurtenance.
        if row.get("operation") not in (None, ""):
            updates["operation"] = str(row["operation"])
        # v71 DEFECT 2: the user-defined appurtenance name (kind_label=OTHER) — SECOND allowlist.
        if row.get("other_label") not in (None, ""):
            updates["other_label"] = str(row["other_label"])
        if row.get("other_category") not in (None, ""):
            updates["other_category"] = str(row["other_category"])
        confirmed.append(_ui_confirm(_penetration_by_id(penetration_candidates, str(row["penetration_face_id"])), **updates))

    for _ri, row_obj in enumerate(selection_dict["notch_repairs"], 1):
        row = _row_at(row_obj, "notch_repairs", _ri)
        # FRAME WS03j3 (B) / WS03j4 (A): a submitted list is kept even when empty; an omitted key stays omitted; null or any
        # other malformed value is refused by name (never the legacy unnamed request)
        _st, _vids, _problem = classify_valley_id_list(row)
        if _problem:
            raise ConfirmationValidationError(f"notch repair {row.get('label')!s:.40}: {_problem}")
        confirmed.append(_ui_confirm(
            _notch_by_members(notch_candidates, row["member_face_ids"]),
            label=row["label"],
            **({"valley_ids": list(_vids)} if _st == "list" else {}),
        ))

    return confirmed


def _confirmed_candidates_from_display_selection(geom: Any, selection_dict: Mapping[str, Any]) -> list[dict[str, Any]]:
    face_candidates = emit_face_candidates(geom)
    valley_candidates = emit_valley_candidates(geom)
    penetration_candidates = emit_penetration_candidates(geom)
    notch_candidates = emit_merged_slope_candidates(geom)   # FRAME WS03j (WS-K-08)

    selected_valleys: set[str] = set()
    face_to_valleys: MutableMapping[str, list[str]] = {}
    face_options: dict[str, dict[str, Any]] = {}

    for _ri, row_obj in enumerate(selection_dict.get("valley_intersections", ()) or (), 1):  # type: ignore[union-attr]
        row = _row_at(row_obj, "valley_intersections", _ri)
        face_id = str(row["face_id"])
        valley_id = str(row["valley_id"])
        selected_valleys.add(valley_id)
        face_to_valleys.setdefault(face_id, [])
        if valley_id not in face_to_valleys[face_id]:
            face_to_valleys[face_id].append(valley_id)
        face_options.setdefault(face_id, {})
        if row.get("include_child_penetrations") is not None:
            face_options[face_id]["include_child_penetrations"] = row.get("include_child_penetrations")

    confirmed: list[dict[str, Any]] = []
    for valley_id in sorted(selected_valleys, key=_id_sort_key):
        confirmed.append(_ui_confirm(_valley_by_id(valley_candidates, valley_id)))

    for face_id in sorted(face_to_valleys, key=_id_sort_key):
        valley_ids = tuple(sorted(face_to_valleys[face_id], key=_id_sort_key))
        updates: dict[str, Any] = {
            "label": _selected_face_label(geom, face_id, valley_ids),
            "confirmed_valley_line_ids": valley_ids,
            "include_child_penetrations": bool(face_options.get(face_id, {}).get("include_child_penetrations", True)),
        }
        confirmed.append(_ui_confirm(_face_by_id(face_candidates, face_id), **updates))

    for _ri, row_obj in enumerate(selection_dict.get("appurtenances", ()) or (), 1):  # type: ignore[union-attr]
        row = _row_at(row_obj, "appurtenances", _ri)
        pen_id = str(row["penetration_face_id"])
        host_id = str(row.get("host_face_id") or row.get("host_facet_id") or "")
        type_value = str(row.get("type") or row.get("kind_label") or "CHIMNEY").upper()
        if type_value.endswith("_FLASH"):
            type_value = type_value.replace("_FLASH", "")
        if type_value == "PIPE_JACK":
            type_value = "PIPE"
        updates = {
            "label": row.get("label") or f"Facet {_face_designator(geom, host_id)} - {_title(type_value)}",
            "host_face_id": host_id,
            "kind_label": type_value,
            "group": row.get("group") or pen_id,
            "contacted": bool(row.get("contacted", True)),
        }
        if row.get("size_class") not in (None, ""):
            updates["size_class"] = str(row["size_class"])
        # v71 DEFECT 2: carry the user-defined name from the display-shaped appurtenances payload.
        if row.get("other_label") not in (None, ""):
            updates["other_label"] = str(row["other_label"])
        if row.get("other_category") not in (None, ""):
            updates["other_category"] = str(row["other_category"])
        confirmed.append(_ui_confirm(_penetration_by_id(penetration_candidates, pen_id), **updates))

    for _ri, row_obj in enumerate(selection_dict.get("notches", ()) or (), 1):  # type: ignore[union-attr]
        row = _row_at(row_obj, "notches", _ri)
        members = tuple(str(v) for v in row.get("member_face_ids", row.get("source_ids", ())))
        confirmed.append(_ui_confirm(_notch_by_members(notch_candidates, members), label=row.get("label") or _notch_label(geom, members)))

    return confirmed


def _ui_confirm(candidate: Any, **updates: Any) -> dict[str, Any]:
    payload = {
        "kind": candidate.kind,
        "source_ids": tuple(candidate.source_ids),
        "origin": candidate.origin,
        "params": deepcopy(candidate.params),
        "confirmed": True,
    }
    payload["params"].update(updates)
    return payload


# FRAME WS03j5 (Director v2.436 B): a lookup that finds nothing is refused BY NAME (it stopped with an empty StopIteration —
# raw, and silently swallowable by any generator above it). The id is shown bounded; the lookup itself is unchanged.
def _named_ref(value: Any) -> str:
    t = "".join(ch for ch in str(value) if ch.isprintable() and ch not in "{}[]")
    return repr(t if len(t) <= 40 else t[:39] + "…")


def _face_by_id(candidates: Sequence[Any], face_id: str) -> Any:
    found = next((candidate for candidate in candidates if candidate.source_ids == (face_id,)), None)
    if found is None:
        raise ConfirmationValidationError(f"unknown roof facet id: {_named_ref(face_id)} is not a roof facet of this roof report")
    return found


def _valley_by_id(candidates: Sequence[Any], valley_id: str) -> Any:
    found = next((candidate for candidate in candidates if candidate.source_ids == (valley_id,)), None)
    if found is None:
        raise ConfirmationValidationError(f"unknown valley id: {_named_ref(valley_id)}")
    return found


def _penetration_by_id(candidates: Sequence[Any], penetration_id: str) -> Any:
    found = next((candidate for candidate in candidates if candidate.source_ids == (penetration_id,)), None)
    if found is None:
        raise ConfirmationValidationError(f"unknown appurtenance id: {_named_ref(penetration_id)}")
    return found


def _notch_by_members(candidates: Sequence[Any], members: Iterable[str]) -> Any:
    key = tuple(sorted((str(value) for value in members), key=_id_sort_key))
    found = next((candidate for candidate in candidates if tuple(candidate.source_ids) == key), None)
    if found is None:
        raise ConfirmationValidationError(f"no merged slope or notch of this roof report has the members {_named_ref('+'.join(key))}")
    return found


def _row_face_id(row: Mapping[str, Any], what: str) -> str:
    """FRAME WS03j5 (Director v2.436 B): a valley repair's facet id; a row with none is refused by name (was a raw KeyError)."""
    value = row.get("face_id")
    if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
        raise ConfirmationValidationError(f"a {what} row has no facet id (face_id): FRAME cannot place the pick on a facet")
    return str(value)


_PIPELINE_KEYS = ("selected_valley_ids", "single_valley_repairs", "multi_valley_facets", "penetration_appurtenance_repairs", "notch_repairs")


def _row_at(value: Any, collection: str, index: int) -> Mapping[str, Any]:
    """FRAME WS03j7 (B): one row of a named collection; a non-record is refused by collection and 1-based row, never echoed."""
    if not isinstance(value, Mapping):
        raise ConfirmationValidationError(f"{collection} row {index} is not a record (rows must be mappings)")
    return value


# FRAME WS03j8 (Director v2.442 D): the three valley-length claim-flag aliases a pick may carry (the seam's reading, workbench_seam.
# _claim_flag). This boundary does not read them: in the confirmed shape the claim list is the claim, and the seam / engine read a
# row's flag once and remove it (module2_assembly.confirmed_row_claim_flags) before candidates are built. A flag that still reaches
# here would be dropped silently (a lost claim) - refused by name instead. Kept local: this layer imports no seam or engine module.
_ROW_CLAIM_FLAG_KEYS = ("claim_valley_lf", "include_valley_lf", "select_valley_lf")


def _refuse_claim_flag(row: Mapping[str, Any], collection: str, index: int) -> None:
    _set = [k for k in _ROW_CLAIM_FLAG_KEYS if row.get(k) is not None]
    if _set:
        raise ConfirmationValidationError(
            f"{collection} row {index} carries a valley-length claim flag ({', '.join(_set)}); candidate display does not read claim "
            f"flags - in the confirmed shape the claim list (selected_valley_ids) is the claim. Convert the selection through "
            f"workbench_seam, which reads the flag once")


def _is_pipeline_confirmation_shape(selection_dict: Mapping[str, Any]) -> bool:
    return all(key in selection_dict for key in (
        "selected_valley_ids",
        "single_valley_repairs",
        "multi_valley_facets",
        "penetration_appurtenance_repairs",
        "notch_repairs",
    ))


def _valley_pair_label(geom: Any, bordering_face_ids: Sequence[str], valley_id: str) -> str:
    names = [_face_designator(geom, face_id) for face_id in bordering_face_ids]
    if len(names) >= 2:
        return f"Facets {' + '.join(names)} - Valley {valley_id}"
    if len(names) == 1:
        return f"Facet {names[0]} - Valley {valley_id}"
    return f"Valley {valley_id}"


def _selected_face_label(geom: Any, face_id: str, valley_ids: Sequence[str]) -> str:
    designator = _face_designator(geom, face_id)
    if len(valley_ids) == 1:
        return f"Facet {designator} - Valley {valley_ids[0]}"
    return f"Facet {designator} multi-valley union"


def _notch_label(geom: Any, member_face_ids: Iterable[str]) -> str:
    names = [_face_designator(geom, str(face_id)) for face_id in member_face_ids]
    return "Facets " + "/".join(names)


def _face_designator(geom: Any, face_id: str) -> str:
    face = getattr(geom, "faces", {}).get(face_id)
    return str(getattr(face, "designator", "") or face_id)


def _default_appurtenance_type(params: Mapping[str, Any]) -> str:
    geom = params.get("appurtenance_geometry")
    if isinstance(geom, Mapping) and str(geom.get("kind", "")).lower() == "dimensioned":
        return "CHIMNEY"
    return "PIPE"


def _title(value: str) -> str:
    return str(value).replace("_", " ").title()


def _json_list(value: Any) -> list[Any]:
    return list(_json_value(value) or [])


def _json_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_json_value(v) for v in value]
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    return value


def _mapping(value: Any) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError("selection rows must be mappings")
    return value


def _id_sort_key(value: str) -> Tuple[str, int, str]:
    prefix = "".join(ch for ch in str(value) if not ch.isdigit())
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return (prefix, int(digits or "0"), str(value))
