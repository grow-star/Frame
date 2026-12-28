
""














from category_display_names import category_display_name
from package_content import (LOCAL_REPAIR, OPERATION_NOT_STATED, SECTION_REPLACEMENT, WORK_VERSION, acknowledgment_words, package_references,
                             package_text, package_work, work_text)   
from scope_contract import FIELD_ROLE_OWN_AREA, field_receipt_id
from shared_category_registry import field_category_ids, package_categories, registered_packages, system_for_field_category



_AUTHORING_AVOID = ["owed", "underpaid", "carrier failed", "coverage applies"]


















_ORDER = (LOCAL_REPAIR, SECTION_REPLACEMENT, OPERATION_NOT_STATED)
_UNNAMED = (None, "", "UNMAPPED")


def _get(obj, name, default=None):
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def required_work_of(module2_result):
    ""
    from manual_carrier_entry import building_labels          
    by = _get(module2_result, "aggregated_scope_by_structure", ()) or ()
    labels = building_labels([*(s for s, _n in _get(module2_result, "structure_facet_counts", ()) or ()), *(s for s, _l in by)])
    replaced = {field_receipt_id(r) for c in _get(module2_result, "components", ()) or () if _get(_get(c, "iface"), "is_replacement")
                for r in (_get(l, "field_receipt") for l in _get(c, "scope_lines", ()) or ()) if r is not None}
    lines = _get(module2_result, "aggregated_scope", ()) or ()
    work = required_work(lines, [(s, labels.get(str(s or ""), ""), ls) for s, ls in by], replaced,
                         _billed_repairs(module2_result, by or [(None, lines)]))
    if work["buildings"] and not by and any(labels.values()):
        work = dict(work, building_not_recorded=True)
    return work


def _billed_repairs(module2_result, by):
    ""



    billed = lambda k: [x for x in _get(module2_result, k, ()) or () if _get(x, "status") == "BILLED"]
    out = {_repair_key(_get(x, "structure_id"), l[0], l[1], l[3]) for x in billed("localized_transition_repairs") for l in _get(x, "lines", ()) or ()}
    for words in {l for x in billed("field_repairs") for l in _get(x, "lines", ()) or ()}:
        found = {_repair_key(s, _get(l, "category_id"), words, _get(l, "unit")) for s, ls in by for l in ls if _get(l, "item") == words}
        if len({key[0] for key in found}) == 1:
            out |= found
    return out


def _repair_key(structure_id, category_id, item, unit):
    return (str(structure_id or ""), category_id, item, unit)


def required_work(lines, buildings=(), replaced=frozenset(), repaired=frozenset()):
    ""

    groups = [(sid, label, list(ls)) for sid, label, ls in buildings if ls]
    if len(groups) < 2:
        groups = [(*(groups[0][:2] if groups else (None, "")), list(lines))] if lines else []      
    out = []
    for sid, label, ls in groups:
        entries, others = {}, []
        for l in ls:
            system = _line_owner(l)
            ops = _operations(l, sid, system, replaced, repaired)
            for op in ops:
                entries.setdefault((system, op), []).append({"item": _get(l, "item"), "qty": _get(l, "qty"), "unit": _get(l, "unit"),
                                                             "verified": len(ops) == 1})
            if not ops:
                others.append((system, _component_name(l)))
        have = {system for system, _op in entries}
        out.append({"structure_id": sid, "label": label,
                    "work": [_entry(k, quantities=q) for k, q in sorted(entries.items(), key=lambda kv: _ORDER.index(kv[0][1]))],
                    "components": _distinct(n for _s, n in others if n),
                    
                    "outside": _distinct(n for s, n in others if n and (not have or (s and s not in have))),
                    "unnamed": any(n is None for _s, n in others)})
    claim = _distinct((x["system"], x["operation"]) for b in out for x in b["work"])
    work = {"version": WORK_VERSION, "state": "LISTED" if out else "NO_REQUIRED_ITEMS", "buildings": out, "work": [_entry(k) for k in claim],
            "one_covering": len({s for s, _op in claim}) == 1 and all(b["work"] and not b["outside"] for b in out)}
    return dict(work, identity=_identity(work))


def no_work_selected(work):
    ""
    if work["buildings"]:
        return work
    work = dict(work, state="NO_WORK_SELECTED")
    return dict(work, identity=_identity(work))


def _distinct(values):
    return list(dict.fromkeys(values))


def _line_owner(line):
    ""
    cid = _get(line, "category_id")
    return next((s for s in registered_packages() if cid in package_categories(s)), None) or _get(line, "material_profile_id") or None


