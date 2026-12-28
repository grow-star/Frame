





import re
import hashlib as _hashlib                     
import json as _json
import numbers as _numbers
from collections.abc import Mapping as _Mapping
from math import degrees, atan2, hypot        
import sys as _sys   
import math as _math   
import numpy as np
from matplotlib.path import Path
from appurtenance_types import BASE_FLASHED as _BASE_FLASHED           
from appurtenance_types import is_base_flashed as _is_base_flashed      
from appurtenance_types import standard_base_in as _standard_base_in   
from appurtenance_types import resolve_type as _resolve_type           
from appurtenance_types import declared_categories as _declared_categories
from facet_basis import facet_frame_axes   




from roof_systems import (system_for_profile, FacetGrid, PROPAGATE_TO_RIDGE, BOUNDED, SHADOW_RULES,
                          get as _rs_get, appurtenance_clearance_in as _appurtenance_clearance_in)

CLEAR_BAND_FT  = 2.0
BAND=CLEAR_BAND_FT













from appurtenance_types import base_size_suggests_mislabel as _base_size_suggests_mislabel   


def point_flashing_base_ft(app, nominal_first=False):
    ""
















    if not hasattr(app, "get"):
        return None
    _base_ft = app.get('standard_base_in')
    if _base_ft is None:
        return None
    _std = float(_base_ft) / 12.0
    _w, _h = float(app.get('w') or 0.0), float(app.get('h') or 0.0)
    if nominal_first and _base_size_suggests_mislabel(float(_base_ft), _w, _h) is None:
        return (_std, _std)
    return (max(_std, _w), max(_std, _h))


def declares_nominal_point_base(system_id):
    ""



    import sys as _sys
    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "POINT_FLASHING_BASE_RULE", None) == "NOMINAL_UNLESS_INCOMPATIBLE"

def appurt_rect(app, clearance_in, nominal_first=False):
    ""










    
    
    
    if not (isinstance(clearance_in, (int, float)) and not isinstance(clearance_in, bool) and clearance_in > 0):
        raise ValueError(f"appurt_rect needs the owning package's appurtenance clearance, in inches; got "
                         f"{clearance_in!r}. Core holds no clearance of its own (FRAME v106.6c).")
    CLR = float(clearance_in) / 12.0
    cx,cy=app['cx'],app['cy']; kind=app.get('kind')
    if kind=='point':
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        
        _base = point_flashing_base_ft(app, nominal_first)   
        if _base is None:
            hx = hy = CLR / 2.0
        else:
            hx = _base[0] / 2.0 + CLR
            hy = _base[1] / 2.0 + CLR
    elif kind=='dimensioned':
        w=app.get('w',0.0); h=app.get('h',0.0)
        if not (w>0 and h>0):
            raise ValueError(f"dimensioned appurtenance requires positive w and h; "
                             f"got w={w}, h={h} (type must not silently become a point)")
        hx=w/2.0+CLR; hy=h/2.0+CLR
    else:
        raise ValueError(f"appurtenance 'kind' must be 'point' or 'dimensioned'; got {kind!r}")
    return [(cx-hx,cy-hy),(cx+hx,cy-hy),(cx+hx,cy+hy),(cx-hx,cy+hy)]

def appurtenance_cutback_clearance_in(app, system_id):
    ""



    if hasattr(app, "get") and app.get("standard_base_in") is not None:
        return _appurtenance_clearance_in(system_id, _BASE_FLASHED)
    return _appurtenance_clearance_in(system_id)


def appurtenance_cutback_allowance_ft(system_id):
    ""


    return float(_appurtenance_clearance_in(system_id)) / 12.0


def appurtenance_cutback_rect(app, system_id):
    ""




    return appurt_rect(app, appurtenance_cutback_clearance_in(app, system_id),
                       declares_nominal_point_base(system_id))   















APPURT_LABEL_CATEGORY = {
    "CHIMNEY": "CHIMNEY_FLASH", "SKYLIGHT": "SKYLIGHT_FLASH", "PIPE": "PIPE_JACK_FLASH",
    "TURTLE": "BOX_VENT", "TURBINE": "TURBINE_VENT", "POWER_VENT": "POWER_VENT",
    
    
    "VENT_CAP": "VENT_CAP",
    
    "PIPE_6": "PIPE_JACK_FLASH", "PIPE_8": "PIPE_JACK_FLASH",
}







POINT_APPURTENANCE_TYPES = tuple(lab for lab in APPURT_LABEL_CATEGORY if _is_base_flashed(lab))









POINT_APPURTENANCE_CATEGORIES = frozenset(
    c for c in _declared_categories() if _is_base_flashed(category=c))

def appurtenance_category(kind_label, other_category=None):
    ""
    lab = str(kind_label or "").strip().upper()
    if lab in APPURT_LABEL_CATEGORY:
        return APPURT_LABEL_CATEGORY[lab]
    return str(other_category).strip() if other_category not in (None, "") else None

def face_plan_points(geom, face_id):
    ""
    ids = []
    for lid in geom.faces[face_id].line_ids:
        ids += list(geom.lines[lid].path)
    return [geom.points[p] for p in dict.fromkeys(ids)]


def shared_edge_overlap_ft(geom, host_a, host_b, pen_a, pen_b) -> float:
    ""






























    if host_a == host_b or pen_a == pen_b:
        return 0.0
    try:
        pts_a, pts_b = face_plan_points(geom, pen_a), face_plan_points(geom, pen_b)
    except (KeyError, AttributeError):
        return 0.0
    return shared_edge_overlap_points_ft(geom, host_a, host_b, pts_a, pts_b)


def shared_edge_overlap_points_ft(geom, host_a, host_b, pts_a, pts_b) -> float:
    ""








    if host_a == host_b:
        return 0.0
    try:
        shared = set(geom.faces[host_a].line_ids) & set(geom.faces[host_b].line_ids)
    except (KeyError, AttributeError):
        return 0.0
    if not shared:
        return 0.0
    if not pts_a or not pts_b:
        return 0.0
    best = 0.0
    for lid in sorted(shared):
        try:
            a, b = (geom.points[p] for p in geom.lines[lid].path)
        except (KeyError, ValueError, AttributeError):
            continue
        ux, uy = b[0] - a[0], b[1] - a[1]
        n = hypot(ux, uy)
        if n == 0:
            continue
        ux, uy = ux / n, uy / n
        ra = [p[0] * ux + p[1] * uy for p in pts_a]
        rb = [p[0] * ux + p[1] * uy for p in pts_b]
        ov = min(max(ra), max(rb)) - max(min(ra), min(rb))
        if ov > best:
            best = ov
    return max(best, 0.0)


