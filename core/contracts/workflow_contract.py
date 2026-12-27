"""
core/contracts/workflow_contract.py — the versioned HEADLESS WORKFLOW contract (FRAME ARC-07a).
================================================================================================
Three objectives are three COMPOSITIONS of the same engine nodes (workflow_nodes.py), never three programs:

    run_quick_estimate(xml_text, project_config, surface_selection, operation)   -> WorkflowResult
    run_repair_analysis(xml_text, project_config, confirmed_selection)           -> WorkflowResult
    run_carrier_comparison(required_result, normalized_carrier_input)            -> ComparisonWorkflowResult

This module owns ONLY the contract: the allowed values, the one validation path for every request shape, the
bounded statuses, the canonical form / fingerprint, and the read-only result types. It computes nothing about a
roof, names no roof system and no material, and imports no engine module (shared core, ARC-02a purity rules).

THE CARRIER FIREWALL (charter rule 1) is expressed here as data and enforced in workflow_nodes:
  * a WorkflowResult is COMPLETE before any carrier input exists; it is immutable (frozen; every public read
    returns a fresh copy of its canonical payload) and carries a fingerprint of the engine result it was shaped
    from, so any later change to that result is DETECTABLE (verify_integrity);
  * a carrier input is classified into a BOUNDED state (NOT_PROVIDED / UNREADABLE / INVALID / ...) — a bad
    carrier side makes the COMPARISON unavailable, never the required side empty or different.

Nothing here prices anything, defaults anything, or invents a roof-section identity.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import math
import secrets
import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, is_dataclass
from dataclasses import fields as dataclass_fields
from typing import Any, Optional

WORKFLOW_CONTRACT_VERSION = 1

# ------------------------------------------------------------------------------------------------ objectives
OBJECTIVE_REPAIR_ANALYSIS = "repair_analysis"
OBJECTIVE_QUICK_ESTIMATE = "quick_estimate"
OBJECTIVE_CARRIER_COMPARISON = "carrier_comparison"
# The charter's three objectives (equal to project_config.JOB_OBJECTIVES — asserted by arc07a_workflow_contract).
WORKFLOW_OBJECTIVES = (OBJECTIVE_REPAIR_ANALYSIS, OBJECTIVE_QUICK_ESTIMATE, OBJECTIVE_CARRIER_COMPARISON)
# The objectives that RUN THE ENGINE. Carrier comparison never does: it consumes a completed result. (Equal to
# project_config.HEADLESS_WORKFLOW_OBJECTIVES — asserted by arc07a_workflow_contract.)
ENGINE_RUN_OBJECTIVES = (OBJECTIVE_REPAIR_ANALYSIS, OBJECTIVE_QUICK_ESTIMATE)

# ------------------------------------------------------------------------------------------------ operations
# A QUICK ESTIMATE is an ESTIMATING CHOICE, not a damage finding. Its operation must be named explicitly; nothing
# defaults it. The first (and only) supported takeoff: replace the whole selected facets.
OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF = "full_facet_replacement_takeoff"
QUICK_ESTIMATE_OPERATIONS = (OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF,)
# Repair analysis has no takeoff operation: its work is whatever the user's CONFIRMED events are.
REPAIR_ANALYSIS_OPERATION = "confirmed_repair_events"

# ------------------------------------------------------------------------------------------- surface selectors
SELECTOR_FACETS = "facets"            # {"kind": "facets", "facet_ids": [...]}       an explicit, non-empty list
SELECTOR_STRUCTURES = "structures"    # {"kind": "structures", "structure_ids": [...]} the parser's <ROOF> ids
SELECTOR_WHOLE_ROOF = "whole_roof"    # {"kind": "whole_roof"}                       every included roof facet
SURFACE_SELECTOR_KINDS = (SELECTOR_FACETS, SELECTOR_STRUCTURES, SELECTOR_WHOLE_ROOF)
# The measurement input carries NO reliable roof-section identity (ARC-03a), so a section selector is RESERVED and
# refused by name — never approximated by a structure or a facet group.
RESERVED_SELECTOR_KINDS = ("roof_sections", "sections", "roof_section")
SELECTOR_KEYS = {SELECTOR_FACETS: ("kind", "facet_ids", "excluded_facet_ids"),
                 SELECTOR_STRUCTURES: ("kind", "structure_ids", "excluded_facet_ids"),
                 SELECTOR_WHOLE_ROOF: ("kind", "excluded_facet_ids")}

# ----------------------------------------------------------------------------------------------- carrier input
# ARC-07a adapts TODAY'S carrier path only: the page-3 confirmed manual-entry rows, normalized by
# manual_carrier_entry.build_carrier_summary_from_manual_entry. New carrier modes are ARC-08.
CARRIER_INPUT_MANUAL_ROWS = "manual_entry_rows"
CARRIER_INPUT_KINDS = (CARRIER_INPUT_MANUAL_ROWS,)
CARRIER_INPUT_KEYS = ("kind", "rows", "verified_claim_info")

# ------------------------------------------------------------------------------------------------ statuses
STATUS_COMPLETE = "COMPLETE"          # every selected / confirmed operation computed; nothing refused or held
STATUS_UNRESOLVED = "UNRESOLVED"      # some work was refused or held (named in the result); never a complete scope
RESULT_STATUSES = (STATUS_COMPLETE, STATUS_UNRESOLVED)

COMPARISON_NOT_REQUESTED = "NOT_REQUESTED"              # on a WorkflowResult: no comparison has been asked for
COMPARISON_NOT_PROVIDED = "NOT_PROVIDED"                # comparison asked for, no carrier input given
COMPARISON_UNREADABLE = "UNREADABLE"                    # the input is not a normalized carrier input at all
COMPARISON_INVALID = "INVALID"                          # a normalized carrier input whose rows fail validation
COMPARISON_REQUIRED_UNRESOLVED = "REQUIRED_SCOPE_UNRESOLVED"   # the required side is not complete: no comparison
COMPARISON_NEEDS_ESTIMATE_SELECTION = "CARRIER_NEEDS_ESTIMATE_SELECTION"   # the comparison node's own gate
COMPARISON_NEEDS_STRUCTURE_MAPPING = "CARRIER_NEEDS_STRUCTURE_MAPPING"     # the comparison node's own gate
COMPARISON_COMPARED = "COMPARED"
# FRAME IMPFIX6 (D1): the supplied estimate was reviewed line by line, on THIS measurement, and none of its lines applies to this repair. A
# completed answer, not a failure: nothing is compared, `comparison` is None, and the required result stands. It is not INVALID (the
# input contradicts itself or cannot be used), not CARRIER_NEEDS_STRUCTURE_MAPPING (something still has to be confirmed) and not
# NOT_PROVIDED (there was no estimate).
COMPARISON_REVIEWED_OUTSIDE_SCOPE = "REVIEWED_OUTSIDE_SCOPE"
COMPARISON_STATUSES = (COMPARISON_NOT_PROVIDED, COMPARISON_UNREADABLE, COMPARISON_INVALID,
                       COMPARISON_REQUIRED_UNRESOLVED, COMPARISON_NEEDS_ESTIMATE_SELECTION,
                       COMPARISON_NEEDS_STRUCTURE_MAPPING, COMPARISON_COMPARED, COMPARISON_REVIEWED_OUTSIDE_SCOPE)
# The comparison node's (comparison_caller.build_scope_comparison) own statuses -> the workflow's bounded states.
NODE_STATUS_TO_COMPARISON = {"COMPARISON_READY": COMPARISON_COMPARED,
                             "CARRIER_NEEDS_ESTIMATE_SELECTION": COMPARISON_NEEDS_ESTIMATE_SELECTION,
                             "CARRIER_NEEDS_STRUCTURE_MAPPING": COMPARISON_NEEDS_STRUCTURE_MAPPING}

# --------------------------------------------------------------------------------------- scope basis / origin
BASIS_ESTIMATING_TAKEOFF = "ESTIMATING_TAKEOFF"           # quick estimate: what the user CHOSE to estimate
BASIS_CONFIRMED_REPAIR_SCOPE = "CONFIRMED_REPAIR_SCOPE"   # repair analysis: what the user CONFIRMED as damage
ORIGIN_SELECTED_TAKEOFF = "SELECTED_TAKEOFF"              # a component on a facet the takeoff selected
ORIGIN_CONSEQUENTIAL = "CONSEQUENTIAL_TO_SELECTION"       # work the engine's existing rules add OFF the selection
ORIGIN_CONFIRMED_EVENTS = "FROM_CONFIRMED_EVENTS"         # a component the engine built from confirmed events

# ------------------------------------------------------------------------------------------- refusal codes
REFUSAL_CODES = (
    "MISSING_XML", "MISSING_PROJECT_CONFIG", "OBJECTIVE_MISMATCH", "PROJECT_CONFIG_INVALID",
    "MATERIAL_DECLARATION_MISSING", "SOURCE_MISMATCH",
    "SURFACE_SELECTION_MISSING", "SURFACE_SELECTION_MALFORMED", "SELECTOR_UNSUPPORTED", "SELECTOR_RESERVED",
    "EMPTY_SELECTION", "UNKNOWN_FACET", "UNKNOWN_STRUCTURE", "EXCLUDED_FACET_SELECTED", "UNKNOWN_EXCLUDED_FACET",
    "OPERATION_MISSING", "OPERATION_UNSUPPORTED", "CONFIRMED_SELECTION_MALFORMED", "SECOND_MATERIAL_AUTHORITY",
    "ENGINE_REFUSED", "REQUIRED_RESULT_INVALID",
)


class WorkflowRequestRefused(ValueError):
    """A workflow request that cannot be run as asked. `code` is one of REFUSAL_CODES; the message says what is
    wrong and what to do. Nothing is defaulted, guessed or partially run."""

    def __init__(self, code: str, message: str):
        if code not in REFUSAL_CODES:
            raise ValueError(f"FRAME ARC-07a: unknown refusal code {code!r}")
        self.code = code
        super().__init__(f"FRAME ARC-07a [{code}]: {message}")


class WorkflowIntegrityError(RuntimeError):
    """A completed result changed after it was completed, or the comparison node altered its input. This is the
    carrier firewall tripping: it is never caught and repaired, only reported."""


# --------------------------------------------------------------------------------------------- canonical form
# --------------------------------------------- caller-independent transforms (ARC-07b r1, N-9 Option A; owner-approved)
# The recursive canonical() / _value_form() / copy.deepcopy() spend one Python frame (or two) per nesting level, so
# whether a valid carrier of n <= 500 containers could be processed depended on how deep the CALLER already was (N-9).
# The three transforms below rebuild EXACT builtin dict / list nodes with an explicit stack instead: post-order,
# left to right, keys evaluated before their values (the order of the dict comprehensions they replace). They only
# ever touch a node through type() identity and the builtin accessors dict.keys / dict.values / list iteration of an
# EXACT dict or list, so no method of a caller object runs here. Every other node (a dataclass, tuple, set, numpy
# value, dict subclass, ...) is handed, as a whole, to the ORIGINAL recursive function, which treats it exactly as
# before. A container met again on its own path (a cycle) raises RecursionError, as the recursive versions did;
# shared (non-cyclic) containers are expanded at each place, as the recursive versions did. So for every input both
# versions can process, the output is identical; the only new outcome is that deep plain nesting no longer runs
# out of Python frames. (Carrier inputs never reach these as anything but a plain tree: the workflow's preflight
# has already refused every other shape.)
_CYCLE = "FRAME ARC-07b: a container refers to itself (a cycle has no canonical form)"


def _iter_rebuild(obj: Any, leaf, key_of):
    """Iteratively rebuild the exact-dict / exact-list skeleton of obj; leaf(x) maps every other node, key_of(k) every
    key of an exact dict. Precondition: type(obj) is dict or list."""
    root_out = []
    on_path = {id(obj)}
    # a frame: [node, is_dict, keys (or None), values, next index, output keys, output values]
    if type(obj) is dict:
        stack = [[obj, True, list(dict.keys(obj)), list(dict.values(obj)), 0, [], []]]
    else:
        stack = [[obj, False, None, list(obj), 0, None, []]]
    while stack:
        fr = stack[-1]
        is_dict, keys, vals, i, kout, vout = fr[1], fr[2], fr[3], fr[4], fr[5], fr[6]
        n = len(vals)
        descended = False
        while i < n:                                          # leaves in a run; stop at the next container
            if is_dict:
                kout.append(key_of(keys[i]))                  # the key, before its value (comprehension order)
            c = vals[i]
            i += 1
            tc = type(c)
            if tc is dict or tc is list:
                if id(c) in on_path:
                    raise RecursionError(_CYCLE)
                on_path.add(id(c))
                if tc is dict:
                    stack.append([c, True, list(dict.keys(c)), list(dict.values(c)), 0, [], []])
                else:
                    stack.append([c, False, None, list(c), 0, None, []])
                descended = True
                break
            vout.append(leaf(c))
        fr[4] = i
        if descended:
            continue
        stack.pop()
        on_path.discard(id(fr[0]))
        if fr[1]:
            built = {}
            for k, v in zip(fr[5], fr[6]):
                built[k] = v                                  # duplicate keys: the later value wins, first position kept
        else:
            built = fr[6]
        (stack[-1][6] if stack else root_out).append(built)
    return root_out[0]


def _canonical_leaf(obj: Any) -> Any:
    t = type(obj)
    if t is str or t is int or t is bool or obj is None:
        return obj
    if t is float:
        if not math.isfinite(obj):
            raise ValueError(f"FRAME ARC-07a: a non-finite number ({obj!r}) cannot enter a workflow result")
        return obj
    return _canonical_rec(obj)                                # any other node: the original recursive rules


def canonical(obj: Any) -> Any:
    """Plain JSON-able form: dataclasses -> dicts, tuples/lists/sets -> lists (sets sorted), mapping keys -> str,
    numpy scalars/arrays -> Python values. Floats must be finite (a NaN is a defect, never a value).
    (ARC-07b r1) Exact dict / list nesting is rebuilt iteratively (see above); identical output, caller-independent."""
    t = type(obj)
    if t is dict or t is list:
        return _iter_rebuild(obj, _canonical_leaf, str)
    return _canonical_rec(obj)


def _canonical_rec(obj: Any) -> Any:
    """The original recursive canonical form (r0, unchanged). Its children go back through canonical()."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return canonical(asdict(obj))
    if isinstance(obj, Mapping):
        return {str(k): canonical(v) for k, v in obj.items()}
    if isinstance(obj, (set, frozenset)):
        return sorted((canonical(v) for v in obj), key=lambda v: json.dumps(v, sort_keys=True))
    if isinstance(obj, (list, tuple)):
        return [canonical(v) for v in obj]
    if hasattr(obj, "tolist") and not isinstance(obj, (str, bytes)):
        return canonical(obj.tolist())
    if isinstance(obj, bool) or obj is None or isinstance(obj, (int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"FRAME ARC-07a: a non-finite number ({obj!r}) cannot enter a workflow result")
        return obj
    raise TypeError(f"FRAME ARC-07a: {type(obj).__name__} has no canonical form")


def canonical_json(obj: Any) -> str:
    return json.dumps(canonical(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _value_leaf(obj: Any) -> Any:
    t = type(obj)
    if t is str or t is bool or obj is None:
        return obj
    if t is int or t is float:
        return float(obj)
    return _value_form_rec(obj)                               # any other node: the original recursive rules


def _value_form(obj: Any) -> Any:
    """(ARC-07b r1) Exact dict / list nesting rebuilt iteratively, keys kept as they are; identical output to the
    recursive rules in _value_form_rec, caller-independent."""
    t = type(obj)
    if t is dict or t is list:
        return _iter_rebuild(obj, _value_leaf, _same)
    return _value_form_rec(obj)


def _same(k: Any) -> Any:
    return k


def _value_form_rec(obj: Any) -> Any:
    """Every number as its float VALUE (bools stay bools). A fingerprint identifies VALUES: an integral quantity is the
    same quantity whether numpy hands it over as int or float (observed by the ARC-07a real-Pyodide lane: the engine's
    valley shake count arrives as int on Pyodide 0.28 / numpy 2.2.5 and as float on desktop CPython / numpy 2.5.3 —
    equal values, different JSON). Payloads keep the engine's own types.
    SCOPE OF A FINGERPRINT: it is EXACT over every float bit, so it is an identity WITHIN ONE RUNTIME — which is what
    the carrier firewall and tamper detection need. It is not a cross-runtime identity: raw unrounded geometry (e.g. an
    edge's contact length) differs between WebAssembly and desktop CPython in the last bits (observed ~3e-15). The
    real-Pyodide lane therefore compares the BILLED outputs across runtimes, and fingerprints only within each."""
    if isinstance(obj, dict):
        return {k: _value_form(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_value_form(v) for v in obj]
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, (int, float)):
        return float(obj)
    return obj


def fingerprint(obj: Any) -> str:
    """sha256 of the canonical JSON of the VALUE form — the identity a completed result is compared by."""
    text = json.dumps(_value_form(canonical(obj)), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def id_sort_key(value: Any):
    """Natural order of parser ids ('F2' < 'F10'); the ONE order every output list of ids uses."""
    v = str(value)
    prefix = "".join(ch for ch in v if not ch.isdigit())
    digits = "".join(ch for ch in v if ch.isdigit())
    return (prefix, int(digits or "0"), v)


# ------------------------------------------------------------------------------------------- request shapes
def _refuse(code, msg):
    raise WorkflowRequestRefused(code, msg)


def _id_list(value, where, code_malformed="SURFACE_SELECTION_MALFORMED"):
    if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
        _refuse(code_malformed, f"{where} must be a list of id strings; got {type(value).__name__}")
    out = []
    for v in value:
        if not isinstance(v, str) or not v.strip():
            _refuse(code_malformed, f"{where} must hold non-empty id strings; got {v!r}")
        out.append(v.strip())
    return out


def validate_surface_selection(surface_selection) -> dict:
    """THE validation of a quick-estimate surface selector (shape only; ids are checked against the roof by
    workflow_nodes.resolve_surface_selection). Returns a normalized copy: ids de-duplicated and naturally ordered,
    so equivalent selections are identical. Raises WorkflowRequestRefused."""
    if surface_selection is None:
        _refuse("SURFACE_SELECTION_MISSING", "a quick estimate must say which roof surfaces it estimates: "
                f"{{'kind': one of {list(SURFACE_SELECTOR_KINDS)}, ...}}. Nothing is selected by default.")
    if not isinstance(surface_selection, Mapping):
        _refuse("SURFACE_SELECTION_MALFORMED", f"surface_selection must be an object; got "
                f"{type(surface_selection).__name__}")
    kind = surface_selection.get("kind")
    if kind in RESERVED_SELECTOR_KINDS:
        _refuse("SELECTOR_RESERVED", f"selector {kind!r} is RESERVED: the measurement input carries no reliable "
                "roof-section identity, so no section can be selected. Select facets or structures instead.")
    if kind not in SURFACE_SELECTOR_KINDS:
        _refuse("SELECTOR_UNSUPPORTED", f"surface_selection.kind must be one of {list(SURFACE_SELECTOR_KINDS)}; "
                f"got {kind!r}")
    extra = sorted(set(map(str, surface_selection)) - set(SELECTOR_KEYS[kind]))
    if extra:
        _refuse("SURFACE_SELECTION_MALFORMED", f"a {kind!r} selector carries unknown field(s) {extra}; it allows "
                f"{list(SELECTOR_KEYS[kind])}")
    out = {"kind": kind}
    if kind == SELECTOR_FACETS:
        ids = _id_list(surface_selection.get("facet_ids"), "surface_selection.facet_ids")
        if not ids:
            _refuse("EMPTY_SELECTION", "surface_selection.facet_ids is empty: name at least one facet.")
        out["facet_ids"] = sorted(set(ids), key=id_sort_key)
    elif kind == SELECTOR_STRUCTURES:
        ids = _id_list(surface_selection.get("structure_ids"), "surface_selection.structure_ids")
        if not ids:
            _refuse("EMPTY_SELECTION", "surface_selection.structure_ids is empty: name at least one structure.")
        out["structure_ids"] = sorted(set(ids), key=id_sort_key)
    excl = surface_selection.get("excluded_facet_ids", [])
    out["excluded_facet_ids"] = sorted(set(_id_list(excl, "surface_selection.excluded_facet_ids")), key=id_sort_key)
    return out


def validate_operation(operation) -> str:
    """A quick estimate's operation: REQUIRED and one of QUICK_ESTIMATE_OPERATIONS. Never defaulted."""
    if operation is None or (isinstance(operation, str) and not operation.strip()):
        _refuse("OPERATION_MISSING", "a quick estimate must name its takeoff operation explicitly (supported: "
                f"{list(QUICK_ESTIMATE_OPERATIONS)}). None is assumed.")
    if operation not in QUICK_ESTIMATE_OPERATIONS:
        _refuse("OPERATION_UNSUPPORTED", f"takeoff operation {operation!r} is not supported in this build "
                f"(supported: {list(QUICK_ESTIMATE_OPERATIONS)}). Partial or component takeoffs are not modelled; "
                "nothing is approximated.")
    return operation


def classify_carrier_input(normalized_carrier_input):
    """-> (state, detail). state is None when the input is a readable normalized carrier input (detail = a deep
    copy of it); otherwise COMPARISON_NOT_PROVIDED / COMPARISON_UNREADABLE with a reason. Row-level validity is
    decided by the normalizer (INVALID), not here."""
    if normalized_carrier_input is None:
        return COMPARISON_NOT_PROVIDED, "no carrier input was supplied"
    if isinstance(normalized_carrier_input, (str, bytes, bytearray)):
        return COMPARISON_UNREADABLE, ("raw text/bytes are not a normalized carrier input (reading an estimate "
                                       "document is a separate, user-confirmed step)")
    if not isinstance(normalized_carrier_input, Mapping):
        return COMPARISON_UNREADABLE, f"a carrier input must be an object; got {type(normalized_carrier_input).__name__}"
    kind = normalized_carrier_input.get("kind")
    if kind not in CARRIER_INPUT_KINDS:
        return COMPARISON_UNREADABLE, f"carrier input kind {kind!r} is not one of {list(CARRIER_INPUT_KINDS)}"
    extra = sorted(set(map(str, normalized_carrier_input)) - set(CARRIER_INPUT_KEYS))
    if extra:
        return COMPARISON_UNREADABLE, f"carrier input carries unknown field(s) {extra}"
    rows = normalized_carrier_input.get("rows")
    if isinstance(rows, (str, bytes)) or not isinstance(rows, (list, tuple)):
        return COMPARISON_UNREADABLE, f"carrier input rows must be a list of row objects; got {type(rows).__name__}"
    vci = normalized_carrier_input.get("verified_claim_info")
    if vci is not None and not isinstance(vci, Mapping):
        return COMPARISON_UNREADABLE, "verified_claim_info must be an object when given"
    return None, plain_copy(dict(normalized_carrier_input))    # (ARC-07b r1, N-9) caller-independent copy


_NOT_PLAIN = object()


def _plain_tree_copy(obj: Any) -> Any:
    """An iterative copy of an exact dict / list TREE with exact str / int / float / bool / None leaves (the shape
    the carrier preflight admits), or _NOT_PLAIN when obj is anything else (another node type, a container reached
    twice, a cycle). Leaves are immutable atoms, which copy.deepcopy also returns as they are, so for a plain tree
    the result equals copy.deepcopy(obj). Touches nodes only through type() and the builtin accessors."""
    t = type(obj)
    if t is not dict and t is not list:
        return _NOT_PLAIN
    seen = set()

    def leaf(c):
        tc = type(c)
        if tc is str or tc is int or tc is float or tc is bool or c is None:
            return c
        raise _NotPlain()

    def key_of(k):
        if type(k) is not str:
            raise _NotPlain()
        return k
    # a tree check first (identity-based; no node is touched beyond type() and the builtin accessors)
    stack = [obj]
    while stack:
        v = stack.pop()
        if id(v) in seen:
            return _NOT_PLAIN                                 # shared or cyclic: copy.deepcopy keeps that shape
        seen.add(id(v))
        for c in (dict.values(v) if type(v) is dict else v):
            tc = type(c)
            if tc is dict or tc is list:
                stack.append(c)
    try:
        return _iter_rebuild(obj, leaf, key_of)
    except _NotPlain:
        return _NOT_PLAIN


class _NotPlain(Exception):
    pass


def plain_copy(obj: Any) -> Any:
    """copy.deepcopy(obj), made caller-independent for plain JSON trees (ARC-07b r1, N-9): a plain tree is copied
    iteratively; anything else goes to copy.deepcopy exactly as before."""
    c = _plain_tree_copy(obj)
    return copy.deepcopy(obj) if c is _NOT_PLAIN else c


# --------------------------------------------------------------------------------------------- result types
_WORKFLOW_RESULT_FIELDS = (
    "contract_version", "objective", "status", "project_id", "source_record_id", "operation", "surface_selection",
    "selected_facet_ids", "excluded_facet_ids", "event_facet_ids", "required_scope", "quantity_takeoff",
    "comparison_status", "unsupported_operations", "held_operations", "export_gate", "receipt",
)


# ------------------------------------------------------------------------------- issuance (ARC-07b, QA finding F-C)
# A completed result is ISSUED only by a workflow run (workflow_nodes). Issuance seals the result's canonical payload
# with a key that exists only inside this process and is never written into any payload: an HMAC-SHA256 over the whole
# payload — status, required scope / takeoff, export gate, receipt (incl. the engine-result fingerprint), project and
# source identity. The public constructor WorkflowResult(...) and make_workflow_result(...) build UNSEALED results: a
# caller can build one (e.g. relabel an UNRESOLVED payload COMPLETE), but it is not an issued, completed required scope.
# TRUST BOUNDARY (in-process API, not cryptography against the process itself): code that reads this module's private
# key, spoofs a module name, or monkeypatches FRAME modules is outside it — any in-process Python can do that.
#
# (ARC-07b r2, independent QA F-C HOLD / QA-F-H) Verification never runs code supplied by the caller. r1 judged an
# issued result partly THROUGH the caller's objects: it sealed-checked `self._payload_json.encode(...)` (a str subclass
# could return the genuine bytes while json.loads read forged text), and it fingerprinted `self._engine_result` through
# canonical(), which asks a foreign object for its own `.tolist()` (a proxy could fingerprint as one engine and read as
# another). r2 binds an issued result to the EXACT representation a workflow issues:
#   * payload and seal must be EXACT str, read ONCE from the result's own (exact) instance dictionary; the seal is
#     computed with the builtin str.encode; the constructor (and so dataclasses.replace) refuses any other type;
#   * the engine result must be built ONLY from exact builtin values (str / int / float / bool / None, and exact dict
#     with exact-text keys / list / tuple) and the engine's OWN dataclass types — recorded BY IDENTITY when a workflow
#     issues a result, and only if they define no attribute / copy / pickle hook and no descriptor over a field. The
#     whole structure is checked (iteratively, by type() identity alone; no cycle; bounded depth and expanded size)
#     BEFORE its fingerprint is computed, so no caller method can give the check one view and the comparison another;
#   * the comparison works from ONE verified snapshot (payload text, engine object) and re-verifies afterwards.
#
# (ARC-07b r3, independent QA F-C HOLD / QA-F-I) r2's comparison node was handed copy.deepcopy(<the verified engine>),
# made AFTER the carrier was read. copy.deepcopy consults the public copyreg registry (and a live engine object can be
# changed by a second thread between the check and the copy), so a reducer registered with copyreg.pickle() — on the
# engine type or on a nested one — decided what the node compared, while the receipt still read "unmodified". r2's
# issuer likewise built the issued result with copy.deepcopy(<the engine's fresh result>), so a reducer registered
# BEFORE issuance could make the issued engine an instance of a caller's look-alike class. r3 never copies an engine
# result through copy / deepcopy / pickle / copyreg or any method of its nodes: the ONE walk that checks the issued
# representation (_trusted_engine) also builds, with builtin operations only, a DETACHED copy of it (clone=True). The
# issuer seals that copy; _verified_issued returns that copy — verified AS MATERIALIZED (walked again, and its
# fingerprint equal to the sealed one) — and the comparison node is handed only that copy, before the carrier is read.
# TRUST BOUNDARY (r3, stated explicitly; independent QA O-3). INSIDE the promise: any public in-process mechanism that
# can act on a genuine issued result without editing FRAME code or reading its private key — the public copyreg registry
# (copyreg.pickle / copyreg.dispatch_table), ordinary copy / deepcopy / pickle reducers, polymorphic caller values,
# __reduce__ / __deepcopy__ / __getattr__ / .tolist() hooks, ordinary concurrent threads mutating the submitted result,
# and deliberate edits of its public instance data. OUTSIDE it: tampering with FRAME modules, classes, code objects,
# sys.modules / module namespaces or the private issuer key; calls to private key / learner internals (_seal_of,
# _trusted_engine(..., learn=True)); and unrestricted interpreter inspection / manipulation (sys.settrace,
# sys.setprofile, frame.f_locals writes, gc referrer walks). Those may appear only as clearly labelled TEST-ONLY
# scheduling instrumentation, never as an in-boundary attack.
_ISSUER_KEY = secrets.token_bytes(32)                      # per process; never exported, never in a payload
_ISSUER_MODULE = "workflow_nodes"                         # the one module that completes workflows
_ISSUER_SHAPER = "_shape_result"                           # ... in its one shaping step ...
_ISSUER_ENTRIES = ("run_quick_estimate", "run_repair_analysis")   # ... called by an objective's own entry point
_RESULT_FIELD_NAMES = frozenset(("_payload_json", "_engine_result", "_seal"))


def _seal_of(payload_json: str) -> str:
    """(r2) Callers pass an EXACT str only; the builtin str.encode is called directly, never a method of the value."""
    return hmac.new(_ISSUER_KEY, str.encode(payload_json, "utf-8"), hashlib.sha256).hexdigest()


# ---------------------------------------------------- (ARC-07b r2, F-C) the engine representation a workflow issues
# The engine's own dataclass types, recorded BY IDENTITY (id -> the type, kept alive) when a workflow issues a result.
# Nothing else adds to it. A type is recorded only if it is a plain module-level dataclass of the plain metaclass that
# defines none of _ENGINE_TYPE_HOOKS and no data descriptor over a field, anywhere in its MRO: reading its fields,
# copying it and fingerprinting it then run no code but the builtins' and the dataclass machinery's.
_ENGINE_TYPES: dict = {}
_ENGINE_TYPE_HOOKS = ("__getattr__", "__getattribute__", "__deepcopy__", "__copy__", "__reduce__", "__reduce_ex__",
                      "__getstate__", "__setstate__", "__class__", "__slots__")
_ENGINE_FIELDS: dict = {}                                  # id(type) -> (field names in order, as a frozenset)
_ENGINE_MAX_DEPTH = 100                                     # issued engine results are 3 - 6 levels deep
_ENGINE_MAX_EXPANDED = 2_000_000                            # ... and expand to <= ~5,100 nodes (largest observed)
_GETSET = type(type.__dict__["__dict__"])
# (ARC-07b r7, independent QA QA-R6-C1) READING AN OBJECT'S OWN ATTRIBUTE DICTIONARY WITHOUT ITS CURRENT CLASS.
# object.__getattribute__(x, "__dict__") looks "__dict__" up on type(x) AT THE MOMENT OF THE READ. FRAME decides x's
# type first (type() identity), so a racing thread's public edit object.__setattr__(x, "__class__", C) between that
# decision and the read made C's own `__dict__` property (caller code) run inside FRAME's read — it could return the
# genuine dictionary unnoticed, or raise anything. r7 never asks the live object's class: the read goes through the
# builtin instance-dictionary getset descriptor of the type FRAME ALREADY DECIDED (exactly WorkflowResult; or a recorded
# engine type, whose getset was vetted and kept when it was recorded), called through the getset type's own __get__ —
# C code that checks the object's layout by the type's MRO and returns its instance dictionary, never consulting the
# object's class dictionary. type(x) is the decided type is re-checked AFTER the read; any mismatch, a layout the
# descriptor refuses (TypeError) or no instance dictionary (AttributeError) is refused by the caller — is_issued False,
# a verification or engine walk WorkflowIntegrityError. Nothing else is caught.
_GETSET_GET = _GETSET.__get__                               # the builtin getset's own __get__ (C), fetched once
_ENGINE_DICT: dict = {}                                     # (r7) id(type) -> its vetted builtin instance-dict getset


def _instance_dict_descriptor(t: type):
    """(r7) The descriptor attribute lookup finds for "__dict__" on instances of the EXACT type t — the first class of
    t's MRO that defines one — when it is the builtin instance-dictionary getset; otherwise None (a caller-defined
    `__dict__` property, a class without one). Read from FRAME's own, already-checked type, never from a live object."""
    for c in t.__mro__:
        cd = c.__dict__
        if "__dict__" in cd:
            dd = cd["__dict__"]
            return dd if type(dd) is _GETSET else None
    return None


def _own_dict(x: Any, t: type, descriptor) -> Any:
    """(r7, QA-R6-C1) x's own instance dictionary, read ONCE through `descriptor` (the vetted builtin getset of the
    type t that the caller has ALREADY decided x is) — never through x's current class, so no `__dict__` property,
    __getattribute__ or other code of a class swapped in by a racing thread can run. Returns the exact dict, or None
    when the descriptor refuses x's layout (TypeError), x has no instance dictionary (AttributeError), the dictionary
    is not an exact dict, or type(x) is no longer t once it has been read."""
    if type(descriptor) is not _GETSET:
        return None
    try:
        d = _GETSET_GET(descriptor, x)
    except (TypeError, AttributeError):
        return None
    if type(d) is not dict or type(x) is not t:
        return None
    return d


def _engine_type_admissible(t: type) -> bool:
    if type(t) is not type or "__dataclass_fields__" not in t.__dict__:
        return False
    names = tuple(f.name for f in dataclass_fields(t))
    for c in t.__mro__:
        if c is object:
            continue
        if type(c) is not type:
            return False
        cd = c.__dict__
        if any(h in cd for h in _ENGINE_TYPE_HOOKS):
            return False
        if "__dict__" in cd and type(cd["__dict__"]) is not _GETSET:
            return False
        for n in names:
            if n in cd:
                tv = type(cd[n])
                if type(tv) is not type or any("__set__" in k.__dict__ or "__delete__" in k.__dict__
                                               for k in tv.__mro__ if k is not object):
                    return False
    module = sys.modules.get(t.__module__)
    if module is None or getattr(module, t.__qualname__, None) is not t:
        return False
    dict_descriptor = _instance_dict_descriptor(t)          # (r7) the builtin getset its instances' dictionary uses
    if dict_descriptor is None:
        return False
    _ENGINE_FIELDS[id(t)] = (names, frozenset(names))
    _ENGINE_DICT[id(t)] = dict_descriptor
    return True


def _engine_untrusted(what: str) -> WorkflowIntegrityError:
    return WorkflowIntegrityError(
        f"FRAME ARC-07b: this result's engine result is not the representation a workflow issues ({what}); it cannot "
        "stand as a completed required scope.")


def _trusted_engine(engine: Any, learn: bool = False, clone: bool = False):
    """Raise WorkflowIntegrityError unless `engine` is built only from the representation a workflow issues (see
    above). Iterative; touches each node only through type() identity, the builtin accessors of exact dict / list /
    tuple and the exact instance dictionary of a recorded engine type — no method of any other object is called.
    Shared (non-cyclic) nodes are allowed, as issued results have them; their EXPANDED size is bounded (canonical()
    expands them). `learn` is used only by the issuer, on the engine's own fresh result.
    (ARC-07b r3, QA-F-I) clone=True: the same walk also BUILDS and returns a DETACHED copy (otherwise None). Each node's
    children are read ONCE (one builtin copy of an exact dict's items / an instance's attribute dictionary / an exact
    list) and every check runs on that private read, so a racing thread cannot tear it or reach a key's __eq__. The
    copy is assembled by FRAME alone, from the copies of the children: an exact dict by dict.__setitem__ into a new
    dict (same keys, same order); an exact list as the new list itself; an exact tuple by tuple() over it; a recorded
    engine type by object.__new__(t) (no __new__ / __init__ / __post_init__ of the class runs) and dict.__setitem__ on
    the new instance's own attribute dictionary, field by field in the recorded order (no __setattr__, no descriptor).
    Leaves (exact str / int / float / bool / None) are immutable and kept. A node met again (shared, not a cycle) is
    copied once and shared again, so the copy has the original's aliasing — and so its expanded size. Never copy /
    deepcopy / pickle / copyreg, never a method of a node, never a caller-controlled constructor. The copy reflects
    the live object WHEN it was read: the caller verifies it as materialized (_verified_issued).
    (ARC-07b r7, QA-R6-C1) An engine object's attribute dictionary is read through the builtin getset recorded with
    its (already-checked) type — never through the object's current class — and its type is re-checked after the
    read; each node's copy is assembled from the type recorded when its children were read (kept in its traversal
    frame), never from a second type() of the live node."""
    sizes: dict = {}                                        # id -> expanded size of a finished node
    keep = [engine]                                         # every walked container stays alive: ids stay unique
    on_path = set()
    copies: dict = {}                                       # (r3) id -> the detached copy of a finished node
    keys_of: dict = {}                                      # (r3) id of an exact dict -> its keys, as read

    def children(x, t):
        if t is dict:
            items = list(dict.items(x))                     # (r3) keys and values from ONE read
            for kv in items:
                if type(kv[0]) is not str:
                    raise _engine_untrusted("a mapping key that is not exact text")
            if clone:
                keys_of[id(x)] = [kv[0] for kv in items]
            return [kv[1] for kv in items]
        if t is list or t is tuple:
            return list(x)
        if _ENGINE_TYPES.get(id(t)) is not t:
            if not (learn and _engine_type_admissible(t)):
                raise _engine_untrusted(f"a {t.__qualname__ if type(t) is type else 'foreign'} object")
            _ENGINE_TYPES[id(t)] = t
        d = _own_dict(x, t, _ENGINE_DICT.get(id(t)))         # (r7, QA-R6-C1) t's vetted getset, never x's class
        if d is None:
            raise _engine_untrusted("an engine object whose attribute dictionary was replaced, or whose class changed "
                                    "while it was read")
        names, name_set = _ENGINE_FIELDS[id(t)]
        items = list(dict.items(d))                         # (r3) ONE read; every check below is on this private list
        ks = [kv[0] for kv in items]
        if len(ks) != len(names) or any(type(k) is not str for k in ks) or set(ks) != name_set:
            raise _engine_untrusted("an engine object with added, missing or non-text attributes")
        got = dict(items)                                   # exact-text keys only (checked): no key method runs
        return [dict.__getitem__(got, n) for n in names]

    def is_leaf(x, t):
        if t is str or t is int or t is bool or x is None:
            return True
        if t is float:
            if not math.isfinite(x):
                raise _engine_untrusted("a non-finite number")
            return True
        return False

    def assembled(x, t, kids):
        """(r3) the detached copy of a finished node, from the copies of its children (see the docstring).
        (r7, QA-R6-C1) `t` is the type children() read the node as, kept in the node's traversal frame: the copy is
        built from that recorded type and the private read, never from type(x) again (a class swapped in after the
        read cannot change what is built, nor end the walk in a bare KeyError); x itself is used only by identity."""
        if t is dict:
            new = {}
            for k, v in zip(keys_of.pop(id(x)), kids):
                dict.__setitem__(new, k, v)
            return new
        if t is list:
            return kids                                     # a new exact list, built here
        if t is tuple:
            return tuple(kids)
        new = object.__new__(t)                             # a recorded, hook-free engine type: no __init__ runs
        nd = _own_dict(new, t, _ENGINE_DICT.get(id(t)))     # (r7) FRAME's own new object, through t's vetted getset
        if nd is None:
            raise _engine_untrusted("a recorded engine type whose instances have no attribute dictionary")
        for n, v in zip(_ENGINE_FIELDS[id(t)][0], kids):
            dict.__setitem__(nd, n, v)
        return new

    t0 = type(engine)
    if is_leaf(engine, t0):
        return engine if clone else None
    on_path.add(id(engine))
    stack = [[engine, children(engine, t0), 0, 1, t0]]      # [node, children, next index, expanded size so far,
    #                                                          (r7) the type children() read the node as]
    out = [[]]                                              # (r3, clone) the copies of each open frame's children
    unique = 1
    while stack:
        fr = stack[-1]
        kids, i = fr[1], fr[2]
        if i < len(kids):
            fr[2] = i + 1
            c = kids[i]
            tc = type(c)
            if is_leaf(c, tc):
                fr[3] += 1
                if clone:
                    out[-1].append(c)
            elif id(c) in on_path:
                raise _engine_untrusted("a container that refers to itself")
            elif id(c) in sizes:
                fr[3] += sizes[id(c)]
                if clone:
                    out[-1].append(copies[id(c)])           # shared in the original: shared in the copy
            else:
                unique += 1
                if unique > _ENGINE_MAX_EXPANDED or len(stack) >= _ENGINE_MAX_DEPTH:
                    raise _engine_untrusted("larger or deeper than any issued engine result")
                keep.append(c)
                on_path.add(id(c))
                stack.append([c, children(c, tc), 0, 1, tc])
                if clone:
                    out.append([])
            if fr[3] > _ENGINE_MAX_EXPANDED:
                raise _engine_untrusted("larger or deeper than any issued engine result")
            continue
        done = stack.pop()
        on_path.discard(id(done[0]))
        sizes[id(done[0])] = done[3]
        if clone:
            copies[id(done[0])] = assembled(done[0], done[4], out.pop())
            if stack:
                out[-1].append(copies[id(done[0])])
        if stack:
            stack[-1][3] += done[3]
            if stack[-1][3] > _ENGINE_MAX_EXPANDED:
                raise _engine_untrusted("larger or deeper than any issued engine result")
    return copies[id(engine)] if clone else None


def _result_fields(result: Any, t: Any = None):
    """(payload, engine result, seal) of a WorkflowResult, read ONCE from its own instance dictionary — which must be
    an exact dict holding exactly the three fields under exact text keys — without calling a method of any value.
    (r7, QA-R6-C1) `t` is the type the CALLER has already decided `result` is (by default exactly WorkflowResult:
    every verification checks that first). The dictionary is read through WorkflowResult's own builtin getset — never
    through result's current class — and type(result) is t is re-checked after the read, so a class swapped in after
    the caller's check runs no caller code here: the read is refused (WorkflowIntegrityError)."""
    if t is None:
        t = WorkflowResult
    d = _own_dict(result, t, _WORKFLOW_RESULT_DICT)          # (r7) never object.__getattribute__ on the live object
    if d is None:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's attribute dictionary was replaced, or its class "
                                     "changed while it was read; it is not a result a workflow issued.")
    items = list(dict.items(d))                             # (r3) ONE read: a racing thread cannot tear the three
    ks = [kv[0] for kv in items]                            # fields apart or reach a key's __eq__ in a lookup
    if len(ks) != 3 or any(type(k) is not str for k in ks) or set(ks) != _RESULT_FIELD_NAMES:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's attributes were added, removed or renamed; it is "
                                     "not a result a workflow issued.")
    got = dict(items)                                       # exact-text keys only (checked): no key method runs
    return dict.__getitem__(got, "_payload_json"), dict.__getitem__(got, "_engine_result"), dict.__getitem__(got, "_seal")


def _payload_text(result: Any) -> str:
    """The payload of a WorkflowResult as EXACT text (never parsed through a str subclass's own methods)."""
    payload = _result_fields(result, type(result))[0]
    if type(payload) is not str:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's payload is not exact text (a str subclass or another "
                                     "object stands in for it); it is not a result a workflow issued.")
    return payload


def _verified_issued(result: Any):
    """The ONE verification of a required result (ARC-07b r2). Returns (payload text, engine result) — the snapshot
    the comparison must use — or raises WorkflowIntegrityError unless `result` is exactly a WorkflowResult issued by a
    workflow run: an exact-text seal, an exact-text payload that is exactly the one sealed, and an engine result in the
    issued representation whose fingerprint is the one recorded in that payload's receipt.
    (ARC-07b r3, QA-F-I) The engine result returned is a DETACHED copy, never the result's own object: the walk that
    checks the issued representation builds it (_trusted_engine(clone=True): no copy / deepcopy / pickle / copyreg, no
    method of a node), and it is then verified AS MATERIALIZED — walked again (types, exact keys and field sets, finite
    leaves, no cycle, depth and expanded-size bounds) and fingerprinted (canonical() of exact builtins and recorded,
    hook-free engine types only) — against the fingerprint sealed in the payload's receipt. The live engine object is
    never canonicalized, so no caller object's method runs even if a racing thread puts one there; a copy read while
    the object was being changed is refused (or is value-identical to the issued engine). Nothing changes if the
    result's object is changed afterwards: the caller holds the copy."""
    if type(result) is not WorkflowResult:
        raise WorkflowIntegrityError("FRAME ARC-07b: this is not a WorkflowResult issued by a workflow run (another type "
                                     "or a subclass stands in for it).")
    payload, engine, seal = _result_fields(result)
    if type(seal) is not str or not seal:
        raise WorkflowIntegrityError(
            "FRAME ARC-07b: this result was not issued by a workflow run (it was built with the public constructor "
            "or make_workflow_result); it cannot stand as a completed required scope.")
    if type(payload) is not str:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's payload is not exact text (a str subclass or another "
                                     "object stands in for it); it is not a result a workflow issued.")
    if not (str.isascii(seal) and hmac.compare_digest(seal, _seal_of(payload))):
        raise WorkflowIntegrityError(
            "FRAME ARC-07b: this result's payload is not the one its workflow run issued (status, scope, export "
            "gate, receipt or identity was altered, or the seal was taken from another result).")
    data = json.loads(payload)
    want = data["receipt"]["engine_result_fingerprint"]
    snapshot = _trusted_engine(engine, clone=True)          # (r3) ONE detached copy, built by FRAME alone ...
    _trusted_engine(snapshot)                               # ... verified as materialized (structure) ...
    try:
        got = fingerprint(snapshot)                         # ... and by value (the sealed fingerprint), below
    except WorkflowRequestRefused:
        raise
    # (a RecursionError is NOT caught: the walk above bounds the engine's depth, so one can only come from the CALLER's
    # own stack near the interpreter limit — a property of the caller, never evidence that the result was changed)
    except (TypeError, ValueError, OverflowError) as e:
        raise WorkflowIntegrityError(f"FRAME ARC-07a: the completed {data['objective']} result was CHANGED after "
                                     "completion (its engine result no longer has a canonical form).") from e
    if got != want:
        raise WorkflowIntegrityError(
            f"FRAME ARC-07a: the completed {data['objective']} result was CHANGED after "
            f"completion (engine fingerprint {want[:19]}… is now {got[:19]}…). The required side is immutable.")
    return payload, snapshot


