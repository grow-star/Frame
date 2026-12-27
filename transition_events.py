#!/usr/bin/env python3
"""
TRANSITION REPAIR EVENTS (Path B) — additive
============================================
Authority: docs/Wood_Shake_Spec_Amendment_Transition_Repair_Events_v0_1.md

Path A (passive, ≥95% sweep) is UNCHANGED and lives in module2_scope_expansion.
This module adds only what Path B needs:

  1. THE GATE, ENFORCED AT THE DATA LAYER (§2). v91: every row records WHAT IS AT the transition —
     `metal`, one of module2_scope_expansion.TRANSITION_METAL_VALUES. A transition becomes a repair
     event only when metal == EXPOSED and `damaged` is True. The UI gate is not the enforcement point —
     this is. An unknown metal value, `damaged` asserted on anything but EXPOSED (concealed metal cannot
     have been struck by hail), a legacy `exposed` flag that contradicts `metal`, or two rows that
     disagree about one edge are INCOHERENT: the row records nothing and creates no event, whatever the
     payload says. A legacy row (v81-v90 writer, no `metal`) with exposed=True reads as EXPOSED — it
     asserted exposed metal (Joseph 2026-10-25); a legacy row without exposed=True records nothing.

  2. THE BAND GEOMETRY (§3), per CSSB Figure 10:
       UPPER slope: THREE COURSES up-slope from the shared edge, to the TOP of the 3rd course —
                    the profile's own package's course_top_ft (FRAME v105.4, via the registry; wood shake:
                    (2 x exposure + length) / 12); 44 in at
                    the 24 in / 10 in defaults (v90, Joseph 2026-10-17; was a fixed 36 in CSSB 914 mm
                    strip). You cannot install the tie-in beneath courses you have not lifted.
       LOWER slope: ONE (1) COURSE down-slope — a course-lap requirement, specified in courses and
                    therefore read off the slope's own course grid (exposure), not in inches.
     The band runs the full edge_total_LF and is carved on BOTH facets sharing the edge.

The DETECTOR IS UNTOUCHED: this module never creates, moves, or re-lengths a transition. It only
consumes an already-detected one (transition_enumerator.confirmed_transitions) that the user SELECTED.
`edge_total_LF` is geometric truth and is never user-edited — which is what structurally kills any
double-count or length ambiguity.
"""

from __future__ import annotations

import dataclasses   # FRAME MB-01b R3a r1 (N15): the enumerator memo's content key
import hashlib       # FRAME MB-01b R3a r1 (N15)
from typing import List, Mapping, Optional, Sequence

from roof_systems import course_top_ft, system_for_profile   # FRAME v105.4: the profile's OWN package answers (no package import)
from roof_systems import claim_geometry_profile, geometry_profile_for_facet   # FRAME ARC-06a (B1): per-facet sweep
from roof_systems import unlabelled_profile_owner             # FRAME ARC-06a (B1)
from roof_systems import declares_course_top_ft   # FRAME MB-01a r1: per-facet transition authority
from roof_systems import declares_pitch_break_reinforcement, pitch_break_reinforcement_in   # FRAME MB-01b S1
from roof_systems import excluded_facets   # FRAME MB-01b R3a-OS r1: an excluded retained facet takes no splice work
from roof_systems import system_boundary_tie_in_ft   # FRAME MB-01b R3c r1: THE tie-in extent (the mixed run, §1j)
from scope_contract import (CAP_THRESHOLD,   # FRAME v106.5: THE ONE continuous-metal rule — this module held a
                            METAL_EXPOSED, METAL_MEMBRANE,   # copy of a package's constant and said so in a comment
                            METAL_NONE, METAL_UNKNOWN,       # FRAME MB-01b S1: the answers the S1 release reads
                            TRANSITION_METAL_VALUES)   # FRAME v100: the contract's core home (was module2_scope_expansion)
from transition_enumerator import confirmed_transitions as _enumerator_confirmed_transitions
from transition_enumerator import transition_contact_readings, rise_above_edge
from transition_enumerator import enumerate_transition_candidates as _enumerator_candidates   # FRAME MB-01b R3a r1 (read-only)

# FRAME MB-01b R3a r1 (BLD-R3a-r1-N15, performance): the hold authority now runs on every claim and the convex reader, the
# width states and the page-2 echo each read the detected transitions, so one assembly asked the frozen enumerator the same
# question up to five times, and page 2 recomputes the same roof on every change. The enumerator's two answers are memoized
# here, keyed by the geometry's CONTENT (a SHA-256 over the repr of the frozen EagleViewGeometry's fields — points, lines,
# faces, valley lengths; any other object is keyed by identity and held so its id can never be reused), for the last few
# geometries. The answers are the enumerator's own, unchanged (its TransitionCandidates are frozen); every caller receives
# a fresh list.
_ENUMERATOR_MEMO = []        # [(key, geom, which, tuple(result))], most recent last


def _geometry_key(geom):
    try:
        if dataclasses.is_dataclass(geom) and not isinstance(geom, type):
            body = repr(tuple(getattr(geom, f.name) for f in dataclasses.fields(geom)))
            return ("content", hashlib.sha256(body.encode("utf-8")).hexdigest())
    except Exception:  # noqa: BLE001 — an unreadable geometry is keyed by identity instead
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
    """transition_enumerator.confirmed_transitions(geom), memoized per geometry content (R3a r1 N15)."""
    return _memo_enumerator("confirmed", geom, _enumerator_confirmed_transitions)


def enumerate_transition_candidates(geom):
    """transition_enumerator.enumerate_transition_candidates(geom), memoized per geometry content (R3a r1 N15)."""
    return _memo_enumerator("candidates", geom, _enumerator_candidates)

UPPER_BAND_FT = 3.0        # RETIRED v90 — NOT READ. Was the CSSB 914 mm (36 in) strip. The upper band is now
                           # geometry_core.three_course_extent_ft() (Joseph 2026-10-17: top of the 3rd course).
LOWER_BAND_COURSES = 1     # one course down-slope (course-lap requirement)

UPPER = "UPPER"
LOWER = "LOWER"


# ---------------------------------------------------------------------------
# 1. The gate (data layer — the real enforcement point)
# ---------------------------------------------------------------------------
def _validated_row(data: Mapping[str, object]):
    """(metal, damaged) for ONE coherent row, or None when the row records nothing."""
    damaged = data.get("damaged") is True                 # a non-True value is never a damage assertion
    legacy_exposed = data.get("exposed")
    raw = data.get("metal")
    if raw not in (None, ""):
        metal = raw if isinstance(raw, str) else None
        if metal not in TRANSITION_METAL_VALUES:          # exact match — "exposed", "STEEL", 1 ... rejected
            return None
        if legacy_exposed is True and metal != METAL_EXPOSED:
            return None                                   # says exposed AND says something else
        if legacy_exposed is False and metal == METAL_EXPOSED:
            return None
    elif legacy_exposed is True:
        metal = METAL_EXPOSED                             # v81-v90 row: it asserted exposed metal
    else:
        return None                                       # never answered -> nothing recorded
    if damaged and metal != METAL_EXPOSED:
        return None                                       # damage to metal that is concealed / absent / membrane / unknown
    return metal, damaged


def _row_asserts_something(data: Mapping[str, object]) -> bool:
    return data.get("metal") not in (None, "") or data.get("exposed") is True or data.get("damaged") is True


def _transition_facts(confirmed_selection: Mapping[str, object]) -> dict:
    """{edge_id: (metal, damaged)} — the ONE reading of the payload rows that both the gate
    (selected_transition_repairs) and the emission (transition_metal_facts) use.

    A row that asserts something and fails validation is INCOHERENT and poisons its edge: that edge then
    records nothing and creates no event, even if another row for it looks valid. Two coherent rows that
    disagree about one edge poison it the same way. A row that asserts nothing is simply unanswered.
    Order of first appearance is preserved."""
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
    """{edge_id: metal} for every transition whose material the user recorded (validated). An edge that
    is absent here was never answered — the emission treats that as v90 (Joseph 2026-10-25)."""
    return {eid: fact[0] for eid, fact in _transition_facts(confirmed_selection).items()}


def selected_transition_repairs(confirmed_selection: Mapping[str, object]) -> tuple:
    """Edge ids the user confirmed as repair events.

    BOTH are required (spec §2, v91 shape):
        metal   == EXPOSED -> the flashing is visible metal, not concealed under the courses
        damaged is True    -> that metal has storm damage

    Anything else — any other metal, damaged False, either absent, a non-True value, or an incoherent
    row — yields NO repair event. This is deliberate: asserting damaged transition flashing is a CLAIM
    that goes into a document an adjuster and an appraiser will read, so it cannot be created by
    accident, and it cannot be smuggled in through the payload either. A recorded fact that is NOT a
    damage claim (CONCEALED, NONE, MEMBRANE, UNKNOWN, or EXPOSED undamaged) creates no event; it only
    changes what a transition emits if it fires by Path A.
    """
    return tuple(eid for eid, (metal, damaged) in _transition_facts(confirmed_selection).items()
                 if metal == METAL_EXPOSED and damaged)


def selected_transitions(geom, confirmed_selection) -> list:
    """The DETECTED transitions the user selected. A selection naming an edge the detector did not
    return is ignored — the user can only ever select something the three-condition test found."""
    wanted = set(selected_transition_repairs(confirmed_selection))
    if not wanted:
        return []
    return [t for t in confirmed_transitions(geom) if t.edge_id in wanted]


# ---------------------------------------------------------------------------
# 1b. PATH A — the passive >=95% rule, now actually LIVE (Build 2b)
# ---------------------------------------------------------------------------


