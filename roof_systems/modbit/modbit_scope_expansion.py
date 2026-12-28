
""











































from scope_contract import CAP_THRESHOLD, ScopeLine, SYSTEM_BOUNDARY
from scope_contract import (FieldMaterialReceipt as _FMR, FIELD_ROLE_OWN_AREA as _OWN,   
                            FIELD_ROLE_MIXED_TIE_IN as _MIXED, FIELD_ROLE_ADDITIONAL as _ADD)  
from scope_contract import field_run_id as _field_run_id, field_run_anchor as _field_run_anchor   



from roof_systems import appurtenance_clearance_in as _declared_clearance_in
from shared_category_registry import skylight_operation as _skylight_operation
from shared_category_registry import appurtenance_carves as _appurtenance_carves   

from modbit_categories import FIELD_CATEGORY_ID, PATCH_CATEGORY_ID, SYSTEM_ID
from modbit_categories import ADDITIONAL_BASE_SHEET_CATEGORY_ID   
from modbit_categories import REPAIR_BASE_SHEET_CATEGORY_ID, REPAIR_CAP_SHEET_CATEGORY_ID   
from modbit_categories import PARAPET_FLASHING_CATEGORY_ID                                  
from modbit_categories import EDGE_STRIPPING_PLY_CATEGORY_ID                                
from modbit_categories import (VALLEY_BASE_SHEET_CATEGORY_ID, VALLEY_CAP_SHEET_CATEGORY_ID,  
                               VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID)
from fractions import Fraction as _Fr                                                       


from roof_systems import pitch_break_reinforcement_in as _declared_reinforcement_in






















MEMBRANE_LEG_FT = 1.0




MEMBRANE_SKYLIGHT_CURB_FT = 4.0 / 12.0

















MEMBRANE_PATCH_BANDS = (15.0, 9.0, 4.0)


WALL_LEG_FT = 1.0




WALL_EDGE_TYPES = ("STEPFLASH", "FLASHING")

DRIP_EDGE_TYPES = ("EAVE", "RAKE")








FIELD_ITEM = "Modified bitumen roof"



LINE_PROVENANCE = {
    "REINFORCEMENT": "Owner field ruling MB-01 Q3 (2026-11-25); OD-R3-1L",
    "SPLICE_LAYER": "Owner field rulings Q-OS-1 to Q-OS-6 and OD-R3-1L (2026-11-29)",
    "SPLICE_METAL": "Owner field ruling Q-OS-5 (2026-11-29)",
    "CONVEX": "Owner field ruling OD-R3-2 (2026-11-28)",
    "MIXED_TIE_IN": "Owner field ruling MB-01 Q3 (2026-11-25), the previously approved tie-in",
    "MIXED_STRIP": "Owner field ruling MB-01 Q3 (2026-11-25); OD-R3-1L",
    "GUTTER_APRON": "Owner ruling MB-01 Q4, edge metal (gutter apron)",
    "EDGE_MASTIC": "Owner ruling MB-01 Q4, roofing mastic along the run; reference RFG SEAL, unverified",
    "EDGE_STRIP": "Owner ruling MB-01 Q4, Method 2 cap-sheet stripping ply",
    "VALLEY": "Owner field ruling MB-01 Q2 (2026-11-25, corrected valley sequence; 2026-11-28 full-run supersession) and cap-lap ruling (2026-12-01)",
    "FIELD_REPAIR": "Owner field ruling MB-01 Q2 (2026-11-25)",
    "LOCAL_TRANSITION": "Owner field rulings MB-01 Q2 (2026-11-25) and OD-R3-1W A1 (2026-11-29)",
    "LOCAL_TRANSITION_STRIP": "Owner field rulings MB-01 Q3 (2026-11-25) and OD-R3-1L (2026-11-29)",
    "WALL_ASSEMBLY": "Owner field ruling MB-01 Q1 (2026-11-25) and R5a rulings (2026-11-27)",
    "PARAPET": "Owner field ruling MB-01 Q1 (2026-11-25) and R5b rulings (2026-11-27)",
    "LAYER_BOARD": "Owner field ruling MB-01 Q5 (ISO and cover boards are never automatic); no code or carrier pattern is verified",
    "LAYER_SURFACE": "Owner UAT 2026-12-27 and Director review v2.560: only by the estimator's choice and entered area; no code or carrier pattern is verified",
}




FIELD_CITATION = "Manufacturer installation instructions — base and cap sheet system"




WALL_LEG_ITEM = "Modified bitumen roof — 12″ membrane leg at wall (the membrane IS the flashing)"
WALL_LEG_CITATION = ("Manufacturer 12″ vertical termination — wall LF × 1 ft, billed as field "
                     "membrane, not as a flashing item")














TIE_IN_ITEM = "Modified bitumen roof — membrane run up the steep slope under the first 3 courses at the system boundary"
TIE_IN_CITATION = ("Mule-Hide MH-MB-WFT06 note 2 / Carlisle U-13E note 1 — membrane extended under the first "
                   "3 courses; boundary LF × the top of the 3rd course of the abutting covering")
















REINFORCEMENT_ITEM_FMT = ("Modified bitumen roof \u2014 additional base sheet: {w:g}\u2033 pitch-break reinforcement strip, "
                          "new ply installed (no removal)")



REINFORCEMENT_CITATION_FMT = ("One additional base-sheet ply centred on "
                              "the pitch break, {h:g} in each side; pitch-break LF \u00d7 {w:g} in, once per break; "
                              "installed on the base sheet and under the cap sheet")









REINFORCEMENT_WIDTH_RANGE_IN = (12.0, 18.0)




REINFORCEMENT_CITATION_MIXED = ("One additional base-sheet ply centred on each "
                                "pitch break, half its width each side; pitch-break LF \u00d7 that strip's own width (stated in "
                                "its item, 12\u201318 in, a changed width confirmed by the estimator), once per break; "
                                "installed on the base sheet and under the cap sheet")


def _reinforcement_lines(iface):
    ""





    trs = list(getattr(iface, "transitions", None) or ())
    groups = {}                                
    for t in trs:
        w = getattr(t, "reinforcement_width_in", None)
        if w is not None and (isinstance(w, bool) or not isinstance(w, (int, float)) or w != w
                              or not (REINFORCEMENT_WIDTH_RANGE_IN[0] <= float(w) <= REINFORCEMENT_WIDTH_RANGE_IN[1])):
            raise ValueError(f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package with reinforcement width {w!r}, "
                             f"outside the {REINFORCEMENT_WIDTH_RANGE_IN[0]:g}\u2013{REINFORCEMENT_WIDTH_RANGE_IN[1]:g} in the "
                             f"Owner rule allows; core must hold such an answer (transition_events \u00a71g).")
        
        
        
        
        _dflt = _declared_reinforcement_in(SYSTEM_ID)
        key = None if (w is None or (_dflt is not None and float(w) == float(_dflt))) else float(w)
        groups.setdefault(key, []).append(t)
    mixed = len(groups) > 1
    out = []
    for width, part in groups.items():
        ln = _reinforcement_line(iface, width_override=width, only=part,
                                 citation=REINFORCEMENT_CITATION_MIXED if mixed else None)
        if ln is not None:
            out.append(ln)
    return out


def _reinforcement_line(iface, width_override=None, only=None, citation=None):
    ""









    trs = list(getattr(iface, "transitions", None) or ()) if only is None else list(only)
    if not trs:
        return None
    for t in trs:
        _sm = getattr(t, "splice_mode", None)
        if _sm not in SPLICE_RELEASED_MODES:          
            raise ValueError(f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package with splice mode {_sm!r}; only "
                             f"{list(SPLICE_RELEASED_MODES)} are released by core (transition_events \u00a71h).")
        if not bool(getattr(t, "replaced", False)) or bool(getattr(t, "selected", False)):
            raise ValueError(
                f"FRAME: a pitch transition reached the '{SYSTEM_ID}' package that the S1 release does not cover "
                f"(replaced={getattr(t, 'replaced', None)!r}, selected={getattr(t, 'selected', None)!r}, "
                f"edge_total_LF={getattr(t, 'edge_total_LF', None)!r}). Only a break whose two facets are both "
                f"replaced is computed; every other one is held by transition_events.transition_hold.")
    width_in = _declared_reinforcement_in(SYSTEM_ID)
    if width_in is None:
        raise ValueError(f"FRAME: the '{SYSTEM_ID}' package received a pitch transition but declares no reinforcement "
                         f"width; core must hold such a break (transition_events.transition_hold).")
    if width_override is not None:
        width_in = float(width_override)       
    lf = sum(float(t.edge_total_LF) for t in trs if float(t.edge_total_LF) > 0)
    if lf <= 0:
        return None
    sf = lf * float(width_in) / 12.0
    return ScopeLine(REINFORCEMENT_ITEM_FMT.format(w=float(width_in)), ADDITIONAL_BASE_SHEET_CATEGORY_ID,
                     round(sf / 100.0, 4), "SQ", "AUTO",
                     (citation if citation is not None
                      else REINFORCEMENT_CITATION_FMT.format(w=float(width_in), h=float(width_in) / 2.0)),
                     provenance=LINE_PROVENANCE["REINFORCEMENT"], xact_code=None, material_profile_id=SYSTEM_ID)
















SPLICE_RELEASED_MODES = (None, "LOWER_ONLY", "UPPER_ONLY")
SPLICE_BASE_ITEM_FMT = ("Modified bitumen roof \u2014 pitch-break splice {run} ({where}): new base sheet on retained {ret}, "
                        "from the pitch break to the 12\u2033 cut line, {sf} SF \u2014 the existing base sheet removed to "
                        "the same cut line, {rsf} SF (a fact, not priced)")
SPLICE_CAP_ITEM_FMT = ("Modified bitumen roof \u2014 pitch-break splice {run} ({where}): new cap sheet on retained {ret}, "
                       "from the pitch break to 18\u2033 (6\u2033 past the 12\u2033 cut line onto the retained cap), {sf} "
                       "SF \u2014 the existing cap sheet removed to the 12\u2033 cut line, {rsf} SF (a fact, not priced)")
SPLICE_METAL_ITEM_FMT = ("Drip edge \u2014 pitch-break splice {run}: existing rake drip edge on retained {ret} cut at the "
                         "12\u2033 cutback and the removed segment replaced ({segs})")
SPLICE_LAYER_CITATION = ("One-sided concave splice: both "
                         "existing plies cut 12 in from the break on the retained slope plane; new base to the cut line; new "
                         "cap 6 in further onto the retained cap; the separate reinforcement strip installed between the base "
                         "and cap sheets")
SPLICE_METAL_CITATION = ("The rake drip edge is cut and removed at the 12 in "
                         "cutback and the disturbed segment replaced")
_SPLICE_WHERE = {"LOWER_ONLY": "lower facet replaced; cutback up the retained slope, end seam on the upper slope",
                 "UPPER_ONLY": "upper facet replaced; cutback down onto the retained lower facet, end seam shedding "
                               "down-slope"}


def _splice_fmt(v):
    return f"{float(v):.2f}"


def _splice_lines(iface):
    ""
    out = []
    for t in list(getattr(iface, "transitions", None) or ()):
        mode = getattr(t, "splice_mode", None)
        if mode is None:
            if getattr(t, "splice_lead", False):
                raise ValueError("FRAME: a both-replaced pitch transition cannot carry one-sided splice layers")
            continue
        if not getattr(t, "splice_lead", False):
            continue                                   
        facts = [getattr(t, k, None) for k in ("splice_removal_base_SF", "splice_removal_cap_SF", "splice_new_base_SF",
                                                 "splice_new_cap_SF")]
        run = tuple(str(e) for e in (getattr(t, "splice_edge_ids", None) or ()))
        ret = getattr(t, "splice_retained_face_id", None)
        metal = tuple(getattr(t, "splice_rake_metal", None) or ())
        if (any(not isinstance(v, (int, float)) or isinstance(v, bool) or not v > 0 for v in facts) or not run or not ret
                or len(metal) != 2 or any(len(m) != 2 or not float(m[1]) > 0 for m in metal)
                or float(facts[0]) != float(facts[2]) or float(facts[1]) != float(facts[0])
                or float(facts[3]) < float(facts[2])):
            raise ValueError(f"FRAME: a one-sided pitch-break splice reached the '{SYSTEM_ID}' package without complete, "
                             f"consistent facts (run {run!r}, retained {ret!r}, layers {facts!r}, metal {metal!r}); core "
                             f"must hold such a break (transition_events \u00a71h).")
        rb, rc, nb, nc = (float(v) for v in facts)
        words = dict(run="+".join(run), where=_SPLICE_WHERE[mode], ret=ret)
        out.append(ScopeLine(SPLICE_BASE_ITEM_FMT.format(sf=_splice_fmt(nb), rsf=_splice_fmt(rb), **words),
                             REPAIR_BASE_SHEET_CATEGORY_ID, round(nb / 100.0, 4), "SQ", "AUTO", SPLICE_LAYER_CITATION, provenance=LINE_PROVENANCE["SPLICE_LAYER"],
                             xact_code=None, material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(SPLICE_CAP_ITEM_FMT.format(sf=_splice_fmt(nc), rsf=_splice_fmt(rc), **words),
                             REPAIR_CAP_SHEET_CATEGORY_ID, round(nc / 100.0, 4), "SQ", "AUTO", SPLICE_LAYER_CITATION, provenance=LINE_PROVENANCE["SPLICE_LAYER"],
                             xact_code=None, material_profile_id=SYSTEM_ID))
        lf = sum(float(m[1]) for m in metal)
        segs = ", ".join(f"{m[0]} {_splice_fmt(m[1])} LF" for m in metal)
        out.append(ScopeLine(SPLICE_METAL_ITEM_FMT.format(run="+".join(run), ret=ret, segs=segs), "DRIP_EDGE",
                             round(lf, 2), "LF", "AUTO", SPLICE_METAL_CITATION, provenance=LINE_PROVENANCE["SPLICE_METAL"], material_profile_id=SYSTEM_ID))
    return out










CONVEX_BASE_LAP_IN = 12.0                  
CONVEX_CAP_LAP_IN = 18.0                   
CONVEX_MODES = ("FLAT_TO_FALLING_STEEP", "PITCHED_CONVEX")
CONVEX_ITEM_MARK = "convex pitch-break overlap"
CONVEX_ITEM_FMT = ("Modified bitumen roof — convex pitch-break overlap {run}, layer {n} of 4: the {side} facet {frm}'s new "
                   "{ply} sheet lapped {lap}″ over the break onto {onto}, {sf} SF on {onto}'s slope plane (installation "
                   "order: lower base, upper base, lower cap, upper cap; the overlap is the reinforcement — no separate "
                   "strip)")
CONVEX_CITATION = ("Convex modified-bitumen pitch break, both facets replaced: "
                   "each facet's base sheet lapped 12 in and cap sheet lapped 18 in over the apex onto the other facet, "
                   "measured on the receiving facet's slope plane; the overlaps are the reinforcement (no separate centred "
                   "strip); installed lower base, upper base, lower cap, upper cap")


def _split_convex(iface):
    ""

    trs = list(getattr(iface, "transitions", None) or ())
    cvx = [t for t in trs if getattr(t, "convex_mode", None) is not None]
    if not cvx:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "convex_mode", None) is None]), cvx