def _workflow_issuer():
    """Return the issuing function to workflow_nodes._shape_result while it is being run by run_quick_estimate or
    run_repair_analysis — and to no other caller (not even a direct call of the private _shape_result with a
    caller-built scope). It is fetched at each use, never stored in a module attribute, so no public name holds it.
    The frames are compared by IDENTITY — the imported module's own namespace and its functions' code objects — never
    by name, so a namespace that merely calls itself workflow_nodes is refused."""
    shaper, entry = sys._getframe(1), sys._getframe(2)
    g = shaper.f_globals
    module = sys.modules.get(_ISSUER_MODULE)                 # the IMPORTED module's namespace, not a look-alike
    ok = module is not None and g is getattr(module, "__dict__", None)
    if ok:
        fn = g.get(_ISSUER_SHAPER)
        ok = getattr(fn, "__code__", None) is shaper.f_code and entry.f_globals is g and any(
            getattr(g.get(name), "__code__", None) is entry.f_code for name in _ISSUER_ENTRIES)
    if not ok:
        raise WorkflowIntegrityError(f"FRAME ARC-07b: only {_ISSUER_MODULE}.{_ISSUER_SHAPER}, run by "
                                     f"{' / '.join(_ISSUER_ENTRIES)}, issues completed results (asked by "
                                     f"{g.get('__name__')!r}.{shaper.f_code.co_name})")

    def issue(payload: Mapping[str, Any], engine_result: Any) -> "WorkflowResult":
        # (ARC-07b r3, QA-F-I) the issued engine is NOT made by copy.deepcopy (which consults the public copyreg
        # registry: a reducer registered before issuance could seal a caller's look-alike object). make_workflow_result
        # checks the payload and builds the unsealed result around no engine; the engine's own fresh result is then
        # copied by the trusted walk itself — which records its types (r2) — verified as materialized, and sealed.
        r = make_workflow_result(payload, None)
        text, _, _ = _result_fields(r)
        engine = _trusted_engine(engine_result, learn=True, clone=True)   # (r2) records the engine's own types
        _trusted_engine(engine)
        if fingerprint(engine) != json.loads(text)["receipt"]["engine_result_fingerprint"]:
            raise WorkflowIntegrityError("FRAME ARC-07b: the engine result changed while it was being issued; it is "
                                         "not issued.")
        object.__setattr__(r, "_engine_result", engine)
        object.__setattr__(r, "_seal", _seal_of(text))
        return r
    return issue