def transition_contact_lf(geom, transition, selected_valley_ids, confirmed_selection=None) -> float:
    """Affected-area contact along this transition, from OTHER repairs (the selected valleys).

    Read on BOTH facets and the LARGER taken: the flashing is a single continuous piece spanning
    the edge, so if the repair sweeps its full length on either slope, that flashing is torn out.
    (On Yager's L33 this is 100% on V and 0% on P — the metal is still gone.)

    FRAME ARC-06a (B1): with `confirmed_selection`, each facet's sweep is read with THAT facet's own profile
    (roof_systems.geometry_profile_for_facet) — never wood shake's fan on a membrane facet. Without it (a caller
    that has no selection), the old call, byte-identical.
    """
    _pff = None
    if confirmed_selection is not None:
        _claim = claim_geometry_profile(confirmed_selection)
        _owner = unlabelled_profile_owner()

        def _pff(fid):
            # A facet of the package that owns UNLABELLED profiles (the package this reading was written for) keeps
            # the EXACT pre-ARC-06a call — no profile, so that package resolves its own defaults — because this
            # reading has never used the claim's measured profile and changing that is not B1 (it would move Path-A
            # transitions on every measured claim; disclosed as an adjacent finding). Any OTHER package's facet is
            # read with its own profile: wood shake's fan is never run on a membrane facet.
            # The facet's system is read off its own profile (geometry_profile_for_facet — the ONE facet authority,
            # system_for_facet, inside it), so this module adds no resolution path of its own.
            _prof = geometry_profile_for_facet(fid, confirmed_selection, _claim)
            if _prof.get("system_id") == _owner:
                return None
            return _prof
    readings = transition_contact_readings(
        geom, transition, selected_valley_ids=[str(v) for v in (selected_valley_ids or ())], profile_for_face=_pff)
    return max([float(r["contact_LF"]) for r in readings] or [0.0])


def path_a_transitions(geom, confirmed_selection) -> list:
    """Detected transitions the selected repairs sweep to >=95% of edge_total_LF.

    THE BUG THIS FIXES (Build 2b): module2_assembly always built M1Interface(transitions=[]), so the
    >=95% rule — designed, specified and believed live — had NEVER ONCE RUN on a real roof. Yager's
    L33 is swept 100% by the standard confirmed repair and was being silently dropped.

    The rule itself is unchanged; it is simply evaluated now.
    """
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


# ---------------------------------------------------------------------------
# 1c. PATH R — a REPLACED slope carries its transition (v92)
#     (NOT "Path C": module2_assembly already calls the full-slope-replacement scope path "PATH C" (v61).)
# ---------------------------------------------------------------------------
def replaced_face_ids(confirmed_selection: Mapping[str, object]) -> frozenset:
    """The facets marked for full replacement — the same set module2_assembly builds from
    `replaced_facets` (rows are {face_id} mappings, or bare ids as the seam accepts them)."""
    out = set()
    for it in (confirmed_selection.get("replaced_facets", ()) or ()):
        out.add(str(it["face_id"]) if isinstance(it, Mapping) else str(it))
    return frozenset(out)


def path_r_transitions(geom, confirmed_selection) -> list:
    """Detected transitions with AT LEAST ONE facet in `replaced_facets`.

    A slope being torn off takes its transition detail with it, and you cannot install underlayment
    beneath courses you have not lifted. Like Path A the trigger is CONSEQUENTIAL — no damage assertion is
    involved. Reads `replaced_facets` ONLY: a facet cannot be both replaced and repaired (module2_assembly
    enforces that at the data layer), so Path R can never reach a repaired facet through this set.
    Candidates come from confirmed_transitions(geom), the same source path_a_transitions uses."""
    replaced = replaced_face_ids(confirmed_selection)
    if not replaced:
        return []
    return [t for t in confirmed_transitions(geom)
            if str(t.face_a_id) in replaced or str(t.face_b_id) in replaced]


def active_transitions(geom, confirmed_selection) -> list:
    """Every transition that fires, by ANY path, each appearing exactly ONCE.

    Path A (passive):  the repair swept >=95% of it — the flashing was torn out (consequential).
    Path B (active):   the user asserted EXPOSED metal + damaged — the flashing IS the damage (trigger).
    Path R (replaced): one of its facets is fully replaced — the tear-off takes it (consequential, v92).

    De-duplication is structural: keyed by edge_id, so a transition satisfying A, B and R appears ONCE here
    and the assembly builds ONE Transition for it — it can only ever produce one line of each kind.
    """
    by_id = {}
    for t in path_a_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    for t in selected_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    for t in path_r_transitions(geom, confirmed_selection):
        by_id[t.edge_id] = t
    return [by_id[k] for k in sorted(by_id)]


def transition_paths(geom, confirmed_selection) -> dict:
    """{edge_id: frozenset of "A" / "B" / "R"} for every ACTIVE transition — the ONE reading of which
    paths fired, so nothing downstream re-derives membership."""
    a = {t.edge_id for t in path_a_transitions(geom, confirmed_selection)}
    b = {t.edge_id for t in selected_transitions(geom, confirmed_selection)}
    r = {t.edge_id for t in path_r_transitions(geom, confirmed_selection)}
    return {eid: frozenset(p for p, s in (("A", a), ("B", b), ("R", r)) if eid in s)
            for eid in sorted(a | b | r)}


def trigger_token(paths) -> str:
    """The UI token for a set of fired paths. "BOTH" = consequential (A or R) AND asserted (B) — still ONE
    line of each kind; "PATH_A" wins over "PATH_R" when both apply (the sweep is the stronger statement,
    and it is what keeps an unanswered flashing line); "" = not active."""
    ps = set(paths or ())
    if "B" in ps and ps & {"A", "R"}:
        return "BOTH"
    if "A" in ps:
        return "PATH_A"
    if "R" in ps:
        return "PATH_R"
    return "PATH_B" if "B" in ps else ""


def transition_trigger(geom, confirmed_selection, edge_id) -> str:
    """"PATH_A" | "PATH_B" | "PATH_R" | "BOTH" | "" — which path put this transition in scope. UI-facing."""
    return trigger_token(transition_paths(geom, confirmed_selection).get(str(edge_id), ()))


# ---------------------------------------------------------------------------
# 1d. FRAME MB-01a r1 — WHICH TRANSITIONS THIS ENGINE MAY COMPUTE (MB01-F01 / G01, G06)
# ---------------------------------------------------------------------------
# THE ONE AUTHORITY for "can this pitch transition be computed with the transition geometry that exists?". Every
# reader asks it: the band producer below (engine AND diagram), module2_assembly's receipts and roof-level expansion,
# and workbench_diagram_data's unsupported list. No reader re-derives it.
#
# The transition geometry in this module is COURSED geometry — three courses up to the top of the 3rd course, one
# course down (CSSB Figure 10), TRANSITION_FLASH and transition IWS. Until MB-01a it was resolved from the CLAIM-LEVEL
# profile, which on an all-membrane project resolves to the unlabelled-profile claimant (wood shake): a MODBIT facet
# then received a wood-shake course band, billed as membrane squares on a facet nobody was replacing (MB01-F01:
# FX-E F11 replaced -> 177.21 SF instead of 118.06 SF), and a MODBIT<->shake pitch break raised for the WHOLE claim.
#
# The rule is now PER FACET and it is a REGISTRY fact, never a package name: a transition is computed only when BOTH of
# its facets carry ONE roof system and that system declares course geometry (roof_systems.declares_course_top_ft —
# the same membership test the system-boundary band already uses). Anything else is HELD, by name, per edge:
#   * one non-coursed system on both sides (MODBIT<->MODBIT): the Owner's approved MODBIT treatment (Q3, 2026-11-25:
#     an 18 in base-sheet reinforcement strip, normal courses continuing over it) is not implemented until MB-01b, so
#     nothing is billed for the edge — no band on either facet, no flashing, no underlayment — and export is held;
#   * two systems (MODBIT<->wood shake, a non-valley pitch break): ONE physical SYSTEM BOUNDARY whose approved tie-in
#     (Q3) is likewise MB-01b's; held the same way, per edge, instead of refusing the whole claim.
# A held transition carves NOTHING on either facet. Its facets' own independently computed work (a replacement's
# field, another valley, an appurtenance) is untouched. An edge that no path activates is never held: two pitches
# meeting is not work.
#
# The VALLEY-typed system boundary (module2_assembly._system_boundary_*) is a different, supported workflow and is not
# read or changed here.
TRANSITION_HOLD_UNSUPPORTED = "PACKAGE_REFUSED"    # one non-coursed system on both facets
TRANSITION_HOLD_BOUNDARY = "SYSTEM_BOUNDARY"       # the two facets carry different roof systems


def _facet_system(face_id, confirmed_selection):
    """The roof system a facet carries, read off its OWN geometry profile (roof_systems.geometry_profile_for_facet —
    system_for_facet, the one facet authority, inside it), exactly as the per-facet sweep above reads it: this module
    adds no resolution path of its own."""
    return geometry_profile_for_facet(str(face_id), confirmed_selection,
                                      claim_geometry_profile(confirmed_selection)).get("system_id")


# ---------------------------------------------------------------------------
# 1e. FRAME MB-01b S1 — THE ONE NON-COURSED RELEASE (Owner field ruling MB-01 Q3; Owner category ruling 2026-11-25)
# ---------------------------------------------------------------------------
# A pitch break between two facets of ONE non-coursed system is computed — no longer held — only when ALL of these hold:
#   * that system DECLARES a pitch-break reinforcement (roof_systems.declares_pitch_break_reinforcement — a registry fact,
#     never a package name); the package then bills its own strip from the transition core hands it;
#   * BOTH facets are in `replaced_facets` (Owner Q3 is a both-sides assembly; how far new work runs onto a RETAINED
#     facet is not ruled — D-2 — so a one-sided, retained or excluded neighbour stays held);
#   * the edge's recorded transition-metal answer is absent, NONE or MEMBRANE. A recorded UNKNOWN is the user saying "not
#     sure" — it is NOT evidence of no metal and stays held by name (Director condition, 2026-11-25). EXPOSED (damaged or
#     not) and CONCEALED assert metal the approved assembly does not have, so they stay held, named, as does every
#     Path-B damage event (which requires EXPOSED). A row for this edge that asserts something but could not be read
#     (_transition_facts poisons it) also stays held: an unreadable answer is never read as an absent one.
# Nothing else is released: a mixed boundary, a valley, a coursed break (already computed) and a system that declares no
# reinforcement keep exactly their MB-01a outcome.
S1_RELEASE_METAL = (None, METAL_NONE, METAL_MEMBRANE)


