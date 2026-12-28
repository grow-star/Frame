
""
































from __future__ import annotations

import dataclasses   
import hashlib       
from typing import List, Mapping, Optional, Sequence

from roof_systems import course_top_ft, system_for_profile   
from roof_systems import claim_geometry_profile, geometry_profile_for_facet   
from roof_systems import unlabelled_profile_owner             
from roof_systems import declares_course_top_ft   
from roof_systems import declares_pitch_break_reinforcement, pitch_break_reinforcement_in   
from roof_systems import excluded_facets   
from roof_systems import system_boundary_tie_in_ft   
from scope_contract import (CAP_THRESHOLD,   
                            METAL_EXPOSED, METAL_MEMBRANE,   
                            METAL_NONE, METAL_UNKNOWN,       
                            TRANSITION_METAL_VALUES)   
from transition_enumerator import confirmed_transitions as _enumerator_confirmed_transitions
from transition_enumerator import transition_contact_readings, rise_above_edge
from transition_enumerator import enumerate_transition_candidates as _enumerator_candidates   








_ENUMERATOR_MEMO = []        


def _geometry_key(geom):
    try:
        if dataclasses.is_dataclass(geom) and not isinstance(geom, type):
            body = repr(tuple(getattr(geom, f.name) for f in dataclasses.fields(geom)))
            return ("content", hashlib.sha256(body.encode("utf-8")).hexdigest())
    except Exception:  
        pass
    return ("identity", id(geom))


def _memo_enumerator(which, geom, fn):
    key = _geometry_key(geom)
    for k, g, w, res in _ENUMERATOR_MEMO:
        if k == key and w == which and (key[0] == "content" or g is geom):
            return list(res)
    res = tuple(fn(geom))
    _ENUMERATOR_MEMO.append((key, geom, which, res))
    del _ENUMERATOR_MEMO[:-8]
    return list(res)


def confirmed_transitions(geom):
    ""
    return _memo_enumerator("confirmed", geom, _enumerator_confirmed_transitions)


def enumerate_transition_candidates(geom):
    ""
    return _memo_enumerator("candidates", geom, _enumerator_candidates)

UPPER_BAND_FT = 3.0        
                           
LOWER_BAND_COURSES = 1     

UPPER = "UPPER"
LOWER = "LOWER"





def _validated_row(data: Mapping[str, object]):
    ""
    damaged = data.get("damaged") is True                 
    legacy_exposed = data.get("exposed")
    raw = data.get("metal")
    if raw not in (None, ""):
        metal = raw if isinstance(raw, str) else None
        if metal not in TRANSITION_METAL_VALUES:          
            return None
        if legacy_exposed is True and metal != METAL_EXPOSED:
            return None                                   
        if legacy_exposed is False and metal == METAL_EXPOSED:
            return None
    elif legacy_exposed is True:
        metal = METAL_EXPOSED                             
    else:
        return None                                       
    if damaged and metal != METAL_EXPOSED:
        return None                                       
    return metal, damaged


def _row_asserts_something(data: Mapping[str, object]) -> bool:
    return data.get("metal") not in (None, "") or data.get("exposed") is True or data.get("damaged") is True


def _transition_facts(confirmed_selection: Mapping[str, object]) -> dict:
    ""






    seen: dict = {}
    bad: set = set()
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        edge_id = data.get("edge_id")
        if not edge_id:
            continue
        eid = str(edge_id)
        fact = _validated_row(data)
        if fact is None:
            if _row_asserts_something(data):
                bad.add(eid)
            continue
        if eid in seen and seen[eid] != fact:
            bad.add(eid)
            continue
        seen[eid] = fact
    return {k: v for k, v in seen.items() if k not in bad}


def transition_metal_facts(confirmed_selection: Mapping[str, object]) -> dict:
    ""

    return {eid: fact[0] for eid, fact in _transition_facts(confirmed_selection).items()}


def selected_transition_repairs(confirmed_selection: Mapping[str, object]) -> tuple:
    ""












    return tuple(eid for eid, (metal, damaged) in _transition_facts(confirmed_selection).items()
                 if metal == METAL_EXPOSED and damaged)


def selected_transitions(geom, confirmed_selection) -> list:
    ""

    wanted = set(selected_transition_repairs(confirmed_selection))
    if not wanted:
        return []
    return [t for t in confirmed_transitions(geom) if t.edge_id in wanted]







def transition_contact_lf(geom, transition, selected_valley_ids, confirmed_selection=None) -> float:
    ""









    _pff = None
    if confirmed_selection is not None:
        _claim = claim_geometry_profile(confirmed_selection)
        _owner = unlabelled_profile_owner()

        def _pff(fid):
            
            
            
            
            
            
            
            _prof = geometry_profile_for_facet(fid, confirmed_selection, _claim)
            if _prof.get("system_id") == _owner:
                return None
            return _prof
    readings = transition_contact_readings(
        geom, transition, selected_valley_ids=[str(v) for v in (selected_valley_ids or ())], profile_for_face=_pff)
    return max([float(r["contact_LF"]) for r in readings] or [0.0])


def path_a_transitions(geom, confirmed_selection) -> list:
    ""







    valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
    if not valley_ids:
        return []
    fired = []
    for t in confirmed_transitions(geom):
        if t.edge_total_LF <= 0:
            continue
        if transition_contact_lf(geom, t, valley_ids, confirmed_selection) >= CAP_THRESHOLD * float(t.edge_total_LF):
            fired.append(t)
    return fired






def replaced_face_ids(confirmed_selection: Mapping[str, object]) -> frozenset:
    ""

    out = set()
    for it in (confirmed_selection.get("replaced_facets", ()) or ()):
        out.add(str(it["face_id"]) if isinstance(it, Mapping) else str(it))
    return frozenset(out)


def path_r_transitions(geom, confirmed_selection) -> list:
    ""






    replaced = replaced_face_ids(confirmed_selection)
    if not replaced:
        return []
    return [t for t in confirmed_transitions(geom)
            if str(t.face_a_id) in replaced or str(t.face_b_id) in replaced]


def active_transitions(geom, confirmed_selection) -> list:
    ""








    by_id = {}
    for t in path_a_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    for t in selected_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    for t in path_r_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    return [by_id[k] for k in sorted(by_id)]


def transition_paths(geom, confirmed_selection) -> dict:
    ""

    a = {t.edge_id for t in path_a_transitions(geom, confirmed_selection)}
    b = {t.edge_id for t in selected_transitions(geom, confirmed_selection)}
    r = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}
    return {eid: frozenset(p for p, s in (("A", a), ("B", b), ("R", r)) if eid in s)
            for eid in sorted(a | b | r)}


def trigger_token(paths) -> str:
    ""


    ps = set(paths or ())
    if "B" in ps and ps & {"A", "R"}:
        return "BOTH"
    if "A" in ps:
        return "PATH_A"
    if "R" in ps:
        return "PATH_R"
    return "PATH_B" if "B" in ps else ""


def transition_trigger(geom, confirmed_selection, edge_id) -> str:
    ""
    return trigger_token(transition_paths(geom, confirmed_selection).get(str(edge_id), ()))





























TRANSITION_HOLD_UNSUPPORTED = "PACKAGE_REFUSED"    
TRANSITION_HOLD_BOUNDARY = "SYSTEM_BOUNDARY"       


def _facet_system(face_id, confirmed_selection):
    ""


    return geometry_profile_for_facet(str(face_id), confirmed_selection,
                                      claim_geometry_profile(confirmed_selection)).get("system_id")

















S1_RELEASE_METAL = (None, METAL_NONE, METAL_MEMBRANE)


def _recorded_but_unreadable(confirmed_selection, edge_id) -> bool:
    ""

    if str(edge_id) in _transition_facts(confirmed_selection):
        return False
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        if str(data.get("edge_id") or "") == str(edge_id) and _row_asserts_something(data):
            return True
    return False


def _non_coursed_hold_reason(confirmed_selection, transition, fa, fb, system_id, geom=None):
    ""




    eid = str(transition.edge_id)
    lf = f"{float(transition.edge_total_LF):g} LF"
    if not declares_pitch_break_reinforcement(system_id):
        return (f"Pitch transition {eid} ({lf}) joins {fa} and {fb}, both "
                f"{system_id!r}, a covering with no course geometry. The Owner-approved treatment for this edge (an 18 in "
                f"base-sheet reinforcement strip centred on the break, normal courses continuing over it — MB-01 Q3) "
                f"is not implemented yet (MB-01b), and a wood-shake course band is never borrowed. Nothing was "
                f"billed for this edge; any damaged-metal answer on it is held with it. Export is held until the "
                f"edge is supported or the work touching it is removed.")
    width = f"{float(pitch_break_reinforcement_in(system_id)):g} in"
    
    
    
    lead = (f"Pitch transition {eid} ({lf}) joins {fa} and {fb}, both {system_id!r}, a covering with no course geometry. "
            f"Its Owner-approved treatment (one {width} additional base-sheet reinforcement strip centred on the break, "
            f"installed on the base sheet and under the cap sheet — MB-01 Q3, OD-R3-1L) is computed when BOTH facets are "
            f"replaced (MB-01b S1) or, for a one-sided concave break, with the Owner-ruled retained-side splice (MB-01b "
            f"R3a-OS), and only when no transition metal is recorded at the edge. ")
    tail = (" A wood-shake course band is never borrowed. Nothing was billed for this edge; any damaged-metal answer on "
            "it is held with it. Export is held until the condition is resolved or the work touching the edge is removed.")
    replaced = replaced_face_ids(confirmed_selection)
    retained = [f for f in (fa, fb) if f not in replaced]
    if len(retained) == 2 or (retained and geom is None):
        names = " and ".join(retained)
        return (lead + f"Here {names} {'is' if len(retained) == 1 else 'are'} not replaced: how far new membrane runs onto "
                f"a retained or excluded facet has not been ruled (MB-01b D-2).{tail}")
    if _recorded_but_unreadable(confirmed_selection, eid):
        return (lead + "Here the transition-metal answer recorded for this edge could not be read (it is incomplete or "
                "contradicts another answer for the same edge), and an unreadable answer is never treated as no metal."
                + tail)
    fact = _transition_facts(confirmed_selection).get(eid)
    metal, damaged = fact if fact else (None, False)
    if metal in S1_RELEASE_METAL:
        return None
    if metal == METAL_UNKNOWN:
        return (lead + "Here the transition-metal answer recorded for this edge is \u201cNot sure\u201d (UNKNOWN). "
                "Recorded uncertainty is not evidence that no metal treatment is needed, so the edge is held until the "
                "answer is confirmed as None or Membrane." + tail)
    return (lead + f"Here transition metal is recorded at this edge ({metal}{', damaged' if damaged else ''}); the approved "
            f"treatment has no transition metal, so the answer is held rather than ignored. Answer None or Membrane, or "
            f"remove the answer." + tail)


def transition_hold(confirmed_selection, transition, geom=None):
    ""




    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    sa = _facet_system(fa, confirmed_selection)
    sb = _facet_system(fb, confirmed_selection)
    eid = str(transition.edge_id)
    if sa == sb and declares_course_top_ft(sa):
        return None
    if sa == sb:
        reason = _non_coursed_hold_reason(confirmed_selection, transition, fa, fb, sa, geom)
        if reason is None:
            if geom is not None and _one_sided(confirmed_selection, fa, fb):
                return one_sided_splice_hold(geom, confirmed_selection, transition, sa)   
            return None                                   
        return {"edge_id": eid, "face_a_id": fa, "system_a": str(sa), "face_b_id": fb, "system_b": str(sb),
                "kind": TRANSITION_HOLD_UNSUPPORTED, "reason": reason}
    kind = TRANSITION_HOLD_BOUNDARY
    reason = (f"Pitch transition {eid} ({float(transition.edge_total_LF):g} LF) joins {fa} ({sa}) and {fb} "
              f"({sb}): one physical SYSTEM BOUNDARY that is not a valley. Its Owner-approved tie-in (MB-01 Q3) is "
              f"not implemented yet (MB-01b), so nothing was billed for this edge on either side; every other "
              f"item of the claim is computed as usual. Export is held until the edge is supported or the work "
              f"touching it is removed.")
    return {"edge_id": eid, "face_a_id": fa, "system_a": str(sa), "face_b_id": fb, "system_b": str(sb),
            "kind": kind, "reason": reason}


def held_transitions(geom, confirmed_selection) -> dict:
    ""







    out = {}
    convex = convex_transition_holds(geom, confirmed_selection)
    mixed = mixed_transition_states(geom, confirmed_selection)   
    for t in _ordinary_active(geom, confirmed_selection):    
        eid = str(t.edge_id)
        if eid in convex:
            out[eid] = convex[eid]
            continue
        ms = mixed.get(eid)
        if ms is not None and ms.get("eligible"):
            if ms.get("hold"):                                   
                out[eid] = mixed_hold_record(ms)
            continue                                             
        rec = transition_hold(confirmed_selection, t, geom)      
        if rec is not None:
            out[eid] = rec
    for eid, rec in convex.items():
        out.setdefault(eid, rec)
    return out


























CONVEX_TRANSITION_HOLD = "CONVEX_TRANSITION_UNRULED"
CONVEX_FLAT = "FLAT_TO_FALLING_STEEP"
CONVEX_PITCHED = "PITCHED_CONVEX"
_FLAT_FALL_TOL = 1e-9          


def _fall_flat(f) -> bool:
    return (float(f[0]) ** 2 + float(f[1]) ** 2) ** 0.5 < _FLAT_FALL_TOL


