""

























from __future__ import annotations

import re
from collections import namedtuple
from collections.abc import Mapping
from types import MappingProxyType

from shared_category_registry import RegistryWiringError, package_categories, registered_packages, validate_category_id




CarrierPattern = namedtuple("CarrierPattern", "pattern category_id in_scope confidence field")
CONFIDENCES = frozenset(("high", "medium", "low"))
TEXT_KEYS = frozenset(("sec3_title", "method_explanation", "felt_interlayment_callout"))













WORK_VERSION = 1
LOCAL_REPAIR, SECTION_REPLACEMENT, OPERATION_NOT_STATED = "LOCAL_REPAIR", "SECTION_REPLACEMENT", "OPERATION_NOT_STATED"
WORK_OPERATIONS = (LOCAL_REPAIR, SECTION_REPLACEMENT)
BY_EVIDENCE = "BY_EVIDENCE"
WORK_KEYS = frozenset(("name", "rules", "operations", "references", "acknowledgments", "interlayment_category", "dual_note", "legacy_titles", "edge_work"))
WORK_TEXT_KEYS = frozenset(("title", "phrase", "section_title", "reason", "installation", "labor", "versus", "quantity_label", "quantity_note",
                            "count_callout", "callout_label", "replacement_note"))

PackageContent = namedtuple("PackageContent", "display_labels carrier_patterns repair_entries texts work", defaults=(MappingProxyType({}),))
_CONTENT: "dict[str, PackageContent]" = {}


def _freeze_entry(e):
    if not isinstance(e, Mapping) or not isinstance(e.get("trigger"), Mapping):
        raise TypeError(f"repair entry {e!r} must be a mapping with a 'trigger' mapping")
    return e


def _checked_work(system_id, work, owned):
    w = dict(work or {})
    ops = w.get("operations") or {}
    bad = (sorted(set(w) - WORK_KEYS) + sorted(set(ops) - set(WORK_OPERATIONS)) + sorted({k for t in ops.values() for k in t} - WORK_TEXT_KEYS)
           + [k for k, v in (w.get("rules") or {}).items() if k[0] not in owned or v not in (*WORK_OPERATIONS, BY_EVIDENCE)]
           + [k for k, v in (w.get("references") or {}).items() if not v or set(v) - set(WORK_OPERATIONS)]
           + [k for k, v in (w.get("edge_work") or {}).items() if k not in ("methods", "operations") or not isinstance(v, Mapping)
              or not all(isinstance(x, str) and x for p in v.items() for x in p)])
    if bad or (w and not w.get("name")):
        raise ValueError(f"{system_id}: work declaration (version {WORK_VERSION}) is not valid: {bad or 'no name'}")
    return w


def register_package_content(system_id, *, display_labels=None, carrier_patterns=(), repair_entries=(), texts=None, work=None):
    ""


    if system_id not in registered_packages():
        raise RegistryWiringError(
            f"FRAME wiring: package {system_id!r} registered content before registering its category ids. Fix: "
            f"call register_package_categories({system_id!r}, ...) first, in its category module.")
    owned = set(package_categories(system_id))
    labels = dict(display_labels or {})
    stray = sorted(set(labels) - owned)
    if stray:
        raise ValueError(f"{system_id}: display labels for ids it does not own: {stray} (a package labels its own ids)")
    pats = tuple(carrier_patterns)
    for p in pats:
        if not isinstance(p, CarrierPattern):
            raise TypeError(f"{system_id}: carrier pattern {p!r} must be a CarrierPattern")
        re.compile(p.pattern)
        validate_category_id(p.category_id)
        if p.confidence not in CONFIDENCES:
            raise ValueError(f"{system_id}: pattern {p.pattern!r} confidence {p.confidence!r} not in {sorted(CONFIDENCES)}")
    entries = tuple(_freeze_entry(e) for e in repair_entries)
    for e in entries:
        if e["trigger"].get("category_id") not in owned:
            raise ValueError(f"{system_id}: repair entry {e.get('id')!r} triggers on {e['trigger'].get('category_id')!r}, "
                             f"which it does not own")
    txt = dict(texts or {})
    unknown = sorted(set(txt) - TEXT_KEYS)
    if unknown:
        raise ValueError(f"{system_id}: unknown text key(s) {unknown}; known: {sorted(TEXT_KEYS)}")
    wrk = _checked_work(system_id, work, owned)
    entry = PackageContent(MappingProxyType(labels), pats, entries, MappingProxyType(txt), MappingProxyType(wrk))
    existing = _CONTENT.get(system_id)
    if existing is not None:
        if (dict(existing.display_labels) == labels and existing.carrier_patterns == pats
                and existing.repair_entries == entries and dict(existing.texts) == txt and dict(existing.work) == wrk):
            return existing
        raise RegistryWiringError(f"FRAME wiring: package {system_id!r} registered DIFFERENT content twice — two homes "
                                  f"for one package's words. A package registers its content exactly once.")
    for other, c in _CONTENT.items():
        clash = sorted({(t["trigger"]["category_id"], t["trigger"]["required_operation"], t["trigger"]["carrier_operation"])
                        for t in c.repair_entries}
                       & {(t["trigger"]["category_id"], t["trigger"]["required_operation"], t["trigger"]["carrier_operation"])
                          for t in entries})
        if clash:
            raise ValueError(f"{system_id}: repair-entry triggers {clash} already registered by {other!r}")
    _CONTENT[system_id] = entry
    return entry


