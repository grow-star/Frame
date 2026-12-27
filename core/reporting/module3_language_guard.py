#!/usr/bin/env python3
"""
MODULE 3 — LANGUAGE GUARD  (application-layer; the renderer stays dumb)
======================================================================
Every NEW editable surface in Module 3 (Argument Builder prose, summary prose,
photo captions, custom "Other" attachment names, user-added supporting-doc labels)
is a place where prohibited coverage/UPPA language could re-enter a system whose
legal posture has so far been protected by the ABSENCE of free text. This guard is
the single chokepoint every editable surface passes through before export.

Two tiers:
  HARD BLOCK  — coverage / legal / payment-conclusion language. CANNOT survive into
                any rendered/exported artifact. Export is refused.
  SOFT WARN   — tone-risk / argumentative wording that may be acceptable in context
                but must be reviewed. Does NOT block; forces user review.

Scope: scans ONLY editable, report-bound text. Does NOT scan uploaded estimate/PDF
contents or any third-party document, NOR carrier-quoted `source_text`, NOR generated
labels, NOR the fixed canonical attachment labels. Raw filenames are never rendered —
only controlled labels; the "Other" custom label IS scanned.

This module adds NO renderer logic, NO calculation, NO pricing, NO scope decision.
"""

import re

# Lists are non-exhaustive ("including but not limited to"); extend as needed.
HARD_BLOCK = [
    "owed", "underpaid", "wrongfully denied", "bad faith", "carrier failed",
    "carrier must", "should pay", "coverage applies", "improper denial", "payment due",
]
SOFT_WARN = [
    "insufficient", "inadequate", "unreasonable", "omitted", "failed to include",
    "dispute", "denial", "not warranted", "excluded",
]

# Controlled list for EXTRA attachments (fixed labels); only "Other" allows a custom name.
CONTROLLED_EXTRAS = [
    "Engineer Report", "ITEL Report", "Manufacturer Documentation",
    "Building Code Documentation", "Weather Report", "Prior Correspondence",
    "Other Supporting Documentation",
]
OTHER_LABEL = "Other"   # the only extra that allows a user-typed custom name (which IS scanned)

def _hits(text, terms):
    t = text or ""
    return [term for term in terms if re.search(r"\b" + re.escape(term) + r"\b", t, re.IGNORECASE)]

def scan_text(text):
    """Returns {'hard': [...], 'soft': [...]} for one string (case-insensitive, word-boundary)."""
    return {"hard": _hits(text, HARD_BLOCK), "soft": _hits(text, SOFT_WARN)}

# the editable surfaces that can reach the exported package
EDITABLE_SURFACE_KEYS = ["argument_prose", "summary_prose", "photo_captions",
                         "custom_attachment_labels", "supporting_doc_labels",
                         "user_item_labels"]   # FRAME AP-03 r1 (M3): the estimator's names for OTHER items

# FRAME AP-03 r1 (M3) — an OTHER item's name ("What is it?" on page 2) is printed as the report's item text, so it is an
# editable, report-bound surface like a caption. These are the names THE CONFIRMED SELECTION carries (the page-2 rows the
# engine bills: an XML penetration's `appurtenances` row and a hand item's `user_appurtenance_repairs` row), read exactly
# as the packages read them (`other_label`, stripped). A blank name is never a surface. Nothing else in the selection is
# user-worded.
_USER_ITEM_LABEL_ROWS = ("appurtenances", "user_appurtenance_repairs",
                         "penetration_appurtenance_repairs")      # the confirmed-selection spelling of the XML rows


def user_item_labels(ui_selection):
    """The OTHER items' names a (page-2 or confirmed) selection carries, in order, each once."""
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
    """Pull ONLY user-editable, report-bound text from a project. EXCLUDES carrier-quoted
       source_text, uploaded PDF/estimate contents, generated labels, and fixed canonical
       attachment labels. Custom 'Other' attachment names ARE included."""
    atts = project.get("attachments", [])
    return {
        "argument_prose": project.get("argument_prose", ""),
        "summary_prose": project.get("summary_prose", ""),
        "photo_captions": list((project.get("captions") or {}).values()),
        # only user-typed custom labels (source 'user_other'); fixed/controlled labels are safe
        "custom_attachment_labels": [a["label"] for a in atts if a.get("source") == "user_other"],
        "supporting_doc_labels": project.get("supporting_doc_labels", []),
        "user_item_labels": list(project.get("user_item_labels") or []),   # FRAME AP-03 r1 (M3)
    }

def guard_surfaces(surfaces):
    """surfaces: {name -> str | list[str]}. Aggregates hits with their location."""
    hard, soft = [], []
    for name, val in surfaces.items():
        for txt in (val if isinstance(val, list) else [val]):
            r = scan_text(txt)
            hard += [{"surface": name, "term": h, "text": txt} for h in r["hard"]]
            soft += [{"surface": name, "term": s, "text": txt} for s in r["soft"]]
    return {"hard": hard, "soft": soft, "blocked": bool(hard), "review_required": bool(soft)}

def export_gate(surfaces):
    """Decision gate: allow_export is False iff any HARD term is present on any surface."""
    g = guard_surfaces(surfaces)
    g["allow_export"] = not g["blocked"]
    return g

def safe_export(project, render_fn, review=None):
    """App-layer export: collect editable surfaces, run the gate, and render ONLY if not hard-blocked.
       Proves the survive-property — a hard term yields NO artifact. Soft terms render WITH a review flag.

       FRAME v106.6g2 / B2 — THE SECOND REFUSAL, by the same mechanism. `review` is the recomputed
       appurtenance_review report. When it is blocked, render_fn is NEVER CALLED and no artifact
       exists to export, print or download — exactly as a hard language term already behaves. It is
       deliberately enforced HERE as well as at the top of the bridge's report template, because this
       is the one boundary every report path traverses ("we call it, never bypass or duplicate it"),
       so a reordered template or a new caller cannot route around it. Page 4's button state is
       feedback, never the protection.

       `review=None` means no review was supplied: existing callers and the language-guard's own
       regressions are unaffected, and the bridge always supplies one. A caller that forgets is
       covered by the template gate; a template that forgets is covered here."""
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
    """Controlled extra attachments: must be from CONTROLLED_EXTRAS, or 'Other' + a (scanned) custom name."""
    if label in CONTROLLED_EXTRAS:
        return {"ok": True, "label": label, "scanned": False}
    if label == OTHER_LABEL:
        scan = scan_text(custom_name or "")
        return {"ok": not scan["hard"], "label": custom_name, "scanned": True,
                "hard": scan["hard"], "soft": scan["soft"]}
    return {"ok": False, "reason": "not in controlled list and not 'Other'"}
