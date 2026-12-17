import json, urllib.request, urllib.parse, urllib.error, re, threading, time
ENDPOINTS=("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
LOCK=threading.Lock()
LAST=0
TAGS={'clothing stores':('shop','clothes'),'fashion boutique':('shop','clothes'),'bakeries':('shop','bakery'),'bakery':('shop','bakery'),'perfume shop':('shop','perfumery'),'perfume shops':('shop','perfumery'),'salons':('shop','hairdresser'),'barbers':('shop','hairdresser'),'cosmetics stores':('shop','cosmetics'),'restaurants':('amenity','restaurant'),'cafes':('amenity','cafe'),'supermarkets':('shop','supermarket'),'jewellery stores':('shop','jewelry'),'car dealers':('shop','car'),'car wash':('amenity','car_wash'),'clinics':('amenity','clinic'),'pharmacies':('amenity','pharmacy'),'dentists':('amenity','dentist'),'gyms':('leisure','fitness_centre'),'electronics stores':('shop','electronics'),'hotels':('tourism','hotel'),'schools':('amenity','school'),'bookshops':('shop','books'),'florists':('shop','florist'),'baby care':('shop','baby_goods')}
def discover(d, opener=None):
    global LAST
    if not isinstance(d,dict): raise ValueError('Invalid request')
    code=d.get('code',''); region=d.get('region',''); city=d.get('city','')
    if not re.fullmatch('[A-Z]{2}',code): raise ValueError('Select a supported country')

    # Offline city cache first: avoids dependence on timed-out public Overpass servers.
    # All records are real OSM source-listed entries, not verified contacts.
    if not d.get('website') and not d.get('type'):
        from directory_offline import discover_offline
        cached = discover_offline(d)
        if cached is not None:
            print('Directory offline cache hit:', len(cached), 'results', flush=True)
            return cached
    if d.get('website') or d.get('type'): raise ValueError('Selected directory has no automated adapter. Choose All available sources for OpenStreetMap.')
    industry=str(d.get('industry','')).lower().strip()
    tag=TAGS.get(industry) or {'car dealerships':('shop','car'),'gyms & fitness centres':('leisure','fitness_centre'),'fitness centre':('leisure','fitness_centre'),'fitness center':('leisure','fitness_centre')}.get(industry)
    if not tag: raise ValueError('This industry has no live adapter yet')
    limit=int(d.get('limit',25))
    if not 1<=limit<=50: raise ValueError('Live MVP supports 1–50 results per search')
    for name in (region,city):
        if not isinstance(name,str) or len(name)>120 or any(ord(c)<32 for c in name): raise ValueError('Invalid location')
    q='[out:json][timeout:20];area["ISO3166-1"='+json.dumps(code)+'][admin_level=2]->.a;'
    for name in (region,city):
        if name:
            s=json.dumps(name,ensure_ascii=False)
            q+='(area(area.a)["name"='+s+']["boundary"="administrative"];area(area.a)["name:en"='+s+']["boundary"="administrative"];)->.a;'
    q+='nwr(area.a)["'+tag[0]+'"="'+tag[1]+'"]["name"];out center '+str(min(150,limit*3))+';'
    if code=='PK' and city.casefold()=='karachi' and region.casefold() in ('','sindh'):
        q='[out:json][timeout:15];nwr["'+tag[0]+'"="'+tag[1]+'"]["name"](24.75,66.80,25.30,67.45);out center '+str(min(150,limit*3))+';'
    if not LOCK.acquire(False): raise ValueError('Another search is running')
    try:
        if opener is None and time.monotonic()-LAST<10: raise ValueError('Wait 10 seconds between searches')
        LAST=time.monotonic()
        failures=[]
        for i,endpoint in enumerate(ENDPOINTS,1):
            try:
                req=urllib.request.Request(endpoint,data=urllib.parse.urlencode({'data':q}).encode(),headers={'User-Agent':'AEVONE-Directory/3.1 (low-volume research)','Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'})
                with (opener or urllib.request.urlopen)(req,timeout=22) as r: raw=r.read(3000001)
                if len(raw)>3000000: raise RuntimeError('response_too_large')
                data=json.loads(raw)
                if not isinstance(data,dict) or data.get('remark') or not isinstance(data.get('elements'),list): raise RuntimeError('incomplete_response')
                print('Directory provider',i,'OK; listings:',len(data['elements']),flush=True)
                break
            except (OSError,ValueError,RuntimeError) as exc:
                reason='HTTP '+str(exc.code) if isinstance(exc,urllib.error.HTTPError) else type(exc).__name__
                if isinstance(exc,urllib.error.URLError) and not isinstance(exc,urllib.error.HTTPError): reason+=' / '+type(exc.reason).__name__
                failures.append(str(i)+': '+reason)
                print('Directory provider failure:',failures[-1],flush=True)
                if isinstance(exc,urllib.error.HTTPError) and exc.code==429: raise RuntimeError('Provider rate limited') from None
        else:
            raise RuntimeError('All providers failed')
        if len(failures) and ('data' not in locals() or not isinstance(data,dict) or data.get('remark') or not isinstance(data.get('elements'),list)): raise RuntimeError('Provider unavailable')
        rows=[]; seen=set()
        for e in data['elements']:
            t=e.get('tags',{}); name=t.get('name',''); kind=e.get('type'); ident=e.get('id')
            if not name or kind not in ('node','way','relation') or not isinstance(ident,int) or (kind,ident) in seen: continue
            web=t.get('contact:website') or t.get('website') or ''
            if not web.startswith(('https://','http://')): web=''
            if not d.get('local',True) and not web: continue
            seen.add((kind,ident)); rows.append(dict(name=name,website=web,email=t.get('contact:email') or t.get('email',''),phone=t.get('contact:phone') or t.get('phone',''),socials='; '.join(t.get(k,'') for k in ('contact:facebook','contact:instagram','contact:linkedin') if t.get(k)),source_url=f'https://www.openstreetmap.org/{kind}/{ident}',source_name='OpenStreetMap',status='Unverified'))
            if len(rows)>=limit: break
        return rows
    finally: LOCK.release()
