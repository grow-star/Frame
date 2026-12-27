#!/usr/bin/env python3
"""Manual carrier-scope entry producer.

Converts user-confirmed Page-3 carrier rows into the same carrier_scope_summary
shape consumed by the Comparison Builder. No PDF parsing, no AI extraction, and
no deterministic Part-A/Part-B parsing happens here; this is a second producer
of the existing provider-neutral carrier-side contract.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
import re
from typing import Any, Iterable, Mapping, Optional

from shared_category_registry import REGISTRY_28, REGISTRY_SET, REGISTRY_HASH, registry_fingerprint
from shared_category_registry import field_category_ids   # FRAME v106.4: bridge 4 RETIRED — membership, no package picked
from shared_category_registry import field_category_id, RegistryWiringError   # FRAME WS01 (v2.377 seam 5)
# ONE AUTHORITY for the Remove/Replace rule. consolidate_RR already encodes "keep the Replace/Install
# side, the Remove side is the same material coming off, Replace >= Remove is expected not a mismatch."
# The live path imports and USES it rather than re-implementing it — two copies drifting apart is how
# this project has shipped the same bug repeatedly. carrier_parser is NOT modified; it defines the rule.
from carrier_parser import consolidate_RR, detect_platform
# FRAME RB2: the ONE reader of a line's operation (label + source-line composition), and its quantity-match rule.
from operation_dimension import CANONICAL_OPS, UNKNOWN_OP, _qty_match, infer_effective_operation
# FRAME AP-04b r1b (C1): the page-3 pipe-jack size assertions are checked by their ONE home.
import pipe_jack_size_verification as _pjsv

# Display label carried into the rendered report so an adjuster comparing documents sees WHY one
# quantity replaces the carrier's two lines. This is a label, not the rule; the rule is consolidate_RR.
RR_PAIR_NOTE = "A removal line stands beside another line for this item. The quantity shown is the other line's; the two are not added."   # IMPFIX23


_OP_CANON = {
    "R&R": "R_AND_R", "RR": "R_AND_R", "R_AND_R": "R_AND_R",
    "D&R": "DETACH_RESET", "DR": "DETACH_RESET", "DETACH_RESET": "DETACH_RESET",
    "REPLACE": "REPLACE", "REPLACEMENT": "REPLACE",
    "INSTALL": "INSTALL_ONLY", "INSTALL_ONLY": "INSTALL_ONLY", "LABOR_ONLY": "INSTALL_ONLY",
    "MATERIAL": "MATERIAL_ONLY", "MATERIAL_ONLY": "MATERIAL_ONLY",
    "REMOVE": "REMOVE", "REMOVAL": "REMOVE",
    "LABOR": "LABOR", "GENERAL_LABOR": "LABOR",
}


def _canon_op(op):
    return _OP_CANON.get(str(op or "").strip().upper(), str(op or "").strip().upper() or UNKNOWN_OP)


def _line_operation(line):
    """FRAME RB2: the operation ONE carrier line states. A Remove + Install pair whose quantities do not match is held as
    not established; an activity that is absent or not recognised is never read as R&R. FRAME IMPFIX23: so is one whose quantities match. An
    activity chosen on page 3 is the choice, whatever sides an earlier version recorded with the row."""
    label = _canon_op(line.get("op"))
    if line.get("op_by") == "USER" and label in CANONICAL_OPS:
        return label
    eff, basis = infer_effective_operation(label, line.get("source_lines"))
    return eff if (eff in CANONICAL_OPS or basis in _PAIR_HELD) else label


_PAIR_HELD = ("pairing_qty_mismatch_held", "pairing_not_established")


def _held_pair(line):
    """FRAME RB2: (removed, installed) of ONE folded Remove + Install line (FRAME IMPFIX23: equal or not), else None."""
    if line.get("op_by") == "USER" or infer_effective_operation(_canon_op(line.get("op")), line.get("source_lines"))[1] not in _PAIR_HELD:
        return None
    sides = [(str(s.get("side") or "").strip().upper(), float(s.get("qty") or 0)) for s in line.get("source_lines") or []]
    return (sum(q for side, q in sides if side == "REMOVE"),
            sum(q for side, q in sides if side in ("INSTALL", "REPLACE")))


_OP_ORDER = ("R_AND_R", "REPLACE", "DETACH_RESET", "INSTALL_ONLY", "MATERIAL_ONLY", "REMOVE", "TEAR_OFF")


def _op_rank(op):
    """A fixed order for a category's operations, so the order in which lines were entered never changes the result."""
    return (_OP_ORDER.index(op) if op in _OP_ORDER else len(_OP_ORDER), str(op))


def _entered_unequal_pair(lines):
    """FRAME MB-01d INT2: (removed, installed) as ENTERED when a bucket's Remove and Install sides (separate lines, or one folded
    line held as not established) do not match - the case _partition_operations reads as Detach & Reset plus a leftover. That
    reading is an inference, not a carrier statement: the entered sides stay the evidence. None for an equal pair, an explicit
    operation or no pair. FRAME IMPFIX23: no operation is read from the pair at all; this only tells the row that its sides differ."""
    removes = installs = 0.0
    for l in lines:
        op = _line_operation(l)
        pair = _held_pair(l) if op == UNKNOWN_OP else None
        if pair:
            removes += pair[0]
            installs += pair[1]
        elif op == "REMOVE":
            removes += float(l.get("qty") or 0)
        elif op == "INSTALL_ONLY":
            installs += float(l.get("qty") or 0)
    if removes > 0 and installs > 0 and not _qty_match(removes, installs):
        return round(removes, 4), round(installs, 4)
    return None


def _entered_lines(lines):
    """FRAME MB-01d INT3: every source line of a bucket as ENTERED - its own operation (the ONE line reader), quantity and unit,
    whatever the grouping does with it. A folded Remove + Install line whose quantities differ is its two sides. Remove /
    Install sides are marked pair_side, but only where the item has both in that unit (FRAME IMPFIX19).
    Sorted by unit, operation and quantity, so the order of entry never changes it."""
    out = []
    for l in lines:
        op, u = _line_operation(l), l["unit"]
        pair = _held_pair(l) if op == UNKNOWN_OP else None
        if pair:
            out.append({"op": "REMOVE", "qty": round(pair[0], 4), "unit": u, "pair_side": True, "basis": "OPEN"})
            out.append({"op": "INSTALL_ONLY", "qty": round(pair[1], 4), "unit": u, "pair_side": True, "basis": "OPEN"})
            continue
        rec = {"op": op, "qty": round(float(l.get("qty") or 0), 4), "unit": u, **_entry_record(l), **({"reading": l["reading"]} if l.get("reading") else {})}
        if op in ("REMOVE", "INSTALL_ONLY"):
            rec["pair_side"] = True
        # FRAME MB-01d INT4: a line that carries more than one source side (a removal folded beside its replacement, page 3's
        # shape) keeps those sides and their quantities as entered - evidence only; the line's own reading is unchanged.
        _sl = [x for x in (l.get("source_lines") or []) if isinstance(x, Mapping)]
        if len(_sl) > 1:
            rec["source_sides"] = sorted(({"side": str(x.get("side")), "qty": round(float(x.get("qty") or 0), 4)} for x in _sl),
                                         key=lambda x: (x["side"], x["qty"]))
        out.append(rec)
    sides = {(r["unit"], r["op"]) for r in out if r.get("pair_side")}
    for r in out:                                        # FRAME IMPFIX19: a side with no other side here is not half of a pair
        if r.get("pair_side") and not {(r["unit"], "REMOVE"), (r["unit"], "INSTALL_ONLY")} <= sides:
            del r["pair_side"]
    return sorted(out, key=lambda r: (str(r["unit"]), _op_rank(r["op"]), r["qty"]))


# FRAME OPFIX1 / OPFIX2 (Owner, 2026-12-23) - SOURCE ACTIVITIES. For one item, building and unit: a removal counts its quantity as
# removal; a Remove & Replace counts its quantity once as removal and once as replacement; a Replace counts as replacement only;
# installation labor adds neither. Each source activity is counted once, from the source records. An activity the record does not
# establish is listed as UNKNOWN_OP and enters no total. OPFIX2: the entry's operations, quantity and carrier_operation come from the
# same sources, so no Remove / partner grouping (R&R, Detach & Reset) reaches the comparison or any later reader. Drip edge only;
# page 3's ACTIVITY_CATS names the same set.
ACTIVITY_CATEGORIES = frozenset({"DRIP_EDGE"})
_ACTIVITY_PARTS = {"R_AND_R": ("REMOVAL", "REPLACEMENT"), "REPLACE": ("REPLACEMENT",), "REMOVE": ("REMOVAL",),
                   "INSTALL_ONLY": ("INSTALLATION",), "MATERIAL_ONLY": ("MATERIAL_ONLY",), "DETACH_RESET": ("DETACH_RESET",),
                   "TEAR_OFF": ("TEAR_OFF",)}
_ACTIVITY_ORDER = ("REMOVAL", "REPLACEMENT", "INSTALLATION", "MATERIAL_ONLY", "DETACH_RESET", "TEAR_OFF")


