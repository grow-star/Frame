
""
















from package_content import LOCAL_REPAIR, SECTION_REPLACEMENT, CarrierPattern, register_package_content
from repair_logic_library import CONDITION, DEFINITIONAL, DISPEL, STANDOFF   
from wood_shake_categories import FIELD_CATEGORY_ID, SYSTEM_ID


DISPLAY_LABELS = {FIELD_CATEGORY_ID: "Wood shake field"}


CARRIER_PATTERNS = (
    
    
    CarrierPattern(r"wood\s*shake|shakes?\b|cedar\s*shake", FIELD_CATEGORY_ID, True, "high", True),
)


REPAIR_ENTRIES = (
    {
        "id": "S-1",
        "trigger": {
            "category_id": FIELD_CATEGORY_ID,
            "required_operation": "R_AND_R",
            "carrier_operation": "DETACH_RESET",
        },
        "explanation": (
            "A detach-and-reset operation assumes the existing wood shakes can be removed "
            "and reinstalled while remaining a serviceable weather-shedding roof covering. "
            "Whether that assumption is valid depends on the physical condition of the "
            "existing roof. Where the existing shakes cannot be removed and returned to "
            "service without compromising their ability to perform as the roof covering, "
            "detach-and-reset is not an equivalent repair operation to remove-and-replace."
        ),
        "arg_class": CONDITION,
        "authority_primary": (
            "Physical condition and serviceability of the existing cedar roof covering"
        ),
        "authority_supporting": (
            "CSSB repair-versus-replacement methodology recognizes repair decisions depend "
            "on roof condition and method rather than a single universal rule "
            "(CSSB Adjusters Guide to Hail)."
        ),
        "outcome": STANDOFF,
        "evidence_required": True,
        "evidence_basis": [
            "brittleness/splitting", "weathering", "enlarged nail holes",
            "damage on withdrawal", "loss of weather resistance",
            "repair difficulty on a poor-condition roof",
        ],
        "suppressed": ["careful-storage-labor argument"],
    },
    {
        "id": "S-2",
        "trigger": {
            "category_id": FIELD_CATEGORY_ID,
            "required_operation": "R_AND_R",
            "carrier_operation": "INSTALL_ONLY",
        },
        "explanation": (
            "A remove-and-replace operation consists of removing and disposing of the "
            "existing roofing material, furnishing new roofing material, and installing that "
            "new material. An install-only operation addresses only the installation of "
            "roofing material; it does not include removal and disposal of the existing roof "
            "covering or furnishing the replacement material. The operations describe "
            "different scopes of work and are therefore not equivalent repair operations."
        ),
        "arg_class": DEFINITIONAL,
        "authority_primary": "Definitional / scope composition",
        "authority_supporting": None,
        "outcome": DISPEL,
        "evidence_required": False,
        "evidence_basis": [],
        "suppressed": [],
    },
    {
        "id": "S-3",
        "trigger": {
            "category_id": FIELD_CATEGORY_ID,
            "required_operation": "R_AND_R",
            "carrier_operation": "REPLACE",
        },
        "explanation": (
            "A remove-and-replace operation includes removal and disposal of the existing "
            "roofing material, furnishing replacement material, and installation of that "
            "replacement material. A replace operation includes furnishing and installing "
            "replacement material but does not, by itself, describe removal and disposal of "
            "the existing roof covering. The operations describe different scopes of work "
            "and are therefore not equivalent repair operations."
        ),
        "arg_class": DEFINITIONAL,
        "authority_primary": "Definitional / scope composition",
        "authority_supporting": None,
        "outcome": DISPEL,
        "evidence_required": False,
        "evidence_basis": [],
        "suppressed": [],
    },
)


METHOD_EXPLANATION = (
    "Wood shake repairs differ from laminate shingle repairs. Wood shakes are individual shake "
    "components installed in overlapping courses, and the felt interlayment is integrated between "
    "the shake courses rather than sitting as one continuous layer beneath the roof covering. "
    "Because the components interlock course over course, a localized repair requires opening and "
    "rebuilding the affected assembly piece-by-piece; the repair affects the surrounding assembly, "
    "not just the single damaged component."
)


SEC3_TITLE = "Wood shake repair analysis"






CSSB_INTERLAYMENT_QUOTE = ('The CSSB recommends using an 18" wide strip of No.30 ASTM D226 Type II '
                           'or ASTM D4869 Type IV roofing felt laid over the top portion of the '
                           'shakes and extending on to the sheathing. Check with your local '
                           'Building Official for exact specifications in your area.')


def felt_interlayment_callout(felt_sq, affected_sq):
    ""



    
    
    from module2_scope_expansion import CSSB_INTERLAYMENT_STRIP_IN
    ratio = felt_sq / affected_sq
    exposure = CSSB_INTERLAYMENT_STRIP_IN / ratio
    affected_sf = affected_sq * 100.0
    felt_sf = felt_sq * 100.0
    return {
        "heading": "Felt interlayment &mdash; why it exceeds the affected area.",
        "body": (f"One {CSSB_INTERLAYMENT_STRIP_IN:.0f}&Prime; CSSB felt strip is laid over the top of "
                 f"every shake course, and courses repeat every {exposure:.1f}&Prime; of measured "
                 f"exposure, so the interlayment overlaps itself up the slope: "
                 f"{CSSB_INTERLAYMENT_STRIP_IN:.0f}&Prime; &divide; {exposure:.1f}&Prime; = "
                 f"{ratio:.2f} SF of felt per SF of roof. Therefore {affected_sf:,.1f} SF affected "
                 f"&times; {ratio:.2f} = {felt_sf:,.1f} SF = {felt_sq:,.2f} SQ &mdash; the felt quantity "
                 "is larger than the affected area for this reason, not by error."),
        "source": "CSSB",
        "quote": CSSB_INTERLAYMENT_QUOTE,
    }




