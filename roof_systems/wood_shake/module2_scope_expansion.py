
""




























import math
from fractions import Fraction   
from dataclasses import dataclass, field
from typing import Mapping, Optional

from shared_category_registry import user_category_or_unmapped as _user_category_or_unmapped


from appurtenance_types import size_suggests_mislabel as _size_suggests_mislabel



PIPE_JACK_ITEM = {"PIPE": "Pipe-jack flashing",
                  "PIPE_6": "Pipe-jack flashing - 6 in pipe",
                  "PIPE_8": "Pipe-jack flashing - 8 in pipe"}
from appurtenance_types import mislabel_citation as _mislabel_citation
from appurtenance_types import is_run_category as _is_run_category
from wood_shake_geometry import three_course_extent_ft    
from wood_shake_geometry import SYSTEM_ID as _SYSTEM_ID   


from wood_shake_geometry import EXPOSURE_IN, SHAKE_WIDTH_IN
from wood_shake_geometry import APPURTENANCE_BASE_CLEARANCE_IN   
from wood_shake_geometry import DEFAULT_SHAKE_MEASUREMENTS as _DEFAULT_SHAKE_MEASUREMENTS
from scope_contract import (CAP_THRESHOLD,                 
                            METAL_EXPOSED, METAL_CONCEALED, METAL_NONE, METAL_MEMBRANE, METAL_UNKNOWN,
                            TRANSITION_METAL_VALUES, Edge, Appurt, Transition, M1Interface, ScopeLine)


SHAKES_PER_SQ    = 14400.0 / (SHAKE_WIDTH_IN * EXPOSURE_IN)










CSSB_INTERLAYMENT_STRIP_IN = 18.0
VALLEY_IWS_BAND_FT = 3.0    
                            
                            

STEEP_TIERS = ("7-9", "10-12", ">12")   



def transition_emits_flashing(metal: Optional[str], *, fired_by_path_a: bool) -> bool:
    ""


















    _require_metal(metal)
    if metal in (METAL_EXPOSED, METAL_CONCEALED):
        return True
    return metal in (None, METAL_UNKNOWN) and bool(fired_by_path_a)


def transition_emits_underlayment(metal: Optional[str]) -> bool:
    ""
    _require_metal(metal)
    return metal != METAL_MEMBRANE


def _require_metal(metal: Optional[str]) -> None:
    
    
    if metal is not None and metal not in TRANSITION_METAL_VALUES:
        raise ValueError(f"unknown transition metal value {metal!r}; expected one of {TRANSITION_METAL_VALUES}")




def _shakes_per_sq(width_in=SHAKE_WIDTH_IN, exposure_in=EXPOSURE_IN):
    width = float(width_in)
    exposure = float(exposure_in)
    if width <= 0 or exposure <= 0:
        raise ValueError("shake width and exposure must be greater than 0")
    return 14400.0 / (width * exposure)

def _shake_count(affected_SF, repair_factor, width_in=SHAKE_WIDTH_IN, exposure_in=EXPOSURE_IN):
    
    
    
    
    
    
    
    
    
    
    
    
    _shakes_per_sq(width_in, exposure_in)          
    q = (Fraction(affected_SF) / 100 * 14400 / (Fraction(float(width_in)) * Fraction(float(exposure_in)))
         * Fraction(repair_factor))
    if q == 0:
        return 0
    if q < 0:
        return math.ceil(q)
    m = math.floor(1000 * q + Fraction(1, 2))
    return max(1, math.ceil(Fraction(m, 1000)))




