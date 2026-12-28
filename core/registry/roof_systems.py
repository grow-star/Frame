""






































from __future__ import annotations

import math
from collections import namedtuple
from collections.abc import Mapping
from types import MappingProxyType

from appurtenance_types import BASE_FLASHED as _BASE_FLASHED   
from appurtenance_types import CURB_FLASHED as _CURB_FLASHED   
from shared_category_registry import RegistryWiringError   
from shared_category_registry import set_default_category_package   

PROPAGATE_TO_RIDGE = "PROPAGATE_TO_RIDGE"     
BOUNDED = "BOUNDED"                           
SHADOW_RULES = frozenset((PROPAGATE_TO_RIDGE, BOUNDED))

EVENT_TYPES = frozenset(("VALLEY", "TRANSITION", "APPURTENANCE", "PENETRATION", "FACET_REPLACEMENT"))


FacetGrid = namedtuple("FacetGrid", "gx gy X Y")









































































OPERATION_TYPES = frozenset(("field_piece_count", "roof_eave_ice_and_water", "combined_repair_patch",
                             "field_repair_layers", "field_repair_scope",
                             "wall_assembly_scope",    
                             "valley_assembly_spec",   
                             "layer_stack_scope",      
                             "layer_surface_options",  
                             "edge_assembly_options",  
                             "layer_entry_words",      
                             "localized_transition_repair_scope",    
                             "low_slope_component_scope"))           

RoofSystem = namedtuple("RoofSystem", "system_id resolve_profile disturbance claims_unlabelled_profiles expand_scope "
                                       "course_top_ft tie_in_courses appurtenance_clearance_in "
                                       "appurtenance_base_clearance_in profile_settings profile_presets "
                                       "refused_events operations pitch_break_reinforcement_in",
                        defaults=(None, None, None, None, None, None, frozenset(), MappingProxyType({}), None))
                                                       
                                                       
                                                       
                                                       
                                                       
                                                       


class RoofSystemRegistryError(LookupError):
    ""



_SYSTEMS: "dict[str, RoofSystem]" = {}
_UNLABELLED_CLAIMANT = None


