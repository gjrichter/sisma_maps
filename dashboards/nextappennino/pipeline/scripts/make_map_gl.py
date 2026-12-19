"""Mappa NextAppennino con sidebar, motore ixmaps-gl (MapLibre + deck.gl).

Come nextappennino_mappa_sidebar.html (ixmaps-flat), ma:
- geometrie convertite in GeoJSON con i dati del comune già nelle proprietà (nessun join fra livelli);
- comuni delle province confinanti, confini provinciali e contorno del cratere come livelli MapLibre nativi
  (un tema ixmaps in più su ixmaps-gl fa perdere il primo clic/tap sulla mappa);
- area visibile da MapLibre (getBounds / moveend), clic dall'evento "click" di ixmaps-gl con ripiego punto-in-poligono.

Uso: python3 scripts/make_map_gl.py <comuni.topojson ISTAT 500m, commit 0153a0e>
Input: cratere_comuni.csv, nextappennino_comuni.csv, nextappennino_interventi.csv, nextappennino_progetti_cratere.json
"""
import datetime, csv, json, html, os, sys
from collections import defaultdict, Counter
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
TOPO = sys.argv[1]
GL = 'https://cdn.jsdelivr.net/npm/ixmaps-gl@0.2.60/ixmaps-gl.js'
PROV_CRATERE = {66, 67, 68, 57, 42, 43, 44, 109, 54, 55}
PROV_CONFINANTI = {41, 69, 58, 56, 60, 51, 52, 94}   # PU, CH, RM, VT, FR, AR, SI, IS
SHOW_PROV_LINES = False   # confini provinciali disegnati o no
SHOW_SFONDO = False       # comuni delle province confinanti come sfondo grigio
OUT = 'nextappennino_mappa_gl.html'
# Data are kept out of the page: one file shared by this map and the dashboard, in dashboards/nextappennino/data/.
# A refresh rewrites only that file; the page changes only when its code or design changes.
DATA_DIR = os.path.join(D, '..', 'data')
DATA_FILE = 'nextappennino_mappa_data.js'
DATA_SRC = '../data/' + DATA_FILE   # as seen from pipeline/; run.sh rewrites it for the published copy in maps/
INFO_SCALE = 70000    # infobubble visibili da questa scala in su (1:70.000, circa zoom 12)
cr = {int(r['istat']): r for r in csv.DictReader(open(f'{D}/cratere_comuni.csv'))}

# --- topologia -> coordinate assolute degli archi
topo = json.load(open(TOPO)); k = list(topo['objects'])[0]
tr = topo.get('transform'); sc, tl = (tr['scale'], tr['translate']) if tr else ((1, 1), (0, 0))
def arc_abs(i):
    x = y = 0; pts = []
    for dx, dy in topo['arcs'][i]:
        if tr: x += dx; y += dy
        else: x, y = dx, dy
        pts.append([round(x * sc[0] + tl[0], 5), round(y * sc[1] + tl[1], 5)])
    return pts
CACHE = {}
def arc(i):
    if i < 0: return arc(~i)[::-1]
    if i not in CACHE: CACHE[i] = arc_abs(i)
    return CACHE[i]
def ring(idx):
    pts = []
    for i in idx:
        a = arc(i); pts.extend(a if not pts else a[1:])
    return pts
def geom(g):
    if g['type'] == 'Polygon': return {'type': 'Polygon', 'coordinates': [ring(r) for r in g['arcs']]}
    if g['type'] == 'MultiPolygon': return {'type': 'MultiPolygon', 'coordinates': [[ring(r) for r in p] for p in g['arcs']]}
    return None
geoms = [g for g in topo['objects'][k]['geometries'] if g['properties']['prov_istat_code_num'] in PROV_CRATERE | PROV_CONFINANTI]

