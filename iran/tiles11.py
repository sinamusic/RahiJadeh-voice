# Render offline relief + landcover map tiles for Iran (z10 rendered, z5-z9 pyramided), packed for the app
import os, io, json, math, time, sys, urllib.request
import numpy as np
from PIL import Image, ImageDraw
from concurrent.futures import ThreadPoolExecutor
W, E, S, N = 43.8, 63.6, 24.8, 40.0
Z = 11
def tx(lon, z): return int((lon + 180) / 360 * 2**z)
def ty(lat, z): return int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * 2**z)
X0, X1, Y0, Y1 = tx(W, Z), tx(E, Z), ty(N, Z), ty(S, Z)
print('z10 tiles', (X1 - X0 + 1) * (Y1 - Y0 + 1), flush=True)
os.makedirs('dem11', exist_ok=True); os.makedirs('tiles', exist_ok=True)
def fetch(xy):
    x, y = xy; p = f'dem11/{x}_{y}.png'
    if os.path.exists(p) and os.path.getsize(p) > 100: return 0
    for i in range(5):
        try:
            b = urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png', timeout=60).read()
            open(p, 'wb').write(b); return 1
        except Exception:
            time.sleep(3 + 5 * i)
    return -1
jobs = [(x, y) for x in range(X0 - 1, X1 + 2) for y in range(Y0 - 1, Y1 + 2)]
t0 = time.time(); n = 0
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(fetch, jobs):
        n += 1
        if n % 400 == 0: print('dem', n, '/', len(jobs), round(time.time() - t0), 's', flush=True)
print('dem done', round(time.time() - t0), 's', flush=True)
def dem(x, y):
    p = f'dem11/{x}_{y}.png'
    try:
        a = np.asarray(Image.open(p).convert('RGB')).astype(np.float32)
        return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    except Exception:
        return np.zeros((256, 256), np.float32)
# ---- polygons binned by z10 tile
areas = json.load(open('areas.json', encoding='utf8'))
bins = {}
for i, a in enumerate(areas):
    lo = [p[0] for p in a['o']]; la = [p[1] for p in a['o']]
    for x in range(tx(min(lo), Z), tx(max(lo), Z) + 1):
        for y in range(ty(max(la), Z), ty(min(la), Z) + 1):
            bins.setdefault((x, y), []).append(i)
print('areas binned', len(areas), flush=True)
COL = {'x': (222, 218, 204, 200), 'g': (150, 160, 96, 70), 'f': (40, 92, 52, 150), 's': (214, 196, 150, 110), 'm': (70, 120, 120, 140), 'u': (150, 138, 124, 165), 'w': (52, 106, 140, 255)}
ORDER = ['g', 's', 'x', 'f', 'm', 'u', 'w']
stops = [(-60, (40, 76, 90)), (-20, (88, 116, 84)), (100, (104, 122, 86)), (500, (132, 132, 96)), (1000, (152, 138, 104)), (1600, (148, 128, 102)), (2300, (136, 120, 104)), (3000, (140, 134, 128)), (3700, (196, 200, 204)), (4500, (236, 240, 244))]
SX = [s[0] for s in stops]; SC = [np.array([s[1][k] for s in stops], np.float32) for k in range(3)]
def render(x, y):
    big = np.zeros((768, 768), np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            big[(dy + 1) * 256:(dy + 2) * 256, (dx + 1) * 256:(dx + 2) * 256] = dem(x + dx, y + dy)
    e = big[255:513, 255:513]
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / 2**Z))))
    res = 156543.03 * math.cos(math.radians(lat)) / 2**Z
    gy, gx = np.gradient(e, res); gx = gx[1:-1, 1:-1]; gy = gy[1:-1, 1:-1]; ec = e[1:-1, 1:-1]
    slope = np.arctan(np.hypot(gx, gy) * 1.3); aspect = np.arctan2(-gx, gy)
    hs = np.zeros_like(slope)
    for az, w in ((315, .6), (270, .2), (0, .2)):
        a = math.radians(az); alt = math.radians(42)
        hs += w * np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(a - aspect), 0, 1)
    rgb = np.stack([np.interp(ec, SX, SC[k]) for k in range(3)], -1)
    sea = (ec < -26.5) if lat > 35.0 else (ec < -1.0)
    shade = (0.50 + 0.70 * hs)[..., None]
    img = np.where(sea[..., None], np.array([44, 92, 122], np.float32), rgb * shade)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')
    ids = bins.get((x, y))
    if ids:
        n = 2**Z * 256
        def P(lon, la):
            px = (lon + 180) / 360 * n - x * 256
            py = (1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * n - y * 256
            return (px, py)
        for c in ORDER:
            sel = [areas[i] for i in ids if areas[i]['c'] == c]
            if not sel: continue
            lay = Image.new('L', (256, 256), 0); d = ImageDraw.Draw(lay)
            for a in sel:
                d.polygon([P(*p) for p in a['o']], fill=255)
                for h in a['h']:
                    if len(h) > 2: d.polygon([P(*p) for p in h], fill=0)
            col = COL[c]
            ov = Image.new('RGBA', (256, 256), col[:3] + (0,)); ov.putalpha(lay.point(lambda v: v * col[3] // 255))
            im = Image.alpha_composite(im, ov)
    return im.convert('RGB')
enc = {}
def tobytes(im):
    b = io.BytesIO(); im.save(b, 'WEBP', quality=76, method=4); return b.getvalue()
t0 = time.time(); n = 0
for x in range(X0, X1 + 1):
    for y in range(Y0, Y1 + 1):
        enc[(Z, x, y)] = tobytes(render(x, y)); n += 1
        if n % 1000 == 0: print('render', n, round(time.time() - t0), 's', flush=True)
for z in range(Z - 1, 4, -1):
    keys = {(k[1] // 2, k[2] // 2) for k in enc if k[0] == z + 1}
    for (x, y) in keys:
        im = Image.new('RGB', (512, 512), (24, 38, 48))
        for dx in (0, 1):
            for dy in (0, 1):
                t = enc.get((z + 1, 2 * x + dx, 2 * y + dy))
                if t: im.paste(Image.open(io.BytesIO(t)).convert('RGB'), (dx * 256, dy * 256))
        enc[(z, x, y)] = tobytes(im.resize((256, 256), Image.LANCZOS))
    print('pyramid z', z, len(keys), flush=True)
index = {}; packs = {}
for (z, x, y), data in enc.items():
    key = f'p{z}' if z <= 7 else f'p{z}_{x >> 3}_{y >> 3}'
    buf = packs.setdefault(key, bytearray())
    index[f'{z}/{x}/{y}'] = [key, len(buf), len(data)]; buf += data
tot = 0
for k, buf in packs.items():
    open(f'tiles/{k}.bin', 'wb').write(buf); tot += len(buf)
json.dump({'zmax': Z, 'tiles': index}, open('tiles/index.json', 'w'), separators=(',', ':'))
print('packs', len(packs), 'total MB', round(tot / 1e6, 1), 'max pack MB', round(max(len(b) for b in packs.values()) / 1e6, 2), flush=True)
