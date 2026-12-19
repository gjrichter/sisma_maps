"""Lista dei progetti NextAppennino per comune.
  python3 scripts/make_list.py crismat  -> 11 comuni della Mappatura dei bisogni CRISMAT
  python3 scripts/make_list.py cratere  -> 183 comuni del cratere (INCLUDE_FUORI=True aggiunge in coda i comuni fuori cratere con progetti)
Legge le localizzazioni OpenCUP da data_opencup/*.csv. In modalità cratere scrive anche nextappennino_progetti_cratere.json (per la mappa con sidebar).
Scrive nextappennino_progetti_<set>.csv (una riga per comune x progetto) e nextappennino_progetti_<set>.html."""
import csv, html, os, sys
from collections import defaultdict, Counter
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
SET = sys.argv[1] if len(sys.argv) > 1 else 'crismat'
import glob
COMUNI = {44001: 'Acquasanta Terme', 44006: 'Arquata del Tronto', 44064: 'Roccafluvione', 109002: 'Amandola',
          43007: 'Camerino', 43024: 'Matelica', 43049: 'Sarnano', 54035: 'Norcia', 57001: 'Accumoli',
          57002: 'Amatrice', 67046: 'Valle Castellana'}
PROV = {44001: 'AP', 44006: 'AP', 44064: 'AP', 109002: 'FM', 43007: 'MC', 43024: 'MC', 43049: 'MC', 54035: 'PG', 57001: 'RI', 57002: 'RI', 67046: 'TE'}
LINEA = {'A2.1': 'Rifunzionalizzazione edifici pubblici', 'A3.1': 'Rigenerazione urbana', 'A3.2': 'Beni culturali',
         'A3.3': 'Percorsi, cammini, impianti sportivi', 'A4.4': 'Strade statali (ANAS)', 'A4.5': 'Strade comunali',
         'B1.1': 'Contratti di sviluppo (grandi investimenti)', 'B1.2': 'Investimenti di media dimensione',
         'B1.3a': 'Microimprese: avvio, crescita, rientro', 'B1.3b': 'Investimenti innovativi PMI',
         'B1.3c': 'PMI: avvio, crescita, rientro', 'B2.1': 'Cultura, turismo, sport', 'B2.2': 'Partenariato per il patrimonio pubblico',
         'B2.3': 'Inclusione sociale, terzo settore', 'B3.2': 'Economia circolare e filiere', 'B3.3': 'Ciclo delle macerie'}
PROVN = {'AQ': "L'Aquila", 'TE': 'Teramo', 'PE': 'Pescara', 'RI': 'Rieti', 'AN': 'Ancona', 'AP': 'Ascoli Piceno', 'FM': 'Fermo',
         'MC': 'Macerata', 'PG': 'Perugia', 'TR': 'Terni'}
FUORI = set()
INCLUDE_FUORI = False
if SET == 'cratere':
    import json
    cr = list(csv.DictReader(open(f'{D}/cratere_comuni.csv')))
    acr = {66: 'AQ', 67: 'TE', 68: 'PE', 57: 'RI', 42: 'AN', 44: 'AP', 109: 'FM', 43: 'MC', 54: 'PG', 55: 'TR'}
    COMUNI = {int(r['istat']): r['comune'] for r in cr}
    PROV = {int(r['istat']): acr[int(r['prov_code'])] for r in cr}
COL = {'collaudato': '#1a9850', 'lavori ultimati': '#91cf60', 'lavori in corso (SAL)': '#fdae61', 'affidamenti avviati': '#9ecae1', 'nessuna gara ANAC': '#bdbdbd'}
LBL = {'affidamenti avviati': 'gara in ANAC, nessun SAL'}
ORD = {'collaudato': 0, 'lavori ultimati': 1, 'lavori in corso (SAL)': 2, 'affidamenti avviati': 3, 'nessuna gara ANAC': 4}

loc = defaultdict(set)
for f in sorted(glob.glob(f'{D}/data_opencup/*.csv')):
    for r in csv.DictReader(open(f)):
        if r['CODICE_COMUNE'].isdigit(): loc[r['CUP']].add(int(r['CODICE_COMUNE']))
