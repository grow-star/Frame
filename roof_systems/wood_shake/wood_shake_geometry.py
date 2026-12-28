
""











import numpy as np

from geometry_core import BAND        
from roof_systems import register, PROPAGATE_TO_RIDGE
import wood_shake_categories   

SYSTEM_ID = "wood_shake"

EXPOSURE_IN    = 10.0
SHAKE_WIDTH_IN = 7.0
JOINT_OFFSET_IN= 1.5
LATERAL_STEP_IN= SHAKE_WIDTH_IN/2.0
assert LATERAL_STEP_IN >= JOINT_OFFSET_IN, "lateral_step violates CSSB joint offset"
EXP=EXPOSURE_IN/12.; STEP=LATERAL_STEP_IN/12.


DEFAULT_SHAKE_MEASUREMENTS = {
    "width_in": SHAKE_WIDTH_IN,
    "exposure_in": EXPOSURE_IN,
    "length_in": 24.0,
    "thickness": "3/4",
    "measurement_source": "default — not field-measured",
}


def resolve_shake_measurements(measurements=None):
    ""







    
    
    if measurements and dict(measurements).get("system_id") not in (None, "", SYSTEM_ID):
        raise ValueError(f"wood_shake cannot resolve a profile labelled system_id={dict(measurements).get('system_id')!r}")
    src = dict(DEFAULT_SHAKE_MEASUREMENTS)
    if measurements:
        src.update({k: v for k, v in dict(measurements).items() if v not in (None, "")})
    width = float(src.get("width_in", SHAKE_WIDTH_IN))
    exposure = float(src.get("exposure_in", EXPOSURE_IN))
    length = float(src.get("length_in", 24.0))
    thickness = str(src.get("thickness", "3/4"))
    if width <= 0 or exposure <= 0:
        raise ValueError("shake width and exposure must be greater than 0")
    if width < 3.0:
        raise ValueError("shake width must be at least 3.0 in so width/2 satisfies the 1.5 in joint-offset floor")
    if width > 14.0:
        raise ValueError("shake width exceeds sane upper bound of 14 in")
    if exposure > max(length / 2.0, 1.0):
        raise ValueError("shake exposure exceeds sane upper bound of length/2")
    code_max = 7.5 if (length == 18.0 or thickness in {"3/8", "0.375", "thin"}) else 10.0
    exposure_over_code_max = exposure > code_max + 1e-9
    return {
        "width_in": width,
        "exposure_in": exposure,
        "length_in": length,
        "thickness": thickness,
        "lateral_step_in": width / 2.0,
        "exposure_over_code_max": exposure_over_code_max,
        "code_max_exposure_in": code_max,
        "measurement_source": src.get("measurement_source") or src.get("source") or "field-measured",
        "system_id": SYSTEM_ID,          
    }


def _profile_units(shake_measurements=None):
    prof = resolve_shake_measurements(shake_measurements)
    step_in = prof["lateral_step_in"]
    assert step_in >= JOINT_OFFSET_IN, "lateral_step violates CSSB joint offset"
    return prof["exposure_in"] / 12.0, step_in / 12.0

TIE_IN_COURSES = 3          

def three_course_extent_ft(shake_measurements=None):
    ""






    prof = resolve_shake_measurements(shake_measurements)
    return ((TIE_IN_COURSES - 1) * float(prof["exposure_in"]) + float(prof["length_in"])) / 12.0