_DISPUTE_DEPENDENT_CATEGORIES = frozenset({"SHAKE_FIELD_RR", "FIELD_FELT", "APPURT_IWS", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE"})


def _appurt_iws_SF(a):
    ""
















    bw, bh = a.flashing_base_w_ft, a.flashing_base_h_ft
    
    
    
    _overlap = float(a.iws_overlap_SF or 0.0)
    if bw is not None and bh is not None:
        allowance_ft = APPURTENANCE_BASE_CLEARANCE_IN / 12.0
        return max(0.0, (bw + 2.0 * allowance_ft) * (bh + 2.0 * allowance_ft) - bw * bh - _overlap)
    if a.iws_zone_SF is not None:
        return max(0.0, float(a.iws_zone_SF) - _overlap)
    return float(a.affected_SF)

def _felt_interlayment_ratio(exposure_in):
    ""









    if exposure_in is None or float(exposure_in) <= 0:
        raise ValueError(
            f"exposure_in must be positive to scope felt interlayment (18\"/exposure); got {exposure_in!r}")
    return CSSB_INTERLAYMENT_STRIP_IN / float(exposure_in)

def _felt_sq(affected_SF, exposure_in):
    ""
    return affected_SF * _felt_interlayment_ratio(exposure_in) / 100.0

def _continuous_run(contact, total):
    ""
    if total > 0 and contact >= CAP_THRESHOLD * total:
        return total, True
    return contact, False

_CHIMNEY_CODE = {"S": "RFG FLCH<", "A": "RFG FLCH", "L": "RFG FLCH>"}


IWS_ROLL_WIDTH_IN = 36.0          
EAVE_IWS_INSIDE_WALL_IN = 24.0    
_EAVE_IWS_DEFAULT_SOFFIT_IN = 12.0  


def eave_iws_coverage(eave_LF, soffit_depth_in):
    ""





    defaulted = soffit_depth_in in (None, "")
    soffit = _EAVE_IWS_DEFAULT_SOFFIT_IN if defaulted else float(soffit_depth_in)
    run_in = soffit + EAVE_IWS_INSIDE_WALL_IN
    coverage = round(float(eave_LF) * run_in / 12.0, 2)
    layers = 1 if run_in <= IWS_ROLL_WIDTH_IN else 2
    return coverage, layers, defaulted


def _eave_iws_citation(basis):
    ""

    code, existing = bool(basis.get("code")), bool(basis.get("existing"))
    if code and existing:
        return "IRC R905.1.2 / CSSB code minimum AND match-existing eave protection"
    if code:
        return "IRC R905.1.2 / CSSB / MABCD code-required eave protection"
    return "Match-existing eave protection"



def interface_profile(iface: M1Interface) -> dict:
    ""







    p = iface.measured_profile or {}
    return {"width_in": float(p.get("width_in", SHAKE_WIDTH_IN)),
            "exposure_in": float(p.get("exposure_in", EXPOSURE_IN)),
            "length_in": float(p.get("length_in", _DEFAULT_SHAKE_MEASUREMENTS["length_in"]))}











MIXED_SHAKE_MODES = ("SHAKE_ONLY", "BOTH_REPLACED", "MODBIT_ONLY_RR")
MIXED_METAL_WIDTHS_IN = (14.0, 20.0)     
MIXED_STARTER_ITEM_FMT = ("Wood shake starter \u2014 mixed pitch transition {run}: starter course on {shake} a few inches above "
                          "the seam with the membrane (exact offset not established), {lf} LF along the run")
MIXED_STARTER_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) \u2014 wood starter course placed a few inches above the "
                          "transition seam (offset not ruled), then the first shake course with felt; measured once along the "
                          "run")
MIXED_METAL_ITEM_FMT = ("Transition flashing \u2014 mixed pitch transition {run}: {w}\u2033 metal on the {shake} shake side "
                        "along the full run, raising the shake butts so the shakes can breathe (not ventilation), {lf} LF")
MIXED_METAL_CITATION = ("Owner field ruling MB-01 Q3 (2026-11-25) / OD-R3-3(c) (2026-11-28) \u2014 metal the full length of the "
                        "mixed transition on the wood-shake side, 14 in default, 20 in override (an attribute, not extra "
                        "length); it lets the shakes breathe and is not a ventilation item")


def _split_mixed(iface):
    ""

    trs = list(getattr(iface, "transitions", None) or ())
    mixed = [t for t in trs if getattr(t, "mixed_mode", None) is not None]
    if not mixed:
        return iface, []
    from dataclasses import replace as _dc_replace
    return _dc_replace(iface, transitions=[t for t in trs if getattr(t, "mixed_mode", None) is None]), mixed


def _mixed_shake_lines(trs):
    ""
    lines = []
    for t in trs:
        mode, side = getattr(t, "mixed_mode", None), getattr(t, "mixed_side", None)
        run = tuple(str(e) for e in (getattr(t, "mixed_edge_ids", None) or ()))
        shake = getattr(t, "mixed_shake_face_id", None)
        slf, mlf, w = (getattr(t, k, None) for k in ("mixed_starter_LF", "mixed_metal_LF", "mixed_metal_width_in"))
        nums = (slf, mlf, w)
        if (mode not in MIXED_SHAKE_MODES or side != "SHAKE" or not run or not shake
                or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or not v > 0 for v in nums)
                or float(w) not in MIXED_METAL_WIDTHS_IN or abs(float(slf) - float(mlf)) > 1e-9
                or bool(getattr(t, "selected", False))
                or any(getattr(t, k, None) is not None for k in ("mixed_tie_in_SF", "mixed_strip_SF"))):
            raise ValueError(f"FRAME: a mixed pitch transition reached the wood-shake package without complete, consistent "
                             f"shake-side facts (mode {mode!r}, side {side!r}, run {run!r}, shake {shake!r}, starter / metal "
                             f"/ width {nums!r}); core must hold such a break (transition_events \u00a71j).")
        words = dict(run="+".join(run), shake=shake, lf=f"{float(slf):.2f}")
        lines.append(ScopeLine(MIXED_STARTER_ITEM_FMT.format(**words), "STARTER", round(float(slf), 2), "LF", "AUTO",
                               MIXED_STARTER_CITATION))
        lines.append(ScopeLine(MIXED_METAL_ITEM_FMT.format(w=f"{float(w):g}", **words), "TRANSITION_FLASH",
                               round(float(mlf), 2), "LF", "AUTO", MIXED_METAL_CITATION))
    return lines



