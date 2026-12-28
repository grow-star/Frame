
""




from collections.abc import Mapping

from shared_category_registry import (field_category_id, line_system, material_splits,   
                                      RegistryWiringError)                            








FIELD_BASIS_AFFECTED_AREA_DUAL = "AFFECTED_AREA_DUAL"
FIELD_BASIS_PHYSICAL_LINES = "PHYSICAL_LINES"
_DUAL_SYSTEMS = frozenset({"wood_shake"})


def field_comparison_basis(system_id):
    ""
    return FIELD_BASIS_AFFECTED_AREA_DUAL if str(system_id) in _DUAL_SYSTEMS else FIELD_BASIS_PHYSICAL_LINES


def dual_field_ids():
    ""
    from shared_category_registry import field_category_ids, system_for_field_category
    out = set()
    for fid in field_category_ids():
        sid = system_for_field_category(fid)
        if sid is not None and field_comparison_basis(sid) == FIELD_BASIS_AFFECTED_AREA_DUAL:
            out.add(fid)
    return frozenset(out)


def key_and_normalize(m2_lines, affected_SF):
    ""







    
    
    
    _fsys = {}   
    def _is_field(l):
        if not material_splits(l.category_id):
            return False
        _sys = line_system(l, "module3_keying.key_and_normalize: a line with no material")
        if l.category_id == field_category_id(_sys):
            _fsys[l.category_id] = _sys
            return True
        return False
    _fids = set()   
    
    
    
    
    field_sq, field_units, field_lines = {}, {}, {}   
    totals, units, detail = {}, {}, {}
    
    
    
    
    labels = {}   
    shake_ea = {}   
    for l in m2_lines:
        _f = _is_field(l)
        if not _f:
            _lab = str(getattr(l, "item", l.category_id) or l.category_id)
            _ud = (getattr(l, "citation", None) == "user-defined")
            _lm = labels.setdefault(l.category_id, {})
            _e = _lm.setdefault(_lab.strip().casefold(),
                                {"label": _lab, "qty": 0.0, "unit": l.unit, "user_defined": False,
                                 "citation": getattr(l, "citation", None)})
            _e["qty"] = round(_e["qty"] + l.qty, 4)
            _e["user_defined"] = _e["user_defined"] or _ud
        if _f:
            
            
            
            
            
            if str(l.unit) == "EA":
                shake_ea[l.category_id] = round(shake_ea.get(l.category_id, 0.0) + l.qty, 4)
            if field_comparison_basis(_fsys[l.category_id]) == FIELD_BASIS_PHYSICAL_LINES:   
                field_units.setdefault(l.category_id, set()).add(str(l.unit))
                if str(l.unit) == "SQ":
                    field_sq[l.category_id] = round(field_sq.get(l.category_id, 0.0) + l.qty, 4)
                    _fl = {"item": str(getattr(l, "item", None) or l.category_id), "qty": round(float(l.qty), 4), "unit": "SQ",
                           "citation": getattr(l, "citation", None)}
                    _rc = tuple(getattr(l, "field_receipts", None) or ())   
                    if _rc:
                        from scope_contract import field_receipt_id
                        _fl["material"] = [{"role": r.role, "kind": r.kind, "receipt_id": field_receipt_id(r),
                                            "qty": round(float(r.qty), 4)} for r in _rc]
                    field_lines.setdefault(l.category_id, []).append(_fl)
            _fids.add(l.category_id)
            totals.setdefault(l.category_id, 0.0)
            detail.setdefault(l.category_id, []).append((l.item, l.qty, l.unit))
            continue
        totals[l.category_id] = round(totals.get(l.category_id, 0.0) + l.qty, 4)
        units.setdefault(l.category_id, l.unit)
        if units[l.category_id] != l.unit:
            raise ValueError(f"unit conflict within {l.category_id}")   
        detail.setdefault(l.category_id, []).append((l.item, l.qty, l.unit))

    
    
    _systems = sorted(set(_fsys.values()))
    if isinstance(affected_SF, Mapping):
        _missing = [s for s in _systems if s not in affected_SF]
        if _missing:
            raise RegistryWiringError(
                f"FRAME v104d: module3_keying.key_and_normalize — no affected area was given for roof system(s) "
                f"{_missing} (given: {sorted(affected_SF)}). Fix: pass every field-covering system's own affected SF.")
        _area = {s: float(affected_SF[s]) for s in _systems}
    elif len(_systems) > 1:
        raise RegistryWiringError(
            f"FRAME v104d: module3_keying.key_and_normalize — field covering from {len(_systems)} roof systems "
            f"({_systems}) was given ONE affected area ({affected_SF!r}); each system's dual would receive the whole "
            f"claim's area. Fix: pass {{system_id: that system's affected SF}}.")
    else:
        _area = {s: affected_SF for s in _systems}
    entries = {}
    for cid, tot in totals.items():
        if cid in _fids and field_comparison_basis(_fsys[cid]) == FIELD_BASIS_PHYSICAL_LINES:   
            if field_units.get(cid, set()) - {"SQ"}:
                raise RegistryWiringError(
                    f"FRAME MB01d-K9 r1e: module3_keying.key_and_normalize — field covering {cid} of roof system "
                    f"{_fsys[cid]!r} carries {sorted(field_units[cid])} lines; only its physical SQ lines are compared, and no "
                    f"other unit is converted. Fix: its package must declare that unit's comparison basis.")
            entries[cid] = {"comparison_quantity": field_sq.get(cid, 0.0), "comparison_unit": "SQ",
                            "supporting_quantity": shake_ea.get(cid, 0.0), "supporting_unit": "EA",
                            "source_detail": detail[cid],
                            "comparison_basis": FIELD_BASIS_PHYSICAL_LINES, "field_lines": field_lines.get(cid, [])}
        elif cid in _fids:
            entries[cid] = {                       
                "comparison_quantity": round(_area[_fsys[cid]] / 100.0, 4), "comparison_unit": "SQ",
                "supporting_quantity": shake_ea.get(cid, 0.0), "supporting_unit": "EA",
                "source_detail": detail[cid]}
        else:
            entries[cid] = {"comparison_quantity": tot, "comparison_unit": units[cid],
                            "source_detail": detail[cid],
                            "labels": list(labels.get(cid, {}).values())}

    
    if "RIDGE_CAPS" in totals or "HIP_CAPS" in totals:
        entries["RIDGE_HIP_CAP__combined"] = {
            "comparison_quantity": round(totals.get("RIDGE_CAPS",0.0) + totals.get("HIP_CAPS",0.0), 2),
            "comparison_unit": "LF", "combined_from": ["RIDGE_CAPS","HIP_CAPS"],
            "source_detail": [("RIDGE_CAPS", totals.get("RIDGE_CAPS",0.0)),
                              ("HIP_CAPS",  totals.get("HIP_CAPS",0.0))]}
    return entries, totals