def _operations(line, structure_id, system, replaced, repaired):
    ""
    cid = _get(line, "category_id")
    rule = (package_work(system).get("rules") or {}).get((cid, _get(line, "unit")))
    if rule in (LOCAL_REPAIR, SECTION_REPLACEMENT):
        return (rule,)
    if rule is not None and _repair_key(structure_id, cid, _get(line, "item"), _get(line, "unit")) in repaired:
        return (LOCAL_REPAIR,)
    if cid not in field_category_ids() or system_for_field_category(cid) != system:
        return ()
    receipts = tuple(_get(line, "field_receipts", ()) or ())
    own = [field_receipt_id(r) in replaced for r in receipts if r.role == FIELD_ROLE_OWN_AREA]
    if receipts and not own:
        return ()                                   
    return ((SECTION_REPLACEMENT,) if any(own) else ()) + ((OPERATION_NOT_STATED,) if not all(own) or not own else ())


def _component_name(line):
    ""
    cid = _get(line, "category_id")
    return None if cid in _UNNAMED else _inline(str(_get(line, "item")) if _get(line, "field_receipts") else category_display_name(cid))


def _inline(name):
    return name[:1].lower() + name[1:] if name[1:2].islower() else name


def _titled(name):
    return " ".join(w[:1].upper() + w[1:] for w in name.split())           


def _entry(key, **more):
    system, op = key
    field = next((c for c in package_categories(system) if system_for_field_category(c) == system), None)
    name = package_work(system).get("name") or _inline(category_display_name(field))
    plain = {LOCAL_REPAIR: ("Repair", f"local {name} repair"), SECTION_REPLACEMENT: ("Section Replacement", f"replacement of one or more {name} sections"),
             OPERATION_NOT_STATED: ("Work", f"{name} work")}[op]
    return {"system": system, "operation": op, "name": name, "title": work_text(system, op, "title") or f"{_titled(name)} {plain[0]}",
            "phrase": work_text(system, op, "phrase") or plain[1], **more}


def _join(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1] if words else ""


def _identity(work):
    entries, outside = work["work"], _distinct(n for b in work["buildings"] for n in b["outside"])
    if not work["buildings"]:
        none = "No Work Selected" if work["state"] == "NO_WORK_SELECTED" else "No Required Items Listed"
        return {"subject": none, "heading": f"Scope Report \u2014 {none}", "section_title": "Required work", "file_name": "scope_report"}
    
    parts = [x["title"] for x in entries] if len(entries) <= 3 else [_join(_distinct(_titled(x["name"]) for x in entries)) + " Work"]
    parts += outside if len(outside) <= 3 else [*outside[:2], f"{len(outside) - 2} other listed components"]
    if not parts:
        parts = ["Listed Items"]
    subject = _join(parts)
    subject = subject[:1].upper() + subject[1:]
    own = work_text(entries[0]["system"], entries[0]["operation"], "section_title") if work["one_covering"] and len(entries) == 1 else None
    slug = "_".join("".join(c if c.isascii() and c.isalnum() else " " for c in subject.lower()).split())
    return {"subject": subject, "heading": f"{subject} \u2014 Scope Justification", "section_title": own or f"Required work: {subject}",
            "file_name": (slug[:80].rsplit("_", 1)[0] if len(slug) > 80 else slug) + "_scope_report"}


def work_location(work):
    ""

    if work.get("building_not_recorded"):
        return "It is not recorded which measured building this required work is for."
    label = work["buildings"][0]["label"] if len(work["buildings"]) == 1 else ""
    return f"Location of the required work: {label}." if label else ""


def work_sentences(work):
    ""
    out = []
    for b in work["buildings"]:
        names = b["components"][:8]
        left = len(b["components"]) - len(names)
        if left or b["unnamed"]:
            names = names + [f"{left} more listed item{'s' if left > 1 else ''}" if left else "other listed items"]
        listed, who = _join(names), b["label"] or "The scope"
        if b["work"]:
            out.append(f"{who} includes {_join(x['phrase'] for x in b['work'])}." + (f" Also listed: {listed}." if listed else ""))
        elif listed:
            out.append(f"{who} lists {listed}.")
    if work.get("building_not_recorded"):
        out.append(work_location(work))
    return " ".join(out)


def supported_references(work, supplied=()):
    ""

    owners, out = package_references(), []
    for ref, by in owners.items():
        names = _distinct(x["name"] for x in work["work"] if x["operation"] in by.get(x["system"], ()))
        if names:
            out.append(ref if work["one_covering"] else f"{ref} (for the {_join(names)} work)")
    shown = {ref for ref, by in owners.items() if any(x["operation"] in by.get(x["system"], ()) for x in work["work"])}
    return out + [t for t in _distinct(supplied) if t not in owners], [t for t in _distinct(supplied) if t in owners and t not in shown]


def _package_words(work, key):
    return " ".join(_distinct(t for t in (work_text(x["system"], x["operation"], key) for x in work["work"]) if t))


def _mode(inputs):
    ""
    sc = inputs.get("scope_comparison")
    if isinstance(sc, dict) and sc.get("mode"):
        return sc["mode"]
    has_carrier = bool(inputs.get("carrier_scope_summary"))
    return "COMPARISON" if (sc and has_carrier) else "REQUIRED_SCOPE_ONLY"


