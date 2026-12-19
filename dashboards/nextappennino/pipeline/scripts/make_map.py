"""Genera la mappa NextAppennino (dati inline) da nextappennino_comuni.csv + nextappennino_interventi.csv.

Mappa completa:   python3 scripts/make_map.py
Solo province:    python3 scripts/make_map.py --prov AP,FM,MC,PG,RI,TE --highlight 44001,44006,... \
                    --out nextappennino_mappa_crismat.html --title "..." --view 42.95,13.27,9
"""
import argparse, csv, json, html, os
from collections import defaultdict, Counter
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
ap = argparse.ArgumentParser()
ap.add_argument('--prov', default='', help='sigle provincia separate da virgola (vuoto = tutte)')
ap.add_argument('--highlight', default='', help='codici ISTAT dei comuni da evidenziare')
ap.add_argument('--highlight-label', default='comuni evidenziati')
ap.add_argument('--out', default='nextappennino_mappa.html')
ap.add_argument('--title', default='NextAppennino – risorse PNC per comune')
ap.add_argument('--view', default='42.65,13.25,8')
a = ap.parse_args()
PROV = {p.strip() for p in a.prov.split(',') if p.strip()}
HL = {int(x) for x in a.highlight.split(',') if x.strip()}
lat, lng, zoom = a.view.split(',')

com = list(csv.DictReader(open(f'{D}/nextappennino_comuni.csv')))
itv = list(csv.DictReader(open(f'{D}/nextappennino_interventi.csv')))
loc = lambda r: r['istat'].isdigit() and int(r['istat']) > 0 and int(r['n_comuni'] or 1) <= 3
inprov = lambda p: not PROV or p in PROV
sel = [r for r in itv if loc(r) and inprov(r['prov'])]

ORD = {'collaudato': 0, 'lavori ultimati': 1, 'lavori in corso (SAL)': 2, 'affidamenti avviati': 3, 'nessuna gara ANAC': 4}
lists = defaultdict(list)
for r in sorted(sel, key=lambda r: (ORD.get(r['stato'], 9), -float(r['importo_pnc'] or 0))):
    if r['macro'] != 'A': continue
    t = html.escape(r['titolo'][:90]) + ('…' if len(r['titolo']) > 90 else '')
    imp = f"{float(r['importo_pnc'] or 0)/1e3:,.0f}".replace(',', '.')
    lists[r['istat']].append(f"<li><i>{r['linea']}</i> {t} — {imp} k€ — <b>{r['stato']}</b></li>")
rows = []
for c in com:
    if not c['istat'].isdigit() or int(c['istat']) <= 0 or not inprov(c['prov']): continue
    L = lists.get(c['istat'], [])
    more = f"<li>… altri {len(L)-8}</li>" if len(L) > 8 else ''
    rows.append(dict(istat=int(c['istat']), comune=c['comune'].title(), prov=c['prov'],
        A_n=int(c['A_n']), B_n=int(c['B_n']),
        A_meur=round(int(c['A_eur'])/1e6, 2), B_meur=round(int(c['B_eur'])/1e6, 2), tot_meur=round(int(c['tot_eur'])/1e6, 2),
        s0=int(c['A_s0']), s1=int(c['A_s1']), s2=int(c['A_s2']), s3=int(c['A_s3']), s4=int(c['A_s4']),
        crismat="si" if int(c['istat']) in HL else "no",
        lista=("<ul style='margin:4px 0 0 14px;padding:0'>" + ''.join(L[:8]) + more + "</ul>") if L else "<br><i>nessun intervento Macro-misura A</i>"))

SW = [('collaudato', '#1a9850'), ('lavori ultimati', '#91cf60'), ('lavori in corso (SAL)', '#fdae61'), ('affidamenti avviati', '#9ecae1'), ('nessuna gara ANAC', '#bdbdbd')]
LBL = {'affidamenti avviati': 'nessun record in ANAC (stato per esclusione)'}
def swatches(cnt):
    return ''.join(f"<div style='margin-top:3px'><span style='display:inline-block;width:12px;height:12px;border-radius:6px;background:{c};vertical-align:-2px;margin-right:6px'></span>{LBL.get(s, s)} <span style='color:#888'>({cnt[s]})</span></div>" for s, c in SW)