def register(system_id, *, resolve_profile, disturbance, expand_scope, claims_unlabelled_profiles=False,
             course_top_ft=None, tie_in_courses=None, appurtenance_clearance_in=None,
             appurtenance_base_clearance_in=None, profile_settings=None, profile_presets=None,
             refused_events=None, operations=None, pitch_break_reinforcement_in=None):
    ""


































































    global _UNLABELLED_CLAIMANT
    if not isinstance(system_id, str) or not system_id.strip():
        raise ValueError(f"system_id must be a non-empty string; got {system_id!r}")
    if not callable(resolve_profile):
        raise TypeError(f"{system_id}: resolve_profile must be callable")
    if not callable(expand_scope):
        raise TypeError(f"{system_id}: expand_scope must be callable (the package's scope engine — FRAME v104b)")
    if course_top_ft is not None and not callable(course_top_ft):
        raise TypeError(f"{system_id}: course_top_ft must be callable when declared (FRAME v105.4), or omitted")
    if tie_in_courses is not None and not (isinstance(tie_in_courses, int) and not isinstance(tie_in_courses, bool)
                                           and tie_in_courses > 0):
        raise TypeError(f"{system_id}: tie_in_courses must be a positive int when declared (FRAME v106.3b), or "
                        f"omitted; got {tie_in_courses!r}")
    if appurtenance_clearance_in is not None and not (
            isinstance(appurtenance_clearance_in, (int, float)) and not isinstance(appurtenance_clearance_in, bool)
            and appurtenance_clearance_in > 0):
        raise TypeError(f"{system_id}: appurtenance_clearance_in must be a positive number of inches when "
                        f"declared (FRAME v106.6c), or omitted; got {appurtenance_clearance_in!r}")
    if appurtenance_base_clearance_in is not None and not (
            isinstance(appurtenance_base_clearance_in, (int, float))
            and not isinstance(appurtenance_base_clearance_in, bool)
            and appurtenance_base_clearance_in > 0):
        raise TypeError(f"{system_id}: appurtenance_base_clearance_in must be a positive number of inches "
                        f"when declared (FRAME v106.6g), or omitted; got "
                        f"{appurtenance_base_clearance_in!r}")
    if pitch_break_reinforcement_in is not None:
        _w = pitch_break_reinforcement_in
        if not (isinstance(_w, (int, float)) and not isinstance(_w, bool) and math.isfinite(float(_w)) and _w > 0):
            raise TypeError(f"{system_id}: pitch_break_reinforcement_in must be a positive, finite number of inches "
                            f"when declared (FRAME MB-01b S1), or omitted; got {_w!r}")
        if course_top_ft is not None:
            raise ValueError(f"{system_id}: pitch_break_reinforcement_in is for a NON-coursed covering; this package "
                             f"also declares course_top_ft, whose pitch breaks are computed by course geometry. One "
                             f"pitch break, one rule (FRAME MB-01b S1).")
    profile_settings, profile_presets = _frozen_profile_declaration(system_id, resolve_profile,
                                                                    profile_settings, profile_presets)
    if not isinstance(disturbance, Mapping) or not disturbance:
        raise TypeError(f"{system_id}: disturbance must be a non-empty mapping of event type -> strategy")
    unknown = sorted(set(disturbance) - EVENT_TYPES)
    if unknown:
        raise ValueError(f"{system_id}: unknown repair-event type(s) {unknown}; known: {sorted(EVENT_TYPES)}")
    for ev, fn in disturbance.items():
        if not callable(fn):
            raise TypeError(f"{system_id}: disturbance[{ev!r}] must be callable")
    
    refused = frozenset(refused_events or ())
    stray = sorted(refused - set(disturbance))
    if stray:
        raise ValueError(f"{system_id}: refused_events {stray} are not keys of disturbance — a refusal is the "
                         f"package's own callable that raises by name, so it must be registered as one (ARC-05a)")
    ops = dict(operations or {})
    unknown_ops = sorted(set(ops) - OPERATION_TYPES)
    if unknown_ops:
        raise ValueError(f"{system_id}: unknown package operation(s) {unknown_ops}; known: {sorted(OPERATION_TYPES)} "
                         f"(ARC-05a)")
    for name, fn in ops.items():
        if not callable(fn):
            raise TypeError(f"{system_id}: operations[{name!r}] must be callable (ARC-05a)")
    entry = RoofSystem(system_id, resolve_profile, MappingProxyType(dict(disturbance)),
                       bool(claims_unlabelled_profiles), expand_scope, course_top_ft,
                       None if tie_in_courses is None else int(tie_in_courses),
                       None if appurtenance_clearance_in is None else float(appurtenance_clearance_in),
                       None if appurtenance_base_clearance_in is None
                       else float(appurtenance_base_clearance_in),
                       profile_settings, profile_presets, refused, MappingProxyType(ops),
                       None if pitch_break_reinforcement_in is None else float(pitch_break_reinforcement_in))
    existing = _SYSTEMS.get(system_id)
    if existing is not None:
        if (existing.resolve_profile is entry.resolve_profile
                and dict(existing.disturbance) == dict(entry.disturbance)
                and existing.claims_unlabelled_profiles == entry.claims_unlabelled_profiles
                and existing.expand_scope is entry.expand_scope
                and existing.course_top_ft is entry.course_top_ft
                and existing.tie_in_courses == entry.tie_in_courses
                and existing.appurtenance_clearance_in == entry.appurtenance_clearance_in
                and existing.appurtenance_base_clearance_in == entry.appurtenance_base_clearance_in
                and existing.profile_settings == entry.profile_settings
                and existing.profile_presets == entry.profile_presets
                and existing.refused_events == entry.refused_events
                and dict(existing.operations) == dict(entry.operations)
                and existing.pitch_break_reinforcement_in == entry.pitch_break_reinforcement_in):
            return existing
        raise RoofSystemRegistryError(
            f"roof system {system_id!r} is already registered with different strategies — two homes for one "
            f"system. A package registers exactly once.")
    if entry.claims_unlabelled_profiles and _UNLABELLED_CLAIMANT not in (None, system_id):
        raise RoofSystemRegistryError(
            f"{system_id!r} claims unlabelled profiles, but {_UNLABELLED_CLAIMANT!r} already does. At most one "
            f"package may own unlabelled (pre-ProjectConfig) profiles.")
    _SYSTEMS[system_id] = entry
    if entry.claims_unlabelled_profiles:
        _UNLABELLED_CLAIMANT = system_id
        
        
        
        
        
        
        set_default_category_package(system_id)
    return entry