def is_issued(result: Any) -> bool:
    """True when `result` is a WorkflowResult carrying an issuance seal (whether that seal still MATCHES its payload is
    verify_integrity's question). An unsealed WorkflowResult was built by a caller, not completed by a workflow. The
    type must be EXACTLY WorkflowResult: a subclass could override verify_integrity / as_dict / fingerprint.
    (r2) Decided by type() identity and the result's own exact instance dictionary only: no method of the result or
    of its seal runs (r1 called bool() on the seal, which a str subclass can answer).
    (r3) The instance dictionary is read ONCE; the seal is looked up in a private dictionary of exact-text keys only,
    so a key a racing thread adds (a str subclass, even one hashing like "_seal") is never compared.
    (r7, QA-R6-C1) The dictionary is read through WorkflowResult's own builtin getset, never through the result's
    current class, and the type is re-checked after the read: a class swapped in after the check above runs no caller
    code and the result is not issued (False)."""
    if type(result) is not WorkflowResult:
        return False
    d = _own_dict(result, WorkflowResult, _WORKFLOW_RESULT_DICT)
    if d is None:
        return False
    items = list(dict.items(d))                             # (r3) ONE read; the lookup below is on this private list
    if any(type(kv[0]) is not str for kv in items):
        return False                                        # (exact keys: a lookup then runs no foreign __eq__)
    seal = dict.get(dict(items), "_seal")
    return type(seal) is str and seal != ""


