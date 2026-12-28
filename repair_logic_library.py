
""













from __future__ import annotations


CONDITION = "CONDITION"
DEFINITIONAL = "DEFINITIONAL"

STANDOFF = "STANDOFF"
DISPEL = "DISPEL"






from collections.abc import Sequence as _Sequence

from package_content import repair_entries as _repair_entries


class _EntriesView(_Sequence):
    ""
    def __getitem__(self, i):
        return _repair_entries()[i]

    def __len__(self):
        return len(_repair_entries())

    def __repr__(self):
        return f"ENTRIES({list(_repair_entries())!r})"


ENTRIES = _EntriesView()


def _index():
    
    return {(e["trigger"]["category_id"], e["trigger"]["required_operation"], e["trigger"]["carrier_operation"]): e
            for e in _repair_entries()}


def lookup_entry(category_id, required_operation, carrier_operation):
    ""


    return _index().get((category_id, required_operation, carrier_operation))







