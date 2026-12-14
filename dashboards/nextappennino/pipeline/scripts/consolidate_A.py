"""Consolida l'elenco CUP della Misura A: elenchi ord. 6-11/2021 + ord. 15/2021 (ricognizione) + ord. 40/2022 (FOI)
+ tabella correzioni (ord. 18/2022, 40-43/2022-23, decreti 36-37/2023). Scrive data_cup_list_v2.csv."""
import csv, os, sys
from collections import defaultdict
D = os.path.dirname(os.path.abspath(__file__)) + '/..'
S = sys.argv[1]   # cartella con data_cup_list.csv, data_cup_enriched.csv
cur = list(csv.DictReader(open(f'{S}/data_cup_list.csv')))
enr = {r['cup']: r for r in csv.DictReader(open(f'{S}/data_cup_enriched.csv'))}
A = {r['cup']: dict(r) for r in cur if r['macro'] == 'A'}
B = [r for r in cur if r['macro'] == 'B']
log = []
# 1. ord. 15 master: interventi non presenti negli elenchi 6-11 (somma importi su righe duplicate)
m15 = defaultdict(lambda: {'imp': 0.0})
for r in csv.DictReader(open(f'{D}/data_master_ord15.csv')):
    x = m15[r['cup']]; x['linea'] = r['linea']; x['imp'] += float(r['importo'] or 0)
for c, x in m15.items():
    if c not in A:
        A[c] = dict(cup=c, macro='A', linea=x['linea'], importo_pnc=x['imp'] or '', fonte='Ord. PNC 15/2021 all.1'); log.append(('add15', c, x['linea']))
# 2. correzioni esplicite
corr = list(csv.DictReader(open(f'{D}/data_correzioni_misura_A.csv')))
old = {r['old_cup'] for r in corr}
for r in corr:
    o = A.get(r['old_cup'])
    if r['new_cup'] and r['new_cup'] not in A:
        imp = r['importo_new'] or (o['importo_pnc'] if o else '')
        A[r['new_cup']] = dict(cup=r['new_cup'], macro='A', linea=r['linea'], importo_pnc=imp, fonte=r['fonte'], sostituisce=r['old_cup'])
        log.append(('addcorr', r['new_cup'], r['old_cup']))
    elif r['new_cup']:
        A[r['new_cup']].setdefault('sostituisce', r['old_cup'])
for c in old:
    if c in A: del A[c]; log.append(('drop', c))
# 3. ord. 40: CUP nuovi; abbinamento automatico a CUP correnti stesso comune+linea+importo
o40 = list(csv.DictReader(open(f'{D}/data_ord40.csv')))
def num(s):
    try: return float(str(s).replace('.', '').replace(',', '.')) if ',' in str(s) else float(s)
    except: return 0.0
for r in o40:
    c = r['cup']
    if c in A or c in old: continue
    imp = num(r['importo'])
    match = [k for k, v in A.items() if v['linea'] == r['linea'] and enr.get(k, {}).get('istat') == r['istat'] and abs(num(v['importo_pnc']) - imp) < 1 and k not in {x['cup'] for x in o40}]
    A[c] = dict(cup=c, macro='A', linea=r['linea'], importo_pnc=imp, fonte='Ord. PNC 40/2022 all.2', istat_ord=r['istat'])
    if len(match) == 1:
        A[c]['sostituisce'] = match[0]; del A[match[0]]; log.append(('auto-repl', match[0], c))
    else:
        log.append(('add40', c, r['linea'], r['istat'], len(match)))
f = ['cup', 'macro', 'linea', 'importo_pnc', 'fonte', 'sostituisce', 'istat_ord']
w = csv.DictWriter(open(f'{S}/data_cup_list_v2.csv', 'w', newline=''), fieldnames=f, extrasaction='ignore'); w.writeheader()
w.writerows(sorted(A.values(), key=lambda r: r['cup'])); w.writerows(B)
from collections import Counter
print(Counter(l[0] for l in log)); print('A', len(A), 'B', len(B))
for l in log:
    if l[0] in ('auto-repl', 'add40'): print(l)
