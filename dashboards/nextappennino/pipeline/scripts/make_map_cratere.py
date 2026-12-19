"""Mappa NextAppennino di tutti i 183 comuni del cratere 2009-2016 con le province confinanti come sfondo.

- Tutti i comuni del cratere sono colorati per risorse PNC (anche quelli a 0 €); torte per lo stato delle opere (Misura A).
- Sfondo: tutti i comuni delle 10 province del cratere e delle province confinanti (PU, CH, RM, VT, FR, AR, SI, IS).
- Contorno del cratere e confini provinciali calcolati dalla topologia ISTAT; geometrie incluse nella pagina (funziona da disco).

Uso: python3 scripts/make_map_cratere.py <comuni.topojson ISTAT 500m> [--sidebar]
  --sidebar: scrive nextappennino_mappa_sidebar.html con l'elenco dei progetti (nextappennino_progetti_cratere.json, da make_list.py cratere)
Input: cratere_comuni.csv (elenco ufficiale nextappennino.gov.it), nextappennino_comuni.csv, nextappennino_interventi.csv.
"""
import csv, json, html, os, sys, subprocess
from collections import defaultdict, Counter
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
TOPO = sys.argv[1]
PROV_CRATERE = {66, 67, 68, 57, 42, 43, 44, 109, 54, 55}
PROV_CONFINANTI = {41, 69, 58, 56, 60, 51, 52, 94}   # PU, CH, RM, VT, FR, AR, SI, IS
SHOW_SFONDO = False   # False: solo i comuni del cratere, senza sfondo delle province
SIDEBAR = '--sidebar' in sys.argv
OUT = 'nextappennino_mappa_sidebar.html' if SIDEBAR else 'nextappennino_mappa_cratere.html'

cr = {int(r['istat']): r for r in csv.DictReader(open(f'{D}/cratere_comuni.csv'))}

# --- topologia: tieni solo le province scelte, sfoltisci gli archi, aggiungi contorno cratere e confini provinciali
topo = json.load(open(TOPO)); k = list(topo['objects'])[0]
geoms = [g for g in topo['objects'][k]['geometries'] if g['properties']['prov_istat_code_num'] in PROV_CRATERE | PROV_CONFINANTI]
if not SHOW_SFONDO: geoms = [g for g in geoms if g['properties']['com_istat_code_num'] in cr]
KEEP = ['name', 'prov_acr', 'prov_istat_code_num', 'com_istat_code_num']
for g in geoms:
    g['properties'] = {p: g['properties'][p] for p in KEEP}
    g['properties']['cratere'] = 'si' if g['properties']['com_istat_code_num'] in cr else 'no'
def walk(a, f):
    return [walk(x, f) if isinstance(x, list) else f(x) for x in a]
use = defaultdict(list)            # arco -> geometrie che lo usano
for i, g in enumerate(geoms):
    walk(g['arcs'], lambda x, i=i: use[x if x >= 0 else ~x].append(i))
old = sorted(use); remap = {a: j for j, a in enumerate(old)}
for g in geoms:
    g['arcs'] = walk(g['arcs'], lambda x: remap[x] if x >= 0 else ~remap[~x])
crater_line, prov_line = [], []
for a, gs in use.items():
    inC = [geoms[i]['properties']['cratere'] == 'si' for i in gs]
    if sum(inC) == 1: crater_line.append([remap[a]])          # arco fra un comune del cratere e uno esterno (o bordo)
    provs = {geoms[i]['properties']['prov_istat_code_num'] for i in gs}
    if len(provs) > 1 or len(gs) == 1: prov_line.append([remap[a]])
new = {'type': 'Topology', 'arcs': [topo['arcs'][a] for a in old],
       'objects': {'comuni': {'type': 'GeometryCollection', 'geometries': geoms},
                   'cratere': {'type': 'GeometryCollection', 'geometries': [{'type': 'MultiLineString', 'arcs': crater_line, 'properties': {'name': 'Cratere sismico 2009-2016'}}]},
                   'province': {'type': 'GeometryCollection', 'geometries': [{'type': 'MultiLineString', 'arcs': prov_line, 'properties': {'name': 'confini provinciali'}}]}}}
if 'transform' in topo: new['transform'] = topo['transform']
def sub(t, name):  # topologia con un solo oggetto (ixmaps legge il primo)
    return {**t, 'objects': {name: t['objects'][name]}}
TOPO_COM, TOPO_CR, TOPO_PR = sub(new, 'comuni'), sub(new, 'cratere'), sub(new, 'province')

