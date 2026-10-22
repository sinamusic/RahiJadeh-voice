import json, urllib.request, urllib.parse, os, sys, math, time
os.makedirs('mapdata', exist_ok=True)
UA={'User-Agent':'RahiJadeh-demo/0.1 (personal prototype)'}
def get(url, data=None, t=180):
    r=urllib.request.Request(url, data=data, headers=UA)
    return urllib.request.urlopen(r, timeout=t).read()
log=[]
# 1) route via OSRM (Tehran east -> Amol)
try:
    u='https://router.project-osrm.org/route/v1/driving/51.6050,35.7420;52.3500,36.4700?overview=full&geometries=geojson'
    j=json.loads(get(u)); r=j['routes'][0]
    json.dump(r['geometry']['coordinates'], open('mapdata/route.json','w'))
    log.append(f"route ok {round(r['distance']/1000,1)} km {len(r['geometry']['coordinates'])} pts")
except Exception as e: log.append('route FAIL '+repr(e))
# 2) Overpass features
q='''[out:json][timeout:120];
(
 way["waterway"="river"]["name"~"هراز|Haraz|لار|Lar"](35.6,51.5,36.6,52.6);
 way["natural"="water"](35.75,51.85,36.0,52.1);
 relation["natural"="water"](35.75,51.85,36.0,52.1);
 way["natural"="coastline"](36.4,51.5,36.75,52.6);
 node["place"~"city|town|village"](35.6,51.5,36.6,52.6);
 node["natural"="peak"]["ele"](35.85,51.95,36.05,52.25);
 node["name"~"دوازده|میربزرگ|میر بزرگ|ملک بهمن|سد لار"](35.6,51.5,36.6,52.6);
 way["name"~"دوازده|میربزرگ|میر بزرگ|ملک بهمن|سد لار"](35.6,51.5,36.6,52.6);
);
out geom;'''
for ep in ['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter','https://maps.mail.ru/osm/tools/overpass/api/interpreter']:
    try:
        b=get(ep, urllib.parse.urlencode({'data':q}).encode(), 200)
        open('mapdata/osm.json','wb').write(b); log.append(f'overpass ok {ep} {len(b)} bytes'); break
    except Exception as e: log.append('overpass FAIL '+ep+' '+repr(e))
# 3) terrain tiles (terrarium) z9 covering bbox
def tile(lat,lon,z):
    n=2**z; x=int((lon+180)/360*n); y=int((1-math.log(math.tan(math.radians(lat))+1/math.cos(math.radians(lat)))/math.pi)/2*n); return x,y
z=10; x0,y1=tile(35.62,51.5,z); x1,y0=tile(36.62,52.6,z)
os.makedirs('mapdata/dem',exist_ok=True); ok=0
for x in range(x0,x1+1):
    for y in range(y0,y1+1):
        try:
            open(f'mapdata/dem/{z}_{x}_{y}.png','wb').write(get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png',t=60)); ok+=1
        except Exception as e: log.append(f'dem FAIL {x},{y} {e!r}'); break
log.append(f'dem tiles {ok} of {(x1-x0+1)*(y1-y0+1)} (z{z} x{x0}-{x1} y{y0}-{y1})')
print('\n'.join(log))