# --- dati per comune
itv = list(csv.DictReader(open(f'{D}/nextappennino_interventi.csv')))
com = {int(c['istat']): c for c in csv.DictReader(open(f'{D}/nextappennino_comuni.csv')) if c['istat'].isdigit() and int(c['istat']) > 0}
PROJ = json.load(open(f'{D}/nextappennino_progetti_cratere.json'))
ORD = {'collaudato': 0, 'lavori ultimati': 1, 'lavori in corso (SAL)': 2, 'affidamenti avviati': 3, 'nessuna gara ANAC': 4}
loc = lambda r: r['istat'].isdigit() and int(r['istat']) > 0 and int(r['n_comuni'] or 1) <= 3
lists = defaultdict(list)
for r in sorted(itv, key=lambda r: (ORD.get(r['stato'], 9), -float(r['importo_pnc'] or 0))):
    if r['macro'] != 'A' or not loc(r): continue
    t = html.escape(r['titolo'][:90]) + ('…' if len(r['titolo']) > 90 else '')
    lists[int(r['istat'])].append(f"<li><i>{r['linea']}</i> {t} — {float(r['importo_pnc'] or 0)/1e3:,.0f} k€ — <b>{r['stato']}</b></li>".replace(',', '.'))

# importo PNC delle opere (Misura A) per comune e stato, in milioni di euro: fette e dimensione delle torte
SCODE = {'nessuna gara ANAC': 0, 'affidamenti avviati': 1, 'lavori in corso (SAL)': 2, 'lavori ultimati': 3, 'collaudato': 4}
EUR_ST = defaultdict(lambda: [0.0] * 5)
for r in itv:
    if r['macro'] == 'A' and loc(r) and r['stato'] in SCODE:
        EUR_ST[int(r['istat'])][SCODE[r['stato']]] += float(r['importo_pnc'] or 0) / 1e6
feat_data, feat_bg, pies, centr = [], [], [], {}
for g in geoms:
    p = g['properties']; ist = p['com_istat_code_num']; gj = geom(g)
    if not gj: continue
    xs = [c[0] for poly in (gj['coordinates'] if gj['type'] == 'MultiPolygon' else [gj['coordinates']]) for c in poly[0]]
    ys = [c[1] for poly in (gj['coordinates'] if gj['type'] == 'MultiPolygon' else [gj['coordinates']]) for c in poly[0]]
    centr[ist] = [round((min(ys) + max(ys)) / 2, 4), round((min(xs) + max(xs)) / 2, 4)]
    if ist in cr:
        c = com.get(ist, {}); gi = lambda f: int(c.get(f) or 0)
        L = lists.get(ist, []); more = f"<li>… altri {len(L)-8}</li>" if len(L) > 8 else ''
        props = dict(istat=ist, comune=p['name'], prov=p['prov_acr'], sisma=cr[ist]['sisma'] if ist in cr else 'fuori cratere',
                     A_n=gi('A_n'), B_n=gi('B_n'), A_meur=round(gi('A_eur')/1e6, 2), B_meur=round(gi('B_eur')/1e6, 2), tot_meur=round(gi('tot_eur')/1e6, 2),
                     s0=gi('A_s0'), s1=gi('A_s1'), s2=gi('A_s2'), s3=gi('A_s3'), s4=gi('A_s4'),
                     )
        feat_data.append({'type': 'Feature', 'geometry': gj, 'properties': props})
        if props['A_n']:
            e = EUR_ST[ist]
            pies.append({**{k2: props[k2] for k2 in ('istat', 'comune', 'prov', 'A_n', 'A_meur', 'B_n', 'B_meur', 'tot_meur', 's0', 's1', 's2', 's3', 's4')},
                         **{f'e{i}': round(e[i], 3) for i in range(5)}, 'lat': centr[ist][0], 'lon': centr[ist][1],
                         'A_txt': f"{props['A_meur']:.2f}".replace('.', ','), 'B_txt': f"{props['B_meur']:.2f}".replace('.', ',')})
    else:
        feat_bg.append({'type': 'Feature', 'geometry': gj, 'properties': {'name': p['name']}})

# contorno cratere e confini provinciali come linee (archi usati da un solo comune del cratere / da province diverse)
use = defaultdict(list)
def walk(a, f):
    for x in a:
        walk(x, f) if isinstance(x, list) else f(x)
