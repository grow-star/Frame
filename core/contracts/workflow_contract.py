""





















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


OBJECTIVE_REPAIR_ANALYSIS = "repair_analysis"
OBJECTIVE_QUICK_ESTIMATE = "quick_estimate"
OBJECTIVE_CARRIER_COMPARISON = "carrier_comparison"

WORKFLOW_OBJECTIVES = (OBJECTIVE_REPAIR_ANALYSIS, OBJECTIVE_QUICK_ESTIMATE, OBJECTIVE_CARRIER_COMPARISON)


ENGINE_RUN_OBJECTIVES = (OBJECTIVE_REPAIR_ANALYSIS, OBJECTIVE_QUICK_ESTIMATE)




OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF = "full_facet_replacement_takeoff"
QUICK_ESTIMATE_OPERATIONS = (OPERATION_FULL_FACET_REPLACEMENT_TAKEOFF,)

REPAIR_ANALYSIS_OPERATION = "confirmed_repair_events"


SELECTOR_FACETS = "facets"            
SELECTOR_STRUCTURES = "structures"    
SELECTOR_WHOLE_ROOF = "whole_roof"    
SURFACE_SELECTOR_KINDS = (SELECTOR_FACETS, SELECTOR_STRUCTURES, SELECTOR_WHOLE_ROOF)


RESERVED_SELECTOR_KINDS = ("roof_sections", "sections", "roof_section")
SELECTOR_KEYS = {SELECTOR_FACETS: ("kind", "facet_ids", "excluded_facet_ids"),
                 SELECTOR_STRUCTURES: ("kind", "structure_ids", "excluded_facet_ids"),
                 SELECTOR_WHOLE_ROOF: ("kind", "excluded_facet_ids")}




CARRIER_INPUT_MANUAL_ROWS = "manual_entry_rows"
CARRIER_INPUT_KINDS = (CARRIER_INPUT_MANUAL_ROWS,)
CARRIER_INPUT_KEYS = ("kind", "rows", "verified_claim_info")


STATUS_COMPLETE = "COMPLETE"          
STATUS_UNRESOLVED = "UNRESOLVED"      
RESULT_STATUSES = (STATUS_COMPLETE, STATUS_UNRESOLVED)

COMPARISON_NOT_REQUESTED = "NOT_REQUESTED"              
COMPARISON_NOT_PROVIDED = "NOT_PROVIDED"                
COMPARISON_UNREADABLE = "UNREADABLE"                    
COMPARISON_INVALID = "INVALID"                          
COMPARISON_REQUIRED_UNRESOLVED = "REQUIRED_SCOPE_UNRESOLVED"   
COMPARISON_NEEDS_ESTIMATE_SELECTION = "CARRIER_NEEDS_ESTIMATE_SELECTION"   
COMPARISON_NEEDS_STRUCTURE_MAPPING = "CARRIER_NEEDS_STRUCTURE_MAPPING"     
COMPARISON_COMPARED = "COMPARED"




COMPARISON_REVIEWED_OUTSIDE_SCOPE = "REVIEWED_OUTSIDE_SCOPE"
COMPARISON_STATUSES = (COMPARISON_NOT_PROVIDED, COMPARISON_UNREADABLE, COMPARISON_INVALID,
                       COMPARISON_REQUIRED_UNRESOLVED, COMPARISON_NEEDS_ESTIMATE_SELECTION,
                       COMPARISON_NEEDS_STRUCTURE_MAPPING, COMPARISON_COMPARED, COMPARISON_REVIEWED_OUTSIDE_SCOPE)

NODE_STATUS_TO_COMPARISON = {"COMPARISON_READY": COMPARISON_COMPARED,
                             "CARRIER_NEEDS_ESTIMATE_SELECTION": COMPARISON_NEEDS_ESTIMATE_SELECTION,
                             "CARRIER_NEEDS_STRUCTURE_MAPPING": COMPARISON_NEEDS_STRUCTURE_MAPPING}