def convex_geometry(geom, candidate):
    ""


    if not candidate.two_condition:
        return None
    flat_a, flat_b = _fall_flat(candidate.fA), _fall_flat(candidate.fB)
    if flat_a and flat_b:
        return None
    if flat_a or flat_b:
        
        return None if candidate.true_transition else CONVEX_FLAT
    if not candidate.true_transition:
        return None                                     
    ra = rise_above_edge(geom, candidate.edge_id, candidate.face_a_id)
    rb = rise_above_edge(geom, candidate.edge_id, candidate.face_b_id)
    if ra == rb:
        return None                                     
    upper, lower = (candidate.pA, candidate.pB) if ra > rb else (candidate.pB, candidate.pA)
    return CONVEX_PITCHED if float(upper) < float(lower) else None


def _convex_paths(geom, confirmed_selection, candidate) -> frozenset:
    ""

    eid = str(candidate.edge_id)
    out = set()
    replaced = replaced_face_ids(confirmed_selection)
    if str(candidate.face_a_id) in replaced or str(candidate.face_b_id) in replaced:
        out.add("R")
    if eid in set(selected_transition_repairs(confirmed_selection)):
        out.add("B")
    valley_ids = [str(v) for v in (confirmed_selection.get("selected_valley_ids", ()) or ())]
    if valley_ids and float(candidate.edge_total_LF) > 0 and \
            transition_contact_lf(geom, candidate, valley_ids, confirmed_selection) >= CAP_THRESHOLD * float(candidate.edge_total_LF):
        out.add("A")
    return frozenset(out)


def _pitch_words(p) -> str:
    return f"{float(p):g}/12"


def convex_transition_holds(geom, confirmed_selection) -> dict:
    ""


    out = {}
    if not (replaced_face_ids(confirmed_selection) or selected_transition_repairs(confirmed_selection)
            or (confirmed_selection.get("selected_valley_ids", ()) or ())):
        return out                                      
    try:                                                
        systems = {_facet_system(str(f), confirmed_selection) for f in geom.faces}
    except Exception:  
        systems = None
    if systems is not None and len(systems) == 1 and declares_course_top_ft(next(iter(systems))):
        return out
    overlap = None          
    for c in enumerate_transition_candidates(geom):
        fa, fb = str(c.face_a_id), str(c.face_b_id)
        sa = _facet_system(fa, confirmed_selection)
        sb = _facet_system(fb, confirmed_selection)
        if sa == sb and declares_course_top_ft(sa):
            continue                                    
        cls = convex_geometry(geom, c)
        if cls is None:
            continue
        paths = _convex_paths(geom, confirmed_selection, c)
        if not paths:
            continue                                    
        eid = str(c.edge_id)
        
        
        
        if overlap is None:
            overlap = convex_overlap_states(geom, confirmed_selection)
        ov = overlap.get(eid)
        if ov is not None:
            if ov["status"] != CONVEX_OVERLAP_OK:
                out[eid] = {"edge_id": eid, "face_a_id": fa, "system_a": str(sa), "face_b_id": fb, "system_b": str(sb),
                            "kind": TRANSITION_HOLD_UNSUPPORTED, "reason": convex_overlap_hold_reason(ov),
                            "hold": ov["status"], "geometry": cls, "paths": sorted(paths),
                            "edge_total_LF": float(c.edge_total_LF)}
            continue
        lf = f"{float(c.edge_total_LF):g} LF"
        if cls == CONVEX_FLAT:
            flat, steep, ps = ((fa, fb, c.pB) if _fall_flat(c.fA) else (fb, fa, c.pA))
            shape = (f"{flat} is flat and {steep} ({_pitch_words(ps)}) falls away from the shared edge — a CONVEX break, "
                     f"not the concave flat-to-rising transition")
        else:
            ra = rise_above_edge(geom, eid, fa)
            rb = rise_above_edge(geom, eid, fb)
            (up, pu), (lo, pl) = (((fa, c.pA), (fb, c.pB)) if ra > rb else ((fb, c.pB), (fa, c.pA)))
            shape = (f"{up} ({_pitch_words(pu)}) breaks over onto the steeper {lo} ({_pitch_words(pl)}) below it — a "
                     f"CONVEX pitch change, not the concave break that receives the pitch-break reinforcement strip")
        if sa == sb:
            kind = TRANSITION_HOLD_UNSUPPORTED
            why = (f"both {sa!r}, a covering with no course geometry. The Owner-ruled convex treatment (the base and cap "
                   f"overlapping over the break from both sides — the overlaps are the reinforcement, with no separate "
                   f"centred strip; MB-01 OD-R3-2) is not implemented yet (MB-01b R3b), and a one-sided convex break is not "
                   f"ruled")
        else:
            kind = TRANSITION_HOLD_BOUNDARY
            why = (f"{fa} ({sa}) and {fb} ({sb}): two roof systems. A mixed convex boundary has no ruled construction (the "
                   f"Owner-approved mixed tie-in describes membrane below an up-slope coursed roof, not this layout)")
        reason = (f"Convex pitch transition {eid} ({lf}): {shape}; it joins {fa} and {fb}, {why}. It is held by name "
                  f"({CONVEX_TRANSITION_HOLD}): nothing was billed for this edge on either side and no reinforcement strip "
                  f"or course band is added; each facet's own computed work is unchanged. Export is held until the edge is "
                  f"supported or the work touching it is removed.")
        out[eid] = {"edge_id": eid, "face_a_id": fa, "system_a": str(sa), "face_b_id": fb, "system_b": str(sb),
                    "kind": kind, "reason": reason, "hold": CONVEX_TRANSITION_HOLD, "geometry": cls,
                    "paths": sorted(paths), "edge_total_LF": float(c.edge_total_LF)}
    return out



























REINFORCEMENT_WIDTH_KEYS = ("reinforcement_width_in", "reinforcement_width_confirmed", "reinforcement_host",
                            "reinforcement_system",
                            
                            
                            
                            "reinforcement_mode")
REINFORCEMENT_WIDTH_MIN_IN = 12.0     
REINFORCEMENT_WIDTH_MAX_IN = 18.0     
WIDTH_OK = "OK"
WIDTH_UNCONFIRMED = "TRANSITION_WIDTH_UNCONFIRMED"
WIDTH_INVALID = "TRANSITION_WIDTH_INVALID"
WIDTH_CONFLICT = "TRANSITION_WIDTH_CONFLICT"
WIDTH_STALE = "TRANSITION_WIDTH_STALE"


def _is_width_row(data) -> bool:
    return any(k in data for k in REINFORCEMENT_WIDTH_KEYS)


def _width_rows(confirmed_selection) -> dict:
    ""
    out: dict = {}
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        eid = data.get("edge_id")
        if not eid or not _is_width_row(data):
            continue
        out.setdefault(str(eid), []).append({k: data.get(k) for k in REINFORCEMENT_WIDTH_KEYS if k in data})
    return out


def _finite_number(v) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and v == v and v not in (float("inf"), float("-inf"))


def _width_row_problem(row):
    ""
    w = row.get("reinforcement_width_in")
    if not _finite_number(w):
        return f"the width {w!r} is not a number"
    if not (REINFORCEMENT_WIDTH_MIN_IN <= float(w) <= REINFORCEMENT_WIDTH_MAX_IN):
        return (f"the width {float(w):g} in is outside the editable {REINFORCEMENT_WIDTH_MIN_IN:g}–"
                f"{REINFORCEMENT_WIDTH_MAX_IN:g} in range (it is never rounded or clamped)")
    if "reinforcement_width_confirmed" in row and type(row.get("reinforcement_width_confirmed")) is not bool:
        return f"the confirmation {row.get('reinforcement_width_confirmed')!r} is not yes / no"
    for k in ("reinforcement_host", "reinforcement_system"):
        if not isinstance(row.get(k), str) or not row.get(k):
            return f"the answer does not record which facets / covering it was given for ({k})"
    if "reinforcement_mode" in row and row.get("reinforcement_mode") not in (SPLICE_LOWER, SPLICE_UPPER):
        
        
        return f"the release mode {row.get('reinforcement_mode')!r} is not LOWER_ONLY / UPPER_ONLY"
    return None


def _host_key(fa, fb) -> str:
    return f"{fa}+{fb}"


def non_coursed_transitions(geom, confirmed_selection) -> list:
    ""


    out = []
    for t in confirmed_transitions(geom):
        sa = _facet_system(t.face_a_id, confirmed_selection)
        sb = _facet_system(t.face_b_id, confirmed_selection)
        if sa == sb and declares_course_top_ft(sa):
            continue
        out.append((t, str(sa), str(sb)))
    return out


def released_reinforcement_transitions(geom, confirmed_selection, held=None) -> list:
    ""


    held = held_transitions(geom, confirmed_selection) if held is None else held
    out = []
    for t in _ordinary_active(geom, confirmed_selection):    
        if str(t.edge_id) in held:
            continue
        sa = _facet_system(t.face_a_id, confirmed_selection)
        if sa != _facet_system(t.face_b_id, confirmed_selection) or declares_course_top_ft(sa):
            continue
        if declares_pitch_break_reinforcement(sa):
            out.append(t)
    return out


def reinforcement_width_states(geom, confirmed_selection, held=None, released=None) -> dict:
    ""




    held = held_transitions(geom, confirmed_selection) if held is None else held
    rows = _width_rows(confirmed_selection)
    out: dict = {}
    if released is None:
        released = released_reinforcement_transitions(geom, confirmed_selection, held)
    for t in released:
        eid = str(t.edge_id)
        fa, fb = str(t.face_a_id), str(t.face_b_id)
        sid = _facet_system(fa, confirmed_selection)
        default = float(pitch_break_reinforcement_in(sid))
        lf = float(t.edge_total_LF)
        mode = release_mode(geom, confirmed_selection, t)        
        st = {"edge_id": eid, "eligible": True, "status": WIDTH_OK, "width_in": None, "default_in": default,
              "source": "DEFAULT", "host": _host_key(fa, fb), "system": str(sid), "edge_total_LF": lf, "reason": "",
              "answer": None, "mode": mode}
        mine = rows.get(eid, [])
        if mine:
            st["answer"] = dict(mine[0])
            distinct = {repr(sorted(r.items())) for r in mine}
            problems = [p for p in (_width_row_problem(r) for r in mine) if p]
            if problems:
                st["status"] = WIDTH_INVALID
                st["reason"] = (f"Pitch-break reinforcement {eid} ({lf:g} LF, {fa}+{fb}): {problems[0]}. Correct the width "
                                f"(12–18 in) or remove the answer on page 2; nothing is billed for this strip until then.")
            elif len(distinct) > 1:
                st["status"] = WIDTH_CONFLICT
                st["reason"] = (f"Pitch-break reinforcement {eid} ({lf:g} LF, {fa}+{fb}) carries {len(mine)} different width "
                                f"answers; one physical strip takes one width. Keep one on page 2; nothing is billed for "
                                f"this strip until then.")
            else:
                r = mine[0]
                w = float(r["reinforcement_width_in"])
                if r.get("reinforcement_mode", SPLICE_BOTH) != mode:      
                    given = {SPLICE_BOTH: "both facets replaced", SPLICE_LOWER: "the lower facet replaced alone",
                             SPLICE_UPPER: "the upper facet replaced alone"}
                    st["status"] = WIDTH_STALE
                    st["reason"] = (f"Pitch-break reinforcement {eid} ({lf:g} LF): the {w:g} in width was given with "
                                    f"{given.get(r.get('reinforcement_mode', SPLICE_BOTH))}, but now {given.get(mode)}. "
                                    f"Reconfirm the width on page 2 (or remove it); nothing is billed for this strip until "
                                    f"then.")
                elif r["reinforcement_host"] != st["host"] or r["reinforcement_system"] != st["system"]:
                    st["status"] = WIDTH_STALE
                    st["reason"] = (f"Pitch-break reinforcement {eid} ({lf:g} LF): the {w:g} in width was given for "
                                    f"{r['reinforcement_host']} ({r['reinforcement_system']}), but the break now joins "
                                    f"{st['host']} ({st['system']}). Reconfirm the width on page 2 (or remove it); nothing "
                                    f"is billed for this strip until then.")
                elif w != default and r.get("reinforcement_width_confirmed") is not True:
                    st["status"] = WIDTH_UNCONFIRMED
                    st["reason"] = (f"Pitch-break reinforcement {eid} ({lf:g} LF, {fa}+{fb}): the width was changed to "
                                    f"{w:g} in but not confirmed. Confirm it on page 2, or return it to the {default:g} in "
                                    f"default; nothing is billed for this strip until then.")
                else:
                    st["width_in"] = w
                    st["source"] = "CONFIRMED" if r.get("reinforcement_width_confirmed") is True else "DEFAULT"
        out[eid] = st
    
    for eid in sorted(set(rows) - set(out)):
        r = rows[eid][0]
        if eid in held:
            h = held[eid]
            why = (f"the break is held ({h.get('hold') or h['kind']}): {h['face_a_id']} ({h['system_a']}) / "
                   f"{h['face_b_id']} ({h['system_b']})")
        else:
            why = "the edge is not a released pitch-break reinforcement (a facet is no longer replaced, or the edge is " \
                  "not a concave break between two replaced facets of one membrane covering)"
        out[eid] = {"edge_id": eid, "eligible": False, "status": WIDTH_STALE, "width_in": None, "default_in": None,
                    "source": None, "host": r.get("reinforcement_host"), "system": r.get("reinforcement_system"),
                    "edge_total_LF": None, "answer": dict(r),
                    "reason": (f"Pitch-break reinforcement width answer on {eid}: it no longer applies — {why}. It is "
                               f"never applied to another edge or condition; remove it on page 2.")}
    return out
