for i, g in enumerate(geoms): walk(g['arcs'], lambda x, i=i: use[x if x >= 0 else ~x].append(i))
crater_lines, prov_lines = [], []
for a, gs in use.items():
    if sum(geoms[i]['properties']['com_istat_code_num'] in cr for i in gs) == 1: crater_lines.append(arc(a))
    if len({geoms[i]['properties']['prov_istat_code_num'] for i in gs}) > 1 or len(gs) == 1: prov_lines.append(arc(a))
FC = lambda f: {'type': 'FeatureCollection', 'features': f}
LINES = {'cratere': FC([{'type': 'Feature', 'geometry': {'type': 'MultiLineString', 'coordinates': crater_lines}, 'properties': {}}]),
         }
if SHOW_SFONDO: LINES['sfondo'] = FC(feat_bg)
if SHOW_PROV_LINES: LINES['province'] = FC([{'type': 'Feature', 'geometry': {'type': 'MultiLineString', 'coordinates': prov_lines}, 'properties': {}}])

# --- legenda
sel = [r for r in itv if loc(r)]
cnt = Counter(r['stato'] for r in sel if r['macro'] == 'A')
SW = [('collaudato', '#1a9850'), ('lavori ultimati', '#91cf60'), ('lavori in corso (SAL)', '#fdae61'), ('affidamenti avviati', '#9ecae1'), ('nessuna gara ANAC', '#bdbdbd')]
LBL = {'affidamenti avviati': 'nessun record in ANAC (stato per esclusione)'}
eur = lambda L: sum(float(r['importo_pnc'] or 0) for r in L)/1e6
fuoriP = [r for r in itv if loc(r) and int(r['istat']) not in cr]
fuoriC = {int(r['istat']) for r in fuoriP}
fuori_txt = f"Esclusi {len(fuoriP)} progetti localizzati in {len(fuoriC)} comuni fuori dal cratere ({eur(fuoriP):.1f} M€). " if fuoriP else ""
nlA = [r for r in itv if r['macro'] == 'A' and not loc(r)]; nlB = [r for r in itv if r['macro'] == 'B' and not loc(r)]
desc = ("<div style='margin:0.3em 0 0.6em'><b>Stato opere pubbliche (Macro-misura A)</b>" + ''.join(
    f"<div style='margin-top:3px'><span style='display:inline-block;width:12px;height:12px;border-radius:6px;background:{c};vertical-align:-2px;margin-right:6px'></span>{LBL.get(s, s)} <span style='color:#888'>({cnt[s]})</span></div>" for s, c in SW) + "</div>"
    "<div style='margin:0 0 0.6em'><span style='display:inline-block;width:22px;border-top:3px solid #d7301f;vertical-align:middle;margin-right:6px'></span>confine del cratere 2009-2016 (183 comuni)</div>"
    "Le <b>torte</b> mostrano l'importo PNC delle opere pubbliche (Macro-misura A) per stato: la dimensione è proporzionale alla somma dei finanziamenti del comune. Lo stato è ricostruito dalle gare collegate al CUP nella banca dati ANAC "
    "(SAL, fine contratto, collaudo). Il colore del comune indica le risorse PNC totali (A + B) in milioni di euro. "
    f"<i>{fuori_txt}Non in mappa gli interventi sovracomunali: {len(nlA)} opere pubbliche per {eur(nlA):.1f} M€ e {len(nlB)} progetti di imprese per {eur(nlB):.1f} M€.</i>"
    "<div style='margin-top:0.6em;padding-top:0.5em;border-top:1px solid #e5e5e5;font-size:0.8em;color:#888'>Fonti: ordinanze e decreti PNC del Commissario sisma 2016 (elenchi CUP); "
    "elenco comuni nextappennino.gov.it; OpenCUP; ANAC BDNCP open data (agg. nov 2026). Indicatore di avanzamento, non dato ufficiale BDAP-MOP.</div>")

part = open(f'{D}/scripts/sidebar.html').read()
css = part[part.index('<!--CSS-->') + 10:part.index('<!--HTML-->')]
body = part[part.index('<!--HTML-->') + 11:part.index('<!--JS-->')]
js = part[part.index('<!--JS-->') + 9:]
js = js.replace('(function () {', '(function () {\n  var GL_MODE = true;', 1)