BASIS_ESTIMATING_TAKEOFF = "ESTIMATING_TAKEOFF"           
BASIS_CONFIRMED_REPAIR_SCOPE = "CONFIRMED_REPAIR_SCOPE"   
ORIGIN_SELECTED_TAKEOFF = "SELECTED_TAKEOFF"              
ORIGIN_CONSEQUENTIAL = "CONSEQUENTIAL_TO_SELECTION"       
ORIGIN_CONFIRMED_EVENTS = "FROM_CONFIRMED_EVENTS"         


REFUSAL_CODES = (
    "MISSING_XML", "MISSING_PROJECT_CONFIG", "OBJECTIVE_MISMATCH", "PROJECT_CONFIG_INVALID",
    "MATERIAL_DECLARATION_MISSING", "SOURCE_MISMATCH",
    "SURFACE_SELECTION_MISSING", "SURFACE_SELECTION_MALFORMED", "SELECTOR_UNSUPPORTED", "SELECTOR_RESERVED",
    "EMPTY_SELECTION", "UNKNOWN_FACET", "UNKNOWN_STRUCTURE", "EXCLUDED_FACET_SELECTED", "UNKNOWN_EXCLUDED_FACET",
    "OPERATION_MISSING", "OPERATION_UNSUPPORTED", "CONFIRMED_SELECTION_MALFORMED", "SECOND_MATERIAL_AUTHORITY",
    "ENGINE_REFUSED", "REQUIRED_RESULT_INVALID",
)


class WorkflowRequestRefused(ValueError):
    ""


    def __init__(self, code: str, message: str):
        if code not in REFUSAL_CODES:
            raise ValueError(f"FRAME ARC-07a: unknown refusal code {code!r}")
        self.code = code
        super().__init__(f"FRAME ARC-07a [{code}]: {message}")


class WorkflowIntegrityError(RuntimeError):
    ""

















_CYCLE = "FRAME ARC-07b: a container refers to itself (a cycle has no canonical form)"


def _iter_rebuild(obj: Any, leaf, key_of):
    ""

    root_out = []
    on_path = {id(obj)}
    
    if type(obj) is dict:
        stack = [[obj, True, list(dict.keys(obj)), list(dict.values(obj)), 0, [], []]]
    else:
        stack = [[obj, False, None, list(obj), 0, None, []]]
    while stack:
        fr = stack[-1]
        is_dict, keys, vals, i, kout, vout = fr[1], fr[2], fr[3], fr[4], fr[5], fr[6]
        n = len(vals)
        descended = False
        while i < n:                                          
            if is_dict:
                kout.append(key_of(keys[i]))                  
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
                built[k] = v                                  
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
    return _canonical_rec(obj)                                


def canonical(obj: Any) -> Any:
    ""


    t = type(obj)
    if t is dict or t is list:
        return _iter_rebuild(obj, _canonical_leaf, str)
    return _canonical_rec(obj)


def _canonical_rec(obj: Any) -> Any:
    ""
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
    return _value_form_rec(obj)                               


def _value_form(obj: Any) -> Any:
    ""

    t = type(obj)
    if t is dict or t is list:
        return _iter_rebuild(obj, _value_leaf, _same)
    return _value_form_rec(obj)


def _same(k: Any) -> Any:
    return k