SPLICE_LOWER = "LOWER_ONLY"
SPLICE_UPPER = "UPPER_ONLY"
SPLICE_BOTH = "BOTH"
SPLICE_MODES = (SPLICE_BOTH, SPLICE_LOWER, SPLICE_UPPER)
SPLICE_CUTBACK_IN = 12.0          
SPLICE_CAP_LAP_IN = 6.0           
SPLICE_LEVEL_TOL_FT = 0.05        
SPLICE_END_TYPES = ("RAKE",)      
SPLICE_KEYS = ("splice_binding", "splice_retained_suitable", "splice_rake_metal")
SPLICE_RAKE_METAL_REPLACE = "CUT_AND_REPLACE"
SPLICE_RAKE_METAL_VALUES = (SPLICE_RAKE_METAL_REPLACE, "NOT_PRESENT", "UNKNOWN")
SPLICE_OK = "OK"
SPLICE_UNANSWERED = "TRANSITION_SPLICE_UNANSWERED"
SPLICE_INVALID = "TRANSITION_SPLICE_INVALID"
SPLICE_CONFLICT = "TRANSITION_SPLICE_CONFLICT"
SPLICE_STALE = "TRANSITION_SPLICE_STALE"
SPLICE_HOLD_EXCLUDED = "TRANSITION_SPLICE_EXCLUDED"
SPLICE_HOLD_GEOMETRY = "TRANSITION_SPLICE_GEOMETRY"
SPLICE_HOLD_END = "TRANSITION_SPLICE_END_CONDITION"
SPLICE_HOLD_ROOM = "TRANSITION_SPLICE_NO_ROOM"
SPLICE_HOLD_UNSUITABLE = "TRANSITION_SPLICE_RETAINED_UNSUITABLE"
SPLICE_HOLD_METAL = "TRANSITION_SPLICE_RAKE_METAL"
SPLICE_HOLD_STEEP = "TRANSITION_SPLICE_STEEP"        
SPLICE_STEEP_PITCH = 7.0                             
_SPLICE_TOL = 1e-6


def _one_sided(confirmed_selection, fa, fb) -> bool:
    replaced = replaced_face_ids(confirmed_selection)
    return (str(fa) in replaced) != (str(fb) in replaced)


def _pt2(frame, p3):
    v = frame(p3)
    return (float(v[0]), float(v[1]))


def _clip_half(poly, f):
    ""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = f(p), f(q)
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _poly_area(poly) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2.0


def splice_slab_clip(poly, slab, depth_ft):
    ""

    ox, oy = slab["origin"]
    nx, ny = slab["normal"]
    d = lambda p: (p[0] - ox) * nx + (p[1] - oy) * ny
    return _clip_half(_clip_half(list(poly), d), lambda p: float(depth_ft) - d(p))


def _splice_run(geom, transition):
    ""

    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    same = [t for t in confirmed_transitions(geom) if {str(t.face_a_id), str(t.face_b_id)} == {fa, fb}]
    by_id = {str(t.edge_id): t for t in same}
    if str(transition.edge_id) not in by_id:
        by_id[str(transition.edge_id)] = transition

    def ends(eid):
        p = geom.lines[eid].path
        return p[0], p[-1]

    def direction(eid):
        a, b = ends(eid)
        pa, pb = geom.points[a], geom.points[b]
        v = [float(pb[i]) - float(pa[i]) for i in range(3)]
        n = sum(c * c for c in v) ** 0.5
        return [c / n for c in v] if n > 0 else [0.0, 0.0, 0.0]

    def collinear(e1, e2):
        d1, d2 = direction(e1), direction(e2)
        cross = (d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0])
        return sum(c * c for c in cross) ** 0.5 < 1e-6

    run = [str(transition.edge_id)]
    grew = True
    while grew:
        grew = False
        pts = {}
        for e in run:
            for p in ends(e):
                pts[p] = pts.get(p, 0) + 1
        free = {p for p, k in pts.items() if k == 1}
        for eid in by_id:
            if eid in run:
                continue
            a, b = ends(eid)
            if (a in free or b in free) and collinear(eid, run[0]):
                run.append(eid)
                grew = True
    order = [str(t.edge_id) for t in confirmed_transitions(geom)]
    run.sort(key=lambda e: order.index(e) if e in order else len(order))
    pts = {}
    for e in run:
        for p in ends(e):
            pts[p] = pts.get(p, 0) + 1
    free = sorted((p for p, k in pts.items() if k == 1), key=str)
    return run, tuple(free)


def _splice_binding(geom, run, fa, fb, system_id, mode, retained, ends):
    pts = sorted({p for e in run for p in geom.lines[e].path} | {p for f in (fa, fb)
                                                                  for p in geom.ordered_face_point_ids(f)}, key=str)
    body = ";".join(f"{p}:{','.join(f'{float(c):.4f}' for c in geom.points[p])}" for p in pts)
    sig = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
    end_words = ",".join(f"{l}:{t}" for _p, l, t, _m in ends)
    return (f"{run[0]}|run={'+'.join(run)}|{fa}+{fb}|{system_id}|{mode}|retained={retained}|ends={end_words}|geom={sig}")


def one_sided_splice_geometry(geom, confirmed_selection, transition, system_id=None):
    ""



    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    replaced = replaced_face_ids(confirmed_selection)
    rep = fa if fa in replaced else fb
    ret = fb if rep == fa else fa
    sid = system_id if system_id is not None else _facet_system(fa, confirmed_selection)
    out = {"edge_id": str(transition.edge_id), "lead": None, "run": [str(transition.edge_id)], "mode": None,
           "retained": ret, "replaced": rep, "LF": float(transition.edge_total_LF), "ends": [], "slab": None,
           "cut_polygon": None, "cap_polygon": None, "cut_SF": None, "cap_SF": None, "metal_LF": None,
           "binding": None, "hold": None, "problem": "", "system": str(sid)}
    try:
        run, ends = _splice_run(geom, transition)
        out["run"], out["lead"] = run, run[0]
        _lf = {str(t.edge_id): float(t.edge_total_LF) for t in confirmed_transitions(geom)}
        out["LF"] = sum(_lf.get(e, float(transition.edge_total_LF)) for e in run)
        upper = upper_face_id(geom, transition)
    except Exception as exc:  
        out["hold"], out["problem"] = SPLICE_HOLD_GEOMETRY, f"its geometry could not be resolved ({exc})"
        return out
    out["mode"] = SPLICE_LOWER if ret == upper else SPLICE_UPPER
    if str(ret) in set(excluded_facets(confirmed_selection)):
        out["hold"], out["problem"] = (SPLICE_HOLD_EXCLUDED, f"the retained facet {ret} is excluded from this claim, so no "
                                       f"splice work can be put on it")
        return out
    if len(ends) != 2:
        out["hold"], out["problem"] = SPLICE_HOLD_GEOMETRY, "the break does not form one continuous run with two ends"
        return out
    za, zb = float(geom.points[ends[0]][2]), float(geom.points[ends[1]][2])
    if abs(za - zb) > SPLICE_LEVEL_TOL_FT:
        out["hold"], out["problem"] = (SPLICE_HOLD_GEOMETRY, f"the break is not level (its ends differ by "
                                       f"{abs(za - zb) * 12.0:.2f} in of elevation); the band is defined only for a level break")
        return out
    steep = []                                       
    for f in (ret, rep):
        try:
            pf = float(getattr(geom.faces.get(f), "pitch", None))
        except (TypeError, ValueError):
            continue
        if pf >= SPLICE_STEEP_PITCH:
            steep.append(f"{f} is {pf:g}/12")
    if steep:
        out["hold"], out["problem"] = (SPLICE_HOLD_STEEP, "; ".join(steep) + " — the R2 development restriction (7/12 and "
                                       "steeper) stays for this work")
        return out
    frame = geom.face_frame(ret)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(ret).facet]
    a2, b2 = _pt2(frame, geom.points[ends[0]]), _pt2(frame, geom.points[ends[1]])
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _SPLICE_TOL or len(poly) < 3:
        out["hold"], out["problem"] = SPLICE_HOLD_GEOMETRY, "the break or the retained facet is degenerate"
        return out
    nx, ny = -uy / ul, ux / ul
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    if (cx - a2[0]) * nx + (cy - a2[1]) * ny < 0:
        nx, ny = -nx, -ny                                  
    slab = {"origin": a2, "normal": (nx, ny)}
    out["slab"] = slab
    depth = lambda p: (p[0] - a2[0]) * nx + (p[1] - a2[1]) * ny
    cut_ft = SPLICE_CUTBACK_IN / 12.0
    cap_ft = (SPLICE_CUTBACK_IN + SPLICE_CAP_LAP_IN) / 12.0
    run_pts = {p for e in run for p in geom.lines[e].path}
    reached, end_line = [], {}
    face_lines = list(geom.faces[ret].line_ids)
    for lid in face_lines:
        if lid in run:
            continue
        path = geom.lines[lid].path
        p0, p1 = path[0], path[-1]
        d0, d1 = depth(_pt2(frame, geom.points[p0])), depth(_pt2(frame, geom.points[p1]))
        lo, hi = min(d0, d1), max(d0, d1)
        on_line = abs(d0) < _SPLICE_TOL and abs(d1) < _SPLICE_TOL
        if hi > _SPLICE_TOL and lo < cap_ft - _SPLICE_TOL and not on_line:
            reached.append(lid)
        for e in ends:
            if e in (p0, p1):
                end_line[e] = lid                          
    ends_out = []
    for e in ends:
        lid = end_line.get(e)
        ends_out.append([e, lid, (geom.lines[lid].type if lid else None), None])
    out["ends"] = ends_out
    bad_type = [(lid, t) for _e, lid, t, _m in ends_out if t not in SPLICE_END_TYPES]
    if bad_type:
        words = ", ".join(f"{lid or '(none)'} ({(t or 'none').lower()})" for lid, t in bad_type)
        out["hold"], out["problem"] = (SPLICE_HOLD_END, f"at an end of the run the retained facet {ret} meets {words}: only a "
                                       f"rake end is ruled (drip edge cut at the cutback); an eave, valley, hip, ridge, wall, "
                                       f"parapet or another pitch break at the end is not")
        return out
    metal = 0.0
    for row in ends_out:
        e, lid = row[0], row[1]
        path = geom.lines[lid].path
        other = path[-1] if path[0] == e else path[0]
        pe, po = _pt2(frame, geom.points[e]), _pt2(frame, geom.points[other])
        dfar = depth(po)
        if dfar < cap_ft - _SPLICE_TOL:
            out["hold"], out["problem"] = (SPLICE_HOLD_ROOM, f"the retained facet {ret} is not deep enough: its rake {lid} "
                                           f"ends {max(dfar, 0.0) * 12.0:.2f} in from the break, short of the 18 in the new "
                                           f"cap needs")
            return out
        seg = (((po[0] - pe[0]) ** 2 + (po[1] - pe[1]) ** 2) ** 0.5) * (cut_ft / dfar)
        row[3] = seg
        metal += seg
    extra = [lid for lid in reached if lid not in {r[1] for r in ends_out}]
    if extra:
        words = ", ".join(f"{lid} ({str(geom.lines[lid].type).lower()})" for lid in extra)
        out["hold"], out["problem"] = (SPLICE_HOLD_END, f"within 18 in of the break the retained facet {ret} also meets "
                                       f"{words}; the cutback would run into it, which is not ruled")
        return out
    cut_poly = splice_slab_clip(poly, slab, cut_ft)
    cap_poly = splice_slab_clip(poly, slab, cap_ft)
    out.update(cut_polygon=cut_poly, cap_polygon=cap_poly, cut_SF=_poly_area(cut_poly), cap_SF=_poly_area(cap_poly),
               metal_LF=metal)
    out["binding"] = _splice_binding(geom, run, fa, fb, sid, out["mode"], ret, ends_out)
    return out


def _splice_rows(confirmed_selection) -> dict:
    ""
    out: dict = {}
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        eid = data.get("edge_id")
        if not eid or not any(k in data for k in SPLICE_KEYS):
            continue
        out.setdefault(str(eid), []).append({k: data.get(k) for k in SPLICE_KEYS if k in data})
    return out


def _splice_row_problem(row):
    b = row.get("splice_binding")
    if not isinstance(b, str) or not b:
        return "the answer does not record which break, facets, covering and run it was given for (splice_binding)"
    if "splice_retained_suitable" in row and type(row.get("splice_retained_suitable")) is not bool:
        return f"the retained-membrane answer {row.get('splice_retained_suitable')!r} is not yes / no"
    if "splice_rake_metal" in row and row.get("splice_rake_metal") not in SPLICE_RAKE_METAL_VALUES:
        return f"the rake drip-edge answer {row.get('splice_rake_metal')!r} is not one of {list(SPLICE_RAKE_METAL_VALUES)}"
    return None


def _splice_answer(geom_rec, rows_for_lead):
    ""
    if not rows_for_lead:
        return SPLICE_UNANSWERED, "", None
    ans = dict(rows_for_lead[0])
    problems = [p for p in (_splice_row_problem(r) for r in rows_for_lead) if p]
    if problems:
        return SPLICE_INVALID, problems[0], ans
    if len({repr(sorted(r.items())) for r in rows_for_lead}) > 1:
        return SPLICE_CONFLICT, f"{len(rows_for_lead)} different splice answers", ans
    if ans["splice_binding"] != geom_rec["binding"]:
        return SPLICE_STALE, "it was given for a different break, facet, covering, mode, end or geometry", ans
    if ans.get("splice_retained_suitable") is False:
        return SPLICE_HOLD_UNSUITABLE, "", ans
    if "splice_rake_metal" in ans and ans["splice_rake_metal"] != SPLICE_RAKE_METAL_REPLACE:
        return SPLICE_HOLD_METAL, "", ans
    if ans.get("splice_retained_suitable") is not True or "splice_rake_metal" not in ans:
        return SPLICE_UNANSWERED, "", ans
    return SPLICE_OK, "", ans


def _mode_words(mode):
    return ("the lower facet replaced, the upper facet retained (cutback up the retained slope)" if mode == SPLICE_LOWER else
            "the upper facet replaced, the lower facet retained (cutback down onto the retained lower facet)")