page = f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NextAppennino – mappa e progetti (gl)</title>
<script src="{GL}"></script>
<style>
  html, body {{ width: 100%; height: 100%; margin: 0; overflow: hidden; font-family: system-ui, sans-serif; }}
  #map {{ width: 100%; height: 100%; position: relative; }}
  #tooltip li {{ margin: 1px 0; font-size: 11px; line-height: 1.3; }}
</style>
{css}
</head>
<body>
{body}
<div id="map"></div>
<script src="{DATA_SRC}"></script>
<script>
var PROJ = NA_MAP.PROJ, CENTR = NA_MAP.CENTR, COMUNI_GEO = NA_MAP.COMUNI_GEO, PIES = NA_MAP.PIES,
    LINES = NA_MAP.LINES, DESC = NA_MAP.DESC, CRATER_BBOX = NA_MAP.CRATER_BBOX;
var MAP_MODE = (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) ? "pan" : "info";

function makeChoro(geo) {{ return ixmaps.layer("comuni")
  .data({{ obj: geo, type: "geojson" }})
  .binding({{ geo: "geometry", id: "istat", value: "tot_meur", title: "comune" }})
  .type("CHOROPLETH")
  .style({{ colorscheme: ["#fbf3df", "#dbe6f1", "#b3cbe2", "#7fa6cb", "#4e7fae", "#2c5f8a"], ranges: [0, 0.01, 0.5, 1, 2, 5, 200],
           fillopacity: 0.75, linecolor: "#ffffff", linewidth: 0.4, units: " M€", valuedecimals: 1, showdata: "true" }})
  .meta({{ name: "risorse-pnc",
          tooltip: "<b>{{{{comune}}}}</b> ({{{{prov}}}})<br>Risorse PNC: <b>{{{{tot_meur}}}} M€</b><br>Opere pubbliche (A): {{{{A_n}}}} interventi, {{{{A_meur}}}} M€<br>Incentivi imprese (B): {{{{B_n}}}} progetti, {{{{B_meur}}}} M€",
          snippet: "Fondo complementare PNC aree sisma 2009-2016 · risorse per comune e stato delle opere pubbliche",
          description: DESC }})
  .title("NextAppennino – i 183 comuni del cratere")
  .define(); }}

function makePie(rows) {{ return ixmaps.layer("torte")
  .data({{ obj: rows, type: "json" }})
  .binding({{ geo: "lat|lon", value: "e4|e3|e2|e1|e0", title: "comune" }})
  .type("CHART|PIE|SIZE|NOLEGEND")
  .style({{ colorscheme: ["#1a9850", "#91cf60", "#fdae61", "#9ecae1", "#bdbdbd"],
           label: ["collaudato", "lavori ultimati", "lavori in corso (SAL)", "nessun record in ANAC", "nessuna gara ANAC"],
           normalsizevalue: "10", scale: 0.8, units: " M€", valuedecimals: 2, fillopacity: 0.9, linecolor: "#ffffff", linewidth: 0.5, showdata: "true" }})
  .meta({{ name: "stato-misura-a", tooltip: "<b>{{{{comune}}}}</b> ({{{{prov}}}}) – opere pubbliche (Macro-misura A)<br>{{{{A_n}}}} interventi, <b>{{{{A_meur}}}} M€</b> (importo PNC per stato)<br>{{{{theme.item.chart}}}}<span style='color:#888'>Clic per l\'elenco dei progetti</span>" }})
  .define(); }}

// schede fisse (infobubble) con i totali del comune, solo da vicino (scala 1:INFO_SCALE e oltre)
function makeInfo(rows) {{ return ixmaps.layer("schede")
  .data({{ obj: rows, type: "json" }})
  .binding({{ geo: "lat|lon", value: "tot_meur", title: "comune" }})
  .type("INFOBUBBLE|NOICON|NOLEGEND")
  .style({{ chartupper: "1:{INFO_SCALE}", bubblemax: "all", bubblewidth: 190, bubbleoffset: "0,-34",
           bubblecss: "border-left:4px solid #2c5f8a;box-shadow:0 1px 4px rgba(0,0,0,.25)", showdata: "true" }})
  .meta({{ name: "schede-comuni",
          infobubble: "<b style='font-size:1.1em'>{{{{comune}}}}</b> ({{{{prov}}}})<br>Opere pubbliche: {{{{raw.A_n}}}} · <b>{{{{A_txt}}}} M€</b><br>Incentivi: {{{{raw.B_n}}}} · <b>{{{{B_txt}}}} M€</b>",
          tooltip: "{{{{}}}}" }})
  .define(); }}