def _recorded_but_unreadable(confirmed_selection, edge_id) -> bool:
    """True when a transition_repairs row names this edge and asserts something, yet no validated fact survived for it
    (an incoherent or conflicting answer — _transition_facts poisons the edge)."""
    if str(edge_id) in _transition_facts(confirmed_selection):
        return False
    for row in (confirmed_selection.get("transition_repairs", ()) or ()):
        data = dict(row) if not isinstance(row, dict) else row
        if str(data.get("edge_id") or "") == str(edge_id) and _row_asserts_something(data):
            return True
    return False


def _non_coursed_hold_reason(confirmed_selection, transition, fa, fb, system_id, geom=None):
    """None when the S1 release applies to this same-system, non-coursed pitch break; otherwise the refusal sentence that
    names the actual unresolved condition (or the MB-01a sentence, verbatim, for a system that declares no strip).
    FRAME MB-01b R3a-OS r1: with `geom`, a break with exactly ONE replaced facet passes the transition-metal checks below
    exactly as a both-replaced break does, and then returns None (the one-sided splice reader, §1h, decides it); without
    `geom` (a caller that has no geometry) it keeps the D-2 sentence."""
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
    # FRAME MB-01b R3a-OS r1 (Owner OD-R3-1L, 2026-11-29): the strip is SANDWICHED between the installed base sheet and the
    # cap sheet — never under the base sheet. This lead used to say "normal courses continuing over it", which read as the
    # base sheet running over the strip; it now states the binding layer order.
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
    """None when this transition is computed — by the existing coursed transition geometry, or (FRAME MB-01b S1) by its
    non-coursed system's declared pitch-break reinforcement under the release in §1e; otherwise a hold record
    {edge_id, face_a_id, system_a, face_b_id, system_b, kind, reason} — kind TRANSITION_HOLD_UNSUPPORTED or
    TRANSITION_HOLD_BOUNDARY. Reads only the facets' own systems (_facet_system), the registry's course-geometry and
    reinforcement declarations, `replaced_facets` and the edge's recorded transition-metal answer."""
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
                return one_sided_splice_hold(geom, confirmed_selection, transition, sa)   # FRAME MB-01b R3a-OS r1 (§1h)
            return None                                   # FRAME MB-01b S1: released; the package bills its strip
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
    """{edge_id: hold record} for every ACTIVE transition (any path) that transition_hold refuses. Empty on every claim
    whose active transitions all join two facets of one coursed system — every single-covering wood-shake claim.

    FRAME MB-01b R3a r1 (DIR-R3-CONVEX-01 / PRE-R3-F2 / QA-S1-O1): also every AFFECTED CONVEX pitch break that involves a
    covering with no course geometry (convex_transition_holds, §1f) — held by name, never computed. A detected (pitched)
    convex break that would otherwise reach transition_hold takes the convex hold instead, so it can never be released as
    the concave S1 strip; a flat-to-falling-steep convex break is not a detected transition at all and is added here. One
    record per edge. A claim with no such edge returns exactly the MB-01a / S1 dict."""
    out = {}
    convex = convex_transition_holds(geom, confirmed_selection)
    mixed = mixed_transition_states(geom, confirmed_selection)   # FRAME MB-01b R3c r1: the mixed run's own receipt (§1j)
    for t in _ordinary_active(geom, confirmed_selection):    # FRAME MB-01b R3b r1: a released convex run is not held
        eid = str(t.edge_id)
        if eid in convex:
            out[eid] = convex[eid]
            continue
        ms = mixed.get(eid)
        if ms is not None and ms.get("eligible"):
            if ms.get("hold"):                                   # FRAME MB-01b R3c r1: held by its own named code
                out[eid] = mixed_hold_record(ms)
            continue                                             # released or pending: decided by the assembly (§1j)
        rec = transition_hold(confirmed_selection, t, geom)      # FRAME MB-01b R3a-OS r1: geometry for the one-sided reader
        if rec is not None:
            out[eid] = rec
    for eid, rec in convex.items():
        out.setdefault(eid, rec)
    return out


# ---------------------------------------------------------------------------
# 1f. FRAME MB-01b R3a r1 — THE CONVEX READER AND ITS PROTECTIVE HOLD (Owner build authorization 2026-11-28, §2.2)
# ---------------------------------------------------------------------------
# A CONVEX pitch break is one where the upper surface breaks OVER onto a steeper surface falling away below it: a flat facet
# whose steeper neighbour falls away (the three down-slope sides of FX-E F11), or two pitched facets falling the same way
# with the SHALLOWER one on top (a gambrel). It is recognised HERE, separately from the coursed detector, which is not
# changed: the enumerator's pairs and its own frozen two-condition / falls-agree answers are read, never re-decided —
#   * flat facet + steeper facet, pitch difference and shallow edge (two_condition) true, and NOT the flat-to-rising
#     transition the detector confirms (true_transition False): the steeper facet falls away -> FLAT_TO_FALLING_STEEP;
#   * two pitched facets the detector confirms (falls agree), the upper one (rising further above the shared edge — the
#     enumerator's one rise measurement) SHALLOWER than the lower one -> PITCHED_CONVEX. Upper steeper is the ordinary
#     concave break (S1), untouched; equal rise has no upper slope and is not classified.
# Everything else is not a convex transition and is never read here: falls disagreeing (ridge, hip, valley-like), the same
# pitch, a steep edge, a valley-typed line (the enumerator never offers one), a line that is not shared by exactly two
# roof facets (a wall, a parapet, an eave).
#
# THE HOLD. Owner OD-R3-2 (28 Nov 2026): a convex MODBIT break needs no separate centred reinforcement strip — its 12 in base
# and 18 in cap directional overlaps ARE the reinforcement — and that calculation is a later, separately authorized stage
# (R3b); one-sided and mixed convex breaks are not ruled. So R3a r1 bills NOTHING for a convex break and adds no strip: an
# AFFECTED convex break (any of the three paths — a facet replaced (R), a valley repair sweeping it (A), a recorded
# exposed + damaged answer (B)) whose two facets do not both carry one COURSED covering is held by name,
# CONVEX_TRANSITION_UNRULED, one record per edge, kind PACKAGE_REFUSED (one non-coursed system on both facets) or
# SYSTEM_BOUNDARY (two systems) — the existing vocabulary, so the one export gate and its words are unchanged. A convex break
# between two facets of one coursed covering (all wood shake) is NOT held: its existing behaviour is preserved exactly.
CONVEX_TRANSITION_HOLD = "CONVEX_TRANSITION_UNRULED"
CONVEX_FLAT = "FLAT_TO_FALLING_STEEP"
CONVEX_PITCHED = "PITCHED_CONVEX"
_FLAT_FALL_TOL = 1e-9          # the enumerator's own flat-fall tolerance (transition_enumerator._FLAT_FALL_TOL)


def _fall_flat(f) -> bool:
    return (float(f[0]) ** 2 + float(f[1]) ** 2) ** 0.5 < _FLAT_FALL_TOL


def convex_geometry(geom, candidate):
    """CONVEX_FLAT / CONVEX_PITCHED for a convex pitch break, else None. Reads the enumerator's candidate (its frozen
    two_condition / true_transition and fall vectors) and the enumerator's one rise measurement; decides nothing the
    coursed detector decides."""
    if not candidate.two_condition:
        return None
    flat_a, flat_b = _fall_flat(candidate.fA), _fall_flat(candidate.fB)
    if flat_a and flat_b:
        return None
    if flat_a or flat_b:
        # the flat-facet rule already confirmed the flat-to-RISING case (true_transition); the other one falls away
        return None if candidate.true_transition else CONVEX_FLAT
    if not candidate.true_transition:
        return None                                     # the falls disagree: a ridge, hip or valley-like line
    ra = rise_above_edge(geom, candidate.edge_id, candidate.face_a_id)
    rb = rise_above_edge(geom, candidate.edge_id, candidate.face_b_id)
    if ra == rb:
        return None                                     # no upper slope to name
    upper, lower = (candidate.pA, candidate.pB) if ra > rb else (candidate.pB, candidate.pA)
    return CONVEX_PITCHED if float(upper) < float(lower) else None


def _convex_paths(geom, confirmed_selection, candidate) -> frozenset:
    """The paths that would put this convex break in scope — the SAME three the active transitions use (A: a selected
    valley repair sweeps >= 95 % of it; B: a recorded EXPOSED + damaged answer for it; R: one of its facets replaced)."""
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
    """{edge_id: hold record} for every AFFECTED convex pitch break whose two facets do not both carry one coursed covering
    (see the banner above). The record has the transition_hold shape plus `hold` (CONVEX_TRANSITION_HOLD), `geometry`
    (CONVEX_FLAT / CONVEX_PITCHED) and `paths`. Empty on every claim with no such edge."""
    out = {}
    if not (replaced_face_ids(confirmed_selection) or selected_transition_repairs(confirmed_selection)
            or (confirmed_selection.get("selected_valley_ids", ()) or ())):
        return out                                      # N15: no path (R / B / A) can fire on any edge — nothing to hold
    try:                                                # N15 shortcut: one coursed covering on EVERY facet -> nothing to hold
        systems = {_facet_system(str(f), confirmed_selection) for f in geom.faces}
    except Exception:  # noqa: BLE001 — a facet the claim cannot resolve: no shortcut; the full per-edge reading below decides
        systems = None
    if systems is not None and len(systems) == 1 and declares_course_top_ft(next(iter(systems))):
        return out
    overlap = None          # FRAME MB-01b R3b r1: the overlap states, read once when a convex break first needs them
    for c in enumerate_transition_candidates(geom):
        fa, fb = str(c.face_a_id), str(c.face_b_id)
        sa = _facet_system(fa, confirmed_selection)
        sb = _facet_system(fb, confirmed_selection)
        if sa == sb and declares_course_top_ft(sa):
            continue                                    # one coursed covering on both facets: unchanged
        cls = convex_geometry(geom, c)
        if cls is None:
            continue
        paths = _convex_paths(geom, confirmed_selection, c)
        if not paths:
            continue                                    # two pitches meeting is not work
        eid = str(c.edge_id)
        # FRAME MB-01b R3b r1 (§1i): a convex run in the bounded overlap rule's reach (both facets replaced, one non-coursed
        # covering declaring a reinforcement) is decided by convex_overlap_states — released (not held) or held by its own
        # named code. Every other affected convex break keeps its CONVEX_TRANSITION_UNRULED record exactly.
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


