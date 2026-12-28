""


































































from __future__ import annotations

from collections import namedtuple
from typing import Optional

BASE_FLASHED = "BASE_FLASHED"
CURB_FLASHED = "CURB_FLASHED"
FLASHING_METHODS = (BASE_FLASHED, CURB_FLASHED)
FLASHING_METHOD_SET = frozenset(FLASHING_METHODS)




AppurtType = namedtuple("AppurtType", "flashing_method standard_base_in category note")









APPURTENANCE_TYPES = {
    "PIPE":       AppurtType(BASE_FLASHED, 10.0, "PIPE_JACK_FLASH", "pipe jack flashing, 1.5-2in pipe"),
    "TURTLE":     AppurtType(BASE_FLASHED, 12.0, "BOX_VENT", "box / turtle vent"),
    "TURBINE":    AppurtType(BASE_FLASHED, 14.0, "TURBINE_VENT", "turbine vent"),
    "POWER_VENT": AppurtType(BASE_FLASHED, 18.0, "POWER_VENT", "power attic vent"),
    
    
    
    
    
    
    "VENT_CAP":   AppurtType(BASE_FLASHED, 10.0, "VENT_CAP", "roof exhaust cap (Broan-style vent cap)"),
    
    
    
    
    
    
    
    "PIPE_6":     AppurtType(BASE_FLASHED, 16.0, "PIPE_JACK_FLASH", "pipe jack flashing, 6in nominal pipe"),
    "PIPE_8":     AppurtType(BASE_FLASHED, 18.0, "PIPE_JACK_FLASH", "pipe jack flashing, 8in nominal pipe"),
    "CHIMNEY":    AppurtType(CURB_FLASHED, None, "CHIMNEY_FLASH",
                             "measured; an 18in IWS strip around the perimeter"),
    "SKYLIGHT":   AppurtType(CURB_FLASHED, None, "SKYLIGHT_FLASH",
                             "measured; an 18in IWS strip around the perimeter"),
}



















CATEGORY_ONLY_TYPES = {
    "ENDWALL_FLASH":    AppurtType(CURB_FLASHED, None, "ENDWALL_FLASH", "measured; a run, not a penetration"),
    "RIDGE_VENT":       AppurtType(CURB_FLASHED, None, "RIDGE_VENT", "measured; a run along the ridge"),
    "STEP_FLASH":       AppurtType(CURB_FLASHED, None, "STEP_FLASH", "measured; a run up a wall"),
    "TRANSITION_FLASH": AppurtType(CURB_FLASHED, None, "TRANSITION_FLASH",
                                   "measured; a run along a system boundary"),
}









CATEGORY_CANONICAL_LABEL = {"PIPE_JACK_FLASH": "PIPE"}
APPURTENANCE_TYPES_BY_CATEGORY = {}
for _lab, _t in APPURTENANCE_TYPES.items():
    _canon = CATEGORY_CANONICAL_LABEL.get(_t.category)
    if _canon is not None and _lab != _canon:
        continue                                        
    assert _t.category not in APPURTENANCE_TYPES_BY_CATEGORY, (
        f"category {_t.category!r} has two labels and no canonical one; name it in CATEGORY_CANONICAL_LABEL")
    APPURTENANCE_TYPES_BY_CATEGORY[_t.category] = _t
assert APPURTENANCE_TYPES_BY_CATEGORY["PIPE_JACK_FLASH"] is APPURTENANCE_TYPES["PIPE"], \
    "a bare PIPE_JACK_FLASH must keep meaning the generic 10in pipe jack"
del _lab, _t, _canon
for _cat, _t in CATEGORY_ONLY_TYPES.items():
    assert _cat == _t.category, f"category-only entry {_cat!r} declares category {_t.category!r}"
    assert _cat not in APPURTENANCE_TYPES_BY_CATEGORY, (
        f"{_cat!r} is already reachable through a label; declare it once, in APPURTENANCE_TYPES")
    APPURTENANCE_TYPES_BY_CATEGORY[_cat] = _t
del _cat, _t


def _norm(v) -> str:
    return str(v or "").strip().upper()


def resolve_type(appurt_type=None, category=None) -> Optional[AppurtType]:
    ""




    t = APPURTENANCE_TYPES.get(_norm(appurt_type))
    if t is not None:
        return t
    return APPURTENANCE_TYPES_BY_CATEGORY.get(_norm(category))


