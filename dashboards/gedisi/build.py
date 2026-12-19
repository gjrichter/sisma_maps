#!/usr/bin/env python3
"""Build index.html of the GEDISI contributions dashboard.

Reads the scraped GEDISI "Elenco Contributi" CSV (maps/dev-gl/ports/GEDISI) and the ISTAT municipality
geometries (gjrichter/geo @ 0153a0e, cached in ../nextappennino/pipeline/topo/), and injects a compact
version into template.html.  Usage:  python3 -I build.py
"""
import csv, json, os, sys, datetime, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, '..', '..')
CSV = os.path.join(REPO, 'maps', 'dev-gl', 'ports', 'GEDISI', 'gedisi_elenco_contributi_sisma2016.csv')
TOPO = os.path.join(REPO, 'dashboards', 'nextappennino', 'pipeline', 'topo', 'comuni.topojson')
URL = 'https://raw.githubusercontent.com/gjrichter/geo/0153a0e14da5dae877b8c94d6deb11f210d4660a/italy/boundaries/italy_istat_municipalities_4326_500m.topojson'
if not os.path.exists(TOPO):
    os.makedirs(os.path.dirname(TOPO), exist_ok=True)
    urllib.request.urlretrieve(URL, TOPO)

TIPI = ['Rafforzamento locale', 'Miglioramento sismico', 'Adeguamento sismico', 'Demolizione e ricostruzione',
        'Altro (demolizioni, messa in sicurezza, beni mobili)']
LIVS = ['L0', 'L1', 'L2', 'L3', 'L4', 'n/d']
REGS = ['Marche', 'Umbria', 'Abruzzo', 'Lazio', 'Struttura commissariale']

rows = list(csv.DictReader(open(CSV, encoding='utf-8')))
istats = sorted({int(r['Comune']) for r in rows})

# Data checks: they only warn, records are kept as scraped (verify them on GEDISI).
PROV = {'Marche': {41, 42, 43, 44, 109}, 'Umbria': {54, 55}, 'Abruzzo': {66, 67, 68, 69}, 'Lazio': {56, 57, 58, 59, 60}}
def warn(what, rs):
    if rs: print('ATTENZIONE %s: %d lotti, es. %s' % (what, len(rs), ', '.join('%s %s' % (r['nome'], r['cup']) for r in rs[:5])), file=sys.stderr)
warn('regione diversa da quella del comune',
     [r for r in rows if r['regione'] in PROV and int(r['Comune']) // 1000 not in PROV[r['regione']]])
warn('importo zero o mancante', [r for r in rows if not float(r['importo_lotto'] or 0)])
warn('anno precedente all\'anno del CUP',
     [r for r in rows if r['cup'][4:6].isdigit() and int(r['anno']) < 2000 + int(r['cup'][4:6])])
same = {}
for r in rows: same.setdefault((r['Comune'], r['importo_lotto']), []).append(r)
warn('stesso importo ripetuto 10+ volte nello stesso comune', [r for v in same.values() if len(v) >= 10 for r in v])
tot = {}
for r in rows: tot.setdefault(r['regione'], [0, 0.0]); tot[r['regione']][0] += 1; tot[r['regione']][1] += float(r['importo_lotto'] or 0)
for g, (n, s) in sorted(tot.items()): print('  %-24s %6d lotti %8.1f M€' % (g, n, s / 1e6))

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

cidx = {i: n for n, i in enumerate(istats)}
comuni = []
feats = []
for i in istats:
    nm, pv, gm = geo.get(i, (None, None, None))
    nm = nm or next(r['nome'] for r in rows if int(r['Comune']) == i)
    lat, lon = centroid(gm) if gm else (None, None)
    comuni.append([nm, pv or '', i, lat, lon])
    if gm: feats.append({'type': 'Feature', 'geometry': gm, 'properties': {'istat': i}})
bb = [180, 90, -180, -90]
for f in feats:
    def walk(c):
        if isinstance(c[0], (int, float)):
            bb[0] = min(bb[0], c[0]); bb[1] = min(bb[1], c[1]); bb[2] = max(bb[2], c[0]); bb[3] = max(bb[3], c[1])
        else:
            for x in c: walk(x)
    walk(f['geometry']['coordinates'])

lots = []   # [comune idx, tipo, livello, anno, regione, importo, cup, cig]
for r in rows:
    lots.append([cidx[int(r['Comune'])], TIPI.index(r['intervento']), LIVS.index(r['livello_op']), int(r['anno']),
                 REGS.index(r['regione']), round(float(r['importo_lotto'] or 0)), r['cup'], r['cig']])
data = {'generated': datetime.date.today().strftime('%d/%m/%Y'), 'tipi': TIPI, 'livs': LIVS, 'regs': REGS,
        'comuni': comuni, 'lots': lots, 'geo': {'type': 'FeatureCollection', 'features': feats}, 'bbox': [round(x, 3) for x in bb]}
tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
out = tpl.replace('/*DATA*/', 'var DATA = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';')
open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8').write(out)
print('comuni', len(comuni), '(senza geometria: %s)' % miss if miss else '', '| lotti', len(lots),
      '| totale %.2f mld' % (sum(l[5] for l in lots) / 1e9), '| %d kB' % (len(out) // 1024))
