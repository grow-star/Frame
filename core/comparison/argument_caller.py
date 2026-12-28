
""






from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional, Sequence

from package_content import acknowledgment_words
from scope_argument_builder import ARGUMENT_PACK_FIELDS, build_argument_pack, no_work_selected, required_work_of


def build_scope_argument(
    module1_result: Any,
    module2_result: Any,
    comparison_result: Optional[Mapping[str, Any]],
    carrier_summary: Optional[Mapping[str, Any]],
    verified_claim_info: Mapping[str, Any],
    photos: Optional[Sequence[Mapping[str, Any]]] = None,
    attachments: Optional[Sequence[Mapping[str, Any]]] = None,
    reference_tags: Optional[Sequence[str]] = None,
) -> Mapping[str, Any]:
    ""






    resolved_comparison = _resolved_scope_comparison(comparison_result)
    resolved_carrier_summary = carrier_summary if resolved_comparison is not None else None
    
    if isinstance(resolved_carrier_summary, Mapping) and _scope_fact(comparison_result, "acknowledgment_in_scope") is False:
        resolved_carrier_summary = dict(resolved_carrier_summary, acknowledged=dict(
            resolved_carrier_summary.get("acknowledged") or {}, **{k: False for k in acknowledgment_words()}))

    work = required_work_of(module2_result)
    if _scope_fact(comparison_result, "repair_scope_state") == "EMPTY":        
        work = no_work_selected(work)

    inputs = {
        "verified_claim_info": dict(verified_claim_info),
        "m1_affected": _m1_affected_payload(module1_result, module2_result),
        "m2_scope": _m2_scope_payload(module2_result),
        "scope_comparison": resolved_comparison,
        "carrier_scope_summary": resolved_carrier_summary,
        "photos": list(photos or ()),
        "attachments": list(attachments or ()),
        "reference_tags": list(reference_tags or ()),
        
        "work": work,
    }
    pack = build_argument_pack(inputs)
    
    
    if pack["report_mode"] == "COMPARISON" and _removal_not_settled(comparison_result):            
        pack = dict(pack, adjuster_email_body=pack["adjuster_email_body"] + "\n\nFor at least one item a separate removal line is "
                    "listed. How it relates to the other carrier lines for that item is not settled. The comparison shows the lines and states only "
                    "what they support.")
    if not inputs["m2_scope"]:
        pack = dict(pack, adjuster_email_subject="", adjuster_email_body="", lead_summary="")      
    if _scope_fact(comparison_result, "repair_scope_state") in ("EMPTY", "NOT_ESTABLISHED"):
        pack = dict(pack, lead_summary="")
    _validate_argument_pack(pack)
    return {"status": "ARGUMENT_READY", "inputs": inputs, "argument_pack": pack}


def _removal_not_settled(comparison_result: Optional[Mapping[str, Any]]) -> bool:
    ""
    views = [(comparison_result or {}).get("scope_comparison")]
    views += [b.get("scope_comparison") for b in ((comparison_result or {}).get("structure_comparisons") or ()) if isinstance(b, Mapping)]
    return any((l.get("field_work") or {}).get("conclusion") in ("REMOVAL_OPEN", "REMOVAL_QUALIFIED") for v in views if isinstance(v, Mapping) for l in v.get("lines") or ())


def _scope_fact(comparison_result: Optional[Mapping[str, Any]], name: str) -> Any:
    comparison = (comparison_result or {}).get("scope_comparison")
    return comparison.get(name) if isinstance(comparison, Mapping) else None


def _resolved_scope_comparison(comparison_result: Optional[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    if not comparison_result:
        return None
    if comparison_result.get("status") == "CARRIER_NEEDS_ESTIMATE_SELECTION":
        return None
    comparison = comparison_result.get("scope_comparison", comparison_result)
    if not isinstance(comparison, Mapping):
        return None
    if comparison.get("comparison_basis") == "NONE":        
        return None
    if comparison.get("mode") == "COMPARISON":
        return comparison
    if comparison_result.get("status") == "COMPARISON_READY":
        return comparison
    return None


def _m1_affected_payload(module1_result: Any, module2_result: Any) -> Mapping[str, Any]:
    if isinstance(module1_result, Mapping):
        return dict(module1_result)
    payload = {}
    for source, names in (
        (module1_result, ("affected_SF", "affected_sf", "affected_SF_raw_total", "affected_sf_raw_total")),
        (module2_result, ("affected_SF_raw_total", "affected_sf_raw_total", "affected_SF", "affected_sf")),
    ):
        for name in names:
            if hasattr(source, name):
                payload["affected_SF"] = float(getattr(source, name))
                return payload
    return payload


def _m2_scope_payload(module2_result: Any) -> Sequence[Mapping[str, Any]]:
    lines = _aggregated_scope(module2_result)
    out = []
    for line in lines:
        category_id = _field(line, "category_id")
        out.append({
            "category_id": category_id,
            "quantity": _field(line, "qty"),
            "qty": _field(line, "qty"),
            "unit": _field(line, "unit"),
            "item": _field(line, "item", category_id),
            "citation": _field(line, "gate", "module2"),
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


def _validate_argument_pack(pack: Mapping[str, Any]) -> None:
    expected = set(ARGUMENT_PACK_FIELDS)
    actual = set(pack)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"argument_pack field mismatch; missing={missing}, extra={extra}")