def _near(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def _activity_supported(act, op, qty, unit):
    """Does a row's activity record still support its operation? The record must agree with the row; STATED must also agree with the
    parsed reading it came from; TYPED (typed or edited on page 3) and USER (chosen there) are the user's own; SIDE is a recorded
    side of an older fold and supports a removal only (OPJOIN1: a mapped side does not settle its original wording). BARE, UNCLEAR,
    a missing or an unknown basis never does."""
    if not isinstance(act, Mapping) or op not in _ACTIVITY_PARTS or _canon_op(act.get("op")) != op:
        return False
    if not _near(act.get("qty"), qty) or str(act.get("unit") or "").strip() != unit:
        return False
    basis = act.get("basis")
    if basis == "STATED":
        rd = act.get("read")
        return (isinstance(rd, Mapping) and rd.get("basis") == "STATED" and _canon_op(rd.get("op")) == op
                and _near(rd.get("qty"), qty) and str(rd.get("unit") or "").strip() == unit)
    return basis in ("TYPED", "USER") or (basis == "SIDE" and op == "REMOVE")


def _activity_sources(line):
    """The source activities of ONE line: [{op, qty, unit, basis, line, counted}]; op is UNKNOWN_OP when not established. OPJOIN1: a
    side of an older fold also keeps its recorded `side` {code, qty}; an entry changed since it was read keeps its earlier `read`."""
    unit, qty, act = str(line.get("unit") or "").strip(), round(float(line.get("qty") or 0), 4), line.get("activity")
    sides = [x for x in (line.get("source_lines") or []) if isinstance(x, Mapping)]
    out = []
    if len(sides) > 1:                                   # a fold saved before OPFIX1: no wording was kept with it
        for x in sides:                                  # its Remove side is a known contribution; a partner is not established
            code, q = str(x.get("side") or "").strip().upper(), round(float(x.get("qty") or 0), 4)
            known = code == "REMOVE"
            out.append({"op": "REMOVE" if known else UNKNOWN_OP, "qty": q if known else qty, "unit": unit,
                        "basis": "SIDE" if known else None, "line": None, "counted": known, "side": {"code": code, "qty": q}})
        return out
    op = _line_operation(line)
    ok = _activity_supported(act, op, qty, unit)
    rec = act if isinstance(act, Mapping) else {}
    src = {"op": op if ok else UNKNOWN_OP, "qty": qty, "unit": unit, "basis": rec.get("basis"), "line": rec.get("line"),
           "counted": ok}
    rd = rec.get("read")
    if isinstance(rd, Mapping) and rd.get("qty") is not None:   # OPJOIN1: what was first read, when the entry now says otherwise
        was = {"op": _canon_op(rd.get("op")) if rd.get("basis") == "STATED" else UNKNOWN_OP, "qty": rd.get("qty"),
               "unit": str(rd.get("unit") or "").strip()}
        if was["op"] != src["op"] or was["unit"] != unit or not _near(was["qty"], qty):
            src["read"] = was
    return [src]


def _source_operations(lines):
    """[{op, qty}] per source activity of one item in ONE unit - the shape _partition_operations returns, with nothing grouped,
    absorbed or paired. Quantities add only within one activity."""
    by_op: dict = {}
    for l in lines:
        for s in _activity_sources(l):
            by_op[s["op"]] = by_op.get(s["op"], 0.0) + s["qty"]
    return [{"op": op, "qty": round(by_op[op], 4)} for op in sorted(by_op, key=_op_rank) if by_op[op] > 1e-9]


def _operations_of(category_id, lines):
    """The operations of one bucket: from its source activities where those are tracked; each line's own for a component (FRAME IMPFIX17);
    else the grouping."""
    if category_id in ACTIVITY_CATEGORIES:
        return _source_operations(lines)
    return _partition_operations([_settled_line(l) for l in lines]) if category_id in _GROUPED_ENTRY else _separate_operations(lines)


def _activity_totals(lines):
    """{sources, totals, comparable} of one item in one building, or None when it is one established and unchanged R&R or Replace
    line, which says it all itself. `comparable`: every source is established, in one same activity that includes replacement; otherwise nothing
    here is a like quantity for the requirement. Sorted, so the order of entry never changes it; nothing is netted or converted."""
    src = [s for l in lines for s in _activity_sources(l) if s["qty"] > 1e-9]
    src.sort(key=lambda s: (s["unit"], 0 if s["op"] == "REMOVE" else 1, _op_rank(s["op"]), s["qty"], str(s["line"])))
    if not src:
        return None
    comparable = (all(s["counted"] for s in src) and len({s["op"] for s in src}) == 1
                  and "REPLACEMENT" in _ACTIVITY_PARTS[src[0]["op"]])
    if len(src) == 1 and comparable and "read" not in src[0]:
        return None
    parts: dict = {}
    for s in src:
        for part in (_ACTIVITY_PARTS[s["op"]] if s["counted"] else ()):
            parts.setdefault((s["unit"], part), []).append(s["qty"])
    totals = [{"activity": part, "unit": u, "qty": round(sum(parts[(u, part)]), 4), "from": parts[(u, part)]}
              for u, part in sorted(parts, key=lambda k: (k[0], _ACTIVITY_ORDER.index(k[1])))]
    return {"sources": src, "totals": totals, "comparable": comparable}


def _exclusion_lines(lines):
    """FRAME MB-01d INT3: each Excluded source line on its own - quantity, unit, operation and the carrier's own reason /
    wording when entered; a user note is flagged, never reproduced. Sorted, so entry order never changes it."""
    out = []
    for l in lines:
        rec = {"qty": round(float(l.get("qty") or 0), 4), "unit": l["unit"], "op": _shown_operation(l)}
        if l.get("category_id") in ACTIVITY_CATEGORIES:   # FRAME OPFIX2: an activity not established is not named
            _s = _activity_sources(l)
            rec["op"] = _s[0]["op"] if len(_s) == 1 else UNKNOWN_OP
        for _k in ("reason", "source_text"):
            if l.get(_k):
                rec[_k] = l[_k]
        if l.get("user_note"):
            rec["user_note"] = True
        out.append(rec)
    return sorted(out, key=lambda r: (str(r["unit"]), _op_rank(r["op"]), r["qty"], str(r.get("reason")), str(r.get("source_text"))))


def _one_activity_each(parts):
    """FRAME IMPFIX23 (Owner decision, v2.530): [{op, qty}] from [(op, qty, reading)] of ONE item in ONE unit. Quantities add within one established
    activity. A line whose activity is not established (UNKNOWN_OP) keeps what it was read as in `reading`, which supports no comparison of work:
      every line read alike   one quantity, for a comparison of quantity only. One stated line does not confirm the others
      otherwise               each such line on its own; nothing adds them to each other or to an established activity"""
    parts = [x for x in parts if float(x[1] or 0) > 1e-9]
    readings = {x[2] or x[0] for x in parts}
    if len(readings) == 1 and (len(parts) == 1 or UNKNOWN_OP not in readings):
        op = UNKNOWN_OP if any(x[0] == UNKNOWN_OP for x in parts) else parts[0][0]
        return [{"op": op, "qty": round(exact_total(x[1] for x in parts), 4)}]
    by_op: dict = {}
    for op, qty, _reading in parts:
        if op != UNKNOWN_OP:
            by_op.setdefault(op, []).append(qty)
    out = [{"op": op, "qty": round(exact_total(by_op[op]), 4)} for op in sorted(by_op, key=_op_rank)]
    return out + [{"op": UNKNOWN_OP, "qty": round(float(q), 4)} for q in sorted(x[1] for x in parts if x[0] == UNKNOWN_OP)]


def _partition_operations(lines):
    """v75/v76: the operations of one bucket of _GROUPED_ENTRY (labor, charges, the tear-off item, a pipe jack's entry), from _settled_line rows.
    Quantities add only within one activity. Length 1 = one quantity; more = each on its own.
    FRAME IMPFIX23: a Remove and an Install, separate or folded, are two lines and never a Detach & Reset. A removal beside a replacement keeps the
    v60 rule: the quantity is the replacement's, never the sum, and the removal stays as evidence (`removed_qty`, the lines). The two are
    one Remove & Replace only when both are established; beside a line that is only read as a replacement the activity stays open."""
    parts, removes = [], 0.0
    for l in lines:
        op, qty, pair = _line_operation(l), float(l.get("qty") or 0), _held_pair(l)
        if pair:                                  # FRAME RB2: a folded pair is its two lines, so neither quantity is lost
            parts += [(UNKNOWN_OP, pair[0], "REMOVE"), (UNKNOWN_OP, pair[1], "INSTALL_ONLY")]
        elif op == "REMOVE":
            removes += qty
        else:
            parts.append((op, qty, l.get("reading") if op == UNKNOWN_OP else None))
    if removes > 1e-9:
        read = {x[2] or x[0] for x in parts}
        if not read & {"R_AND_R", "REPLACE"}:
            parts.append(("REMOVE", removes, None))
        elif "R_AND_R" not in read:
            parts = [("R_AND_R" if op == "REPLACE" else op, q, "R_AND_R" if r == "REPLACE" else r) for op, q, r in parts]
    return _one_activity_each(parts)


# =============================================================================================
# FRAME IMPFIX9 (A2, A3) - WHAT IS HELD INSTEAD OF COMBINED. No arithmetic is changed: every total above is computed as before. These rules
# only say when such a total must not be compared, item by item and building by building; the lines, their wording and their quantities stay.
#   A2  outside ACTIVITY_CATEGORIES the grouping above keeps the replacement side of a Remove. For one Remove beside one Replace that is the
#       established pair, and the row already shows both sides. Beside a line that is itself an R&R, or where there is no one-to-one pair,
#       a removal quantity would disappear into the result.
#   A3  a category says nothing about metal. Lines of different stated metals, or stated beside not stated, are not known to be like, and
#       no requirement here names a specialised metal. Read from the estimate's own wording only; no grade or equivalence is inferred.
# =============================================================================================
CONTRIBUTION_HOLDS = ("REPEATED", "CONTINUED", "SAMPLE_PAGE", "NOT_IN_SAVED_LIST", "NOT_IN_READING", "PAIR_ACROSS_SECTIONS",
                      "CHOICE_TO_CHECK")                      # FRAME IMPFIX10: left out earlier; the estimate now reads differently there
_METAL_WORDS = tuple((name, re.compile(pattern, re.I)) for name, pattern in (
    ("COPPER", r"\bcopper\b"), ("LEAD", r"\blead\b"), ("ZINC", r"\bzinc\b"), ("BRONZE", r"\bbronze\b"),
    ("STAINLESS", r"\bstainless\b"), ("BONDERIZED", r"\bbonderi[sz]ed\b"), ("ALUMINUM", r"\balumini?um\b"),
    ("GALVALUME", r"\bgalvalume\b"), ("GALVANIZED", r"\bgalvani[sz]ed\b"), ("STEEL", r"\bsteel\b")))
_SPECIAL_METALS = frozenset({"COPPER", "LEAD", "ZINC", "BRONZE", "STAINLESS", "BONDERIZED"})
_CAP_FAMILY = frozenset({"RIDGE_CAPS", "HIP_CAPS", "RIDGE_HIP_CAP"})      # the comparison folds these into one item


def _metals_in(text) -> tuple:
    found = {name for name, pattern in _METAL_WORDS if pattern.search(str(text or ""))}
    if found & {"STAINLESS", "GALVALUME", "GALVANIZED", "BONDERIZED"}:
        found.discard("STEEL")
    return tuple(sorted(found))


def _wordings(row: Mapping[str, Any]) -> list[str]:
    """The estimate's own wording behind a row, one per source line; else the row's own description. [] when none came with it."""
    given = row.get("source_wording")
    if isinstance(given, (list, tuple)) and given:
        return [str(x or "") for x in given]
    return [row["description"]] if isinstance(row.get("description"), str) and row["description"].strip() else []


def _pairing_hold(lines) -> Optional[str]:
    """A2, for the lines of ONE item in ONE building outside ACTIVITY_CATEGORIES."""
    removes, replaces, explicit = [], [], 0
    for l in lines:
        op, unit = _line_operation(l), str(l.get("unit") or "").strip()
        sides = [x for x in (l.get("source_lines") or []) if isinstance(x, Mapping)]
        taken = [x for x in sides if str(x.get("side") or "").strip().upper() == "REMOVE"]
        if len(sides) > 1 and taken and op == "R_AND_R":          # two estimate lines read as one row
            removes += [(float(x.get("qty") or 0), unit) for x in taken]
            if "R_AND_R" in {_canon_op(x) for x in (l.get("source_ops") or ())}:
                explicit += 1
            else:
                replaces.append((float(l.get("qty") or 0), unit))
        elif op == "REMOVE":
            removes.append((float(l.get("qty") or 0), unit))
        elif op == "R_AND_R":
            explicit += 1
            if len(l.get("source_ops") or ()) > 1 and "REMOVE" in {_canon_op(x) for x in l["source_ops"]}:
                removes.append((float(l.get("qty") or 0), unit))     # a corrected pair: its removal no longer has a quantity of its own
        elif op == "REPLACE":
            replaces.append((float(l.get("qty") or 0), unit))
    if not removes or not (explicit or replaces):
        return None
    if explicit:
        return "REMOVAL_BESIDE_RR"
    if len(removes) == 1 and len(replaces) == 1:
        (rq, ru), (pq, pu) = removes[0], replaces[0]
        return None if ru != pu or rq <= pq or _qty_match(rq, pq) else "REMOVAL_UNPAIRED"      # unlike units: the unit conflict says so
    return "REMOVAL_UNPAIRED"


def _metal_hold(category_id, lines) -> Optional[str]:
    """A3, for the lines of ONE item in ONE building. A roof covering is not a metal item: a fastener named with it says nothing."""
    if category_id in field_category_ids():
        return None
    said = [_metals_in(w) for l in lines for w in (_wordings(l) or [""])]
    named = {m for m in said if m}
    if not named:
        return None
    if len(named) > 1:
        return "UNLIKE_METALS"
    if () in said:
        return "METAL_NOT_ESTABLISHED"
    return "SPECIAL_METAL" if set(next(iter(named))) & _SPECIAL_METALS and category_id != "PIPE_JACK_FLASH" else None


# FRAME IMPFIX16 (Owner decisions 6B, 6C) - REMOVE AND INSTALL AS SEPARATE LINES. The two do not say that the existing component goes back on,
# whether their quantities agree or not. The grouping above can still read them as a Detach & Reset; that reading is not compared. The item
# is held for review with each side's own quantity, and with the new material its lines state. An explicit Detach & Reset, or one chosen on
# page 3, is a statement and stays one. Drip edge keeps its own activity totals; labor, charges and the tear-off item are no component.
_NO_COMPONENT = ACTIVITY_CATEGORIES | {"GENERAL_LABOR", "STEEP_CHARGE", "HIGH_SLOPE_CHARGE", "FIELD_TEAROFF", "UNMAPPED"}
REUSE_REVIEW = "REUSE_REVIEW"


def exact_total(quantities) -> float:
    """The sum of the quantities exactly as given; rounding is for display only."""
    return float(sum((Decimal(str(q)) for q in quantities), Decimal(0)))


# FRAME IMPFIX17 - EVERY LINE KEEPS WHAT IT SAYS. For a component, a removal and its partner are never read as one Remove & Replace, whether
# they arrive as two rows or as one row an earlier version joined. Labor, charges and the tear-off item keep the grouping of
# _partition_operations. So does the ENTRY of a pipe jack: its size check reads those totals row by row (pipe_jack_size_verification).
_GROUPED_ENTRY = (_NO_COMPONENT - ACTIVITY_CATEGORIES) | {"PIPE_JACK_FLASH"}
JOINED_CORRECTED = "JOINED_CORRECTED"
_TAKES_OFF = frozenset({"REMOVE", "TEAR_OFF"})
_SIDE_OP = {"REMOVE": "REMOVE", "INSTALL": "INSTALL_ONLY", "MATERIAL": "MATERIAL_ONLY"}


def _source_rows(line) -> list[Mapping[str, Any]]:
    """The estimate lines behind ONE row. Itself, unless an earlier version joined a removal with another line and nobody chose its activity:
    then each recorded side with its own quantity, wording and source. If the row's quantity was corrected since, one number cannot be
    given to two lines: the row stays one, its activity open, with `joined_open` and the sides as recorded (none, if they were not kept)."""
    sides = [x for x in (line.get("source_lines") or ()) if isinstance(x, Mapping)]
    code = lambda x: str(x.get("side") or "").strip().upper()
    ops, said = [_canon_op(x) for x in (line.get("source_ops") or ())], _wordings(line)
    joined = (len(sides) > 1 and any(code(x) == "REMOVE" for x in sides)) or (len(ops) > 1 and "REMOVE" in ops)
    if not joined or line.get("op_by") == "USER" or line.get("category_id") in _NO_COMPONENT:
        return [line]
    kept = [x for x in sides if code(x) != "REMOVE"]
    whole = len(sides) > 1 and _near(exact_total(x.get("qty") or 0 for x in kept or sides), line.get("qty"))
    if not whole:
        return [dict(line, op=UNKNOWN_OP, source_lines=[{"side": "MANUAL", "qty": line.get("qty")}],
                     joined_open=[{"op": _SIDE_OP.get(code(x), UNKNOWN_OP), "qty": float(x.get("qty") or 0)} for x in sides] if len(sides) > 1 else [])]
    ids, numbers = list(line.get("source_ids") or ()), str(line.get("source_line") or "").split(" + ")
    out = []
    for i, x in enumerate(sides):
        known, own = _SIDE_OP.get(code(x)), len(ops) == len(sides) and ops[i] != UNKNOWN_OP
        row = {k: v for k, v in line.items() if k not in ("activity", "source_ops", "source_wording", "description")}
        row.update(op=ops[i] if own else (known or UNKNOWN_OP), qty=float(x.get("qty") or 0),
                   source_lines=[{"side": code(x) if known else "MANUAL", "qty": x.get("qty")}])
        if len(said) == len(sides):
            row["source_wording"] = [said[i]]
        else:
            row["evidence_as"] = "NOT_RECORDED"                       # FRAME IMPFIX23: a mapped side code is no wording; it is kept beside the line
            if known:
                row["recorded_side"] = known
        if len(ids) == len(sides):
            row["source_ids"] = [ids[i]]
        if len(numbers) == len(sides):
            row["source_line"] = numbers[i]
        read = row.pop("source_read", None) or ()                     # FRAME IMPFIX21: each side beside its own estimate line
        if len(read) == len(sides):
            row["source_read"] = [read[i]]
        out.append(row)
    return out


def _takes_off_apart(rows) -> bool:
    """Is a removal line listed beside a line that says something else, in these rows of one item?"""
    ops = [_line_operation(r) for r in rows]
    return any(op in _TAKES_OFF for op in ops) and any(op not in _TAKES_OFF for op in ops)


def _settled_line(line) -> Mapping[str, Any]:
    """FRAME IMPFIX23 (Owner decision, v2.530): the line as a comparison of WORK may use it. An activity the wording states, chosen on page 3 or
    entered by hand with its record stays. Any other is UNKNOWN_OP, with what it was read as in `reading` and why in `evidence_as`; quantity,
    unit, wording and every other fact stay. Drip edge has its own rule (_activity_sources); a general labor line is labor by its item."""
    op = _line_operation(line)
    if op == UNKNOWN_OP or "joined_open" in line or line.get("category_id") in ACTIVITY_CATEGORIES or (
            line.get("category_id") == "GENERAL_LABOR" and op == "LABOR"):
        return line
    known = _operation_evidence(line)
    if known in _ESTABLISHED:
        return line
    sides = [x for x in (line.get("source_lines") or ()) if isinstance(x, Mapping)]
    return dict(line, op=UNKNOWN_OP, reading=op, evidence_as=known, **({} if len(sides) > 1 else {"source_lines": [{"side": "MANUAL", "qty": line.get("qty")}]}))


def _named_rows(lines) -> list[Mapping[str, Any]]:
    """The lines of one item as the comparison may name them: joined rows as their sides, and an activity that is not established as not
    established (FRAME IMPFIX23: always, not only beside a removal)."""
    return [_settled_line(r) for l in lines for r in _source_rows(l)]


def _separate_operations(lines) -> list[dict[str, Any]]:
    """[{op, qty}] of one component in ONE unit: quantities add only within one activity. Nothing is paired, absorbed or netted."""
    return _one_activity_each([(_line_operation(r), r.get("qty") or 0, r.get("reading")) for r in _named_rows(lines)])


def _reuse_groups(category_id, lines) -> list[dict[str, Any]]:
    """[{unit, removed, installed, material, material_open}] for ONE item in ONE building: every unit that has both a removal and an
    installation line. `material` adds the lines that include new material and whose activity is established; `material_open` lists the
    quantities of those whose activity is only suggested or not recorded. Nothing is netted between the sides. FRAME IMPFIX20: `sides_open` = the
    activity of a removal or installation line is not established; `material_entered` = a line in `material` rests on the user's entry, choice or
    correction (FRAME IMPFIX21)."""
    if category_id in _NO_COMPONENT:
        return []
    out = []
    for unit in sorted({str(l.get("unit") or "").strip() for l in lines}):
        gone, back, new, unsure, doubt, by_hand = [], [], [], [], False, False
        for l in (r for x in lines if str(x.get("unit") or "").strip() == unit for r in _source_rows(x)):
            op, qty, known = _line_operation(l), l.get("qty") or 0, _operation_evidence(l)
            if op in ("REMOVE", "INSTALL_ONLY"):
                doubt = doubt or known not in _ESTABLISHED
            if op == "REMOVE":
                gone.append(qty)
            elif op == "INSTALL_ONLY":
                back.append(qty)
            elif op in ("R_AND_R", "REPLACE", "MATERIAL_ONLY"):
                (new if known in _ESTABLISHED else unsure).append(qty)
                by_hand = by_hand or known in ("ENTERED", "USER") or "corrected" in _quantity_record(l)
        if gone and back:
            out.append({"unit": unit, "removed": exact_total(gone), "installed": exact_total(back),
                        "material": exact_total(new) if new else None, "material_open": sorted(float(q) for q in unsure),
                        **({"sides_open": True} if doubt else {}), **({"material_entered": True} if by_hand else {})})
    return out


def comparison_holds(summary: Mapping[str, Any], building: Optional[str] = None) -> dict[str, dict[str, Any]]:
    """{category: {"reasons": [...], "lines": [{qty, unit, op, line}]}}: the items whose carrier side must not be compared for `building`
    (None = the one measured building). A held line whose building is not confirmed could be on any of them, so it holds the item on each.
    FRAME IMPFIX12: each line says whether it is itself held, and a held one carries its own `ref` (held_evidence) and whether its building is
    confirmed. The same ref under two buildings is one line, never two quantities."""
    refs = {id(l): f"H{n}" for n, l in enumerate(summary.get("held_lines") or (), start=1)}
    def here(l, held):
        return building is None or str(l.get("structure_id") or UNNAMED_BUILDING) == str(building) or (
            held and l.get("structure_basis") != BUILDING_CONFIRMED)
    lines = [l for l in (summary.get("approved_lines") or ()) if here(l, False)]
    waiting = [l for l in (summary.get("held_lines") or ()) if here(l, True)]
    reasons: dict[str, set] = {}
    by_item: dict[str, list] = {}
    for l in lines:
        by_item.setdefault(str(l["category_id"]), []).append(l)
    for cat, ls in by_item.items():
        why = _pairing_hold(ls) if cat in _GROUPED_ENTRY else None       # FRAME IMPFIX15 / IMPFIX17: field_work reads every other item's lines
        if why:
            reasons.setdefault(cat, set()).add(why)
    metal: dict[str, list] = {}
    for cat, ls in by_item.items():
        metal.setdefault("RIDGE_HIP_CAP" if cat in _CAP_FAMILY else cat, []).extend(ls)
    for cat, ls in metal.items():
        why = _metal_hold(cat, ls)
        if why:
            reasons.setdefault(cat, set()).add(why)
    reuse: dict[str, list] = {}
    for cat, ls in metal.items():                         # the same item families: a ridge and a hip line are one compared item
        groups = _reuse_groups(cat, ls)
        if groups:
            reuse[cat] = groups
            reasons.setdefault(cat, set()).add(REUSE_REVIEW)
        if any("joined_open" in r for l in ls for r in _source_rows(l)):         # FRAME IMPFIX17
            reasons.setdefault(cat, set()).add(JOINED_CORRECTED)
    for l in waiting:
        reasons.setdefault(str(l["category_id"]), set()).add(l["contribution_hold"])
    caps = set().union(*(reasons.get(c, set()) for c in _CAP_FAMILY))
    out = {}
    for cat in [*reasons, *(_CAP_FAMILY if caps else ())]:
        family = _CAP_FAMILY if cat in _CAP_FAMILY else {cat}
        groups = reuse.get("RIDGE_HIP_CAP" if cat in _CAP_FAMILY else cat)
        out[cat] = {"reasons": sorted(caps if cat in _CAP_FAMILY else reasons[cat]), **({"reuse": groups} if groups else {}),
                    "lines": [{"unit": l["unit"], "line": l.get("source_line"), **part,
                               **({"held": True, "ref": refs[id(l)]} if id(l) in refs else {"held": False}),
                               **({"building_confirmed": l.get("structure_basis") == BUILDING_CONFIRMED} if building is not None else {})}
                              for l in [*lines, *waiting] if l["category_id"] in family 
                              for part in _held_as(l)]}
    return out


# FRAME IMPFIX14 / IMPFIX15 - THE ROOF COVERING'S REMOVAL AND REPLACEMENT, AS THE LINES GIVE THEM. A carrier can list removal and new covering
# on separate lines, under one item or two (FIELD_TEAROFF). Owner decision 6A (2026-12-25): compatible like work is added for the whole
# building and compared with the building's own required total; no line has to name its roof areas. Removal and replacement stay two
# separate totals. Added are only settled lines of this building whose activity is established, in the required unit, that name this
# covering; each source line once. Nothing is split, converted or taken from equal amounts, and nothing is read about haul-off or disposal.
FIELD_REMOVAL_CATEGORY = "FIELD_TEAROFF"
_OTHER_COVERING = re.compile(r"\bcomp(?:\.|osition|\b)|\basphalt|laminat|\b3[\s-]*tab|\btiles?\b|\bslate|\bmetal|membrane|modified|\brubber|\bepdm\b|"
                             r"\btpo\b|\bpvc\b|built[\s-]*up|\bgravel|\broll(?:ed)?\s+roof", re.I)
_REMOVAL_OPS, _REPLACEMENT_OPS = frozenset({"REMOVE", "TEAR_OFF", "R_AND_R"}), frozenset({"REPLACE", "R_AND_R"})
_ESTABLISHED = frozenset({"EXPLICIT", "USER", "ENTERED"})


def _is_shake_field(category_id) -> bool:
    try:
        return category_id == field_category_id("wood_shake")
    except RegistryWiringError:
        return False


def _keeps_activity_evidence(category_id) -> bool:
    """The items whose rows carry page 3's own activity record as evidence (its EVIDENCE_CATS): the shake covering and the tear-off."""
    return category_id == FIELD_REMOVAL_CATEGORY or _is_shake_field(category_id)


# FRAME IMPFIX20 (Director ruling, v2.526) - WHOSE WORDS A LINE CARRIES. Only a line linked to an estimate line (page 3's line_origin ESTIMATE)
# has the estimate's wording. A line added by hand (HAND) has the user's; it states an activity only by page 3's record of that entry (activity
# basis TYPED) or of a choice in its list. Any other wording is display text of unknown origin: typed, edited, split or saved before origins were
# kept. It stays with the line and still counts for a hold on unlike metals, but it establishes nothing, so opening page 3 again,
# saving or reopening cannot make a line more certain than it was.
def _entry_recorded(line) -> bool:
    act = line.get("activity")
    return line.get("line_origin") == "HAND" and isinstance(act, Mapping) and act.get("basis") == "TYPED" and _line_operation(line) != UNKNOWN_OP \
        and _canon_op(act.get("op")) == _line_operation(line) and _near(act.get("qty"), line.get("qty")) \
        and str(act.get("unit") or "").strip() == str(line.get("unit") or "").strip()


def _wording_states(line) -> bool:
    """FRAME IMPFIX21: do the words of the one estimate line behind this row state its present activity? Then a choice of that same activity
    does not turn it into the user's."""
    said = _wordings(line)
    if line.get("line_origin") != "ESTIMATE" or len(said) != 1 or _line_operation(line) == UNKNOWN_OP:
        return False
    from carrier_layer_a import propose_activity
    read = propose_activity(said[0])
    return read.get("basis") == "STATED" and _canon_op(read.get("op")) == _line_operation(line)


def _quantity_record(line) -> dict[str, Any]:
    """FRAME IMPFIX21: the row's quantity and unit beside those of the estimate line(s) it came from (`source_read`, page 3's own source record as
    page 4 hands it over). {"as_read": True}: the same. {"corrected": [{qty, unit}]}: changed on page 3, with what the estimate gives. {}: not
    recorded, so neither is said. It is wording only; the comparison uses the row's quantity as before."""
    read = line.get("source_read") or ()
    if line.get("line_origin") != "ESTIMATE" or not read:
        return {}
    unit = str(line.get("unit") or "").strip()
    same = [x["qty"] for x in read if x["unit"] == unit]
    if any(_near(q, line.get("qty")) for q in same) or (len(same) == len(read) and _near(exact_total(same), line.get("qty"))):
        return {"as_read": True}
    return {"corrected": [dict(x) for x in read]}


def _entry_record(line, source=None) -> dict[str, Any]:
    """FRAME IMPFIX22: what an ordinary line's words may say of its activity, beside the operation the comparison uses. It changes no operation,
    quantity or result. `basis`: STATED the estimate's wording states it; CHOSEN on page 3; ENTERED by hand, with the record of it; READ from a
    material name, with no activity in the wording; OPEN not confirmed (conflicting, or no record of whose it is); LISTED established, but not as
    any one of these. `corrected` as in _quantity_record. `source` = one of a drip-edge line's own activities (_activity_sources)."""
    out = {k: v for k, v in _quantity_record(line).items() if k == "corrected"}
    if source is not None and not source.get("counted"):
        return {"basis": "OPEN", **out}
    if source is not None and source.get("side"):
        return {"basis": "LISTED", **out}
    if _wording_states(line):
        return {"basis": "STATED", **out}
    if source is not None:
        by_user = line.get("op_by") == "USER" or source.get("basis") == "USER"
        return {"basis": "CHOSEN" if by_user else "ENTERED" if line.get("line_origin") == "HAND" else "LISTED", **out}
    if line.get("category_id") == "GENERAL_LABOR" and _line_operation(line) == "LABOR":
        return {"basis": "LISTED", **out}                                          # labor by its item
    return {"basis": {"USER": "CHOSEN", "ENTERED": "ENTERED", "EXPLICIT": "LISTED", "SUGGESTED": "READ"}.get(_operation_evidence(line), "OPEN"), **out}


def _operation_evidence(line: Mapping[str, Any]) -> str:
    """How a line's operation is known. EXPLICIT: the wording states it. USER: page 3 recorded that it was chosen there, the suggested value
    included; where the wording states that same activity it is EXPLICIT (FRAME IMPFIX21).
    SUGGESTED: the wording names only the material. UNCLEAR: an activity word beside a negation or another activity. COMBINED:
    several estimate lines in one row. DIFFERS: the line says something else than its wording, and nothing records who set it.
    NOT_RECORDED: no wording, or wording whose origin is not recorded. ENTERED: added by hand, with page 3's record of the entry. ENTRY_OPEN: added
    by hand without one (FRAME IMPFIX20). Only EXPLICIT, USER and ENTERED establish an operation; a record that is missing stays missing."""
    if "joined_open" in line or line.get("evidence_as"):                          # FRAME IMPFIX17: a row or side of an earlier joined row
        return "COMBINED" if "joined_open" in line else line["evidence_as"]
    op, act = _line_operation(line), line.get("activity")
    if _keeps_activity_evidence(line.get("category_id")) and isinstance(act, Mapping) and _canon_op(act.get("op")) == op \
            and op != UNKNOWN_OP and _near(act.get("qty"), line.get("qty")) and str(act.get("unit") or "").strip() == str(line.get("unit") or "").strip():
        known = {"USER": "USER", "BARE": "SUGGESTED", "UNCLEAR": "UNCLEAR",
                 **({"STATED": "EXPLICIT", "TYPED": "EXPLICIT"} if line.get("line_origin") == "ESTIMATE" else {})}.get(act.get("basis"))
        if known:
            return "EXPLICIT" if known == "USER" and _wording_states(line) else known
    if line.get("op_by") == "USER" and op != UNKNOWN_OP:                          # FRAME IMPFIX16: page 3's record of a choice in its list
        return "EXPLICIT" if _wording_states(line) else "USER"
    if line.get("line_origin") == "HAND":                                         # FRAME IMPFIX20
        return "ENTERED" if _entry_recorded(line) else "ENTRY_OPEN"
    if line.get("line_origin") != "ESTIMATE":
        return "NOT_RECORDED"
    said = _wordings(line)
    if not said or op == UNKNOWN_OP and not any(w.strip() for w in said):
        return "NOT_RECORDED"
    from carrier_layer_a import propose_activity
    read = [propose_activity(w) for w in said]
    if len(said) > 1:                                    # FRAME IMPFIX16: also a removal with an installation; the two do not state a reset
        return "COMBINED"
    if read[0].get("op") is None:
        return "NOT_RECORDED"
    if _canon_op(read[0].get("op")) != op:
        return "DIFFERS"
    return {"STATED": "EXPLICIT", "BARE": "SUGGESTED", "UNCLEAR": "UNCLEAR"}.get(read[0].get("basis"), "NOT_RECORDED")


def _held_operation(line: Mapping[str, Any]) -> str:
    """FRAME IMPFIX21: the operation a HELD list may name: only an established one, whatever the item. A line that came from the estimate does
    not state the activity suggested for it. Drip edge goes by its own record; a general labor line is labor by its item."""
    if line.get("category_id") in ACTIVITY_CATEGORIES:
        return _shown_operation(line)
    op = _line_operation(line)
    return op if _operation_evidence(line) in _ESTABLISHED or (line.get("category_id") == "GENERAL_LABOR" and op == "LABOR") else UNKNOWN_OP


def _held_record(line: Mapping[str, Any]) -> dict[str, Any]:
    """FRAME IMPFIX20 / IMPFIX21: `origin` = whose line it is, when recorded; `chosen` = its activity was chosen on page 3 and the wording does not
    state it; `as_read` / `corrected` = its quantity and unit beside the estimate's (_quantity_record)."""
    return {**({"origin": line["line_origin"]} if line.get("line_origin") else {}),
            **({"chosen": True} if _operation_evidence(line) == "USER" else {}), **_quantity_record(line)}


def _held_as(line: Mapping[str, Any]) -> list[dict[str, Any]]:
    """[{op, qty}] a held item lists for one row: its own lines (_source_rows), each with its record (_held_record). An activity that is not
    established is not named. A corrected joined row is its recorded sides, then the one corrected total as such."""
    out = []
    for r in _source_rows(line):
        if "joined_open" in r:
            out += [{"op": x["op"], "qty": round(x["qty"], 4), "joined_side": True} for x in r["joined_open"]]       # a recorded side code, not wording
            out.append({"op": UNKNOWN_OP, "qty": round(float(r["qty"]), 4), "joined_total": True})
        else:
            out.append({"op": _held_operation(r), "qty": round(float(r["qty"]), 4), **({"line": r["source_line"]} if r.get("source_line") else {}),
                        **({"recorded_side": r["recorded_side"]} if r.get("recorded_side") else {}), **_held_record(r)})
    return out


def _shown_operation(line: Mapping[str, Any]) -> str:
    """The operation a list may name for a line: for the items above, only an established one (FRAME IMPFIX15). A drip-edge line's own record says
    it (FRAME IMPFIX20): a saved label that the record does not support is not named."""
    if line.get("category_id") in ACTIVITY_CATEGORIES:
        src = _activity_sources(line)
        return src[0]["op"] if len(src) == 1 else UNKNOWN_OP
    unknown = _keeps_activity_evidence(line.get("category_id")) and _operation_evidence(line) not in _ESTABLISHED
    return UNKNOWN_OP if unknown else _line_operation(line)


def _covering_named(line: Mapping[str, Any], field_category: str) -> str:
    """Which roof covering a removal line's own wording names: SAME as `field_category` (the package's own pattern) and nothing else, OTHER, or
    NOT_STATED (none, or this one beside another). A covering's own words are taken out before looking for another's. FRAME IMPFIX20: words of
    unknown origin, or a hand entry with no record of it, name none."""
    if line.get("line_origin") != "ESTIMATE" and not (line.get("line_origin") == "HAND" and _operation_evidence(line) in _ESTABLISHED):
        return "NOT_STATED"
    from package_content import carrier_patterns
    text = " ".join(_wordings(line)).lower()
    fields = [p for p in carrier_patterns() if p.field]
    named = {p.category_id for p in fields if re.search(p.pattern, text)}
    rest = text
    for p in fields:
        if p.category_id == field_category:
            rest = re.sub(p.pattern, " ", rest)
    other = bool(named - {field_category} or _OTHER_COVERING.search(rest))
    return ("NOT_STATED" if other else "SAME") if field_category in named else ("OTHER" if other else "NOT_STATED")


def field_work(summary: Mapping[str, Any], field_category: str, required_unit: Optional[str],
               building: Optional[str] = None) -> Optional[dict[str, Any]]:
    """The carrier lines of ONE building that bear on removing and replacing `field_category` (None = the one measured building), or None.
    The tear-off item bears on a roof covering only; any other component has its own lines alone.
      lines            the covering's settled lines and the removal lines beside it, each as entered: quantity, unit, operation, evidence,
                       source; `separate` = from the tear-off item; `open` = why its quantity is in no total; `held` = still to be decided, with
                       its `ref` (one ref under two buildings is one line)
                       FRAME IMPFIX21: `stated` = the estimate's own wording states its activity; `corrected` = what the estimate gives where
                       the quantity or unit was changed on page 3
      other_covering   removal lines that name another covering. In no total here
      removal, replacement   {quantity, from}: the established, compatible lines added by activity. An R&R line counts once in each
      rr, separate, replace_only   the same lines by where they come from: R&R lines, separate removal lines, replacement-only lines
      covering_open, unit_open, other_operation, removal_open   what keeps a conclusion open, by where it lies
      apart            the item's own lines have a removal beside another line (FRAME IMPFIX17: any component, not only a covering)
      mixed            its own lines are established Remove & Replace and Replace lines, and nothing else (FRAME IMPFIX23)
      taken_off        the item's own lines are removal lines and nothing else (FRAME IMPFIX18)
    Excluded lines, and lines confirmed to another building, are never here. Two rows from one source never arrive: the comparison is
    withheld before this (building_assignment_problems)."""
    refs = {id(l): f"H{n}" for n, l in enumerate(summary.get("held_lines") or (), start=1)}

    def here(l, held):
        return building is None or str(l.get("structure_id") or UNNAMED_BUILDING) == str(building) or (
            held and l.get("structure_basis") != BUILDING_CONFIRMED)

    def told(l, separate, why):
        held, changed = id(l) in refs, _quantity_record(l).get("corrected")
        sides = [x for x in (l.get("source_lines") or ()) if isinstance(x, Mapping)]
        return {"category_id": l["category_id"], "qty": float(l["qty"]), "unit": l["unit"], "op": _line_operation(l),
                "evidence": _operation_evidence(l), "line": l.get("source_line"), "source_ids": [str(x) for x in (l.get("source_ids") or ())],
                **({"separate": True} if separate else {}), **({"open": why} if why else {}),
                **({"entered": True} if l.get("line_origin") == "HAND" else {}),                             # FRAME IMPFIX20
                **({"stated": True} if _wording_states(l) else {}), **({"corrected": changed} if changed else {}),      # FRAME IMPFIX21
                **({"sides": [{"side": str(x.get("side")), "qty": round(float(x.get("qty") or 0), 4)} for x in sides]} if len(sides) > 1 else {}),
                **({"held": True, "ref": refs[id(l)]} if held else {}),
                **({"building_confirmed": l.get("structure_basis") == BUILDING_CONFIRMED} if building is not None else {})}

    settled = [l for l in (summary.get("approved_lines") or ()) if here(l, False)]
    waiting = [l for l in (summary.get("held_lines") or ()) if here(l, True)]
    out, other, added = [], [], []
    covering_open = unit_open = other_operation = removal_open = False
    family = _CAP_FAMILY if field_category in _CAP_FAMILY else {field_category}
    own = [r for x in settled if x["category_id"] in family for r in _source_rows(x)]
    for l in own:
        op, why = _line_operation(l), []
        if _operation_evidence(l) not in _ESTABLISHED or op == UNKNOWN_OP:
            why.append("ACTIVITY")
            covering_open = True
        if required_unit and l["unit"] != required_unit:
            why.append("UNIT")
            unit_open = True
        if op not in _REMOVAL_OPS | _REPLACEMENT_OPS and "ACTIVITY" not in why:
            other_operation = True
        out.append(told(l, False, why))
        if not why:
            added.append((l, op))
    for l in [x for x in [*settled, *waiting] if x["category_id"] == FIELD_REMOVAL_CATEGORY and field_category in field_category_ids()]:
        covering, op = _covering_named(l, field_category), _line_operation(l)
        if covering == "OTHER":
            other.append(told(l, True, ["LINE_HELD"] if id(l) in refs else []))
            continue
        why = [k for k, yes in (("LINE_HELD", id(l) in refs),
                                ("ACTIVITY", op not in ("REMOVE", "TEAR_OFF") or _operation_evidence(l) not in _ESTABLISHED),
                                ("COVERING", covering != "SAME"), ("UNIT", bool(required_unit) and l["unit"] != required_unit)) if yes]
        removal_open = removal_open or bool(why)
        out.append(told(l, True, why))
        if not why:
            added.append((l, op))
    if not out and not other:
        return None

    def total(ops):
        parts = sorted((float(l["qty"]) for l, op in added if op in ops), reverse=True)
        return {"quantity": exact_total(parts), "from": parts} if parts else None          # FRAME IMPFIX16: not rounded before display
    rr, bare = total({"R_AND_R"}), total({"REPLACE"})
    order = lambda r: (bool(r.get("separate")), str(r["unit"]), _op_rank(r["op"]), r["qty"], str(r["line"]))
    return {"lines": sorted(out, key=order), "other_covering": sorted(other, key=order),
            "by_activity": _is_shake_field(field_category), "covering": field_category in field_category_ids(), "apart": _takes_off_apart(own),
            "mixed": bool(rr and bare) and all(_line_operation(r) in ("R_AND_R", "REPLACE") for r in own) and not (covering_open or unit_open),
            "taken_off": bool(own) and all(_line_operation(r) in _TAKES_OFF for r in own),
            "removal": total(_REMOVAL_OPS), "replacement": total(_REPLACEMENT_OPS),
            "rr": rr, "separate": total(_REMOVAL_OPS - {"R_AND_R"}), "replace_only": bare,
            "covering_open": covering_open, "unit_open": unit_open, "other_operation": other_operation, "removal_open": removal_open}


def held_evidence(summary: Mapping[str, Any], buildings: Optional[Iterable[str]] = None) -> list[dict[str, Any]]:
    """FRAME IMPFIX12: every held line that bears on this scope, ONCE each, whether or not its item is required. `buildings` are the selected
    ones on a measurement with several; None = one measured building, or a scope that names none (every held line is then given). A line
    confirmed to a building that is not selected is not part of this scope. source_ids is the estimate's own line reference where the row
    came with one; rows without it cannot be told from a repeat, and nothing here says they are one. No total is made."""
    here = None if buildings is None else {str(b) for b in buildings}
    out = []
    for n, l in enumerate(summary.get("held_lines") or (), start=1):
        confirmed = l.get("structure_basis") == BUILDING_CONFIRMED
        if here is not None and confirmed and str(l.get("structure_id") or UNNAMED_BUILDING) not in here:
            continue
        out.append({"ref": f"H{n}", "category_id": l["category_id"], "qty": round(float(l["qty"]), 4), "unit": l["unit"],
                    "op": _held_operation(l), "line": l.get("source_line"), "reason": l["contribution_hold"],
                    "source_ids": [str(x) for x in (l.get("source_ids") or ())],
                    **_held_record(l),
                    **({"building_confirmed": confirmed} if here is not None else {})})
    return out


def confirmed_evidence(summary: Mapping[str, Any], building: Optional[str] = None) -> Optional[str]:
    """FRAME IMPFIX12: does the estimate give anything to compare `building` with (None = the one measured building)? "MATCHED": at least one
    settled line is filed under an item. "UNMATCHED": settled lines exist, but none is filed under an item, so an item without a line is
    not shown to be absent. None: no settled line. A held line is never an answer here. A summary from before line records existed is
    read from its keyed views, for one building only."""
    lines = [l for l in _compared_lines(summary) if building is None or str(l.get("structure_id") or UNNAMED_BUILDING) == str(building)]
    if not lines:
        keyed = building is None and not any(k in summary for k in _COMPARED_COLLECTIONS) and any(summary.get(k) for k in ("approved", "excluded"))
        return "MATCHED" if keyed else None
    return "MATCHED" if any(l.get("category_id") not in (None, "", "UNMAPPED") for l in lines) else "UNMATCHED"


def _line_is_remove(line: Mapping[str, Any]) -> bool:
    """A carrier line is the REMOVE side when any of its source_lines is marked REMOVE.

    Detection is by the REMOVE marker only (page 3 sets it from the 'Remove ' prefix, which QA
    confirmed correct on every real Devore line). It does NOT depend on an 'install' keyword: the
    real Xactimate partner is simply the same description with 'Remove ' stripped and carries no verb.
    """
    for s in line.get("source_lines", []) or []:
        if str(s.get("side", "")).upper() == "REMOVE":
            return True
    return False


def _has_partner(lines) -> bool:
    """FRAME IMPFIX19 (Director ruling, v2.518): do these lines of one item hold anything beside removal? Another line that is not a removal, or
    another side recorded in a joined row. A removal by itself, or several of them, is no pair."""
    for l in lines:
        sides = [str(x.get("side") or "").strip().upper() for x in (l.get("source_lines") or ()) if isinstance(x, Mapping)]
        ops = [_canon_op(x) for x in (l.get("source_ops") or ())]
        if not (_line_is_remove(l) or _line_operation(l) in _TAKES_OFF) or (len(sides) > 1 and set(sides) - {"REMOVE", "DISPOSE"}) \
                or (len(ops) > 1 and set(ops) - _TAKES_OFF):
            return True
    return _takes_off_apart(lines)


_STATUS_TO_COLLECTION = {
    "Approved": "approved_lines",
    "Excluded": "excluded_lines",
    "Unmapped": "unmapped_lines",
    "Out of Scope": "out_of_scope_lines",
}

_COLLECTION_TO_KEYED = {
    "approved_lines": "approved",
    "excluded_lines": "excluded",
    "unmapped_lines": "unmapped",
    "out_of_scope_lines": "out_of_scope",
}

_REQUIRED_ROW_KEYS = ("category_id", "qty", "unit", "status")


def _header_value(verified_claim_info: Optional[Mapping[str, Any]], key: str, default: Any = None) -> Any:
    if not verified_claim_info:
        return default
    return verified_claim_info.get(key, default)


def _numeric_qty(value: Any, row_index: int) -> float:
    if isinstance(value, bool):
        raise ValueError(f"manual_rows[{row_index}].qty must be numeric >= 0")
    try:
        qty = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"manual_rows[{row_index}].qty must be numeric >= 0") from None
    if qty < 0:
        raise ValueError(f"manual_rows[{row_index}].qty must be numeric >= 0")
    return qty