// livelli MapLibre nativi: sfondo delle province confinanti, confini provinciali, contorno del cratere
function addNative(ml) {{
  if (!ml) return;
  var go = function () {{
    if (ml.getSource("cratere")) return;
    var sym = (ml.getStyle().layers || []).filter(function (l) {{ return l.type === "symbol"; }})[0];
    var before = sym ? sym.id : undefined;
    if (LINES.sfondo) {{
      ml.addSource("sfondo", {{ type: "geojson", data: LINES.sfondo }});
      ml.addLayer({{ id: "sfondo-fill", type: "fill", source: "sfondo", paint: {{ "fill-color": "#d6d6cf", "fill-opacity": 0.7 }} }}, before);
      ml.addLayer({{ id: "sfondo-line", type: "line", source: "sfondo", paint: {{ "line-color": "#b0b0a8", "line-width": 0.3 }} }}, before);
    }}
    if (LINES.province) {{
      ml.addSource("province", {{ type: "geojson", data: LINES.province }});
      ml.addLayer({{ id: "province-line", type: "line", source: "province", paint: {{ "line-color": "#666666", "line-width": 1.2 }} }}, before);
    }}
    ml.addSource("cratere", {{ type: "geojson", data: LINES.cratere }});
    ml.addLayer({{ id: "cratere-line", type: "line", source: "cratere", paint: {{ "line-color": "#d7301f", "line-width": 2.5 }} }}, before);
  }};
  if (ml.isStyleLoaded()) go(); else ml.once("idle", go);
}}

// base in bianco e nero: converte in grigio i colori di tutti i livelli dello stile (non i nostri livelli né ixmaps)
var GRAY_PROPS = ["background-color", "fill-color", "fill-outline-color", "line-color", "text-color", "text-halo-color",
                  "icon-color", "icon-halo-color", "fill-extrusion-color", "circle-color", "circle-stroke-color"];
var _cv = document.createElement("canvas").getContext("2d");
function grayColor(s) {{
  if (typeof s !== "string" || !CSS.supports("color", s)) return null;
  _cv.fillStyle = "#000"; _cv.fillStyle = s;
  var c = _cv.fillStyle, r, g, b, a = 1, m;
  if (c[0] === "#") {{ r = parseInt(c.substr(1, 2), 16); g = parseInt(c.substr(3, 2), 16); b = parseInt(c.substr(5, 2), 16); }}
  else if ((m = c.match(/rgba?\(([^)]+)\)/))) {{ var p = m[1].split(",").map(parseFloat); r = p[0]; g = p[1]; b = p[2]; if (p.length > 3) a = p[3]; }}
  else return null;
  var y = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
  return "rgba(" + y + "," + y + "," + y + "," + a + ")";
}}
function grayValue(v) {{
  if (Array.isArray(v)) return v.map(grayValue);
  if (v && typeof v === "object" && v.stops) return Object.assign({{}}, v, {{ stops: v.stops.map(function (s) {{ return [s[0], grayValue(s[1])]; }}) }});
  var g = grayColor(v); return g === null ? v : g;
}}
function grayBase(ml) {{
  (ml.getStyle().layers || []).forEach(function (l) {{
    if (/^(cratere|province|sfondo)/.test(l.id)) return;
    GRAY_PROPS.forEach(function (prop) {{
      var v; try {{ v = ml.getPaintProperty(l.id, prop); }} catch (e) {{ return; }}
      if (v === undefined || v === null) return;
      try {{ ml.setPaintProperty(l.id, prop, grayValue(v)); }} catch (e) {{}}
    }});
  }});
}}