def stair_edges(vs,va,fan,top_y,y0,exposure_in=None,shake_width_in=None):
    ""




    measurements = {"exposure_in": exposure_in or EXPOSURE_IN, "width_in": shake_width_in or SHAKE_WIDTH_IN}
    exp_ft, step_ft = _profile_units(measurements)
    vs=np.asarray(vs,float); va=np.asarray(va,float); apex=va[1]
    flat = abs(va[1]-vs[1]) < 1e-9
    ax_lo = min(vs[0],va[0]) if flat else float(va[0])
    ax_hi = max(vs[0],va[0]) if flat else float(va[0])
    def vx(yy):
        if yy<=apex and apex!=vs[1]:
            t=(yy-vs[1])/(apex-vs[1]); return vs[0]+t*(va[0]-vs[0])
        return va[0]
    nc=int(np.ceil((top_y-y0)/exp_ft))+1
    oe=np.full(nc,np.nan); ie=np.full(nc,np.nan)
    n0=max(int(np.floor((vs[1]-y0)/exp_ft+1e-9)),0)
    prev_o=prev_i=None
    was_below=False
    for n in range(n0,nc):
        yy=y0+n*exp_ft; ye=max(yy,vs[1])
        if ye<=apex and apex!=vs[1]:
            
            be=vx(ye)+fan*BAND
            oe[n]=be if prev_o is None else (max(be,prev_o+fan*step_ft) if fan>0 else min(be,prev_o+fan*step_ft))
            ie[n]=vx(ye)
            was_below=True
        else:
            
            seed_lo=ax_lo-(BAND if fan<0 else 0.0)
            seed_hi=ax_hi+(BAND if fan>0 else 0.0)
            if prev_o is None:
                ie[n]=seed_lo; oe[n]=seed_hi
            elif was_below:
                
                
                
                
                
                
                
                
                ax=float(va[0])
                if fan>0:
                    ie[n]=min(seed_lo, ax-step_ft)
                    oe[n]=max(seed_hi, max(prev_o,prev_i)+step_ft)
                else:
                    oe[n]=max(seed_hi, ax+step_ft)
                    ie[n]=min(seed_lo, min(prev_o,prev_i)-step_ft)
            else:
                cur_lo=min(prev_o,prev_i); cur_hi=max(prev_o,prev_i)
                ie[n]=min(seed_lo, cur_lo-step_ft)   
                oe[n]=max(seed_hi, cur_hi+step_ft)   
            was_below=False
        prev_o=oe[n]; prev_i=ie[n]
    return oe,ie,nc