# ---------------------------------------------------------------------------
# 1g. FRAME MB-01b R3a r1 — THE EDITABLE REINFORCEMENT WIDTH OF A RELEASED S1 BREAK (Owner build authorization 2026-11-28 §2.1)
# ---------------------------------------------------------------------------
# Owner MB-01 Q3 (2026-11-25) and OD-R3-1C (2026-11-28): at a CONCAVE MODBIT pitch break the separate base-sheet strip
# supports the membrane at the change of plane so it does not bridge; default 18 in, editable 12–18 in inclusive, a changed
# width explicitly confirmed. R3a r1 makes that width editable ONLY on a break the S1 release (§1e) already computes — both
# facets one non-coursed covering that declares a reinforcement, both replaced, no metal beyond None / Membrane. Nothing
# else is released, priced or re-shaped; one-sided (D-2), convex, mixed and coursed breaks keep their outcome.
#
# THE ANSWER rides on the edge's `transition_repairs` row as four additive keys (a width-only row carries no metal; a row
# with a metal answer may carry them too). They are NOT metal facts: _validated_row / _row_asserts_something never read them,
# so a width answer cannot poison, create or erase a metal fact, and a metal answer cannot erase the width.
#   reinforcement_width_in        the width, inches — a JSON number (never a bool or text), finite, 12 <= w <= 18
#   reinforcement_width_confirmed True when the estimator confirmed a changed width (required for any width other than the
#                                 default); a true boolean or absent
#   reinforcement_host            "<facet>+<facet>" — the edge's two facets when the answer was given (the binding)
#   reinforcement_system          the covering of both facets when the answer was given (the binding)
# STATES (each answer that is not OK is the estimator's own decision outstanding — a PendingConfirmation, named; the edge
# bills NOTHING while it stands; never a silent default, never clamped):
#   OK                            absent (the declared default, 18 in — S1 exactly), the default, or a confirmed width in range
#   TRANSITION_WIDTH_UNCONFIRMED  a width other than the default that is not confirmed
#   TRANSITION_WIDTH_INVALID      not a finite number in 12–18, a non-boolean confirmation, or a missing binding
#   TRANSITION_WIDTH_CONFLICT     two different width answers for one edge
#   TRANSITION_WIDTH_STALE        the binding no longer matches the edge (facets or covering changed), or the edge is no
#                                 longer a released strip at all (un-replaced, excluded, held, mixed, convex, not detected)
REINFORCEMENT_WIDTH_KEYS = ("reinforcement_width_in", "reinforcement_width_confirmed", "reinforcement_host",
                            "reinforcement_system",
                            # FRAME MB-01b R3a-OS r1: OPTIONAL — the release mode the width was given for (BOTH / LOWER_ONLY /
                            # UPPER_ONLY; absent = BOTH, every R3a r1 answer). A changed mode is a changed condition: the
                            # answer goes STALE and is reconfirmed (never carried from both-replaced to one-sided or back).
                            "reinforcement_mode")
REINFORCEMENT_WIDTH_MIN_IN = 12.0     # Owner MB-01 Q3: editable 12–18 in (the package re-checks its own copy:
REINFORCEMENT_WIDTH_MAX_IN = 18.0     # modbit_scope_expansion.REINFORCEMENT_WIDTH_RANGE_IN, compared by the R3a regression)
WIDTH_OK = "OK"
WIDTH_UNCONFIRMED = "TRANSITION_WIDTH_UNCONFIRMED"
WIDTH_INVALID = "TRANSITION_WIDTH_INVALID"
WIDTH_CONFLICT = "TRANSITION_WIDTH_CONFLICT"
WIDTH_STALE = "TRANSITION_WIDTH_STALE"


def _is_width_row(data) -> bool:
    return any(k in data for k in REINFORCEMENT_WIDTH_KEYS)


def _width_rows(confirmed_selection) -> dict:
    """{edge_id: [width answer, ...]} — every transition_repairs row that carries a width key, in order of appearance."""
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
    """None for a well-formed width answer, else the sentence naming what is wrong (never repaired)."""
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
        # FRAME MB-01b R3a-OS r1: a both-replaced answer omits the key (the canonical R3a r1 shape); an explicit "BOTH" or any
        # other value is a noncanonical answer, refused by name rather than read
        return f"the release mode {row.get('reinforcement_mode')!r} is not LOWER_ONLY / UPPER_ONLY"
    return None


def _host_key(fa, fb) -> str:
    return f"{fa}+{fb}"


def non_coursed_transitions(geom, confirmed_selection) -> list:
    """[(transition, system_a, system_b)] for every DETECTED transition with a facet whose covering declares no course
    geometry — whether or not any path fires — so page 2 can describe a membrane break in membrane words without deciding
    anything itself (FRAME MB-01b R3a r1, Director DIR-R3-PRE-01). Empty on every all-coursed (wood-shake) claim."""
    out = []
    for t in confirmed_transitions(geom):
        sa = _facet_system(t.face_a_id, confirmed_selection)
        sb = _facet_system(t.face_b_id, confirmed_selection)
        if sa == sb and declares_course_top_ft(sa):
            continue
        out.append((t, str(sa), str(sb)))
    return out


def released_reinforcement_transitions(geom, confirmed_selection, held=None) -> list:
    """The ACTIVE transitions the S1 release computes as a pitch-break reinforcement (both facets one non-coursed covering
    that declares a strip, not held) — the only edges whose width is editable. `held` = held_transitions, when the caller
    already has it."""
    held = held_transitions(geom, confirmed_selection) if held is None else held
    out = []
    for t in _ordinary_active(geom, confirmed_selection):    # FRAME MB-01b R3b r1: never a released convex run
        if str(t.edge_id) in held:
            continue
        sa = _facet_system(t.face_a_id, confirmed_selection)
        if sa != _facet_system(t.face_b_id, confirmed_selection) or declares_course_top_ft(sa):
            continue
        if declares_pitch_break_reinforcement(sa):
            out.append(t)
    return out


def reinforcement_width_states(geom, confirmed_selection, held=None, released=None) -> dict:
    """{edge_id: state} for every RELEASED reinforcement break (eligible) and every edge carrying a width answer. A state is
    {edge_id, eligible, status, width_in, default_in, source, host, system, edge_total_LF, reason, answer}. `width_in` is the
    width the package bills for an OK eligible edge (None = the declared default); `source` DEFAULT / CONFIRMED.
    FRAME MB-01b R3b r1a: `released` — the released breaks, when the caller already has them (the convex interaction guard,
    §1i, which must not re-enter the convex reader); None = released_reinforcement_transitions, exactly as before."""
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
        mode = release_mode(geom, confirmed_selection, t)        # FRAME MB-01b R3a-OS r1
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
                if r.get("reinforcement_mode", SPLICE_BOTH) != mode:      # FRAME MB-01b R3a-OS r1: the mode is bound too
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
    # an answer on an edge that is not a released reinforcement break: stale, named, never applied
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


# ---------------------------------------------------------------------------
# 1h. FRAME MB-01b R3a-OS r1 — THE ONE-SIDED CONCAVE SPLICE (Owner build authorization 2026-11-29, resumed / upslope clarified)
# ---------------------------------------------------------------------------
# Owner Q-OS-1..8 (2026-11-29), OD-R3-1C / OD-R3-1L, ratified dimensional interpretation: at a CONCAVE pitch break between two
# facets of ONE membrane covering that declares a pitch-break reinforcement, with EXACTLY ONE facet replaced, the work is:
#   * the separate anti-bridging reinforcement strip, centred on the break, installed on the base sheet and under the cap sheet
#     (OD-R3-1L), its width the R3a r1 width (default 18 in, a confirmed 12–18 in override) — billed by the package as today;
#   * on the RETAINED facet, measured from the actual break on that facet's own slope plane: the old cap AND the old base cut
#     and removed to 12 in (both), the new base run to that 12 in cut line (12 in total), the new cap run 18 in (6 in past the
#     cut onto the retained cap). LOWER_ONLY (the lower facet replaced): up the retained slope, end seam on the upper slope;
#     UPPER_ONLY (the upper facet replaced): the same dimensions mirrored down onto the retained lower facet, the end seam
#     facing the correct (water-shedding) direction;
#   * at each RAKE end of the run, the existing drip edge cut at the 12 in cutback and the disturbed segment replaced: that
#     rake's own length inside the 12 in band, on the slope plane (1 LF for a perpendicular rake) — never the 18 in cap extent.
# The cutback is the standard 12 in (no distance answer). Areas are the retained facet CLIPPED to each band (exact polygon
# clip), never LF x depth. A collinear, contiguous chain of detected breaks between the same two facets is ONE run (split
# edge segments); its first edge (detector order) is the run's LEAD, which carries the answer and the retained-side layers.
#
# RELEASED only when ALL hold (anything else stays HELD by name — kind PACKAGE_REFUSED, `hold` = the code below):
#   * the S1 transition-metal rule (absent / NONE / MEMBRANE; UNKNOWN, recorded metal or an unreadable answer keep S1's holds);
#   * the retained facet is not excluded (an excluded facet takes no work)                    -> TRANSITION_SPLICE_EXCLUDED
#   * the run is level (end elevations within SPLICE_LEVEL_TOL_FT) and its geometry resolves -> TRANSITION_SPLICE_GEOMETRY
#   * within the 18 in band the retained facet meets ONLY the two edges at the run's ends, each a RAKE (an eave, valley, hip,
#     ridge, wall, parapet or another break end is not ruled)                                -> TRANSITION_SPLICE_END_CONDITION
#   * each end rake leaves the band through the 18 in line (enough room)                      -> TRANSITION_SPLICE_NO_ROOM
#   * the estimator's bound answer: retained membrane sound, dry and compatible              -> TRANSITION_SPLICE_RETAINED_UNSUITABLE
#     and existing rake drip edge confirmed to be cut and replaced                           -> TRANSITION_SPLICE_RAKE_METAL
# The assembly adds its own physical safeguards (module2_assembly: steep >= 7/12, other work, field repairs, openings and
# another splice in the band). An unanswered, malformed, conflicting or stale answer is the estimator's decision outstanding:
# a named PendingConfirmation (module2), nothing billed for the run. Convex, mixed, valley and coursed breaks never reach here.
SPLICE_LOWER = "LOWER_ONLY"
SPLICE_UPPER = "UPPER_ONLY"
SPLICE_BOTH = "BOTH"
SPLICE_MODES = (SPLICE_BOTH, SPLICE_LOWER, SPLICE_UPPER)
SPLICE_CUTBACK_IN = 12.0          # Owner Q-OS-1/2/3: both old plies removed to 12 in; the new base meets the cut (12 in total)
SPLICE_CAP_LAP_IN = 6.0           # Owner Q-OS-1/2: the new cap goes 6 in further (18 in total)
SPLICE_LEVEL_TOL_FT = 0.05        # a run whose ends differ by more than 0.6 in of elevation is not a level break
SPLICE_END_TYPES = ("RAKE",)      # Owner Q-OS-5: the rake end is ruled (drip edge cut at the cutback); others are not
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
SPLICE_HOLD_STEEP = "TRANSITION_SPLICE_STEEP"        # Owner: the R2 development restriction (7/12 and steeper) stays
SPLICE_STEEP_PITCH = 7.0                             # the first steep tier's lower bound (module2's 7-9 tier), in /12
_SPLICE_TOL = 1e-6