// punto nel poligono (ripiego per il clic sulla mappa)
function inRing(x, y, r) {{ var c = false; for (var i = 0, j = r.length - 1; i < r.length; j = i++) {{
  if (((r[i][1] > y) !== (r[j][1] > y)) && (x < (r[j][0] - r[i][0]) * (y - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0])) c = !c; }} return c; }}
function comuneAt(lng, lat) {{
  for (var i = 0; i < COMUNI_GEO.features.length; i++) {{
    var f = COMUNI_GEO.features[i], g = f.geometry, polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    for (var p = 0; p < polys.length; p++) if (inRing(lng, lat, polys[p][0])) return f.properties.istat;
  }}
  return null;
}}

var ML = null;
// opacità della coropleta in funzione dello zoom: piena sulla vista d'insieme, poi sfuma per far leggere la base
var lastOp = null;
function zoomOpacity() {{
  if (!ML) return;
  var z = ML.getZoom(), op = Math.max(0.35, Math.min(0.75, 0.75 - 0.1 * (z - 9)));
  op = Math.round(op * 20) / 20;
  if (op === lastOp) return; lastOp = op;
  try {{ ixmaps.changeThemeStyle("risorse-pnc", "fillopacity:" + op, "set"); }} catch (e) {{}}
}}

// filtri della sidebar (opere / incentivi / ricerca) applicati anche alla mappa: coropleta, torte e schede
// ricalcolate sui soli progetti che passano il filtro
var MAPFILTER = "";
function fmt2(v) {{ return v.toFixed(2).replace(".", ","); }}
window.sbFilterMap = function (showA, showB, q, S) {{
  if (S === undefined) S = -1;
  var key = (showA ? "A" : "") + (showB ? "B" : "") + "|" + S + "|" + q;
  if (key === MAPFILTER) return; MAPFILTER = key;
  var full = showA && showB && !q && S < 0, geo = COMUNI_GEO, rows = PIES;
  if (!full) {{
    var agg = {{}};
    Object.keys(PROJ).forEach(function (ist) {{
      var P = PROJ[ist], hit = !q || P.n.toLowerCase().indexOf(q) >= 0;
      var A = showA ? P.A.filter(function (x) {{ return x[6] <= 3 && (S < 0 || x[3] === S) && (hit || x[1].toLowerCase().indexOf(q) >= 0); }}) : [];
      var B = showB ? P.B.filter(function (x) {{ return x[5] <= 3 && (hit || (x[1] + " " + x[2]).toLowerCase().indexOf(q) >= 0); }}) : [];
      if (!A.length && !B.length) return;
      var e = [0, 0, 0, 0, 0], sa = 0, sb = 0;
      A.forEach(function (x) {{ e[4 - x[3]] += x[2] / 1e6; sa += x[2] / 1e6; }});
      B.forEach(function (x) {{ sb += x[3] / 1e6; }});
      agg[ist] = {{ A_n: A.length, B_n: B.length, A_meur: +sa.toFixed(2), B_meur: +sb.toFixed(2), tot_meur: +(sa + sb).toFixed(2), e: e }};
    }});
    geo = {{ type: "FeatureCollection", features: COMUNI_GEO.features.filter(function (f) {{ return agg[f.properties.istat]; }}).map(function (f) {{
      var a = agg[f.properties.istat];
      return {{ type: "Feature", geometry: f.geometry, properties: Object.assign({{}}, f.properties, {{ A_n: a.A_n, B_n: a.B_n, A_meur: a.A_meur, B_meur: a.B_meur, tot_meur: a.tot_meur }}) }};
    }}) }};
    rows = PIES.filter(function (r) {{ return agg[r.istat] && agg[r.istat].A_n; }}).map(function (r) {{
      var a = agg[r.istat];
      return Object.assign({{}}, r, {{ A_n: a.A_n, B_n: a.B_n, A_meur: a.A_meur, B_meur: a.B_meur, tot_meur: a.tot_meur,
        e0: a.e[0], e1: a.e[1], e2: a.e[2], e3: a.e[3], e4: a.e[4], A_txt: fmt2(a.A_meur), B_txt: fmt2(a.B_meur) }});
    }});
  }}
  myMap.then(function (api) {{
    var swap = function (id, has, theme) {{
      if (has) {{ try {{ ixmaps.showTheme(id); }} catch (e) {{}} api.replace(id, theme, "silent"); }}
      else {{ try {{ ixmaps.hideTheme(id); }} catch (e) {{}} }}
    }};
    swap("risorse-pnc", geo.features.length, makeChoro(geo));
    swap("stato-misura-a", rows.length, makePie(rows));
    swap("schede-comuni", rows.length, makeInfo(rows));
    lastOp = null; setTimeout(zoomOpacity, 300);
  }});
}};


