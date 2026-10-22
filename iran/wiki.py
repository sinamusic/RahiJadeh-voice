import json, urllib.request, urllib.parse, time, os, sys
UA = {'User-Agent': 'RahiJadeh/0.2 (Persian road-trip narrator; contact 65sinar@gmail.com)', 'Accept': 'application/sparql-results+json'}
def get(url, data=None, t=120, tries=4):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, data=data, headers=UA)
            return urllib.request.urlopen(r, timeout=t).read()
        except Exception as e:
            print('  retry', i, repr(e)[:90], flush=True); time.sleep(5 + 10*i)
    raise RuntimeError('failed ' + url[:80])
os.makedirs('wiki', exist_ok=True)
# ---- stage 1: geotagged Wikidata items in the Iran bbox with a Persian Wikipedia article
if not os.path.exists('wiki/wd.json'):
    items = {}
    Q = '''SELECT ?item ?coord ?article ?type WHERE {
      SERVICE wikibase:box { ?item wdt:P625 ?coord .
        bd:serviceParam wikibase:cornerSouthWest "Point(%s %s)"^^geo:wktLiteral .
        bd:serviceParam wikibase:cornerNorthEast "Point(%s %s)"^^geo:wktLiteral . }
      ?article schema:about ?item ; schema:isPartOf <https://fa.wikipedia.org/> .
      OPTIONAL { ?item wdt:P31 ?type . } }'''
    boxes = [(x, y) for x in range(44, 64, 2) for y in range(25, 40, 2)]
    for n, (x, y) in enumerate(boxes):
        q = Q % (x, y, x + 2, y + 2)
        b = get('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': q, 'format': 'json'}), t=180)
        rows = json.loads(b)['results']['bindings']
        for r in rows:
            qid = r['item']['value'].rsplit('/', 1)[1]
            c = r['coord']['value']  # Point(lon lat)
            try:
                lon, lat = map(float, c[c.index('(')+1:c.index(')')].split())
            except Exception:
                continue
            title = urllib.parse.unquote(r['article']['value'].rsplit('/wiki/', 1)[1]).replace('_', ' ')
            it = items.setdefault(qid, {'q': qid, 'lat': round(lat, 5), 'lon': round(lon, 5), 't': title, 'ty': []})
            if 'type' in r:
                ty = r['type']['value'].rsplit('/', 1)[1]
                if ty not in it['ty']: it['ty'].append(ty)
        print('box', n + 1, '/', len(boxes), (x, y), len(rows), 'items', len(items), flush=True)
        time.sleep(1)
    json.dump(list(items.values()), open('wiki/wd.json', 'w', encoding='utf8'), ensure_ascii=False)
items = json.load(open('wiki/wd.json', encoding='utf8'))
# type labels
if not os.path.exists('wiki/types.json'):
    from collections import Counter
    cnt = Counter(t for it in items for t in it['ty'])
    top = [t for t, _ in cnt.most_common(600)]
    labels = {}
    for i in range(0, len(top), 50):
        b = get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({'action': 'wbgetentities', 'ids': '|'.join(top[i:i+50]), 'props': 'labels', 'languages': 'fa|en', 'format': 'json'}))
        for k, v in json.loads(b)['entities'].items():
            L = v.get('labels', {})
            labels[k] = {'fa': L.get('fa', {}).get('value', ''), 'en': L.get('en', {}).get('value', ''), 'n': cnt[k]}
        time.sleep(0.5)
    json.dump(labels, open('wiki/types.json', 'w', encoding='utf8'), ensure_ascii=False)
    print('types', len(labels), flush=True)
# ---- stage 2: intro extracts from fa.wikipedia
out = {}
if os.path.exists('wiki/extracts.json'):
    out = json.load(open('wiki/extracts.json', encoding='utf8'))
titles = sorted({it['t'] for it in items} - set(out))
print('titles to fetch', len(titles), flush=True)
for i in range(0, len(titles), 20):
    batch = titles[i:i+20]
    params = {'action': 'query', 'prop': 'extracts|info', 'exintro': 1, 'explaintext': 1, 'exlimit': 20, 'titles': '|'.join(batch), 'format': 'json', 'redirects': 1, 'formatversion': 2}
    b = get('https://fa.wikipedia.org/w/api.php', data=urllib.parse.urlencode(params).encode())
    j = json.loads(b)['query']
    red = {r['from']: r['to'] for r in j.get('redirects', [])}
    norm = {r['from']: r['to'] for r in j.get('normalized', [])}
    pages = {p['title']: p for p in j.get('pages', [])}
    for t in batch:
        tt = red.get(norm.get(t, t), norm.get(t, t))
        p = pages.get(tt)
        if p and not p.get('missing'):
            out[t] = {'x': p.get('extract', ''), 'len': p.get('length', 0)}
        else:
            out[t] = {'x': '', 'len': 0}
    if (i // 20) % 50 == 0:
        print('extracts', i + len(batch), '/', len(titles), flush=True)
        json.dump(out, open('wiki/extracts.json', 'w', encoding='utf8'), ensure_ascii=False)
    time.sleep(0.2)
json.dump(out, open('wiki/extracts.json', 'w', encoding='utf8'), ensure_ascii=False)
print('done', len(out), flush=True)