def _value_form_rec(obj: Any) -> Any:
    ""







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
    ""
    text = json.dumps(_value_form(canonical(obj)), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def id_sort_key(value: Any):
    ""
    v = str(value)
    prefix = "".join(ch for ch in v if not ch.isdigit())
    digits = "".join(ch for ch in v if ch.isdigit())
    return (prefix, int(digits or "0"), v)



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
    ""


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
    ""
    if operation is None or (isinstance(operation, str) and not operation.strip()):
        _refuse("OPERATION_MISSING", "a quick estimate must name its takeoff operation explicitly (supported: "
                f"{list(QUICK_ESTIMATE_OPERATIONS)}). None is assumed.")
    if operation not in QUICK_ESTIMATE_OPERATIONS:
        _refuse("OPERATION_UNSUPPORTED", f"takeoff operation {operation!r} is not supported in this build "
                f"(supported: {list(QUICK_ESTIMATE_OPERATIONS)}). Partial or component takeoffs are not modelled; "
                "nothing is approximated.")
    return operation


def classify_carrier_input(normalized_carrier_input):
    ""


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
    return None, plain_copy(dict(normalized_carrier_input))    


_NOT_PLAIN = object()


def _plain_tree_copy(obj: Any) -> Any:
    ""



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
    
    stack = [obj]
    while stack:
        v = stack.pop()
        if id(v) in seen:
            return _NOT_PLAIN                                 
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
    ""

    c = _plain_tree_copy(obj)
    return copy.deepcopy(obj) if c is _NOT_PLAIN else c



_WORKFLOW_RESULT_FIELDS = (
    "contract_version", "objective", "status", "project_id", "source_record_id", "operation", "surface_selection",
    "selected_facet_ids", "excluded_facet_ids", "event_facet_ids", "required_scope", "quantity_takeoff",
    "comparison_status", "unsupported_operations", "held_operations", "export_gate", "receipt",
)












































_ISSUER_KEY = secrets.token_bytes(32)                      
_ISSUER_MODULE = "workflow_nodes"                         
_ISSUER_SHAPER = "_shape_result"                           
_ISSUER_ENTRIES = ("run_quick_estimate", "run_repair_analysis")   
_RESULT_FIELD_NAMES = frozenset(("_payload_json", "_engine_result", "_seal"))


def _seal_of(payload_json: str) -> str:
    ""
    return hmac.new(_ISSUER_KEY, str.encode(payload_json, "utf-8"), hashlib.sha256).hexdigest()







_ENGINE_TYPES: dict = {}
_ENGINE_TYPE_HOOKS = ("__getattr__", "__getattribute__", "__deepcopy__", "__copy__", "__reduce__", "__reduce_ex__",
                      "__getstate__", "__setstate__", "__class__", "__slots__")
_ENGINE_FIELDS: dict = {}                                  
_ENGINE_MAX_DEPTH = 100                                     
_ENGINE_MAX_EXPANDED = 2_000_000                            
_GETSET = type(type.__dict__["__dict__"])











_GETSET_GET = _GETSET.__get__                               
_ENGINE_DICT: dict = {}                                     


def _instance_dict_descriptor(t: type):
    ""


    for c in t.__mro__:
        cd = c.__dict__
        if "__dict__" in cd:
            dd = cd["__dict__"]
            return dd if type(dd) is _GETSET else None
    return None


def _own_dict(x: Any, t: type, descriptor) -> Any:
    ""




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
    dict_descriptor = _instance_dict_descriptor(t)          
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
    ""



















    sizes: dict = {}                                        
    keep = [engine]                                         
    on_path = set()
    copies: dict = {}                                       
    keys_of: dict = {}                                      

    def children(x, t):
        if t is dict:
            items = list(dict.items(x))                     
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
        d = _own_dict(x, t, _ENGINE_DICT.get(id(t)))         
        if d is None:
            raise _engine_untrusted("an engine object whose attribute dictionary was replaced, or whose class changed "
                                    "while it was read")
        names, name_set = _ENGINE_FIELDS[id(t)]
        items = list(dict.items(d))                         
        ks = [kv[0] for kv in items]
        if len(ks) != len(names) or any(type(k) is not str for k in ks) or set(ks) != name_set:
            raise _engine_untrusted("an engine object with added, missing or non-text attributes")
        got = dict(items)                                   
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
        ""



        if t is dict:
            new = {}
            for k, v in zip(keys_of.pop(id(x)), kids):
                dict.__setitem__(new, k, v)
            return new
        if t is list:
            return kids                                     
        if t is tuple:
            return tuple(kids)
        new = object.__new__(t)                             
        nd = _own_dict(new, t, _ENGINE_DICT.get(id(t)))     
        if nd is None:
            raise _engine_untrusted("a recorded engine type whose instances have no attribute dictionary")
        for n, v in zip(_ENGINE_FIELDS[id(t)][0], kids):
            dict.__setitem__(nd, n, v)
        return new

    t0 = type(engine)
    if is_leaf(engine, t0):
        return engine if clone else None
    on_path.add(id(engine))
    stack = [[engine, children(engine, t0), 0, 1, t0]]      
    
    out = [[]]                                              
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
                    out[-1].append(copies[id(c)])           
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
    ""





    if t is None:
        t = WorkflowResult
    d = _own_dict(result, t, _WORKFLOW_RESULT_DICT)          
    if d is None:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's attribute dictionary was replaced, or its class "
                                     "changed while it was read; it is not a result a workflow issued.")
    items = list(dict.items(d))                             
    ks = [kv[0] for kv in items]                            
    if len(ks) != 3 or any(type(k) is not str for k in ks) or set(ks) != _RESULT_FIELD_NAMES:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's attributes were added, removed or renamed; it is "
                                     "not a result a workflow issued.")
    got = dict(items)                                       
    return dict.__getitem__(got, "_payload_json"), dict.__getitem__(got, "_engine_result"), dict.__getitem__(got, "_seal")