def one_sided_splice_hold(geom, confirmed_selection, transition, system_id):
    ""


    g = one_sided_splice_geometry(geom, confirmed_selection, transition, system_id)
    eid = str(transition.edge_id)
    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    code, problem = g["hold"], g["problem"]
    if code is None:
        status, _w, ans = _splice_answer(g, _splice_rows(confirmed_selection).get(g["lead"], []))
        if status == SPLICE_HOLD_UNSUITABLE:
            code, problem = status, (f"the estimator recorded that the retained membrane on {g['retained']} is NOT sound, dry "
                                     f"and compatible for the tie-in; replace {g['retained']} too, or remove the work at the "
                                     f"break")
        elif status == SPLICE_HOLD_METAL:
            code, problem = status, (f"the rake drip-edge answer is {ans.get('splice_rake_metal')}: the Owner-ruled treatment "
                                     f"cuts the existing rake drip edge at the 12 in cutback and replaces the removed "
                                     f"segment, and edge treatment without existing metal is not ruled")
    if code is None:
        return None
    lf = f"{float(transition.edge_total_LF):g} LF"
    mode = g["mode"]
    reason = (f"One-sided pitch transition {eid} ({lf}) joins {fa} and {fb}, both {str(system_id)!r}"
              + (f", {_mode_words(mode)}" if mode else "")
              + f". Its Owner-ruled treatment (MB-01b R3a-OS) is the separate reinforcement strip installed between the base "
              f"and cap sheets, plus a 12 in cutback of both old plies on the retained facet with the new base to the cut "
              f"line and the new cap 6 in past it, and the rake drip edge cut and its segment replaced. Here {problem}. "
              f"Nothing was billed for this edge. Export is held until the condition is resolved or the work touching the "
              f"edge is removed.")
    return {"edge_id": eid, "face_a_id": fa, "system_a": str(system_id), "face_b_id": fb, "system_b": str(system_id),
            "kind": TRANSITION_HOLD_UNSUPPORTED, "reason": reason, "hold": code, "mode": mode, "retained": g["retained"],
            "edge_total_LF": float(transition.edge_total_LF), "lead": g["lead"], "run": list(g["run"]),
            "binding": g["binding"] if code in (SPLICE_HOLD_UNSUITABLE, SPLICE_HOLD_METAL) else None}


def one_sided_splice_states(geom, confirmed_selection, held=None) -> dict:
    ""



    held = held_transitions(geom, confirmed_selection) if held is None else held
    rows = _splice_rows(confirmed_selection)
    out: dict = {}
    if not rows and not replaced_face_ids(confirmed_selection):
        return out
    replaced = replaced_face_ids(confirmed_selection)
    for t in _ordinary_active(geom, confirmed_selection):    
        eid = str(t.edge_id)
        if eid in held:
            continue
        fa, fb = str(t.face_a_id), str(t.face_b_id)
        if not ((fa in replaced) != (fb in replaced)):
            continue
        sa = _facet_system(fa, confirmed_selection)
        if sa != _facet_system(fb, confirmed_selection) or declares_course_top_ft(sa) \
                or not declares_pitch_break_reinforcement(sa):
            continue
        g = one_sided_splice_geometry(geom, confirmed_selection, t, sa)
        if g["hold"] is not None:
            continue                                  
        status, words, ans = _splice_answer(g, rows.get(g["lead"], []))
        lf = float(g["LF"])
        run_words = "+".join(g["run"])
        if status == SPLICE_OK:
            reason = ""
        elif status == SPLICE_UNANSWERED:
            missing = []
            if not ans or ans.get("splice_retained_suitable") is not True:
                missing.append(f"that the retained membrane on {g['retained']} is sound, dry and compatible for the tie-in")
            if not ans or "splice_rake_metal" not in ans:
                missing.append("that the existing rake drip edge will be cut at the 12 in cutback and the segment replaced")
            reason = (f"One-sided pitch-break splice {run_words} ({lf:g} LF, {fa}+{fb}, {g['mode']}): confirm "
                      f"{' and '.join(missing)} on page 2; nothing is billed for this break until then.")
        elif status == SPLICE_STALE:
            reason = (f"One-sided pitch-break splice {run_words} ({lf:g} LF): the saved splice answer {words}. Reconfirm it "
                      f"on page 2 (or remove it); nothing is billed for this break until then.")
        else:
            reason = (f"One-sided pitch-break splice {run_words} ({lf:g} LF, {fa}+{fb}): {words}. Correct or remove the "
                      f"answer on page 2; nothing is billed for this break until then.")
        out[eid] = {"edge_id": eid, "lead": g["lead"], "run": list(g["run"]), "eligible": True, "status": status,
                    "mode": g["mode"], "retained": g["retained"], "replaced": g["replaced"], "binding": g["binding"],
                    "answer": ans, "reason": reason, "cut_SF": g["cut_SF"], "cap_SF": g["cap_SF"],
                    "metal_LF": g["metal_LF"], "ends": [list(e) for e in g["ends"]], "LF": lf, "slab": g["slab"],
                    "cut_polygon": g["cut_polygon"], "cap_polygon": g["cap_polygon"], "system": str(sa),
                    "face_a_id": fa, "face_b_id": fb}
    leads = {s["lead"] for s in out.values()}
    by_id = None
    for eid in sorted(set(rows) - leads, key=str):
        r = rows[eid][0]
        if eid in held and str(held[eid].get("hold") or "").startswith("TRANSITION_SPLICE_"):
            
            
            
            if by_id is None:
                by_id = {str(t.edge_id): t for t in _ordinary_active(geom, confirmed_selection)}   
            t = by_id.get(eid)
            if t is not None:
                sa = _facet_system(str(t.face_a_id), confirmed_selection)
                g = one_sided_splice_geometry(geom, confirmed_selection, t, sa)
                rs = rows[eid]
                if (g.get("binding") and g.get("lead") == eid and len({repr(sorted(x.items())) for x in rs}) == 1
                        and not _splice_row_problem(rs[0]) and rs[0].get("splice_binding") == g["binding"]):
                    continue
        if eid in held:
            h = held[eid]
            why = f"the break is held ({h.get('hold') or h['kind']})"
        elif eid in out:
            why = f"answers for this run are kept on its lead edge {out[eid]['lead']}"
        else:
            why = ("the edge is not a released one-sided concave break (no facet or both facets replaced, excluded, a "
                   "different covering, convex, or not detected)")
        st = {"edge_id": eid, "lead": None, "run": [eid], "eligible": False, "status": SPLICE_STALE, "mode": None,
              "retained": None, "replaced": None, "binding": r.get("splice_binding"), "answer": dict(r),
              "reason": (f"Pitch-break splice answer on {eid}: it no longer applies — {why}. It is never applied to another "
                         f"edge or condition; remove it on page 2."),
              "cut_SF": None, "cap_SF": None, "metal_LF": None, "ends": [], "LF": None, "slab": None,
              "cut_polygon": None, "cap_polygon": None, "system": None, "face_a_id": None, "face_b_id": None,
              "orphan": True}
        if eid in out:
            out[eid + "#answer"] = st
        else:
            out[eid] = st
    return out
















LOCAL_ROUTE_NOT_CONCAVE = "LOCAL_TRANSITION_NOT_CONCAVE"
LOCAL_ROUTE_RUN = "LOCAL_TRANSITION_RUN"
LOCAL_ROUTE_PITCH = "LOCAL_TRANSITION_PITCH"
LOCAL_ROUTE_STEEP = "LOCAL_TRANSITION_STEEP"
LOCAL_ROUTE_SYSTEM = "LOCAL_TRANSITION_SYSTEM"
LOCAL_ROUTE_FACET = "LOCAL_TRANSITION_FACET"
LOCAL_FRAME_LEVEL_TOL_FT = 0.01          
LOCAL_TRANSITION_OPERATION = "localized_transition_repair_scope"


def localized_transition_geometry(geom, confirmed_selection, edge_id) -> dict:
    ""


    eid = str(edge_id)
    out = {"edge_id": eid, "run": [eid], "lower_face_id": None, "upper_face_id": None, "LF": None, "system": None,
           "structure_id": None, "frames": {}, "signature": None, "hold": None, "problem": ""}

    def held(code, words):
        out["hold"], out["problem"] = code, words
        return out
    cs = confirmed_selection or {}
    t = next((c for c in confirmed_transitions(geom) if str(c.edge_id) == eid), None)
    if t is None:
        return held(LOCAL_ROUTE_NOT_CONCAVE, f"{eid} is not a genuine concave pitch break between two roof facets (a convex "
                                             f"break, a valley, a ridge or an edge the detector does not find)")
    fa, fb = str(t.face_a_id), str(t.face_b_id)
    if convex_geometry(geom, t) is not None:           
        return held(LOCAL_ROUTE_NOT_CONCAVE, f"{eid} between {fa} and {fb} is a convex pitch break (the steeper facet is below "
                                             f"it); the localized rule is for a concave break")
    try:
        run, ends = _splice_run(geom, t)
        upper = upper_face_id(geom, t)
    except Exception as exc:  
        return held(LOCAL_ROUTE_RUN, f"its geometry could not be resolved ({exc})")
    lower = fb if upper == fa else fa
    out.update(run=list(run), upper_face_id=upper, lower_face_id=lower, LF=float(t.edge_total_LF))
    if len(run) != 1 or len(ends) != 2:
        return held(LOCAL_ROUTE_RUN, f"the break between {fa} and {fb} is split into {'+'.join(run)} (or does not form one "
                                     f"straight run with two ends); a localized repair on a split run is not supported here")
    za, zb = (float(geom.points[p][2]) for p in ends)
    if abs(za - zb) > SPLICE_LEVEL_TOL_FT:
        return held(LOCAL_ROUTE_RUN, f"the break is not level (its ends differ by {abs(za - zb) * 12.0:.2f} in of elevation)")
    pitches = {}
    for f in (lower, upper):
        try:
            pitches[f] = float(getattr(geom.faces.get(f), "pitch", None))
        except (TypeError, ValueError):
            return held(LOCAL_ROUTE_PITCH, f"{f} has no known pitch")
    steep = [f"{f} is {pitches[f]:g}/12" for f in (lower, upper) if pitches[f] >= SPLICE_STEEP_PITCH]
    if steep:                                        
        return held(LOCAL_ROUTE_STEEP, "; ".join(steep) + " — the R2 development restriction (7/12 and steeper) stays")
    if not pitches[lower] > 0 or not pitches[upper] > pitches[lower]:
        return held(LOCAL_ROUTE_PITCH, f"{lower} is {pitches[lower]:g}/12 and {upper} is {pitches[upper]:g}/12: the localized rule "
                                       f"is for two pitched facets with the steeper one above the break")
    sa, sb = _facet_system(lower, cs), _facet_system(upper, cs)
    out["system"] = str(sa)
    from roof_systems import declares_operation
    if (sa != sb or declares_course_top_ft(sa) or not declares_pitch_break_reinforcement(sa)
            or not declares_operation(sa, LOCAL_TRANSITION_OPERATION)):
        return held(LOCAL_ROUTE_SYSTEM, f"{lower} is {sa!r} and {upper} is {sb!r}: a localized pitch-break repair is offered only "
                                        f"between two facets of one membrane covering that declares it")
    replaced, excluded = replaced_face_ids(cs), set(excluded_facets(cs))
    bad = [f"{f} is marked replaced" for f in (lower, upper) if f in replaced]
    bad += [f"{f} is excluded from this claim" for f in (lower, upper) if f in excluded]
    sid = {str(getattr(geom.faces.get(f), "structure_id", "") or "") for f in (lower, upper)}
    if len(sid) != 1:
        bad.append(f"{lower} and {upper} belong to different structures")
    if bad:
        return held(LOCAL_ROUTE_FACET, "; ".join(bad) + " — the localized route needs both facets retained, in scope and on one "
                                                        "structure")
    out["structure_id"] = next(iter(sid))
    path = geom.lines[eid].path
    lengths = []
    for f in (lower, upper):
        frame = geom.face_frame(f)
        a2, b2 = _pt2(frame, geom.points[path[0]]), _pt2(frame, geom.points[path[-1]])
        ux, uy = b2[0] - a2[0], b2[1] - a2[1]
        L = (ux * ux + uy * uy) ** 0.5
        if L <= _SPLICE_TOL:
            return held(LOCAL_ROUTE_RUN, "the break is degenerate")
        if abs(a2[1] - b2[1]) > LOCAL_FRAME_LEVEL_TOL_FT:
            return held(LOCAL_ROUTE_RUN, f"the break is not level on {f}'s slope plane")
        ux, uy = ux / L, uy / L
        nx, ny = -uy, ux
        if ny < 0:
            nx, ny = -nx, -ny                                  
        poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(f).facet]
        cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
        side = (cx - a2[0]) * nx + (cy - a2[1]) * ny
        if (f == upper) != (side > 0):
            return held(LOCAL_ROUTE_RUN, f"{f} does not lie on its own side of the break")
        out["frames"][f] = {"origin": a2, "u": (ux, uy), "n": (nx, ny), "L": L}
        lengths.append(L)
    if abs(lengths[0] - lengths[1]) > LOCAL_FRAME_LEVEL_TOL_FT:
        return held(LOCAL_ROUTE_RUN, "the break's length differs between the two slope planes")
    pts = sorted({p for e in run for p in geom.lines[e].path} | {p for f in (lower, upper)
                                                               for p in geom.ordered_face_point_ids(f)}, key=str)
    body = ";".join(f"{p}:{','.join(f'{float(c):.4f}' for c in geom.points[p])}" for p in pts)
    out["signature"] = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
    return out


