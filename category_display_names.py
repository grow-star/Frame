
""












from __future__ import annotations

from collections.abc import Mapping

from package_content import display_labels as _package_labels
from shared_category_registry import REGISTRY_28



_CORE_LABELS = {
    "VALLEY_METAL": "Valley metal",
    "PIPE_JACK_FLASH": "Pipe jack flashing",
    
    
    
    "POWER_VENT": "Power attic vent",
    "CHIMNEY_FLASH": "Chimney flashing",
    "CHIMNEY_CHASE_COVER": "Chimney chase cover",
    "SKYLIGHT_FLASH": "Skylight flashing",
    "STEP_FLASH": "Step flashing",
    "ENDWALL_FLASH": "Endwall flashing",
    "TRANSITION_FLASH": "Transition flashing",
    "DRIP_EDGE": "Drip edge",
    "STARTER": "Starter course",
    "RIDGE_CAPS": "Ridge caps",
    "HIP_CAPS": "Hip caps",
    "RIDGE_HIP_CAP": "Ridge and hip cap",
    "RIDGE_VENT": "Ridge vent",
    "BOX_VENT": "Box / turtle vent",
    "TURBINE_VENT": "Turbine vent",
    "VENT_CAP": "Vent cap",
    "IWS": "Ice & water shield",
    "APPURT_IWS": "Ice & water (appurtenance)",
    "FIELD_FELT": "Field felt / underlayment",
    "FIELD_TEAROFF": "Field tear-off",
    "FIELD_COVERING": "Field covering",
    "GABLE_CORNICE": "Gable cornice",
    "GENERAL_LABOR": "General labor",
    "STEEP_CHARGE": "Steep-slope charge",
    "HIGH_SLOPE_CHARGE": "High-slope charge",
    
    "DEBRIS_DISPOSAL": "Debris disposal / haul-off",
    "ROOFER_LABOR": "Roofer labor",
    "EQUIPMENT": "Equipment (ladders, staging, lifts)",
    "FLUE_CAP": "Flue cap",
    "UNMAPPED": "Unmapped item (held for review)",
}


_CORE_LABELS["RIDGE_HIP_CAP__combined"] = "Ridge and hip cap (combined)"


class _DisplayNames(Mapping):
    ""

    def _all(self):
        out = dict(_package_labels())
        
        
        
        from shared_category_registry import shared_labels_in_use
        out.update(shared_labels_in_use())
        out.update(_CORE_LABELS)
        return out

    def __getitem__(self, key):
        return self._all()[key]

    def __iter__(self):
        return iter(self._all())

    def __len__(self):
        return len(self._all())

    def __contains__(self, key):
        return key in self._all()

    def __repr__(self):
        return f"CATEGORY_DISPLAY_NAME({self._all()!r})"


CATEGORY_DISPLAY_NAME = _DisplayNames()


def category_display_name(category_id) -> str:
    ""




    if category_id is None:
        return "Unspecified item"
    key = str(category_id).strip()
    if not key:
        return "Unspecified item"
    if key in CATEGORY_DISPLAY_NAME:
        return CATEGORY_DISPLAY_NAME[key]
    return key.replace("_", " ").strip().capitalize() or key