def expand_scope(iface: M1Interface, repair_factor: float = 1.0):
    ""






    iface, _mixed_trs = _split_mixed(iface)   
    out = []
    sf = iface.affected_SF
    _dims = interface_profile(iface)   

    
    if sf > 0:
        if iface.is_replacement:
            
            
            
            
            
            
            out.append(ScopeLine("Wood shakes, hand split (full slope replacement)", "SHAKE_FIELD_RR",
                                 round(sf / 100.0, 4), "SQ", "AUTO", "CSSB wood-shake installation methodology"))
        else:
            out.append(ScopeLine("Wood shakes, hand split", "SHAKE_FIELD_RR",
                                 _shake_count(sf, repair_factor, _dims["width_in"], _dims["exposure_in"]),
                                 "EA", "AUTO", "CSSB wood-shake repair methodology"))  
        out.append(ScopeLine("30# felt", "FIELD_FELT",
                             round(_felt_sq(sf, _dims["exposure_in"]), 4), "SQ", "AUTO",
                             "CSSB interwoven underlayment"))

    
    if iface.valley_LF_in_scope > 0:
        vlf = iface.valley_LF_in_scope
        out.append(ScopeLine("Valley metal (W or open)", "VALLEY_METAL",
                             round(vlf, 2), "LF", "AUTO", "CSSB valley metal; IRC flashing"))
        out.append(ScopeLine("Valley underlayment (IWS)", "IWS",
                             round(vlf * VALLEY_IWS_BAND_FT, 2), "SF", "AUTO",
                             "Code roll-roofing equivalent; IWS standard"))  

    
    by_type = {}
    for e in iface.edges:
        by_type.setdefault(e.edge_type, []).append(e)

    for e in iface.edges:
        t = e.edge_type
        if t == "RIDGE" and e.contact_LF > 0:
            q, full = _continuous_run(e.contact_LF, e.edge_total_LF)
            out.append(ScopeLine("Ridge caps", "RIDGE_CAPS", round(q, 2), "LF", "AUTO",
                                 "CSSB ridge detail"))
        elif t == "HIP" and e.contact_LF > 0:
            q, full = _continuous_run(e.contact_LF, e.edge_total_LF)
            out.append(ScopeLine("Hip caps", "HIP_CAPS", round(q, 2), "LF", "AUTO",
                                 "CSSB hip detail"))
        elif t == "EAVE" and e.contact_LF > 0:
            out.append(ScopeLine("Wood shake starter", "STARTER", round(e.contact_LF, 2),
                                 "LF", "AUTO", "CSSB / mfr starter"))
        elif t == "STEPFLASH" and e.contact_LF > 0:
            out.append(ScopeLine("Step flashing", "STEP_FLASH", round(e.contact_LF, 2),
                                 "LF", "AUTO", "IRC flashing; mfr"))
        elif t == "FLASHING" and e.contact_LF > 0:
            out.append(ScopeLine("End-wall flashing", "ENDWALL_FLASH", round(e.contact_LF, 2),
                                 "LF", "AUTO", "IRC flashing; mfr"))
        elif t in ("EAVE_DRIP", "RAKE"):
            pass  

    
    for e in iface.edges:
        if e.edge_type in ("EAVE", "RAKE") and e.edge_total_LF > 0:
            if e.contact_LF >= CAP_THRESHOLD * e.edge_total_LF:
                out.append(ScopeLine("Drip edge", "DRIP_EDGE", round(e.edge_total_LF, 2),
                                     "LF", "CONFIRM", "IRC drip edge"))

    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    _tie_in_ft = (three_course_extent_ft({"width_in": _dims["width_in"],
                                          "exposure_in": _dims["exposure_in"],
                                          "length_in": _dims["length_in"]})
                  if iface.transitions else 0.0)
    for tr in iface.transitions:
        path_a = tr.edge_total_LF > 0 and tr.contact_LF >= CAP_THRESHOLD * tr.edge_total_LF
        path_b = bool(getattr(tr, "selected", False)) and tr.edge_total_LF > 0
        path_r = bool(getattr(tr, "replaced", False)) and tr.edge_total_LF > 0
        fired = path_a or path_b or path_r                                    
        if not fired:
            continue
        metal = getattr(tr, "metal", None)
        if path_b and metal is None:
            metal = METAL_EXPOSED      
        tlf = tr.edge_total_LF
        if transition_emits_flashing(metal, fired_by_path_a=path_a):          
            out.append(ScopeLine("Transition flashing", "TRANSITION_FLASH", round(tlf, 2),
                                 "LF", "CONFIRM", "mfr pitch-transition detail"))
        if transition_emits_underlayment(metal):                              
            out.append(ScopeLine("Transition underlayment", "IWS", round(tlf * _tie_in_ft, 2),
                                 "SF", "CONFIRM", "CSSB felt interlay; IWS standard at pitch transition"))  

    
    seen_groups = set()
    for a in iface.appurts:
        if not a.contacted:
            continue
        gid = a.group if a.group is not None else id(a)
        if gid in seen_groups:
            continue            
        seen_groups.add(gid)

        _iws_sf = _appurt_iws_SF(a)
        if _iws_sf > 0:
            out.append(ScopeLine("Appurtenance IWS", "APPURT_IWS", round(_iws_sf, 2),
                                 "SF", "AUTO", "IWS standard around appurtenance"))
        ty = a.type.upper()
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        _mis = _size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
        
        
        
        
        
        
        
        
        
        
        
        
        
        if ty == "CHIMNEY":
            _line = ScopeLine("Chimney flashing", "CHIMNEY_FLASH", 1, "EA", "CONFIRM",
                              "mfr / IRC flashing", _CHIMNEY_CODE.get(a.size_class, "RFG FLCH"))
        elif ty == "SKYLIGHT":
            _line = ScopeLine("Skylight flashing", "SKYLIGHT_FLASH", 1, "EA", "CONFIRM",
                              "mfr flashing kit")
        elif ty in PIPE_JACK_ITEM:
            
            
            
            _line = ScopeLine(PIPE_JACK_ITEM[ty], "PIPE_JACK_FLASH", 1, "EA", "AUTO",
                              "mfr / IRC flashing")
        elif ty == "TURTLE":
            _line = ScopeLine("Turtle / box vent", "BOX_VENT", 1, "EA", "AUTO", "mfr")
        elif ty == "TURBINE":
            _line = ScopeLine("Turbine vent", "TURBINE_VENT", 1, "EA", "AUTO", "mfr")
        elif ty == "POWER_VENT":
            
            
            
            
            
            
            
            _line = ScopeLine("Power attic vent", "POWER_VENT", 1, "EA", "CONFIRM",
                              "mfr; roof-mount powered attic ventilator")
        elif ty == "VENT_CAP":
            
            
            
            
            _line = ScopeLine("Exhaust cap - through roof", "VENT_CAP", 1, "EA", "AUTO",
                              "mfr / IRC flashing")
        else:
            
            
            
            
            
            
            
            
            
            label = str(a.other_label).strip() if a.other_label else ""
            
            
            
            
            
            _cat = ("UNMAPPED" if _is_run_category(a.other_category)
                    else _user_category_or_unmapped(a.other_category))
            _line = ScopeLine(
                label or "User-defined appurtenance",
                _cat,
                1, "EA", "CONFIRM", "user-defined")
        
        
        if _mis is not None:
            _line.gate = "CONFIRM"
            _line.citation = f"{_line.citation}{_mislabel_citation(_mis)}"
        out.append(_line)

    out.extend(_mixed_shake_lines(_mixed_trs))   

    
    if sf > 0 and iface.facet_pitch_tier in STEEP_TIERS:
        out.append(ScopeLine("Steep charge", "STEEP_CHARGE", round(sf / 100.0, 4), "SQ",
                             "AUTO", "labor standard"))
    if sf > 0 and iface.high_slope_user_flag:
        out.append(ScopeLine("High-slope charge", "HIGH_SLOPE_CHARGE", round(sf / 100.0, 4),
                             "SQ", "CONFIRM", "labor standard"))

    
    
    
    
    
    
    
    _disputes = [m for m in (_size_suggests_mislabel(a.type, a.other_category, a.width_ft, a.height_ft)
                             for a in iface.appurts if a.contacted) if m is not None]
    if _disputes:
        _clause = _mislabel_citation(_disputes[0])
        for _l in out:
            if _l.category_id in _DISPUTE_DEPENDENT_CATEGORIES and _clause not in (_l.citation or ""):
                _l.gate = "CONFIRM"
                _l.citation = f"{_l.citation}{_clause}"

    
    
    for _line in out:
        _line.material_profile_id = _SYSTEM_ID
    return out






def _has(lines, category_id, qty=None, unit=None, gate=None, tol=0.02):
    for l in lines:
        if l.category_id != category_id:
            continue
        if qty is not None and abs(l.qty - qty) > tol:
            continue
        if unit is not None and l.unit != unit:
            continue
        if gate is not None and l.gate != gate:
            continue
        return True
    return False

def _none(lines, category_id):
    return not any(l.category_id == category_id for l in lines)









































































































































































































