def _convex_lines(trs):
    ""
    out = []
    for t in trs:
        mode = getattr(t, "convex_mode", None)
        run = tuple(str(e) for e in (getattr(t, "convex_edge_ids", None) or ()))
        up, lo = getattr(t, "convex_upper_face_id", None), getattr(t, "convex_lower_face_id", None)
        sfs = [getattr(t, k, None) for k in ("convex_lower_base_SF", "convex_upper_base_SF", "convex_lower_cap_SF",
                                              "convex_upper_cap_SF")]
        if (mode not in CONVEX_MODES or not run or not up or not lo or up == lo
                or not bool(getattr(t, "replaced", False)) or bool(getattr(t, "selected", False))
                or getattr(t, "splice_mode", None) is not None or getattr(t, "reinforcement_width_in", None) is not None
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in sfs)
                or float(sfs[0]) > float(sfs[2]) or float(sfs[1]) > float(sfs[3])):
            raise ValueError(f"FRAME: a convex pitch-break overlap reached the '{SYSTEM_ID}' package without complete, "
                             f"consistent facts (mode {mode!r}, run {run!r}, upper {up!r}, lower {lo!r}, layers {sfs!r}); "
                             f"core must hold such a break (transition_events §1i).")
        steps = (("lower", lo, up, "base", CONVEX_BASE_LAP_IN, REPAIR_BASE_SHEET_CATEGORY_ID, sfs[0]),
                 ("upper", up, lo, "base", CONVEX_BASE_LAP_IN, REPAIR_BASE_SHEET_CATEGORY_ID, sfs[1]),
                 ("lower", lo, up, "cap", CONVEX_CAP_LAP_IN, REPAIR_CAP_SHEET_CATEGORY_ID, sfs[2]),
                 ("upper", up, lo, "cap", CONVEX_CAP_LAP_IN, REPAIR_CAP_SHEET_CATEGORY_ID, sfs[3]))
        for n, (side, frm, onto, ply, lap, cat, sf) in enumerate(steps, 1):
            out.append(ScopeLine(CONVEX_ITEM_FMT.format(run="+".join(run), n=n, side=side, frm=frm, ply=ply,
                                                        lap=f"{lap:g}", onto=onto, sf=_splice_fmt(sf)),
                                 cat, round(float(sf) / 100.0, 4), "SQ", "AUTO", CONVEX_CITATION, provenance=LINE_PROVENANCE["CONVEX"],
                                 xact_code=None, material_profile_id=SYSTEM_ID))
    return out













MIXED_MEMBRANE_MODES = ("BOTH_REPLACED", "MODBIT_ONLY_RR")
MIXED_TIE_IN_ITEM_FMT = ("Modified bitumen roof \u2014 mixed pitch transition {run}: new membrane run up {shake} under the first 3 "
                         "shake courses to the top of the 3rd course ({ext}\u2033), {sf} SF on {shake}'s slope plane")
MIXED_TIE_IN_CITATION = ("Three-course tie-in where the modified-bitumen roof "
                         "meets the wood shake roof: the membrane extended under the first 3 courses to the top of the 3rd "
                         "course of the abutting shake (Mule-Hide MH-MB-WFT06 note 2 / Carlisle U-13E note 1)")
MIXED_STRIP_ITEM_FMT = ("Modified bitumen roof \u2014 additional base sheet: {w}\u2033 mixed-transition reinforcement strip {run} "
                        "({h} in each side: {sfm} SF on {mem}, {sfs} SF on {shake}), installed on the base sheet and under the "
                        "cap sheet, new ply (no removal)")
MIXED_STRIP_CITATION = ("Base-sheet reinforcement strip where the modified-bitumen "
                        "roof meets the wood shake roof, centred on the break, 18 in default (12\u201318 in confirmed); installed "
                        "on the base sheet and under the cap sheet; its footprint on each slope plane, once per break")


def _split_mixed(iface):
    ""

    trs = list(getattr(iface, "transitions", None) or ())
    mixed = [t for t in trs if getattr(t, "mixed_mode", None) is not None]
    if not mixed:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "mixed_mode", None) is None]), mixed











EDGE_ASSEMBLY_DETAIL_KEYS = frozenset({"run_id", "edge_type", "run_LF", "method", "metal", "metal_operation",
                                       "strip_width_in", "strip_SF"})
EDGE_METAL_ITEM = {"DRIP_EDGE": "Drip edge", "GUTTER_APRON": "Gutter apron"}
EDGE_METAL_INSTALL_ONLY_SUFFIX = " \u2014 install only (no existing metal)"
EDGE_METAL_CITATION = {"DRIP_EDGE": "IRC drip edge",
                       "GUTTER_APRON": "Gutter apron at the edge of the modified-bitumen roof, chosen by the estimator"}
EDGE_MASTIC_ITEM = "Roofing mastic along the edge metal (modified-bitumen edge assembly)"
EDGE_MASTIC_CITATION = "Roofing mastic along the edge metal, part of the edge work the estimator chose"
EDGE_STRIP_ITEM_FMT = "Modified-bitumen edge stripping ply (cap sheet), {w} in over the metal flange"
EDGE_STRIP_CITATION = "Strip of cap sheet over the metal flange, part of the edge work the estimator chose"


def _edge_assembly_lines(e):
    ""
    d = getattr(e, "edge_detail", None)
    ok = (isinstance(d, dict) and set(d) == EDGE_ASSEMBLY_DETAIL_KEYS and d.get("edge_type") == e.edge_type
          and e.edge_type in DRIP_EDGE_TYPES and float(e.edge_total_LF) > 0
          and float(e.contact_LF) >= CAP_THRESHOLD * float(e.edge_total_LF)
          and isinstance(d.get("run_LF"), float) and abs(float(d["run_LF"]) - float(e.edge_total_LF)) < 1e-9
          and d.get("metal") in EDGE_METAL_ITEM and d.get("metal_operation") in ("R_AND_R", "INSTALL_ONLY")
          and ((d.get("method") == "METHOD_1" and d.get("strip_width_in") is None and d.get("strip_SF") is None)
               or (d.get("method") == "METHOD_2" and d.get("strip_width_in") in (6.0, 8.0)
                   and isinstance(d.get("strip_SF"), float) and d["strip_SF"] > 0)))
    if not ok:
        raise ValueError(f"FRAME: an edge-assembly run reached the '{SYSTEM_ID}' package without complete, consistent facts "
                         f"({d!r} on a {e.edge_type} edge of {e.edge_total_LF!r} LF); core must hold such a run.")
    lf = float(d["run_LF"])
    item = EDGE_METAL_ITEM[d["metal"]] + ("" if d["metal_operation"] == "R_AND_R" else EDGE_METAL_INSTALL_ONLY_SUFFIX)
    out = [ScopeLine(item, d["metal"], round(lf, 2), "LF", "CONFIRM", EDGE_METAL_CITATION[d["metal"]], provenance=LINE_PROVENANCE.get(d["metal"]),
                     material_profile_id=SYSTEM_ID),
           ScopeLine(EDGE_MASTIC_ITEM, "ROOFING_MASTIC", round(lf, 2), "LF", "AUTO", EDGE_MASTIC_CITATION, provenance=LINE_PROVENANCE["EDGE_MASTIC"],
                     material_profile_id=SYSTEM_ID)]
    if d["method"] == "METHOD_2":
        out.append(ScopeLine(EDGE_STRIP_ITEM_FMT.format(w=f"{d['strip_width_in']:g}"), EDGE_STRIPPING_PLY_CATEGORY_ID,
                             round(float(d["strip_SF"]) / 100.0, 4), "SQ", "AUTO", EDGE_STRIP_CITATION, provenance=LINE_PROVENANCE["EDGE_STRIP"],
                             material_profile_id=SYSTEM_ID))
    return out















VALLEY_ASSEMBLY_KIND = "MODBIT_VALLEY_ASSEMBLY"
VALLEY_BASE_WIDTH_IN = 36.0                 
VALLEY_DEFAULT_LAP_IN = 6.0                 
VALLEY_MIN_LAP_IN = 6.0                     
VALLEY_ASSEMBLIES = ("SEPARATE_VALLEY_CAP",)                        
VALLEY_DEFERRED_ASSEMBLIES = {"OVERLAPPING_FIELD_CAP": "Q2-ALT-CAP-01"}   
VALLEY_DETAIL_KEYS = frozenset({"kind", "run_id", "host_face_id", "host_label", "run_LF", "base_width_in", "cap_width_in",
                                "lap_in", "channel_in", "base_SF", "cap_SF", "channel_SF"})
VALLEY_BASE_ITEM_FMT = ("Modified-bitumen valley base sheet \u2014 valley {run}: {w:g}\u2033 centred on the valley, eave toward "
                        "ridge")
VALLEY_CAP_ITEM_FMT = ("Modified-bitumen valley cap sheet \u2014 valley {run}: {w:g}\u2033 centred, field cap lapped {l:g}\u2033 "
                       "each side, {c:g}\u2033 exposed channel")
VALLEY_CHANNEL_ITEM_FMT = ("Modified-bitumen field base sheet under the exposed {c:g}\u2033 channel of valley {run} (field cap "
                           "stops at the channel edge)")
VALLEY_CITATION = ("Modified-bitumen valley: 36\u2033 valley base, confirmed valley cap width, confirmed field-cap lap each "
                   "side, exposed channel = cap width \u2212 2 \u00d7 lap")


def valley_assembly_spec():
    ""
    return {"kind": VALLEY_ASSEMBLY_KIND, "base_width_in": VALLEY_BASE_WIDTH_IN, "default_lap_in": VALLEY_DEFAULT_LAP_IN,
            "min_lap_in": VALLEY_MIN_LAP_IN, "assemblies": VALLEY_ASSEMBLIES,
            "deferred_assemblies": dict(VALLEY_DEFERRED_ASSEMBLIES)}


def _valley_details(iface):
    ""

    out = []
    for e in iface.edges:
        d = getattr(e, "edge_detail", None)
        if isinstance(d, dict) and d.get("kind") == VALLEY_ASSEMBLY_KIND:
            ok = (set(d) == VALLEY_DETAIL_KEYS and e.edge_type == "VALLEY" and float(e.contact_LF) == 0.0
                  and float(e.edge_total_LF) == 0.0 and d["base_width_in"] == VALLEY_BASE_WIDTH_IN
                  and all(isinstance(d[k], float) and d[k] > 0 for k in ("run_LF", "cap_width_in", "lap_in", "channel_in",
                                                                        "base_SF", "cap_SF", "channel_SF"))
                  and d["lap_in"] >= VALLEY_MIN_LAP_IN
                  and abs(d["channel_in"] - (d["cap_width_in"] - 2.0 * d["lap_in"])) < 1e-9)
            if not ok:
                raise ValueError(f"FRAME: a valley-assembly run reached the '{SYSTEM_ID}' package without complete, consistent "
                                 f"facts ({d!r}); core must hold such a run.")
            out.append(d)
    return out