def union_increment(claimed, zone, gx, gy, area=None):
    ""













    ex = getattr(zone, "exact", None)                 
    z = np.asarray(zone, dtype=bool)
    gx = np.asarray(gx, dtype=float)
    gy = np.asarray(gy, dtype=float)
    cell = float((gx[1] - gx[0]) * (gy[1] - gy[0])) if len(gx) > 1 and len(gy) > 1 else 0.0
    own = float(z.sum()) * cell if area is None else float(area)
    if claimed is None:
        return z, own, (z.copy(), gx, gy, [ex] if ex is not None else None)
    c_mask, c_gx, c_gy = claimed[:3]
    c_ex = claimed[3] if len(claimed) > 3 else None
    if c_mask.shape != z.shape or not (np.array_equal(c_gx, gx) and np.array_equal(c_gy, gy)):
        raise ValueError("union_increment: two zones on one host were carved on different lattices "
                         f"({c_mask.shape} vs {z.shape}); refusing to sum them")
    inc = z & ~c_mask
    n_inc = int(inc.sum())
    if ex is not None and c_ex is not None:
        
        
        
        
        
        
        
        
        growth = exact_growth_area(c_ex, ex)
        shared = own - growth
        inc_area = own if shared <= 1e-9 else growth
        return inc, inc_area, (c_mask | z, gx, gy, c_ex + [ex])
    inc_area = own if n_inc == int(z.sum()) else float(n_inc) * cell
    return inc, inc_area, (c_mask | z, gx, gy, None)


def appurtenance_base_fits_point_zone(app_geom, clearance_in):
    ""














    lim = float(clearance_in) / 12.0
    w = float(app_geom.get("w") or 0.0); h = float(app_geom.get("h") or 0.0)
    return w <= lim and h <= lim

def appurtenance_zone_geometry(app_geom, kind_label, other_category=None):
    ""





















    if app_geom is None or not hasattr(app_geom, "keys"):
        return app_geom
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    _t = _resolve_type(kind_label, other_category)
    if _t is None or _t.flashing_method != _BASE_FLASHED:
        return app_geom
    base_in = _t.standard_base_in
    if base_in is None:
        return app_geom
    routed = dict(app_geom)
    routed["kind"] = "point"
    
    
    
    routed["standard_base_in"] = float(base_in)
    return routed

def appurtenance_zone_holes(app_geom, holes, system_id=None):
    ""





    holes = list(holes)
    
    
    
    
    
    if system_id is not None and declares_net_of_all_openings(system_id):
        return holes
    if app_geom is None or not hasattr(app_geom, "get") or app_geom.get("kind") != "point":
        return holes
    c = (float(app_geom["cx"]), float(app_geom["cy"]))
    return [h for h in holes if not Path(np.asarray(h, dtype=float)[:, :2]).contains_point(c)]


def declares_net_of_all_openings(system_id):
    ""



    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "AFFECTED_AREA_OPENINGS", None) == "ALL_PHYSICAL_OPENINGS"

def declares_one_physical_slope(system_id):
    ""


    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "PHYSICAL_SLOPE_SCOPE", None) == "ONE_PHYSICAL_SLOPE"


def merged_candidate_is_one_slope(candidate, confirmed_selection):
    ""



    params = getattr(candidate, "params", None) or {}
    if params.get("notch_polygon_point_ids"):
        return True
    from roof_systems import system_for_facet as _sff, excluded_facets as _excl
    members = [str(f) for f in params.get("member_face_ids", ())]
    sel = confirmed_selection or {}
    try:
        if len(members) < 2 or any(m in {str(x) for x in _excl(sel)} for m in members):
            return False
        systems = {str(_sff(m, sel)) for m in members}
    except Exception:
        return False
    return len(systems) == 1 and declares_one_physical_slope(next(iter(systems)))


def declares_all_source_edge_contact(system_id):
    ""


    try:
        entry = _rs_get(system_id)
    except Exception:
        return False
    mod = _sys.modules.get(getattr(getattr(entry, "expand_scope", None), "__module__", "") or "")
    return getattr(mod, "REPAIR_EDGE_CONTACT", None) == "ALL_QUALIFYING_SOURCES"


def exact_edge_contact_intervals(zone, A, B, holes=None):
    ""









    A = (float(A[0]), float(A[1])); B = (float(B[0]), float(B[1]))
    L = _math.hypot(B[0] - A[0], B[1] - A[1])
    if L <= 0:
        return []
    tau = exact_coincidence_tol_ft(zone.facet)
    dx, dy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
    nrm = (-dy, dx)
    mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
    _ring = Path(zone.facet)
    _voids = [Path(h) for h in ((getattr(zone, "nots", None) or []) if holes is None else holes) if len(h) >= 3]
    def _material(q):
        return _ring.contains_point(q) and not any(v.contains_point(q) for v in _voids)
    _m_pos = _material((mid[0] + nrm[0] * 1e-3, mid[1] + nrm[1] * 1e-3))
    _m_neg = _material((mid[0] - nrm[0] * 1e-3, mid[1] - nrm[1] * 1e-3))
    if _m_pos == _m_neg:
        return []
    if not _m_pos:
        nrm = (-nrm[0], -nrm[1])
    out = []
    if abs(B[0] - A[0]) <= tau:                                   
        xc = 0.5 * (A[0] + B[0]) + (tau if nrm[0] > 0 else -tau)
        lo_e, hi_e = min(A[1], B[1]), max(A[1], B[1])
        for a, b in _ex_set(zone, xc):
            a, b = max(a, lo_e), min(b, hi_e)
            if b > a:
                out.append((abs(a - A[1]), abs(b - A[1])) if B[1] >= A[1] else (abs(b - A[1]), abs(a - A[1])))
    else:
        s = tau if nrm[1] > 0 else -tau
        x0, x1 = min(A[0], B[0]), max(A[0], B[0])
        slope = (B[1] - A[1]) / (B[0] - A[0])
        ye = lambda x: A[1] + (x - A[0]) * slope + s
        xs = sorted({x0, x1} | {v for v in _ex_arrangement([zone]) if x0 < v < x1})
        per = L / abs(B[0] - A[0])
        def solve(a, b, depth=0):
            q1, q3 = a + 0.25 * (b - a), a + 0.75 * (b - a)
            I1, I3 = _ex_set(zone, q1), _ex_set(zone, q3)
            if len(I1) != len(I3) and depth < 30 and (b - a) > 1e-9:
                m = 0.5 * (a + b); solve(a, m, depth + 1); solve(m, b, depth + 1); return
            _w = q3 - q1
            for j in range(min(len(I1), len(I3))):
                (l1, h1), (l3, h3) = I1[j], I3[j]
                if not _w > 0:                                    
                    l3, h3, _w = l1, h1, 1.0                      
                lo = lambda x, l1=l1, l3=l3, w=_w: l1 + (l3 - l1) * (x - q1) / w
                hi = lambda x, h1=h1, h3=h3, w=_w: h1 + (h3 - h1) * (x - q1) / w
                lo_x, hi_x = a, b
                for g in (lambda x: ye(x) - lo(x), lambda x: hi(x) - ye(x)):   
                    ga, gb = g(a), g(b)
                    if ga >= 0 and gb >= 0:
                        continue
                    if ga < 0 and gb < 0:
                        lo_x, hi_x = 1.0, 0.0; break
                    r = a + (b - a) * ga / (ga - gb)
                    if ga < 0: lo_x = max(lo_x, r)
                    else: hi_x = min(hi_x, r)
                if hi_x > lo_x:
                    out.append(((lo_x - x0) * per, (hi_x - x0) * per) if B[0] >= A[0] else ((x1 - hi_x) * per, (x1 - lo_x) * per))
        for a, b in zip(xs[:-1], xs[1:]):
            if b > a:
                solve(a, b)
    merged = []
    for a, b in sorted(out):
        if merged and a <= merged[-1][1] + tau:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if b - a > 16.0 * tau]