def _source_lines_for_row(row: Mapping[str, Any], qty: float) -> list[dict[str, Any]]:
    source_lines = row.get("source_lines")
    if source_lines is not None:
        if not isinstance(source_lines, list):
            raise ValueError("source_lines must be a list when supplied")
        return [dict(item) for item in source_lines]
    note = row.get("note") or row.get("source_note") or row.get("source") or "manual carrier entry"
    return [{"side": "MANUAL", "qty": qty, "note": note}]


def _line_from_row(row: Mapping[str, Any], row_index: int) -> dict[str, Any]:
    for key in _REQUIRED_ROW_KEYS:
        if key not in row:
            raise ValueError(f"manual_rows[{row_index}] missing {key}")

    category_id = row["category_id"]
    if category_id not in REGISTRY_SET:
        raise ValueError(f"manual_rows[{row_index}].category_id unknown: {category_id}")

    qty = _numeric_qty(row["qty"], row_index)
    unit = row.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError(f"manual_rows[{row_index}].unit must be non-empty")

    status = row.get("status")
    if status not in _STATUS_TO_COLLECTION:
        allowed = ", ".join(_STATUS_TO_COLLECTION)
        raise ValueError(f"manual_rows[{row_index}].status must be one of: {allowed}")

    line = {
        "category_id": category_id,
        "qty": qty,
        "unit": unit.strip(),
        "op": row.get("op") or UNKNOWN_OP,          # FRAME RB2: an absent operation is not an R&R
        "structure_id": row.get("structure_id") or "roof",
        "estimate_id": row.get("estimate_id") or "manual_1",
        "source_lines": _source_lines_for_row(row, qty),
    }
    # FRAME OPFIX1 / IMPFIX15 / IMPFIX20: as page 3 kept it; for a line added by hand, of any item, the record of its entry
    if (category_id in ACTIVITY_CATEGORIES or _keeps_activity_evidence(category_id) or row.get("line_origin") == "HAND") and "activity" in row:
        line["activity"] = dict(row["activity"]) if isinstance(row["activity"], Mapping) else {}
    if row.get("subtype"):
        line["subtype"] = row["subtype"]
    if row.get("note"):
        line["note"] = row["note"]
    # FRAME IMPFIX1: how the building was assigned, the estimate's own heading and line number travel beside the building id. They
    # are evidence only and appear only when the row carries them; a heading is never read as a building.
    # FRAME IMPFIX2: line_origin is "HAND" or "ESTIMATE"; roof_inventory is page 3's record of the measurement it was confirmed on;
    # source_ids name the imported estimate lines behind the row, so one estimate line can never be counted in two rows.
    for _k in ("structure_basis", "source_structure", "source_line", "line_origin", "roof_inventory", "op_by"):      # op_by: FRAME IMPFIX16
        if isinstance(row.get(_k), str) and row[_k].strip():
            line[_k] = row[_k].strip()
    if isinstance(row.get("source_ids"), (list, tuple)):
        line["source_ids"] = [str(x) for x in row["source_ids"]]
    # FRAME IMPFIX21: each of those lines' quantity and unit as the estimate gives them (page 4, from page 3's source record). Evidence only.
    _read = row.get("source_read")
    if isinstance(_read, list) and _read and all(isinstance(x, Mapping) and isinstance(x.get("qty"), (int, float)) and not isinstance(x["qty"], bool)
                                                 and isinstance(x.get("unit"), str) for x in _read):
        line["source_read"] = [{"qty": float(x["qty"]), "unit": x["unit"].strip()} for x in _read]
    # FRAME IMPFIX9: the wording and activity of each estimate line behind the row (evidence for the holds above), and a section whose
    # building the estimate leaves open. Present only when the row carries them.
    if _wordings(row):
        line["source_wording"] = _wordings(row)
    if isinstance(row.get("source_ops"), (list, tuple)):
        line["source_ops"] = [str(x or "") for x in row["source_ops"]]
    if row.get("section_uncertain") is True:
        line["section_uncertain"] = True
    # FRAME MB-01d INT2: a carrier's own reason / wording for an Excluded row is carried as entered; when absent nothing is
    # invented (the comparison states that none was recorded).
    for _k in ("reason", "source_text"):
        if isinstance(row.get(_k), str) and row[_k].strip():
            line[_k] = row[_k].strip()
    # FRAME MB-01d INT3: a note typed with the row (or on one of its source lines) is the user's, not carrier wording. Only the
    # fact that one exists travels; its text is never carried into the comparison or the report.
    _sl = row.get("source_lines") if isinstance(row.get("source_lines"), list) else []
    if row.get("note") or row.get("source_note") or row.get("source") or any(isinstance(x, Mapping) and x.get("note") for x in _sl):
        line["user_note"] = True
    return line