def _valley_lines(details):
    ""

    out = []
    for d in details:
        run = d["run_id"]
        out.append(ScopeLine(VALLEY_BASE_ITEM_FMT.format(run=run, w=d["base_width_in"]), VALLEY_BASE_SHEET_CATEGORY_ID,
                             round(d["base_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION, provenance=LINE_PROVENANCE["VALLEY"], material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(VALLEY_CAP_ITEM_FMT.format(run=run, w=d["cap_width_in"], l=d["lap_in"], c=d["channel_in"]),
                             VALLEY_CAP_SHEET_CATEGORY_ID, round(d["cap_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION, provenance=LINE_PROVENANCE["VALLEY"],
                             material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(VALLEY_CHANNEL_ITEM_FMT.format(run=run, c=d["channel_in"]), VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID,
                             round(d["channel_SF"] / 100.0, 4), "SQ", "AUTO", VALLEY_CITATION, provenance=LINE_PROVENANCE["VALLEY"], material_profile_id=SYSTEM_ID))
    return out


def _mixed_membrane_lines(trs):
    ""
    lines = []
    for t in trs:
        mode, side = getattr(t, "mixed_mode", None), getattr(t, "mixed_side", None)
        run = tuple(str(e) for e in (getattr(t, "mixed_edge_ids", None) or ()))
        shake, mem = getattr(t, "mixed_shake_face_id", None), getattr(t, "mixed_membrane_face_id", None)
        nums = tuple(getattr(t, k, None) for k in ("mixed_tie_in_SF", "mixed_tie_in_in", "mixed_strip_SF",
                                                   "mixed_strip_width_in"))
        split = getattr(t, "mixed_strip_split_SF", None)
        if (mode not in MIXED_MEMBRANE_MODES or side != "MEMBRANE" or not run or not shake or not mem or shake == mem
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in nums)
                or not (REINFORCEMENT_WIDTH_RANGE_IN[0] <= float(nums[3]) <= REINFORCEMENT_WIDTH_RANGE_IN[1])
                or not isinstance(split, tuple) or len(split) != 2 or abs(sum(float(x) for x in split) - float(nums[2])) > 1e-6
                or bool(getattr(t, "selected", False)) or getattr(t, "reinforcement_width_in", None) is not None
                or getattr(t, "splice_mode", None) is not None or getattr(t, "convex_mode", None) is not None
                or any(getattr(t, k, None) is not None for k in ("mixed_starter_LF", "mixed_metal_LF"))):
            raise ValueError(f"FRAME: a mixed pitch transition reached the '{SYSTEM_ID}' package without complete, consistent "
                             f"membrane-side facts (mode {mode!r}, side {side!r}, run {run!r}, facets {shake!r} / {mem!r}, "
                             f"tie-in / strip {nums!r}); core must hold such a break (transition_events \u00a71j).")
        tsf, tin, ssf, w = (float(v) for v in nums)
        lines.append(ScopeLine(MIXED_TIE_IN_ITEM_FMT.format(run="+".join(run), shake=shake, ext=f"{tin:g}",
                                                           sf=_splice_fmt(tsf)),
                               FIELD_CATEGORY_ID, round(tsf / 100.0, 4), "SQ", "AUTO", MIXED_TIE_IN_CITATION, provenance=LINE_PROVENANCE["MIXED_TIE_IN"],
                               material_profile_id=SYSTEM_ID,
                               field_receipt=_FMR(_MIXED, "MIXED_TIE_IN", round(tsf / 100.0, 4), "SQ", SYSTEM_ID,   
                                                  run_id=_field_run_id(run), anchor=_field_run_anchor(_field_run_id(run)))))   
        lines.append(ScopeLine(MIXED_STRIP_ITEM_FMT.format(w=f"{w:g}", h=f"{w / 2.0:g}", run="+".join(run), mem=mem,
                                                          shake=shake, sfm=_splice_fmt(split[0]), sfs=_splice_fmt(split[1])),
                               ADDITIONAL_BASE_SHEET_CATEGORY_ID, round(ssf / 100.0, 4), "SQ", "AUTO",
                               MIXED_STRIP_CITATION, provenance=LINE_PROVENANCE["MIXED_STRIP"], xact_code=None, material_profile_id=SYSTEM_ID))
    return lines










CHIMNEY_LEG_ITEM = "Modified bitumen roof — 12″ membrane leg up the chimney chase"
CHIMNEY_LEG_CITATION = ("Manufacturer vertical termination — chase perimeter × 12 in, billed as field "
                        "membrane; the membrane IS the flashing, as at a wall")
SKYLIGHT_LEG_ITEM = "Modified bitumen roof — 4″ membrane leg up the skylight curb"
SKYLIGHT_LEG_CITATION = ("Manufacturer vertical termination — curb perimeter × 4 in (the minimum curb "
                         "height), billed as field membrane")
COUNTERFLASH_ITEM = "Counterflashing"
COUNTERFLASH_CITATION = "mfr — metal lapping the membrane's vertical termination"
PATCH_ITEM_FMT = "Modified bitumen roof patch — {band}"
PATCH_CITATION = ("Repair cut-back: appurtenance footprint + 6 in on all sides, billed per patch by the "
                  "SF band it falls in")
_BAND_TEXT = {15.0: "10–15 SF", 9.0: "5–9 SF", 4.0: "up to 4 SF"}






_APPLIANCE = {
    "PIPE":       ("Pipe-jack flashing", "PIPE_JACK_FLASH", "AUTO"),
    
    "PIPE_6":     ("Pipe-jack flashing - 6 in pipe", "PIPE_JACK_FLASH", "AUTO"),
    "PIPE_8":     ("Pipe-jack flashing - 8 in pipe", "PIPE_JACK_FLASH", "AUTO"),
    "TURTLE":     ("Turtle / box vent", "BOX_VENT", "AUTO"),
    "TURBINE":    ("Turbine vent", "TURBINE_VENT", "AUTO"),
    "POWER_VENT": ("Power attic vent", "POWER_VENT", "CONFIRM"),
    
    
    "VENT_CAP":   ("Exhaust cap - through roof", "VENT_CAP", "AUTO"),
}







from appurtenance_types import size_suggests_mislabel as _size_suggests_mislabel
from appurtenance_types import mislabel_citation as _mislabel_citation
from shared_category_registry import user_category_or_unmapped as _user_category_or_unmapped
from appurtenance_types import is_run_category as _is_run_category

from appurtenance_types import resolve_type as _resolve_type, BASE_FLASHED as _BASE_FLASHED


def _perimeter_ft(a) -> float:
    ""


    w, h = getattr(a, "width_ft", None), getattr(a, "height_ft", None)
    if w is None or h is None:
        return 0.0
    w, h = float(w), float(h)
    if not (w > 0 and h > 0):
        return 0.0
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    shared = float(getattr(a, "shared_edge_ft", 0.0) or 0.0)
    return max(2.0 * (w + h) - max(shared, 0.0), 0.0)


def _cutback_ft() -> float:
    ""







    return 2.0 * _declared_clearance_in(SYSTEM_ID) / 12.0


def _point_base_ft(a):
    ""




    t = _resolve_type(getattr(a, "type", None), getattr(a, "other_category", None))
    if t is None or t.flashing_method != _BASE_FLASHED or t.standard_base_in is None:
        return None
    return float(t.standard_base_in) / 12.0


def _cutback_SF(a) -> float:
    ""












    w, h = getattr(a, "width_ft", None), getattr(a, "height_ft", None)
    base = _point_base_ft(a)
    if base is not None:
        mw = float(w) if w is not None and float(w) > 0 else 0.0
        mh = float(h) if h is not None and float(h) > 0 else 0.0
        cut = _cutback_ft()
        return (max(base, mw) + cut) * (max(base, mh) + cut)
    if w is None or h is None or float(w) <= 0 or float(h) <= 0:
        return 0.0
    cut = _cutback_ft()
    return (float(w) + cut) * (float(h) + cut)


def _patch_bands(sf: float):
    ""






    if sf <= 0:
        return [MEMBRANE_PATCH_BANDS[-1]]
    out, rem = [], float(sf)
    biggest = MEMBRANE_PATCH_BANDS[0]
    while rem > biggest:
        out.append(biggest)
        rem -= biggest
    for b in reversed(MEMBRANE_PATCH_BANDS):      
        if rem <= b:
            out.append(b)
            break
    return out


def _appurtenance_lines(iface):
    ""
    out, seen = [], set()
    for a in iface.appurts:
        if not a.contacted:
            continue
        gid = a.group if a.group is not None else id(a)
        if gid in seen:
            continue                      
        seen.add(gid)
        ty = str(a.type).upper()
        per = _perimeter_ft(a)

        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        if ty in ("CHIMNEY", "SKYLIGHT") and per <= 0:
            raise ValueError(
                f"FRAME: a {ty} on a '{SYSTEM_ID}' facet needs a measured footprint to scope its membrane "
                f"leg; got width_ft={getattr(a, 'width_ft', None)!r}, height_ft={getattr(a, 'height_ft', None)!r}. "
                f"The type is authoritative and must not silently become a point: billing the repair patch "
                f"without the leg and counterflashing would be a partial scope. Fix: give the marker its "
                f"width and height on page 2."
            )

        if ty == "CHIMNEY" and per > 0:
            out.append(ScopeLine(CHIMNEY_LEG_ITEM, FIELD_CATEGORY_ID,
                                 round(per * MEMBRANE_LEG_FT / 100.0, 4), "SQ", "AUTO",
                                 CHIMNEY_LEG_CITATION, material_profile_id=SYSTEM_ID,
                                 field_receipt=_FMR(_ADD, "CHIMNEY_CHASE_LEG", round(per * MEMBRANE_LEG_FT / 100.0, 4),
                                                    "SQ", SYSTEM_ID)))                                          
            
            
            
            out.append(ScopeLine(COUNTERFLASH_ITEM, "COUNTERFLASHING", round(per, 2), "LF", "CONFIRM",
                                 COUNTERFLASH_CITATION, material_profile_id=SYSTEM_ID))
        elif ty == "SKYLIGHT" and per > 0:
            out.append(ScopeLine(SKYLIGHT_LEG_ITEM, FIELD_CATEGORY_ID,
                                 round(per * MEMBRANE_SKYLIGHT_CURB_FT / 100.0, 4), "SQ", "AUTO",
                                 SKYLIGHT_LEG_CITATION, material_profile_id=SYSTEM_ID,
                                 field_receipt=_FMR(_ADD, "SKYLIGHT_CURB_LEG",
                                                    round(per * MEMBRANE_SKYLIGHT_CURB_FT / 100.0, 4), "SQ", SYSTEM_ID)))  
            
            
            
            
            
            op = _skylight_operation({"kind_label": "SKYLIGHT",
                                      "operation": getattr(a, "operation", None) or ""})
            out.append(ScopeLine(
                {"RESET": "Skylight — detach and reset",
                 "REPLACE": "Skylight — replace (damaged)"}.get(op, "Skylight — detach and reset, or replace if damaged"),
                "SKYLIGHT_UNIT", 1, "EA", "CONFIRM",
                "no counterflashing fits a 4 in curb; the unit is removed to re-membrane",
                material_profile_id=SYSTEM_ID))
        elif ty in _APPLIANCE:
            item, cat, gate = _APPLIANCE[ty]
            _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
            out.append(ScopeLine(item, cat, 1, "EA", "CONFIRM" if _mis else gate,
                                 f"mfr / IRC flashing{_mislabel_citation(_mis)}",
                                 material_profile_id=SYSTEM_ID))
        elif ty not in ("CHIMNEY", "SKYLIGHT"):
            
            
            
            
            label = str(a.other_label).strip() if a.other_label else ""
            _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
            
            
            
            
            
            out.append(ScopeLine(label or "User-defined appurtenance",
                                 "UNMAPPED" if _is_run_category(a.other_category)
                                 else _user_category_or_unmapped(a.other_category), 1, "EA", "CONFIRM",
                                 f"user-defined{_mislabel_citation(_mis)}",
                                 material_profile_id=SYSTEM_ID))

        
        
        
        
        
        
        
        
        
        
        
        
        if not bool(getattr(a, "host_replaced", False)) and _appurtenance_carves(
                {"kind_label": a.type, "operation": getattr(a, "operation", None)}):
            for b in _patch_bands(_cutback_SF(a)):
                out.append(ScopeLine(PATCH_ITEM_FMT.format(band=_BAND_TEXT[b]), PATCH_CATEGORY_ID,
                                     1, "EA", "AUTO", PATCH_CITATION, material_profile_id=SYSTEM_ID))
    return out


def _boundary_run_LF(e) -> float:
    ""


    total = float(e.edge_total_LF)
    contact = float(e.contact_LF)
    if total <= 0:
        return 0.0
    return total if contact >= CAP_THRESHOLD * total else contact










COMBINED_PATCH_CITATION_FMT = ("Combined repair cut-back confirmed by the estimator: {w:.2f} × {h:.2f} ft = {sf:.2f} SF, "
                               "one continuous membrane patch for {members} (their cut-backs overlap; each flashing is "
                               "billed separately)")







COMBINED_PATCH_NET_CITATION_FMT = ("Combined repair cut-back confirmed by the estimator: {w:.2f} × {h:.2f} ft = {sf:.2f} SF, "
                                   "less {d:.2f} SF of unrepaired opening ({openings}) inside it = {net:.2f} SF of membrane, "
                                   "one continuous membrane patch for {members} (their cut-backs overlap; each flashing is "
                                   "billed separately)")


def combined_repair_patch(area_SF, members, width_ft, height_ft, deduction_SF=None, openings=None):
    ""









    import math
    vals = [area_SF, width_ft, height_ft]
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in vals):
        raise ValueError(f"FRAME: a combined repair patch needs a finite, positive confirmed size; got area={area_SF!r}, "
                         f"width={width_ft!r}, height={height_ft!r}")
    if abs(float(width_ft) * float(height_ft) - float(area_SF)) > 1e-6:
        raise ValueError(f"FRAME: a combined repair patch's area {area_SF!r} is not its confirmed width x height "
                         f"({width_ft!r} x {height_ft!r})")
    names = [str(m) for m in (members or ())]
    if len(names) < 2 or len(set(names)) != len(names):
        raise ValueError(f"FRAME: a combined repair patch covers two or more distinct members; got {names!r}")
    if deduction_SF is None and openings is None:
        cite = COMBINED_PATCH_CITATION_FMT.format(w=float(width_ft), h=float(height_ft), sf=float(area_SF),
                                                  members=" + ".join(names))
        billed_SF = float(area_SF)
    else:
        d = deduction_SF
        if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d) or d <= 0:
            raise ValueError(f"FRAME: a combined repair patch's unrepaired-opening deduction must be a finite, positive SF; "
                             f"got {deduction_SF!r}")
        ops = [str(o) for o in (openings or ())]
        if not ops or len(set(ops)) != len(ops) or any(not o.strip() for o in ops):
            raise ValueError(f"FRAME: a combined repair patch's deduction must name each unrepaired opening once; got {ops!r}")
        billed_SF = float(area_SF) - float(d)
        if not math.isfinite(billed_SF) or billed_SF <= 0:
            raise ValueError(f"FRAME: a combined repair patch's deduction {d!r} leaves no membrane of its {area_SF!r} SF")
        cite = COMBINED_PATCH_NET_CITATION_FMT.format(w=float(width_ft), h=float(height_ft), sf=float(area_SF),
                                                      d=float(d), openings=", ".join(ops), net=billed_SF,
                                                      members=" + ".join(names))
    return [ScopeLine(PATCH_ITEM_FMT.format(band=_BAND_TEXT[b]), PATCH_CATEGORY_ID, 1, "EA", "AUTO", cite,
                      material_profile_id=SYSTEM_ID)
            for b in _patch_bands(billed_SF)]



















FIELD_REPAIR_TYPES = ("FULL_DEPTH", "CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT = 0.5     
FIELD_REPAIR_CAP_BEYOND_BASE_FT = 0.5        
FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT = 0.5      
REMOVAL_TO_DECK = "TO_DECK"
REMOVAL_CAP_ONLY = "CAP_ONLY"
_FR_TYPE_WORDS = {"FULL_DEPTH": "full-depth repair", "CAP_REPLACEMENT": "cap-sheet replacement",
                  "CAP_OVERLAY": "cap-sheet overlay"}
FIELD_REPAIR_BASE_ITEM_FMT = "Modified-bitumen field-repair base sheet \u2014 {label}: new base {w} \u00d7 {h} ft = {sf} SF"
FIELD_REPAIR_CAP_ITEM_FMT = ("Modified-bitumen field-repair cap sheet \u2014 {label} ({kind}): new cap {w} \u00d7 {h} ft = "
                             "{sf} SF; {removal}")
FIELD_REPAIR_BASE_CITATION = ("Full-depth field repair: new base sheet 6 in past "
                              "the damage on every side; plan area, no waste or lap added")
FIELD_REPAIR_CAP_CITATION = ("Field repair cap sheet: 6 in past the base "
                             "(full depth) or past the damage (cap replacement / overlay) on every side; plan area, no waste or "
                             "lap added")
FIELD_REPAIR_UNPRICED_REMOVAL = "removal stated as a fact, not priced as a separate line (no estimating selector assigned)"




FIELD_REPAIR_MIXED_CAP = "MIXED_CAP_ONLY"
FIELD_REPAIR_CAP_ONLY_TYPES = ("CAP_REPLACEMENT", "CAP_OVERLAY")
FIELD_REPAIR_MIXED_CAP_KIND_WORDS = "combined cap sheet over a cap-sheet replacement and a cap-sheet overlay"


def _fr_fmt(v):
    ""
    s = f"{float(v):.4f}".rstrip("0")
    return s + "0" * max(0, 2 - len(s.split(".")[1]))


def _fr_num(v, what):
    import math
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"FRAME: a field repair's {what} must be a finite number; got {v!r}")
    return float(v)


def _fr_box(box, what="damage rectangle"):
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        raise ValueError(f"FRAME: a field repair's {what} must be (x0, y0, x1, y1); got {box!r}")
    b = tuple(_fr_num(v, what) for v in box)
    if not (b[2] > b[0] and b[3] > b[1]):
        raise ValueError(f"FRAME: a field repair's {what} must have a positive width and height; got {box!r}")
    return b


def _fr_grow(b, e):
    return (b[0] - e, b[1] - e, b[2] + e, b[3] + e)


def field_repair_layers(repair_type, damage_box):
    ""


    if repair_type not in FIELD_REPAIR_TYPES:
        raise ValueError(f"FRAME: {repair_type!r} is not a '{SYSTEM_ID}' field-repair type; known: {list(FIELD_REPAIR_TYPES)}")
    d = _fr_box(damage_box)
    if repair_type == "FULL_DEPTH":
        base = _fr_grow(d, FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT)
        return {"removal": (REMOVAL_TO_DECK, d), "base": base, "cap": _fr_grow(base, FIELD_REPAIR_CAP_BEYOND_BASE_FT)}
    if repair_type == "CAP_REPLACEMENT":
        return {"removal": (REMOVAL_CAP_ONLY, d), "base": None, "cap": _fr_grow(d, FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT)}
    return {"removal": None, "base": None, "cap": _fr_grow(d, FIELD_REPAIR_CAP_BEYOND_DAMAGE_FT)}


def _fr_dims(v, what):
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ValueError(f"FRAME: a field-repair unit's {what} must be (width, height); got {v!r}")
    w, h = _fr_num(v[0], what), _fr_num(v[1], what)
    if not (w > 0 and h > 0):
        raise ValueError(f"FRAME: a field-repair unit's {what} must be positive; got {v!r}")
    return w, h


def _fr_removal_words(repair_type, removals, kind):
    if repair_type == "CAP_OVERLAY":
        if removals:
            raise ValueError("FRAME: a cap-sheet overlay removes no membrane; a removal was handed to it")
        return ("no membrane removed (overlay); the estimator confirmed the existing membrane otherwise sound and the "
                "overlay suitable for this assembly")
    if not removals:
        raise ValueError(f"FRAME: a {_FR_TYPE_WORDS[repair_type]} states its removal; none was handed to it")
    want = REMOVAL_TO_DECK if repair_type == "FULL_DEPTH" else REMOVAL_CAP_ONLY
    parts = []
    for r in removals:
        if not isinstance(r, (list, tuple)) or len(r) != 4 or r[1] != want:
            raise ValueError(f"FRAME: a {_FR_TYPE_WORDS[repair_type]} removal must be {want}; got {r!r}")
        w, h = _fr_dims(r[2:], "removal")
        parts.append(f"{r[0]} {_fr_fmt(w)} \u00d7 {_fr_fmt(h)} ft = {_fr_fmt(w * h)} SF")
    if repair_type == "FULL_DEPTH":
        lead = ("estimator-confirmed continuous removal to the deck " if kind == "CONTINUOUS"
                else "damaged membrane removed to the deck: ")
        return f"{lead}{'; '.join(parts)} \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}"
    return (f"damaged cap sheet removed: {'; '.join(parts)}, existing base sheet confirmed sound by the estimator and "
            f"retained \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}")


def _fr_mixed_cap_removal_words(member_types, removals):
    ""


    if not isinstance(member_types, (list, tuple)) or len(member_types) < 2:
        raise ValueError(f"FRAME: a mixed combined cap names its members and their types; got {member_types!r}")
    ids, types = [], {}
    for mt in member_types:
        if not isinstance(mt, (list, tuple)) or len(mt) != 2 or not str(mt[0]).strip() or mt[1] not in FIELD_REPAIR_CAP_ONLY_TYPES:
            raise ValueError(f"FRAME: a mixed combined cap member must be (id, CAP_REPLACEMENT | CAP_OVERLAY); got {mt!r}")
        mid = str(mt[0])
        if mid in types:
            raise ValueError(f"FRAME: a mixed combined cap names {mid} twice")
        ids.append(mid)
        types[mid] = mt[1]
    if set(types.values()) != set(FIELD_REPAIR_CAP_ONLY_TYPES):
        raise ValueError("FRAME: a mixed combined cap joins at least one cap-sheet replacement and one cap-sheet overlay")
    by_id = {}
    for r in removals:
        if not isinstance(r, (list, tuple)) or len(r) != 4 or r[1] != REMOVAL_CAP_ONLY:
            raise ValueError(f"FRAME: a mixed combined cap removal must be {REMOVAL_CAP_ONLY}; got {r!r}")
        rid = str(r[0])
        if types.get(rid) != "CAP_REPLACEMENT" or rid in by_id:
            raise ValueError(f"FRAME: a mixed combined cap removal must belong to one of its cap-sheet replacements, once; "
                             f"got {r!r}")
        by_id[rid] = _fr_dims(r[2:], "removal")
    if set(by_id) != {m for m in ids if types[m] == "CAP_REPLACEMENT"}:
        raise ValueError("FRAME: every cap-sheet replacement of a mixed combined cap states its own removal")
    parts = []
    for mid in ids:
        if types[mid] == "CAP_REPLACEMENT":
            w, h = by_id[mid]
            parts.append(f"{mid} cap-sheet replacement: damaged cap sheet removed {_fr_fmt(w)} \u00d7 {_fr_fmt(h)} ft = "
                         f"{_fr_fmt(w * h)} SF, existing base sheet confirmed sound by the estimator and retained")
        else:
            parts.append(f"{mid} cap-sheet overlay: no membrane removed, the estimator confirmed the existing membrane "
                         f"otherwise sound and the overlay suitable for this assembly")
    return f"{'; '.join(parts)} \u2014 {FIELD_REPAIR_UNPRICED_REMOVAL}"


def field_repair_scope(units):
    ""




    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a field-repair unit must be a record; got {u!r}")
        rt, kind, label = u.get("repair_type"), u.get("kind"), str(u.get("label") or "").strip()
        mixed = rt == FIELD_REPAIR_MIXED_CAP          
        if (rt not in FIELD_REPAIR_TYPES and not mixed) or kind not in ("SINGLE", "CONTINUOUS", "COMBINE_CAP") or not label:
            raise ValueError(f"FRAME: an impossible field-repair unit {u!r}")
        if (kind == "CONTINUOUS" and rt != "FULL_DEPTH") or (kind == "COMBINE_CAP" and rt == "FULL_DEPTH"):
            raise ValueError(f"FRAME: a {kind} unit cannot be a {rt}")
        if mixed != (kind == "COMBINE_CAP" and "member_types" in u):
            raise ValueError(f"FRAME: only a combined cap over a cap-sheet replacement and a cap-sheet overlay is a mixed "
                             f"unit, and it carries member_types; unit {label} disagrees")
        if (rt == "FULL_DEPTH") != (u.get("base") is not None):
            raise ValueError(f"FRAME: only a full-depth repair has a new base sheet; unit {label} ({rt}) disagrees")
        removal = (_fr_mixed_cap_removal_words(u.get("member_types"), list(u.get("removals") or ())) if mixed
                   else _fr_removal_words(rt, list(u.get("removals") or ()), kind))
        cw, ch = _fr_dims(u.get("cap"), "cap")
        ks = [str(x) for x in (u.get("keep_separate_with") or ())]
        cap_cite = FIELD_REPAIR_CAP_CITATION + (
            f"; the estimator confirmed this cap is kept separate from {', '.join(ks)} (the caps overlap; nothing is "
            f"subtracted and no lap is assumed)" if ks else "")
        if rt == "FULL_DEPTH":
            bw, bh = _fr_dims(u.get("base"), "base")
            out.append(ScopeLine(FIELD_REPAIR_BASE_ITEM_FMT.format(label=label, w=_fr_fmt(bw), h=_fr_fmt(bh),
                                                                   sf=_fr_fmt(bw * bh)),
                                 REPAIR_BASE_SHEET_CATEGORY_ID, round(bw * bh / 100.0, 4), "SQ", "AUTO",
                                 FIELD_REPAIR_BASE_CITATION, provenance=LINE_PROVENANCE["FIELD_REPAIR"], xact_code=None, material_profile_id=SYSTEM_ID))
        out.append(ScopeLine(FIELD_REPAIR_CAP_ITEM_FMT.format(label=label,
                                                              kind=FIELD_REPAIR_MIXED_CAP_KIND_WORDS if mixed
                                                              else _FR_TYPE_WORDS[rt], w=_fr_fmt(cw),
                                                              h=_fr_fmt(ch), sf=_fr_fmt(cw * ch), removal=removal),
                             REPAIR_CAP_SHEET_CATEGORY_ID, round(cw * ch / 100.0, 4), "SQ", "AUTO", cap_cite, provenance=LINE_PROVENANCE["FIELD_REPAIR"],
                             xact_code=None, material_profile_id=SYSTEM_ID))
    return out

































LOCAL_TRANSITION_BASE_UPSLOPE_MIN_FT = 1.0      
LOCAL_TRANSITION_ITEM_MARK = "localized pitch-break repair"
LOCAL_TRANSITION_NOT_AT_BREAK = "LOCAL_TRANSITION_NOT_AT_BREAK"
LOCAL_TRANSITION_CUTOUT = "LOCAL_TRANSITION_CUTOUT"
LOCAL_TRANSITION_STRIP = "LOCAL_TRANSITION_STRIP"
_LT_TOL = 1e-9
LOCAL_TRANSITION_BASE_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run} ({lower} lower / {upper} "
                                  "upper): new base sheet {w} × {h} ft = {sf} SF on the two slope planes ({lower} {a} SF + "
                                  "{upper} {b} SF), its upper edge {up} ft up the steeper slope from the break; existing base "
                                  "sheet removed to the deck (confirmed) {rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} "
                                  "{rb} SF) — " + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_STRIP_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run}: restored reinforcement "
                                   "strip {w} ft × {win} in = {sf} SF, centred on the break, installed on the new base sheet "
                                   "and under the new cap sheet (estimator-confirmed extent); existing {we} in strip removed "
                                   "(confirmed) {rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} {rb} SF) — "
                                   + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_CAP_ITEM_FMT = ("Modified-bitumen localized pitch-break repair {label} at break {run}: new cap sheet {w} × "
                                 "{h} ft = {sf} SF ({lower} {a} SF + {upper} {b} SF); existing cap sheet removed (confirmed) "
                                 "{rw} × {rh} ft = {rsf} SF ({lower} {ra} SF + {upper} {rb} SF) — "
                                 + FIELD_REPAIR_UNPRICED_REMOVAL)
LOCAL_TRANSITION_BASE_CITATION = ("Localized full-"
                                  "depth repair reaching a concave pitch break: new base sheet 6 in past the damage, its upper "
                                  "edge at least 12 in up the steeper slope from the break (the greater of the two); slope-plane "
                                  "area, no waste or lap added")
LOCAL_TRANSITION_STRIP_CITATION = ("The actually "
                                   "disturbed reinforcement strip restored between the new base and cap sheets; its installed "
                                   "extent is the estimator's confirmed field fact")
LOCAL_TRANSITION_CAP_CITATION = ("New cap sheet 6 in "
                                 "past the new base on every side; slope-plane area, no waste or lap added")


def _lt_box(b, what):
    if not isinstance(b, (list, tuple)) or len(b) != 4:
        raise ValueError(f"FRAME: a localized pitch-break repair's {what} must be (s0, d0, s1, d1); got {b!r}")
    v = tuple(_fr_num(x, what) for x in b)
    if not (v[2] > v[0] and v[3] > v[1]):
        raise ValueError(f"FRAME: a localized pitch-break repair's {what} must have a positive length and depth; got {b!r}")
    return v


def _lt_area(b):
    return (b[2] - b[0]) * (b[3] - b[1]) if b is not None else 0.0


def _lt_split(b):
    ""
    lo = (b[2] - b[0]) * max(0.0, min(b[3], 0.0) - b[1])
    up = (b[2] - b[0]) * max(0.0, b[3] - max(b[1], 0.0))
    return lo, up


def _lt_within(inner, outer):
    return (inner[0] >= outer[0] - _LT_TOL and inner[1] >= outer[1] - _LT_TOL and inner[2] <= outer[2] + _LT_TOL
            and inner[3] <= outer[3] + _LT_TOL)


def localized_transition_layers(damage):
    ""
    d = _lt_box(damage, "damage rectangle")
    base = (d[0] - FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT, d[1] - FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT,
            d[2] + FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT,
            max(d[3] + FIELD_REPAIR_BASE_BEYOND_DAMAGE_FT, LOCAL_TRANSITION_BASE_UPSLOPE_MIN_FT))
    return {"base": base, "cap": _fr_grow(base, FIELD_REPAIR_CAP_BEYOND_BASE_FT),}   


LOCAL_TRANSITION_REMOVAL_ROLES = ("base", "cap", "strip")   


def _lt_inside(inner, outer):
    ""
    return (inner[0] > outer[0] + _LT_TOL and inner[1] > outer[1] + _LT_TOL and inner[2] < outer[2] - _LT_TOL
            and inner[3] < outer[3] - _LT_TOL)


def _lt_cap_box(a, b):
    ""
    if a is None or b is None:
        return None
    x = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return x if x[2] - x[0] > _LT_TOL and x[3] - x[1] > _LT_TOL else None


def localized_transition_repair_scope(units):
    ""




    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a localized pitch-break repair unit must be a record; got {u!r}")
        label, run = str(u.get("label") or "").strip(), str(u.get("run") or "").strip()
        lower, upper = str(u.get("lower_face_id") or "").strip(), str(u.get("upper_face_id") or "").strip()
        if not (label and run and lower and upper) or lower == upper:
            raise ValueError(f"FRAME: an impossible localized pitch-break repair unit {u!r}")
        dmg = _lt_box(u.get("damage"), "damage rectangle")
        rm = u.get("removal")
        if not isinstance(rm, dict) or set(rm) != set(LOCAL_TRANSITION_REMOVAL_ROLES):
            raise ValueError(f"FRAME: a localized pitch-break repair's confirmed removal must be one box for each existing layer "
                             f"{list(LOCAL_TRANSITION_REMOVAL_ROLES)}; got {rm!r}")
        rb_, rc_, rs_ = (_lt_box(rm["base"], "confirmed base-sheet removal"), _lt_box(rm["cap"], "confirmed cap-sheet removal"),
                         _lt_box(rm["strip"], "confirmed strip removal"))
        st = u.get("strip")
        if not isinstance(st, dict) or set(st) != {"s0", "s1", "width_in", "existing_width_in"}:
            raise ValueError(f"FRAME: a localized pitch-break repair's strip facts must be s0, s1, width_in, existing_width_in; "
                             f"got {st!r}")
        s0, s1 = _fr_num(st["s0"], "strip station"), _fr_num(st["s1"], "strip station")
        win, wex = _fr_num(st["width_in"], "strip width"), _fr_num(st["existing_width_in"], "existing strip width")
        lo_w, hi_w = REINFORCEMENT_WIDTH_RANGE_IN
        if not s1 > s0 or not (lo_w <= win <= hi_w) or not (lo_w <= wex <= hi_w):
            raise ValueError(f"FRAME: a localized pitch-break repair's strip must have a positive length and widths of "
                             f"{lo_w:g}–{hi_w:g} in; got {st!r}")
        lay = localized_transition_layers(dmg)
        base, cap = lay["base"], lay["cap"]
        strip = (s0, -win / 24.0, s1, win / 24.0)
        band = (float("-inf"), -wex / 24.0, float("inf"), wex / 24.0)       
        under_base = _lt_cap_box(rb_, band)                                   
        holds = []
        if not (dmg[1] <= _LT_TOL and dmg[3] >= -_LT_TOL):
            holds.append((LOCAL_TRANSITION_NOT_AT_BREAK, "the damage rectangle does not reach the pitch break (it must cross or "
                                                         "touch it for the localized pitch-break rule to apply)"))
        
        if not _lt_within(dmg, rb_):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed base-sheet removal does not cover the damage (a full-depth "
                                                   "repair removes the base sheet over all of it)"))
        if not _lt_within(rb_, rc_):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed cap-sheet removal does not cover the confirmed base-sheet "
                                                   "removal (the cap sheet lies on the base sheet, so it must be removed over it)"))
        if not _lt_inside(rb_, base):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed base-sheet removal reaches or passes the edge of the new base "
                                                   "sheet derived from the damage (the new base must cover it and overlap the "
                                                   "retained base sheet all round; it is never enlarged to suit a larger cut)"))
        if not _lt_inside(rc_, cap):
            holds.append((LOCAL_TRANSITION_CUTOUT, "the confirmed cap-sheet removal reaches or passes the edge of the new cap "
                                                   "sheet derived from the damage (the new cap must cover it and overlap the "
                                                   "retained cap sheet all round; it is never enlarged to suit a larger cut)"))
        if not _lt_within(strip, base):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed restored strip does not lie on the new base sheet (it is "
                                                  "installed between the new base and the new cap)"))
        if not _lt_within(rs_, band):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal reaches beyond the existing strip's confirmed "
                                                  "width"))
        if not _lt_within(rs_, rc_):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal is not under the confirmed cap-sheet removal (the "
                                                  "strip lies under the cap sheet)"))
        if under_base is None or not _lt_within(under_base, rs_):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed strip removal does not cover the existing strip lying on the "
                                                  "removed base sheet (it cannot stay in place over a removed base)"))
        if not _lt_within(rs_, strip):
            holds.append((LOCAL_TRANSITION_STRIP, "the confirmed restored strip does not cover the strip actually removed"))
        facts = {"damage_SF": _lt_area(dmg),
                 "removal_base_SF": _lt_area(rb_), "removal_base_split_SF": _lt_split(rb_),
                 "removal_cap_SF": _lt_area(rc_), "removal_cap_split_SF": _lt_split(rc_),
                 "strip_removed_SF": _lt_area(rs_), "strip_removed_split_SF": _lt_split(rs_),
                 "base_SF": _lt_area(base), "base_split_SF": _lt_split(base), "cap_SF": _lt_area(cap),
                 "cap_split_SF": _lt_split(cap), "strip_SF": _lt_area(strip), "strip_split_SF": _lt_split(strip),
                 "strip_width_in": win, "existing_strip_width_in": wex, "base_upper_ft": base[3]}
        layers = {"damage": dmg, "removal_base": rb_, "removal_cap": rc_, "strip_removed": rs_, "base": base, "cap": cap,
                  "strip": strip}
        lines = []
        if not holds:
            f = _fr_fmt
            w = dict(label=label, run=run, lower=lower, upper=upper)

            def rem(b, key):
                a_, b2 = facts[key + "_split_SF"]
                return dict(rw=f(b[2] - b[0]), rh=f(b[3] - b[1]), rsf=f(facts[key + "_SF"]), ra=f(a_), rb=f(b2))
            ba, bb = facts["base_split_SF"]
            ca, cb = facts["cap_split_SF"]
            lines = [
                ScopeLine(LOCAL_TRANSITION_BASE_ITEM_FMT.format(w=f(base[2] - base[0]), h=f(base[3] - base[1]),
                                                                sf=f(facts["base_SF"]), a=f(ba), b=f(bb), up=f(base[3]),
                                                                **rem(rb_, "removal_base"), **w),
                          REPAIR_BASE_SHEET_CATEGORY_ID, round(facts["base_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_BASE_CITATION, provenance=LINE_PROVENANCE["LOCAL_TRANSITION"], xact_code=None, material_profile_id=SYSTEM_ID),
                ScopeLine(LOCAL_TRANSITION_STRIP_ITEM_FMT.format(w=f(s1 - s0), win=f"{win:g}", sf=f(facts["strip_SF"]),
                                                                 we=f"{wex:g}", **rem(rs_, "strip_removed"), **w),
                          REPAIR_BASE_SHEET_CATEGORY_ID, round(facts["strip_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_STRIP_CITATION, provenance=LINE_PROVENANCE["LOCAL_TRANSITION_STRIP"], xact_code=None, material_profile_id=SYSTEM_ID),
                ScopeLine(LOCAL_TRANSITION_CAP_ITEM_FMT.format(w=f(cap[2] - cap[0]), h=f(cap[3] - cap[1]),
                                                               sf=f(facts["cap_SF"]), a=f(ca), b=f(cb),
                                                               **rem(rc_, "removal_cap"), **w),
                          REPAIR_CAP_SHEET_CATEGORY_ID, round(facts["cap_SF"] / 100.0, 4), "SQ", "AUTO",
                          LOCAL_TRANSITION_CAP_CITATION, provenance=LINE_PROVENANCE["LOCAL_TRANSITION"], xact_code=None, material_profile_id=SYSTEM_ID),
            ]
        out.append({"holds": holds, "layers": layers, "facts": facts, "lines": lines})
    return out




















WALL_TERMINATIONS = ("BAR", "COUNTERFLASHING", "BOTH", "NONE")
WALL_CANT_TREATMENTS = ("R_AND_R", "RETAIN", "INSTALL", "NOT_REQUIRED")
WALL_CANT_WHEN_EXISTING = ("R_AND_R", "RETAIN")
WALL_CANT_WHEN_ABSENT = ("INSTALL", "NOT_REQUIRED")
WALL_DESIGNATIONS = ("ORDINARY", "PARAPET", "UNSUPPORTED")
TERMINATION_BAR_CATEGORY_ID = "TERMINATION_BAR"      
CANT_STRIP_CATEGORY_ID = "CANT_STRIP"                
WALL_COUNTERFLASH_ITEM = "Counterflashing at wall — over the 12″ membrane leg"
WALL_TERMINATION_BAR_ITEM = "Termination bar at wall — top of the 12″ membrane leg"
WALL_CANT_RR_ITEM = "Cant strip — remove and replace the existing bonded cant (roof-to-wall corner)"
WALL_CANT_INSTALL_ITEM = "Cant strip — install new (no existing cant; nothing removed)"
WALL_ASSEMBLY_CITATION = ("Wall assembly matched to "
                          "the actual construction the estimator recorded; physical contact length, no waste or lap added")
WALL_ASSEMBLY_HOLDS = ("WALL_TERMINATION_PENDING", "WALL_CANT_PENDING", "WALL_CANT_RETAIN_UNCONFIRMED",
                       "WALL_CANT_RETAIN_NOT_SUITABLE", "WALL_CANT_NOT_REQUIRED_UNCONFIRMED",
                       "WALL_RUN_UNSUPPORTED_DESIGNATION",
                       
                       
                       "WALL_PARAPET_DETAILS_PENDING", "WALL_PARAPET_SECTIONS_INVALID", "WALL_PARAPET_TERMINATION_PENDING",
                       "WALL_PARAPET_COPING_OPERATION_PENDING", "WALL_PARAPET_COPING_COVERAGE_PENDING",
                       "WALL_PARAPET_COPING_WIDTH_UNCONFIRMED", "WALL_PARAPET_WRAP_WIDTH_UNCONFIRMED",
                       "WALL_PARAPET_WRAP_DROP_MISSING",
                       
                       
                       "WALL_PARAPET_NATIVE_TYPE_REVIEW")




NATIVE_PARAPET_EDGE_TYPES = ("PARAPET",)


def _is_native_parapet(edge_type) -> bool:
    return str(edge_type or "").strip().upper() in NATIVE_PARAPET_EDGE_TYPES


def _wall_lf(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"FRAME: a wall run's length must be a number; got {v!r}")
    if not (x == x and x not in (float("inf"), float("-inf")) and x > 0):
        raise ValueError(f"FRAME: a wall run's length must be positive and finite; got {v!r}")
    return round(x, 2)


def _wall_termination_words(t, lf):
    return {"BAR": f"termination bar at the top of the 12″ leg — {lf:.2f} LF",
            "COUNTERFLASHING": f"counterflashing over the 12″ leg — {lf:.2f} LF",
            "BOTH": f"termination bar and counterflashing, both present on this run — {lf:.2f} LF each",
            "NONE": ("no separate termination item: the membrane terminates behind the existing siding "
                     "(estimator-confirmed actual construction)")}[t]


def _wall_cant_words(c, lf):
    return {"R_AND_R": f"existing bonded cant strip removed and replaced — {lf:.2f} LF",
            "RETAIN": ("existing cant strip retained: the estimator confirmed it dry, sound, undamaged and suitable for "
                       "reuse — no cant line"),
            "INSTALL": f"no existing cant strip; a new cant strip is installed — {lf:.2f} LF (nothing removed)",
            "NOT_REQUIRED": "no existing cant strip; the estimator confirmed none is required — no cant line"}[c]






def _cant_validate(rid, c, ce, cc, what=""):
    ""
    if c is not None and c not in WALL_CANT_TREATMENTS:
        raise ValueError(f"FRAME: wall run {rid}: unknown {what}cant treatment {c!r}; one of {WALL_CANT_TREATMENTS} or unanswered")
    if ce not in (None, True, False) or cc not in (None, True, False):
        raise ValueError(f"FRAME: wall run {rid}: the {what}existing-cant and confirmation answers are yes / no / unanswered")
    if c is not None and (ce is None or (c in WALL_CANT_WHEN_EXISTING) != (ce is True)):
        raise ValueError(f"FRAME: wall run {rid}: {what}cant treatment {c} contradicts the existing-cant answer {ce!r} "
                         f"(R_AND_R / RETAIN need an existing cant; INSTALL / NOT_REQUIRED need none)")
    if cc is not None and c not in ("RETAIN", "NOT_REQUIRED"):
        raise ValueError(f"FRAME: wall run {rid}: a {what}confirmation is recorded only for RETAIN or NOT_REQUIRED; got "
                         f"{cc!r} with {c!r}")


def _cant_assess(label, lf, c, ce, cc, texts):
    ""


    holds, lines, fact = [], [], None
    if ce is None or c is None:
        holds.append(("WALL_CANT_PENDING", texts["pending"]))
    elif c == "RETAIN" and cc is not True:
        holds.append(("WALL_CANT_RETAIN_UNCONFIRMED", texts["retain_unconfirmed"]) if cc is None else
                     ("WALL_CANT_RETAIN_NOT_SUITABLE", texts["retain_not_suitable"]))
    elif c == "NOT_REQUIRED" and cc is not True:
        holds.append(("WALL_CANT_NOT_REQUIRED_UNCONFIRMED", texts["not_required_unconfirmed"]))
    else:
        fact = texts["words"](c, lf)
        if c in ("R_AND_R", "INSTALL"):
            lines.append(ScopeLine(texts["rr"] if c == "R_AND_R" else texts["install"],
                                   CANT_STRIP_CATEGORY_ID, lf, "LF", "AUTO",
                                   f"{texts['citation']}; {label} {lf:.2f} LF", provenance=texts["provenance"], xact_code=None,
                                   material_profile_id=SYSTEM_ID))
    return holds, lines, fact


def _wall_cant_texts(label):
    ""
    return {"pending": (f"{label}: record whether a cant strip exists at this wall and its treatment (existing: remove "
                        f"and replace, or retain if sound; none: install new, or confirm none is required)"),
            "retain_unconfirmed": (f"{label}: retaining the existing cant needs the estimator's confirmation that it is dry, "
                                   f"sound, undamaged and suitable for reuse"),
            "retain_not_suitable": (f"{label}: the existing cant was NOT confirmed suitable for reuse, so it cannot be retained; "
                                    f"choose remove and replace"),
            "not_required_unconfirmed": f"{label}: “no cant strip required” needs the estimator's confirmation",
            "rr": WALL_CANT_RR_ITEM, "install": WALL_CANT_INSTALL_ITEM, "words": _wall_cant_words,
            "citation": WALL_ASSEMBLY_CITATION, "provenance": LINE_PROVENANCE["WALL_ASSEMBLY"]}



















PARAPET_TERMINATIONS = ("COPING", "WRAP")
PARAPET_COPING_OPERATIONS = ("D_AND_R", "R_AND_R")
PARAPET_COPING_COVERAGES = ("INSIDE_ONLY", "INSIDE_AND_TOP")
PARAPET_KEYS = ("sections", "termination", "coping_operation", "coping_coverage", "coping_top_width_in",
                "coping_top_width_confirmed", "wrap_top_width_in", "wrap_top_width_confirmed", "wrap_exterior_drop_in",
                "cant_existing", "cant", "cant_confirmed")
PARAPET_SECTION_KEYS = ("start_ft", "end_ft", "start_height_ft", "end_height_ft")
PARAPET_SELECTOR_UNVERIFIED_ABOVE_FT = 6      
COPING_CATEGORY_ID = "COPING"                 
PARAPET_FLASHING_ITEM_FMT = "Modified-bitumen parapet flashing — {label}: {parts} = {total} SF"
PARAPET_COPING_DR_ITEM = ("Coping / cap flashing at parapet — detach and reset the existing coping (existing metal reused; "
                          "no new coping material)")
PARAPET_COPING_RR_ITEM = "Coping / cap flashing at parapet — remove and replace"
PARAPET_WRAP_BAR_ITEM = "Termination bar at parapet — outside face (wrap)"
PARAPET_CANT_RR_ITEM = "Cant strip at parapet base — remove and replace the existing bonded cant"
PARAPET_CANT_INSTALL_ITEM = "Cant strip at parapet base — install new (no existing cant; nothing removed)"
PARAPET_CITATION = ("Parapet assembly matched to the "
                    "actual construction the estimator recorded; physical area / length, no waste, lap or estimating selector")


def _parapet_cant_words(c, lf):
    return {"R_AND_R": f"existing bonded cant strip at the parapet base removed and replaced — {lf:.2f} LF",
            "RETAIN": ("existing cant strip at the parapet base retained: the estimator confirmed it dry, sound, undamaged "
                       "and suitable for reuse — no cant line"),
            "INSTALL": f"no existing cant strip at the parapet base; a new cant strip is installed — {lf:.2f} LF (nothing removed)",
            "NOT_REQUIRED": "no existing cant strip at the parapet base; the estimator confirmed none is required — no cant line"}[c]


def _parapet_cant_texts(label):
    return {"pending": (f"{label}: record whether a cant strip exists at the parapet base and its treatment (existing: remove "
                        f"and replace, or retain if sound; none: install new, or confirm none is required)"),
            "retain_unconfirmed": (f"{label}: retaining the existing cant at the parapet base needs the estimator's "
                                   f"confirmation that it is dry, sound, undamaged and suitable for reuse"),
            "retain_not_suitable": (f"{label}: the existing cant at the parapet base was NOT confirmed suitable for reuse, so it "
                                    f"cannot be retained; choose remove and replace"),
            "not_required_unconfirmed": f"{label}: “no cant strip required at the parapet base” needs the estimator's confirmation",
            "rr": PARAPET_CANT_RR_ITEM, "install": PARAPET_CANT_INSTALL_ITEM, "words": _parapet_cant_words,
            "citation": PARAPET_CITATION, "provenance": LINE_PROVENANCE["PARAPET"]}


def _num(v, what, rid):
    ""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be a number; got {v!r}")
    x = float(v)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be finite; got {v!r}")
    return x


def _hundredths(x):
    ""
    h = round(x * 100)
    return int(h) if abs(x * 100 - h) <= 1e-6 else None


def _dim_in(v, what, rid):
    ""
    if v is None:
        return None
    h = _hundredths(_num(v, what, rid))
    if h is None or h <= 0:
        raise ValueError(f"FRAME: wall run {rid}: parapet {what} must be a positive number of inches on the 0.01 grid; got {v!r}")
    return h


def _f2(h):
    return f"{h / 100:.2f}"


def _sf2(fr):
    return f"{float(fr):.2f}"


def _sf4(fr):
    return f"{float(fr):.4f}"


def _sq_half_up(sf):
    ""
    n = (sf * 100 + _Fr(1, 2)).__floor__()
    return n / 10000


def _parapet_sections(rid, sections, lf_h):
    ""

    if not isinstance(sections, list):
        raise ValueError(f"FRAME: wall run {rid}: parapet sections must be a list; got {sections!r}")
    if not sections:
        return "no height sections are entered for this run yet", []
    out, prev_s, prev_e = [], None, None
    for i, s in enumerate(sections, 1):
        if not isinstance(s, dict) or set(s.keys()) != set(PARAPET_SECTION_KEYS):
            raise ValueError(f"FRAME: wall run {rid}: parapet section {i} must carry exactly {list(PARAPET_SECTION_KEYS)}; "
                             f"got {s!r}")
        vals = [_num(s[k], f"section {i} {k}", rid) for k in PARAPET_SECTION_KEYS]
        hs = [_hundredths(v) for v in vals]
        for k, v, h in zip(PARAPET_SECTION_KEYS, vals, hs):
            if h is None:
                return f"section {i}: {k} {v!r} is not on the 0.01 ft grid", []
        a, b, h0, h1 = hs
        if b <= a:
            return f"section {i}: its length must be positive (it runs {_f2(a)}–{_f2(b)} ft)", []
        if h0 <= 0 or h1 <= 0:
            return f"section {i}: heights must be positive (start {_f2(h0)} ft, end {_f2(h1)} ft)", []
        if prev_e is None:
            if a != 0:
                return f"the first section must start at 0.00 ft (end A); it starts at {_f2(a)} ft", []
        elif a < prev_s:
            return f"section {i} ({_f2(a)}–{_f2(b)} ft) is out of order; list the sections from end A", []
        elif a > prev_e:
            return f"gap {_f2(prev_e)}–{_f2(a)} ft between sections {i - 1} and {i}", []
        elif a < prev_e:
            return f"overlap {_f2(a)}–{_f2(prev_e)} ft between sections {i - 1} and {i}", []
        if b > lf_h:
            return f"section {i} ends at {_f2(b)} ft, past the run's {_f2(lf_h)} ft", []
        out.append((a, b, h0, h1))
        prev_s, prev_e = a, b
    if prev_e < lf_h:
        return f"the sections cover 0.00–{_f2(prev_e)} ft of the run's {_f2(lf_h)} ft", []
    return None, out


def _parapet_assess(rid, label, lf, raw_lf, p, source="DESIGNATED"):
    ""



    lf_h = int(round(lf * 100))
    if not isinstance(p, dict) or set(p.keys()) != set(PARAPET_KEYS):
        raise ValueError(f"FRAME: wall run {rid}: a parapet record must carry exactly {list(PARAPET_KEYS)}; got {p!r}")
    t, op, cov = p["termination"], p["coping_operation"], p["coping_coverage"]
    if t is not None and t not in PARAPET_TERMINATIONS:
        raise ValueError(f"FRAME: wall run {rid}: unknown parapet termination {t!r}; one of {PARAPET_TERMINATIONS} or unanswered")
    if op is not None and op not in PARAPET_COPING_OPERATIONS:
        raise ValueError(f"FRAME: wall run {rid}: unknown coping operation {op!r}; one of {PARAPET_COPING_OPERATIONS} or unanswered")
    if cov is not None and cov not in PARAPET_COPING_COVERAGES:
        raise ValueError(f"FRAME: wall run {rid}: unknown coping coverage {cov!r}; one of {PARAPET_COPING_COVERAGES} or unanswered")
    for k in ("coping_top_width_confirmed", "wrap_top_width_confirmed"):
        if p[k] not in (None, True, False):
            raise ValueError(f"FRAME: wall run {rid}: parapet {k} must be yes / no / unanswered; got {p[k]!r}")
    cw, ww, wd = (_dim_in(p["coping_top_width_in"], "coping top width", rid), _dim_in(p["wrap_top_width_in"], "wrap top width", rid),
                  _dim_in(p["wrap_exterior_drop_in"], "wrap exterior drop", rid))
    coping_fields = (op, cov, p["coping_top_width_in"], p["coping_top_width_confirmed"])
    wrap_fields = (p["wrap_top_width_in"], p["wrap_top_width_confirmed"], p["wrap_exterior_drop_in"])
    if t != "COPING" and any(v is not None for v in coping_fields):
        raise ValueError(f"FRAME: wall run {rid}: coping answers are recorded only for a COPING parapet (termination {t!r})")
    if t != "WRAP" and any(v is not None for v in wrap_fields):
        raise ValueError(f"FRAME: wall run {rid}: wrap answers are recorded only for a WRAP parapet (termination {t!r})")
    if cov != "INSIDE_AND_TOP" and (p["coping_top_width_in"] is not None or p["coping_top_width_confirmed"] is not None):
        raise ValueError(f"FRAME: wall run {rid}: a coping top width is recorded only for INSIDE_AND_TOP coverage "
                         f"(coverage {cov!r})")
    if p["coping_top_width_confirmed"] is True and cw is None:
        raise ValueError(f"FRAME: wall run {rid}: a coping top width cannot be confirmed without a width")
    if p["wrap_top_width_confirmed"] is True and ww is None:
        raise ValueError(f"FRAME: wall run {rid}: a wrap top width cannot be confirmed without a width")
    _cant_validate(rid, p["cant"], p["cant_existing"], p["cant_confirmed"], what="parapet ")

    holds, lines = [], []
    words = {"termination": None, "cant": None}
    problem, secs = _parapet_sections(rid, p["sections"], lf_h)
    facts = {"designation": "PARAPET", "source": source, "run_LF": lf, "raw_LF": round(float(raw_lf), 4), "sections": [], "inside_SF": None,
             "top_SF": None, "drop_SF": None, "total_SF": None, "total_SQ": None, "termination": t, "coping_operation": op,
             "coping_coverage": cov, "top_width_in": None, "exterior_drop_in": None, "derivation": None, "over_6ft": False,
             "selector_note": None, "basis": (f"run length {lf:.2f} LF as displayed (the measured line is "
                                              f"{float(raw_lf):.4f} LF); positions from end A")}
    if problem is not None:
        holds.append(("WALL_PARAPET_SECTIONS_INVALID", f"{label}: the parapet height sections are not valid — {problem}."))
    inside = top = drop = None
    deriv = []
    if not problem:
        inside = _Fr(0)
        for a, b, h0, h1 in secs:
            part = _Fr(b - a, 100) * _Fr(h0 + h1, 200)
            inside += part
            deriv.append(f"{_f2(a)}–{_f2(b)} ft: {_f2(b - a)} ft × ({_f2(h0)} + {_f2(h1)}) / 2 = {_sf4(part)} SF")
        facts["sections"] = [[a / 100, b / 100, h0 / 100, h1 / 100] for a, b, h0, h1 in secs]
        facts["inside_SF"] = _sf4(inside)
        if any(max(h0, h1) > PARAPET_SELECTOR_UNVERIFIED_ABOVE_FT * 100 for _a, _b, h0, h1 in secs):
            facts["over_6ft"] = True
            facts["selector_note"] = ("a section is taller than 6 ft: the physical area is stated in full; an estimating "
                                      "selector for parapet flashing above 6 ft is not verified and none is assigned")
    lf_fr = _Fr(lf_h, 100)
    if t is None:
        holds.append(("WALL_PARAPET_TERMINATION_PENDING",
                      f"{label}: choose how the parapet top is finished as actually built — coping / cap flashing, or the "
                      f"membrane wrapped across the top to an outside termination bar (no default)"))
    elif t == "COPING":
        if op is None:
            holds.append(("WALL_PARAPET_COPING_OPERATION_PENDING",
                          f"{label}: choose the coping / cap flashing operation — detach and reset the existing coping, or "
                          f"remove and replace it (no default)"))
        else:
            lines.append(ScopeLine(PARAPET_COPING_DR_ITEM if op == "D_AND_R" else PARAPET_COPING_RR_ITEM, COPING_CATEGORY_ID,
                                   lf, "LF", "AUTO", f"{PARAPET_CITATION}; {label} {lf:.2f} LF", provenance=LINE_PROVENANCE["PARAPET"], xact_code=None,
                                   material_profile_id=SYSTEM_ID))
        if cov is None:
            holds.append(("WALL_PARAPET_COPING_COVERAGE_PENDING",
                          f"{label}: record whether the membrane stops at the top of the inside face or continues across the "
                          f"parapet top under the coping (no default)"))
        elif cov == "INSIDE_AND_TOP":
            if cw is None or p["coping_top_width_confirmed"] is not True:
                holds.append(("WALL_PARAPET_COPING_WIDTH_UNCONFIRMED",
                              f"{label}: enter and confirm the actual parapet top width the membrane covers under the coping "
                              f"(no width is assumed)"))
            else:
                top = lf_fr * _Fr(cw, 1200)
                facts["top_width_in"] = cw / 100
        op_words = ({"D_AND_R": "coping / cap flashing detached and reset (existing metal reused, no new coping material)",
                     "R_AND_R": "coping / cap flashing removed and replaced"}[op] if op else None)
        cov_words = ({"INSIDE_ONLY": "membrane up the full inside face only; nothing across the top (estimator-confirmed)",
                      "INSIDE_AND_TOP": "membrane up the full inside face and across the top under the coping"}[cov]
                     if cov else None)
        words["termination"] = "; ".join(w for w in (op_words, cov_words) if w) or None
    else:  
        if ww is None or p["wrap_top_width_confirmed"] is not True:
            holds.append(("WALL_PARAPET_WRAP_WIDTH_UNCONFIRMED",
                          f"{label}: confirm the parapet top width the wrap covers (10 in is offered, never assumed)"))
        if wd is None:
            holds.append(("WALL_PARAPET_WRAP_DROP_MISSING",
                          f"{label}: enter the actual exterior drop of the wrap down the outside face (no default)"))
        if ww is not None and p["wrap_top_width_confirmed"] is True and wd is not None:
            top, drop = lf_fr * _Fr(ww, 1200), lf_fr * _Fr(wd, 1200)
            facts["top_width_in"], facts["exterior_drop_in"] = ww / 100, wd / 100
            lines.append(ScopeLine(PARAPET_WRAP_BAR_ITEM, TERMINATION_BAR_CATEGORY_ID, lf, "LF", "AUTO",
                                   f"{PARAPET_CITATION}; {label} {lf:.2f} LF", provenance=LINE_PROVENANCE["PARAPET"], xact_code=None, material_profile_id=SYSTEM_ID))
            words["termination"] = (f"membrane wrapped across the top ({ww / 100:.2f} in confirmed) and down the outside "
                                    f"({wd / 100:.2f} in) to an outside termination bar — {lf:.2f} LF")
        else:
            words["termination"] = "membrane wrapped across the top to an outside termination bar (dimensions pending)"
    supersedes = False
    if inside is not None:
        total = inside + (top or 0) + (drop or 0)
        parts = [f"full inside face {_sf2(inside)} SF"]
        if top is not None and drop is None:
            parts.append(f"top under coping {_sf2(top)} SF")
            deriv.append(f"top under coping: {lf:.2f} ft × {cw / 100:.2f} in / 12 = {_sf4(top)} SF")
        if drop is not None:
            parts.append(f"wrap top {_sf2(top)} SF + outside drop {_sf2(drop)} SF")
            deriv.append(f"wrap top: {lf:.2f} ft × {ww / 100:.2f} in / 12 = {_sf4(top)} SF; outside drop: {lf:.2f} ft × "
                         f"{wd / 100:.2f} in / 12 = {_sf4(drop)} SF")
        sq = _sq_half_up(total)
        deriv.append(f"total {_sf4(total)} SF = {sq:.4f} SQ (rounded once, half up)")
        facts.update(top_SF=(_sf4(top) if top is not None else None), drop_SF=(_sf4(drop) if drop is not None else None),
                     total_SF=_sf4(total), total_SQ=f"{sq:.4f}", derivation="; ".join(deriv))
        lines.insert(0, ScopeLine(PARAPET_FLASHING_ITEM_FMT.format(label=label, parts=" + ".join(parts), total=_sf2(total)),
                                  PARAPET_FLASHING_CATEGORY_ID, sq, "SQ", "AUTO",
                                  f"{PARAPET_CITATION}; {facts['derivation']}", provenance=LINE_PROVENANCE["PARAPET"], xact_code=None,
                                  material_profile_id=SYSTEM_ID))
        supersedes = True
    c_holds, c_lines, c_fact = _cant_assess(label, lf, p["cant"], p["cant_existing"], p["cant_confirmed"],
                                            _parapet_cant_texts(label))
    holds.extend(c_holds)
    lines.extend(c_lines)
    words["cant"] = c_fact
    facts["words"] = dict(words)
    return {"run_LF": lf, "lines": lines, "facts": {"termination": words["termination"], "cant": words["cant"],
                                                    "parapet": facts},
            "holds": holds, "supersedes_edge_scope": supersedes}


def wall_assembly_scope(units):
    ""












    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a wall-run unit must be a record; got {u!r}")
        native = _is_native_parapet(u.get("edge_type"))          
        if u.get("edge_type") not in WALL_EDGE_TYPES and not native:
            out.append(None)
            continue
        rid, label = str(u.get("run_id") or "").strip(), str(u.get("label") or "").strip()
        if not rid or not label:
            raise ValueError(f"FRAME: a wall-run unit names its run and label; got {u!r}")
        lf = _wall_lf(u.get("run_LF"))
        des = u.get("designation")
        t, c, ce, cc = u.get("termination"), u.get("cant"), u.get("cant_existing"), u.get("cant_confirmed")
        if des is None:      
            raise ValueError(f"FRAME: wall run {rid}: the designation is null; a wall run is ORDINARY, PARAPET or UNSUPPORTED "
                             f"(an unanswered run is passed as ORDINARY by core), never a blank")
        if des not in WALL_DESIGNATIONS:
            raise ValueError(f"FRAME: wall run {rid}: unknown designation {des!r}; one of {WALL_DESIGNATIONS}")
        if t is not None and t not in WALL_TERMINATIONS:
            raise ValueError(f"FRAME: wall run {rid}: unknown termination {t!r}; one of {WALL_TERMINATIONS} or unanswered")
        _cant_validate(rid, c, ce, cc)
        par = u.get("parapet")
        if par is not None and des != "PARAPET":
            raise ValueError(f"FRAME: wall run {rid}: a parapet record is carried only by a PARAPET run (designation {des!r})")
        if native and des == "ORDINARY":
            if u.get("answered") is True:      
                out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                            "holds": [("WALL_PARAPET_NATIVE_TYPE_REVIEW",
                                       f"{label}: EagleView identifies this line as a PARAPET, but the saved answer treats it as "
                                       f"an ordinary wall. Choose Parapet (and enter its assembly) or Other unsupported wall; it "
                                       f"is never billed as an ordinary wall, and no ordinary answer is used.")],
                            "supersedes_edge_scope": False})
                continue
            des = "PARAPET"                      
        if des == "PARAPET":
            if par is None:
                out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                            "holds": [("WALL_PARAPET_DETAILS_PENDING",
                                       (f"{label}: EagleView identifies this line as a parapet; enter its height sections, its "
                                        f"top (coping or wrap) and its cant answers. Until then nothing is billed for it (a "
                                        f"parapet line never takes the ordinary 12″ leg).") if native else
                                       (f"{label}: the estimator identified this run as a parapet; enter its height sections, "
                                        f"its top (coping or wrap) and its cant answers. Until then the ordinary 12″ leg stays "
                                        f"and nothing else is billed for it; no earlier ordinary answer is used for the "
                                        f"parapet."))],
                            "supersedes_edge_scope": False})
            else:
                out.append(_parapet_assess(rid, label, lf, u.get("run_LF"), par,
                                           source=("NATIVE" if native else "DESIGNATED")))
            continue
        if des != "ORDINARY":
            out.append({"run_LF": lf, "lines": [], "facts": {"termination": None, "cant": None},
                        "holds": [("WALL_RUN_UNSUPPORTED_DESIGNATION",
                                   f"{label}: the estimator identified this run as an unsupported wall. Its assembly (full "
                                   f"height, coping or wrap) is not supported yet, so no termination or cant is billed for it and "
                                   f"no report can be exported; the ordinary 12″ leg alone is never presented as its complete "
                                   f"scope.")],
                        "supersedes_edge_scope": False})
            continue
        holds, lines, facts = [], [], {"termination": None, "cant": None}
        if t is None:
            holds.append(("WALL_TERMINATION_PENDING",
                          f"{label}: choose the top termination that matches the actual construction (termination bar, "
                          f"counterflashing, both, or no separate termination)"))
        else:
            facts["termination"] = _wall_termination_words(t, lf)
            if t in ("BAR", "BOTH"):
                lines.append(ScopeLine(WALL_TERMINATION_BAR_ITEM, TERMINATION_BAR_CATEGORY_ID, lf, "LF", "AUTO",
                                       f"{WALL_ASSEMBLY_CITATION}; {label} {lf:.2f} LF", provenance=LINE_PROVENANCE["WALL_ASSEMBLY"], xact_code=None,
                                       material_profile_id=SYSTEM_ID))
            if t in ("COUNTERFLASHING", "BOTH"):
                lines.append(ScopeLine(WALL_COUNTERFLASH_ITEM, "COUNTERFLASHING", lf, "LF", "AUTO",
                                       f"{WALL_ASSEMBLY_CITATION}; {label} {lf:.2f} LF", provenance=LINE_PROVENANCE["WALL_ASSEMBLY"], xact_code=None,
                                       material_profile_id=SYSTEM_ID))
        c_holds, c_lines, c_fact = _cant_assess(label, lf, c, ce, cc, _wall_cant_texts(label))
        holds.extend(c_holds)
        lines.extend(c_lines)
        facts["cant"] = c_fact
        out.append({"run_LF": lf, "lines": lines, "facts": facts, "holds": holds, "supersedes_edge_scope": False})
    return out


def expand_scope(iface, repair_factor: float = 1.0, **_kwargs):
    ""
















    iface, _convex_trs = _split_convex(iface)          
    iface, _mixed_trs = _split_mixed(iface)            
    out = []
    sf = float(iface.affected_SF)

    
    
    
    
    
    
    
    leg_sf = sum(float(e.contact_LF) * WALL_LEG_FT for e in iface.edges
                 if e.edge_type in WALL_EDGE_TYPES and float(e.contact_LF) > 0)

    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    _appurt_lines = _appurtenance_lines(iface)
    _patch_billed = any(l.category_id == PATCH_CATEGORY_ID for l in _appurt_lines)
    
    
    _valleys = _valley_details(iface)
    _channel_sf = sum(d["channel_SF"] for d in _valleys)
    if _valleys and not _channel_sf < sf:
        raise ValueError(f"FRAME: the valley channel(s) {_channel_sf!r} SF reach the whole facet area {sf!r} SF; core must hold.")

    if sf > 0 and not _patch_billed:
        out.append(ScopeLine(FIELD_ITEM, FIELD_CATEGORY_ID, round((sf - _channel_sf) / 100.0, 4), "SQ", "AUTO",
                             FIELD_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_OWN, "FIELD_AREA", round((sf - _channel_sf) / 100.0, 4), "SQ", SYSTEM_ID,
                                                gross_SF=float(sf), channel_SF=float(_channel_sf))))            
    out.extend(_valley_lines(_valleys))                 

    
    
    
    
    
    
    
    
    
    
    if leg_sf > 0:
        out.append(ScopeLine(WALL_LEG_ITEM, FIELD_CATEGORY_ID, round(leg_sf / 100.0, 4), "SQ", "AUTO",
                             WALL_LEG_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_ADD, "WALL_LEG", round(leg_sf / 100.0, 4), "SQ", SYSTEM_ID)))   

    out.extend(_appurt_lines)   

    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    tie_in_sf = sum(_boundary_run_LF(e) * float(e.tie_in_extent_ft) for e in iface.edges
                    if e.edge_type == SYSTEM_BOUNDARY and float(e.tie_in_extent_ft) > 0
                    and _boundary_run_LF(e) > 0)
    if tie_in_sf > 0:
        out.append(ScopeLine(TIE_IN_ITEM, FIELD_CATEGORY_ID, round(tie_in_sf / 100.0, 4), "SQ", "AUTO",
                             TIE_IN_CITATION, material_profile_id=SYSTEM_ID,
                             field_receipt=_FMR(_ADD, "SYSTEM_BOUNDARY_TIE_IN", round(tie_in_sf / 100.0, 4), "SQ",
                                                SYSTEM_ID)))                                                    

    
    
    
    
    
    for e in iface.edges:
        _ed = getattr(e, "edge_detail", None)
        if isinstance(_ed, dict) and _ed.get("kind") == VALLEY_ASSEMBLY_KIND:   
            continue
        if _ed is not None:                                  
            out.extend(_edge_assembly_lines(e))
            continue
        if e.edge_type in DRIP_EDGE_TYPES and float(e.edge_total_LF) > 0 \
                and float(e.contact_LF) >= CAP_THRESHOLD * float(e.edge_total_LF):
            out.append(ScopeLine("Drip edge", "DRIP_EDGE", round(float(e.edge_total_LF), 2), "LF",
                                 "CONFIRM", "IRC drip edge", material_profile_id=SYSTEM_ID))

    
    
    
    
    
    _reinf_lines = _reinforcement_lines(iface)
    _reinf = _reinf_lines[0] if len(_reinf_lines) == 1 else None
    if _reinf is not None:
        out.append(_reinf)
    elif len(_reinf_lines) > 1:                         
        out.extend(_reinf_lines)
    out.extend(_splice_lines(iface))                    
    out.extend(_convex_lines(_convex_trs))              
    out.extend(_mixed_membrane_lines(_mixed_trs))       
    return out


