@dataclass(frozen=True)
class WorkflowResult:
    """A COMPLETED quick-estimate or repair-analysis result. Read-only: every accessor returns a fresh copy of the
    canonical payload, so a caller (or a comparison) that edits what it was handed cannot change the result.
    `_engine_result` is the engine's own RoofAssemblyResult, kept privately so the comparison node can be handed a
    COPY of it; its fingerprint is in the receipt and is re-checked by verify_integrity().
    (ARC-07b) `_seal` is the issuance seal over the payload (see above); it is not part of the payload, so a result's
    fingerprint and every payload field are exactly what they were before ARC-07b."""
    _payload_json: str
    _engine_result: Any = field(default=None, repr=False, compare=False)
    _seal: str = field(default="", repr=False, compare=False)

    def __post_init__(self):
        # (ARC-07b r2, F-C) the payload and the seal are EXACT text: a str subclass could show the seal check one
        # value and the JSON reader another. Refused at construction, so dataclasses.replace refuses it too.
        if type(self._payload_json) is not str or type(self._seal) is not str:
            raise WorkflowIntegrityError("FRAME ARC-07b: a WorkflowResult's payload and seal must be exact text (str), "
                                         "not a subclass or another object.")

    def as_dict(self) -> dict:
        return json.loads(_payload_text(self))

    def __getattr__(self, name):
        if name in _WORKFLOW_RESULT_FIELDS:
            return json.loads(_payload_text(self))[name]
        raise AttributeError(name)

    @property
    def fingerprint(self) -> str:
        """The identity of this result: the value fingerprint of its payload (which includes the engine fingerprint)."""
        return fingerprint(json.loads(_payload_text(self)))

    def verify_integrity(self) -> None:
        """Raise WorkflowIntegrityError unless this result was ISSUED by a workflow run, its payload is exactly the one
        that was sealed (ARC-07b, F-C: no relabelled status, replaced scope / takeoff, export gate, receipt or identity),
        and the private engine result is in the issued representation and still has the fingerprint recorded when it
        was completed. (r2) Judged by _verified_issued, which runs no method of the result's values."""
        _verified_issued(self)


