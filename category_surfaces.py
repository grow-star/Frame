
""


























from __future__ import annotations

import shared_category_registry as _R
from category_display_names import category_display_name as _label





RECEIVE_ONLY_IDS = frozenset({"DEBRIS_DISPOSAL", "EQUIPMENT", "FLUE_CAP", "ROOFER_LABOR"})


def category_surfaces() -> dict:
    ""
    comp = sorted(_R.REGISTRY)                         
    if len(comp) != len(set(comp)):
        raise ValueError(f"FRAME ARC-06a: the composite registry repeats ids: {comp}")
    labels = {i: str(_label(i)) for i in comp}
    blank = sorted(i for i, v in labels.items() if not v.strip())
    if blank:
        raise ValueError(f"FRAME ARC-06a: categories without a display label: {blank}")
    page2 = [i for i in comp if i not in RECEIVE_ONLY_IDS]
    return {
        "packages": sorted(_R.registered_packages()),
        "composite_hash": _R.composite_registry_hash(),
        "page3_picker": comp,
        "page3_labels": labels,
        "page2_ids": page2,
        "page2_labels": {i: labels[i] for i in page2},
        "receive_only": sorted(RECEIVE_ONLY_IDS & set(comp)),
    }
