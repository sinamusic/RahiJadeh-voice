# Rahi Jadeh: extract road graph, settlements, POIs, rivers from iran.osm.pbf
import osmium, json, math, sys, struct, gzip, time
from collections import defaultdict
PBF = sys.argv[1] if len(sys.argv) > 1 else 'iran.osm.pbf'
ROAD_CLS = {'motorway':0,'motorway_link':0,'trunk':1,'trunk_link':1,'primary':2,'primary_link':2,'secondary':3,'secondary_link':3,'tertiary':4,'tertiary_link':4,'unclassified':5,'road':5,'residential':6,'living_street':6,'track':7}
UNPAVED = {'unpaved','dirt','gravel','ground','earth','sand','grass','fine_gravel','compacted','mud','pebblestone','rock','salt'}
POI_KEYS = {
 'historic': {'castle','fort','caravanserai','archaeological_site','ruins','monument','tomb','memorial','city_gate','bridge','citadel','tower','mosque','church','building','manor','monastery','aqueduct','yes'},
 'natural': {'peak','volcano','cave_entrance','waterfall','glacier','valley','gorge','cliff','spring','hot_spring','geyser','salt_pond','desert','dune','arch','rock'},
 'tourism': {'attraction','museum','viewpoint','artwork','zoo','theme_park'},
 'leisure': {'park','nature_reserve'},
 'boundary': {'national_park','protected_area'},
 'water': {'lake','reservoir','lagoon'},
 'mountain_pass': {'yes'},
 'amenity': {'place_of_worship'},
 'man_made': {'dam','tower','qanat','windmill','lighthouse'},
 'waterway': {'dam','waterfall'},
 'building': {'caravanserai','castle','mosque'},
}
def fa_name(t):
    return t.get('name:fa') or t.get('name') or ''
def poi_kind(t):
    for k, vals in POI_KEYS.items():
        v = t.get(k)
        if v and v in vals:
            return k + '=' + v
    if t.get('natural') == 'water' and (t.get('wikidata') or t.get('wikipedia')):
        return 'natural=water'
    return None
class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__()
        s.ways = []          # (id, refs, cls, oneway, name, ref, tunnel, bridge)
        s.coords = {}        # filled for road nodes in pass 2
        s.places = []
        s.pois = []
        s.rivers = []
    def node(s, n):
        t = n.tags
        if not t: return
        nm = fa_name(t)
        p = t.get('place')
        if p in ('city','town','village','hamlet','suburb') and nm:
            try: pop = int(str(t.get('population','0')).replace(',','').split(';')[0] or 0)
            except: pop = 0
            s.places.append({'n':nm,'en':t.get('name:en',''),'p':p,'pop':pop,'lat':round(n.location.lat,5),'lon':round(n.location.lon,5),'wd':t.get('wikidata',''),'wp':t.get('wikipedia','')})
            return
        k = poi_kind(t)
        if k and nm:
            s.pois.append({'n':nm,'k':k,'lat':round(n.location.lat,5),'lon':round(n.location.lon,5),'wd':t.get('wikidata',''),'wp':t.get('wikipedia',''),'ele':t.get('ele',''),'src':'n'})
    def way(s, w):
        t = w.tags
        hw = t.get('highway')
        if hw in ROAD_CLS:
            ow = t.get('oneway')
            one = 1 if ow in ('yes','1','true') or hw in ('motorway',) or t.get('junction')=='roundabout' else (-1 if ow=='-1' else 0)
            if ow == 'no': one = 0
            try:
                refs = [nd.ref for nd in w.nodes]
                locs = [(nd.location.lat, nd.location.lon) for nd in w.nodes]
            except osmium.InvalidLocationError:
                return
            if t.get('access') in ('private','no') or t.get('motor_vehicle') == 'no' or t.get('motorcar') == 'no': return
            unp = 1 if (hw == 'track' and t.get('surface') not in ('asphalt','paved','concrete')) or t.get('surface') in UNPAVED else 0
            s.ways.append((w.id, refs, locs, ROAD_CLS[hw], one, fa_name(t), t.get('ref',''), 1 if t.get('tunnel') in ('yes','building_passage') else 0, 1 if t.get('bridge')=='yes' else 0, unp))
            return
        nm = fa_name(t)
        if t.get('waterway') in ('river',) and nm:
            try:
                locs = [(round(nd.location.lat,5), round(nd.location.lon,5)) for nd in w.nodes]
            except osmium.InvalidLocationError:
                return
            s.rivers.append({'n':nm,'wd':t.get('wikidata',''),'wp':t.get('wikipedia',''),'g':locs})
            return
        k = poi_kind(t)
        if k and nm:
            try:
                ls = [(nd.location.lat, nd.location.lon) for nd in w.nodes]
            except osmium.InvalidLocationError:
                return
            if not ls: return
            lat = sum(a for a,_ in ls)/len(ls); lon = sum(b for _,b in ls)/len(ls)
            # rough size (km) for lakes/parks
            span = max(hv(min(a for a,_ in ls),min(b for _,b in ls),max(a for a,_ in ls),max(b for _,b in ls)),0)
            s.pois.append({'n':nm,'k':k,'lat':round(lat,5),'lon':round(lon,5),'wd':t.get('wikidata',''),'wp':t.get('wikipedia',''),'ele':t.get('ele',''),'src':'w','span':round(span,1)})
    def relation(s, r):
        t = r.tags
        nm = fa_name(t)
        k = poi_kind(t)
        if k and nm and (t.get('wikidata') or t.get('wikipedia')):
            s.pois.append({'n':nm,'k':k,'lat':None,'lon':None,'wd':t.get('wikidata',''),'wp':t.get('wikipedia',''),'ele':'','src':'r','rid':r.id})
        if t.get('waterway')=='river' and nm and t.get('type')=='waterway':
            s.rivers.append({'n':nm,'wd':t.get('wikidata',''),'wp':t.get('wikipedia',''),'rel':r.id,'members':[m.ref for m in r.members if m.type=='w']})
