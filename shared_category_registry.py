
""





import hashlib
from typing import Mapping, Optional




























CORE_REGISTRY = (
    "APPURT_IWS","BOX_VENT","CHIMNEY_CHASE_COVER","CHIMNEY_FLASH","DEBRIS_DISPOSAL",
    "DRIP_EDGE","ENDWALL_FLASH","EQUIPMENT","FIELD_COVERING","FIELD_FELT",
    "FIELD_TEAROFF","FLUE_CAP","GABLE_CORNICE","GENERAL_LABOR","HIGH_SLOPE_CHARGE",
    "HIP_CAPS","IWS","PIPE_JACK_FLASH","POWER_VENT","RIDGE_CAPS",
    "RIDGE_HIP_CAP","RIDGE_VENT","ROOFER_LABOR","SKYLIGHT_FLASH",
    "STARTER","STEEP_CHARGE","STEP_FLASH","TRANSITION_FLASH","TURBINE_VENT",
    "UNMAPPED","VALLEY_METAL","VENT_CAP",
)
CORE_REGISTRY_SET = frozenset(CORE_REGISTRY)


























SHARED_REGISTRY = (
    "COUNTERFLASHING",      
                            
    "SKYLIGHT_UNIT",        
                            
                            
                            
    "RAIN_CAP",             
    "RAIN_CAP_COLLAR",      
    "CHIMNEY_SHROUD",       
    
    
    
    
    
    "TERMINATION_BAR",      
    "CANT_STRIP",           
    
    
    
    
    
    
    
    "COPING",               
    
    
    
    
    
    
    "GUTTER_APRON",         
    "ROOFING_MASTIC",       
    
    
    
    
    
    
    
    "ROOF_ISO_INSULATION_BOARD",   
    "ROOF_COVER_BOARD",            
    
    
    "ROOF_SHEATHING_OVERLAY",      
    
    
    
    
    
    
    
    
    "ROOF_DRAIN",                  
    "ROOF_PITCH_POCKET",           
    "CUSTOM_PAN_FLASHING",         
    
    
    
    
    
    
    
    
    "ROOF_SCUPPER",                
    "ROOF_CURB",                   
    "ROOF_CURB_WOOD_NAILER",       
                                   
)


ENTERED_AREA_CATEGORIES = ("ROOF_SHEATHING_OVERLAY",)
SHARED_REGISTRY_SET = frozenset(SHARED_REGISTRY)
_SHARED_IN_USE = set()    






















CATALOG_SHARED_IDS = ("RAIN_CAP", "RAIN_CAP_COLLAR", "CHIMNEY_SHROUD")
assert set(CATALOG_SHARED_IDS) <= SHARED_REGISTRY_SET, "a catalog-owned id must be a shared id"





SHARED_DISPLAY_LABELS = {
    "COUNTERFLASHING": "Counterflashing",
    "SKYLIGHT_UNIT": "Skylight (detach and reset, or replace)",
    "RAIN_CAP": "Rain cap",                                  
    "RAIN_CAP_COLLAR": "Rain cap and collar",                
    "CHIMNEY_SHROUD": "Chimney shroud",                      
    "TERMINATION_BAR": "Termination bar",                    
    "CANT_STRIP": "Cant strip",                              
    "COPING": "Coping / cap flashing",                       
    "GUTTER_APRON": "Gutter apron",                          
    "ROOFING_MASTIC": "Roofing mastic",                      
    "ROOF_ISO_INSULATION_BOARD": "ISO insulation board",     
    "ROOF_COVER_BOARD": "Cover board",                       
    "ROOF_SHEATHING_OVERLAY": "Sheathing overlay",           
    "ROOF_DRAIN": "Roof drain",                              
    "ROOF_PITCH_POCKET": "Pitch pocket",                     
    "CUSTOM_PAN_FLASHING": "Custom pan flashing",            
    "ROOF_SCUPPER": "Scupper",                               
    "ROOF_CURB": "Roof curb",                                
    "ROOF_CURB_WOOD_NAILER": "Curb wood nailer",             
}


