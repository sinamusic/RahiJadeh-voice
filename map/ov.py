import urllib.request,urllib.parse,time
q=open('q.txt',encoding='utf8').read()
for i in range(4):
  for ep in ['https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter','https://overpass.osm.jp/api/interpreter']:
    try:
      r=urllib.request.Request(ep,data=urllib.parse.urlencode({'data':q}).encode(),headers={'User-Agent':'RahiJadeh-demo/0.1'})
      b=urllib.request.urlopen(r,timeout=200).read(); open('mapdata/osm.json','wb').write(b); print('ok',ep,len(b)); raise SystemExit
    except SystemExit: raise
    except Exception as e: print('fail',ep,repr(e)[:120])
  time.sleep(10)