# (ARC-07b r7, QA-R6-C1) the builtin getset every read of a WorkflowResult's own dictionary goes through (see _own_dict):
# taken from FRAME's own class once, at import; a class without one would make every read refuse, so it is required here.
_WORKFLOW_RESULT_DICT = _instance_dict_descriptor(WorkflowResult)
if _WORKFLOW_RESULT_DICT is None:                           # pragma: no cover — a definition error, never a caller's
    raise RuntimeError("FRAME ARC-07b r7: WorkflowResult has no builtin instance-dictionary descriptor")


_COMPARISON_RESULT_FIELDS = (
    "contract_version", "objective", "comparison_status", "comparison_basis", "required_objective",
    "required_fingerprint", "carrier_input_status", "carrier_input_reason", "carrier_input", "carrier_summary",
    "comparison", "receipt",
)


@dataclass(frozen=True)
class ComparisonWorkflowResult:
    """A carrier comparison over an UNCHANGED completed result. `required_result` is the very object that was
    passed in (identity preserved, never rebuilt); everything else is a read-only payload."""
    _payload_json: str
    required_result: Optional[WorkflowResult] = field(default=None, compare=False)

    def as_dict(self) -> dict:
        return json.loads(self._payload_json)

    def __getattr__(self, name):
        if name in _COMPARISON_RESULT_FIELDS:
            return json.loads(self._payload_json)[name]
        raise AttributeError(name)

    @property
    def fingerprint(self) -> str:
        return fingerprint(json.loads(self._payload_json))