def _frozen_profile_declaration(system_id, resolve_profile, profile_settings, profile_presets):
    ""


    if profile_settings is None:
        if profile_presets is not None:
            raise TypeError(f"{system_id}: profile_presets needs profile_settings (ARC-03a)")
        return None, None
    if not isinstance(profile_settings, Mapping) or not profile_settings:
        raise TypeError(f"{system_id}: profile_settings must be a non-empty mapping of setting -> spec (ARC-03a)")
    settings = []
    for name, spec in profile_settings.items():
        if not isinstance(name, str) or not name.strip():
            raise TypeError(f"{system_id}: profile_settings names must be non-empty strings; got {name!r}")
        spec = dict(spec or {})
        unknown = sorted(set(spec) - {"nullable", "choices"})
        if unknown:
            raise TypeError(f"{system_id}: profile_settings[{name!r}] has unknown spec key(s) {unknown}")
        choices = spec.get("choices")
        if choices is not None and (isinstance(choices, (str, bytes)) or not tuple(choices)):
            raise TypeError(f"{system_id}: profile_settings[{name!r}].choices must be a non-empty sequence or None")
        settings.append((name, (("nullable", bool(spec.get("nullable", False))),
                                ("choices", None if choices is None else tuple(choices)))))
    settings = tuple(sorted(settings))
    presets = None
    if profile_presets is not None:
        if not isinstance(profile_presets, Mapping) or not profile_presets:
            raise TypeError(f"{system_id}: profile_presets must be a non-empty mapping or omitted (ARC-03a)")
        names = {n for n, _s in settings}
        rows = []
        for pid, preset in profile_presets.items():
            preset = dict(preset or {})
            label, values = preset.get("label"), dict(preset.get("settings") or {})
            if not isinstance(pid, str) or not pid.strip() or not isinstance(label, str) or not label.strip():
                raise TypeError(f"{system_id}: every preset needs a non-empty id and a visible label (ARC-03a)")
            if set(values) != names:
                raise TypeError(f"{system_id}: preset {pid!r} must carry exactly the declared settings {sorted(names)}; "
                                f"got {sorted(values)}")
            resolve_profile({**values, "system_id": system_id})   
            rows.append((pid, (("label", label), ("settings", tuple(sorted(values.items()))))))
        presets = tuple(sorted(rows))
    return settings, presets


def profile_declaration(system_id):
    ""



    entry = get(system_id)
    if entry.profile_settings is None:
        return None
    settings = {n: {k: (list(v) if isinstance(v, tuple) else v) for k, v in spec} for n, spec in entry.profile_settings}
    presets = {}
    for pid, spec in (entry.profile_presets or ()):
        d = dict(spec)
        presets[pid] = {"label": d["label"], "settings": dict(d["settings"])}
    return {"settings": settings, "presets": presets}


def registered():
    return tuple(sorted(_SYSTEMS))


def unlabelled_profile_owner():
    ""


    return _UNLABELLED_CLAIMANT


def _none_registered():
    return RoofSystemRegistryError(
        "FRAME wiring: no roof-system package has registered with core/registry/roof_systems.py, so core "
        "geometry cannot resolve a disturbance strategy. This is missing wiring, not a geometry bug. Fix: import "
        "a roof-system package module (each module under deploy/roof_systems/<system>/ registers itself when "
        "imported) before calling core geometry from this entry point.")


def get(system_id):
    ""
    if not _SYSTEMS:
        raise _none_registered()
    try:
        return _SYSTEMS[system_id]
    except (KeyError, TypeError):
        raise RoofSystemRegistryError(
            f"FRAME wiring: no roof-system package registered system_id {system_id!r}. Registered: "
            f"{list(registered())}. Fix: import that system's package module, or correct the profile's "
            f"system_id.") from None


def course_top_ft(system_id, profile, courses=None):
    ""



    entry = get(system_id)
    if entry.course_top_ft is None:
        raise RegistryWiringError(
            f"FRAME: roof system {system_id!r} declares no course geometry (course_top_ft), so it cannot say where the "
            f"top of a course is — a covering that is not coursed has no answer. Fix: ask the coursed system, or have "
            f"the package declare course_top_ft at registration. (v105.4)")
    return entry.course_top_ft(profile, courses)