ISO_BOARD_CATEGORY_ID = "ROOF_ISO_INSULATION_BOARD"       
COVER_BOARD_CATEGORY_ID = "ROOF_COVER_BOARD"              
BOARD_CATEGORY = {"ISO": ISO_BOARD_CATEGORY_ID, "COVER": COVER_BOARD_CATEGORY_ID}

LAYER_MATERIALS = {
    "ASSEMBLY": {"MODBIT_BASE_CAP": ("existing modified-bitumen roof system (base ply + cap ply)", ("base ply", "cap ply"))},
    "PLY": {"MODBIT_CAP_PLY": ("additional existing modified-bitumen cap ply", ("cap ply",)),
            "MODBIT_BASE_PLY": ("additional existing modified-bitumen base ply", ("base ply",))},
    "COVERING": {"BUILT_UP": ("existing built-up roofing", ()),
                 "ASPHALT_SHINGLE": ("existing asphalt shingles", ()),
                 "WOOD_SHAKE": ("existing wood shakes", ())},
}
BOARD_MATERIALS = {"ISO": {"POLYISO": "polyisocyanurate (ISO) insulation board"},
                   "COVER": {"GYPSUM": "gypsum cover board", "HD_POLYISO": "high-density polyiso cover board",
                             "WOOD_FIBER": "wood-fiber cover board", "PERLITE": "perlite cover board"}}