def shake_count_callout(measurements, total_ea):
    ""

    sm = measurements if isinstance(measurements, dict) else {}
    try:
        width = float(sm.get("width_in"))
        exposure = float(sm.get("exposure_in"))
    except (TypeError, ValueError):
        return ""                       
    if width <= 0 or exposure <= 0:
        return ""
    sq_in = width * exposure
    coverage_sf = sq_in / 144.0
    per_sq = 14400.0 / sq_in
    
    
    
    
    
    _src = str(sm.get("measurement_source") or "").strip()
    if _src.upper() == "USER_MEASURED" or _src.lower() == "field-measured":
        basis = "the field-measured "
    elif _src.upper() == "USER_SELECTED_PRESET" or _src.lower().startswith("default"):
        basis = "the assumed (not field-measured) "
    else:
        basis = "the job&rsquo;s "
    return ("<div class='callout'>"
            "<p><strong>Estimated shake count &mdash; how it is reached.</strong> "
            f"Each shake covers its exposed face: {basis}width &times; exposure = {width:g}&Prime; &times; "
            f"{exposure:g}&Prime; = {sq_in:g} sq in = {coverage_sf:.4f} SF of roof; at 14,400 sq in per "
            f"square that is 14,400 &divide; ({width:g} &times; {exposure:g}) = {per_sq:.1f} shakes per "
            "square. Overlapping repair zones are merged first so no area is counted twice; each emitted "
            "repair line is then its affected SF &divide; 100 &times; shakes per square &times; the repair "
            "factor, worked from the unrounded measurements rather than the approximations displayed here. "
            "After applying the repair factor, FRAME rounds each repair line to the nearest 0.001 shake, with "
            "halfway values rounded up. It then rounds up to whole shakes. Positive repair work counts as at "
            "least one shake. That rounding to whole shakes is why localized repair is more labour-intensive "
            f"per square than a full replacement, and the per-line counts sum to {total_ea:,} EA.</p></div>")


def dual_note(area_sq, pieces):
    return (f"Wood shake field is expressed as affected area {area_sq} SQ. Shakes counted individually in this required scope: "
            f"{pieces} EA. Both figures are from this required scope.")


WORK = {
    "name": "wood shake",
    "rules": {(FIELD_CATEGORY_ID, "EA"): LOCAL_REPAIR, (FIELD_CATEGORY_ID, "SQ"): SECTION_REPLACEMENT},
    "references": {"CSSB": (LOCAL_REPAIR, SECTION_REPLACEMENT), "IRC R905.8": (LOCAL_REPAIR, SECTION_REPLACEMENT)},
    "acknowledgments": {"wood_shake_repair": "a line for the wood shake roof covering"},     
    "interlayment_category": "FIELD_FELT",
    "dual_note": dual_note,
    "legacy_titles": ("Wood Shake Repair",),              
    "operations": {
        LOCAL_REPAIR: {
            "title": "Wood Shake Repair",
            "phrase": "local wood shake repair",
            "section_title": SEC3_TITLE,
            "reason": ("Because of how wood shake roof systems are constructed, the wood shake repair affects the surrounding shake assembly, not "
                       "only the initially identified component."),
            "installation": ("Due to the installation method of wood shakes, completing the wood shake repair requires removal and integration of "
                             "the surrounding assembly, including affected shake courses, felt interlayment, flashings, valley assemblies, "
                             "ridge/hip components, or related roof accessories depending on the repair location."),
            "labor": ("The individual shake quantity is not simply a material count; it represents the individual repair operations necessary "
                      "within the affected area and illustrates why localized wood shake repairs are more labor intensive than square-based "
                      "replacement."),
            "versus": ("Full roof replacement allows continuous removal and installation across a roof area. Localized wood shake repair requires "
                       "opening the affected assembly and replacing individual components within that repair area. The individual shake quantity "
                       "reflects the labor-intensive repair process."),
            "quantity_label": "Estimated shake quantity",
            "quantity_note": ("The affected repair area represents the roof area impacted by the repair process. Because wood shake repairs "
                              "require individual shake removal, replacement, and integration, the affected area is converted into an estimated "
                              "shake quantity to represent the repair scope."),
            "count_callout": shake_count_callout,
            "callout_label": "Slope repair",
        },
        SECTION_REPLACEMENT: {
            "title": "Wood Shake Slope Replacement",
            "phrase": "full replacement of one or more wood shake slopes",
            "section_title": "Wood shake slope replacement",
            "callout_label": "Slope replacement",
            "replacement_note": (
                "The listed wood shake slope(s) are scoped for full replacement. The replacement quantity is the <strong>net facet area</strong> "
                "(penetrations removed) billed in <strong>squares (SQ)</strong> &mdash; a full slope is conventional square-based work, so "
                "billing it &ldquo;each&rdquo; would claim a per-shake repair labor premium the work does not involve. <strong>No waste "
                "factor</strong> and <strong>no repair or contingency multiplier</strong> have been applied to the replacement area."),
        },
    },
}

register_package_content(
    SYSTEM_ID,
    display_labels=DISPLAY_LABELS,
    carrier_patterns=CARRIER_PATTERNS,
    repair_entries=REPAIR_ENTRIES,
    texts={"sec3_title": SEC3_TITLE, "method_explanation": METHOD_EXPLANATION,
           "felt_interlayment_callout": felt_interlayment_callout},
    work=WORK,
)
