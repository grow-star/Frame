
""






















from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

VIEW_W = 760.0
VIEW_H = 520.0
PAD = 18.0

FACET_FILL = "#f4f6f8"
FACET_STROKE = "#b9c2cd"
AFFECTED_FILL = "#e4606a"
AFFECTED_STROKE = "#b8323d"


REPLACED_FILL = "#7a5cc0"
REPLACED_STROKE = "#5b3fa8"
VALLEY_STROKE = "#33485e"
TRANSITION_STROKE = "#6b5b95"


def _all_points(layout: Mapping[str, Any]) -> list:
    pts: list = []
    for facet in layout.get("facets", []) or []:
        for p in (facet.get("polygon") or []):
            pts.append((float(p[0]), float(p[1])))
    return pts


def _projector(layout: Mapping[str, Any]):
    ""




    pts = _all_points(layout)
    if not pts:
        return (lambda xy: (0.0, 0.0)), 1.0
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)
    span_x = max(maxx - minx, 1e-9)
    span_y = max(maxy - miny, 1e-9)
    scale = min((VIEW_W - 2 * PAD) / span_x, (VIEW_H - 2 * PAD) / span_y)
    off_x = (VIEW_W - span_x * scale) / 2.0
    off_y = (VIEW_H - span_y * scale) / 2.0

    def project(xy):
        x = (float(xy[0]) - minx) * scale + off_x
        y = VIEW_H - ((float(xy[1]) - miny) * scale + off_y)     
        return (x, y)

    return project, scale


def _points_attr(ring: Sequence[Sequence[float]], project) -> str:
    return " ".join(f"{project(p)[0]:.2f},{project(p)[1]:.2f}" for p in ring)


