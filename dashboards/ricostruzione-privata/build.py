#!/usr/bin/env python3
"""Build index.html of the "Ricostruzione privata" (OnData / ActionAid FOIA) dashboard.

Reads data/privata.csv (the public version of the commissioner's private-reconstruction dataset: no address,
no file number) and the ISTAT municipality geometries (gjrichter/geo @ 0153a0e, cached in
../nextappennino/pipeline/topo/), and injects a compact version into template.html.
Usage:  python3 -I build.py
        python3 -I build.py --addresses /path/to/privata_with_addresses.csv

With --addresses the page is written to index_indirizzi.html (NOT index.html) and carries the street address of
each application, read from a CSV with the same rows in the same order as data/privata.csv plus an "indirizzo"
column. That file is for local use only: it is git-ignored through .git/info/exclude and must not be published.
"""
import csv, json, os, sys, datetime, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, '..', '..')
CSV = os.path.join(HERE, 'data', 'privata.csv')
TOPO = os.path.join(REPO, 'dashboards', 'nextappennino', 'pipeline', 'topo', 'comuni.topojson')
URL = 'https://raw.githubusercontent.com/gjrichter/geo/0153a0e14da5dae877b8c94d6deb11f210d4660a/italy/boundaries/italy_istat_municipalities_4326_500m.topojson'
if not os.path.exists(TOPO):
    os.makedirs(os.path.dirname(TOPO), exist_ok=True)
    urllib.request.urlretrieve(URL, TOPO)

TIPI = ['RCR-CI-L0', 'RCR-CI-RES', 'RCR-CI-PROD']
STATI = ['Chiuso', 'Aperto', 'Archiviato', 'Rigettato']
REGS = ['Marche', 'Umbria', 'Abruzzo', 'Lazio']

rows = list(csv.DictReader(open(CSV, encoding='utf-8')))
ADDR = None
if '--addresses' in sys.argv:
    arows = list(csv.DictReader(open(sys.argv[sys.argv.index('--addresses') + 1], encoding='utf-8')))
    key = lambda r: (r['cup'], r['stato'], r['comune'], r['pro_com_t'], r['importo_richiesto'], r['importo_concesso'], r['importo_liquidato'])
    if len(arows) != len(rows) or any(key(a) != key(b) for a, b in zip(arows, rows)):
        sys.exit('le righe del file con gli indirizzi non corrispondono a data/privata.csv (numero o ordine)')
    ADDR = [' '.join((a['indirizzo'] or '').split()) for a in arows]
istats = sorted({int(r['pro_com_t']) for r in rows})
BENS = sorted({r['tipologia_beneficiario'] for r in rows if r['tipologia_beneficiario']})

topo = json.load(open(TOPO)); k = list(topo['objects'])[0]
tr = topo['transform']; sc, tl = tr['scale'], tr['translate']
cache = {}
def arc(i):
    if i < 0: return arc(~i)[::-1]
    if i not in cache:
        x = y = 0; pts = []
        for dx, dy in topo['arcs'][i]:
            x += dx; y += dy; pts.append([round(x * sc[0] + tl[0], 4), round(y * sc[1] + tl[1], 4)])
        cache[i] = pts
    return cache[i]
def ring(idx):
    pts = []
    for i in idx:
        a = arc(i); pts.extend(a if not pts else a[1:])
    return pts
def geom(g):
    if g['type'] == 'Polygon': return {'type': 'Polygon', 'coordinates': [ring(r) for r in g['arcs']]}
    return {'type': 'MultiPolygon', 'coordinates': [[ring(r) for r in p] for p in g['arcs']]}
def centroid(gm):
    polys = [gm['coordinates']] if gm['type'] == 'Polygon' else gm['coordinates']
    best = max(polys, key=lambda p: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p[0], p[0][1:]))))
    r = best[0]; a = cx = cy = 0
    for p, q in zip(r, r[1:]):
        c = p[0] * q[1] - q[0] * p[1]; a += c; cx += (p[0] + q[0]) * c; cy += (p[1] + q[1]) * c
    return [round(cy / (3 * a), 4), round(cx / (3 * a), 4)] if a else [r[0][1], r[0][0]]
geo = {}
for g in topo['objects'][k]['geometries']:
    n = g['properties']['com_istat_code_num']
    if n in istats: geo[n] = (g['properties']['name'], g['properties']['prov_acr'], geom(g))
miss = [i for i in istats if i not in geo]

pop = {int(r['pro_com_t']): int(r['popolazione_residente'] or 0) for r in rows}
cidx = {i: n for n, i in enumerate(istats)}
comuni, feats = [], []
for i in istats:
    nm, pv, gm = geo.get(i, (None, None, None))
    r0 = next(r for r in rows if int(r['pro_com_t']) == i)
    nm = nm or r0['comune'].title()
    lat, lon = centroid(gm) if gm else (None, None)
    comuni.append([nm, pv or r0['provincia'], i, lat, lon, pop[i]])
    if gm: feats.append({'type': 'Feature', 'geometry': gm, 'properties': {'istat': i}})
bb = [180, 90, -180, -90]
for f in feats:
    def walk(c):
        if isinstance(c[0], (int, float)):
            bb[0] = min(bb[0], c[0]); bb[1] = min(bb[1], c[1]); bb[2] = max(bb[2], c[0]); bb[3] = max(bb[3], c[1])
        else:
            for x in c: walk(x)
    walk(f['geometry']['coordinates'])

def amt(s):
    s = (s or '').strip()
    return round(float(s)) if s else None

lots = []   # [comune idx, tipo, stato, beneficiario (-1 = n/d), superbonus, regione, richiesto, concesso, liquidato, cup]
for n, r in enumerate(rows):
    lots.append([cidx[int(r['pro_com_t'])], TIPI.index(r['tipologia_intervento']), STATI.index(r['stato']),
                 BENS.index(r['tipologia_beneficiario']) if r['tipologia_beneficiario'] else -1,
                 1 if r['flag_superbonus'] == 'si' else 0, REGS.index(r['regione'].title()),
                 amt(r['importo_richiesto']), amt(r['importo_concesso']), amt(r['importo_liquidato']), r['cup'].strip()] + ([ADDR[n]] if ADDR else []))
data = {'generated': datetime.date.today().strftime('%d/%m/%Y'), 'tipi': TIPI, 'stati': STATI, 'regs': REGS, 'bens': BENS,
        'hasAddr': 1 if ADDR else 0, 'comuni': comuni, 'lots': lots, 'geo': {'type': 'FeatureCollection', 'features': feats}, 'bbox': [round(x, 3) for x in bb]}
tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
out = tpl.replace('/*DATA*/', 'var DATA = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';')
OUTF = 'index_indirizzi.html' if ADDR else 'index.html'
open(os.path.join(HERE, OUTF), 'w', encoding='utf-8').write(out)
print('comuni', len(comuni), '(senza geometria: %s)' % miss if miss else '', '| pratiche', len(lots),
      '| concesso %.2f mld' % (sum(l[7] or 0 for l in lots) / 1e9), '| %d kB' % (len(out) // 1024), '->', OUTF)
