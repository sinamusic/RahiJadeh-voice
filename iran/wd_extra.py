# Wikidata: notable people by birthplace in Iran, and local-language labels for our items
import json, urllib.request, urllib.parse, time, sys
def run(q, tries=4):
    u = 'https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)
    for t in range(tries):
        try:
            r = urllib.request.Request(u, headers={'User-Agent': 'RahiJadeh/1.0 (road narrator; contact via app)'})
            return json.load(urllib.request.urlopen(r, timeout=180))['results']['bindings']
        except Exception as e:
            print('retry', e, flush=True); time.sleep(10 * (t + 1))
    return []
out = {'famous': [], 'labels': {}}
# notable people born in places located in Iran (sitelinks as a fame measure)
for lo, hi in [(8, 10), (10, 15), (15, 25), (25, 50), (50, 1000)]:
    q = '''SELECT ?place ?person ?pl ?d ?links ?b WHERE {
      ?person wdt:P19 ?place . ?place wdt:P17 wd:Q794 .
      ?person wikibase:sitelinks ?links . FILTER(?links >= %d && ?links < %d)
      ?art schema:about ?person ; schema:isPartOf <https://fa.wikipedia.org/> .
      ?person rdfs:label ?pl FILTER(lang(?pl) = "fa")
      OPTIONAL { ?person schema:description ?d FILTER(lang(?d) = "fa") }
      OPTIONAL { ?person wdt:P569 ?b }
    }''' % (lo, hi)
    rows = run(q)
    for r in rows:
        out['famous'].append([r['place']['value'].rsplit('/', 1)[1], r['pl']['value'], r.get('d', {}).get('value', ''), int(r['links']['value']), r.get('b', {}).get('value', '')[:5]])
    print('famous', lo, hi, len(rows), flush=True)
qs = [it['q'] for it in json.load(open(sys.argv[1], encoding='utf8'))]
LANGS = '"azb","ckb","glk","mzn","lrc","bqi","bal","ar","sdh","lki","hy","tly","ku","az"'
for i in range(0, len(qs), 350):
    vals = ' '.join('wd:' + q for q in qs[i:i + 350])
    rows = run('SELECT ?i ?l WHERE { VALUES ?i { %s } ?i rdfs:label ?l . FILTER(lang(?l) IN (%s)) }' % (vals, LANGS))
    for r in rows:
        out['labels'].setdefault(r['i']['value'].rsplit('/', 1)[1], {})[r['l']['xml:lang']] = r['l']['value']
    if i % 7000 == 0: print('labels', i, len(out['labels']), flush=True)
    time.sleep(0.5)
json.dump(out, open('wd_extra.json', 'w', encoding='utf8'), ensure_ascii=False)
print('done famous', len(out['famous']), 'labels', len(out['labels']))