def valley_disturbance(event, facet, grid, profile):
    ""



    vs,va,fan = event
    vs=np.asarray(vs,float); va=np.asarray(va,float)
    X, Y = grid.X, grid.Y
    top_y=max(p[1] for p in facet); y0=min(p[1] for p in facet)
    exp_ft = profile["exposure_in"] / 12.0
    oe,ie,nc=stair_edges(vs,va,fan,top_y,y0,exposure_in=profile["exposure_in"],shake_width_in=profile["width_in"])
    nidx=np.clip(((Y-y0)//exp_ft).astype(int),0,nc-1)
    lo=np.minimum(oe[nidx],ie[nidx]); hi=np.maximum(oe[nidx],ie[nidx])
    
    
    
    
    
    
    
    
    
    rising = abs(va[1]-vs[1]) >= 1e-9 and va[1] != vs[1]
    if rising:
        ye_course = np.maximum(y0 + nidx*exp_ft, vs[1])
        below = ye_course <= va[1]
        tt = (np.minimum(np.maximum(Y, vs[1]), va[1]) - vs[1]) / (va[1] - vs[1])
        centre = vs[0] + tt*(va[0] - vs[0])
        if fan > 0:
            lo = np.where(below, centre, lo); hi = np.where(below, oe[nidx], hi)
        else:
            lo = np.where(below, oe[nidx], lo); hi = np.where(below, centre, hi)
    inband=(X>=lo-1e-9)&(X<=hi+1e-9)&(Y>=vs[1])
    return inband, PROPAGATE_TO_RIDGE


def valley_band_pieces(event, facet, profile):
    ""




    vs,va,fan = event
    vs=np.asarray(vs,float); va=np.asarray(va,float)
    top_y=max(p[1] for p in facet); y0=min(p[1] for p in facet)
    exp_ft = profile["exposure_in"] / 12.0
    oe,ie,nc=stair_edges(vs,va,fan,top_y,y0,exposure_in=profile["exposure_in"],shake_width_in=profile["width_in"])
    rising = abs(va[1]-vs[1]) >= 1e-9 and va[1] != vs[1]
    c1 = (va[0]-vs[0])/(va[1]-vs[1]) if rising else 0.0
    c0 = vs[0] - c1*vs[1]
    out = []
    for n in range(nc):
        if np.isnan(oe[n]) or np.isnan(ie[n]):
            continue
        ybot = -np.inf if n == 0 else y0 + n*exp_ft
        ytop = np.inf if n == nc-1 else y0 + (n+1)*exp_ft
        ya, yb = max(ybot, float(vs[1])), ytop
        if not yb > ya:
            continue
        ye_course = max(y0 + n*exp_ft, float(vs[1]))
        if rising and ye_course <= va[1]:
            spans = []
            if ya < va[1]:
                spans.append((ya, min(yb, float(va[1])), c0, c1))
            if yb > va[1]:
                spans.append((max(ya, float(va[1])), yb, float(va[0]), 0.0))
            for a, b, k0, k1 in spans:
                if fan > 0:
                    out.append((a, b, k0, k1, float(oe[n]), 0.0))
                else:
                    out.append((a, b, float(oe[n]), 0.0, k0, k1))
        else:
            out.append((ya, yb, float(min(oe[n], ie[n])), 0.0, float(max(oe[n], ie[n])), 0.0))
    return out




VALLEY_EXACT_BAND_PIECES = valley_band_pieces





AFFECTED_AREA_OPENINGS = "ALL_PHYSICAL_OPENINGS"





REPAIR_EDGE_CONTACT = "ALL_QUALIFYING_SOURCES"





PHYSICAL_SLOPE_SCOPE = "ONE_PHYSICAL_SLOPE"










FULL_FACET_REPLACEMENT_FLAG_SHARE = 0.75





POINT_FLASHING_BASE_RULE = "NOMINAL_UNLESS_INCOMPATIBLE"


def _expand_scope(iface, *args, **kwargs):
    ""


    from module2_scope_expansion import expand_scope
    return expand_scope(iface, *args, **kwargs)


def _field_piece_count(affected_SF, repair_factor, measured_profile):
    ""






    from module2_scope_expansion import _shake_count
    p = measured_profile or {}
    return _shake_count(affected_SF, repair_factor, float(p.get("width_in", SHAKE_WIDTH_IN)),
                        float(p.get("exposure_in", EXPOSURE_IN)))


def _roof_eave_ice_and_water(eave_LF, soffit_depth_in, basis):
    ""



    from module2_scope_expansion import eave_iws_coverage, _eave_iws_citation
    coverage, layers, defaulted = eave_iws_coverage(eave_LF, soffit_depth_in)
    return coverage, layers, defaulted, _eave_iws_citation(basis)


def _course_top_ft(profile, courses=None):
    ""


    prof = resolve_shake_measurements(profile)
    n = TIE_IN_COURSES if courses is None else int(courses)
    return ((n - 1) * float(prof["exposure_in"]) + float(prof["length_in"])) / 12.0








APPURTENANCE_CLEARANCE_IN = 21.0





APPURTENANCE_BASE_CLEARANCE_IN = 6.0




PROFILE_SETTINGS = {"width_in": {"nullable": False}, "exposure_in": {"nullable": False},
                    "length_in": {"nullable": False}, "thickness": {"nullable": False}}
PROFILE_PRESETS = {
    "standard_24in_heavy": {
        "label": "Standard preset (not field-measured): 7 in width, 10 in exposure, 24 in length, 3/4 heavy",
        "settings": {k: DEFAULT_SHAKE_MEASUREMENTS[k] for k in PROFILE_SETTINGS},
    },
}

register(SYSTEM_ID,
         resolve_profile=resolve_shake_measurements,
         disturbance={"VALLEY": valley_disturbance},
         expand_scope=_expand_scope,
         claims_unlabelled_profiles=True,
         course_top_ft=_course_top_ft,
         appurtenance_clearance_in=APPURTENANCE_CLEARANCE_IN,
         appurtenance_base_clearance_in=APPURTENANCE_BASE_CLEARANCE_IN,
         profile_settings=PROFILE_SETTINGS,
         profile_presets=PROFILE_PRESETS,
         
         operations={"field_piece_count": _field_piece_count,
                     "roof_eave_ice_and_water": _roof_eave_ice_and_water})