LAYER_BOARD_ITEM_FMT = "{words}, {t} in — installed board (physical installed-layer area; Remove & Replace, like kind)"
LAYER_BOARD_CITATION = ("The estimator confirmed this board's "
                        "material, thickness, whole-facet area and a like-kind Remove & Replace. Physical installed area of the "
                        "facet (no waste, no laps); one line per installed layer. Not priced.")



SHEATHING_OVERLAY_CATEGORY_ID = "ROOF_SHEATHING_OVERLAY"  
LAYER_SURFACE_WORK = {
    "SHEATHING_OVERLAY": ("Add sheathing overlay",
                          "Sheathing overlay on the existing surface — area entered by the estimator; board type, thickness and fastening not "
                          "specified", SHEATHING_OVERLAY_CATEGORY_ID, "SF",
                          "Adds sheathing over the existing surface, only for the area you enter. It does not add tear-off, deck repair, "
                          "fasteners or a board type."),
}
LAYER_SURFACE_CITATION = ("The estimator marked the surface unsuitable, chose this work and entered its area. No waste, sheet count, thickness, "
                          "fastening or price is added.")
LAYER_RECOVER_UNRULED = "LAYER_STACK_RECOVER_UNRULED"
LAYER_MATERIAL_UNKNOWN = "LAYER_STACK_MATERIAL_UNKNOWN"


