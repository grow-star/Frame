
""






















from roof_systems import register

import modbit_categories   

SYSTEM_ID = "modbit"








APPLICATION_METHODS = ("TORCH", "COLD_ADHESIVE", "HOT_MOPPED", "SELF_ADHERING")

DEFAULT_MODBIT_MEASUREMENTS = {
    "system_id": SYSTEM_ID,
    "application": None,            
    "measurement_source": "default — not field-measured",
}


def resolve_modbit_profile(measurements=None):
    ""




    given = dict(measurements or {})
    sid = given.get("system_id")
    if sid not in (None, "", SYSTEM_ID):
        raise ValueError(f"modbit cannot resolve a profile labelled system_id={sid!r}")
    out = dict(DEFAULT_MODBIT_MEASUREMENTS)
    out.update({k: v for k, v in given.items() if v not in (None, "")})
    app = out.get("application")
    if app not in (None, "") and str(app).upper() not in APPLICATION_METHODS:
        raise ValueError(f"modbit application {app!r} is not one of {list(APPLICATION_METHODS)}")
    if app not in (None, ""):
        out["application"] = str(app).upper()
    out["system_id"] = SYSTEM_ID
    return out


def valley_disturbance(event, facet, grid, profile):
    ""
















    raise NotImplementedError(
        "FRAME: roof system 'modbit' has no VALLEY repair geometry. A membrane is monolithic — it has no "
        "courses to step and no up-slope shadow — and what a membrane valley repair disturbs has not been "
        "ruled on (patches are out of scope; a MODBIT facet is scoped as a full replacement). Fix: scope "
        "this facet as a replacement, or rule on membrane valley repair and give this package a strategy. "
        "(v106.4)")


def _combined_repair_patch(*args, **kwargs):
    ""

    from modbit_scope_expansion import combined_repair_patch
    return combined_repair_patch(*args, **kwargs)


def _field_repair_layers(*args, **kwargs):
    ""
    from modbit_scope_expansion import field_repair_layers
    return field_repair_layers(*args, **kwargs)


def _field_repair_scope(*args, **kwargs):
    ""
    from modbit_scope_expansion import field_repair_scope
    return field_repair_scope(*args, **kwargs)


def _wall_assembly_scope(*args, **kwargs):
    ""
    from modbit_scope_expansion import wall_assembly_scope
    return wall_assembly_scope(*args, **kwargs)


def _layer_stack_scope(*args, **kwargs):
    ""
    from modbit_scope_expansion import layer_stack_scope
    return layer_stack_scope(*args, **kwargs)


def _layer_surface_options(*args, **kwargs):
    ""
    from modbit_scope_expansion import layer_surface_options
    return layer_surface_options(*args, **kwargs)


def _edge_assembly_options(*args, **kwargs):
    ""
    from modbit_scope_expansion import edge_assembly_options
    return edge_assembly_options(*args, **kwargs)


def _layer_entry_words(*args, **kwargs):
    ""
    from modbit_scope_expansion import layer_entry_words
    return layer_entry_words(*args, **kwargs)


def _localized_transition_repair_scope(*args, **kwargs):
    ""

    from modbit_scope_expansion import localized_transition_repair_scope
    return localized_transition_repair_scope(*args, **kwargs)


def _low_slope_component_scope(*args, **kwargs):
    ""

    from modbit_scope_expansion import low_slope_component_scope
    return low_slope_component_scope(*args, **kwargs)


def _valley_assembly_spec(*args, **kwargs):
    ""
    from modbit_scope_expansion import valley_assembly_spec
    return valley_assembly_spec(*args, **kwargs)


def _expand_scope(iface, *args, **kwargs):
    ""


    from modbit_scope_expansion import expand_scope
    return expand_scope(iface, *args, **kwargs)







































APPURTENANCE_CLEARANCE_IN = 6.0





APPURTENANCE_BASE_CLEARANCE_IN = 6.0




PROFILE_SETTINGS = {"application": {"nullable": True, "choices": APPLICATION_METHODS}}








PITCH_BREAK_REINFORCEMENT_IN = 18.0

register(SYSTEM_ID,
         resolve_profile=resolve_modbit_profile,
         disturbance={"VALLEY": valley_disturbance},
         expand_scope=_expand_scope,
         tie_in_courses=3,
         appurtenance_clearance_in=APPURTENANCE_CLEARANCE_IN,
         appurtenance_base_clearance_in=APPURTENANCE_BASE_CLEARANCE_IN,
         profile_settings=PROFILE_SETTINGS,
         pitch_break_reinforcement_in=PITCH_BREAK_REINFORCEMENT_IN,   
         
         
         
         
         refused_events=("VALLEY",),
         
         
         operations={"combined_repair_patch": _combined_repair_patch,
                     "field_repair_layers": _field_repair_layers,      
                     "field_repair_scope": _field_repair_scope,        
                     "wall_assembly_scope": _wall_assembly_scope,      
                     "valley_assembly_spec": _valley_assembly_spec,    
                     "layer_stack_scope": _layer_stack_scope,          
                     "layer_surface_options": _layer_surface_options,  
                     "edge_assembly_options": _edge_assembly_options,  
                     "layer_entry_words": _layer_entry_words,          
                     
                     "localized_transition_repair_scope": _localized_transition_repair_scope,
                     
                     "low_slope_component_scope": _low_slope_component_scope})