def _carrier_acknowledged(inputs, work):
    ""

    ack, words = (inputs.get("carrier_scope_summary") or {}).get("acknowledged"), acknowledgment_words()
    flags = ack if isinstance(ack, dict) else {k: bool(ack) for k in words}
    systems = {x["system"] for x in work["work"]}
    return [w for k, (system, w) in words.items() if flags.get(k) and system in systems]


def build_argument_pack(inputs):
    ""
    mode = _mode(inputs)
    vci = inputs.get("verified_claim_info") or {}
    insured = vci.get("insured", "[insured]")
    loss_address = vci.get("loss_address", "[loss_address]")
    claim_number = vci.get("claim_number", "[claim_number]")
    photos = inputs.get("photos") or []
    attachments = inputs.get("attachments") or []
    m2_lines = inputs.get("m2_scope") or []
    work = inputs.get("work") or required_work(m2_lines)                 
    subject = work["identity"]["subject"]
    acknowledged = _carrier_acknowledged(inputs, work) if mode == "COMPARISON" else []
    said = f" The carrier lines reviewed include {_join(acknowledged)}." if acknowledged else ""
    references, references_held = supported_references(work, inputs.get("reference_tags") or [])

    
    reason = _package_words(work, "reason")
    lead_summary = f"Summary of required work for {insured} ({loss_address}). {work_sentences(work)}{said}" + (f" {reason}" if reason else "")

    
    
    repair_surface_context = work_sentences(work) + (said or " No carrier acknowledgment is asserted in this report.")

    
    systems = _distinct(x["system"] for x in work["work"] if x["operation"] == LOCAL_REPAIR)
    wood_shake_method_explanation = " ".join(t for t in (package_text(x, "method_explanation") for x in systems) if t)     
    per_shake_labor_explanation = _package_words(work, "labor")                                                            
    repair_vs_replacement_explanation = _package_words(work, "versus")
    component_summary_intro = " ".join(t for t in ("The items below are the required items in the selected scope.",
                                                   _package_words(work, "quantity_note")) if t)

    
    if mode == "COMPARISON":
        comparison_intro = (
            "The comparison below sets the required items beside the carrier lines reviewed, by aligned structure."
        )
    else:
        comparison_intro = ""  

    
    photo_evidence_intro = (
        "The photographs below document field conditions supporting the repair analysis."
        if photos else ""
    )

    
    labels = [a.get("label", "") for a in attachments if a.get("included")]
    attachment_intro = (
        "The following documentation is included for review: " + ", ".join(labels) + "."
        if labels else ""
    )

    
    adjuster_email_subject = f"{subject} \u2014 Scope Review \u2014 {insured}, Claim {claim_number}"
    
    closing = (
        "The report lists each required item with its quantity"
        + (", and compares the required scope with the carrier lines reviewed." if mode == "COMPARISON" else ".")
    )
    installation = _package_words(work, "installation")
    adjuster_email_body = (
        f"Re: {insured} — Claim {claim_number} — {loss_address}\n\n"
        "Please see the attached scope report.\n\n"
        f"{work_sentences(work)}{said}\n\n"
        + (f"{installation}\n\n" if installation else "")
        + closing
    )

    
    warnings = []
    if wood_shake_method_explanation and not references:
        warnings.append("No reference supports the method explanation.")
    if references_held:
        warnings.append("Reference(s) not shown, because no work they support is in this scope: " + ", ".join(references_held) + ".")
    if mode == "COMPARISON" and not acknowledged:
        warnings.append("COMPARISON mode but no carrier acknowledgment present in carrier_scope_summary.")
    if any(not (ln.get("citation")) for ln in m2_lines):
        warnings.append("One or more Module 2 scope lines carry no citation passthrough.")

    return {
        "report_mode": mode,
        "work": work,
        "lead_summary": lead_summary,
        "repair_surface_context": repair_surface_context,
        "wood_shake_method_explanation": wood_shake_method_explanation,
        "per_shake_labor_explanation": per_shake_labor_explanation,
        "repair_vs_replacement_explanation": repair_vs_replacement_explanation,
        "component_summary_intro": component_summary_intro,
        "comparison_intro": comparison_intro,
        "photo_evidence_intro": photo_evidence_intro,
        "attachment_intro": attachment_intro,
        "adjuster_email_subject": adjuster_email_subject,
        "adjuster_email_body": adjuster_email_body,
        "missing_support_warnings": warnings,
    }



ARGUMENT_PACK_FIELDS = [
    "report_mode", "work", "lead_summary", "repair_surface_context",
    "wood_shake_method_explanation", "per_shake_labor_explanation",
    "repair_vs_replacement_explanation", "component_summary_intro",
    "comparison_intro", "photo_evidence_intro", "attachment_intro",
    "adjuster_email_subject", "adjuster_email_body", "missing_support_warnings",
]