def build_report_diagram_svg(layout: Optional[Mapping[str, Any]],
                             diagram: Optional[Mapping[str, Any]] = None) -> str:
    ""
    if not layout or not (layout.get("facets") or []):
        return ""

    project, _scale = _projector(layout)
    parts: list = []

    
    for facet in layout.get("facets", []) or []:
        ring = facet.get("polygon") or []
        if len(ring) < 3:
            continue
        parts.append(
            f"<polygon class='rf-facet' points='{_points_attr(ring, project)}' />")

    
    
    
    affected_polys = 0
    has_replacement = False
    for event in (diagram or {}).get("events", []) or []:
        kind = event.get("kind")
        if kind == "subsumed":
            continue
        cls = "rf-replaced" if kind == "replacement" else "rf-affected"
        if kind == "replacement":
            has_replacement = True
        for ring in (event.get("affected_polygon") or []):
            if len(ring) < 3:
                continue
            parts.append(
                f"<polygon class='{cls}' points='{_points_attr(ring, project)}' />")
            affected_polys += 1

    
    
    
    for patch in (diagram or {}).get("repair_patch_clusters", []) or []:
        ring = patch.get("polygon") or []
        if len(ring) < 3:
            continue
        parts.append(f"<polygon class='rf-patch' points='{_points_attr(ring, project)}' />")
        cx = sum(project(p)[0] for p in ring) / len(ring)
        cy = sum(project(p)[1] for p in ring) / len(ring)
        label = (f"{float(patch.get('width_ft', 0)):.2f} × {float(patch.get('height_ft', 0)):.2f} ft = "
                 f"{float(patch.get('area_SF', 0)):.2f} SF combined patch ({' + '.join(str(m) for m in patch.get('members') or [])})")
        
        if patch.get("opening_hold"):
            label += "; held: an item inside it is unresolved"
        elif patch.get("net_SF") is not None and patch.get("opening_deduction_SF"):
            label += (f"; less {float(patch['opening_deduction_SF']):.2f} SF unrepaired opening = "
                      f"{float(patch['net_SF']):.2f} SF membrane")
        parts.append(f"<text class='rf-patch-label' x='{cx:.2f}' y='{cy:.2f}'>{_esc(label)}</text>")

    
    
    
    for rep in (diagram or {}).get("field_repairs", []) or []:
        for lay in rep.get("layers") or []:
            ring = lay.get("polygon") or []
            if len(ring) < 3:
                continue
            role = str(lay.get("role") or "")
            parts.append(f"<polygon class='rf-frepair rf-frepair-{_esc(role)}' points='{_points_attr(ring, project)}' />")
            if role in ("cap", "confirmed_cap", "confirmed_removal"):
                cx = sum(project(p)[0] for p in ring) / len(ring)
                cy = sum(project(p)[1] for p in ring) / len(ring)
                parts.append(f"<text class='rf-frepair-label' x='{cx:.2f}' y='{cy:.2f}'>"
                             f"{_esc(str(rep.get('id')) + ' ' + role.replace('_', ' ') + ' ' + format(float(lay.get('width_ft', 0)), '.2f') + ' × ' + format(float(lay.get('height_ft', 0)), '.2f') + ' ft')}</text>")

    
    for valley in layout.get("valleys", []) or []:
        line = valley.get("line") or []
        if len(line) < 2:
            continue
        a, b = project(line[0]), project(line[1])
        parts.append(f"<line class='rf-valley' x1='{a[0]:.2f}' y1='{a[1]:.2f}' "
                     f"x2='{b[0]:.2f}' y2='{b[1]:.2f}' />")
    for transition in layout.get("transitions", []) or []:
        line = transition.get("line") or []
        if len(line) < 2:
            continue
        a, b = project(line[0]), project(line[1])
        parts.append(f"<line class='rf-transition' x1='{a[0]:.2f}' y1='{a[1]:.2f}' "
                     f"x2='{b[0]:.2f}' y2='{b[1]:.2f}' />")

    style = (
        "<style>"
        f".rf-facet{{fill:{FACET_FILL};stroke:{FACET_STROKE};stroke-width:1;}}"
        f".rf-affected{{fill:{AFFECTED_FILL};fill-opacity:.55;stroke:{AFFECTED_STROKE};stroke-width:1;}}"
        f".rf-replaced{{fill:{REPLACED_FILL};fill-opacity:.42;stroke:{REPLACED_STROKE};stroke-width:1.5;}}"
        f".rf-valley{{stroke:{VALLEY_STROKE};stroke-width:2;stroke-linecap:round;}}"
        f".rf-transition{{stroke:{TRANSITION_STROKE};stroke-width:2;stroke-dasharray:6 5;stroke-linecap:round;}}"
        + (f".rf-patch{{fill:none;stroke:{AFFECTED_STROKE};stroke-width:1.5;stroke-dasharray:4 3;}}"
           ".rf-patch-label{font-size:9px;text-anchor:middle;fill:#333;}"
           if (diagram or {}).get("repair_patch_clusters") else "")   
        + (f".rf-frepair{{fill:none;stroke:{AFFECTED_STROKE};stroke-width:1.2;stroke-dasharray:2 2;}}"
           f".rf-frepair-damage{{stroke-dasharray:none;stroke-width:1.6;}}"
           f".rf-frepair-cap,.rf-frepair-confirmed_cap,.rf-frepair-confirmed_removal{{stroke-dasharray:5 3;}}"
           ".rf-frepair-label{font-size:8px;text-anchor:middle;fill:#333;}"
           if (diagram or {}).get("field_repairs") else "")   
        + "</style>"
    )

    return (f"<svg class='roof-svg' viewBox='0 0 {VIEW_W:.0f} {VIEW_H:.0f}' "
            f"xmlns='http://www.w3.org/2000/svg' role='img' "
            f"aria-label='Roof diagram with the affected repair area shaded'>"
            f"{style}{''.join(parts)}</svg>")


def _esc(text: str) -> str:
    ""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("'", "&#39;").replace('"', "&quot;"))


def affected_polygon_count(diagram: Optional[Mapping[str, Any]]) -> int:
    return sum(len(ev.get("affected_polygon") or [])
               for ev in (diagram or {}).get("events", []) or [])


def affected_SF_from_diagram(diagram: Optional[Mapping[str, Any]]) -> float:
    ""
    return round(sum(float(ev.get("affected_SF") or 0.0)
                     for ev in (diagram or {}).get("events", []) or []), 1)