def localized_frame_box(frame, box):
    ""

    ox, oy = frame["origin"]
    ux, uy = frame["u"]
    nx, ny = frame["n"]
    if abs(uy) > 1e-9 or abs(nx) > 1e-9:
        return None
    pts = [(ox + s * ux + d * nx, oy + s * uy + d * ny) for s in (box[0], box[2]) for d in (box[1], box[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))
























CONVEX_OVERLAP_OK = "OK"
CONVEX_BASE_LAP_IN = 12.0              
CONVEX_CAP_LAP_IN = 18.0
CONVEX_END_TYPES = SPLICE_END_TYPES    
CONVEX_HOLD_STEEP = "CONVEX_OVERLAP_STEEP"              
CONVEX_HOLD_EXCLUDED = "CONVEX_OVERLAP_EXCLUDED"
CONVEX_HOLD_METAL = "CONVEX_OVERLAP_METAL"
CONVEX_HOLD_GEOMETRY = "CONVEX_OVERLAP_GEOMETRY"
CONVEX_HOLD_END = "CONVEX_OVERLAP_END_CONDITION"
CONVEX_HOLD_ROOM = "CONVEX_OVERLAP_NO_ROOM"
CONVEX_HOLD_INTERFERENCE = "CONVEX_OVERLAP_INTERFERENCE"
CONVEX_HOLD_INTERACTION = "CONVEX_OVERLAP_INTERACTION"
CONVEX_LAYER_ORDER = (("LOWER", "BASE"), ("UPPER", "BASE"), ("LOWER", "CAP"), ("UPPER", "CAP"))
_CONVEX_AREA_TOL_SF = 1e-9


def _convex_eligible_pair(confirmed_selection, fa, fb):
    ""

    replaced = replaced_face_ids(confirmed_selection)
    if fa not in replaced or fb not in replaced:
        return None
    sa = _facet_system(fa, confirmed_selection)
    if sa != _facet_system(fb, confirmed_selection) or declares_course_top_ft(sa) \
            or not declares_pitch_break_reinforcement(sa):
        return None
    return sa


def _convex_runs(geom, cands):
    ""

    order = [str(c.edge_id) for c in cands]

    def ends(eid):
        p = geom.lines[eid].path
        return p[0], p[-1]

    def direction(eid):
        a, b = ends(eid)
        pa, pb = geom.points[a], geom.points[b]
        v = [float(pb[i]) - float(pa[i]) for i in range(3)]
        n = sum(c * c for c in v) ** 0.5
        return [c / n for c in v] if n > 0 else [0.0, 0.0, 0.0]

    def collinear(e1, e2):
        d1, d2 = direction(e1), direction(e2)
        cross = (d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0])
        return sum(c * c for c in cross) ** 0.5 < 1e-6

    pair = {str(c.edge_id): frozenset((str(c.face_a_id), str(c.face_b_id))) for c in cands}
    done, runs = set(), []
    for c in cands:
        e0 = str(c.edge_id)
        if e0 in done:
            continue
        run = [e0]
        grew = True
        while grew:
            grew = False
            pts = {}
            for e in run:
                for p in ends(e):
                    pts[p] = pts.get(p, 0) + 1
            free = {p for p, k in pts.items() if k == 1}
            for e in order:
                if e in run or e in done or pair[e] != pair[e0]:
                    continue
                a, b = ends(e)
                if (a in free or b in free) and collinear(e, e0):
                    run.append(e)
                    grew = True
        run.sort(key=order.index)
        done.update(run)
        pts = {}
        for e in run:
            for p in ends(e):
                pts[p] = pts.get(p, 0) + 1
        runs.append((run, tuple(sorted((p for p, k in pts.items() if k == 1), key=str))))
    return runs


def _convex_receiver(geom, run, ends, face_id):
    ""

    frame = geom.face_frame(face_id)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(face_id).facet]
    a2, b2 = _pt2(frame, geom.points[ends[0]]), _pt2(frame, geom.points[ends[1]])
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _SPLICE_TOL or len(poly) < 3:
        return CONVEX_HOLD_GEOMETRY, f"the break or the receiving facet {face_id} is degenerate"
    nx, ny = -uy / ul, ux / ul
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    if (cx - a2[0]) * nx + (cy - a2[1]) * ny < 0:
        nx, ny = -nx, -ny                                  
    depth = lambda p: (p[0] - a2[0]) * nx + (p[1] - a2[1]) * ny
    base_ft, cap_ft = CONVEX_BASE_LAP_IN / 12.0, CONVEX_CAP_LAP_IN / 12.0
    reached, end_line = [], {}
    for lid in geom.faces[face_id].line_ids:
        if lid in run:
            continue
        path = geom.lines[lid].path
        p0, p1 = path[0], path[-1]
        d0, d1 = depth(_pt2(frame, geom.points[p0])), depth(_pt2(frame, geom.points[p1]))
        on_line = abs(d0) < _SPLICE_TOL and abs(d1) < _SPLICE_TOL
        if max(d0, d1) > _SPLICE_TOL and min(d0, d1) < cap_ft - _SPLICE_TOL and not on_line:
            reached.append(lid)
        for e in ends:
            if e in (p0, p1):
                end_line[e] = lid
    rows = [[e, end_line.get(e), (geom.lines[end_line[e]].type if end_line.get(e) else None)] for e in ends]
    bad = [(lid, t) for _e, lid, t in rows if t not in CONVEX_END_TYPES]
    if bad:
        words = ", ".join(f"{lid or '(none)'} ({(t or 'none').lower()})" for lid, t in bad)
        return CONVEX_HOLD_END, (f"at an end of the run the receiving facet {face_id} meets {words}: only a rake end is "
                                 f"ruled for the overlap; an eave, valley, hip, ridge, wall, parapet or another pitch break "
                                 f"at the end is not")
    for e, lid, _t in rows:
        path = geom.lines[lid].path
        other = path[-1] if path[0] == e else path[0]
        dfar = depth(_pt2(frame, geom.points[other]))
        if dfar + _SPLICE_TOL < cap_ft:                    
            return CONVEX_HOLD_ROOM, (f"the receiving facet {face_id} is not deep enough: its rake {lid} ends "
                                      f"{max(dfar, 0.0) * 12.0:.2f} in from the break, short of the 18 in cap overlap")
    extra = [lid for lid in reached if lid not in {r[1] for r in rows}]
    if extra:
        words = ", ".join(f"{lid} ({str(geom.lines[lid].type).lower()})" for lid in extra)
        return CONVEX_HOLD_INTERFERENCE, (f"within 18 in of the break the receiving facet {face_id} also meets {words}; "
                                          f"the overlap would run into it, which is not ruled")
    slab = {"origin": a2, "normal": (nx, ny)}
    base_poly = splice_slab_clip(poly, slab, base_ft)
    cap_poly = splice_slab_clip(poly, slab, cap_ft)
    hits = []
    kids = [c for c in (getattr(geom.faces[face_id], "children", ()) or ())
            if getattr(geom.faces.get(c), "type", None) == "ROOFPENETRATION"]
    for i, pen in enumerate(geom.engine_facet(face_id).penetrations):
        pts = [(float(p[0]), float(p[1])) for p in pen]
        if _poly_area(splice_slab_clip(pts, slab, cap_ft)) > _CONVEX_AREA_TOL_SF:
            hits.append(kids[i] if i < len(kids) else f"#{i + 1}")
    if hits:
        return CONVEX_HOLD_INTERFERENCE, (f"inside the 18 in overlap band on {face_id}: opening {', '.join(hits)}; an "
                                          f"overlap around an opening is not ruled")
    return {"face_id": face_id, "slab": slab, "base_polygon": base_poly, "cap_polygon": cap_poly,
            "base_SF": _poly_area(base_poly), "cap_SF": _poly_area(cap_poly), "ends": [list(r) for r in rows]}


def _convex_run_state(geom, confirmed_selection, run, ends, cand, cls, sa, paths):
    fa, fb = str(cand.face_a_id), str(cand.face_b_id)
    lf = sum(float(geom_len) for geom_len in _convex_run_lf(geom, run))
    st = {"edge_id": run[0], "lead": run[0], "run": list(run), "status": CONVEX_OVERLAP_OK, "problem": "", "geometry": cls,
          "face_a_id": fa, "face_b_id": fb, "system": str(sa), "LF": lf, "upper_face_id": None, "lower_face_id": None,
          "receivers": {}, "layers": [], "paths": sorted(paths), "base_lap_in": CONVEX_BASE_LAP_IN,
          "cap_lap_in": CONVEX_CAP_LAP_IN}

    def held(code, problem):
        st["status"], st["problem"] = code, problem
        return st

    if cls == CONVEX_FLAT:
        upper, lower = (fa, fb) if _fall_flat(cand.fA) else (fb, fa)
    else:
        try:
            ra = rise_above_edge(geom, cand.edge_id, fa)
            rb = rise_above_edge(geom, cand.edge_id, fb)
        except Exception as exc:  
            return held(CONVEX_HOLD_GEOMETRY, f"its geometry could not be resolved ({exc})")
        upper, lower = (fa, fb) if ra > rb else (fb, fa)
    st["upper_face_id"], st["lower_face_id"] = upper, lower
    exc_f = sorted({fa, fb} & set(excluded_facets(confirmed_selection)), key=str)
    if exc_f:
        return held(CONVEX_HOLD_EXCLUDED, f"{' and '.join(exc_f)} {'is' if len(exc_f) == 1 else 'are'} excluded from this "
                                          f"claim, so no overlap can be put on {'it' if len(exc_f) == 1 else 'them'}")
    for e in run:
        if _recorded_but_unreadable(confirmed_selection, e):
            return held(CONVEX_HOLD_METAL, f"the transition-metal answer recorded for {e} could not be read (incomplete or "
                                           f"contradictory), and an unreadable answer is never treated as no metal")
        fact = _transition_facts(confirmed_selection).get(e)
        metal = fact[0] if fact else None
        if metal not in S1_RELEASE_METAL:
            return held(CONVEX_HOLD_METAL, f"transition metal is recorded at {e} ({metal}"
                                           f"{', damaged' if fact and fact[1] else ''}); the Owner-ruled overlap has no "
                                           f"transition metal, so the answer is held rather than ignored (answer None or "
                                           f"Membrane, or remove it)")
    if "A" in paths:
        return held(CONVEX_HOLD_INTERFERENCE, "a selected valley repair reaches the break; valley work combined with the "
                                              "overlap is not ruled")
    steep = []
    for f in (lower, upper):
        try:
            pf = float(getattr(geom.faces.get(f), "pitch", None))
        except (TypeError, ValueError):
            return held(CONVEX_HOLD_GEOMETRY, f"the pitch of {f} could not be read")
        if SPLICE_STEEP_PITCH <= pf:                       
            steep.append(f"{f} is {pf:g}/12")
    if steep:
        return held(CONVEX_HOLD_STEEP, "; ".join(steep) + " — the R2 development restriction (7/12 and steeper) stays for "
                                       "this work")
    if len(ends) != 2:
        return held(CONVEX_HOLD_GEOMETRY, "the break does not form one continuous run with two ends")
    za, zb = float(geom.points[ends[0]][2]), float(geom.points[ends[1]][2])
    if abs(za - zb) > SPLICE_LEVEL_TOL_FT:
        return held(CONVEX_HOLD_GEOMETRY, f"the break is not level (its ends differ by {abs(za - zb) * 12.0:.2f} in of "
                                          f"elevation); the overlap band is defined only for a level break")
    for f in (upper, lower):
        try:
            rcv = _convex_receiver(geom, run, ends, f)
        except Exception as exc:  
            return held(CONVEX_HOLD_GEOMETRY, f"the receiving facet {f} could not be resolved ({exc})")
        if isinstance(rcv, tuple):
            return held(*rcv)
        st["receivers"][f] = rcv
    
    for src, layer in CONVEX_LAYER_ORDER:
        frm, to = (lower, upper) if src == "LOWER" else (upper, lower)
        rcv = st["receivers"][to]
        sf = rcv["base_SF"] if layer == "BASE" else rcv["cap_SF"]
        if not sf > _CONVEX_AREA_TOL_SF:
            return held(CONVEX_HOLD_GEOMETRY, f"the {layer.lower()} overlap onto {to} has no area")
        st["layers"].append({"source": src, "layer": layer, "from_face_id": frm, "onto_face_id": to,
                             "lap_in": CONVEX_BASE_LAP_IN if layer == "BASE" else CONVEX_CAP_LAP_IN, "SF": sf})
    return st


def _convex_run_lf(geom, run):
    lfs = {str(c.edge_id): float(c.edge_total_LF) for c in enumerate_transition_candidates(geom)}
    return [lfs[e] for e in run]


def convex_overlap_states(geom, confirmed_selection) -> dict:
    ""





    if len(replaced_face_ids(confirmed_selection)) < 2:
        return {}
    cands = []
    meta = {}
    for c in enumerate_transition_candidates(geom):
        fa, fb = str(c.face_a_id), str(c.face_b_id)
        sa = _convex_eligible_pair(confirmed_selection, fa, fb)
        if sa is None:
            continue
        cls = convex_geometry(geom, c)
        if cls is None:
            continue
        affected = _convex_paths(geom, confirmed_selection, c)
        if not affected:
            continue
        cands.append(c)
        meta[str(c.edge_id)] = (c, cls, sa, affected)
    if not cands:
        return {}
    out = {}
    for run, ends in _convex_runs(geom, cands):
        c, cls, sa, _p = meta[run[0]]
        paths = frozenset().union(*(meta[e][3] for e in run))
        classes = {meta[e][1] for e in run}
        st = _convex_run_state(geom, confirmed_selection, run, ends, c, cls, sa, paths)
        if len(classes) != 1 and st["status"] == CONVEX_OVERLAP_OK:
            st.update(status=CONVEX_HOLD_GEOMETRY, problem="the run's segments are not one convex shape", layers=[])
        for e, lf in zip(run, _convex_run_lf(geom, run)):
            out[e] = dict(st, edge_id=e, edge_LF=float(lf))
    
    leads = sorted({s["lead"] for s in out.values() if s["status"] == CONVEX_OVERLAP_OK}, key=str)
    refused = {}
    for i, a in enumerate(leads):
        for b in leads[i + 1:]:
            ra, rb = out[a]["receivers"], out[b]["receivers"]
            for f in set(ra) & set(rb):
                if _poly_area(splice_slab_clip(ra[f]["cap_polygon"], rb[f]["slab"], CONVEX_CAP_LAP_IN / 12.0)) \
                        > _CONVEX_AREA_TOL_SF:
                    for x, y in ((a, b), (b, a)):
                        refused[x] = (f"its 18 in overlap band on {f} overlaps the overlap band of the convex run "
                                      f"{'+'.join(out[y]['run'])}; two overlaps on one facet are not combined here")
    for lead, problem in refused.items():
        for e in out[lead]["run"]:
            out[e].update(status=CONVEX_HOLD_INTERACTION, problem=problem, layers=[])
    
    strip_refused = _convex_strip_interactions(geom, confirmed_selection, out)
    for edge, st in out.items():
        if st["lead"] in strip_refused:
            st.update(status=CONVEX_HOLD_INTERACTION, problem=strip_refused[st["lead"]], layers=[])
    return out













