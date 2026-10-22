# services, infrastructure and local names from the Iran OSM extract
import osmium, json, re, sys
SV, IN, LN = [], [], []
LANGS = ['azb', 'az', 'ku', 'ckb', 'kmr', 'glk', 'mzn', 'lrc', 'bqi', 'bal', 'tk', 'ar', 'hy', 'sdh', 'lki', 'tly']
IND = re.compile('پالایشگاه|پتروشیمی|فولاد|ذوب آهن|ذوب‌آهن|نیروگاه|سیمان|مجتمع مس|معدن')
def name(t): return t.get('name:fa') or t.get('name')
def svc(t):
    a = t.get('amenity'); h = t.get('highway'); n = name(t) or ''
    if 'هلال احمر' in n or t.get('operator', '').find('هلال احمر') >= 0: return 'rc'
    if a == 'fuel':
        cng = t.get('fuel:cng') == 'yes' or 'CNG' in n.upper() or 'سی ان جی' in n or 'گاز' in n
        only = cng and t.get('fuel:octane_91') != 'yes' and ('CNG' in n.upper() or 'گاز' in n) and 'بنزین' not in n
        return 'cng' if only else ('fuelc' if cng else 'fuel')
    if h in ('services', 'rest_area') or 'مجتمع خدماتی' in n or 'مجتمع رفاهی' in n: return 'rest'
    if a == 'hospital': return 'hosp'
    return None
def inf(t):
    n = name(t)
    if not n: return None
    if t.get('power') == 'plant' or ('نیروگاه' in n and t.get('power') in ('plant', 'generator', None)): return 'power'
    if t.get('aeroway') == 'aerodrome': return 'airport'
    if t.get('railway') == 'station' and t.get('station') != 'subway': return 'rail'
    if t.get('man_made') == 'observatory' or 'رصدخانه' in n: return 'obs'
    if t.get('landuse') == 'industrial' or t.get('man_made') == 'works' or t.get('industrial'):
        return 'ind' if IND.search(n) else None
    if t.get('man_made') == 'bridge' or (t.get('bridge') in ('yes', 'viaduct') and t.get('highway') and 'پل' in n): return 'bridge'
    if t.get('man_made') == 'lighthouse': return 'light'
    if t.get('port') or t.get('landuse') == 'port' or t.get('harbour') == 'yes' or 'بندر' in n and t.get('industrial') == 'port': return 'port'
    return None
def local(t):
    out = {}
    for l in LANGS:
        v = t.get('name:' + l)
        if v and v != name(t): out[l] = v
    for k in ('loc_name', 'old_name', 'alt_name', 'name:local', 'official_name'):
        v = t.get(k)
        if v and v != name(t): out[k] = v
    return out
class H(osmium.SimpleHandler):
    def node(self, n):
        t = dict(n.tags)
        if not t: return
        self.add(t, n.location.lat, n.location.lon)
    def way(self, w):
        t = dict(w.tags)
        if not t or not (t.get('amenity') or t.get('highway') in ('services', 'rest_area') or t.get('power') or t.get('aeroway') or t.get('railway') or t.get('landuse') or t.get('man_made') or t.get('industrial') or t.get('bridge') or t.get('harbour')): return
        if t.get('highway') not in (None, 'services', 'rest_area') and not t.get('bridge'): return
        try:
            la = [nd.location.lat for nd in w.nodes if nd.location.valid()]; lo = [nd.location.lon for nd in w.nodes if nd.location.valid()]
        except Exception: return
        if not la: return
        self.add(t, sum(la) / len(la), sum(lo) / len(lo))
    def add(self, t, lat, lon):
        s = svc(t)
        if s: SV.append([s, name(t) or '', round(lat, 5), round(lon, 5), t.get('brand', '')]); return
        i = inf(t)
        if i: IN.append([i, name(t), round(lat, 5), round(lon, 5), t.get('iata', '') or t.get('operator', '')]); return
        if name(t) and (t.get('place') or t.get('natural') or t.get('waterway') in ('river',) or t.get('historic') or t.get('tourism')):
            l = local(t)
            if l: LN.append([name(t), round(lat, 4), round(lon, 4), t.get('place') or t.get('natural') or t.get('historic') or t.get('tourism') or 'river', l])
H().apply_file(sys.argv[1], locations=True)
json.dump({'svc': SV, 'inf': IN, 'local': LN}, open('extras_osm.json', 'w', encoding='utf8'), ensure_ascii=False)
import collections
print('svc', len(SV), collections.Counter(s[0] for s in SV)); print('inf', len(IN), collections.Counter(s[0] for s in IN)); print('local', len(LN))
