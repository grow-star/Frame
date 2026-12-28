
""

















from dataclasses import dataclass, field
from typing import Mapping, Optional





METAL_EXPOSED   = "EXPOSED"     
METAL_CONCEALED = "CONCEALED"   
METAL_NONE      = "NONE"        
METAL_MEMBRANE  = "MEMBRANE"    
METAL_UNKNOWN   = "UNKNOWN"     
TRANSITION_METAL_VALUES = (METAL_EXPOSED, METAL_CONCEALED, METAL_NONE, METAL_MEMBRANE, METAL_UNKNOWN)


















CAP_THRESHOLD = 0.95


















SYSTEM_BOUNDARY = "SYSTEM_BOUNDARY"


@dataclass
class Edge:
    edge_type: str          
    contact_LF: float
    edge_total_LF: float
    
    
    
    
    
    
    
    
    
    
    
    
    boundary_system_id: Optional[str] = None
    tie_in_extent_ft: float = 0.0
    
    
    
    
    
    
    
    
    
    
    edge_detail: Optional[Mapping[str, object]] = None

@dataclass
class Appurt:
    type: str               
    affected_SF: float = 0.0
    contacted: bool = True          
    group: Optional[str] = None     
    size_class: Optional[str] = None  
    
    
    other_label: Optional[str] = None     
    other_category: Optional[str] = None  
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    
    width_ft: Optional[float] = None
    height_ft: Optional[float] = None
    
    
    
    
    
    operation: Optional[str] = None
    
    
    
    
    host_replaced: bool = False
    
    
    
    
    shared_edge_ft: float = 0.0
    
    
    
    
    
    
    
    
    flashing_base_w_ft: Optional[float] = None
    flashing_base_h_ft: Optional[float] = None
    iws_zone_SF: Optional[float] = None
    
    
    
    iws_overlap_SF: Optional[float] = None

@dataclass
class Transition:
    contact_LF: float
    edge_total_LF: float
    
    
    
    selected: bool = False
    
    
    replaced: bool = False
    
    
    metal: Optional[str] = None
    
    
    
    
    reinforcement_width_in: Optional[float] = None
    
    
    
    
    
    
    
    
    
    
    splice_mode: Optional[str] = None
    splice_lead: bool = False
    splice_edge_ids: tuple = ()
    splice_retained_face_id: Optional[str] = None
    splice_replaced_face_id: Optional[str] = None
    splice_removal_base_SF: Optional[float] = None
    splice_removal_cap_SF: Optional[float] = None
    splice_new_base_SF: Optional[float] = None
    splice_new_cap_SF: Optional[float] = None
    splice_rake_metal: tuple = ()
    
    
    
    
    
    
    
    
    
    
    convex_mode: Optional[str] = None
    convex_edge_ids: tuple = ()
    convex_upper_face_id: Optional[str] = None
    convex_lower_face_id: Optional[str] = None
    convex_lower_base_SF: Optional[float] = None
    convex_upper_base_SF: Optional[float] = None
    convex_lower_cap_SF: Optional[float] = None
    convex_upper_cap_SF: Optional[float] = None
    
    
    
    
    
    
    
    
    
    
    
    
    
    mixed_mode: Optional[str] = None
    mixed_side: Optional[str] = None
    mixed_edge_ids: tuple = ()
    mixed_shake_face_id: Optional[str] = None
    mixed_membrane_face_id: Optional[str] = None
    mixed_starter_LF: Optional[float] = None
    mixed_metal_LF: Optional[float] = None
    mixed_metal_width_in: Optional[float] = None
    mixed_tie_in_SF: Optional[float] = None
    mixed_tie_in_in: Optional[float] = None
    mixed_strip_SF: Optional[float] = None
    mixed_strip_width_in: Optional[float] = None
    mixed_strip_split_SF: tuple = ()

@dataclass
class M1Interface:
    ""
    affected_SF: float = 0.0
    valley_LF_in_scope: float = 0.0
    edges: list = field(default_factory=list)            
    appurts: list = field(default_factory=list)          
    transitions: list = field(default_factory=list)      
    facet_pitch_tier: Optional[str] = None               
    high_slope_user_flag: bool = False                   
    is_replacement: bool = False                          
    
    
    
    
    material_profile: Optional[Mapping[str, object]] = None
    
    
    
    
    
    
    
    measured_profile: Optional[Mapping[str, object]] = None










FIELD_ROLE_OWN_AREA = "OWN_AREA"
FIELD_ROLE_MIXED_TIE_IN = "MIXED_TIE_IN"
FIELD_ROLE_ADDITIONAL = "ADDITIONAL"
FIELD_ROLES = (FIELD_ROLE_OWN_AREA, FIELD_ROLE_MIXED_TIE_IN, FIELD_ROLE_ADDITIONAL)


@dataclass(frozen=True)
class FieldMaterialReceipt:
    role: str                              
    kind: str                              
    qty: float                             
    unit: str
    system_id: str                         
    gross_SF: Optional[float] = None       
    channel_SF: Optional[float] = None     
    run_id: Optional[str] = None           
    anchor: Optional[str] = None           
    occurrence: int = 0                    


def field_receipt_id(r: "FieldMaterialReceipt") -> str:
    ""
    return f"{r.system_id}|{r.anchor}|{r.kind}|{r.occurrence}"






def field_edge_anchor(line_id, component) -> str:
    ""
    return f"EDGE:{line_id}:{component}"


def field_run_id(edge_ids) -> str:
    ""
    return "+".join(str(e) for e in edge_ids)


def field_run_anchor(run_id) -> str:
    ""
    return "RUN:" + str(run_id)



@dataclass
class ScopeLine:
    item: str
    category_id: str
    qty: float
    unit: str
    gate: str               
    citation: str
    xact_code: Optional[str] = None
    
    
    
    
    material_profile_id: Optional[str] = None
    
    field_receipt: Optional[FieldMaterialReceipt] = field(default=None, compare=False, repr=False)
    
    
    provenance: Optional[str] = field(default=None, compare=False, repr=False)

    def key(self):
        return (self.category_id, round(self.qty, 2), self.unit, self.gate)