def declares_course_top_ft(system_id) -> bool:
    ""






    return get(system_id).course_top_ft is not None


def tie_in_courses(system_id):
    ""

    return get(system_id).tie_in_courses


def declares_pitch_break_reinforcement(system_id) -> bool:
    ""

    return get(system_id).pitch_break_reinforcement_in is not None


def pitch_break_reinforcement_in(system_id):
    ""

    return get(system_id).pitch_break_reinforcement_in


def appurtenance_clearance_in(system_id, flashing_method=None) -> float:
    ""























    s = get(system_id)
    if flashing_method == _BASE_FLASHED:
        clr = s.appurtenance_base_clearance_in
        if clr is None:
            raise RoofSystemRegistryError(
                f"roof system {system_id!r} declares no appurtenance_base_clearance_in, so core cannot size "
                f"the disturbance round a base-flashed item \u2014 a vent or a pipe jack \u2014 on one of its "
                f"facets. How far back a covering is disturbed to set a flange and lap it is a fact about "
                f"that covering, so the package must declare it; core holds no clearance of its own. Fix: "
                f"pass appurtenance_base_clearance_in to register() in {system_id}'s geometry module.")
        return float(clr)
    clr = s.appurtenance_clearance_in
    if clr is None:
        
        
        
        
        raise RoofSystemRegistryError(
            f"roof system {system_id!r} declares no appurtenance_clearance_in, so core cannot carve an "
            f"appurtenance disturbance zone for one of its facets. Core holds no clearance of its own: how "
            f"far back a covering is disturbed is a fact about that covering's material, so the package must "
            f"declare it. Fix: pass appurtenance_clearance_in to register() in {system_id}'s geometry "
            f"module.")
    return float(clr)


def declares_appurtenance_clearance(system_id) -> bool:
    ""

    return get(system_id).appurtenance_clearance_in is not None


def system_boundary_tie_in_ft(asking_system_id, other_system_id, profile) -> float:
    ""





























    n = tie_in_courses(asking_system_id)
    if n is None:
        return 0.0
    if not declares_course_top_ft(other_system_id):
        return 0.0
    return float(course_top_ft(other_system_id, profile, n))




IMPLEMENTED = "IMPLEMENTED"     
REFUSES = "REFUSES"             
NOT_DECLARED = "NOT_DECLARED"   


class UnsupportedPackageOperation(RoofSystemRegistryError):
    ""


def event_support(system_id, event_type):
    ""



    if event_type not in EVENT_TYPES:
        raise ValueError(f"unknown repair-event type {event_type!r}; known: {sorted(EVENT_TYPES)}")
    entry = get(system_id)
    if event_type not in entry.disturbance:
        return NOT_DECLARED
    return REFUSES if event_type in entry.refused_events else IMPLEMENTED


def declares_operation(system_id, name) -> bool:
    ""

    if name not in OPERATION_TYPES:
        raise ValueError(f"unknown package operation {name!r}; known: {sorted(OPERATION_TYPES)} (ARC-05a)")
    return name in get(system_id).operations


def require_operation(system_id, name):
    ""

    if not declares_operation(system_id, name):
        raise UnsupportedPackageOperation(
            f"FRAME: roof system {system_id!r} does not declare the package operation {name!r} (it declares "
            f"{sorted(get(system_id).operations) or 'none'}). Core has no answer of its own and will not borrow "
            f"another package's. (ARC-05a)")
    return get(system_id).operations[name]


def operation_owner(name, context="a roof-level operation"):
    ""







    if name not in OPERATION_TYPES:
        raise ValueError(f"unknown package operation {name!r}; known: {sorted(OPERATION_TYPES)} (ARC-05a)")
    if not _SYSTEMS:
        raise _none_registered()
    owners = [sid for sid in registered() if name in _SYSTEMS[sid].operations]
    if len(owners) == 1:
        return owners[0]
    if not owners:
        raise UnsupportedPackageOperation(
            f"FRAME: {context} needs the package operation {name!r}, and no registered roof system declares it "
            f"(registered: {list(registered())}). Core has no answer of its own. (ARC-05a)")
    raise RegistryWiringError(
        f"FRAME: {context} needs the package operation {name!r}, and {len(owners)} registered roof systems declare it "
        f"({owners}). Which covering owns a roof-level operation on a mixed roof is not ruled (ARC-06); core will not "
        f"pick one. (ARC-05a)")