CONVEX_STRIP_MAX_IN = REINFORCEMENT_WIDTH_MAX_IN      


def _strip_halfplanes(geom, transition, face_id, width_in):
    ""

    frame = geom.face_frame(face_id)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(face_id).facet]
    path = geom.lines[str(transition.edge_id)].path
    a2, b2 = _pt2(frame, geom.points[path[0]]), _pt2(frame, geom.points[path[-1]])
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _SPLICE_TOL or len(poly) < 3:
        raise ValueError(f"the break {transition.edge_id} or the facet {face_id} is degenerate")
    ux, uy = ux / ul, uy / ul
    nx, ny = -uy, ux
    mx, my = (a2[0] + b2[0]) / 2.0, (a2[1] + b2[1]) / 2.0
    eps = max(1e-3, 1e-4 * ul)
    inside = _point_in_poly((mx + nx * eps, my + ny * eps), poly)
    if inside == _point_in_poly((mx - nx * eps, my - ny * eps), poly):
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        inside = (cx - mx) * nx + (cy - my) * ny >= 0
    if not inside:
        nx, ny = -nx, -ny                                  
    half = float(width_in) / 24.0
    return [lambda p: (p[0] - a2[0]) * nx + (p[1] - a2[1]) * ny,
            lambda p: half - ((p[0] - a2[0]) * nx + (p[1] - a2[1]) * ny),
            lambda p: (p[0] - a2[0]) * ux + (p[1] - a2[1]) * uy,
            lambda p: ul - ((p[0] - a2[0]) * ux + (p[1] - a2[1]) * uy)]


def _point_in_poly(pt, poly) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _clip_to(poly, halfplanes):
    out = list(poly)
    for f in halfplanes:
        if len(out) < 3:
            return []
        out = _clip_half(out, f)
    return out if len(out) >= 3 else []


def _convex_neighbour_strips(geom, confirmed_selection, convex_edges) -> list:
    ""


    convex_ids = set(convex_edges) | {str(c.edge_id) for c in enumerate_transition_candidates(geom)
                                      if convex_geometry(geom, c) is not None}
    released = []
    for t in active_transitions(geom, confirmed_selection):
        if str(t.edge_id) in convex_ids or transition_hold(confirmed_selection, t, geom) is not None:
            continue
        sa = _facet_system(t.face_a_id, confirmed_selection)
        if sa != _facet_system(t.face_b_id, confirmed_selection) or declares_course_top_ft(sa):
            continue
        if declares_pitch_break_reinforcement(sa):
            released.append(t)
    if not released:
        return []
    states = reinforcement_width_states(geom, confirmed_selection, held={}, released=released)
    out = []
    for t in released:
        ws = states.get(str(t.edge_id)) or {}
        if ws.get("status") == WIDTH_OK:
            w = float(ws["width_in"] if ws.get("width_in") is not None else ws["default_in"])
            words = f"its {w:g} in strip ({str(ws.get('source', 'DEFAULT')).lower()})"
        else:
            w = float(CONVEX_STRIP_MAX_IN)
            words = (f"its strip, whose width answer is not settled ({ws.get('status') or 'unread'}), judged at the "
                     f"{w:g} in maximum")
        out.append((t, w, words))
    return out


def _convex_strip_interactions(geom, confirmed_selection, out) -> dict:
    ""

    leads = sorted({s["lead"] for s in out.values() if s["status"] == CONVEX_OVERLAP_OK}, key=str)
    if not leads:
        return {}
    strips = _convex_neighbour_strips(geom, confirmed_selection, out)
    if not strips:
        return {}
    refused = {}
    for lead in leads:
        st = out[lead]
        for f in sorted(st["receivers"], key=str):
            rcv = st["receivers"][f]
            for t, w, words in strips:
                if f not in (str(t.face_a_id), str(t.face_b_id)):
                    continue
                try:
                    hp = _strip_halfplanes(geom, t, f, w)
                    cap = _poly_area(_clip_to(rcv["cap_polygon"], hp))
                    base = _poly_area(_clip_to(rcv["base_polygon"], hp))
                except Exception as exc:  
                    refused.setdefault(lead, (f"the footprint of the pitch-break reinforcement at {t.edge_id} on {f} could "
                                              f"not be resolved ({exc}), so its overlap with this run's bands cannot be "
                                              f"judged"))
                    continue
                if cap > _CONVEX_AREA_TOL_SF:
                    refused.setdefault(lead, (f"on the shared facet {f}, its 18 in cap overlap band overlaps the concave "
                                              f"pitch-break reinforcement at {t.edge_id} ({words}) by {cap:.2f} SF"
                                              + (f" and its 12 in base band by {base:.2f} SF" if base > _CONVEX_AREA_TOL_SF
                                                 else "") +
                                              f"; the overlap and the strip on one facet are not combined here (no "
                                              f"integrated assembly is ruled), so the convex run is held and the "
                                              f"strip's own work is unchanged"))
    return refused


def convex_overlap_released(geom, confirmed_selection, states=None) -> frozenset:
    ""
    states = convex_overlap_states(geom, confirmed_selection) if states is None else states
    return frozenset(e for e, s in states.items() if s["status"] == CONVEX_OVERLAP_OK)


def convex_overlap_hold_reason(state) -> str:
    ""
    up, lo = state.get("upper_face_id"), state.get("lower_face_id")
    shape = (f"{up} is flat and {lo} falls away from the break" if state["geometry"] == CONVEX_FLAT
             else f"{up} breaks over onto the steeper {lo} below it")
    return (f"Convex pitch transition {'+'.join(state['run'])} ({float(state['LF']):g} LF): {shape}; both facets are "
            f"{state['system']!r} and both are replaced. Its Owner-ruled treatment (MB-01 OD-R3-2: each facet's base sheet "
            f"lapped 12 in and cap sheet lapped 18 in over the break onto the other facet — the overlaps are the "
            f"reinforcement, no separate strip) is computed only where the overlap fits the ruled geometry. Here "
            f"{state['problem']}. Nothing was billed for this break ({state['status']}); each facet's own replacement is "
            f"unchanged. Export is held until the condition is resolved or the work touching the break is removed.")





































MIXED_SHAKE_ONLY = "SHAKE_ONLY"
MIXED_BOTH = "BOTH_REPLACED"
MIXED_MODBIT_ONLY = "MODBIT_ONLY_RR"
MIXED_MODES = (MIXED_SHAKE_ONLY, MIXED_BOTH, MIXED_MODBIT_ONLY)
MIXED_KEYS = ("mixed_binding", "mixed_membrane_untouched", "mixed_courses_rr", "mixed_host_suitable",
              "mixed_metal_width_in", "mixed_strip_width_in", "mixed_strip_width_confirmed")
MIXED_MODE_KEYS = {MIXED_SHAKE_ONLY: ("mixed_membrane_untouched", "mixed_metal_width_in"),
                   MIXED_BOTH: ("mixed_metal_width_in", "mixed_strip_width_in", "mixed_strip_width_confirmed"),
                   MIXED_MODBIT_ONLY: ("mixed_courses_rr", "mixed_host_suitable", "mixed_metal_width_in",
                                       "mixed_strip_width_in", "mixed_strip_width_confirmed")}
MIXED_METAL_DEFAULT_IN = 14.0        
MIXED_METAL_WIDTHS_IN = (14.0, 20.0)  
MIXED_END_TYPES = SPLICE_END_TYPES    
MIXED_STEEP_PITCH = SPLICE_STEEP_PITCH
MIXED_OK = "OK"
MIXED_UNANSWERED = "MIXED_TRANSITION_UNANSWERED"
MIXED_INVALID = "MIXED_TRANSITION_INVALID"
MIXED_CONFLICT = "MIXED_TRANSITION_CONFLICT"
MIXED_STALE = "MIXED_TRANSITION_STALE"
MIXED_UNCONFIRMED = "MIXED_TRANSITION_STRIP_UNCONFIRMED"
MIXED_PENDING = (MIXED_UNANSWERED, MIXED_INVALID, MIXED_CONFLICT, MIXED_STALE, MIXED_UNCONFIRMED)
MIXED_HOLD_REVERSE = "MIXED_TRANSITION_REVERSE"
MIXED_HOLD_GEOMETRY = "MIXED_TRANSITION_GEOMETRY"
MIXED_HOLD_END = "MIXED_TRANSITION_END_CONDITION"
MIXED_HOLD_ROOM = "MIXED_TRANSITION_NO_ROOM"
MIXED_HOLD_STEEP = "MIXED_TRANSITION_STEEP"
MIXED_HOLD_EXCLUDED = "MIXED_TRANSITION_EXCLUDED"
MIXED_HOLD_METAL = "MIXED_TRANSITION_METAL_ANSWER"
MIXED_HOLD_BAND = "MIXED_TRANSITION_BAND"
MIXED_HOLD_DISTURBED = "MIXED_TRANSITION_MEMBRANE_DISTURBED"
MIXED_HOLD_NOT_RR = "MIXED_TRANSITION_COURSES_NOT_RR"
MIXED_HOLD_UNSUITABLE = "MIXED_TRANSITION_HOST_UNSUITABLE"
MIXED_HOLD_INTERACTION = "MIXED_TRANSITION_INTERACTION"     
MIXED_ANSWER_HOLDS = (MIXED_HOLD_DISTURBED, MIXED_HOLD_NOT_RR, MIXED_HOLD_UNSUITABLE)
_MIXED_TOL = 1e-6
_MIXED_AREA_TOL_SF = 1e-6


def _mixed_pair(confirmed_selection, fa, fb):
    ""


    sa = _facet_system(fa, confirmed_selection)
    sb = _facet_system(fb, confirmed_selection)
    if sa == sb:
        return None
    ca, cb = bool(declares_course_top_ft(sa)), bool(declares_course_top_ft(sb))
    if ca == cb:
        return None
    shake, ss, mem, sm = (fa, sa, fb, sb) if ca else (fb, sb, fa, sa)
    if not declares_pitch_break_reinforcement(sm):
        return None
    return str(shake), str(ss), str(mem), str(sm)


def _mixed_profile(confirmed_selection, shake_face):
    ""
    return geometry_profile_for_facet(str(shake_face), confirmed_selection, claim_geometry_profile(confirmed_selection))


def _mixed_zone(geom, face_id, run, ends, depth_ft, check_lines=True, require_ends=True):
    ""

    frame = geom.face_frame(face_id)
    poly = [(float(p[0]), float(p[1])) for p in geom.engine_facet(face_id).facet]
    a2, b2 = _pt2(frame, geom.points[ends[0]]), _pt2(frame, geom.points[ends[1]])
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    ul = (ux * ux + uy * uy) ** 0.5
    if ul <= _MIXED_TOL or len(poly) < 3:
        return {"problem": (MIXED_HOLD_GEOMETRY, f"the run or the facet {face_id} is degenerate")}
    nx, ny = -uy / ul, ux / ul
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    if (cx - a2[0]) * nx + (cy - a2[1]) * ny < 0:
        nx, ny = -nx, -ny                                  
    slab = {"origin": a2, "normal": (nx, ny)}
    depth = lambda p: (p[0] - a2[0]) * nx + (p[1] - a2[1]) * ny
    end_line, reached = {}, []
    for lid in geom.faces[face_id].line_ids:
        if lid in run:
            continue
        path = geom.lines[lid].path
        p0, p1 = path[0], path[-1]
        d0, d1 = depth(_pt2(frame, geom.points[p0])), depth(_pt2(frame, geom.points[p1]))
        on_line = abs(d0) < _MIXED_TOL and abs(d1) < _MIXED_TOL
        if max(d0, d1) > _MIXED_TOL and min(d0, d1) < float(depth_ft) - _MIXED_TOL and not on_line:
            reached.append(lid)
        for e in ends:
            if e in (p0, p1):
                end_line[e] = lid
    ends_out = [[e, end_line.get(e), (geom.lines[end_line[e]].type if end_line.get(e) else None)] for e in ends]
    if not require_ends:                                   
        pg = splice_slab_clip(poly, slab, float(depth_ft))
        return {"slab": slab, "polygon": pg, "SF": _poly_area(pg), "ends": ends_out, "face_id": str(face_id),
                "depth_ft": float(depth_ft)}
    bad = [(lid, t) for _e, lid, t in ends_out if t not in MIXED_END_TYPES]
    if bad:
        words = ", ".join(f"{lid or '(none)'} ({(t or 'none').lower()})" for lid, t in bad)
        return {"problem": (MIXED_HOLD_END, f"at an end of the run {face_id} meets {words}: only a rake end is ruled for "
                                            f"the mixed transition; an eave continuing the break, a valley, hip, ridge, wall, "
                                            f"parapet or another pitch break at the end is not"), "ends": ends_out}
    for e, lid, _t in ends_out:
        path = geom.lines[lid].path
        other = path[-1] if path[0] == e else path[0]
        dfar = depth(_pt2(frame, geom.points[other]))
        if dfar < float(depth_ft) - _MIXED_TOL:
            return {"problem": (MIXED_HOLD_ROOM, f"{face_id} is not deep enough: its rake {lid} ends "
                                                 f"{max(dfar, 0.0) * 12.0:.2f} in from the break, short of the "
                                                 f"{float(depth_ft) * 12.0:.2f} in the work on it needs"), "ends": ends_out}
    extra = [lid for lid in reached if lid not in {r[1] for r in ends_out}]
    if check_lines and extra:
        words = ", ".join(f"{lid} ({str(geom.lines[lid].type).lower()})" for lid in extra)
        return {"problem": (MIXED_HOLD_END, f"within {float(depth_ft) * 12.0:.2f} in of the break {face_id} also meets "
                                            f"{words}; the work would run into it, which is not ruled"), "ends": ends_out}
    pg = splice_slab_clip(poly, slab, float(depth_ft))
    return {"slab": slab, "polygon": pg, "SF": _poly_area(pg), "ends": ends_out, "face_id": str(face_id),
            "depth_ft": float(depth_ft)}


