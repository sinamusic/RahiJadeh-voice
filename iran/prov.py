import json, urllib.request, urllib.parse, time
Q = '''SELECT ?prov ?provLabel WHERE { ?prov wdt:P31 wd:Q1344695 . SERVICE wikibase:label { bd:serviceParam wikibase:language "fa". } }'''
def run(q):
    u = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)
    r = urllib.request.Request(u, headers={'User-Agent': 'RahiJadeh/1.0 (offline road narrator)'})
    return json.load(urllib.request.urlopen(r, timeout=120))['results']['bindings']
provs = run(Q); print(len(provs))
out = {}
for p in provs:
    qid = p['prov']['value'].split('/')[-1]; name = p['provLabel']['value']
    q = 'SELECT ?c WHERE { ?i wdt:P131+ wd:%s ; wdt:P625 ?c . }' % qid
    for t in range(3):
        try: rows = run(q); break
        except Exception as e: print('retry', name, e); time.sleep(5); rows = []
    pts = []
    for r in rows:
        v = r['c']['value']
        if v.startswith('Point('):
            lo, la = v[6:-1].split()[:2]; pts.append([round(float(la), 3), round(float(lo), 3)])
    out[name] = pts; print(name, len(pts)); time.sleep(1)
json.dump(out, open('prov_pts.json', 'w'), ensure_ascii=False)