def _one_sided(confirmed_selection, fa, fb) -> bool:
    replaced = replaced_face_ids(confirmed_selection)
    return (str(fa) in replaced) != (str(fb) in replaced)


def _pt2(frame, p3):
    v = frame(p3)
    return (float(v[0]), float(v[1]))


def _clip_half(poly, f):
    """Sutherland–Hodgman against one half-plane f(p) >= 0 (poly: [(x, y)])."""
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
    """`poly` clipped to the band 0 <= depth <= depth_ft of a splice `slab` ({"origin", "normal"} in the retained facet's
    frame). The ONE band clip the splice areas and the assembly's overlap checks use."""
    ox, oy = slab["origin"]
    nx, ny = slab["normal"]
    d = lambda p: (p[0] - ox) * nx + (p[1] - oy) * ny
    return _clip_half(_clip_half(list(poly), d), lambda p: float(depth_ft) - d(p))


def _splice_run(geom, transition):
    """(run edge ids in chain order, (end point a, end point b)) — the transition plus every detected break between the SAME
    two facets that continues it collinearly through a shared end point. The lead is the run's first edge in detector order."""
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
    """The one-sided splice of this break's RUN, from geometry alone: {edge_id, lead, run, mode, retained, replaced, LF,
    ends [(point, line id, line type, rake metal LF)], slab, polygons, cut_SF, cap_SF, metal_LF, binding, hold, problem}.
    `hold` None = geometrically supported; otherwise a SPLICE_HOLD_* code and `problem` its words. Never raises for a
    geometric reason (an unresolvable break is held by name)."""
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
    except Exception as exc:  # noqa: BLE001 — an unresolvable break is held, never guessed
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
    steep = []                                       # judged before the band: a steep facet is refused whatever its ends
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
        nx, ny = -nx, -ny                                  # into the retained facet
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
                end_line[e] = lid                          # a facet ring meets each run end with exactly one other line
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
    """{edge_id: [splice answer, ...]} — every transition_repairs row carrying a splice key, in order of appearance."""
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
    """(status, words, answer) for a geometrically supported run's lead and its splice answers."""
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
    """None when this one-sided break's run is geometrically supported and its answer does not refuse it (OK or still
    outstanding — module2 withholds an outstanding one as a pending decision); otherwise a hold record (transition_hold
    shape, kind PACKAGE_REFUSED, `hold` = the SPLICE_HOLD_* code, `mode`, `retained`)."""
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
    """{edge_id: state} for every RELEASED one-sided break (each edge of a supported run; not held) and every edge carrying a
    splice answer. A state: {edge_id, lead, run, eligible, status, mode, retained, replaced, binding, answer, reason, cut_SF,
    cap_SF, metal_LF, ends, LF, slab, cut_polygon, cap_polygon, system}. Status SPLICE_OK, or a pending SPLICE_UNANSWERED /
    _INVALID / _CONFLICT / _STALE (an answer on an edge that is not a released lead is STALE, never applied)."""
    held = held_transitions(geom, confirmed_selection) if held is None else held
    rows = _splice_rows(confirmed_selection)
    out: dict = {}
    if not rows and not replaced_face_ids(confirmed_selection):
        return out
    replaced = replaced_face_ids(confirmed_selection)
    for t in _ordinary_active(geom, confirmed_selection):    # FRAME MB-01b R3b r1: never a released convex run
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
            continue                                  # unreachable: transition_hold holds it (kept defensive)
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
            # A CURRENT answer on a run held by name (its own "No" / drip-edge answer, or a physical refusal judged on the
            # supported run — another disturbance overlapping it) is not stale: the hold already names why nothing is
            # billed, and the answer stays bound to this exact condition. Only a geometrically supported run has a binding.
            if by_id is None:
                by_id = {str(t.edge_id): t for t in _ordinary_active(geom, confirmed_selection)}   # R3b r1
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


# ---------------------------------------------------------------------------
# 1k. FRAME MB-01b OS-LOCAL r1 — THE RUN AND FRAME OF ONE LOCALIZED REPAIR ACROSS A CONCAVE PITCH BREAK (Owner field rulings MB-01
#     Q2 / Q3, OD-R3-1L, OD-R3-1W A1; OS-LOCAL r1 build authorization 2026-12-05)
# ---------------------------------------------------------------------------
# A localized full-depth repair whose damage reaches a genuine concave MODBIT pitch break between two RETAINED facets is measured
# in the run's own DEVELOPED-SURFACE frame: s along the break from its line's first point, d perpendicular to the break on each
# facet's own slope plane (negative onto the lower facet, positive up the steeper upper facet) — never plan projection. This
# section decides, from geometry and the claim's facet facts alone, whether such a frame exists for the named break: one level,
# straight, unsplit run between exactly these two facets; both pitched below the existing steep tier with the upper facet the
# steeper; the same single covering on both (one that declares a pitch-break reinforcement and the localized repair operation,
# with no course geometry); neither facet replaced or excluded; one structure. Anything else is a named refusal (LOCAL_ROUTE_*);
# it never raises for a geometric reason and never guesses. The whole-facet splice (§1h) is NOT used: nothing here replaces a
# facet. module2_assembly owns the event rows, the layer footprints (asked of the covering's package), containment, interference,
# confirmations, staleness and the gate; this section only names the run and maps (s, d) onto each facet's own frame.
LOCAL_ROUTE_NOT_CONCAVE = "LOCAL_TRANSITION_NOT_CONCAVE"
LOCAL_ROUTE_RUN = "LOCAL_TRANSITION_RUN"
LOCAL_ROUTE_PITCH = "LOCAL_TRANSITION_PITCH"
LOCAL_ROUTE_STEEP = "LOCAL_TRANSITION_STEEP"
LOCAL_ROUTE_SYSTEM = "LOCAL_TRANSITION_SYSTEM"
LOCAL_ROUTE_FACET = "LOCAL_TRANSITION_FACET"
LOCAL_FRAME_LEVEL_TOL_FT = 0.01          # the 1/8 in typing tolerance (module2_assembly._FR_TOL_FT): a level break, in each frame
LOCAL_TRANSITION_OPERATION = "localized_transition_repair_scope"