itv = list(csv.DictReader(open(f'{D}/nextappennino_interventi.csv')))
by = defaultdict(list)
if SET == 'cratere' and INCLUDE_FUORI:   # comuni fuori cratere con progetti localizzati solo lì
    for r in itv:
        if len(loc[r['cup']]) == 1:
            c = next(iter(loc[r['cup']]))
            if c not in COMUNI and r['istat'].isdigit():
                COMUNI[c] = r['comune'].title(); PROV[c] = r['prov']; FUORI.add(c)
for r in itv:
    for c in loc[r['cup']] & set(COMUNI):
        by[c].append((r, len(loc[r['cup']])))
ORDER = sorted(COMUNI, key=lambda k: (k in FUORI, list(PROVN).index(PROV[k]) if PROV[k] in PROVN and SET == 'cratere' else 0, COMUNI[k]))

def split_b(t):  # titolo OpenCUP incentivi: "IMPRESA*OGGETTO*INDIRIZZO"
    p = [x.strip() for x in t.split('*')]
    return p[0], (p[1] if len(p) > 1 else '')
eur = lambda x: f"{float(x or 0):,.0f}".replace(',', '.')

# CSV
rows = []
for c in ORDER:
    for r, n in by[c]:
        ben, ogg = split_b(r['titolo']) if r['macro'] == 'B' else ('', '')
        rows.append(dict(comune=COMUNI[c], fuori_cratere='si' if c in FUORI else '', istat=c, prov=PROV[c], macro=r['macro'], linea=r['linea'], linea_descr=LINEA.get(r['linea'], ''),
                         cup=r['cup'], titolo=r['titolo'], beneficiario=ben, importo_pnc=round(float(r['importo_pnc'] or 0), 2),
                         stato=r['stato'], ultimo_sal=r.get('ultimo_sal', ''), importo_sal_k=r.get('importo_sal_k', ''),
                         n_comuni=n, fonte_elenco=r['fonte'], cup_sostituito=r.get('sostituisce', '')))
