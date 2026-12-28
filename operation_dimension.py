
""




















from __future__ import annotations

from shared_category_registry import field_category_ids   




R_AND_R = "R_AND_R"
REPLACE = "REPLACE"
REMOVE = "REMOVE"
TEAR_OFF = "TEAR_OFF"
INSTALL_ONLY = "INSTALL_ONLY"
DETACH_RESET = "DETACH_RESET"
MATERIAL_ONLY = "MATERIAL_ONLY"
UNKNOWN_OP = "UNKNOWN_OP"           

CANONICAL_OPS = frozenset({
    R_AND_R, REPLACE, REMOVE, TEAR_OFF, INSTALL_ONLY, DETACH_RESET, MATERIAL_ONLY,
})


OP_LABEL = {
    R_AND_R: "Remove & Replace",
    REPLACE: "Replace",
    REMOVE: "Remove",
    TEAR_OFF: "Tear-off",
    INSTALL_ONLY: "Install only",
    DETACH_RESET: "Detach & Reset",
    MATERIAL_ONLY: "Material only",
    UNKNOWN_OP: "Unspecified",
}





COST_COMPONENTS = {
    R_AND_R:       frozenset({"remove_existing", "dispose", "material_new", "install_labor"}),
    REPLACE:       frozenset({"material_new", "install_labor", "dispose"}),
    REMOVE:        frozenset({"remove_existing", "dispose"}),
    TEAR_OFF:      frozenset({"remove_existing", "dispose"}),
    INSTALL_ONLY:  frozenset({"install_labor"}),
    DETACH_RESET:  frozenset({"remove_existing", "careful_handling_store", "install_labor"}),
    MATERIAL_ONLY: frozenset({"material_new"}),
}


OP_FLAGS = {
    R_AND_R:       (),
    REPLACE:       ("material_new",),
    REMOVE:        ("salvage_intent",),
    TEAR_OFF:      ("destructive_removal",),
    INSTALL_ONLY:  ("material_assumed_present", "no_careful_handling"),
    DETACH_RESET:  ("reuse_material", "salvage_intent"),
    MATERIAL_ONLY: ("material_only",),
}






_COMPONENT_EMIT_ORDER = (
    "material_new", "dispose", "remove_existing", "careful_handling_store", "install_labor",
)

COMPONENT_LABEL = {
    "remove_existing": "removal of existing material",
    "careful_handling_store": "careful handling and storage",
    "dispose": "disposal",
    "material_new": "new material",
    "install_labor": "installation labor",
}







_XACT_CODE = {
    "R&R": R_AND_R,
    "+": REPLACE,
    "-": REMOVE, "\u2212": REMOVE,        
    "I": INSTALL_ONLY,
    "R": DETACH_RESET,
    "M": MATERIAL_ONLY,
}


_SYMBILITY_WORD = {
    "replace (w/ removal)": R_AND_R,
    "replace w/ removal": R_AND_R,
    "remove & replace": R_AND_R,
    "remove and replace": R_AND_R,
    "r&r": R_AND_R,
    "replace": REPLACE,
    "remove": REMOVE,
    "tear off": TEAR_OFF,
    "tear-off": TEAR_OFF,
    "tearoff": TEAR_OFF,
    "install only": INSTALL_ONLY,
    "install": INSTALL_ONLY,
    "detach & reset": DETACH_RESET,
    "detach and reset": DETACH_RESET,
    "detach/reset": DETACH_RESET,
    "material only": MATERIAL_ONLY,
    "material": MATERIAL_ONLY,
}


def normalize_operation(op_label):
    ""

    if op_label is None:
        return UNKNOWN_OP
    raw = str(op_label).strip()
    if not raw:
        return UNKNOWN_OP
    if raw in CANONICAL_OPS:                       
        return raw
    if raw in _XACT_CODE:                          
        return _XACT_CODE[raw]
    key = raw.lower()
    if key in _SYMBILITY_WORD:
        return _SYMBILITY_WORD[key]
    
    if key in ("r&r", "rr"):
        return R_AND_R
    return UNKNOWN_OP









_SIDE_ALIASES = {
    "remove": "REMOVE",
    "install": "INSTALL",
    "replace": "REPLACE",
    "rr": "RR",
    "r&r": "RR",
    "material": "MATERIAL",
    "mat": "MATERIAL",
    "labor": "LABOR",
    "dispose": "DISPOSE",
    "disposal": "DISPOSE",
}


def _side(name):
    if name is None:
        return None
    return _SIDE_ALIASES.get(str(name).strip().lower(), str(name).strip().upper())


def _qty_match(a, b, rel=0.02, floor=0.01):
    try:
        a = float(a); b = float(b)
    except (TypeError, ValueError):
        return False
    if a == b:
        return True
    diff = abs(a - b)
    base = max(abs(a), abs(b), 1e-9)
    return diff <= floor or (diff / base) <= rel


def _side_total(quantities):
    ""
    try:
        return round(sum(float(q) for q in quantities), 4)
    except (TypeError, ValueError):
        return None