def capabilities(system_id):
    ""




    e = get(system_id)
    from shared_category_registry import package_categories as _pc, field_category_id as _fc   
    try:
        owns, field = tuple(_pc(system_id)), _fc(system_id)
    except Exception as exc:                                      
        owns, field = None, f"NOT_REGISTERED ({type(exc).__name__})"
    return {
        "system_id": e.system_id,
        "events": {ev: event_support(system_id, ev) for ev in sorted(EVENT_TYPES)},
        "expand_scope": IMPLEMENTED,
        "resolve_profile": IMPLEMENTED,
        "claims_unlabelled_profiles": bool(e.claims_unlabelled_profiles),
        "course_top_ft": IMPLEMENTED if e.course_top_ft is not None else NOT_DECLARED,
        "tie_in_courses": e.tie_in_courses,
        "appurtenance_clearance_in": e.appurtenance_clearance_in,
        "appurtenance_base_clearance_in": e.appurtenance_base_clearance_in,
        "profile_declaration": profile_declaration(system_id),
        "operations": {name: (IMPLEMENTED if name in e.operations else NOT_DECLARED) for name in sorted(OPERATION_TYPES)},
        "pitch_break_reinforcement_in": e.pitch_break_reinforcement_in,   
        "owned_category_ids": owns,
        "field_category_id": field,
        "repairability": "NOT_IMPLEMENTED",
        "unit_rules": "NOT_IMPLEMENTED",
    }


def system_for_profile(profile):
    ""


    sid = None
    if profile is not None:
        sid = (profile if isinstance(profile, Mapping) else dict(profile)).get("system_id")
    if sid not in (None, ""):
        return get(sid)
    if not _SYSTEMS:
        raise _none_registered()
    if _UNLABELLED_CLAIMANT is None:
        raise RoofSystemRegistryError(
            f"FRAME: the profile carries no system_id and no registered package claims unlabelled profiles "
            f"(registered: {list(registered())}). Core does not assume a roof system. Fix: give the profile "
            f"a system_id.")
    return _SYSTEMS[_UNLABELLED_CLAIMANT]





PREDOMINANT_SYSTEM_KEY = "predominant_system_id"
FACET_SYSTEMS_KEY = "facet_systems"









EXCLUDED_FACETS_KEY = "excluded_facets"






PROJECT_CONFIG_KEY = "project_config"


def excluded_facets(confirmed_selection) -> frozenset:
    ""




    raw = (confirmed_selection or {}).get(EXCLUDED_FACETS_KEY)
    if raw is None:
        return frozenset()
    if isinstance(raw, (str, bytes)) or isinstance(raw, Mapping):
        raise TypeError(f"FRAME: {EXCLUDED_FACETS_KEY} must be a sequence of face ids; got {type(raw).__name__}")
    return frozenset(str(f) for f in raw)


def _facet_exceptions(confirmed_selection):
    ""
    raw = (confirmed_selection or {}).get(FACET_SYSTEMS_KEY)
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise TypeError(f"FRAME: {FACET_SYSTEMS_KEY} must be a mapping {{face_id: system_id}} (exceptions only); "
                        f"got {type(raw).__name__}")
    return {str(k): v for k, v in raw.items()}


def _require_registered_system(system_id, where):
    if system_id in _SYSTEMS:
        return system_id
    raise RegistryWiringError(
        f"FRAME: {where} names roof system {system_id!r}, which no package has registered (registered: "
        f"{list(registered())}). Fix: import that system's package module, or correct {where}.")


def system_for_facet(face_id, confirmed_selection):
    ""





    sel = confirmed_selection or {}
    if PROJECT_CONFIG_KEY in sel:
        return _project_system_for_facet(face_id, sel)
    sid = _facet_exceptions(sel).get(str(face_id))
    if sid not in (None, ""):
        return _require_registered_system(sid, f"{FACET_SYSTEMS_KEY}[{str(face_id)!r}]")
    pre = sel.get(PREDOMINANT_SYSTEM_KEY)
    if pre not in (None, ""):
        return _require_registered_system(pre, PREDOMINANT_SYSTEM_KEY)
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    if _facet_exceptions(sel):
        raise RegistryWiringError(
            f"FRAME: system_for_facet({str(face_id)!r}) — this claim declares {FACET_SYSTEMS_KEY} but no "
            f"{PREDOMINANT_SYSTEM_KEY}, so it says the roof carries more than one covering without saying which "
            f"covering {str(face_id)} is. Core will not assume the rest of a mixed roof. Fix: declare "
            f"{PREDOMINANT_SYSTEM_KEY} on the claim. (v106.4)")
    return sole_registered_system(f"system_for_facet({str(face_id)!r})")