def shared_labels_in_use():
    ""
    return {c: SHARED_DISPLAY_LABELS[c] for c in sorted(_SHARED_IN_USE) if c in SHARED_DISPLAY_LABELS}







_LOW_SLOPE_OP_WORDS = {"D_AND_R": "detach and reset", "R_AND_R": "remove and replace", "INSTALL": "install (required new piece)"}
_LOW_SLOPE_PART_WORDS = {"BODY": "drain body", "RING": "clamping ring", "STRAINER": "strainer / dome"}
LOW_SLOPE_LINE_TABLE = {}
for _p in ("BODY", "RING", "STRAINER"):
    for _o in ("D_AND_R", "R_AND_R"):
        LOW_SLOPE_LINE_TABLE[("DRAIN", _p, _o)] = ("ROOF_DRAIN", f"Roof drain — {_LOW_SLOPE_PART_WORDS[_p]} — {_LOW_SLOPE_OP_WORDS[_o]}")
LOW_SLOPE_LINE_TABLE[("DRAIN", "COMPLETE", "R_AND_R")] = (
    "ROOF_DRAIN", "Roof drain — complete assembly (body, clamping ring, strainer / dome) — remove and replace")
LOW_SLOPE_LINE_TABLE[("PITCH_POCKET", "POCKET", "R_AND_R")] = ("ROOF_PITCH_POCKET", "Pitch pocket — complete assembly — remove and replace")
for _o in ("R_AND_R", "D_AND_R", "INSTALL"):
    LOW_SLOPE_LINE_TABLE[("CUSTOM_PAN", "PAN", _o)] = (
        "CUSTOM_PAN_FLASHING", f"Custom-fabricated bonderized metal pan flashing — {_LOW_SLOPE_OP_WORDS[_o]} — custom bid item")
del _p, _o
LOW_SLOPE_LINE_CITATION = "One for each piece and operation the estimator confirmed; not priced"      
LOW_SLOPE_LINE_PROVENANCE = "Owner Q8 shared low-slope component ruling (MB-01c / Q8-A r1): 1 EA per confirmed piece / operation"      


def low_slope_line_spec(kind, part, operation):
    ""

    key = (str(kind), str(part), str(operation))
    if key not in LOW_SLOPE_LINE_TABLE:
        raise KeyError(f"FRAME: no shared low-slope line exists for {key}; the (kind, part, operation) table is finite")
    return LOW_SLOPE_LINE_TABLE[key]


def low_slope_line_problems(line, kind, part, operation, system_id):
    ""

    try:
        cat, item = low_slope_line_spec(kind, part, operation)
    except KeyError as exc:
        return [str(exc)]
    out = []
    for name, want in (("category_id", cat), ("item", item), ("unit", "EA"), ("gate", "CONFIRM"), ("xact_code", None),
                       ("material_profile_id", system_id), ("citation", LOW_SLOPE_LINE_CITATION)):
        got = getattr(line, name, "<absent>")
        if got != want:
            out.append(f"{name} {got!r} != {want!r}")
    q = getattr(line, "qty", None)
    if isinstance(q, bool) or not isinstance(q, (int, float)) or float(q) != 1.0:
        out.append(f"qty {q!r} != 1")
    return out









LOW_SLOPE_NAILER_PROFILES = {   
    "1X2": (1, 2, "0.75", "LF"), "2X2": (2, 2, "1.5", "LF"), "1X4": (1, 4, "0.75", "BF"), "2X4": (2, 4, "1.5", "BF")}
