import json, urllib.request, urllib.parse, time, os, threading
from concurrent.futures import ThreadPoolExecutor
UA = {'User-Agent': 'RahiJadeh/0.3 (Persian road-trip narrator; contact 65sinar@gmail.com)'}
titles = json.load(open('legend_titles.json', encoding='utf8'))
out = json.load(open('wiki/full.json', encoding='utf8')) if os.path.exists('wiki/full.json') else {}
todo = [t for t in titles if t not in out]
lock = threading.Lock(); n = [0]
def f(t):
    for i in range(5):
        try:
            data = urllib.parse.urlencode({'action': 'query', 'prop': 'extracts', 'explaintext': 1, 'exsectionformat': 'wiki', 'titles': t, 'format': 'json', 'redirects': 1, 'formatversion': 2}).encode()
            j = json.loads(urllib.request.urlopen(urllib.request.Request('https://fa.wikipedia.org/w/api.php', data=data, headers=UA), timeout=90).read())
            pg = j['query']['pages'][0]; x = pg.get('extract', '')
            break
        except Exception:
            time.sleep(3 + 5 * i); x = None
    with lock:
        if x is not None: out[t] = x
        n[0] += 1
        if n[0] % 500 == 0:
            print('full', n[0], '/', len(todo), flush=True)
            json.dump(out, open('wiki/full.json', 'w', encoding='utf8'), ensure_ascii=False)
with ThreadPoolExecutor(10) as ex: list(ex.map(f, todo))
json.dump(out, open('wiki/full.json', 'w', encoding='utf8'), ensure_ascii=False)
print('done', len(out), flush=True)