def _layer_thickness_words(t):
    ""




    from decimal import Decimal
    s = format(Decimal(repr(float(t))), "f")
    whole, _, frac = s.partition(".")
    return f"{whole}.{frac.ljust(2, '0')}"


def layer_stack_scope(units):
    ""








    out = []
    for u in units or ():
        if not isinstance(u, dict):
            raise ValueError(f"FRAME: a layer-stack unit must be a record; got {u!r}")
        fid, label = str(u.get("face_id") or ""), str(u.get("label") or "")
        area = u.get("area_SF")
        if not fid or not label or isinstance(area, bool) or not isinstance(area, (int, float)) or not (area == area) \
                or not float(area) > 0:
            raise ValueError(f"FRAME: a layer-stack unit names its facet, label and positive physical area; got {u!r}")
        area = float(area)
        layers = list(u.get("layers") or ())
        holds, removal, retained, installed, lines = [], [], [], [], []
        for lay in layers:
            kind, mat = lay.get("kind"), lay.get("material")
            if kind == "BOARD":
                words = BOARD_MATERIALS.get(lay.get("board_type"), {}).get(mat)
                if words is None:
                    raise ValueError(f"FRAME: facet {fid}: layer {lay.get('layer_id')}: {mat!r} is not a "
                                     f"{lay.get('board_type')} board material this covering records "
                                     f"({sorted(BOARD_MATERIALS.get(lay.get('board_type'), {}))})")
                fact = {"layer_id": lay["layer_id"], "kind": "BOARD", "board_type": lay["board_type"], "material": mat,
                        "words": words, "thickness_in": float(lay["thickness_in"]), "plies": [], "SF": area}
                if lay["operation"] == "RETAIN":
                    retained.append(fact)
                    continue
                removal.append({**fact, "operation": lay["operation"]})
                if lay["operation"] == "R_AND_R":
                    cat = BOARD_CATEGORY[lay["board_type"]]
                    installed.append({**fact, "category_id": cat})
                    lines.append(ScopeLine(LAYER_BOARD_ITEM_FMT.format(words=words[:1].upper() + words[1:],
                                                                       t=_layer_thickness_words(lay["thickness_in"])),
                                           cat, area, "SF", "CONFIRM", LAYER_BOARD_CITATION, provenance=LINE_PROVENANCE["LAYER_BOARD"], material_profile_id=SYSTEM_ID))
                continue
            spec = LAYER_MATERIALS.get(kind, {}).get(mat)
            if spec is None:
                raise ValueError(f"FRAME: facet {fid}: layer {lay.get('layer_id')}: {mat!r} is not a {kind} this covering "
                                 f"records ({sorted(LAYER_MATERIALS.get(kind, {}))})")
            words, plies = spec
            fact = {"layer_id": lay["layer_id"], "kind": kind, "board_type": None, "material": mat, "words": words,
                    "thickness_in": None, "plies": list(plies), "SF": area}
            if lay["operation"] == "RETAIN":
                retained.append(fact)
                holds.append((LAYER_RECOVER_UNRULED,
                              f"{label}: the {words} is set to stay in place under the new roof. FRAME does not support installing "
                              f"this roof over a covering that stays. Change that layer to Remove, or clear the layer details if they are "
                              f"not known yet."))
                continue
            removal.append({**fact, "operation": "REMOVE"})
        work = u.get("surface_work")                                                       
        if work is not None:
            spec = LAYER_SURFACE_WORK.get(work.get("choice"))
            sf = work.get("area_SF")
            if spec is None or isinstance(sf, bool) or not isinstance(sf, (int, float)) or not 0 < float(sf) <= round(area, 4):   
                raise ValueError(f"FRAME: facet {fid}: surface work {work!r} is not work this covering records for an area within the facet")
            _choice, item, cat, unit, _help = spec
            installed.append({"layer_id": work["layer_id"], "kind": "SURFACE", "board_type": work["choice"], "material": work["choice"],
                              "words": _layer_surface_words(work["choice"]), "thickness_in": None, "plies": [], "SF": float(sf),
                              "category_id": cat})
            lines.append(ScopeLine(item, cat, float(sf), unit, "CONFIRM", LAYER_SURFACE_CITATION, provenance=LINE_PROVENANCE["LAYER_SURFACE"], material_profile_id=SYSTEM_ID))
        if holds:
            out.append({"holds": holds, "removal_facts": [], "retained": [], "installed": [], "lines": []})
            continue
        out.append({"holds": [], "removal_facts": removal, "retained": retained, "installed": installed, "lines": lines})
    return out