def _mixed_binding(geom, run, shake, mem, ss, sm, mode, profile_words, ends_words):
    pts = sorted({p for e in run for p in geom.lines[e].path} | {p for f in (shake, mem)
                                                                  for p in geom.ordered_face_point_ids(f)}, key=str)
    body = ";".join(f"{p}:{','.join(f'{float(c):.4f}' for c in geom.points[p])}" for p in pts)
    sig = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
    return (f"MIXED|{run[0]}|run={'+'.join(run)}|shake={shake}:{ss}|membrane={mem}:{sm}|{mode}|{profile_words}|"
            f"ends={ends_words}|struct={getattr(geom.faces.get(shake), 'structure_id', '') or ''}|geom={sig}")


def _mixed_rows(confirmed_selection) -> dict:
    ""
    out: dict = {}
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        eid = data.get("edge_id")
        if not eid or not any(k in data for k in MIXED_KEYS):
            continue
        out.setdefault(str(eid), []).append({k: data.get(k) for k in MIXED_KEYS if k in data})
    return out


def _mixed_bool(v):
    return type(v) is bool


def _mixed_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def _mixed_row_problem(row, strip_range):
    b = row.get("mixed_binding")
    if not isinstance(b, str) or not b:
        return "the answer does not record which run, facets, coverings, mode and geometry it was given for (mixed_binding)"
    for k in ("mixed_membrane_untouched", "mixed_courses_rr", "mixed_host_suitable", "mixed_strip_width_confirmed"):
        if k in row and not _mixed_bool(row.get(k)):
            return f"{k} {row.get(k)!r} is not yes / no"
    if "mixed_metal_width_in" in row and not (_mixed_number(row.get("mixed_metal_width_in"))
                                              and float(row["mixed_metal_width_in"]) in MIXED_METAL_WIDTHS_IN):
        return (f"the metal width {row.get('mixed_metal_width_in')!r} is not one of "
                f"{', '.join(f'{w:g}' for w in MIXED_METAL_WIDTHS_IN)} in")
    if "mixed_strip_width_in" in row and not (_mixed_number(row.get("mixed_strip_width_in"))
                                              and strip_range[0] <= float(row["mixed_strip_width_in"]) <= strip_range[1]):
        return (f"the strip width {row.get('mixed_strip_width_in')!r} is not a width between {strip_range[0]:g} and "
                f"{strip_range[1]:g} in")
    if "mixed_strip_width_confirmed" in row and "mixed_strip_width_in" not in row:
        return "a strip-width confirmation is recorded without a strip width"
    if len([k for k in row if k != "mixed_binding"]) == 0:
        return "the answer records nothing beyond its binding"
    return None


def _mixed_answer(g, rows_for_lead, strip_default):
    ""
    rng = (REINFORCEMENT_WIDTH_MIN_IN, REINFORCEMENT_WIDTH_MAX_IN)
    mode = g["mode"]
    if not rows_for_lead:
        return (MIXED_OK if mode == MIXED_BOTH else MIXED_UNANSWERED), "", None
    ans = dict(rows_for_lead[0])
    problems = [p for p in (_mixed_row_problem(r, rng) for r in rows_for_lead) if p]
    if problems:
        return MIXED_INVALID, problems[0], ans
    if len({repr(sorted(r.items())) for r in rows_for_lead}) > 1:
        return MIXED_CONFLICT, f"{len(rows_for_lead)} different answers", ans
    if ans["mixed_binding"] != g["binding"]:
        return MIXED_STALE, "it was given for a different run, facet, covering, mode, profile, end or geometry", ans
    stray = [k for k in ans if k != "mixed_binding" and k not in MIXED_MODE_KEYS[mode]]
    if stray:
        return MIXED_INVALID, f"{', '.join(stray)} does not apply to the {mode} assembly", ans
    if mode == MIXED_SHAKE_ONLY:
        if ans.get("mixed_membrane_untouched") is False:
            return MIXED_HOLD_DISTURBED, "", ans
        if ans.get("mixed_membrane_untouched") is not True:
            return MIXED_UNANSWERED, "", ans
    if mode == MIXED_MODBIT_ONLY:
        if ans.get("mixed_courses_rr") is False:
            return MIXED_HOLD_NOT_RR, "", ans
        if ans.get("mixed_host_suitable") is False:
            return MIXED_HOLD_UNSUITABLE, "", ans
        if ans.get("mixed_courses_rr") is not True or ans.get("mixed_host_suitable") is not True:
            return MIXED_UNANSWERED, "", ans
    w = ans.get("mixed_strip_width_in")
    if w is not None and float(w) != float(strip_default) and ans.get("mixed_strip_width_confirmed") is not True:
        return MIXED_UNCONFIRMED, f"the {float(w):g} in strip width is not confirmed", ans
    return MIXED_OK, "", ans


def _mixed_mode_words(mode):
    return {MIXED_SHAKE_ONLY: "the shake facet replaced, the membrane retained",
            MIXED_BOTH: "both facets replaced",
            MIXED_MODBIT_ONLY: "the membrane replaced, the shake facet retained"}.get(mode, str(mode))


def mixed_run_geometry(geom, confirmed_selection, transition, rows=None):
    ""

    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    pair = _mixed_pair(confirmed_selection, fa, fb)
    shake, ss, mem, sm = pair
    replaced = replaced_face_ids(confirmed_selection)
    mode = (MIXED_BOTH if (shake in replaced and mem in replaced) else
            MIXED_SHAKE_ONLY if shake in replaced else MIXED_MODBIT_ONLY)
    out = {"edge_id": str(transition.edge_id), "lead": str(transition.edge_id), "run": [str(transition.edge_id)],
           "eligible": True, "mode": mode, "shake_face_id": shake, "shake_system": ss, "membrane_face_id": mem,
           "membrane_system": sm, "face_a_id": fa, "face_b_id": fb, "LF": float(transition.edge_total_LF),
           "edge_LF": {str(transition.edge_id): float(transition.edge_total_LF)}, "ends": [], "binding": None,
           "hold": None, "problem": "", "status": None, "reason": "", "answer": None,
           "structure_id": str(getattr(geom.faces.get(shake), "structure_id", "") or ""),
           "tie_in_ft": None, "tie_in_SF": None, "strip_width_in": None, "strip_source": None, "strip_default_in": None,
           "strip_SF_membrane": None, "strip_SF_shake": None, "metal_width_in": None, "metal_source": None,
           "starter_LF": None, "metal_LF": None, "zones": {}, "profile": None}

    def held(code, words):
        out["hold"], out["problem"] = code, words
        return out
    try:
        run, ends = _splice_run(geom, transition)
        _lf = {str(t.edge_id): float(t.edge_total_LF) for t in confirmed_transitions(geom)}
        out["run"], out["lead"] = list(run), run[0]
        out["edge_LF"] = {e: _lf.get(e, float(transition.edge_total_LF)) for e in run}
        out["LF"] = sum(out["edge_LF"].values())
        upper = upper_face_id(geom, transition)
    except Exception as exc:  
        return held(MIXED_HOLD_GEOMETRY, f"its geometry could not be resolved ({exc})")
    strip_default = pitch_break_reinforcement_in(sm)
    out["strip_default_in"] = None if strip_default is None else float(strip_default)
    prof = _mixed_profile(confirmed_selection, shake)
    out["profile"] = prof
    try:
        tie_in = float(system_boundary_tie_in_ft(sm, ss, prof))
        _rp = system_for_profile(prof).resolve_profile(prof)
        profile_words = f"profile={float(_rp['length_in']):g}/{float(_rp['exposure_in']):g}"
    except Exception as exc:  
        return held(MIXED_HOLD_GEOMETRY, f"the shake facet's course profile could not be resolved ({exc})")
    out["tie_in_ft"] = tie_in
    if upper != shake:
        return held(MIXED_HOLD_REVERSE, f"the membrane facet {mem} is ABOVE the shake facet {shake}: the Owner-ruled mixed "
                                        f"assembly is membrane below an up-slope coursed roof, and the reverse is not ruled")
    excl = set(excluded_facets(confirmed_selection))
    bad = [f for f in (shake, mem) if f in excl]
    if bad:
        return held(MIXED_HOLD_EXCLUDED, f"{' and '.join(bad)} {'is' if len(bad) == 1 else 'are'} excluded from this claim, "
                                         f"so no mixed-transition work can be put on {'it' if len(bad) == 1 else 'them'}")
    if (getattr(geom.faces.get(shake), "structure_id", "") or "") != (getattr(geom.faces.get(mem), "structure_id", "") or ""):
        return held(MIXED_HOLD_GEOMETRY, f"{shake} and {mem} are in two different structures")
    if len(ends) != 2:
        return held(MIXED_HOLD_GEOMETRY, "the break does not form one continuous run with two ends")
    za, zb = float(geom.points[ends[0]][2]), float(geom.points[ends[1]][2])
    if abs(za - zb) > SPLICE_LEVEL_TOL_FT:
        return held(MIXED_HOLD_GEOMETRY, f"the break is not level (its ends differ by {abs(za - zb) * 12.0:.2f} in of "
                                         f"elevation); the tie-in and the strip are defined only for a level break")
    if any(str(geom.lines[e].type).upper() == "EAVE" for e in run):
        return held(MIXED_HOLD_GEOMETRY, "a line of the run is typed EAVE, so its starter would already be in the shake "
                                         "facet's own eave scope")
    try:
        pm = float(getattr(geom.faces.get(mem), "pitch", None))
    except (TypeError, ValueError):
        pm = None
    if pm is not None and pm >= MIXED_STEEP_PITCH:
        return held(MIXED_HOLD_STEEP, f"the membrane facet {mem} is {pm:g}/12 — the R2 development restriction (7/12 and "
                                      f"steeper) stays for this work")
    for e in run:
        if e in _transition_facts(confirmed_selection) or _recorded_but_unreadable(confirmed_selection, e):
            fact = _transition_facts(confirmed_selection).get(e)
            words = (f"{fact[0]}{', damaged' if fact[1] else ''}" if fact else "an unreadable answer")
            return held(MIXED_HOLD_METAL, f"a transition-metal answer is recorded on {e} ({words}); the ruled mixed "
                                          f"assembly's metal is its own run (14 in default, 20 in override) and a recorded "
                                          f"answer is never ignored — remove it to compute the mixed transition")
    
    z0 = _mixed_zone(geom, shake, run, ends, 0.0, check_lines=False)
    if "problem" in z0:
        out["ends"] = z0.get("ends") or []
        return held(*z0["problem"])
    out["ends"] = z0["ends"]
    ends_words = ",".join(f"{l}:{t}" for _p, l, t in z0["ends"])
    out["binding"] = _mixed_binding(geom, run, shake, mem, ss, sm, mode, profile_words, ends_words)
    
    rows = _mixed_rows(confirmed_selection) if rows is None else rows
    status, words, ans = _mixed_answer(out, rows.get(out["lead"], []), out["strip_default_in"])
    out["answer"], out["status"], out["answer_words"] = ans, status, words
    if status in MIXED_ANSWER_HOLDS:
        return held(status, {MIXED_HOLD_DISTURBED: f"the estimator recorded that the retained membrane on {mem} WILL be "
                                                   f"disturbed (or is not suitable to remain as the flashing); the shake-only "
                                                   f"assembly assumes it untouched, and a disturbed-membrane treatment is not "
                                                   f"ruled — replace {mem} too, or remove the work at the break",
                             MIXED_HOLD_NOT_RR: f"the estimator recorded that the disturbed shake courses on {shake} are NOT "
                                                f"removed and replaced; detach-and-reset is not implemented",
                             MIXED_HOLD_UNSUITABLE: f"the estimator recorded that the retained shake on {shake} outside the "
                                                    f"three courses is NOT suitable; a full shake replacement is never "
                                                    f"assumed — replace {shake} too, or remove the work at the break"}[status])
    ok = status == MIXED_OK
    a = ans or {}
    metal = float(a["mixed_metal_width_in"]) if ok and "mixed_metal_width_in" in a else MIXED_METAL_DEFAULT_IN
    strip = (float(a["mixed_strip_width_in"]) if ok and "mixed_strip_width_in" in a else out["strip_default_in"])
    membrane_work = mode in (MIXED_BOTH, MIXED_MODBIT_ONLY)
    if membrane_work and (strip is None or tie_in <= 0):
        return held(MIXED_HOLD_GEOMETRY, f"the membrane covering {sm!r} declares no strip width or no tie-in onto {ss!r}")
    shake_depth = tie_in if membrane_work else metal / 12.0
    zs = _mixed_zone(geom, shake, run, ends, shake_depth)
    if "problem" in zs:
        return held(*zs["problem"])
    zones = {"shake": zs}
    if not membrane_work and out["strip_default_in"]:
        
        zones["membrane_check"] = _mixed_zone(geom, mem, run, ends, out["strip_default_in"] / 24.0, check_lines=False,
                                              require_ends=False)
    if membrane_work:
        zm = _mixed_zone(geom, mem, run, ends, strip / 24.0)
        if "problem" in zm:
            return held(*zm["problem"])
        zones["membrane"] = zm
        zh = _mixed_zone(geom, shake, run, ends, strip / 24.0)
        zones["strip_shake"] = zh
        out["tie_in_SF"] = zs["SF"]
        out["strip_SF_membrane"] = zm["SF"]
        out["strip_SF_shake"] = zh["SF"]
        out["strip_width_in"] = float(strip)
        out["strip_source"] = "EXPLICIT" if ok and "mixed_strip_width_in" in a else "DEFAULT"
        if mode == MIXED_MODBIT_ONLY:
            
            
            
            frame = geom.face_frame(shake)
            xs = sorted(float(_pt2(frame, geom.points[p])[0]) for p in ends)
            bx = _clip_half(_clip_half(list(zs["polygon"]), lambda p: p[0] - xs[0]), lambda p: xs[1] - p[0])
            if abs(_poly_area(bx) - zs["SF"]) > _MIXED_AREA_TOL_SF:
                return held(MIXED_HOLD_BAND, f"{shake} widens beyond the run within the three-course band "
                                             f"({zs['SF'] - _poly_area(bx):.4f} SF outside the run's width), which the "
                                             f"existing band mechanics cannot count")
    out["zones"] = zones
    out["metal_width_in"] = float(metal)
    out["metal_source"] = "EXPLICIT" if ok and "mixed_metal_width_in" in a else "DEFAULT"
    out["starter_LF"] = out["metal_LF"] = float(out["LF"])
    return out