_LOW_SLOPE_NAILER_WORDS = {"1X2": "1×2", "2X2": "2×2", "1X4": "1×4", "2X4": "2×4"}
LOW_SLOPE_PLY = "<declared curb-flashing ply>"     
LOW_SLOPE_B_LINE_TABLE = {}     
for _o in ("D_AND_R", "R_AND_R"):
    LOW_SLOPE_B_LINE_TABLE[("SCUPPER", "THROUGH_WALL", _o)] = (
        "ROOF_SCUPPER", "EA", f"Scupper — through-wall / parapet — {_LOW_SLOPE_OP_WORDS[_o]}")
    LOW_SLOPE_B_LINE_TABLE[("SCUPPER", "ROOF_EDGE", _o)] = ("ROOF_SCUPPER", "EA", f"Scupper — roof edge — {_LOW_SLOPE_OP_WORDS[_o]}")
    LOW_SLOPE_B_LINE_TABLE[("CURB", "OCCUPANT_SKYLIGHT", _o)] = (
        "SKYLIGHT_UNIT", "EA", f"Skylight on roof curb — {_LOW_SLOPE_OP_WORDS[_o]}")







LOW_SLOPE_WOOD_PROFILES = {     
    "1X2": (1, 2, "LF"), "2X2": (2, 2, "LF"), "1X4": (1, 4, "BF"), "2X4": (2, 4, "BF"),
    "2X6": (2, 6, "BF"), "2X8": (2, 8, "BF"), "2X10": (2, 10, "BF"), "2X12": (2, 12, "BF")}
LOW_SLOPE_FRAME_STOCK = {       
    "2X4": "3.5", "2X6": "5.5", "2X8": "7.25", "2X10": "9.25", "2X12": "11.25"}
LOW_SLOPE_FINISH_FAMILIES = {   
    "MIXED_2": ("2X2", "1X2"), "MIXED_4": ("2X4", "1X4")}
_LOW_SLOPE_WOOD_WORDS = {p: p.replace("X", "×") for p in LOW_SLOPE_WOOD_PROFILES}
_LOW_SLOPE_WOOD_OP_WORDS = {"INSTALL": "install", "R_AND_R": "remove and replace (like-for-like)", "REMOVE": "remove"}
for _p, (_t, _w, _g, _u) in LOW_SLOPE_NAILER_PROFILES.items():
    LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_NAILER_" + _p, "INSTALL")] = (
        "ROOF_CURB_WOOD_NAILER", _u, f"Curb raise — {_LOW_SLOPE_NAILER_WORDS[_p]} wood nailer — install ({_u})")
for _p in LOW_SLOPE_FRAME_STOCK:
    for _o in ("INSTALL", "R_AND_R"):
        _u = LOW_SLOPE_WOOD_PROFILES[_p][2]
        LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_FRAME_" + _p, _o)] = (
            "ROOF_CURB", _u, f"Curb rebuild — {_LOW_SLOPE_WOOD_WORDS[_p]} on-edge frame — {_LOW_SLOPE_WOOD_OP_WORDS[_o]} ({_u})")
for _p, (_t, _w, _u) in LOW_SLOPE_WOOD_PROFILES.items():
    LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_REMOVE_" + _p, "REMOVE")] = (
        "ROOF_CURB", _u, f"Curb rebuild — existing {_LOW_SLOPE_WOOD_WORDS[_p]} curb lumber — remove ({_u})")
for _p in sorted({x for fam in LOW_SLOPE_FINISH_FAMILIES.values() for x in fam}, key=list(LOW_SLOPE_WOOD_PROFILES).index):
    for _o in ("INSTALL", "R_AND_R"):
        _u = LOW_SLOPE_WOOD_PROFILES[_p][2]
        LOW_SLOPE_B_LINE_TABLE[("CURB", "WOOD_FINISH_" + _p, _o)] = (
            "ROOF_CURB_WOOD_NAILER", _u,
            f"Curb rebuild — {_LOW_SLOPE_WOOD_WORDS[_p]} flat finishing course — {_LOW_SLOPE_WOOD_OP_WORDS[_o]} ({_u})")
LOW_SLOPE_B_LINE_TABLE[("CURB", "BASE_PLY", "R_AND_R")] = (
    LOW_SLOPE_PLY, "SQ", "Curb flashing — base ply — full curb height plus roof lap — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CAP_PLY", "R_AND_R")] = (
    LOW_SLOPE_PLY, "SQ", "Curb flashing — cap ply — full curb height plus roof lap — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CANT", "R_AND_R")] = ("CANT_STRIP", "LF", "Cant strip at roof curb — remove and replace")