# =============================================================================================
# DUPLICATES ARE A STRUCTURE QUESTION (Joseph's rule, binding)
# =============================================================================================
#   SAME STRUCTURE + SAME MATERIAL     -> COMBINE. One comparison line, quantities SUMMED.
#   SEPARATE STRUCTURES                -> KEEP SEPARATE. Carriers break line items out by structure
#                                         (dwelling vs detached garage); merging them is wrong.
#   GENUINELY AMBIGUOUS MULTI-ESTIMATE -> the hard gate stays. You cannot compare when you do not
#                                         know WHICH estimate.
#
# WHAT THIS REPLACED, AND WHY IT WAS A FIELD BUG
# ----------------------------------------------
# Both keying helpers used to do this:
#
#     key = (estimate_id, category_id)          # structure_id NOT in the key
#     if seen_by_estimate[key] > 1:
#         duplicates.add(category_id)
#         continue                              # <-- AND THE LINE WAS DISCARDED, NOT SUMMED
#
# Two consequences, one visible and one not:
#   VISIBLE  — `duplicates` set parser_status to NEEDS_CONFIRMATION, which module3_render_engine
#              treated as a hard gate and returned {"gated": True, "sections": {}}. A blank report.
#              Joseph hit this on a real claim: "Nothing showed up. Not even the material list."
#   INVISIBLE — the `continue` SILENTLY THREW AWAY the second line's quantity. Two ridge runs of
#              104.0 + 71.5 LF keyed as 104.0 LF. That is an under-scope hiding behind the visible
#              bug, and it would have survived a fix that only touched the render gate.
#
# It is not a corner case. Xactimate writes Remove/Additional as TWO lines for the same charge, so a
# full replacement triggers it BY CONSTRUCTION — Devore's real Travelers estimate does it four times
# over (hip/ridge runs; steep 10-12 R+A; steep >12 R+A; high roof R+A).
#
# ONE AUTHORITY. `_combine_by_structure` below is the ONLY place duplicate/merge policy is decided.
# Both `_keyed_quantity` and `_keyed_audit` delegate to it, because they had two copies of the same
# broken rule and that is exactly how this project has shipped the same bug repeatedly.
_MERGE_KEY_DOC = "(estimate_id, structure_id, category_id)"