def infer_effective_operation(op_label, source_lines):
    ""





    sides = {}
    for s in (source_lines or []):
        side = _side(s.get("side") if isinstance(s, dict) else s)
        if side is None:
            continue
        sides.setdefault(side, []).append(s.get("qty") if isinstance(s, dict) else None)

    has_remove = "REMOVE" in sides
    has_install = ("INSTALL" in sides) or ("REPLACE" in sides)
    has_material = "MATERIAL" in sides
    has_rr = "RR" in sides

    if has_remove and has_install and not has_material:
        rq = _side_total(sides["REMOVE"])                        
        iq = _side_total(sides.get("INSTALL", []) + sides.get("REPLACE", []))
        if rq is None or iq is None or _qty_match(rq, iq):
            return UNKNOWN_OP, "pairing_not_established"         
        return UNKNOWN_OP, "pairing_qty_mismatch_held"           
    if has_remove and has_install and has_material:
        return R_AND_R, "pairing_r_and_r"                        
    
    
    
    stated = normalize_operation(op_label)
    if stated not in (UNKNOWN_OP, R_AND_R):
        return stated, "label"
    if has_rr:
        return stated, "combined_rr"                             
    if has_material and not (has_remove or has_install):
        return MATERIAL_ONLY, "material_only_line"
    if has_remove and not (has_install or has_material):
        return REMOVE, "remove_only_line"
    if has_install and not (has_remove or has_material):
        return INSTALL_ONLY, "install_only_line"
    
    return normalize_operation(op_label), "label"


def carrier_operation_for_category(carrier_summary, category_id):
    ""



    if not isinstance(carrier_summary, dict):
        return None
    
    
    approved = carrier_summary.get("approved")
    if isinstance(approved, dict):
        entry = approved.get(category_id)
        if entry is None:
            return None                                          
        if isinstance(entry, dict) and "carrier_operation" in entry:
            return entry["carrier_operation"]
    lines = carrier_summary.get("approved_lines")
    if not lines:
        return None
    matched = [l for l in lines if isinstance(l, dict) and l.get("category_id") == category_id]
    if not matched:
        return None
    
    ops = [infer_effective_operation(l.get("op"), l.get("source_lines"))[0] for l in matched]
    distinct = set(ops)
    if len(distinct) == 1:
        return ops[0]
    if distinct == {REMOVE, R_AND_R}:
        return R_AND_R                                           
    if REMOVE in distinct and distinct <= {REMOVE, INSTALL_ONLY, REPLACE, MATERIAL_ONLY}:
        side_of = {REMOVE: "REMOVE", INSTALL_ONLY: "INSTALL", REPLACE: "REPLACE", MATERIAL_ONLY: "MATERIAL"}
        return infer_effective_operation(None, [{"side": side_of[o], "qty": l.get("qty")}
                                                for o, l in zip(ops, matched)])[0]
    return UNKNOWN_OP                                            





_FLASHING_DEFAULT_RR = frozenset({
    "CHIMNEY_FLASH", "ENDWALL_FLASH", "STEP_FLASH", "TRANSITION_FLASH",
    "SKYLIGHT_FLASH", "VALLEY_METAL",
})


def default_required_operation(category_id):
    ""



    
    
    if category_id in field_category_ids():
        return R_AND_R
    if category_id in _FLASHING_DEFAULT_RR:
        return R_AND_R
    return None


def required_operation_for_category(category_id, required_operations):
    ""
    if required_operations and category_id in required_operations:
        return required_operations[category_id]
    return default_required_operation(category_id)





def _known(op):
    return op is not None and op != UNKNOWN_OP and op in CANONICAL_OPS


def operations_comparable(required_op, carrier_op):
    ""
    return _known(required_op) and _known(carrier_op)


def operation_match(required_op, carrier_op):
    ""


    if not operations_comparable(required_op, carrier_op):
        return True
    return required_op == carrier_op


def operation_delta(required_op, carrier_op):
    ""




    if not operations_comparable(required_op, carrier_op):
        return []
    missing = COST_COMPONENTS[required_op] - COST_COMPONENTS[carrier_op]
    if carrier_op == DETACH_RESET:
        missing = missing - {"dispose"}
    return [c for c in _COMPONENT_EMIT_ORDER if c in missing]


def delta_phrase(delta):
    ""
    labels = [COMPONENT_LABEL.get(c, c) for c in delta]
    if not labels:
        return ""
    if len(labels) == 1:
        return labels[0]
    return ", ".join(labels[:-1]) + " and " + labels[-1]





OPERATION_DIFFERENCE = "OPERATION_DIFFERENCE"


def apply_operation_overlay(line, required_op, carrier_op):
    ""



    
    
    match = operation_match(required_op, carrier_op) if operations_comparable(required_op, carrier_op) else None
    line["required_operation"] = required_op
    line["carrier_operation"] = carrier_op
    line["operation_match"] = match
    line["operation_delta"] = operation_delta(required_op, carrier_op)

    if line.get("state") == "MATCHED" and operations_comparable(required_op, carrier_op) and not match:
        line["state"] = OPERATION_DIFFERENCE
        
        line["required_scope_difference"] = None
    return line