def contact_interval_union(interval_lists, tol=0.0):
    ""

    ivs = sorted((float(a), float(b)) for lst in interval_lists for a, b in lst if b > a)
    merged = []
    for a, b in ivs:
        if merged and a <= merged[-1][1] + tol:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return _math.fsum(b - a for a, b in merged), merged


def edge_contacts_per_edge(facet, valleys, edges, penetrations=None, notches=None, appurtenances=None, res=0.04,
                           shake_measurements=None):
    ""


    out = []
    for A, B, et, tot in edges:
        if 'VALLEY' in str(et).upper():
            out.append(None); continue
        out.append(edge_contacts(facet, valleys, [(A, B, et, tot)], penetrations=penetrations, notches=notches,
                                 appurtenances=appurtenances, res=res, shake_measurements=shake_measurements)[et])
    return out


def _shadow_fill_column(fld, bnd):
    ""







    out=np.zeros(len(fld),bool); i=0; N=len(fld)
    while i<N:
        if not fld[i]: i+=1; continue
        k=i
        while k<N and fld[k]: k+=1
        seg=bnd[i:k]
        if seg.any(): out[i+int(np.argmax(seg)):k]=True
        i=k
    return out

def shadow_fill(field, band):
    ""






















    F=np.asarray(field,bool); B=np.asarray(band,bool)&F
    n,m=F.shape
    if n==0 or m==0: return np.zeros(F.shape,bool)
    prevF=np.vstack([np.zeros((1,m),bool),F[:-1,:]])
    start=F&~prevF                                     
    c=np.cumsum(B,axis=0,dtype=np.int32)               
    c_excl=c-B                                         
    base=np.where(start,c_excl,-1).astype(np.int32)    
    seg_base=np.maximum.accumulate(base,axis=0)        
    return F&(seg_base>=0)&((c-seg_base)>0)            









_GRID_CACHE = {}
_GRID_CACHE_MAX = 64          

def _poly_key(poly):
    return tuple((float(x),float(y)) for x,y in poly)



















class _Unfingerprintable(Exception):
    ""


def _fp_canon(v):
    if v is None:
        return ["n"]
    if isinstance(v, bool):
        return ["b", v]
    if isinstance(v, _numbers.Integral):
        return ["i", int(v)]
    if isinstance(v, _numbers.Real):
        f = float(v)
        if f != f:
            raise _Unfingerprintable("NaN in a resolved profile")
        return ["f", f.hex()]
    if isinstance(v, str):
        return ["s", v]
    if isinstance(v, _Mapping):
        items = []
        for k in v:
            if not isinstance(k, str):
                raise _Unfingerprintable(f"non-string profile key {k!r}")
            items.append(k)
        return ["d", [[k, _fp_canon(v[k])] for k in sorted(items)]]
    if isinstance(v, (list, tuple)):
        return ["l", [_fp_canon(x) for x in v]]
    if isinstance(v, (set, frozenset)):
        return ["S", sorted(_json.dumps(_fp_canon(x), separators=(",", ":")) for x in v)]
    raise _Unfingerprintable(f"profile value of type {type(v).__name__}")