def _refuse_two_material_authorities(sel):
    both = [k for k in (PREDOMINANT_SYSTEM_KEY, FACET_SYSTEMS_KEY) if k in sel]
    if both:
        raise RegistryWiringError(
            f"FRAME ARC-03a: this selection carries a {PROJECT_CONFIG_KEY} AND the legacy key(s) {both}. A schema_version "
            f"1 project has ONE material authority (its materials map); core will not merge or choose between two. "
            f"Fix: remove {both} from the selection.")


def _project_system_for_facet(face_id, sel):
    ""
    _refuse_two_material_authorities(sel)
    from project_config import resolve_facet_or_members   
    return resolve_facet_or_members(face_id, sel[PROJECT_CONFIG_KEY])[1]









LEGACY_CLAIM_PROFILE_KEYS = ("shake_measurements", "shake_profile")


def claim_geometry_profile(confirmed_selection):
    ""

    sel = confirmed_selection or {}
    raw = None
    for k in LEGACY_CLAIM_PROFILE_KEYS:
        raw = sel.get(k)
        if raw:
            break
    raw = raw or {}
    return system_for_profile(raw).resolve_profile(raw)


def _own_empty_profile(sid):
    ""

    prof = dict(get(sid).resolve_profile({}))
    if prof.get("system_id") != sid:
        raise RegistryWiringError(
            f"roof system {sid!r} resolved an empty declaration to a profile labelled {prof.get('system_id')!r}; "
            f"a package's resolve_profile must label its own profile")
    return prof


def geometry_profile_for_facet(face_id, confirmed_selection, claim_profile):
    ""















    sel = confirmed_selection or {}
    if PROJECT_CONFIG_KEY in sel:
        
        
        from project_config import resolve_facet_or_members   
        return dict(resolve_facet_or_members(face_id, sel[PROJECT_CONFIG_KEY])[2])
    sid = system_for_facet(face_id, sel)
    claim_sid = None
    if isinstance(claim_profile, Mapping):
        claim_sid = claim_profile.get("system_id")
    if claim_sid == sid:
        return claim_profile
    return _own_empty_profile(sid)


def geometry_profile_for_facets(face_ids, confirmed_selection, claim_profile, context="a geometry union across facets"):
    ""



    ids = [str(f) for f in face_ids]
    sid = system_for_facets(ids, confirmed_selection, context)
    sel = confirmed_selection or {}
    if PROJECT_CONFIG_KEY in sel:
        from project_config import resolve_facet_or_members, MEMBER_JOIN
        return dict(resolve_facet_or_members(MEMBER_JOIN.join(ids), sel[PROJECT_CONFIG_KEY])[2])
    if isinstance(claim_profile, Mapping) and claim_profile.get("system_id") == sid:
        return claim_profile
    return _own_empty_profile(sid)


def appurtenance_clearance_for_facet(face_id, confirmed_selection) -> float:
    ""









    
    return appurtenance_clearance_in(system_for_facet(face_id, confirmed_selection))


def appurtenance_clearance_for_facets(face_ids, confirmed_selection,
                                      context="an appurtenance carve on a merged slope") -> float:
    ""






    return appurtenance_clearance_in(system_for_facets(face_ids, confirmed_selection, context))


def system_for_facets(face_ids, confirmed_selection, context="a scope call spanning several facets"):
    ""






    ids = [str(f) for f in face_ids]
    if not ids:
        raise RegistryWiringError(f"FRAME: {context} — no facets were given, so there is no roof system to resolve.")
    per = [(f, system_for_facet(f, confirmed_selection)) for f in ids]
    distinct = list(dict.fromkeys(s for _f, s in per))
    if len(distinct) == 1:
        return distinct[0]
    raise RegistryWiringError(
        f"FRAME: {context} spans facets carrying DIFFERENT roof systems ("
        + ", ".join(f"{f}: {s}" for f, s in per)
        + "). That is a SYSTEM BOUNDARY: what it bills is each system's own termination, which core will not guess. "
          "(v105.3)")