def _layer_surface_words(choice):
    ""
    return LAYER_SURFACE_WORK[choice][1].split(" — ")[0].lower()


def layer_surface_options():
    ""
    return [{"id": k, "label": v[0], "unit": v[3], "help": v[4]} for k, v in LAYER_SURFACE_WORK.items()]




_EDGE_PICTURE_PARTS = {
    "SUPPORT": {"d": "M8 36H112V45H8ZM88 45H104V65H88Z", "role": "support"},
    "COVERING": {"d": "M8 25H108V33H8Z", "role": "covering"},
    "OLD_METAL": {"d": "M56 30H122V56", "role": "removed"},
    "NEW_METAL": {"d": "M62 34H118V58L124 62", "role": "added"},
    "TOP_PLY": {"d": "M8 18H108V23H8Z", "role": "covering"},
    "STRIP": {"d": "M40 18H114V23H40Z", "role": "added_strip"},
}


def _edge_picture(alt, *parts):
    return {"alt": alt, "view": [150, 70], "shapes": [dict(_EDGE_PICTURE_PARTS[p]) for p in ("SUPPORT", "COVERING", *parts)]}


EDGE_ASSEMBLY_OPTIONS = {
    
    "installed_setting": "application",
    "questions": {"existing": "How is the roof covering installed now?", "proposed": "How will the new one be installed?",
                  "operations": "What work is wanted at these edges?", "metals": "Which metal?", "methods": "How does the new metal go in?",
                  "strip": "How wide is the strip?"},
    "missing": {"operations": "the work", "metals": "the metal", "methods": "how the metal goes in", "strip": "the strip width"},
    "installations": {"TORCH": "Torch-down", "COLD_ADHESIVE": "Cold-applied", "HOT_MOPPED": "Hot-mopped", "SELF_ADHERING": "Self-adhered",
                      "UNKNOWN": "Not known"},
    "operations": [
        {"id": "R_AND_R", "label": "Replace the existing metal", "phrase": "Replace existing",
         "help": "Choose this when metal is there now and it comes off. Records taking the old metal off and putting new metal on.",
         "picture": _edge_picture("The existing edge metal comes off and new metal goes on.", "OLD_METAL", "NEW_METAL")},
        {"id": "INSTALL_ONLY", "label": "Install new metal where there is none", "phrase": "Install new",
         "help": "Choose this when there is no metal on the edge now. Records new metal only, with nothing to take off.",
         "picture": _edge_picture("An edge with no metal gets new metal.", "NEW_METAL")},
    ],
    "metals": [
        {"id": "DRIP_EDGE", "label": "Drip edge", "help": "Adds drip edge along the full length of each selected edge. It does not add a gutter apron."},
        {"id": "GUTTER_APRON", "label": "Gutter apron",
         "help": "Adds a gutter apron along the full length of each selected edge. It does not add drip edge."},
    ],
    "methods": [
        {"id": "METHOD_1", "label": "Metal set between the roofing plies", "strip_widths_in": [],
         "help": "Adds the metal and roofing mastic along the edge. It does not add a strip of cap sheet.",
         "picture": _edge_picture("The metal sits between the roofing plies.", "NEW_METAL", "TOP_PLY")},
        {"id": "METHOD_2", "label": "Metal covered with a strip of cap sheet", "strip_widths_in": [6.0, 8.0],
         "help": "Adds the metal, roofing mastic and a strip of cap sheet over the metal. You choose how wide the strip is.",
         "picture": _edge_picture("A strip of cap sheet covers the top of the metal.", "NEW_METAL", "STRIP")},
    ],
}