def _line_key(line: Mapping[str, Any]) -> tuple[str, str, str]:
    """The identity of a carrier line for merge purposes. STRUCTURE IS PART OF IT."""
    return (str(line.get("estimate_id") or "manual_1"),
            str(line.get("structure_id") or "roof"),
            str(line["category_id"]))


def _combine_by_structure(lines: Iterable[Mapping[str, Any]], *, with_audit: bool):
    """Merge carrier lines on (estimate_id, structure_id, category_id). NOTHING IS DISCARDED.

    Returns (keyed, duplicate_categories, unit_conflicts, per_structure).

    THE DISCRIMINATOR IS THE REMOVE SIDE, NOT THE LINE COUNT (Joseph's rule, binding):
    * SAME key, SAME unit, NO Remove side -> genuine duplicate. Quantities SUMMED, source_lines
      UNIONED, NO flag. Two ridge runs 104.0 + 71.5 LF -> 175.5. This is v59 behaviour, unchanged.
    * SAME key, SAME unit, ONE Remove side + its partner -> for a component, two operations with their own
      quantities (FRAME IMPFIX17, _separate_operations). Labor, charges, the tear-off item and a pipe jack's
      entry (_GROUPED_ENTRY) keep ONE quantity, R&R only when both are established (FRAME IMPFIX23). They are NEVER added. The shared consolidate_RR keeps the Replace/Install side (waste-included);
      the Remove side is retained as evidence in source_lines. REMOVE 4.32 + partner 5.00 -> 5.00.
    * SAME key, DIFFERENT unit -> a REAL conflict. Not summed: 104 LF + 3 EA has no meaning. Surfaced
      as a unit conflict for review, consistent with module3_keying.key_and_normalize, which raises
      on the same condition. Both lines are retained in *_lines so nothing is lost.
    * DIFFERENT structure -> NOT a duplicate. Kept separate and never flagged.

    Pair detection is CATEGORY-AGNOSTIC (applies to STEEP_CHARGE, HIGH_SLOPE_CHARGE, shakes, any
    category) and does NOT depend on an 'install' verb — see `_line_is_remove`.

    `keyed` stays keyed by category_id, because that is the shape the comparison consumes and this
    build does not change that contract. When one category appears under SEVERAL structures, the
    keyed entry carries the structure the XML represents — resolved by the caller, which knows which
    structure is in scope; see `_select_in_scope_structure`. `per_structure` preserves the full
    breakdown so nothing is invisible.
    """
    # PASS 1 — bucket lines by key, preserving first-seen order. The pair-vs-duplicate decision needs
    # the WHOLE group at once (is there a Remove side?), so it cannot be made line-by-line.
    buckets: dict[tuple[str, str, str], list[Mapping[str, Any]]] = {}
    order: list[tuple[str, str, str]] = []
    for line in lines:
        key = _line_key(line)
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].append(line)

    merged: dict[tuple[str, str, str], dict[str, Any]] = {}
    unit_conflicts: list[dict[str, Any]] = []

    # PASS 2 — resolve each bucket.
    for key in order:
        grp = buckets[key]
        entry_unit = grp[0]["unit"]
        same_unit = [l for l in grp if l["unit"] == entry_unit]
        for l in grp:
            if l["unit"] != entry_unit:
                # DO NOT SUM ACROSS UNITS. Surface it; never invent a combined quantity.
                unit_conflicts.append({
                    "category_id": key[2], "structure_id": key[1], "estimate_id": key[0],
                    "units": sorted({str(entry_unit), str(l["unit"])}),
                })

        # FRAME MB-01d INT1 (RB2): a line whose own operation reads as Remove (the ONE reader, _line_operation) is the Remove side
        # too, so a Remove line typed beside its Install is reconciled as a pair - never added to it (5.15 + 5.15 = 10.31 SQ
        # was an invented surplus when the Remove carried no REMOVE source side).
        # FRAME IMPFIX23: a pair is formed only for _GROUPED_ENTRY. A component's lines each keep their own activity, so no pair note, kept
        # quantity or anomaly is made for them; and a folded row is not a removal line beside another one.
        tracked = key[2] in ACTIVITY_CATEGORIES       # FRAME OPFIX2: no Remove / partner pair is formed from source activities
        removes = [l for l in same_unit if _line_operation(l) == "REMOVE"] if key[2] in _GROUPED_ENTRY else []
        others = [l for l in same_unit if l not in removes]
        if not others:                                # FRAME IMPFIX19: removal only - added like any other lines, with no pair, note or flag
            removes, others = [], list(same_unit)

        entry: dict[str, Any] = {
            "unit": entry_unit, "structure_id": key[1], "estimate_id": key[0],
            "merged_line_count": len(same_unit),
        }
        if with_audit:
            entry["op"] = grp[0]["op"]
            entry["source_lines"] = [s for l in same_unit for s in list(l.get("source_lines", []))]
            for _k in ("reason", "source_text"):        # FRAME MB-01d INT2: the carrier's own exclusion words, first one entered
                _v = next((l[_k] for l in same_unit if l.get(_k)), None)
                if _v is not None:
                    entry[_k] = _v
            entry["exclusion_lines"] = _exclusion_lines(grp)   # FRAME MB-01d INT3: every line, every unit, each on its own

        # v75: does this category carry MORE THAN ONE carrier operation (e.g. Detach & Reset PLUS new
        # material)? If so, keep each operation separate — collapsing them to one number is the field
        # bug. A single operation falls through to the EXISTING path below, unchanged, so every existing
        # single-operation report stays byte-identical.
        operations = _operations_of(key[2], same_unit)
        # FRAME RB2: the operation travels with the entry into every view. None = more than one (see `operations`).
        stated = {o["op"] for o in operations} or ({UNKNOWN_OP} if tracked else {_line_operation(l) for l in same_unit})
        entry["carrier_operation"] = next(iter(stated)) if len(stated) == 1 and len(operations) < 2 else None
        if len(same_unit) != len(grp):               # FRAME RB2: lines in another unit stay with the entry, never added to it
            entry["other_unit_operations"] = [
                dict(o, unit=u) for u in sorted({l["unit"] for l in grp if l["unit"] != entry_unit})
                for o in _operations_of(key[2], [l for l in grp if l["unit"] == u])]
        # FRAME MB-01d INT3: every line as entered. FRAME MB-01d INT4: kept for EVERY bucket, so a grouping across categories
        # (the ridge / hip cap fold) has the evidence of a category entered as one explicit line too.
        _el = _entered_lines([_settled_line(l) for l in grp] if key[2] in _GROUPED_ENTRY else _named_rows(grp)) if not tracked else sorted(   # FRAME OPFIX2: the source activities, with their own identity
            ({"op": s["op"], "qty": s["qty"], "unit": s["unit"], "line": s["line"], **_entry_record(l, s)} for l in grp for s in _activity_sources(l)),
            key=lambda s: (s["unit"], _op_rank(s["op"]), s["qty"], str(s["line"])))
        entry["entered_lines"] = _el
        _at = _activity_totals(grp) if tracked and not with_audit else None
        if _at:                                      # FRAME OPFIX1: from the source lines, never from a grouping
            entry["activity_totals"] = _at
        _pair = _entered_unequal_pair([_settled_line(l) for l in same_unit]) if len(operations) > 1 and key[2] in _GROUPED_ENTRY else None
        if _pair:                                    # FRAME MB-01d INT2: the partition is inferred; the sides as entered
            entry["inferred_partition"] = True
            entry["entered_sides"] = [{"side": "REMOVE", "qty": _pair[0]}, {"side": "INSTALL", "qty": _pair[1]}]
            for _r in _el:                           # FRAME MB-01d INT4: the uncertainty is these sides' alone
                if _r.get("pair_side"):
                    _r["unconfirmed"] = True
        if len(operations) > 1:
            entry["operations"] = operations
            entry["qty"] = operations[0]["qty"]          # legacy fallback; multi-op readers use operations
            entry["rr_ambiguous"] = True                 # mixed operations -> surface on page 3 for review
            merged[key] = entry
            continue

        if not removes:
            # GENUINE duplicate (or a single line, or removals alone): SUM. v59 behaviour, must not regress.
            entry["qty"] = round(sum(float(l["qty"]) for l in same_unit), 4)
            if tracked and operations:               # FRAME OPFIX2: the one source activity's own quantity
                entry["qty"] = operations[0]["qty"]
        else:
            # R&R PAIR: delegate the keep-which-quantity decision to the ONE shared authority. The
            # non-Remove partner IS the Replace side (structural, not verb-based); consolidate_RR then
            # keeps it and flags only when a Remove exceeds its Replace (a real anomaly, surfaced).
            sides = ([{"side": "REMOVE", "qty": float(l["qty"])} for l in removes]
                     + [{"side": "REPLACE", "qty": float(l["qty"])} for l in others])
            kept, mismatch = consolidate_RR(sides)
            entry["qty"] = operations[0]["qty"] if operations else round(float(kept), 4) if kept is not None else 0.0      # FRAME IMPFIX23
            entry["rr_pair"] = True
            entry["pair_note"] = RR_PAIR_NOTE
            entry["removed_qty"] = round(sum(float(l["qty"]) for l in removes), 4)
            if not (len(removes) == 1 and len(others) == 1):
                # Not the clean 1-Remove + 1-partner shape. consolidate_RR still keeps a Replace side
                # deterministically and never sums a Remove, but the shape is unusual — surface it.
                entry["rr_ambiguous"] = True
            if mismatch and entry["carrier_operation"] != UNKNOWN_OP:
                # Remove exceeded Replace (or Remove-only). Do NOT silently pick the larger — flag it.
                entry["rr_anomaly"] = True

        merged[key] = entry

    per_structure: dict[str, list[dict[str, Any]]] = {}
    for key in order:
        entry = merged[key]
        per_structure.setdefault(entry["structure_id"], []).append({"category_id": key[2], **entry})

    # A category is only a genuine "duplicate" worth surfacing when the SAME category appears under
    # MORE THAN ONE STRUCTURE. Within one structure it was merged, which is the correct answer and
    # needs no flag. Across structures it is not a duplicate either — it is two structures — so this
    # is reported for transparency and NEVER used to gate.
    by_category: dict[str, set[str]] = {}
    for key in order:
        by_category.setdefault(key[2], set()).add(key[1])
    multi_structure = sorted(c for c, s in by_category.items() if len(s) > 1)

    keyed: dict[str, dict[str, Any]] = {}
    for key in order:
        keyed.setdefault(key[2], {k: v for k, v in merged[key].items()})
    return keyed, multi_structure, unit_conflicts, per_structure