def profile_fingerprint(system_id, prof):
    ""

    canon = ["frame-profile-v1", str(system_id), _fp_canon(prof)]
    return _hashlib.sha256(_json.dumps(canon, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


def _grid_cache_key(facet,pens,nots,res,prof,system_id=None):
    ""


    return (_poly_key(facet),
            tuple(_poly_key(h) for h in (pens or [])),
            tuple(_poly_key(h) for h in (nots or [])),
            float(res),
            profile_fingerprint(prof.get("system_id") if system_id is None else system_id, prof))

def clear_grid_cache():
    ""

    _GRID_CACHE.clear()
    _CONTACT_CACHE.clear()                           

_AREA_CACHE = {}
_AREA_CACHE_MAX = 64



_CONTACT_CACHE = {}
_CONTACT_CACHE_MAX = 1024     

def _hashable_valleys(valleys):
    out=[]
    for vs,va,fan in valleys:
        out.append((tuple(float(v) for v in np.asarray(vs,float).ravel()),
                    tuple(float(v) for v in np.asarray(va,float).ravel()),
                    repr(fan)))
    return tuple(out)

def _hashable_apps(apps):
    return tuple(tuple(sorted((str(k),repr(v)) for k,v in a.items())) for a in (apps or []))

def _band_key(bands):
    return tuple((float(b["x0"]),float(b["x1"]),float(b["y0"]),float(b["y1"])) for b in (bands or []))

def _area_cache_key(facet,valleys,pens,nots,apps,res,prof,return_zone,bands=None,facet_system_id=None):
    ""


















    return (_poly_key(facet),
            _hashable_valleys(valleys),
            tuple(_poly_key(h) for h in (pens or [])),
            tuple(_poly_key(h) for h in (nots or [])),
            _hashable_apps(apps),
            float(res),
            
            
            
            profile_fingerprint(prof.get("system_id"), prof),
            bool(return_zone),
            _band_key(bands),
            None if facet_system_id is None else str(facet_system_id))   

def clear_area_cache():
    _AREA_CACHE.clear()
    _CONTACT_CACHE.clear()                           

def _facet_grid(facet,pens,nots,res,prof):
    ""

    try:
        key=_grid_cache_key(facet,pens,nots,res,prof)
    except (_Unfingerprintable, TypeError):
        key=None                                     
    hit=_GRID_CACHE.get(key) if key is not None else None
    if hit is not None: return hit
    pf=Path(facet)
    pen_paths=[Path(h) for h in (pens or [])]
    not_paths=[Path(h) for h in (nots or [])]
    top_y=max(p[1] for p in facet); y0=min(p[1] for p in facet)
    gx=np.arange(min(p[0] for p in facet)-0.3,max(p[0] for p in facet)+0.3,res)
    gy=np.arange(y0-0.3,top_y+0.3,res)
    X,Y=np.meshgrid(gx,gy)
    pts=np.column_stack([X.ravel(),Y.ravel()])
    in_facet=pf.contains_points(pts).reshape(X.shape)
    in_pen=np.zeros(X.shape,bool); in_not=np.zeros(X.shape,bool)
    for h in pen_paths: in_pen|=h.contains_points(pts).reshape(X.shape)
    for h in not_paths: in_not|=h.contains_points(pts).reshape(X.shape)
    inside=in_facet&~in_pen&~in_not                 
    field =in_facet&~in_not                          
    val=(gx,gy,X,Y,pts,inside,field)
    if key is not None:
        if len(_GRID_CACHE)>=_GRID_CACHE_MAX: _GRID_CACHE.clear()
        _GRID_CACHE[key]=val
    return val











def _ex_poly_col(poly, x):
    ""
    ys = []
    n = len(poly)
    for i in range(n):
        x1, y1 = float(poly[i][0]), float(poly[i][1])
        x2, y2 = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        if (x1 <= x < x2) or (x2 <= x < x1):
            ys.append(y1 + (x - x1) / (x2 - x1) * (y2 - y1))
    ys.sort()
    return [(ys[i], ys[i + 1]) for i in range(0, len(ys) - 1, 2) if ys[i + 1] > ys[i]]

def _ex_union(ivs):
    out = []
    for a, b in sorted(ivs):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            if b > out[-1][1]:
                out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out

def _ex_inter(A, B):
    out = []; i = j = 0
    while i < len(A) and j < len(B):
        a = max(A[i][0], B[j][0]); b = min(A[i][1], B[j][1])
        if b > a:
            out.append((a, b))
        if A[i][1] < B[j][1]:
            i += 1
        else:
            j += 1
    return out

def _ex_minus(A, B):
    out = []
    for a, b in A:
        cur = a
        for c, d in B:
            if d <= cur or c >= b:
                continue
            if c > cur:
                out.append((cur, c))
            cur = max(cur, d)
            if cur >= b:
                break
        if cur < b:
            out.append((cur, b))
    return out

def _ex_len(A):
    return sum(b - a for a, b in A)

def _ex_band_col(pieces, x):
    ""
    out = []
    for ya, yb, l0, l1, h0, h1 in pieces:
        lo, hi = ya, yb
        if l1 == 0.0:
            if not (l0 <= x):
                continue
        elif l1 > 0:
            hi = min(hi, (x - l0) / l1)
        else:
            lo = max(lo, (x - l0) / l1)
        if h1 == 0.0:
            if not (h0 >= x):
                continue
        elif h1 > 0:
            lo = max(lo, (x - h0) / h1)
        else:
            hi = min(hi, (x - h0) / h1)
        if hi > lo:
            out.append((lo, hi))
    return _ex_union(out)

def _ex_integrate(f, bps, k):
    ""



    acc = [[] for _ in range(k)]
    for a, b in zip(bps[:-1], bps[1:]):
        if b <= a:
            continue
        v = f(0.5 * (a + b))
        for i in range(k):
            acc[i].append((b - a) * v[i])
    return [_math.fsum(c) for c in acc]











_EX_BOUND_REL = 2.0 ** -36


def _ex_scale(facet):
    xs = [float(p[0]) for p in facet]; ys = [float(p[1]) for p in facet]
    S = max(max(abs(v) for v in xs), max(abs(v) for v in ys))
    return S, max(xs) - min(xs), max(ys) - min(ys)


def exact_coincidence_tol_ft(facet):
    ""
    S, W, H = _ex_scale(facet)
    return _EX_BOUND_REL * (S + W + H)


def exact_area_bound(facet, terms=1):
    ""
    S, W, H = _ex_scale(facet)
    return float(terms) * _EX_BOUND_REL * (S + W + H) * (W + H)


def _ex_segments(zone):
    ""
    if hasattr(zone, "segments"):                       
        return list(zone.segments())
    segs = []
    def ring(poly):
        n = len(poly)
        for i in range(n):
            segs.append((float(poly[i][0]), float(poly[i][1]), float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])))
    ring(zone.facet)
    for h in zone.pens + zone.nots:
        ring(h)
    ylo = min(p[1] for p in zone.facet) - 1.0; yhi = max(p[1] for p in zone.facet) + 1.0
    for ev in zone.events:
        if ev[0] == "POLY":
            ring(ev[1])
            continue
        for ya, yb, l0, l1, h0, h1 in ev[2]:
            a = max(ya, ylo) if np.isfinite(ya) else ylo
            b = min(yb, yhi) if np.isfinite(yb) else yhi
            if b <= a:
                continue
            for y in (a, b):
                segs.append((l0 + l1 * y, y, h0 + h1 * y, y))
            segs.append((l0 + l1 * a, a, l0 + l1 * b, b))
            segs.append((h0 + h1 * a, a, h0 + h1 * b, b))
    return segs