def _mixed_shortcut(geom, confirmed_selection) -> bool:
    ""
    if not replaced_face_ids(confirmed_selection):
        return True
    try:
        systems = {_facet_system(str(f), confirmed_selection) for f in geom.faces}
    except Exception:  
        return False
    return len(systems) < 2


def mixed_transition_states(geom, confirmed_selection) -> dict:
    ""


    rows = _mixed_rows(confirmed_selection)
    out: dict = {}
    if not rows and _mixed_shortcut(geom, confirmed_selection):
        return out
    replaced = replaced_face_ids(confirmed_selection)
    for t in active_transitions(geom, confirmed_selection):
        eid = str(t.edge_id)
        if eid in out:
            continue
        fa, fb = str(t.face_a_id), str(t.face_b_id)
        if fa not in replaced and fb not in replaced:
            continue                                     
        if _mixed_pair(confirmed_selection, fa, fb) is None:
            continue
        if convex_geometry(geom, t) is not None:
            continue                                     
        g = mixed_run_geometry(geom, confirmed_selection, t, rows)
        g["reason"] = mixed_reason(g)
        for r in g["run"]:
            out[r] = dict(g, edge_id=r)
    leads = {s["lead"] for s in out.values() if s.get("binding")}
    for eid in sorted(set(rows) - leads, key=str):
        r = rows[eid][0]
        if eid in out:
            why = f"answers for this run are kept on its lead edge {out[eid]['lead']}"
        else:
            why = ("the edge is not a mixed membrane / shake concave break that a replacement reaches (no facet replaced, a "
                   "different covering, convex, a valley, or not detected)")
        st = {"edge_id": eid, "lead": None, "run": [eid], "eligible": False, "orphan": True, "status": MIXED_STALE,
              "hold": None, "mode": None, "binding": r.get("mixed_binding"), "answer": dict(r),
              "reason": (f"Mixed-transition answer on {eid}: it no longer applies — {why}. It is never applied to another "
                         f"edge or condition; remove it on page 2.")}
        out[eid + "#answer" if eid in out else eid] = st
    return out


def mixed_reason(st) -> str:
    ""
    run = "+".join(st.get("run") or [st.get("edge_id")])
    lf = f"{float(st.get('LF') or 0.0):g} LF"
    head = (f"Mixed pitch transition {run} ({lf}) joins {st.get('membrane_face_id')} ({st.get('membrane_system')}) below "
            f"and {st.get('shake_face_id')} ({st.get('shake_system')}) above, {_mixed_mode_words(st.get('mode'))}. ")
    if st.get("hold"):
        return (head + "Its Owner-ruled assembly (MB-01 Q3 / OD-R3-3: the membrane tie-in to the top of the 3rd shake course "
                "and the base-sheet strip where the membrane is replaced; the shake-side starter and transition metal) is "
                f"computed only where it is supported. Here {st['problem']} ({st['hold']}). Nothing was billed for this run; "
                f"each facet's own work is unchanged. Export is held until the condition is resolved or the work touching "
                f"the break is removed.")
    s = st.get("status")
    if s in (None, MIXED_OK):
        return ""
    if s == MIXED_UNANSWERED:
        need = {MIXED_SHAKE_ONLY: f"that the membrane on {st.get('membrane_face_id')} stays untouched and suitable as the "
                                  f"flashing",
                MIXED_MODBIT_ONLY: f"that the disturbed shake courses on {st.get('shake_face_id')} are removed and replaced "
                                   f"and that the retained shake outside them is suitable"}.get(st.get("mode"), "the answer")
        return head + f"Confirm {need} on page 2; nothing is billed for this run until then."
    if s == MIXED_STALE:
        return head + (f"The saved answer {st.get('answer_words') or 'no longer applies'}. Reconfirm it on page 2 (or remove "
                       f"it); nothing is billed for this run until then.")
    if s == MIXED_UNCONFIRMED:
        return head + f"{st.get('answer_words')}: confirm it on page 2 or use the default; nothing is billed until then."
    return head + f"{st.get('answer_words')}. Correct or remove the answer on page 2; nothing is billed for this run until then."


def mixed_transition_edges(geom, confirmed_selection, states=None) -> frozenset:
    ""
    states = mixed_transition_states(geom, confirmed_selection) if states is None else states
    return frozenset(e for e, s in states.items() if s.get("eligible"))


def pitch_break_zone(geom, face_id, edge_ids, depth_ft):
    ""

    try:
        pts: dict = {}
        for e in edge_ids:
            path = geom.lines[str(e)].path
            for p in (path[0], path[-1]):
                pts[p] = pts.get(p, 0) + 1
        ends = sorted((p for p, k in pts.items() if k == 1), key=str)
        if len(ends) != 2:
            return None
        z = _mixed_zone(geom, str(face_id), [str(e) for e in edge_ids], tuple(ends), float(depth_ft), check_lines=False,
                        require_ends=False)
        return z.get("polygon")
    except Exception:  
        return None


def mixed_hold_record(st) -> dict:
    ""
    return {"edge_id": st["edge_id"], "face_a_id": st["face_a_id"],
            "system_a": st["shake_system"] if st["face_a_id"] == st["shake_face_id"] else st["membrane_system"],
            "face_b_id": st["face_b_id"],
            "system_b": st["shake_system"] if st["face_b_id"] == st["shake_face_id"] else st["membrane_system"],
            "kind": TRANSITION_HOLD_BOUNDARY, "reason": st["reason"] or mixed_reason(st), "hold": st["hold"],
            "mode": st["mode"], "edge_total_LF": float(st["edge_LF"].get(st["edge_id"], st["LF"])),
            "lead": st["lead"], "run": list(st["run"]),
            "binding": st["binding"] if st["hold"] in MIXED_ANSWER_HOLDS else None}


def _ordinary_active(geom, confirmed_selection, released=None) -> list:
    ""

    act = active_transitions(geom, confirmed_selection)
    released = convex_overlap_released(geom, confirmed_selection) if released is None else released
    return [t for t in act if str(t.edge_id) not in released] if released else act


def release_mode(geom, confirmed_selection, transition) -> str:
    ""

    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    if not _one_sided(confirmed_selection, fa, fb):
        return SPLICE_BOTH
    replaced = replaced_face_ids(confirmed_selection)
    ret = fb if fa in replaced else fa
    try:
        return SPLICE_LOWER if upper_face_id(geom, transition) == ret else SPLICE_UPPER
    except ValueError:
        return SPLICE_LOWER


def supported_active_transitions(geom, confirmed_selection) -> list:
    ""
    held = held_transitions(geom, confirmed_selection)
    return [t for t in active_transitions(geom, confirmed_selection) if str(t.edge_id) not in held]


def _band_profile_for_face(face_id, confirmed_selection, shake_measurements):
    ""


    if system_for_profile(shake_measurements).system_id == _facet_system(face_id, confirmed_selection):
        return shake_measurements
    return geometry_profile_for_facet(face_id, confirmed_selection, claim_geometry_profile(confirmed_selection))





def _rise_above_edge(geom, transition, face_id: str) -> float:
    ""



    return rise_above_edge(geom, transition.edge_id, face_id)


def upper_face_id(geom, transition) -> str:
    ""







    ra = _rise_above_edge(geom, transition, transition.face_a_id)
    rb = _rise_above_edge(geom, transition, transition.face_b_id)
    if ra <= 0.0 and rb <= 0.0:
        raise ValueError(f"transition {transition.edge_id}: neither facet rises above the shared edge "
                         f"(a ridge, not a pitch transition) — refusing to pick an upper slope")
    if ra == rb:
        raise ValueError(f"transition {transition.edge_id}: both facets rise equally above the edge — "
                         f"no upper slope to name")
    return str(transition.face_a_id if ra > rb else transition.face_b_id)


def transition_band_for_face(geom, transition, face_id: str,
                             shake_measurements: Optional[Mapping[str, object]] = None) -> Mapping[str, object]:
    ""



















    frame = geom.face_frame(face_id)
    line = geom.lines[transition.edge_id]
    a = frame(geom.points[line.path[0]])
    b = frame(geom.points[line.path[-1]])

    edge_y = (float(a[1]) + float(b[1])) / 2.0
    x_lo, x_hi = sorted((float(a[0]), float(b[0])))

    if face_id not in (transition.face_a_id, transition.face_b_id):
        raise ValueError(f"{face_id} is not a facet of transition {transition.edge_id}")
    is_upper = str(face_id) == upper_face_id(geom, transition)

    
    system = system_for_profile(shake_measurements)
    prof = system.resolve_profile(shake_measurements)
    course_ft = float(prof["exposure_in"]) / 12.0

    if is_upper:
        
        band = {"x0": x_lo, "x1": x_hi, "y0": edge_y, "y1": edge_y + course_top_ft(system.system_id, shake_measurements),
                "side": UPPER}
    else:
        
        band = {"x0": x_lo, "x1": x_hi, "y0": edge_y - LOWER_BAND_COURSES * course_ft,
                "y1": edge_y, "side": LOWER}
    band["edge_id"] = transition.edge_id
    band["face_id"] = face_id
    band["edge_total_LF"] = float(transition.edge_total_LF)
    band["course_ft"] = course_ft
    return band


def system_boundary_band_for_face(geom, face_id: str, line_id: str, edge_total_LF: float,
                                  extent_ft: float,
                                  shake_measurements: Optional[Mapping[str, object]] = None) -> Mapping[str, object]:
    ""

























    frame = geom.face_frame(str(face_id))
    line = geom.lines[str(line_id)]
    a = frame(geom.points[line.path[0]])
    b = frame(geom.points[line.path[-1]])
    edge_y = (float(a[1]) + float(b[1])) / 2.0
    x_lo, x_hi = sorted((float(a[0]), float(b[0])))
    system = system_for_profile(shake_measurements)
    prof = system.resolve_profile(shake_measurements)
    return {"x0": x_lo, "x1": x_hi, "y0": edge_y, "y1": edge_y + float(extent_ft), "side": UPPER,
            "edge_id": str(line_id), "face_id": str(face_id),
            "edge_total_LF": float(edge_total_LF), "course_ft": float(prof["exposure_in"]) / 12.0}


def transition_bands_by_face(geom, confirmed_selection,
                             shake_measurements: Optional[Mapping[str, object]] = None) -> dict:
    ""
























    bands: dict = {}
    metal = transition_metal_facts(confirmed_selection)
    replaced = replaced_face_ids(confirmed_selection)
    _mixed = mixed_transition_edges(geom, confirmed_selection)   
    for transition in supported_active_transitions(geom, confirmed_selection):
        if str(transition.edge_id) in _mixed:
            continue                                        
        membrane = metal.get(str(transition.edge_id)) == METAL_MEMBRANE
        for face_id in (transition.face_a_id, transition.face_b_id):
            if str(face_id) in replaced:
                continue                                    
            
            
            
            
            if _released_splice_face(transition, face_id, confirmed_selection, replaced):
                continue
            
            
            
            if not declares_course_top_ft(_facet_system(face_id, confirmed_selection)):
                raise RuntimeError(f"FRAME: a coursed transition band was requested for {face_id} at "
                                   f"{transition.edge_id}, whose covering declares no course geometry (MB-01b S1 guard)")
            band = transition_band_for_face(geom, transition, face_id,
                                            _band_profile_for_face(face_id, confirmed_selection, shake_measurements))
            if membrane and band["side"] == LOWER:
                continue                                    
            bands.setdefault(face_id, []).append(band)
    return bands


def _released_splice_face(transition, face_id, confirmed_selection, replaced) -> bool:
    ""

    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    if (fa in replaced) == (fb in replaced) or str(face_id) in replaced:
        return False
    sa = _facet_system(fa, confirmed_selection)
    return (sa == _facet_system(fb, confirmed_selection) and not declares_course_top_ft(sa)
            and bool(declares_pitch_break_reinforcement(sa)))


def engine_bands(bands: Sequence[Mapping[str, object]]) -> List[Mapping[str, float]]:
    ""
    return [{"x0": float(b["x0"]), "x1": float(b["x1"]), "y0": float(b["y0"]), "y1": float(b["y1"])}
            for b in (bands or [])]