def _content_packages():
    if not _CONTENT:
        raise RegistryWiringError(
            "FRAME wiring: no roof-system package has registered its content (labels, carrier vocabulary, repair "
            "entries, report text) with core/registry/package_content.py. This is missing wiring, not a data "
            "problem. Fix: import the installed package's category module — the bridge's shared boot helper does "
            "this for every page — before rendering, parsing a carrier estimate, or building an argument.")
    return [_CONTENT[k] for k in sorted(_CONTENT)]



def display_labels():
    out = {}
    for c in _content_packages():
        out.update(c.display_labels)
    return out


def carrier_patterns():
    return tuple(p for c in _content_packages() for p in c.carrier_patterns)


def repair_entries():
    return tuple(e for c in _content_packages() for e in c.repair_entries)



def claim_text(key):
    ""



















    if key not in TEXT_KEYS:
        raise KeyError(f"unknown claim text key {key!r}; known: {sorted(TEXT_KEYS)}")
    _content_packages()          
    have = [(sid, _CONTENT[sid].texts[key]) for sid in sorted(_CONTENT) if key in _CONTENT[sid].texts]
    if len(have) == 1:
        return have[0][1]
    if not have:
        raise RegistryWiringError(
            f"FRAME wiring: no registered roof-system package declares a {key!r} text (registered: "
            f"{list(registered_packages())}). Core cannot supply a system's own words. Fix: pass "
            f"texts={{{key!r}: ...}} to register_package_content in the package that owns this section, or have "
            f"the caller OMIT the section when no package claims it.")
    raise RegistryWiringError(
        f"FRAME: {len(have)} roof-system packages declare a {key!r} text ({[s for s, _ in have]}), so the "
        f"claim-level text has more than one answer and core will not pick one. Fix: take the text from the "
        f"line's own system (ScopeLine.material_profile_id), or have one package stop claiming this section. "
        f"(v106.4)")



def package_text(system_id, key):
    c = _CONTENT.get(system_id)
    return c.texts.get(key) if c else None


def package_work(system_id):
    c = _CONTENT.get(system_id)
    return c.work if c else {}


def work_text(system_id, operation, key):
    return ((package_work(system_id).get("operations") or {}).get(operation) or {}).get(key)


def acknowledgment_words():
    ""
    return {k: (sid, words) for sid in sorted(_CONTENT) for k, words in (_CONTENT[sid].work.get("acknowledgments") or {}).items()}


def package_references():
    ""
    out = {}
    for sid in sorted(_CONTENT):
        for ref, ops in (_CONTENT[sid].work.get("references") or {}).items():
            out.setdefault(ref, {})[sid] = tuple(ops)
    return out


def legacy_titles():
    return frozenset(t for c in _CONTENT.values() for t in c.work.get("legacy_titles") or ())


def registered_content():
    return tuple(sorted(_CONTENT))
