"""Draw a small, self-contained SVG map around a list of places (no map service needed).

Used by build.py when a reader has "places". Outlines come from assets/maps:
countries-50m.json (world-atlas) and states-10m.json (us-atlas), both TopoJSON.
"""
import json, math, os

_cache = {}


def _topo(path):
    if path in _cache: return _cache[path]
    t = json.load(open(path, encoding='utf-8'))
    sx, sy = t['transform']['scale']; tx, ty = t['transform']['translate']
    arcs = []
    for a in t['arcs']:
        x = y = 0; pts = []
        for dx, dy in a:
            x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    _cache[path] = (t, arcs)
    return _cache[path]


def _rings(t, arcs, obj):
    def ring(idx):
        out = []
        for i in idx:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(a if not out else a[1:])
        return out
    for g in t['objects'][obj]['geometries']:
        if g['type'] == 'Polygon': polys = [g['arcs']]
        elif g['type'] == 'MultiPolygon': polys = g['arcs']
        else: continue
        for p in polys:
            for r in p: yield ring(r)


def svg_map(places, assets, width=760):
    pts = [p for p in places if isinstance(p.get('lat'), (int, float)) and isinstance(p.get('lon'), (int, float))]
    if not pts: return ''
    lats = [p['lat'] for p in pts]; lons = [p['lon'] for p in pts]
    la0, la1, lo0, lo1 = min(lats), max(lats), min(lons), max(lons)
    span = max(la1 - la0, (lo1 - lo0) * 0.75, 3.0)
    mid_la, mid_lo = (la0 + la1) / 2, (lo0 + lo1) / 2
    half_la = span * 0.65; k = math.cos(math.radians(mid_la))
    half_lo = half_la / 0.75 / max(k, 0.2)
    v = (mid_lo - half_lo, mid_la - half_la, mid_lo + half_lo, mid_la + half_la)   # lon0, lat0, lon1, lat1
    height = round(width * 0.75)
    X = lambda lo: (lo - v[0]) / (v[2] - v[0]) * width
    Y = lambda la: (v[3] - la) / (v[3] - v[1]) * height

    def paths(file, obj):
        t, arcs = _topo(os.path.join(assets, 'maps', file))
        out = []
        for r in _rings(t, arcs, obj):
            rl = [p[0] for p in r]; ra = [p[1] for p in r]
            if max(rl) < v[0] - 1 or min(rl) > v[2] + 1 or max(ra) < v[1] - 1 or min(ra) > v[3] + 1: continue
            d, last = [], None
            mx, my = width * 0.1, height * 0.1
            for lo, la in r:
                q = (round(min(max(X(lo), -mx), width + mx), 1), round(min(max(Y(la), -my), height + my), 1))   # far-off coastlines are clamped
                if last and abs(q[0] - last[0]) + abs(q[1] - last[1]) < 0.8: continue
                d.append(f'{q[0]},{q[1]}'); last = q
            if len(d) > 2: out.append('M' + 'L'.join(d) + 'Z')
        return ''.join(out)

    land = paths('countries-50m.json', 'countries')
    us = v[0] < -66 and v[2] > -125 and v[1] < 50 and v[3] > 24
    states = paths('states-10m.json', 'states') if us and span < 40 else ''
    dots, boxes = [], []
    def free(b): return all(b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3] for o in boxes)
    for i, p in enumerate(places):
        if p not in pts: continue
        x, y = round(X(p['lon']), 1), round(Y(p['lat']), 1)
        boxes.append((x - 6, y - 6, x + 6, y + 6))
    for i, p in enumerate(places):
        if p not in pts: continue
        x, y = round(X(p['lon']), 1), round(Y(p['lat']), 1)
        w = len(p['name']) * 7.2 + 4
        tries = [('start', 9, 4), ('end', -9, 4), ('start', -w / 2, -11), ('start', -w / 2, 19)]
        if x > width * 0.75: tries.insert(0, tries.pop(1))
        for anchor, dx, dy in tries:
            x0 = x + dx - (w if anchor == 'end' else 0)
            b_ = (x0, y + dy - 12, x0 + w, y + dy + 2)
            if free(b_): break
        boxes.append(b_)
        dots.append(f'<g class="pt" data-i="{i}" tabindex="0" role="button"><circle cx="{x}" cy="{y}" r="6"/>'
                    f'<text x="{round(x + dx, 1)}" y="{round(y + dy, 1)}" text-anchor="{anchor}">{_esc(p["name"])}</text></g>')
    return (f'<svg class="mapsvg" viewBox="0 0 {width} {height}" role="img" aria-label="Map of places in the text">'
            f'<rect class="sea" width="{width}" height="{height}"/><path class="land" d="{land}"/>'
            + (f'<path class="states" d="{states}"/>' if states else '') + ''.join(dots) + '</svg>')


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
