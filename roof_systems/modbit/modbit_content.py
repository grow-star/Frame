
""























from package_content import BY_EVIDENCE, LOCAL_REPAIR, SECTION_REPLACEMENT, CarrierPattern, register_package_content
from modbit_categories import ADDITIONAL_BASE_SHEET_CATEGORY_ID, FIELD_CATEGORY_ID, PATCH_CATEGORY_ID, SYSTEM_ID
from modbit_categories import REPAIR_BASE_SHEET_CATEGORY_ID, REPAIR_CAP_SHEET_CATEGORY_ID   
from modbit_categories import PARAPET_FLASHING_CATEGORY_ID                                  
from modbit_categories import EDGE_STRIPPING_PLY_CATEGORY_ID                                
from modbit_categories import (VALLEY_BASE_SHEET_CATEGORY_ID, VALLEY_CAP_SHEET_CATEGORY_ID,  
                               VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID)
from modbit_categories import CURB_FLASHING_CATEGORY_ID                                     


DISPLAY_LABELS = {FIELD_CATEGORY_ID: "Modified bitumen field",
                  
                  
                  
                  PATCH_CATEGORY_ID: "Modified bitumen roof patch",
                  
                  
                  
                  
                  ADDITIONAL_BASE_SHEET_CATEGORY_ID: "Additional modified-bitumen base sheet",
                  
                  
                  
                  REPAIR_BASE_SHEET_CATEGORY_ID: "Modified-bitumen field-repair base sheet",
                  REPAIR_CAP_SHEET_CATEGORY_ID: "Modified-bitumen field-repair cap sheet",
                  
                  
                  
                  
                  PARAPET_FLASHING_CATEGORY_ID: "Modified-bitumen parapet flashing",
                  
                  
                  EDGE_STRIPPING_PLY_CATEGORY_ID: "Modified-bitumen edge stripping ply (cap sheet)",
                  
                  VALLEY_BASE_SHEET_CATEGORY_ID: "Modified-bitumen valley base sheet",
                  VALLEY_CAP_SHEET_CATEGORY_ID: "Modified-bitumen valley cap sheet",
                  VALLEY_CHANNEL_FIELD_BASE_CATEGORY_ID: "Modified-bitumen field base sheet under the valley channel",
                  CURB_FLASHING_CATEGORY_ID: "Modified-bitumen curb flashing ply"}                












CARRIER_PATTERNS = (
    CarrierPattern(r"modified\s*bitumen|\bmod\.?\s*bit\b|\bmodbit\b", FIELD_CATEGORY_ID, True, "high", True),
)




WORK = {
    "name": "modified bitumen",
    "edge_work": {                                  
        "methods": {"METHOD_1": "metal between the roofing plies, with mastic along the edge",
                    "METHOD_2": "metal between the roofing plies, with mastic along the edge and a strip of cap sheet over the metal flange"},
        "operations": {"R_AND_R": "existing metal removed and replaced", "INSTALL_ONLY": "installed where no metal exists"}},
    "rules": {(REPAIR_BASE_SHEET_CATEGORY_ID, "SQ"): BY_EVIDENCE, (REPAIR_CAP_SHEET_CATEGORY_ID, "SQ"): BY_EVIDENCE},
    "operations": {
        LOCAL_REPAIR: {"title": "Modified Bitumen Membrane Repair", "phrase": "localized modified bitumen membrane repair",
                       "callout_label": "Localized membrane repair"},
        SECTION_REPLACEMENT: {
            "title": "Modified Bitumen Slope Replacement",
            "phrase": "full replacement of one or more modified bitumen slopes",
            "callout_label": "Slope replacement",
            "replacement_note": (
                "The listed modified bitumen slope(s) are scoped for full replacement. The replacement quantity is the <strong>net facet "
                "area</strong> (penetrations and any exposed valley channel removed) in <strong>squares (SQ)</strong>. <strong>No waste "
                "factor</strong> and <strong>no repair or contingency multiplier</strong> have been applied to the replacement area.")},
    },
}

register_package_content(
    SYSTEM_ID,
    display_labels=DISPLAY_LABELS,
    carrier_patterns=CARRIER_PATTERNS,
    work=WORK,
)
