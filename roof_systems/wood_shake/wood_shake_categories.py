
""











from shared_category_registry import register_package_categories

SYSTEM_ID = "wood_shake"



FIELD_CATEGORY_ID = "SHAKE_FIELD_RR"

OWNS = (FIELD_CATEGORY_ID,)
USES = ("DRIP_EDGE", "FIELD_COVERING", "FIELD_FELT", "FIELD_TEAROFF", "HIP_CAPS", "RIDGE_CAPS",
        "RIDGE_HIP_CAP", "STARTER", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE")



WOOD_SHAKE_CATEGORY_HASH = "5ad1863d6977ec41e408c4377ca4c0c4fa10e60d6fb9b0f08b66be317953a605"

register_package_categories(SYSTEM_ID, owns=OWNS, uses=USES, expected_hash=WOOD_SHAKE_CATEGORY_HASH,
                            field_category=FIELD_CATEGORY_ID)



import wood_shake_content  
