"""Unisce elenco CUP (v2), OpenCUP e stato ANAC -> nextappennino_interventi.csv + nextappennino_comuni.csv.
Stato Misura A: 4 collaudato, 3 lavori ultimati, 2 lavori in corso (SAL), 1 solo affidamenti (CIG senza SAL), 0 nessuna gara ANAC.
Per i CUP sostituiti si prende il massimo fra stato del CUP nuovo e del vecchio (le gare possono essere legate al CUP vecchio)."""
import csv, sys, os
from collections import defaultdict, Counter
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
NO_CIG = set("B93D21010060001,C77H21007140001,G47H21059260006,I71B21006490001,J97H21036100001,B49J21028530005,D66I21000520001,E27H21008550005,B93D21010080001,D69F21001400001,E49J21020780005,B81B21012760001,H69J21015160007,B98I21002110001,C59J21034280001,G99J21013990001,C13D21003290001,A39J21014970001,G97H21034180001,E67H21008950001,I71B21006500001".split(','))
st = {}
for f in ('data_anac_status.csv', 'data_anac_status_new.csv'):
    for r in csv.DictReader(open(f'{D}/{f}')): st[r['cup']] = r
oc = defaultdict(list)
import glob
for f in sorted(glob.glob(f'{D}/data_opencup/*.csv')):
    for r in csv.DictReader(open(f)): oc[r['CUP']].append(r)
corr = defaultdict(list)
for r in csv.DictReader(open(f'{D}/data_correzioni_misura_A.csv')):
    if r['new_cup']: corr[r['new_cup']].append(r['old_cup'])
LAB = {0: 'nessuna gara ANAC', 1: 'affidamenti avviati', 2: 'lavori in corso (SAL)', 3: 'lavori ultimati', 4: 'collaudato'}
def stato(c):
    if c in st: return int(st[c]['stato'])
    return 0   # no CIG linked to the CUP in ANAC's cup file (refresh_anac.mjs writes every CUP with a CIG)
out = []
for r in csv.DictReader(open(f'{D}/data_cup_list_v2.csv')):
    v = oc.get(r['cup'])
    if v:
        x = v[0]; com = {y['CODICE_COMUNE'] for y in v}
        r.update(istat=x['CODICE_COMUNE'], comune=x['COMUNE'], prov=x['SIGLA_PROVINCIA'], regione=x['REGIONE'], n_comuni=len(com),
                 titolo=' '.join(x['DESCRIZIONE_SINTETICA_CUP'].split())[:200], titolare=x['SOGGETTO_TITOLARE'], costo=x['COSTO_PROGETTO'], anno=x['ANNO_DECISIONE'])
    if r['macro'] == 'A':
        s = max([stato(r['cup'])] + [stato(o) for o in corr.get(r['cup'], [])])
        src = max((c for c in [r['cup']] + corr.get(r['cup'], []) if c in st), key=stato, default=None)   # SAL from the most advanced CUP
        if src: r['ultimo_sal'] = st[src]['ultimo_sal']; r['importo_sal_k'] = st[src]['importo_sal_k']
        r['stato_cod'] = s; r['stato'] = LAB[s]
    else:
        r['stato_cod'] = ''; r['stato'] = 'incentivo concesso'
    out.append(r)
f = ['cup','macro','linea','importo_pnc','stato','stato_cod','ultimo_sal','importo_sal_k','istat','comune','prov','regione','n_comuni','titolo','titolare','costo','anno','fonte','sostituisce']
w = csv.DictWriter(open(f'{D}/nextappennino_interventi.csv','w',newline=''), fieldnames=f, extrasaction='ignore'); w.writeheader(); w.writerows(out)
print(Counter((r['macro'], r['stato']) for r in out))
agg = defaultdict(Counter); nl = Counter()
for r in out:
    imp = float(r['importo_pnc'] or 0)
    loc = r.get('istat') and r['istat'].isdigit() and int(r['istat']) > 0 and int(r.get('n_comuni') or 1) <= 3
    if not loc: nl[r['macro']+'_n'] += 1; nl[r['macro']+'_eur'] += imp; continue
    a = agg[r['istat']]; a['_comune'] = r['comune']; a['_prov'] = r['prov']; a['_reg'] = r['regione']
    if r['macro'] == 'A': a['A_n'] += 1; a['A_eur'] += imp; a[f"A_s{r['stato_cod']}"] += 1
    else: a['B_n'] += 1; a['B_eur'] += imp
cols = ['istat','comune','prov','regione','A_n','A_eur','A_s0','A_s1','A_s2','A_s3','A_s4','B_n','B_eur','tot_eur']
w = csv.writer(open(f'{D}/nextappennino_comuni.csv','w',newline='')); w.writerow(cols)
for k, a in sorted(agg.items()):
    w.writerow([k, a['_comune'], a['_prov'], a['_reg'], a['A_n'], round(a['A_eur']), a['A_s0'], a['A_s1'], a['A_s2'], a['A_s3'], a['A_s4'], a['B_n'], round(a['B_eur']), round(a['A_eur']+a['B_eur'])])
print('comuni', len(agg), 'non localizzati', dict(nl))