def sole_registered_system(context="a scope call with no facet in hand"):
    ""


















    pk = registered()
    if not pk:
        raise RegistryWiringError(
            f"FRAME wiring: {context} — the claim declares no {PREDOMINANT_SYSTEM_KEY} and no roof-system package has "
            f"registered, so there is no answer. This is missing wiring, not a data problem. Fix: declare "
            f"{PREDOMINANT_SYSTEM_KEY} on the claim, and import the installed package's geometry module (every engine "
            f"module does).")
    if _UNLABELLED_CLAIMANT is not None:
        return _UNLABELLED_CLAIMANT
    if len(pk) > 1:
        raise RegistryWiringError(
            f"FRAME bridge 4: {context} — {len(pk)} roof-system packages are registered ({list(pk)}) and NONE claims "
            f"unlabelled profiles, so nothing has declared it owns a claim that declares no "
            f"{PREDOMINANT_SYSTEM_KEY}, and core will not pick one. Fix: declare {PREDOMINANT_SYSTEM_KEY} on the "
            f"claim (and {FACET_SYSTEMS_KEY} for any facet that differs), or have the predominant package declare "
            f"claims_unlabelled_profiles at registration. (v106.4)")
    return pk[0]


def validate_roof_system_selection(confirmed_selection, roof_face_ids):
    ""


    sel = confirmed_selection or {}
    if PROJECT_CONFIG_KEY in sel:
        _refuse_two_material_authorities(sel)
    if (PREDOMINANT_SYSTEM_KEY not in sel and FACET_SYSTEMS_KEY not in sel
            and EXCLUDED_FACETS_KEY not in sel):
        return None
    pre = sel.get(PREDOMINANT_SYSTEM_KEY)
    if pre not in (None, ""):
        if not isinstance(pre, str):
            raise TypeError(f"FRAME: {PREDOMINANT_SYSTEM_KEY} must be a system id string; got {type(pre).__name__}")
        _require_registered_system(pre, PREDOMINANT_SYSTEM_KEY)
    faces = {str(f) for f in roof_face_ids}
    for fid, sid in sorted(_facet_exceptions(sel).items()):
        if fid not in faces:
            raise ValueError(
                f"FRAME: {FACET_SYSTEMS_KEY} names {fid!r}, which is not a roof facet of this roof (its facets: "
                f"{sorted(faces, key=lambda v: (len(v), v))}). Fix: key {FACET_SYSTEMS_KEY} by this roof's face ids.")
        if not isinstance(sid, str) or not sid.strip():
            raise ValueError(f"FRAME: {FACET_SYSTEMS_KEY}[{fid!r}] must name a roof system; got {sid!r}")
        _require_registered_system(sid, f"{FACET_SYSTEMS_KEY}[{fid!r}]")
    
    
    for fid in sorted(excluded_facets(sel)):
        if fid not in faces:
            raise ValueError(
                f"FRAME: {EXCLUDED_FACETS_KEY} names {fid!r}, which is not a roof facet of this roof (its "
                f"facets: {sorted(faces, key=lambda v: (len(v), v))}). Fix: key {EXCLUDED_FACETS_KEY} by this "
                f"roof's face ids.")
    
    both = sorted(excluded_facets(sel) & set(_facet_exceptions(sel)))
    if both:
        raise ValueError(
            f"FRAME: {both} appear in BOTH {FACET_SYSTEMS_KEY} and {EXCLUDED_FACETS_KEY}. A facet is either "
            f"scoped as a declared system or not scoped at all — not both. Fix: remove each from one key.")
    return None


def roof_system_keys(selection):
    ""




    sel = selection or {}
    out = {}
    for key in (PREDOMINANT_SYSTEM_KEY, FACET_SYSTEMS_KEY, EXCLUDED_FACETS_KEY, PROJECT_CONFIG_KEY):
        if key in sel:
            v = sel[key]
            if key == PROJECT_CONFIG_KEY:
                import copy   
                out[key] = copy.deepcopy(v)
            elif isinstance(v, Mapping):
                out[key] = dict(v)
            elif isinstance(v, (list, tuple, set, frozenset)):
                out[key] = list(v)
            else:
                out[key] = v
    return out