# --- dati per comune: tutti i 183 del cratere (anche a zero) + eventuali comuni fuori cratere con interventi
itv = list(csv.DictReader(open(f'{D}/nextappennino_interventi.csv')))
com = {int(c['istat']): c for c in csv.DictReader(open(f'{D}/nextappennino_comuni.csv')) if c['istat'].isdigit() and int(c['istat']) > 0}
ORD = {'collaudato': 0, 'lavori ultimati': 1, 'lavori in corso (SAL)': 2, 'affidamenti avviati': 3, 'nessuna gara ANAC': 4}
loc = lambda r: r['istat'].isdigit() and int(r['istat']) > 0 and int(r['n_comuni'] or 1) <= 3
lists = defaultdict(list)
for r in sorted(itv, key=lambda r: (ORD.get(r['stato'], 9), -float(r['importo_pnc'] or 0))):
    if r['macro'] != 'A' or not loc(r): continue
    t = html.escape(r['titolo'][:90]) + ('…' if len(r['titolo']) > 90 else '')
    lists[int(r['istat'])].append(f"<li><i>{r['linea']}</i> {t} — {float(r['importo_pnc'] or 0)/1e3:,.0f} k€ — <b>{r['stato']}</b></li>".replace(',', '.'))
props = {g['properties']['com_istat_code_num']: g['properties'] for g in geoms}
rows = []
for ist in sorted(cr):
    c = com.get(ist, {}); p = props.get(ist, {})
    g = lambda f: int(c.get(f) or 0)
    L = lists.get(ist, [])
    more = f"<li>… altri {len(L)-8}</li>" if len(L) > 8 else ''
    sisma = cr[ist]['sisma'] if ist in cr else 'fuori cratere'
    rows.append(dict(istat=ist, comune=(p.get('name') or c.get('comune', '')).title() if not p else p['name'], prov=p.get('prov_acr') or c.get('prov', ''),
        sisma=sisma, A_n=g('A_n'), B_n=g('B_n'), A_meur=round(g('A_eur')/1e6, 2), B_meur=round(g('B_eur')/1e6, 2), tot_meur=round(g('tot_eur')/1e6, 2),
        s0=g('A_s0'), s1=g('A_s1'), s2=g('A_s2'), s3=g('A_s3'), s4=g('A_s4'),
        lista=("<ul style='margin:4px 0 0 14px;padding:0'>" + ''.join(L[:8]) + more + "</ul>") if L else "<br><i>nessun intervento Macro-misura A localizzato nel comune</i>"))
zero = [r for r in rows if r['tot_meur'] == 0 and r['sisma'] != 'fuori cratere']
fuori = [r for r in rows if r['sisma'] == 'fuori cratere']

# --- legenda
sel = [r for r in itv if loc(r)]
cnt = Counter(r['stato'] for r in sel if r['macro'] == 'A')
SW = [('collaudato', '#1a9850'), ('lavori ultimati', '#91cf60'), ('lavori in corso (SAL)', '#fdae61'), ('affidamenti avviati', '#9ecae1'), ('nessuna gara ANAC', '#bdbdbd')]
LBL = {'affidamenti avviati': 'nessun record in ANAC (stato per esclusione)'}
leg = "<div style='margin:0.3em 0 0.6em'><b>Stato opere pubbliche (Macro-misura A)</b>" + ''.join(
    f"<div style='margin-top:3px'><span style='display:inline-block;width:12px;height:12px;border-radius:6px;background:{c};vertical-align:-2px;margin-right:6px'></span>{LBL.get(s, s)} <span style='color:#888'>({cnt[s]})</span></div>" for s, c in SW) + "</div>"
leg += ("<div style='margin:0 0 0.6em'><span style='display:inline-block;width:22px;border-top:3px solid #d7301f;vertical-align:middle;margin-right:6px'></span>confine del cratere 2009-2016 (183 comuni)</div>")
eur = lambda L: sum(float(r['importo_pnc'] or 0) for r in L)/1e6
fuoriP = [r for r in itv if loc(r) and int(r['istat']) not in cr]
fuoriC = {int(r['istat']) for r in fuoriP}
fuori_txt = f"Esclusi {len(fuoriP)} progetti localizzati in {len(fuoriC)} comuni fuori dal cratere ({eur(fuoriP):.1f} M€). " if fuoriP else ""
nlA = [r for r in itv if r['macro'] == 'A' and not loc(r)]; nlB = [r for r in itv if r['macro'] == 'B' and not loc(r)]
note = ("<br><i>" + (f"{len(zero)} comuni del cratere non hanno interventi localizzati (colore più chiaro). " if zero else "Tutti i 183 comuni del cratere hanno almeno un intervento localizzato. ")
        + (f"{len(fuori)} comuni fuori dal cratere hanno progetti localizzati (in azzurro fuori dal contorno rosso). " if fuori else '')
        + fuori_txt + f"Non in mappa gli interventi sovracomunali: {len(nlA)} opere pubbliche per {eur(nlA):.1f} M€ e {len(nlB)} progetti di imprese per {eur(nlB):.1f} M€.</i>")

# --- template
q = lambda s: s.replace('"', '\\"')
tpl = open(f'{D}/scripts/map_template.html').read()
BASE_OLD = tpl[tpl.index('// 1. Confini comunali'):tpl.index('// 2. Risorse PNC')]
BASE_NEW = '''// 1. Comuni delle province del cratere e confinanti (geometrie ISTAT incluse nella pagina)
myMap.layer("comuni")
  .data({ obj: TOPO_COMUNI, type: "topojson" })
  .binding({ geo: "geometry", id: "com_istat_code_num", title: "name" })
  .type("FEATURE|NOLEGEND")
  .style({ colorscheme: ["#d6d6cf"], fillopacity: 0.7, linecolor: "#b0b0a8", linewidth: 0.3, showdata: "true" })
  .define();

'''
CHORO_OLD = '''  .type("CHOROPLETH|QUANTILE")
  .style({ colorscheme: ["5", "#e8eef5", "#2c5f8a"], fillopacity: 0.65, linecolor: "#ffffff", linewidth: 0.4,'''