def _payload_text(result: Any) -> str:
    ""
    payload = _result_fields(result, type(result))[0]
    if type(payload) is not str:
        raise WorkflowIntegrityError("FRAME ARC-07b: this result's payload is not exact text (a str subclass or another "
                                     "object stands in for it); it is not a result a workflow issued.")
    return payload


def _verified_issued(result: Any):
    ""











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
    snapshot = _trusted_engine(engine, clone=True)          
    _trusted_engine(snapshot)                               
    try:
        got = fingerprint(snapshot)                         
    except WorkflowRequestRefused:
        raise
    
    
    except (TypeError, ValueError, OverflowError) as e:
        raise WorkflowIntegrityError(f"FRAME ARC-07a: the completed {data['objective']} result was CHANGED after "
                                     "completion (its engine result no longer has a canonical form).") from e
    if got != want:
        raise WorkflowIntegrityError(
            f"FRAME ARC-07a: the completed {data['objective']} result was CHANGED after "
            f"completion (engine fingerprint {want[:19]}… is now {got[:19]}…). The required side is immutable.")
    return payload, snapshot


def _workflow_issuer():
    ""




    shaper, entry = sys._getframe(1), sys._getframe(2)
    g = shaper.f_globals
    module = sys.modules.get(_ISSUER_MODULE)                 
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
        
        
        
        
        r = make_workflow_result(payload, None)
        text, _, _ = _result_fields(r)
        engine = _trusted_engine(engine_result, learn=True, clone=True)   
        _trusted_engine(engine)
        if fingerprint(engine) != json.loads(text)["receipt"]["engine_result_fingerprint"]:
            raise WorkflowIntegrityError("FRAME ARC-07b: the engine result changed while it was being issued; it is "
                                         "not issued.")
        object.__setattr__(r, "_engine_result", engine)
        object.__setattr__(r, "_seal", _seal_of(text))
        return r
    return issue


def is_issued(result: Any) -> bool:
    ""









    if type(result) is not WorkflowResult:
        return False
    d = _own_dict(result, WorkflowResult, _WORKFLOW_RESULT_DICT)
    if d is None:
        return False
    items = list(dict.items(d))                             
    if any(type(kv[0]) is not str for kv in items):
        return False                                        
    seal = dict.get(dict(items), "_seal")
    return type(seal) is str and seal != ""


@dataclass(frozen=True)
class WorkflowResult:
    ""





    _payload_json: str
    _engine_result: Any = field(default=None, repr=False, compare=False)
    _seal: str = field(default="", repr=False, compare=False)

    def __post_init__(self):
        
        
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
        ""
        return fingerprint(json.loads(_payload_text(self)))

    def verify_integrity(self) -> None:
        ""



        _verified_issued(self)




_WORKFLOW_RESULT_DICT = _instance_dict_descriptor(WorkflowResult)
if _WORKFLOW_RESULT_DICT is None:                           
    raise RuntimeError("FRAME ARC-07b r7: WorkflowResult has no builtin instance-dictionary descriptor")


_COMPARISON_RESULT_FIELDS = (
    "contract_version", "objective", "comparison_status", "comparison_basis", "required_objective",
    "required_fingerprint", "carrier_input_status", "carrier_input_reason", "carrier_input", "carrier_summary",
    "comparison", "receipt",
)


@dataclass(frozen=True)
class ComparisonWorkflowResult:
    ""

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
