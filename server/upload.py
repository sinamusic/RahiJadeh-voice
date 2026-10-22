"""Publish a «راوی جاده» data version to the update server.
   python upload.py <pub-folder> --ver 2026-11-01 [--notes "..."]
   Uploads only objects the server does not have yet (content-addressed), then latest.json last,
   so phones never see an index that points at missing files."""
import time, json, os, sys, argparse, urllib.request, urllib.error, concurrent.futures as cf
SUPA = 'https://xjsaciwyrigvfqnjtiuu.supabase.co'
BASE = SUPA + '/storage/v1/object/public/rahi/'
FN = SUPA + '/functions/v1/rahi-upload?path='
TOKEN = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rahi-upload.token')).read().strip()
ap = argparse.ArgumentParser(); ap.add_argument('pub'); ap.add_argument('--ver', required=True); ap.add_argument('--notes', default='')
a = ap.parse_args()
man = json.load(open(os.path.join(a.pub, 'data', 'manifest.json'), encoding='utf-8'))
def obj(f, h): return 'o/%s/%s%s' % (h[:2], h, os.path.splitext(f)[1])
def exists(p):
    for t in range(5):
        try: urllib.request.urlopen(urllib.request.Request(BASE + p, method='HEAD'), timeout=30); return True
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return False
        except Exception: pass
        time.sleep(2 * (t + 1))
    return False
import time
def put(p, data):
    for t in range(6):
        try:
            r = urllib.request.Request(FN + p, data=data, method='PUT', headers={'x-rahi-token': TOKEN, 'content-type': 'application/octet-stream'})
            return urllib.request.urlopen(r, timeout=300).read().decode()
        except urllib.error.HTTPError as e:
            if e.code < 500: raise
            err = e
        except Exception as e:
            err = e
        print('  retry', p, type(err).__name__, flush=True); time.sleep(3 * (t + 1))
    raise err
def one(f):
    p = obj(f, man['h'][f])
    if exists(p): return 0
    put(p, open(os.path.join(a.pub, f), 'rb').read()); return os.path.getsize(os.path.join(a.pub, f))
sent = 0
with cf.ThreadPoolExecutor(4) as ex:
    for i, n in enumerate(ex.map(one, sorted(man['h']))):
        sent += n
        if i % 25 == 0: print('%d/%d  %.1f MB sent' % (i + 1, len(man['h']), sent / 1e6), flush=True)
man.update(ver=a.ver, base=BASE, index=BASE + 'latest.json', notes=a.notes)
print(put('latest.json', json.dumps(man, ensure_ascii=False).encode()), 'latest.json  ver', a.ver, ' total sent %.1f MB' % (sent / 1e6))