def make_workflow_result(payload: Mapping[str, Any], engine_result: Any) -> WorkflowResult:
    missing = [k for k in _WORKFLOW_RESULT_FIELDS if k not in payload]
    extra = sorted(set(payload) - set(_WORKFLOW_RESULT_FIELDS))
    if missing or extra:
        raise ValueError(f"FRAME ARC-07a: workflow payload fields wrong (missing {missing}, extra {extra})")
    if payload["status"] not in RESULT_STATUSES:
        raise ValueError(f"FRAME ARC-07a: status {payload['status']!r} is not one of {RESULT_STATUSES}")
    return WorkflowResult(canonical_json(payload), copy.deepcopy(engine_result))


def make_comparison_result(payload: Mapping[str, Any], required_result: WorkflowResult) -> ComparisonWorkflowResult:
    missing = [k for k in _COMPARISON_RESULT_FIELDS if k not in payload]
    extra = sorted(set(payload) - set(_COMPARISON_RESULT_FIELDS))
    if missing or extra:
        raise ValueError(f"FRAME ARC-07a: comparison payload fields wrong (missing {missing}, extra {extra})")
    if payload["comparison_status"] not in COMPARISON_STATUSES:
        raise ValueError(f"FRAME ARC-07a: comparison status {payload['comparison_status']!r} is not bounded")
    return ComparisonWorkflowResult(canonical_json(payload), required_result)