def _ex_arrangement(zones):
    ""
    zones = [z for z in zones if z is not None]
    xs = set()
    segs = []
    for z in zones:
        xs.update(z.breakpoints())
        segs.extend(_ex_segments(z))
    lo = min(p[0] for p in zones[0].facet); hi = max(p[0] for p in zones[0].facet)
    xs.update(v for s in segs for v in (s[0], s[2]) if lo <= v <= hi)
    if len(segs) > 1:
        S = np.asarray(segs, float)
        P = S[:, :2]; D = S[:, 2:] - S[:, :2]
        n = len(S)
        step = max(1, 4000000 // n)
        for i0 in range(0, n, step):
            Pi = P[i0:i0 + step, None, :]; Di = D[i0:i0 + step, None, :]
            Q = P[None, :, :] - Pi
            den = Di[..., 0] * D[None, :, 1] - Di[..., 1] * D[None, :, 0]
            with np.errstate(divide="ignore", invalid="ignore"):
                t_ = (Q[..., 0] * D[None, :, 1] - Q[..., 1] * D[None, :, 0]) / den
                u_ = (Q[..., 0] * Di[..., 1] - Q[..., 1] * Di[..., 0]) / den
            ok = (den != 0) & (t_ >= 0) & (t_ <= 1) & (u_ >= 0) & (u_ <= 1)
            X = (Pi[..., 0] + t_ * Di[..., 0])[ok]
            xs.update(float(v) for v in X if lo <= v <= hi)
    return sorted(xs)


def _ex_set(zone, x):
    ""
    _f, inside, dists = zone.column(x)
    return _ex_inter(_ex_union([iv for d in dists for iv in d]), inside)


def _ex_remainder_cells(U, R=None):
    ""

    tau = exact_coincidence_tol_ft(U.facet)
    def col(x):
        A = _ex_set(U, x)
        if R is not None:
            A = _ex_minus(A, _ex_set(R, x))
        return [iv for iv in A if iv[1] - iv[0] > tau]
    xs = _ex_arrangement([U, R])
    parent = []; area = []; xr = []; ends_of = []
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    prev = []                                          
    def slab(a, b, depth):
        q1, q3, m = a + 0.25 * (b - a), a + 0.75 * (b - a), 0.5 * (a + b)
        I1, Im, I3 = col(q1), col(m), col(q3)
        if not (len(I1) == len(Im) == len(I3)) and depth < 30 and (b - a) > 1e-9:
            return slab(a, m, depth + 1) + slab(m, b, depth + 1)
        out = []
        for j, (lo_m, hi_m) in enumerate(Im):
            if len(I1) == len(Im) == len(I3):
                (l1, h1), (l3, h3) = I1[j], I3[j]
                ext = lambda v1, v3, x: v1 + (v3 - v1) * (x - q1) / (q3 - q1)
                ends = ((ext(l1, l3, a), ext(h1, h3, a)), (ext(l1, l3, b), ext(h1, h3, b)))
            else:
                ends = ((lo_m, hi_m), (lo_m, hi_m))
            out.append((a, b, (b - a) * (hi_m - lo_m), ends))
        return [out]
    for a, b in zip(xs[:-1], xs[1:]):
        if b <= a:
            continue
        for cells in slab(a, b, 0):
            cur = []
            for (ca, cb, ar, (left, right)) in cells:
                idx = len(parent); parent.append(idx); area.append(ar); xr.append((ca, cb)); ends_of.append((left, right))
                for lo, hi, j in prev:
                    if min(hi, left[1]) - max(lo, left[0]) > tau:
                        ri, rj = find(idx), find(j)
                        if ri != rj:
                            parent[ri] = rj
                cur.append((right[0], right[1], idx))
            prev = cur
    return [(xr[i][0], xr[i][1], ends_of[i][0], ends_of[i][1], area[i], find(i)) for i in range(len(parent))]


def exact_remainder_components(U, R=None):
    ""





    comps = {}
    for a, b, _l, _r, ar, root in _ex_remainder_cells(U, R):
        c = comps.setdefault(root, [[], float("inf"), float("-inf")])
        c[0].append(ar); c[1] = min(c[1], a); c[2] = max(c[2], b)
    return sorted(((_math.fsum(v[0]), v[1], v[2]) for v in comps.values()), key=lambda c: -c[0])


class ExactRetained:
    ""




    def __init__(self, facet, cells):
        self.facet = [(float(p[0]), float(p[1])) for p in facet]
        self.pens = []; self.nots = []; self.events = []
        self.cells = sorted(cells, key=lambda c: (c[0], c[2][0]))
        self.area = _math.fsum(c[4] for c in self.cells)
        self._starts = [c[0] for c in self.cells]
    def breakpoints(self):
        return sorted({v for c in self.cells for v in (c[0], c[1])})
    def segments(self):
        out = []
        for a, b, (la, ha), (lb, hb), _ar in self.cells:
            out.append((a, la, b, lb)); out.append((a, ha, b, hb))
        return out
    def column(self, x):
        ivs = []
        for a, b, (la, ha), (lb, hb), _ar in self.cells:
            if a < x < b:
                f = (x - a) / (b - a)
                ivs.append((la + (lb - la) * f, ha + (hb - ha) * f))
        return None, [(float("-inf"), float("inf"))], [ivs]


def exact_retained_remainder(U, R, threshold_sf):
    ""

    bound = exact_area_bound(U.facet)
    cells = _ex_remainder_cells(U, R)
    comps = {}
    for c in cells:
        comps.setdefault(c[5], []).append(c[4])
    sizes = {r: _math.fsum(v) for r, v in comps.items()}
    keep = {r for r, a in sizes.items() if a >= threshold_sf - bound}
    marks = sorted(((a, r in keep) for r, a in sizes.items()), key=lambda m: -m[0])
    ret = ExactRetained(U.facet, [c[:5] for c in cells if c[5] in keep])
    return _math.fsum(a for a, k in marks if k), marks, ret


def exact_kept_remainder_area(U, R, threshold_sf):
    ""



    kept, marks, _ret = exact_retained_remainder(U, R, threshold_sf)
    return kept, marks


def with_exact(mask, exact):
    ""

    m = np.asarray(mask, dtype=bool).view(_ExactMask)
    m.exact = exact
    return m


def exact_difference_area(U, R):
    ""

    return _math.fsum(c[0] for c in exact_remainder_components(U, R))


def exact_growth_area(claimed, zone):
    ""






    zones = [z for z in (claimed or []) if z is not None]
    if zone is None:
        return 0.0
    tau = exact_coincidence_tol_ft(zone.facet)
    def f(x):
        A = _ex_set(zone, x)
        if not A:
            return 0.0
        B = []
        for z in zones:
            B.extend(_ex_set(z, x))
        return _math.fsum(b - a for a, b in _ex_minus(A, _ex_union(B)) if b - a > tau)
    xs = _ex_arrangement(zones + [zone])
    
    return _math.fsum((b - a) * f(0.5 * (a + b)) for a, b in zip(xs[:-1], xs[1:]) if b - a > tau)


def exact_union_area(zones):
    ""

    zones = [z for z in zones if z is not None]
    if not zones:
        return 0.0
    def f(x):
        acc = []
        for z in zones:
            _f, inside, dists = z.column(x)
            acc.extend(_ex_inter(_ex_union([iv for d in dists for iv in d]), inside))
        return [_ex_len(_ex_union(acc))]
    return _ex_integrate(f, _ex_arrangement(zones), 1)[0]   


class _ExactMask(np.ndarray):
    ""

    pass


class ExactZone:
    ""

    def __init__(self, facet, pens, nots, events):
        self.facet = [(float(p[0]), float(p[1])) for p in facet]
        self.pens = [[(float(q[0]), float(q[1])) for q in h] for h in (pens or [])]
        self.nots = [[(float(q[0]), float(q[1])) for q in h] for h in (nots or [])]
        self.events = list(events)

    def column(self, x):
        ""
        F = _ex_union(_ex_poly_col(self.facet, x))
        N = _ex_union([iv for h in self.nots for iv in _ex_poly_col(h, x)])
        field = _ex_minus(F, N) if N else F
        P = _ex_union([iv for h in self.pens for iv in _ex_poly_col(h, x)])
        inside = _ex_minus(field, P) if P else field
        dists = []
        for ev in self.events:
            if ev[0] == "BAND":
                band = _ex_inter(_ex_band_col(ev[2], x), field)
                if ev[1] == PROPAGATE_TO_RIDGE:
                    d = []
                    for a, b in field:
                        hit = [iv for iv in band if iv[1] > a and iv[0] < b]
                        if hit:
                            d.append((max(a, min(iv[0] for iv in hit)), b))
                    dists.append(d)
                else:
                    dists.append(band)
            else:
                dists.append(_ex_inter(_ex_union(_ex_poly_col(ev[1], x)), field))
        return field, inside, dists

    def lengths(self, x):
        _f, inside, dists = self.column(x)
        per = [_ex_len(_ex_inter(d, inside)) for d in dists]
        uni = _ex_len(_ex_inter(_ex_union([iv for d in dists for iv in d]), inside))
        return per + [uni]

    def contains(self, x, y):
        ""
        _f, inside, dists = self.column(x)
        U = _ex_inter(_ex_union([iv for d in dists for iv in d]), inside)
        return any(a <= y <= b for a, b in U)

    def breakpoints(self):
        xs = {p[0] for p in self.facet}
        for h in self.pens + self.nots:
            xs.update(q[0] for q in h)
        for ev in self.events:
            if ev[0] == "BAND":
                for ya, yb, l0, l1, h0, h1 in ev[2]:
                    for k0, k1 in ((l0, l1), (h0, h1)):
                        if k1 == 0.0:
                            xs.add(k0)
                        else:
                            for yy in (ya, yb):
                                if np.isfinite(yy):
                                    xs.add(k0 + k1 * yy)
            else:
                xs.update(float(q[0]) for q in ev[1])
        lo, hi = min(p[0] for p in self.facet), max(p[0] for p in self.facet)
        return sorted(v for v in xs if lo <= v <= hi)

    def areas(self):
        ""
        tot = _ex_integrate(self.lengths, _ex_arrangement([self]), len(self.events) + 1)   
        return tot[:-1], tot[-1]

    def edge_contact_lf(self, A, B, depth=1e-6, n=4000):
        ""

        A = np.asarray(A, float)[:2]; B = np.asarray(B, float)[:2]
        L = float(np.hypot(*(B - A)))
        if L <= 0:
            return 0.0
        d = (B - A) / L; nrm = np.array([-d[1], d[0]])
        mid = (A + B) / 2
        if not Path(self.facet).contains_point(tuple(mid + nrm * 1e-3)):
            nrm = -nrm
        def inz(tt):
            p = A + tt * (B - A) + nrm * depth
            return self.contains(float(p[0]), float(p[1]))
        ts = np.linspace(0.0, 1.0, n + 1)
        st = [inz(float(tt)) for tt in ts]
        total = 0.0
        for i in range(n):
            a, b = float(ts[i]), float(ts[i + 1])
            sa, sb = st[i], st[i + 1]
            if sa and sb:
                total += b - a
            elif sa != sb:
                lo, hi = a, b
                for _ in range(40):
                    m = 0.5 * (lo + hi)
                    if inz(m) == sa:
                        lo = m
                    else:
                        hi = m
                total += (lo - a) if sa else (b - lo)
        return total * L


def affected_area(facet,valleys,penetrations=None,notches=None,
                  appurtenances=None,res=0.04,return_zone=False,
                  shake_measurements=None, width_in=None, exposure_in=None,
                  transition_bands=None, facet_system_id=None):
    ""














    if shake_measurements is None and (width_in is not None or exposure_in is not None):
        
        
        
        shake_measurements = {k: v for k, v in (("width_in", width_in), ("exposure_in", exposure_in)) if v}
    
    
    
    _system = system_for_profile(shake_measurements)
    prof = _system.resolve_profile(shake_measurements)
    if prof.get("system_id") != _system.system_id:
        raise ValueError(f"roof system {_system.system_id!r} resolved a profile labelled "
                         f"{prof.get('system_id')!r}; a package must label the profiles it resolves")
    
    
    
    
    
    
    try:
        _key=_area_cache_key(facet,valleys,penetrations,notches,appurtenances,res,prof,return_zone,
                             transition_bands,facet_system_id)
    except (TypeError, _Unfingerprintable):
        _key=None                                    
    if _key is not None:
        _hit=_AREA_CACHE.get(_key)
        if _hit is not None:
            if return_zone:
                _per,_area,_zone,_gx,_gy=_hit
                return list(_per),_area,_zone,_gx,_gy
            _per,_area=_hit
            return list(_per),_area
    
    
    gx,gy,X,Y,pts,inside,field=_facet_grid(facet,penetrations,notches,res,prof)
    union=np.zeros(X.shape,bool); per=[]
    _ex_events=[]                                     
    
    
    if valleys:
        _valley = _system.disturbance.get("VALLEY")
        if _valley is None:
            raise ValueError(f"roof system {_system.system_id!r} supplies no VALLEY disturbance strategy")
        _grid = FacetGrid(gx, gy, X, Y)
    for vs,va,fan in valleys:
        mask, shadow_rule = _valley((vs, va, fan), facet, _grid, prof)
        mask = np.asarray(mask)
        _pieces_fn = getattr(_sys.modules.get(getattr(_valley, "__module__", "") or ""), "VALLEY_EXACT_BAND_PIECES", None)
        _ex_events.append(("BAND", shadow_rule, _pieces_fn((vs, va, fan), facet, prof)) if _pieces_fn is not None else None)
        if mask.shape != X.shape or mask.dtype != bool:
            raise ValueError(f"{_system.system_id!r} VALLEY strategy must return a boolean mask over the facet "
                             f"grid {X.shape}; got {mask.dtype} {mask.shape}")
        if shadow_rule == PROPAGATE_TO_RIDGE:
            
            dist=shadow_fill(field, mask&field)
        elif shadow_rule == BOUNDED:
            dist=mask&field
        else:
            raise ValueError(f"{_system.system_id!r} VALLEY strategy returned shadow rule {shadow_rule!r}; "
                             f"must be one of {sorted(SHADOW_RULES)}")
        per.append((dist&inside).sum()*res*res)
        union|=dist
    
    
    
    
    
    
    for band in (transition_bands or []):
        bx0=float(band["x0"]); bx1=float(band["x1"]); by0=float(band["y0"]); by1=float(band["y1"])
        dist=(X>=bx0-1e-9)&(X<=bx1+1e-9)&(Y>=by0-1e-9)&(Y<=by1+1e-9)&field
        per.append((dist&inside).sum()*res*res)
        union|=dist
        _ex_events.append(("POLY", [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]))

    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    if appurtenances:
        _clr_system = _rs_get(facet_system_id) if facet_system_id is not None else _system
        _appurtenance_clearance_in(_clr_system.system_id)
    for app in (appurtenances or []):
        _rect_poly=appurtenance_cutback_rect(app, _clr_system.system_id)
        rect=Path(_rect_poly)
        dist=rect.contains_points(pts).reshape(X.shape)&field
        per.append((dist&inside).sum()*res*res)
        union|=dist
        _ex_events.append(("POLY", [(float(q[0]), float(q[1])) for q in _rect_poly]))
    zone=union&inside
    area=zone.sum()*res*res
    
    
    
    
    if all(ev is not None for ev in _ex_events):
        _ez=ExactZone(facet, penetrations, notches, _ex_events)
        _per_ex, _area_ex = _ez.areas()
        per=[float(v) for v in _per_ex]; area=float(_area_ex)
        zone=zone.view(_ExactMask); zone.exact=_ez
    if _key is not None:
        if len(_AREA_CACHE)>=_AREA_CACHE_MAX: _AREA_CACHE.clear()
        _AREA_CACHE[_key]=(list(per),area,zone,gx,gy) if return_zone else (list(per),area)
    if return_zone:
        return per,area,zone,gx,gy
    return per,area


def edge_contact_lf(A,B,zone,gx,gy,res,facet):
    ""









    A=np.asarray(A,float); B=np.asarray(B,float); L=float(np.hypot(*(B-A)))
    if L<=0: return 0.0
    d=(B-A)/L; nrm=np.array([-d[1],d[0]])
    pf=Path([tuple(p) for p in facet]); mid=(A+B)/2
    if not pf.contains_point(tuple(mid+nrm*res*3)): nrm=-nrm   
    H,W=zone.shape; n=max(int(L/(res*0.5)),2)
    
    
    
    t=((np.arange(n)+0.5)/n)[:,None]                       
    base=A[None,:]+t*(B-A)[None,:]                         
    k=np.array([1.0,2.0,3.0,4.0])[None,:,None]             
    p=base[:,None,:]+nrm[None,None,:]*(k*res)              
    jx=np.rint((p[:,:,0]-gx[0])/res).astype(np.int64)
    iy=np.rint((p[:,:,1]-gy[0])/res).astype(np.int64)
    ok=(iy>=0)&(iy<H)&(jx>=0)&(jx<W)
    z=np.zeros((n,4),bool)
    z[ok]=zone[iy[ok],jx[ok]]
    hit=int((z.sum(axis=1)>=2).sum())
    return hit/n*L

def edge_contacts(facet,valleys,edges,penetrations=None,notches=None,
                  appurtenances=None,res=0.04,shake_measurements=None):
    ""




    _,_,zone,gx,gy=affected_area(facet,valleys,penetrations,notches,
                                 appurtenances,res=res,return_zone=True,
                                 shake_measurements=shake_measurements)
    
    
    
    _ez = _exact_zone_for(facet, valleys, penetrations, notches, appurtenances, shake_measurements)
    _ctx = _contact_context(_ez, facet, valleys, penetrations, notches, appurtenances, res, shake_measurements)   
    out={}
    for A,B,et,tot in edges:
        if 'VALLEY' in et.upper():
            continue
        out[et]=((_exact_contact_once(_ez,_ctx,A,B) if _ez is not None else edge_contact_lf(A,B,zone,gx,gy,res,facet)),tot)
    return out

def _contact_context(zone, facet, valleys, penetrations, notches, appurtenances, res, shake_measurements):
    ""



    if zone is None:
        return None
    try:
        prof = system_for_profile(shake_measurements).resolve_profile(shake_measurements)
        return _fp_canon((_area_cache_key(facet, valleys, penetrations, notches, appurtenances, res, prof, True),
                          zone.facet, zone.pens, zone.nots, zone.events, ExactZone.edge_contact_lf.__defaults__))
    except (_Unfingerprintable, TypeError, ValueError):
        return None

def _contact_cache_key(context, A, B):
    ""
    if context is None:
        return None
    try:
        ends = [_fp_canon([float(v) for v in np.asarray(p, float).ravel()]) for p in (A, B)]
    except (_Unfingerprintable, TypeError, ValueError):
        return None
    canon = ["frame-contact-v1", context, ends]
    return _hashlib.sha256(_json.dumps(canon, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()

def _exact_contact_once(zone, context, A, B):
    ""

    key = _contact_cache_key(context, A, B)
    if key is not None:
        hit = _CONTACT_CACHE.get(key)
        if hit is not None:
            return hit
    lf = zone.edge_contact_lf(A, B)
    if key is not None and _math.isfinite(lf):
        if len(_CONTACT_CACHE) >= _CONTACT_CACHE_MAX: _CONTACT_CACHE.clear()
        _CONTACT_CACHE[key] = lf
    return lf

def _exact_zone_for(facet, valleys, penetrations=None, notches=None, appurtenances=None, shake_measurements=None):
    ""


    _system = system_for_profile(shake_measurements)
    prof = _system.resolve_profile(shake_measurements)
    events = []
    if valleys:
        _valley = _system.disturbance.get("VALLEY")
        _pieces_fn = getattr(_sys.modules.get(getattr(_valley, "__module__", "") or ""), "VALLEY_EXACT_BAND_PIECES", None)
        if _pieces_fn is None:
            return None
        for vs, va, fan in valleys:
            events.append(("BAND", PROPAGATE_TO_RIDGE, _pieces_fn((vs, va, fan), facet, prof)))
    for app in (appurtenances or []):
        events.append(("POLY", [(float(q[0]), float(q[1])) for q in appurtenance_cutback_rect(app, _system.system_id)]))
    return ExactZone(facet, penetrations, notches, events)


def transition_detect(eA, eB, pA, pB, fA, fB):
    ""




    c1 = abs(pA - pB) > 0.5
    dz = abs(eA[2] - eB[2])
    ln = np.hypot(eA[0] - eB[0], eA[1] - eB[1])
    c2 = degrees(atan2(dz, ln)) <= 15
    c3 = np.dot(fA, fB) > 0
    return (c1 and c2), (c1 and c2 and c3)


def getP(txt,ids):
    P={}
    for c in ids:
        m=re.search(rf'POINT id="{c}" data="([-\d.]+),([-\d.]+),([-\d.]+)"',txt)
        if m: P[c]=tuple(float(z) for z in m.groups())
    return P

def mkframe_pts(points3d_order, eave_a, eave_b):
    ""

    O,x,up=facet_frame_axes(points3d_order, eave_a, eave_b)
    return lambda p3: np.array([np.dot(np.array(p3,float)-O,x),
                                np.dot(np.array(p3,float)-O,up)])

def excluded_region_aware_notch_fan(facet, holes, seg_a, seg_b, band=2.0, reach=8.0, res=0.4):
    ""


















    fp = np.asarray(facet, dtype=float)[:, :2]
    def _pip(pt, poly):
        x, y = pt; n = len(poly); c = False; j = n - 1
        for i in range(n):
            xi, yi = poly[i][0], poly[i][1]; xj, yj = poly[j][0], poly[j][1]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-30) + xi):
                c = not c
            j = i
        return c
    def _in_excluded(pt):
        return any(_pip(pt, h) for h in holes)
    a = np.asarray(seg_a, dtype=float)[:2]; b = np.asarray(seg_b, dtype=float)[:2]
    mid = (a + b) / 2.0
    d = b - a; d = d / (np.linalg.norm(d) + 1e-30)
    nrm = np.array([-d[1], d[0]])
    def _xfan(vec): return 1 if vec[0] > 0 else -1
    p_plus = mid + nrm * band; p_minus = mid - nrm * band
    plus_valid = _pip(p_plus, fp) and not _in_excluded(p_plus)
    minus_valid = _pip(p_minus, fp) and not _in_excluded(p_minus)
    if plus_valid and not minus_valid:
        return _xfan(nrm)
    if minus_valid and not plus_valid:
        return _xfan(-nrm)
    up = float(fp[:, 1].max() - mid[1]); up = up if up > 1.0 else 25.0
    def _open(side):
        perp = side * nrm; area = 0.0
        for i in range(1, int(reach / res) + 1):
            for k in range(0, int(up / res) + 1):
                pt = mid + perp * (i * res) + np.array([0.0, k * res])
                if _pip(pt, fp) and not _in_excluded(pt):
                    area += res * res
        return area
    pa, ma = _open(1), _open(-1)
    if abs(pa - ma) > 3.0:
        return _xfan(nrm) if pa > ma else _xfan(-nrm)
    cen = fp.mean(axis=0)
    return 1 if cen[0] > mid[0] else -1
















RUN_EDGE_TYPES = ("RIDGE", "HIP")
_RUN_COLLINEAR_COS = 0.999       
_RUN_POINT_DIGITS = 4            


def _run_natural_key(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(s))]