LOW_SLOPE_B_LINE_TABLE[("CURB", "CANT", "INSTALL")] = (
    "CANT_STRIP", "LF", "Cant strip at roof curb — install (no existing cant)")
del _p, _o, _t, _w, _g, _u
LOW_SLOPE_B_LINE_CITATION = "Physical work from the estimator's confirmed answers; not priced"        
LOW_SLOPE_B_LINE_PROVENANCE = ("Owner Q8 shared low-slope component ruling (MB-01c / Q8-B r1: scupper, curb, curb flashing, wood-nailer "
                               "raise, occupant): physical scope")                                    
_LOW_SLOPE_PLY_CATEGORY = {}    


def declare_low_slope_ply_category(system_id, category_id):
    ""

    owned = _PACKAGE_OWNED.get(system_id)
    if owned is None:
        raise ValueError(f"{system_id}: declare its categories before its curb-flashing ply id")
    if category_id not in owned or category_id == _PACKAGE_FIELD.get(system_id):
        raise ValueError(f"{system_id}: curb-flashing ply id {category_id!r} must be one of its own non-field ids {list(owned)}")
    prior = _LOW_SLOPE_PLY_CATEGORY.get(system_id)
    if prior is not None and prior != category_id:
        raise ValueError(f"{system_id}: already declared {prior!r} as its curb-flashing ply id")
    _LOW_SLOPE_PLY_CATEGORY[system_id] = category_id


def low_slope_ply_category(system_id):
    ""
    return _LOW_SLOPE_PLY_CATEGORY.get(str(system_id))


def low_slope_b_line_spec(kind, part, operation, system_id=None):
    ""

    key = (str(kind), str(part), str(operation))
    if key not in LOW_SLOPE_B_LINE_TABLE:
        raise KeyError(f"FRAME: no Q8-B low-slope line exists for {key}; the (kind, part, operation) table is finite")
    cat, unit, item = LOW_SLOPE_B_LINE_TABLE[key]
    if cat == LOW_SLOPE_PLY:
        cat = low_slope_ply_category(system_id)
        if cat is None:
            raise KeyError(f"FRAME: {system_id!r} declares no curb-flashing ply id; {key} cannot be billed under it")
    return cat, unit, item


def low_slope_b_line_problems(line, kind, part, operation, system_id, quantity):
    ""

    try:
        cat, unit, item = low_slope_b_line_spec(kind, part, operation, system_id)
    except KeyError as exc:
        return [str(exc)]
    out = []
    for name, want in (("category_id", cat), ("item", item), ("unit", unit), ("gate", "CONFIRM"), ("xact_code", None),
                       ("material_profile_id", system_id), ("citation", LOW_SLOPE_B_LINE_CITATION)):
        got = getattr(line, name, "<absent>")
        if got != want:
            out.append(f"{name} {got!r} != {want!r}")
    q = getattr(line, "qty", None)
    if isinstance(q, bool) or not isinstance(q, (int, float)) or isinstance(quantity, bool) \
            or not isinstance(quantity, (int, float)) or float(q) != float(quantity):
        out.append(f"qty {q!r} != {quantity!r}")
    return out


CORE_REGISTRY_HASH = "7a86a944c0652eb49e15875e9d9adc1c4cc5bc4d53ba3d90bf18f7855ec32d62"
REGISTRY_HASH = "72dc2aee2f78e7e90eda4d4a1c437f4730c922255135371a390cf73931f83da6"   
LEGACY_REGISTRY_HASH = REGISTRY_HASH










def registry_fingerprint(ids):
    data = "".join(x + "\n" for x in sorted(set(ids)))
    return hashlib.sha256(data.encode()).hexdigest()


class RegistryWiringError(LookupError):
    ""



def _no_package_error():
    return RegistryWiringError(
        "FRAME wiring: no roof-system package has registered its category ids with shared_category_registry, "
        "so the registry holds only the core vocabulary and would silently miss every package-owned id. This "
        "is missing wiring, not a data problem. Fix: import the installed packages' category modules (the "
        "bridge's shared boot helper does this for every page; a script must import one itself, e.g. any "
        "deploy/roof_systems/<system>/<system>_categories.py) before reading the registry.")


