import json, urllib.request, urllib.parse, time, os, threading
from concurrent.futures import ThreadPoolExecutor
UA = {'User-Agent': 'RahiJadeh/0.2 (Persian road-trip narrator; contact 65sinar@gmail.com)'}
def post(params, tries=5):
    data = urllib.parse.urlencode(params).encode()
    for i in range(tries):
        try:
            r = urllib.request.Request('https://fa.wikipedia.org/w/api.php', data=data, headers=UA)
            return json.loads(urllib.request.urlopen(r, timeout=90).read())
        except Exception as e:
            time.sleep(3 + 6 * i)
    return None
items = json.load(open('wiki/wd.json', encoding='utf8'))
titles = sorted({it['t'] for it in items})
# stage A: page lengths (50 per request)
if os.path.exists('wiki/len.json'):
    L = json.load(open('wiki/len.json', encoding='utf8'))
else:
    L = {}; lock = threading.Lock(); done = [0]
    def fA(batch):
        j = post({'action': 'query', 'prop': 'info', 'titles': '|'.join(batch), 'format': 'json', 'redirects': 1, 'formatversion': 2})
        if not j: return
        q = j['query']; red = {r['from']: r['to'] for r in q.get('redirects', [])}; norm = {r['from']: r['to'] for r in q.get('normalized', [])}
        pages = {p['title']: p.get('length', 0) for p in q.get('pages', []) if not p.get('missing')}
        with lock:
            for t in batch:
                tt = norm.get(t, t); tt = red.get(tt, tt); L[t] = [pages.get(tt, 0), tt]
            done[0] += len(batch)
            if done[0] % 5000 < 50: print('len', done[0], '/', len(titles), flush=True)
    with ThreadPoolExecutor(8) as ex: list(ex.map(fA, [titles[i:i+50] for i in range(0, len(titles), 50)]))
    json.dump(L, open('wiki/len.json', 'w', encoding='utf8'), ensure_ascii=False)
types = json.load(open('wiki/types.json', encoding='utf8'))
SETTLE = {k for k, v in types.items() if any(w in (v.get('en', '') or '').lower() for w in ('village', 'hamlet', 'populated place', 'human settlement', 'dehestan', 'rural district', 'neighborhood', 'suburb'))}
need = []
for it in items:
    t = it['t']; ln = L.get(t, [0, t])[0]
    settle = any(ty in SETTLE for ty in it['ty'])
    if ln >= 2600 or (not settle and ln > 0): need.append(t)
need = sorted(set(need))
print('extracts needed', len(need), 'of', len(titles), flush=True)
out = json.load(open('wiki/extracts.json', encoding='utf8')) if os.path.exists('wiki/extracts.json') else {}
need = [t for t in need if t not in out or not out[t].get('x')]
lock = threading.Lock(); done = [0]
def fB(batch):
    j = post({'action': 'query', 'prop': 'extracts', 'exintro': 1, 'explaintext': 1, 'exlimit': 20, 'exchars': 1200, 'titles': '|'.join(batch), 'format': 'json', 'redirects': 1, 'formatversion': 2})
    if not j: return
    q = j['query']; red = {r['from']: r['to'] for r in q.get('redirects', [])}; norm = {r['from']: r['to'] for r in q.get('normalized', [])}
    pages = {p['title']: p.get('extract', '') for p in q.get('pages', []) if not p.get('missing')}
    with lock:
        for t in batch:
            tt = norm.get(t, t); tt = red.get(tt, tt); out[t] = {'x': pages.get(tt, ''), 'len': L.get(t, [0])[0]}
        done[0] += len(batch)
        if done[0] % 2000 < 20:
            print('extracts', done[0], '/', len(need), flush=True)
            json.dump(out, open('wiki/extracts.json', 'w', encoding='utf8'), ensure_ascii=False)
with ThreadPoolExecutor(8) as ex: list(ex.map(fB, [need[i:i+20] for i in range(0, len(need), 20)]))
json.dump(out, open('wiki/extracts.json', 'w', encoding='utf8'), ensure_ascii=False)
print('done', len(out), flush=True)