def hv(la1,lo1,la2,lo2):
    la1,lo1,la2,lo2 = map(math.radians,(la1,lo1,la2,lo2))
    return 6371*2*math.asin(math.sqrt(math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2))
t0=time.time()
h = H()
h.apply_file(PBF, locations=True, idx='sparse_mem_array')
print('read', round(time.time()-t0), 's  ways', len(h.ways), 'places', len(h.places), 'pois', len(h.pois), 'rivers', len(h.rivers), flush=True)
# ---- graph build
use = defaultdict(int)
for w in h.ways:
    r = w[1]
    use[r[0]] += 2; use[r[-1]] += 2
    for x in r[1:-1]: use[x] += 1
vid = {}; vcoord = []
def V(ref, loc):
    if ref not in vid:
        vid[ref] = len(vcoord); vcoord.append(loc)
    return vid[ref]
def dp(pts, eps):
    # Douglas-Peucker on lat/lon in local meters
    if len(pts) < 3: return pts
    la0 = math.radians(pts[0][0]); kx = 111320*math.cos(la0); ky = 110540
    P = [(p[1]*kx, p[0]*ky) for p in pts]
    keep = [False]*len(P); keep[0]=keep[-1]=True
    st=[(0,len(P)-1)]
    while st:
        a,b = st.pop(); ax,ay=P[a]; bx,by=P[b]; dx,dy=bx-ax,by-ay; L=math.hypot(dx,dy) or 1e-9
        md=-1; mi=-1
        for i in range(a+1,b):
            d=abs(dy*(P[i][0]-ax)-dx*(P[i][1]-ay))/L
            if d>md: md=d; mi=i
        if md>eps: keep[mi]=True; st.append((a,mi)); st.append((mi,b))
    return [p for p,k in zip(pts,keep) if k]
names = {}
def def_name(s):
    i = names.setdefault(s, len(names))
    return i if i < 65535 else 0
def_name('')
edges = []   # (a,b,len_m,cls,oneway,name_idx,ref_idx,tunnel,bridge,geom)
for (wid, refs, locs, cls, one, nm, ref, tun, br, unp) in h.ways:
    if one == -1: refs = refs[::-1]; locs = locs[::-1]; one = 1
    start = 0
    for i in range(1, len(refs)):
        if i == len(refs)-1 or use[refs[i]] > 1:
            seg = locs[start:i+1]
            L = sum(hv(seg[j][0],seg[j][1],seg[j+1][0],seg[j+1][1]) for j in range(len(seg)-1))*1000
            if L > 0:
                a = V(refs[start], locs[start]); b = V(refs[i], locs[i])
                g = dp(seg, 12 if cls <= 3 else 18)
                edges.append((a,b,L,cls,one,def_name(nm),def_name(ref),tun,br,g,unp))
            start = i
print('graph', len(vcoord), 'vertices', len(edges), 'edges', round(time.time()-t0), 's', flush=True)
# largest connected component (undirected)
par = list(range(len(vcoord)))
def f(x):
    while par[x]!=x: par[x]=par[par[x]]; x=par[x]
    return x
for e in edges:
    ra, rb = f(e[0]), f(e[1])
    if ra != rb: par[ra] = rb
cnt = defaultdict(int)
for v in range(len(vcoord)): cnt[f(v)] += 1
big = max(cnt, key=cnt.get)
keepv = [f(v)==big for v in range(len(vcoord))]
remap = {}; nv=[]
for v,k in enumerate(keepv):
    if k: remap[v]=len(nv); nv.append(vcoord[v])
edges = [(remap[e[0]],remap[e[1]])+e[2:] for e in edges if keepv[e[0]] and keepv[e[1]]]
print('component', len(nv), 'vertices', len(edges), 'edges', flush=True)
# ---- binary: header, vertices int32 lat/lon*1e5, edges, geometry
pts = []; eb = bytearray()
for (a,b,L,cls,one,ni,ri,tun,br,g,unp) in edges:
    off = len(pts)
    inner = g[1:-1]
    for p in inner: pts.append(p)
    eb += struct.pack('<IIIHBBHIH', a, b, int(round(L)), ni, (cls & 7) | (one<<3) | (tun<<4) | (br<<5) | (unp<<6), cls, ri, off, len(inner))
vb = bytearray()
for la,lo in nv: vb += struct.pack('<ii', int(round(la*1e5)), int(round(lo*1e5)))
pb = bytearray()
for la,lo in pts: pb += struct.pack('<ii', int(round(la*1e5)), int(round(lo*1e5)))
hdr = struct.pack('<4sIII', b'RJG1', len(nv), len(edges), len(pts))
blob = hdr + vb + eb + pb
open('roads_all.bin.gz','wb').write(gzip.compress(bytes(blob), 9))
json.dump([n for n,_ in sorted(names.items(), key=lambda x:x[1])], open('road_names_all.json','w',encoding='utf8'), ensure_ascii=False)
# rivers: simplify, keep those with wikidata or long
rv=[]
for r in h.rivers:
    if 'g' in r:
        g = dp(r['g'], 60)
        L = sum(hv(g[j][0],g[j][1],g[j+1][0],g[j+1][1]) for j in range(len(g)-1))
        rv.append({'n':r['n'],'wd':r['wd'],'wp':r['wp'],'g':[[round(a,4),round(b,4)] for a,b in g],'km':round(L,1)})

print('done', round(time.time()-t0), 's', 'bin', len(blob), 'gz', len(gzip.compress(bytes(blob),6)), 'pts', len(pts), flush=True)