_PACKAGE_OWNED = {}       
_PACKAGE_USES = {}        
_PACKAGE_HASHES = {}      
_PACKAGE_FIELD = {}       


def _guard():
    if not _PACKAGE_OWNED:
        raise _no_package_error()


class _CompositeList(list):
    ""

    def __contains__(self, x): _guard(); return list.__contains__(self, x)
    def __iter__(self): _guard(); return list.__iter__(self)
    def __len__(self): _guard(); return list.__len__(self)
    def __getitem__(self, i): _guard(); return list.__getitem__(self, i)
    def __reversed__(self): _guard(); return list.__reversed__(self)
    def __eq__(self, o): _guard(); return list.__eq__(self, o)
    def __ne__(self, o): _guard(); return list.__ne__(self, o)
    def index(self, *a): _guard(); return list.index(self, *a)
    def count(self, x): _guard(); return list.count(self, x)
    def copy(self): _guard(); return list(list.__iter__(self))
    def __add__(self, o): _guard(); return list(list.__iter__(self)) + list(o)
    def __radd__(self, o): _guard(); return list(o) + list(list.__iter__(self))
    __hash__ = None


class _CompositeSet(set):
    ""

    def __contains__(self, x): _guard(); return set.__contains__(self, x)
    def __iter__(self): _guard(); return set.__iter__(self)
    def __len__(self): _guard(); return set.__len__(self)
    def __eq__(self, o): _guard(); return set.__eq__(self, o)
    def __ne__(self, o): _guard(); return set.__ne__(self, o)
    def __le__(self, o): _guard(); return set.__le__(self, o)
    def __lt__(self, o): _guard(); return set.__lt__(self, o)
    def __ge__(self, o): _guard(); return set.__ge__(self, o)
    def __gt__(self, o): _guard(); return set.__gt__(self, o)
    def __and__(self, o): _guard(); return set(set.__iter__(self)) & set(o)
    def __or__(self, o): _guard(); return set(set.__iter__(self)) | set(o)
    def __sub__(self, o): _guard(); return set(set.__iter__(self)) - set(o)
    def __xor__(self, o): _guard(); return set(set.__iter__(self)) ^ set(o)
    def __rand__(self, o): _guard(); return set(o) & set(set.__iter__(self))
    def __ror__(self, o): _guard(); return set(o) | set(set.__iter__(self))
    def __rsub__(self, o): _guard(); return set(o) - set(set.__iter__(self))
    def __rxor__(self, o): _guard(); return set(o) ^ set(set.__iter__(self))
    def issubset(self, o): _guard(); return set.issubset(self, o)
    def issuperset(self, o): _guard(); return set.issuperset(self, o)
    def isdisjoint(self, o): _guard(); return set.isdisjoint(self, o)
    def union(self, *o): _guard(); return set(set.__iter__(self)).union(*o)
    def intersection(self, *o): _guard(); return set(set.__iter__(self)).intersection(*o)
    def difference(self, *o): _guard(); return set(set.__iter__(self)).difference(*o)
    def copy(self): _guard(); return set(set.__iter__(self))
    __hash__ = None


REGISTRY = _CompositeList(sorted(CORE_REGISTRY))
REGISTRY_28 = REGISTRY          
REGISTRY_SET = _CompositeSet(CORE_REGISTRY)


def _rebuild():
    
    
    
    
    ids = sorted(CORE_REGISTRY_SET.union(_SHARED_IN_USE, *[set(v) for v in _PACKAGE_OWNED.values()]))
    list.__init__(REGISTRY, ids)                     
    set.clear(REGISTRY_SET); set.update(REGISTRY_SET, ids)