def edge_assembly_options():
    ""
    from copy import deepcopy
    return deepcopy(EDGE_ASSEMBLY_OPTIONS)



_LAYER_KIND_LABELS = {"ASSEMBLY": "Complete roof system", "PLY": "Additional ply", "COVERING": "Other covering"}
_LAYER_BOARD_LABELS = {"ISO": "Insulation board", "COVER": "Cover board"}
_LAYER_DECK_LABELS = {"CONTINUOUS_WOOD": "Continuous wood deck", "SPACED_WOOD": "Spaced wood decking", "CONCRETE": "Concrete deck", "STEEL": "Steel deck"}


def layer_entry_words():
    ""
    said = layer_stack_vocabulary()
    return {"layers": {k: {"label": _LAYER_KIND_LABELS[k], "materials": dict(v)} for k, v in said["layers"].items()},
            "boards": {k: {"label": _LAYER_BOARD_LABELS[k], "materials": dict(v)} for k, v in said["boards"].items()},
            "decks": dict(_LAYER_DECK_LABELS)}


def layer_stack_vocabulary():
    ""

    return {"layers": {k: {m: w for m, (w, _p) in v.items()} for k, v in LAYER_MATERIALS.items()},
            "boards": {k: dict(v) for k, v in BOARD_MATERIALS.items()}}












LOW_SLOPE_KINDS = ("DRAIN", "PITCH_POCKET", "CUSTOM_PAN", "EXPANSION_JOINT", "SCUPPER", "CURB")
_LOW_SLOPE_MEMBRANE_WORDS = {
    "DRAIN": "the modified-bitumen membrane at the drain is the marker's own repair patch, or the facet replacement; no separate "
             "membrane line is added",
    "PITCH_POCKET": "the modified-bitumen membrane at the pitch pocket is the marker's own repair patch, or the facet replacement; "
                    "no separate membrane line is added",
    "CUSTOM_PAN": "the membrane adjoining the pan is not computed here; any adjacent membrane work is held",
    "EXPANSION_JOINT": "an expansion joint is recorded as identity only; no membrane or joint work is computed",
    
    
    "SCUPPER": "the modified-bitumen membrane at the scupper flange is work already in this scope (the marker's repair "
               "patch, the wall run or the edge run); no separate scupper membrane line is added",
    "CURB": "the curb's disturbed base and cap flashing plies are modified-bitumen plies (Modified-bitumen curb flashing ply), each "
            "the full resulting curb height plus its confirmed roof lap; the patched or replaced field sheet is unchanged",
}
_LOW_SLOPE_B_KINDS = ("SCUPPER", "CURB")   


def low_slope_component_scope(request):
    ""








    from shared_category_registry import (low_slope_line_spec as _ls_spec, LOW_SLOPE_LINE_CITATION as _ls_cite,
                                          LOW_SLOPE_LINE_PROVENANCE as _ls_from)
    kind = str((request or {}).get("kind") or "")
    if kind not in LOW_SLOPE_KINDS:
        return {"supersede": None, "facts": [], "refuse": f"{kind!r} is not a shared low-slope component kind", "lines": []}
    out = []
    for ent in ((request or {}).get("lines") or ()):
        part, op = str(ent.get("part")), str(ent.get("operation"))
        if kind in _LOW_SLOPE_B_KINDS:     
            from shared_category_registry import (low_slope_b_line_spec as _b_spec, LOW_SLOPE_B_LINE_CITATION as _b_cite,
                                                  LOW_SLOPE_B_LINE_PROVENANCE as _b_from)
            try:
                cat, unit, item = _b_spec(kind, part, op, SYSTEM_ID)
            except KeyError as exc:
                return {"supersede": None, "facts": [], "refuse": str(exc), "lines": []}
            q = ent.get("quantity")
            if isinstance(q, bool) or not isinstance(q, (int, float)) or not (q == q) or q <= 0:
                return {"supersede": None, "facts": [], "refuse": f"{part} {op}: no positive requested quantity", "lines": []}
            out.append(ScopeLine(item, cat, q, unit, "CONFIRM", _b_cite, provenance=_b_from, material_profile_id=SYSTEM_ID))
            continue
        try:
            cat, item = _ls_spec(kind, part, op)
        except KeyError as exc:
            return {"supersede": None, "facts": [], "refuse": str(exc), "lines": []}
        out.append(ScopeLine(item, cat, 1, "EA", "CONFIRM", _ls_cite, provenance=_ls_from, material_profile_id=SYSTEM_ID))
    return {"supersede": {"category_id": "UNMAPPED", "unit": "EA", "qty": 1, "gate": "CONFIRM",
                          "item_default": "User-defined appurtenance", "citation_prefix": "user-defined",
                          "material_profile_id": SYSTEM_ID},
            "facts": [_LOW_SLOPE_MEMBRANE_WORDS[kind]],
            "refuse": None,
            "lines": out}