CHORO_NEW = '''  .type("CHOROPLETH")
  .style({ colorscheme: ["#fbf3df", "#dbe6f1", "#b3cbe2", "#7fa6cb", "#4e7fae", "#2c5f8a"],
           ranges: [0, 0.01, 0.5, 1, 2, 5, 200], fillopacity: 0.75, linecolor: "#ffffff", linewidth: 0.4,'''
LINES = '''
// Contorno del cratere (sopra tutto, senza tooltip)
myMap.layer("cratere")
  .data({ obj: TOPO_CRATERE, type: "topojson" })
  .binding({ geo: "geometry", title: "name" })
  .type("FEATURE|NOLEGEND|SILENT")
  .style({ colorscheme: ["#d7301f"], linewidth: 2.5 })
  .define();
'''
assert CHORO_OLD in tpl
tpl = (tpl.replace(BASE_OLD, BASE_NEW).replace(CHORO_OLD, CHORO_NEW)
          .replace('/*__PIELEGEND__*/', q(leg)).replace('/*__NONLOC__*/', q(note))
          .replace('/*__HIGHLIGHT__*/', '').replace('/*__HIGHLIGHT_END__*/', LINES)
          .replace('NextAppennino – risorse PNC per comune', 'NextAppennino – i 183 comuni del cratere')
          .replace('Il colore del comune indica le risorse totali PNC (A + B). ', 'Il colore del comune indica le risorse totali PNC (A + B), in milioni di euro. ')
          .replace('var COMUNI = /*__DATA__*/[];',
                   'var COMUNI = ' + json.dumps(rows, ensure_ascii=False) + ';\nvar TOPO_COMUNI = ' + json.dumps(TOPO_COM, separators=(',', ':'))
                   + ';\nvar TOPO_CRATERE = ' + json.dumps(TOPO_CR, separators=(',', ':'))  + ';')
          .replace('center: { lat: 42.65, lng: 13.25 }, zoom: 8', 'center: { lat: 42.7, lng: 13.55 }, zoom: 8'))
if SIDEBAR:
    # centroide approssimato (centro del bbox) di ogni comune, dalla topologia quantizzata
    tr = topo.get('transform'); sc, tl = (tr['scale'], tr['translate']) if tr else ((1, 1), (0, 0))
    absarc = []
    for a in new['arcs']:
        x = y = 0; pts = []
        for dx, dy in a:
            if tr: x += dx; y += dy
            else: x, y = dx, dy
            pts.append((x * sc[0] + tl[0], y * sc[1] + tl[1]))
        absarc.append(pts)
    CENTR = {}
    for g in geoms:
        idx = []; walk(g['arcs'], lambda x: idx.append(x if x >= 0 else ~x))
        xs = [p[0] for i in idx for p in absarc[i]]; ys = [p[1] for i in idx for p in absarc[i]]
        CENTR[g['properties']['com_istat_code_num']] = [round((min(ys)+max(ys))/2, 4), round((min(xs)+max(xs))/2, 4)]
    PROJ = json.load(open(f'{D}/nextappennino_progetti_cratere.json'))
    part = open(f'{D}/scripts/sidebar.html').read()
    css = part[part.index('<!--CSS-->')+10:part.index('<!--HTML-->')]
    body = part[part.index('<!--HTML-->')+11:part.index('<!--JS-->')]
    js = part[part.index('<!--JS-->')+9:]
    tpl = tpl.replace('</head>', css + '</head>').replace('<div id="map"></div>', body + '<div id="map"></div>')
    tpl = tpl.replace('var COMUNI = ', 'var PROJ = ' + json.dumps(PROJ, ensure_ascii=False, separators=(',', ':')) + ';\nvar CENTR = '
                      + json.dumps({k: v for k, v in CENTR.items() if str(k) in PROJ}, separators=(',', ':')) + ';\nvar COMUNI = ', 1)
    tpl = tpl.replace('</body>', js + '</body>')
    tpl = tpl.replace('<title>NextAppennino – interventi e stato di attuazione</title>', '<title>NextAppennino – mappa e progetti</title>')
    tpl = tpl.replace("center: { lat: 42.7, lng: 13.55 }, zoom: 8", "center: { lat: 42.7, lng: 13.35 }, zoom: 8").replace('legend: "open"', 'legend: "closed"')
open(f'{D}/{OUT}', 'w').write(tpl)
print(OUT, f'{os.path.getsize(f"{D}/{OUT}")/1e6:.1f} MB', 'comuni base', len(geoms), 'righe dati', len(rows), 'cratere a zero', len(zero), 'fuori cratere', len(fuori),
      'archi', len(old), 'contorno', len(crater_line), 'prov', len(prov_line))