def register_package_categories(system_id, *, owns, uses=(), expected_hash=None, field_category=None):
    ""









    if not isinstance(system_id, str) or not system_id.strip():
        raise ValueError(f"system_id must be a non-empty string; got {system_id!r}")
    owned = tuple(sorted(set(owns)))
    used = tuple(sorted(set(uses)))
    if not owned:
        raise ValueError(f"{system_id}: a package must own at least one category id")
    for cid in owned + used:
        if not isinstance(cid, str) or not cid.strip() or cid != cid.strip():
            raise ValueError(f"{system_id}: category ids must be non-empty strings; got {cid!r}")
    core_clash = [c for c in owned if c in CORE_REGISTRY_SET]
    if core_clash:
        raise ValueError(f"{system_id}: cannot own {core_clash} — core already owns them. A package declares a "
                         f"core id in `uses`, it never re-owns it.")
    
    
    
    not_usable = [c for c in used if c not in CORE_REGISTRY_SET and c not in SHARED_REGISTRY_SET]
    if not_usable:
        raise ValueError(f"{system_id}: `uses` names {not_usable}, which are neither core ids nor shared ids "
                         f"(shared: {list(SHARED_REGISTRY)}). A package may use core or shared ids; ids it "
                         f"introduces go in `owns`.")
    if field_category is not None and field_category not in owned:
        raise ValueError(f"{system_id}: field_category {field_category!r} is not one of the ids it owns "
                         f"({list(owned)}); a package names its field covering among its own ids.")
    h = registry_fingerprint(owned)
    if expected_hash is not None and h != expected_hash:
        raise ValueError(f"{system_id}: owned-id hash {h} != the package's pinned {expected_hash}")
    prior = _PACKAGE_OWNED.get(system_id)
    if prior is not None:
        if prior == owned and _PACKAGE_USES.get(system_id) == used \
                and _PACKAGE_FIELD.get(system_id) == field_category:
            return h                                  
        raise ValueError(f"{system_id}: already registered owning {list(prior)}; a different declaration "
                         f"({list(owned)}) is a conflicting registration.")
    for other, ids in _PACKAGE_OWNED.items():
        clash = sorted(set(ids) & set(owned))
        if clash:
            raise ValueError(f"{system_id}: cannot own {clash} — package {other!r} already owns them.")
    _PACKAGE_OWNED[system_id] = owned
    _PACKAGE_USES[system_id] = used
    _SHARED_IN_USE.update(c for c in used if c in SHARED_REGISTRY_SET)
    _SHARED_IN_USE.update(CATALOG_SHARED_IDS)     
    _PACKAGE_HASHES[system_id] = h
    if field_category is not None:
        _PACKAGE_FIELD[system_id] = field_category
    _rebuild()
    return h


def registered_packages():
    return tuple(sorted(_PACKAGE_OWNED))


def package_uses(system_id):
    ""

    require_package(system_id)
    return _PACKAGE_USES.get(system_id, ())


def package_registry_hash(system_id):
    ""
    require_package(system_id)
    return _PACKAGE_HASHES[system_id]


def package_categories(system_id):
    require_package(system_id)
    return _PACKAGE_OWNED[system_id]


def composite_registry_hash():
    ""


    _guard()
    return registry_fingerprint(list.__iter__(REGISTRY))


def require_package(system_id):
    ""
    if system_id not in _PACKAGE_OWNED:
        if not _PACKAGE_OWNED:
            raise _no_package_error()
        raise RegistryWiringError(
            f"FRAME wiring: roof-system package {system_id!r} has not registered its category ids "
            f"(registered: {list(registered_packages())}). This is missing wiring, not a data problem. Fix: "
            f"import {system_id}'s category module before reading its ids.")


def validate_category_id(category_id):
    ""

    _guard()
    if (category_id in CORE_REGISTRY_SET or category_id in _SHARED_IN_USE
            or any(category_id in ids for ids in _PACKAGE_OWNED.values())):
        return category_id
    
    
    
    if category_id in SHARED_REGISTRY_SET:
        raise ValueError(f"category id {category_id!r} is a SHARED id, but no registered package declares it in "
                         f"`uses` (registered: {list(registered_packages())}). A shared id enters the registry "
                         f"only when a package says it emits it.")
    raise ValueError(f"category id {category_id!r} is in neither the core registry nor any registered package "
                     f"(registered: {list(registered_packages())}). Map it to UNMAPPED for human review, or load "
                     f"the package that owns it.")


