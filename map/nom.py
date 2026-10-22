import json,urllib.request,urllib.parse,time
Q={'polur':'پلور','lar':'سد لار','damavand':'قله دماوند','reyneh':'رینه','ask':'آب اسک','malek':'قلعه ملک بهمن','baijan':'بایجان','bridge':'پل دوازده چشمه آمل','mir':'آرامگاه میربزرگ آمل','amol':'آمل','rudehen':'رودهن','gazanak':'گزنک','vana':'وانا','panjab':'پنجاب','baliran':'بلیران','polsefid_none':'لاریجان','kahrud':'کهرود','plur2':'Polur','damavand_en':'Mount Damavand','reyneh_en':'Rineh'}
out={}
for k,q in Q.items():
    try:
        u='https://nominatim.openstreetmap.org/search?'+urllib.parse.urlencode({'q':q,'format':'jsonv2','viewbox':'51.5,36.7,52.6,35.6','bounded':1,'limit':3,'polygon_geojson':1 if k=='lar' else 0,'accept-language':'fa'})
        r=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'RahiJadeh-demo/0.1 (personal prototype)'}),timeout=60).read())
        out[k]=[{'n':x.get('name'),'d':x.get('display_name','')[:80],'lat':float(x['lat']),'lon':float(x['lon']),'t':x.get('type'),'g':x.get('geojson')} for x in r]
        print(k, [(x['n'],round(x['lat'],4),round(x['lon'],4),x['t']) for x in out[k]])
    except Exception as e: print(k,'FAIL',repr(e)[:100])
    time.sleep(1.2)
json.dump(out,open('mapdata/places.json','w'),ensure_ascii=False)
