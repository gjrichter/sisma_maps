#!/usr/bin/env python3
"""Build the data file of the NextAppennino monitoring dashboard.

Reads the map data written by pipeline/scripts/make_map_gl.py (data/nextappennino_mappa_data.js:
PROJ = projects per comune, COMUNI_GEO = comune polygons, CRATER_BBOX, CENTR) and writes a compact,
de-duplicated version to data/nextappennino_dashboard_data.js, which index.html loads.
index.html itself is not generated: a data refresh changes only the files in data/.

Usage:  python3 build.py [path/to/nextappennino_mappa_data.js]
Refresh the data by regenerating the map first (pipeline/run.sh), then re-running this script.
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, 'data')
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DATA_DIR, 'nextappennino_mappa_data.js')
s = open(src, encoding='utf-8').read()
M = json.loads(re.search(r'^var NA_MAP = (.*);\s*$', s, re.S | re.M).group(1))
PROJ, GEO, BBOX, CENTR = M['PROJ'], M['COMUNI_GEO'], M['CRATER_BBOX'], M['CENTR']

comuni, cidx = [], {}
for ist, p in PROJ.items():
    cidx[ist] = len(comuni)
    comuni.append([p['n'], p['p'], p['f'], int(ist)] + (CENTR[ist] if ist in CENTR else [None, None]))  # lat, lon at [4], [5]

# One item per project (CUP + title), listed once even if it spans several comuni.
items, key2i, where = [], {}, {}
def add(tipo, ist, ms, title, sub, imp, st, sal, cup, n):
    k = (tipo, cup, title, sub, imp)
    if k not in key2i:
        key2i[k] = len(items)
        items.append([tipo, ms, title, sub, imp, st, sal, cup, n])
        where[key2i[k]] = []
    where[key2i[k]].append(cidx[ist])

for ist, p in PROJ.items():
    for a in p['A']:   # [misura, titolo, importo, stato, ultimo SAL, CUP, n_comuni]
        add('A', ist, a[0], a[1], '', a[2], a[3], a[4] or '', a[5], a[6])
    for b in p['B']:   # [misura, beneficiario, descrizione, importo, CUP, n_comuni]
        add('B', ist, b[0], b[1], b[2], b[3], -1, '', b[4], b[5])

# rows: [item, comune, share]; the importo is split equally over the comuni found
rows = []
for i, cs in where.items():
    cs = sorted(set(cs))
    share = items[i][4] / len(cs)
    rows += [[i, c, round(share, 2)] for c in cs]

sals = [it[6] for it in items if it[6]]
data = {
    'generated': datetime.date.today().strftime('%d/%m/%Y'),
    'ref': max(sals),
    'comuni': comuni, 'items': items, 'rows': rows,
    'geo': GEO, 'bbox': BBOX,
}
out = ('// NextAppennino: dati del cruscotto (index.html). Generato da build.py, non modificare a mano.\n'
       'var DATA = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
open(os.path.join(DATA_DIR, 'nextappennino_dashboard_data.js'), 'w', encoding='utf-8').write(out)

tot = sum(r[2] for r in rows)
print('comuni', len(comuni), '| progetti', len(items), '| righe', len(rows),
      '| totale %.1f M€' % (tot / 1e6), '| rif. SAL', data['ref'], '| %d kB' % (len(out) // 1024))