eur = lambda L: sum(float(r['importo_pnc'] or 0) for r in L)/1e6
cnt = Counter(r['stato'] for r in sel if r['macro'] == 'A')
leg = "<div style='margin:0.3em 0 0.6em'><b>Stato opere pubbliche (Macro-misura A)</b>" + swatches(cnt) + "</div>"
if HL:
    h = [r for r in sel if int(r['istat']) in HL and int(r['n_comuni'] or 1) == 1]
    hA = [r for r in h if r['macro'] == 'A']; hB = [r for r in h if r['macro'] == 'B']
    hc = Counter(r['stato'] for r in hA)
    leg += (f"<div style='margin:0 0 0.6em;padding:6px 8px;border-left:3px solid #d7301f;background:#fdf3f1'>"
            f"<b>{html.escape(a.highlight_label)}</b> (bordo rosso), interventi in un solo comune: {len(hA)} opere pubbliche per {eur(hA):.1f} M€ "
            f"e {len(hB)} progetti di imprese per {eur(hB):.1f} M€. Opere: "
            + ', '.join(f"{hc[s]} {LBL.get(s, s)}" for s, _ in SW if hc[s]) + ". <a href='nextappennino_progetti_crismat.html' target='_blank'>Elenco dei progetti</a></div>")
if PROV:
    note = f"<br><i>Province: {', '.join(sorted(PROV))}. Solo interventi localizzati in un comune (esclusi quelli sovracomunali).</i>"
else:
    nlA = [r for r in itv if r['macro'] == 'A' and not loc(r)]; nlB = [r for r in itv if r['macro'] == 'B' and not loc(r)]
    note = (f"<br><i>Non in mappa (interventi sovracomunali: strade statali ANAS, ferrovia, progetti su più di 3 comuni): "
            f"{len(nlA)} opere pubbliche per {eur(nlA):.1f} M€ e {len(nlB)} progetti di imprese per {eur(nlB):.1f} M€.</i>")

HL_LAYER = ""
if HL:
    HL_LAYER = """
// Comuni evidenziati: contorno rosso (geometrie filtrate dal TopoJSON ISTAT), sopra le torte
var HL = %s;
fetch(GEO_URL).then(function (r) { return r.json(); }).then(function (topo) {
  var k = Object.keys(topo.objects)[0];
  topo.objects[k].geometries = topo.objects[k].geometries.filter(function (g) { return HL.indexOf(g.properties.com_istat_code_num) >= 0; });
  myMap.then(function (api) {
    api.layer(ixmaps.layer("evidenziati")
      .data({ obj: topo, type: "topojson" })
      .binding({ geo: "geometry", id: "com_istat_code_num", title: "name" })
      .type("FEATURE|NOLEGEND")
      .style({ colorscheme: ["none"], linecolor: "#d7301f", linewidth: 3, showdata: "true" })
      .meta({ name: "bordo-evidenziati", tooltip: "<b>{{name}}</b> – %s" })
      .define(), "direct");
  });
});
""" % (json.dumps(sorted(HL)), html.escape(a.highlight_label))
q = lambda s: s.replace('"', '\\"')
tpl = open(f'{D}/scripts/map_template.html').read()
tpl = (tpl.replace('/*__PIELEGEND__*/', q(leg)).replace('/*__NONLOC__*/', q(note)).replace('/*__HIGHLIGHT__*/', '').replace('/*__HIGHLIGHT_END__*/', HL_LAYER)
          .replace('NextAppennino – risorse PNC per comune', a.title)
          .replace('center: { lat: 42.65, lng: 13.25 }, zoom: 8', f'center: {{ lat: {lat}, lng: {lng} }}, zoom: {zoom}'))
open(f'{D}/{a.out}', 'w').write(tpl.replace('/*__DATA__*/[]', json.dumps(rows, ensure_ascii=False)))
print(a.out, 'comuni', len(rows), 'evidenziati', sum(1 for r in rows if r['crismat'] == 'si'))