assert registry_fingerprint(CORE_REGISTRY) == CORE_REGISTRY_HASH, "core registry changed without its hash"


















def field_category_id(system_id):
    ""


    if system_id not in _PACKAGE_OWNED:
        raise RegistryWiringError(
            f"FRAME wiring: field_category_id({system_id!r}) — no roof-system package by that id has registered its "
            f"category ids (registered: {list(registered_packages())}). Fix: import that package's category module, or "
            f"pass the system the line actually belongs to (ScopeLine.material_profile_id).")
    if system_id not in _PACKAGE_FIELD:
        raise RegistryWiringError(
            f"FRAME wiring: package {system_id!r} registered its category ids but declared no field category, so the "
            f"registry cannot say which is its field covering. Fix: pass field_category=<its field id> to "
            f"register_package_categories in its category module (Package Contract §1 item 6).")
    return _PACKAGE_FIELD[system_id]


_DEFAULT_PACKAGE = None       


def set_default_category_package(system_id):
    ""











    global _DEFAULT_PACKAGE
    if system_id is not None and system_id not in _PACKAGE_OWNED:
        raise RegistryWiringError(
            f"FRAME wiring: {system_id!r} claims unlabelled profiles but has not registered its category ids. Fix: "
            f"call register_package_categories({system_id!r}, ...) before registering the roof system (a package's "
            f"geometry module imports its own categories module for exactly this reason).")
    _DEFAULT_PACKAGE = system_id


def default_category_package():
    ""
    return _DEFAULT_PACKAGE


def sole_category_package(context="a call with no line in hand"):
    ""















    pk = registered_packages()
    if not pk:
        raise RegistryWiringError(
            f"FRAME wiring: {context} — no roof-system package has registered its category ids, so there is no "
            f"answer. This is missing wiring, not a data problem. Fix: import the installed package's category module "
            f"(the bridge's shared boot helper does this for every page).")
    if _DEFAULT_PACKAGE is not None:
        return _DEFAULT_PACKAGE
    if len(pk) > 1:
        raise RegistryWiringError(
            f"FRAME bridge 4: {context} — {len(pk)} roof-system packages are registered ({list(pk)}), NONE claims "
            f"unlabelled profiles, and this site has no line to say which one it means, so core will not pick. Fix: "
            f"give the site a line (ScopeLine.material_profile_id) or a system id, or have the predominant package "
            f"declare claims_unlabelled_profiles at registration. (v106.4)")
    return pk[0]


def line_system(line, context="a line with no material"):
    ""


    mat = line.get("material_profile_id") if isinstance(line, Mapping) else getattr(line, "material_profile_id", None)
    return mat if mat not in (None, "") else sole_category_package(context)


def field_category_ids():
    ""




    _guard()
    undeclared = sorted(sysid for sysid in _PACKAGE_OWNED if sysid not in _PACKAGE_FIELD)
    if undeclared:
        raise RegistryWiringError(
            f"FRAME wiring: field_category_ids() — package(s) {undeclared} registered their category ids but declared "
            f"no field category, so the set of field coverings would be incomplete. Fix: pass field_category=<its "
            f"field id> to register_package_categories in that package's category module (Package Contract §1 item 6).")
    return frozenset(_PACKAGE_FIELD.values())


def system_for_field_category(category_id):
    ""



    _guard()
    return next((sysid for sysid, fid in _PACKAGE_FIELD.items() if fid == category_id), None)




















