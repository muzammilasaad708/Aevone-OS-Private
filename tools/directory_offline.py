"""AEVONE OSM offline indexing. Builds a small, city-scoped SQLite business cache.

Requires pyosmium for the build step only. No network access or third-party keys.
OSM data attribution: © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data' / 'osm' / 'business_index.sqlite3'
DEFAULT_PBF = ROOT / 'data' / 'osm' / 'pakistan-latest.osm.pbf'
KARACHI_BBOX = (24.75, 66.80, 25.30, 67.45)
ALLOWED_KEYS = {'shop', 'amenity', 'tourism', 'leisure', 'office', 'craft', 'healthcare'}
CONTACT = ('website','contact:website','phone','contact:phone','email','contact:email',
           'contact:facebook','contact:instagram','contact:linkedin', 'addr:city', 'addr:street')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS businesses(
 country_code TEXT NOT NULL, city_scope TEXT NOT NULL,
 osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL,
 category_key TEXT NOT NULL, category_value TEXT NOT NULL,
 name TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL,
 website TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
 phone TEXT NOT NULL DEFAULT '', socials TEXT NOT NULL DEFAULT '',
 source_url TEXT NOT NULL,
 PRIMARY KEY(country_code,osm_type,osm_id)
);
CREATE INDEX IF NOT EXISTS businesses_lookup ON businesses(country_code,city_scope,category_key,category_value);
'''

def _url(v):
    v = str(v or '').strip()[:2048]
    return v if re.match(r'^https?://[^\s/@]+(?:[:/]|$)',v,re.I) and '@' not in v.split('/')[2] else ''

def _clean(v,limit):
    return str(v or '').strip().replace('\x00','')[:limit]

def make_index(source=DEFAULT_PBF, country='PK', city='Karachi', bbox=KARACHI_BBOX, db=DB):
    try:
        import osmium
    except ImportError as exc:
        raise RuntimeError('pyosmium missing: run python -m pip install osmium') from exc
    source=Path(source);db=Path(db)
    if not source.is_file() or source.stat().st_size==0:
        raise RuntimeError('OSM source missing or empty: '+str(source))
    if not re.fullmatch(r'[A-Z]{2}',country): raise ValueError('Two-letter country code required')
    if not city or len(city)>120: raise ValueError('City scope required')
    south,west,north,east=map(float,bbox)
    if not (-90<=south<north<=90 and -180<=west<east<=180): raise ValueError('Invalid bbox')
    db.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(db,timeout=30)
    conn.executescript(SCHEMA)
    conn.execute('BEGIN')
    try:
        conn.execute('DELETE FROM businesses WHERE country_code=? AND city_scope=?',(country,city.casefold()))
        class Collector(osmium.SimpleHandler):
            def __init__(self):
                super().__init__();self.count=0;self.batch=[]
            def record(self,obj,typ,coords):
                tags=obj.tags
                name=_clean(tags.get('name'),250)
                if not name or not coords:return
                lat,lon=coords
                if not (south<=lat<=north and west<=lon<=east):return
                kind=next(((key,tags.get(key)) for key in ALLOWED_KEYS if tags.get(key)),None)
                if not kind:return
                data={k:tags.get(k,'') for k in CONTACT}
                socials='; '.join(_url(data.get(k)) for k in CONTACT if k.startswith('contact:') and k.split(':')[1] in ('facebook','instagram','linkedin') and _url(data.get(k)))
                row=(country,city.casefold(),typ,int(obj.id),kind[0],_clean(kind[1],100),name,lat,lon,
                     _url(data.get('website') or data.get('contact:website')),
                     _clean(data.get('contact:email') or data.get('email'),180),
                     _clean(data.get('contact:phone') or data.get('phone'),80),socials,
                     f'https://www.openstreetmap.org/{typ}/{int(obj.id)}')
                self.batch.append(row);self.count+=1
                if len(self.batch)>=500:self.flush()
            def flush(self):
                if self.batch:
                    conn.executemany('''INSERT OR REPLACE INTO businesses(country_code,city_scope,osm_type,osm_id,category_key,category_value,name,lat,lon,website,email,phone,socials,source_url) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',self.batch)
                    self.batch.clear()
            def node(self,obj):
                if obj.location.valid():self.record(obj,'node',(obj.location.lat,obj.location.lon))
            def way(self,obj):
                if not obj.tags.get('name'):return
                points=[(p.location.lat,p.location.lon) for p in obj.nodes if p.location.valid()]
                if points:self.record(obj,'way',(sum(x for x,_ in points)/len(points),sum(y for _,y in points)/len(points)))
        handler=Collector()
        handler.apply_file(str(source),locations=True,idx='flex_mem')
        handler.flush()
        conn.commit()
        return handler.count
    except Exception:
        conn.rollback()
        raise
    finally:conn.close()

def discover_offline(request,db=DB):
    code=request.get('code','')
    city=request.get('city','')
    if not code or not city: return None
    db=Path(db)
    if not db.is_file():return None
    from directory_engine import TAGS
    industry=str(request.get('industry','')).casefold().strip()
    tags=TAGS.get(industry) or {
        'car dealerships':('shop','car'),
        'gyms & fitness centres':('leisure','fitness_centre'),
        'fitness centre':('leisure','fitness_centre'),
        'fitness center':('leisure','fitness_centre'),
    }.get(industry)
    if not tags:return None
    limit=min(50,max(1,int(request.get('limit') or 25)))
    conn=sqlite3.connect(f'file:{db.resolve().as_posix()}?mode=ro',uri=True)
    try:
        exists=conn.execute('SELECT 1 FROM businesses WHERE country_code=? AND city_scope=? LIMIT 1',(code,city.casefold())).fetchone()
        if not exists:return None
        rows=conn.execute('''SELECT name,website,email,phone,socials,source_url FROM businesses
            WHERE country_code=? AND city_scope=? AND category_key=? AND category_value=?
            AND (?=1 OR website <> '') ORDER BY name LIMIT ?''',
            (code,city.casefold(),tags[0],tags[1],1 if request.get('local',True) else 0,limit)).fetchall()
        return [dict(zip(('name','website','email','phone','socials','source_url'),r),
                     source_name='OpenStreetMap (offline Geofabrik/Planet extract)',
                     status='Unverified') for r in rows]
    finally:conn.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Index local OSM PBF city scope for AEVONE Global Business Directory')
    p.add_argument('action',choices=['build','status']);p.add_argument('--source',default=str(DEFAULT_PBF))
    p.add_argument('--country',default='PK');p.add_argument('--city',default='Karachi')
    p.add_argument('--bbox',nargs=4,type=float,default=KARACHI_BBOX,metavar=('SOUTH','WEST','NORTH','EAST'))
    args=p.parse_args()
    if args.action=='build':
        count=make_index(args.source,args.country,args.city,args.bbox)
        print(f'SUCCESS: Indexed {count} source-listed OSM businesses for {args.city}, {args.country}.')
    else:
        print('Index exists:',DB.is_file())
        if DB.is_file():
            with sqlite3.connect(DB) as con:
                for row in con.execute('SELECT country_code,city_scope,count(*) FROM businesses GROUP BY 1,2'):
                    print(*row)