def localized_transition_geometry(geom, confirmed_selection, edge_id) -> dict:
    """{edge_id, run, lower_face_id, upper_face_id, LF, system, structure_id, frames, signature, hold, problem}. `frames`
    {face_id: {"origin": (x, y), "u": (ux, uy), "n": (nx, ny), "L": run length in that frame}} maps (s, d) to the facet's frame as
    origin + s·u + d·n. `hold` None = a supported route; otherwise a LOCAL_ROUTE_* code and `problem` its words."""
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
    if convex_geometry(geom, t) is not None:           # §1f: the one convex classifier (a pitched convex / gambrel break)
        return held(LOCAL_ROUTE_NOT_CONCAVE, f"{eid} between {fa} and {fb} is a convex pitch break (the steeper facet is below "
                                             f"it); the localized rule is for a concave break")
    try:
        run, ends = _splice_run(geom, t)
        upper = upper_face_id(geom, t)
    except Exception as exc:  # noqa: BLE001 — an unresolvable break is held, never guessed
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
    if steep:                                        # judged first: a steep facet is refused whatever the other's pitch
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
            nx, ny = -nx, -ny                                  # +d points up-slope on both slope planes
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
    """The (s, d) box (s0, d0, s1, d1) as an axis-aligned box (x0, y0, x1, y1) in one facet's frame, or None when the frame is not
    axis-aligned with the break (never expected on a pitched facet; refused rather than rotated)."""
    ox, oy = frame["origin"]
    ux, uy = frame["u"]
    nx, ny = frame["n"]
    if abs(uy) > 1e-9 or abs(nx) > 1e-9:
        return None
    pts = [(ox + s * ux + d * nx, oy + s * uy + d * ny) for s in (box[0], box[2]) for d in (box[1], box[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------------------
# 1i. FRAME MB-01b R3b r1 — THE CONVEX MODBIT DIRECTIONAL OVERLAP (Owner OD-R3-2, 28 Nov 2026; Director R3b build contract,
#     30 Nov 2026)
# ---------------------------------------------------------------------------
# At a CONVEX break (§1f: flat-to-falling-steep, or a genuine pitched convex / gambrel) between two facets that are BOTH fully
# replaced and BOTH one non-coursed covering that declares a pitch-break reinforcement (MODBIT), each facet's new BASE sheet
# laps 12 in over the apex onto the other facet and each facet's new CAP sheet laps 18 in over the apex onto the other facet;
# the overlaps ARE the reinforcement — no separate centred strip. Installation order: the lower (steep-side) facet's base over
# the apex, then the upper facet's base, then the lower facet's cap, then the upper facet's cap. Each lap is measured on the
# RECEIVING facet's own slope plane: the receiving facet's polygon clipped to the band 0..12 in (base) / 0..18 in (cap) from
# the break, perpendicular to the break in that facet's frame (the same band clip the splice uses, §1h). Same calculation
# whatever the pitch; no metal, removal, waste, fastening, code or price.
#
# THE ONE AUTHORITY. convex_overlap_states decides, from geometry and the claim's answers alone, every such run's status:
# CONVEX_OVERLAP_OK (released — the package bills its four layers) or a named CONVEX_OVERLAP_* hold. convex_transition_holds
# (§1f) reads it: a released run is NOT held; a refused run is held by its own code; every other affected convex break (one
# side replaced, a repair-only / exposed / valley path without both replacements, mixed systems) keeps its CONVEX_TRANSITION_
# UNRULED record exactly. A released run is removed from the S1 / width / splice readers of the ACTIVE transitions here
# (_ordinary_active): it is never the S1 strip (§1e), never a width (§1g), never a one-sided splice (§1h). It never carves a
# band either: supported_active_transitions is unchanged, and transition_bands_by_face skips every replaced facet (v92) — a
# released run has BOTH facets replaced by definition.
# Ruled run ends: a RAKE on each receiving facet (the existing SPLICE_END_TYPES boundary) reaching at least the 18 in band.
CONVEX_OVERLAP_OK = "OK"
CONVEX_BASE_LAP_IN = 12.0              # Owner OD-R3-2 (the package re-checks its own copy, compared by the R3b regression)
CONVEX_CAP_LAP_IN = 18.0
CONVEX_END_TYPES = SPLICE_END_TYPES    # the existing ruled end boundary: a rake end only
CONVEX_HOLD_STEEP = "CONVEX_OVERLAP_STEEP"              # the R2 development restriction (7/12 and steeper) stays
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
    """The covering both facets carry when this convex break is in the bounded R3b rule's reach (both replaced, one
    non-coursed covering that declares a pitch-break reinforcement), else None."""
    replaced = replaced_face_ids(confirmed_selection)
    if fa not in replaced or fb not in replaced:
        return None
    sa = _facet_system(fa, confirmed_selection)
    if sa != _facet_system(fb, confirmed_selection) or declares_course_top_ft(sa) \
            or not declares_pitch_break_reinforcement(sa):
        return None
    return sa


def _convex_runs(geom, cands):
    """[(run edge ids, (end a, end b))] — each convex candidate joined with every convex candidate between the SAME two facets
    that continues it collinearly through a shared end point; lead = the run's first edge in enumerator order."""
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
    """The lap bands on receiving facet `face_id`: {face_id, slab, base_polygon, cap_polygon, base_SF, cap_SF, ends} or
    (hold code, problem)."""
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
        nx, ny = -nx, -ny                                  # into the receiving facet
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
        if dfar + _SPLICE_TOL < cap_ft:                    # the receiving rake must reach the full 18 in cap lap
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
        except Exception as exc:  # noqa: BLE001 — an unresolvable break is held, never guessed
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
        if SPLICE_STEEP_PITCH <= pf:                       # the R2 restriction's 7/12 tier, the splice's own constant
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
        except Exception as exc:  # noqa: BLE001
            return held(CONVEX_HOLD_GEOMETRY, f"the receiving facet {f} could not be resolved ({exc})")
        if isinstance(rcv, tuple):
            return held(*rcv)
        st["receivers"][f] = rcv
    # in installation order: lower base -> upper, upper base -> lower, lower cap -> upper, upper cap -> lower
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
    """{edge_id: state} for EVERY edge of every AFFECTED convex run in the bounded R3b rule's reach (both facets replaced, one
    non-coursed covering declaring a reinforcement). A state: {edge_id, lead, run, status, problem, geometry, face_a_id,
    face_b_id, system, LF (the run), edge_LF (this edge), upper_face_id, lower_face_id, receivers, layers, paths, base_lap_in,
    cap_lap_in}; status
    CONVEX_OVERLAP_OK or a CONVEX_HOLD_* code. `layers` (OK only): the four directional layers in installation order, each
    {source LOWER/UPPER, layer BASE/CAP, from_face_id, onto_face_id, lap_in, SF}. Empty on every claim without such a run."""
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
    # two released runs whose 18 in cap bands on one receiving facet overlap by positive area: both held, never combined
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
    # FRAME MB-01b R3b r1a (CR01): a released run whose bands share a footprint with a released concave strip is held too.
    strip_refused = _convex_strip_interactions(geom, confirmed_selection, out)
    for edge, st in out.items():
        if st["lead"] in strip_refused:
            st.update(status=CONVEX_HOLD_INTERACTION, problem=strip_refused[st["lead"]], layers=[])
    return out


# FRAME MB-01b R3b r1a (F-R3b-INTERACTION-01, Director correction contract CR01). A released convex run's lap bands must not
# share a footprint with OTHER supported transition work on a receiving facet. The concave pitch-break reinforcement strip of a
# released break (S1 / R3a width / R3a-OS one-sided) is centred on its edge: half its width lies on each facet. That half is
# the authoritative footprint read here — the break's own line, the width core already validates (reinforcement_width_states:
# the confirmed or declared width when OK; a pending, unconfirmed, stale, conflicting or invalid answer is NOT assumed to be
# released at any width, so it is judged at the largest width it could ever bill, 18 in), on the facet's slope plane, between
# the perpendiculars at the edge's ends. Positive-area overlap with a convex run's 12 in base or 18 in cap band on the SAME
# facet holds the convex run CONVEX_OVERLAP_INTERACTION, naming both edges and the facet: all four layers are withheld, the
# concave work is untouched (its own guards decide it), no strip is added or resized and no combined assembly is invented.
# Exact touch (zero area) and proven-disjoint footprints are not held. A footprint that cannot be resolved holds (fail
# closed). A HELD concave break bills nothing and is re-judged here the moment it is released.
CONVEX_STRIP_MAX_IN = REINFORCEMENT_WIDTH_MAX_IN      # the widest strip any width answer can ever bill (Owner Q3: 12-18 in)


def _strip_halfplanes(geom, transition, face_id, width_in):
    """The half-planes (in `face_id`'s frame) bounding the half of a centred strip `width_in` wide on `face_id`: depth into
    the facet 0..width/2, and along the edge between its two end perpendiculars. RAISES when the edge is degenerate."""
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
        nx, ny = -nx, -ny                                  # into the facet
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
    """[(transition, width_in, source words)] for every RELEASED concave reinforcement break (both facets one non-coursed
    covering that declares a strip, not held — the S1 / R3a / R3a-OS releases), read without re-entering the convex reader:
    the same per-edge hold test held_transitions applies to a break that is not convex. Width from reinforcement_width_states."""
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
    """{lead: problem} for every released convex run whose 12 in base or 18 in cap band overlaps, by positive area, the
    footprint of a released concave reinforcement strip on a shared receiving facet (§1i r1a banner above)."""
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
                except Exception as exc:  # noqa: BLE001 — a footprint that cannot be judged is held, never assumed clear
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
    """The edges of every convex run the overlap rule RELEASES (status OK) — never an active S1 / width / splice / band."""
    states = convex_overlap_states(geom, confirmed_selection) if states is None else states
    return frozenset(e for e, s in states.items() if s["status"] == CONVEX_OVERLAP_OK)


def convex_overlap_hold_reason(state) -> str:
    """The receipt sentence of a refused convex overlap run (one per edge, the same words)."""
    up, lo = state.get("upper_face_id"), state.get("lower_face_id")
    shape = (f"{up} is flat and {lo} falls away from the break" if state["geometry"] == CONVEX_FLAT
             else f"{up} breaks over onto the steeper {lo} below it")
    return (f"Convex pitch transition {'+'.join(state['run'])} ({float(state['LF']):g} LF): {shape}; both facets are "
            f"{state['system']!r} and both are replaced. Its Owner-ruled treatment (MB-01 OD-R3-2: each facet's base sheet "
            f"lapped 12 in and cap sheet lapped 18 in over the break onto the other facet — the overlaps are the "
            f"reinforcement, no separate strip) is computed only where the overlap fits the ruled geometry. Here "
            f"{state['problem']}. Nothing was billed for this break ({state['status']}); each facet's own replacement is "
            f"unchanged. Export is held until the condition is resolved or the work touching the break is removed.")


# ---------------------------------------------------------------------------
# 1j. FRAME MB-01b R3c r1 — THE MIXED MODBIT / WOOD-SHAKE NON-VALLEY TRANSITION (Owner MB-01 Q3 mixed, 2026-11-25; OD-R3-3
#     a/b/c, 2026-11-28; OD-R3-1L, 2026-11-29; Director R3c r1 contract, Owner-authorized 2026-11-30)
# ---------------------------------------------------------------------------
# ONE concave, non-valley pitch break between a facet of a non-coursed covering that declares a pitch-break reinforcement and a
# tie-in (MODBIT) BELOW and a facet of a coursed covering (wood shake) ABOVE — read per facet from the registry, the slope
# direction from 3-D elevation (upper_face_id), never from ids or the predominant package. It was held (SYSTEM_BOUNDARY) in
# every case until R3c; it is now decided HERE, once, by a SEPARATE receipt (mixed_transition_states) — never by lifting
# transition_hold, so it never reaches the coursed band guard, the cross-system edge dedupe or the generic transition lines.
#
# The run is every detected break between the same two facets that continues it collinearly (the splice's run reader, §1h);
# its first edge in detector order is the LEAD, which carries the answer and the run's quantities. The mode is read from
# `replaced_facets` (a replacement drives the assembly; a repair-only, exposed or valley path without one keeps its MB-01a
# SYSTEM_BOUNDARY hold exactly):
#   SHAKE_ONLY      the shake facet replaced, the membrane retained and AFFIRMATIVELY untouched and suitable as the flashing
#                   (the estimator's bound answer). Shake side only: one starter LF and one transition-metal LF along the run.
#   BOTH_REPLACED   both replaced. New membrane runs up the shake slope to the top of its 3rd course (system_boundary_tie_in_ft
#                   — the membrane's course count composed with the shake facet's OWN profile; 44 in at 24 / 10), one
#                   additional base-sheet strip centred on the break (18 in default, a confirmed 12–18 in override; installed
#                   base -> strip -> cap, OD-R3-1L), plus the shake-side starter and metal once.
#   MODBIT_ONLY_RR  the membrane replaced, the shake facet retained: the estimator confirms the disturbed upper courses are
#                   R&R'd and the retained shake outside them is suitable. The same tie-in, strip, starter and metal, plus the
#                   three-course band on the shake facet through the EXISTING band / count / felt mechanics (module2).
# Metal: one LF run per break, 14 in default, 20 in an explicit override; width is an attribute, never extra LF or ventilation
# (it lifts the shake butts so the shakes can breathe). An invalid, unknown, conflicting or stale answer is never a default.
# The starter sits a few inches above the seam on the shake side; its exact offset was never ruled and is not invented.
#
# HELD by name (a hold record, kind SYSTEM_BOUNDARY, `hold` = the code; nothing billed for the run): reverse orientation (the
# membrane above), an excluded host, a non-level or unresolvable run, hosts in two structures, a membrane facet at 7/12 or
# steeper (R2), a recorded transition-metal answer on the run, an end that is not a RAKE on a host that takes work, a host too
# shallow for its zone, another line within a zone, a band the existing band mechanics cannot represent, and the estimator's
# own "no" (membrane disturbed, courses not R&R, retained shake unsuitable). The assembly adds the checks that need the
# claim's other work (module2_assembly._mixed_safeguards). An unanswered, malformed, conflicting, unconfirmed or stale answer
# is the estimator's decision outstanding: a named PendingConfirmation (module2), nothing billed for the run. A mixed CONVEX
# break never reaches here (§1f holds it); a mixed valley is the separate v106.3b workflow, unchanged.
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
MIXED_METAL_DEFAULT_IN = 14.0        # Owner OD-R3-3(c): 14 in default on an eligible run, no repeated question
MIXED_METAL_WIDTHS_IN = (14.0, 20.0)  # Owner OD-R3-3(c): 20 in is the one explicit override
MIXED_END_TYPES = SPLICE_END_TYPES    # the existing ruled end boundary: a rake end only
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
MIXED_HOLD_INTERACTION = "MIXED_TRANSITION_INTERACTION"     # decided by the assembly (module2_assembly._mixed_safeguards)
MIXED_ANSWER_HOLDS = (MIXED_HOLD_DISTURBED, MIXED_HOLD_NOT_RR, MIXED_HOLD_UNSUITABLE)
_MIXED_TOL = 1e-6
_MIXED_AREA_TOL_SF = 1e-6


def _mixed_pair(confirmed_selection, fa, fb):
    """(shake facet, its system, membrane facet, its system) when this pair is the one mixed assembly R3c rules — one coursed
    covering and one non-coursed covering that declares a pitch-break reinforcement — else None (any other pair keeps its
    MB-01a outcome). Registry facts only."""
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
    """The shake facet's OWN geometry profile (the one the three-course extent and its band are measured with)."""
    return geometry_profile_for_facet(str(shake_face), confirmed_selection, claim_geometry_profile(confirmed_selection))


def _mixed_zone(geom, face_id, run, ends, depth_ft, check_lines=True, require_ends=True):
    """The zone 0..depth_ft from the run, perpendicular to it on `face_id`'s own slope plane (the splice's band clip, §1h):
    {slab, polygon, SF, ends [[point, line id, line type]]} or {problem: (code, words)}."""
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
        nx, ny = -nx, -ny                                  # into the facet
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
    if not require_ends:                                   # a zone only read for other work's footprints (no work in it)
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
    """{edge_id: [mixed answer, ...]} — every transition_repairs row carrying a mixed key, in order of appearance."""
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
    """(status, words, answer) for a geometrically supported run's lead and its mixed answers (see the banner)."""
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
    """The mixed run of this break, from geometry and the claim (see the banner): a state dict with `hold` None (supported;
    `status` the answer's state) or a MIXED_HOLD_* code and `problem` its words. Never raises for a geometric reason."""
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
    except Exception as exc:  # noqa: BLE001 — an unresolvable break is held, never guessed
        return held(MIXED_HOLD_GEOMETRY, f"its geometry could not be resolved ({exc})")
    strip_default = pitch_break_reinforcement_in(sm)
    out["strip_default_in"] = None if strip_default is None else float(strip_default)
    prof = _mixed_profile(confirmed_selection, shake)
    out["profile"] = prof
    try:
        tie_in = float(system_boundary_tie_in_ft(sm, ss, prof))
        _rp = system_for_profile(prof).resolve_profile(prof)
        profile_words = f"profile={float(_rp['length_in']):g}/{float(_rp['exposure_in']):g}"
    except Exception as exc:  # noqa: BLE001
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
    # ends, read on the shake facet (every mode) — the geometry-only part of the binding
    z0 = _mixed_zone(geom, shake, run, ends, 0.0, check_lines=False)
    if "problem" in z0:
        out["ends"] = z0.get("ends") or []
        return held(*z0["problem"])
    out["ends"] = z0["ends"]
    ends_words = ",".join(f"{l}:{t}" for _p, l, t in z0["ends"])
    out["binding"] = _mixed_binding(geom, run, shake, mem, ss, sm, mode, profile_words, ends_words)
    # the estimator's answer (bound to the geometry-only binding), then the fit with the widths it sets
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
        # the retained membrane at the break (where the strip would sit): read only for other work's footprints (module2)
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
            # the existing band (system_boundary_band_for_face: the run's x-range, to the extent up-slope, clipped to the
            # facet) must be exactly the zone the tie-in measures — a facet widening beyond the run within the band would
            # leave disturbed courses the band does not count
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
    """True when no mixed run can exist on this claim (no replaced facet, or one covering on every facet)."""
    if not replaced_face_ids(confirmed_selection):
        return True
    try:
        systems = {_facet_system(str(f), confirmed_selection) for f in geom.faces}
    except Exception:  # noqa: BLE001 — no shortcut; the per-edge reading decides
        return False
    return len(systems) < 2


def mixed_transition_states(geom, confirmed_selection) -> dict:
    """{edge_id: state} for every edge of every mixed run a REPLACEMENT reaches (eligible, see mixed_run_geometry) and every
    edge carrying a mixed answer that applies to no such run's lead (orphan, status MIXED_TRANSITION_STALE, never applied).
    Empty on every claim without a mixed run or answer — every single-covering claim."""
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
            continue                                     # repair-only / exposed / valley path: MB-01a's hold, unchanged
        if _mixed_pair(confirmed_selection, fa, fb) is None:
            continue
        if convex_geometry(geom, t) is not None:
            continue                                     # a mixed convex break: §1f holds it (CONVEX_TRANSITION_UNRULED)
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
    """The receipt sentence of a mixed run's state: the hold, the outstanding answer, or "" when OK."""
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
    """Every edge of an ELIGIBLE mixed run (held, pending or released) — never an S1 / width / splice / coursed band."""
    states = mixed_transition_states(geom, confirmed_selection) if states is None else states
    return frozenset(e for e, s in states.items() if s.get("eligible"))


def pitch_break_zone(geom, face_id, edge_ids, depth_ft):
    """The zone 0..depth_ft from the break `edge_ids` (one run) on `face_id`'s own slope plane — no end or line checks — the
    polygon the assembly compares a mixed run's zones against (FRAME MB-01b R3c r1). None when it cannot be resolved."""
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
    except Exception:  # noqa: BLE001 — unresolvable: the caller refuses, never assumes clear
        return None


def mixed_hold_record(st) -> dict:
    """The hold record (transition_hold shape) of a held mixed run's edge."""
    return {"edge_id": st["edge_id"], "face_a_id": st["face_a_id"],
            "system_a": st["shake_system"] if st["face_a_id"] == st["shake_face_id"] else st["membrane_system"],
            "face_b_id": st["face_b_id"],
            "system_b": st["shake_system"] if st["face_b_id"] == st["shake_face_id"] else st["membrane_system"],
            "kind": TRANSITION_HOLD_BOUNDARY, "reason": st["reason"] or mixed_reason(st), "hold": st["hold"],
            "mode": st["mode"], "edge_total_LF": float(st["edge_LF"].get(st["edge_id"], st["LF"])),
            "lead": st["lead"], "run": list(st["run"]),
            "binding": st["binding"] if st["hold"] in MIXED_ANSWER_HOLDS else None}


def _ordinary_active(geom, confirmed_selection, released=None) -> list:
    """active_transitions minus every convex run the overlap rule released (§1i) — what the S1 / width / splice / band
    readers here see. Exactly active_transitions on every claim without a released convex run."""
    act = active_transitions(geom, confirmed_selection)
    released = convex_overlap_released(geom, confirmed_selection) if released is None else released
    return [t for t in act if str(t.edge_id) not in released] if released else act


def release_mode(geom, confirmed_selection, transition) -> str:
    """SPLICE_BOTH when both facets of this break are replaced, else SPLICE_LOWER / SPLICE_UPPER for the replaced side (the
    mode a width answer is bound to, FRAME MB-01b R3a-OS r1). Asked only for a released break."""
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
    """active_transitions minus the held ones, same order — what the band and the roof-level lines are built from."""
    held = held_transitions(geom, confirmed_selection)
    return [t for t in active_transitions(geom, confirmed_selection) if str(t.edge_id) not in held]


def _band_profile_for_face(face_id, confirmed_selection, shake_measurements):
    """The profile a SUPPORTED transition's band runs with on this facet: the claim profile, UNCHANGED, when it is the
    facet's own system (every single-system claim: the exact pre-MB-01a call); otherwise the facet's own profile
    (roof_systems.geometry_profile_for_facet). Only coursed systems reach here."""
    if system_for_profile(shake_measurements).system_id == _facet_system(face_id, confirmed_selection):
        return shake_measurements
    return geometry_profile_for_facet(face_id, confirmed_selection, claim_geometry_profile(confirmed_selection))


# ---------------------------------------------------------------------------
# 2. The band (§3)
# ---------------------------------------------------------------------------
def _rise_above_edge(geom, transition, face_id: str) -> float:
    """How far (ft) the facet's highest point rises above the shared edge's HIGHEST point. The edge's
    max z, not path[0]: a sloped shared edge must not be able to skew the comparison. FRAME v106: THE ONE
    copy now lives in transition_enumerator (rise_above_edge), because the flat-facet transition rule needs
    the same measurement. This delegates; it does not re-implement."""
    return rise_above_edge(geom, transition.edge_id, face_id)


def upper_face_id(geom, transition) -> str:
    """The UPPER facet of a transition, resolved for the PAIR (Joseph 2026-10-25): the facet that rises
    FURTHER above the shared edge. No tolerance — a tolerance is a guess, and 1/12 over a long run
    genuinely rises. Structurally incapable of both-UPPER or both-LOWER.

    If NEITHER facet rises above the edge it is a ridge, not a pitch transition; if both rise exactly
    equally there is no upper slope to name. Picking one would be inventing an answer, so it RAISES.
    (Unreachable on every fixture: the detector's same-fall condition excludes all 53 such candidate
    edges across Yager, Devore, Pershing, N St James and Killarney — verified in v91.)"""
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
    """The tear-off band this transition carves on ONE of its two facets, in that facet's frame.

    Which facet is the UPPER slope is read from 3-D ELEVATION, never assumed — and since v91 it is
    resolved for the PAIR, not per facet (upper_face_id below): of the two facets sharing the edge, the
    one whose highest point rises FURTHER above the edge is UPPER and the other is LOWER. The v90 per-facet
    test ("rises above edge path[0] by >1e-6") marked BOTH Killarney L24/L34 facets UPPER — the 1/12 flat
    side's 'rise' was a corner 0.05 in high, or the sloped edge's own far endpoint — and its UPPER band
    then pointed off the facet and carved 0.0 SF, so the lower slope's tear-off silently vanished.

    (A tempting shortcut — "the edge sits at the facet's min-y, so the facet is above it" — is WRONG
    here and was caught in testing: these facets are not rectangles. On Yager's L33, facet V is
    stepped, so the shared edge lies partway up V's frame with most of V's vertices BELOW it, yet V
    genuinely rises above the edge (to z=0.00 vs the edge's z=-1.625) and IS the upper slope.
    Elevation is the only honest test.)

    The band is then aimed INTO the facet from the edge: up-slope (+y) three courses (to the top of
    the 3rd course — the profile's own package's course_top_ft, at its own tie-in count) on the upper facet,
    down-slope (-y) one course on the lower one. It is clipped to the facet by affected_area, so a
    short upper slope simply yields a shorter band rather than spilling off the roof.
    """
    frame = geom.face_frame(face_id)
    line = geom.lines[transition.edge_id]
    a = frame(geom.points[line.path[0]])
    b = frame(geom.points[line.path[-1]])

    edge_y = (float(a[1]) + float(b[1])) / 2.0
    x_lo, x_hi = sorted((float(a[0]), float(b[0])))

    if face_id not in (transition.face_a_id, transition.face_b_id):
        raise ValueError(f"{face_id} is not a facet of transition {transition.edge_id}")
    is_upper = str(face_id) == upper_face_id(geom, transition)

    # FRAME v105.4: the profile's OWN package resolves it, and answers for its own course geometry.
    system = system_for_profile(shake_measurements)
    prof = system.resolve_profile(shake_measurements)
    course_ft = float(prof["exposure_in"]) / 12.0

    if is_upper:
        # UPPER slope — to the TOP of the 3rd course, measured UP-slope from the edge (v90; was 36 in).
        band = {"x0": x_lo, "x1": x_hi, "y0": edge_y, "y1": edge_y + course_top_ft(system.system_id, shake_measurements),
                "side": UPPER}
    else:
        # LOWER slope — ONE course measured DOWN-slope from the edge (course-lap requirement).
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
    """The band a SYSTEM BOUNDARY carves on its COURSED side (FRAME v106.3b) — same shape as a transition's.

    THIS IS NOT A NEW RULE. It is `transition_bands_by_face`'s v91 MEMBRANE rule, in that function's own
    words: *"the membrane is the existing flashing and stays in place, so the MEMBRANE (LOWER) side is not
    disturbed and gets NO band. The steep (UPPER) side is still opened — three courses lifted to tuck the
    membrane under."* Joseph, 2026-10-25: *"the band still carves the untouched slope."* That rule has been
    live since v91 and correct the whole time; it simply never reached a shake-to-membrane boundary, because
    EagleView types those lines VALLEY and the geometric transition detector therefore never sees them
    (measured on Yager: 15 transition candidates, and L30/L36/L45/L49 are not among them).

    TWO DELIBERATE DIFFERENCES from `transition_band_for_face`, each because the question differs:

      * WHICH SIDE gets the band is decided by SYSTEM, not by elevation. On a transition, up-slope and
        down-slope are a 3-D elevation fact. On a system boundary the band exists because COURSES have to be
        lifted, so it belongs to whichever side is coursed — and that side is the one whose package declares
        `course_top_ft`. A membrane has no courses to lift. The caller resolves this through the registry and
        passes the coursed facet.
      * THE EXTENT IS PASSED IN, as `extent_ft`, rather than recomputed. The caller already holds it from
        `roof_systems.system_boundary_tie_in_ft` — the membrane manufacturer's course count composed with the
        coursed package's own course geometry — and it is the SAME number the membrane's own tie-in line
        bills. That is the point: the membrane runs up exactly as far as the courses are lifted, so one call
        answers both and they cannot drift apart.

    Always UPPER: a boundary band is measured UP-slope from the edge into the coursed facet, and is clipped
    to the facet by affected_area, so a short slope yields a shorter band rather than spilling off the roof.
    """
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
    """{face_id: [band, ...]} for every facet touched by an ACTIVE transition — by EITHER path.

    Build 2b: Path A carves the band too, and this is required, not cosmetic. On Yager's L33 the
    valley repair sweeps facet V 100% but facet P 0%: the LOWER slope is never opened. Without the
    carve the tool would bill transition flashing that cannot physically be installed — the tie-in
    runs three courses above the edge and the 6 in metal laps over the lower courses, and you
    cannot do either through shakes that are still nailed down. Standard union rules apply, so the
    band adds ~0 SF on V (already swept) and real area on P.

    v91 MEMBRANE: when the user recorded metal == MEMBRANE, the membrane is the existing flashing and
    stays in place, so the MEMBRANE (LOWER) side is not disturbed and gets NO band. The steep (UPPER)
    side is still opened — three courses lifted to tuck the membrane under — so its band is unchanged.
    Every other answer, and an unanswered transition, carves both bands exactly as in v90.

    v92 REPLACED FACET (Joseph 2026-10-26, approved): a band on a FULLY REPLACED facet lies inside a facet
    already 100% scoped, so it contributes nothing — the rule v72 enforced in module2_assembly only. The
    diagram reads these same bands and drew that band as EXTRA area (v91: Path B on L79 with F16 replaced,
    scope 3431 / 1921.0 vs diagram 3643 / 2024.0); Path R made it reachable on every replacement. The rule
    now lives HERE, the one band authority both readers use, so they cannot disagree. The untouched
    neighbouring slope still carves its band ("the band still carves the untouched slope", 2026-10-25).

    FRAME MB-01a r1 (MB01-F01): only SUPPORTED transitions carve (supported_active_transitions — one coursed system on
    both facets). A HELD transition carves NOTHING on either facet: never a wood-shake course band on a membrane, and
    never a one-sided band at an unimplemented system boundary. Each band runs with its OWN facet's profile
    (_band_profile_for_face): the claim profile, unchanged, on every single-system claim."""
    bands: dict = {}
    metal = transition_metal_facts(confirmed_selection)
    replaced = replaced_face_ids(confirmed_selection)
    _mixed = mixed_transition_edges(geom, confirmed_selection)   # FRAME MB-01b R3c r1: a mixed run never carves a coursed band
    for transition in supported_active_transitions(geom, confirmed_selection):
        if str(transition.edge_id) in _mixed:
            continue                                        # its band (membrane-only) is the assembly's, from §1j
        membrane = metal.get(str(transition.edge_id)) == METAL_MEMBRANE
        for face_id in (transition.face_a_id, transition.face_b_id):
            if str(face_id) in replaced:
                continue                                    # unioned into the full replacement
            # FRAME MB-01b R3a-OS r1: a RELEASED one-sided membrane break carves NO course band: its retained-side work is
            # the Owner-ruled splice the package bills from core's splice facts (§1h). Only that exact case is skipped
            # here — one non-coursed covering on both facets that declares a pitch-break reinforcement, exactly one facet
            # replaced, not held; every other non-coursed facet still reaches the S1 guard below and fails loudly.
            if _released_splice_face(transition, face_id, confirmed_selection, replaced):
                continue
            # FRAME MB-01b S1: a COURSED band is only ever computed for a facet whose system declares course geometry.
            # Unreachable by construction (a released non-coursed break has BOTH facets replaced, skipped above); the
            # guard makes a future change that reaches here fail loudly instead of borrowing a wood-shake band.
            if not declares_course_top_ft(_facet_system(face_id, confirmed_selection)):
                raise RuntimeError(f"FRAME: a coursed transition band was requested for {face_id} at "
                                   f"{transition.edge_id}, whose covering declares no course geometry (MB-01b S1 guard)")
            band = transition_band_for_face(geom, transition, face_id,
                                            _band_profile_for_face(face_id, confirmed_selection, shake_measurements))
            if membrane and band["side"] == LOWER:
                continue                                    # the membrane side is not disturbed
            bands.setdefault(face_id, []).append(band)
    return bands


def _released_splice_face(transition, face_id, confirmed_selection, replaced) -> bool:
    """FRAME MB-01b R3a-OS r1: True when `face_id` is the RETAINED facet of a released one-sided membrane break (the caller
    iterates supported, i.e. not held, transitions only)."""
    fa, fb = str(transition.face_a_id), str(transition.face_b_id)
    if (fa in replaced) == (fb in replaced) or str(face_id) in replaced:
        return False
    sa = _facet_system(fa, confirmed_selection)
    return (sa == _facet_system(fb, confirmed_selection) and not declares_course_top_ft(sa)
            and bool(declares_pitch_break_reinforcement(sa)))


def engine_bands(bands: Sequence[Mapping[str, object]]) -> List[Mapping[str, float]]:
    """Strip to the four numbers geometry_core.affected_area consumes."""
    return [{"x0": float(b["x0"]), "x1": float(b["x1"]), "y0": float(b["y0"]), "y1": float(b["y1"])}
            for b in (bands or [])]