def flashing_method(appurt_type: Optional[str] = None, category: Optional[str] = None) -> str:
    ""



    t = resolve_type(appurt_type, category)
    return t.flashing_method if t is not None else CURB_FLASHED


def standard_base_in(appurt_type: Optional[str] = None,
                     category: Optional[str] = None) -> Optional[float]:
    ""
    t = resolve_type(appurt_type, category)
    return t.standard_base_in if t is not None else None


def is_base_flashed(appurt_type: Optional[str] = None, category: Optional[str] = None) -> bool:
    return flashing_method(appurt_type, category) == BASE_FLASHED


def declared_types():
    ""
    return tuple(sorted(APPURTENANCE_TYPES))


def declared_categories():
    ""
    return tuple(sorted(APPURTENANCE_TYPES_BY_CATEGORY))












RUN_CATEGORIES = frozenset({"ENDWALL_FLASH", "RIDGE_VENT", "STEP_FLASH", "TRANSITION_FLASH"})
assert RUN_CATEGORIES <= set(APPURTENANCE_TYPES_BY_CATEGORY), "every run category must stay declared"


def is_run_category(category) -> bool:
    ""
    return _norm(category) in RUN_CATEGORIES


def point_item_categories():
    ""

    return tuple(sorted(c for c in APPURTENANCE_TYPES_BY_CATEGORY if c not in RUN_CATEGORIES))





















MISLABEL_FACTOR = 2.0


def size_suggests_mislabel(appurt_type=None, category=None, width_ft=None, height_ft=None):
    ""





    t = resolve_type(appurt_type, category)
    if t is None or t.standard_base_in is None:
        return None
    return base_size_suggests_mislabel(t.standard_base_in, width_ft, height_ft)


def base_size_suggests_mislabel(standard_base_in, width_ft=None, height_ft=None):
    ""


    if standard_base_in is None:
        return None
    try:
        worst_ft = max(float(width_ft or 0.0), float(height_ft or 0.0))
    except (TypeError, ValueError):
        return None
    if worst_ft <= 0.0:
        return None
    measured_in = worst_ft * 12.0
    if measured_in < float(standard_base_in) * MISLABEL_FACTOR:
        return None
    return (standard_base_in, round(measured_in, 1), round(measured_in / float(standard_base_in), 1))


def mislabel_citation(mis):
    ""









    if mis is None:
        return ""
    standard_in, measured_in, factor = mis
    return (f"; SIZE DOES NOT MATCH THE LABEL: measures {measured_in:g}in against a "
            f"{standard_in:g}in standard base ({factor:g}x) — confirm the type")

















RAIN_CAP_CATEGORY = "RAIN_CAP"
RAIN_CAP_COLLAR_CATEGORY = "RAIN_CAP_COLLAR"
JACK_COMPONENT_CATEGORIES = (RAIN_CAP_CATEGORY, RAIN_CAP_COLLAR_CATEGORY)
JACK_COMPONENTS = {"PIPE_6": (5, 6), "PIPE_8": (8,)}       
assert set(JACK_COMPONENTS) <= set(APPURTENANCE_TYPES), "a component host must be a declared jack type"
assert all(APPURTENANCE_TYPES[t].category == "PIPE_JACK_FLASH" for t in JACK_COMPONENTS), "components ride on pipe jacks"
assert not set(JACK_COMPONENT_CATEGORIES) & set(APPURTENANCE_TYPES_BY_CATEGORY), \
    "a rain cap is a component, never an appurtenance type of its own (no footprint, no OTHER category)"


COMPONENT_ROW_KEYS = ("marker_id", "source", "host_face_id", "jack_type", "rain_cap", "collar")
COMPONENT_SOURCES = ("XML", "USER")


class JackComponentError(ValueError):
    ""


def rain_cap_sizes(jack_type) -> tuple:
    ""
    return JACK_COMPONENTS.get(_norm(jack_type), ())