window.getViewBounds = function () {{
  if (!ML) return null; var b = ML.getBounds();
  return [b.getSouth(), b.getWest(), b.getNorth(), b.getEast()];
}};
var myMap = ixmaps.Map("map", {{ mapType: "OpenFreeMap - Liberty", mode: MAP_MODE, legend: "closed" }}, function (map) {{
  map.view([42.7, 13.35], 8)
     .options({{ objectscaling: "dynamic", normalSizeScale: "2000000" }})
     .layer(makeChoro(COMUNI_GEO)).layer(makePie(PIES)).layer(makeInfo(PIES));
  var itemClicked = false;
  map.on("click", function (e) {{
    var r = e && e.record, ist = r && r.istat;
    if (ist && PROJ[ist]) {{ itemClicked = true; window.sbSelect(ist); setTimeout(function () {{ itemClicked = false; }}, 50); }}
  }});
  map.on("mapclick", function (e) {{
    setTimeout(function () {{ if (itemClicked || !e || !e.lngLat) return; var ist = comuneAt(e.lngLat.lng, e.lngLat.lat); if (ist && PROJ[ist]) window.sbSelect(ist); else window.sbUnselect(); }}, 20);
  }});
}});
// MapLibre è disponibile quando la mappa ixmaps-gl è pronta
myMap.then(function (api) {{
  ML = api && api.map;
  // vista iniziale: il cratere riempie la mappa
  if (ML) ML.fitBounds([[CRATER_BBOX[0], CRATER_BBOX[1]], [CRATER_BBOX[2], CRATER_BBOX[3]]], {{ padding: 24, duration: 0 }});
  if (ML) {{ var gb = function () {{ grayBase(ML); }}; if (ML.isStyleLoaded()) gb(); else ML.once("idle", gb); }}
  addNative(ML);
  if (ML) ML.on("moveend", function () {{ window.sbLater(); }});
  if (ML) ML.on("zoomend", zoomOpacity);
  zoomOpacity();
  window.sbLater();
}});
</script>
{js}
</body>
</html>"""
bbox = [min(c[0] for l in crater_lines for c in l), min(c[1] for l in crater_lines for c in l),
        max(c[0] for l in crater_lines for c in l), max(c[1] for l in crater_lines for c in l)]
NA_MAP = {'generated': datetime.date.today().isoformat(),
          'PROJ': PROJ, 'CENTR': {str(k2): v for k2, v in centr.items() if str(k2) in PROJ},
          'COMUNI_GEO': FC(feat_data), 'PIES': pies, 'LINES': LINES, 'DESC': desc, 'CRATER_BBOX': bbox}
os.makedirs(DATA_DIR, exist_ok=True)
open(os.path.join(DATA_DIR, DATA_FILE), 'w').write(
    '// NextAppennino: dati della mappa e del cruscotto. Generato da pipeline/scripts/make_map_gl.py, non modificare a mano.\n'
    'var NA_MAP = ' + json.dumps(NA_MAP, ensure_ascii=False, separators=(',', ':')) + ';\n')
open(f'{D}/{OUT}', 'w').write(page)
print(OUT, f'{os.path.getsize(f"{D}/{OUT}")/1e6:.1f} MB', 'comuni con dati', len(feat_data), 'sfondo', len(feat_bg), 'torte', len(pies),
      'linee cratere', len(crater_lines), 'prov', len(prov_lines))