def _run_len3d(pts):
    return float(sum(np.linalg.norm(np.subtract(pts[k + 1], pts[k])) for k in range(len(pts) - 1)))


def ridge_hip_runs(geom):
    ""










    pts = geom.points
    lines = [l for l in geom.lines.values() if l.type in RUN_EDGE_TYPES and len(l.path) >= 2]

    def _key(pid):
        return tuple(round(float(c), _RUN_POINT_DIGITS) for c in pts[pid])

    def _unit(a, b):
        v = np.subtract(pts[b], pts[a]).astype(float)
        n = float(np.linalg.norm(v))
        return v / n if n > 0 else v

    parent = {l.id: l.id for l in lines}

    def _find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    
    ends = {}
    for l in lines:
        ends.setdefault(_key(l.path[0]), []).append((l, _unit(l.path[0], l.path[1])))
        ends.setdefault(_key(l.path[-1]), []).append((l, _unit(l.path[-1], l.path[-2])))
    for members in ends.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                (la, da), (lb, db) = members[i], members[j]
                if la.id != lb.id and la.type == lb.type and float(np.dot(da, db)) <= -_RUN_COLLINEAR_COS:
                    ra, rb = _find(la.id), _find(lb.id)
                    if ra != rb:
                        parent[rb] = ra

    groups = {}
    for l in lines:
        groups.setdefault(_find(l.id), []).append(l)

    roof_faces = {fid: f for fid, f in geom.faces.items() if getattr(f, "type", "") == "ROOF"}
    out = []
    for members in groups.values():
        members = sorted(members, key=lambda l: _run_natural_key(l.id))
        ids = [l.id for l in members]
        typ = members[0].type
        total = sum(_run_len3d([pts[p] for p in l.path]) for l in members)
        
        a0, b0 = members[0].path[0], members[0].path[-1]
        ref = np.subtract(pts[b0], pts[a0]).astype(float)[:2]
        left, right = set(), set()
        idset = set(ids)
        for fid, f in roof_faces.items():
            if not idset.intersection(f.line_ids):
                continue
            fpts = [pts[p] for lid in f.line_ids for p in geom.lines[lid].path if lid in geom.lines]
            cx = float(np.mean([p[0] for p in fpts])); cy = float(np.mean([p[1] for p in fpts]))
            side = ref[0] * (cy - pts[a0][1]) - ref[1] * (cx - pts[a0][0])
            (left if side > 0 else right).add(fid)
        out.append({"run_id": f"{typ}:{'+'.join(ids)}", "type": typ, "edge_ids": ids, "total_LF": total,
                    "facets_left": sorted(left, key=_run_natural_key),
                    "facets_right": sorted(right, key=_run_natural_key)})
    return sorted(out, key=lambda r: _run_natural_key(r["run_id"]))