def validate_component_row(row) -> dict:
    ""



    if not isinstance(row, dict):
        raise JackComponentError(f"a rain-cap row must be a record; got {type(row).__name__}")
    keys = set(row)
    if keys != set(COMPONENT_ROW_KEYS):
        raise JackComponentError(f"a rain-cap row carries exactly {list(COMPONENT_ROW_KEYS)}; got {sorted(keys)}")
    mid, src, host = row["marker_id"], row["source"], row["host_face_id"]
    if not isinstance(mid, str) or not mid.strip() or not isinstance(host, str) or not host.strip():
        raise JackComponentError(f"a rain-cap row names its marker and host facet; got {mid!r} on {host!r}")
    if src not in COMPONENT_SOURCES:
        raise JackComponentError(f"rain-cap row {mid}: source must be one of {list(COMPONENT_SOURCES)}; got {src!r}")
    jt = row["jack_type"]
    if not isinstance(jt, str) or jt not in JACK_COMPONENTS:
        raise JackComponentError(f"rain-cap row {mid}: a rain cap is chosen only on a 6 in or 8 in pipe jack "
                                 f"({sorted(JACK_COMPONENTS)}); got {jt!r}")
    cap = row["rain_cap"]
    if isinstance(cap, bool) or not isinstance(cap, int) or cap not in JACK_COMPONENTS[jt]:
        raise JackComponentError(f"rain-cap row {mid}: a {jt} takes a rain cap of {list(JACK_COMPONENTS[jt])} in; "
                                 f"got {cap!r}")
    if not isinstance(row["collar"], bool):
        raise JackComponentError(f"rain-cap row {mid}: collar must be true or false; got {row['collar']!r}")
    return {"marker_id": mid, "source": src, "host_face_id": host, "jack_type": jt, "rain_cap": cap,
            "collar": row["collar"]}


def component_line(rain_cap: int, collar: bool):
    ""
    if collar:
        return RAIN_CAP_COLLAR_CATEGORY, f"Rain cap and collar – {int(rain_cap)} in"
    return RAIN_CAP_CATEGORY, f"Rain cap – {int(rain_cap)} in"




















CHIMNEY_HOST_TYPE = "CHIMNEY"
FLUE_CAP_CATEGORY = "FLUE_CAP"
CHASE_COVER_CATEGORY = "CHIMNEY_CHASE_COVER"
SHROUD_CATEGORY = "CHIMNEY_SHROUD"
CHIMNEY_TOP_CATEGORIES = (FLUE_CAP_CATEGORY, CHASE_COVER_CATEGORY, SHROUD_CATEGORY) + JACK_COMPONENT_CATEGORIES
FLUE_CAP_ITEM = "Flue cap"
CHASE_COVER_ITEM = "Chimney chase cover"
SHROUD_ITEM = "Chimney shroud"


CHIMNEY_VENT_CAP_SIZES = tuple(sorted({s for _sizes in JACK_COMPONENTS.values() for s in _sizes}))
assert CHIMNEY_VENT_CAP_SIZES == (5, 6, 8), "the chimney-hosted rain cap sizes are exactly AP-04b's"


CHIMNEY_TOP_OPERATION = "R_AND_R"
CHIMNEY_TOP_ROW_KEYS = ("marker_id", "source", "host_face_id", "group", "flue_caps", "chase_cover", "shroud",
                        "vent_caps", "operation")
CHIMNEY_VENT_CAP_KEYS = ("rain_cap", "collar")

CHIMNEY_TOP_KINDS = ("flue caps", "chase cover", "shroud", "rain caps")
assert not set(CHIMNEY_TOP_CATEGORIES[:3]) & set(APPURTENANCE_TYPES_BY_CATEGORY), \
    "a chimney-top part is never an appurtenance type of its own (no footprint, no OTHER category)"


class ChimneyTopError(ValueError):
    ""