def _keyed_quantity(lines: Iterable[Mapping[str, Any]]):
    return _combine_by_structure(lines, with_audit=False)


def _keyed_audit(lines: Iterable[Mapping[str, Any]]):
    return _combine_by_structure(lines, with_audit=True)


def _estimate_entries(collections: Mapping[str, list[dict[str, Any]]]) -> list[dict[str, str]]:
    seen: dict[str, dict[str, str]] = {}
    for lines in collections.values():
        for line in lines:
            estimate_id = line.get("estimate_id") or "manual_1"
            seen.setdefault(estimate_id, {"estimate_id": estimate_id, "estimate_name": estimate_id})
    return [seen[key] for key in sorted(seen)]


def _select_in_scope_structure(structures: list[str],
                               verified_claim_info: Optional[Mapping[str, Any]]) -> Optional[str]:
    """WHICH structure label the keyed views represent: the only one, or the one the caller asserts
    (verified_claim_info['roof_structure_id']). Otherwise None.

    FRAME IMPFIX1: NEVER GUESSED. With several labels and no assertion the keyed views stay empty and every line stays in
    per_structure and the raw *_lines. There is no preferred name, first or alphabetical fallback: this module does not know the
    measured buildings. comparison_caller does; it assigns each line to a building, or withholds the comparison."""
    if len(structures) == 1:
        return structures[0]
    asserted = _header_value(verified_claim_info, "roof_structure_id")
    if asserted and str(asserted) in structures:
        return str(asserted)
    return None


def _restrict_to_structure(per_structure: Mapping[str, list[Mapping[str, Any]]],
                           structure_id: str, *, with_audit: bool) -> dict[str, dict[str, Any]]:
    """The keyed view narrowed to the one structure that has a required side."""
    keyed: dict[str, dict[str, Any]] = {}
    for entry in per_structure.get(structure_id, ()):  # type: ignore[union-attr]
        item = {"qty": entry["qty"], "unit": entry["unit"],
                "structure_id": entry["structure_id"], "estimate_id": entry["estimate_id"],
                "merged_line_count": entry["merged_line_count"]}
        # Carry R&R-pair metadata AND the v75 multi-operation split so both stay intact after narrowing
        # to one structure. v76 DEFECT 6: `operations` was omitted here, so any estimate with a second
        # structure silently collapsed a category's operation split back to one number — the same bug
        # v75 fixed, reappearing on the multi-structure path. ONE AUTHORITY: this narrowing must preserve
        # exactly what _combine_by_structure (via _partition_operations) produced.
        for opt in ("rr_pair", "pair_note", "removed_qty", "rr_ambiguous", "rr_anomaly", "operations",
                    "carrier_operation", "other_unit_operations",   # FRAME RB2: else every per-building view loses the carrier's operation
                    "inferred_partition", "entered_sides",          # FRAME MB-01d INT2: and the sides the carrier entered
                    "entered_lines",                               # FRAME MB-01d INT3: and every line as entered
                    "activity_totals"):                            # FRAME OPFIX1: this building's own, never another's
            if opt in entry:
                item[opt] = (list(entry[opt]) if opt == "operations"
                             else [dict(x) for x in entry[opt]] if opt in ("entered_sides", "entered_lines") else entry[opt])
        if with_audit:
            item["op"] = entry.get("op")
            item["source_lines"] = list(entry.get("source_lines", []))
            for _k in ("reason", "source_text"):          # FRAME MB-01d INT2: carried through the per-building narrowing
                if _k in entry:
                    item[_k] = entry[_k]
            if "exclusion_lines" in entry:                # FRAME MB-01d INT3
                item["exclusion_lines"] = [dict(x) for x in entry["exclusion_lines"]]
        keyed.setdefault(str(entry["category_id"]), item)
    return keyed


# =============================================================================================
# FRAME IMPFIX1 — WHICH MEASURED BUILDING DOES EACH CARRIER LINE BELONG TO?
# =============================================================================================
# `structure_id` is a building of the MEASUREMENT (a ROOF id), or "roof" when the row names none. `source_structure` is the
# estimate's own heading: evidence, never a building. `structure_basis` is "USER" when a person confirmed the building.
#   SEVERAL measured buildings -> every line needs a measured id AND a confirmation (Owner decision 1).
#   ONE measured building      -> a line with no heading belongs to it; a line under another heading needs a confirmation (Owner decision 2).
# The measured buildings come from the caller (Module 2's own inventory), never from the scoped subset and never from the rows.
# FRAME IMPFIX2 (Owner decisions 1-3, confirmed): names, order, ids and area are hints; only a confirmation assigns. A row the user
# put OUTSIDE THIS ANALYSIS (a structure that was not measured) is neither non-roof, nor carrier-excluded, nor unresolved: it is
# set apart by name before anything is keyed, and it enters no quantity, count, agreement or absence.
OUTSIDE_ANALYSIS = "OUTSIDE_ANALYSIS"
# FRAME IMPFIX5 (F05): page 3's own record that a supplied estimate was reviewed line by line and none of its lines applies to this roof
# repair. It is never inferred: no rows, only excluded rows, an unread estimate or a failed read are NOT this record.
REVIEWED_NO_APPLICABLE_ROOFING = "REVIEWED_NO_APPLICABLE_ROOFING"
# FRAME IMPFIX6 (R07): the user chose, after being told, to report the required scope beside an estimate that could not be compared. It says
# only that, and why; it is never a review and never "no estimate".
ESTIMATE_NOT_COMPARED = "ESTIMATE_NOT_COMPARED"
ESTIMATE_NOT_COMPARED_REASONS = ("NO_TEXT", "NO_LINES", "LINES_REMOVED")
# FRAME IMPFIX7 (M3): lines are compared, but the supplied estimate may hold more than was read or listed. A record beside the lines, saying
# only why. It changes no line, quantity or result; no estimate, or a complete reading, has no such record.
ESTIMATE_READ_LIMIT = "ESTIMATE_READ_LIMIT"
ESTIMATE_READ_LIMIT_REASONS = ("NOT_READ", "LINES_NOT_LISTED", "PARTLY_READ", "NOT_RECORDED")
UNNAMED_BUILDING = "roof"
BUILDING_CONFIRMED = "USER"
_COMPARED_COLLECTIONS = ("approved_lines", "excluded_lines", "unmapped_lines")


