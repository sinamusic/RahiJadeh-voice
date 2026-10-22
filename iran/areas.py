# Extract polygons for map rendering: water, forest, urban
import osmium, json, math, sys, time
def cls(t):
    if t.get('natural') == 'water' or t.get('water') or t.get('landuse') in ('reservoir', 'basin') or t.get('natural') == 'bay':
        if t.get('water') in ('river', 'canal', 'stream', 'ditch', 'drain', 'wastewater'): return None
        nm = (t.get('name:fa') or t.get('name') or '')
        if t.get('intermittent') == 'yes' or t.get('salt') == 'yes' or t.get('seasonal') in ('yes', 'wet_season', 'spring') or any(w in nm for w in ('نمک', 'فصلی', 'کویر', 'شوره', 'پلایا')): return 'x'
        return 'w'
    if t.get('natural') == 'wetland': return 'm'
    if t.get('landuse') == 'forest' or t.get('natural') == 'wood': return 'f'
    if t.get('landuse') in ('residential', 'commercial', 'retail', 'industrial'): return 'u'
    if t.get('landuse') in ('farmland', 'orchard', 'vineyard', 'meadow'): return 'g'
    if t.get('natural') in ('sand', 'desert'): return 's'
    if t.get('natural') == 'salt_pond' or t.get('landuse') == 'salt_pond': return 'w'
    return None
MINAREA = {'x': 0.5, 'w': 0.01, 'm': 0.05, 'f': 0.05, 'u': 0.03, 'g': 0.08, 's': 0.5}
def ring_area_km2(r):
    if len(r) < 3: return 0
    la0 = math.radians(sum(p[1] for p in r) / len(r)); kx = 111.32 * math.cos(la0); ky = 110.54
    s = 0
    for i in range(len(r)):
        x1, y1 = r[i][0] * kx, r[i][1] * ky; x2, y2 = r[i-1][0] * kx, r[i-1][1] * ky
        s += x1 * y2 - x2 * y1
    return abs(s) / 2
def dp(pts, eps_deg):
    if len(pts) < 4: return pts
    if pts[0] == pts[-1]:
        m = len(pts) // 2
        return dp0(pts[:m+1], eps_deg)[:-1] + dp0(pts[m:], eps_deg)
    return dp0(pts, eps_deg)
def dp0(pts, eps_deg):
    if len(pts) < 3: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; st = [(0, len(pts) - 1)]
    while st:
        a, b = st.pop(); ax, ay = pts[a]; bx, by = pts[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-12
        md = -1; mi = -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / L
            if d > md: md = d; mi = i
        if md > eps_deg: keep[mi] = True; st.append((a, mi)); st.append((mi, b))
    return [p for p, k in zip(pts, keep) if k]
class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.out = []; s.n = 0
    def area(s, a):
        c = cls(a.tags)
        if not c: return
        try:
            for outer in a.outer_rings():
                ring = [(round(n.lon, 5), round(n.lat, 5)) for n in outer]
                A = ring_area_km2(ring)
                if A < MINAREA[c]: continue
                holes = []
                for inner in a.inner_rings(outer):
                    h = [(round(n.lon, 5), round(n.lat, 5)) for n in inner]
                    if ring_area_km2(h) > MINAREA[c] / 2: holes.append(dp(h, 0.0002))
                s.out.append({'c': c, 'a': round(A, 3), 'n': a.tags.get('name:fa') or a.tags.get('name') or '', 'o': dp(ring, 0.0002), 'h': holes})
        except Exception:
            pass
        s.n += 1
        if s.n % 200000 == 0: print('areas', s.n, len(s.out), flush=True)
t0 = time.time(); h = H(); h.apply_file(sys.argv[1], locations=True, idx='sparse_mem_array')
from collections import Counter
print('done', round(time.time() - t0), 's', len(h.out), Counter(p['c'] for p in h.out), flush=True)
json.dump(h.out, open('areas.json', 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