def _is_count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def validate_chimney_top_row(row) -> dict:
    ""



    if not isinstance(row, dict):
        raise ChimneyTopError(f"a chimney-top row must be a record; got {type(row).__name__}")
    if set(row) != set(CHIMNEY_TOP_ROW_KEYS):
        raise ChimneyTopError(f"a chimney-top row carries exactly {list(CHIMNEY_TOP_ROW_KEYS)}; got {sorted(row)}")
    mid, src, host, group = row["marker_id"], row["source"], row["host_face_id"], row["group"]
    for name, v in (("marker", mid), ("host facet", host), ("chimney group", group)):
        if not isinstance(v, str) or not v.strip():
            raise ChimneyTopError(f"a chimney-top row names its {name}; got {v!r} (marker {mid!r})")
    if src not in COMPONENT_SOURCES:
        raise ChimneyTopError(f"chimney-top marker {mid}: source must be one of {list(COMPONENT_SOURCES)}; got {src!r}")
    if not _is_count(row["flue_caps"]):
        raise ChimneyTopError(f"chimney-top marker {mid}: the flue-cap count must be a whole number of 0 or more; "
                              f"got {row['flue_caps']!r}")
    for k in ("chase_cover", "shroud"):
        if not isinstance(row[k], bool):
            raise ChimneyTopError(f"chimney-top marker {mid}: {k.replace('_', ' ')} must be true or false; got {row[k]!r}")
    vents = row["vent_caps"]
    if not isinstance(vents, list):
        raise ChimneyTopError(f"chimney-top marker {mid}: rain caps must be a list; got {type(vents).__name__}")
    out_vents = []
    for v in vents:
        if not isinstance(v, dict) or set(v) != set(CHIMNEY_VENT_CAP_KEYS):
            raise ChimneyTopError(f"chimney-top marker {mid}: a rain cap is exactly {list(CHIMNEY_VENT_CAP_KEYS)}; got {v!r}")
        cap = v["rain_cap"]
        if isinstance(cap, bool) or not isinstance(cap, int) or cap not in CHIMNEY_VENT_CAP_SIZES:
            raise ChimneyTopError(f"chimney-top marker {mid}: a rain cap through a chimney is {list(CHIMNEY_VENT_CAP_SIZES)} in "
                                  f"(no other size is in the catalog); got {cap!r}")
        if not isinstance(v["collar"], bool):
            raise ChimneyTopError(f"chimney-top marker {mid}: collar must be true or false; got {v['collar']!r}")
        out_vents.append({"rain_cap": cap, "collar": v["collar"]})
    if row["operation"] != CHIMNEY_TOP_OPERATION:
        raise ChimneyTopError(f"chimney-top marker {mid}: every selected chimney-top part is Remove & Replace "
                              f"({CHIMNEY_TOP_OPERATION}); got {row['operation']!r}")
    norm = {"marker_id": mid, "source": src, "host_face_id": host, "group": group, "flue_caps": row["flue_caps"],
            "chase_cover": row["chase_cover"], "shroud": row["shroud"], "vent_caps": out_vents,
            "operation": CHIMNEY_TOP_OPERATION}
    if not chimney_top_kinds(norm):
        raise ChimneyTopError(f"chimney-top marker {mid}: the row holds no chimney-top part (no work is sent as no row)")
    return norm


def chimney_top_kinds(row) -> tuple:
    ""
    has = {"flue caps": row["flue_caps"] > 0, "chase cover": row["chase_cover"], "shroud": row["shroud"],
           "rain caps": bool(row["vent_caps"])}
    return tuple(k for k in CHIMNEY_TOP_KINDS if has[k])


def check_chimney_top_group(rows) -> None:
    ""


    rows = list(rows)
    if not rows:
        return
    names = " + ".join(sorted({r["marker_id"] for r in rows}))
    for kind in CHIMNEY_TOP_KINDS:
        owners = sorted(r["marker_id"] for r in rows if kind in chimney_top_kinds(r))
        if len(owners) > 1:
            raise ChimneyTopError(f"chimney {names}: {kind} are listed on more than one of its linked markers "
                                  f"({', '.join(owners)}); one physical chimney's {kind} are entered on ONE marker, so no "
                                  f"part is counted twice")
    if any(r["shroud"] for r in rows):
        others = sorted({k for r in rows for k in chimney_top_kinds(r) if k != "shroud"})
        if others:
            raise ChimneyTopError(f"chimney {names}: a chimney shroud excludes every other chimney-top part, but "
                                  f"{', '.join(others)} are also listed on this chimney")


def chimney_top_lines(row):
    ""

    out = []
    if row["flue_caps"] > 0:
        out.append((FLUE_CAP_CATEGORY, FLUE_CAP_ITEM, float(row["flue_caps"])))
    if row["chase_cover"]:
        out.append((CHASE_COVER_CATEGORY, CHASE_COVER_ITEM, 1.0))
    if row["shroud"]:
        out.append((SHROUD_CATEGORY, SHROUD_ITEM, 1.0))
    for v in row["vent_caps"]:
        cat, item = component_line(v["rain_cap"], v["collar"])
        out.append((cat, item, 1.0))
    return out


def chimney_top_category_on_other(kind_label, other_category) -> bool:
    ""


    return _norm(kind_label) == "OTHER" and _norm(other_category) in CHIMNEY_TOP_CATEGORIES










OTHER_CATEGORY_NOT_SINGLE_ITEM_WORDING = ("is not a category a single item can carry")


def other_category_not_single_item(kind_label, other_category) -> bool:
    ""

    if _norm(kind_label) != "OTHER":
        return False
    cat = str(other_category if other_category is not None else "").strip()
    if not cat or cat in point_item_categories():
        return False
    return not is_run_category(cat) and not chimney_top_category_on_other(kind_label, cat)