def _compared_lines(summary: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [l for name in _COMPARED_COLLECTIONS for l in (summary.get(name) or ()) if isinstance(l, Mapping)]


def _outside_record(row: Mapping[str, Any]) -> dict[str, Any]:
    """FRAME IMPFIX2: one line the user put outside this analysis: the confirmed structure name and which line it was. No quantity."""
    name = row.get("outside_name")
    return {"name": " ".join(name.split()) if isinstance(name, str) else "",
            "assigned": bool(row.get("structure_basis")),
            "line": row.get("source_line") if isinstance(row.get("source_line"), str) else None,
            "roof_inventory": row.get("roof_inventory") if isinstance(row.get("roof_inventory"), str) else None,
            "source_ids": [str(x) for x in row["source_ids"]] if isinstance(row.get("source_ids"), (list, tuple)) else []}


def building_labels(ids: Iterable[Any]) -> dict[str, str]:
    """FRAME IMPFIX6 — THE ONE PLACE A MEASURED BUILDING GETS ITS WORDS FOR THE REPORT. {id: label} over EVERY building of the
    measurement, scoped or not, so an included and an excluded building can never share a label and a label never moves when the scope
    changes. "Building A", "Building B" … say only that they are different buildings: nothing about which is the house, taken from no
    size, facet count or heading. Letters follow the measurement's own ids (trailing number, then text), so page 3 can show the same
    letter beside the id. There is no estimator-confirmed name for a measured building in the claim yet; when there is one it belongs
    here, after the language guard. One building needs no label (""). Facets the measurement puts in no named building are named so."""
    every = sorted({str(i or "") for i in ids}, key=_building_order)
    if len(every) < 2:
        return {i: "" for i in every}
    named = [i for i in every if i]
    out = {i: "Building " + _letters(n) for n, i in enumerate(named)}
    if len(named) < len(every):
        out[""] = "Roof area in no named building"
    return out


def _building_order(sid: str):
    m = re.search(r"([0-9]{1,15})$", sid)
    return (0, int(m.group(1)), sid) if m else (1, 0, sid)


def _letters(n: int) -> str:
    out = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def _not_compared_record(row: Mapping[str, Any]) -> dict[str, Any]:
    if row.get("reason") not in ESTIMATE_NOT_COMPARED_REASONS:
        raise ValueError("the record of an estimate that was not compared gives no known reason")
    return {"reason": row["reason"]}


def _read_limit_record(row: Mapping[str, Any]) -> str:
    if row.get("reason") not in ESTIMATE_READ_LIMIT_REASONS:
        raise ValueError("the record of an estimate that was not fully read or listed gives no known reason")
    return row["reason"]


def _review_record(row: Mapping[str, Any]) -> dict[str, Any]:
    """FRAME IMPFIX5 (F05): how many lines were reviewed and on which measurement. No quantity, category or reason."""
    n = row.get("reviewed_lines")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("the estimate review names no reviewed lines, so it establishes nothing")
    return {"lines": n, "line": None, "source_ids": [], "measurement_id": row.get("measurement_id"),            # IMPFIX6: checked below
            "roof_inventory": row.get("roof_inventory") if isinstance(row.get("roof_inventory"), str) else None}


_MEASUREMENT_ID = re.compile(r"sha256:[0-9a-f]{64}")


def measurement_conflict(rows: Iterable[Mapping[str, Any]], record_id: Any) -> Optional[str]:
    """FRAME IMPFIX6: were these rows confirmed on another measurement than record_id? record_id is the project's own identity of the
    measurement text (project_config source.record_id). Two roofs with the same building ids and facet counts have different ones, so
    this is the exact check; `roof_inventory` is the coarse one for rows saved before it. -> "OTHER_MEASUREMENT" when a row names
    another one, "REVIEW_NOT_BOUND" when an estimate review names none, else None. Ordinary rows without one are not refused here."""
    unbound = False
    for r in rows:
        if not isinstance(r, Mapping):
            continue
        mid = r.get("measurement_id")
        if mid is not None and mid != record_id:
            return "OTHER_MEASUREMENT"
        unbound = unbound or (mid is None and r.get("disposition") == REVIEWED_NO_APPLICABLE_ROOFING)
    return "REVIEW_NOT_BOUND" if unbound else None


def carrier_lines_to_compare(summary: Mapping[str, Any]) -> bool:
    """FRAME IMPFIX5: does this summary hold any carrier line to compare? False is not a finding about the estimate.
    FRAME IMPFIX9: a held line counts: its item is then reported as held, never as absent."""
    return bool(_compared_lines(summary) or summary.get("held_lines"))


def outside_structure_names(summary: Mapping[str, Any]) -> list[str]:
    """The structures the user named as outside this analysis, each once (letter case does not make a second one)."""
    seen: dict[str, str] = {}
    for r in summary.get("outside_analysis") or ():
        if r["name"]:
            seen.setdefault(r["name"].casefold(), r["name"])
    return sorted(seen.values(), key=str.casefold)


def building_assignment_problems(summary: Mapping[str, Any], buildings: list[str],
                                 inventory: Optional[Mapping[str, int]] = None) -> list[dict[str, Any]]:
    """Every compared carrier line that cannot be attributed to one measured building: [{reason, label, structure_id,
    category_id, line}]. Empty = every line is attributable. Decides nothing else and changes nothing.
    FRAME IMPFIX2: inventory is {building id: facet count} from the measurement. Without it the buildings are not known: only a
    line confirmed to a building in `buildings`, or an unheaded line on one unnamed roof, is attributable."""
    out: list[dict[str, Any]] = []
    outside = summary.get("outside_analysis") or ()
    named = {str(b).casefold() for b in buildings if b} | {l.casefold() for l in building_labels(buildings).values() if l}   # IMPFIX6
    for r in outside:
        why = ("OUTSIDE_STRUCTURE_NOT_NAMED" if not r["name"] else
               "OUTSIDE_STRUCTURE_IS_MEASURED" if r["name"].casefold() in named else
               "OUTSIDE_AND_ASSIGNED" if r["assigned"] else None)
        if why:
            out.append({"reason": why, "label": r["name"] or None, "structure_id": None, "category_id": None, "line": r["line"]})
    counted: set = set()
    review = summary.get("reviewed_outside_scope")
    for l in [*_compared_lines(summary), *(summary.get("held_lines") or ()), *outside, *([review] if review else [])]:      # IMPFIX5 / IMPFIX9
        ids = l.get("source_ids") or ()
        if any(x in counted for x in ids) or len(set(ids)) != len(ids):
            out.append({"reason": "ESTIMATE_LINE_USED_TWICE", "label": l.get("source_structure"), "structure_id": l.get("structure_id"),
                        "category_id": l.get("category_id"), "line": l.get("source_line") or l.get("line")})
        counted.update(ids)
        stamp = l.get("roof_inventory")
        if stamp is not None and inventory is not None and not _same_inventory(stamp, inventory):
            out.append({"reason": "CONFIRMED_ON_ANOTHER_MEASUREMENT", "label": l.get("source_structure"),
                        "structure_id": l.get("structure_id"), "category_id": l.get("category_id"),
                        "line": l.get("source_line") or l.get("line")})
    several = len(buildings) > 1
    sole = "" if several or not buildings else str(buildings[0])
    lines = _compared_lines(summary)
    if several and not lines and any(summary.get(k) for k in ("approved", "excluded", "unmapped")):
        return [{"reason": "NO_LINE_RECORD", "label": None, "structure_id": None, "category_id": None, "line": None}]
    for l in lines:
        sid = str(l.get("structure_id") or UNNAMED_BUILDING)
        heading = str(l.get("source_structure") or "")
        confirmed = l.get("structure_basis") == BUILDING_CONFIRMED
        why = None
        if inventory is None and not (confirmed and sid in buildings) and not (
                buildings == [""] and sid == UNNAMED_BUILDING and not heading):
            why = "MEASURED_BUILDINGS_NOT_KNOWN"                      # FRAME IMPFIX2: missing identity never becomes "the only one"
        elif several:
            if sid not in buildings:
                why = "NO_BUILDING" if sid == UNNAMED_BUILDING else "NOT_A_MEASURED_BUILDING"
            elif not confirmed:
                why = "BUILDING_NOT_CONFIRMED"
        elif sid not in (UNNAMED_BUILDING, sole):
            why = "NOT_A_MEASURED_BUILDING"
        elif heading and heading != sole and not confirmed:
            why = "HEADING_NOT_CONFIRMED"
        elif l.get("section_uncertain") and not confirmed:
            why = "SECTION_NOT_SETTLED"                               # FRAME IMPFIX9 (A5): numbering starts again under the same heading
        elif outside and not heading and not confirmed and l.get("line_origin") != "HAND":
            why = "OTHER_STRUCTURES_NAMED"                            # FRAME IMPFIX2: an unheaded line is no longer unambiguous
        if why:
            out.append({"reason": why, "label": heading or (None if sid == UNNAMED_BUILDING else sid), "structure_id": sid,
                        "category_id": l.get("category_id"), "line": l.get("source_line")})
    return out


def _same_inventory(stamp: str, inventory: Mapping[str, int]) -> bool:
    """Is page 3's record of the measurement ([[building id, facet count], ...] as JSON) this measurement's own inventory?"""
    import json
    try:
        return {str(k): int(v) for k, v in json.loads(stamp)} == {str(k): int(v) for k, v in inventory.items()}
    except (TypeError, ValueError):
        return False


def carrier_summary_on_one_building(summary: Mapping[str, Any], building: str) -> Mapping[str, Any]:
    """The summary with every line on the ONE measured building. Unchanged (the same object) when the lines already share one
    label, so an ordinary single-building claim is exactly as before. Call only after building_assignment_problems is empty."""
    if len(summary.get("structures") or ()) <= 1:
        return summary
    sid = str(building or UNNAMED_BUILDING)
    lines = {name: [dict(l, structure_id=sid) for l in (summary.get(name) or ())] for name in _COLLECTION_TO_KEYED}
    approved, _d1, u1, p1 = _keyed_quantity(lines["approved_lines"])
    excluded, _d2, u2, p2 = _keyed_audit(lines["excluded_lines"])
    unmapped, _d3, u3, p3 = _keyed_audit(lines["unmapped_lines"])
    out_of_scope, _d4, u4, p4 = _keyed_audit(lines["out_of_scope_lines"])
    conflicts = u1 + u2 + u3 + u4
    flags = [f for f in (summary.get("flags") or ())
             if f not in ("carrier_building_assignment_required", "structures_out_of_scope_acknowledged",
                          "category_present_in_multiple_structures", "comparison_unit_conflict")]
    if conflicts:
        flags.append("comparison_unit_conflict")
    out = dict(summary, **lines)
    out.update(approved=approved, excluded=excluded, unmapped=unmapped, out_of_scope=out_of_scope,
               per_structure={"approved": p1, "excluded": p2, "unmapped": p3, "out_of_scope": p4},
               structures=[sid], in_scope_structure=sid, out_of_scope_structures=[], flags=flags,
               unit_conflicts=conflicts, duplicate_comparison_categories=[])
    if "pipe_jack_evidence" in summary:
        out["pipe_jack_evidence"] = [dict(x, structure_id=sid) for x in (summary.get("pipe_jack_evidence") or ())]
    return out


def carrier_summary_for_building(summary: Mapping[str, Any], building: Optional[str]) -> Mapping[str, Any]:
    """The summary whose keyed views hold ONE building's own lines and no other's (none at all for building=None)."""
    ps = summary.get("per_structure") or {}

    def view(name, audit):
        return _restrict_to_structure(ps.get(name) or {}, building, with_audit=audit) if building is not None else {}
    return dict(summary, approved=view("approved", False), excluded=view("excluded", True), unmapped=view("unmapped", True),
                out_of_scope=view("out_of_scope", True), in_scope_structure=building)


def buildings_outside_scope(summary: Mapping[str, Any], scoped: Iterable[str]) -> list[str]:
    """Measured buildings the user assigned carrier lines to but did not scope. Their lines enter no comparison; the report names
    the building once and lists nothing (FRAME IMPFIX2, Owner decision 3).
    FRAME IMPFIX6: the IDS again. The report's words for them are building_labels, the same as for the buildings in scope."""
    inside = {str(s) for s in scoped}
    return sorted({str(l.get("structure_id") or UNNAMED_BUILDING) for l in _compared_lines(summary)} - inside)


def shake_acknowledged_in_scope(summary: Mapping[str, Any], scoped: Iterable[str]) -> bool:
    """FRAME IMPFIX2: is the estimate-level wood-shake acknowledgment carried by a line on a building in this scope?"""
    ps = (summary.get("per_structure") or {}).get("approved") or {}
    return _wood_shake_field_approved({x["category_id"] for s in scoped for x in (ps.get(str(s)) or ())})


def _wood_shake_field_approved(approved):
    """FRAME WS01: did the carrier approve the WOOD-SHAKE package's own field category? False when that package is
    not registered (it then has no field category to approve), never inferred from another system's covering."""
    try:
        return field_category_id("wood_shake") in approved
    except RegistryWiringError:
        return False


def _haul_off_gaps(descriptions, compared_lines, *, separate):
    """v74 PART 1/3 — the ONE conditional debris rule, driven by the TEAR-OFF LINE'S OWN WORDING
    (Joseph, binding). SILENCE IS NEVER EVIDENCE OF A GAP: a tear-off line that says nothing about haul-off, or includes it,
    leads to no statement. Claiming a gap the carrier funded inside the line item is the failure class this project has
    spent the most builds eliminating.

    FRAME IMPFIX6 (D2) — WHOSE TEAR-OFF, AND WHOSE DEBRIS. -> {building id, or "" for the one building: statement}, usually {}.
    An entry is {"text", "applies", "structure"}, the wording exactly as entered. It can show a gap only when all of this is known:
      * applies is True: a line compared for this repair (False = not roof or outside this analysis; None = not known);
      * its building: on a measurement with several, `structure` names one that a compared line here is confirmed to; with one, none
        is named, every compared line is on it, and nothing was set outside this analysis (`separate`);
      * its own words exclude haul-off.
    ANY debris or disposal wording, whatever it applies to, ends in no statement at all. A line for this roof covers it; one for something
    else, or for nobody knows what, may or may not, and then nothing can be said. No statement is not a statement that debris is covered:
    this function never says so. A plain string (older saves, other callers) says neither what it applies to nor where: it can only
    silence, never show a gap."""
    entries = [d if isinstance(d, Mapping) else {"text": d} for d in (descriptions or ())]
    if any(_DEBRIS_LINE.search(str(d.get("text") or "")) for d in entries):
        return {}
    confirmed = {str(l.get("structure_id")) for l in compared_lines if l.get("structure_basis") == BUILDING_CONFIRMED}
    one_building = bool(compared_lines) and not separate and len({str(l.get("structure_id") or UNNAMED_BUILDING) for l in compared_lines}) == 1
    out: dict[str, str] = {}
    for d in entries:
        text, sid = str(d.get("text") or ""), d.get("structure")
        known = one_building if sid is None else (isinstance(sid, str) and sid in confirmed)
        if d.get("applies") is True and known and _ROOF_TEAROFF_LINE.search(text) and _EXPLICIT_NO_HAUL.search(text):
            # FRAME IMPFIX5 (O1): said of the lines reviewed, not of the whole document, and with no word about funding
            out[sid or ""] = ("A roof tear-off line for this repair is written without haul-off (\u201cno haul off\u201d), and no debris "
                              "disposal line was found among the carrier lines reviewed. The removed roof covering produces debris that "
                              "must be hauled and disposed of.")
    return out


# The roof-covering removal line: a tear-off / removal of shakes, shingles, wood or the roof itself
# (or Xactimate's tear-off code RFG ARMV). Its own wording is what decides haul-off status.
_ROOF_TEAROFF_LINE = re.compile(
    r"(?:tear[\s-]*off|\bremov(?:e|al)\b).{0,60}(?:shake|shingle|wood|roof|comp)"
    r"|(?:shake|shingle|wood|comp).{0,40}(?:tear[\s-]*off)"
    r"|\brfg\s*armv", re.I)
# EXPLICIT exclusion only — a literal "(no haul off)" / "without haul" / "less haul". Nothing implicit.
_EXPLICIT_NO_HAUL = re.compile(r"\bno\s*haul|without\s*haul|w/?o\s*haul|less\s*haul|excl\w*\s*haul", re.I)
# A standalone debris / disposal line (NOT the tear-off's own "(no haul off)" wording, which carries no
# "debris"/"dumpster"/"dump fee").
_DEBRIS_LINE = re.compile(r"dumpster|debris|dump\s*fee|debris\s*disposal", re.I)


def mixed_operation_categories(rows):
    """v75: which categories the user's carrier rows resolve to MORE THAN ONE operation on — i.e. the
    engine cannot read them as a single pair and will split them (Detach & Reset vs new material). The
    page-3 confirmation surfaces these so the user sees the ambiguity BEFORE the report is delivered,
    instead of discovering a lost operation afterward. One authority: the same _partition_operations
    the approved side uses. Returns a list of {category_id, structure_id, operations:[{op,qty}]}."""
    from collections import defaultdict
    buckets: dict = defaultdict(list)
    for r in (rows or []):
        cat = (r.get("category_id") if isinstance(r, dict) else None)
        if not cat or r.get("disposition") == OUTSIDE_ANALYSIS or r.get("contribution_hold"):       # FRAME IMPFIX2 / IMPFIX9
            continue
        struct = r.get("structure_id") or "roof"
        buckets[(struct, cat)].append(r)
    out = []
    for (struct, cat), lines in buckets.items():
        grouped = cat in _GROUPED_ENTRY
        rows_ = [x for l in lines for x in (_source_rows(l) if cat not in _NO_COMPONENT else [l])]
        apart = cat not in _NO_COMPONENT and _takes_off_apart(rows_)
        ops = _operations_of(cat, lines)
        # FRAME IMPFIX9 (A2, A3): and what the report will hold for these lines, so page 3 can say it first
        reuse = _reuse_groups(cat, lines)                         # FRAME IMPFIX16
        held = [w for w in (_pairing_hold(lines) if grouped else None, _metal_hold(cat, lines), REUSE_REVIEW if reuse else None,
                            JOINED_CORRECTED if any("joined_open" in x for x in rows_) else None) if w]
        # FRAME IMPFIX15 / IMPFIX17: an activity that is only suggested is listed as not established, never as the operation it was read as
        unsettled = (_keeps_activity_evidence(cat) or apart) and [x for x in rows_ if _operation_evidence(x) not in _ESTABLISHED]
        if unsettled:
            sums: dict = {}
            for x in rows_:
                sums.setdefault(UNKNOWN_OP if any(x is u for u in unsettled) else _line_operation(x), []).append(x.get("qty") or 0)
            ops = [{"op": op, "qty": round(exact_total(sums[op]), 4)} for op in sorted(sums, key=_op_rank)]
        elif reuse or (_is_shake_field(cat) or apart) and all(_line_operation(x) in _REMOVAL_OPS | _REPLACEMENT_OPS for x in rows_):
            ops = []                                             # each line keeps its own activity; nothing else to warn about
        if len(ops) > 1 or held or unsettled:
            out.append({"category_id": cat, "structure_id": struct, "operations": ops, **({"held": held} if held else {})})
    return out


def build_carrier_summary_from_manual_entry(
    manual_rows: Iterable[Mapping[str, Any]],
    verified_claim_info: Optional[Mapping[str, Any]] = None,
    pipe_jack_scope: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Build a confirmed carrier_scope_summary from user-confirmed rows.

    The rows are the confirmed output of the Page-3 carrier-scope review table.
    They may have been typed manually or prefilled by another detector/parser and
    then confirmed by the user. This function performs validation and contract
    shaping only; it does not parse documents or infer scope.
    """
    # FRAME v106.4: BRIDGE 4 RETIRED HERE — membership, no package picked. The ONE question this resolution
    # answers is at the single use site below: "did the carrier approve a FIELD-COVERING line?" A carrier row
    # genuinely has no roof system, so asking WHICH package's field covering was always the wrong question;
    # the right one is whether the approved rows contain ANY registered system's field covering. That needs
    # no package and is correct at any count. Exactly the retirement v104e made at the four comparison sites
    # ("is this category a field covering?" needs no package), and it is why `sole_category_package` is no
    # longer imported here. (Was v104c: field_category_id(sole_category_package(...)), which raised the
    # moment a second package registered — measured on five gates.)
    _field_ids = frozenset(field_category_ids())
    if manual_rows is None:
        raise ValueError("manual_rows must be an iterable of row dictionaries")

    collections = {name: [] for name in _COLLECTION_TO_KEYED}
    _rows_in, _lines_in = [], []          # FRAME AP-04b r1b: index-for-index, for the pipe-jack evidence below
    _outside: list[dict[str, Any]] = []   # FRAME IMPFIX2
    _review: Optional[dict[str, Any]] = None                          # FRAME IMPFIX5 (F05)
    _not_compared: Optional[dict[str, Any]] = None                    # FRAME IMPFIX6 (R07)
    _read_limit: Optional[str] = None                                 # FRAME IMPFIX7 (M3)
    _held: list[dict[str, Any]] = []                                  # FRAME IMPFIX9: read, but not settled; in no collection or total
    for i, row in enumerate(manual_rows):
        if not isinstance(row, Mapping):
            raise ValueError(f"manual_rows[{i}] must be a mapping")
        _mid = row.get("measurement_id")                              # FRAME IMPFIX6: absent, or exactly the form the project uses
        if _mid is not None and not (isinstance(_mid, str) and _MEASUREMENT_ID.fullmatch(_mid)):
            raise ValueError(f"manual_rows[{i}].measurement_id is malformed")
        if row.get("disposition") == OUTSIDE_ANALYSIS:                # FRAME IMPFIX2: set apart by name; never keyed or counted
            _outside.append(_outside_record(row))
            continue
        if row.get("disposition") == REVIEWED_NO_APPLICABLE_ROOFING:   # FRAME IMPFIX5 (F05): a record of the review, never a line
            if _review is not None:
                raise ValueError("the estimate review is recorded more than once")
            _review = _review_record(row)
            continue
        if row.get("disposition") == ESTIMATE_NOT_COMPARED:           # FRAME IMPFIX6 (R07): a record, never a line
            if _not_compared is not None:
                raise ValueError("the estimate is recorded as not compared more than once")
            _not_compared = _not_compared_record(row)
            continue
        if row.get("disposition") == ESTIMATE_READ_LIMIT:             # FRAME IMPFIX7 (M3): a record, never a line
            if _read_limit is not None:
                raise ValueError("the limit on what was read of the estimate is recorded more than once")
            _read_limit = _read_limit_record(row)
            continue
        if row.get("disposition") is not None and str(row["disposition"]).upper() != "IN_SCOPE":      # never read as compared
            raise ValueError(f"manual_rows[{i}].disposition unknown: {row.get('disposition')!r}")
        line = _line_from_row(row, i)
        if row.get("contribution_hold") is not None:                  # FRAME IMPFIX9 (A1, A4, A6)
            if row["contribution_hold"] not in CONTRIBUTION_HOLDS:
                raise ValueError(f"manual_rows[{i}].contribution_hold unknown: {row.get('contribution_hold')!r}")
            _held.append(dict(line, contribution_hold=row["contribution_hold"]))
            continue
        collections[_STATUS_TO_COLLECTION[row["status"]]].append(line)
        _rows_in.append(row)
        _lines_in.append(line)

    if _not_compared is not None and (_review is not None or _rows_in or _held or _outside):
        raise ValueError("the estimate is recorded as not compared, but reviewed lines were given with it")
    if _read_limit is not None and not (_rows_in or _held):                       # FRAME IMPFIX7: it says how far a comparison reaches
        raise ValueError("a limit on what was read of the estimate was given, but no line to compare")
    if _review is not None and (_rows_in or _held):                               # FRAME IMPFIX5: the two contradict each other
        raise ValueError("the estimate review says no line applies to this repair, but lines to compare were given")
    if _review is not None and _review["lines"] < len(_outside):
        raise ValueError("the estimate review covers fewer lines than were set outside this analysis")

    approved, dup_approved, uc_approved, ps_approved = _keyed_quantity(collections["approved_lines"])
    excluded, dup_excluded, uc_excluded, ps_excluded = _keyed_audit(collections["excluded_lines"])
    unmapped, dup_unmapped, uc_unmapped, ps_unmapped = _keyed_audit(collections["unmapped_lines"])
    out_of_scope, dup_out, uc_out, ps_out = _keyed_audit(collections["out_of_scope_lines"])
    multi_structure_categories = sorted(set(dup_approved + dup_excluded + dup_unmapped + dup_out))
    unit_conflicts = uc_approved + uc_excluded + uc_unmapped + uc_out

    all_lines = [line for lines in collections.values() for line in lines]
    structures = sorted({str(line.get("structure_id") or "roof") for line in all_lines}) or ["roof"]
    in_scope_structure = _select_in_scope_structure(structures, verified_claim_info)

    # THIS TOOL COMPUTES ONE ROOF FROM ONE EagleView XML. If the estimate also covers a detached
    # garage, those lines have an APPROVED side and NO REQUIRED side. Comparing them would have the
    # tool asserting a gap it cannot justify — the exact failure avoided everywhere else in this
    # project (see: non-roof items stay out of the registry permanently). So they are ACKNOWLEDGED,
    # OUT OF SCOPE: named, counted, and never given a fabricated required side.
    out_of_scope_structures = [
        {"structure_id": s,
         "line_count": sum(1 for line in all_lines if str(line.get("structure_id") or "roof") == s),
         "reason": "ACKNOWLEDGED_OUT_OF_SCOPE_STRUCTURE",
         "detail": "the roof scope is computed from one EagleView XML, which represents "
                   f"{in_scope_structure!r}; this structure has no required side and is not compared"}
        for s in structures if in_scope_structure is not None and s != in_scope_structure
    ]
    if in_scope_structure is None:
        # FRAME IMPFIX1: several labels and no assertion. No keyed view stands for any of them; every line stays in the raw
        # *_lines and in per_structure, and comparison_caller assigns them to measured buildings or withholds the comparison.
        approved, excluded, unmapped, out_of_scope = {}, {}, {}, {}
    if out_of_scope_structures:
        # Keep only the in-scope structure in the KEYED views the comparison consumes. The raw
        # *_lines below are untouched, so nothing is hidden — only the comparison is narrowed.
        approved = _restrict_to_structure(ps_approved, in_scope_structure, with_audit=False)
        excluded = _restrict_to_structure(ps_excluded, in_scope_structure, with_audit=True)
        unmapped = _restrict_to_structure(ps_unmapped, in_scope_structure, with_audit=True)
        out_of_scope = _restrict_to_structure(ps_out, in_scope_structure, with_audit=True)

    flags = []
    parser_status = "MANUAL_CONFIRMED"

    # NEEDS_CONFIRMATION MEANS MULTI-**ESTIMATE** SELECTION AND NOTHING ELSE.
    # Per the parser spec it is the one legitimate hard gate: a PDF carrying several NAMED ESTIMATES
    # where the parser must not pick which to compare against. It used to be reused for "the same
    # category appears twice in one estimate", which is an entirely normal Xactimate Remove/Additional
    # pair — a completely different condition, and the reason a routine estimate blanked the report.
    # That reuse is gone. The true multi-estimate gate is UNCHANGED and must stay.
    estimates = _estimate_entries(collections) or [{"estimate_id": "manual_1", "estimate_name": "manual_1"}]
    if len(estimates) > 1:
        flags.append("multi_estimate_selection_required")
        parser_status = "NEEDS_CONFIRMATION"

    if unit_conflicts:
        # A real conflict: same structure, same category, different units. NOT summed, NOT gated —
        # surfaced for review. Gating here would re-create the bug this build exists to fix.
        flags.append("comparison_unit_conflict")
    if out_of_scope_structures:
        flags.append("structures_out_of_scope_acknowledged")
    if in_scope_structure is None:
        flags.append("carrier_building_assignment_required")     # FRAME IMPFIX1
    if multi_structure_categories:
        # Transparency only. A category appearing under two structures is NOT a duplicate, and this
        # flag NEVER gates.
        flags.append("category_present_in_multiple_structures")

    # R&R PAIR TRANSPARENCY. When a Remove line and its partner were read as one operation, the
    # carrier wrote two lines and we show one. Surface it so an adjuster comparing documents can see
    # WHY the quantities differ from a naive sum. Never gates. Read from the compared (approved) view.
    rr_consolidations = [
        {"category_id": cat, "kept_qty": e["qty"], "removed_qty": e.get("removed_qty"),
         "pair_note": e.get("pair_note"), "anomaly": bool(e.get("rr_anomaly"))}
        for cat, e in (approved.items() if in_scope_structure is not None      # FRAME IMPFIX1: no label chosen -> each label's own
                       else [(x["category_id"], x) for xs in ps_approved.values() for x in xs]) if e.get("rr_pair")
    ]
    if rr_consolidations:
        flags.append("rr_pair_consolidated")
    if any(c["anomaly"] for c in rr_consolidations):
        # A Remove side exceeded its Replace side — surfaced, not silently resolved.
        flags.append("rr_remove_exceeds_replace")

    carrier_value = _header_value(verified_claim_info, "carrier", "MANUAL")
    property_address = _header_value(verified_claim_info, "loss_address",
                                     _header_value(verified_claim_info, "property_address", ""))
    # v72 DEFECT 3: platform detection has been built, tested, and never fired in production — the live
    # path hardcoded "MANUAL". Wire the deterministic §5.4 detector here so the activity-code argument
    # uses the RIGHT platform vocabulary: a price list -> XACTIMATE; CoreLogic/Cotality "Data Driven"
    # -> SYMBILITY; otherwise UNKNOWN (never guessed from layout — the report then says nothing
    # platform-specific rather than defaulting to Xactimate).
    platform = detect_platform(
        _header_value(verified_claim_info, "pricing_ref", ""),
        _header_value(verified_claim_info, "price_list",
                      _header_value(verified_claim_info, "xact_price_list", "")),
    )

    # FRAME IMPFIX6 (D2): with no compared line (a review, or an estimate that was not compared) this is {} by construction
    # FRAME IMPFIX7 (M3): nor is anything said when a line that was not read or listed could be the disposal line
    # FRAME IMPFIX9: or a held line could be
    _haul_gaps = {} if _read_limit is not None or _held else _haul_off_gaps(
        (verified_claim_info or {}).get("carrier_line_descriptions"),
        [l for name in _COMPARED_COLLECTIONS for l in collections[name]], separate=bool(_outside))
    summary = {
        "carrier": {"value": carrier_value, "family": carrier_value, "confidence": "USER_CONFIRMED"},
        "platform": platform,
        "parser_status": parser_status,
        "input_state": "MANUAL_ENTRY",
        "property_address": property_address,
        "mailing_trap": None,
        "structures": structures,
        "in_scope_structure": in_scope_structure,
        "out_of_scope_structures": out_of_scope_structures,
        "estimates": estimates,
        "approved": approved,
        "excluded": excluded,
        "unmapped": unmapped,
        "out_of_scope": out_of_scope,
        "approved_lines": collections["approved_lines"],
        "excluded_lines": collections["excluded_lines"],
        "unmapped_lines": collections["unmapped_lines"],
        "out_of_scope_lines": collections["out_of_scope_lines"],
        "flags": flags,
        # The KEY NAME is a frozen contract key read downstream, so it keeps its wording; what it means is
        # "the carrier acknowledged a field-covering repair", and on a mixed roof that is true if ANY
        # registered system's field covering was approved. Logged: the name is now material-specific while
        # the test is not — a rename is a contract change, not this build's.
        # FRAME WS01 (Director v2.377 seam 5): the flag is printed downstream as "the carrier estimate acknowledges
        # repair activity on a WOOD SHAKE roof surface" and "already records wood shake repair". ANY system's field
        # covering made that true for a MODBIT-only carrier line, which the carrier never wrote. It is now true only
        # when the carrier approved the wood-shake package's OWN declared field category; the key is unchanged.
        # FRAME IMPFIX1: a statement about the ESTIMATE, so it is read from every approved line, whatever building it is on.
        "acknowledged": {"wood_shake_repair": _wood_shake_field_approved(
            {x["category_id"] for xs in ps_approved.values() for x in xs})},
        # v72 DEFECT 2 (no-haul-off): stated §5 gaps derived from the carrier's own lines (not required
        # lines). Empty when none apply, so existing reports are unchanged. FRAME IMPFIX6 (D2): the one building's; see below.
        "stated_gaps": [g for sid, g in _haul_gaps.items() if not sid],
        "reference_totals": {},
        "registry_hash": registry_fingerprint(REGISTRY_28),
        # Retained key, corrected meaning. It NO LONGER means "this category appeared twice and was
        # discarded" — same-structure repeats are now SUMMED. It lists categories present under MORE
        # THAN ONE STRUCTURE, and it never gates.
        "duplicate_comparison_categories": multi_structure_categories,
        "unit_conflicts": unit_conflicts,
        "rr_consolidations": rr_consolidations,
        "per_structure": {"approved": ps_approved, "excluded": ps_excluded,
                          "unmapped": ps_unmapped, "out_of_scope": ps_out},
        "advisory": {
            "inferred_platform": None,
            "inferred_confidence": "UNKNOWN",
            "quarantined": True,
        },
    }
    # FRAME AP-04b r1b (C1): the page-3 pipe-jack size assertions, checked HERE against the confirmed page-2 facts
    # the caller is building from (`pipe_jack_scope`, pipe_jack_size_verification.scope_facts). One record per
    # approved PIPE_JACK_FLASH line; a size counts only when the assertion is complete and its binding is current.
    # Added only when a caller passes the facts or a row carries the keys, so every other summary is byte-identical;
    # without facts every assertion reads NO_SCOPE_FACTS — unverified (fail closed). The keyed views above, the merge
    # and every other key are untouched.
    if _held:
        summary["held_lines"] = _held                 # FRAME IMPFIX9: present only when a line is held; comparison_holds reads it
        if not summary["acknowledged"]["wood_shake_repair"] and _wood_shake_field_approved({l["category_id"] for l in _held}):
            del summary["acknowledged"]["wood_shake_repair"]            # a held line could be it: neither stated nor denied
    if any(_haul_gaps):
        # by building id, for a measurement with several: only the caller that knows the scope may state one (module3_caller)
        summary["stated_gaps_by_building"] = {sid: g for sid, g in sorted(_haul_gaps.items()) if sid}
    if _outside:
        summary["outside_analysis"] = _outside        # FRAME IMPFIX2: present only when page 3 put a line outside this analysis
    if _review is not None:
        # FRAME IMPFIX5 (F05): `acknowledged` is what the report path already carries, whole, from this summary to the renderer
        # (module3_caller._project_css, render engine section 2). The renderer then states the required scope and no comparison.
        summary["reviewed_outside_scope"] = _review
        summary["acknowledged"] = dict(summary["acknowledged"], reviewed_outside_scope=True)
    if _not_compared is not None:                                     # FRAME IMPFIX6 (R07): by the same route as the review
        summary["estimate_not_compared"] = _not_compared
        summary["acknowledged"] = dict(summary["acknowledged"], estimate_not_compared=_not_compared["reason"])
    if _read_limit is not None:                                       # FRAME IMPFIX7 (M3): by the same route again
        summary["acknowledged"] = dict(summary["acknowledged"], estimate_read_limit=_read_limit)
    if pipe_jack_scope is not None or any(k in r for r in _rows_in for k in _pjsv.ROW_KEYS):
        summary["pipe_jack_evidence"] = _pjsv.evidence_records(_rows_in, [_settled_line(l) for l in _lines_in], pipe_jack_scope)   # IMPFIX23
    return summary