MATERIAL_MERGED_CATEGORIES = frozenset({
    "APPURT_IWS", "BOX_VENT", "CHIMNEY_CHASE_COVER",
    "CHIMNEY_FLASH", "DEBRIS_DISPOSAL", "DRIP_EDGE", "ENDWALL_FLASH",
    "EQUIPMENT", "FIELD_FELT", "FLUE_CAP", "GABLE_CORNICE", "GENERAL_LABOR",
    "HIGH_SLOPE_CHARGE", "IWS", "PIPE_JACK_FLASH",
    "POWER_VENT", "RIDGE_VENT", "ROOFER_LABOR",
    "SKYLIGHT_FLASH", "STEEP_CHARGE", "STEP_FLASH",
    "TRANSITION_FLASH", "TURBINE_VENT", "UNMAPPED",
    "VALLEY_METAL", "VENT_CAP",
    
    
    
    
    "RAIN_CAP", "RAIN_CAP_COLLAR",
    
    
    "CHIMNEY_SHROUD",
})
MATERIAL_SPLIT_CATEGORIES = frozenset({"RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP", "STARTER", "FIELD_TEAROFF",
                                       "FIELD_COVERING"})


def material_splits(category_id):
    ""
    return category_id not in MATERIAL_MERGED_CATEGORIES
































POWER_VENT_CATEGORY = "POWER_VENT"
POWER_VENT_COVER = "COVER"          
POWER_VENT_FAN = "FAN"              
POWER_VENT_OPERATIONS = (POWER_VENT_COVER, POWER_VENT_FAN)


_POWER_VENT_OPERATION_ALIASES = {
    "COVER": POWER_VENT_COVER, "COVER_ONLY": POWER_VENT_COVER, "COVER ONLY": POWER_VENT_COVER,
    "FAN": POWER_VENT_FAN, "UNIT": POWER_VENT_FAN, "FAN_UNIT": POWER_VENT_FAN,
    "FAN / FULL UNIT": POWER_VENT_FAN, "FULL_UNIT": POWER_VENT_FAN, "FULL UNIT": POWER_VENT_FAN,
}


def is_power_vent(row: Optional[Mapping[str, object]]) -> bool:
    ""
    if not isinstance(row, Mapping):
        return False
    return str(row.get("kind_label") or row.get("type") or "").strip().upper() == POWER_VENT_CATEGORY


def power_vent_operation(row: Optional[Mapping[str, object]]) -> Optional[str]:
    ""



    if not is_power_vent(row):
        return None
    raw = str(row.get("operation") or row.get("power_vent_operation") or "").strip().upper()
    return _POWER_VENT_OPERATION_ALIASES.get(raw)














SKYLIGHT_CATEGORY = "SKYLIGHT"
SKYLIGHT_RESET = "RESET"            
SKYLIGHT_REPLACE = "REPLACE"        
SKYLIGHT_OPERATIONS = (SKYLIGHT_RESET, SKYLIGHT_REPLACE)

_SKYLIGHT_OPERATION_ALIASES = {
    "RESET": SKYLIGHT_RESET, "D&R": SKYLIGHT_RESET, "DR": SKYLIGHT_RESET,
    "DETACH_AND_RESET": SKYLIGHT_RESET, "DETACH & RESET": SKYLIGHT_RESET,
    "DETACH AND RESET": SKYLIGHT_RESET, "DETACHED & RESET": SKYLIGHT_RESET,
    "REPLACE": SKYLIGHT_REPLACE, "REPLACEMENT": SKYLIGHT_REPLACE, "NEW": SKYLIGHT_REPLACE,
}


def is_skylight(row):
    ""
    if not isinstance(row, Mapping):
        return False
    return str(row.get("kind_label") or row.get("type") or "").strip().upper() == SKYLIGHT_CATEGORY


def skylight_operation(row):
    ""





    if not is_skylight(row):
        return None
    raw = str(row.get("operation") or row.get("skylight_operation") or "").strip().upper()
    return _SKYLIGHT_OPERATION_ALIASES.get(raw)


def appurtenance_carves(row: Optional[Mapping[str, object]]) -> bool:
    ""










    if not is_power_vent(row):
        return True
    return power_vent_operation(row) != POWER_VENT_COVER


def user_category_or_unmapped(other_category):
    ""

















    cat = str(other_category).strip() if other_category else ""
    return cat if cat in REGISTRY else "UNMAPPED"
