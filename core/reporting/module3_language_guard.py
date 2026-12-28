
""






















import re


HARD_BLOCK = [
    "owed", "underpaid", "wrongfully denied", "bad faith", "carrier failed",
    "carrier must", "should pay", "coverage applies", "improper denial", "payment due",
]
SOFT_WARN = [
    "insufficient", "inadequate", "unreasonable", "omitted", "failed to include",
    "dispute", "denial", "not warranted", "excluded",
]


CONTROLLED_EXTRAS = [
    "Engineer Report", "ITEL Report", "Manufacturer Documentation",
    "Building Code Documentation", "Weather Report", "Prior Correspondence",
    "Other Supporting Documentation",
]
OTHER_LABEL = "Other"   

def _hits(text, terms):
    t = text or ""
    return [term for term in terms if re.search(r"\b" + re.escape(term) + r"\b", t, re.IGNORECASE)]

def scan_text(text):
    ""
    return {"hard": _hits(text, HARD_BLOCK), "soft": _hits(text, SOFT_WARN)}


EDITABLE_SURFACE_KEYS = ["argument_prose", "summary_prose", "photo_captions",
                         "custom_attachment_labels", "supporting_doc_labels",
                         "user_item_labels"]   






_USER_ITEM_LABEL_ROWS = ("appurtenances", "user_appurtenance_repairs",
                         "penetration_appurtenance_repairs")      


def user_item_labels(ui_selection):
    ""
    out = []
    sel = ui_selection if isinstance(ui_selection, dict) else {}
    for key in _USER_ITEM_LABEL_ROWS:
        for row in (sel.get(key) or ()):
            if not isinstance(row, dict) or str(row.get("kind_label") or "").strip().upper() != "OTHER":
                continue
            label = str(row.get("other_label") or "").strip()
            if label and label not in out:
                out.append(label)
    return out

def collect_editable_surfaces(project):
    ""


    atts = project.get("attachments", [])
    return {
        "argument_prose": project.get("argument_prose", ""),
        "summary_prose": project.get("summary_prose", ""),
        "photo_captions": list((project.get("captions") or {}).values()),
        
        "custom_attachment_labels": [a["label"] for a in atts if a.get("source") == "user_other"],
        "supporting_doc_labels": project.get("supporting_doc_labels", []),
        "user_item_labels": list(project.get("user_item_labels") or []),   
    }

def guard_surfaces(surfaces):
    ""
    hard, soft = [], []
    for name, val in surfaces.items():
        for txt in (val if isinstance(val, list) else [val]):
            r = scan_text(txt)
            hard += [{"surface": name, "term": h, "text": txt} for h in r["hard"]]
            soft += [{"surface": name, "term": s, "text": txt} for s in r["soft"]]
    return {"hard": hard, "soft": soft, "blocked": bool(hard), "review_required": bool(soft)}

def export_gate(surfaces):
    ""
    g = guard_surfaces(surfaces)
    g["allow_export"] = not g["blocked"]
    return g

def safe_export(project, render_fn, review=None):
    ""













    if review is not None and (not review.get("ok", False) or review.get("blocked", False)):
        return {"exported": False, "artifact": None,
                "gate": {"allow_export": False, "hard": [], "soft": []},
                "review_blocked": True,
                "review_unresolved_ids": list(review.get("unresolved_ids") or []),
                "review_reasons": [i.get("reason_text") for i in (review.get("unresolved") or [])],
                "review_error": review.get("error") or ""}
    gate = export_gate(collect_editable_surfaces(project))
    if not gate["allow_export"]:
        return {"exported": False, "artifact": None, "gate": gate}
    return {"exported": True, "artifact": render_fn(), "gate": gate}

def validate_extra_label(label, custom_name=None):
    ""
    if label in CONTROLLED_EXTRAS:
        return {"ok": True, "label": label, "scanned": False}
    if label == OTHER_LABEL:
        scan = scan_text(custom_name or "")
        return {"ok": not scan["hard"], "label": custom_name, "scanned": True,
                "hard": scan["hard"], "soft": scan["soft"]}
    return {"ok": False, "reason": "not in controlled list and not 'Other'"}
