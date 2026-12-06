#!/usr/bin/env python3
"""Build index.html of the NextAppennino monitoring dashboard.

Reads the data embedded in the NextAppennino gl map (PROJ = projects per comune,
COMUNI_GEO = comune polygons, CRATER_BBOX) and injects a compact, de-duplicated
version into template.html.

Usage:  python3 build.py [path/to/nextappennino_mappa_gl.html]
Refresh the data by regenerating the map first, then re-running this script.
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SRC = os.path.join(HERE, '..', '..', 'maps', 'sisma-2016-ricostruzione',
                           'servizi-isocrone', 'nextappennino', 'nextappennino_mappa_gl.html')
src = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC
s = open(src, encoding='utf-8').read()

def grab(name):
    m = re.search(r'var %s = (.*?);\n' % name, s, re.S)
    return json.loads(m.group(1))

PROJ, GEO, BBOX, CENTR = grab('PROJ'), grab('COMUNI_GEO'), grab('CRATER_BBOX'), grab('CENTR')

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
tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
out = tpl.replace('/*DATA*/', 'var DATA = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';')
open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8').write(out)

tot = sum(r[2] for r in rows)
print('comuni', len(comuni), '| progetti', len(items), '| righe', len(rows),
      '| totale %.1f M€' % (tot / 1e6), '| rif. SAL', data['ref'], '| %d kB' % (len(out) // 1024))