with open(f'{D}/nextappennino_progetti_{SET}.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# HTML
def cup_link(c): return f"<a href='https://www.opencup.gov.it/portale/web/opencup/home/progetto/-/cup/{c}' target='_blank' rel='noopener'>{c}</a>"
def badge(s): return f"<span class='st' style='--c:{COL.get(s, '#ccc')}'>{html.escape(LBL.get(s, s))}</span>"
sec, toc, tot = [], [], Counter()
MULTI = {}
for c in COMUNI:
    for r, n in by[c]:
        if n > 1: MULTI[r["cup"]] = r
    
lastp = None
for c in ORDER:
    L = by[c]; A = [x for x in L if x[0]['macro'] == 'A']; B = [x for x in L if x[0]['macro'] == 'B']
    own = lambda X: [r for r, n in X if n == 1]
    sA = sum(float(r['importo_pnc'] or 0) for r in own(A)); sB = sum(float(r['importo_pnc'] or 0) for r in own(B))
    tot['A'] += len(own(A)); tot['B'] += len(own(B)); tot['sA'] += sA; tot['sB'] += sB
    cnt = Counter(r['stato'] for r, n in A if n == 1)
    anchor = f"c{c}"
    grp = 'Fuori dal cratere' if c in FUORI else (PROVN.get(PROV[c], PROV[c]) if SET == 'cratere' else None)
    if grp and grp != lastp:
        toc.append(f"<b class='grp'>{grp}</b>"); lastp = grp
    toc.append(f"<a href='#{anchor}'>{COMUNI[c]}</a>")
    out = [f"<section id='{anchor}'><h2>{COMUNI[c]} <small>({PROV[c]})</small></h2>",
           f"<p class='sum'><b>{len(own(A))}</b> opere pubbliche · {sA/1e6:,.2f} M€ &nbsp;|&nbsp; <b>{len(own(B))}</b> progetti di imprese · {sB/1e6:,.2f} M€"
           + (" &nbsp;|&nbsp; " + ' '.join(f"{badge(s)} {cnt[s]}" for s in COL if cnt[s]) if cnt else '') + "</p>"]
    if A:
        out.append("<h3>Macro-misura A – opere pubbliche</h3><table><thead><tr><th>Linea</th><th>Intervento</th><th class='n'>Importo PNC €</th><th>Stato (ANAC)</th><th>Ultimo SAL</th><th>CUP</th></tr></thead><tbody>")
        for r, n in sorted(A, key=lambda x: (ORD.get(x[0]['stato'], 9), -float(x[0]['importo_pnc'] or 0))):
            multi = f" <span class='multi'>intervento su {n} comuni, non conteggiato nel totale</span>" if n > 1 else ''
            out.append(f"<tr><td title='{html.escape(LINEA.get(r['linea'], ''))}'>{r['linea']}</td><td>{html.escape(r['titolo']).replace('*', ' · ')}{multi}</td>"
                       f"<td class='n'>{eur(r['importo_pnc'])}</td><td>{badge(r['stato'])}</td><td>{r.get('ultimo_sal', '') or '–'}</td><td>{cup_link(r['cup'])}</td></tr>")
        out.append("</tbody></table>")
    if B:
        out.append("<h3>Macro-misura B – incentivi a imprese ed enti</h3><table><thead><tr><th>Linea</th><th>Beneficiario</th><th>Oggetto</th><th class='n'>Agevolazione PNC €</th><th>CUP</th></tr></thead><tbody>")
        for r, n in sorted(B, key=lambda x: (x[0]['linea'], -float(x[0]['importo_pnc'] or 0))):
            ben, ogg = split_b(r['titolo'])
            multi = f" <span class='multi'>progetto su {n} comuni, non conteggiato nel totale</span>" if n > 1 else ''
            out.append(f"<tr><td title='{html.escape(LINEA.get(r['linea'], ''))}'>{r['linea']}</td><td>{html.escape(ben)}</td><td>{html.escape(ogg)}{multi}</td>"
                       f"<td class='n'>{eur(r['importo_pnc'])}</td><td>{cup_link(r['cup'])}</td></tr>")
        out.append("</tbody></table>")
    out.append("<p class='top'><a href='#top'>↑ indice</a></p></section>")
    sec.append('\n'.join(out))

TT = {'crismat': ('Progetti NextAppennino CRISMAT', 'Progetti NextAppennino negli 11 comuni CRISMAT', 'negli 11 comuni della\n<i>Mappatura dei bisogni</i> CRISMAT', 'Totale 11 comuni', 'nextappennino_mappa_crismat.html', 'province della Mappatura dei bisogni'), 'cratere': ('Progetti NextAppennino cratere', 'Progetti NextAppennino nei 183 comuni del cratere', 'nei 183 comuni del cratere 2009-2016', 'Totale', 'nextappennino_mappa_sidebar.html', 'mappa con elenco dei progetti')}[SET]
legend = ''.join(f"<li><b>{k}</b> {v}</li>" for k, v in LINEA.items())
page = f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TT[0]}</title>
<style>
:root {{ --fg:#1d2733; --muted:#66707c; --line:#e3e6ea; --bg:#ffffff; --head:#f4f6f8; --accent:#d7301f; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#e6e9ed; --muted:#9aa4af; --line:#2c3440; --bg:#14181d; --head:#1c2229; }} }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:14px/1.45 system-ui, sans-serif; }}
main {{ max-width:1100px; margin:0 auto; padding:24px 16px 60px; }}
h1 {{ font-size:1.6em; margin:0 0 4px; }} h2 {{ margin:2em 0 0.2em; padding-top:0.6em; border-top:3px solid var(--accent); }}
h2 small {{ color:var(--muted); font-weight:normal; }} h3 {{ font-size:1em; margin:1.2em 0 0.4em; color:var(--muted); }}
.lead {{ color:var(--muted); max-width:780px; }}
nav {{ display:flex; flex-wrap:wrap; gap:6px 14px; margin:16px 0; }} nav .grp {{ flex-basis:100%; margin-top:8px; }} a {{ color:#2c6fb0; }}
.tot {{ background:var(--head); padding:10px 14px; border-radius:6px; }}
.sum {{ margin:0.2em 0; }}
table {{ width:100%; border-collapse:collapse; font-size:0.92em; }}
th, td {{ text-align:left; padding:5px 8px; border-bottom:1px solid var(--line); vertical-align:top; }}
th {{ background:var(--head); position:sticky; top:0; }} .n {{ text-align:right; white-space:nowrap; }}
td:last-child {{ white-space:nowrap; font-family:ui-monospace, monospace; font-size:0.9em; }}
.st {{ display:inline-block; padding:1px 7px; border-radius:9px; background:color-mix(in srgb, var(--c) 30%, transparent); border:1px solid var(--c); white-space:nowrap; font-size:0.85em; }}
.multi {{ display:block; color:var(--muted); font-size:0.85em; font-style:italic; }}
.top {{ font-size:0.85em; }} details {{ margin:12px 0; color:var(--muted); }}
@media (max-width:700px) {{ table, thead, tbody, tr, td, th {{ display:block; }} thead {{ display:none; }} tr {{ border-bottom:1px solid var(--line); padding:6px 0; }} td {{ border:0; padding:2px 0; }} .n {{ text-align:left; }} }}
</style></head><body><main id="top">
<h1>{TT[1]}</h1>
<p class="lead">Interventi approvati del Fondo complementare PNC aree sisma 2009-2016 localizzati {TT[2]}. Per le opere pubbliche lo stato è ricostruito dalle gare collegate al CUP nella banca dati ANAC
(SAL, fine contratto, collaudo, aggiornamento novembre 2026): è un indicatore, non il dato ufficiale BDAP-MOP.
Mappa: <a href="{TT[4]}">{TT[5]}</a>.</p>
<p class="tot">{TT[3] + (f' ({len(ORDER)} comuni, di cui {len(FUORI)} fuori dal cratere con progetti localizzati)' if FUORI else '')}: <b>{tot['A']}</b> opere pubbliche per <b>{tot['sA']/1e6:,.1f} M€</b> e <b>{tot['B']}</b> progetti di imprese
per <b>{tot['sB']/1e6:,.1f} M€</b> (esclusi gli interventi su più comuni, elencati sotto ciascun comune ma non sommati).
Gli interventi su più comuni che toccano questi comuni sono altri <b>{sum(1 for r in MULTI.values() if r['macro']=='A')}</b> opere pubbliche
per {sum(float(r['importo_pnc'] or 0) for r in MULTI.values() if r['macro']=='A')/1e6:,.1f} M€ (soprattutto strade statali ANAS)
e <b>{sum(1 for r in MULTI.values() if r['macro']=='B')}</b> progetti di partenariato per {sum(float(r['importo_pnc'] or 0) for r in MULTI.values() if r['macro']=='B')/1e6:,.1f} M€.</p>
<nav>{''.join(toc)}</nav>
<details><summary>Linee di intervento</summary><ul>{legend}</ul></details>
{''.join(sec)}
<p class="lead" style="margin-top:3em;font-size:0.85em">Fonti: ordinanze e decreti PNC del Commissario straordinario sisma 2016 (elenchi CUP);
OpenCUP (localizzazione, titolo, beneficiario); ANAC BDNCP open data (CUP-CIG, stati di avanzamento, fine contratto, collaudo).
Dati in <a href="nextappennino_progetti_{SET}.csv">nextappennino_progetti_{SET}.csv</a>.</p>
</main></body></html>"""
open(f'{D}/nextappennino_progetti_{SET}.html', 'w').write(page)
if SET == 'cratere':
    import json
    J = {}
    for c in ORDER:
        A, B = [], []
        for r, n in by[c]:
            if r['macro'] == 'A':
                A.append([r['linea'], r['titolo'].replace('*', ' · ')[:160], round(float(r['importo_pnc'] or 0)), ORD.get(r['stato'], 9), r.get('ultimo_sal', ''), r['cup'], n])
            else:
                ben, ogg = split_b(r['titolo'])
                B.append([r['linea'], ben[:80], ogg[:140], round(float(r['importo_pnc'] or 0)), r['cup'], n])
        A.sort(key=lambda x: (x[3], -x[2])); B.sort(key=lambda x: (x[0], -x[3]))
        J[c] = dict(n=COMUNI[c], p=PROV[c], f=1 if c in FUORI else 0, A=A, B=B)
    json.dump(J, open(f'{D}/nextappennino_progetti_cratere.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('righe CSV', len(rows), dict(tot), 'comuni', len(ORDER), 'fuori', len(FUORI))
